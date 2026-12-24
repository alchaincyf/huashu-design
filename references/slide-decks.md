# HTML deck 外壳手册

选路、做的顺序、版式和数据页怎么想，都在 `references/modules/deck.md`。这里只讲两个外壳怎么用、哪里会坏。

默认用 `assets/deck_index.html`：一页一个 HTML，互相隔离，单页能单独打开、单独截图、分给几个 agent 同时做。`assets/deck_stage.js` 把所有页放在一个文件里，只在必须跨页共享 JS 状态时用（比如一个面板同时控制所有页），跟页数无关：放在一起以后，一页的 CSS 会盖掉另一页。

## 多文件：deck_index.html

```
我的deck/
├── index.html          从 assets/deck_index.html 复制，只改 MANIFEST
├── shared/tokens.css   真正跨页共用的东西
├── slides/01-封面.html  文件名决定导出 PDF / PPTX 的顺序，编号补零
└── assets/             图片、字体
```

### 单页骨架

```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>03 三个街区差五倍</title>
<link rel="stylesheet" href="../shared/tokens.css">
<style>/* 这一页自己的样式，随便起类名，不会影响别的页 */</style>
</head>
<body>
  <!-- body 就是 1920×1080 的画布，直接在上面排 -->
</body>
</html>
```

- `<body>` 就是画布，不用再包一层整页的 `<section>`。截图、出 PDF、转 PPTX 都按 body 量。
- 尺寸用 px，不用 vw / vh / %。缩放由外壳统一做，单页里再用相对单位就会叠两次。
- 页眉页脚只放章节名或品牌，不放页码。

`shared/tokens.css` 只放三样：颜色、字号、间距的变量；`body { width: 1920px; height: 1080px; overflow: hidden; margin: 0 }`；每页完全相同的页眉页脚。单页的布局类不放进来，放进来就又变回互相影响的单文件了。

中文字体用本机字体栈，或把子集字体放进 `assets/`。依赖在线字体的 deck 到了没网的会场会整份换脸。

### 外壳

改 `index.html` 里的一处：

```js
window.DECK_MANIFEST = [
  { file: "slides/01-封面.html", label: "封面" },
  { file: "slides/02-结论.html", label: "先扩到 18 个" },
];
```

打开先是概览墙，点任意一页进入演示。键盘翻页、等比缩放加黑边、统一页码、刷新后停在原页、`#5` 直达第 5 页、按 P 打印，都已经做好，不要重写。页码从 1 数，用户说「第 5 页」就是第 5 个文件。

- **概览**默认是网格，直接显示真实页面。还有一个会慢慢漂移的画廊模式，适合开场时挂在大屏上：先跑 `gen_deck_thumbs.mjs` 出缩略图、给每项加 `thumb`，再设 `window.DECK_OVERVIEW = 'gallery'`。缺一张缩略图就自动退回网格。
- **演讲备注**：在 `<head>` 里加下面这段，第 N 项对应第 N 页，演示时按 N 显示或收起，顺带提示下一页是什么。备注会出现在正在演示的那块屏幕上，投屏时用来排练；现场要「观众看不到」的备注，交原生 PPTX。

```html
<script type="application/json" id="speaker-notes">["第 1 页要说的话", "第 2 页要说的话"]</script>
```

备注写真要讲出口的话，不写提纲：口语、短句，标出要停的地方。一页一分钟大约 200 到 250 字。

### 看图和导出

```bash
python3 "$HD/scripts/polish.py" shot index.html                          # 按 MANIFEST 逐页截 1920×1080 ＋接触表
node "$HD/scripts/export_deck_pdf.mjs" --slides slides --out deck.pdf      # 矢量 PDF，文字可搜
python3 "$HD/scripts/pptx_from_rendered.py" --slides slides -o deck.pptx   # 要能改的时候
```

`node` 脚本报 `Cannot find package`，是 skill 目录里还没装依赖，装一次就好：`npm install --omit=dev --prefix "$HD"`。不要把脚本复制进项目再装，下次还得再装一遍。

## 单文件：deck_stage.js

```html
<deck-stage>                          <!-- 竖版：<deck-stage width="1080" height="1920"> -->
  <section data-screen-label="01 封面"><div class="page">…</div></section>
  <section data-screen-label="02 结论"><div class="page">…</div></section>
</deck-stage>
<script src="deck_stage.js"></script>  <!-- 放在 </deck-stage> 之后，要交付就内联进来 -->
```

- **script 放在 `</deck-stage>` 之后。** 放进 `<head>` 又没加 defer，它启动时页面还没解析完，页码会显示「1 / 0」。
- **`<section>` 直接挂在 `<deck-stage>` 下，自己不写 `display`。** 外壳靠 display 控制哪一页可见，你写的 `section { display: flex }` 或 `.cover { display: grid }` 优先级更高，结果是所有页叠在一起。flex / grid 写在里面那层 `.page` 上。

```css
deck-stage > section { padding: 0; overflow: hidden; }
.page { width: 100%; height: 100%; padding: 100px 120px; display: flex; flex-direction: column; }
```

- 直达第 5 页是 `#slide-5`。备注同样写 `speaker-notes`，但这个外壳只把它发给外层窗口，自己不显示；要看得见的备注就用 deck_index。
- 出 PDF 用 `node "$HD/scripts/export_deck_stage_pdf.mjs" --html deck.html --out deck.pdf`。浏览器自己打印只会有当前那一页。
- 体检只能查到当前显示的那一页，这也是默认用多文件的原因之一。

## 常见问题

| 现象 | 原因和办法 |
|---|---|
| 某页白屏 | MANIFEST 的 `file` 要相对 `index.html` 写；直接打开那个单页文件看是不是它自己坏了 |
| 截图或 PDF 里 emoji 变方框 | 无头浏览器不一定带彩色 emoji 字体。改用文字或自己画的图形 |
| 截图是系统默认字体 | 在线字体没下完。换成本地字体文件 |
| 换台电脑字的位置不一样 | 对方没有那个字体。把字体子集放进项目，或以 PDF 为准 |
| 打印出来多一页空白 | 单页内容高过 1080px。`polish.py shot` 会报出是哪一页、高了多少 |
| 改完没变化 | iframe 有缓存，强刷一次（Cmd / Ctrl + Shift + R） |
