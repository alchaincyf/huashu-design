#!/usr/bin/env python3
"""
design_lint.py — 只量事实的设计体检，外加「外观指纹」：三方向撞没撞、和最近的项目撞没撞。

它不判断好不好看（品味归用户），只回答能核对的问题：
  红灯  图裂了、字小到读不了、字和底糊在一起、控制台报错——交付前必须修
        对比度按截图里字底下的真实像素量（图片、渐变、毛玻璃都算得出来），擦边的只亮黄灯
  黄灯  模板装饰：全大写小标签、「A · B · C」、尾巴箭头、只给一个词换色……顺手出现的小动作，改掉几乎没有代价
  提示  外观家族：暖纸衬线、深底单点缀、细线报纸、卡片套件。家族本身不是问题，好设计常常就在里面；
        只有三版落进同一家族、或和外观账本里最近的项目撞了，才需要换
  指纹  底色、主色板、字体、版式骨架——给 compare 和 ledger 用

用法：
  python3 scripts/design_lint.py check a.html [b.html …] [--min-body 14] [--viewport 1440x900] [--json]
  python3 scripts/design_lint.py compare dir-1.html dir-2.html dir-3.html     三方向是不是换皮
  python3 scripts/design_lint.py ledger [--last 8]                           最近交付过的样子
  python3 scripts/design_lint.py ledger add final.html --project 名字 [--note "…"]
  python3 scripts/design_lint.py ledger check dir-1.html dir-2.html …        新方向和最近的项目撞没撞

外观账本存在 ~/.huashu-design/ledger.jsonl（HUASHU_DESIGN_HOME 可改；主目录写不了就记在当前目录的 .huashu-design/），
只在本机，不随 skill 分发。
依赖：pip install playwright pillow && playwright install chromium
"""

from _ready import DECK_JS, deck_pages, wait_ready, NOT_READY, use_vendor, SETTLE_JS
import _home
import argparse
import glob
import io
import json
import math
import os
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import unquote

# 2026 年 AI 生成页面的聚类特征。出处：Anthropic 官方 frontend-design skill（2026）
# https://github.com/anthropics/skills/blob/main/skills/frontend-design/SKILL.md
CREAM = (0xF4, 0xF1, 0xEA)
CLAY = (0xD9, 0x77, 0x57)

