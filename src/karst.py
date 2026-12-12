"""A field of eroded fluted towers cut by a river. Placement uses the hero lens."""
import numpy as np
import math
from mesh import Mesh, ROCK, V, TAU
rng=np.random.default_rng(66271)
lattice=rng.uniform(-1,1,(64,64,64)).astype('f')
placements=[]
chunks = {}
counter=0

def mix(a,b,t):
    return a+(b-a)*t

def noise(x,y,z):
    xi=np.floor(x).astype('i')
    yi=np.floor(y).astype('i')
    zi=np.floor(z).astype('i')
    u,v,w=(q*q*(3-2*q) for q in (x-xi,y-yi,z-zi))
    a,b=xi&63,(xi+1)&63
    c,d=yi&63,(yi+1)&63
    e,f=zi&63,(zi+1)&63
    def layer(k):
        return mix(mix(lattice[a,c,k],lattice[b,c,k],u),mix(lattice[a,d,k],lattice[b,d,k],u),v)
    return mix(layer(e),layer(f),w)

def grid_faces(rows,cols):
    i=np.arange((rows-1)*cols,dtype='i').reshape(rows-1,cols)[:,:-1].ravel()
    return np.stack((i,i+1,i+1+cols,i+1+cols,i+cols,i),axis=1).reshape(-1,3)

