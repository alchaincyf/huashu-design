#!/usr/bin/env bash
# Mix a BGM track into an MP4 video.
#
# Usage:
#   bash add-music.sh <input.mp4> [--mood=<name>] [--music=<path>] [--out=<path>]
#
# Mood library (bgm-<mood>.mp3, downloaded to ../assets/ on first use by get-bgm.sh):
#   tech              — Apple Silicon / product keynote vibe, minimal synth+piano (default)
#   ad                — upbeat modern, clear build + drop, social-media ad energy
#   educational       — warm, patient, inviting learning tone
#   educational-alt   — alternate take of educational
#   tutorial          — lo-fi background, stays out of voiceover's way
#   tutorial-alt      — alternate take of tutorial
#
# Flags (all optional):
#   --mood=<name>     pick a preset from the library (default: tech)
#   --music=<path>    override with your own audio file (wins over --mood)
#   --bgm-volume=<n>  music gain. Default 0.45 when the video already has sound (SFX stay in front),
#                     1.0 when the music is the only track
#   --out=<path>      output path (default: <input-basename>-bgm.mp4)
#
# Legacy positional form still works: bash add-music.sh in.mp4 music.mp3 out.mp4
#
# Behavior:
#   - Existing audio (SFX, voice) is kept; music is mixed under it, low-passed at 4kHz
#   - Music loops or is trimmed to match video duration
#   - 0.3s fade in, 1.5s fade out (avoids hard cuts)
#   - Video stream copied (no re-encode), audio AAC 192k
#
# Examples:
#   bash add-music.sh my.mp4                              # default: tech mood
#   bash add-music.sh my.mp4 --mood=ad                    # switch mood
#   bash add-music.sh my.mp4 --mood=educational --out=final.mp4
#   bash add-music.sh my.mp4 --music=~/Downloads/song.mp3 # bring your own
#
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# ── Parse args ───────────────────────────────────────────────────────
INPUT=""
MOOD="tech"
CUSTOM_MUSIC=""
BGM_VOLUME=""
OUTPUT=""
POSITIONAL=()

for arg in "$@"; do
  case "$arg" in
    --mood=*)  MOOD="${arg#*=}" ;;
    --music=*) CUSTOM_MUSIC="${arg#*=}" ;;
    --bgm-volume=*) BGM_VOLUME="${arg#*=}" ;;
    --out=*)   OUTPUT="${arg#*=}" ;;
    --*)       echo "✗ Unknown flag: $arg" >&2; exit 1 ;;
    *)         POSITIONAL+=("$arg") ;;
  esac
done

# Legacy positional: <input> [music] [output]
INPUT="${POSITIONAL[0]}"
[ -z "$CUSTOM_MUSIC" ] && [ -n "${POSITIONAL[1]}" ] && CUSTOM_MUSIC="${POSITIONAL[1]}"
[ -z "$OUTPUT" ]       && [ -n "${POSITIONAL[2]}" ] && OUTPUT="${POSITIONAL[2]}"

if [ -z "$INPUT" ] || [ ! -f "$INPUT" ]; then
  echo "Usage: bash add-music.sh <input.mp4> [--mood=<name>] [--music=<path>] [--out=<path>]" >&2
  echo "Moods available: $(bash "$SCRIPT_DIR/get-bgm.sh" --list)" >&2
  exit 1
fi

# ── Resolve music source: --music wins, else --mood ─────────────────
if [ -n "$CUSTOM_MUSIC" ]; then
  MUSIC="$CUSTOM_MUSIC"
  SOURCE_LABEL="custom: $MUSIC"
else
  MUSIC="$(bash "$SCRIPT_DIR/get-bgm.sh" "$MOOD")"
  SOURCE_LABEL="mood: $MOOD"
fi

if [ ! -f "$MUSIC" ]; then
  echo "✗ Music not found: $MUSIC" >&2
  exit 1
fi

# ── Resolve output path ─────────────────────────────────────────────
INPUT_DIR="$(cd "$(dirname "$INPUT")" && pwd)"
INPUT_NAME="$(basename "$INPUT" .mp4)"
[ -z "$OUTPUT" ] && OUTPUT="$INPUT_DIR/$INPUT_NAME-bgm.mp4"

# ── Measure video duration, compute fade-out start ──────────────────
DURATION=$(ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "$INPUT")
if [ -z "$DURATION" ]; then
  echo "✗ Could not read video duration" >&2
  exit 1
fi
FADE_OUT_START=$(awk "BEGIN { d = $DURATION - 1.5; if (d < 0) d = 0; print d }")

HAS_AUDIO=$(ffprobe -v error -select_streams a -show_entries stream=index -of csv=p=0 "$INPUT" | head -1)
if [ -z "$BGM_VOLUME" ]; then
  [ -n "$HAS_AUDIO" ] && BGM_VOLUME="0.45" || BGM_VOLUME="1.0"
fi
BGM_CHAIN="[1:a]atrim=0:${DURATION},asetpts=PTS-STARTPTS,volume=${BGM_VOLUME},afade=t=in:st=0:d=0.3,afade=t=out:st=${FADE_OUT_START}:d=1.5"
if [ -n "$HAS_AUDIO" ]; then
  # normalize=0：不让 amix 自动压低各路音量
  FILTER="${BGM_CHAIN},lowpass=f=4000[bgm];[0:a:0]apad[orig];[orig][bgm]amix=inputs=2:duration=shortest:normalize=0[a]"
  AUDIO_LABEL="kept, music mixed under it"
else
  FILTER="${BGM_CHAIN}[a]"
  AUDIO_LABEL="none in input"
fi

echo "▸ Mixing BGM into video"
echo "  input:    $INPUT"
echo "  music:    $SOURCE_LABEL (volume $BGM_VOLUME)"
echo "  audio:    $AUDIO_LABEL"
echo "  duration: ${DURATION}s"
echo "  output:   $OUTPUT"

ffmpeg -y -loglevel error \
  -i "$INPUT" \
  -stream_loop -1 -i "$MUSIC" \
  -filter_complex "$FILTER" \
  -map 0:v:0 -map "[a]" \
  -c:v copy -c:a aac -b:a 192k -t "$DURATION" \
  "$OUTPUT"

SIZE=$(du -h "$OUTPUT" | cut -f1)
echo "✓ Done: $OUTPUT ($SIZE)"
