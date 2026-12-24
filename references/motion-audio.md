# 音效和配乐

动画默认不带声音，用户要了才读这一份。先问清要音效、配乐，还是两样都要；画面锁定之后再做，不然改一次画面声音全错位。

## 三条命令

```bash
bash "$HD/scripts/sfx-cues.sh" 成片.mp4 cues.tsv 成片-sfx.mp4                 # 音效：按时间表打点
bash "$HD/scripts/add-music.sh" 成片-sfx.mp4 --mood=tech --out=成片-final.mp4  # 配乐：垫在已有声音下面
ffprobe -v error -select_streams a -show_entries stream=codec_name 成片-final.mp4   # 确认音轨在
```

两个脚本都保留视频里原有的音轨，先音效后配乐。带解说的片子用 `mix-voiceover.sh`，它会在人声响起时自动压低配乐（`voiceover-pipeline.md`）。

`cues.tsv` 三列，用 Tab 隔开：秒数、相对 `assets/sfx/` 的路径、音量 dB：

```
0.9	keyboard/type-fast.mp3	-8
2.6	keyboard/enter.mp3	-6
7.0	ui/click.mp3	-6
21.8	impact/logo-reveal-v2.mp3	-4
```

`--mood` 可选 `tech`（产品、技术）、`tutorial`（教程）、`educational`（讲原理）、`ad`（营销），`tutorial-alt`、`educational-alt` 是变体；首次使用时下载。用自己的音乐：`--music=路径`。音量：`--bgm-volume=`，视频里已有声音时默认 0.45，单独配乐时默认 1.0。

## 音效怎么排

- **密度跟产品性格走**：专注、冷静的工具每 10 秒 0–3 个，日常办公约 4 个，发布片约 6 个，信息很密的演示最多 9 个。排完删掉三成，剩下的更有力。
- **优先给这几处**：打字、点击、视觉主角换人、标志落定。其次是卡片到位、完成反馈、大转场。悬停和装饰动作不用配。
- **对齐**：点击和落定同一帧；快速掠过提前 1–2 帧；物体落地晚 1–2 帧。±1 帧都听得出来，所以秒数从时间轴里取，别凭感觉。
- 同一时刻最多两个音；标志落定前 0.2 秒清空其他声音。
- 音色跟着画面的材质：纸张、手作用木质柔和的，屏幕、终端用短促数字感的。
- 音乐已经有很强的节拍时，把关键动作排到拍点上，音效可以是零。

配乐比音效峰值低 6–8 dB；脚本已经把垫底配乐切到 4kHz 以下，给音效让出高频。片子短于 10 秒通常不需要配乐，它还没建立起来就结束了。

## 音效清单

`assets/sfx/<目录>/<名字>.mp3`，多数 0.5–0.8 秒，更长的注明了秒数。

| 目录 | 名字 |
|---|---|
| `keyboard/` | `type` 单键、`type-fast` 连续打字 1.5s、`enter`、`space-tap`、`delete-key` |
| `ui/` | `click`、`click-soft` 次要按钮、`focus` 选中、`hover-subtle`、`tap-finger` 手机点按、`toggle-on` |
| `transition/` | `whoosh`、`whoosh-fast`、`swipe-horizontal`、`slide-in` 面板滑入、`dissolve` |
| `container/` | `card-snap` 卡片到位、`card-flip`、`stack-collapse` 堆叠合拢、`modal-open` |
| `feedback/` | `success-chime` 1s、`error-tone`、`notification-pop`、`achievement` 1.5s |
| `progress/` | `loading-tick`、`generate-start`、`complete-done` |
| `impact/` | `logo-reveal`、`logo-reveal-v2` 带尾韵 1.5s、`brand-stamp` 1s、`drop-thud` |
| `magic/` | `ai-process` 处理中 1.2s、`sparkle`、`transform` 1s |
| `terminal/` | `command-execute`、`output-appear`、`cursor-blink` |

常用组合：

- 终端：`type-fast` → `enter` → `output-appear`
- 选卡片：`click-soft` → `card-snap`
- AI 生成：`generate-start` → `ai-process` → `complete-done`，失败换 `error-tone`
- 标志：`whoosh-fast` → `logo-reveal-v2`

## 交付前听三遍

只听音效，有没有节奏；只听配乐，有没有起伏；合起来听，音效盖得住配乐吗。音效发糊多半是太密或单个太长；觉得刺耳就把两者一起降，差值不变。