def peak(x,y,top,rx,ry,*,base=-12,detail=2,flat=5,seed=None,lean=0,forest=0,level=False,
         tone=None,yaw=0,small=False):
    global counter
    typ=['Horizon','Gorges','Bluffs','Needle ridges','Escarpments'][detail]
    m=chunks.setdefault(typ,Mesh())
    r=np.random.default_rng(seed if seed is not None else rng.integers(10**7))
    h=top-base
    cols,rows=[(43,29),(88,54),(160,94),(288,160),(456,242)][detail]
    if small: cols=cols*2//3; rows=rows*2//3
    th=np.linspace(0,TAU,cols+1,dtype='f')[None,:]
    f=np.linspace(0,1,rows,dtype='f')[:,None]
    # Reparameterise the last part of the ring path so the crest also has geometry.
    zf=np.sin(f*1.567)**1.15
    # A basal skirt and an obliquely truncated head, with a short convex bevel.
    crown=np.clip((zf-(.72 if not level else .925))/(.28 if not level else .075),0,1)
    if not level:
        crown=np.clip((zf-r.uniform(.58,.88))/(1. - .46/flat),0,1)
        crown=crown/np.maximum(.000001,crown[-1])
    rad=(1.-crown**(1.2+.082*flat))**(.25+.94/flat)
    rad[-1]=.0004
    if level:
        zf=np.minimum(1,zf*1.036)
        finish=np.searchsorted(zf[:,0],1)
        rad[finish:]=np.linspace(rad[finish-1,0],.0002,rows-finish+1,dtype='f')[1:,None]
    phase=r.uniform(-6,6)
    twist=r.uniform(-.19,.19)
    ang=th+twist*(1-zf)+.025*np.sin(8*zf+2*th+phase)
    a,b=np.cos(ang),np.sin(ang)
    shear=r.uniform(-.37,.37)
    # Vary the outline with height. The broad grooves follow tilted joint planes.
    sx=a*(.81+.19*abs(a)) + shear*b*.4
    sy=b*(.85+.15*abs(b))
    high=zf+.045*np.sin(th*3+phase)*np.sin(zf*3.1)
    nx=2.43*sx+phase+.45*high
    ny=2.43*sy+phase*.5-.3*high
    nz=high*2.1+r.uniform(0,16)
    lobes=.12*np.sin(3*th+phase)+.057*np.sin(5*th-phase*2)+.033*np.cos(8*th+phase*2)
    macro=noise(nx,ny,nz)
    fold=1-abs(noise(nx*2.4,ny*2.4,nz*.77))
    chisel=noise(nx*6+macro,ny*6,nz*2)
    smallN=noise(nx*14,ny*14,nz*5.9)
    split=np.maximum(.0,1-5.9*abs(noise(nx*2.7,nz*.68,ny*2.7+.36*macro)))
    rings=noise(nx*.94,ny*.94,nz*7.3)
    facets=np.full_like(a,2.)
    count=int(r.integers(6,11))
    for k in range(count):
        angle=phase+TAU*(k+r.uniform(-.21,.21))/count
        plane=np.maximum(.1,sx*np.cos(angle)+sy*np.sin(angle))
        delta=r.uniform(-.28,.28)*(high-.65)
        notch=np.clip((zf-r.uniform(.4,.89))*7,0,1)*r.uniform(-.24,.075)
        facets=np.minimum(facets,(r.uniform(.85,1.12)+delta+notch)/plane)
    # Thin receding bedding planes cut *across* the columns. Sloping changes of
    # direction catch the light before the surface pigment has been applied.
    scaleZ=zf*h/max(min(rx,ry),4)
    fault=scaleZ+sx*.28-sy*.13+.045*macro
    beds=.078*np.tanh(5*noise(sx*1.51+phase,sy*1.45,fault*2.44))
    erode=noise(6*sx+phase,7*sy,.98*fault*4.3)
    shard=np.maximum(0.,.5-abs(erode))*2.
    worn=.119*macro+.06*(fold-.5)+.027*chisel+.016*smallN-.047*split+.018*rings
    if detail>=1:
        worn+=.041*erode-.034*shard+beds
    if detail>=2:
        worn+=.018*noise(nx*11+macro,ny*11,fault*12)+.008*noise(nx*23,ny*23,fault*19)
    if level: worn*=.67; lobes*=.43
    foot=(1-zf)**2
    width=rad*(facets+.56*lobes+worn+foot*.56)
    if level: width=rad*(.6*facets+.4+lobes+worn+foot*.15)
    lean+=(-.23+phase*.063) if not level else 0
    az=.51*np.cos(phase*.4) if not level else .125
    dx=rx*(width*sx+(1-zf)*lean+az*np.sin(zf*4.6)*.27)
    dy=ry*(width*sy+foot*.21*np.sin(phase)+az*(1-zf)*.36)
    dx,dy=(dx*np.cos(yaw)-dy*np.sin(yaw),dx*np.sin(yaw)+dy*np.cos(yaw))
    u,v=dx/rx,dy/ry
    summit=(.12*noise(u*2.7+phase,v*2.7,3.7)+.05*noise(u*6+phase,v*6,7.)+
            .026*noise(u*12+phase,v*12,2.)+.012*noise(u*26,v*26,phase))
    summit+=.218*u*np.cos(phase)+.155*v*np.sin(phase)
    if level: summit *= .057
    lift=rx*min(h/rx,1.3)*summit
    zz=(base+h*zf)+lift
    # Near-horizontal ledges separate vertical bedding into stacks.
    shearZ=.039*rx*noise(u*3,v*3,zf*6+phase)
    zz+=shearZ*(1-zf**4)
    if not level:
        cut=np.tanh(3.7*noise(u*2.+phase,v*2+7,fault*1.81))
        zz+=min(.076*rx,.09*h)*cut
    if x < -26 and y>205 and y<910:
        # Compact the flood plain against both banks. No new surface is inserted at the shoreline.
        k=np.maximum(75.,dy+y)
        path=-.303*k+(.078+.032*np.cos(k*.018))*k*np.sin(4810./k-5.78)+10.*np.sin(1961./k-5.4)
        margin=np.abs(dx+x-path)
        attenuation=np.clip((margin-k*.094)/(k*.087),0.,1.)
        attenuation=attenuation*attenuation*(3.-2.*attenuation)
        zz=np.minimum(zz,-.63+attenuation*(np.maximum(0.,zz)+.63))
    if 90<x<162 and 132<y<234:
        # The galley's overhanging eaves require a real cut through the cliff.
        alley=np.interp(dy+y,[143,154,165,179,193,207,220,227],[100,97,91,87,89,90,82,74])
        dx+=np.maximum(0,alley-x-dx)*np.clip((zz-74.)/6,0,1)*np.clip((106.-zz)/12,0,1)
    p=np.stack((dx+x,dy+y,zz),axis=-1).astype('f')
    p[:,-1]=p[:,0]
    # Closure at the summit, with one non-degenerate fan.
    p[-1]=[x,y,float(zz[-1].mean())]
    p=p.reshape(rows,cols+1,3)
    ao=np.clip(.84+.14*macro-.27*split+.1*fold+.1*chisel+.04*rings-.20*foot-.14*shard,.19,1)
    ua=np.zeros((rows,cols+1,4),'f')
    ua[:,:,0]=th*math.sqrt(rx*ry)+.4*shearZ
    ua[:,:,1]=zz
    ua[:,:,2]=ao
    ua[:,:,3]=ROCK+(.84*r.random() if tone is None else tone*.84)
    faces=grid_faces(rows,cols+1)
    # Merge the seam and pole before asking Blender for normals.
    faces=np.where(faces%(cols+1)==cols,faces-cols,faces)
    faces=np.where(faces>=(rows-1)*(cols+1),(rows-1)*(cols+1),faces)
    faces=faces[(faces[:,0]!=faces[:,1]) & (faces[:,1]!=faces[:,2]) & (faces[:,0]!=faces[:,2])]
    m.arrays(p,ua,faces)
    counter+=len(faces)
    if forest:
        for i in range(forest):
            j=int(r.integers(int(rows*.76),rows-2))
            k=int(r.integers(cols))
            q=p[j,k]
            size=r.uniform(.061,.236)*rx
            size=min(size, max(5.1, y*.014))
            size=max(1.41, size)
            if i%9==0: size*=1.35
            if q[2]<1: continue
            place(q[0],q[1],q[2]-.095*size,size,r.random()<.21,yaw=r.random()*TAU)
    return p

