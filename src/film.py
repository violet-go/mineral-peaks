# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Render The First Light from a single frame clock. All image paths are local."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess as sp

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
FPS, FRAMES, HERO = 24, 903, 754
SIZE = (3760, 1600)
NEGATIVE = (5640, 2400)
SAMPLES = 16
PROOF_START, PROOF_COUNT = 672, 84
PREFIX = "first-light"
FF = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-y"]
LANCZOS = "lanczos+accurate_rnd+full_chroma_int"

def render(start, count, size, samples, sinks):
    w,h = size
    producer = ["build/peaks", str(w), str(h), str(start), str(count), str(samples)]
    reader = FF + ["-f", "rawvideo", "-framerate", str(FPS), "-pix_fmt", "rgba64le",
                   "-video_size", f"{w}x{h}", "-i", "pipe:0"]
    with sp.Popen(producer, stdout=sp.PIPE) as renderer:
        try:
            with sp.Popen(reader+sinks,stdin=renderer.stdout) as converter:
                renderer.stdout.close()
                err=converter.wait()
                if err: raise sp.CalledProcessError(err,converter.args)
        finally:
            if renderer.stdout and not renderer.stdout.closed: renderer.stdout.close()
        err=renderer.wait()
        if err: raise sp.CalledProcessError(err,producer)

def probe(path,decode):
    raw=sp.check_output(["ffprobe","-v","error","-count_frames" if decode else "-count_packets","-show_streams",
                        "-of","json",str(path)])
    return json.loads(raw)["streams"]

def require_video(path, size, count, *, master=False, scored=False):
    # The intraframe FFV1 negatives have one packet per picture. The master is
    # decoded both when it is assembled (-xerror) and for the viewing copy check.
    streams=probe(path,master)
    v,=[s for s in streams if s["codec_type"]=="video"]
    a=[s for s in streams if s["codec_type"]=="audio"]
    if (v["width"],v["height"])!=size or int(v["nb_read_frames" if master else "nb_read_packets"])!=count:
        raise ValueError(f"Frame count or format mismatch in {path}")
    if len(a) != int(scored):
        raise ValueError(f"Unexpected number of audio tracks in {path}")
    if master:
        if scored and (a[0]["channels"]!=2 or abs(float(a[0]["duration"])-count/FPS)>.023):
            raise ValueError(f"Soundtrack mismatch in {path}")
        if v["pix_fmt"]!="yuv420p10le" or v["avg_frame_rate"]!="24/1":
            raise ValueError(f"Mastering format mismatch in {path}")
    elif v["codec_name"]!="ffv1" or v["pix_fmt"]!="gbrp16le":
        raise ValueError(f"Expected a 16-bit RGB negative in {path}")

def still(frame,path,preview):
    w,h=(1880,800) if preview else SIZE
    source=(w,h) if preview else NEGATIVE
    samples=4 if preview else SAMPLES
    tmp=path.with_name(path.stem+".part.png")
    render(frame,1,source,samples,["-vf",f"scale={w}:{h}:flags={LANCZOS},format=rgb48be",
                        "-frames:v","1","-update","1",str(tmp)])
    if tmp.stat().st_size<1: raise ValueError("Empty still")
    tmp.replace(path)
    print(path,flush=True)

def fingerprint():
    key=hashlib.sha256()
    for p in (ROOT/"build/peaks",ROOT/"build/peaks.metallib",ROOT/"build/valley.bin",
              ROOT/"build/pigments.bin"):
        with p.open("rb") as fp:
            while chunk:=fp.read(1<<20): key.update(chunk)
    key.update(f"{NEGATIVE}/{SAMPLES}/{FPS}".encode())
    return key.hexdigest()[:16]

def negative(start,count,folder):
    movie=folder/f"f{start:04d}-{start+count-1:04d}.mkv"
    if movie.is_file():
        require_video(movie,NEGATIVE,count)
        return movie
    tmp=movie.with_suffix(".part.mkv")
    render(start,count,NEGATIVE,SAMPLES,
           ["-pix_fmt","gbrp16le","-c:v","ffv1","-level","3","-g","1",
            "-coder","1","-slices","16","-slicecrc","1",str(tmp)])
    require_video(tmp,NEGATIVE,count)
    tmp.replace(movie)
    print(movie,flush=True)
    return movie

