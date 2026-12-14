// Trace the changing volume between the eye and the first opaque hit.
// A separate fine spray pass carries detail below the 25 cm volume cells.
inline float fillAt(texture3d<float> water,float3 p){
    return water.sample(cellSample,voxel(p)/float3(gridShape),level(0)).r;
}
inline void plumeOptics(thread float3 &rgb,thread float &distanceToRock,float3 origin,float3 ray,
      float4 drops,constant Frame &f,texture3d<float> wet,texture3d<float> noise,
      depth2d<float> ds,depth2d<float> farDS,texture2d<float,access::read> rock,uint2 pixel,
      depth2d<float> western) {
    if(distanceToRock<340.){
        float3 stone=origin+ray*distanceToRock;
        float edge=rimLight(stone,western)*smoothstep(265.,291.,stone.y);
        rgb+=edge*(float3(.082,.042,.012)+rgb*float3(1.84,.858,.321));
    }
    float3 start=float3(origin.x-.132*origin.z,origin.y-.381*origin.z,origin.z);
    float3 slope=float3(ray.x-.132*ray.z,ray.y-.381*ray.z,ray.z);
    float3 a=(float3(16.,245.,.15)-start)/slope;
    float3 b=(float3(56.,274.,142.)-start)/slope;
    float3 lo=min(a,b),hi=max(a,b);
    float entry=max(.35f,max(lo.x,max(lo.y,lo.z)));
    float exit=min(distanceToRock,min(hi.x,min(hi.y,hi.z)));
    float T=1.,mean=0.;float3 inscatter=0.;
    float3 sun=westAxis();
    float shutter=(fract(f.eyeTime.w*24.)-.5)/24.;
    if(entry<exit){
        float dt=clamp((exit-entry)/114.,.142,.411);
        float t=entry+dt*fract((f.flags.w+.5)*.617035+.24);
        for(int j=0;j<168 && t<exit && T>.008;j++,t+=dt){
            float3 p=origin+ray*t;
            float4 mid=wet.sample(cellSample,voxel(p)/float3(gridShape),level(0));
            if(mid.x<.0003)continue;
            float vz=clamp(16.-76.*mid.w/mid.x,-56.f,14.f);
            float3 q=p-shutter*float3(-1.17,-5.,vz);
            float4 mixWater=wet.sample(cellSample,voxel(q)/float3(gridShape),level(0));
            float density=mixWater.x;
            if(density<.0025)continue;
            float primary=saturate(mixWater.y/density);
            float bubbles=saturate(mixWater.z/density);
            float age=sqrt(max(0.f,(139.31-p.z)/4.905f));
            float3 flow=float3(q.x+.71*age,q.y-312.38+4.79*age,f.eyeTime.w-age);
            float3 pos=flow*float3(.83,.37,4.73);
            float4 n=noise.sample(tile,.113*pos,level(0));
            float4 l=noise.sample(tile,.317*pos+.083*n.z,level(0));
            float whirl=.61*n.x+.39*l.y;
            float fluff=smoothstep(.28,.788,whirl);
            float heavy=saturate((density-.41)/3.8);
            float rim=smoothstep(119.,139.5,p.z);
            float4 threads=noise.sample(tile,flow*float3(.234,.037,.495)+.021*n.z,level(0));
            float comb=smoothstep(.309,.662,.56*threads.g+.28*l.z+.16*whirl);
            float entrain=saturate(.07+.806*bubbles+.165*fluff+.182*comb);
            float tau=pow(max(.0001f,density),.72f)*(.136+.61*fluff+.74*comb)*(.81+.33*entrain);
            tau*=mix(1.,.35+.72*comb,primary);
            float lightLoss=fillAt(wet,q+.26*sun)+1.15*fillAt(wet,q+.71*sun)+
                            1.36*fillAt(wet,q+1.55*sun)+1.63*fillAt(wet,q+3.31*sun);
            float clear=exp(-.28*lightLoss);
            float vis=litAir(p,f,ds,farDS);
            float wrap=exp(-.26*fillAt(wet,q+float3(.2,-.21,.49))-.34*fillAt(wet,q+float3(.46,-.75,1.01)));
            tau*=1.-.61*smoothstep(117.,136.55,p.z);
            float tr=exp(-dt*tau);
            float3 jade=float3(.019,.129,.183)+float3(.058,.142,.175)*wrap;
            float3 aerated=float3(.537,.711,.869)*(.406+.39*wrap+.234*fluff);
            float3 gradient=float3(
               fillAt(wet,q+float3(.16,0,0))-fillAt(wet,q-float3(.16,0,0)),
               fillAt(wet,q+float3(0,.16,0))-fillAt(wet,q-float3(0,.16,0)),
               fillAt(wet,q+float3(0,0,.26))-fillAt(wet,q-float3(0,0,.26)));
            float3 norm=-safeUnit(gradient*float3(1.,1.,.29));
            float rough=.22+.13*threads.g;
            float3 ripple=safeUnit(norm+rough*(threads.xyz-.5));
            float flash=pow(saturate(dot(reflect(ray,ripple),sun)),52.);
            float fresnel=.021+.979*pow(1.-abs(dot(ripple,ray)),5.f);
            float3 wetFilm=jade*(.47+.65*wrap)+float3(.27,.292,.36)*fresnel;
            float3 ink=mix(wetFilm,aerated,entrain);
            float slit=rimLight(p,western);
            float shafts=(.036+.38*vis+1.83*slit)*(.22+.78*fluff)*clear;
            ink+=float3(1.36,.837,.362)*shafts*(.39+.49*entrain);
            ink+=float3(1.39,1.04,.68)*flash*clear*(.48+2.14*slit);
            ink+=float3(.44,.486,.563)*primary*sq(comb)*(.1+.31*wrap);
            if(primary>.09 || rim>.12){
                float2 shift=(ripple.xy*.0095+(n.xy-.5)*.008)*f.offsetSize.z;
                uint2 st=uint2(clamp(float2(pixel)+shift,0.f,f.offsetSize.zw-1.));
                float3 behind=rock.read(st).rgb;
                ink=mix(ink,behind*float3(.712,.924,1.05)+float3(.036,.072,.077),
                        (.39*rim+.13*primary)*(1.-heavy));
            }
            inscatter+=T*(1.-tr)*ink;
            mean+=T*(1.-tr)*t;
            T*=tr;
        }
    }
    rgb=rgb*T+inscatter;
    distanceToRock=distanceToRock*T+mean;
    if(drops.w>.00001){
        float3 suspended=(float3(.447,.661,.845)*drops.x+float3(1.,.718,.409)*drops.y)/drops.w;
        float alpha=1.-exp(-drops.w);
        rgb=mix(rgb,suspended,alpha);
        distanceToRock=mix(distanceToRock,min(distanceToRock,drops.z*1000./drops.w),alpha);
    }
}
