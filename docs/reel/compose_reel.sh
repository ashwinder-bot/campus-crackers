#!/usr/bin/env bash
# Mix recorded screen video + narration wavs + cards into the final MP4.
# usage: compose_reel.sh <rec_dir containing screen.webm timings.json card1.png card2.png> <out.mp4>
set -euo pipefail
REC=$1; OUT=$2; HERE=$(cd "$(dirname "$0")" && pwd)
INTRO=3; OUTRO=5; DRIFT=0.988   # the recorded video drifts ~1 s behind wall-clock over the run
ids=(s1 s2 s3 s4 s5 s6 s7 s8)
inputs=(-loop 1 -t $INTRO -i "$REC/card1.png" -i "$REC/screen.webm" -loop 1 -t $OUTRO -i "$REC/card2.png")
fc="[0:v]fps=25,scale=1280:720,setsar=1,format=yuv420p[v0];[1:v]fps=25,scale=1280:720,setsar=1,format=yuv420p[v1];[2:v]fps=25,scale=1280:720,setsar=1,format=yuv420p[v2];[v0][v1][v2]concat=n=3:v=1:a=0[v];"
mix=""
for i in "${!ids[@]}"; do
  id=${ids[$i]}
  inputs+=(-i "$HERE/audio/$id.wav")
  start=$(python3 -c "import json;print(json.load(open('$REC/timings.json'))['starts']['$id'])")
  d=$(python3 -c "print(int(($INTRO + $start*$DRIFT + 0.3)*1000))")
  fc+="[$((i+3)):a]aresample=44100,aformat=channel_layouts=mono,adelay=$d[a$i];"
  mix+="[a$i]"
done
fc+="${mix}amix=inputs=${#ids[@]}:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11,aformat=channel_layouts=stereo[a]"
ffmpeg -v error -y "${inputs[@]}" -filter_complex "$fc" -map "[v]" -map "[a]" -c:v libx264 -preset medium -crf 23 -pix_fmt yuv420p -c:a aac -b:a 128k -movflags +faststart "$OUT"