def master(start,count,path,score):
    if score is not None:
        if not score.is_file():
            raise FileNotFoundError(f"Cannot read score: {score}. Omit SCORE for a silent render.")
        tracks = json.loads(sp.check_output(["ffprobe", "-v", "error", "-select_streams",
            "a:0", "-show_entries", "stream=duration", "-of", "json", str(score)]))["streams"]
        if not tracks:
            raise ValueError(f"No audio stream in {score}")
        duration = tracks[0].get("duration")
        if duration is not None and float(duration) + .023 < (start+count)/FPS:
            raise ValueError(f"Score must reach {(start+count)/FPS:g} s from the start of the film.")
    folder=WORK/("negative-"+fingerprint())
    folder.mkdir(parents=True,exist_ok=True)
    # The moving proof is an exact piece of the negative. Never resample it in time.
    stops={start,start+count}
    for at in (PROOF_START,PROOF_START+PROOF_COUNT,311):
        if start<at<start+count: stops.add(at)
    points=sorted(stops)
    files=[]
    for a,b in zip(points,points[1:]):
        for i in range(a,b,48):
            files.append(negative(i,min(48,b-i),folder))
    concat=folder/f"f{start:04d}-{start+count-1:04d}.ffconcat"
    concat.write_text("ffconcat version 1.0\n"+"".join(f"file {p.name}\n" for p in files))
    w,h=SIZE
    video=f"settb=1/{FPS},setpts=N,scale={w}:{h}:flags={LANCZOS}:in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p10le,setsar=1"
    audio=(f"aresample=48000:filter_size=64,atrim=start_sample={start*2000}:end_sample={(start+count)*2000},"
           "asetpts=PTS-STARTPTS")
    if start>0: audio+=",afade=t=in:d=0.056:curve=hsin"
    if start+count==FRAMES:
        audio+=f",afade=t=out:st={count/FPS-1.545:.6f}:d=1.545:curve=hsin"
    else: audio+=f",afade=t=out:st={count/FPS-.12:.6f}:d=0.12:curve=hsin"
    tmp=path.with_suffix(".part.mp4")
    args=FF+["-f","concat","-safe","1","-i",str(concat)]
    if score is not None:
        args+=["-i",str(score),"-map","0:v:0","-map","1:a:0","-af",audio,
               "-c:a","aac","-ac","2","-b:a","320k"]
    else:
        args+=["-map","0:v:0","-an"]
    args+=["-map_metadata","-1","-map_chapters","-1",
        "-vf",video,"-r",str(FPS),"-fps_mode","cfr",
        "-c:v","libx265","-tag:v","hvc1","-crf","13","-preset","slow",
        "-x265-params","log-level=warning:aq-mode=3:aq-strength=0.82:open-gop=0:keyint=48:min-keyint=10:colorprim=bt709:transfer=bt709:colormatrix=bt709",
        "-color_primaries","bt709","-color_trc","bt709","-colorspace","bt709","-color_range","tv",
        "-video_track_timescale","24000","-movflags","+faststart",str(tmp)]
    if start<311<start+count:
        args[-1:-1]=["-force_key_frames",f"{(311-start)/FPS:.7f}"]
    sp.run(args,check=True)
    require_video(tmp,SIZE,count,master=True,scored=score is not None)
    tmp.replace(path)
    print(path,flush=True)

def main():
    os.chdir(ROOT)
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode",choices=("hero","proof","film","still"))
    ap.add_argument("--frame",type=int,default=HERO)
    ap.add_argument("--out",type=Path)
    ap.add_argument("--preview",action="store_true")
    ap.add_argument("--score",type=Path,help="Audio from film time zero. Omit for silent video.")
    args=ap.parse_args()
    WORK.mkdir(parents=True,exist_ok=True)
    if args.mode=="hero":
        still(HERO,WORK/f"{PREFIX}-f{HERO:04d}-3760x1600.png",False)
    elif args.mode=="proof":
        master(PROOF_START,PROOF_COUNT,WORK/f"{PREFIX}-f{PROOF_START:04d}-{PROOF_START+PROOF_COUNT-1:04d}.mp4",args.score)
    elif args.mode=="film":
        master(0,FRAMES,WORK/f"{PREFIX}-3760x1600-24p.mp4",args.score)
    else:
        if args.out is None or not 0<=args.frame<FRAMES: ap.error("still needs --out PATH and --frame 0..902")
        still(args.frame,args.out,args.preview)
if __name__=="__main__":
    main()
