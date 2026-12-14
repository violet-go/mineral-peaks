# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["numpy==2.5.5","scipy==1.18.1"]
# ///
"""Screen the crest twice, with one encode of the picture and level-matched cues."""
from journey import *
from negative import TAGS,needed
from sound import RATE,DIR,read,window,db
from scipy.io.wavfile import write
from scipy.optimize import brentq
import numpy as np
import tempfile,subprocess as sp, argparse, json

def meter(src,offset=0):
    args=['ffmpeg','-hide_banner','-nostdin','-nostats','-ss',str(offset),'-i',str(src),
          '-t','30','-vn','-af','atrim=end_sample=1440000,loudnorm=I=-18:TP=-1.5:LRA=12:print_format=json','-f','null','-']
    result=sp.run(args,stderr=sp.PIPE,text=True,check=True)
    stats,_=json.JSONDecoder().raw_decode(result.stderr[result.stderr.rindex('{'):])
    return float(stats['input_i']),float(stats['input_tp'])

def audio(scratch):
    cue=read(OUT/'score/yunhe-0110-0140.wav')
    size=RATE*30
    if cue.shape!=(size,2):raise ValueError('The original cue must fit the whole picture')
    cue=cue.copy()
    bed=slice(RATE*70,RATE*100)
    bkg=read(DIR/'stream.wav')[bed]*db(-4.)
    ref=read(DIR/'mountains.wav')[bed]
    # The same wind, water and pan positions should be heard on both passes.
    fade=window(size,.068,.464)[:,None]
    reference=(ref+bkg)*fade
    write(scratch/'b.wav',RATE,reference)
    ib,pb=meter(scratch/'b.wav')
    target=min(-18.,ib-1.65-pb)
    # Solve for the music fader only. The common field recording and the EBU
    # gate make the integrated level non-linear in the gain of the solo stem.
    def mismatch(trim):
        write(scratch/'a.wav',RATE,fade*(cue*db(trim)+bkg))
        return meter(scratch/'a.wav')[0]-ib
    trim=brentq(mismatch,-26.,6.,xtol=.008)
    original=fade*(cue*db(trim)+bkg)
    write(scratch/'a.wav',RATE,original)
    it,pt=meter(scratch/'a.wav')
    target=min(target,ib-1.65-pt)
    if abs(it-ib)>.1: raise ValueError((it,ib))
    write(scratch/'screening.wav',RATE,(np.concatenate([original,reference])*db(target-ib)).astype('f'))
    print('Music and common ambience:',it,ib,'LUFS before common gain',target-ib,flush=True)

def screen(movie,at,path):
    with tempfile.TemporaryDirectory(prefix='shanhe-music-') as folder:
        scratch=Path(folder)
        audio(scratch)
        # One set of closed GOPs, reused bit-for-bit on the second pass.
        w,h=(1128,480) if at==70 and '1128x480' in movie.name else (1880,800)
        once=scratch/'loop.mp4'
        sp.run(FF+['-ss',str(at),'-i',str(movie),'-an','-frames:v','720','-vf',
                   f'scale={w}:{h}:flags=lanczos,setsar=1','-c:v','libx264','-pix_fmt','yuv420p',
                   '-crf','14','-preset','fast','-g','96','-bf','0','-flags','+cgop',
                   '-x264-params','colorprim=bt709:transfer=bt709:colormatrix=bt709',
                   '-video_track_timescale','24000',*TAGS,str(once)],check=True)
        needed(once,(w,h),720)
        chapter=scratch/'chapters.txt'
        chapter.write_text(';FFMETADATA1\ntitle=山河初照 · 飞瀑与云河\n'
                          '[CHAPTER]\nTIMEBASE=1/1000\nSTART=0\nEND=30000\ntitle=原创 · 云河\n'
                          '[CHAPTER]\nTIMEBASE=1/1000\nSTART=30000\nEND=60000\ntitle=参考 · 璃月\n')
        stage=path.with_suffix('.part.mp4')
        sp.run(FF+['-stream_loop','1','-i',str(once),'-i',str(scratch/'screening.wav'),'-i',str(chapter),
               '-map','0:v','-map','1:a','-map_metadata','2','-map_chapters','2','-c:v','copy',
               '-c:a','aac','-b:a','320k','-movflags','+faststart',str(stage)],check=True)
        needed(stage,(w,h),1440,True)
        a,b=meter(stage),meter(stage,30)
        print('Decoded A and B (LUFS, dBTP)',a,b,flush=True)
        if abs(a[0]-b[0])>.2 or max(a[1],b[1])>-.65: raise RuntimeError('Audition level mismatch')
        data=sp.check_output(FF+['-i',str(stage),'-an','-map','0:v:0','-f','framemd5','-'],text=True)
        frames=[line.split(',')[-1].strip() for line in data.splitlines() if not line.startswith('#')]
        if len(frames)!=1440 or frames[:720]!=frames[720:]: raise ValueError('A/B frame difference')
        stage.replace(path)
        print('Identical 720-frame pictures',path)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('movie',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--at',type=int,choices=(0,70),default=0)
    args=parser.parse_args()
    screen(args.movie,args.at,args.output)
