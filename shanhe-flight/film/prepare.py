# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["numpy==2.5.5","opencv-python-headless==5.1.0.95","onnxruntime==1.32.0","scipy==1.18.1"]
# ///
"""Bake projector coordinates and relative inverse depth. The paintings stay immutable."""
from journey import *
import argparse
import cv2
import numpy as np
import json, hashlib
import onnxruntime as ort
from scipy.ndimage import gaussian_filter
import struct

REV='4472b7362082ad9968fee890ca0f1e5aca36b93d'
DIGEST='afb6a5c28f3b6bf1618c6e43f02073ef9dfdc70e937502d51603e57b0a1df10c'
def digest(path):
    with open(path,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def model():
    file=ASSETS/'depth.onnx'
    if not file.exists():
        stage=file.with_suffix('.partial')
        url=f'https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/{REV}/onnx/model.onnx'
        sp.run(['curl','-fsSL','--max-time','300','--retry','2',url,'-o',str(stage)],check=True)
        if digest(stage)!=DIGEST: raise ValueError('Model receipt mismatch')
        stage.replace(file)
    if digest(file)!=DIGEST: raise ValueError('Model hash mismatch')
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=6
    return ort.InferenceSession(str(file),opt,providers=['CPUExecutionProvider'])

def book():
    src=(ART/'index.html').read_text()
    rows=json.JSONDecoder().raw_decode(src.split('const shots=',1)[1])[0]
    return {i+1:ART/r['src'] for i,r in enumerate(rows)}
def infer(net,bgr):
    source=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
    src=cv2.resize(source,(1218,518),interpolation=cv2.INTER_AREA)
    src=src.astype('f')/255
    src=(src-np.array([.485,.456,.406],'f'))/np.array([.229,.224,.225],'f')
    raw=net.run(['predicted_depth'],{'pixel_values':np.ascontiguousarray(src.transpose(2,0,1)[None])})[0][0]
    lo,hi=np.percentile(raw,[.35,99.65])
    if not (np.isfinite(raw).all() and hi>lo): raise RuntimeError('Invalid relative depth')
    return np.clip((raw-lo)/(hi-lo),0,1).astype('f')

def measure(net,k,path):
    bgr=cv2.imread(str(path),cv2.IMREAD_COLOR)
    if bgr is None: raise OSError(path)
    h,w=bgr.shape[:2]
    rel=infer(net,bgr)
    # Reduced depth curvature is deliberate at the silhouette of finely divided foliage.
    # The cloud bank has no reliable monocular range: let the air volume do more work.
    shape=(960,408)
    y,x=np.mgrid[0:shape[1],0:shape[0]].astype('f')
    x/=shape[0]-1
    y/=shape[1]-1
    q=cv2.resize(rel,shape,interpolation=cv2.INTER_LINEAR)
    q=cv2.bilateralFilter(q,11,.1,3.)
    if k==1: q=np.where(y>.44, .24+1.25*(y-.44),q*.65)
    if k==2: q*=.43
    if k==3: q=.65*q+.34*x+.08*y
    if k==4: q=.77*q+.07*y
    if k==6: q=.68*q+.25*y
    if k==7: q=.54*q+.33*y+.06*x
    if k==8: q=.72*q+.1*y
    if k==9: q=.16+q*.28
    if k==10: q=np.where(y>.61,np.maximum(.24+1.72*(y-.61),.88*q),.88*q)
    if k==12: q=.36*q+.42*y
    # Restrict the derivative of the broad surface to avoid folded cliffs when
    # leaving the projector's centre. Separate occluding banks remain distinct.
    q=gaussian_filter(q, {7:10,6:7,8:6,9:7,3:9,10:5,12:5}.get(k,3))
    disp=.125+.875*np.clip(q,0,1)
    rgba=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGBA)
    part=ASSETS/f'p{k:02}.partial'
    with part.open('wb') as f:
        f.write(struct.pack('<4I',w,h,*shape))
        f.write(rgba.tobytes())
        f.write(disp.astype('<f4').tobytes())
    part.replace(part.with_suffix('.proj'))
    return dict(id=k,path=str(path.relative_to(ART)),size=[w,h],sha256=digest(path),
                depth=[round(float(v),4) for v in np.percentile(disp,[1,50,99])])

def banks():
    data=json.loads((ART/'plates/compose.json').read_text())
    for i,ref in enumerate(data['base_layers'][1:],1):
        layer=cv2.imread(str(ART/ref),cv2.IMREAD_UNCHANGED)
        if layer is None or layer.shape[2]!=4: raise ValueError('Cliff layer is not RGBA')
        h,w=layer.shape[:2]
        with open(ASSETS/f'bank{i}.rgba','wb') as f:
            f.write(struct.pack('<II',w,h))
            f.write(cv2.cvtColor(layer,cv2.COLOR_BGRA2RGBA).tobytes())
        print('bank',i,w,h,np.percentile(layer[:,:,3],[10,50,90]))
    return ART/data['base_layers'][0]
if __name__=='__main__':
    ASSETS.mkdir(parents=True,exist_ok=True)
    parser=argparse.ArgumentParser()
    parser.add_argument('--only',nargs='+',type=int)
    args=parser.parse_args()
    net=model()
    pictures=book()
    pictures[2]=banks()
    meta=ASSETS/'projectors.json'
    records=json.loads(meta.read_text()) if meta.exists() else {}
    for k in sorted({s.picture for s in SHOTS if s.picture>0}):
        if args.only and k not in args.only: continue
        info=measure(net,k,pictures[k])
        records[str(k)]=info
        print(k,info['path'],info['size'],info['depth'],flush=True)
    meta.write_text(json.dumps(records,indent=2,ensure_ascii=False)+'\n')
