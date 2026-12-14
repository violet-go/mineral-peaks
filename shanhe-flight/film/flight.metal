#include "flight.h"
constant float scope=2.35;
constant float nearZ=.002;
constexpr sampler film(coord::normalized,address::clamp_to_edge,filter::linear,mip_filter::linear,max_anisotropy(4));
constexpr sampler border(coord::normalized,address::clamp_to_edge,filter::linear);
constexpr sampler wrapV(coord::normalized,address::repeat,filter::linear);
constexpr sampler sunlight(coord::normalized,address::clamp_to_edge,filter::linear,compare_func::greater_equal);
inline float sq(float v){return v*v;}
inline float bell(float x){return exp(-x*x);}
inline float2 rotate2(float2 p,float a){ return p*cos(a)+float2(-p.y,p.x)*sin(a); }
inline float lum(float3 c){ return dot(c,float3(.2126,.7152,.0722)); }
inline float4 project(float3 p, constant Lens &v){
    float3 rel=p-v.eye.xyz;
    float d=dot(rel,v.front.xyz);
    float2 jitter=v.pixel.xy/v.pixel.zw;
    float x=dot(rel,v.right.xyz)*v.right.w,y=dot(rel,v.up.xyz)*v.right.w;
    return float4(2.*(x-jitter.x*d),2.*scope*y+(1.-2.*scope*v.front.w+2.*jitter.y)*d,nearZ,d);
}
inline float3 direction(float2 uv,constant Lens &v){
    return normalize(v.front.xyz*v.right.w+v.right.xyz*(uv.x-.5)+v.up.xyz*(v.front.w-uv.y/scope));
}
inline float3 unproject(float2 uv,float d){
    return float3((uv.x-.5)*d/.82,d,(.5-uv.y)*d/(scope*.82));
}
inline float2 original(float3 p) {
    return float2(.5)+float2(p.x,-p.z*scope)*(.82/max(.0001f,p.y));
}
#include "nature.metal"

struct Terrace {
    float4 clip [[position]];
    float2 uv;
    float3 p;
};
vertex Terrace terrain(uint id [[vertex_id]],constant Lens &v [[buffer(0)]],
                       texture2d<float,access::read> heights [[texture(0)]]){
    uint w=heights.get_width(),h=heights.get_height();
    uint2 xy=uint2(id%w,id/w);
    float2 uv=float2(xy)/float2(w-1,h-1);
    float disp=heights.read(xy).r;
    int image=int(v.pass.x);
    if(image==2 && v.pass.w>0.5){
        // Independent extrusions of the two banks. Preserve the undercut at the left.
        disp=v.pass.w<1.5?.39+.295*uv.x+.062*uv.y:.925-.456*uv.x+.116*uv.y;
    }
    if(image==9) disp=.4;
    float3 p=unproject(uv,1./disp);
    if(image==8 || image==10){
        float a=sin(v.eye.w*1.43+5.3*p.y+.74*sin(p.x*7.))+.46*cos(v.eye.w*2.18+p.z*1.8);
        float k=.0023*a*smoothstep(.29,.79,disp)*(1-smoothstep(.26,.598,uv.y));
        p.x+=k;p.z+=k*.16;
    }
    return {project(p,v),uv,p};
}
inline float shadeOf(float3 p,depth2d<float> z){
    float3 s=sunCoord(p);
    if(any(s.xy<0.)||any(s.xy>1.)) return 1.;
    float a=0.;
    for(int i=0;i<9;i++){
        float phase=float(i)*2.399963;
        a+=z.sample_compare(sunlight,s.xy+.0024*sqrt(float(i))*float2(cos(phase),sin(phase)),s.z+.00013);
    }
    return a/9.;
}
fragment float4 opaque(Terrace i [[stage_in]],constant Lens &v [[buffer(0)]],
                      texture2d<float> picture [[texture(0)]],depth2d<float> shadows [[texture(1)]]){
    int k=int(v.pass.x);
    float t=v.eye.w;
    float4 texel=picture.sample(film,i.uv);
    if(v.pass.w>.5 && texel.a<.47) discard_fragment();
    float3 rgb=texel.rgb;
    float2 q=i.uv;
    if(k==9){
        // Reserve the air below the leaf for a three-dimensional refractive pendant.
        float h=length(float2(q.x-.409,(q.y-.622)/scope));
        float bulb=1.-smoothstep(.119,.203,h);
        float neck=(1.-smoothstep(.045,.123,abs(q.x-.409)))*smoothstep(.291,.305,q.y);
        float gate=max(bulb,neck)*smoothstep(.284,.303,q.y);
        float3 b=picture.sample(film,float2(.612+.32*q.x,.035+.882*q.y),level(1.24)).rgb;
        float3 b2=picture.sample(film,float2(.062+.272*q.x,.08+.853*q.y),level(1.68)).rgb;
        b=mix(b2,b,smoothstep(.034,.74,q.x));
        rgb=mix(rgb,b,gate);
    }
    if(k==3 || k==4 || k==7 || k==8 || k==10){
        float lit=shadeOf(i.p,shadows);
        float amp=(k==3?.51:(k==7?.19:.22));
        rgb*=1.-amp*(1.-lit)*float3(1.14,.962,.781);
    }
    if(k==3){
        float d=q.x-.61*q.y;
        float track=.13+.055*(t-37.5);
        float sun=bell((d-track)/.187);
        float pigment=pow(saturate(lum(rgb)*1.47),1.6);
        rgb*=float3(.843,.886,.938)+.196*sun;
        rgb+=float3(.234,.153,.041)*sun*pigment;
    }
    if(k==10){
        float light=exp(-sq((q.x-.841)/.09)-sq((q.y-.35)/.17));
        rgb+=rgb*float3(.36,.221,.06)*light*smoothstep(165.,177.,t);
    }
    return float4(rgb,1.);
}

