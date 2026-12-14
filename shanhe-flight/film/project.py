# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Expose a 3D projection set plus moving foreground and participating media."""
import struct
import argparse
import sys
from journey import *

def build():
    BUILD.mkdir(parents=True,exist_ok=True)
    x=['xcrun','--sdk','macosx']
    sp.run(x+['metal','-std=metal3.2','-O3','-c',str(HERE/'flight.metal'),
              '-o',str(BUILD/'views.air')],check=True)
    sp.run(x+['metallib',str(BUILD/'views.air'),'-o',str(BUILD/'views.metallib')],check=True)
    sp.run(x+['clang++','-std=c++20','-fobjc-arc','-O3','-Wall','-Wextra','-framework',
              'Foundation','-framework','Metal',str(HERE/'flight.mm'),'-o',str(BUILD/'views')],check=True)

def render(shot,first,n,size,samples,step=1):
    if first<shot.first or first+(n-1)*step>=shot.until: raise ValueError(shot)
    poses=BUILD/f'{shot.name}-{first}-{n}-{samples}-{step}.lens'
    with poses.open('wb') as f:
        for j in range(n):
            for i in range(samples):
                t=(first+step*j+.5+((i+.5)/samples-.5)*.48)/FPS
                x,y,z,az,el,fl,cy,roll=camera(shot,t)
                c,s=math.cos(az),math.sin(az)
                ce,se=math.cos(el),math.sin(el)
                cr,sr=math.cos(roll),math.sin(roll)
                r=(cr*c-sr*se*s,-cr*s-sr*se*c,sr*ce)
                front=(ce*s,ce*c,se)
                up=(-sr*c-cr*s*se,sr*s-cr*c*se,cr*ce)
                dx=(((i*5)%samples)+.5)/samples-.5
                k=int(f'{i:0{max(1,samples.bit_length()-1)}b}'[::-1],2)
                dy=(k+.5)/samples-.5
                f.write(struct.pack('<24f',x,y,z,t,*r,fl,*front,cy,*up,0.,dx,dy,*size,shot.picture,i,samples,0.))
    return sp.Popen([str(BUILD/'views'),str(shot.picture),*map(str,size),str(n),str(samples),
                     str(poses)],cwd=OUT,stdout=sp.PIPE)
def look(times,folder,w=1128,samples=1):
    folder=Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    h=round(w/SCOPE)
    for time in times:
        f=round(time*FPS)
        shot=shot_at(f/FPS)
        p=render(shot,f,1,(w,h),samples)
        try:
            sp.run(FF+['-f','rawvideo','-pix_fmt','rgba64le','-s',f'{w}x{h}','-i','-',
                       '-frames:v','1','-update','1',str(folder/f'f{f:04}.png')],stdin=p.stdout,check=True)
        finally:
            p.stdout.close()
            if p.wait(): raise RuntimeError(shot)
        print('exposed',f,shot.name,flush=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--look',nargs='+',type=float)
    ap.add_argument('--out',type=Path)
    ap.add_argument('--width',type=int,default=1128)
    ap.add_argument('--samples',type=int,choices=(1,2,4,8,16),default=1)
    a=ap.parse_args()
    build()
    if a.look: look(a.look,a.out,a.width,a.samples)
