"""One film clock. Blender, both Metal passes, and the sound edit share frame zero."""
import os
from pathlib import Path
import subprocess as sp
from dataclasses import dataclass
import math

HERE = Path(__file__).resolve().parent
HOME = Path(os.environ['SHANHE_HOME']) if 'SHANHE_HOME' in os.environ else (
    Path(sp.check_output(['git','-C',str(HERE),'rev-parse','--path-format=absolute','--git-common-dir'],
                         text=True).strip()).parent)
PEAKS = HOME.parents[2]
ART = PEAKS / 'work/drafts/2026-12-12-shanhe-flight'
OUT = HOME / 'renders'
BUILD = OUT / 'cache'
ASSETS = OUT / 'assets'
FPS, SECONDS = 24, 180
END = FPS * SECONDS
MASTER = (3760,1600)
BOARD = (1128,480)
SCOPE = MASTER[0] / MASTER[1]
DRAFT = (752,320)
FF = ['ffmpeg','-nostdin','-hide_banner','-v','error','-xerror','-y']

@dataclass(frozen=True)
class Shot:
    name: str
    picture: int
    start: float
    end: float
    @property
    def first(self): return round(self.start*FPS)
    @property
    def until(self): return round(self.end*FPS)

# Negative picture IDs indicate the fully modelled valley.
SHOTS = [
    Shot('mirror',     1,  0, 18),
    Shot('overhang',   2, 18, 26),
    Shot('bend',      -1, 26, 34),
    Shot('ink',        3, 34, 42),
    Shot('headland',   4, 42, 50),
    Shot('approach',  -2, 50, 70),
    Shot('ascent',    -2, 70, 90),
    Shot('clouds',     6, 90, 106),
    Shot('ridge',     12,106, 115),
    Shot('maple',      7,115, 130),
    Shot('leaves',     7,130, 140),
    Shot('grove',      8,140, 152),
    Shot('lens',       9,152, 163),
    Shot('seat',      10,163, 180),
]
def shot_at(t):
    return next(s for s in SHOTS if s.start<=t<s.end)

# All coordinates in metres, in the first film's Z-up valley.
# time, X, Y, Z, heading from +Y, elevation, focal on 2560 gate, centre Y, bank.
BEND = [
    (26,-59,198,12.8,-13.5,-9.8,2210,526,-.8),
    (29,-66,213,16.5,-11.0,-6.8,2180,488,-1.7),
    (32,-71,229,27.3,-8.1,-2.6,2140,467,-1.2),
    (34,-72.5,239,39,-6.2,-1.6,2120,444,-.4),
]
BRIDGE = [
    (50, -4,  -8,115,  0.2,  0.0,1740,335,0),
    (53,  1,  10,113,  0.6,  0.0,1750,342,-.6),
    (57, 16,  46,109,  1.4,  0.4,1810,363,-2.5),
    (61, 28,  91,100,  2.0,  0.5,1920,397,-1.5),
    (65, 27, 136, 85,  4.6,  3.7,2050,453,1.0),
    (68, 24, 168, 73,  9.9,  8.4,2150,496,2.0),
    (70, 26, 191, 70, 12.0, 10.8,2100,533,1.2),
    (72, 30.6,216,70.7,11.6,13.9,1930,539,.3),
    (73, 33, 228, 72, 10.2, 16.7,1830,544,0),
    (76, 37, 251, 79, 10.8, 22.6,1780,544,-2.0),
    (79, 39, 270, 91, 13.1, 30.7,1800,544,-2.3),
    (82, 42, 281,104, 15.0, 35.3,1840,544,.4),
    (85, 45, 290,118, 11.0, 32.0,1840,544,1.7),
    (87, 47, 296,129.5,7.0, 24.1,1810,524,1.1),
    (89, 49, 304,141,  1.8, 10.4,1710,500,0),
    (90, 50, 311,147.5,-2.0, 1.5,1680,486,-.4),
]