// Wakes are circular in the horizontal plane, not in the final image.
inline float pulse(float r,float t,float size) {
    if(t<0.)return 0.;
    float x=r/size;
    float b=x-.147*t;
    float crest=bell(b/(.007+.013*t));
    float trailing=bell((b+.026+.014*t)/.036);
    float wake=sin(b*306.+b*b*1270.)*bell((b+.054)/.047);
    return (.69*crest*sin(b*272.)+.29*trailing*cos(b*221.)+.188*wake)*
          exp(-.62*t)*smoothstep(0.,.068,t)*smoothstep(.0,.015,x)/(1.+1.6*x);
}
inline float3 water(float3 base,float3 p,float3 ray,constant Lens &v,texture2d<float> art,int k) {
    float t=v.eye.w;
    float2 uv=original(p);
    float cover=0.;
    if(k==1){
        cover=smoothstep(.39,.433,uv.y)*(1.-smoothstep(.767,.85,uv.x)*smoothstep(.77,.95,uv.y));
    }else if(k==2){
        float left=.22-.064*uv.y;
        float right=.61+.81*(uv.y-.848);
        cover=smoothstep(.76,.82,uv.y)*smoothstep(left,left+.028,uv.x)*(1.-smoothstep(right,right+.028,uv.x));
    }else if(k==10){
        float right=.865-.213*smoothstep(.646,.906,uv.y);
        float left=.155+.116*smoothstep(.665,.974,uv.y);
        cover=smoothstep(.476,.553,uv.y)*smoothstep(left-.049,left+.01,uv.x)*(1-smoothstep(right-.03,right+.03,uv.x));
    }
    if(cover<.001) return base;
    float z=k==1?-.104:(k==2?-.29:-.189);
    float3 hit=v.eye.xyz+ray*((z-v.eye.z)/min(-.008f,ray.z));
    float2 w=hit.xy;
    float2 centre=k==1?float2(.108,.666):float2(-.179,1.192);
    float age=k==1?t-4.54:t-163.018;
    float r=length(w-centre);
    float d=length(w-v.eye.xy);
    float ring=pulse(r,age,k==1?.58:1.08);
    float2 grad=(w-centre)/max(.001f,r)*ring;
    float2 ripples=float2(0.);
    for(int j=0;j<5;j++){
        float a=1.28+.59*sin(float(j)*34.262)+.06*v.eye.x;
        float2 axis=float2(cos(a),sin(a));
        float freq=37.*pow(1.7,float(j));
        float phase=dot(axis,w)*freq-t*sqrt(freq*.228)*.79+1.5893*j;
        ripples+=axis*cos(phase+.38*sin(w.x*17.+t))*.51*pow(.72f,float(j))*(1.-smoothstep(.45,1.42,d*freq*4./v.pixel.z));
    }
    float2 slope=ripples*(k==2?.012:(k==10?.0047:.0015))+grad*.037;
    float3 n=normalize(float3(slope,1.));
    float3 reflected=reflect(ray,n);
    float fresnel=.04+.96*pow(1.-saturate(dot(n,-ray)),5.);
    float2 origin=uv+(.36+.33*fresnel)*float2(slope.x*.47,slope.y);
    float3 pigment=art.sample(film,origin,level(.24)).rgb;
    if(k==1 || k==10){
        // Re-light the contact zone as the leaf falls and the concentric waves disperse.
        float2 midpoint=k==1?float2(.641,.843):float2(.364,.802);
        float2 extent=k==1?float2(.297,.096):float2(.116,.088);
        float ink=1.-smoothstep(.81,1.32,length((uv-midpoint)/extent));
        float2 patch=k==1?float2(.407+.827*(origin.x-.4),.641+.76*(origin.y-.845)):
                            float2(.106+.76*origin.x,.627+.73*(origin.y-.803));
        float3 clearWater=art.sample(film,patch,level(.37)).rgb;
        float3 detail=art.sample(film,float2(.038+origin.x*.699,.351+origin.y*.312),level(.19)).rgb;
        float3 diffuse=art.sample(film,float2(.038+origin.x*.699,.351+origin.y*.312),level(3.)).rgb;
        clearWater=max(float3(.001),clearWater+(detail-diffuse)*(k==1?.16:.46));
        pigment=mix(pigment,clearWater,ink);
        if(k==10) {
            float silent=1.-smoothstep(.67,1.18,length((uv-float2(.634,.775))/float2(.084,.068)));
            float3 creek=art.sample(film,origin-float2(.018,.12),level(.3)).rgb;
            pigment=mix(pigment,creek,silent);
        }
    }
    float sun=pow(saturate(dot(normalize(float3(-.183,1.,.162)),reflected)),352.);
    float glint=smoothstep(.0008,.01,slope.y)*sun;
    float3 result=pigment+float3(.49,.30,.111)*glint;
    if(k==1){
        float2 flip=float2(uv.x+.002*reflected.x,.758-uv.y+1.3*slope.y);
        float3 mirrored=art.sample(film,flip,level(.62)).rgb;
        float amount=smoothstep(.393,.535,uv.y)*(1.-smoothstep(.669,.76,uv.y));
        result=mix(result,mirrored*float3(.711,.824,.896),amount*(.28+.49*fresnel));
        float3 leaf=leafPoint(t);
        float2 delta=(w-leaf.xy)/float2(.022,.047);
        float contact=exp(-dot(delta,delta))*exp(-22.*abs(leaf.z-z));
        result*=1.-.31*contact;
        result+=float3(.159,.065,.004)*contact*.51;
    }
    if(k==10){
        float2 o=w-leafPoint(t).xy;
        float trail=bell((o.x-.019)/.047)*bell((o.y+.012)/.068);
        result*=1.-.24*trail;
        result+=float3(.21,.126,.022)*trail*(.38+.18*cos(241.*o.y+1.4*t));
        float echo=length(o*float2(.9,1.17));
        result+=float3(.072,.068,.044)*bell((echo-.052-.006*sin(3.4*t))/.008)*trail;
    }
    float glitter=.33+.67*sq(cos(3.*atan2(w.x-centre.x,w.y-centre.y)+.643*t+3.*ripples.x));
    result+=float3(.87,.672,.324)*max(ring,0.f)*(.26+.49*ring)*glitter;
    result*=1.-.53*max(-ring,0.f);
    return mix(base,result,cover);
}

