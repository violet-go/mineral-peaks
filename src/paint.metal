#include "shared.h"

struct Vertex { packed_float3 p; packed_float3 n; packed_float4 paint; };
struct Raster {
    float4 clip [[position]];
    float3 p;
    float3 n;
    float4 paint;
    float aperture;
};
constexpr sampler stencil(coord::normalized, address::clamp_to_edge, filter::linear, compare_func::greater_equal);
constexpr sampler brush(coord::normalized, address::repeat, filter::linear, mip_filter::linear, max_anisotropy(8));
constexpr sampler tile(coord::normalized,address::repeat,filter::linear);
constexpr sampler edge(coord::normalized,address::clamp_to_edge,filter::linear);
// Linear RGB of the Blender 5.2 guide SUN at 3800 K, normalised by its red channel.
constant float3 keyColor=float3(1.,.621245,.329193);
constant float pi=3.14159265;
constant float nearPlane=.35;
constant float screen=2560.;
constant float aspect=2.35;
inline float sq(float x) { return x*x; }
inline float bell(float x) { return exp(-x*x); }
inline float lum(float3 x) { return dot(x,float3(.2126,.7152,.0722)); }
inline float3 safeUnit(float3 p){return p*rsqrt(max(dot(p,p),1.e-14f));}
inline float3 projectSun(float3 p,constant Frame &f,float4 box){
    float3 rel=p-box.xyz;
    float3 k=f.light.xyz;
    float3 x=normalize(float3(-k.y,k.x,0)), y=cross(k,x);
    return float3(.5+dot(rel,x)/box.w,.5-dot(rel,y)/box.w,.5+dot(rel,k)/5100.);
}
inline float comparison(depth2d<float> tex,float3 q,float meters){
    return tex.sample_compare(stencil,q.xy,q.z+meters/5100.);
}
inline float sunlight(float3 p,float3 n,constant Frame &f,depth2d<float> a,depth2d<float> b){
    float3 q=projectSun(p+n*.062,f,f.nearLight);
    float2 border=abs(q.xy-.5);
    float inner=1-smoothstep(.435,.493,max(border.x,border.y));
    float value=0;
    if(inner>.001){
        float w=(1.08+.0011*distance(p,f.eyeTime.xyz))/float(a.get_width());
        float3 dx=float3(w*.96,w*.3,0),dy=float3(-w*.3,w*.96,0);
        value=.25*(comparison(a,q+dx,.047)+comparison(a,q-dx,.047)+
                   comparison(a,q+dy,.047)+comparison(a,q-dy,.047));
    }
    if(inner<.999){
        float3 s=projectSun(p+n*.48,f,f.farLight);
        float extent=max(abs(s.x-.5),abs(s.y-.5));
        float farVis=mix(comparison(b,s,.39),.93,smoothstep(.4,.5,extent));
        value=mix(farVis,value,inner);
    }
    return value;
}
vertex float4 shadowVertex(uint vid [[vertex_id]], uint inst [[instance_id]],
                 device const Vertex *vs [[buffer(0)]],device const float4x4 *models [[buffer(1)]],
                 constant Frame &f [[buffer(2)]]){
    float3 p=(models[inst]*float4(float3(vs[vid].p),1.)).xyz;
    float3 s=projectSun(p,f,f.flags.y<1.5?f.nearLight:f.farLight);
    return float4(2*s.x-1,1-2*s.y,s.z,1);
}
kernel void gatherSky(uint2 id [[thread_position_in_grid]],constant Frame &f [[buffer(0)]],
                 device const Vertex *vs [[buffer(1)]],device const float4x4 *models [[buffer(2)]],
                 device float2 *sky [[buffer(3)]],constant uint& count [[buffer(4)]],
                 depth2d<float> close [[texture(0)]],depth2d<float> farMap [[texture(1)]]){
    float4x4 model=models[id.y];
    Vertex vertexData=vs[id.x];
    float3 p=(model*float4(float3(vertexData.p),1)).xyz;
    float3 n=safeUnit((model*float4(float3(vertexData.n),0)).xyz);
    float3 q=projectSun(p+n*.058,f,f.nearLight);
    float2 edge=abs(q.xy-.5);
    float nearWeight=1.-smoothstep(.424,.489,max(edge.x,edge.y));
    float3 s=projectSun(p+n*.39,f,f.farLight);
    float d=max(abs(s.x-.5),abs(s.y-.5));
    float background=mix(comparison(farMap,s,.36),.94,smoothstep(.41,.495,d));
    float unblocked=mix(background,comparison(close,q,.042),nearWeight);
    float w=.15+.85*max(0.f,dot(f.light.xyz,n));
    uint at=id.y*count+id.x;
    float2 tally=f.flags.w==0?float2(0):sky[at];
    sky[at]=tally+w*float2(unblocked,1.);
}
vertex Raster worldVertex(uint vid [[vertex_id]],uint inst [[instance_id]],
                 device const Vertex *vs [[buffer(0)]],device const float4x4 *models [[buffer(1)]],
                 constant Frame &f [[buffer(2)]],device const float2 *sky [[buffer(3)]],
                 constant uint& count [[buffer(4)]]){
    Vertex v=vs[vid];
    float4x4 model=models[inst];
    float3 local=float3(v.p);
    float3 p=(model*float4(local,1)).xyz;
    float4 paint=float4(v.paint);
    int kind=int(paint.w);
    if(kind==8){
        float tim=f.eyeTime.w, s=paint.y;
        float u=s-tim;
        float amp=smoothstep(-.9,3.7,s);
        p.xy+=amp*float2(.38*sin(u*3.1+.29*p.x)+.128*sin(8.71*u+paint.w*42),
                        .34*cos(2.7*u+paint.x*1.7)+.14*sin(u*6.4+paint.w*27));
    }
    if(kind==9){
        float seed=fract(paint.w);
        float stage=floor(paint.z);
        float life=1.25+.68*seed;
        float phase=fract(paint.y+f.eyeTime.w/life);
        float end=2.*fract(paint.z);
        float age=(phase+.015*end)*life;
        float angle=seed*267.58;
        float speed=(2.17+seed*4.71);
        float rise=stage>1.5?3.85+3.87*seed:2.91+seed*4.6;
        p+=float3(age*speed*cos(angle),-age*(3.2+speed*abs(sin(angle))),age*(rise-4.905*age));
        p.x+=paint.x*seed*.053;
        paint.y=phase;
        paint.z=end;
    }
    if(kind==2||kind==3){
        float a=sin(f.eyeTime.w*1.84+p.y*.16+model[3].x*.84);
        float b=sin(f.eyeTime.w*2.11+p.x*1.39+p.z*.77);
        float flex=(a*.042+b*.019)*max(0.f,local.z)*smoothstep(.8,6.,length(model[2].xyz));
        p+=float3(flex,-flex*.24,flex*.33);
    }
    float3 viewPos=p;
    if(f.flags.x>.5) viewPos.z=-viewPos.z;
    float3 delta=viewPos-f.eyeTime.xyz;
    float d=dot(delta,f.forwardH.xyz);
    float x=dot(delta,f.rightF.xyz), y=dot(delta,f.upExposure.xyz);
    float2 jitter=f.offsetSize.xy/f.offsetSize.zw;
    float4 pos=float4(x*f.rightF.w*2./screen-2*jitter.x*d,
                y*f.rightF.w*2.*aspect/screen+(1.-2.*f.forwardH.w*aspect/screen+2*jitter.y)*d,
                nearPlane,d);
    float3 n=float3(v.n);
    float3 nw=n.x*model[0].xyz/dot(model[0].xyz,model[0].xyz)+
              n.y*model[1].xyz/dot(model[1].xyz,model[1].xyz)+
              n.z*model[2].xyz/dot(model[2].xyz,model[2].xyz);
    float2 ambient=(kind==8||kind==9)?float2(1):sky[count*inst+vid];
    return {pos,p,safeUnit(nw),paint,(ambient.x+.39)/(ambient.y+.56)};
}

