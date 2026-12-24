# 解说驱动的动画

先有解说稿和配音，再按实测时长做画面。适合 1–20 分钟的概念解说、教程、科普。1 分钟以内的短片一般不需要：做完无声动画再单独配一段音就行。

每一帧怎么动看 `motion-craft.md`，写法和取帧看 `motion-stage.md`，这里只管解说和画面怎么对上。

## 画面怎么跟着解说走

最常见的失败是**做成带配音的 PPT**：每段一套新布局，元素统一上浮，换段时整页淡切。解说是连续的，画面也得是连续的：

- **选一两个主角从头演到尾。** 讲「md 和 html」，就让这两个词一直在屏幕上：对峙、一个变大一个退到角落、反过来、中间出现「≠」、落到最终位置。每段是它们的一次状态变化，不是换一屏。
- **段落边界只在稿子里，不在画面上。** 上一段的主体变形、移位进入下一段。
- **`<Scene>` 只管这一段的辅助元素**（数据、引用）。它们错峰进来，退场和下一段重叠，不要一刀切。
- **关键句之前停 0.3–0.5 秒**，让观众先看见，再触发 `cue`。
- **别出现连续 3 秒以上什么都没变的画面。** 解法是让主角或内容往前推进一步，不是给所有东西加呼吸缩放。留给阅读的停顿、关键结果前和收尾的静止是设计出来的，保留。

开工前答得出这三个问题再写代码：主角是什么，它在每一段是什么状态，段与段之间怎么变过去。

**最小骨架**（主角直接放在 `<NarrationStage>` 下面，不进 `<Scene>`）：

```jsx
// ── Step 1: 定义 hero 在每个 scene 的目标状态（位置/大小/不透明度）──
const HERO_KEYS = {
  opening:    { md: { x: 50, y: 35, scale: 1.0, opacity: 1 }, html: { x: 50, y: 65, scale: 1.0, opacity: 1 } },
  'md-side':  { md: { x: 78, y: 50, scale: 1.6, opacity: 1 }, html: { x: 92, y: 8,  scale: 0.25, opacity: 0.4 } },
  'html-side':{ md: { x: 8,  y: 8,  scale: 0.25, opacity: 0.4 }, html: { x: 22, y: 50, scale: 1.6, opacity: 1 } },
  // ... 每段一个 entry，连贯的运动从前一段的 final → 本段的 from
};

// ── Step 2: easing + lerp 工具 ──
const expoOut = t => t === 1 ? 1 : 1 - Math.pow(2, -10 * t);
const lerp = (a, b, t) => a + (b - a) * t;
const lerpPos = (from, to, t) => ({
  x: lerp(from.x, to.x, t), y: lerp(from.y, to.y, t),
  scale: lerp(from.scale, to.scale, t),
  opacity: lerp(from.opacity ?? 1, to.opacity ?? 1, t),
});

// ── Step 3: HeroAnchor 组件 —— 直接挂在 <NarrationStage> 子级，不放进 <Scene> ──
const HeroAnchor = () => {
  const { time, scene, timeline } = useNarration();
  if (!scene) return null;
  const idx = timeline.scenes.findIndex(s => s.id === scene.id);
  const prevId = idx > 0 ? timeline.scenes[idx - 1].id : scene.id;
  const from = HERO_KEYS[prevId];
  const to   = HERO_KEYS[scene.id];

  // 段内前 ~45% 时间用于从 prev 状态 morph 到本段状态，剩余 hold
  const transitionDur = Math.min(2.0, scene.duration * 0.45);
  const t = expoOut(Math.min(1, (time - scene.start) / transitionDur));
  const md   = lerpPos(from.md,   to.md,   t);
  const html = lerpPos(from.html, to.html, t);

  const renderHero = (label, pos, color) => (
    <div style={{
      position: 'absolute', left: `${pos.x}%`, top: `${pos.y}%`,
      transform: `translate(-50%, -50%) scale(${pos.scale})`,
      opacity: pos.opacity, color, fontSize: 360, fontWeight: 800,
      lineHeight: 1, willChange: 'transform, opacity', pointerEvents: 'none',
    }}>{label}</div>
  );
  return <>
    {renderHero('md',   md,   'var(--a)')}
    {renderHero('html', html, 'var(--b)')}
  </>;
};

// ── Step 4: 主组件 —— hero 在 NarrationStage 子级，scene 内辅助元素另外管 ──
const App = () => (
  <NarrationStage timeline={TIMELINE} audioSrc="_narration/voiceover.mp3" width={1920} height={1080}>
    <HeroAnchor />  {/* ← 跨 scene 持续存在，整片视觉骨架 */}
    {/* scene 内辅助元素用 useSceneFade 控制软淡入淡出，不要硬切 */}
    <MdSideAux />
    <HtmlSideAux />
    {/* ... */}
  </NarrationStage>
);
```

