#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include "shared.h"
#include "shot.hpp"
#include "brush.hpp"
#include <iostream>
#include <fstream>
#include <vector>
#include <stdexcept>
#include <chrono>
#include <cstring>

using Texture=id<MTLTexture>;
using Buffer=id<MTLBuffer>;
using Command=id<MTLCommandBuffer>;
using Render=id<MTLRenderPipelineState>;
using Kernel=id<MTLComputePipelineState>;

static void require(bool success, const char *what){
    if(!success) throw std::runtime_error(what);
}
static void check(NSError *error){
    if(error) throw std::runtime_error(error.localizedDescription.UTF8String);
}
static void finish(Command cmd){
    [cmd commit]; [cmd waitUntilCompleted];
    check(cmd.error);
    require(cmd.status==MTLCommandBufferStatusCompleted,"Metal did not finish the frame");
}
struct Group {
    Buffer verts,indices,transforms,visibility;
    unsigned count,instances,vertices;
    bool waterfall;
};
static constexpr auto rgba=MTLPixelFormatRGBA16Float;
static constexpr auto depthFormat=MTLPixelFormatDepth32Float;
static constexpr uint32_t closeMap=8192, farMap=4096;

struct Studio {
    int w,h;
    id<MTLDevice> device;
    id<MTLLibrary> lib;
    id<MTLCommandQueue> queue;
    id<MTLDepthStencilState> zState,readOnlyZ;
    Render geometry,cascade,waterfall,reflectedFalls;
    Kernel medium,lightLeaks,finishColor,gatherSky;
    Texture depth,beauty,foam,refZ,reflection,nearShadow,farShadow,knife,volume,sum,glow,swatches,relief;
    Buffer pixels;
    std::vector<Group> groups;
    Studio(int width,int height):w(width),h(height){
        device=MTLCreateSystemDefaultDevice();
        require(device!=nil,"No native Metal device");
        std::cerr<<device.name.UTF8String<<"  "<<w<<" x "<<h<<"\n";
        queue=[device newCommandQueue];
        NSError *error=nil;
        NSURL *url=[NSURL fileURLWithPath:@"build/peaks.metallib"];
        lib=[device newLibraryWithURL:url error:&error];
        check(error);
        cascade=makePipeline(@"shadowVertex",nil,false);
        geometry=makePipeline(@"worldVertex",@"pigment",false);
        waterfall=makePipeline(@"worldVertex",@"silk",true,true);
        reflectedFalls=makePipeline(@"worldVertex",@"silk",true);
        gatherSky=makeKernel(@"gatherSky");
        medium=makeKernel(@"atmosphere");
        lightLeaks=makeKernel(@"halation");
        finishColor=makeKernel(@"grade");
        MTLDepthStencilDescriptor *zd=[MTLDepthStencilDescriptor new];
        zd.depthCompareFunction=MTLCompareFunctionGreater;
        zd.depthWriteEnabled=YES;
        zState=[device newDepthStencilStateWithDescriptor:zd];
        zd.depthWriteEnabled=NO;
        readOnlyZ=[device newDepthStencilStateWithDescriptor:zd];
        nearShadow=target(closeMap,closeMap,depthFormat);
        farShadow=target(farMap,farMap,depthFormat);
        depth=target(w,h,depthFormat);
        beauty=target(w,h,rgba);
        foam=target(w,h,rgba);
        refZ=target(w/2,h/2,depthFormat);
        reflection=target(w/2,h/2,rgba);
        sum=target(w,h,rgba,true);
        glow=target((w+3)/4,(h+3)/4,rgba,true);
        pixels=[device newBufferWithLength:size_t(w)*h*8 options:MTLResourceStorageModeShared];
        require(pixels!=nil,"Output allocation failed");
        load();
        textures();
    }
    id<MTLFunction> function(NSString *name){
        id<MTLFunction> fn=[lib newFunctionWithName:name];
        require(fn!=nil,name.UTF8String);
        return fn;
    }
    Render makePipeline(NSString *v,NSString *f,bool alpha,bool additive=false){
        MTLRenderPipelineDescriptor *desc=[MTLRenderPipelineDescriptor new];
        desc.vertexFunction=function(v);
        desc.depthAttachmentPixelFormat=depthFormat;
        if(f){
            desc.fragmentFunction=function(f);
            auto a=desc.colorAttachments[0];
            a.pixelFormat=rgba;
            if(alpha){
                a.blendingEnabled=YES;
                a.sourceRGBBlendFactor=MTLBlendFactorOne;
                a.destinationRGBBlendFactor=additive?MTLBlendFactorOne:MTLBlendFactorOneMinusSourceAlpha;
                a.sourceAlphaBlendFactor=MTLBlendFactorOne;
                a.destinationAlphaBlendFactor=additive?MTLBlendFactorOne:MTLBlendFactorOneMinusSourceAlpha;
            }
        }
        NSError *error=nil;
        Render state=[device newRenderPipelineStateWithDescriptor:desc error:&error];
        check(error); return state;
    }
    Kernel makeKernel(NSString *name){
        NSError *error=nil;
        auto k=[device newComputePipelineStateWithFunction:function(name) error:&error];
        check(error); return k;
    }
    Texture target(int x,int y,MTLPixelFormat fmt,bool writable=false){
        auto d=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:fmt width:x height:y mipmapped:NO];
        d.storageMode=MTLStorageModePrivate;
        d.usage=MTLTextureUsageShaderRead | (writable?MTLTextureUsageShaderWrite:MTLTextureUsageRenderTarget);
        auto t=[device newTextureWithDescriptor:d];
        require(t!=nil,"Render texture allocation failed");
        return t;
    }
    void load(){
        std::ifstream input("build/valley.bin",std::ios::binary);
        input.exceptions(std::ios::badbit|std::ios::failbit);
        uint32_t meta[2];
        input.read(reinterpret_cast<char *>(meta),8);
        require(!memcmp(meta,"MPK4",4),"Unrecognised valley mesh format");
        auto buffer=[&](size_t length){
            Buffer b=[device newBufferWithLength:length options:MTLResourceStorageModeShared];
            require(b!=nil,"Vertex buffer allocation failed");
            input.read((char*)b.contents,length);
            return b;
        };
        size_t triangles=0;
        for(unsigned i=0;i<meta[1];++i){
            uint32_t d[4];
            input.read(reinterpret_cast<char *>(d),16);
            Buffer sky=[device newBufferWithLength:size_t(d[0])*d[2]*8 options:MTLResourceStorageModePrivate];
            require(sky!=nil,"Sky visibility allocation failed");
            groups.push_back({buffer(size_t(d[0])*40),buffer(size_t(d[1])*4),buffer(size_t(d[2])*64),
                              sky,d[1],d[2],d[0],bool(d[3])});
            triangles+=size_t(d[1]/3)*d[2];
        }
        std::cerr<<groups.size()<<" mesh batches, "<<triangles<<" triangles\n";
    }
    void textures(){
        using namespace grain;
        auto d=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Unorm
                                                               width:B height:B mipmapped:YES];
        d.storageMode=MTLStorageModeShared;
        d.usage=MTLTextureUsageShaderRead;
        knife=[device newTextureWithDescriptor:d];
        auto g=[MTLTextureDescriptor new];
        g.textureType=MTLTextureType3D;
        g.pixelFormat=MTLPixelFormatRGBA8Unorm;
        g.width=N;g.height=N;g.depth=N;
        g.usage=MTLTextureUsageShaderRead;
        g.storageMode=MTLStorageModeShared;
        volume=[device newTextureWithDescriptor:g];
        require(knife!=nil&&volume!=nil,"Could not create material textures");
        auto strokes=grain::knife();
        auto clouds=grain::atmosphere();
        [knife replaceRegion:MTLRegionMake2D(0,0,B,B) mipmapLevel:0 withBytes:strokes.data() bytesPerRow:B*4];
        [volume replaceRegion:MTLRegionMake3D(0,0,0,N,N,N) mipmapLevel:0 slice:0
                    withBytes:clouds.data() bytesPerRow:N*4 bytesPerImage:N*N*4];
        auto sampleArray=[&](MTLPixelFormat fmt){
            auto desc=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:fmt width:1024 height:1024 mipmapped:YES];
            desc.textureType=MTLTextureType2DArray;
            desc.arrayLength=5;
            desc.storageMode=MTLStorageModeShared;
            desc.usage=MTLTextureUsageShaderRead;
            return [device newTextureWithDescriptor:desc];
        };
        swatches=sampleArray(MTLPixelFormatRGBA8Unorm_sRGB);
        relief=sampleArray(MTLPixelFormatRGBA8Unorm);
        require(swatches!=nil&&relief!=nil,"Material arrays not available");
        std::ifstream atlas("build/pigments.bin",std::ios::binary);
        atlas.exceptions(std::ios::badbit|std::ios::failbit);
        std::vector<uint8_t> data(1024*1024*4);
        for(int i=0;i<5;i++) for(Texture texture:{swatches,relief}){
            atlas.read((char*)data.data(),data.size());
            [texture replaceRegion:MTLRegionMake2D(0,0,1024,1024) mipmapLevel:0 slice:i withBytes:data.data()
                       bytesPerRow:1024*4 bytesPerImage:data.size()];
        }
        auto cmd=[queue commandBuffer];
        auto enc=[cmd blitCommandEncoder];
        [enc generateMipmapsForTexture:knife];
        [enc generateMipmapsForTexture:swatches];
        [enc generateMipmapsForTexture:relief];
        [enc endEncoding];
        finish(cmd);
    }
    void world(Command cmd,Frame f,Texture target,Texture z,bool shadow=false,bool translucent=false){
        MTLRenderPassDescriptor *pass=[MTLRenderPassDescriptor renderPassDescriptor];
        if(!shadow){
            auto col=pass.colorAttachments[0];
            col.texture=target;
            col.loadAction=MTLLoadActionClear;
            col.clearColor=MTLClearColorMake(0,0,0,0);
            col.storeAction=MTLStoreActionStore;
        }
        pass.depthAttachment.texture=z;
        pass.depthAttachment.clearDepth=0.;
        pass.depthAttachment.loadAction=translucent?MTLLoadActionLoad:MTLLoadActionClear;
        pass.depthAttachment.storeAction=MTLStoreActionStore;
        auto r=[cmd renderCommandEncoderWithDescriptor:pass];
        [r setDepthStencilState:zState];
        [r setCullMode:MTLCullModeNone];
        [r setVertexBytes:&f length:sizeof(f) atIndex:2];
        if(!shadow){
            [r setFragmentBytes:&f length:sizeof(f) atIndex:0];
            [r setFragmentTexture:nearShadow atIndex:0];
            [r setFragmentTexture:farShadow atIndex:1];
            [r setFragmentTexture:knife atIndex:2];
            [r setFragmentTexture:volume atIndex:3];
            [r setFragmentTexture:swatches atIndex:4];
            [r setFragmentTexture:relief atIndex:5];
        }
        bool mirror=f.flags.x>.5f;
        for(int layer=translucent?1:0;layer<(mirror||translucent?2:1);layer++){
            [r setDepthStencilState:layer?readOnlyZ:zState];
            [r setRenderPipelineState:shadow?cascade:(layer?(mirror?reflectedFalls:waterfall):geometry)];
            for(const auto &g:groups){
                if(g.waterfall!=bool(layer)) continue;
                [r setVertexBuffer:g.verts offset:0 atIndex:0];
                [r setVertexBuffer:g.transforms offset:0 atIndex:1];
                if(!shadow){
                    [r setVertexBuffer:g.visibility offset:0 atIndex:3];
                    [r setVertexBytes:&g.vertices length:sizeof(g.vertices) atIndex:4];
                }
                [r drawIndexedPrimitives:MTLPrimitiveTypeTriangle indexCount:g.count indexType:MTLIndexTypeUInt32
                            indexBuffer:g.indices indexBufferOffset:0 instanceCount:g.instances];
            }
        }
        [r endEncoding];
    }
    void shadows(){
        // Integrate static sky visibility on the actual instanced meshes. The same
        // per-vertex value is reused for every exposure, not filtered from the screen.
        constexpr int directions=24;
        for(int j=0;j<directions;j++) @autoreleasepool {
            auto cmd=[queue commandBuffer];
            auto sample=camera(0,w,h,0,0,1,0);
            float z=(j+.5f)/directions;
            float r=sqrtf(1.f-z*z),a=(j+.75f)*2.399963f;
            sample.light={r*cosf(a),r*sinf(a),z,0};
            sample.flags.y=1;
            sample.flags.w=float(j);
            world(cmd,sample,nil,nearShadow,true);
            sample.flags.y=2;
            world(cmd,sample,nil,farShadow,true);
            auto enc=[cmd computeCommandEncoder];
            [enc setComputePipelineState:gatherSky];
            [enc setBytes:&sample length:sizeof(sample) atIndex:0];
            [enc setTexture:nearShadow atIndex:0];
            [enc setTexture:farShadow atIndex:1];
            for(const auto &g:groups){
                if(g.waterfall) continue;
                [enc setBuffer:g.verts offset:0 atIndex:1];
                [enc setBuffer:g.transforms offset:0 atIndex:2];
                [enc setBuffer:g.visibility offset:0 atIndex:3];
                [enc setBytes:&g.vertices length:sizeof(g.vertices) atIndex:4];
                [enc dispatchThreads:MTLSizeMake(g.vertices,g.instances,1)
                 threadsPerThreadgroup:MTLSizeMake(128,1,1)];
            }
            [enc endEncoding];
            finish(cmd);
        }
        auto f=camera(0,w,h,0,0,1,0);
        auto cmd=[queue commandBuffer];
        f.flags.y=1; world(cmd,f,nil,nearShadow,true);
        f.flags.y=2; world(cmd,f,nil,farShadow,true);
        finish(cmd);
    }
    void dispatch(Command cmd,Kernel pipeline,Frame &f,int width,int height,
                  std::initializer_list<Texture> textures,bool output=false){
        auto e=[cmd computeCommandEncoder];
        [e setComputePipelineState:pipeline];
        [e setBytes:&f length:sizeof(f) atIndex:0];
        int i=0;
        for(Texture t:textures) [e setTexture:t atIndex:i++];
        if(output) [e setBuffer:pixels offset:0 atIndex:1];
        [e dispatchThreads:MTLSizeMake(width,height,1) threadsPerThreadgroup:MTLSizeMake(16,8,1)];
        [e endEncoding];
    }
    void render(int frame,int count){
        // The same stratified shutter pattern at every frame, including the still.
        for(int s=0;s<count;s++) @autoreleasepool {
            float j=(s+.5f)/count-.5f;
            int stride=count>8?7:count==8?3:count==4?3:1;
            float dx=j;
            float dy=((s*stride)%count+.5f)/count-.5f;
            if(count==16){
                int sx=s*5%16,sy=0;
                for(int b=0;b<4;b++) sy|=((s>>b)&1)<<(3-b);
                dx=(sx+.5f)/16.f-.5f;
                dy=(sy+.5f)/16.f-.5f;
            }
            if(count==4){
                dx=std::array<float,4>{-.375f,.125f,.375f,-.125f}[s];
                dy=std::array<float,4>{-.125f,-.375f,.125f,.375f}[s];
            }
            // 172.8 degree shutter; the cut always lies between exposures.
            double t=(frame+.5+j*.48)/24.;
            auto f=camera(t,w,h,dx,dy,count,s);
            auto cmd=[queue commandBuffer];
            f.flags.x=1;
            world(cmd,f,reflection,refZ);
            f.flags.x=0;
            world(cmd,f,beauty,depth);
            world(cmd,f,foam,depth,false,true);
            dispatch(cmd,medium,f,w,h,{beauty,depth,reflection,nearShadow,farShadow,volume,knife,sum,foam});
            if(s==count-1){
                dispatch(cmd,lightLeaks,f,(w+3)/4,(h+3)/4,{sum,glow});
                dispatch(cmd,finishColor,f,w,h,{sum,glow},true);
            }
            finish(cmd);
        }
        size_t bytes=size_t(w)*h*8;
        require(fwrite(pixels.contents,1,bytes,stdout)==bytes,"Incomplete frame write");
    }
};

int main(int argc,char **argv) { @autoreleasepool {
    try {
        require(argc==6,"usage: build/peaks WIDTH HEIGHT FIRST COUNT SAMPLES > file.rgba64le");
        int w=std::stoi(argv[1]),h=std::stoi(argv[2]),start=std::stoi(argv[3]),
            frames=std::stoi(argv[4]),samples=std::stoi(argv[5]);
        require(w>1&&h>1&&start>=0&&frames>0&&start+frames<=903&&samples>0,"Invalid dimensions or time");
        Studio s(w,h);
        s.shadows();
        using Clock=std::chrono::steady_clock;
        auto t0=Clock::now();
        for(int i=0;i<frames;i++) @autoreleasepool {
            s.render(start+i,samples);
            if(i==0 || (i+1)%24==0 || i==frames-1){
                std::cerr<<"Frame "<<start+i<<", "<<std::chrono::duration<double>(Clock::now()-t0).count()/(i+1)
                         <<" s/frame\n";
            }
        }
        return 0;
    } catch(const std::exception& e){
        std::cerr<<e.what()<<"\n";
        return 1;
    }
}}
