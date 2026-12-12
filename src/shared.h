#pragma once
#ifdef __METAL_VERSION__
#include <metal_stdlib>
using namespace metal;
#else
#include <simd/simd.h>
using float4=simd_float4;
using float3=simd_float3;
using float2=simd_float2;
#endif

// Angles are radians and distances are metres. The principal point is in reference units.
struct Frame {
    float4 eyeTime;
    float4 rightF;
    float4 forwardH;
    float4 upExposure;
    float4 offsetSize;
    float4 light;
    float4 lamp;
    float4 fog;
    float4 flags; // mirror, shadow pass, weight, accumulated sample index
    float4 nearLight;
    float4 farLight;
};
