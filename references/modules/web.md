# 模块 · 网页 / 落地页 / 官网 / 界面原型

> 什么时候读：做能点的站点、落地页、官网、Dashboard、桌面端界面（手机 App 走 `references/app-prototype.md`）。先过 SKILL.md 的窄桥。读完这份就能开工，下面点名的其他文件遇到问题再翻。

## 做的顺序

1. **取图**：列图单，三个方向的主视觉和共用的图先到手（`references/materials.md`）。
2. **三方向**：每版 1 个完整 HTML，从首屏做到页尾（`references/directions.md`）。
3. **选定后写逐屏稿** `screens.md`（下一节），再动代码。
4. **一口气做成完整页**，中途不停：替用户定的事写成假设，交付时列出来。
5. **看图打磨**，桌面和手机都逐屏看：`python3 "$HD/scripts/polish.py" shot <文件> --mobile`，看什么见 `references/polish-loop.md`。
6. **逐个点一遍交互，收工**：`python3 "$HD/scripts/hd.py" finish <文件> --kind web --project 名`。

## 首屏：题材世界里最有特点的东西

首屏决定后面有没有人看。拿这个题材里最有特点的东西开场，形式选最合适的那种：一句话、一张图、一段动画、一个能玩的演示、一个交互瞬间。
「大数字＋小标签＋一排辅助数据＋渐变点缀」和「大 hero＋三栏特性＋评价＋CTA」是默认答案，真的最合适才用。

## 逐屏稿：往下每一屏都要被设计过

落地页最常见的失败是首屏有设计，往下全是「小标题＋三张一样的卡片」。治它的办法是写代码之前先写一张表。以海边的潜水店为例：

| 屏 | 讲哪条内容 | 用什么形式 | 画面（对应图单） | 怎么动 |
|---|---|---|---|---|
| 1 | 一句话定位 | 满版大图 | 从水下往上看的船底和光 | 光柱和气泡的循环视频，字压在暗处 |
| 2 | 第一次下水的四十分钟怎么过 | 时间轴，往下滚就是往下潜 | 同一片海在 0、5、12 米的样子 | 画面钉住，越滚越深，水色跟着变 |
| 3 | 会看到什么 | 图鉴 | 本地常见的六种鱼，真图抠出来按真实比例排 | 指到哪条，哪条游近 |
| 4 | 几月来最好 | 数据叠在照片上 | 同一个码头，冬天和夏天各一张 | 拨月份，水温变，照片跟着换 |
| 5 | 教练是谁 | 窄栏长段＋一张照片 | 他在船边检查气瓶，手和那块磨花了的潜水电脑表 | 静 |
| 6 | 价目和报名 | 细线表格，一个动作收尾 | 收工时晾在栏杆上的一排潜水服 | 静 |

三条就够：用户给的每一条内容都落在某一屏上；**相邻两屏不用同一种形式**；「画面」那一格写得出具体的东西——写不出来，这一屏就还没设计。
形式一时想不出，`references/steady-track.md` 第 3 节有一张十二种的菜单。

**产品要看得见。** 介绍 App、工具、硬件的页面，页面上得有这个产品本身：有截图用截图，没有就按用户给的真实内容把界面画出来（手机用 `assets/ios_frame.jsx`，桌面软件用 `assets/macos_window.jsx`）。
产品的核心机制能做成可以玩的小演示时（拨一下海拔看天气怎么变、拖一下滑块看价格），它往往就是全页最好的那一屏。

## 怎么动：动的是画面，不是文字框

先问「这件事静着讲，哪里讲不明白？」，答案就是该动的地方。好的产品页翻来覆去就用这几种：

