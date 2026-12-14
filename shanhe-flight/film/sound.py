# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["numpy==2.5.5","scipy==1.18.1"]
# ///
"""Sound edit at 48 kHz. Preserve music and location sound on independent faders."""
from journey import *
import numpy as np
from scipy import signal, ndimage
from scipy.io import wavfile
from scipy.interpolate import PchipInterpolator
import hashlib
RATE=48000
N=SECONDS*RATE
DIR=OUT/'sound'/'performance'
RNG=np.random.default_rng(10781)
def read(path,sec=None):
    args=[] if sec is None else ['-t',str(sec)]
    cmd=FF+['-i',str(path),*args,'-ar',str(RATE),'-ac','2','-f','f32le','-']
    return np.frombuffer(sp.check_output(cmd),'<f4').reshape((-1,2))
def db(gain):
    return 10**(gain/20)
def level(a):
    return 10*np.log10(np.mean(a*a)+1.e-14)
def window(n,attack,release):
    x=np.arange(n,dtype='f')/RATE
    return np.sin(np.pi*.5*np.minimum(1.,np.minimum(x/attack,(x[-1]-x)/release)))**2
def add(dest,at,data,attack=.01,release=.5,gain=0):
    i=round(at*RATE)
    n=min(len(data),len(dest)-i)
    if i<0 or n<=0: raise ValueError(at)
    dest[i:i+n]+=data[:n]*(db(gain)*window(n,attack,release))[:,None]