**完整可运行参考**：`demos/md-html-narration/md-html-demo.html`（3 分 21 秒，7 段，21 cue，已实战验证）

另一个完整示例：`demos/voiceover-demo/`（`script.md` 解说稿 + `什么是token.html`，含 [[cue:…]] 标记与 gap 设置）。

## 工作流（高层）

```
                ┌──────────────────────────┐
                │  解说稿 .md（## scene + │
                │  [[cue:xx]] 标关键句）   │
                └──────────────┬───────────┘
                               │
                  narrate-pipeline.mjs
                               │
                               ▼
            ┌──────────────────────────────┐
            │ voiceover.mp3 (拼接的整段)  │
            │ timeline.json (实测时长)    │
            └──────────────┬───────────────┘
                           │
              ┌────────────┴────────────┐
              ▼                         ▼
    ┌─────────────────┐      ┌──────────────────┐
    │ HTML 动画       │      │ 录制 MP4 + 混音  │
    │ (NarrationStage)│      │ render-narration │
    │ 实播带 audio 同步│      │ → 最终发布 MP4   │
    └─────────────────┘      └──────────────────┘
       交付形态 1                交付形态 2
```

## 解说稿格式

放在项目目录下任意位置，文件名建议 `script.md`：

```markdown
---
title: 什么是 LLM
voice: zh_female_xiaohe_uranus_bigtts   # 可选，覆盖 .env 默认音色
speed: 1.0           # 可选，0.5-2.0
gap: 0.4             # 段间静音秒数，默认 0.3
---

## intro
大家好，今天我们 5 分钟讲清楚 LLM 是什么。

## what-is
LLM 全称 Large Language Model，[[cue:bigmodel]]它是一个有几千亿参数的神经网络。
本质是一个文字接龙的预测器。

## demo
比如你输入「今天天气」，[[cue:input]]模型会预测下一个字最可能是什么。
[[cue:predict]]也许是「真好」，也许是「不错」。
```

**规则**：
- 段标题 `## scene-id` 是英文/数字 + 连字符（如 `## what-is`、`## scene-1`）
- `[[cue:xx]]` 标在**关键句中间**——脚本运行时会在该位置切割文本，cue 之后那一刻就是画面的触发点
- cue id 在动画 HTML 里用 `<Cue id="xx">` 监听
- 写解说时**关注节奏 + 短句**，长句 TTS 出来会平淡

## timeline.json schema

```ts
{
  title: string,
  voice: string | null,
  speed: number,
  gap: number,
  totalDuration: number,        // 整段 voiceover.mp3 的实测秒数
  voiceover: 'voiceover.mp3',   // 相对 timeline.json 的路径
  scenes: [
    {
      id: string,
      start: number,            // 该段在整段音频里的开始时间
      end: number,
      duration: number,
      audio: 'audio/<id>.mp3',  // 该段单独音频（合并前的子段已 concat）
      text: string,             // 已剥离 [[cue:xx]] 标记的整段文本
      // chunks 是字幕显示的源——每个 chunk 是被 cue 切开的子段，含 TTS 实测时间窗
      chunks: [
        {
          text: string,            // 子段文本
          start: number,           // 段内相对时间
          end: number,
          absoluteStart: number,   // 整轨绝对时间（对齐 voiceover.mp3）
          absoluteEnd: number,
          // words: 字级时间戳（TTS enable_subtitle 实测返回，默认带；--no-timestamps 关闭）
          // 注意 text 是 TN 后文本（"2025"→"二零二五"），标点附在前一个字上
          words: [
            { text: string, start: number, end: number, absoluteStart: number, absoluteEnd: number }
          ],
        }
      ],
      cues: [
        {
          id: string,
          offset: number,       // 段内相对时间
          absoluteTime: number, // 整段时间轴上的绝对时间
        }
      ]
    }
  ]
}
```

`absoluteTime` 和 `absoluteStart/End` 都是**真实测出来的**——pipeline 把段内文本按 cue 切成子段分别 TTS，时间 = 累加前面子段的实测时长。**不是按字符数线性估算的近似值**。

## 字幕（Subtitles）

> **字幕是默认带的**——长解说视频没字幕，留存率会显著下降。NarrationStage 提供 `<Subtitles />` 开箱即用。

### 用法（一行）

