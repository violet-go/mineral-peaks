# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Picture rolls, with independently restartable sources and frame-accurate assembly."""
from journey import *
from pathlib import Path
import argparse,json,hashlib,time,struct,sys
import valley
from functools import lru_cache

TAGS=['-color_trc','bt709','-color_primaries','bt709','-colorspace','bt709','-color_range','tv']

def video(path,decode=False):
    info=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0',
                       '-count_frames' if decode else '-count_packets','-show_streams','-of','json',str(path)]))
    s,=info['streams']
    return (s['width'],s['height']),int(s['nb_read_frames' if decode else 'nb_read_packets']),s['avg_frame_rate']

def needed(path,size,n,decode=False):
    shape,count,rate=video(path,decode)
    if (shape,count,rate)!=(size,n,'24/1'): raise ValueError((path,shape,count,rate))

@lru_cache(None)
def fingerprint(filename):
    with open(filename,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def files(shot):
    if shot.name in ('approach','ascent'):
        yield from (BUILD/name for name in ('water.mm','build/water.metallib','build/pigments.bin','wet-track.hpp'))
        yield HERE/'whitewater.hpp'
        yield from (OUT/'water'/name for name in ('scarp/valley.bin','path.bin','paths.bin'))
    elif shot.picture<0:
        yield from (BUILD/name for name in ['flight.mm','build/flight.metallib','build/pigments.bin','build/path.bin'])
        yield HERE/'track.hpp'
        yield OUT/'scenes/crest/valley.bin'
    else:
        yield from (HERE/name for name in ('flight.mm','flight.metal','flight.h','nature.metal','project.py'))
        yield ASSETS/f'p{shot.picture:02}.proj'
        if shot.picture==2: yield from (ASSETS/f'bank{k}.rgba' for k in (1,2))
        if shot.picture==9: yield ASSETS/'p06.proj'
        yield ASSETS/'foliage.bin'

def exposure_size(shot,board):
    # Resolve subpixel railings over the shutter before reducing to the review gate.
    if board: return (2256,960) if shot.picture<0 else BOARD
    return (5640,2400) if shot.picture<0 else MASTER

def roll(shot,board,first,until):
    size=BOARD if board else MASTER
    samples=4 if board else (16 if shot.picture<0 else 8)
    settings=(first,until,size,samples,shot.name,shot.picture)
    key=hashlib.sha256(str(settings).encode())
    if board: key.update(str(exposure_size(shot,board)).encode())
    for f in files(shot): key.update(fingerprint(f).encode())
    if shot.name in ('approach','ascent'):
        for frame in range(first,until):
            key.update(fingerprint(OUT/'water/surface'/f'skin-{frame:04}.bin').encode())
    if shot.picture>0:
        for frame in range(first,until):
            for s in range(samples):
                t=(frame+.5+((s+.5)/samples-.5)*.48)/FPS
                key.update(struct.pack('<8f',*camera(shot,t)))
    name=f'{shot.name}-{first:04}-{until-1:04}-{key.hexdigest()[:12]}.mkv'
    path=OUT/('previs' if board else 'master')/'rolls'/name
    path.parent.mkdir(exist_ok=True,parents=True)
    return path,samples,size

def rolls(shot,board):
    step=(480 if board else 96) if shot.picture<0 else (480 if board else 192)
    for first in range(shot.first,shot.until,step):
        last=min(first+step,shot.until)
        yield first,last,roll(shot,board,first,last)

def expose(shot,board):
    for first,last,(dest,samples,size) in rolls(shot,board):
        n=last-first
        if dest.exists():
            needed(dest,size,n)
            print('reuse',dest.name,flush=True)
            continue
        negative=exposure_size(shot,board)
        start=time.monotonic()
        print('expose',dest.name,negative,samples,flush=True)
        part=dest.with_suffix('.part.mkv')
        if shot.name in ('approach','ascent'):
            import cataract
            renderer=cataract.render(first,n,negative,samples)
        elif shot.picture<0:
            renderer=valley.run(first,n,negative,samples)
        else:
            import project
            renderer=project.render(shot,first,n,negative,samples)
        w,h=negative
        args=FF+['-f','rawvideo','-pix_fmt','rgba64le','-video_size',f'{w}x{h}',
                 '-framerate','24','-i','pipe:0','-an','-vf',
                 f'scale={size[0]}:{size[1]}:flags=lanczos+accurate_rnd+full_chroma_int:out_color_matrix=bt709:out_range=tv,setsar=1',
                 *TAGS,'-pix_fmt','yuv420p' if board else 'yuv444p10le']
        if board: args+=['-c:v','libx264','-preset','veryfast','-crf','13','-g','48','-bf','0']
        else: args+=['-c:v','ffv1','-level','3','-g','1','-slices','16','-slicecrc','1','-coder','1']
        try:
            with sp.Popen(args+[str(part)],stdin=renderer.stdout) as enc:
                renderer.stdout.close()
                if enc.wait(): raise RuntimeError('Video encoding failed')
        finally:
            if not renderer.stdout.closed: renderer.stdout.close()
            if renderer.wait(): raise RuntimeError(f'Renderer failed for {shot.name}')
        needed(part,size,n)
        part.replace(dest)
        print('sealed',dest.name,round((time.monotonic()-start)/n,4),'s/frame',flush=True)

def select(names):
    if not names: return SHOTS
    shots=[s for s in SHOTS if s.name in names]
    if len(shots)!=len(names): raise ValueError('Unknown or duplicate shots')
    return shots

def veil(left,right):
    # Both cameras reach white air. Run the wind and spray through the edit,
    # allowing the two volumes to overlap for six exposures on each side.
    at=right.start
    paths=[]
    for shot in (left,right):
        handle=Shot(shot.name,shot.picture,at-.25,at+.25)
        expose(handle,False)
        (_,_,(path,_,_)),=list(rolls(handle,False))
        paths.append(path)
    blend="blend=all_expr='A+(B-A)*(.5-.5*cos(PI*(24*T+.5)/12))'"
    key=hashlib.sha256((blend+str(paths)).encode()).hexdigest()[:12]
    dest=paths[0].parent/f'air-{int(at)}-{key}.mkv'
    if not dest.exists():
        part=dest.with_suffix('.part.mkv')
        sp.run(FF+['-i',str(paths[0]),'-i',str(paths[1]),'-filter_complex',blend,
                   '-an','-pix_fmt','yuv444p10le','-c:v','ffv1','-level','3','-g','1',
                   '-slices','16','-slicecrc','1',*TAGS,str(part)],check=True)
        needed(part,MASTER,12,True)
        part.replace(dest)
    needed(dest,MASTER,12)
    return dest

def join(shotlist,board,name,score,crf):
    out=OUT/('previs' if board else 'master')
    records=[]
    mist={}
    if not board:
        for left,right in zip(shotlist,shotlist[1:]):
            if (left.name,right.name) in (('ascent','clouds'),('ridge','maple')):
                mist[right.first]=veil(left,right)
    for shot in shotlist:
        for first,last,(path,_,size) in rolls(shot,board):
            needed(path,size,last-first)
            lead=6 if first in mist else 0
            tail=6 if last in mist else 0
            if lead:
                records.extend([f"file '{mist[first]}'",'duration 0.500'])
            records.append(f"file '{path}'")
            if lead: records.append('inpoint 0.250')
            if tail: records.append(f'outpoint {(last-first-tail)/24:.10f}')
            records.append(f'duration {(last-first-lead-tail)/24:.10f}')
    recipe=out/(name+'.ffconcat')
    recipe.write_text('ffconcat version 1.0\n'+'\n'.join(records)+'\n')
    part=out/(name+'.part.mp4')
    dest=out/(name+'.mp4')
    start=shotlist[0].first
    n=shotlist[-1].until-start
    if n!=sum(s.until-s.first for s in shotlist): raise ValueError('Join needs adjacent shots')
    length=n/FPS
    source=FF+['-f','concat','-safe','0','-i',str(recipe),'-ss',str(start/FPS),'-t',str(length),'-i',str(score)]
    encode=['-map','0:v','-map','1:a','-fps_mode','passthrough','-vf','settb=1/24,setpts=N,setsar=1']
    if board: encode+=['-c:v','libx264','-crf','15','-preset','fast','-pix_fmt','yuv420p']
    else: encode+=['-pix_fmt','yuv420p10le','-c:v','libx265','-tag:v','hvc1','-preset','medium',
                   '-crf',str(crf),'-x265-params','pools=12:aq-mode=3:log-level=error:keyint=120:repeat-headers=1']
    tag=('h264' if board else 'hevc')+'_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0'
    encode+=TAGS+['-bsf:v',tag,'-af','asetpts=N/SR/TB','-c:a','aac','-b:a','320k','-ar','48000','-ac','2',
                  '-metadata','title=山河初照','-movflags','+faststart','-video_track_timescale','24000']
    sp.run(source+encode+[str(part)],check=True)
    needed(part,BOARD if board else MASTER,n,True)
    s=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(part)]))['streams']
    a,=[x for x in s if x['codec_type']=='audio']
    v,=[x for x in s if x['codec_type']=='video']
    if not all(v.get(k)=='bt709' for k in ('color_primaries','color_transfer','color_space')): raise RuntimeError(v)
    if abs(float(a['duration'])-length)>.022: raise RuntimeError(a)
    part.replace(dest)
    print(dest,flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['board','master'])
    ap.add_argument('shots',nargs='*')
    ap.add_argument('--join')
    ap.add_argument('--sound',type=Path,default=OUT/'sound/performance/river.wav')
    ap.add_argument('--crf',type=float,default=15)
    a=ap.parse_args()
    board=a.mode=='board'
    chosen=select(a.shots)
    if a.join:
        join(chosen,board,a.join,a.sound,a.crf)
    else:
        for s in chosen: expose(s,board)
