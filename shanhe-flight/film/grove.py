"""Grow the foreground occluders and leaf actors in Blender. Store a camera for each set."""
import bpy,sys,math,struct,json,random
import numpy as np
from pathlib import Path
from mathutils import Vector as V, Matrix
from math import sin,cos,pi
sys.path.insert(0,str(Path(__file__).parent))
from journey import *
rng=random.Random(408739)
R=rng.uniform
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.resolution_x,scene.render.resolution_y=MASTER
scene.render.fps=FPS
scene.frame_start=0;scene.frame_end=END-1
scene.render.engine='CYCLES'
scene.unit_settings.system='NONE'
meta=json.loads((ASSETS/'projectors.json').read_text())
# Coordinates share the projector, not the scene units of the bridge.
# Each set lives on its own local stage in Blender and at origin in Metal.
def point(u,v,d):
    return V(((u-.5)*d/.82,d,(.5-v)*d/(.82*SCOPE)))
def look(ref,offset,collection):
    _,_,gx,gy=struct.unpack('<4I',open(ASSETS/f'p{ref:02}.proj','rb').read(16))
    with open(ASSETS/f'p{ref:02}.proj','rb') as f:
        f.seek(-gx*gy*4,2)
        z=1/np.fromfile(f,'<f4').reshape((gy,gx))
    # A light proxy of the full-resolution Metal terrace for navigating the saved rig.
    kx=list(range(0,gx,5))+[gx-1];ky=list(range(0,gy,5))+[gy-1]
    pts=[point(i/(gx-1),j/(gy-1),float(z[j,i])) for j in ky for i in kx]
    tex=[(i/(gx-1),1-j/(gy-1)) for j in ky for i in kx]
    n=len(kx)
    faces=[(i,i+n,i+1+n,i+1) for i in range(len(pts)-n) if (i+1)%n]
    mesh=bpy.data.meshes.new(f'Folded painting {ref}')
    mesh.from_pydata(pts,[],faces)
    l=mesh.uv_layers.new()
    for loop in mesh.loops: l.data[loop.index].uv=tex[loop.vertex_index]
    mat=bpy.data.materials.new(f'Pigment {ref}')
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    img=nodes.new('ShaderNodeTexImage')
    img.image=bpy.data.images.load(str(ART/meta[str(ref)]['path']),check_existing=True)
    emit=nodes.new('ShaderNodeEmission')
    mat.node_tree.links.new(img.outputs['Color'],emit.inputs['Color'])
    mat.node_tree.links.new(emit.outputs[0],nodes.get('Material Output').inputs[0])
    mesh.materials.append(mat)
    ob=bpy.data.objects.new(mesh.name,mesh);ob.location=offset;collection.objects.link(ob)
    for shot in SHOTS:
        if shot.picture!=ref: continue
        data=bpy.data.cameras.new(shot.name)
        data.clip_start=.002;data.clip_end=14
        data.sensor_width=36;data.sensor_fit='HORIZONTAL'
        lens=bpy.data.objects.new(shot.name,data)
        collection.objects.link(lens)
        lens.rotation_mode='QUATERNION'
        for f in range(shot.first,shot.until+1):
            x,y,z,a,e,fl,cy,b=camera(shot,f/FPS)
            front=V((sin(a)*cos(e),cos(a)*cos(e),sin(e)))
            r=V((cos(a),-sin(a),0))
            r=cos(b)*r+sin(b)*r.cross(front)
            lens.location=offset+V((x,y,z))
            lens.rotation_quaternion=Matrix((r,r.cross(front),-front)).transposed().to_quaternion()
            data.lens=fl*36
            for thing,prop in ((lens,'location'),(lens,'rotation_quaternion'),(data,'lens')):
                thing.keyframe_insert(data_path=prop,frame=f)
        marker=scene.timeline_markers.new(shot.name,frame=shot.first)
        marker.camera=lens
        if ref==8: scene.camera=lens

# Per-vertex layout: world xyz, botanical class, two surface coordinates,
# stationary paint seed, compliance in the wind, a geometric normal and phase.
def v(p,k,a,b,seed,sway,phase):
    return (*p,k,a,b,seed,sway,0.,0.,0.,phase)
