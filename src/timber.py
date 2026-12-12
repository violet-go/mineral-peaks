"""A rising rainbow arch, two hip roofs and a contour-following covered walk."""
import math
import random
from mesh import V, X,Y,Z, Mesh, WOOD, TILE, GILT, STONE, TAU, spline

rand=random.Random(1402)
def wood():
    return rand.uniform(.08,.95)

def color(t):
    return max(.01,min(.99,t))

def post(m,p,h,r,cap=True):
    m.beam(p,p+Z*h,2*r,2*r,WOOD,wood())
    if cap:
        m.beam(p+Z*(h-.14),p+Z*(h-.046),r*2.36,r*2.36,WOOD,wood())
        m.beam(p+Z*h,p+Z*(h+.043),2.3*r,2.3*r,GILT,.55)
        m.tube([p+Z*(h+s) for s in [.042,.094,.183,.217,.245]],
               [r*.66,r*.97,r*.85,r*.52,.006],WOOD,wood(),8)

def rails(m,path,width,bays):
    for side in (-1,1):
        stations=[path(i/bays) for i in range(bays+1)]
        points=[p+v*(width*side) for p,v in stations]
        for i,p in enumerate(points):
            post(m,p-Z*.19,1.39,.092)
            m.beam(p+Z*.05,p+Z*.18,.233,.233,STONE,wood())
            if i==bays: break
            q=points[i+1]
            for height,w,h in ((.22,.122,.131),(.84,.081,.075),(1.07,.137,.107)):
                m.beam(p+Z*height,q+Z*height,w,h,WOOD,wood())
            m.beam(p+Z*1.126,q+Z*1.126,.07,.021,GILT,.29)
            sub=5
            for j in range(1,sub):
                foot=p.lerp(q,j/sub)
                m.beam(foot+Z*.22,foot+Z*.85,.047,.046,WOOD,wood())
                if j%2==0:
                    m.beam(foot+Z*.355,foot+Z*.515,.081,.08,WOOD,wood())

def plankway(m,path,width,n):
    for k in range(n):
        a,v=path((k+.48)/n)
        b,_=path((k+1.48)/n)
        w=rand.uniform(.974,1.016)*width
        m.beam(a-w*v-Z*.102,a+w*v-Z*.102,(b-a).length*.99,.188,WOOD,wood(),bevel=.067)
        if not k%5:
            m.beam(a-v*(width+.23)-Z*.302,a+v*(width+.23)-Z*.302,.26,.237,WOOD,wood())
    for sign in (-1,1):
        for j in range(0,n,4):
            a,v=path(j/n)
            b,w=path(min(j+4,n)/n)
            m.beam(a+v*(sign*width*.91)-Z*.46,b+w*(sign*width*.91)-Z*.46,.267,.38,WOOD,wood())

def bridge():
    m=Mesh()
    a=V((13,219,84.0))
    b=V((50.4,224.2,87.97))
    u=(b-a); u.z=0; u.normalize()
    v=Z.cross(u)
    def span(t):
        return a.lerp(b,t)+Z*(5.01*4*t*(1-t)),v
    plankway(m,span,1.99,168)
    rails(m,span,1.77,18)
    def string(t):
        return a.lerp(b,t)+Z*(10.81*4*t*(1-t)-7.8)
    for i in range(4):
        offset=v*(-1.66+i*1.11)
        for j in range(18):
            t=j/18
            p=string(t)+offset
            q=string((j+1)/18)+offset
            c=span(t)[0]+offset
            d=span((j+1)/18)[0]+offset
            m.beam(p,q,.355,.431,WOOD,wood())
            m.beam(p+Z*.362,q+Z*.362,.268,.268,WOOD,wood())
            m.beam(p+Z*.639,q+Z*.639,.28,.229,WOOD,wood())
            m.beam(p+Z*.4,c-Z*.273,.25,.222,WOOD,wood())
            if j<6:
                m.beam(p+Z*.48,d-Z*.49,.192,.211,WOOD,wood())
            if j>11:
                m.beam(q+Z*.48,c-Z*.49,.192,.211,WOOD,wood())
            if i==0:
                center=string(t)
                m.beam(center-v*2.06,center+v*2.06,.274,.244,WOOD,wood())
                for side in (-1,1):
                    p0=center+v*2.066*side
                    m.tube([p0,p0+v*.042*side],[.091,.083],GILT,wood(),8)
            if i<3 and j%2==0:
                m.beam(p,q+v*1.11,.144,.193,WOOD,wood())
                m.beam(q,p+v*1.11,.141,.192,WOOD,wood())
    for p,side in [(a,-1),(b,1)]:
        for i in range(12):
            base=p-Z*(1.08+i*.62)+u*side*(1.55+.102*i)
            width=3.6+.19*i
            for j in range(4):
                c=base+v*(j-1.5)*1.29
                c+=u*rand.uniform(-.08,.08)
                m.beam(c-u*width*.5,c+u*width*.5,1.283,.604,STONE,wood())
            if i in (0,9):
                m.beam(base-v*2.79,base+v*2.79,width+.48,.52,STONE,.7)
        for dx in (0.,2.,4.):
            for dy in (-1.7,1.7):
                q=p+side*u*dx+dy*v
                m.beam(q-Z*11,q-Z*.05,.41,.4,WOOD,wood())
    for start,end,n in [(V((-2.9,221.3,84.)),a,8),(b,V((62.1,224.5,88.19)),6)]:
        def line(t):
            p=start.lerp(end,t)
            p.y+=.95*math.sin(t*math.pi)
            return p,v
        plankway(m,line,1.94,n*9)
        rails(m,line,1.76,n)
    m.finish('Rainbow arch','Timber')