COLLECT_JS = r"""
() => {
  const cv = document.createElement('canvas'); cv.width = cv.height = 1;
  const cx = cv.getContext('2d', { willReadFrequently: true });
  const cache = {};
  // 任何 CSS 颜色（含 oklch/color-mix）→ [r,g,b,a]，靠画一个像素读回来，不自己解析
  const rgba = (s) => {
    if (!s || s === 'transparent') return [0, 0, 0, 0];
    if (cache[s]) return cache[s];
    cx.clearRect(0, 0, 1, 1); cx.fillStyle = '#000'; cx.fillStyle = s; cx.fillRect(0, 0, 1, 1);
    const d = cx.getImageData(0, 0, 1, 1).data;
    // alpha 只在「第四个分量」或「/ 后面」才有：rgb(187,187,187) 的最后一个数不是 alpha
    let a = 1; const inner = (/\(([^)]*)\)/.exec(s) || [])[1] || '';
    const parts = inner.split(/[\s,/]+/).filter(Boolean);
    const raw = inner.includes('/') ? parts[parts.length - 1] : (/^(rgba|hsla)\(/.test(s) && parts.length === 4 ? parts[3] : null);
    if (raw) a = raw.endsWith('%') ? parseFloat(raw) / 100 : parseFloat(raw);
    return (cache[s] = [d[0], d[1], d[2], a]);
  };
  const lum = ([r, g, b]) => { const f = (c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const contrast = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const opaqueBg = (e) => {   // 返回 [r,g,b,1]、null（图/渐变/画布，算不了）或 undefined（透明，继续往下找）
    if (/^(IMG|VIDEO|CANVAS|PICTURE|IFRAME)$/.test(e.tagName) || e instanceof SVGElement) return null;
    const cs = getComputedStyle(e);
    if (cs.backgroundImage && cs.backgroundImage !== 'none') return null;
    const c = rgba(cs.backgroundColor); return c[3] > 0.9 ? c : undefined;
  };
  const bgOf = (el) => {
    const own = opaqueBg(el); if (own !== undefined) return own;   // 按钮、标签自带的底色先算
    const r = el.getBoundingClientRect(); const x = r.left + r.width / 2, y = r.top + r.height / 2;
    if (x >= 0 && y >= 0 && x < innerWidth && y < innerHeight) {
      for (const e of document.elementsFromPoint(x, y)) {
        if (e === el || el.contains(e)) continue;
        const b = opaqueBg(e); if (b !== undefined) return b;
      }
      return [255, 255, 255, 1];
    }
    for (let e = el.parentElement; e && e.nodeType === 1; e = e.parentElement) { const b = opaqueBg(e); if (b !== undefined) return b; }
    return [255, 255, 255, 1];
  };
  const opacityOf = (el) => { let o = 1; for (let e = el; e && e.nodeType === 1; e = e.parentElement) o *= parseFloat(getComputedStyle(e).opacity); return o; };
  // SVG 里的字按渲染后的大小算（viewBox 会放大缩小）
  // SVG 里的字要乘上 viewBox 的缩放才是它画出来的大小；但外层 CSS transform（比如展示板上缩到 0.8 倍的手机）要扣掉，
  // HTML 的字也不算这层，两边口径一致
  const scaleOf = (el) => {
    if (!(el instanceof SVGElement) || !el.getScreenCTM) return 1;
    const m = el.getScreenCTM(); if (!m) return 1;
    const root = el.ownerSVGElement ? (function r(n) { return n.ownerSVGElement ? r(n.ownerSVGElement) : n; })(el) : el;
    const css = root.clientWidth ? root.getBoundingClientRect().width / root.clientWidth : 1;
    return (Math.hypot(m.a, m.b) || 1) / (css || 1);
  };
  const CAPTION = 'figcaption, footer, small, caption, aside, sup, sub, pre, code, kbd, [class*=caption], [class*=credit], [class*=footnote], [class*=meta], [class*=source]';
  const SOURCE = /^(数据来源|资料来源|来源|数据|注|图|表|Source|Note|Data)\s*[\d:：]/i;
  // 一段字有多长：汉字算 1，字母数字算半个，免得「ISO 3200 · 35 mm · f/2.0」这种参数行被当成正文
  const longness = (t) => { let n = 0; for (const c of t) n += /[\u2E80-\uFFEF]/.test(c) ? 1 : 0.5; return n; };
  // 装饰和不可用状态不按「要读的字」要求：标了 aria-hidden 的、disabled 的、整段没有一个字母数字的（●●●、→、_ □ ×）
  const readable = (el, t) => /[\p{L}\p{N}]/u.test(t) && !el.closest('[aria-hidden="true"], [disabled], [aria-disabled="true"]');
  const visible = (el) => { const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && parseFloat(cs.opacity) > 0.05; };
  const ownText = (el) => Array.from(el.childNodes).filter((n) => n.nodeType === 3).map((n) => n.textContent).join('').replace(/\s+/g, ' ').trim();
  const fam = (s) => (s || '').split(',')[0].replace(/["']/g, '').trim();

  const out = { small: [], lowContrast: [], eyebrows: [], dots: 0, emDashLabels: 0, arrows: 0, numbered: [],
                accentWord: [], cardKit: 0, hairlines: 0, radiusZero: 0, radiusTotal: 0, monoSmall: 0,
                broken: [], holes: [], cut: null, fonts: {}, display: null, body: null, headlineSerif: false, textColors: {}, bg: null,
                bodySmall: [], relImgs: [], textTotal: 0, devices: [] };
  window.__HD_TEXT = [];   // 对比度可疑的元素，留给截图那一步复核

  const all = Array.from(document.body ? document.body.querySelectorAll('*') : []);
  const cardSig = {};
  let displayEl = null, maxFs = 0;   // 标题字体 = 页面上字号最大的那段文字用的字体
  for (const el of all) {
    if (!visible(el)) continue;
    if (el.closest('[data-lint-skip]')) continue;   // 设备外壳、微信胶囊和原生 tabBar 这类不归设计稿管的东西
    const cs = getComputedStyle(el);
    const t = ownText(el);
    const fs = parseFloat(cs.fontSize) * scaleOf(el);
    if (t.length > 1) {
      out.textTotal += t.length;
      if (fs > maxFs) { maxFs = fs; displayEl = el; }
      const f = fam(cs.fontFamily); out.fonts[f] = (out.fonts[f] || 0) + t.length;
      const col = rgba(cs.color); const key = col.slice(0, 3).join(',');
      out.textColors[key] = (out.textColors[key] || 0) + t.length * fs;
      const read = readable(el, t);
      // 画得比真机窄的手机（展示板、网页里的示意机）按 390 宽折回去算：260 宽里的 9px 就是真机上的 13px
      const dev = out.devices.find((d) => d.el.contains(el)); const eff = dev && dev.el.offsetWidth < 390 ? fs * 390 / dev.el.offsetWidth : fs;
      if (read && eff < (window.__MIN_LABEL || 12) - 0.01) out.small.push({ text: t.slice(0, 30), px: Math.round(fs * 10) / 10 });
      // 像正文的字：一段超过 28 字、又不是图注页脚，按正文下限算（不管它是 p、li 还是 div）
      if (read && longness(t) >= 28 && !el.closest(CAPTION) && !SOURCE.test(t) && eff < (window.__MIN_BODY || 14) - 0.01) out.bodySmall.push({ text: t.slice(0, 30), px: Math.round(fs * 10) / 10 });
      // 真正上色的是哪个属性：SVG 的字看 fill，HTML 的字看 -webkit-text-fill-color（默认等于 color）
      const ink = rgba(el instanceof SVGElement ? cs.fill : (cs.webkitTextFillColor || cs.color)); const a = ink[3] * opacityOf(el);
      const clock = dev && /^\d{1,2}:\d{2}$/.test(t);   // 手机状态栏的时间是系统画的
      if (read && !clock && a > 0.03) {
        const bg = bgOf(el), large = fs >= 24 || (fs >= 18.66 && parseInt(cs.fontWeight) >= 700);
        const c = bg && contrast([0, 1, 2].map((i) => ink[i] * a + bg[i] * (1 - a)), bg);   // 半透明的字先和底色混合再算
        const edged = cs.textShadow !== 'none' || parseFloat(cs.webkitTextStrokeWidth) > 0 || !!el.closest('s, del, [style*=line-through]') || cs.textDecorationLine.includes('line-through');   // 描边、投影会帮字立住，算不准；划掉的字就是要退后
        if (bg ? c < (large ? 3 : 4.5) : !edged) {
          const boxes = [...el.childNodes].filter((n) => n.nodeType === 3 && n.textContent.trim()).flatMap((n) => { const g = document.createRange(); g.selectNodeContents(n);
            return [...g.getClientRects()].map((q) => [q.left + scrollX, q.top + scrollY, q.width, q.height]); }).filter((q) => q[2] > 1 && q[3] > 1).slice(0, 4);
          window.__HD_TEXT.push(el);
          out.lowContrast.push({ text: t.slice(0, 30), ratio: c ? Math.round(c * 100) / 100 : null, px: Math.round(fs * 10) / 10, large, edged, ink: ink.slice(0, 3), a, boxes });
        }
      }
      const latin = t.replace(/[^A-Za-z]/g, '');
      const caps = cs.textTransform === 'uppercase' || (latin.length >= 3 && latin === latin.toUpperCase());
      const ls = cs.letterSpacing === 'normal' ? 0 : parseFloat(cs.letterSpacing) / fs;
      if (caps && latin.length >= 2 && ls >= 0.06 && fs <= 15) out.eyebrows.push(t.slice(0, 30));
      if (/\s·\s/.test(t)) out.dots += (t.match(/\s·\s/g) || []).length;
      if (/^[A-Z][A-Z\s]{1,20}\s—\s\S/.test(t)) out.emDashLabels++;
      if (/→\s*$/.test(t) && (el.closest('a,button') || cs.cursor === 'pointer')) out.arrows++;
      if (/^0\d([\s./—-]|$)/.test(t) && t.length <= 6) out.numbered.push(t);
      if (/mono/i.test(cs.fontFamily) && fs <= 14) out.monoSmall++;
    }
    // 卡片套件：同一圆角 + 同一阴影反复出现
    const r = el.getBoundingClientRect();
    // 手机机身不算：展示板上并排四台手机，是同一圆角同一阴影重复四次，但那是设备，不是卡片
    const device = r.width >= 160 && r.height / r.width >= 1.7 && r.height / r.width <= 2.4 && parseFloat(cs.borderRadius) >= 24;
    if (device && !out.devices.some((d) => d.el.contains(el))) out.devices.push({ el, x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height });
    if (cs.boxShadow !== 'none' && parseFloat(cs.borderRadius) > 0 && !device) {
      const sig = cs.borderRadius + '|' + cs.boxShadow; cardSig[sig] = (cardSig[sig] || 0) + 1;
    }
    if (r.width > 200 && ['Top', 'Bottom', 'Left', 'Right'].some((s) => cs['border' + s + 'Style'] !== 'none' && parseFloat(cs['border' + s + 'Width']) > 0 && parseFloat(cs['border' + s + 'Width']) <= 1)) out.hairlines++;
    if (r.width > 120 && r.height > 60 && (cs.backgroundColor !== 'rgba(0, 0, 0, 0)' || cs.borderStyle !== 'none')) {
      out.radiusTotal++; if (parseFloat(cs.borderRadius) === 0) out.radiusZero++;
    }
  }
  out.cardKit = Math.max(0, ...Object.values(cardSig));
  out.devices = out.devices.map(({ x, y, w, h }) => ({ x: Math.round(x), y: Math.round(y), w: Math.round(w), h: Math.round(h) }));

  // 标题里只给一个词换色/斜体
  for (const h of document.querySelectorAll('h1, h2')) {
    if (!visible(h)) continue;
    const hs = getComputedStyle(h); const total = h.textContent.trim().length;
    for (const c of h.querySelectorAll('em, i, span, strong, b, mark')) {
      const cs = getComputedStyle(c); const n = c.textContent.trim().length;
      if (n > 0 && n <= total * 0.4 && (cs.color !== hs.color || cs.fontStyle !== hs.fontStyle || cs.fontFamily !== hs.fontFamily)) { out.accentWord.push(h.textContent.replace(/\s+/g, ' ').trim().slice(0, 40)); break; }
    }
  }
  const h = displayEl;
  if (h) { const cs = getComputedStyle(h); out.display = fam(cs.fontFamily);
    // 只看第一个真正被用上的字体：「Inter, sans-serif」里的 sans-serif 不能被当成 serif
    const first = cs.fontFamily.split(',').map((x) => x.replace(/["']/g, '').trim()).find((x) => document.fonts.check(`16px "${x}"`) || /^(serif|sans-serif|monospace)$/.test(x)) || out.display;
    out.headlineSerif = !/sans/i.test(first) && /(^serif$|garamond|newsreader|serif|caslon|playfair|fraunces|cormorant|tiempos|lora|baskerville|didot|bodoni|georgia|times|songti|宋|明朝|mincho)/i.test(first); }
  const p = Array.from(document.querySelectorAll('p, li')).find((e) => visible(e) && e.textContent.trim().length > 20);
  if (p) { const cs = getComputedStyle(p); out.body = fam(cs.fontFamily); out.bodyPx = parseFloat(cs.fontSize); }
  for (const img of document.images) {
    const src = img.getAttribute('src') || '';
    if (img.complete && img.naturalWidth === 0 && visible(img)) out.broken.push(src.slice(0, 80) || '(无 src)');
    else if (src && !/^(data:|https?:|blob:)/.test(src)) out.relImgs.push(src.slice(0, 60));
  }
  // 留着「照片待补」的大空框：框够大、里面只有一句占位的话、没有任何图形
  const HOLE = /待补|待提供|待替换|占位|placeholder|(照片|图片|实拍|截图)(位|区|待)/i, seen = [];
  for (const el of document.querySelectorAll('body *')) {
    const t = (el.textContent || '').trim();
    if (!t || t.length > 60 || !HOLE.test(t) || !visible(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.width * r.height < innerWidth * innerHeight * 0.1 || r.height < 120) continue;
    if (el.querySelector('img,svg,canvas,video,picture') || /url\(/.test(getComputedStyle(el).backgroundImage)) continue;
    if (seen.some((o) => o.contains(el) || el.contains(o))) continue;
    seen.push(el); out.holes.push(t.replace(/\s+/g, ' ').slice(0, 24));
  }
  // 首屏最大的那行字被屏幕底边切断
  let top = null;
  for (const el of document.querySelectorAll('h1,h2,[class*=title],[class*=hero] *')) {
    const own = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
    if (!own || !visible(el)) continue;
    const r = el.getBoundingClientRect(), y = r.top + scrollY, fs = parseFloat(getComputedStyle(el).fontSize);
    if (y < innerHeight && fs >= 40 && (!top || fs > top.fs)) top = { fs, y, b: r.bottom + scrollY, t: el.textContent.trim() };
  }
  if (top && top.b > innerHeight + top.fs * 0.3 && document.documentElement.scrollHeight > innerHeight * 1.2) out.cut = top.t.slice(0, 20);
  out.bg = rgba(getComputedStyle(document.body).backgroundColor)[3] > 0.5 ? rgba(getComputedStyle(document.body).backgroundColor) : rgba(getComputedStyle(document.documentElement).backgroundColor);
  // App Store 宣传图：页面的灰底只是预览用的边距，外观看的是那几张图。底色取第一张的，标题字体取第一张里最大的字
  const panels = [...document.querySelectorAll('.as-panel,.as-strip')];
  if (panels.length) {
    out.panels = Math.min(panels.length, 3);
    const pb = rgba(getComputedStyle(panels[0]).backgroundColor); if (pb[3] > 0.5) out.bg = pb;
    let top = null, px = 0;
    for (const el of panels[0].querySelectorAll('*')) {
      if (el.closest('[data-ui]') || ![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
      const f = parseFloat(getComputedStyle(el).fontSize); if (f > px) { px = f; top = el; }
    }
    if (top) { const cs = getComputedStyle(top); const first = fam(cs.fontFamily); out.display = first;
      out.headlineSerif = !/sans/i.test(first) && /(^serif$|garamond|newsreader|serif|caslon|playfair|fraunces|cormorant|tiempos|lora|baskerville|didot|bodoni|georgia|times|songti|宋|明朝|mincho)/i.test(first); }
  }
  return out;
}
"""


