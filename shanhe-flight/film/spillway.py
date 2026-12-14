# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["numpy==2.5.5","scipy==1.18.1"]
# ///
"""Measure discharge through a vertical section of Blender's FLIP bake."""
import argparse, gzip, struct
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np


Z=136.35
def read(path,frame,prop):
    with gzip.open(path/f'{prop}_{frame:04}.uni','rb') as f:
        raw=f.read()
    count,x,y,z,tag,width=struct.unpack_from('<6i',raw,4)
    header=len(raw)-count*width
    if header!=292 or raw[:4]!=(b'PB02' if prop=='pp' else b'PD01') or width!=(16 if prop=='pp' else 12):
        raise ValueError((prop,raw[:4],header,width))
    return np.frombuffer(raw,'<f4',offset=header).reshape(count,width//4)[:,:3],np.asarray([x,y,z],'f')

def cross(task):
    path,index=task
    p,dims=read(path,index,'pp')
    v,d2=read(path,index,'pVel')
    if len(p)!=len(v) or not np.array_equal(dims,d2):raise ValueError(index)
    cell=20./dims[0]
    # Particle displacement measured between adjacent FLIP caches. One
    # frame is 2.5/24 solver time units at the shot's 24 fps.
    fallrate=v[:,2]*(cell*2.5)
    h=(p[:,2]-.5*dims[2])*cell+(138.-Z)
    select=(fallrate<-.87)&(h>=0)&(h+fallrate/24<0)
    d=cell*(p[select]-dims*.5)+np.array([54.,313.5,138.],'f')
    vel=v[select]*(cell*2.5)
    dt=(d[:,2]-Z)/(-vel[:,2])
    d+=vel*dt[:,None]
    keep=(d[:,0]>44.3)&(d[:,0]<63.62)&(d[:,1]<313.)&(d[:,1]>305.28)
    # Stratify by position, not by particle ID. Preserve multiple simultaneous
    # velocities at the same X, especially where the sheet tears away from rock.
    at=np.flatnonzero(keep)
    at=at[np.lexsort((d[at,1],d[at,0]))]
    rng=np.random.default_rng(index+3141)
    groups=len(at)//26
    if groups<12:raise RuntimeError(f'Insufficient flow at frame {index}')
    pick=at[26*np.arange(groups)+rng.integers(0,26,groups)]
    return index,np.column_stack((d[pick],dt[pick],vel[pick],np.ones(groups))).astype('<f4')
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('cache',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('start',type=int)
    ap.add_argument('end',type=int)
    a=ap.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    todo=[i for i in range(a.start,a.end+1) if not (a.out/f'{i:04}.flux').exists()]
    with ThreadPoolExecutor(5) as pool:
        for index,z in pool.map(cross,[(a.cache,i) for i in todo]):
            tmp=a.out/f'{index:04}.part'
            z.tofile(tmp)
            tmp.replace(tmp.with_suffix('.flux'))
            if index%100==0 or index in (a.start,a.end):print('Section',index,'parcels',len(z),'v',np.round(np.mean(z[:,4:7],axis=0),2),flush=True)
