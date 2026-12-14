// Surface-bound ink and leaf motion. The same wind moves the shadow caster.
struct Sprig {
    float4 p;
    float4 uv;
    float4 normal;
};
struct Leaf {
    float4 clip [[position]];
    float4 brush;
    float3 normal;
    float3 p;
    float kind [[flat]];
};
inline float3 leafPoint(float t){
    if(t>160.) {
        float dt=t-163.;
        return float3(.225-.0062*dt+.0046*sin(1.33*dt),1.281+.008*dt+.004*cos(dt*.88),
                      -.185+.0014*sin(dt*3.17)+.002*bell((dt-1.74)/.18));
    }
    float a=max(0.,4.54-t);
    float b=max(0.,t-4.54);
    return float3(.108+.039*sin(a*3.31)+.018*a-.008*b,
                  .666+.027*sin(2.44*a)+.006*b,
                  -.102+.096*a+.008*a*a+.003*sin(a*9.7)+.0011*sin(b*5.5));
}
inline float3 leafRot(float3 v,float t){
    if(t>160.){
        float dt=t-163.;
        v.xz=rotate2(v.xz,.104+.071*sin(2.58*dt));
        v.yz=rotate2(v.yz,-.23+.125*sin(3.21*dt+.4));
        v.xy=rotate2(v.xy,-.66+.108*dt+.11*sin(.81*dt));
        return v;
    }
    float h=max(0.,4.54-t);
    v.xz=rotate2(v.xz, -.097+.734*sin(3.41*h)+.056*sin(t*2.8));
    v.yz=rotate2(v.yz,.178+.42*sin(4.2*h)+.367*h);
    v.xy=rotate2(v.xy,.75+.11*cos(t*1.4)+1.77*h-.052*t);
    return v;
}
inline float3 animate(Sprig leaf,constant Lens &v){
    float tm=v.eye.w;
    int k=int(leaf.p.w);
    float3 p=leaf.p.xyz;
    if(k==4 || k==5) return leafPoint(tm)+leafRot(p,tm)*(tm>160.?1.64:1.);
    if(k==8){
        float seed=leaf.uv.z;
        float age=fract(tm/(1.35+.89*seed)+leaf.normal.w);
        float fall=age*age*(.51+seed*.37);
        p+=float3(fall*.013*sin(42.*seed),-.006-.01*age,-fall-.006*age*leaf.uv.y);
        return p;
    }
    float sway=sin(p.x*6.4+3.1*p.y+1.65*tm)+.52*cos(7.1*p.z-.63*tm-.62);
    float gust=.76+.37*sin(.92*tm+1.93*p.y)+.29*sin(2.01*tm-3.47*p.x);
    float u=(k==6||k==7)?.0019:.0072;
    p.x+=u*(p.z+.42)*sway*gust;
    p.z+=.00185*sway*gust*(p.x+.13);
    float flicker=sin(5.8*tm+leaf.normal.w)+.43*sin(8.5*tm-p.x*19.);
    p.xz+=leaf.uv.w*float2(.00167*sway+.0006*flicker,.0021*sway+.0014*flicker)*gust;
    return p;
}
inline float3 sunCoord(float3 p){
    return float3((p.x-.46*(p.y-.59))*.63+.5,.5-(p.z+.42*(p.y-.59))*.89,1.-p.y*.07);
}
vertex float4 towardSun(uint id [[vertex_id]],constant Lens &v [[buffer(0)]],
                        device const Sprig *sprigs [[buffer(1)]]){
    float3 c=sunCoord(animate(sprigs[id],v));
    return float4(c.x*2.-1.,1.-c.y*2.,c.z,1.);
}
vertex Leaf branch(uint id [[vertex_id]],constant Lens &v [[buffer(0)]],
                   device const Sprig *sprigs [[buffer(1)]]){
    Sprig b=sprigs[id];
    float3 p=animate(b,v);
    float3 n=b.normal.xyz;
    if(b.p.w==4.||b.p.w==5.) n=leafRot(n,v.eye.w);
    return {project(p,v),b.uv,n,p,b.p.w};
}
fragment float4 foliage(Leaf i [[stage_in]],constant Lens &v [[buffer(0)]]){
    float seed=i.brush.z;
    float u=i.brush.x,t=i.brush.y;
    float3 view=normalize(v.eye.xyz-i.p);
    float3 light=normalize(float3(-.48,.4,.76));
    float nl=dot(light,i.normal);
    float back=abs(nl);
    float mottled=.5+.5*sin(26.3*i.p.x+12.4*i.p.z+sin(i.p.y*23.)+.6*v.eye.w);
    float bristle=.5+.5*sin(79.*u+12.*t+3.*sin(t*9.+seed*7.)+.27*sin(151.*u));
    float rim=pow(1.-abs(dot(normalize(i.normal),view)),3.);
    float3 c;
    if(i.kind==8){
        if(i.p.z<-.19)discard_fragment();
        float glint=.5+.5*sin(v.eye.w*4.14+i.p.x*27.+seed*53.);
        c=float3(.28,.397,.484)+float3(1.,.805,.538)*pow(glint,6.)*2.61;
        return float4(c,2.);
    }
    if(i.kind==0 || i.kind==5){
        float grit=smoothstep(.41,.92,.56*bristle+.44*mottled);
        c=mix(float3(.009,.015,.017),float3(.081,.039,.021),.42*grit+.38*seed);
        c+=float3(.166,.095,.033)*(.1+.9*grit)*max(0.f,nl)*mottled;
        if(i.kind==5) c+=float3(.257,.113,.018)*(.39+1.19*back);
    } else if(i.kind==1 || i.kind==2){
        float vein=bell(u/.059);
        float tint=saturate(.34*seed+.36*mottled+.22*back+.12*bristle);
        float3 deep=float3(.007,.031,.028);
        float3 lit=float3(.259,.305,.079);
        c=mix(deep,lit,tint*tint)*(.73+.27*back);
        c+=float3(.116,.108,.026)*(.4*vein+.75*rim+t*.25)*(.41+.59*mottled);
        if(i.kind==2) c*=float3(.37,.403,.55);
    } else if(i.kind==3||i.kind==4){
        float veins=abs(sin(atan2(u,t)*4.1555))*length(float2(u,t));
        float fleck=bell(veins/.019);
        float h=saturate(.51*seed+.29*back+.205*mottled+.073*bristle+.092*fleck);
        c=mix(float3(.049,.009,.003),float3(1.08,.321,.039),h*h);
        c*=float3(.94,.74+.25*seed,.59+.38*seed)*(.46+.54*mottled);
        if(i.kind==3)c=mix(c,float3(.063,.131,.081),smoothstep(.4,.99,1.-seed)*.74);
        c+=float3(.28,.154,.027)*rim*mottled;
        if(i.kind==4){
            float rib=bell(u/.053);
            float vein=bell(sin((t-.108*abs(u))*39.87)/.138)*(1.-abs(u)*.8);
            float patina=.5+.5*sin(91.*t+13.*sin(u*5.3+29.*t)+seed*34.);
            float age=saturate(.43+.22*sin(t*8.+u*3.1)+.115*patina+.26*seed);
            float3 ochre=mix(float3(.338,.058,.008),float3(.99,.46,.039),age);
            float shade=.5+.31*back+.23*max(0.f,nl)+.05*bristle;
            c=ochre*shade*(1.-.18*abs(u)*abs(u));
            c+=float3(.28,.164,.038)*(rib+.39*vein+.147*bristle);
            c+=float3(.284,.194,.079)*pow(abs(u),14.)*(.39+.61*mottled);
        }
    } else {
        float ridge=.5+.5*cos(6.283185*u);
        float s=saturate(.31*ridge+.45*max(0.f,nl)+.11*bristle+.09*seed+.061*mottled);
        c=mix(float3(.012,.039,.045),float3(.149,.201,.12),s*s);
        if(i.kind==7)c=c*1.32+float3(.043,.039,.007);
    }
    if(v.eye.w>160.&&(i.kind==4||i.kind==5)) c*=float3(.887,.835,.582);
    c=mix(c,float3(.16,.25,.26),saturate((distance(i.p,v.eye.xyz)-.25)*.132));
    return float4(c,2.);
}
