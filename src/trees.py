"""Gnarled pines with whorls of bent needles; smaller scarlet maples in the notches."""
import math
import numpy as np
from mesh import Mesh, V, X, Y, Z, BARK, PINE, LEAF, TAU, spline, copy_at

def polar(a):
    return X*math.cos(a)+Y*math.sin(a)

def normal(a):
    return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1.e-7)

def clouds(mesh,rng,tufts,kind,lod):
    # Low faceted undergrowth is the core in shadow. Sprays on its rim are 3D fans.
    tufts=np.asarray(tufts,dtype='f')
    centers=tufts[:,:3]
    radii=tufts[:,3:4]
    tints=tufts[:,4:5]
    count=len(centers)
    leaf=kind==LEAF
    rngf=rng.random
    n=(5,7,8,9)[lod]
    th=(np.arange(n)[None,:]+rngf((count,1)))*TAU/n
    inner=.69 if lod>=2 and not leaf else .87 if leaf and lod>1 else 1.
    a=(.67+.5*rngf((count,n)))*radii*inner
    flat=.47 if leaf else .34
    rim=np.stack((np.cos(th)*a,np.sin(th)*a*.88,flat*a*rng.uniform(-.41,.46,a.shape)),axis=-1)
    top=np.column_stack((rng.uniform(-.25,.25,(count,2)),np.full(count,flat*1.37)))*radii
    bottom=-top*(.36 if lod==3 else .61)
    p=centers[:,None,:]+np.concatenate((rim,top[:,None,:],bottom[:,None,:]),axis=1)
    i=np.arange(count)[:,None]*(n+2)
    j=np.arange(n)[None,:]
    cap=i+n+0*j
    f=np.stack((i+j,i+(j+1)%n,cap,i+(j+1)%n,i+j,cap+1),axis=-1)
    uv=np.zeros((count,n+2,4),'f')
    uv[:,:,:2]=p[:,:,:2]
    uv[:,:,2]=.68
    uv[:,n,2]=.93
    uv[:,n+1,2]=.31
    uv[:,:,3]=kind+.83*tints
    mesh.arrays(p,uv,f)
    if lod==0: return
    repeats=(0,4,22,154 if not leaf else 23)[lod]
    ct=np.repeat(centers,repeats,axis=0)
    R=np.repeat(radii,repeats,axis=0)
    tint=np.repeat(tints,repeats,axis=0)
    num=len(ct)
    def rand():
        return rngf((num,1)).astype('f')
    az=rand()*TAU
    dr=np.hstack((np.cos(az),np.sin(az),np.zeros_like(az)))
    side=np.hstack((-np.sin(az),np.cos(az),np.zeros_like(az)))
    up=np.array([0,0,1],dtype='f')
    t=.21+.79*rand()**.59
    root=ct+(dr*t+up*(flat*(.91-t*t)+.22*(rand()-.5)))*R
    if not leaf and lod==3:
        # Seven tapered segments make a needle bundle readable in a moving silhouette.
        root=ct+(dr*t*.69+up*(.14-.25*t*t+.15*(rand()-.5)))*R
        L=(.47+.71*rand())*R
        axis=normal(dr+up*(.018+rand()*.95+.88*(1-t))+.23*(rand()-.5)*side)
        across=normal(side+(rand()-.5)*2.66*up)
        sag=.13+.24*rand()
        bend=(rand()-.5)*.19
        width=L*(.008+.035*rand())
        rings=7
        stride=rings*2+1
        p=np.empty((num,stride,3),dtype='f')
        uv=np.zeros((num,stride,4),dtype='f')
        pattern=[]
        for j in range(rings+1):
            s=j/rings
            mid=root+L*(s*axis+s*(1-s)*(bend*side-sag*up))
            h=across*width*(.61+.59*math.sin(s*math.pi))*(1-s)**.6
            p[:,j*2,:]=mid-h
            if j<rings:
                p[:,j*2+1,:]=mid+h
                k=j*2
                pattern.extend([k,k+1,k+2])
                if j+1<rings: pattern.extend([k+1,k+3,k+2])
            uv[:,j*2:j*2+2,0]=s
            uv[:,j*2:j*2+2,2]=.34+.66*s**.71
        uv[:,1::2,1]=1
        uv[:,:,3]=kind+.86*np.clip(tint+.48*(rand()-.43),.04,.99)
        faces=np.arange(num,dtype='i')[:,None]*stride+np.array(pattern,dtype='i')[None,:]
        mesh.arrays(p,uv,faces)
        return
    if leaf:
        axis=normal(dr+up*(rand()-.38)*1.68)
        across=normal(side+(rand()-.5)*2.25*up)
        L=(.19+rand()*.49)*R
        d=axis*L
        w=across*L*(.33+rand()*.48)
        if lod==3:
            # Lobed blades, folded on the central vein; two offset lobes per side.
            mid=root+d*.29
            p=np.stack((mid+up*L*.116,root-d*.34,mid-w*.62-d*.19,
                        mid-w*.44,mid-w*.87+d*.14,mid-w*.29+d*.12,
                        mid+d*.74,mid+w*.29+d*.16,mid+w*.77+d*.21,
                        mid+w*.42,mid+w*.63-d*.19),axis=1)
            uv=np.zeros((num,11,4),'f')
            uv[:,:,0]=np.array([.35,0,.28,.38,.6,.56,1,.54,.61,.4,.27])[None,:]
            uv[:,:,1]=np.array([.5,.5,.1,.27,0,.32,.5,.68,1,.71,.84])[None,:]
            uv[:,:,2]=np.array([.73,.56,.81,.78,.92,.83,1,.84,.91,.77,.82])[None,:]
            uv[:,:,3]=kind+.86*np.clip(tint+.46*(rand()-.52),.04,.99)
            a0=np.arange(1,11)
            pat=np.stack((np.zeros(10),a0,1+(a0%10)),axis=1).astype('i')
            faces=np.arange(num,dtype='i')[:,None]*11+pat.ravel()[None,:]
            mesh.arrays(p,uv,faces)
            return
        p=np.stack((root-d*.36,root+d*.32-w,root+d*.85,root+d*.42+w,
                    root+d*.44+up*L*.19),axis=1)
        pat=[0,1,4,1,2,4,2,3,4,3,0,4]
        lit=[.66,.81,1,.96,.9]
    else:
        # Bristles curve upward at the tip and narrow continuously.
        tilt=.22+1.12*rand()+.86*(1-t)
        d=normal(dr+tilt*up)
        L=R*(.33+.58*rand())
        w=normal(side+(rand()-.5)*2.9*up)*L*(.055+.114*rand())*(1.9 if lod==1 else 1.)
        tip=root+d*L
        mid=root+.52*d*L-.106*up*L
        p=np.stack((root-w*.29,root+w*.29,mid-w,mid+w,tip),axis=1)
        pat=[0,1,3,3,2,0,2,3,4]
        lit=[.53,.53,.86,.86,1.]
    faces=np.arange(num)[:,None]*5+np.array(pat)[None,:]
    uv=np.zeros((num,5,4),'f')
    uv[:,:,0]=np.array([0,0,.45,.45,1])[None,:]
    uv[:,:,1]=np.array([0,1,0,1,.5])[None,:]
    uv[:,:,2]=np.array(lit)[None,:]
    uv[:,:,3]=kind+np.clip(tint+(rand()-.44)*.42,.02,.98)*.86
    mesh.arrays(p,uv,faces)

