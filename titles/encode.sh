#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
project=$(cd "$here/.." && pwd)
input="$project/work/first-light-3760x1600-24p.mp4"
output="$project/work/first-light-social-3760x1600-24p.mp4"
[[ -s "$input" ]] || { echo "Run make film first." >&2; exit 1; }
ff=(ffmpeg -nostdin -hide_banner -v error -xerror -y)
"${ff[@]}" -i "$input" -map 0:v:0 -fps_mode passthrough -pix_fmt yuv420p10le -f rawvideo - |
  "$project/build/titles" |
  "${ff[@]}" -f rawvideo -pix_fmt yuv420p10le -color_range tv -colorspace bt709 -framerate 24 -video_size 3760x1600 -i - -i "$input" \
    -map 0:v:0 -map '1:a:0?' -map_metadata -1 -map_chapters -1 \
    -vf 'scale=iw:ih:in_range=tv:out_range=tv:in_color_matrix=bt709:out_color_matrix=bt709:sws_dither=ed,format=yuv420p,setsar=1' \
    -c:v libx264 -crf 14 -preset fast -profile:v high -level:v 5.1 -maxrate 70M -bufsize 110M \
    -x264-params 'keyint=48:min-keyint=12:aq-mode=3:aq-strength=0.8:open-gop=0' -force_key_frames 12.9583333 \
    -color_primaries bt709 -colorspace bt709 -color_trc bt709 -color_range tv -video_track_timescale 24000 \
    -movflags +faststart -c:a copy -metadata title=山河初照 -metadata artist=Violet "$output.part.mp4"
mv "$output.part.mp4" "$output"