# ---------- 颜色 ----------

def _lin(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def oklab(rgb):
    r, g, b = (_lin(x) for x in rgb[:3])
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def dist(a, b):
    return math.dist(oklab(a), oklab(b))


def lch(rgb):
    L, a, b = oklab(rgb)
    return L, math.hypot(a, b), (math.degrees(math.atan2(b, a)) + 360) % 360


def hexs(rgb):
    return '#%02X%02X%02X' % tuple(int(x) for x in rgb[:3])


def bg_class(rgb):
    L, C, H = lch(rgb)
    if L > 0.9:
        if C < 0.003:
            return '浅·中性白'
        return '浅·暖纸' if 40 <= H <= 110 else '浅·有色'
    if L < 0.28:
        return '深·近黑' if C < 0.03 else '深·有色'
    if L < 0.42 and C > 0.025:   # 墨绿、藏蓝、酒红这类深底：比近黑亮一点、彩度不高，但一眼是深色有色
        return '深·有色'
    return '中明度·有色' if C > 0.04 else '中明度·灰'


def palette(png_bytes, n=6):
    from PIL import Image
    im = Image.open(io.BytesIO(png_bytes)).convert('RGB')
    im.thumbnail((240, 240))
    q = im.quantize(colors=n, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()
    counts = sorted(q.getcolors(), reverse=True)
    total = sum(c for c, _ in counts)
    return [{'hex': hexs(pal[i * 3:i * 3 + 3]), 'rgb': pal[i * 3:i * 3 + 3], 'share': round(c / total, 3)} for c, i in counts]


def layout_vector(png_bytes, w=32, h=20):
    """版式骨架：去掉颜色、只留明暗结构，再标准化——换皮不换骨的两版会高度相关。"""
    from PIL import Image, ImageFilter
    im = Image.open(io.BytesIO(png_bytes)).convert('L').filter(ImageFilter.FIND_EDGES).resize((w, h), Image.BILINEAR)
    v = list(im.tobytes())
    mu = sum(v) / len(v)
    sd = math.sqrt(sum((x - mu) ** 2 for x in v) / len(v)) or 1
    return [round((x - mu) / sd, 3) for x in v]


def corr(a, b):
    return sum(x * y for x, y in zip(a, b)) / len(a)


def palette_distance(p, q):
    """两套色板的平均最近距离（按面积加权，对称）。<0.06 基本是同一套色。"""
    def one(x, y):
        return sum(c['share'] * min(dist(c['rgb'], d['rgb']) for d in y) for c in x) / (sum(c['share'] for c in x) or 1)
    return round((one(p, q) + one(q, p)) / 2, 3)


# ---------- 采集 ----------

def expand(paths):
    """自己展开通配符：PowerShell 和加了引号的参数不会替你展开。"""
    out = []
    for p in paths:
        hits = sorted(glob.glob(p)) if any(c in p for c in '*?[') else [p]
        out += hits or [p]
    return out


def panels_shot(page, n):
    """App Store 宣传图：把前 n 张（搜索结果里那一眼）各截下来横排拼成一张，不带预览页的灰边。"""
    from PIL import Image
    ims = [Image.open(io.BytesIO(el.screenshot())).convert('RGB') for el in page.query_selector_all('.as-panel,.as-strip')[:n]]
    h = min(im.height for im in ims)
    ims = [im.resize((max(1, round(im.width * h / im.height)), h)) for im in ims]
    out = Image.new('RGB', (sum(im.width for im in ims), h))
    x = 0
    for im in ims:
        out.paste(im, (x, 0))
        x += im.width
    buf = io.BytesIO()
    out.save(buf, 'PNG')
    return buf.getvalue()


HIDE_TEXT = ('*,*::before,*::after{color:transparent!important;-webkit-text-fill-color:transparent!important;text-shadow:none!important;'
             '-webkit-text-stroke-color:transparent!important;text-decoration-color:transparent!important;transition:none!important}'
             'svg text,svg tspan{fill:transparent!important;stroke:transparent!important}')
PAINT_JS = """() => window.__HD_TEXT.forEach((e) => { for (const p of e instanceof SVGElement ? ['fill'] : ['color', '-webkit-text-fill-color']) e.style.setProperty(p, '#f0f', 'important'); })"""


def _lum(rgb):
    return sum(k * _lin(c) for k, c in zip((0.2126, 0.7152, 0.0722), rgb))


def measure_contrast(page, suspects):
    """CSS 推底色只用来挑可疑的；真数看像素：把所有字藏掉截一张，再把可疑的字涂成品红截一张。
    两张不一样的地方就是字真正画出来的位置，第一张在那里的颜色就是它的底。没画出来的（被盖住、裁掉、还没出场）不算。"""
    from PIL import Image, ImageChops
    w, h = page.evaluate('[document.documentElement.scrollWidth, Math.min(16000, document.documentElement.scrollHeight)]')
    shot = lambda: Image.open(io.BytesIO(page.screenshot(  # noqa: E731
        full_page=True, animations='disabled', clip={'x': 0, 'y': 0, 'width': w, 'height': h}))).convert('RGB')
    page.evaluate("(css) => { const s = document.createElement('style'); s.dataset.hdHide = ''; s.textContent = css; document.head.append(s); "
                  "window.__HD_CSS = window.__HD_TEXT.map((e) => e.style.cssText); }", HIDE_TEXT)
    base = shot()
    page.evaluate(PAINT_JS)
    r, g, b = ImageChops.difference(base, shot()).split()
    mask = ImageChops.lighter(ImageChops.lighter(r, g), b).point(lambda v: 255 if v > 14 else 0)
    out = []
    for s in suspects:
        hist, seen = [0] * 768, 0
        for x, y, bw, bh in s['boxes']:
            box = (max(0, int(x)), max(0, int(y)), min(base.width, math.ceil(x + bw)), min(base.height, math.ceil(y + bh)))
            if box[2] > box[0] and box[3] > box[1]:
                m = mask.crop(box)
                seen += m.histogram()[255]
                hist = [p + q for p, q in zip(hist, base.crop(box).histogram(m))]
        if seen < 6:
            continue
        bg = []
        for k in range(3):   # 每个通道取中位数
            acc = 0
            for v, n in enumerate(hist[k * 256:k * 256 + 256]):
                acc += n
                if acc * 2 >= seen:
                    bg.append(v)
                    break
        fg = [c * s['a'] + q * (1 - s['a']) for c, q in zip(s['ink'], bg)]
        hi, lo = sorted((_lum(fg), _lum(bg)), reverse=True)
        out.append({**{k: s[k] for k in ('text', 'px', 'large', 'edged')}, 'ratio': round((hi + 0.05) / (lo + 0.05), 2)})
    return [s for s in out if s['ratio'] < (3 if s['large'] else 4.5)]


def deck_facts(page, facts):
    """幻灯片打开只看得到一页（或一面概览墙）：逐页量过，并到同一份结果里，每条前面写清第几页。指纹用第一页。"""
    if not page.evaluate(DECK_JS):
        return
    got = []
    page.reload(wait_until='load')   # 上一步把字藏掉了，先还原
    for n, _ in deck_pages(page, 600):
        shot = page.screenshot()
        f = page.evaluate(COLLECT_JS)
        if f['lowContrast']:
            f['lowContrast'] = measure_contrast(page, f['lowContrast'])
            page.evaluate("document.querySelectorAll('[data-hd-hide]').forEach((e) => e.remove()); window.__HD_TEXT.forEach((e, i) => e.style.cssText = window.__HD_CSS[i])")
        for k in ('small', 'bodySmall', 'lowContrast'):
            for s in f[k]:
                s['text'] = f'第{n}页 ' + s['text']
        got.append((shot, f))
    if not got:
        return
    for k, v in got[0][1].items():
        if k in ('eyebrows', 'numbered', 'accentWord', 'relImgs', 'broken', 'holes'):   # 每页重复的页眉只算一次
            v = list(dict.fromkeys(x for _, f in got for x in f[k]))
        elif k in ('small', 'bodySmall', 'lowContrast'):
            v = [x for _, f in got for x in f[k]]
        elif k in ('dots', 'emDashLabels', 'arrows', 'monoSmall', 'cardKit', 'hairlines'):
            v = max(f[k] for _, f in got)
        elif k == 'textTotal':
            v = sum(f[k] for _, f in got)
        facts[k] = v
    facts['palette'], facts['layout'], facts['pages'] = palette(got[0][0]), layout_vector(got[0][0]), len(got)


# 真的画面有几张、摊在几屏上。图标和 SVG 不算；画布单独数，它可能是三维场景，也可能只是几条线
MEDIA_JS = r"""
() => {
  const W = innerWidth, H = innerHeight, total = Math.max(1, Math.ceil(document.documentElement.scrollHeight / H - 0.15));
  const cover = new Array(total).fill(0), pics = new Set(); let vids = 0, canvas = 0;
  const vector = (u) => /\.svg($|[?#])|^data:image\/svg/i.test(u);
  const spread = (r) => { const w = Math.max(0, Math.min(r.right, W) - Math.max(r.left, 0)), y = r.top + scrollY;
    for (let k = 0; k < total; k++) cover[k] += w * Math.max(0, Math.min(y + r.height, (k + 1) * H) - Math.max(y, k * H)); };
  const big = (r) => r.width >= 90 && r.height >= 90;
  for (const el of document.querySelectorAll('body, body *')) {
    const r = el.getBoundingClientRect(), tag = el.tagName.toLowerCase();
    if (tag === 'img' || tag === 'image') {
      const u = tag === 'img' ? (el.currentSrc || el.src) : (el.href && el.href.baseVal) || '';
      if (!u || vector(u) || (tag === 'img' && Math.min(el.naturalWidth, el.naturalHeight) < 200)) continue;
      pics.add(u.length > 400 ? u.length + u.slice(200, 400) : u); if (big(r)) spread(r);   // 藏在别的 tab 里的也算有图，但不算铺开
    } else if (tag === 'video') { vids++; if (big(r)) spread(r);
    } else if (tag === 'canvas') { if (r.width * r.height > W * H * 0.12) { canvas++; spread(r); }
    } else if (big(r)) for (const m of getComputedStyle(el).backgroundImage.matchAll(/url\("?([^")]+)"?\)/g)) {
      if (vector(m[1])) continue;
      pics.add(m[1].length > 400 ? m[1].length + m[1].slice(200, 400) : m[1]); spread(r);
    }
  }
  return { pics: pics.size, vids, canvas, screens: total, shown: cover.filter((a) => a > W * H * 0.08).length,
           anim: document.getAnimations().length };
}
"""
MOVES = re.compile(r'<video|@keyframes|animation-timeline|requestAnimationFrame|\.animate\(|gsap|useFrame', re.I)
LOCAL_ASSET = re.compile(r'<(?:script\b[^>]*\bsrc|link\b[^>]*\bhref)=["\']([^"\']+)["\']', re.I)


def has_motion_source(path):
    """HTML 本体，以及它引用的本地脚本／样式（如稳妥轨道抽出的 motion.js）里有没有动效代码。"""
    p = Path(path).resolve()
    html = p.read_text(encoding='utf-8', errors='ignore')
    if MOVES.search(html):
        return True
    for ref in LOCAL_ASSET.findall(html):
        if re.match(r'[a-z]+:|//', ref, re.I):
            continue
        asset = (p.parent / unquote(ref.split('?')[0].split('#')[0])).resolve()
        if asset.is_file() and asset.suffix.lower() in ('.js', '.mjs', '.css') and MOVES.search(asset.read_text(encoding='utf-8', errors='ignore')):
            return True
    return False


def media_verdict(f, kind, waived=''):
    """画面够不够：(说明, 红灯, 黄灯)。waived 是图单里写明的不用图的理由。"""
    m = f.get('media')
    if not m:
        return '', '', ''
    say = f'真图 {m["pics"]} 张，视频 {m["vids"]} 段' + (f'，画布 {m["canvas"]} 块' if m['canvas'] else '')
    if kind == 'web':
        say += f'；{m["screens"]} 屏里 {m["shown"]} 屏看得见画面'
    red = yellow = ''
    if not m['pics'] and not m['vids']:
        if waived:
            return say + f'（图单写明不用图：{waived}）', '', ''
        red = ('一张真图、一段视频都没有，只靠字、色块和图形撑着。先生图或找图再排版，见 references/materials.md。'
               '工具类的题材也有东西可看：这件事里用到的实物、发生的地方、做这件事的手')
    elif kind == 'web' and m['screens'] >= 4 and m['shown'] * 2 < m['screens']:
        yellow = f'往下多半是字：{m["screens"]} 屏里只有 {m["shown"]} 屏看得见画面，挑几屏补上人、东西或地方'
    if kind == 'web' and not m['moves']:
        yellow += ('；' if yellow else '') + '整页没有一处会动，见 references/modules/web.md「怎么动」'
    return say, red, yellow


def collect(paths, viewport=(1440, 900), min_body=14, min_label=12):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print('体检跳过：没装 Python 版 playwright。装上后再跑：pip install playwright pillow && playwright install chromium',
              file=sys.stderr)
        sys.exit(0)
    results = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for path in expand(paths):
            page = browser.new_page(viewport={'width': viewport[0], 'height': viewport[1]})
            use_vendor(page)
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)[:160]))
            page.on('console', lambda m: errors.append(m.text[:160]) if m.type == 'error' else None)
            page.add_init_script(f'window.__MIN_BODY = {min_body}; window.__MIN_LABEL = {min_label};')
            try:
                page.goto(Path(path).resolve().as_uri(), wait_until='domcontentloaded', timeout=20000)
                try:   # 外网字体/CDN 连不上时别卡死整批，最多再等 8 秒
                    page.wait_for_load_state('load', timeout=8000)
                except Exception:
                    errors.append('页面 load 超时（多半是外网字体或 CDN 连不上），按已加载的内容体检')
                try:
                    page.evaluate('document.fonts.ready')
                except Exception:
                    pass
                page.wait_for_timeout(800)
                if not wait_ready(page):
                    errors.append(NOT_READY.format(s=15) + '；下面的色板和骨架可能是空白页量出来的')
                first = page.screenshot()   # 指纹看的是用户打开的第一眼，先截再滚
                page.evaluate(SETTLE_JS)
                facts = page.evaluate(COLLECT_JS)
                facts['media'] = page.evaluate(MEDIA_JS)
                facts['media']['moves'] = bool(facts['media'].pop('anim') or has_motion_source(path))
                shot = panels_shot(page, facts['panels']) if facts.get('panels') else first
                facts['palette'] = palette(shot)
                facts['layout'] = layout_vector(shot)
                if facts['palette'] and facts['palette'][0]['share'] > 0.97:
                    errors.append('截图几乎只有一种颜色：页面可能还没渲染出来，色板比较不作数，先打开页面确认')
                    facts['blank'] = True
                if facts['lowContrast']:   # 会改页面上的颜色，放最后
                    facts['lowContrast'] = measure_contrast(page, facts['lowContrast'])
                deck_facts(page, facts)
            except Exception as e:
                facts = {'fatal': str(e).split('\n')[0][:200]}
            facts['errors'] = errors
            facts['path'] = str(Path(path).resolve())
            results.append(facts)
            page.close()
        browser.close()
    return results


