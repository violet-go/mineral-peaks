#!/usr/bin/env bash
# The public master retains the clean edit, with type confined to the first GOP.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
film=$(cd "$here/.." && pwd)
project=$(cd "$film/../../.." && pwd)
input="$project/delivery/shanhe-rulu-180s-3760x1600-24p-crf12-slow-aac.mp4"
movie="$film/renders/master/shanhe-qianli-180s-3760x1600-24p-aac.mp4"
poster="$film/renders/master/shanhe-qianli-2560x1440.jpg"
mkdir -p "$film/renders/master"
scratch=$(mktemp -d /tmp/shanhe-headline.XXXXXXXX)
trap 'rm -f "$scratch"/{lettering,intro.mp4,rest.mp4,join.ffconcat}; rmdir "$scratch"' EXIT
cd "$scratch"
clang++ -std=c++20 -fobjc-arc -O3 -framework CoreGraphics -framework CoreText \
  -framework Accelerate -framework Foundation -I"$project/work/wip/social-credits" \
  "$here/headline.mm" -o lettering

ff=(ffmpeg -nostdin -v error -xerror -n)
raw=(-f rawvideo -pix_fmt yuv420p10le)
readback=(-f rawvideo -pixel_format yuv420p10le -video_size 3760x1600 -framerate 24 -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv -i pipe:0)
"${ff[@]}" -ss 52 -i "$input" -map 0:v:0 -frames:v 1 "${raw[@]}" pipe:1 |
  ./lettering cover |
  "${ff[@]}" "${readback[@]}" -vf 'crop=2844:1600:0:0,scale=2560:1440:flags=lanczos+accurate_rnd+full_chroma_int:in_color_matrix=bt709:out_color_matrix=bt601:in_range=tv:out_range=full,format=yuvj444p,setsar=1' \
  -frames:v 1 -c:v mjpeg -q:v 1 -update 1 "$poster"

"${ff[@]}" -i "$input" -map 0:v:0 -frames:v 120 -fps_mode passthrough "${raw[@]}" pipe:1 |
  ./lettering opening |
  "${ff[@]}" "${readback[@]}" -vf setsar=1 -fps_mode passthrough \
  -pix_fmt yuv420p10le -c:v libx265 -preset slow -crf 12 -tag:v hvc1 \
  -x265-params 'pools=12:aq-mode=3:keyint=120:log-level=error' \
  -color_trc bt709 -color_primaries bt709 -colorspace bt709 -color_range tv \
  -bsf:v 'hevc_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0' \
  -video_track_timescale 24000 intro.mp4

# In this specific x265 cut, frame 120 is a CRA picture with two leading
# frames (119 and 118) that the new opening already contains. Drop those
# two negative PTS values and place the CRA two ticks (in frames) ahead
# of presentation, preserving every subsequent packet and timestamp.
"${ff[@]}" -ss 5 -i "$input" -map 0:v:0 -an -c:v copy \
  -bsf:v "noise=drop='lt(pts,0)',setts=pts=PTS:dts='if(eq(PTS,0),-2000,DTS)'" \
  -tag:v hvc1 -video_track_timescale 24000 rest.mp4
printf '%s\n' 'ffconcat version 1.0' 'file intro.mp4' 'duration 5' 'file rest.mp4' > join.ffconcat
"${ff[@]}" -f concat -safe 0 -i join.ffconcat -i "$input" -map 0:v:0 -map 1:a:0 \
  -map_metadata -1 -c copy -tag:v hvc1 -video_track_timescale 24000 \
  -metadata 'title=GPT-6.3 Astra 飞进《千里江山图》' -movflags +faststart "$movie"
