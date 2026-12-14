#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include "flight.h"
#include <array>
#include <cmath>
#include <chrono>
#include <cstdio>
#include <fstream>
#include <string>
#include <vector>
#include <stdexcept>
#include <iostream>

using Texture=id<MTLTexture>;
using Buffer=id<MTLBuffer>;
using Command=id<MTLCommandBuffer>;
using Pass=id<MTLRenderPipelineState>;
using Kernel=id<MTLComputePipelineState>;
using namespace std;
static void check(bool ok,const char* what) { if(!ok) throw runtime_error(what); }
static void noerror(NSError* error) { if(error) throw runtime_error(error.localizedDescription.UTF8String); }
static void finish(Command c) {
    [c commit]; [c waitUntilCompleted]; noerror(c.error);
    check(c.status==MTLCommandBufferStatusCompleted,"Incomplete frame");
}
static ifstream reader(string name) {
    ifstream f(name,ios::binary);
    check(bool(f),name.c_str());
    f.exceptions(ios::badbit|ios::failbit);
    return f;
}
template<class T> static T readValue(ifstream& f) {
    T x{}; f.read(reinterpret_cast<char*>(&x),sizeof(T)); return x;
}
constexpr auto color=MTLPixelFormatRGBA16Float;
constexpr auto zfmt=MTLPixelFormatDepth32Float;
struct Set {
    int w,h,pic;
    id<MTLDevice> gpu;
    id<MTLCommandQueue> queue;
    id<MTLLibrary> library;
    id<MTLDepthStencilState> z;
    Texture beauty,depth,ranges,paint,altitude,banks[2],sum,blur,shadow,volume;
    Buffer tessellation,plants,out;
    int gx=0,gy=0,triCount=0,plantCount=0;
    Pass terrace,wood,shadowPass;
    Kernel optics,glow,print;
    Set(int width,int height,int picture):w(width),h(height),pic(picture) {
        gpu=MTLCreateSystemDefaultDevice();
        check(gpu!=nil,"A Metal device is required");
        queue=[gpu newCommandQueue];
        NSError *error=nil;
        library=[gpu newLibraryWithURL:[NSURL fileURLWithPath:@"cache/views.metallib"] error:&error];
        noerror(error);
        terrace=pipeline(@"terrain",@"opaque");
        wood=pipeline(@"branch",@"foliage");
        shadowPass=pipeline(@"towardSun",nil);
        optics=kernel(@"weather");glow=kernel(@"bloom"); print=kernel(@"printFrame");
        auto zd=[MTLDepthStencilDescriptor new];
        zd.depthCompareFunction=MTLCompareFunctionGreater;
        zd.depthWriteEnabled=YES;
        z=[gpu newDepthStencilStateWithDescriptor:zd];
        beauty=target(color,w,h,false);
        depth=target(zfmt,w,h,false);
        shadow=target(zfmt,w<1500?1024:3072,w<1500?1024:3072,false);
        sum=target(color,w,h,true);
        blur=target(color,(w+3)/4,(h+3)/4,true);
        out=[gpu newBufferWithLength:size_t(w)*h*8 options:MTLResourceStorageModeShared];
        check(out!=nil,"Frame allocation failed");
        auto noise=[MTLTextureDescriptor new];
        noise.textureType=MTLTextureType3D;
        noise.pixelFormat=MTLPixelFormatRGBA8Unorm;
        noise.width=96;noise.height=96;noise.depth=96;
        noise.usage=MTLTextureUsageShaderRead;
        noise.storageMode=MTLStorageModeShared;
        volume=[gpu newTextureWithDescriptor:noise];
        check(volume!=nil,"Volume allocation failed");
        vector<uint32_t> lattice(96*96*96);
        uint32_t seed=37093;
        for(auto &entry:lattice) {
            seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;
            entry=seed;
        }
        [volume replaceRegion:MTLRegionMake3D(0,0,0,96,96,96) mipmapLevel:0 slice:0
                   withBytes:lattice.data() bytesPerRow:96*4 bytesPerImage:96*96*4];
        auto cmd=[queue commandBuffer];
        auto gen=[cmd blitCommandEncoder];
        paint=projector(pic,gen,true);
        altitude=(pic==9?projector(6,gen,false):paint);
        if(pic==2) {
            for(int i=0;i<2;++i){
                auto f=reader("assets/bank"+to_string(i+1)+".rgba");
                int x=readValue<uint32_t>(f),y=readValue<uint32_t>(f);
                banks[i]=pixels(f,x,y,gen);
            }
        }
        [gen endEncoding];finish(cmd);
        // A shared index grid is displaced separately for each rock bank.
        vector<uint32_t> grid;
        grid.reserve(6*(gx-1)*(gy-1));
        for(int j=0;j<gy-1;++j)for(int i=0;i<gx-1;++i){
            uint32_t a=j*gx+i,b=a+gx;
            grid.insert(grid.end(),{a,a+1,b,b,a+1,b+1});
        }
        triCount=int(grid.size());
        tessellation=[gpu newBufferWithBytes:grid.data() length:grid.size()*4 options:MTLResourceStorageModeShared];
        auto f=reader("assets/foliage.bin");
        check(readValue<uint32_t>(f)==0x31465247,"Unknown grove version");
        int count=readValue<uint32_t>(f);
        for(int i=0;i<count;++i) {
            int id=readValue<uint32_t>(f),n=readValue<uint32_t>(f);
            size_t bytes=size_t(n)*48;
            if(id!=pic){f.seekg(bytes,ios::cur);continue;}
            plantCount=n;
            plants=[gpu newBufferWithLength:bytes options:MTLResourceStorageModeShared];
            check(plants!=nil,"Grove allocation failed");
            f.read((char*)plants.contents,bytes);break;
        }
    }
    Texture target(MTLPixelFormat fmt,int x,int y,bool compute){
        auto d=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:fmt width:x height:y mipmapped:NO];
        d.storageMode=MTLStorageModePrivate;
        d.usage=MTLTextureUsageShaderRead|(compute?MTLTextureUsageShaderWrite:MTLTextureUsageRenderTarget);
        auto t=[gpu newTextureWithDescriptor:d];check(t!=nil,"Texture allocation failed");return t;
    }
    Texture pixels(ifstream &f,int x,int y,id<MTLBlitCommandEncoder> gen) {
        auto d=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Unorm_sRGB
                   width:x height:y mipmapped:YES];
        d.usage=MTLTextureUsageShaderRead;d.storageMode=MTLStorageModeShared;
        auto t=[gpu newTextureWithDescriptor:d];check(t!=nil,"Paint allocation failed");
        vector<uint32_t> buf(size_t(x)*y);
        f.read((char*)buf.data(),buf.size()*4);
        [t replaceRegion:MTLRegionMake2D(0,0,x,y) mipmapLevel:0 withBytes:buf.data() bytesPerRow:x*4];
        [gen generateMipmapsForTexture:t];return t;
    }
    Texture projector(int number,id<MTLBlitCommandEncoder> gen,bool loadRange){
        char name[64];snprintf(name,sizeof(name),"assets/p%02d.proj",number);
        auto f=reader(name);
        int x=readValue<uint32_t>(f),y=readValue<uint32_t>(f);
        int dx=readValue<uint32_t>(f),dy=readValue<uint32_t>(f);
        auto t=pixels(f,x,y,gen);
        if(loadRange){
            gx=dx;gy=dy;
            auto d=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatR32Float width:gx height:gy mipmapped:NO];
            d.storageMode=MTLStorageModeShared;d.usage=MTLTextureUsageShaderRead;
            ranges=[gpu newTextureWithDescriptor:d];check(ranges!=nil,"Depth allocation failed");
            vector<float> zmap(gx*gy);
            f.read((char*)zmap.data(),zmap.size()*4);
            [ranges replaceRegion:MTLRegionMake2D(0,0,gx,gy) mipmapLevel:0 withBytes:zmap.data() bytesPerRow:gx*4];
        }
        return t;
    }
    id<MTLFunction> fn(NSString* name){
        auto f=[library newFunctionWithName:name];
        check(f!=nil,name.UTF8String);return f;
    }
    Pass pipeline(NSString* vert,NSString* frag) {
        NSError* error=nil;
        auto desc=[MTLRenderPipelineDescriptor new];
        desc.vertexFunction=fn(vert);
        desc.depthAttachmentPixelFormat=zfmt;
        if(frag){desc.fragmentFunction=fn(frag);desc.colorAttachments[0].pixelFormat=color;}
        auto p=[gpu newRenderPipelineStateWithDescriptor:desc error:&error];noerror(error);return p;
    }
    Kernel kernel(NSString* name) {
        NSError* error=nil;
        auto p=[gpu newComputePipelineStateWithFunction:fn(name) error:&error];noerror(error);return p;
    }
    void scene(Command cmd,Lens v,bool sun) {
        auto d=[MTLRenderPassDescriptor renderPassDescriptor];
        d.depthAttachment.texture=sun?shadow:depth;
        d.depthAttachment.loadAction=MTLLoadActionClear;
        d.depthAttachment.storeAction=MTLStoreActionStore;
        d.depthAttachment.clearDepth=0.;
        if(!sun){
            auto a=d.colorAttachments[0];a.texture=beauty;
            a.loadAction=MTLLoadActionClear;a.clearColor=MTLClearColorMake(0,0,0,0);
            a.storeAction=MTLStoreActionStore;
        }
        auto e=[cmd renderCommandEncoderWithDescriptor:d];
        [e setDepthStencilState:z];[e setCullMode:MTLCullModeNone];
        if(!sun){
            [e setRenderPipelineState:terrace];[e setVertexTexture:ranges atIndex:0];
            [e setFragmentTexture:shadow atIndex:1];
            for(int j=0;j<(pic==2?3:1);++j) {
                v.pass.w=j;
                [e setVertexBytes:&v length:sizeof(v) atIndex:0];
                [e setFragmentBytes:&v length:sizeof(v) atIndex:0];
                [e setFragmentTexture:(j?banks[j-1]:paint) atIndex:0];
                [e drawIndexedPrimitives:MTLPrimitiveTypeTriangle indexCount:triCount
                          indexType:MTLIndexTypeUInt32 indexBuffer:tessellation indexBufferOffset:0];
            }
        }
        if(plantCount && (sun || pic!=3)){
            v.pass.w=0;
            [e setRenderPipelineState:(sun?shadowPass:wood)];
            [e setVertexBuffer:plants offset:0 atIndex:1];
            [e setVertexBytes:&v length:sizeof(v) atIndex:0];
            if(!sun) [e setFragmentBytes:&v length:sizeof(v) atIndex:0];
            [e drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:plantCount];
        }
        [e endEncoding];
    }
    void dispatch(Command cmd,Kernel p,Lens &v,int width,int height,initializer_list<Texture> textures,bool output=false) {
        auto e=[cmd computeCommandEncoder];[e setComputePipelineState:p];
        [e setBytes:&v length:sizeof(v) atIndex:0];
        int i=0; for(auto t:textures){[e setTexture:t atIndex:i];++i;}
        if(output) [e setBuffer:out offset:0 atIndex:1];
        [e dispatchThreads:MTLSizeMake(width,height,1) threadsPerThreadgroup:MTLSizeMake(16,8,1)];
        [e endEncoding];
    }
    void render(ifstream& track,int n) {
        for(int i=0;i<n;i++) @autoreleasepool {
            auto v=readValue<Lens>(track);
            auto cmd=[queue commandBuffer];
            scene(cmd,v,true);
            scene(cmd,v,false);
            dispatch(cmd,optics,v,w,h,{beauty,depth,paint,altitude,sum,volume,(pic==2?banks[0]:paint)});
            if(i==n-1) {
                dispatch(cmd,glow,v,(w+3)/4,(h+3)/4,{sum,blur});
                dispatch(cmd,print,v,w,h,{sum,blur},true);
            }
            finish(cmd);
        }
        size_t bytes=size_t(w)*h*8;
        check(fwrite(out.contents,1,bytes,stdout)==bytes,"Short write to encoder");
    }
};
int main(int argc,char **argv) { @autoreleasepool {
    try {
        check(argc==7,"Usage: views PICTURE W H FRAMES SAMPLES LENS");
        int pic=stoi(argv[1]),w=stoi(argv[2]),h=stoi(argv[3]),count=stoi(argv[4]),samples=stoi(argv[5]);
        auto file=reader(argv[6]);
        Set studio(w,h,pic);
        auto start=chrono::steady_clock::now();
        for(int i=0;i<count;i++) @autoreleasepool {
            studio.render(file,samples);
            if(count>1&&((i+1)%48==0||i+1==count))
                cerr<<"frame "<<i+1<<": "<<chrono::duration<double>(chrono::steady_clock::now()-start).count()/(i+1)<<" s/frame\n";
        }
        return 0;
    } catch (const exception& e){cerr<<e.what()<<"\n";return 1;}
}}