// A projected knife print in the two planes that meet along a vertical joint.
// Weighting by the undisturbed normal prevents stretched bristles at corners.
inline float4 marks(texture2d<float> paint,float3 p,float3 n,float size){
    float3 w=pow(abs(n)+.024f,4.f);
    w/=dot(w,float3(1));
    float3 q=p/size;
    float4 xy=paint.sample(brush,q.xy+float2(.19,.72));
    float4 xz=paint.sample(brush,q.xz+float2(.58,.29));
    float4 yz=paint.sample(brush,q.yz+float2(.08,.39));
    return yz*w.x+xz*w.y+xy*w.z;
}
inline float hammered(float3 n,float3 tangent,float3 view,float3 sun,float roughV,float roughU){
    float3 h=safeUnit(view+sun);
    float3 b=safeUnit(cross(n,tangent));
    float3 a=cross(b,n);
    float nh=max(.03,dot(n,h));
    float d=sq(dot(a,h)/roughU)+sq(dot(b,h)/roughV)+nh*nh;
    return min(7.f,1./(pi*roughU*roughV*d*d));
}
// Cleavage is indexed by the material point. One cut can span several hundred
// triangles and the field is continuous through the seams in the ring topology.
inline float2 quarry(float2 p){
    float3 q=fract(float3(p.xyx)*float3(.1031,.103,.0973));
    q+=dot(q,q.yzx+33.33);
    return fract((q.xx+q.yz)*q.zy);
}
inline float4 joint(float2 p){
    float2 cell=floor(p);
    float2 t=fract(p);
    float d=99.,d2=99.;
    float2 stamp=0.,delta=0.;
    for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++){
        float2 at=float2(x,y);
        float2 h=quarry(at+cell);
        float2 dp=at+.19+.62*h-t;
        float e=dot(dp,dp);
        if(e<d){d2=d;d=e;stamp=h;delta=dp;}
        else d2=min(d2,e);
    }
    return float4(stamp,sqrt(d2)-sqrt(d),delta.x);
}
inline float3 mountain(Raster i,float3 n,float3 v,float vis,constant Frame &f,
                    texture2d<float> pigment,texture3d<float> noise,
                    texture2d_array<float> swatches,texture2d_array<float> relief){
    float3 p=i.p;
    float type=fract(i.paint.w);
    float ao=i.paint.z;
    float shoulder=(1.-smoothstep(118.,150.,p.y))*smoothstep(23.,36.,p.x);
    float3 sediment=float3(p.x-.34*p.z,p.y+.124*p.z,p.z);
    float4 broad=noise.sample(tile,sediment*float3(.0038,.0045,.0043)+type);
    float4 band=noise.sample(tile,(sediment+6*broad.brg)*float3(.015,.019,.008));
    float4 grain=noise.sample(tile,sediment*float3(.061,.053,.037)+.054*band.b);
    float3 bent=sediment+float3(broad.rg*3.7+band.rb*.48,3.27*broad.g+band.r);
    float4 big=marks(pigment,bent*float3(1.06,1.13,.61),n,103.);
    float4 fine=marks(pigment,sediment+.047*grain.bgr,n,20.);
    float2 uv=float2(.95*p.x+.27*p.y-.41*p.z,p.z+.27*p.y)*float2(.171,.073);
    uv+=.83*broad.xy+.29*band.rg+.092*big.rg+.062*grain.yx;
    float4 cut=joint(uv);
    float4 knife=pigment.sample(brush,uv*float2(.091,.142)+.0011*grain.rg);
    float4 blade=.49*big+.28*fine+.23*knife;
    float charge=blade.x-.51;
    float tooth=blade.y-.5;
    float altitude=smoothstep(12.,128.,p.z);
    float facing=dot(n,f.light.xyz);
    float slant=max(0.f,facing);
    float rim=pow(1.-saturate(dot(n,v)),3.f);
    float edgeFacing=saturate(dot(n,normalize(float3(-.86,-.32,.42))));
    float skylight=saturate(n.z*.51-.22*n.x-.26*n.y);
    float light=saturate((1.28*slant+.37*rim)*vis+.38*skylight+.18*edgeFacing);
    float lift=max(smoothstep(.18,.61,light),shoulder*(.47+.32*edgeFacing));
    float3 u=safeUnit(cross(n,float3(-.31,.02,1)));
    float3 t=safeUnit(cross(u,n));
    float2 dh=(blade.zw-.5)*1.17+.63*(knife.zw-.5)+.24*(cut.xy-.5);
    float3 sn=normalize(n+lift*(u*dh.x+t*dh.y)*1.61);
    float facet=saturate(dot(sn,f.light.xyz));
    float a=.57*broad.g+.16*band.y+.11*big.y+.16*cut.x+.046*n.z+.053*light+.15*tooth;
    float e=.56*broad.x+.17*band.r+.21*cut.y+.06*big.x+
            .124*n.z+.14*(altitude-.72)+.33*(type-.43);
    // The exposed seam on the foreground shoulder changes mineral along its dip.
    float stripe=.057*(p.x-49)-.036*(p.z-90)+.052*(p.y-88);
    float lens=.54*band.r+.29*cut.y+.17*big.g;
    a=mix(a,.41*lens+.412*abs(sin(stripe*2.72-.41))+.045*cut.x+.14*max(0.f,p.x-54.)*.11,shoulder);
    e=mix(e,.36*lens+.37*cos(3.43*stripe+1.73)+.27,shoulder);
    float warm=smoothstep(.604,.651,a);
    float green=smoothstep(.429,.496,e);
    float blue=smoothstep(.27,.68,.41*broad.y+.29*band.g+.18*blade.y-.118*n.z+.12*cut.x);
    float3 indigo=float3(.015,.043,.085);
    float3 azurite=mix(float3(.018,.072,.149),float3(.012,.073,.318),blue);
    float3 verdigris=mix(float3(.036,.121,.135),float3(.065,.309,.231),
                         saturate((broad.r-.21)*1.62+.45*charge));
    float3 earth=mix(float3(.147,.084,.045),float3(.437,.246,.108),big.x);
    float3 stone=mix(mix(azurite,verdigris,green),earth,warm);
    float2 rest=float2(p.x+.39*p.y-.12*p.z,-p.z+.24*p.y);
    float2 st=rest*mix(.0156,.0326,shoulder)+.028*broad.xy+.003*band.rg+.083*type;
    float2 small=rest*.059+float2(.034*band.r,.046*broad.g);
    float3 pb=swatches.sample(brush,st,0).rgb;
    float3 pg=swatches.sample(brush,st,1).rgb;
    float3 po=swatches.sample(brush,st,2).rgb;
    float3 pd=swatches.sample(brush,st,3).rgb;
    float4 reliefA=relief.sample(brush,st,0);
    float4 reliefB=relief.sample(brush,st,1);
    float4 reliefC=relief.sample(brush,st,2);
    float4 pressure=mix(mix(reliefA,reliefB,green),reliefC,warm);
    float4 grit=relief.sample(brush,small,3);
    float3 ground=mix(mix(pb,pg,green),po,warm);
    float bump=pressure.z-.5;
    float3 anchor=mix(pd,ground,saturate(.33+.73*lift+.36*shoulder));
    float3 coat=mix(stone,anchor,.67);
    float3 knifeNormal=normalize(sn+lift*(u*(pressure.x-.5)+t*(pressure.y-.5))*1.26);
    facet=saturate(dot(knifeNormal,f.light.xyz));
    stone=mix(stone,coat,.91);
    float plane=saturate(.52+.34*n.z-.20*n.y-.21*n.x+.18*(cut.y-.5));
    float3 glaze=mix(indigo,float3(.074,.046,.039),.32*warm);
    float3 ambient=mix(glaze,stone,.08+.37*plane+.25*lift+.22*shoulder)*
                   float3(.78,.87,1.08)*(.34+.72*plane)*ao;
    float gap=smoothstep(.001,.061,cut.z);
    float breakUp=smoothstep(.036,.095,abs(band.b-.397+.14*(grain.g-.5)));
    float striae=(.37*(grain.x-.49)+.51*charge+.48*tooth+.21*(breakUp-.82)+.36*(cut.x-.52));
    ambient*=1.+striae*(.18+.78*lift);
    float3 base=stone*max(.31,.92+striae*.83+charge*.67);
    float3 lightColor=keyColor*f.light.w;
    float3 direct=base*lightColor*vis*(.37*slant+1.74*facet)*(.43+.6*ao);
    float scumble=smoothstep(.51,.714,blade.x+.14*grain.b+.14*tooth);
    float3 bounced=base*float3(.84,.86,.98)*(.14+.87*shoulder)*(.27+edgeFacing)*lift;
    direct+=lift*scumble*float3(.042,.036,.021)*(1.4*facet+.41);
    float chips=smoothstep(.677,.835,grain.g*.48+blade.x*.29+band.y*.23);
    float line=bell((band.b-.367+.052*(grain.r-.5))/.009);
    float lip=saturate(.83*rim+.32*max(n.z,0.f)+.41*line+.22*warm);
    float metal=vis*lift*saturate((lip*.31+.32*chips+.16*line)*scumble+.18*chips*lip);
    float glint=hammered(sn,t,v,f.light.xyz,.138,.43);
    float3 gold=float3(1.,.55,.16)*metal*(.59+glint*.68+1.87*rim)*f.light.w;
    float vein=bell((cut.z-.041)/.012)*step(0.,cut.w)*smoothstep(.47,.69,grain.r+.16*tooth);
    float bevel=lift*max(0.,dh.x*1.6-dh.y*.89);
    float3 bed=ambient+direct+bounced;
    float illumination=saturate(.32+.63*plane+.46*lift);
    float3 fresco=anchor*(.16+.8*illumination)*(.56+.61*ao);
    fresco*=.78+.27*cut.y+.22*n.z+.26*edgeFacing;
    float3 flake=fresco*(.42+.86*lift)*float3(.89,.917,.994);
    bed=mix(bed,flake,saturate(.26+.32*lift+.22*shoulder));
    bed*=1.+lift*(bump*.68+.29*(grit.z-.5));
    float gouge=smoothstep(.613,.89,pressure.z);
    gold+=float3(1.12,.643,.174)*(.29+.71*vis)*(pressure.w*.54+gouge*.19)*lift;
    bed*=1.-(.07+.28*lift)*(1.-gap);
    bed+=float3(.122,.086,.061)*bevel*(.18+vis*.69);
    float2 strokeUV=float2(p.x-.58*p.z+.33*p.y,-p.z+.12*p.y);
    float4 dab=pigment.sample(brush,strokeUV*float2(.0184,.0102)+.013*band.xy+.001*grain.gb);
    float4 stria=pigment.sample(brush,strokeUV*float2(.045,.026)+.016*broad.gr);
    float bladeLip=max(0.f,.98*(dab.z-.5)-.51*(dab.w-.5)+.62*(stria.z-.5));
    float load=lift*(.52+.48*shoulder);
    bed*=1.+load*(.47*(dab.x-.5)+.39*(stria.x-.5)+.83*(pressure.b-.5)+.28*(grain.r-.5));
    bed+=load*(.21*bladeLip+.081*max(0.f,grit.r-.54))*float3(1.,.61,.27);
    gold+=float3(.78,.449,.151)*smoothstep(.31,.53,bladeLip)*load*
            (.24+.76*vis)*smoothstep(.47,.68,grain.g);
    gold+=float3(.68,.39,.11)*(vein+.32*line)*lift*(.18+.7*vis);
    float3 rimLight=float3(1.,.578,.191)*vis*rim*(.21+.72*slant)*(.47+scumble);
    return max(float3(.001),bed+gold+rimLight);
}
fragment float4 pigment(Raster i [[stage_in]],constant Frame &f [[buffer(0)]],
                    depth2d<float> ds [[texture(0)]],depth2d<float> farDS [[texture(1)]],
                    texture2d<float> paint [[texture(2)]],texture3d<float> field [[texture(3)]],
                    texture2d_array<float> swatches [[texture(4)]],texture2d_array<float> relief [[texture(5)]]){
    if(f.flags.x>.5&&i.p.z<0) discard_fragment();
    float3 eye=f.eyeTime.xyz;
    if(f.flags.x>.5) eye.z=-eye.z;
    float3 view=safeUnit(eye-i.p);
    float3 n=safeUnit(i.n);
    if(dot(n,view)<0) n=-n;
    float vis=sunlight(i.p,n,f,ds,farDS);
    float3 c;
    int mat=int(i.paint.w);
    if(mat==0){
        c=mountain(i,n,view,vis,f,paint,field,swatches,relief);
    }else{
        float tone=fract(i.paint.w);
        float ao=i.paint.z;
        float nl=max(0.f,dot(n,f.light.xyz));
        float3 k=keyColor*vis*f.light.w;
        float rim=pow(1.-saturate(dot(n,view)),3.f);
        float2 uv=i.paint.xy;
        float4 blade=paint.sample(brush,uv.yx*float2(.73,.17)+tone);
        float fleck=blade.x-.5;
        float bal=saturate(.54+.4*n.z-.17*n.y);
        float3 base=float3(0);
        float3 sky=float3(.43,.56,.76)*(.52+.64*bal);
        if(mat==1){
            float4 fibre=field.sample(tile,float3(uv.x*.39,uv.y*.21,tone));
            float furrow=fibre.r*.55+blade.r*.45;
            base=mix(float3(.039,.017,.011),float3(.23,.114,.053),saturate(furrow+tone-.56));
            float etch=smoothstep(.45,.72,furrow);
            float side=saturate(dot(n,float3(-.89,-.23,.32)));
            float ridge=pow(saturate(fibre.g*.7+blade.x*.52),3.f);
            float2 barkUV=float2(uv.y*.088,-uv.x*.36)+.015*fibre.rg;
            float3 bark=swatches.sample(brush,barkUV,4).rgb;
            float4 comb=relief.sample(brush,barkUV,4);
            float3 daylight=float3(.87,.453,.15)*side*side*(.04+ridge*.33+.74*max(0.f,comb.z-.5));
            c=mix(base,bark,.68)*(sky*.78+k*(nl*2.7*(.52+etch)+.21*etch)+side*.89)+
                k*rim*(.21+etch)*float3(.83,.61,.26)+daylight;
            float crest=smoothstep(.43,.82,comb.b+.21*blade.x);
            c*=.63+.69*crest;
            c+=float3(.66,.274,.063)*smoothstep(.72,.93,comb.r)*side*(.31+vis);
        }else if(mat==2||mat==3){
            float tint=saturate(.85*tone+.18*ao+.12*fleck);
            if(mat==2){
                base=mix(float3(.009,.029,.039),float3(.075,.173,.097),tint);
            }else{
                base=mix(float3(.298,.021,.009),float3(.699,.191,.018),tint);
            }
            float transmission=saturate(-dot(f.light.xyz,n)*.86+.27);
            float sparkle=smoothstep(.63,.947,ao)*(.49+tone*.69);
            float3 edgeColor=mat==2?float3(.53,.366,.074):float3(.82,.363,.074);
            c=base*sky*(.38+.98*ao)+base*k*(nl*2.35+transmission*1.36);
            float against=saturate(-n.x*.77+n.z*.63+.12);
            float3 gilt=float3(1.,.64,.22)*pow(against,2.3f)*(.33+.62*vis);
            c+=(k+gilt)*edgeColor*(transmission+.54*nl)*sparkle*(.77+rim*1.4)*1.87;
            if(mat==2){
                float bearing=.5+.5*cos(i.p.x*.72+i.p.y*.62+i.p.z*.89);
                c+=float3(.89,.462,.107)*sparkle*pow(ao,3.f)*(bearing*.46+.77*vis)*(.53+against);
            }
        }else{
            float4 fibres=field.sample(tile,float3(uv.x*.036,uv.y*1.37,tone*3));
            float mark=(fibres.g-.5)*.37+fleck*.26;
            if(mat==4) base=mix(float3(.142,.038,.012),float3(.44,.152,.041),.78*tone+mark);
            else if(mat==5) base=mix(float3(.023,.056,.086),float3(.152,.186,.217),tone+mark);
            else if(mat==6) base=float3(.74,.348,.064);
            else base=mix(float3(.145,.122,.091),float3(.38,.301,.206),tone+mark);
            float phong=pow(saturate(dot(n,safeUnit(f.light.xyz+view))),mat==6?33.f:14.f);
            float side=saturate(-.91*n.x-.22*n.y+.44*n.z);
            float3 reach=keyColor*(.34+.58*vis)*side*side;
            c=base*(sky*float3(.76,.74,.78)+k*nl*3.7+reach*1.8)+
              (k+reach)*(phong*(mat==6?1.67:.184)+.23*rim)*(.84+mark);
        }
        c=max(float3(.001),c*ao);
    }
    float contact=smoothstep(.12,.86,i.aperture);
    c*=mix(.48+.68*contact,1.,saturate(.83*vis*dot(n,f.light.xyz)));
    c+=float3(.012,.0045,.0024)*(1.-contact);
    if(f.flags.x>.5) c=mix(c,float3(.289,.348,.429),1-exp(-.00083*distance(i.p,eye)));
    return float4(c,1.);
}

