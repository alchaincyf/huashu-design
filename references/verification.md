# 验证：坏没坏

> 什么时候读：页面白屏、交互要写脚本测、要逐页查 deck，或渲染出来的 PDF / PPTX 看着不对时。
> 这里只管坏没坏。好不好靠看图打磨（`references/polish-loop.md`）；字号、对比度、裂图由收工命令 `hd.py finish` 查。能开子代理时，交付前让没参与制作的那个打开成品看一遍，它不知道你本来想做什么，看得更准。

## 开得了吗

```bash
python3 "$HD/scripts/verify.py" page.html --viewports 1440x900,390x844     # 截图＋抓控制台报错
```

白屏时控制台一定有错，按这个顺序查：React / Babel 的 `<script>` 版本和 integrity 对不对；几个文件里是不是都有 `const styles`；跨文件的组件有没有挂到 `window`；JSX 语法（换成非压缩版 babel.js 才会报具体行）。细节在 `references/react-setup.md`。

## 点得动吗

静态截图看不出交互坏没坏，要自己点，别留给用户点。把页面上每个能点的都写进来，断言点完真的变了：

```python
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    pg = p.chromium.launch().new_page(viewport={'width': 1440, 'height': 900})
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('file:///绝对路径/page.html')
    pg.get_by_role('tab', name='价目').click()
    assert pg.get_by_text('换前掌').is_visible() and not errs, errs
```

要留一段操作录像，用 `browser.new_context(record_video_dir='rec/')` 开页面，关掉 context 后文件才写完。

## 先怀疑渲染器

PPTX、PDF 渲染出来不对，或者看着全对但你不放心时，先弄清楚是产物坏了还是工具不行：把一个**已知正确的同类文件**丢给同一个渲染器，它也坏，就是工具的问题。

- macOS `qlmanage -t` 的缩略图会放过文字重叠，不能当验收依据。
- LibreOffice 在 macOS 上渲染中文可能整片豆腐块，版面可信、字体不可信。
- Keynote 用 AppleScript 导 PDF 是能自动化的首选；最终以 PowerPoint / WPS 打开为准。
- 别用模拟按键去翻页截图，按键会打进用户正在用的窗口。
- 再加一道不靠渲染器的：源数据和产物的文字去掉空白后逐字比对，元素逐页数一遍。

视频成片用 `verify-video.sh` 校验，见 `references/modules/motion.md`。