def bracket(m,p,u,v,scale):
    # Outrigger arms intersect stacked blocks under the purlins.
    for i in range(3):
        c=p+Z*(.246*i*scale)
        length=(.412+.197*i)*scale
        direction=v if (i%2==1) else u
        m.beam(c-Z*.08*scale,c+Z*.098*scale,.381*scale,.38*scale,WOOD,wood())
        c+=Z*.17*scale
        m.beam(c-direction*length,c+direction*length,.2*scale,.172*scale,WOOD,wood())
        for sign in (-1,1):
            s=c+direction*length*.89*sign
            m.beam(s-Z*.044*scale,s+Z*.18*scale,.237*scale,.237*scale,WOOD,wood())

def roof(m,base,u,v,hx,hy,ridge,lift):
    def point(a,b,t):
        side=max(abs(a),abs(b))
        eaveZ=.21*(a*a+b*b)+.53*abs(a*b)**4
        return base+u*(a*(hx*(1-t)+ridge*t))+v*(b*hy*(1-t))+Z*(eaveZ*(1-t)**2+lift*(.38*t+.62*t*t))
    def tiles(a,b,c,d,n):
        m.tube([point(a+(c-a)*s/32,b+(d-b)*s/32,0.)-Z*.103 for s in range(33)],
               [.124]*33,WOOD,wood(),8)
        for j in range(n):
            x=a+(c-a)*j/n
            y=b+(d-b)*j/n
            xx=a+(c-a)*(j+1)/n
            yy=b+(d-b)*(j+1)/n
            l=[point(x,y,i/10) for i in range(11)]
            r=[point(xx,yy,i/10) for i in range(11)]
            tint=wood()
            for i in range(10):
                k=len(m.p)
                for p,coord in ((l[i],(j,i)),(r[i],(j+1,i)),(r[i+1],(j+1,i+1)),(l[i+1],(j,i+1))):
                    m.vertex(p,(coord[0]*.21,coord[1]*.52,.9,TILE+.84*tint))
                if i==9 and (l[-1]-r[-1]).length<.0001: m.f.append((k,k+1,k+2))
                else: m.quad(k,k+1,k+2,k+3)
            m.tube(l,[.066]*11,TILE,wood(),7,caps=False)
            edge=unit_direction(l[1]-l[0])
            m.tube([l[0]-edge*.078,l[0]+edge*.027],[.089,.088],TILE,.64,9)
            m.tube([l[0]-edge*.086,l[0]-edge*.079],[.052,.052],GILT,.71,7)
            if j%2==0:
                m.tube([p-Z*.164 for p in l[:7]],[.088]*7,WOOD,wood(),6)
        # Raised diagonal hip with a kicked-up end and a bronze bead.
        curve=[point(a,b,i/18)+Z*.065 for i in range(19)]
        tip=curve[0]-(curve[1]-curve[0])*.93+Z*.34
        m.tube([tip]+curve,[.042]+[.151]*19,TILE,.5,10)
        m.tube([tip+Z*.039]+[p+Z*.139 for p in curve],[.022]+[.037]*19,GILT,.75,6)
        m.tube([tip,tip+Z*.12,tip+Z*.23],[.02,.074,.007],GILT,.62,8)
    tiles(-1,-1,1,-1,round(2*hx/.19))
    tiles(1,-1,1,1,round(2*hy/.19))
    tiles(1,1,-1,1,round(2*hx/.19))
    tiles(-1,1,-1,-1,round(2*hy/.19))
    c=base+Z*(lift+.086)
    m.beam(c-u*ridge,c+u*ridge,.355,.33,TILE,.7)
    if ridge<.4:
        m.tube([c+Z*i for i in (0,.22,.34,.54,.73,.86,1.29)],
               [.34,.17,.235,.134,.223,.118,.014],GILT,.7,12)
    else:
        for s in (-1,1):
            end=c+s*u*ridge
            m.tube([end+u*s*.34-Z*.031,end+Z*.16,end+Z*.43,end+u*s*.23+Z*.65],
                   [.211,.171,.119,.033],TILE,.7,10)
            m.tube([end+Z*.55,end+Z*.78],[.086,.006],GILT,.35,9)
        m.beam(c-u*ridge+Z*.182,c+u*ridge+Z*.182,.16,.08,GILT,.51)

