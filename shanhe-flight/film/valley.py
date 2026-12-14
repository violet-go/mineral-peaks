# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Build a flight driver against the first film's immutable scene and shaders."""
from journey import *
import sys, struct

def track():
    folder=BUILD/'build'
    folder.mkdir(exist_ok=True,parents=True)
    path=PEAKS/'build/pigments.bin'
    if not path.is_file(): raise FileNotFoundError(path)
    link=folder/path.name
    if not link.is_symlink(): link.symlink_to(os.path.relpath(path,folder))
    if link.resolve()!=path.resolve(): raise ValueError(link)
    tmp=folder/'path.new'
    with tmp.open('wb') as out:
        for i in range(END+1):
            t=i/FPS
            shot=SHOTS[2] if t<40 else SHOTS[5]
            out.write(struct.pack('<8f',*camera(shot,t)))
    tmp.replace(folder/'path.bin')

def shader():
    src=PEAKS/'src'
    shader=(src/'paint.metal').read_text()
    begin=shader.index('inline float3 sky(')
    end=shader.index('inline float riverBend(',begin)
    sky=(HERE/'cascade.metal').read_text().replace('highSky(','sky(')
    shader=shader[:begin]+sky+shader[end:]
    for before,after in [
        ('float age=(phase+.015*end)*life;', '''float age=(phase+.015*end)*life;
        if(stage==3.){
            float angle=seed*266.17;
            float a=(phase+.00152*end)*3.36;
            float width=.0037+.012*seed;
            p.x+=paint.x*(width-.007)+a*(-1.26+.948*cos(angle))+.17*sin(2.7*a+angle);
            p.y-=a*(5.34+.861*sin(angle*2.2)+.71*seed);
            p.z+=a*(.48*sin(angle*1.7)-4.905*a)+.16*sin(3.2*a+angle);
            paint.y=phase;
            paint.z=3.+end;
        }else{'''),
        ('paint.z=end;', 'paint.z=end; }'),
        ('float progress=i.paint.y;','''float progress=i.paint.y;
        if(i.paint.z>=3.){
            float q=smoothstep(.021,.135,progress)*(1.-smoothstep(.83,.98,progress));
            float strand=bell(i.paint.x*1.69)*bell((i.paint.z-3.5)*3.28);
            float gold=smoothstep(.38,.89,fract(i.paint.w));
            return mistLayer(i,f,.81+.54*gold,.3+.95*gold,q*strand*.88);
        }'''),
        ('float back=smoothstep(-1.83,-.78,s);','float back=smoothstep(-1.85,-1.31,s);'),
        ('float arc=bell((s-3.43)', 'float arc=.48*bell((s-.045)/.21)+bell((s-3.43)'),
        ('float sunlight=litAir(p,f,a,b);',
         'float atRim=flume(p,time,noise); amount+=atRim; float sunlight=litAir(p,f,a,b);'),
        ('float3 rays=float3(1.31', '''fogInk=mix(fogInk,float3(.821,.782,.721)+sunlight*float3(.51,.242,.084),
                  smoothstep(.00015,.011,atRim));
        float3 rays=float3(1.31'''),
        ('float coverage=cap*back*toward*','float coverage=cap*back*toward*(.84+.36*b.g)*'),
        ('float body=.08+.234*veil', 'float body=.115+.266*veil'),
        ('float sparkle=smoothstep(.65,.78,fibre)', '''float3 flow=float3(.17*u*w,.263*distanceFromLip,.249*seed);
    float local=field.sample(tile,flow+.032*a.r,level(0)).b;
    float filigree=paint.sample(brush,float2(u*w*.663+.039*local,distanceFromLip*1.317)).r;
    float breakage=smoothstep(.443,.709,.53*local+.36*filigree+.11*b.g);
    float fanned=bell((s-2.45)/1.67)+.65*bell((s-.79)/.79);
    float fleece=breakage*(.16+.91*fanned);
    coverage*=.76+.53*fleece;
    body+=.225*fleece;
    sun+=.165*fleece+.095*breakage*flume;
    float sparkle=smoothstep(.65,.78,fibre)'''),
    ]:
        if shader.count(before)!=1: raise RuntimeError(before)
        shader=shader.replace(before,after)
    source=BUILD/'flight.metal'
    source.write_text(shader)
    xcrun=['xcrun','--sdk','macosx']
    sp.run(xcrun+['metal','-O3','-std=metal3.2','-I',str(src),'-c',str(source),'-o',str(BUILD/'flight.air')],check=True)
    sp.run(xcrun+['metallib',str(BUILD/'flight.air'),'-o',str(BUILD/'build/flight.metallib')],check=True)

def build():
    track()
    shader()
    src=PEAKS/'src'
    s=(src/'render.mm').read_text()
    for before,after in [
        ('#include "shot.hpp"','#include "track.hpp"'),
        ('"build/valley.bin"','"../scenes/crest/valley.bin"'),
        ('"build/peaks.metallib"','"build/flight.metallib"'),
        ('start+frames<=903','start+frames<=4320'),
        ('require(argc==6,','loadTrack(); require(argc==6,'),
        ('s.render(start+i,samples);',
         's.render(start+i*(getenv("STEP")?std::stoi(getenv("STEP")):1),samples);')]:
        if s.count(before)!=1: raise RuntimeError('Original valley driver changed near '+before)
        s=s.replace(before,after)
    driver=BUILD/'flight.mm'
    driver.write_text(s)
    sp.run(['xcrun','clang++','-O3','-std=c++20','-Wall','-Wextra','-fobjc-arc',
            '-framework','Foundation','-framework','Metal','-I',str(HERE),'-I',str(src),
            str(driver),'-o',str(BUILD/'crossing')],check=True)
def run(start,n,size,samples,step=1):
    if start+(n-1)*step>=END: raise ValueError('Sequence exceeds track')
    env={**os.environ,'STEP':str(step)}
    return sp.Popen([str(BUILD/'crossing'),*map(str,(*size,start,n,samples))],env=env,cwd=BUILD,stdout=sp.PIPE)
def scout(start,n,step,dest):
    dest=Path(dest)
    dest.mkdir(exist_ok=True,parents=True)
    proc=run(start,n,DRAFT,1,step)
    try:
        for i in range(n):
            p=proc.stdout.read(DRAFT[0]*DRAFT[1]*8)
            if len(p)!=DRAFT[0]*DRAFT[1]*8: raise RuntimeError('Truncated scout frame')
            sp.run(FF+['-f','rawvideo','-pix_fmt','rgba64le','-s','752x320','-i','-',
                    '-frames:v','1','-update','1',str(dest/f'f{start+i*step:04}.png')],input=p,check=True)
    finally:
        proc.stdout.close()
        if proc.wait(): raise RuntimeError('Valley renderer failed')
if __name__=='__main__':
    build()
    if len(sys.argv)>1:
        scout(*map(int,sys.argv[1:4]),sys.argv[4])