# Projection cameras: translation in near-terrace units, optical centre on reference
# painting, lens relative to the projector, and bank in degrees. No screen-space pans.
PROJECT = {
 'mirror': [(0, -.035,-.022,-.024,.573,.67,1.83,.85),
            (5, -.017,.011,-.010,.534,.615,1.53,.55),
            (10, .002,.049,.009,.506,.52,1.16,-.2),
            (18, .035,.184,.021,.446,.442,1.277,-1.5)],
 'overhang': [(18, .02,-.005,0,.464,.477,1.214,-1.3),
              (22, .007,.175,.012,.473,.48,1.16,.5),
              (26,-.056,.383,.028,.538,.456,1.29,2.3)],
 'ink': [(34,-.156,-.038,-.071,.685,.63,2.15,2.8),
         (38,-.012,.066,.001,.572,.52,1.49,1.8),
         (42,.101,.104,.042,.38,.36,1.811,.3)],
 'headland': [(42,-.092,-.03,-.014,.361,.492,1.61,.35),
              (46,.003,.031,.007,.488,.477,1.12,-.4),
              (50,.047,.148,.017,.577,.462,1.27,-1.0)],
 'clouds': [(90,-.157,-.002,-.054,.428,.631,1.59,-.84),
            (92,-.118,.066,-.009,.457,.557,1.27,-.62),
            (95,-.055,.15,.037,.496,.482,1.104,.08),
            (98,.017,.239,.062,.52,.445,1.102,.76),
            (102,.133,.351,.132,.566,.354,1.442,1.57),
            (106,.221,.439,.2,.58,.218,1.912,1.11)],
 'ridge': [(106,.204,.384,.016,.766,.751,2.261,.78),
           (109,.161,.296,.025,.709,.65,1.852,.34),
           (112,.121,.267,.038,.543,.487,1.208,-1.1),
           (115,.104,.51,-.092,.489,.643,1.62,-3.13)],
 'maple': [(115,-.072,-.036,.02,.407,.392,1.57,-3.1),
           (120,-.016,.056,.014,.503,.493,1.16,-1.4),
           (125,.049,.186,.014,.542,.51,1.23,1.45),
           (130,.103,.411,.002,.563,.462,1.66,4.3),
           (135,.162,.51,-.048,.58,.51,2.08,1.6),
           (140,.211,.62,-.095,.628,.60,2.11,.1)],
 'grove': [(140,-.123,.026,-.046,.408,.584,1.37,-1.6),
           (145,-.014,.113,-.008,.487,.51,1.15,-.25),
           (149,.047,.189,.028,.507,.553,1.273,.7),
           (152,.071,.217,.049,.499,.663,1.718,.15)],
 'lens': [(152,-.03,-.017,-.003,.437,.482,1.341,.25),
          (156,-.007,.013,.004,.453,.539,1.21,0),
          (160,.004,.064,.007,.457,.565,1.273,-.24),
          (163,.012,.091,-.013,.422,.63,1.42,-.44)],
 'seat': [(163,-.012,.004,-.008,.442,.703,1.86,-.35),
          (168,-.007,.024,.003,.487,.575,1.28,-.15),
          (174,.003,.046,.008,.507,.491,1.083,0),
          (180,.006,.049,.009,.509,.487,1.083,0)],
}

def curve(keys,t):
    j=next((k for k in range(len(keys)-1) if keys[k+1][0]>t),len(keys)-2)
    a,b=keys[j],keys[j+1]
    p,q=keys[max(0,j-1)],keys[min(j+2,len(keys)-1)]
    dt=b[0]-a[0]
    v=min(1,max(0,(t-a[0])/dt))
    def hermite(i):
        l=(b[i]-p[i])*dt/(b[0]-p[0])
        r=(q[i]-a[i])*dt/(q[0]-a[0])
        return (a[i]+v*(l+v*((3*(b[i]-a[i])-2*l-r)+v*(2*(a[i]-b[i])+l+r))))
    return tuple(hermite(i) for i in range(1,len(a)))

def valley(t):
    return curve(BEND if t<40 else BRIDGE,t)

def camera(shot,t):
    if shot.picture<0:
        x,y,z,az,el,fl,cy,roll=valley(t)
        return x,y,z,math.radians(az),math.radians(el),fl/2560,cy/2560,math.radians(roll)
    x,y,z,cx,cy,lens,bank=curve(PROJECT['maple' if shot.name=='leaves' else shot.name],t)
    # Look at a point three terrace units away; a nearer bank therefore crosses it.
    az=math.atan2((cx-.5)*3/.82-x,3-y)
    el=math.atan2(((.5-cy)/SCOPE)*3/.82-z,math.hypot(3-y,(cx-.5)*3/.82-x))
    return x,y,z,az,el,.82*lens,.5/SCOPE,math.radians(bank)