def place(x,y,z,size,leaf=False,yaw=0,hero=False,stretch=1):
    placements.append(((float(x),float(y),float(z)),size,leaf,yaw,hero,stretch))


def build(path):
    r=np.random.default_rng(1989)
    def screen(u,v,y,w,k,forest=0,depth=.8,**opts):
        return peak((u-1280)*y/1730,y,114+(330-v)*y/1730,w*y/1730,w*depth*y/1730,
                    detail=k,forest=forest,**opts)
    # Successive massifs have different cut lines. The notch at the left is left open for sunrise.
    for i,(dist,base,spread,n) in enumerate(((3200,115,65,55),(2250,151,78,53),(1630,168,86,42),(1180,201,85,30))):
        for j in range(n):
            u=-700+(4200*j/n)+r.uniform(-56,56)
            y=dist*r.uniform(.87,1.14)
            v=base+r.uniform(-spread,spread)+80*math.sin(.0027*u+.2)+60*math.exp(-((u-286)/195)**2)
            v+=20*math.sin(.017*u+i)
            w=float(r.uniform(52,170))
            if v>237 and i<2: v=237+r.uniform(-8,18)
            screen(u,v,y,w,0 if i<3 else 1,0,.66,flat=r.uniform(2.1,4.5),lean=r.uniform(-.43,.43))
    for u,v,y,w,n,d in (
            (-240,-30,850,315,8,.78),(33,28,976,112,12,.73),
            (430,218,1050,98,6,.74),(487,261,834,109,8,.95),
            (758,100,1210,154,6,.6),(838,179,893,127,11,.97),
            (1170,36,860,160,15,.87),(1044,112,911,78,4,.76),
            (1331,105,1080,220,9,.7),(1534,88,946,158,6,.73),
            (1814,33,853,242,15,.83),(2125,-132,997,225,9,.8),
            (2526,-186,900,396,8,.77),(2880,-90,1030,225,4,.77)):
        screen(u,v,y,w,1,n,d,flat=r.uniform(3,6),lean=r.uniform(-.3,.3))
    # Outcrops flanking the river. Bases and summits can diverge along strata.
    for u,v,y,w,k,n,d in (
            (-173,-65,539,283,2,30,.56),(25,46,628,111,2,13,.69),
            (134,156,610,88,2,10,.66),(247,321,533,132,2,17,.82),
            (362,410,591,102,2,12,.93),(471,494,709,100,2,10,.58),
            (657,362,748,94,2,6,.72),(765,135,799,120,2,11,.71),
            (852,180,782,90,2,9,.65),(879,294,630,76,2,8,.84),
            (1012,242,701,140,2,12,.71),(1079,200,652,143,2,26,.87),
            (1225,257,564,116,2,9,.83),(1331,267,514,172,2,16,.86),
            (1597,159,592,113,2,11,.62),(1812,27,565,132,2,10,.84),
            (2094,-65,613,256,2,17,.76),(2340,-172,534,326,2,24,.92),
            (2711,-76,523,260,1,17,.92),
            (-205,126,396,208,2,16,.8),(56,416,420,181,3,27,.69),
            (167,467,385,115,3,13,.71),(270,515,412,55,2,10,.73),
            (295,597,460,69,2,10,.76),(461,654,423,69,2,9,.76),
            (537,699,453,28,2,6,.93),(609,701,518,39,2,4,.75),
            (804,547,702,32,1,5,.68),(917,427,607,39,2,6,.85),
            (901,618,502,49,2,7,.79),(990,568,470,46,2,8,.82),
            (1048,435,428,83,2,12,.65),(1158,339,451,113,2,14,.72),
            (1338,327,406,104,2,10,.7),
            (1783,236,431,128,2,19,.7),(1876,-80,442,149,2,18,.86),
            (2470,-140,383,390,2,31,.76)):
        screen(u,v,y,w,k,n,d,flat=r.uniform(3.3,7.6),lean=r.uniform(-.47,.41))
    # Two big flanking pillars make a cleft. The actual falling water leaves the shelf.
    peak(56,344,138,23,28,level=True,flat=10,detail=3,tone=.06)
    peak(44,330,137.8,8.7,17,flat=7.1,detail=3,tone=.11,forest=9)
    peak(66,332,140,8.8,20,flat=6,detail=3,tone=.52,forest=6)
    peak(26,361,147,25,35,flat=5.8,detail=3,tone=.17,forest=33,lean=-.22)
    peak(35,334,140,10,19,flat=4.8,detail=3,tone=.61,forest=10,lean=-.3)
    peak(18,319,106,16,18,flat=4.1,detail=3,tone=.6,forest=14)
    peak(92,355,169,34,34,flat=5.3,detail=3,tone=.39,forest=28,lean=.17)
    peak(79,328,157,16,19,flat=5,detail=3,tone=.51,forest=11,lean=.35)
    peak(76,314,113,13,18,flat=5.9,detail=3,tone=.86,forest=12,lean=.38)
    peak(107,290,153,24,41,flat=3.9,detail=3,tone=.36,forest=32)
    peak(150,285,199,46,49,flat=3.5,detail=2,forest=27)
    # Mortises for the footbridge and the pavilion foundations.
    peak(-4,224,83.2,18.9,14.8,flat=14,level=True,detail=4,lean=-.21,tone=.17)
    peak(-15,214,81.8,12,14,flat=7.5,detail=3,forest=28,tone=.5)
    peak(-4,209,78.5,15,16.,flat=7.8,detail=4,forest=24,lean=.37,tone=.24)
    peak(10,221,77.6,10.3,12.6,flat=7.4,detail=3,forest=13,lean=-.44,tone=.12)
    peak(15.5,217,74.9,5.3,10,detail=3,forest=8,tone=.51)
    peak(63,224,87.45,13.3,12.7,flat=12,level=True,detail=4,lean=.44,tone=.4)
    peak(60,215,83.7,10,10.6,flat=7,detail=3,forest=7,tone=.61)
    peak(79,213,78,9,11,flat=6.7,detail=3,tone=.24,forest=6)
    peak(111,211,122,20,28,flat=4.8,detail=3,forest=18,lean=.68)
    peak(128,178,109,26,27.7,flat=5.6,detail=3,forest=13,tone=.52)
    peak(143,146,144,39,36,flat=4.7,detail=3,forest=22)
    # Slopes under the covered walk. Low crags frame the river, leaving a ribbon of open water.
    for i in range(10):
        t=i/9
        peak(76+19*t,224-79*t,71+6*math.sin(5*t),13,12,flat=5,detail=2,forest=6,lean=.4)
    for u,v,y,w,k,n,d in (
            (-70,650,247,348,3,24,.59),(113,734,250,159,3,19,.71),
            (230,804,228,94,3,14,.62),(402,932,241,102,3,9,.78),
            (519,1051,195,98,2,6,.71),(654,1194,182,91,2,6,.81),
            (1102,852,286,152,3,12,.88),(963,894,293,84,2,12,.82),
            (847,902,308,45,2,5,.72),(1174,939,247,115,2,7,.6),
            (1125,1094,222,125,2,7,.78),(2066,903,133,151,3,5,.89),
            (2171,824,116,80,3,5,.7),(2316,644,115,81,3,2,.9),
            (2499,589,122,164,3,6,.75),(2766,345,142,255,3,5,.85)):
        screen(u,v,y,w,k,n,d,flat=r.uniform(4,8),lean=r.uniform(-.33,.41))
    # Talus, broken limestone and submerged stepping stones.
    for x,y,radius in [(-135,315,29),(-79,284,11),(-63,310,17),(-56,366,13),
                       (-170,448,33),(-68,403,13),(-52,471,23),(-180,503,18),
                       (-118,566,19),(-312,714,38),(-77,541,18),(-253,654,44),
                       (46,276,10),(30,257,9),(65,278,18),(16,232,15),(-5,184,19)]:
        for j in range(13):
            a=r.random()*TAU
            dist=radius*(r.random()**.55)
            rad=radius*r.uniform(.06,.33)
            peak(x+math.sin(a)*dist,y+math.cos(a)*dist,rad*r.uniform(.4,1.7),
                 rad,rad*r.uniform(.6,1.8),base=-rad,detail=1 if j<3 else 0,
                 forest=1 if j%5==0 else 0,small=True,flat=r.uniform(2.5,6))
    # Hero repoussoir: a faceted shoulder under the old pine.
    peak(72,102,104.8,13,12,flat=5,detail=3,lean=-.32,tone=.045,yaw=.3)
    peak(86,92,118,12,14,flat=4.1,detail=3,lean=-.35,tone=.78)
    peak(61,107,86,11,9.2,flat=4.8,detail=3,lean=-.33,tone=.56)
    slope(m=chunks['Escarpments'])
    buttresses()
    # Rock sockets cast no unsupported tree silhouettes below the cantilever.
    peak(-20.5,222,83.4,7.75,9.5,flat=14,detail=3,level=True,tone=.41)
    peak(2.5,210,80.7,6.8,6.2,flat=9,detail=3,tone=.12)
    peak(12.4,219.5,81.98,7.15,6.7,flat=12,detail=3,lean=-.59,tone=.22)
    peak(52.5,224.4,86.72,7.95,7.7,flat=12,detail=3,lean=.46,tone=.56)
    peak(66.3,102.5,106.7,7.6,6.5,flat=8,detail=3,tone=.16)
    peak(74,217.7,79.1,7.5,9.1,flat=8,detail=3,tone=.42)
    # Secondary ribs at the lip and the interruption half way down the plunge.
    peak(57,323,138.27,11.13,11.8,flat=11,detail=3,level=True,tone=.11)
    peak(43.7,309,85.9,7.15,14.4,flat=7,detail=3,lean=-.48,tone=.07,forest=2)
    peak(57.2,306,72.9,7.7,14.1,flat=7,detail=3,lean=.37,tone=.18)
    peak(51.3,293.7,31.9,8.94,13.6,flat=6.1,detail=3,lean=.2,tone=.05)
    # Pine canopies pick out the overlapping mountain contours on the approach.
    thicket=np.random.default_rng(792)
    for x,y,z,spread,h,count in (
        (-141,250,57,17,10.5,13),(-185,384,94,29,11.5,17),
        (-214,441,103,31,12.7,14),(-309,553,125,37,15.3,16),
        (-337,600,172,41,15.9,21),(-187,642,132,28,13.9,17),
        (-141,603,112,31,13.1,15),(-86,598,137,37,14.3,21),
        (-70,467,99,17,10.8,19),(-26,409,109,19,9.5,12),
        (26,352,147,18,9.5,20),(91,344,162,18,10.8,19),
        (-8,211,77,16,6.1,22),(-20,286,31,21,7.6,21),
        (66,223,84,12,5.3,10),(86,214,77,12,6.5,6),
        (-183,468,47,20,7.9,15),(-7,329,28,15,8.5,17)):
        for j in range(count):
            u=x+thicket.uniform(-spread,spread)
            v=y+thicket.uniform(-.65*spread,.65*spread)
            place(u,v,z,thicket.uniform(.42,1.28)*h,j%6==0,thicket.uniform(-2.,2.))
    # Planted specimens and groups in silhouette.
    for data in [
        (64.6,99.8,105.5,20.6,False,-.07,True,1.11),
        (-21,223,82.2,14.4,False,.12,True,.91),
        (55.5,226,86.7,11.9,False,.16,True,.91),
        (-153,248,55,12,False,3.1,True,1.21),
        (32,346,140,12,False,.39,True,.92),
        (-12,216,82.8,8.9,True,.35,True),(2.5,210,82.8,6.6,True,2.,True),
        (77.8,219.7,79.7,16.1,True,1.,True),(88,202,81.1,14.,True,3.5,True),
        (71.7,101,100,9.7,True,2.6,True),(75.1,104,108.2,10.2,True,.45,True),
        (74.5,101,107,16,True,2.,True),
        (68,345,136,14,True,3.7,True),(16,349,142,9,True,0.,True),
        (-148,242,54,7,True,0.,True),
    ]: place(*data)
    # Maple rooted among plates at the right border.
    peak(60.45,78.6,77.5,4.4,6.8,flat=6.4,detail=3,lean=.22,tone=.61)
    place(60.1,78.6,77.,14.75,True,.17,True,1.51)
    # Pockets of wind-shaped vegetation in the lower valley and a buttress
    # around the lower courses of the west abutment. The bridge stays walkable.
    peak(12.8,214.25,79.6,4.68,4.52,detail=3,flat=8.9,tone=.31,lean=-.38,seed=883)
    peak(15.91,216.0,77.8,3.1,3.7,detail=3,flat=6.9,tone=.57,lean=.22,seed=651)
    place(12.25,214.,79.,3.78,False,.38,True,1.22)
    place(10.8,213.7,77.,2.9,True,.12,True)
    peak(-125.2,332.,7.9,7.45,9.6,detail=3,flat=5.7,tone=.27,seed=163)
    peak(-131.5,327.,5.2,6.7,6.8,detail=2,flat=5.9,tone=.5,seed=173)
    place(-125.4,332.,8.,7.35,False,3.01,True,1.19)
    place(-131.,327.6,5.6,3.6,True,.19,True,1.05)
    place(-124.,334.,5.9,3.15,False,1.87,False,.84)
    peak(-100.,249.,9.2,5.2,5.6,detail=3,flat=7.2,tone=.19,seed=204)
    peak(-55.2,294.,18.9,6.2,5.4,detail=3,flat=7.,tone=.46,seed=205)
    place(-98.7,249.,7.3,5.5,False,2.86,True,1.)
    place(-98.9,251.,7.,3.4,True,.17,True)
    place(-56.,294.2,16.7,6.1,False,-.29,True)
    place(-55.8,293.2,16.,4.25,True,2.5,True)
    for x,y,z,h in [(-136,252,51,7),(-175,343,16,7),(-44,268,3,4),(-354,601,165,13),
                    (-246,423,74,14),(-310,511,125,14),(-84,410,6,6),(-200,495,56,9)]:
        for j in range(11):
            place(x+thicket.uniform(-9,9),y+thicket.uniform(-8,8),z,
                  thicket.uniform(.55,1.17)*h,j%4==0,thicket.uniform(-2.,2.))
    for j in range(1,15):
        p,v=path(j/15)
        peak(p.x+1.86,p.y,p.z-11.7+1.96*math.cos(j*2.19),7.3,7.85,detail=2,
             flat=6.2,lean=.43,tone=.37+.19*math.cos(j*.78),seed=930+j)
    peak(48.6,301.,83.8,9.4,11.1,flat=9.6,detail=3,seed=491,lean=-.13,tone=.11)
    peak(43.2,287.4,34.9,10.1,12.9,flat=9.7,detail=3,seed=492,lean=-.29,tone=.36)
    for key,m in chunks.items(): m.finish(key,'Karst')
    print('Karst triangles:',counter,' tree sockets:',len(placements),flush=True)
    return ground_roots(placements,path)

