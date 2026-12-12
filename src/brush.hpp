#pragma once
#include <vector>
#include <cmath>
#include <cstdint>
#include <algorithm>
#include <array>
#include <random>

// Each stamp carries a single load of pigment. High pressure at the head,
// dry runaway bristles at the foot. Repeat in a rock's material coordinates.
namespace grain {
constexpr int B=2048, N=128;
inline uint32_t hash32(uint32_t z){
    z^=z>>16; z*=0x7feb352dU; z^=z>>15; z*=0x846ca68bU; z^=z>>16; return z;
}
inline float unit(uint32_t x){return float(hash32(x)>>8)*(1.f/16777216.f);}
inline float sat(float x){return std::clamp(x,0.f,1.f);}
inline uint8_t encode(float x){return uint8_t(255*sat(x)+.5f);}
inline std::vector<uint8_t> knife(){
    constexpr int mask=B-1;
    struct Pixel {float v=.5f,c=.5f,h=0.f;};
    std::vector<Pixel> layer(B*B);
    auto at=[&](int x,int y)->Pixel&{return layer[(x&mask)+B*(y&mask)];};
    uint32_t state=42617;
    auto r=[&](){return unit(++state);};
    for(int pass=0;pass<4;pass++){
        int count=std::array<int,4>{1950,5200,16300,41100}[pass];
        for(int j=0;j<count;j++){
            int cx=int(B*r()),cy=int(B*r());
            float rad=std::array<float,4>{29.f,13.f,5.6f,2.4f}[pass]*(.42f+r());
            float len=rad*(1.7f+4.2f*r());
            float angle=(r()-.5f)*.94f+(r()<.082f?1.23f:0);
            float ca=cosf(angle),sa=sinf(angle);
            int hx=int(std::abs(rad*ca)+std::abs(len*sa)+rad*.54f+1);
            int hy=int(std::abs(rad*sa)+std::abs(len*ca)+rad*.54f+1);
            float v=r(),c=r(),bend=(r()-.5f)*.93f;
            float tilt=r()-.5f, bristles=r()*29+12;
            float pressure=(.57f+.43f*r())*(1.f-.163f*pass);
            float dry=r()*.83f;
            uint32_t comb=hash32(++state);
            for(int y=-hy;y<=hy;y++) for(int x=-hx;x<=hx;x++){
                float t=(y*ca-x*sa)/len;
                if(std::abs(t)>1.16f) continue;
                float s=(x*ca+y*sa)/rad+bend*(t*t-.42f);
                if(std::abs(s)>1.16f) continue;
                float fibre=unit(comb+int((s+2.f)*bristles*1.34f));
                float streak=sinf((s*bristles+fibre*.44f)*3.14159265f+.35f*t);
                float taper=.94f+.089f*t-.12f*t*t+.024f*sinf(t*8.f+tilt);
                float head=.93f-.23f*s*s+tilt*s*.18f+.124f*(fibre-.4f);
                float tail=-.92f+.24f*s*s+.19f*dry*(1.f-fibre);
                float e=std::min(taper-std::abs(s),std::min(head-t,t-tail));
                if(e<-.03f) continue;
                float a=sat((e+.03f)*rad*1.56f);
                float grab=sat(.81f+fibre*.38f-dry*.31f*(1-t));
                float broken=unit(comb+uint32_t(x*10773+y*931));
                a*=grab*sat((.27f+.74f*fibre+broken*.66f-.28f*dry)*2.f);
                float ridge=std::exp(-45.f*e*e);
                float height=(.39f+.065f*streak+.115f*t+.097f*fibre+.43f*ridge+.083f*broken)*pressure;
                Pixel& p=at(cx+x,cy+y);
                p.v+=a*pressure*(v+.057f*streak+.16f*ridge+.035f*broken-p.v);
                p.c+=a*pressure*(c-p.c);
                p.h=p.h*(1.f-a*.73f)+height*a;
            }
        }
    }
    std::vector<uint8_t> out(B*B*4);
    for(int y=0;y<B;y++)for(int x=0;x<B;x++){
        auto &p=at(x,y); int j=4*(y*B+x);
        out[j]=encode(p.v); out[j+1]=encode(p.c);
        out[j+2]=encode(.5f+1.88f*(at(x-1,y).h-at(x+1,y).h));
        out[j+3]=encode(.5f+1.88f*(at(x,y-1).h-at(x,y+1).h));
    }
    return out;
}
inline std::vector<uint8_t> atmosphere(){
    std::vector<uint8_t> data(N*N*N*4);
    auto lattice=[](int x,int y,int z,int n,int seed){
        return unit(uint32_t(((z&(n-1))*n+(y&(n-1)))*n+(x&(n-1)))+uint32_t(seed)*332377u);
    };
    auto field=[&](float x,float y,float z,int n,int seed){
        x*=n; y*=n; z*=n;
        int i=int(x),j=int(y),k=int(z);
        auto fade=[](float q){return q*q*(3.f-2.f*q);};
        float a=fade(x-i),b=fade(y-j),c=fade(z-k);
        float h=0;
        for(int dz=0;dz<=1;dz++)for(int dy=0;dy<=1;dy++)for(int dx=0;dx<=1;dx++)
            h+=lattice(i+dx,j+dy,k+dz,n,seed)*(dx?a:1-a)*(dy?b:1-b)*(dz?c:1-c);
        return h;
    };
    for(int z=0;z<N;z++)for(int y=0;y<N;y++)for(int x=0;x<N;x++){
        int i=(z*N*N+y*N+x)*4;
        float u=float(x)/N,v=float(y)/N,w=float(z)/N,f=0,m=0;
        for(int n=4;n<=128;n*=2){
            float g=field(u,v,w,n,n);
            f+=g*(2.05f/n); m+=std::abs(2.f*g-1.f)*(2.05f/n);
        }
        data[i]=encode(f);
        data[i+1]=encode(field(u,v,w,16,135));
        data[i+2]=encode(m);
        data[i+3]=encode(unit(i+111));
    }
    return data;
}
}
