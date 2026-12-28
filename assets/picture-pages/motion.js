// 整页骨架的动效：滚到哪、画面换到哪。只动 transform、opacity 和 clip-path；用户关了动画就停在最后一个样子
// 认这几个类名：.pin 是钉住的一段（高 220 到 320vh），里面 .stage 贴住屏幕；.swap 里几张图一张盖一张；
// .say 里几段字随进度换；.widen 从中间一小块拉到满版，字在 .cap；.tiles 里点哪格哪格撑开。交付成单文件时把这份内联进去
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const at = el => { const r = el.getBoundingClientRect(); return Math.min(1, Math.max(0, -r.top / Math.max(1, r.height - innerHeight))); };
function tick() {
  document.querySelectorAll('.pin').forEach(p => {
    const t = calm ? 1 : at(p), im = [...p.querySelectorAll('.swap img')], say = [...p.querySelectorAll('.say > *')];
    im.forEach((x, k) => x.style.opacity = k ? Math.min(1, Math.max(0, t * im.length * 1.15 - k)) : 1);          // 一张盖一张，最后留一段停稳
    const now = Math.min(say.length - 1, Math.floor(t * say.length));
    say.forEach((x, k) => x.classList.toggle('on', calm || k === now));
    const w = p.querySelector('.widen');
    if (w) {
      const k = Math.min(1, t * 1.4), cap = p.querySelector('.cap');
      w.style.clipPath = `inset(${22 * (1 - k)}% ${30 * (1 - k)}%)`;
      if (w.firstElementChild) w.firstElementChild.style.transform = `scale(${1.6 - .6 * k})`;
      if (cap) cap.style.opacity = calm ? 1 : Math.min(1, Math.max(0, t * 6 - 3));   // 图铺开了字才出来
    }
  });
}
addEventListener('scroll', () => requestAnimationFrame(tick), {passive: true}); addEventListener('resize', tick);
if (!calm) document.documentElement.classList.add('js');   // 没有这份脚本时，字全部照常显示
tick();
document.querySelectorAll('.tiles button').forEach(b => ['click', 'mouseenter', 'focus'].forEach(e => b.addEventListener(e, () => b.parentNode.querySelectorAll('button').forEach(x => x.classList.toggle('on', x === b)))));
