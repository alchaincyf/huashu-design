"""offline.py：CDN 的 React＋Babel 页面要能转成断网可开的单文件（测试本身不联网：库走 skill 自带副本）。"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / 'offline.py'

try:
    import playwright  # noqa: F401
    HAVE_PW = True
except ImportError:
    HAVE_PW = False


@unittest.skipUnless(HAVE_PW, '需要 playwright')
class Offline(unittest.TestCase):
    def test_babel_page_goes_offline(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / 'o.html'
            r = subprocess.run([sys.executable, str(SCRIPT), str(HERE / 'fixtures' / 'offline_jsx.html'), '-o', str(out)],
                               capture_output=True, text=True, timeout=180)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            html = out.read_text(encoding='utf-8')
            self.assertNotIn('text/babel', html)
            self.assertNotIn('unpkg.com', html)
            self.assertNotIn('Babel.transform', html)      # Babel 本体没被带进来
            self.assertLess(out.stat().st_size, 400 * 1024)
            self.assertIn('像素差', r.stdout)
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                b = pw.chromium.launch()
                pg = b.new_page()
                pg.route('**/*', lambda x: x.abort() if x.request.url.startswith('http') else x.continue_())
                pg.goto(out.as_uri())
                pg.wait_for_selector('text=今天还剩 12 杯')
                pg.click('text=今天还剩 12 杯')
                pg.wait_for_selector('text=今天还剩 11 杯')
                b.close()

    def test_inline_local_embeds_local_script_and_css_for_standalone_delivery(self):
        with tempfile.TemporaryDirectory() as d:
            src_dir, iso_dir = Path(d) / 'src', Path(d) / 'isolated'
            src_dir.mkdir()
            iso_dir.mkdir()
            motion = (HERE.parent.parent / 'assets' / 'picture-pages' / 'motion.js').read_text(encoding='utf-8')
            (src_dir / 'motion.js').write_text(motion, encoding='utf-8')
            (src_dir / 'theme.css').write_text('body{background:#112233;color:#fff}', encoding='utf-8')
            page = src_dir / 'index.html'
            page.write_text('<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="theme.css">'
                            '<body><h1>独立交付</h1><script src="motion.js"></script></body>', encoding='utf-8')
            out = iso_dir / 'index.offline.html'
            r = subprocess.run([sys.executable, str(SCRIPT), str(page), '--inline-local', '-o', str(out)],
                               capture_output=True, text=True, timeout=180)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            html = out.read_text(encoding='utf-8')
            self.assertNotIn('src="motion.js"', html)
            self.assertNotIn('href="theme.css"', html)
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                b = pw.chromium.launch()
                pg = b.new_page()
                failed, errs = [], []
                pg.on('requestfailed', lambda req: failed.append(req.url))
                pg.on('pageerror', lambda e: errs.append(str(e)))
                pg.goto(out.as_uri(), wait_until='load')
                self.assertTrue(pg.evaluate('document.documentElement.classList.contains("js")'))
                self.assertEqual(pg.evaluate('getComputedStyle(document.body).backgroundColor'), 'rgb(17, 34, 51)')
                self.assertEqual((failed, errs), ([], []))
                b.close()

    def test_inline_local_keeps_defer_media_and_import(self):
        with tempfile.TemporaryDirectory() as d:
            src, iso = Path(d) / 'src', Path(d) / 'iso'
            (src / 'css').mkdir(parents=True)
            iso.mkdir()
            (src / 'app.js').write_text('document.querySelector("h1").textContent = "脚本跑了"', encoding='utf-8')
            (src / 'print.css').write_text('h1{display:none}', encoding='utf-8')
            (src / 'css/a.css').write_text('@import "b.css";', encoding='utf-8')
            (src / 'css/b.css').write_text('h1{color:rgb(1,2,3)}', encoding='utf-8')
            page = src / 'index.html'
            page.write_text('<!doctype html><html><head><meta charset="utf-8"><script defer src="app.js"></script>'
                            '<link rel="stylesheet" href="print.css" media="print"><link rel="stylesheet" href="css/a.css"></head>'
                            '<body><h1>原字</h1></body></html>', encoding='utf-8')
            from playwright.sync_api import sync_playwright
            for out, color in ((src / 'index.offline.html', 'rgb(1, 2, 3)'), (iso / 'index.html', 'rgb(0, 0, 0)')):
                r = subprocess.run([sys.executable, str(SCRIPT), str(page), '--inline-local', '-o', str(out)],
                                   capture_output=True, text=True, timeout=180)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn('@import', r.stdout)   # 嵌不进去的要说出来
                with sync_playwright() as pw:
                    b = pw.chromium.launch()
                    pg = b.new_page()
                    pg.goto(out.as_uri(), wait_until='load')
                    got = pg.evaluate('(h => [h.textContent, getComputedStyle(h).display, getComputedStyle(h).color])(document.querySelector("h1"))')
                    b.close()
                self.assertEqual(got, ['脚本跑了', 'block', color])


if __name__ == '__main__':
    unittest.main()