// The dew is a free surface. Trace both interfaces at IOR 1.333. The upper
// meniscus is a taper that releases from the bamboo before the falling sphere.
struct Pendant { float3 centre; float3 tip; float radius; float stretch; float neck; };
inline Pendant jewel(float t) {
    float letgo=smoothstep(161.98,162.44,t);
    float fall=max(0.f,t-162.405);
    float pulse=sin(t*2.68+.78)*.012+.008*sin(t*4.62);
    float walk=smoothstep(152.,161.9,t);
    float radius=.261+.029*walk;
    float stretch=1.014+.31*letgo+pulse;
    stretch=mix(stretch,1.+.107*exp(-4.*fall)*sin(28.*fall),smoothstep(.0,.08,fall));
    float3 tip=unproject(float2(.4095,.296),2.5);
    float3 center=tip+float3(.023*sin(2.24*t+.37)+.006*cos(t*4.41),-.007,
        -.369-.048*walk-.095*letgo-4.72*fall*fall);
    return {center,tip,radius,stretch,1.-smoothstep(162.226,162.478,t)};
}
inline float fieldDrop(float3 p,thread const Pendant& b){
    float3 d=(p-b.centre)*float3(sqrt(b.stretch),sqrt(b.stretch),1./b.stretch);
    float body=length(d)-b.radius;
    if(b.neck<.003)return body;
    float3 ab=b.centre-b.tip;
    float u=saturate(dot(p-b.tip,ab)/dot(ab,ab));
    float w=b.neck*(.011+.073*sq(u)+.004*bell(u/.047));
    float tail=length(p-mix(b.tip,b.centre,u))-w;
    float softness=.063*b.neck;
    float blend=saturate(.5+.5*(tail-body)/softness);
    return mix(tail,body,blend)-softness*blend*(1.-blend);
}
inline float3 dropNormal(float3 p,thread const Pendant &b) {
    float2 s=float2(.00072,0.);
    return normalize(float3(fieldDrop(p+s.xyy,b)-fieldDrop(p-s.xyy,b),
                            fieldDrop(p+s.yxy,b)-fieldDrop(p-s.yxy,b),
                            fieldDrop(p+s.yyx,b)-fieldDrop(p-s.yyx,b)));
}
inline float3 jewelLight(float3 c,float3 ray,constant Lens &v,texture2d<float> cloud){
    float t=v.eye.w;
    Pendant b=jewel(t);
    float3 p=v.eye.xyz;
    float along=dot(b.centre-p,ray);
    if(distance(b.centre,p+ray*along)>.565)return c;
    float k=along-.58;
    float eps=.55*along/(v.right.w*v.pixel.z);
    float dist=1.;
    for(int j=0;j<46;j++) {
        dist=fieldDrop(p+ray*k,b);
        if(dist<eps || k>along+.59)break;
        k+=dist*.83;
    }
    if(dist>=eps)return c;
    float3 a=p+k*ray;
    float3 n=dropNormal(a,b);
    float3 bent=refract(ray,n,.7502);
    float z=.006;
    for(int j=0;j<37;j++){
        float x=-fieldDrop(a+z*bent,b);
        if(x<eps*.46 || z>.89)break;
        z+=x*.86;
    }
    float3 back=a+z*bent;
    float3 outRay=refract(bent,-dropNormal(back,b),1.333);
    if(length_squared(outRay)<.1) outRay=reflect(bent,dropNormal(back,b));
    float fres=.022+.978*pow(1.-saturate(-dot(n,ray)),5.);
    float3 r=reflect(ray,n);
    float2 centre=float2(.51+.027*sin(1.83*t),.478-.018*cos(1.53*t));
    float2 tex=centre+float2(outRay.x*.622,-outRay.z*.97);
    float edge=smoothstep(.34,.85,length(tex-.5));
    tex=.5+.5*tanh((tex-.5)*2.19);
    float3 transmission=cloud.sample(film,tex,level(.67+edge*2.31)).rgb;
    transmission=mix(transmission,float3(.045,.193,.217),.11+.19*edge);
    float3 l=normalize(float3(.59,-.37,.81));
    float3 sky=mix(float3(.085,.174,.177),float3(1.23,.88,.53),smoothstep(-.44,1.,r.z));
    float3 surf=mix(transmission,sky,.078+.847*fres);
    float rayDot=saturate(dot(r,l));
    float gleam=pow(rayDot,3854.)*4.4+pow(rayDot,172.)*.65;
    float second=pow(saturate(dot(r,normalize(float3(-.74,.09,-.55)))),184.)*.92;
    float w=smoothstep(.83,.98,length(n.xz));
    surf+=float3(1.,.812,.47)*(gleam+second+.147*w);
    surf=mix(surf,c,smoothstep(.93,1.,fres)*.39);
    return surf;
}

