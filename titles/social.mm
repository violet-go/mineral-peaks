#include "plate.h"
constexpr int last=903;
float sat(float x){return clamp(x,0.f,1.f);}
float ease(float p){p=sat(p);return p*p*(3.f-2.f*p);}
float sq(float x){return x*x;}
float hash2(int x,int y){
    uint32_t a=uint32_t(x)*3129871u+uint32_t(y)*116129781u;
    a ^= a>>16; a*=0x7feb352du; a^=a>>15; a*=0x846ca68bu; a^=a>>16;
    return (a>>8)*(1.f/16777216.f);
}
float noise(float x,float y){
    int i=floorf(x),j=floorf(y);float a=ease(x-i),b=ease(y-j);
    return (1-b)*((1-a)*hash2(i,j)+a*hash2(i+1,j))+b*((1-a)*hash2(i,j+1)+a*hash2(i+1,j+1));
}
struct Ink{
    float y,u,v;
    Ink(float Y,float U,float V):y(Y),u(U),v(V){}
    Ink(int rgb){
        float R=(rgb>>16)/255.f,G=((rgb>>8)&255)/255.f,B=(rgb&255)/255.f;
        float l=.2126f*R+.7152f*G+.0722f*B;
        y=64+876*l;u=512+896*(B-l)/1.8556f;v=512+896*(R-l)/1.5748f;
    }
    void over(Ink a,float t){y+=(a.y-y)*t;u+=(a.u-u)*t;v+=(a.v-v)*t;}
};
const Ink deep(0x071a28),washColor(0x0e202b),paper(0xfff6dd),gold(0xe4ad61),light(0xfffef2),label(0xf1c58b),red(0xbc412d);
constexpr auto scriptFace=@"STXingkaiSC-Bold";
constexpr auto song=@"STSongti-SC-Bold";
constexpr auto sansFace=@"MiSans-Medium";
Plate brush,caption,block,sunSeal,head,legends,values,fine;
void seal(Plate& base,Plate& mark,int x,int y){
    // A sun clears the ridge above three ripples. Incised rather than outlined.
    base.rect(x,y,101,110);
    mark.dot(x+61,y+31,14);
    mark.path({x+12.,y+57.},{x+32.,y+42.},{x+30.,y+25.},{x+52.,y+56.},5);
    mark.path({x+48.,y+52.},{x+69.,y+44.},{x+68.,y+62.},{x+89.,y+52.},4.5);
    mark.rect(x+12,y+68,77,5);mark.rect(x+23,y+80,57,5);mark.rect(x+39,y+92,24,4);
}
void draw(){
    brush.text(@"山",scriptFace,476,1198,523,0,.5,.046,.98,1.04);
    brush.text(@"河",scriptFace,420,1624,554,0,.5,-.022,1.01,1.05);
    brush.text(@"初",scriptFace,436,2053,503,0,.5,.072,1.01,1.02);
    brush.text(@"照",scriptFace,413,2474,544,0,.5,.013,1.03,1.075);
    seal(block,sunSeal,2722,751);
    caption.text(@"用代码画一幅会流动的青绿山水",song,73,1880,1012,17,.5);
    caption.rect(1044,1047,147,3);caption.rect(2569,1047,147,3);
    // The right-side credit group leaves the sun and falls unconcealed.
    int lx=2066,vx=2472,rx=3512;
    head.text(@"创意 / 导演",song,64,lx,354,2,0,0,1,1,true);
    head.text(@"Violet",@"Baskerville-Italic",143,vx,365,3,0,0,1,1,true);
    seal(block,sunSeal,rx-103,255);
    fine.rect(lx,438,rx-lx,3);fine.rect(lx,908,rx-lx,2);
    values.text(@"基于 GPT 6.3 Astra 模型",sansFace,86,lx,628,2,0,0,1,1,true);
    values.text(@"使用 Blender 和 FFmpeg 制作",sansFace,86,lx,786,2,0,0,1,1,true);
    legends.text(@"配　　乐",sansFace,65,lx,1067,11,0,0,1,1,true);
    values.text(@"陈致逸 / HOYO-MiX",sansFace,74,vx,1067,0,0,0,1,1,true);
    values.text(@"璃月的日出",song,74,vx,1210,4,0,0,1,1,true);
    values.text(@"Sun Rises in Liyue",@"Baskerville-Italic",78,vx+418,1210,1,0,0,1,1,true);
    values.text(@"选自《原神》原声专辑《皎月云间之梦》",@"MiSans-Regular",58,vx,1324,1,0,0,1,1,true);
}
struct Leaf{float fill,grain,reveal,gloss;};
vector<Leaf> foil(N);
vector<float> air(N);
void prepare(){
    dispatch_apply(H,dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^(size_t line){
        int y=int(line);
        for(int x=0;x<W;++x){
            int i=y*W+x;
            float u=(x-1880)/1620.f,v=(y-794)/845.f;
            air[i]=.08+.63*sq(sat(1-.58*sq(u)-.93*sq(v)));
            if(x<900||x>2830||y<395||y>990)continue;
            float fibre=noise((x+.32*y)*.075f,y*.35f)-.5f;
            float rag=hash2(x,y)-.5f;
            int p=i+int(2.7f*fibre+2*rag)+W*int(2.1f*rag+2.6f*fibre);
            float a=brush.gray[p]/255.f;
            float n=noise(.027*x+.014*y,.04*y);
            float dry=sat(.91+fibre*.38+rag*.33+n*.23);
            float wave=.35*noise((x+y*.25)/47.f,y/16.f)+.2*fibre+.16*rag;
            float gloss=noise(x*.05,y*.16)*.22f+n*.24f+.28f*rag;
            foil[i]={a*dry,gloss,.25f+.00039f*(x-990)+.00108f*(y-470)+.32f*wave,
               (x+.43f*y-1100)*.00051f+.04f*wave};
        }
    });
}
void stamp(Ink& px,int x,int y,float alpha){
    int i=y*W+x;
    if(!block.gray[i])return;
    px.over(red,alpha*(.91f+.09f*hash2(x,y)));px.over(paper,alpha*sunSeal.gray[i]/255.f);
}
void paint(uint16_t *buf,int frame){
    if(frame>=131&&frame<758)return;
    bool open=frame<131;
    float t=(frame+.5f)/24.f;
    float titleOut=1-ease((t-4.12f)/1.14f);
    float haze=ease(t/1.06f)*titleOut;
    float sub=ease((t-1.06f)/.76f)*(1-ease((t-4.00f)/.88f));
    float mark=ease((t-1.22f)/.39f)*titleOut;
    float tail=t-758/24.f;
    float end=ease(tail/.88f);
    float fade=1-ease((t-36.26f)/1.03f);
    if((open&&haze<=0)||(!open&&(end<=0||t>=37.42f)))return;
    int x0=open?0:1220;
    dispatch_apply(H/2,dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^(size_t l){
        int y0=int(l)*2;
        float slip=(1-ease((tail-.15f)/.94f))*32;
        float rise[2],cMask[2],after[2];
        for(int j=0;j<2;j++){
            float lev=sat((y0+j-230)/1090.f);
            rise[j]=ease((tail-.12f-lev*.4f)/.62f)*fade;
            cMask[j]=ease((tail-.24f-lev*.44f)/.51f)*fade;
            after[j]=ease((tail-.25f-lev*.2f)/.8f);
        }
        for(int x=x0;x<W;x+=2){
            int uv=N+(y0/2)*(W/2)+x/2;
            float u=buf[uv],v=buf[uv+N/4],us=0,vs=0;
            for(int j=0;j<2;j++)for(int k=0;k<2;k++){
                int y=y0+j,xx=x+k,i=y*W+xx;
                Ink px(buf[i],u,v);
                if(open){
                    px.over(washColor,air[i]*haze);
                    if(y>=395&&y<=990&&xx>=900&&xx<=2830){
                        Leaf a=foil[i];
                        float prog=sat((t-a.reveal+.092f)/.41f);
                        if(a.fill>0&&prog>0){
                            float shine=sq(sat(1-fabsf(a.gloss-(t-1.47f)*.475f)*6.f));
                            Ink hue=gold;hue.over(paper,sat(.88f-(y-490)*.00145f+a.grain-.15f));
                            hue.over(light,sat(shine+(1-prog)*.94f));
                            px.over(hue,a.fill*ease(prog)*titleOut);
                        }
                        if(xx>2700)stamp(px,xx,y,mark);
                    }
                    if(y>=988&&y<1130&&caption.gray[i]){
                        float hr=sat((abs(xx-1880)-666)*.0059f);
                        float coverage=hr>0?ease((t-1.18f-hr*.49f)/.25f):1;
                        px.over(hr>0?label:paper,sub*caption.gray[i]/255.f*coverage);
                    }
                }else{
                    float tilt=57*noise(xx*.004f,y*.005f)-28;
                    float f=(xx-1270.f+tilt)/1190.f;
                    float panel=.875f*ease(f)*end*(1-ease((t-36.48f)/.94f));
                    px.over(deep,panel);
                    if(xx>2040&&y>185&&y<1440){
                        int p=i+W*int(slip);
                        if(head.gray[p])px.over(paper,rise[j]*head.gray[p]/255.f);
                        if(legends.gray[p])px.over(label,cMask[j]*legends.gray[p]/255.f);
                        if(values.gray[p])px.over(light,cMask[j]*values.gray[p]/255.f);
                        if(fine.gray[i])px.over(label,fade*.67f*ease(20*(after[j]-(xx-2066.f)/1530))*fine.gray[i]/255.f);
                        if(xx>3360&&y<400)stamp(px,xx,y,rise[j]);
                    }
                }
                buf[i]=uint16_t(px.y+.5f);us+=px.u;vs+=px.v;
            }
            buf[uv]=uint16_t(.25f*us+.5f);buf[uv+N/4]=uint16_t(.25f*vs+.5f);
        }
    });
}
int main(int argc,char**argv){@autoreleasepool{
    draw();prepare();
    vector<uint16_t> frame(N*3/2);
    int count=argc>1?argc-1:last;
    for(int j=0;j<count;j++){
        int f=argc>1?atoi(argv[j+1]):j;
        if(fread(frame.data(),2,frame.size(),stdin)!=frame.size()){fprintf(stderr,"Short read at %d\n",f);return 2;}
        paint(frame.data(),f);
        if(fwrite(frame.data(),2,frame.size(),stdout)!=frame.size())return 3;
    }
    return fflush(stdout)==0?0:4;
}}
