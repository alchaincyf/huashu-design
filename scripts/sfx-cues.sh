#!/bin/bash
# sfx-cues.sh — 按cue表给视频打SFX点；视频原有的音轨（配音、配乐）保留
#
# 用法：bash sfx-cues.sh <视频.mp4> <cue表.tsv> <输出.mp4> [--dur=秒]
#
# cue表格式（TSV，#开头为注释）：
#   秒数<TAB>sfx相对路径（相对assets/sfx/）<TAB>音量dB
#   例：63.0	impact/brand-stamp.mp3	-13
#
# 音量基准（轻SFX垫口播下）：whoosh类-16 / tick类-15 / impact类-12；纯动画成品可整体+4dB
# 密度和选音见 references/motion-audio.md

set -e
SFX_DIR="$(cd "$(dirname "$0")/../assets/sfx" && pwd)"
IN="${1:?用法: bash sfx-cues.sh in.mp4 cues.tsv out.mp4 [--dur=210]}"
TABLE="${2:?缺cue表}"
OUT="${3:?缺输出路径}"
DUR=""
for a in "$@"; do case "$a" in --dur=*) DUR="${a#*=}";; esac; done
[ -z "$DUR" ] && DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$IN")

INPUTS=(-i "$IN")
FILTER=""; MIX=""; i=1
while IFS=$'\t' read -r t f db || [ -n "$t" ]; do
  [ -z "$t" ] && continue
  case "$t" in \#*) continue;; esac
  [ ! -f "$SFX_DIR/$f" ] && { echo "✗ SFX不存在: $f"; exit 1; }
  INPUTS+=(-i "$SFX_DIR/$f")
  ms=$(python3 -c "print(int(float('$t')*1000))")
  FILTER+="[$i:a]adelay=${ms}:all=1,volume=${db}dB[s$i];"
  MIX+="[s$i]"
  i=$((i+1))
done < "$TABLE"
N=$((i-1))
[ "$N" = "0" ] && { echo "✗ cue表为空"; exit 1; }
TRACKS=$N
if [ -n "$(ffprobe -v error -select_streams a -show_entries stream=index -of csv=p=0 "$IN" | head -1)" ]; then
  MIX="[0:a:0]$MIX"; TRACKS=$((N+1))
fi

ffmpeg -y -loglevel error "${INPUTS[@]}" \
  -filter_complex "${FILTER}${MIX}amix=inputs=${TRACKS}:normalize=0,apad=whole_dur=${DUR}[aout]" \
  -map 0:v -map "[aout]" -c:v copy -c:a aac -b:a 192k -shortest "$OUT"

echo "✓ ${N}个cue → $OUT"
