#!/usr/bin/env node
/**
 * gen_deck_thumbs.mjs — 给 deck_index.html 的「无限画廊」概览生成每页缩略图。
 *
 * 只有要用画廊时才跑；默认的网格概览直接显示真实子页面，不需要缩略图。
 * 画廊要平铺上百个瓦片，全用 iframe 会卡死，所以 deck_index.html 在缺缩略图时会退回网格。
 *
 * 用法（依赖没装过就先 npm install --prefix <skill 目录>；sharp 可选，没有就让浏览器直接按尺寸截）：
 *   node "$HD/scripts/gen_deck_thumbs.mjs" --slides slides --out thumbs [--width 1600] [--quality 86]
 *
 * 然后给 MANIFEST 每项加 thumb，并设 window.DECK_OVERVIEW = 'gallery'：
 *   { file: "slides/01-cover.html", thumb: "thumbs/01-cover.jpg", label: "封面" }
 */
import { chromium } from 'playwright';
import fs from 'fs';
import path from 'path';

const arg = (n, d) => { const i = process.argv.indexOf('--' + n); return i > -1 && process.argv[i + 1] ? process.argv[i + 1] : d; };
const slidesDir = arg('slides', 'slides');
const outDir = arg('out', 'thumbs');
const width = parseInt(arg('width', '1600'), 10);
const quality = parseInt(arg('quality', '86'), 10);
const W = parseInt(arg('canvas-w', '1920'), 10);
const H = parseInt(arg('canvas-h', '1080'), 10);

if (!fs.existsSync(slidesDir)) { console.error('找不到 slides 目录: ' + slidesDir); process.exit(1); }
fs.mkdirSync(outDir, { recursive: true });
const files = fs.readdirSync(slidesDir).filter(f => f.endsWith('.html')).sort();
if (!files.length) { console.error('slides 目录里没有 .html'); process.exit(1); }

const browser = await chromium.launch().catch(() => chromium.launch({ channel: 'chrome' })).catch(() => chromium.launch({ channel: 'msedge' }));  // 没下载 Playwright 浏览器时借用户已装的 Chrome / Edge
const sharp = await import('sharp').then(m => m.default).catch(() => null);
const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: sharp ? 1 : width / W });
let ok = 0;
for (const f of files) {
  const base = f.replace(/\.html$/, '');
  const out = path.join(outDir, base + '.jpg');
  try {
    await page.goto('file://' + path.resolve(slidesDir, f), { waitUntil: 'load' });
    await page.waitForTimeout(2800);                 // 等 webfont / 图片 paint
    if (sharp) {
      const buf = await page.screenshot({ type: 'png', clip: { x: 0, y: 0, width: W, height: H } });
      await sharp(buf).resize(width).jpeg({ quality }).toFile(out);
    } else {
      await page.screenshot({ path: out, type: 'jpeg', quality, clip: { x: 0, y: 0, width: W, height: H } });
    }
    ok++; console.log('[ok] ' + out);
  } catch (e) { console.error('[FAIL] ' + f + ': ' + e.message); }
}
await browser.close();
console.log(`\n=== ${ok}/${files.length} 张缩略图 → ${outDir}/ ===`);
console.log('在 index.html 的 MANIFEST 每项加 thumb: "' + outDir + '/<同名>.jpg"（仅画廊模式用到）');
