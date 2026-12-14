// Studio fields and passes for the cascade. All positions are in the Blender
// scene's metre space, with the same lens, depth buffer and shutter as the rock.
struct Parcel {float4 origin, launch, body, surface;};
std::vector<Parcel> trajectories;
std::vector<Parcel> live;
Buffer active, massGrid, shaded;
Texture liquid;
Kernel inject, resolveVolume, illuminate;
Render plumes;
Render flowing;
Texture glaze,western;
Buffer skinVertices,skinIndices;
uint32_t skinCount=0;
void interfaceFrame(int frame){
    auto dir=std::getenv("WATER_SKIN");
    std::string root=dir?dir:"../water/surface";
    auto filename=root+"/skin-"+std::to_string(frame)+".bin";
    std::ifstream file(filename,std::ios::binary);
    if(!file) throw std::runtime_error("No reconstructed skin for "+filename);
    file.exceptions(std::ios::badbit|std::ios::failbit);
    uint32_t meta[2];file.read((char*)meta,8);
    auto read=[&](Buffer buf,size_t length) {
        if(!buf||buf.length<length)buf=[device newBufferWithLength:length+65536 options:MTLResourceStorageModeShared];
        require(buf!=nil,"No memory for fluid surface");
        file.read((char*)buf.contents,length);
        return buf;
    };
    skinVertices=read(skinVertices,size_t(meta[0])*40);
    skinIndices=read(skinIndices,size_t(meta[1])*4);
    skinCount=meta[1];
}
static constexpr unsigned cellsX=224,cellsY=208,cellsZ=592;
void spillway(){
    auto path=std::getenv("WATER_PATHS");
    std::ifstream stream(path?path:"../water/paths.bin",std::ios::binary);
    stream.exceptions(std::ios::badbit|std::ios::failbit);
    uint32_t hdr[2];stream.read((char*)hdr,8);
    require(!memcmp(hdr,"FALL",4)&&hdr[1]>0,"No water trajectories");
    trajectories.resize(hdr[1]);
    stream.read((char*)trajectories.data(),sizeof(Parcel)*trajectories.size());
    auto d=[MTLTextureDescriptor new];
    d.textureType=MTLTextureType3D;
    d.pixelFormat=MTLPixelFormatRGBA16Float;
    d.width=cellsX;d.height=cellsY;d.depth=cellsZ;
    d.usage=MTLTextureUsageShaderRead|MTLTextureUsageShaderWrite;
    d.storageMode=MTLStorageModePrivate;
    liquid=[device newTextureWithDescriptor:d];
    massGrid=[device newBufferWithLength:size_t(cellsX)*cellsY*cellsZ*16 options:MTLResourceStorageModePrivate];
    require(massGrid!=nil&&liquid!=nil,"Failed water mass allocation");
    inject=makeKernel(@"deposit");
    resolveVolume=makeKernel(@"concentration");
    illuminate=makeKernel(@"scatterLight");
    plumes=makePipeline(@"aerosol",@"scatterInk",true,true);
    flowing=makePipeline(@"interfaceVertex",@"surfaceLight",true,true);
    glaze=target(w,h,rgba,false);
    // One local light-space depth pass for the raking bounce through the west gap.
    western=target(4096,4096,depthFormat);
    auto frame=camera(72.,w,h,0,0,1,0);
    frame.light=simd_make_float4(simd_normalize(float3{-.82f,.35f,.453f}),1.);
    frame.nearLight={48.f,298.f,106.f,158.f};
    frame.flags.y=1;
    auto dusk=[queue commandBuffer];
    world(dusk,frame,nil,western,true);
    finish(dusk);
    std::cerr<<trajectories.size()<<" arcs in cascade\n";
}
void activeWindow(int frame){
    interfaceFrame(frame);
    float t=(frame+.5f)/24.f;
    live.clear();
    auto begin=std::lower_bound(trajectories.begin(),trajectories.end(),t-6.55f,
       [](const Parcel& p,float time){return p.origin.w<time;});
    for(auto p=begin;p!=trajectories.end()&&p->origin.w<t+.012f;++p){
        if(p->origin.w+p->launch.w>t-.012f)live.push_back(*p);
    }
    require(!live.empty(),"Camera time outside the cascade cache");
    size_t bytes=live.size()*sizeof(Parcel);
    if(!active||active.length<bytes){
        size_t size=(live.size()+32768)*sizeof(Parcel);
        active=[device newBufferWithLength:size options:MTLResourceStorageModeShared];
        shaded=[device newBufferWithLength:size options:MTLResourceStorageModePrivate];
        require(active&&shaded,"Failed water parcel allocation");
    }
    memcpy(active.contents,live.data(),bytes);
    auto f=camera(t,w,h,0,0,1,0);
    auto cmd=[queue commandBuffer];
    auto clear=[cmd blitCommandEncoder];
    [clear fillBuffer:massGrid range:NSMakeRange(0,massGrid.length) value:0];
    [clear endEncoding];
    auto e=[cmd computeCommandEncoder];
    [e setComputePipelineState:inject];
    [e setBuffer:active offset:0 atIndex:0];
    [e setBuffer:massGrid offset:0 atIndex:1];
    [e setBytes:&f length:sizeof(f) atIndex:2];
    [e dispatchThreads:MTLSizeMake(live.size(),1,1) threadsPerThreadgroup:MTLSizeMake(128,1,1)];
    [e endEncoding];
    e=[cmd computeCommandEncoder];
    [e setComputePipelineState:resolveVolume];
    [e setBuffer:massGrid offset:0 atIndex:0];
    [e setTexture:liquid atIndex:0];
    [e dispatchThreads:MTLSizeMake(cellsX,cellsY,cellsZ) threadsPerThreadgroup:MTLSizeMake(8,4,4)];
    [e endEncoding];
    e=[cmd computeCommandEncoder];
    [e setComputePipelineState:illuminate];
    [e setBuffer:active offset:0 atIndex:0];
    [e setBuffer:shaded offset:0 atIndex:1];
    [e setBytes:&f length:sizeof(f) atIndex:2];
    [e setTexture:liquid atIndex:0];[e setTexture:nearShadow atIndex:1];
    [e setTexture:farShadow atIndex:2];[e setTexture:volume atIndex:3];
    [e setTexture:western atIndex:4];
    [e dispatchThreads:MTLSizeMake(live.size(),1,1) threadsPerThreadgroup:MTLSizeMake(128,1,1)];
    [e endEncoding];finish(cmd);
}
void airborne(Command cmd,Frame f){
    auto pass=[MTLRenderPassDescriptor renderPassDescriptor];
    auto col=pass.colorAttachments[0];
    col.texture=foam;
    col.loadAction=MTLLoadActionClear;
    col.storeAction=MTLStoreActionStore;
    col.clearColor=MTLClearColorMake(0,0,0,0);
    pass.depthAttachment.texture=depth;
    pass.depthAttachment.loadAction=MTLLoadActionLoad;
    pass.depthAttachment.storeAction=MTLStoreActionStore;
    auto r=[cmd renderCommandEncoderWithDescriptor:pass];
    [r setDepthStencilState:readOnlyZ];
    [r setCullMode:MTLCullModeNone];
    [r setRenderPipelineState:plumes];
    [r setVertexBuffer:shaded offset:0 atIndex:0];
    [r setVertexBytes:&f length:sizeof(f) atIndex:1];
    // Adjacent samples of the shutter move through the same illuminated field.
    [r drawPrimitives:MTLPrimitiveTypeTriangleStrip vertexStart:0 vertexCount:4 instanceCount:live.size()*8];
    [r endEncoding];
    pass.colorAttachments[0].texture=glaze;
    r=[cmd renderCommandEncoderWithDescriptor:pass];
    [r setDepthStencilState:readOnlyZ];
    [r setCullMode:MTLCullModeNone];
    [r setRenderPipelineState:flowing];
    [r setVertexBuffer:skinVertices offset:0 atIndex:0];
    [r setVertexBytes:&f length:sizeof(f) atIndex:1];
    [r setFragmentBytes:&f length:sizeof(f) atIndex:0];
    [r setFragmentTexture:beauty atIndex:0];
    [r setFragmentTexture:nearShadow atIndex:1];
    [r setFragmentTexture:farShadow atIndex:2];
    [r setFragmentTexture:volume atIndex:3];
    [r setFragmentTexture:western atIndex:4];
    [r drawIndexedPrimitives:MTLPrimitiveTypeTriangle indexCount:skinCount indexType:MTLIndexTypeUInt32
                 indexBuffer:skinIndices indexBufferOffset:0];
    [r endEncoding];
}
