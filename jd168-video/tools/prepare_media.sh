#!/usr/bin/env bash
# Convert the iPhone HDR (HLG) .MOV clips from the Drive folder into the SDR 1080x1920 30fps
# files this project uses.  Usage: tools/prepare_media.sh /path/to/MOV/folder
set -euo pipefail
SRC="$1"; cd "$(dirname "$0")/.."
mkdir -p assets/footage assets/broll
VF="zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p,scale=1080:1920:flags=lanczos,fps=30"
for f in "$SRC"/IMG_*.MOV; do
  b=$(basename "$f" .MOV); n=${b#IMG_}
  if [ "$n" = 6137 ]; then
    ffmpeg -v error -y -i "$f" -vf "$VF" -c:v libx264 -crf 16 -g 30 -preset fast -c:a aac -b:a 192k assets/footage/host.mp4
  else
    ffmpeg -v error -y -i "$f" -vf "$VF" -c:v libx264 -crf 18 -g 30 -preset fast -c:a aac -b:a 160k "assets/broll/$n.mp4"
  fi
done
# Cutout of the host for text-behind-the-speaker:
npx -y hyperframes@0.10.21 remove-background assets/footage/host.mp4 -o assets/footage/host_cutout.webm --quality best
