#!/bin/bash
# design-gate-hook.sh — 可选的 PreToolUse(Bash) hook：长片渲染前查 direction-approved.md
#
# 一般用不着装：render-video.js、render-video-seek.js、render-narration.sh 自己会查。
# 只有想把 `npx hyperframes render` 也一起拦住时，才手动把它配进 settings.json：
#   PreToolUse / matcher "Bash" / command 指向本脚本
#
# 放行条件（任一）：
#   - 合成时长 <45s 或判断不出时长
#   - 项目目录（或上两级）存在 direction-approved.md
#   - 命令里显式带 SKIP_DESIGN_GATE=1（用户明说跳过时用，可审计）
#
# 安全声明：本 hook 不会被 skill 自动安装。行为上限：对匹配的长片渲染命令 exit 2
# 阻止执行并打印原因，无网络请求、无文件写入、无删除。见仓库根 SECURITY.md。

INPUT=$(cat)
CMD=$(printf '%s' "$INPUT" | python3 -c "import json,sys;print(json.load(sys.stdin).get('tool_input',{}).get('command',''))" 2>/dev/null)
CWD=$(printf '%s' "$INPUT" | python3 -c "import json,sys;print(json.load(sys.stdin).get('cwd',''))" 2>/dev/null)

# 谈论命令的命令（echo/grep等）直接放行，防纯文本误伤（QA Bug1）
FIRST=$(echo "$CMD" | sed -E 's/^[[:space:]]*//' | cut -d' ' -f1)
case "$FIRST" in echo|printf|grep|cat|ls|head|tail|wc|sed|awk) exit 0;; esac
# 只管渲染命令（含npm run render与解说长片渲染）
echo "$CMD" | grep -qE "hyperframes(@[0-9.]+)? +render|render-video(-seek)?\.js|render-narration\.sh|npm +run +render\b" || exit 0
# 显式跳过（可审计的逃生门）
echo "$CMD" | grep -q "SKIP_DESIGN_GATE=1" && exit 0

# 定位项目目录：命令中cd的目标 > hook cwd
DIR="$CWD"
CDDIR=$(echo "$CMD" | grep -oE 'cd +"[^"]+"|cd +[^ &;]+' | head -1 | sed -E 's/^cd +//; s/"//g')
[ -n "$CDDIR" ] && [ -d "$CDDIR" ] && DIR="$CDDIR"

# 取合成时长：hyperframes项目读index.html的data-duration；render-video-seek读--duration参数
DUR=""
D_ARG=$(echo "$CMD" | grep -oE '\-\-duration=[0-9]+' | head -1 | cut -d= -f2)
[ -n "$D_ARG" ] && DUR="$D_ARG"
if [ -z "$DUR" ] && [ -f "$DIR/index.html" ]; then
  DUR=$(grep -oE 'data-duration="[0-9.]+"' "$DIR/index.html" | head -1 | grep -oE '[0-9.]+' | cut -d. -f1)
fi
# 判不出时长或短片 → 放行
[ -z "$DUR" ] && exit 0
[ "$DUR" -lt 45 ] 2>/dev/null && exit 0

# 长片：查gate文件（项目目录及上两级）
for d in "$DIR" "$DIR/.." "$DIR/../.."; do
  [ -f "$d/direction-approved.md" ] && exit 0
done

cat >&2 << EOF
这支片子 ${DUR}s，但项目目录里没有 direction-approved.md，先不渲。
长片渲完再改方向代价很大：把展示过的方向、截图路径和用户选择的原话写进这个文件，再重跑。
用户明说不用选方向：命令前加 SKIP_DESIGN_GATE=1。
EOF
exit 2