```jsx
const { NarrationStage, Subtitles } = NarrationStageLib;
<NarrationStage timeline={TIMELINE} audioSrc="...">
  {/* 你的 hero / scene 内容 */}
  <Subtitles />  {/* ← 自动从 timeline.scenes[].chunks 取活动文本 */}
</NarrationStage>
```

### 视觉规则（B 站风 · 反 PowerPoint）

| 项 | 规则 | 反例 |
|---|---|---|
| 背景 | **无背景**（不要黑色横条不要 backdrop-blur）| 半透明黑底 + blur = 字幕条压住画面 = PPT 感 |
| 字色 | **浅底用深墨 `#1a1a1a` + 白光晕**；深底用白字 + 黑光晕 | 浅底白字+黑描边 = 字糊 |
| 字号 | 32px（1080p 视频）| <24px 看不清，>40px 抢主视觉 |
| 字体 | `PingFang SC` / `Noto Sans SC`（无衬线，B 站标准）| 衬线字体 = 像电影字幕 |
| 位置 | bottom: 90px（不贴边）| 贴底边显得廉价 |
| 单行长度 | **≤ 12-13 字**（中英混合时英文按 0.5 字算）| >15 字一行手机端读不完 |
| 切句规则 | **绝不跨句号截断**：先按 `。！？` 切句，每句再按 `，、；：` 合并到 ≤maxLen | 按字数硬切，把「这是好的」切成「这是好」+「的」 |

`<Subtitles />` 默认按以上规则跑，不需要传 props。深底场景：`<Subtitles color="#fff" haloColor="rgba(0,0,0,0.85)" />`。

### 卡拉OK模式（字级高亮）

```jsx
<Subtitles karaoke />                          {/* 读到哪个字哪个字变品牌橙 #e8590c */}
<Subtitles karaoke karaokeColor="#0a84ff" />   {/* 自定义高亮色 */}
```

- 依赖 timeline chunks 里的 `words` 字级时间戳（narrate-pipeline.mjs 默认输出；豆包 TTS v3 `enable_subtitle`，需 2.0 资源，仅中英文）
- 整行显示、逐字变色，行切分复用 ≤maxLen + 不跨句号规则（由 words 拼行，与发音严格对齐）
- chunk 没有 words 时自动回落普通 chunk 模式，调用方无需判断

### 切句算法（已在 narration_stage.jsx 内置）

```js
splitChunkToLines(text, maxLen = 13)
// 1. 强标点切句（。！？\n）
// 2. 每句 ≤ maxLen 直接保留
// 3. 否则按弱标点（，、；：）切片，合并到 ≤ maxLen
// 4. 兜底硬切（罕见）
// 中英混合：英文/数字按 0.5 字算视觉宽度
```

如果 chunk 切完后某行明显太长或太短，**改解说稿里 cue 位置**（cue 把段切得更细），不要在前端调切句逻辑。

## NarrationStage API

```jsx
import 'assets/narration_stage.jsx';
const { NarrationStage, Scene, Cue, useNarration } = NarrationStageLib;

<NarrationStage
  timeline={TIMELINE}                  // timeline.json 内容
  audioSrc="_narration/voiceover.mp3"  // 相对当前 HTML 的路径
  width={1920} height={1080}
  background="var(--bg)"
  controls={true}                      // 实播时显示底部播放条
>
  {/* hero element：跨 scene 持续存在 —— 直接放在 NarrationStage 子级 */}
  <HeroAnchor />

  {/* scene 内辅助元素：只在该段出现 */}
  <Scene id="intro">
    <Cue id="bigmodel">{(triggered, progress) => (
      <SomeElement style={{ opacity: progress }} />
    )}</Cue>
  </Scene>
</NarrationStage>
```

**Hooks**：
- `useNarration()` 返回 `{ time, scene, sceneTime, isCueTriggered, cueProgress }`
- 在自定义组件里直接读，不需要传 props

**Scene 组件**：
- 默认只在 `scene.id === id` 时挂载
- 加 `keepMounted` 持续挂载（跨 scene 动画连续时用）

**Cue 组件**：
- children 必须是 `(triggered, progress) => ReactNode`
- progress 是 cue 触发后 0→1 的渐进值（默认 0.6s ramp）

## 时间源（双轨）

NarrationStage 自动检测 `window.__recording`：
- **实播模式**（默认）：跟随 audio 元素的 currentTime，用户暂停/拖动 seek 都能同步
- **录视频模式**（render-video.js 设置 `window.__recording = true`）：rAF wall-clock 自驱动从 0 开始，暴露 `window.__seek(t)` 给 render-video.js 复位