def tri(a,b,c):
    normal=(V(b[:3])-V(a[:3])).cross(V(c[:3])-V(a[:3]))
    if normal.length_squared<1.e-22: return
    normal.normalize()
    for vert in (a,b,c): vertices.append((*vert[:8],*normal,vert[11]))

def rod(p,q,r,t,k=0,bend=.0,steps=6):
    axis=(q-p).normalized()
    m=axis.orthogonal().normalized()
    n=m.cross(axis)
    seed=R(0,1)
    def pair(i):
        a=i*2*pi/steps
        radial=m*cos(a)+n*sin(a)
        return v(p+radial*r,k,i/steps,0.,seed,bend,seed*12),v(q+radial*t,k,i/steps,1.,seed,bend,seed*12)
    left=pair(0)
    for i in range(1,steps+1):
        right=pair(i)
        tri(left[0],right[0],left[1]);tri(left[1],right[0],right[1]);left=right

def blade(origin,axis,side,curvature,k,shade,strength):
    m=7 if k==1 else 3
    phase=R(0,6.28)
    def section(j):
        t=j/m
        centre=origin+t*axis+curvature*(t*t)
        w=(.02+.98*math.sin(t*pi)**.79)*(1.17-.42*t)
        return [v(centre+i*side*w+abs(i)*w*Y*side.length*.31,k,i,t,shade,
                  strength*t,phase) for i in (-1,0,1)]
    a=section(0)
    for j in range(1,m+1):
        b=section(j)
        for i in range(2):
            tri(a[i],a[i+1],b[i]);tri(b[i],a[i+1],b[i+1])
        a=b

def first_leaf():
    # One asymmetrical Japanese maple, seven folded lobes with toothed
    # margins. Coordinates on each rib continue across its two vanes.
    sequence=[(-1.97,.39),(-1.278,.716),(-.645,.916),(.025,1.),(.657,.884),(1.283,.684),(1.928,.42)]
    for index,(bearing,rad) in enumerate(sequence):
        radius=rad*.0207
        dir=V((-cos(bearing),sin(bearing),0.))
        across=V((sin(bearing),cos(bearing),0.))
        def row(t):
            central=sin(t*pi)
            curve=(.035+.062*sin(index*1.23))*t*t
            hub=dir*(radius*t)+across*(radius*curve)
            hub.z=.00058*central+.0029*t*t*(.76+.35*sin(index*1.6))
            line=[]
            for m in range(-5,6):
                u=m*.2
                # A leaf is widest below the middle. Teeth follow lateral veins.
                lobe=sin(pi*(t**.756))**.763*(1.-.48*t)
                tooth=((t*13.+.19*index+.14*u)%1.)**2
                width=.254*lobe+.119*(1.-t)**4
                width*=1.+(.17*tooth-.058)*t**.36
                width*=.9+.084*cos(17*t+u+index)
                width=max(width,.0003)
                q=hub+across*(u*radius*width)+dir*(radius*.035*tooth*abs(u)**3*central)
                q.z+=radius*(.04*u*u+.049*u*cos(index+.72)+.02*sin(t*12.+index))*central
                q.z+=radius*.019*sin(t*20.+u*4.)*central*abs(u)
                line.append(v(q,4,u,t,.34+.17*sin(index*3.9),t,bearing))
            return line
        a=row(0)
        for j in range(1,157):
            b=row(j/156)
            for m in range(10):
                tri(a[m],b[m],a[m+1]);tri(a[m+1],b[m],b[m+1])
            a=b
    prev=V((0,0,0))
    for j in range(1,21):
        t=j/20
        p=V((.0146*t,.001*sin(3.3*t)+.0013*t,.0012*t+.0051*t**3))
        rod(prev,p,.000298-.000131*t,.000298-.000131*(t+.05),5,steps=7)
        prev=p

