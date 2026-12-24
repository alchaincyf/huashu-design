# HyperFrames 后端：写法、校验、渲染

新动画默认用它（HeyGen 开源，Apache 2.0）：一个 HTML 加一条暂停的 GSAP 时间轴，渲染器逐帧跳到指定时刻截图，出来的画面每次都一样，60fps 是真的。讲什么、怎么动先看 `motion-craft.md`，这里只有实现。

这些情况改用 `motion-stage.md`：要交付双击就能打开的单文件、装不了 npm、给人在浏览器里玩、带解说的长片（配音时间轴和 Stage 绑在一起）。

## 开工

```bash
npx -y hyperframes init 项目名 --example blank && cd 项目名
npx hyperframes snapshot --at 1,2.8,5.6 --no-end -o frames@qa    # 看指定时刻的画面
npm run check                                                    # 审计，0 error 才渲
npm run render -- --output 草片.mp4                               # 30fps 草片
npm run render -- --fps 60 --output 成片.mp4                      # 看过再渲终版
bash "$HD/scripts/verify-video.sh" 成片.mp4 --duration=20 --fps=60 --width=1920 --height=1080
```

- `init` 会顺手把几个 HyperFrames 自己的说明型 skill 装进用户的 skill 目录。第一次用之前告诉用户一声；不想装，就照下面的样板手建 `index.html`，直接跑 `npx hyperframes check` / `render`。
- `package.json` 会锁定当前版本，做到一半不要升级。它更新很快，本文按 0.10.68 实测；命令对不上时看 `npx hyperframes docs` 和 `<命令> --help`，以它为准。
- 审计里的对比度检查按网页标准来。暗色电影感的片子，水印和装饰小字会成片报错，用 `npx hyperframes check --no-contrast`，其他几项照样要 0 error。亮底讲信息的片子别跳，那里报的多半是真问题。提示「没有声音」可以忽略，动画默认就是无声的。
- 镜头推近时，画面外的字会被审计当成越界。样板里 `#world` 上的 `data-layout-allow-overflow` 就是声明「这是故意的」；没有镜头运动的片子去掉它，让审计照常查。
- 渲染前自己确认 ≥45 秒的片子有 `direction-approved.md`，这里没有脚本替你查。

## 样板

```html
<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<style>
  @font-face { font-family: "PingFang SC"; src: local("PingFang SC"); }  /* 系统字体要声明一次；Google Fonts 直接用 */
  * { margin: 0; box-sizing: border-box; }
  html, body { width: 1920px; height: 1080px; overflow: hidden; }
  #root { position: relative; width: 100%; height: 100%; overflow: hidden; }
  .scene, #camera, #world, #hud { position: absolute; inset: 0; }
  #world { transform-origin: 0 0; }
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="20" data-width="1920" data-height="1080">
  <div id="s1" class="scene clip" data-start="0" data-duration="20" data-track-index="0">
    <div id="camera"><div id="world" data-layout-allow-overflow><!-- 画面内容 --></div></div>
    <div id="hud"><!-- 字幕、角标：不跟镜头动 --></div>
  </div>
</div>
<script>
const D = 20;                                    // 和 data-duration 一致
const tl = gsap.timeline({ paused: true, defaults: { ease: "expo.out", duration: 0.6 } });
tl.addLabel("trigger", 0).addLabel("generate", D * .15).addLabel("process", D * .3)
  .addLabel("boom", D * .7).addLabel("hold", D * .9);   // 骨架见 motion-craft.md 第 1 节

// …动画都挂在 tl 上…

window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;                 // 名字等于 data-composition-id
</script>
</body>
</html>
```

片长由 `data-duration` 决定。最后一段不写动画，画面就停住，这就是「停」的写法。

## 让每一帧都确定

预览时看着正常、渲出来才坏的问题，几乎都出在这里。画面只能由时间算出来：

| 别写 | 改成 |
|---|---|
| CSS `transition` / `@keyframes`、`element.animate()`、切 class | 时间轴上的一段 tween |
| `setTimeout`、事件触发、`Date.now()` | label 和位置参数 |
| `Math.random()` | 预先用种子函数生成一组数 |
| `repeat: -1` | 按可见时长算出次数 |
| 动 `width` / `height` / `top` / `left` / `font-size` / `letter-spacing` | `scaleX` / `scaleY` / `x` / `y`；字距逐字动 `x`。布局属性会按整像素跳，慢的时候肉眼可见 |
| `display` 切换 | `autoAlpha` |
| `tl.from()` | `tl.fromTo()`，两端都写明 |