// Accumulate optical thickness, cool water, warm reflections and their first
// depth moment. Traversing the interlaced sheets in any order gives the same spray.
inline float4 mistLayer(Raster i,constant Frame &f,float cool,float sun,float tau){
    if(f.flags.x>.5){
        float alpha=1-exp(-tau);
        return float4((float3(.48,.71,1.)*cool+keyColor*sun)*alpha,alpha);
    }
    return float4(cool,sun,distance(i.p,f.eyeTime.xyz)*.001f,1.)*tau;
}
fragment float4 silk(Raster i [[stage_in]],constant Frame &f [[buffer(0)]],
                    depth2d<float> ds [[texture(0)]],depth2d<float> farDS [[texture(1)]],
                    texture2d<float> paint [[texture(2)]],texture3d<float> field [[texture(3)]]){
    if(f.flags.x>.5&&i.p.z<0) discard_fragment();
    float time=f.eyeTime.w;
    if(i.paint.w>=9.){
        float progress=i.paint.y;
        float alpha=smoothstep(0.,.07,progress)*(1.-smoothstep(.49,.94,progress));
        alpha*=1.-smoothstep(.14,.99,abs(i.paint.x));
        alpha*=.35+.31*fract(i.paint.w);
        if(alpha<.021) discard_fragment();
        float sun=sunlight(i.p,float3(0,-1,0),f,ds,farDS);
        return mistLayer(i,f,.61+.51*sun,.31+.64*sun,alpha*.78);
    }
    float seed=fract(i.paint.w),s=i.paint.y;
    float u=i.paint.x,w=i.paint.z;
    float distanceFromLip=s-time;
    float3 q=float3(u*w*.044+seed, distanceFromLip*.136,seed*.57);
    float4 a=field.sample(tile,q);
    float4 b=field.sample(tile,q*float3(3.7,1.87,1.)+a.b*.048);
    float4 c=paint.sample(brush,float2(u*w*.193,distanceFromLip*.26)+a.g*.024);
    float fibre=.36*a.g+.29*b.r+.35*c.r;
    float cap=1-smoothstep(.65,.98,abs(u)+.16*(a.g-.48));
    float veil=smoothstep(.13,.59,fibre+.085*sin(u*w*7.8+.41*s));
    float toward=1-smoothstep(7.78,8.85,s);
    float back=smoothstep(-1.83,-.78,s);
    float split=saturate(.32+.69*sin(1.58*u*w+.76*s+seed*9.)+.59*(b.r-.5));
    float arc=bell((s-3.43)/.155)+bell((s-6.29)/.163);
    float coverage=cap*back*toward*(.027+.48*veil+.18*arc)*mix(.632,.92,saturate(w))*(.34+.76*split);
    if(coverage<.001) discard_fragment();
    float vis=sunlight(i.p,float3(0,-1,0),f,ds,farDS);
    float flume=smoothstep(.59,.76,fibre)+.3*b.g+.21*bell((s-.29)/.39);
    float body=.08+.234*veil+.31*flume+.28*arc+.21*split;
    float sun=vis*(.107+.28*flume)*(.4+.66*veil);
    float sparkle=smoothstep(.65,.78,fibre)*(.31+.85*vis);
    return mistLayer(i,f,body+sparkle*.26,sun+sparkle*.81,coverage);
}