def slope(m):
    # A tilted outcrop with a broken, gilded rim. The relief is cut into planes
    # bounded by two differently inclined families of cracks.
    cols,rows=832,494
    x,l=np.meshgrid(np.linspace(9,93,cols,dtype='f'),np.linspace(0,1,rows,dtype='f'))
    profile=np.interp(x,[9,14,17,20,23,27,32,35,39,44,47,51,57,61,68,79,93],
                      [34,62,71,75.4,83.1,83.4,86.4,86.1,89,92.9,98,102.1,106.4,107.7,110,117,119])
    crest=profile+.91*noise(x*.36,.98,3.1)+.47*noise(x*.94,.35,1.3)+.146*noise(x*2.1,2.09,4.)
    depth=np.maximum(0.,.82-l)*81.
    z=crest-depth
    a=x-.79*z
    b=x+.51*z
    primary=noise(a*.071,b*.047,1.07)
    secondary=noise(a*.277,b*.23,10.8)
    flecks=noise(a*.87,b*.54,7.74)
    cut=a*.124+primary*.29+secondary*.052+.018*flecks
    r=np.mod(cut,1.)
    flake=b*.168+secondary*.118+.047*flecks
    g=np.mod(flake,1.)
    edge=np.minimum(1.,r*12.)-r
    chips=np.minimum(1.,g*9.)-g
    y=92.3+.047*(x-43)-depth*.19+.83*primary+.33*secondary+.095*flecks
    y+=1.31*edge+.42*chips+.039*noise(a*1.74,b*.95,9.)
    cap=np.clip((l-.82)/.18,0,1)
    y+=cap*23
    z-=28*cap**2.8 + .71*cap*primary
    # Dip the northern end underneath the terrace. The ridge supports the root ball.
    p=np.stack((x,y,z),axis=-1)
    attr=np.stack((a,b,np.clip(.96-.17*edge+.11*secondary,.52,1.),x*0+.149),axis=-1)
    m.arrays(p,attr,grid_faces(rows,cols))
