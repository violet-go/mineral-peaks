"""Blender geometry for The Returning Light. Metres; +Z up, +Y down-valley."""
import math
from pathlib import Path
import struct
import bpy
import numpy as np
from mathutils import Vector, Matrix

V = Vector
Z = V((0, 0, 1))
X = V((1, 0, 0))
Y = V((0, 1, 0))
TAU = math.tau
ROCK, BARK, PINE, LEAF, WOOD, TILE, GILT, STONE, FALL, SPRAY, MOSS = range(11)
palette = [(0.04, .18, .22), (.12, .05, .022), (.024, .092, .065),
           (.8, .22, .02), (.32, .095, .03), (.055, .09, .12),
           (.92, .53, .1), (.33, .27, .18), (.42, .62, .8),
           (.7, .78, .87), (.14, .23, .06)]
kinds = ('Azurite', 'Heartwood', 'Needles', 'Maple', 'Lacquer',
         'Glaze', 'Bronze', 'Ashlar', 'Cataract', 'Foam', 'Lichen')

def unit(v):
    if v.length_squared < 1e-14:
        raise ValueError("zero length axis")
    return v.normalized()

def segment_basis(a, b, up=Z):
    t = unit(b - a)
    v = t.cross(up)
    if v.length_squared < 1e-8:
        v = t.cross(X if abs(t.x)<0.9 else Y)
    v.normalize()
    return v, t.cross(v).normalized()

def spline(points, steps=4):
    p = [V(v) for v in points]
    result = []
    for i in range(len(p)-1):
        a, b, c, d = p[max(i-1,0)],p[i],p[i+1],p[min(i+2,len(p)-1)]
        for j in range(steps):
            u = j / steps
            result.append(b+0.5*u*((c-a)+u*((2*a-5*b+4*c-d)+u*(-a+3*b-3*c+d))))
    return result+[p[-1]]

def start():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for name, color in zip(kinds, palette):
        mat = bpy.data.materials.new(name)
        mat.diffuse_color = (*color,1)
    for label in ("Karst", "Timber", "Pines", "Autumn", "Falls", "Optics"):
        collection=bpy.data.collections.new(label)
        bpy.context.scene.collection.children.link(collection)

class Mesh:
    def __init__(self):
        self.p = []
        self.uv = []
        self.f = []
        self.chunks = []

    def flush(self):
        if self.p:
            self.chunks.append((np.asarray(self.p, dtype='f'), np.asarray(self.uv,dtype='f'),
                                np.asarray(self.f,dtype='i')))
            self.p, self.uv, self.f = [],[],[]

    def arrays(self, p, uv, f):
        self.chunks.append((np.asarray(p, dtype='f').reshape(-1,3),
                            np.asarray(uv,dtype='f').reshape(-1,4),
                            np.asarray(f,dtype='i').reshape(-1,3)))

    def vertex(self, p, uv):
        self.p.append(tuple(p))
        self.uv.append(uv)

    def quad(self, a,b,c,d):
        self.f.extend(((a,b,c),(c,d,a)))

    def beam(self, a, b, w, h, kind=WOOD, tint=.5, up=Z, ao=1., bevel=.13):
        a,b = V(a),V(b)
        u,v = segment_basis(a,b,up)
        length = (b-a).length
        u *= .5*w
        v *= .5*h
        # Doubled long edges keep a broad flat face and a catchlight on the arris.
        k=1.-bevel
        ring = ((1,-k),(1,k),(k,1),(-k,1),(-1,k),(-1,-k),(-k,-1),(k,-1))
        tag = kind+tint*.84
        for j,(x,y) in enumerate(ring):
            x1,y1=ring[(j+1)%8]
            n = len(self.p)
            for p,xx,yy,l in ((a,x,y,0),(a,x1,y1,0),(b,x1,y1,length),(b,x,y,length)):
                self.vertex(p+xx*u+yy*v,(l, (j+int(xx!=x or yy!=y))*(w+h)*.25,ao,tag))
            self.quad(n,n+1,n+2,n+3)
        for sign,p in enumerate((a,b)):
            n = len(self.p)
            for x,y in ring:
                self.vertex(p+x*u+y*v,(x*w*.5,y*h*.5,ao,tag))
            for i in range(1,7):
                self.f.append((n,n+i,n+i+1) if sign else (n,n+i+1,n+i))

    def tube(self, points, radii, kind=BARK, tint=.5, sides=9, squash=1., ao=1., twist=0., caps=True):
        pts=[V(p) for p in points]
        n = len(self.p)
        length = 0.
        u,_=segment_basis(pts[0],pts[1])
        for i,p in enumerate(pts):
            if i: length += (p-pts[i-1]).length
            t = unit(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)])
            v = unit(t.cross(u))
            u = v.cross(t)
            for j in range(sides+1):
                th = j*TAU/sides
                phase = th+twist*i
                r = radii[i]*(1+.09*math.cos(th*4+1.2*i/len(pts)) if kind==BARK else 1)
                self.vertex(p+r*(u*math.cos(phase)+v*squash*math.sin(phase)),
                            (length,th if kind==BARK else th*r,ao,kind+tint*.84))
                if i and j:
                    k = len(self.p)-1
                    self.quad(k-sides-2,k-sides-1,k,k-1)
        if caps:
            end=n+(len(pts)-1)*(sides+1)
            for i in range(1,sides-1):
                self.f.extend(((n,n+i+1,n+i),(end,end+i,end+i+1)))
        if len(self.p)>180000:
            self.flush()

    def finish(self,name,group):
        self.flush()
        if not self.chunks: raise ValueError('No geometry '+name)
        pos=np.concatenate([ch[0] for ch in self.chunks])
        attr=np.concatenate([ch[1] for ch in self.chunks])
        off=0
        for p,_,f in self.chunks:
            f+=off
            off+=len(p)
        tri=np.concatenate([ch[2] for ch in self.chunks])
        self.chunks.clear()
        assert pos.shape[0]==attr.shape[0] and np.isfinite(pos).all() and np.isfinite(attr).all()
        assert tri.min()>=0 and tri.max()<len(pos)
        me=bpy.data.meshes.new(name)
        me.vertices.add(len(pos))
        me.vertices.foreach_set('co',pos.ravel())
        me.loops.add(tri.size)
        me.loops.foreach_set('vertex_index',tri.ravel())
        me.polygons.add(len(tri))
        me.polygons.foreach_set('loop_start',np.arange(0,tri.size,3,dtype='i'))
        me.update(calc_edges=True)
        a=me.attributes.new('mineral','FLOAT_COLOR','POINT')
        a.data.foreach_set('color',attr.ravel())
        for mat in kinds: me.materials.append(bpy.data.materials[mat])
        me.polygons.foreach_set('material_index',np.floor(attr[tri[:,0],3]).astype('i'))
        me.polygons.foreach_set('use_smooth',np.ones(len(tri),dtype=bool))
        obj=bpy.data.objects.new(name,me)
        bpy.data.collections[group].objects.link(obj)
        return obj

