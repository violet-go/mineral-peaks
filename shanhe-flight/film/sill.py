"""Resolve the entering water in metres. The air phase begins at the spillway."""
import math,sys,time
import bpy,numpy as np
from pathlib import Path
argv=sys.argv[sys.argv.index('--')+1:]
work=Path(argv[0])
resolution=int(argv[1]);end=int(argv[2])
work.mkdir(parents=True,exist_ok=False)
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.fps=24
s.frame_start=1;s.frame_end=end
s.gravity=(0,0,-9.81)
start=time.monotonic()
floor=np.fromfile(work.parent/'bed.f32','<f4').reshape((689,385))
def box(name,loc,size):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    o=bpy.context.object
    o.name=name
    o.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    return o
def fluid(o,kind):
    m=o.modifiers.new('Water '+kind,'FLUID')
    m.fluid_type=kind
    bpy.context.view_layer.update()
    return getattr(m,kind.lower()+'_settings')
# Close a decimated sample of the exact shot terrain around the sill.
verts=[];faces=[]
xs=list(range(42,67));ys=list(range(296,327))
nx=(len(xs)-1)*4+1;ny=(len(ys)-1)*4+1
for j in range(ny):
    for i in range(nx):
        x=xs[0]+i/4;y=ys[0]+j/4
        a=(int((y-246)*8),int((x-22)*8))
        z=float(floor[a])
        verts.append((x,y,max(123.,min(z,142.15))))
        if i and j:
            q=len(verts)-1;faces.append((q-nx-1,q-nx,q,q-1))
rim=list(range(nx))+list(range(2*nx-1,nx*ny,nx))+list(range(nx*ny-2,nx*ny-nx-1,-1))+list(range(nx*(ny-2),0,-nx))
bottom=[]
for j in rim:
    x,y,_=verts[j];bottom.append(len(verts));verts.append((x,y,117.))
for i,j in enumerate(rim):
    faces.append((rim[i-1],bottom[i-1],bottom[i],j))
faces.append(tuple(reversed(bottom)))
mesh=bpy.data.meshes.new('Spillway')
mesh.from_pydata(verts,[],faces);mesh.update()
rock=bpy.data.objects.new('Sill',mesh);s.collection.objects.link(rock)
e=fluid(rock,'EFFECTOR')
e.effector_type='COLLISION';e.surface_distance=.2
for i,(x,y,z,w,l,h,vx,vy) in enumerate([
  (54.,319.4,139.22,10.72,1.68,1.07,-.78,-4.73),
  (49.6,318.75,139.47,1.81,1.53,1.33,-1.67,-5.29),
  (53.85,318.41,139.33,1.67,1.56,1.18,-1.49,-3.22),
  (56.72,318.52,139.37,2.26,1.82,1.17,-.47,-5.77)]):
    emit=box('Watercourse '+str(i),(x,y,z),(w,l,h))
    f=fluid(emit,'FLOW')
    f.flow_type='LIQUID';f.flow_behavior='INFLOW';f.flow_source='MESH'
    f.use_initial_velocity=True;f.velocity_coord=(vx,vy,-.31);f.surface_distance=0.
    for n in range(1,end+10,9):
        tm=n/24.
        wave=.51*math.sin(1.376*tm+i*3.17)+.28*math.cos(3.73*tm+i*2.84)+.21*math.sin(6.419*tm+i)
        f.velocity_coord=(vx+.53*math.cos(1.753*tm+i),vy*(1.+.2*wave),-.21+.38*wave)
        f.keyframe_insert(data_path='velocity_coord',frame=n)
        emit.location.z=z+.117*wave
        emit.keyframe_insert(data_path='location',index=2,frame=n)
    emit.hide_render=True
domain=box('Upper fall',(54,313.5,138.),(20,17,10))
d=fluid(domain,'DOMAIN')
d.domain_type='LIQUID'
bpy.context.view_layer.update()
d.cache_type='MODULAR'
d.cache_directory=str(work/'cache')
d.cache_data_format='UNI'
d.cache_frame_start=1;d.cache_frame_end=end
d.resolution_max=resolution;d.time_scale=1.
d.simulation_method='FLIP';d.flip_ratio=.958
d.timesteps_min=1;d.timesteps_max=6
d.use_mesh=False
d.use_collision_border_bottom=False;d.use_collision_border_top=False
for side in ('left','right','front','back'):setattr(d,'use_collision_border_'+side,False)
s.frame_set(1)
bpy.context.view_layer.objects.active=domain
bpy.context.preferences.filepaths.save_version=0
def say(*a): print(round(time.monotonic()-start,2),*a,flush=True)
bpy.ops.wm.save_as_mainfile(filepath=str(work/'sill.blend'))
say('BAKING',resolution,end,d.cache_directory)
result=bpy.ops.fluid.bake_data()
say('DATA',result,d.has_cache_baked_data)
if 'FINISHED' not in result:raise RuntimeError(result)

if not d.has_cache_baked_data: raise RuntimeError('No FLIP cache')
bpy.ops.wm.save_as_mainfile(filepath=str(work/'sill.blend'))
