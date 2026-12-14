// The spillway is a measured section of the FLIP solution. After separation,
// integrate parcels in gravity/drag until the actual eroded bed intercepts them.
// The split into spray, carried liquid and slower airborne mist happens there.
#include <simd/simd.h>
#include <algorithm>
#include <cmath>
#include <fstream>
#include <filesystem>
#include <iostream>
#include <vector>
#include <random>
#include <array>
#include <cstring>
#include <stdexcept>
using V=simd_float3;
using F=simd_float4;
using namespace std;
struct Source {F p,velocity;};
struct Packet {
    F origin,launch;      // xyz, birth ; velocity, duration
    F body;               // optical mass, seed, kind, rate of drag
    F surface;            // local tangent, free surface age
};
static_assert(sizeof(Packet)==64);
static float bed[689][385];
static mt19937 rng(0x37AC4u);
static float u(){return float(rng()>>8)*(1.f/16777216.f);}
static float rand11(){return 2*u()-1;}
static float gauss(){return (rand11()+rand11()+rand11())*.82f;}
static float height(float x,float y) {
    float r=clamp((x-22)*8,0.f,383.9998f),s=clamp((y-246)*8,0.f,687.9998f);
    int i=int(r),j=int(s);
    return max(0.f,lerp(lerp(bed[j][i],bed[j][i+1],r-i),lerp(bed[j+1][i],bed[j+1][i+1],r-i),s-j));
}
static V normal(V p){
    float r=.235;
    V n={height(p.x-r,p.y)-height(p.x+r,p.y),height(p.x,p.y-r)-height(p.x,p.y+r),2*r};
    return simd_normalize(n);
}
static vector<Packet> packets;
static array<size_t,6> tally{};
static array<double,6> lit{};
static int shelf[3]{};
static double secondsSum[3]{};
static int stuck=0;
static V travel(V p,V v,float drag,float t){
    if(drag<.0001f)return p+t*v+V{0,0,-4.905f*t*t};
    float d=-expm1f(-drag*t)/drag;
    return p+d*v+V{0,0,-9.81f*(t-d)/drag};
}
static V velocity(V v,float drag,float t){
    float f=expf(-drag*t);
    return v*f+V{0,0,-9.81f*(1-f)/drag};
}
static float clearance(V p){return p.z-height(p.x,p.y);}
struct Impact { float life; V p,v; bool hit; };
static Impact arc(V p,V v,float drag,float maxAge) {
    float t0=0;
    for(float t=.016f;t<=maxAge+.071f;t+=clamp(.47f/max(6.f,abs(v.z)+t*9.8f),.011f,.062f)){
        float now=min(t,maxAge);
        V q=travel(p,v,drag,now);
        if(clearance(q)<0){
            float a=t0,b=now;
            for(int k=0;k<10;k++){
                float m=.5f*(a+b);
                if(clearance(travel(p,v,drag,m))<=0)b=m; else a=m;
            }
            return {a,travel(p,v,drag,a),velocity(v,drag,a),true};
        }
        if(now>=maxAge)break;
        t0=now;
    }
    return {maxAge,travel(p,v,drag,maxAge),velocity(v,drag,maxAge),false};
}
static void add(V p,V v,float born,float life,float weight,float kind,float drag,V dir,float cum){
    if(life<.012f||weight<.003f)return;
    packets.push_back({simd_make_float4(p,born),simd_make_float4(v,life),
         {weight,u(),kind,drag},simd_make_float4(dir,cum)});
    tally[size_t(kind)]++;
    lit[size_t(kind)]+=life;
}
static void trace(V p,V v,float born,float mass,float air){
    if(clearance(p)<.03f)p.z=height(p.x,p.y)+.047f;
    float cum=.63;
    for(int k=0;k<10&&mass>.034f;++k){
        float drag=k==0?.021f+.015f*air:.062f;
        auto [life,hit,in,land]=arc(p,v,drag,6.45f);
        V lateral=simd_normalize(V{-v.y,v.x,0});
        add(p,v,born,life,mass,k==0?0.f:1.f,drag,lateral,cum);
        if(life>.54f){
            // Wind lifts a small fraction from the margin of the sheet before impact.
            float age=life*(.19+.74*u());
            V pos=travel(p,v,drag,age);
            V q=velocity(v,drag,age)*(.9f+.081f*rand11())+V{1.27f*gauss(),-.79f+.73f*gauss(),.62f*gauss()};
            float resistance=.19+.57*u();
            auto detached=arc(pos,q,resistance,min(2.14f,life-age+.27f));
            add(pos,q,born+age,detached.life,mass*(.07+.16*u()),4,resistance,lateral,cum+age);
        }
        if(!land||hit.y<247||hit.x<22||hit.x>70||born>92.)break;
        float speed=simd_length(in);
        V n=normal(hit);
        float incident=max(0.f,-simd_dot(n,in));
        bool pool=hit.z<.24f;
        if(incident>3.2f||life>.67f||pool){
            int zone=hit.z>65?0:hit.z>14?1:2;
            shelf[zone]++; secondsSum[zone]+=hit.z;
            float kick=clamp(.358f*incident+.108f*speed,2.f,13.8f);
            int count=incident>13?3:1;
            for(int i=0;i<count;++i){
                float ang=6.2831853f*u();
                V outward=simd_normalize(V{cosf(ang),sinf(ang)-.55f,.24f+1.03f*u()}+n*(.33f+.57f*u()));
                V shot=outward*(kick*(.27f+.7f*u()))+V{.17f*in.x,.17f*in.y,.13f};
                V q=hit+n*.048f+V{0,0,.036};
                float resistance=.417f+.74f*u();
                auto rebound=arc(q,shot,resistance,1.8f);
                add(q,shot,born+life,rebound.life,mass*min(1.f,speed*.041f)*(.48f+.46f*u()),2,
                    resistance,outward,0);
            }
            if(u()<.36f && speed>6.f){
                V q=hit+n*.11f+V{0,0,.095};
                V breeze=V{-1.8f+1.5f*gauss(),-1.96f-.95f*gauss(),1.38f+.83f*gauss()}+n*1.1f;
                add(q,breeze,born+life,1.3f+u()*2.35f,mass*min(1.f,speed*.042f),3,1.76,n,0);
            }
        }
        if(pool)break;
        // The dense portion spreads across the shelf and leaves it at its
        // local tangent. Small repeated contacts stay attached rather than
        // being kicked up into a new fountain.
        float dragAcross=clamp(.185f*speed+.36f*abs(in.y),3.9f,9.9f);
        V along=in-n*min(0.f,simd_dot(in,n));
        float dx=clamp(-.82f+.34f*along.x+.55f*gauss(),-4.5f,3.64f);
        float rise=clamp(.078f*incident+.592f*gauss(),.19f,3.86f);
        v=V{dx,-dragAcross,rise};
        if(life<.105f){
            V downstream=V{.28f*dx,-1.f,0.f};
            downstream=downstream-n*min(0.f,simd_dot(downstream,n));
            float length=simd_length(downstream);
            v=downstream*(dragAcross/max(.28f,length))+.38f*n;
            if(k>=7)stuck++;
        }
        p=hit+n*.042f+V{0,-.033,.049};
        p.z=max(p.z,height(p.x,p.y)+.018f);
        born+=life;cum+=life;
        mass*=clamp(.97f-.0061f*incident,.69f,.99f);
    }
}
static ifstream file(const char* path){
    ifstream in(path,ios::binary);in.exceptions(ios::badbit|ios::failbit);return in;
}
int main(int argc,char**argv) {
    try{
        if(argc!=7)throw runtime_error("current BED SECTION OUT FIRST_FRAME LAST_FRAME TIME_OFFSET");
        auto terrain=file(argv[1]);terrain.read((char*)bed,sizeof(bed));
        int first=stoi(argv[4]),last=stoi(argv[5]),offset=stoi(argv[6]);
        float begin=(first-1+offset)/24.f,end=(last+offset)/24.f;
        for(int frame=first;frame<=last;frame++){
            char name[32];snprintf(name,sizeof(name),"%04d.flux",frame);
            string key=(filesystem::path(argv[2])/name).string();
            auto bytes=filesystem::file_size(key);
            if(!bytes || bytes%sizeof(Source))throw runtime_error(key);
            vector<Source> discharge(bytes/sizeof(Source));
            auto stream=file(key.c_str());stream.read((char*)discharge.data(),bytes);
            for(auto &parcel:discharge){
                float t=(frame-1+offset)/24.f+parcel.p.w;
                V p=parcel.p.xyz,v=parcel.velocity.xyz;
                float x=p.x;
                if(clearance(p)<-.38f)continue;
                float neck=sin(.864f*x-1.84f*t+.36f*sin(4.8f*t+.74f*x));
                float curl=.41f*sin(2.46f*x+2.97f*t)+.37f*sin(5.3f*x-6.2f*t+sin(13.f*t))+
                             .21f*sin(11.63f*x+7.08f*t)+.22f*sin(4.72f*t+1.2f*x);
                float weight=clamp(.53f+.74f*curl+.22f*neck,.04f,1.06f);
                float shear=clamp((abs(v.x)+.32f*abs(v.y))*.42f,.12f,2.7f);
                trace(p,v,t,weight,shear);
            }
        }
        sort(packets.begin(),packets.end(),[](auto &a,auto &b){return a.origin.w<b.origin.w;});
        uint32_t top=packets.size();
        ofstream out(argv[3],ios::binary);out.exceptions(ios::badbit|ios::failbit);
        out.write("FALL",4);out.write((char*)&top,4);
        out.write((char*)packets.data(),sizeof(Packet)*top);
        for(int i=0;i<5;++i)
            cout<<"family "<<i<<" paths "<<tally[i]<<" mean active "<<lit[i]/(end-begin)<<"\n";
        for(int i=0;i<3;++i)
            cout<<"contact zone "<<i<<" hits "<<shelf[i]<<" mean elevation "<<secondsSum[i]/max(1,shelf[i])<<" m\n";
        cout<<"short repeats "<<stuck<<", total "<<top<<"\n";
    }catch(exception &e){cerr<<e.what()<<"\n";return 1;}
}
