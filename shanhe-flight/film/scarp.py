"""Rock fingers downstream of the simulated sill break the free jet at staggered heights."""
from pathlib import Path
import bpy,sys,numpy as np,math
from mathutils import Vector,Matrix
src,output,path=map(Path,sys.argv[sys.argv.index('--')+1:])
sys.path.insert(0,str(src))
import karst,mesh
output.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene
scene.frame_set(1752)
if 'Rainbow arch' not in scene.objects:raise ValueError('No bridge')
# All the following contacts lie downstream of the FLIP volume (bottom Z = 133 m).
for i,(x,y,z,rx,ry,base,lean,shade,flat) in enumerate((
        (51.6,309.7,130.8,1.54,3.15,108.1,.21,.41,6.6),
        (53.1,311.9,128.2,2.43,4.6,105.1,-.32,.13,6.5),
        (55.9,306.6,122.23,1.56,3.92,98.6,.31,.59,4.7),
        (57.6,310.1,117.9,2.81,6.1,93.2,-.46,.21,5.7),
        (46.75,307.8,114.82,1.82,4.65,81.78,.17,.27,6.9),
        (44.43,308.61,108.1,2.85,5.92,76.2,.25,.11,6.7),
        (53.3,303.3,99.5,1.72,3.92,65.7,.25,.54,6.9),
        (51.7,305.4,97.85,2.95,6.1,66.4,-.4,.49,7.1),
        (44.62,299.1,88.2,2.36,4.9,70.3,.4,.19,5.9),
        (46.84,296.42,84.74,1.46,3.75,57.6,.29,.31,6.8),
        (51.2,293.9,82.74,2.17,3.19,54.1,-.48,.61,6.6),
        (53.99,296.6,80.66,2.7,4.9,48.9,-.45,.31,7.1))):
    karst.peak(x,y,z,rx,ry,base=base,detail=3,seed=188443+i,lean=lean,tone=shade,flat=flat)
for k,m in karst.chunks.items():m.finish('Eroded spill · '+k,'Karst')
# The smooth shelf, timber, pigments, and all trees keep the same world-space coordinates.
cam=scene.camera
poses=np.fromfile(path,'<f4').reshape((-1,8))
for f in range(1680,2161):
    x,y,z,yaw,pitch,focal,cy,bank=poses[f]
    front=Vector((math.sin(yaw)*math.cos(pitch),math.cos(yaw)*math.cos(pitch),math.sin(pitch)))
    r=Vector((math.cos(yaw),-math.sin(yaw),0))
    r=math.cos(bank)*r+math.sin(bank)*r.cross(front)
    cam.location=(x,y,z)
    cam.rotation_quaternion=Matrix((r,r.cross(front),-front)).transposed().to_quaternion()
    cam.data.lens=36*focal;cam.data.shift_y=cy-.5/2.35
    for obj,prop in ((cam,'location'),(cam,'rotation_quaternion'),(cam.data,'lens'),(cam.data,'shift_y')):
        obj.keyframe_insert(data_path=prop,frame=f)
scene.frame_set(1812)
mesh.save(output)
# Capture the new obstacles after saving the camera scene.
sys.path.insert(0,str(Path(__file__).resolve().parent))
from riverbed import capture
capture(output/'bed.f32')