def buttresses():
    # Small fins grow in families; the base of each family disappears into the parent crag.
    r=np.random.default_rng(6528)
    for x,y,z,radius,num in [
        (-4,210,77,17,12),(-18,215,78,10,9),(58,219,82,10,8),
        (33,340,126,14,11),(73,342,137,16,13),(-124,255,41,20,9),
        (-193,398,84,38,12),(-289,484,103,50,17),(-382,563,158,35,10),
        (-83,450,58,28,6),(-101,676,130,49,8),(-108,735,147,53,9),
        (0,473,110,27,8),(-24,291,29,22,9),(60,279,39,11,10),
        (88,209,68,14,6),(112,246,113,19,8),(-41,321,26,16,8)]:
        for j in range(num):
            az=r.uniform(-math.pi,0.)
            s=radius*r.uniform(.49,1.1)
            height=z*r.uniform(.43,.97)
            w=radius*r.uniform(.13,.41)
            peak(x+s*math.cos(az),y+s*math.sin(az),height,w,w*r.uniform(.57,1.82),
                 base=-6,flat=r.uniform(3.3,11),yaw=r.uniform(-1.,1.),
                 detail=2 if y<382 else 1,lean=r.uniform(-.68,.51),small=True,
                 forest=int(r.integers(1,5)) if j%3==0 else 0)

