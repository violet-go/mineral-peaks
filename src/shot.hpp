#pragma once
#include "shared.h"
#include <array>
#include <algorithm>
#include <cmath>
#include <numbers>

struct Key {
    double t;
    float3 eye;
    float yaw; // heading to the right of +Y
    float pitch; // elevation
    float focal;
    float horizon;
};

static constexpr std::array<Key,12> track{{
   { 0.00, {-59, 198, 12.8f}, -13.5, -9.8, 2210, 526 },
   { 4.68, {-68, 217, 20}, -10.5, -5.8, 2160, 480 },
   { 8.80, {-73, 237, 37}, -9.5, -2.1, 2140, 450 },
   {311./24., {-75, 253, 57}, -15.5, .3, 2110, 427 },
   {311./24., {9, 166, 73}, 20.2, 8.9, 2190, 510 },
   {17.02, {21, 150, 81}, 9.2, 5.4, 2120, 456 },
   {20.18, {30, 128, 91},  3.5, 1.7, 2080, 426 },
   {23.96, {29, 87, 103},  1.5, 0.3, 1960, 362 },
   {26.38, {18, 47, 109.4f},  0.1, 0, 1840, 349 },
   {29.78, {3, 10, 113}, 0, 0, 1740, 332 },
   {31.44, {0, 0, 114}, 0, 0, 1730, 330 },
   {37.625, {-8,-16,116.1f}, -1.2, 0, 1730, 329 },
}};

inline float hermite(float a,float b,float da,float db,float u){
    float u2=u*u,u3=u*u2;
    return (2*u3-3*u2+1)*a+(-2*u3+3*u2)*b+(u3-2*u2+u)*da+(u3-u2)*db;
}
inline Key position(double t) {
    size_t l=0;
    while(l+2<track.size()&&t>=track[l+1].t) l++;
    auto &a=track[l],&b=track[l+1];
    auto &p=track[(l>0&&track[l-1].t<a.t)?l-1:l];
    auto &q=track[(l+2<track.size()&&track[l+2].t>b.t)?l+2:l+1];
    float d=b.t-a.t;
    float u=std::clamp(float((t-a.t)/d),0.f,1.f);
    auto arc=[&](auto f){
        float s0=(f(b)-f(p))*d/(b.t-p.t),s1=(f(q)-f(a))*d/(q.t-a.t);
        if(l==0) s0*=.61;
        if(l+2==track.size()) s1*=.28f;
        return hermite(f(a),f(b),s0,s1,u);
    };
    Key k{};
    k.t=t;
    for(int i=0;i<3;i++) k.eye[i]=arc([i](const Key& v){return v.eye[i];});
    k.yaw=arc([](const Key& v){return v.yaw;});
    k.pitch=arc([](const Key& v){return v.pitch;});
    k.focal=arc([](const Key& v){return v.focal;});
    k.horizon=arc([](const Key& v){return v.horizon;});
    return k;
}
inline Frame camera(double t,int w,int h,float dx,float dy,int count,int sample){
    Key k=position(t);
    float yaw=k.yaw*std::numbers::pi_v<float>/180, pitch=k.pitch*std::numbers::pi_v<float>/180;
    float3 f={sinf(yaw)*cosf(pitch),cosf(yaw)*cosf(pitch),sinf(pitch)};
    float3 r={cosf(yaw),-sinf(yaw),0};
    float3 up=simd_cross(r,f);
    float sunBreak=simd_smoothstep(17.0f,28.85f,float(t));
    float3 axis=simd_normalize(float3{-.615f,.739f,.276f});
    // A broad warm key grazing the cliffs and the lower, visible solar disc in the haze.
    float3 sun=simd_normalize(float3{-.616f,1.f,.100f+.014f*sunBreak});
    float exposure=.975f+.06f*sunBreak+.014f*sinf(float(t)*.3f);
    return {
        simd_make_float4(k.eye,float(t)),simd_make_float4(r,k.focal),
        simd_make_float4(f,k.horizon),simd_make_float4(up,exposure),
        {dx,dy,float(w),float(h)},simd_make_float4(axis,.77f+sunBreak*.23f),
        simd_make_float4(sun,sunBreak),{.00074f,.022f,.014f,.019f},
        {0.f,0.f,1.f/count,float(sample)},
        {8,214,84,468}, {-51,530,98,2280}
    };
}