// Distant broken cloud cover. Direction lives on the sky hemisphere, independent of the lens.
inline float3 sky(float3 ray,constant Frame &f,texture3d<float> noise){
    float3 s=f.lamp.xyz;
    float a=distance(ray,s);
    float forward=exp(-a*3.21);
    float altitude=smoothstep(-.05,.42,ray.z);
    float3 top=mix(float3(.358,.216,.279),float3(.29,.36,.538),altitude);
    float3 low=mix(float3(.84,.466,.278),float3(1.17,.602,.229),forward);
    float3 tint=mix(low,top,smoothstep(-.01,.245,ray.z))+float3(1,.49,.16)*.29*forward;
    float3 wind=float3(f.eyeTime.w*.00081,.00134*f.eyeTime.w,0.);
    float3 uv=float3(ray.xy/max(.071,ray.z+.038)*float2(.516,.57),.42)+wind;
    float4 large=noise.sample(tile,uv,level(0));
    float4 mid=noise.sample(tile,uv*2.7+large.x*.146+.64*wind,level(0));
    float4 fine=noise.sample(tile,uv*7.11+.317*mid.z,level(0));
    float g=.48*large.x+.22*mid.x+.16*fine.x+.065*mid.g+.075*fine.g;
    float cloud=smoothstep(.471,.489,g)*smoothstep(.044,.151,ray.z);
    float3 grey=mix(float3(.193,.119,.136),float3(.458,.184,.11),forward);
    float3 edgeLight=float3(.631,.361,.187)*(1.-smoothstep(.433,.507,g));
    tint=mix(tint,grey+edgeLight,cloud*.94);
    tint+=float3(1.7,.83,.181)*bell((g-.474)/.013)*forward*smoothstep(.051,.125,ray.z);
    float disk=1.-smoothstep(.0082,.0092,a);
    return tint+float3(1.,.678,.31)*(7.4*disk+.48*exp(-a*8.3)+1.1*exp(-a*28.))
                *(1.-.83*cloud);
}

