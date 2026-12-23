#!/usr/bin/env bash
# get-bgm.sh · 取一首内置 BGM，把本地路径打印到 stdout
#
# 6 首配乐共 28MB，不随 skill 安装。第一次用到某一首时，从本仓库的 GitHub Release
# 下载到 assets/ 并核对 SHA-256；之后直接用本地文件，不再联网。
#
# Usage:
#   bash get-bgm.sh <mood>     # tech / ad / educational / educational-alt / tutorial / tutorial-alt
#   bash get-bgm.sh --list     # 列出可用 mood
#
set -e

ASSETS_DIR="$(cd "$(dirname "$0")/../assets" && pwd)"
BASE_URL="https://github.com/alchaincyf/huashu-design/releases/download/v3.5.0"
MOODS="tech ad educational educational-alt tutorial tutorial-alt"

if [ "$1" = "--list" ]; then
  echo "$MOODS"
  exit 0
fi

MOOD="$1"
FILE="$ASSETS_DIR/bgm-${MOOD}.mp3"
if [ -f "$FILE" ]; then
  echo "$FILE"
  exit 0
fi

case "$MOOD" in
  tech)            SHA=37f55c71ef0aea6312efb8c735ecbf028b06219b42cc265bddc482d7b4adc2e9 ;;
  ad)              SHA=538e4dbf911afd6c6502e8ea008e994f2f6c5219cd498dbda4053f02f0b7dd95 ;;
  educational)     SHA=f4d7fa4d6f612c92bbac39706757b331a333dc5ca125aff5f8d3c36b5903ebd3 ;;
  educational-alt) SHA=e100757b60afa69ffd6200012dcaba3d7c2c55e8f543cc25c1765ce59e795f46 ;;
  tutorial)        SHA=2a49275922e2e197109d5c9969e6832e09f4c140da1edde22aa508fcddb9a46b ;;
  tutorial-alt)    SHA=ead7cefd527b3fee1ef4c83c82b284690717c89b6aeb4ece4b91603059a7bd3c ;;
  *)
    echo "✗ 没有这个 mood: $MOOD" >&2
    echo "  可用 mood: $MOODS" >&2
    exit 1 ;;
esac

URL="$BASE_URL/bgm-${MOOD}.mp3"
TMP="$FILE.part.$$"
trap 'rm -f "$TMP"' EXIT

echo "▸ 首次使用 bgm-${MOOD}，下载中（约 5MB）: $URL" >&2
if ! curl -fsSL --retry 2 --connect-timeout 15 -o "$TMP" "$URL"; then
  echo "✗ 下载失败。可以手动下载上面的地址，存为 ${FILE}；或者改用自己的音频文件" >&2
  exit 1
fi

GOT="$( (sha256sum "$TMP" 2>/dev/null || shasum -a 256 "$TMP") | cut -d' ' -f1)"
if [ "$GOT" != "$SHA" ]; then
  echo "✗ 文件校验不一致，已丢弃: $URL" >&2
  exit 1
fi

mv "$TMP" "$FILE"
echo "$FILE"
