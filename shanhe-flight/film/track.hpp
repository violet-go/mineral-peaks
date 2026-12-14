#pragma once
#include "shared.h"
#include <cmath>
#include <cstdio>
#include <array>
#include <stdexcept>

using Pose=std::array<float,8>;
static std::array<Pose,4321> path;
inline void loadTrack(){
    FILE* file=fopen("build/path.bin","rb");
    if(!file) throw std::runtime_error("Missing valley track");
    auto n=fread(path.data(),sizeof(Pose),path.size(),file);
    fclose(file);
    if(n!=path.size()) throw std::runtime_error("Incomplete valley track");
}
inline Frame camera(double seconds,int w,int h,float dx,float dy,int n,int s){
    const int k=std::min(4319,int(seconds*24.));
    float f=float(seconds*24.-k);
    Pose a{};
    for(size_t i=0;i<a.size();++i) a[i]=path[k][i]+f*(path[k+1][i]-path[k][i]);
    const float yaw=a[3],pitch=a[4],bank=a[7];
    float3 front={sinf(yaw)*cosf(pitch),cosf(yaw)*cosf(pitch),sinf(pitch)};
    float3 level={cosf(yaw),-sinf(yaw),0};
    float3 right=level*cosf(bank)+simd_cross(level,front)*sinf(bank);
    float3 up=simd_cross(right,front);
    const float t=float(seconds);
    float opening=simd_smoothstep(27.f,55.f,t);
    float crest=simd_smoothstep(76.f,90.f,t);
    float sunlight=.16f+.55f*opening+.29f*crest;
    float3 axis=simd_normalize(float3{-.615f,.739f,.276f});
    float3 sun=simd_normalize(float3{-.616f,1.f,.10f+.014f*sunlight});
    float exposure=.934f+.084f*opening+.16f*crest+.012f*sinf(t*.37f);
    return {{a[0],a[1],a[2],t},simd_make_float4(right,a[5]*2560),
            simd_make_float4(front,a[6]*2560),simd_make_float4(up,exposure),
            {dx,dy,float(w),float(h)},simd_make_float4(axis,.77f+sunlight*.23f),
            simd_make_float4(sun,sunlight),{.00074f,.022f,.014f,.019f},
            {0.f,0.f,1.f/n,float(s)},{8,214,84,468},{-51,530,98,2280}};
}