def copy_at(obj, loc, yaw, scale, first=False):
    other = obj if first else obj.copy()
    if not first: obj.users_collection[0].objects.link(other)
    other.location=loc
    other.rotation_euler.z=yaw
    other.scale=scale
    return other

def save(root):
    bpy.context.view_layer.update()
    objects={}
    for obj in bpy.context.scene.objects:
        if obj.type=='MESH':
            objects.setdefault(obj.data.name,[]).append(obj)
    total=0
    with (root/'valley.bin').open('wb') as out:
        out.write(struct.pack('<4sI',b'MPK4',len(objects)))
        for key,group in sorted(objects.items()):
            m=group[0].data
            m.calc_loop_triangles()
            nv=len(m.vertices)
            p=np.empty((nv,3),dtype='f')
            n=np.empty_like(p)
            uv=np.empty((nv,4),dtype='f')
            idx=np.empty((len(m.loop_triangles),3),dtype='I')
            m.vertices.foreach_get('co',p.ravel())
            m.vertex_normals.foreach_get('vector',n.ravel())
            m.attributes['mineral'].data.foreach_get('color',uv.ravel())
            m.loop_triangles.foreach_get('vertices',idx.ravel())
            count=len(group)*len(idx)
            total+=count
            print('%-24s %7d v %7d faces x %d'%(key,nv,len(idx),len(group)),flush=True)
            out.write(struct.pack('<IIII',nv,idx.size,len(group),int(group[0].users_collection[0].name=='Falls')))
            np.column_stack((p,n,uv)).astype('<f4').tofile(out)
            idx.astype('<u4').tofile(out)
            for ob in group:
                np.asarray(ob.matrix_world,dtype='<f4').T.copy().tofile(out)
    print(f'{total:,} instanced triangles',flush=True)
    # Open the scene on the same wide shot used for the film still.
    scene = bpy.context.scene
    scene.render.filepath = '//renders/'
    for screen in bpy.data.screens:
        for area in screen.areas:
            for space in area.spaces:
                if space.type == 'FILE_BROWSER' and space.params is not None:
                    space.params.directory = b'//'
                if screen.name == 'Layout' and space.type == 'VIEW_3D':
                    space.camera = scene.camera
                    space.clip_end = scene.camera.data.clip_end
                    space.shading.type = 'SOLID'
                    space.shading.color_type = 'MATERIAL'
                    space.overlay.show_overlays = False
                    space.region_3d.view_perspective = 'CAMERA'
    bpy.context.preferences.filepaths.save_version=0
    state=bpy.ops.wm.save_as_mainfile(filepath=str(root/'valley.blend'),compress=True)
    if 'FINISHED' not in state: raise RuntimeError(state)
