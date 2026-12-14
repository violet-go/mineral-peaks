"""Create the approach and headwater reach in a new scene, never over the original .blend."""
import sys
from pathlib import Path
import bpy
import numpy as np
import math
from mathutils import Matrix
src,output,track=map(Path,sys.argv[sys.argv.index('--')+1:])
sys.path.insert(0,str(src))
import mesh,karst
scene=bpy.context.scene
if 'Rainbow arch' not in scene.objects: raise RuntimeError('Not the original valley scene')
if output.resolve()==Path(bpy.data.filepath).parent.resolve(): raise RuntimeError('Do not overwrite the study')
output.mkdir(exist_ok=True,parents=True)
# The headwater sits directly under the ribbon roots at Y=312 m. The two ends
# of the sill enter the original mountain on either side of the channel.
for i,(x,y,z,rx,ry,z0) in enumerate([
    (54.1,330.0,138.35,12.8,16.7,93.5),
    (53.0,317.9,138.65,8.55,5.6,107.3),
    (45.1,318.2,139.45,3.59,6.9,108),
    (63.7,318.7,139.74,4.8,7.5,92),
    (46.6,317.2,138.72,1.4,4.8,133.6),
    (59.8,319.4,138.69,2.5,6.3,124),
    (33,390.2,169.4,40,18,76.2),
    (101,461.2,206.2,54,51,50),
    (16,530.0,200.7,72.8,84,21),
]):
    karst.peak(x,y,z,rx,ry,base=z0,detail=3 if i<6 else 2,flat=8 if i<6 else 3.9,
               seed=61571+i,level=i<6,tone=.22+(.41*i)% .61)
for name,m in karst.chunks.items():
    m.finish('Rim · '+name,'Karst')
# Flatten the upstream reach to one connected source. The split between
# ribbons is retained after they leave the lip, as are the impact fans.
me=bpy.data.objects['Flying white'].data
co=np.empty((len(me.vertices),3),'f')
me.vertices.foreach_get('co',co.ravel())
props=np.empty((len(co),4),'f')
me.attributes['mineral'].data.foreach_get('color',props.ravel())
s=props[:,1]
fade=np.clip((.76-s)/.76,0,1)
fade=fade*fade*(3-2*fade)
x=co[:,0]
edge=312.1+.32*np.sin(.75*x)+.44*np.cos(1.27*x)
co[:,1]+=fade*(edge-5.21*s-co[:,1])
co[:,2]+=fade*(139.04-4.905*np.maximum(s,0)**2+.046*np.sin(1.7*x-2.6*s)-co[:,2])
me.vertices.foreach_set('co',co.ravel())
me.update()

# Droplets entrained by the accelerating sheet, independent of the impact fans.
rng=np.random.default_rng(40231)
mist=mesh.Mesh()
n=13920
q=rng.uniform(-1.,1.,(n,1)).astype('f')
seed=rng.random((n,1),dtype='f')
phase=rng.random((n,1),dtype='f')
p=np.column_stack((54.23+6.1*q,312.03+1.41*(seed-.5),139.11+.07*q))
ps=np.repeat(p[:,None,:],4,axis=1)
attr=np.zeros((n,4,4),'f')
attr[:,:,0]=np.array([-1,1,1,-1])
attr[:,:,1]=phase
attr[:,:,2]=np.array([3.,3.,3.5,3.5])
attr[:,:,3]=mesh.SPRAY+seed*.87
ps[:,:,0]+=.007*attr[:,:,0]
ps[:,:,2]+=np.array([0,0,.028,.028])
mist.arrays(ps,attr,np.arange(n)[:,None]*4+np.array([0,1,2,2,3,0]))
mist.finish('Mist at source','Falls')

cam=scene.camera
cam.animation_data_clear()
cam.data.animation_data_clear()
cam.data.sensor_fit='HORIZONTAL'
cam.data.sensor_width=36.
cam.rotation_mode='QUATERNION'
scene.timeline_markers.clear()
for label,sec in [('River turn',26),('Pine shadow',34),('First arch',50),('Under timber',72),('Rise',79),('Crest',90)]:
    scene.timeline_markers.new(label,frame=sec*24)
poses=np.fromfile(track,'<f4').reshape((-1,8))
# The original LOD choices only considered the distant panorama. Estimate the
# largest projected height over this camera path with a padded view frustum.
views=poses[1200:2161:6]
az,el=views[:,3],views[:,4]
fronts=np.stack((np.sin(az)*np.cos(el),np.cos(az)*np.cos(el),np.sin(el)),axis=1)
rights=np.stack((np.cos(az),-np.sin(az),np.zeros_like(az)),axis=1)
ups=np.cross(rights,fronts)
refined=0
for family in ('Pines','Autumn'):
    for tree in list(bpy.data.collections[family].objects):
        typ=tree.data.name.split(' ')[-1]
        if typ[:2] not in ('0.','1.'): continue
        height=float(tree.scale.z)
        d=np.asarray(tree.location)+np.array([0.,0.,.58*height])-views[:,:3]
        z=np.sum(d*fronts,axis=1)
        side=np.abs(np.sum(d*rights,axis=1))
        top=np.abs(np.sum(d*ups,axis=1))
        canSee=(z>.01)&(side<z*.85+height)&(top<z*.46+height)
        if not canSee.any():continue
        size=np.max((height*views[canSee,5]*2560)/np.maximum(3,z[canSee]))
        detail=2 if size>86 else 1 if size>29 else 0
        if detail>int(typ[0]):
            tree.data=bpy.data.meshes[f'{family} {detail}.{typ[2]}']
            refined+=1
print('Trees with new lens detail:',refined,flush=True)
for frame in (*range(624,817),*range(1200,2161)):
    x,y,z,yaw,pitch,focal,cy,bank=poses[frame].tolist()
    front=mesh.V((math.sin(yaw)*math.cos(pitch),math.cos(yaw)*math.cos(pitch),math.sin(pitch)))
    r=mesh.V((math.cos(yaw),-math.sin(yaw),0))
    r=r*math.cos(bank)+r.cross(front)*math.sin(bank)
    cam.location=(x,y,z)
    cam.rotation_quaternion=Matrix((r,r.cross(front),-front)).transposed().to_quaternion()
    cam.data.lens=focal*36
    cam.data.shift_y=cy-.5/2.35
    for item,key in ((cam,'location'),(cam,'rotation_quaternion'),(cam.data,'lens'),(cam.data,'shift_y')):
        if not item.keyframe_insert(data_path=key,frame=frame): raise ValueError(key)
scene.frame_start,scene.frame_end=1200,2159
scene.frame_set(1548)
mesh.save(output)