// Project each camera ray through moving banks of stratified water vapour.
// Beams are integrated in scene space, clipped by the same Z surface as the trees.
inline float billow(texture3d<float> field,float3 p){
    float3 q=p*float3(.035,.026,.058);
    float4 a=field.sample(wrapV,q,level(0));
    float4 b=field.sample(wrapV,q*2.13+.006*a.r,level(0));
    float4 c=field.sample(wrapV,q*5.31+.011*b.g,level(0));
    return .49*a.r+.307*b.g+.146*c.b+.057*c.a;
}
inline float3 air(float3 rgb,float3 d,float travel,constant Lens &v,texture3d<float> field,int k){
    float tm=v.eye.w;
    bool open=k==6||k==12||k==7;
    if(k==9) return rgb;
    float curtain=0.;
    if(k==6) curtain=.67*exp(-max(0.f,tm-90.)*2.87);
    if(k==12) curtain=smoothstep(113.44,115.12,tm)*.34;
    if(k==7) curtain=.34*exp(-max(0.f,tm-115.)*1.71);
    float count=v.pass.z==1?12.f:38.f;
    if(!open) count=v.pass.z==1?6.f:12.f;
    float reach=min(travel,open?4.6f:3.3f);
    float step=reach/count;
    float3 tint=open?float3(.941,.799,.669):float3(.486,.591,.62);
    if(k==1)tint=float3(.293,.432,.581);
    float3 wind=float3(.023,-.014,.004)*tm;
    float3 light=normalize(float3(-.72,.39,.41));
    float3 scatter=0.;float trans=1.;
    for(int j=0;j<int(count);j++){
        float z=step*(float(j)+(v.pass.y+.5)/v.pass.z);
        float3 p=v.eye.xyz+d*z;
        float density=0.;
        if(open){
            float valley=.34*sin(p.y*2.69+.24*tm)-p.x;
            float height=(k==7?-.068:-.074)+.082*sin(p.y*3.07-.14*tm+p.x)+.047*cos(p.x*4.3);
            density=bell((p.z-height)/.129)*(.39+.83*bell(valley/.42));
            if(k==7) density*=.93*smoothstep(.15,.7,abs(p.x-.037));
            if(k==6 || k==12){
                float age=tm-(k==6?90.:106.);
                float3 q=p-float3(.082,-.072,.012)*age;
                q.z+=.03*sin(8.*q.x+q.y*2.1)+.045*sin(5.*q.y+2.4*q.x);
                float4 gust=field.sample(wrapV,q*float3(.026,.017,.031),level(0));
                float wisps=(gust.r-.5)*.081+(gust.b-.5)*.054;
                float h0=k==6?-.101:-.142;
                float slow=bell((p.z-h0+wisps+.026*sin(4.21*p.y-age*.62))/.099);
                float front=bell((p.z-h0-.041+wisps-.055*sin(9.3*q.x+2.6*q.y))/.054);
                float drift=bell((p.y-.931+.033*age)/.515);
                float nearLace=smoothstep(.234,.776, .67*gust.x+.33*gust.y);
                float fold=1.-smoothstep(.75,2.25,p.y);
                density=.22*density+.56*slow+4.1*front*nearLace*drift;
                density*=.38+.66*fold;
                if(k==12) density=.83*density+.39*slow;
            }
            density=density*.99+curtain*4.8;
        } else {
            float height=k==1?.027:(k==8?-.071:-.112);
            float layer=bell((p.z-height+.046*sin(5.22*p.y+.27*tm))/((k==8)?.155:.077));
            density=(k==3?.038:(k==8?.229:(k==4?.128:.159)))*layer;
        }
        if(density<.0015) continue;
        float3 a=p-wind;
        if(k==6||k==12) {
            float low=1.-smoothstep(.51,1.69,p.y);
            a+=low*float3(-.078,.048,-.012)*(tm-(k==6?90.:106.));
            a.z*=1.27;
        }
        float n=billow(field,a);
        float mask=smoothstep(.336,.802,n);
        float rho=density*(.52*curtain+mask);
        float occ=open?billow(field,a+.095*light):.5;
        float facing=saturate((n-occ)*2.1+.57+.22*dot(d,light));
        float3 shade=mix(tint*float3(.39,.58,.78),tint*float3(1.29,1.22,1.11),facing);
        if(k==6||k==12) {
            float fill=smoothstep(-.87,.65,p.x);
            shade*=mix(float3(1.12,.968,.837),float3(.594,.78,1.02),fill);
            shade=mix(shade,k==6?float3(.866,.786,.671):float3(.83,.744,.617),min(1.f,curtain*1.22));
        }
        float weight=1.-exp(-step*rho);
        scatter+=trans*weight*shade;trans*=1.-weight;
        if(trans<.012) break;
    }
    if(k==6) {
        float2 peak=original(v.eye.xyz+d*travel);
        float shine=bell((peak.x-.25-.042*(tm-90.)+.16*peak.y)/.207);
        rgb*=float3(.963,.974,1.0)+shine*float3(.169,.089,.01);
    }
    return scatter+trans*rgb;
}
kernel void weather(uint2 gid [[thread_position_in_grid]],constant Lens &v [[buffer(0)]],
                    texture2d<float> scene [[texture(0)]],depth2d<float> zBuffer [[texture(1)]],
                    texture2d<float> painting [[texture(2)]],texture2d<float> summit [[texture(3)]],
                    texture2d<float,access::read_write> sum [[texture(4)]],
                    texture3d<float> field [[texture(5)]],texture2d<float> ledge [[texture(6)]]){
    float2 uv=(float2(gid)+.5+v.pixel.xy)/v.pixel.zw;
    float3 ray=direction(uv,v);
    float3 eye=v.eye.xyz;
    float z=zBuffer.read(gid);
    float travel=nearZ/max(1.e-7f,z*dot(ray,v.front.xyz));
    float3 p=eye+ray*travel;
    float4 a=scene.read(gid);
    float3 rgb=a.rgb;
    float tm=v.eye.w;
    int image=int(v.pass.x);
    if(z<1.e-8) {
        float2 st=original(v.eye.xyz+ray*4.);
        float2 folded=1.-abs(1.-abs(st));
        rgb=painting.sample(film,folded,level(3)).rgb;
    }else if(a.w<1.5) {
        if(image==1||image==2||image==10)rgb=water(rgb,p,ray,v,painting,image);
        if(image==2 && original(p).y>.753) {
            float2 u=original(p);
            float wave=(.003+.007*saturate(u.y-.8))*sin(389.*u.y+2.4*tm+sin(43.*u.x+tm));
            float2 bank=u;
            for(int j=0;j<3;j++){
                float3 toward=eye+ray*((1./(.39+.295*bank.x+.062*bank.y)-eye.y)/ray.y);
                bank=original(toward);
            }
            float edge=.839+.209*(bank.x-.55);
            float2 mirror=float2(bank.x+.38*wave,2.*edge-bank.y+wave-.01);
            float4 rock=ledge.sample(film,mirror,level(2.05));
            float a=saturate(smoothstep(.48,.645,bank.x)*smoothstep(edge-.013,edge+.006,bank.y));
            float wet=exp(-max(0.f,bank.y-edge)*5.9);
            rgb=mix(rgb,rock.rgb*float3(.42,.56,.598),a*rock.a*(.54+.36*wet));
        }
        if(image==7) {
            float2 st=original(p);
            float current=sin(438.*st.x+323.*st.y-3.45*tm+4.4*sin(st.y*73.-tm*.95));
            float glitter=smoothstep(.66,.997,current)*smoothstep(.123,.419,lum(rgb))*
                        smoothstep(-.013,.041,rgb.g-rgb.r);
            rgb+=float3(.287,.178,.063)*glitter;
        }
    }
    if(image==7||image==3||image==4||image==8||(image==10 && p.z>.01)){
        // Integrate a foreground aperture on both sides of the silhouette.
        // Rear colour must enter the disc when the centre lies on a thin twig.
        float scale=image==7?.0037:(image==3?.0021:.00183);
        float reach=image==7?.0026+.0132*smoothstep(119.,139.,tm):.0042;
        float own=a.w>1.5?clamp(scale*(1./max(.07f,travel)-.55),.00031f,reach):0.;
        float3 acc=0.;float norm=0.;
        float alpha=0.;
        for(int j=0;j<24;j++){
            float theta=float(j)*2.399963+v.pass.y*1.36;
            float u=(float(j)+.18+.61*(v.pass.y+.5)/v.pass.z)/24.;
            float radius=u*reach;
            float2 coord=uv+radius*float2(cos(theta),scope*sin(theta));
            float4 cp=scene.sample(border,coord,level(0));
            float zTap=zBuffer.read(uint2(clamp(coord*v.pixel.zw,float2(0),v.pixel.zw-1.)));
            float other=cp.a>1.5?clamp(scale*(zTap/nearZ-.55),.00031f,reach):0.;
            float b=max(other,own);
            if(b<=radius)continue;
            float w=u/sq(max(.042f,b/reach))*(1.-smoothstep(.84,1.,radius/b));
            norm+=w;
            acc+=cp.rgb*w;
            alpha+=w*(cp.a>1.5?1.:0.);
        }
        if(own>0. && norm>.001)rgb=acc/norm;
        if(own==0. && alpha>.0001)rgb=mix(rgb,acc/norm,saturate(alpha/11.1));
    }
    if(image==9)rgb=jewelLight(rgb,ray,v,summit);
    rgb=air(rgb,ray,travel,v,field,image);
    float3 previous=v.pass.y<.5?float3(0):sum.read(gid).rgb;
    sum.write(float4(previous+clamp(rgb,0.f,8.f)/v.pass.z,1.),gid);
}
kernel void bloom(uint2 gid [[thread_position_in_grid]],constant Lens &v [[buffer(0)]],
                 texture2d<float> picture [[texture(0)]],texture2d<float,access::write> glow [[texture(1)]]){
    float3 c=0.;
    for(int j=-2;j<=2;j++)for(int i=-2;i<=2;i++){
        float2 uv=(float2(gid)*4.+2.+float2(i,j)*2.21)/v.pixel.zw;
        float3 p=picture.sample(border,uv,level(0)).rgb;
        c+=p*max(0.f,lum(p)-.54f)/(.43+lum(p));
    }
    glow.write(float4(c/25.,1.),gid);
}
kernel void printFrame(uint2 gid [[thread_position_in_grid]],constant Lens &v [[buffer(0)]],
                      texture2d<float,access::read> picture [[texture(0)]],
                      texture2d<float> glow [[texture(1)]],device ushort4 *output [[buffer(1)]]){
    float2 uv=(float2(gid)+.5)/v.pixel.zw;
    float3 c=picture.read(gid).rgb;
    float3 g=glow.sample(border,uv,level(0)).rgb*.3;
    for(int i=0;i<9;i++){
        float a=i*2.39996;
        float2 q=float2(cos(a),sin(a))*sqrt(float(i)+1.f);
        g+=glow.sample(border,uv+q*float2(.004,.0094),level(0)).rgb*.076;
    }
    c+=g*.123;
    c*=1.014-.114*dot(uv-.5,uv-.5);
    float3 h=max(float3(0),c-.805);
    c=min(c,.805f)+.195*(1.-exp(-h/.195));
    c=select(1.055*pow(c,1./2.4)-.055,12.92*c,c<.0031308);
    c*=smoothstep(0.,1.38,v.eye.w)*(1.-smoothstep(177.15,180.,v.eye.w));
    output[gid.y*uint(v.pixel.z)+gid.x]=ushort4(ushort3(saturate(c)*65535.+.5),ushort(65535));
}