def fingerprint(f):
    """一句人话描述这版的样子，加上能比较的数值。"""
    bg = f['bg'] if f['bg'] and f['bg'][3] > 0.5 else f['palette'][0]['rgb']
    accents = [c for c in f['palette'] if lch(c['rgb'])[1] > 0.06 and c['share'] > 0.004][:2]
    serif = '衬线标题' if f['headlineSerif'] else '无衬线标题'
    desc = f'{bg_class(bg)}底 {hexs(bg)}，{serif}（{f["display"] or "?"}），正文 {f["body"] or "?"}'
    if accents:
        desc += '，主色 ' + '/'.join(c['hex'] for c in accents)
    return {'bg': hexs(bg), 'bg_class': bg_class(bg), 'display': f['display'], 'body': f['body'],
            'serif': f['headlineSerif'], 'palette': f['palette'], 'layout': f['layout'], 'desc': desc}


def judge(f):
    red, yellow = [], []
    if f.get('fatal'):
        return [f'打不开：{f["fatal"]}'], []
    if not f['textTotal']:
        yellow.append('页面上没有可检测的文字（全是图/画布？）——以下结论只基于截图色板')
    if f['broken']:
        red.append(f'图裂了 {len(f["broken"])} 张：{f["broken"][:3]}')
    if f.get('holes'):
        red.append(f'空着的大框 {len(f["holes"])} 个（{"、".join(f"「{x}」" for x in f["holes"][:3])}）：看着像没做完。'
                   '生成一张，或用 fetch_images.py 取同类场景的真图放进去，见 references/materials.md')
    if f.get('cut'):
        yellow.append(f'首屏最大的字「{f["cut"]}」被屏幕底边切断了：有意留半截就别管，不然往上提或缩一档')
    if f['errors']:
        red.append(f'控制台报错 {len(f["errors"])} 条：{f["errors"][:2]}')
    if f['bodySmall']:
        red.append(f'正文字号低于下限 {len(f["bodySmall"])} 处：' + '、'.join(f'「{s["text"]}」{s["px"]:g}px' for s in f['bodySmall'][:3]))
    small = list({s['text']: s for s in f['small']}.values())   # 四台手机上同一句只算一次
    if len(small) >= 3:
        red.append(f'低于标签下限的文字 {len(small)} 处：' + '、'.join(f'「{s["text"]}」{s["px"]:g}px' for s in small[:4]))
    if f['relImgs']:
        yellow.append(f'相对路径图片 {len(f["relImgs"])} 张（{f["relImgs"][:2]}）：要双击打开的单文件交付，挪个目录就全裂，改成 base64 内嵌')
    # 三档：读不清的红灯；擦边的（3~4.5，大字 2~3）、靠描边投影撑着的、划掉的黄灯；96px 以上多半是装饰，只在快看不见时提一句
    low = {'red': [], 'near': [], 'ghost': []}
    for s in f['lowContrast']:
        k = ('ghost' if s['ratio'] < 1.6 else None) if s['px'] >= 96 else \
            'red' if s['ratio'] < (2 if s['large'] else 3) and not s['edged'] else 'near'
        if k:
            low[k].append(f'「{s["text"]}」{s["ratio"]}（{s["px"]:g}px）')
    say = lambda xs: '、'.join(list(dict.fromkeys(xs))[:4])  # noqa: E731
    if low['red']:
        red.append(f'对比度不够 {len(low["red"])} 处：{say(low["red"])}。普通字要到 4.5，24px 以上要到 3')
    if low['near']:
        yellow.append(f'对比度擦边 {len(low["near"])} 处：{say(low["near"])}。正文提到 4.5 以上更稳，次要标签可以留')
    if low['ghost']:
        yellow.append(f'超大字快看不见了：{say(low["ghost"])}。是装饰就留着，要读的就加深')

    chrome = []
    if len(f['eyebrows']) >= 3:
        chrome.append(f'全大写拉字距小标签 {len(f["eyebrows"])} 个（{"、".join(f["eyebrows"][:3])}）')
    if f['dots'] >= 2:
        chrome.append(f'「A · B · C」中点连接 {f["dots"]} 处')
    if f['emDashLabels']:
        chrome.append(f'「WORD — 片段」标签 {f["emDashLabels"]} 处')
    if f['arrows'] >= 2:
        chrome.append(f'链接/按钮尾巴加「→」{f["arrows"]} 处')
    if f['monoSmall'] >= 4:
        chrome.append(f'等宽小字标签 {f["monoSmall"]} 处')
    if chrome:
        yellow.append('模板装饰：' + '；'.join(chrome))
    if f['accentWord']:
        yellow.append(f'标题里只给一个词换色/斜体 {len(f["accentWord"])} 处（{"、".join(f"「{x}」" for x in f["accentWord"][:2])}）')
    if len(f['numbered']) >= 3:
        yellow.append(f'01/02/03 编号 {len(f["numbered"])} 个——内容真是序列吗？')
    row = device_row(f.get('devices') or [])
    if row:
        yellow.append(f'展示板：{row} 台一样大的手机排成一排——像一张表格，不像海报。换主次（主屏放大、其余错落）、'
                      '流程串联或局部特写，见 references/app-prototype.md「展示板」，起步可用 assets/showboard.jsx；三个方向的构图也要各不一样')
    if f['display'] and f['display'].lower() in ('inter', 'roboto', 'arial', 'helvetica', 'system-ui', '-apple-system'):
        yellow.append(f'标题字体是 {f["display"]}（UI 小字体当 display）')
    return red, yellow