def tree(lod,leaf,seed):
    rng=np.random.default_rng(seed)
    rnd=rng.uniform
    m=Mesh()
    crowns=[]
    def limb(nodes,r0,r1,degree=0,curl=.05):
        pts=spline(nodes,(1,2,3,5)[lod] if degree<=1 else (1,1,2,3)[lod])
        rs=[(r0+(r1-r0)*(i/(len(pts)-1))**.87)*(1.+.085*math.cos(.9*i))
            for i in range(len(pts))]
        n=max(3,(4,6,11,23)[lod]-degree*3)
        m.tube(pts,rs,BARK,rnd(.12,.9),n,twist=curl,caps=False)
        if lod==3 and degree<=1:
            # Raised cords follow the twist of living bark, including the elbows.
            for k in range(17 if degree==0 else 7):
                phase=TAU*k/(17 if degree==0 else 7)+rnd(-.14,.14)
                line=[]
                for i,p in enumerate(pts):
                    tangent=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
                    e=tangent.cross(Y).normalized()
                    h=tangent.cross(e)
                    a=phase+i*.039+.147*math.sin(i*.36+k)
                    line.append(p+rs[i]*(.997+.09*math.sin(.72*i+k))*(math.cos(a)*e+math.sin(a)*h))
                m.tube(line,[x*rnd(.042,.143) for x in rs],BARK,rnd(.1,1),7,caps=False)
        return pts

    if leaf:
        control=[(0,0,-.1),(-.033,.014,.13),(.018,-.02,.3),(.01,.05,.53),
                 (-.06,.014,.71),(.012,.045,.87),(.05,0,.98)]
    elif lod==3:
        control=[(.024,.05,-.15),(.035,.03,.018),(-.048,.015,.125),(-.102,-.03,.225),
                 (-.094,-.044,.354),(.025,-.029,.543),(-.042,.004,.659),
                 (-.191,.024,.751),(-.31,.015,.81),(-.354,-.01,.94),(-.28,-.05,1.11),
                 (-.398,-.02,1.245)]
    else:
        a=rnd(-.14,.14)
        control=[(0,0,-.096),(-.07,.01,.13),(-.145+a,-.021,.27),
                 (-.153+a,.027,.424),(-.037,.031,.54),
                 (-.165,-.019,.71),(-.12+a,-.044,.8),(-.202,0,.98)]
    trunk=limb(control,.052 if leaf else (.123 if lod==3 else .073),.007)
    if lod>=2:
        for j in range(11 if lod==3 else 8):
            d=polar(j*TAU/8+.14)
            base=trunk[int(len(trunk)*.13)]
            limb([base,.07*d+Z*.035,.13*d+Z*rnd(-.015,.028),
                  .22*d+Z*rnd(-.11,-.017),.27*d-Z*.21],.057 if lod==3 else .035,.004,1)

    def crown(base,size,alpha,tint):
        count=(2,4,8,10)[lod] if not leaf else (4,7,13,26)[lod]
        for j in range(count):
            q=polar(j*2.4+alpha)
            reach=math.sqrt(j/count)
            c=base+size*(reach*q+Z*(.31*(1-reach**2)+rnd(-.13,.1)))
            radius=size*rnd(.31,.65) if lod>1 else size*rnd(.54,.96)
            if lod==3: radius*=.83
            crowns.append((*c,radius,max(.02,min(.97,tint+rnd(-.12,.12)))))
    def fork(nodes,radius,reach):
        if not leaf and lod==3:
            # Bury the cut end in the parent limb; the little collar grows out of the union.
            parent=trunk if radius>.025 else structural
            root=min(parent,key=lambda q:(q-nodes[0]).length)
            if (nodes[0]-root).length>.004:
                nodes[0]=root
            nodes[0]=nodes[0].lerp(nodes[1],-.032)
            nodes.insert(1,nodes[0].lerp(nodes[1],.37)+Z*.015)
        main=limb(nodes,radius,.0045,1)
        if lod==3 and not leaf: structural.extend(main)
        num=(2,3,5,9)[lod]
        for j in range(num):
            origin=main[min(int(len(main)*(.36+.63*(j+1)/num)),len(main)-1)]
            side=polar(j*2.4+seed)
            v=side*reach*rnd(.45,1.17)
            dest=origin+v+Z*reach*rnd(.12,.91)
            if lod:
                root=origin+v*.33+Z*reach*rnd(.07,.30)
                joint=origin+v*.73+Z*reach*rnd(.08,.33)
                if lod>=2:
                    root+=polar(j+.5)*reach*.17
                    joint+=polar(j+2.1)*reach*.12
                limb([origin,root,joint,dest],radius*.38,.0024,2)
                if lod==3 and not leaf:
                    for branch in (-1.,1.):
                        mid=joint+(dest-joint)*.31+side*.048*branch
                        limb([joint,mid,mid+Z*.027+polar(j)*.034],.0048,.0012,3)
            crown(dest,reach*rnd(.45,1),j*1.13,rnd(.1,.86))
    if lod==3 and not leaf:
        structural=list(trunk)
        # The low arm and two counter-curves leave sky visible in the forks.
        for nodes,s,e in [
            ([(-.098,-.04,.345),(-.22,-.088,.386),(-.38,-.112,.51),(-.49,-.1,.55),
              (-.64,-.14,.509),(-.73,-.17,.42),(-.87,-.15,.392),(-1.03,-.12,.423),
              (-1.20,-.101,.372),(-1.33,-.09,.269),(-1.48,-.101,.257),(-1.68,-.04,.154)],.043,.151),
            ([(-.6,-.14,.52),(-.626,-.03,.62),(-.714,-.04,.72),(-.82,.021,.742),
              (-1.00,.03,.68),(-1.16,0,.74),(-1.27,-.08,.682)],.022,.145),
            ([(-.04,.009,.63),(-.113,.088,.714),(-.343,.084,.762),(-.47,.16,.73),
              (-.628,.195,.82),(-.85,.18,.8),(-1.046,.21,.851),(-1.18,.18,.805)],.037,.202),
            ([(-.33,0,.86),(-.434,-.082,.884),(-.57,-.12,.966),(-.80,-.16,.963),
              (-.939,-.09,1.056),(-1.13,-.08,1.08),(-1.34,.014,1.04)],.031,.191),
            ([(-.041,-.01,.563),(.041,-.1,.62),(.16,-.126,.619),(.23,-.11,.698),
              (.36,-.006,.74),(.44,.041,.82)],.037,.165),
            ([(-.3,-.04,1.04),(-.46,-.1,1.13),(-.592,-.03,1.14),(-.772,.053,1.18)],.021,.177)
        ]: fork([V(p) for p in nodes],s,e)
    else:
        count=(6,8,10,14)[lod]+(4 if leaf else 0)
        for j in range(count):
            t=j/count
            base=trunk[min(len(trunk)-1,int(len(trunk)*(.28+.67*t)))]
            d=polar(j*2.4+seed)
            extent=(.19+.33*(1-t)**.56)*rnd(.66,1.42)
            if leaf: extent*=.81
            front=d*extent
            lift=(.035 if not leaf else .16)+rnd(-.081,.145)
            end=base+front+Z*lift
            elbow=base+front*.42+Z*(lift*.26-.05)+polar(2*j)*.038
            fork([base,elbow,base+.7*front+Z*(lift-.047),end],.024*(1-.57*t),.14 if leaf else .152)
    crown(trunk[-1],.205,.75,rnd(.18,.74))
    clouds(m,rng,crowns,LEAF if leaf else PINE,lod)
    return m

def build(placements):
    groups={}
    for j,(p,h,leaf,yaw,hero,stretch) in enumerate(placements):
        projected=h*1730/max(p[1]-67,10)
        close=hero and (p[1]<145 or (-130<p[0]<-80 and p[1]<340 and not leaf))
        lod=3 if close else 2 if hero or projected>73 else 1 if projected>24 else 0
        key=(leaf,lod,j%(3 if lod<3 else 1))
        groups.setdefault(key,[]).append((p,h,yaw,stretch))
    for (leaf,lod,n),items in sorted(groups.items()):
        template=tree(lod,leaf,17+173*int(leaf)+n*37+lod*3)
        label='Autumn' if leaf else 'Pines'
        obj=template.finish(f'{label} {lod}.{n}',label)
        for i,(p,h,yaw,width) in enumerate(items):
            copy_at(obj,p,yaw,(h*width,h,h),i==0)
