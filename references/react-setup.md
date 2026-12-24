# React + Babel 起手

用 HTML＋React 做可交互原型时读。只写和平时不一样、会出事故的地方。

## 起手模板：一个文件，双击就能开

组件、数据、样式全写进同一个 `<script type="text/babel">`。`file://` 下浏览器会拦掉外部 JS，写成 `<script src="components.jsx">` 的页面双击打开是白屏。

```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>项目名</title>
  <script src="https://unpkg.com/react@18.3.1/umd/react.development.js" integrity="sha384-hD6/rw4ppMLGNu3tX5cjIb+uRZ7UkRJ6BPkLpg4hAu/6onKUg4lLsHAs9EBPT82L" crossorigin="anonymous"></script>
  <script src="https://unpkg.com/react-dom@18.3.1/umd/react-dom.development.js" integrity="sha384-u6aeetuaXnQ38mYT8rp6sbXaQe3NL9t+IBXmnYxwkUI2Hw4bsp2Wvmx4yRQF1uAm" crossorigin="anonymous"></script>
  <script src="https://unpkg.com/@babel/standalone@7.29.0/babel.min.js" integrity="sha384-m08KidiNqLdpJqLq95G/LEi8Qvjl/xUYll3QILypMoQ65QorJ9Lvtp2RXYGBFj1y" crossorigin="anonymous"></script>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    /* 颜色、字体来自这个方向自己的方向卡，这里不给默认值 */
  </style>
</head>
<body>
  <div id="root"></div>
  <script type="text/babel">
    const { useState } = React;

    // assets/ 里要用的组件（ios_frame.jsx、showboard.jsx……）整段贴在这里

    function App() {
      return <main>…</main>;
    }

    ReactDOM.createRoot(document.getElementById('root')).render(<App />);
  </script>
</body>
</html>
```

三个 script 标签照抄：版本和 `integrity` 是配套的，改版本号哈希就对不上，脚本会被浏览器拒绝加载。截图、体检、离线这些脚本认得它们，会自动换成 skill 自带的本地副本，断网也能跑。

本地图片用相对路径，和 html 放在一起交；只想交一个文件，收工时用 `offline.py --inline-local` 嵌进去，不用手工转 base64。

## 会出事故的三处

- **样式对象别叫 `styles`。** 贴进来的组件多了会重名，后一个盖掉前一个，页面整片错乱。用 `terminalStyles`、`sidebarStyles` 这种带前缀的名字，或直接写 inline style。
- **每个 `<script type="text/babel">` 各编各的，互相看不见对方的变量。** 拆成两段以上时，在每段末尾写 `Object.assign(window, { Terminal, Line })`。也不要写 `type="module"`，和 Babel 冲突。
- **不用 `scrollIntoView`。** 它会把外层页面一起推走，展示板和嵌入的预览会错位。滚容器自己：`box.scrollTo({ top: el.offsetTop - 80, behavior: 'smooth' })`。

## 什么时候拆文件

超过一千行难维护时，拆成 `components.jsx`、`data.js`，在项目目录起 `python3 -m http.server` 用 `http://localhost:8000` 看；几个 subagent 各写一屏时，每屏一个自己能打开的 html，再用 iframe 聚合。拆了 jsx 的页面，看图和体检前先跑 `python3 "$HD/scripts/offline.py" index.html`，它会把外部 jsx 合成一个能双击打开的 `.offline.html`，对着这份跑。

## 原型里要出现 AI 回答

默认写一份 mock：先想好（或当场生成）几段像样的回答写进数据，加 600–900ms 延迟和打字效果，演示稳定、也不用 key。用户明确要真调时，让他在页面里填自己的 key，只在本地用；key 不写进代码，填了 key 的页面不部署、不截图外传。

## 交付前

收工命令 `hd.py finish` 会生成 `<文件名>.offline.html`：JSX 预编译、去掉 3MB 的 Babel、React 和用到的字体嵌进文件，再断网重开一次和原页比对。发给用户的是这一份，源文件留着改。不要自己手工内联 React 或字体。

白屏而控制台没有报错，多半是 JSX 语法错误：把 `babel.min.js` 临时换成 `babel.js`（去掉 integrity），错误信息会更清楚。