def device_row(devs):
    """四台以上一样大、顶边齐平的手机：返回台数，否则 0。"""
    if len(devs) < 4:
        return 0
    ws = sorted(d['w'] for d in devs)
    med = ws[len(ws) // 2]
    same = [d for d in devs if abs(d['w'] - med) <= med * 0.04]
    rows = {}
    for d in same:
        k = next((y for y in rows if abs(y - d['y']) <= 24), d['y'])
        rows.setdefault(k, []).append(d)
    best = max((len(v) for v in rows.values()), default=0)
    return best if best >= 4 and best >= len(devs) * 0.6 else 0


def families(f):
    """这一版落在哪个常见外观家族里。只是描述，不是毛病：用来比三版、比账本。"""
    if f.get('fatal') or not f.get('palette'):
        return []
    out = []
    bg = f['bg'] if f['bg'] and f['bg'][3] > 0.5 else f['palette'][0]['rgb']
    cream = bg_class(bg) == '浅·暖纸'   # 必须是暖色相：浅冷灰（如 #DFEBE5）数值上也离奶油色很近，但不是这一类
    clay = any(dist(c['rgb'], CLAY) < 0.07 for c in f['palette']) or \
        any(dist([int(x) for x in k.split(',')], CLAY) < 0.07 for k in f['textColors'])
    if cream and (clay or f['headlineSerif']):
        parts = ['暖奶油底'] + (['赤陶/陶土色点缀'] if clay else []) + (['衬线大标题'] if f['headlineSerif'] else [])
        out.append('暖纸衬线·' + '＋'.join(parts) + '（也是 Claude 自己的配色）')
    L, C, _ = lch(bg)
    vivid = [c for c in f['palette'] if lch(c['rgb'])[1] > 0.15]
    if L < 0.2 and len(vivid) == 1:
        out.append(f'深底单点缀·近黑底＋单一亮色点缀（{vivid[0]["hex"]}）')
    if f['hairlines'] >= 8 and f['radiusTotal'] and f['radiusZero'] / f['radiusTotal'] > 0.9:
        out.append(f'细线报纸·1px 细线 {f["hairlines"]} 处、零圆角')
    if f['cardKit'] >= 4:
        out.append(f'卡片套件·同一圆角＋同一阴影重复 {f["cardKit"]} 次')
    return out


# ---------- 外观账本 ----------

def ledger_file():
    return _home.homes()[0] / 'ledger.jsonl'


def ledger_read(last=None):
    rows = [json.loads(l) for f in _home.files('ledger.jsonl') for l in f.read_text(encoding='utf-8').splitlines() if l.strip()]
    rows.sort(key=lambda r: r.get('date', ''))   # 两处合并后按日期排；同一天保持写入顺序
    return rows[-last:] if last else rows


def ledger_summary(rows):
    if not rows:
        return '外观账本是空的：第一次用，或以前交付没记过。收工命令 hd.py finish 会记上，下次就能主动避开。'
    lines = [f'最近 {len(rows)} 个交付的样子（新项目主动避开反复出现的那几样）：']
    for r in rows:
        lines.append(f'  {r["date"]} {r["project"]}：{r["desc"]}' + (f'　// {r["note"]}' if r.get('note') else ''))
    n = len(rows)
    tally = {}
    for r in rows:
        for k in (r['bg_class'] + '底', '衬线标题' if r['serif'] else '无衬线标题', '字体 ' + (r['display'] or '?')):
            tally[k] = tally.get(k, 0) + 1
    rep = [f'{k} {v}/{n}' for k, v in sorted(tally.items(), key=lambda x: -x[1]) if v >= max(2, n * 0.5)]
    if rep:
        lines.append('反复出现：' + '、'.join(rep) + '——这次至少有一个方向别再落在这里')
    return '\n'.join(lines)


def accents_differ(p, q):
    """整体色板接近，常常只是因为两版都被大面积浅底（或 App 展示板＋黑机身）占满。
    这时再看有彩度的那几块：一边有成片彩色、另一边没有，或两边的彩色本身差得远，就不是同一套色。"""
    def acc(x):
        return [c for c in x if lch(c['rgb'])[1] > 0.04 and c['share'] >= 0.02]
    ap, aq = acc(p), acc(q)
    sp, sq = sum(c['share'] for c in ap), sum(c['share'] for c in aq)
    if bool(ap) != bool(aq):
        return max(sp, sq) >= 0.08
    return bool(ap) and palette_distance(ap, aq) >= 0.08


def similar(a, b, brand=False, ignore_layout=False):
    """返回两版撞在哪里（空表示没撞）。brand=颜色字体受品牌约束，只比骨架；ignore_layout=App 多机并排这类骨架天然相同的形态。"""
    hits = []
    if a.get('blank') or b.get('blank'):
        return ['有一版截图是空白，没法比（先确认页面能渲染出来）'], 1.0, 0.0
    pd = palette_distance(a['palette'], b['palette'])
    lc = corr(a['layout'], b['layout'])
    if pd < 0.06 and not brand and not accents_differ(a['palette'], b['palette']):
        hits.append(f'色板几乎相同（距离 {pd}）')
    if lc > 0.55 and not ignore_layout:
        hits.append(f'版式骨架高度相似（相关 {lc:.2f}）')
    def hue(fp):
        h = fp.get('bg') or ''
        return lch(tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)))[2] if len(h) == 7 else None
    ha, hb = hue(a), hue(b)
    # 「有色」是个大类：红底和黄底都在里面。有色底要色相也接近（40° 内）才算同一种底
    far_hue = '有色' in (a['bg_class'] or '') and ha is not None and hb is not None and min(abs(ha - hb), 360 - abs(ha - hb)) > 40
    if not brand and not far_hue and a['bg_class'] == b['bg_class'] and a['serif'] == b['serif'] and (a['display'] or '').lower() == (b['display'] or '').lower():
        hits.append(f'同一底色类＋同一标题字体（{a["bg_class"]}、{a["display"]}）')
    return hits, pd, lc


