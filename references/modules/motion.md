# 模块 · 动画 / 视频 / 宣传片

时间轴驱动的一切走这里：HTML 动画、产品演示、宣传片、带解说的概念视频、导出 MP4/GIF。三方向硬门照走，初稿形态是方向板。

## 读什么

所有片子都读 `references/motion-craft.md`（怎么讲、怎么动、镜头、转场、分镜卡），再加一个后端文件。一支短动画读到这里就够了，别的按需加：

| 片子 | 再读 |
|---|---|
| 主角是产品界面（功能演示、商单） | `ui-demo-animation.md`：用截图运镜还是重建界面、界面怎么演 |
| 宣传片 / launch film | `launch-film-director-notes.md`：把分镜卡加厚成导演稿 |
| 带解说、讲清一个概念（≥1 分钟） | `voiceover-pipeline.md`：先写稿和配音，再按实测时长做画面 |
| 几十张同类作品要一起展示 | `gallery-wall.md` |
| 用户要音效或配乐 | `motion-audio.md` |

| 后端 | 什么时候用 | 读 |
|---|---|---|
| **HyperFrames**（默认） | 要成片视频 | `motion-hyperframes.md` |
| **Stage** | 交付双击能开的单文件、装不了 npm、带解说 | `motion-stage.md` |

## 流程

1. **方向板**：每个方向做一张 1920×1080 的 HTML，放 1–2 个关键帧的真实画面、色板、一句气质、参照作品。跑 `python3 "$HD/scripts/hd.py" drafts dir-1.html dir-2.html dir-3.html --kind deck`，看过改过再摆给用户选。三版要差在怎么讲、怎么动、用什么材料，只换颜色不算。主角是同一个产品界面时，三版是同一份素材的三种拍法。
2. **分镜卡**：选定后写，格式和灰盒关键帧见 `motion-craft.md` 第 3 节。
3. **做动画**，一镜做完就看一镜，别攒到最后。
4. **看帧**：截每镜的验收时刻，加上每次换场后的第一秒、开头和末帧，打开原图看——裁切、碰撞、空帧、发糊、字小。最伤的三处写进 `polish-log.md`，改完再截，至少两轮。

   ```bash
   npx hyperframes snapshot --at 0,1.8,3.8,7.6,19.9 --no-end -o frames@qa     # HyperFrames
   # Stage：打开 anim.html?t=3.8 就停在那一刻，批量截图命令见 motion-stage.md
   ```
5. **看连起来的样子**：先渲一条草片，每秒抽一帧拼成一张，检查节奏有没有起伏、有没有哪段一直没变化。

   ```bash
   ffmpeg -y -i 草片.mp4 -vf "fps=1,scale=384:-1,tile=5x4" -frames:v 1 总览@qa.png
   ```
6. **渲终版、校验、交付**（下节）。

选定方向之后，除非用户明说要多个完整版本，否则只做一支。要做多版时每版单独开工，互相不看对方的稿，不然会越做越像。

## 导出和校验

| 动画是怎么写的 | 命令 |
|---|---|
| HyperFrames | `npm run check` → `npm run render -- --fps 60 --output 成片.mp4` |
| Stage / NarrationStage | `node "$HD/scripts/render-video-seek.js" anim.html --duration=12 --fps=60` |
| 手写 CSS 动画、Lottie | `node "$HD/scripts/render-video.js" anim.html --duration=12`（实时录，25fps） |
| 带解说 | `bash "$HD/scripts/render-narration.sh" demo.html --timeline=_narration/timeline.json --seek` |

HyperFrames 的时间轴是暂停的，别拿 `render-video*.js` 去录，只会得到一张不动的图。

渲完都跑一次校验，再打开首帧和末帧看一眼：

```bash
bash "$HD/scripts/verify-video.sh" 成片.mp4 --duration=20 --fps=60 --width=1920 --height=1080
```

它查分辨率、时长、黑帧和音轨；没有音轨只是提示，动画默认就是无声的（带解说的照常带人声）。要 GIF、要压小、要竖屏或透明底，见 `video-export.md`。有视频理解模型的 key 时，可以再请它看一遍成片（`ai-video-review.md`）。

最后 `python3 "$HD/scripts/hd.py" finish 动画.html 成片.mp4 --kind motion --project 名`，查成片、查打磨记录、记外观账。

**≥45 秒的片子**，渲染前项目目录里要有 `direction-approved.md`。自带的渲染脚本缺了会直接停下；用户明说不用选方向，命令前加 `SKIP_DESIGN_GATE=1`。HyperFrames 渲染自己确认文件在。

**署名**：只有动画默认带一行「Created by Huashu-Design」，用户说不要就去掉；拿第三方品牌做的非官方作品，前面加「非官方出品 · 」。放右下角，11px 等宽小字，约 40% 透明度，颜色跟着底色深浅走。

## 收工自检

- [ ] 骨架是选过的，缩略图并排能看出快慢；高潮不在最后一秒
- [ ] 随手暂停三帧：一个主角、活跃元素不超过三个、能当封面
- [ ] 关键结果前有停顿；结尾停在清晰的全景末帧，没有淡出
- [ ] 每个接缝的转场都是选过的，换场处没有空白帧
- [ ] 每次运镜都答得出「替观众回答了什么」，没有连着拉出推进
- [ ] 默认缓动不是匀速；成组入场有错峰；停顿里没有残余的漂移
- [ ] 画面里没有假进度条、时间码、章节编号
- [ ] 角标、字幕在每一场底色上都看得见；没有方框字
- [ ] 素材是真的：真截图、真数据、真 logo
- [ ] 推近的画面里，字和图都没糊
- [ ] 视频校验通过，首末两帧亲眼看过
- [ ] 替用户定的事（片长、画幅、无声、文案）交付时列出来

## 起手组件

`assets/animations.jsx`（Stage）、`assets/narration_stage.jsx`（解说）、`assets/cursor.jsx`（光标：弧线、点击涟漪）、`assets/browser_window.jsx` / `macos_window.jsx` / `ios_frame.jsx` / `android_frame.jsx`（设备外壳）。
