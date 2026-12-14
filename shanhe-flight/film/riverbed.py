"""Sample the terrain in its own world coordinates, before water is placed."""
import bpy
import numpy as np
from mathutils import Vector
from pathlib import Path
import sys

def capture(dest):
    scene=bpy.context.scene
    for obj in scene.objects:
        if obj.type!='MESH' or obj.users_collection[0].name!='Karst':
            obj.hide_set(True)
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    down=Vector((0,0,-1))
    def height(x,y):
        ok,p,*_=scene.ray_cast(dg,Vector((x,y,199.)),down,distance=231.)
        return p.z if ok else -20.
    grid=np.array([[height(x*.125+22.,y*.125+246.) for x in range(385)] for y in range(689)],'<f4')
    dest=Path(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    grid.tofile(dest)
    print('BED',dest,grid.shape,float(grid.min()),float(grid.max()))

if __name__=='__main__':capture(sys.argv[sys.argv.index('--')+1])
