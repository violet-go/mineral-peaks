"""Build once in headless Blender. The .blend and packed Metal streams share the same meshes."""
import math
import sys
from pathlib import Path
import bpy
import numpy as np

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
import mesh
import karst
import timber
import trees

def waterfall():
    rng=np.random.default_rng(3031)
    m=mesh.Mesh()
    def ribbon(offset,edge,width,speed,drift,seed,small):
        # s is time since launch. Downward velocity at the lip is continuous with the approach.
        rows=289 if not small else 136
        cols=50 if not small else 9
        s=np.linspace(-1.87,8.87,rows,dtype='f')[:,None]
        t=np.linspace(-1,1,cols,dtype='f')[None,:]
        first=np.minimum(s,3.36)
        second=np.clip(s-3.36,0,2.85)
        third=np.maximum(0,s-6.21)
        z=139.1-4.905*np.maximum(0,first)**2-4.905*(second**2+third**2)-3.4*(second+third)
        splay=(1-np.exp(-second*4))+.83*(1-np.exp(-third*4))
        w=width*(.88+.022*s+.19*splay+.11*np.sin(s*2.78))
        channel=offset+w*t
        x=54.+channel+drift*first+.64*np.sin(channel*.37+s*1.53+seed)+.18*np.sin(5*s+.9*channel)
        x-=1.35*second+1.66*third+1.96*splay
        x+=splay*(seed-.55)*4.8+.64*np.sin(2*channel+s)*splay
        y=edge-speed*first+1.34*np.sin(.51*channel+.31*s)+.53*np.cos(1.58*channel+.71*s+seed)
        y-=(second+third)*(4.46+seed*1.1)+3.85*splay
        z=z+.19*np.sin(.77*channel+.43*s)+.17*np.sin(1.47*channel+.78*s+seed)
        p=np.stack((x,y,z),axis=-1)
        attr=np.zeros((rows,cols,4),'f')
        attr[:,:,0]=t
        attr[:,:,1]=s
        attr[:,:,2]=width
        attr[:,:,3]=mesh.FALL+.87*seed
        f=karst.grid_faces(rows,cols)
        m.arrays(p,attr,f[:,::-1].copy())
    ribbon(0,312,5.91,5.09,-1.25,.27,False)
    ribbon(-1.2,311.3,2.18,5.54,-1.47,.58,False)
    ribbon(3.1,311.9,1.56,5.33,-1.66,.79,False)
    for _ in range(49):
        ribbon(rng.uniform(-6.4,6.5),rng.uniform(309.4,312.6),rng.uniform(.056,.49),
               rng.uniform(4.68,7.73),rng.uniform(-2.46,-.44),rng.random(),True)
    m.finish('Flying white','Falls')
    spray=mesh.Mesh()
    # Fans of water leaving the two ledges at different angles. Motion follows
    # a ballistic trajectory in world space; the phase stored on each drop is stable.
    for stage,(cx,cy,cz,span) in enumerate(((48.,289.4,83.1,6.4),(42.5,273.6,35.,7.5),(36.,256.,2.,10.))):
        n=2800 if stage<2 else 4700
        v=rng.uniform(0,1,(n,1))
        phase=rng.uniform(0,1,(n,1))
        seed=rng.uniform(0,1,(n,1))
        start=np.hstack((cx+span*(2*v-1),cy+2.7*rng.uniform(-1,1,(n,1)),cz+rng.uniform(-1,1,(n,1))))
        vert=np.repeat(start[:,None,:],4,axis=1)
        uv=np.zeros((n,4,4),'f')
        uv[:,:,0]=np.array([-1,1,1,-1])
        uv[:,:,1]=phase
        uv[:,:,2]=stage+np.array([0,0,.5,.5])
        uv[:,:,3]=mesh.SPRAY+seed*.87
        # Keep a non-degenerate editable proxy for the static scene.
        vert[:,:,0]+=.035*uv[:,:,0]
        vert[:,:,2]+=np.array([0.,0.,.16,.16])
        faces=np.arange(n)[:,None]*4+np.array([0,1,2,2,3,0])
        spray.arrays(vert,uv,faces)
    spray.finish('Impact fans','Falls')

def guides():
    scene=bpy.context.scene
    camera=bpy.data.cameras.new('Valley lens')
    obj=bpy.data.objects.new('Panorama',camera)
    bpy.data.collections['Optics'].objects.link(obj)
    camera.sensor_fit='HORIZONTAL'
    camera.sensor_width=36
    camera.clip_start=.35
    camera.clip_end=6800
    scene.camera=obj
    obj.rotation_mode='QUATERNION'
    frames=np.loadtxt(root/'build/optics.tsv').reshape((-1,4,4))
    for frame,(eye,right,forward,up) in enumerate(frames):
        obj.location=eye[:3]
        basis=mesh.Matrix((right[:3],up[:3],-forward[:3])).transposed()
        obj.rotation_quaternion=basis.to_quaternion()
        camera.lens=36*right[3]/2560
        camera.shift_y=(forward[3]-2560/2.35*.5)/2560
        for data,prop in ((obj,'location'),(obj,'rotation_quaternion'),(camera,'lens'),(camera,'shift_y')):
            if not data.keyframe_insert(data_path=prop,frame=frame):
                raise RuntimeError(f'Camera guide key rejected at {frame} on {prop}')
    light=bpy.data.lights.new('Raking sun','SUN')
    sun=bpy.data.objects.new('Key light',light)
    bpy.data.collections['Optics'].objects.link(sun)
    sun.location=(-117,168,148)
    sun.rotation_euler=mesh.V((.615,-.739,-.276)).to_track_quat('-Z','Y').to_euler()
    light.energy=3.9
    light.use_temperature=True
    light.temperature=3800
    print('Sun colour (linear)',tuple(round(i/max(light.temperature_color),6) for i in light.temperature_color))
    light.angle=math.radians(.574)
    scene.render.engine='CYCLES'
    scene.render.resolution_x=3760
    scene.render.resolution_y=1600
    scene.render.fps=24
    scene.frame_start=0
    scene.frame_end=len(frames)-1
    for name,at in (('Current',0),('Arch',311),('Flute',408),('Ascent',633),('Panorama',754)):
        scene.timeline_markers.new(name,frame=at)
    scene.frame_set(754)

def build():
    mesh.start()
    path=timber.gallery_path()
    placements,bedrock=karst.build(path)
    timber.build(path,bedrock)
    del bedrock
    print('Timber ready',flush=True)
    trees.build(placements)
    waterfall()
    guides()
    mesh.save(root/'build')

build()
