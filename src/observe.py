"""Compare tracked texture and a fixed-screen control in the encoded moving shot.
Run with Blender on the saved scene; this file reports observations, not a pass mark.
"""
import sys
import subprocess
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from film import FPS, PROOF_START, PROOF_COUNT, WORK, PREFIX, SIZE

scene = bpy.context.scene
width, height = SIZE

def read_camera(frame):
    scene.frame_set(frame)
    cam = scene.camera
    m = np.asarray(cam.matrix_world, dtype=float)
    data = cam.data
    return (m[:3,3], m[:3,0], -m[:3,2], m[:3,1],
            width*data.lens/data.sensor_width, height/2 + width*data.shift_y)

def project(pose, p):
    eye,right,forward,up,focal,cy = pose
    direction = p-eye
    depth = direction @ forward
    return np.stack((width/2-.5 + focal*(direction @ right)/depth,
                     cy-.5 - focal*(direction @ up)/depth),axis=-1)

def rock(pose, x, y, dg):
    eye,r,f,u,l,c = pose
    direction = f*l+r*(x+.5-width/2)+u*(c-.5-y)
    direction /= np.linalg.norm(direction)
    hit,p,n,face,obj,matrix = scene.ray_cast(dg,Vector(eye),Vector(direction),distance=840.)
    if not hit or obj.users_collection[0].name != 'Karst' or abs(np.dot(n,direction))<.41:
        return None
    return np.array(p),obj.name

def landmarks(poses):
    # A fixed grid, no search in the decoded image. Check first and last visibility
    # on geometry; disocclusions and the silhouettes do not measure surface stability.
    dg = bpy.context.evaluated_depsgraph_get()
    points = []
    for y in range(201,height-40,107):
        for x in range(127,width-40,145):
            pixel=rock(poses[0],x,y,dg)
            if pixel is None: continue
            p,name=pixel
            last=project(poses[-1],p)
            if not (18<=last[0]<width-18 and 18<=last[1]<height-18): continue
            end=rock(poses[-1],*last,dg)
            if end is None or np.linalg.norm(end[0]-p)>.26: continue
            patch=[]
            for dy in range(-10,11,2):
                for dx in range(-10,11,2):
                    q=rock(poses[0],x+dx,y+dy,dg)
                    if q is None or q[1]!=name or np.linalg.norm(q[0]-p)>max(1.,p[1]*.023):
                        break
                    patch.append(q[0])
                if len(patch)%11: break
            if len(patch)==121: points.append(patch)
    return np.asarray(points)

def sample(image, xy):
    x,y = xy[...,0],xy[...,1]
    i=np.clip(np.floor(x).astype(int),0,width-2)
    j=np.clip(np.floor(y).astype(int),0,height-2)
    u=np.clip(x-i,0,1)
    v=np.clip(y-j,0,1)
    return ((1-u)*image[j,i]+u*image[j,i+1])*(1-v)+((1-u)*image[j+1,i]+u*image[j+1,i+1])*v

def decode(video, offset):
    command=['ffmpeg','-nostdin','-v','error','-xerror','-ss',str(offset/FPS),'-i',str(video),
             '-an','-frames:v',str(PROOF_COUNT),'-pix_fmt','gray','-f','rawvideo','pipe:1']
    with subprocess.Popen(command,stdout=subprocess.PIPE) as proc:
        for _ in range(PROOF_COUNT):
            yield np.frombuffer(proc.stdout.read(width*height),dtype='u1').reshape(height,width)
        if proc.wait(): raise RuntimeError("Video decode failed")

def ncc(first, last):
    a=first-first.mean(axis=-1,keepdims=True)
    b=last-last.mean(axis=-1,keepdims=True)
    return (a*b).sum(axis=-1)/np.maximum(1.e-7,np.linalg.norm(a,axis=-1)*np.linalg.norm(b,axis=-1))

def inspect():
    end=PROOF_START+PROOF_COUNT-1
    movie='--film' in sys.argv
    name=f'{PREFIX}-3760x1600-24p.mp4' if movie else f'{PREFIX}-f{PROOF_START:04d}-{end:04d}.mp4'
    poses=[read_camera(i) for i in range(PROOF_START,end+1)]
    points=landmarks(poses)
    pixels=np.stack([project(pose,points) for pose in poses])
    images=decode(WORK/name,PROOF_START if movie else 0)
    tracked=[]
    for i,frame in enumerate(images):
        tracked.append(sample(frame,pixels[i]))
    tracked=np.stack(tracked)
    stationary=sample(frame,pixels[0])
    shift=np.linalg.norm(pixels[-1,:,60]-pixels[0,:,60],axis=1)
    attached=ncc(tracked[0],tracked[-1])
    fixed=ncc(tracked[0],stationary)
    change=np.abs(np.diff(tracked,n=2,axis=0))
    contrast=tracked[0].std(axis=1)
    y=points[:,60,1]
    print(name, 'frames',PROOF_START,'through',end,'geometric patches',len(points))
    for label,region in [('foreground',y<140),('middle',(y>=140)&(y<300)),('distance',y>=300)]:
        mask=region&(contrast>=4)&(shift>8)
        print(label,'textured, displaced patches',int(mask.sum()),'of',int(region.sum()))
        if mask.any():
            print('median shift %.2f px; endpoint median NCC %.4f tracked / %.4f fixed; p95 |second difference| %.2f of 255'
                  %(np.median(shift[mask]),np.median(attached[mask]),np.median(fixed[mask]),
                    np.percentile(change[:,mask,:],95)))
inspect()
