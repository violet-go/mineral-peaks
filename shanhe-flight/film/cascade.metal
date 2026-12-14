// Warm sky behind the rim, softer than the broken cloud layer in the low valley.
inline float3 highSky(float3 ray,constant Frame &f,texture3d<float> noise) {
    float3 sun=f.lamp.xyz;
    float g=length(ray-sun);
    float k=exp(-g*2.75);
    float alt=smoothstep(-.035,.67,ray.z);
    float3 haze=mix(float3(.78,.49,.326),float3(1.37,.795,.343),k);
    float3 zenith=mix(float3(.158,.27,.43),float3(.33,.472,.626),k);
    float3 s=mix(haze,zenith,sqrt(alt));
    float3 w=float3(-.00117,.00098,.00002)*f.eyeTime.w;
    float3 q=float3(ray.xy/max(.112,ray.z+.109)*float2(.277,.35),.421)+w;
    float4 a=noise.sample(tile,q,level(0));
    float4 b=noise.sample(tile,q*2.73+a.x*.247+.68*w,level(0));
    float4 c=noise.sample(tile,q*6.3+b.x*.17+1.5*w,level(0));
    float body=.49*a.r+.236*b.r+.169*c.r+.105*c.g;
    float cloud=smoothstep(.418,.605,body)*smoothstep(.02,.18,ray.z);
    float rim=bell((body-.47)/.082);
    float3 pearl=mix(float3(.434,.473,.593),float3(1.04,.768,.57),rim*.57+.36*k);
    s=mix(s,pearl,cloud*.73);
    float disc=1.-smoothstep(.008,.0094,g);
    return s+float3(1.,.655,.319)*(.32*k+exp(-g*21.)+7.*disc)*(1.-.71*cloud);
}

// Backlit spindrift at the top of the fall. World coordinates keep the
// billows behind the woodwork and over the river instead of on the glass.
inline float flume(float3 p,float t,texture3d<float> noise) {
    float3 a=(p-float3(53.6,308.,137.7))/float3(13.,9.,7.7);
    float v=dot(a,a);
    float rise=(p.z-139.)-3.*sin(.13*p.x+.62*t);
    float hill=bell(rise/11.)*bell((p.y-317.)/21.)*bell((p.x-47.)/32.);
    if(v>8.0&&hill<.003) return 0.;
    float3 uv=p*float3(.031,.022,.042)-t*float3(-.017,-.023,.057);
    float4 a0=noise.sample(tile,uv,level(0));
    float4 a1=noise.sample(tile,uv*3.69+a0.x*.29,level(0));
    float4 a2=noise.sample(tile,uv*7.07+a1.b*.19,level(0));
    float density=smoothstep(.30,.75,.51*a0.x+.34*a1.y+.15*a2.x);
    float front=bell((p.y-328.)/12.)*bell((p.z-148.)/10.)*bell((p.x-51.)/21.);
    return (.032*exp(-v)+.012*hill+.104*front)*(.21+1.74*density);
}