# ---------- 命令 ----------

def cmd_check(a, res=None):   # res：已经量好的结果，hd.py 一次浏览器供三条命令用
    res = res or collect(a.files, a.viewport, a.min_body, a.min_label)
    worst = 0
    out = []
    for f in res:
        red, yellow = judge(f)
        fp = fingerprint(f) if not f.get('fatal') else {'desc': '（打不开）'}
        worst = max(worst, 1 if red else 0)
        out.append({'path': f['path'], 'red': red, 'yellow': yellow, 'families': families(f), 'look': fp['desc']})
        if not a.json:
            print(f'\n■ {f["path"]}\n  样子：{fp["desc"]}')
            for r in red:
                print(f'  🔴 {r}')
            for y in yellow:
                print(f'  🟡 {y}')
            for i in families(f):
                print(f'  ℹ️  外观家族 {i}')
            if not red and not yellow:
                print('  ✓ 没有红灯，也没有模板装饰')
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    elif any(o['yellow'] for o in out):
        print('\n🟡 模板装饰是顺手的小动作：brief 要这样就照做，否则删掉那个结构（比如整行小标签），换个符号躲过检测不算改。'
              '\nℹ️  外观家族不用改，它只在 compare / ledger check 里有意义。')
    return worst


def cmd_compare(a, res=None):
    given = bool(res)
    res = res or collect(a.files, a.viewport, a.min_body, a.min_label)
    failed = [f for f in res if f.get('fatal')]
    if failed:
        for f in failed:
            print(f'打不开，无法完成比较：{f["path"]}：{f["fatal"]}')
        return 2
    fps = [fingerprint(f) for f in res]
    names = [Path(f['path']).name for f in res]
    if not given:   # hd.py 里体检已经打印过每版的样子
        print('三方向外观：')
        for n, fp in zip(names, fps):
            print(f'  {n}：{fp["desc"]}')
    bad = 0
    for i in range(len(fps)):
        for j in range(i + 1, len(fps)):
            hits, pd, lc = similar(fps[i], fps[j], a.brand, a.ignore_layout)
            print(f'  {names[i]} ↔ {names[j]}：色板距离 {pd}，骨架相关 {lc:.2f}' + (f' → 撞了：{"；".join(hits)}' if hits else ''))
            bad += bool(hits)
    if len(fps) >= 3 and len({fp['bg_class'] for fp in fps}) == 1 and not a.brand:
        print(f'  🟡 三版底色是同一类（{fps[0]["bg_class"]}）——用户看到的是同一种气质的三个变体')
        bad += 1
    fams = [{x.split('·')[0] for x in families(f)} for f in res]
    shared = set.intersection(*fams) if len(fams) >= 3 else set()
    if shared and not a.brand:
        print(f'  🟡 三版落在同一个外观家族（{"、".join(sorted(shared))}）——留一两版在里面没关系，三版都在就是一种气质的三个变体')
        bad += 1
    print('  ✓ 三版拉开了' if not bad else '  → 撞了的那版回到方向卡重做：换骨架或换来源，不是换颜色')
    return 1 if bad else 0