两个只在渲染时出现的坑：

- **元素提前几秒出现**：`fromTo` 建好时就会套用起始态。起始态看得见的（火花、点击圈、闪光）加 `immediateRender: false`。
- **第一帧没初始化**：用 `onUpdate` 画的东西，在 0 秒时不会触发。注册完时间轴后手动画一次。

交付前扫一遍：`grep -nE "transition:|animation:|\.animate\(|Math\.random|Date\.now|setTimeout|classList" index.html`

## 可以抄的写法

下面都共用一个套路：普通 tween 直接动元素；复杂的用一个小对象当进度，每帧由它重算画面。

```js
// 成组入场
tl.fromTo(".row", { y: 10, autoAlpha: 0 }, { y: 0, autoAlpha: 1, duration: .4, stagger: .03 }, "process");
// 从中间往两边涌出：stagger: { each: .03, from: "center" }

// 有预备、有回弹的强调
tl.to("#card", { scale: .95, duration: .12, ease: "power1.in" }, "generate")
  .to("#card", { scale: 1.05, duration: .3 }, ">")
  .to("#card", { scale: 1, duration: .35, ease: "elastic.out(1, 0.3)" }, ">");

// 面板展开：先横后纵，内容最后出现。元素按终态尺寸布局
tl.fromTo("#panel", { scaleX: 0, scaleY: .12, transformOrigin: "left top" }, { scaleX: 1, duration: .36 }, "open")
  .to("#panel", { scaleY: 1, duration: .63 }, "open+=0.27")
  .fromTo("#panel .content", { autoAlpha: 0, y: 8 }, { autoAlpha: 1, y: 0, duration: .35 }, "open+=0.68");

// 按钮长成输入框：同一个元素，按输入框布局，起点缩成按钮大小
tl.fromTo("#search", { x: 200, scaleX: 120 / 560, scaleY: 44 / 56, transformOrigin: "left top" },
  { x: 0, scaleX: 1, scaleY: 1 }, "generate");
```

```js
// AI 输出：分块、间隔不匀
const chunks = "为你生成了三个候选方案，第一个最激进。".split(/(?<=[，。、；])/);
const gaps = [.05, .11, .07, .04]; let acc = 0;
const times = chunks.map((_, i) => acc += gaps[i % 4]);
const s = { t: 0 };
const drawStream = () => { document.querySelector("#stream").textContent = chunks.filter((_, i) => s.t >= times[i]).join(""); };
tl.to(s, { t: acc, duration: acc, ease: "none", onUpdate: drawStream }, "generate+=0.3");

// 数字滚动，带千分位
const n = { v: 0 };
const drawMetric = () => { document.querySelector("#metric").textContent = Math.round(n.v).toLocaleString(); };
tl.to(n, { v: 3000, duration: 1.2, onUpdate: drawMetric }, "process");

// 光标走弧线，手抖随接近目标收敛（要点击涟漪、悬停联动，用 assets/cursor.jsx 的算法）
const from = [1500, 900], to = [500, 400], ctrl = [700, 820], m = { p: 0 };
const drawCursor = () => {
  const p = m.p, q = 1 - p, at = i => q * q * from[i] + 2 * q * p * ctrl[i] + p * p * to[i];
  gsap.set("#cursor", { x: at(0) + Math.sin(p * 47) * 2 * q, y: at(1) + Math.sin(p * 34 + 1.3) * 2 * q });
};
tl.to(m, { p: 1, duration: 1, ease: "power1.inOut", onUpdate: drawCursor }, "trigger+=0.5");

drawStream(); drawMetric(); drawCursor();        // 补第一帧
```

```css
/* 焦点切换：变暗、降饱和、虚化一起走一个变量 */
.tile { --f: 0; filter: brightness(calc(1 - .5 * var(--f))) saturate(calc(1 - .3 * var(--f))) blur(calc(var(--f) * 5px)); }
```