def env(points,n=N):
    x,y=zip(*points)
    track=PchipInterpolator(x,y)
    indices=np.arange(n,dtype='f')/RATE
    return np.interp(indices,np.linspace(0,indices[-1],max(3,n//240)),
                     track(np.clip(np.linspace(0,indices[-1],max(3,n//240)),x[0],x[-1]))).astype('f')
def band(a,lo,hi):
    return signal.sosfilt(signal.butter(3,[lo,hi],btype='bandpass',fs=RATE,output='sos'),a,axis=0).astype('f')
def stereo(n,lo,hi,side):
    a=band(RNG.standard_normal((n,2),dtype='f'),lo,hi)
    m=a.mean(axis=1,keepdims=True)
    return side*a+(1-side)*m
def bed(mix,lo,hi,side,curve):
    texture=stereo(len(mix),lo,hi,side)
    mix+=texture*db(env(curve)-level(texture))[:,None]
def swale():
    path=ASSETS/'Swale.ogg'
    if not path.exists():
        sp.run(['curl','-fsSL','--max-time','90',
         'https://upload.wikimedia.org/wikipedia/commons/8/84/Swale.ogg','-o',str(path)],check=True)
    if hashlib.sha256(path.read_bytes()).hexdigest()!='b71def4798508e588229a5f801fefaed9ac51c5dbad224274123c92e6d183fff':
        raise RuntimeError('Swale.ogg has changed')
    return read(path)[RATE:-RATE]
def bank_distance(x):
    # The close field recording has individual bubbles over 25 dB above the
    # water. Move the listener onto the bank without compressing the score.
    # Link both channels and anticipate each burst to keep the pan stationary.
    x=x/db(level(x))
    block=48
    analysis=np.max(np.abs(np.pad(x,((0,-len(x)%block),(0,0))).reshape((-1,block*2))),axis=1)
    peak=ndimage.maximum_filter1d(analysis,size=17)
    wide=ndimage.gaussian_filter1d(peak,3.)
    reduction=-.84*np.logaddexp(0.,(20*np.log10(wide+1.e-7)-11.)/.95)*.95
    trim=np.interp(np.arange(len(x))/block,np.arange(len(reduction)),reduction)
    return (x*db(trim)[:,None]).astype('f')
def music():
    score=np.zeros((N,2),'f')
    morning=read(PEAKS/'references/audio/sun-rises-in-liyue.m4a')
    main=read(PEAKS/'references/audio/liyue-main-theme.m4a',73)
    # String accent 311/24 into the opening piece motivates the move to the gate.
    add(score,18-311/24,morning[:round(45.53*RATE)],.05,3.64,-1.2)
    # The orchestral pickup precedes the bridge. Let the first forte open the sky.
    add(score,55.4,main[:round(72.12*RATE)],1.1,3.8,-5.9)
    add(score,125.08,morning[round(54.04*RATE):round(94.38*RATE)],1.52,3.9,-1.3)
    return score
def rustle(mix,t,width,lo,hi,gain,start_pan,end_pan):
    n=round(width*RATE)
    a=stereo(n,lo,hi,.5)
    frac=np.linspace(0.,1.,n,dtype='f')
    angle=(start_pan+frac*(end_pan-start_pan)+1)*np.pi/4
    a*=np.stack((np.cos(angle),np.sin(angle)),axis=1)
    a*=np.exp(-((frac-.53)/.228)**2)[:,None]
    a*=.5+.6*np.sin(frac*4.6+.7)[:,None]**2
    add(mix,t,a,.14*width,.19*width,gain-level(a))
def plip(mix,at,weight,pan):
    n=round(.73*RATE)
    t=np.arange(n,dtype='f')/RATE
    # Several detuned air bubbles settle up in pitch as the cavity collapses.
    y=np.zeros(n,'f')
    for base,delay,decay,g in [(448,.0,.027,.35),(841,.007,.036,.46),(1381,.019,.028,.185),(2837,.029,.012,.088)]:
        x=np.clip(t-delay,0,None)
        phase=2*np.pi*base*(x+.14*(x-.035*(1-np.exp(-x/.035))))
        y+=np.sin(phase)*np.exp(-x/decay)*(1-np.exp(-x*1280))*g
    y+=.32*band(RNG.standard_normal(n,dtype='f'),530,10100)*np.exp(-t/.013)
    a=np.array([np.sqrt(.5-pan*.5),np.sqrt(.5+pan*.5)],'f')*y[:,None]
    add(mix,at,a,.0004,.08,weight)
    for lag,atten in ((.051,-18),(.073,-23),(.137,-27),(.255,-32)):
        add(mix,at+lag,a[:,::-1],.002,.2,weight+atten)
def field():
    fx=np.zeros((N,2),'f')
    # Different times from the field recording reach each bank. Avoid a static loop.
    f=swale()
    for at,secs,origin,delay,lev,lo,hi,attack,release in [
        (0,18.6,4.7,3.11,-39,125,3370,1.75,4.7),
        (16.5,17.6,1.5,7.1,-41,115,2200,2.7,4.5),
        (68,23,1.2,2.28,-38,113,3400,3,3.5),
        (142.1,17.8,5.26,1.28,-43,270,3230,4.5,4),
        (163.28,16.72,1.14,7.1,-37.6,140,4320,2.96,2.3)]:
        a=f[round(origin*RATE):][:round(secs*RATE),0]
        b=f[round((origin+delay)*RATE):][:len(a),0]
        x=band(np.column_stack((a,b)),lo,hi)
        x=bank_distance(.68*x+.32*x.mean(axis=1,keepdims=True))
        add(fx,at,x,attack,release,lev-level(x))
    bed(fx,52,209,.56,[(0,-49),(17,-41),(23,-36),(37,-50),(48,-42),(62,-38),(72,-32),
                       (82,-30),(88,-33),(91,-56),(119,-48),(136,-40),(151,-55),(180,-58)])
    bed(fx,134,1620,.85,[(0,-51),(18,-46),(25,-45),(34,-55),(46,-44),(53,-49),(64,-44),
                         (72,-38),(81,-32),(88.8,-31),(90.8,-50),(108,-46),(136,-45),(159,-58),(180,-58)])
    bed(fx,1700,8170,.76,[(0,-60),(33,-54),(41,-46),(52,-55),(68,-52),(79,-42),(88,-36),
                           (91,-60),(122,-50),(141,-46),(153,-55),(180,-63)])
    for name in [(17.42,2.2,224,1601,-40,-.1,-.71),(33.5,3.5,2120,8900,-44,.78,-.6),
                  (40.8,2.1,1027,6480,-42,.77,-.82),(71.82,1.1,78,525,-31,.2,-.2),
                  (86.9,3.66,742,5609,-36,.47,-.4),(106.3,5.7,136,2100,-42,.4,-.6),
                  (136.9,3.5,1370,6900,-38,-.8,.28),(144.1,4.78,1684,8520,-44,.35,-.62),
                  (151.25,2.03,2609,8998,-47,-.6,.75),(171.4,5.9,1810,7345,-47,.42,-.28)]:
        rustle(fx,*name)
    plip(fx,4.54,-17.4,.23)
    plip(fx,163.018,-9.9,-.123)
    fx*=window(N,.9,2.01)[:,None]
    return fx
def write(name,a):
    if not np.isfinite(a).all(): raise ValueError(name)
    wavfile.write(DIR/(name+'.wav'),RATE,a.astype('<f4'))
    print(name, 'frames',len(a),'rms',round(float(level(a)),2),'max',round(float(abs(a).max()),5))
if __name__=='__main__':
    DIR.mkdir(exist_ok=True,parents=True)
    a=music()
    b=field()
    mix=a+b
    gain=min(.85/abs(mix).max(),db(1.8))
    for key,data in [('mountains',a),('stream',b),('river',mix)]:
        write(key,gain*data)
