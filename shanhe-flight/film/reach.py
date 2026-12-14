"""New lens for the side of the jet. The old gate and bridge positions remain fixed."""
import struct,math,sys
from journey import *
WATER=OUT/'water'
ASCEND=[k for k in BRIDGE if k[0]<=73]+[
    (76,35.75,251,78.7,5.6,22.4,1720,544,-3.18),
    (79,36.85,270.1,90.2,6.9,30.5,1680,544,-3.51),
    (82,37.9,281.83,103.3,11.65,37.5,1630,544,-1.8),
    (85,41.54,290.84,117.5,15.12,34.36,1620,544,.94),
    (87,45.16,296.7,129.2,14.8,24.1,1684,521,1.85),
    (89,48.7,304.7,141.65,5.9,9.7,1690,506,.67),
    (90,50,311,147.5,-2.,1.5,1680,486,-.4),
]
def make(dest,mode):
    with open(dest,'wb') as output:
        for i in range(END+1):
            t=i/FPS
            if t<72 or mode=='front':
                fields=camera(SHOTS[5],t)
            else:
                x,y,z,a,e,lens,h,b=curve(ASCEND,t)
                fields=x,y,z,math.radians(a),math.radians(e),lens/2560,h/2560,math.radians(b)
            output.write(struct.pack('<8f',*fields))
if __name__=='__main__':make(WATER/'path.bin','side')