| 做法 | 讲得明白什么 | 要什么素材 |
|---|---|---|
| **滚到才播一遍** | 一个动作、一次变化：合上、拆开、倒进去 | 3 到 8 秒的短片，停在最后一帧，那一帧要能当海报看 |
| **钉住讲一件事** | 过程、内部结构、时间变化 | 同一机位的几种状态，段落做成 2 到 2.5 屏高，字随进度换，画面不离开 |
| **拨一下换一个样** | 颜色、季节、修之前和修之后 | 同一构图的两到四张图，滑块或按钮切换 |
| **从局部拉到全景** | 先看清材质，再看见它在哪 | 一张够大的图，从放大三倍缩回满版 |
| **画面和字错开走** | 有前有后的空间感 | 抠出来的前景层，位移差别小一点，一二十像素就够 |

一页挑一两种做透，胜过五种各来一点。只动 `transform` 和 `opacity`，画面本身的变化交给视频和换图。前两种的骨架：

```html
<video class="once" muted playsinline preload="metadata" poster="heel-0.jpg" src="heel.mp4"></video>
<section class="pin" style="height:240vh"><div class="stage"><!-- 几张同机位的图叠在一起 --></div></section>
<style>.stage{position:sticky;top:0;height:100vh;overflow:hidden}.stage img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}</style>
<script>
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const io = new IntersectionObserver(es => es.forEach(e => e.isIntersecting && (e.target.play(), io.unobserve(e.target))), {threshold: .6});
if (!calm) document.querySelectorAll('video.once').forEach(v => io.observe(v));
const pins = [...document.querySelectorAll('.pin')];
function tick() { for (const p of pins) {
  const r = p.getBoundingClientRect(), t = Math.min(1, Math.max(0, -r.top / (r.height - innerHeight)));   // 这一段走了几成
  const im = [...p.querySelectorAll('.stage img')], at = t * (im.length - 1);
  im.forEach((x, k) => x.style.opacity = k ? Math.min(1, Math.max(0, at - k + 1)) : 1);
} }
addEventListener('scroll', () => requestAnimationFrame(tick), {passive: true}); tick();
</script>
```

## 从 App 借来的七个问题

好的 App 被小屏逼出来的做法，搬到网页上正好治落地页的病。挑用得上的问：

1. 首屏是产品正在工作的样子，还是一块介绍产品的版面？
2. 这一屏是不是塞了两件事？手机上放不下，网页放得下，所以更要问。
3. 全站有没有一个签名交互，只有这个产品才有的那一下？一个就够。
4. 定价、流程、路线、对比，这份数据在现实里是什么形状？先想形状再想表格。
5. 彩色在全站是不是只干一件事（状态、类别，或「该点这里」）？
6. 空状态、加载、成功、出错画了吗？原型常常只有理想状态。
7. 缩成 150×150 的小组件还讲得通的那一块是什么？它多半就该在首屏。

往下怎么排拿不准，可以借 App Store 宣传图的分镜：定位、核心界面、差异点、功能、细节、多端、背书、收尾（`references/modules/appstore.md`「先写分镜」）。

## 错了就算没做完的

- 可点的元素 ≥44×44px，移动端正文 16px（再小 iOS 会自动放大输入框）。其余字号和对比度下限见 SKILL.md，`--kind web` 已内置。
- 1440 和 390 两个宽度都像被设计过，不只是没坏。
- 导航、tab、展开、表单状态真能点，控制台零报错。
- 数据、评价、合作 logo 墙没有就不放，或写明待补。
- 至少一处画面会动，而且动得有道理；每个区块都 fade-up 不算。尊重 `prefers-reduced-motion`。
- 多数屏有真的画面（照片、生成图、视频、产品界面），不是只有首屏一张。`hd.py` 会数。

## 起手组件

`assets/browser_window.jsx`（浏览器窗口外壳）、`assets/macos_window.jsx`（桌面 App 外壳）、`assets/design_canvas.jsx`（多个静态变体并排）。
用 React＋Babel 之前先看 `references/react-setup.md` 的三条技术红线，踩了就是白屏。

## 遇到时再翻

| 情况 | 读 |
|---|---|
| 要挑字体配对、排中文长文 | `references/typography.md` |
| 用户有代码库或 design system | `references/design-context.md` |
| 用户要自己调颜色、切版本 | `references/tweaks-system.md` |
| 白屏、交互要写脚本测 | `references/verification.md` |