def unit_direction(v):
    v.normalize()
    return v

def pavilion(right):
    m=Mesh()
    p=V((62.0,224.5,88.19)) if right else V((-4.25,221.3,84.0))
    angle=.17 if right else -.26
    u=V((math.cos(angle),math.sin(angle),0))
    v=Z.cross(u)
    width=4.74 if right else 5.3
    depth=4.36 if right else 3.91
    h=5.56 if right else 5.
    for dz,margin in ((-.87,1.21),(-.52,1.04),(-.17,.88)):
        center=p+Z*dz
        m.beam(center-u*(width+margin),center+u*(width+margin),2*(depth+margin),.35,STONE,wood(),bevel=.068)
    for j in range(32):
        center=p+u*(width+.72)*(2*(j+.5)/32-1)
        m.beam(center-v*(depth+.76),center+v*(depth+.76),(width+.72)/16,.106,WOOD,wood())
    for i in range(4):
        ua,va,wide,deep=((u,v,width,depth),(-v,u,depth,width),(-u,-v,width,depth),(v,-u,depth,width))[i]
        c=p+va*deep
        for j in range(3):
            b=c+ua*wide*(2*j/3-1)
            m.tube([b+Z*t for t in (0,.16,.29,.43)],[.369,.393,.342,.28],STONE,wood(),12)
            m.tube([b+Z*t for t in (.37,h*.49,h)],[.245,.214,.188],WOOD,wood(),14)
            for z in (.54,h-.39,h-.1):
                m.tube([b+Z*z,b+Z*(z+.082)],[.252,.254],GILT,.73,12)
            bracket(m,b+Z*h,ua,va,1.)
            if j!=1 or i%2==0:
                rail_section(m,b,b+ua*(2*wide/3))
        for ht,hh,ww,material in ((h-.14,.33,.235,WOOD),(h-.41,.205,.147,WOOD),
                                   (h-.536,.048,.105,GILT),(h+.6,.292,.262,WOOD)):
            m.beam(c-ua*(wide+.45)+Z*ht,c+ua*(wide+.45)+Z*ht,ww,hh,material,wood())
        for j in range(27):
            center=c+ua*wide*(2*(j+.5)/27-1)
            m.beam(center+Z*(h-.5),center+Z*(h-.191),.064,.087,WOOD,wood())
    roof(m,p+Z*(h+.81),u,v,width+1.98,depth+1.92,.24 if right else 2.39,3.42 if right else 2.64)
    m.finish('Summit belvedere' if right else 'West pavilion','Timber')

def rail_section(m,p,q):
    m.beam(p+Z*1.16,q+Z*1.16,.143,.119,WOOD,wood())
    m.beam(p+Z*.38,q+Z*.38,.119,.125,WOOD,wood())
    for b in range(1,8):
        a=p.lerp(q,b/8)
        m.beam(a+Z*.39,a+Z*1.15,.071,.068,WOOD,wood())

def gallery_path():
    curve=spline([(65.3,223.9,88.14),(71.3,221.7,88.),(76.7,216.1,87.57),
                  (80.9,204.9,86.65),(80.1,193.2,85.54),(77.1,182.6,84.8),
                  (77.2,169,84.4),(81,159.,84.13),(89,153.,84),(97,151.2,83.88)],30)
    dist=[0.]
    for a,b in zip(curve,curve[1:]): dist.append(dist[-1]+(b-a).length)
    import bisect
    def center(t):
        s=t*dist[-1]
        i=min(len(curve)-2,max(0,bisect.bisect_right(dist,s)-1))
        return curve[i].lerp(curve[i+1],(s-dist[i])/(dist[i+1]-dist[i]))
    def path(t):
        return center(t),unit_direction(Z.cross(center(t+.002)-center(t-.002)))
    return path

