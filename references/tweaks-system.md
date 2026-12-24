# Tweaks：让用户自己拨一拨

> 什么时候读：用户说「我想自己调」「做几个版本切换」，或者你在两种做法之间真的拿不定、想让他拨着看的时候。

没要求就不加：选定方向之后再塞一个调参面板，等于又把选择题递回去。deck、信息图、要导出图片视频 PDF 的物料也不加，面板会跟着进成品。没加时交付说明里提一句「想自己调颜色字号我可以加个面板」就够。

状态存浏览器的 localStorage，刷新还在，任何环境都能跑，不写回源码。

## 怎么做

### 状态

```jsx
const TWEAK_DEFAULTS = {
  "primaryColor": "#2F6F5E",
  "fontSize": 16,
  "density": "comfortable",
  "dark": false
};

function useTweaks() {
  const [tweaks, setTweaks] = React.useState(() => {
    try {
      const stored = localStorage.getItem('design-tweaks');
      return stored ? { ...TWEAK_DEFAULTS, ...JSON.parse(stored) } : TWEAK_DEFAULTS;
    } catch {
      return TWEAK_DEFAULTS;
    }
  });

  const update = (patch) => {
    const next = { ...tweaks, ...patch };
    setTweaks(next);
    try {
      localStorage.setItem('design-tweaks', JSON.stringify(next));
    } catch {}
  };

  const reset = () => {
    setTweaks(TWEAK_DEFAULTS);
    try {
      localStorage.removeItem('design-tweaks');
    } catch {}
  };

  return { tweaks, update, reset };
}
```

### 面板

右下角一个小按钮，点开是一块 280px 左右的浮层，里面就是普通的 `<input type="color">`、`<input type="range">`、`<select>`、一个重置按钮，改动时调传进来的 `update({ primaryColor: … })`。三件容易漏的事：

- 默认收起；`@media print { .tweaks { display: none } }`，网址带 `?clean` 时不渲染，截图和导出才干净。
- 面板的颜色字体用中性的系统样式，别跟着主题一起变，不然调到浅色时按钮看不见。
- 手机上按钮离底边远一点，别挡住页面自己的主按钮。

### 接到页面上

`useTweaks` 只在最外层调一次，往下传；面板自己再调一次的话是另一份状态，拨了页面不动。变量挂在最外层，页面里只用变量：

```jsx
function App() {
  const t = useTweaks();
  const { tweaks } = t;

  return (
    <div style={{
      '--primary': tweaks.primaryColor,
      '--font-size': `${tweaks.fontSize}px`,
      background: tweaks.dark ? '#0A0A0A' : '#FAFAFA',
      color: tweaks.dark ? '#FAFAFA' : '#1A1A1A',
    }}>
      {/* 你的内容 */}
      <TweaksPanel {...t} />   {/* 拿到 tweaks、update、reset */}
    </div>
  );
}
```

```css
button.cta {
  background: var(--primary);
  color: white;
  font-size: var(--font-size);
}
```

## 放什么选项

- 每个选项都要是真的设计选择，给离散的几档（圆角：无 / 微 / 大），不给 0–50px 的滑杆——中间值多半都难看，用户调完只会更糊涂。
- 最多五六个，再多就成了设置页。常用的：主色、字号、密度、明暗；原型可以加状态（空 / 加载 / 出错）和数据量；动画可以加速度和循环。
- 默认值就是完成的设计。面板默认收起，关掉它看到的就是成品。
- 切换要经得起看：每一档都截图看过一遍，明暗切换时强调色和对比度要重新调，不是反色。

## 其他

- 多个页面共用一套设置：localStorage 的 key 加项目名，`design-tweaks-<项目名>`。
- 选项之间有联动（切到暗色时文字色跟着变），写在 `update` 里。
- 要拿到支持源码回写的环境（Claude.ai Artifacts 这类）里用，把默认值包在标记里：`const TWEAK_DEFAULTS = /*EDITMODE-BEGIN*/{…}/*EDITMODE-END*/;`。在别处它只是注释，没有影响。
