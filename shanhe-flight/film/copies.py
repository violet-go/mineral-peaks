# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Derive the screening copy and the paired view of the bridge from actual encoded pictures."""
from journey import *
from negative import needed, TAGS
import argparse

SCREEN='shanhe-flight-180s-1880x800-24p'
BRIDGE='shanhe-bridge-motion-62-66s-1692x1104-24p'
H264=['-pix_fmt','yuv420p','-c:v','libx264','-preset','medium','-crf','15','-g','96',
      '-x264-params','colorprim=bt709:transfer=bt709:colormatrix=bt709:aq-mode=3',
      '-bsf:v','h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0',
      *TAGS,'-video_track_timescale','24000','-movflags','+faststart']

def finish(args,path,size,n):
    part=path.with_suffix('.part.mp4')
    sp.run(FF+args+H264+[str(part)],check=True)
    needed(part,size,n,True)
    part.replace(path)
    print(path,flush=True)

def screen(movie):
    args=['-i',str(movie),'-map','0:v:0','-map','0:a:0','-map_metadata','0',
          '-vf','scale=1880:800:flags=spline+accurate_rnd+full_chroma_int,setsar=1','-c:a','copy']
    finish(args,OUT/'master'/(SCREEN+'.mp4'),(1880,800),END)

def bridge(movie,old,start):
    # Identical 75% gate width, framing and playback speed, two different sources.
    # Both rects map to the same sensor coordinates. No interpolation between frames.
    f='[0:v]crop=846:276:270:90,scale=1692:552:flags=lanczos,setsar=1,setpts=PTS-STARTPTS[top];'+\
      '[1:v]crop=2820:920:900:300,scale=1692:552:flags=lanczos,setsar=1,setpts=PTS-STARTPTS[base];'+\
      '[top][base]vstack=inputs=2:shortest=1[v]'
    args=['-ss','62','-t','4','-i',str(old),'-ss',str(start),'-t','4','-i',str(movie),
          '-filter_complex',f,'-map','[v]','-an','-metadata','title=虹桥 · 上方为初次预演，下方为成片',
          '-frames:v','96','-fps_mode','passthrough']
    finish(args,OUT/'proofs'/(BRIDGE+'.mp4'),(1692,1104),96)

def falls(movie):
    # Compare from the passage under the arch through the approach to the lip.
    # The viewer keeps one soundtrack. The second lens banks after the bridge.
    old=OUT/'master/shanhe-crest-70-106s-air-3760x1600-24p.mp4'
    cut='[0:v]scale=1504:640:flags=lanczos,setsar=1,setpts=PTS-STARTPTS[a];'+\
        '[1:v]scale=1504:640:flags=lanczos,setsar=1,setpts=PTS-STARTPTS[b];'+\
        '[a][b]vstack=inputs=2:shortest=1[v]'
    args=['-t','19','-i',str(old),'-t','19','-i',str(movie),'-filter_complex',cut,
          '-map','[v]','-map','1:a:0','-af','afade=t=in:d=0.12,afade=t=out:st=18.46:d=0.54',
          '-c:a','aac','-b:a','288k','-metadata','title=飞瀑 · 上方为早期水带，下方为新版水流',
          '-fps_mode','passthrough']
    finish(args,OUT/'proofs/shanhe-falls-70-89s-1504x1280-24p.mp4',(1504,1280),456)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('kind',choices=['screen','bridge','falls'])
    p.add_argument('movie',type=Path)
    p.add_argument('--start',type=int,default=62)
    p.add_argument('--old',type=Path,default=OUT/'previs/shanhe-flight-1128x480-24p.mp4')
    a=p.parse_args()
    if a.kind=='screen':screen(a.movie)
    elif a.kind=='falls':falls(a.movie)
    else:bridge(a.movie,a.old,a.start)
