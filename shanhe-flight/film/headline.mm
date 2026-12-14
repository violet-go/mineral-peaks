#include "plate.h"
#include <Accelerate/Accelerate.h>

struct Color {
    float Y, U, V;
    explicit Color(int hex) {
        float r=(hex>>16)/255.f, g=((hex>>8)&255)/255.f, b=(hex&255)/255.f;
        float l=.2126f*r+.7152f*g+.0722f*b;
        Y=64+876*l; U=512+896*(b-l)/1.8556f; V=512+896*(r-l)/1.5748f;
    }
};
float ease(float a) { a=clamp(a,0.f,1.f); return a*a*(3-2*a); }
Plate model, scroll;
Mask shade(N);
bool cover;
// Core Text fills two independent masks so the model can precede the flight.
// All coordinates refer to the full gate. The cover uses the left 2844 pixels.
void title() {
    double x=cover?186:604, y=cover?917:448;
    model.text(@"GPT-6.3 Astra",@"AvenirNext-Bold",
               cover?229:273,cover?x:1880,y,-3,cover?0:.5);
    double cy=y+(cover?230:282), s=cover?.742:1.;
    auto glyph=[&](NSString *str,double size,double dx,double dy,double angle) {
        scroll.text(str,@"STXingkaiSC-Bold",size*s,x+dx*s,cy+dy*s,0,.5,angle);
    };
    glyph(@"飞",336,147,58,.03);
    glyph(@"进",328,450,73,-.03);
    scroll.text(@"《",@"STKaitiSC-Bold",279*s,x+702*s,cy+97*s,0,.5,.015);
    glyph(@"千",382,970,28,.068);
    glyph(@"里",348,1292,54,-.028);
    glyph(@"江",382,1622,59,.034);
    glyph(@"山",371,1942,42,.085);
    glyph(@"图",347,2245,50,-.045);
    scroll.text(@"》",@"STKaitiSC-Bold",279*s,x+2482*s,cy+99*s,0,.5,-.014);
    Mask in(N);
    for(int i=0;i<N;i++) in[i]=max(model.gray[i], scroll.gray[i]);
    vImage_Buffer a{in.data(),H,W,W}, b{shade.data(),H,W,W};
    for(int i=0;i<3;i++){
        vImage_Error error=vImageBoxConvolve_Planar8(&a,&b,nullptr,0,0,61,61,0,kvImageEdgeExtend);
        if(error) abort();
        swap(a,b);
    }
}
const Color ink(0x071b28), ivory(0xfff9e8), honey(0xf7c772), pearl(0xfff1ca);
// Blend directly into the 10-bit video range. Clear the right edge of the
// lettering as the falling maple leaf passes it, before the impact at 4.54 s.
void frame(uint16_t *buf,int f) {
    float t=(f+.5f)/24;
    float out=cover?1:1-ease((t-3.04f)/.68f);
    if (out==0) return;
    float one=cover?1:out*ease((t-.08f)/.46f);
    float two=cover?1:out*ease((t-.25f)/.63f);
    dispatch_apply(H/2,dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^(size_t j){
        int top=int(j)*2;
        float wash=cover?ease((top-410.f)/550.f)*.69f:0;
        for(int x=0;x<W;x+=2){
            int uv=N+(top/2)*(W/2)+x/2;
            float ub=buf[uv],vb=buf[uv+N/4],u=0,v=0;
            float tint=wash*ease((2550.f-x)/865.f);
            for(int dy=0;dy<2;dy++) for(int dx=0;dx<2;dx++){
                int y=top+dy,i=y*W+x+dx;
                float a=one*model.gray[i]/255.f, b=two*scroll.gray[i]/255.f;
                float dark=one*min(.70f,shade[max(0,i-W*10)]*.005f);
                float d=1-(1-tint)*(1-dark);
                float g=ease((y-(cover?1150:750))/300.f);
                float base=(1-a-b)*(1-d), dim=(1-a-b)*d, p=b*(1-g), h=b*g;
                buf[i]=uint16_t(.5f+base*buf[i]+dim*ink.Y+a*ivory.Y+p*pearl.Y+h*honey.Y);
                u+=base*ub+dim*ink.U+a*ivory.U+p*pearl.U+h*honey.U;
                v+=base*vb+dim*ink.V+a*ivory.V+p*pearl.V+h*honey.V;
            }
            buf[uv]=uint16_t(.25f*u+.5f);
            buf[uv+N/4]=uint16_t(.25f*v+.5f);
        }
    });
}
int main(int argc,char **argv) {
    @autoreleasepool {
        if (argc!=2 || (string(argv[1])!="cover" && string(argv[1])!="opening")) return 1;
        cover=string(argv[1])=="cover";
        title();
        vector<uint16_t> buf(N*3/2);
        int n=cover?1:120;
        for(int i=0;i<n;i++){
            if(fread(buf.data(),2,buf.size(),stdin)!=buf.size())return 2;
            frame(buf.data(),n==1?48:i);
            if(fwrite(buf.data(),2,buf.size(),stdout)!=buf.size())return 3;
        }
    }
}
