"""截本地 HTML 之前等它真的渲染出来。

内联 React（Babel 现场编译）、大张 base64 内嵌图、网络字体的页面，load 之后几百毫秒常常还是空白；
固定等待截到的空白页不会报错，还会骗过后面的看图和比对。这里等到：文档加载完、字体就绪、
图片都到了、页面上真有字或图形。等不到就返回 False，由调用方报出来。
"""

import _pyenv  # noqa: F401  WorkBuddy 里换到带 playwright 的 Python、找到它的浏览器

READY_JS = """() => {
  const b = document.body;
  if (!b || document.readyState !== 'complete') return false;
  if (document.fonts && document.fonts.status !== 'loaded') return false;
  if ([...document.images].some(i => !i.complete)) return false;
  return b.innerText.trim().length > 0 || b.querySelectorAll('img, svg, canvas, video').length > 0;
}"""

NOT_READY = '页面 {s} 秒内还没渲染出内容（脚本没跑完、CDN 或字体没加载到、图片还在下），截图可能是空白，打开看一眼'


SETTLE_JS = """async () => {   // 从头滚到尾，让「滚到才出现」的内容都出来，再回到顶上
  const h = document.documentElement.scrollHeight, step = innerHeight * 0.8, wait = (ms) => new Promise((r) => setTimeout(r, ms));
  if (h > innerHeight * 1.2) for (let y = step, n = 0; y < h && n < 40; y += step, n++) { scrollTo({ top: y, behavior: 'instant' }); await wait(50); }
  scrollTo({ top: 0, behavior: 'instant' });
  await wait(300);
  for (const a of document.getAnimations()) { try { a.finish(); } catch (e) {} }   // 无限循环的动画 finish 不了，跳过
}"""


def wait_ready(page, timeout=15000):
    """Playwright 同步 page。渲染出来了返回 True。"""
    try:
        page.wait_for_function(READY_JS, timeout=timeout)
        return True
    except Exception:
        return False


DECK_JS = """() => {
  const m = window.DECK_MANIFEST;
  if (Array.isArray(m) && m.length) return {files: m.map(d => new URL(d.file, location.href).href), w: window.DECK_WIDTH || 1920, h: window.DECK_HEIGHT || 1080};
  const s = document.querySelector('deck-stage');
  if (s) return {sections: s.querySelectorAll(':scope > section').length, w: +s.getAttribute('width') || 1920, h: +s.getAttribute('height') || 1080};
  return null;
}"""


def deck_pages(page, wait=1200, limit=None):
    """当前页是 deck（deck_index 的 MANIFEST 或 <deck-stage>）时，把每一页按原尺寸摆好并逐个交出 (页码, 是否渲染好)。

    deck_index 打开先是概览墙，方向键不翻页；所以按 MANIFEST 直接打开每个页面文件，不去模拟翻页。
    不是 deck 就什么都不交出。
    """
    d = page.evaluate(DECK_JS)
    if not d:
        return
    page.set_viewport_size({'width': d['w'], 'height': d['h']})
    n = len(d['files']) if 'files' in d else d['sections']
    if 'files' not in d:
        page.keyboard.press('Home')
    for i in range(min(n, limit or n)):
        if 'files' in d:
            page.goto(d['files'][i], wait_until='domcontentloaded')
        elif i:
            page.keyboard.press('ArrowRight')
        page.wait_for_timeout(wait if 'files' in d or not i else 500)
        yield i + 1, wait_ready(page)


_VENDOR = __import__('pathlib').Path(__file__).resolve().parent.parent / 'assets' / 'vendor'
_PINNED = {   # react-setup.md 里钉死的三个版本：和本地副本是同一个文件，integrity 也对得上
    'react@18.3.1/umd/react.development.js': 'react.development.js',
    'react-dom@18.3.1/umd/react-dom.development.js': 'react-dom.development.js',
    'react@18.3.1/umd/react.production.min.js': 'react.production.min.js',
    'react-dom@18.3.1/umd/react-dom.production.min.js': 'react-dom.production.min.js',
    '@babel/standalone@7.29.0/babel.min.js': 'babel.min.js',
}


def use_vendor(page):
    """截图、体检前调用：页面从 CDN 拉的 React／Babel（钉死的版本）改用 skill 自带副本，断网也不白屏。"""
    def handle(route):
        url = route.request.url
        for tail, name in _PINNED.items():
            if url.split('?')[0].endswith(tail) and (_VENDOR / name).exists():
                route.fulfill(body=(_VENDOR / name).read_bytes(), content_type='application/javascript',
                              headers={'Access-Control-Allow-Origin': '*'})
                return
        route.fallback()
    import re
    page.route(re.compile(r'/(react|react-dom)@18\.3\.1/umd/|/@babel/standalone@7\.29\.0/'), handle)
