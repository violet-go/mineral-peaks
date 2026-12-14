#pragma once
#ifdef __METAL_VERSION__
#include <metal_stdlib>
using namespace metal;
#else
#include <simd/simd.h>
using float4=simd_float4;
#endif
struct Lens {
    float4 eye;      // projector units; seconds from the start of the film
    float4 right;    // the last component is focal length in gate widths
    float4 front;    // last component is principal point in gate widths
    float4 up;
    float4 pixel;    // offset and raster size
    float4 pass;     // picture, exposure sample, sample count, mesh layer
};