## 脚本

| 脚本 | 输入 | 输出 |
|---|---|---|
| `scripts/cloud/tts-doubao.mjs` | 单段文本 | 单个 mp3 + 实测时长 |
| `scripts/narrate-pipeline.mjs` | 解说稿 .md | voiceover.mp3 + timeline.json |
| `scripts/mix-voiceover.sh` | 视频 + voiceover.mp3 [+ BGM] | 带音频的 MP4 |
| `scripts/render-narration.sh` | 解说 HTML + timeline.json | 最终 MP4（录制 + 混音一条龙）|

## .env 配置

> ⚠️ TTS 是可选云能力：解说稿文本会发送到豆包 TTS 官方接口（openspeech.bytedance.com），
> 使用你自己的 key。脚本首次调用需 `--yes` 或 `HUASHU_CLOUD_OK=1` 显式确认，
> endpoint 强制校验字节官方域名白名单。数据流向声明见仓库根 `SECURITY.md`。

skill 根目录下 `.env`（已 gitignore）：

```
DOUBAO_TTS_API_KEY=<your_api_key>
DOUBAO_TTS_VOICE_ID=zh_female_xiaohe_uranus_bigtts
DOUBAO_TTS_ENDPOINT=https://openspeech.bytedance.com/api/v3/tts/unidirectional
```

也可使用控制台的 App ID + Access Token 鉴权：

```
DOUBAO_APP_ID=<your_app_id>
DOUBAO_ACCESS_KEY=<your_access_token>
DOUBAO_TTS_VOICE_ID=zh_female_xiaohe_uranus_bigtts
```

`DOUBAO_TTS_RESOURCE_ID` 默认按音色自动推断：`S_` 克隆音色使用 `seed-icl-2.0`，`uranus` 官方音色使用 `seed-tts-2.0`，其他官方音色使用 `seed-tts-1.0`。

## 标准工作流（10 步）

1. **写解说稿**：解说稿是源代码。先把整段口播写完整，标段标题 `## scene-id`，关键句前加 `[[cue:xx]]`
2. **跑 narrate-pipeline**：`node "$HD/scripts/narrate-pipeline.mjs" --script script.md --out-dir _narration --yes`（`--yes`=确认文本发送豆包TTS）
3. **听整段 voiceover.mp3**：节奏不对回去改稿。**这一步决定整片质量上限**
4. **先定主角**：答得出上面三个问题再往下走
5. **写动画 HTML**
6. **实播预览**：浏览器打开 HTML，点 ▶ Play，听画面+解说同步
7. **看帧**：每段开头、每个 cue 触发后各截一张（`demo.html?t=秒`），再从头看一遍；像「画面跟着声音在切换」就回到第 4 步
8. **录视频**：`bash "$HD/scripts/render-narration.sh" demo.html --timeline=_narration/timeline.json --seek`（逐帧渲染＋混入人声；≥45 秒要先有 `direction-approved.md`）
9. **配乐**（用户要了再加）：在 render-narration 加 `--bgm-mood=educational`（或 tech / tutorial 等）
10. **交付**：浏览器 HTML（实时演示用）+ 最终 MP4（发布用）

## 异常处理

| 问题 | 解决 |
|---|---|
| TTS API 报错 | 检查 .env 里 `DOUBAO_TTS_API_KEY`，或 `DOUBAO_APP_ID` + `DOUBAO_ACCESS_KEY` 是否正确 |
| 某段音频明显比脚本长/短 | 该段文本里有奇怪标点或 emoji，TTS 解析异常 → 改稿 |
| cue absoluteTime 不准 | 段内子段拼接时 ffmpeg 有问题 → 检查 mp3 编码一致性 |
| 录视频结果有黑屏 | render-video.js 没拿到 `window.__ready` 信号 → 检查 NarrationStage 是否正常挂载 |
| 录视频画面卡顿 | 动画里有重 layout（大量 box-shadow / blur）→ 简化或预合成 |
| 实播音画不同步 | audio 元素加载延迟 → 加 `preload="auto"` 或本地预加载 |

## 何时不用这套 pipeline

- **<60s 短动画**：直接做无声动画 + 后期配音（add-music.sh + 一段单独 TTS）即可，不需要 timeline 驱动
- **纯 BGM 视频**：用 `add-music.sh` 加预设 BGM
- **真人录音替换 TTS**：把 `voiceover.mp3` 替换成真人录音，timeline 自己手写或用 ffprobe 测段时长 + 工具脚本生成 → 流程其余部分通用