inline float riverBend(float y){
    float k=max(75.f,y);
    return -.303*k+(.078+.032*cos(k*.018))*k*sin(4810./k-5.78)+10.*sin(1961./k-5.4);
}
// Deep-water dispersion. Fade frequencies that would cross a pixel in less than
// one half-period when the river is viewed at grazing incidence.
inline float3 ripples(float2 p,float time,float footprint){
    float3 h=0.;
    for(int i=0;i<8;i++){
        float k=.83*pow(1.489,float(i));
        float angle=.94+.59*sin(i*3.32+.38);
        float2 axis=float2(cos(angle),sin(angle));
        float phase=dot(p,axis)*k+time*sqrt(9.81*k)+i*4.75;
        float amplitude=.024*(1.-smoothstep(1.12,3.12,footprint*k))/pow(k,1.29f);
        h+=amplitude*float3(sin(phase),axis*(k*cos(phase)));
    }
    return h;
}
inline float3 current(float3 p,float3 ray,float2 uv,constant Frame &f,
                 texture2d<float> reflection,texture3d<float> noise,texture2d<float> brushTex,
                 depth2d<float> a,depth2d<float> b,float bank){
    float t=f.eyeTime.w;
    float vis=sunlight(p,float3(0,0,1),f,a,b);
    float footprint=distance(p,f.eyeTime.xyz)*screen/(f.rightF.w*f.offsetSize.z*max(.035f,-ray.z));
    float3 crest=ripples(p.xy,t,footprint);
    p+=ray*(crest.x/min(-.047f,ray.z));
    float2 d=p.xy;
    float4 slow=noise.sample(tile,float3(d*float2(.008,.029)+t*float2(.0004,.0045),.3),level(0));
    float4 wave=noise.sample(tile,float3(d*float2(.023,.179)+t*float2(.002,-.027),.741+t*.0017),level(0));
    float4 lace=noise.sample(tile,float3(d*float2(.123,.547)+t*float2(-.009,.083),.19),level(0));
    float dist=distance(p,f.eyeTime.xyz);
    float resolve=1.-smoothstep(258.,861.,dist);
    float sx=(slow.x-.5)*.13+(wave.g-.5)*.059+(lace.x-.5)*.062*resolve-crest.y*.79;
    float sy=(slow.g-.5)*.13+(wave.x-.5)*.18+(lace.g-.5)*.079*resolve-crest.z*.79;
    float3 n=normalize(float3(sx,sy,1.));
    float2 bendUV=(float2(sx,sy)+.36*float2(sy,sx))*float2(.059,.163);
    float4 refl=reflection.sample(edge,uv+bendUV,level(0));
    float3 murk=float3(.009,.041,.084);
    float3 glaze=mix(float3(.586,.511,.354),refl.rgb,refl.a);
    float fresnel=.148+.54*pow(1.-saturate(dot(n,-ray)),3.2f);
    float3 water=mix(murk,glaze,fresnel)+float3(.011,.03,.049)*wave.r;
    float path=riverBend(p.y);
    float knot=(p.x-path)/(max(93.f,p.y)*.156);
    float4 lineNoise=noise.sample(tile,float3(p.y*.0011,knot*.084-.032,t*.00176),level(0));
    float ribbon=knot+.065*sin(.071*p.y+.21*t)+.21*(lineNoise.r-.5)+.039*(slow.r-.5)+.007*wave.g;
    ribbon+=.136*crest.x+.014*resolve*(wave.g-.5);
    float drift=.005*t+.088*sin(.019*p.y+.034*t);
    float strands=0.;
    for(int j=0;j<10;j++){
        float x=float(j);
        float offset=.752*sin(x*34.21+.056)+.026*cos(17.64*x);
        float a0=ribbon+drift*(.67+.56*sin(x*34.1))-offset+.127*sin(4.52*x+p.y*.046-t*.143);
        a0+=.037*cos(p.y*.119+x*7.53+.16*t)+.024*wave.r;
        float width=(.00164+.00371*sq(cos(17.43*x)))*(.84+.41*slow.r)*(1.+.0014*dist);
        float release=.53+.21*sin(.093*p.y+x*2.23-t*.41)+.17*sin(6*x+.031*p.y+t*.24);
        strands+=bell(a0/width)*smoothstep(.26,.59,release+.43*(lineNoise.r-.5));
    }
    float filament=brushTex.sample(tile,float2(ribbon*.64,p.y*.0027+t*.0031),level(1.75)).x;
    float surge=bell((ribbon+.018*sin(p.y*.22+t*.34))/.33);
    float3 halfLight=safeUnit(f.lamp.xyz-ray);
    float spec=bell((halfLight.x+sx)/.16)*bell((halfLight.y+sy)/.128);
    float sheen=pow(saturate(dot(reflect(ray,n),f.lamp.xyz)),31.);
    float glitter=smoothstep(.56,.774,.51*wave.g+.31*lace.g+.18*filament);
    float3 tangent=safeUnit(float3(1.,0.,-sx));
    float foil=hammered(n,tangent,-ray,f.lamp.xyz,.07,.32);
    float broken=smoothstep(.11,.67,.62+.31*crest.z+.76*(wave.g-.5)+.4*(filament-.5));
    float gold=(strands*(1.23+.74*filament)*broken+glitter*(.13+1.56*surge)+spec*.68+.22*sheen+.19*foil*glitter);
    gold*=.36+.64*vis;
    water+=float3(1.57,.78,.163)*gold*(.57+.54*f.lamp.w);
    float foam=1.-smoothstep(.056,1.76,bank);
    water+=float3(.091,.147,.152)*foam*(wave.r+lace.g);
    return water;
}
inline float litAir(float3 p,constant Frame &f,depth2d<float> a,depth2d<float> b){
    float3 q=projectSun(p,f,f.nearLight);
    if(max(abs(q.x-.5),abs(q.y-.5))<.48) return comparison(a,q,.053);
    q=projectSun(p,f,f.farLight);
    if(max(abs(q.x-.5),abs(q.y-.5))>.488) return .91;
    return comparison(b,q,.28);
}
// Optical path through a bundle of nearly parallel openings above the valley.
// Integrate a Gaussian cross-section analytically so thin sunbeams do not step
// between raymarch samples. Depth truncates the integral at the first real hit.
inline float aperture(float3 ray,float travel,float3 eye,float3 origin,float3 d,float radius){
    float3 p=eye-origin;
    float b=dot(ray,d);
    float c=dot(p,ray), e=dot(p,d);
    float denominator=max(.012f,1.-b*b);
    float t=(b*e-c)/denominator;
    float along=e+t*b;
    float3 nearest=p+ray*t-d*along;
    float r=radius*(.78+.002*max(along,0.f));
    float body=exp(-dot(nearest,nearest)/(r*r));
    float window=smoothstep(-46.,26.,along)*(1.-smoothstep(179.,341.,along));
    float h=r*1.57/float(sqrt(denominator));
    float visible=smoothstep(-h,h,travel-t)*smoothstep(-h,h,t);
    return visible*window*body;
}
inline float3 shafts(float3 ray,float travel,constant Frame &f){
    float3 eye=f.eyeTime.xyz;
    float3 first=float3(-272.,458.,143.);
    float3 axis=normalize(float3(.843,-.487,-.257));
    float shift=sin(f.eyeTime.w*.21)*1.6;
    float width=.71+.35*f.lamp.w;
    float a=aperture(ray,travel,eye,first+float3(0.,0.,shift),axis,5.6*width);
    float b=aperture(ray,travel,eye,first+float3(1.,-2.,shift+7.8),axis,1.64*width);
    float c=aperture(ray,travel,eye,first+float3(1.,-2.,shift+11.3),axis,1.17*width);
    float d=aperture(ray,travel,eye,first+float3(0.,3.,-19.+shift),axis,8.61*width);
    float haze=aperture(ray,travel,eye,first,axis,28.);
    float faint=aperture(ray,travel,eye,float3(-365.,627.,127.),axis,17.);
    return float3(1.,.491,.139)*(.34+.66*f.lamp.w)*(.51*a+.218*b+.133*c+.146*d+.071*haze+.089*faint);
}
inline float3 air(float3 bed,float3 ray,float lengthRay,constant Frame &f,
                  depth2d<float> a,depth2d<float> b,texture3d<float> noise){
    float time=f.eyeTime.w;
    float angle=distance(ray,f.lamp.xyz);
    float sunFacing=exp(-2.65*angle);
    float3 dusk=float3(.086,.157,.29);
    float3 horizon=mix(float3(.322,.371,.486),float3(1.04,.501,.222),sunFacing);
    float3 shade=mix(dusk,horizon,smoothstep(183.,1460.,min(lengthRay,1520.f)));
    float3 scatter=0.;
    float T=1.;
    float farLimit=min(lengthRay,1210.f);
    // Integrate denser mist and light occlusion along the actual eye ray. No random per-frame offsets.
    constexpr int steps=88;
    float dt=farLimit/steps;
    float3 wind=float3(.0087*time,-.0031*time,.00086*time);
    for(int j=0;j<steps;j++){
        float r=(j+.5)/steps;
        float d=farLimit*r*(.55+.45*r);
        float ds=dt*(.55+.9*r);
        float3 p=f.eyeTime.xyz+ray*d;
        if(p.z>295.f) break;
        float low=bell((p.z-10.)/8.);
        float split=bell((p.z-58.+10.*sin(.018*p.x-.011*p.y))/5.9);
        float high=bell((p.z-101.-18.*sin(p.y*.016+.003*p.x))/5.7);
        float bank=bell((p.z-123.)/15.)*smoothstep(370.,663.,p.y);
        float span=.52+.43*sin(.042*p.y+.016*p.x);
        float sheet=low*.55+(split*.64+high*.54)*span+bank*.43;
        float cape=bell((p.y-256.)/31.)*bell((p.z-27.-9.*sin(.049*p.x))/8.);
        float sea=bell((p.y-365.)/43.)*bell((p.z-86.-.122*p.x)/9.);
        sheet+=.84*cape+1.15*sea;
        float billows=bell((p.z-24.-.078*p.x-3.*sin(.072*p.x))/7.)*bell((p.y-233.)/30.);
        float foothills=bell((p.z-45.+.114*p.x-6.*sin(.037*p.x))/8.6)*
                        bell((p.y-308.)/35.)*bell((p.x+151.)/82.);
        float saddle=bell((p.z-101.-.084*p.x-7.*sin(.021*p.x+.007*p.y))/7.4)*
                     bell((p.y-507.)/43.);
        float crossWind=bell((p.z-102.-.2*p.x)/5.3)*bell((p.y-283.)/18.)*bell((p.x-57.)/72.);
        float bend=bell((p.z-8.7-3.3*sin(.061*p.x+.071*time))/5.1)*
                   bell((p.y-331.)/49.)*bell((p.x+110.)/93.);
        float banks=1.31*billows+1.7*foothills+1.62*saddle+1.49*crossWind+.91*bend;
        sheet+=banks;
        float plume=bell((p.x-35.-.171*p.z)/22.)*bell((p.y-248.-.41*p.z)/24.)*
                    (1.49*bell((p.z-11.)/12.1)+.116*bell((p.z-61.)/34.));
        plume+=.78*bell((p.x-46.)/9.3)*bell((p.y-287.)/9.)*bell((p.z-83.)/3.2)
              +.71*bell((p.x-41.)/11.2)*bell((p.y-271.)/10.)*bell((p.z-35.)/4.7);
        float amount=0.;
        if((sheet>.056||plume>.014)&&d>9.){
            float3 uv=p*float3(.0052,.0046,.0137);
            float4 curl=noise.sample(tile,uv-wind,level(0));
            float4 detail=noise.sample(tile,uv*2.56+.24*curl.x-wind*2.16,level(0));
            float wisps=noise.sample(tile,uv*5.03+.26*detail.r-wind*3.89,level(0)).r;
            float body=smoothstep(.481,.696,.51*curl.r+.28*detail.x+.21*wisps);
            float rolls=smoothstep(.383,.684,.52*curl.g+.26*detail.x+.22*wisps);
            amount=(body*sheet+.62*rolls*banks)*f.fog.y*smoothstep(102.,274.,d);
            amount+=bend*(body+.57*rolls)*.014*smoothstep(32.,98.,d);
            if(plume>.014){
                float4 spindrift=noise.sample(tile,p*.025-float3(.021,.0,.047)*time,level(0));
                amount+=plume*(.081+1.08*spindrift.r)*.047;
            }
        }
        float sunlight=litAir(p,f,a,b);
        float haze=f.fog.x*(.242+1.14*smoothstep(111.,891.,d)+.19*low);
        float onAxis=sq(sunFacing)*smoothstep(141.,410.,d)*(.03+1.1*bell((p.z-79.)/52.));
        float rayDensity=(.000026+.00173*onAxis)*sunlight;
        float3 fogInk=mix(float3(.167,.234,.375),float3(.748,.608,.479),
                          sunlight*.68+.145*sunFacing);
        fogInk=mix(fogInk,float3(.167,.284,.453),smoothstep(.13,.74,plume)*.79);
        float3 rays=float3(1.31,.617,.206)*rayDensity*(.25+.68*sunFacing)*f.light.w;
        float extinction=amount+haze+.34*rayDensity;
        float absorb=1.-exp(-extinction*ds);
        scatter+=T*(fogInk*amount+shade*haze+rays)*absorb/max(extinction,.000001f);
        T*=1.-absorb;
        if(T<.012) break;
    }
    float distant=exp(-max(lengthRay-1220.,0.f)*.00135);
    if(lengthRay>6100.) distant=1.;
    float3 background=mix(horizon,bed,distant);
    return background*T+scatter+shafts(ray,lengthRay,f)*(.67+.33*T);
}
kernel void atmosphere(uint2 gid [[thread_position_in_grid]],constant Frame &f [[buffer(0)]],
                  texture2d<float,access::read> base [[texture(0)]],depth2d<float> z [[texture(1)]],
                  texture2d<float> reflection [[texture(2)]],depth2d<float> ds [[texture(3)]],
                  depth2d<float> farDS [[texture(4)]],texture3d<float> noise [[texture(5)]],
                  texture2d<float> bristles [[texture(6)]],texture2d<float,access::read_write> sum [[texture(7)]],
                  texture2d<float,access::read> foam [[texture(8)]]){
    float2 uv=(float2(gid)+.5+f.offsetSize.xy)/f.offsetSize.zw;
    float x=(uv.x-.5)*screen;
    float y=f.forwardH.w-uv.y*screen/aspect;
    float3 rd=normalize(f.forwardH.xyz*f.rightF.w+f.rightF.xyz*x+f.upExposure.xyz*y);
    float3 eye=f.eyeTime.xyz;
    float depth=z.read(gid);
    float d=min(6700.f,nearPlane/max(1.e-6f,depth*dot(rd,f.forwardH.xyz)));
    float3 c=base.read(gid).rgb;
    if(rd.z<-.0001){
        float water=-eye.z/rd.z;
        if(water<d){
            float3 p=eye+rd*water;
            c=current(p,rd,uv,f,reflection,noise,bristles,ds,farDS,d-water);
            d=water;
        }else if(depth==0.) c=sky(rd,f,noise);
    }else if(depth==0.) c=sky(rd,f,noise);
    float4 m=foam.read(gid);
    if(m.w>0.0001){
        float weight=1.-exp(-m.w);
        float3 waterfall=(float3(.43,.687,.964)*m.x+keyColor*m.y)/m.w;
        c=mix(c,waterfall,weight);
        d=mix(d,min(d,m.z*1000./m.w),weight);
    }
    c=air(c,rd,d,f,ds,farDS,noise)*f.upExposure.w;
    float3 prev=f.flags.w<.5?float3(0):sum.read(gid).rgb;
    sum.write(float4(prev+clamp(c,0.f,8.f)*f.flags.z,1.),gid);
}
kernel void halation(uint2 gid [[thread_position_in_grid]],constant Frame &f [[buffer(0)]],
                      texture2d<float> base [[texture(0)]],texture2d<float,access::write> output [[texture(1)]]){
    float3 c=0.;
    for(int j=-2;j<=2;j++) for(int i=-2;i<=2;i++){
        float2 uv=(float2(gid)*4.+2.+float2(i,j)*2.75)/f.offsetSize.zw;
        float3 x=base.sample(edge,uv,level(0)).rgb;
        c+=x*max(0.f,lum(x)-.52f)/(.71+lum(x));
    }
    output.write(float4(c/25.,1.),gid);
}
inline float3 shoulder(float3 c){
    float3 high=max(float3(0),c-.489);
    return min(c,.489f)+.511*(1.-exp(-high/.511));
}
kernel void grade(uint2 gid [[thread_position_in_grid]],constant Frame &f [[buffer(0)]],
                 texture2d<float,access::read> source [[texture(0)]],texture2d<float> halo [[texture(1)]],
                 device ushort4 *out [[buffer(1)]]){
    float2 uv=(float2(gid)+.5)/f.offsetSize.zw;
    float3 c=source.read(gid).rgb;
    float3 bloom=halo.sample(edge,uv,level(0)).rgb*.33;
    for(int j=0;j<12;j++){
        float a=j*2.399963f;
        float2 r=float2(cos(a),sin(a))*sqrt(float(j)+1.f);
        bloom+=halo.sample(edge,uv+r*float2(.0037,.00872),level(0)).rgb*.044;
        bloom+=halo.sample(edge,uv+r*float2(.0131,.03079),level(0)).rgb*.012;
    }
    c=c+.087*bloom;
    c=mix(float3(lum(c)),c,1.037f);
    c=max(float3(.0013,.0024,.004),c);
    c=shoulder(c);
    c=select(1.055*pow(c,1./2.4)-.055,12.92*c,c<.0031308);
    out[gid.y*uint(f.offsetSize.z)+gid.x]=ushort4(ushort3(saturate(c)*65535.+.5),ushort(65535));
}
