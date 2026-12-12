// Sample small patches of pure material from the supplied painting. Quilt them on
// a torus using minimum-error seams. No camera-dependent colours are stored.
#include <algorithm>
#include <array>
#include <vector>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <random>
#include <iostream>
#include <fstream>
#include <stdexcept>
#include <limits>
#include <string>

using std::vector;
constexpr int sourceW=2560,sourceH=1088,N=1024;
struct RGB {
    float r,g,b;
    RGB operator+(RGB q)const{return {r+q.r,g+q.g,b+q.b};}
    RGB operator-(RGB q)const{return {r-q.r,g-q.g,b-q.b};}
    RGB operator*(float a)const{return {r*a,g*a,b*a};}
    float Y()const{return .2126f*r+.7152f*g+.0722f*b;}
    float square()const{return r*r+g*g+b*b;}
};
struct Region {int x,y,w,h;};
struct Choice {
    float x,y,dx,dy;
    RGB at(float i,float j,const vector<RGB>& source)const{
        float u=x+dx*i-dy*j,v=y+dy*i+dx*j;
        int a=int(u),b=int(v);
        float du=u-a,dv=v-b;
        auto p=&source.at(b*sourceW+a);
        return (p[0]*(1-du)+p[1]*du)*(1-dv)+(p[sourceW]*(1-du)+p[sourceW+1]*du)*dv;
    }
};
const vector<vector<Region>> areas{
    // Lapis, malachite, iron earth, dusk, old pine. All positions are in the source.
    {{2263,595,143,84},{2210,675,85,69},{2298,527,157,72},
     {1366,237,105,100},{1212,727,82,69},{2197,604,100,95}},
    {{2065,836,118,112},{2030,927,149,154},{2095,723,111,103},
     {1674,104,102,91},{1693,84,85,76},{2073,362,84,77}},
    {{2411,986,134,93},{2453,927,86,142},{2334,1028,153,56},
     {2181,621,51,67},{2403,964,93,88},{2380,995,94,83}},
    {{1090,634,82,77},{1227,704,118,112},{1304,677,103,109},
     {1390,231,100,97},{1335,247,111,108},{1689,134,78,88}},
    {{2443,138,50,83},{2412,192,62,57},{2374,238,64,59},
     {2312,297,54,56},{2367,295,59,49},{2335,319,59,52}}
};
std::mt19937 gen(127738);
float rand01(){return (gen()>>8)*(1.f/16777216.f);}
Choice choose(int kind,int length){
    const auto& options=areas[kind];
    auto region=options[gen()%options.size()];
    float angle=(rand01()-.5f)*.58f;
    float c=std::cos(angle),s=std::sin(angle);
    float size=std::min({float(region.w-2),float(region.h-2),float(length)*1.28f})*(.75f+.25f*rand01());
    float d=size/(length*(std::abs(s)+std::abs(c)));
    return {region.x+size*.5f+rand01()*(region.w-size-1),
            region.y+size*.5f+rand01()*(region.h-size-1),c*d,s*d};
}
vector<int> seam(const vector<float>& cost,int len,int overlap,bool transposed,bool flipped){
    vector<int> parent(len*overlap);
    vector<float> curr(overlap),prior(overlap);
    for(int j=0;j<len;j++){
        for(int i=0;i<overlap;i++){
            int x=flipped?len-1-i:i;
            auto score=cost[transposed?x*len+j:j*len+x];
            int k=i;
            if(i>0&&prior[i-1]<prior[k]) k=i-1;
            if(i+1<overlap&&prior[i+1]<prior[k]) k=i+1;
            curr[i]=score+prior[k];
            parent[j*overlap+i]=k;
        }
        prior.swap(curr);
    }
    int k=std::min_element(prior.begin(),prior.end())-prior.begin();
    vector<int> line(len);
    for(int j=len-1;j>=0;j--){
        line[j]=k;
        k=parent[j*overlap+k];
    }
    return line;
}
uint8_t toU(float x){return uint8_t(std::clamp(x,0.f,1.f)*255+.5f);}
void bake(std::ofstream& out,int kind,const vector<RGB>& source){
    int step=kind==4?32:64;
    int overlap=step/3,len=step+overlap;
    vector<RGB> result(N*N,RGB{-1,-1,-1});
    auto pixel=[&](int x,int y)->RGB&{return result[(x&(N-1))+N*(y&(N-1))];};
    vector<RGB> patch(len*len);
    vector<float> cost(len*len);
    for(int y=0;y<N;y+=step) for(int x=0;x<N;x+=step){
        Choice best{};
        float score=std::numeric_limits<float>::max();
        int attempts=x+y==0?1:62;
        for(int k=0;k<attempts;k++){
            Choice c=choose(kind,len);
            float err=0;
            for(int j=0;j<len;j+=3) for(int i=0;i<len;i+=3){
                auto p=pixel(x+i,y+j);
                if(p.r>=0) err+=(p-c.at(i-len*.5f,j-len*.5f,source)).square();
            }
            err*=.48f+.92f*rand01();
            if(k>0 && rand01()<.029f) err*=.38f;
            if(err<score){score=err;best=c;}
        }
        for(int j=0;j<len;j++) for(int i=0;i<len;i++){
            int k=j*len+i;
            patch[k]=best.at(i-len*.5f,j-len*.5f,source);
            cost[k]=(pixel(x+i,y+j)-patch[k]).square();
        }
        auto l=seam(cost,len,overlap,false,false);
        auto top=seam(cost,len,overlap,true,false);
        auto r=seam(cost,len,overlap,false,true);
        auto bottom=seam(cost,len,overlap,true,true);
        for(int j=0;j<len;j++) for(int i=0;i<len;i++){
            RGB &old=pixel(x+i,y+j);
            int margin=len;
            if(x) margin=std::min(margin,i-l[j]);
            if(y) margin=std::min(margin,j-top[i]);
            if(x+step==N) margin=std::min(margin,len-1-i-r[j]);
            if(y+step==N) margin=std::min(margin,len-1-j-bottom[i]);
            float a=old.r<0?1.f:std::clamp(.52f+.33f*margin,0.f,1.f);
            old=old*(1-a)+patch[j*len+i]*a;
        }
    }
    vector<uint8_t> color(N*N*4),detail(N*N*4);
    auto value=[&](int x,int y){return pixel(x,y).Y();};
    for(int y=0;y<N;y++)for(int x=0;x<N;x++){
        int k=(x+N*y)*4;
        RGB c=pixel(x,y);
        float mean=0;
        for(int j=-4;j<=4;j+=2)for(int i=-4;i<=4;i+=2) mean+=value(x+i,y+j)*.04f;
        float ridge=c.Y()-mean;
        float a=value(x-1,y)-value(x+1,y),b=value(x,y-1)-value(x,y+1);
        float highlight=std::max(0.f,c.r-c.b)*std::max(0.f,c.g-.32f);
        color[k]=toU(c.r); color[k+1]=toU(c.g); color[k+2]=toU(c.b); color[k+3]=255;
        detail[k]=toU(.5f+2.77f*a);detail[k+1]=toU(.5f+2.77f*b);
        detail[k+2]=toU(.5f+3.6f*ridge);detail[k+3]=toU(highlight*3.7f);
    }
    for(auto& buffer:{&color,&detail}) out.write((char*)buffer->data(),buffer->size());
}
int main(int argc,char **argv){
    if(argc!=2){std::cerr<<"usage: quilt atlas.bin < source.rgb24\n";return 2;}
    vector<uint8_t> bytes(sourceW*sourceH*3);
    if(fread(bytes.data(),1,bytes.size(),stdin)!=bytes.size()||fgetc(stdin)!=EOF){
        std::cerr<<"Expected one RGB24 2560 by 1088 reference.\n";return 1;
    }
    vector<RGB> data(sourceW*sourceH);
    for(int i=0;i<sourceW*sourceH;i++)
        data[i]={bytes[3*i]/255.f,bytes[3*i+1]/255.f,bytes[3*i+2]/255.f};
    std::ofstream output(argv[1],std::ios::binary);
    output.exceptions(std::ios::badbit|std::ios::failbit);
    for(int i=0;i<int(areas.size());i++) bake(output,i,data);
    output.close();
}
