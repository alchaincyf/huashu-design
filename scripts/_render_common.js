/**
 * render-video.js 和 render-video-seek.js 共用的几件事：找 playwright、长片渲染前查方向确认、清掉页面自带边距。
 */
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');

// 依次找：正常解析 → 全局 npm 目录 → Python 版 playwright 自带的那份（本 skill 的截图和体检用的就是它，不用再装一遍）
function loadPlaywright() {
  const run = (cmd, args) => {
    const r = spawnSync(cmd, args, { encoding: 'utf8', shell: process.platform === 'win32' && cmd === 'npm' });
    return (r.stdout || '').trim();
  };
  const py = 'import os,playwright;print(os.path.join(os.path.dirname(playwright.__file__),"driver","package"))';
  const places = [
    () => 'playwright',
    () => path.join(run('npm', ['root', '-g']), 'playwright'),
    () => run('python3', ['-c', py]) || run('python', ['-c', py]),
  ];
  for (const place of places) {
    try { const m = require(place()); if (m && m.chromium) return m; } catch (e) { /* 试下一处 */ }
  }
  console.error('✗ 找不到 playwright。装一次即可：npm install -g playwright && npx playwright install chromium');
  process.exit(1);
}

// 长片返工很贵：≥45 秒先确认用户选过方向（或明说跳过）。查 HTML 所在目录及上两级。
function designGate(dir, duration) {
  if (!(duration >= 45) || process.env.SKIP_DESIGN_GATE === '1') return;
  const dirs = [dir, path.join(dir, '..'), path.join(dir, '..', '..')];
  if (dirs.some(d => fs.existsSync(path.join(d, 'direction-approved.md')))) return;
  console.error(`✗ 这支片子 ${duration} 秒，但 ${dir} 及上两级目录里没有 direction-approved.md，先不渲。`);
  console.error('  长片渲完再改方向代价很大：把展示过的方向、截图路径和用户选择的原话写进这个文件，再重跑。');
  console.error('  用户明说不用选方向：命令前加 SKIP_DESIGN_GATE=1。');
  process.exit(2);
}

// 浏览器默认 8px 边距、页面自己写的 body padding 都会被截进画面，渲染时统一清零
const RESET_CSS = 'html, body { margin: 0 !important; padding: 0 !important; overflow: hidden !important; }';
async function injectReset(context) {
  await context.addInitScript(css => {
    const add = () => {
      const s = document.createElement('style');
      s.setAttribute('data-inject', 'render-video-reset');
      s.textContent = css;
      (document.head || document.documentElement).appendChild(s);
    };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', add, { once: true });
    else add();
  }, RESET_CSS);
}

module.exports = { loadPlaywright, designGate, injectReset };
