# Stage 后端：单文件动画

交付物要双击就能打开、装不了 npm、或者是带解说的片子时用这套（`assets/animations.jsx`、`assets/narration_stage.jsx`）。其他情况用 `motion-hyperframes.md`。怎么讲、怎么动见 `motion-craft.md`，这里只讲写法和导出；解说稿和配音见 `voiceover-pipeline.md`。

## 起手

```html
<script src="vendor/react.production.min.js"></script>
<script src="vendor/react-dom.production.min.js"></script>
<script src="vendor/babel.min.js"></script>
<div id="root"></div>
<script type="text/babel">
  /* 把 assets/animations.jsx 的内容整段贴在这里 */
</script>
<script type="text/babel">
  const { Stage, Sprite, useTime, useSprite, Easing, interpolate } = window.Animations;

  function Title() {
    const { elapsed } = useSprite();             // 这个片段开始后过了几秒
    const p = interpolate(elapsed, [0, 0.6], [0, 1], Easing.expoOut);
    return <h1 style={{ position: 'absolute', left: 160, top: 420, margin: 0, fontSize: 140,
      opacity: p, transform: `translateY(${(1 - p) * 40}px)` }}>三千张截图</h1>;
  }

  ReactDOM.createRoot(document.getElementById('root')).render(
    <Stage duration={12} width={1920} height={1080} bgColor="var(--bg)">
      <Sprite start={0} end={3}><Title /></Sprite>
      <Sprite start={2.6}>{/* 不写 end 就留到片尾 */}</Sprite>
    </Stage>
  );
</script>
```

vendor 文件在 `assets/vendor/`。引擎代码要贴进页面：用 `src="animations.jsx"` 外链，双击打开时浏览器会拦掉，整页黑屏且只在控制台报错。交付前跑 `python3 "$HD/scripts/offline.py" <文件>`，把 React、字体、图片一起内联并预编译。

| 接口 | 作用 |
|---|---|
| `Stage` | 画布＋时间轴，自动缩放到窗口，带播放条。`duration`、`width`、`height`、`loop`、`bgColor` |
| `Sprite start end` | 只在这段时间里显示；相邻两段要重叠 0.3–0.5 秒，否则中间露空 |
| `useTime()` | 全局时间，秒 |
| `useSprite()` | `{ t: 0→1, elapsed: 秒, duration }`。固定时长的入场用 `elapsed`，跟着片段长度走的用 `t` |
| `interpolate(x, [a,b], [from,to], easing)` | 区间外自动停在端点 |
| `Easing` | 选哪条见 `motion-craft.md` 第 4 节 |

## 画面只由时间决定

逐帧渲染会跳着取时间，任何「记得上一刻」的写法都会穿帮：

- 状态从 `time` 算出来。不用 `setTimeout`、`setInterval`、CSS `transition` / `animation`、`element.animate()`、`Math.random()`。要随机感就用种子函数预先生成一组数。
- 动 `transform`、`opacity`、`filter`，不动 `width`、`top`、`letter-spacing`：慢速时会一格一格跳。
- 最后一个 `Sprite` 不写 `end`，也别给它做淡出，视频才会停在清晰的末帧。

成组入场和分块出字的写法：

```jsx
rows.map((r, i) => {
  const p = interpolate(time, [1 + i * 0.03, 1.4 + i * 0.03], [0, 1], Easing.expoOut);
  return <li key={r.id} style={{ opacity: p, transform: `translateY(${(1 - p) * 10}px)` }}>{r.text}</li>;
})

// AI 输出：时刻表预先算好，每帧数一数该露几块
const chunks = text.split(/(?<=[，。、；])/);
const times = chunks.reduce((a, _, i) => [...a, (a[i - 1] || 0) + [0.05, 0.11, 0.07, 0.04][i % 4]], []);
const shown = chunks.filter((_, i) => time - start >= times[i]).join('');
```

推近镜头：外面一层只管镜头，里面的元素自己动自己的，两者别抢同一个 `transform`：

```jsx
// 对准世界坐标 (cx, cy) 放大 z 倍
<div style={{ transformOrigin: '0 0', transform: `translate(${960 - cx * z}px, ${540 - cy * z}px) scale(${z})` }}>…</div>
```

## 看某一刻的画面

地址后面加 `?t=秒`，画面停在那一刻、不显示播放条，铺满视口。两个 Stage 都支持；在页面里也可以调 `window.__seek(秒)`。

```bash
mkdir -p frames@qa && python3 - "$PWD/anim.html" 0.5 2.8 5.6 7.6 11.9 <<'PY'
import sys
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    page = p.chromium.launch().new_page(viewport={'width': 1920, 'height': 1080})
    for t in sys.argv[2:]:
        page.goto(f'file://{sys.argv[1]}?t={t}')
        page.wait_for_function('window.__ready === true')
        page.screenshot(path=f'frames@qa/{t}.png')
PY
```

## 导出

```bash
node "$HD/scripts/render-video-seek.js" anim.html --duration=12 --fps=60    # Stage / NarrationStage
node "$HD/scripts/render-video.js" anim.html --duration=12                  # 手写 CSS 动画、Lottie：实时录，25fps
```

`--duration` 要等于片长，不写默认 30 秒。竖屏加 `--width=1080 --height=1920`。输出在 HTML 旁边，同名 `.mp4`。渲染时会清掉页面自带的边距，隐藏播放条和带 `.no-record` 的元素。带解说的用 `render-narration.sh`（`voiceover-pipeline.md`）。

**自己写时间轴、不用 Stage** 时，页面要配合三件事，否则片头有空白、片尾循环回开头：

```js
let last = null, t = 0;
function tick(now) {
  if (last === null) { last = now; window.__ready = true; }   // 第一帧才报就绪，起点从这里算
  t += (now - last) / 1000; last = now;
  if (t >= DURATION) t = window.__recording ? DURATION - 0.001 : 0;   // 录制时不循环
  render(t);
  requestAnimationFrame(tick);
}
window.__seek = (s) => { t = s; render(s); };
document.fonts.ready.then(() => requestAnimationFrame(tick));
```