def maple(p,length,width,k,shade):
    # A curved palmate outline with five deeply separated serrate lobes.
    phase=R(0,6.28)
    n=24 if k==4 else 12
    def tip(a,r):
        q=p+r*(length*math.cos(a)+width*math.sin(a))
        q.z+=length.length*r*r*(.11*math.sin(a*3+phase)+.08)
        return v(q,k,math.sin(a)*r,math.cos(a)*r,shade,.92*r,phase)
    base=v(p,k,0,0,shade,0,phase)
    for j in range(-2,3):
        centre=.756*j
        old=None
        for i in range(n+1):
            x=(i/n-.5)*2
            a=centre+x*.378
            r=(1-.168*abs(j))*(.216+.84*(1-abs(x))**.57)*(1+.084*(i%2))*(1+.037*sin(phase+8*x))
            new=tip(a,r)
            if old is not None: tri(base,old,new)
            old=new

def broom(p,axis,thickness,n):
    q=p+axis
    rod(p,q,thickness,thickness*.58,0)
    if n==0:
        for _ in range(36):
            a=R(-pi,pi)
            b=V((cos(a)*R(.005,.019),R(-.009,.009),R(.002,.015)))
            blade(q,b,V((-b.z,0,b.x)).normalized()*R(.000125,.00039),-Z*.003,2,R(.1,.92),.18)
    else:
        for sign in (-1,1):
            off=V((R(-.019,.019),R(-.023,.023),sign*R(.019,.055)))
            broom(q,axis*.63+off*(n/4),thickness*.58,n-1)

def bamboo(p,way,n):
    direction=way.normalized()
    q=p
    for i in range(n):
        h=direction*R(.042,.084)
        rod(q,q+h,.0024*(1-i/n)+.0007,.00095+.00095*(1-i/n))
        q+=h
        for j in range(3):
            direction2=(direction+V((R(-.61,.61),R(-.4,.4),R(-.28,.57)))).normalized()
            d=R(.065,.148)
            blade(q,direction2*d,V((.002,R(-.005,.005),R(.004,.012))),-Z*d*R(.28,.89),
                  1,R(.05,.95),R(.68,1.3))
        direction.z-=.082

def canopy(p,d,r,n):
    q=p+d
    # Successive offsets bend the twig without detaching its daughters.
    old=p
    across=d.orthogonal().normalized()
    bend=across*(d.length*.089*sin(66.*p.z+23.*p.x+17.*p.y))
    shape=V((-.038,.016,.107))*d.length
    for i in range(1,8):
        u=i/7
        pt=p+u*d+bend*sin(pi*u)+shape*(sin(pi*u)*u+.18*sin(4.*pi*u))
        rod(old,pt,r*(1.-.4*(u-1/7)),r*(1.-.4*u),0)
        old=pt
    if n>1:
        for side in (-1,1):
            u=.66+.17*side
            origin=p+u*d+bend*sin(pi*u)+shape*(sin(pi*u)*u+.18*sin(4.*pi*u))
            axial=(d.normalized()+across*side-.3*Z).normalized()
            end=origin+axial*.014
            rod(origin,end,r*.31,r*.12)
            for angle in (-.95,-.28,.35,1.06):
                direction=(axial+across*angle).normalized()
                maple(end,direction*.009,direction.cross(Y+Z*.37).normalized()*.008,3,R(.35,.94))
    if n:
        for j in range(3):
            axis=(d.normalized()+V((R(-.91,.91),R(-1.,1.),R(-.89,.89)))).normalized()
            canopy(q,axis*d.length*R(.45,.73),r*.52,n-1)
    else:
        for j in range(6):
            direction=V((R(-1,1),R(-1.,1.),R(-.83,.46))).normalized()
            w=direction.cross(Y+Z*.35).normalized()
            scale=R(.0034,.0113)
            maple(q+direction*.002,direction*scale,w*scale,3,R(.01,.97))

