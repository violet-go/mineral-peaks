# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["numpy==2.5.5","scipy==1.18.1","scikit-image==0.26.0"]
# ///
"""Reconstruct just the stratified part of the liquid, near the point of separation."""
import sys,struct,math
import numpy as np
from scipy import ndimage
from pathlib import Path
from skimage.measure import marching_cubes
from spillway import read

def frame(root,index,target):
    points,dims=read(root,index,'pp')
    velocity,dims2=read(root,index,'pVel')
    h=20./dims[0]
    if len(points)!=len(velocity) or not np.array_equal(dims,dims2):
        raise ValueError(index)
    xyz=(points-dims*.5)*h+np.array([54.,313.5,138.],'f')
    lower=np.array([44.2,305.1,133.15],'f')
    upper=np.array([63.8,318.1,142.3],'f')
    crop=(xyz>lower).all(axis=1)&(xyz<upper).all(axis=1)
    velocity=np.ascontiguousarray(velocity[crop]*(2.5*h))
    pos=xyz[crop]
    # Particle count and momentum use identical B-spline support. Trilinear
    # assignment keeps a small feature from popping across the cell boundaries.
    cell=h*.79
    shape=np.ceil((upper-lower)/cell).astype(int)+5
    ij=(pos-lower)/cell+1.5
    base=ij.astype('i')
    frac=ij-base
    key=base[:,0]*shape[1]*shape[2]+base[:,1]*shape[2]+base[:,2]
    volume=int(shape.prod())
    edges=[]
    for x in range(2):
        for y in range(2):
            for z in range(2):
                weight=np.prod(1.-np.abs(frac-np.array([x,y,z])),axis=1)
                edges.append((key+x*shape[1]*shape[2]+y*shape[2]+z,weight))
    def splat(data):
        m=np.zeros(volume,'f')
        for where,mass in edges:m+=np.bincount(where,weights=mass*data,minlength=volume).astype('f')
        return ndimage.gaussian_filter(m.reshape(tuple(shape)),.96,mode='constant',truncate=3.4)
    field=splat(1.)
    positive=field[field>.9]
    if len(positive)<5000:raise RuntimeError('Insufficient bulk at FLIP sill')
    iso=1.55
    vertices,triangles,normals,values=marching_cubes(field,level=iso,gradient_direction='descent',
                                          allow_degenerate=False,method='lewiner')
    def mapped(q):
        return ndimage.map_coordinates(q,vertices.T,order=1,mode='nearest')
    momentum=np.stack([mapped(splat(velocity[:,j])) for j in range(3)],axis=1)/iso
    v=lower+(vertices-1.5)*cell
    # The normal gradient cleanly separates thin, merging skins from bulk.
    grain=np.linalg.norm(normals,axis=1)
    if not np.isfinite(v).all() or not np.isfinite(momentum).all():raise RuntimeError(index)
    pts=np.column_stack((v,normals,momentum,grain)).astype('<f4')
    tmp=target.with_suffix('.part')
    with tmp.open('wb') as f:
        f.write(struct.pack('<II',len(vertices),triangles.size))
        pts.tofile(f)
        triangles.astype('<u4').tofile(f)
    tmp.replace(target)
    return len(vertices),len(triangles),np.percentile(np.linalg.norm(momentum,axis=1),[10,90]).round(2)
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('cache',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('first',type=int)
    parser.add_argument('count',type=int)
    parser.add_argument('--step',type=int,default=1)
    parser.add_argument('--offset',type=int,default=1-36*24)
    a=parser.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    for i in range(a.first,a.first+a.count,a.step):
        target=a.out/f'skin-{i:04}.bin'
        if target.is_file():continue
        n=i+a.offset
        stats=frame(a.cache,n,target)
        if i==a.first or i%24==0 or a.step>1:print('SURFACE',i,n,stats,flush=True)