def gallery(path,bedrock):
    m=Mesh()
    bays=24
    heights=[]
    plankway(m,path,1.99,bays*17)
    rails(m,path,1.73,bays*2)
    for j in range(bays+1):
        p,v=path(j/bays)
        u=v.cross(Z)
        for side in (-1,1):
            b=p+v*1.76*side
            m.beam(b-Z*.28,b+Z*4.08,.21,.218,WOOD,wood())
            bracket(m,b+Z*3.51,u,v,.63)
            ground=bedrock(b-Z*.12)
            if ground is None: raise RuntimeError(f'No footing under gallery pier {j} on side {side}')
            clearance=b.z-ground
            heights.append(clearance)
            if clearance>1.2:
                base=V((b.x,b.y,ground))
                m.beam(base-Z*1.32,base+Z*.45,.89,.88,STONE,wood())
                m.beam(base+Z*.38,base+Z*.62,.72,.73,STONE,wood())
                m.beam(base+Z*.54,b-Z*.22,.42,.44,WOOD,wood())
            m.beam(p-Z*.69,b+v*.42*side-Z*.69,.366,.405,WOOD,wood())
            m.beam(p-Z*3.95,b-Z*.71,.24,.31,WOOD,wood())
            for z in (.19,3.47):
                m.beam(b+Z*z,b+Z*(z+.115),.239,.245,GILT,.69)
            if j==bays: continue
            q,w=path((j+1)/bays)
            e=q+1.76*side*w
            for d,w0 in ((-.74,.422),(-4,.323),(3.47,.226),(3.94,.265)):
                m.beam(b+Z*d,e+Z*d,w0,w0,WOOD,wood())
            m.beam(b-Z*4.1,e-Z*.77,.201,.256,WOOD,wood())
            m.beam(b-Z*.77,e-Z*4.1,.201,.256,WOOD,wood())
            neighbor=bedrock(e-Z*.12)
            if neighbor is None: raise RuntimeError(f'No ground under adjacent pier {j+1}')
            for h in (7.65,11.3,14.95):
                if min(clearance,e.z-neighbor)<h+.41: break
                m.beam(b-Z*h,e-Z*h,.284,.281,WOOD,wood())
                m.beam(b-Z*(h-3.65),e-Z*h,.21,.20,WOOD,wood())
                m.beam(b-Z*h,e-Z*(h-3.65),.21,.20,WOOD,wood())
        m.beam(p-v*2.49+Z*3.91,p+v*2.49+Z*3.91,.211,.197,WOOD,wood())
    N=bays*18
    for side in (-1,1):
        def cover(i,k):
            p,v=path(i/N)
            x=k/7
            return p+v*side*(2.79*(1-x))+Z*(4.103+1.51*(.405*x+.595*x*x))
        for i in range(N):
            line=[cover(i,k) for k in range(8)]
            tint=wood()
            for k in range(7):
                a=len(m.p)
                for x,y in ((i,k),(i+1,k),(i+1,k+1),(i,k+1)):
                    m.vertex(cover(x,y),(x*.211,y*.438,.95,TILE+.84*tint))
                if side==1: m.quad(a+3,a+2,a+1,a)
                else: m.quad(a,a+1,a+2,a+3)
            m.tube(line,[.061]*8,TILE,wood(),6,caps=False)
            end=line[0]
            p,v=path(i/N)
            m.tube([end+side*.062*v,end],[.082,.088],TILE,.79,7)
            if not i%3:
                m.tube([q-Z*.115 for q in line],[.071]*8,WOOD,wood(),6)
        for s,g,k in ((-.083,WOOD,0),(.108,TILE,7)):
            if side==1 and k==7: continue
            m.tube([cover(i,k)+Z*s for i in range(N+1)],[.129]*(N+1),g,.61,10)
    print(f'Gallery: {len(heights)} ground hits; deck clearance {min(heights):.2f} to {max(heights):.2f} m')
    m.finish('Contour gallery','Timber')

def build(path,bedrock):
    bridge()
    pavilion(False)
    pavilion(True)
    gallery(path,bedrock)