def make(ref):
    # Keep the art of each set independent of the density of its neighbours.
    rng.seed(408739+ref*314159)
    if ref==1:
        # Local vertices for the falling leaf, transformed as one elastic body by the shader.
        first_leaf()
    if ref==2:
        with (ASSETS/'bank2.rgba').open('rb') as source:
            width,height=struct.unpack('<II',source.read(8))
            image=np.fromfile(source,'u1').reshape(height,width,4)
        for j in range(113):
            u=rng.choice([.212,.222,.274,.293,.299,.356,.423])+R(-.004,.004)
            y=(height-int(np.argmax(image[::-1,round(u*width),3]>211)))/height
            d=1./(.925-.456*u+.116*y)
            p=point(u,y-.001,d)
            s=R(.0,.94)
            phase=R(0.,1.)
            radius=.00010+s*.00028
            corners=[v(p+X*radius*i-Z*radius*h*5,8,i,h,s,0,phase)
                     for i,h in [(-1,0),(1,0),(1,1),(-1,1)]]
            tri(corners[0],corners[1],corners[2]);tri(corners[2],corners[3],corners[0])
    if ref==3:
        for i in range(6):
            broom(V((-.52,.43,.25+i*.036)),V((.141,.003,-.022-.011*i)),.0067,5)
    if ref==4:
        broom(V((.621,.52,.318)),V((-.136,.03,-.057)),.012,5)
    if ref==7:
        for p,d in [((.463,.855,.196),(-.097,-.028,-.061)),((.454,.907,-.251),(-.117,.017,.061)),
                    ((-.162,.792,-.204),(.088,.024,.045)),((.004,.821,.227),(.044,.018,-.064)),
                    ((.454,1.01,.139),(-.034,.01,-.096))]:
            canopy(V(p),V(d),.00385,4)
    if ref==10:
        first_leaf()
    if ref==8:
        for x,y,s in [(-.29,.585,1),(.402,.62,-1),(-.58,.956,1),(.56,.82,-1)]:
            p=V((x,y,-.39))
            axis=V((s*.024,-.006,.119))
            for j in range(7):
                radius=.0118-.00042*j
                rod(p,p+axis,radius,radius-.0004,6,0,18)
                p+=axis
                rod(p-.001*Z,p+.0026*Z,radius*1.11,radius*1.12,7,0,18)
                if j in (3,4,5):
                    for q in range(2):
                        bamboo(p,V((s*R(.64,1.),R(-.28,.09),R(.05,.64))),
                               rng.randint(2,4))

def geometry(ref,offset,coll):
    if not vertices: return
    a=np.asarray(vertices,dtype='<f4')
    me=bpy.data.meshes.new(f'Brushwood {ref}')
    positions=a[:,:3].copy()
    if ref==10:
        amber=(a[:,3]==4)|(a[:,3]==5)
        positions[amber]=positions[amber]*1.64+np.array([.225,1.281,-.185])
    me.vertices.add(len(a));me.vertices.foreach_set('co',positions.ravel())
    me.loops.add(len(a));me.loops.foreach_set('vertex_index',np.arange(len(a),dtype='i'))
    me.polygons.add(len(a)//3);me.polygons.foreach_set('loop_start',np.arange(0,len(a),3,dtype='i'))
    me.update(calc_edges=True)
    for i,c in enumerate([(.12,.067,.026),(.174,.35,.12),(.063,.16,.08),(.87,.26,.014),
                          (.95,.41,.02),(.41,.15,.02),(.025,.108,.087),(.24,.25,.083),(.73,.82,.94)]):
        m=bpy.data.materials.get(f'Plant {i}') or bpy.data.materials.new(f'Plant {i}')
        m.diffuse_color=(*c,1.);me.materials.append(m)
    me.polygons.foreach_set('material_index',a[::3,3].astype('i'))
    ob=bpy.data.objects.new(me.name,me);ob.location=offset;coll.objects.link(ob)
    if ref==1: ob.location+=V((.105,.67,-.105))
    return a

records=[]
for ref in sorted(int(x) for x in meta):
    off=V((ref*19,0,0))
    coll=bpy.data.collections.new(f'Projection {ref}')
    scene.collection.children.link(coll)
    look(ref,off,coll)
    vertices=[]
    make(ref)
    buf=geometry(ref,off,coll)
    if buf is not None: records.append((ref,buf))
    print('Set',ref,len(vertices),'vertices',flush=True)
with (ASSETS/'foliage.bin').open('wb') as out:
    out.write(struct.pack('<II',0x31465247,len(records)))
    for index,buf in records:
        out.write(struct.pack('<II',index,len(buf)))
        out.write(buf.tobytes())
scene.frame_set(145*24)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'scenes/garden.blend'),compress=True)