def ground_roots(sockets,path):
    import bpy
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    deps=bpy.context.evaluated_depsgraph_get()
    stone=[BVHTree.FromObject(ob,deps) for ob in bpy.data.collections['Karst'].objects]
    def bedrock(origin):
        hits=[b.ray_cast(origin,V((0,0,-1)),60)[0] for b in stone]
        return max((hit.z for hit in hits if hit is not None),default=None)
    gallery=[path(i/80)[0] for i in range(81)]
    rooted=[]
    for p,size,leaf,yaw,hero,stretch in sockets:
        origin=V((p[0],p[1],p[2]+max(size*1.89,12.0)))
        height=bedrock(origin)
        if height is None:
            if hero: raise RuntimeError(f'No ledge for feature tree at {p}')
            continue
        if not hero and (height<1 or abs(height-p[2])>size*1.46): continue
        if not hero and -14<p[0]<11 and 191<p[1]<228 and height+size>82: continue
        if not hero and 54<p[0]<85 and 181<p[1]<229 and height+size>84: continue
        if 56<p[0]<112 and 138<p[1]<234:
            q=min(gallery,key=lambda q:(q.x-p[0])**2+(q.y-p[1])**2)
            if height+size>q.z-.84 and math.hypot(q.x-p[0],q.y-p[1])<3.24+size*.49: continue
        z=height-size*(.038 if leaf else .053)
        if hero: print('Tree attachment',p,round(z,2),flush=True)
        rooted.append(((p[0],p[1],z),size,leaf,yaw,hero,stretch))
    return rooted,bedrock
