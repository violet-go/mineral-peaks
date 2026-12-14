// Two-sided free surface reconstructed from the measured FLIP mass at each frame.
// The shutter moves the surface along the momentum field of the same particles.
struct WaterNode { packed_float3 p,normal,velocity;float coherence; };
struct CrestNode {
    float4 clip [[position]];
    float3 p, n, velocity;
};
vertex CrestNode interfaceVertex(uint i [[vertex_id]],device const WaterNode* input [[buffer(0)]],
                                 constant Frame& f [[buffer(1)]]){
    WaterNode node=input[i];
    float shutter=(fract(24.*f.eyeTime.w)-.5)/24.;
    float3 p=float3(node.p)+float3(node.velocity)*shutter;
    float3 rel=p-f.eyeTime.xyz;
    float d=dot(rel,f.forwardH.xyz);
    float x=dot(rel,f.rightF.xyz),y=dot(rel,f.upExposure.xyz);
    float2 jitter=f.offsetSize.xy/f.offsetSize.zw;
    float4 clip=float4(x*f.rightF.w*2./screen-2.*jitter.x*d,
        y*f.rightF.w*2.*aspect/screen+(1.-2.*f.forwardH.w*aspect/screen+2.*jitter.y)*d,nearPlane,d);
    return {clip,p,float3(node.normal),float3(node.velocity)};
}
fragment float4 surfaceLight(CrestNode i [[stage_in]],constant Frame& f [[buffer(0)]],
      texture2d<float> rock [[texture(0)]],depth2d<float> nearMap [[texture(1)]],
      depth2d<float> farMap [[texture(2)]],texture3d<float> field [[texture(3)]],
      depth2d<float> western [[texture(4)]]){
    float3 view=safeUnit(f.eyeTime.xyz-i.p);
    float3 n=safeUnit(i.n);
    float visible=dot(n,view);
    n=visible<0.?-n:n;
    float edgeFade=smoothstep(133.36,136.75,i.p.z)*(1.-smoothstep(315.37,317.1,i.p.y))*
        smoothstep(44.45,45.84,i.p.x)*(1.-smoothstep(61.8,63.62,i.p.x));
    if(edgeFade<.002) discard_fragment();
    float speed=length(i.velocity);
    float offset=max(0.f,139.58f-i.p.z);
    float age=sqrt(offset*.20387+.002);
    float3 axis=safeUnit(i.velocity);
    float3 across=safeUnit(cross(axis,n));
    float3 along=cross(n,across);
    float3 q=float3(i.p.x*.39,(i.p.y+age*4.83)*.198,(f.eyeTime.w-age)*1.51);
    float4 big=field.sample(tile,q*.13);
    float4 fine=field.sample(tile,q*.47+big.z*.04);
    float4 fleck=field.sample(tile,q*1.171+fine.x*.061);
    float2 wobble=.47*(big.xy-.5)+.52*(fine.yx-.5)+.174*(fleck.xz-.5);
    n=safeUnit(n+across*wobble.x*.46+along*wobble.y*.19);
    float facing=saturate(dot(n,view));
    float fresnel=.02045+.97955*pow(1.-facing,5.);
    float3 transmission=refract(-view,n,.75019);
    float3 r=reflect(-view,n);
    float2 uv=i.clip.xy/f.offsetSize.zw;
    float2 smear=float2(dot(transmission+view,f.rightF.xyz),-dot(transmission+view,f.upExposure.xyz)*aspect);
    float3 background=rock.sample(edge,uv+smear*(.014+.035*(1.-facing)),level(0)).rgb;
    float3 shade=background*float3(.62,.881,.924)+float3(.012,.047,.073);
    float sun=sunlight(i.p,n,f,nearMap,farMap);
    float glitter=pow(saturate(dot(r,f.light.xyz)),137.)*(.13+.87*sun);
    float3 h=normalize(float3(-.26,.83,.578));
    float broad=pow(saturate(dot(r,h)),12.);
    float3 returning=mix(float3(.035,.124,.172),float3(.84,.916,1.02),smoothstep(-.51,.88,r.z));
    returning+=float3(1.57,1.107,.634)*broad;
    float3 water=mix(shade,returning,.086+fresnel*.874);
    float white=smoothstep(.454,.786,.47*big.r+.33*fine.b+.2*fleck.a+
                         .10*saturate(speed/8.)+.09*age);
    float3 foam=mix(float3(.226,.452,.532),float3(.783,.872,.905),.49+.51*n.z);
    water=mix(water,foam,.621*white);
    water+=float3(1.89,1.28,.516)*glitter;
    float crack=pow(saturate(dot(r,normalize(float3(-.53,.04,.87)))),39.);
    water+=float3(.97,1.24,1.3)*crack*smoothstep(.04,.54,n.z);
    float graze=rimLight(i.p,western);
    float edgeFlash=pow(saturate(dot(r,westAxis())),93.);
    water+=float3(1.22,.731,.314)*graze*(.17+.8*white+edgeFlash*3.2);
    float thickness=(.47+.43*white+.41*fresnel)*edgeFade*(visible>0.?1.:.37);
    return float4(water,1.)*thickness;
}