def cmd_ledger(a, res=None):
    if a.action == 'add':
        if not a.files or not a.project:
            print('用法：design_lint.py ledger add final.html --project 名字 [--note "…"]', file=sys.stderr)
            return 2
        f = (res or collect(a.files[:1], a.viewport, a.min_body, a.min_label))[0]
        if f.get('fatal'):
            print(f'打不开，没记账：{f["fatal"]}', file=sys.stderr)
            return 2
        fp = fingerprint(f)
        p = Path(a.files[0]).resolve().parent
        if p.name == 'design-demos':
            p = p.parent
        row = {'date': date.today().isoformat(), 'project': a.project, 'project_dir': str(p), 'file': f['path'],
               'note': a.note or '', **{k: fp[k] for k in ('desc', 'bg', 'bg_class', 'display', 'body', 'serif', 'palette', 'layout')}}
        def write(path):
            with path.open('a', encoding='utf-8') as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + '\n')
        f_, note = _home.save('ledger.jsonl', write)
        print(f'已记账 → {f_}{note}\n  {a.project}：{fp["desc"]}')
        return 0
    rows = ledger_read(a.last)
    if a.action == 'check':
        if not rows:
            print(ledger_summary(rows))
            return 0
        collected = res or collect(a.files, a.viewport, a.min_body, a.min_label)
        failed = [f for f in collected if f.get('fatal')]
        if failed:
            for f in failed:
                print(f'打不开，无法完成查账：{f["path"]}：{f["fatal"]}')
            return 2
        res = collected
        if not res:
            print('没有可比较的文件', file=sys.stderr)
            return 2
        bad = 0
        for f in res:
            fp = fingerprint(f)
            clash = [(r, similar(fp, r)[0]) for r in rows]
            clash = [(r, h) for r, h in clash if h]
            print(f'■ {Path(f["path"]).name}：{fp["desc"]}')
            for r, h in clash:
                print(f'  🟡 和 {r["date"]} {r["project"]} 撞了：{"；".join(h)}')
            bad += bool(clash)
        if bad == len(res):
            print('→ 所有方向都和最近的项目撞了：至少让一个方向彻底离开最近反复出现的样子')
        return 1 if bad == len(res) else 0
    print(ledger_summary(rows))
    return 0


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):   # Windows 控制台默认不是 UTF-8，别让一个 emoji 把体检打崩
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass
    p = argparse.ArgumentParser(description='只量事实的设计体检 + 外观指纹')
    sub = p.add_subparsers(dest='cmd', required=True)

    def common(sp):
        sp.add_argument('--viewport', default='1440x900', type=lambda s: tuple(int(x) for x in s.lower().split('x')))
        sp.add_argument('--min-body', type=float, default=14, help='正文最小字号；deck 24；手机上看的 1080 宽长图 36')
        sp.add_argument('--min-label', type=float, default=12, help='标签注释最小字号；deck 16；手机上看的 1080 宽长图 28')
        sp.add_argument('--brand', action='store_true', help='compare：颜色字体受品牌约束，只比骨架')
        sp.add_argument('--ignore-layout', action='store_true', help='compare：App 多机并排等骨架天然相同的形态')
        sp.add_argument('--json', action='store_true')
    c = sub.add_parser('check')
    c.add_argument('files', nargs='+')
    common(c)
    c = sub.add_parser('compare')
    c.add_argument('files', nargs='+')
    common(c)
    c = sub.add_parser('ledger')
    c.add_argument('action', nargs='?', choices=['list', 'add', 'check'], default='list')
    c.add_argument('files', nargs='*')
    c.add_argument('--project')
    c.add_argument('--note')
    c.add_argument('--last', type=int, default=8)
    common(c)
    a = p.parse_args(argv)
    return {'check': cmd_check, 'compare': cmd_compare, 'ledger': cmd_ledger}[a.cmd](a)


if __name__ == '__main__':
    sys.exit(main())