```js
tl.to(".tile:not(.target)", { "--f": 1, opacity: .4, duration: .5 }, "focus")
  .to(".tile", { "--f": 0, opacity: 1, duration: .5, ease: "power2.inOut" }, "focus+=2.5");   // 用完收回来，停在半虚像坏了

// 标志收束：前一个主体坍缩，标志从同一点长出来
tl.to("#last", { scale: .1, duration: .5 }, "hold-=0.3")
  .to("#last", { autoAlpha: 0, duration: .15 }, "hold+=0.2")
  .fromTo("#logo", { scale: .1, autoAlpha: 0 }, { scale: 1, autoAlpha: 1, ease: "back.out" }, "hold+=0.05");
```

需要随机感时：

```js
function mulberry32(a) { return () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a);
  t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
const rand = mulberry32(7);
const offsets = Array.from({ length: 40 }, () => (rand() - .5) * 24);    // 建时间轴前一次生成
```

## 镜头

镜头只动 `#world`，元素动画写在 `#world` 里面的元素上，两边别抢同一个 `transform`。字幕和角标放 `#hud`，天然不动。

```js
const cam = { cx: 960, cy: 540, z: 1 }, world = document.querySelector("#world");
const drawCam = () => {      // 把世界坐标 (cx, cy) 放到画面中心，放大 z 倍
  world.style.transform = `translate(${960 - cam.cx * cam.z}px, ${540 - cam.cy * cam.z}px) scale(${cam.z})`;
};
const zoomDur = (a, b) => gsap.utils.clamp(.3, .94, .55 * Math.abs(Math.log2(b / a)));
const shot = (to, at, dur, ease = "power3.inOut") => tl.to(cam, { ...to, duration: dur, ease, onUpdate: drawCam }, at);

shot({ cx: 1240, cy: 430, z: 1.8 }, "generate", zoomDur(1, 1.8));                 // 推近
shot({ cx: 880, cy: 620 }, "process+=1.5", .7, "power3.out");   // 保持倍率平移
shot({ cx: 960, cy: 540, z: 1 }, "hold", .55);                                    // 拉回全景，之后不写动画
drawCam();
```

- 平移会露边：`#world` 四周多铺出最大平移量再加 8%，背景也要铺满。截每段平移的两个端点看四边。
- 视差：几层元素用同一个 `cam` 乘不同系数，在 `drawCam` 里一起算，别给每层单独写动画。
- 跟着元素走但字号要恒定的标注：给它 `scale(1 / cam.z)`，入场动画写在它的子元素上。

**要倾斜或环绕的 3D 镜头**，放大改用 CSS `zoom`。`scale` 是把已经画好的位图拉大，两倍以上字就糊；`zoom` 会按新尺寸重画。它是上面「别动布局属性」的唯一例外，只用在 `#world` 上：

```js
const cam3 = { cx: 960, cy: 540, z: 1, rx: 0, ry: 0, persp: 1200 };
const drawCam3 = () => {
  camera.style.perspective = `${cam3.persp * cam3.z}px`;          // #camera 上设 perspective-origin: 960px 540px
  world.style.zoom = cam3.z;
  world.style.transformOrigin = `${cam3.cx}px ${cam3.cy}px`;
  world.style.transform = `translate(${960 / cam3.z - cam3.cx}px, ${540 / cam3.z - cam3.cy}px) rotateY(${cam3.ry}deg) rotateX(${cam3.rx}deg)`;
};
```

3D 突然变平：`#camera` 到 3D 元素之间有哪一层加了 `overflow: hidden`、`filter`、`opacity`、`clip-path`。这几样只加在最里层。单主角特写的机位参考是 rotY 34° 为主、rotX 约 8°；侧着看有体积，俯着看像在看桌面。

## 其他

- **透明背景**给剪辑叠加用：`--format mov`（ProRes 4444，体积大）或 `--format webm`，页面不铺底色。
- **真 3D / 粒子**：Three.js 能用，每帧由时间推进，做法看 `npx hyperframes docs`。
- **接旧的 `render(t)` 动画**：删掉自己的计时循环，用一个代理把时间喂进去，再补第一帧。

```js
const p = { t: 0 };
tl.to(p, { t: D, duration: D, ease: "none", onUpdate: () => render(p.t) }, 0);
render(0);
```
