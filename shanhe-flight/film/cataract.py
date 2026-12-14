# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Use the approved exposure driver and terrain with an independently lit fall."""
from journey import *
import sys,argparse
WATER=OUT/'water'

def patch(src,marker,new):
    if src.count(marker)!=1:raise RuntimeError('Check the valley interface near '+marker)
    return src.replace(marker,new)

def build():
    src=PEAKS/'src'
    mm=(BUILD/'flight.mm').read_text()
    mm=patch(mm,'../scenes/crest/valley.bin','../water/scarp/valley.bin')
    track=(HERE/'track.hpp').read_text()
    track=patch(track,'fopen("build/path.bin","rb")',
                'fopen(std::getenv("WATER_CAMERA")?std::getenv("WATER_CAMERA"):"../water/path.bin","rb")')
    (BUILD/'wet-track.hpp').write_text('#include <cstdlib>\n'+track)
    mm=patch(mm,'#include "track.hpp"','#include "wet-track.hpp"')
    mm=patch(mm,'#include <iostream>','#include <iostream>\n#include <cstdlib>\n#include <algorithm>')
    mm=patch(mm,'build/flight.metallib','build/water.metallib')
    mm=patch(mm,'    void render(int frame,int count){','''    #include "whitewater.hpp"
    void render(int frame,int count){
        activeWindow(frame);''')
    mm=patch(mm,'s.shadows();','s.shadows(); s.spillway();')
    mm=patch(mm,'double t=(frame+.5+j*.48)/24.;','''// Narrow the exposure under the broad white source. Keep the
            // established bridge shutter and the continuous 24 fps camera clock.
            float now=(frame+.5f)/24.f;
            float sun=simd_smoothstep(71.8f,76.3f,now)*(1.f-simd_smoothstep(86.4f,89.7f,now));
            double t=(frame+.5+j*(.48-.22*sun))/24.;''')
    mm=patch(mm,'world(cmd,f,foam,depth,false,true);','airborne(cmd,f);')
    mm=patch(mm,'if(g.waterfall!=bool(layer)) continue;', 'if(g.waterfall || layer) continue;')
    msl=(BUILD/'flight.metal').read_text()
    left=msl.index('inline float flume(')
    right=msl.index('inline float riverBend(',left)
    msl=msl[:left]+'#include "drift.metal"\n'+msl[right:]
    mm=patch(mm,'volume,knife,sum,foam}', 'volume,knife,sum,foam,liquid,glaze,western}')
    msl=patch(msl,'kernel void atmosphere(', '#include "whitewater.metal"\n#include "interface.metal"\n#include "waterlight.metal"\nkernel void atmosphere(')
    msl=patch(msl,'foam [[texture(8)]])','foam [[texture(8)]],texture3d<float> liquid [[texture(9)]],texture2d<float,access::read> glaze [[texture(10)]],depth2d<float> western [[texture(11)]])')
    msl=patch(msl,'if((sheet>.056||plume>.014)&&d>9.)','''plume*=1.-smoothstep(22.,34.,p.z);
        if((sheet>.056||plume>.014)&&d>9.)''')
    a=msl.index('    float4 m=foam.read(gid);')
    b=msl.index('    c=air(c,rd,d,f,ds,farDS,noise)',a)
    msl=msl[:a]+'''    float4 skin=glaze.read(gid);
    if(skin.w>.0001)c=mix(c,skin.xyz/skin.w,1.-exp(-skin.w));
    plumeOptics(c,d,eye,rd,foam.read(gid),f,liquid,noise,ds,farDS,base,gid,western);
'''+msl[b:]
    msl=patch(msl,'c=mountain(i,n,view,vis,f,paint,field,swatches,relief);','''c=mountain(i,n,view,vis,f,paint,field,swatches,relief);
        float3 p=i.p;
        float wet=bell((p.x-53.+.17*(139.-p.z))/13.)*bell((p.y-312.+.39*(139.-p.z))/14.);
        float sheen=pow(max(0.f,dot(n,safeUnit(f.light.xyz+view))),32.f);
        c=mix(c,c*float3(.57,.61,.66)+float3(.038,.073,.087)*pow(1.-abs(dot(n,view)),2.f)+keyColor*sheen*(.26+vis*.65),wet);
    ''')
    file=BUILD/'water.metal';driver=BUILD/'water.mm'
    driver.write_text(mm);file.write_text(msl)
    x=['xcrun','--sdk','macosx']
    sp.run(x+['metal','-std=metal3.2','-O3','-I',str(HERE),'-I',str(src),'-c',
              str(file),'-o',str(BUILD/'water.air')],check=True)
    sp.run(x+['metallib',str(BUILD/'water.air'),'-o',str(BUILD/'build/water.metallib')],check=True)
    sp.run(x+['clang++','-O3','-std=c++20','-Wall','-Wextra','-fobjc-arc',
              '-framework','Foundation','-framework','Metal','-I',str(HERE),'-I',str(src),str(driver),
              '-o',str(BUILD/'cascade')],check=True)

def render(first,count,size,samples,step=1,paths=None):
    if first+(count-1)*step>=END:raise ValueError('Track limit')
    env={**os.environ,'STEP':str(step),'WATER_PATHS':str(paths or WATER/'paths.bin')}
    return sp.Popen([str(BUILD/'cascade'),*map(str,(*size,first,count,samples))],
                    cwd=BUILD,env=env,stdout=sp.PIPE)

def take(args):
    w=args.width;h=round(w/SCOPE)
    out=args.out
    out.mkdir(parents=True,exist_ok=True)
    p=render(args.first,args.frames,(w,h),args.samples,args.step,args.paths)
    try:
        if args.movie:
            sp.run(FF+['-f','rawvideo','-pix_fmt','rgba64le','-video_size',f'{w}x{h}','-framerate','24','-i','-',
                 '-an','-vf','scale=out_color_matrix=bt709:flags=lanczos+accurate_rnd+full_chroma_int,setsar=1',
                 '-c:v','libx264','-preset','fast','-crf','13','-pix_fmt','yuv420p','-colorspace','bt709',
                 '-color_trc','bt709','-color_primaries','bt709','-movflags','+faststart',str(out/args.movie)],
                 stdin=p.stdout,check=True)
        else:
            for j in range(args.frames):
                buf=p.stdout.read(w*h*8)
                f=args.first+args.step*j
                if len(buf)!=w*h*8: raise RuntimeError(f'Incomplete water frame {f}')
                sp.run(FF+['-f','rawvideo','-pix_fmt','rgba64le','-video_size',f'{w}x{h}',
                         '-i','-','-frames:v','1','-update','1',str(out/f'f{f:04}.png')],input=buf,check=True)
    finally:
        p.stdout.close()
        if p.wait(): raise RuntimeError('Cascade renderer exited')

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--first',type=int,default=1752)
    ap.add_argument('--frames',type=int,default=1)
    ap.add_argument('--width',type=int,default=1128)
    ap.add_argument('--samples',type=int,default=1)
    ap.add_argument('--step',type=int,default=1)
    ap.add_argument('--movie')
    ap.add_argument('--paths',type=Path)
    ap.add_argument('--out',type=Path)
    ap.add_argument('--reuse',action='store_true')
    a=ap.parse_args()
    if not a.reuse:build()
    if a.out:take(a)
