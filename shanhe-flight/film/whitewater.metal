// Ballistic segments are sorted by birth time. At each exposure, splat their
// mass to a light-space-independent volume and query it towards sun and sky.
struct Parcel {float4 origin,launch,body,surface;};
struct Flow {float4 point,velocity,pigment,shape;};
constant uint3 gridShape=uint3(224,208,592);
inline float3 westAxis(){return normalize(float3(-.82,.35,.453));}
inline float3 westSun(float3 p){
    float3 rel=p-float3(48.,298.,106.);
    float3 d=westAxis();
    float3 x=normalize(float3(-d.y,d.x,0)), y=cross(d,x);
    return float3(.5+dot(rel,x)/158.,.5-dot(rel,y)/158.,.5+dot(rel,d)/5100.);
}
inline float opening(float3 p) {
    // Two uneven gaps in the western ridge. Both vary only across, never along, the ray.
    float3 rel=p-float3(46.82,302.3,114.4);
    float3 u=normalize(cross(westAxis(),float3(0,0,1)));
    float3 w=cross(u,westAxis());
    float s=dot(rel,u),h=dot(rel,w)-.115*s;
    float fan=bell(s/13.)*(.466*bell(h/6.11)+.44*bell((h+2.28)/1.38)+.17*bell((h-5.4)/2.17));
    float lip=.53*bell((s-6.2)/9.2)*bell((h-24.8)/4.56);
    float lower=.47*bell((s+10.)/11.88)*bell((h+26.91)/5.62);
    return fan+lip+lower;
}
inline float rimLight(float3 p,depth2d<float> western){
    float aperture=opening(p);
    if(aperture<.001)return 0.;
    float3 q=westSun(p);
    float3 a=float3(.00068,.00024,0.),b=float3(.00024,-.00068,0.);
    return aperture*.25*(comparison(western,q+a,.082)+comparison(western,q-a,.082)+
                         comparison(western,q+b,.082)+comparison(western,q-b,.082));
}
constexpr sampler cellSample(coord::normalized,address::clamp_to_zero,filter::linear);
inline float3 voxel(float3 p){
    return 4.*float3(p.x-18.,p.y-237.-.381*p.z,p.z);
}
inline uint addressOf(uint3 cell){
    return cell.x+gridShape.x*(cell.y+gridShape.y*cell.z);
}
inline float3 advect(Parcel parcel,float age,thread float3 &v) {
    float drag=parcel.body.w;
    float factor=exp(-drag*age);
    float x=drag*age;
    float delta=x<.135f?age*x*(.5-x*(.16666667-x*(.041666667-x*.008333333))):
                              age-(1.-factor)/drag;
    float d=age-delta;
    float3 p0=parcel.origin.xyz,v0=parcel.launch.xyz;
    if(parcel.body.z==3.){
        v=v0*factor+float3(-.92,-.66,.27)*(1.-factor);
        return p0+v0*d+float3(-.92,-.66,.27)*(age-d);
    }
    v=v0*factor-float3(0,0,9.81*d);
    return p0+v0*d-float3(0,0,9.81*delta/drag);
}
kernel void deposit(uint id [[thread_position_in_grid]],device const Parcel* parcels [[buffer(0)]],
                    device atomic_uint* weights [[buffer(1)]],constant Frame& f [[buffer(2)]]){
    Parcel r=parcels[id];
    float age=f.eyeTime.w-r.origin.w;
    if(age<=0. || age>=r.launch.w)return;
    float3 velocity;
    float3 q=voxel(advect(r,age,velocity))-.5;
    if(any(q<0.)||any(q>=float3(gridShape-1)))return;
    uint3 a=uint3(q);float3 w=fract(q);
    float scale=r.body.z<1.5?1.:(r.body.z==3.?.061:.19);
    float fill=2048.*scale*r.body.x;
    float blue=r.body.z==0.?1.:(r.body.z==1.?.33:0.);
    float entrained=r.body.z==0.?smoothstep(.21,2.86,age)*.55:
        (r.body.z==1.?.43+.47*exp(-1.5*age):1.);
    float flight=saturate((16.-velocity.z)/76.);
    for(uint j=0;j<8;++j){
        uint3 c=uint3(j&1,(j>>1)&1,(j>>2)&1);
        float3 b=mix(1.-w,w,float3(c));
        uint row=4*addressOf(a+c);
        float sample=fill*b.x*b.y*b.z;
        atomic_fetch_add_explicit(&weights[row],uint(sample+.5),memory_order_relaxed);
        atomic_fetch_add_explicit(&weights[row+1],uint(sample*blue+.5),memory_order_relaxed);
        atomic_fetch_add_explicit(&weights[row+2],uint(sample*entrained+.5),memory_order_relaxed);
        atomic_fetch_add_explicit(&weights[row+3],uint(sample*flight+.5),memory_order_relaxed);
    }
}
kernel void concentration(uint3 pos [[thread_position_in_grid]],
                          device atomic_uint* weights [[buffer(0)]],
                          texture3d<float,access::write> mass [[texture(0)]]){
    uint index=addressOf(pos);
    float4 value;
    uint strides[3]={1,gridShape.x,gridShape.x*gridShape.y};
    for(uint k=0;k<4;k++){
        value[k]=float(atomic_load_explicit(&weights[index*4+k],memory_order_relaxed));
        if(all(pos>0u)&&all(pos+1<gridShape)){
            float nearMass=0.;
            for(int i=0;i<3;i++){
                nearMass+=float(atomic_load_explicit(&weights[(index-strides[i])*4+k],memory_order_relaxed));
                nearMass+=float(atomic_load_explicit(&weights[(index+strides[i])*4+k],memory_order_relaxed));
            }
            value[k]=.41*value[k]+.0983333*nearMass;
        }
    }
    mass.write(value/2048.,pos);
}
inline float through(float3 p,float3 ray,texture3d<float> mass){
    float optical=0.;
    for(int i=0;i<9;i++) {
        float s=(i+.55);
        float d=s*(.129+.054*s);
        float3 at=voxel(p+d*ray)/float3(gridShape);
        optical+=mass.sample(cellSample,at,level(0)).r*(.129+.108*s);
    }
    return exp(-optical*.214);
}
kernel void scatterLight(uint id [[thread_position_in_grid]],device const Parcel* parcels [[buffer(0)]],
                    device Flow* output [[buffer(1)]],constant Frame& f [[buffer(2)]],
                    texture3d<float> mass [[texture(0)]],depth2d<float> ds [[texture(1)]],
                    depth2d<float> farDS [[texture(2)]],texture3d<float> field [[texture(3)]],
                    depth2d<float> westMap [[texture(4)]]){
    Parcel r=parcels[id];
    float age=clamp(f.eyeTime.w-r.origin.w,0.f,r.launch.w);
    float seed=r.body.y;
    float3 v;
    float3 p=advect(r,age,v);
    float speed=length(v);
    float3 sun=f.light.xyz;
    float3 spire=normalize(float3(.2,-.31,1.));
    float3 toward=safeUnit(f.eyeTime.xyz-p);
    float lit=through(p,sun,mass);
    float sky=through(p,spire,mass);
    float reflectance=through(p,toward,mass);
    float direct=sunlight(p,float3(0.,-.82,.58),f,ds,farDS);
    float4 noise=field.sample(tile,p*float3(.017,.016,.018)+float3(.021*r.origin.w,.0,.0),level(0));
    float phase=.45+.55*pow(saturate(dot(-toward,sun)),2.);
    float seedLight=fract(seed*87.63);
    int type=int(r.body.z);
    float air=smoothstep(.11,1.87,age+min(r.surface.w,2.));
    float massWeight=r.body.x;
    float deep=.54*sky+.46*reflectance;
    float strength=lit*(.163+.837*direct);
    float warmth=smoothstep(79.,142.,p.z);
    float boil=smoothstep(.19,.79,.67*noise.r+.33*noise.b);
    float key=rimLight(p,westMap)*through(p,westAxis(),mass);
    float cool=(.152+.471*deep+.159*boil)*(.62+.48*air);
    float gold=(.036+.26*strength+.093*deep+.072*warmth*lit)*(.81+.44*air)*(.76+.46*phase);
    float radius=.092+.039*seed;
    float stretch=1.26+.038*speed;
    float tau=massWeight*(.61+.55*air);
    if(type==0){
        float rim=smoothstep(.26,.75,noise.g)*lit;
        float facet=pow(saturate(1.-abs(noise.b-seed)*4.6),9.f);
        cool+=.102*rim;
        gold+=(.22*rim+.41*facet*strength)*(1.-.63*air);
        radius*=1.-.25*air;
        tau*=.84+.46*boil;
    }else if(type==1){
        radius=.073+.065*seed;
        stretch=1.18+.054*speed;
        cool+=.125;
        gold+=.051;
    }else if(type==2){
        float disperse=saturate(age/r.launch.w);
        radius=.033+.068*seed+.035*disperse;
        stretch=1.24+.071*speed;
        tau*=.63*(1.-smoothstep(.49,1.,disperse)*.94);
        cool=.363+.476*deep+.19*boil;
        gold=.114+.47*strength+.184*lit;
    }else if(type==3){
        float a=saturate(age/r.launch.w);
        radius=.21+.29*seed+.81*a;
        stretch=1.+.28*boil;
        p+=float3(noise.x-.5,noise.y-.5,noise.z-.5)*(.36+age*.48);
        tau*=.024*(1.-smoothstep(.32,1.,a))*smoothstep(0.,.12,a);
        cool=.351+.341*deep;gold=.153+.429*strength;
    }else{
        radius=.043+.119*seed;
        stretch=1.31+.037*speed;
        tau*=.83*smoothstep(.0,.11,age)*(1.-smoothstep(.69,1.,age/r.launch.w));
        cool+=.22;gold+=.07;
    }
    float clearRim=smoothstep(121.,136.5,p.z);
    tau*=1.-.68*clearRim;
    // Fast liquid gathers into fingers, while spray exposes isolated highlights.
    float braid=smoothstep(.31,.73,noise.g*.65+noise.a*.35);
    if(type<=1){
        tau*=.34+.81*braid;
        radius*=.84;
        stretch*=.86;
        cool*=.77+.218*boil;
    }
    if(type==2||type==4) {
        float shine=pow(fract(317.81*seed),11.)*max(0.f,1.-2.8*abs(.5-age));
        gold+=shine*(.614+3.9*key);
        radius*=.81;
        stretch*=.67;
    }
    // Direct sunlight reaches suspended drops before it penetrates the curtain.
    float edgeSpark=pow(fract(seed*337.33),7.f);
    gold+=key*(.93+.98*boil+2.95*edgeSpark)*(type==2||type==4?1.55:1.);
    cool*=.926-.16*key;
    float pitch=sin(seed*188.473+age*.39);
    if(type==0 || type==1){
        tau*=mix(.092,.33,air)*(.57+.74*boil);
        radius*=.61;
        stretch*=2.2;
    }else if(type==2){
        radius*=.62;
        tau*=.48;
    }else if(type==3){
        tau*=.79;
    }else {
        radius*=.664;
        tau*=.62;
    }
    cool*=.93+.09*pitch;
    gold+=max(0.f,seedLight-.88)*.43*lit;
    float fade=smoothstep(.0,.021,age+.01)*(1.-smoothstep(r.launch.w-.019,r.launch.w,age));
    output[id]={float4(p,f.eyeTime.w),float4(v,tau*fade),
                float4(cool,gold,age,float(type)),float4(radius,stretch,seed,r.launch.w)};
}
struct SprayPoint {
    float4 clip [[position]];
    float2 disk;
    float4 ink [[flat]];
    float3 face [[flat]];
};
inline float3 scramble(uint i){
    uint3 v=uint3(i*1093u+97u,i*6121u+391u,i*48299u+12271u);
    v^=v>>16; v*=uint3(0x7feb352du);v^=v>>15;v*=uint3(0x846ca68bu);v^=v>>16;
    return float3(v>>8)*(1./16777216.);
}
vertex SprayPoint aerosol(uint vid [[vertex_id]],uint iid [[instance_id]],device const Flow* flows [[buffer(0)]],
                           constant Frame& f [[buffer(1)]]){
    uint j=iid%8;
    Flow r=flows[iid/8];
    float dt=f.eyeTime.w-r.point.w;
    float3 p=r.point.xyz+r.velocity.xyz*dt;
    float2 color=r.pigment.xy;
    int kind=int(r.pigment.w);
    float age=r.pigment.z+dt;
    float rad=r.shape.x,stretch=r.shape.y;
    float tau=r.velocity.w;
    float3 face=0.;
    // At the edges of a clump the liquid necks into a short curved ligament.
    // Limit its span by where the parcel was born and where it hits the rock.
    float run=min(age,r.shape.w-age)*length(r.velocity.xyz);
    if(j==1 && kind<=1 && r.shape.z<.146 && run>.075){
        float seed=fract(r.shape.z*91.6357);
        float neck=smoothstep(97.,127.,p.z);
        rad=.017+.042*seed;
        stretch=min(run*.89,(.83-.22*neck)*(.24+.055*length(r.velocity.xyz)*(.42+.73*seed)))/rad;
        float opt=saturate(tau*5.7);
        tau=smoothstep(.075,.41,run)*(.054+.41*opt);
        face=float3(1.,6.283185*seed+age*.81,.17+.31*fract(r.shape.z*3731.));
        color*=float2(.72,.47);
    }else if(j>0) {
        uint s=uint(r.shape.z*8388607.)+j*312923;
        float3 tag=scramble(s),a=scramble(s+61789u),b=scramble(s+61577u);
        float3 scatter=tag+a+b-1.5;
        float spread=smoothstep(.03,1.51,age);
        float dist=kind==2?.22+.37*spread:(kind==4?.31+.22*spread:.072+.197*spread);
        if(kind==3) {
            dist=rad*.67;
            rad*=.41;
            stretch=1.23;
            tau*=.54;
        } else if(j<=3){
            rad*=.31+.27*tag.z;
            stretch=1.25+1.22*a.x;
            tau*=.84;
            color*=.78+.52*tag.y;
        }else {
            dist*=kind==2?2.61:1.52;
            rad=(.003+.009*tag.z)*(.77+.36*min(1.f,r.velocity.w));
            stretch=1.32+2.11*a.y;
            tau=min(.71f,sqrt(tau)*.48);
            if(kind==2 || kind==4){
                float spec=pow(b.z,5.f)*smoothstep(.2,.97,tag.x);
                color+=float2(.14+.6*spec,spec*(3.7+3.1*color.y));
                rad*=1.+.45*spec;
                tau*=1.02+1.21*spec;
            }
            color+=float2(.073+.35*tag.x,pow(b.z,11.f)*(2.3+1.45*color.y)+.054);
        }
        p+=scatter*float3(1.,1.21,1.77)*dist;
    }
    float3 rel=p-f.eyeTime.xyz;
    float q=dot(rel,f.forwardH.xyz);
    if(q<=nearPlane || tau<.0002 || age<0. || age>r.shape.w)
        return {float4(0,0,2.,1.),float2(0),float4(0),float3(0)};
    float x=dot(rel,f.rightF.xyz),y=dot(rel,f.upExposure.xyz);
    float vz=dot(r.velocity.xyz,f.forwardH.xyz);
    float2 projected=float2(dot(r.velocity.xyz,f.rightF.xyz)-x*vz/q,
                            dot(r.velocity.xyz,f.upExposure.xyz)-y*vz/q);
    float2 axis=projected*rsqrt(max(.000001f,dot(projected,projected)));
    float2 other=float2(-axis.y,axis.x);
    float2 offset=float2(vid&1,(vid>>1)&1)*2.-1.;
    float focal=f.rightF.w*f.offsetSize.z/screen;
    float limit=.58*q/focal;
    float w=max(limit,rad),h=max(limit,rad*stretch);
    float correct=(rad*rad*stretch)/(w*h);
    float2 change=axis*h*offset.y+other*w*offset.x;
    float2 jitter=f.offsetSize.xy/f.offsetSize.zw;
    float4 clip=float4((x+change.x)*f.rightF.w*2./screen-2.*jitter.x*q,
                 (y+change.y)*f.rightF.w*2.*aspect/screen+(1.-2.*f.forwardH.w*aspect/screen+2.*jitter.y)*q,
                 nearPlane,q);
    return {clip,offset,float4(color,length(rel)*.001f,1.)*(tau*correct),face};
}
fragment float4 scatterInk(SprayPoint i [[stage_in]]){
    if(i.face.x>.5){
        float u=i.disk.y;
        float phi=i.face.y+u*3.3;
        float distance=i.disk.x+.248*sin(phi)+.108*sin(3.61*phi);
        float width=i.face.z*sqrt(max(.0f,1.-u*u))*(1.+.24*sin(phi*2.27));
        float r=abs(distance)/max(.00001f,width);
        if(r>1.) discard_fragment();
        float rim=smoothstep(.47,.92,r);
        float flare=bell((distance/width-.69-.17*sin(phi))/.163);
        float breakup=.636+.284*sin(phi*3.62)+.08*cos(phi*7.64);
        float4 wet=i.ink;
        wet.x+=wet.w*(.53*rim+.31*flare);
        wet.y+=wet.w*(.18*rim+.63*flare);
        return wet*(breakup*(1.-smoothstep(.61,1.,abs(u))));
    }
    float r=dot(i.disk,i.disk);
    if(r>=1.)discard_fragment();
    return i.ink*(exp(-2.77*r)*(1.-smoothstep(.71,1.,r)));
}
