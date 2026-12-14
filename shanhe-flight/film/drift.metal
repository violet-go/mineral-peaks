// The upper cloud bank rolls towards the lip, independent of the lens.
// In the long view it still lies behind the second ridge.
inline float flume(float3 p,float time,texture3d<float> field){
    float ahead=90.-time;
    float3 delta=p-float3(52.+1.64*ahead,326.+2.29*ahead,147.7);
    float crest=p.z-139.8-1.44*sin(.148*p.x+.26*time);
    float lip=bell(crest/3.67)*bell((p.y-311.)/6.34)*bell((p.x-51.)/13.);
    float thick=delta.z-2.7*sin(delta.y*.19+delta.x*.14+time*.16)-1.1*sin(.48*delta.x);
    float bank=bell((delta.y-.27*delta.x)/17.3)*bell(thick/10.4)*bell(delta.x/39.);
    if(lip+bank<.0015)return 0.;
    float3 uv=delta*float3(.015,.021,.037)+float3(.007,-.009,.018)*time;
    float4 a=field.sample(tile,uv,level(0));
    float4 b=field.sample(tile,uv*2.94+a.b*.243,level(0));
    float4 c=field.sample(tile,uv*7.08+b.a*.18,level(0));
    float density=smoothstep(.321,.684,.51*a.x+.33*b.r+.16*c.y);
    return .008*lip*(.08+1.45*density)+.092*bank*(.256+1.58*density);
}
