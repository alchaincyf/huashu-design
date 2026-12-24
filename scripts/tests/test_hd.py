"""hd.py、_home.py、fetch_images.py：三条命令的分流和兜底。不联网。"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import _home  # noqa: E402
import design_lint as dl  # noqa: E402
import fetch_images as fi  # noqa: E402
import hd  # noqa: E402
import learn  # noqa: E402

FX = HERE / 'fixtures'


def quiet(fn, *args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        rc = fn(*args)
    return rc, buf.getvalue()


class Tmp(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name).resolve()
        p = mock.patch.dict(os.environ, {'HUASHU_DESIGN_HOME': str(self.d / 'home')})
        p.start()
        self.addCleanup(p.stop)


class Finish(Tmp):
    def page(self, name='index.html', body=None):
        f = self.d / name
        f.write_text(body or (FX / 'lint_clean.html').read_text(encoding='utf-8'), encoding='utf-8')
        return f

    def log(self, name, worst='首屏标题太松'):
        with (self.d / 'polish-log.md').open('a', encoding='utf-8') as fh:
            fh.write(f'\n## {name} · 第 1 轮 · 2026-12-24\n\n最伤的三处：\n1. {worst}\n2. \n3. \n\n这一轮改了什么：\n\n')

    def test_directory_is_finished_and_logged(self):
        self.page()
        self.log('index.html')
        self.log('dir-2.html', worst='')     # 没选中的方向稿空着，不拦交付
        rc, out = quiet(hd.main, ['finish', str(self.d), '--kind', 'web', '--project', '测试'])
        self.assertEqual(rc, 0, out)
        self.assertIn('不用另打', out)        # 没有外链就不多生成一个文件
        self.assertEqual([r['project'] for r in dl.ledger_read()], ['测试'])

    def test_red_light_stops_before_offline_and_ledger(self):
        f = self.page('bad.html', (FX / 'lint_broken.html').read_text(encoding='utf-8'))
        self.log('bad.html')
        rc, out = quiet(hd.main, ['finish', str(f), '--kind', 'web', '--project', '测试'])
        self.assertEqual(rc, 1)
        self.assertIn('🔴', out)
        self.assertFalse((self.d / 'bad.offline.html').exists())
        self.assertEqual(dl.ledger_read(), [])

    def test_unpolished_page_is_refused(self):
        self.log('别的页.html')
        self.assertEqual(hd.polished(self.page())[0], 1)

    def test_pptx_skips_html_checks(self):
        f = self.d / 'a.pptx'
        f.write_bytes(b'x')
        self.log('a.pptx')
        seen = []

        def fake(script, *args, **kw):
            seen.append(script)
            return 0, '✓ a.pptx：1 轮'
        with mock.patch.object(hd, 'run', fake), mock.patch.object(hd, 'measure', side_effect=AssertionError):
            rc, out = quiet(hd.main, ['finish', str(f), '--kind', 'deck', '--project', '测试'])
        self.assertEqual(rc, 0, out)
        self.assertEqual(seen, ['pptx_preview.py', 'polish.py'])

    def test_missing_file_is_a_usage_error(self):
        self.assertEqual(quiet(hd.main, ['finish', str(self.d / 'no.html'), '--kind', 'web', '--project', 'x'])[0], 2)

    def test_what_needs_an_offline_copy(self):
        for body, want in (('<style>a{color:red}</style><img src="data:image/png;base64,AA">', ''),
                           ('<script src="https://unpkg.com/x.js"></script>', 'yes'),
                           ('<img src="assets/a.jpg">', 'yes'),
                           ('<div style="background:url(assets/a.jpg)">', 'yes'),
                           ('<script>window.DECK_MANIFEST = [{file:"slides/1.html"}]</script>', 'deck')):
            self.assertEqual(hd.needs_offline(self.page('o.html', body)), want, body)


class Steps(Tmp):
    def test_a_broken_step_is_one_line_not_a_stack(self):
        rc, out = hd.run('不存在的脚本.py')
        self.assertNotIn('Traceback', out)
        rc, out = hd.call(lambda: 1 / 0)
        self.assertEqual(rc, 0)
        self.assertEqual(len(out.splitlines()), 1)

    def test_version_check_stays_offline_when_stamp_cannot_be_written(self):
        (self.d / '.git').mkdir()
        (self.d / '.last-update-check').mkdir()   # 目录占住这个名字：读写都会失败
        with mock.patch.object(hd, 'ROOT', self.d), mock.patch.object(hd.subprocess, 'run', side_effect=AssertionError('不该联网')):
            self.assertEqual(hd.new_version(), '')

    def test_version_check_reports_once_a_month(self):
        (self.d / '.git').mkdir()
        (self.d / 'SKILL.md').write_text('metadata:\n  version: "4.0.0"\n', encoding='utf-8')
        got = mock.Mock(returncode=0, stdout='abc\trefs/tags/v4.10.0\nabc\trefs/tags/v4.2.0\n')
        with mock.patch.object(hd, 'ROOT', self.d), mock.patch.object(hd.subprocess, 'run', return_value=got) as r:
            self.assertIn('v4.10.0', hd.new_version())
            self.assertEqual(hd.new_version(), '')
            self.assertEqual(r.call_count, 1)
        self.assertEqual((self.d / '.last-update-check').read_text(encoding='utf-8').split(), [date.today().isoformat(), 'ok'])


class Home(unittest.TestCase):
    """主目录写不了：读仍看得到主目录里的，写落到工作区。"""

    def test_falls_back_to_workspace_and_reads_both(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t).resolve()
            main, here = t / 'u' / '.huashu-design', t / 'w' / '.huashu-design'
            main.mkdir(parents=True)
            (t / 'w').mkdir()
            (main / 'experience.md').write_text('# x\n\n## L7 · 2026-01-01 · preference · topics: web\n\n- 原话：「主目录里的」\n', encoding='utf-8')
            main.chmod(0o555)
            (main / 'experience.md').chmod(0o444)
            self.addCleanup(lambda: main.exists() and main.chmod(0o755))
            env = {k: v for k, v in os.environ.items() if k != 'HUASHU_DESIGN_HOME'}
            with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(_home, 'homes', return_value=[main, here]):
                msg = learn.add_entry('preference', 'web', '「工作区里的」', '测试')
                self.assertIn('主目录写不了', msg)
                self.assertIn('L8', msg)               # 编号接着主目录里的往下排
                out = learn.recall(['web'])
                self.assertIn('主目录里的', out)
                self.assertIn('工作区里的', out)
            self.assertEqual((here / '.gitignore').read_text(encoding='utf-8').strip(), '*')
            main.chmod(0o755)

    def test_env_wins(self):
        with mock.patch.dict(os.environ, {'HUASHU_DESIGN_HOME': '/x/y'}):
            self.assertEqual(_home.homes(), [Path('/x/y')])


class Brief(Tmp):
    def test_other_media_preferences_are_counted_not_listed(self):
        learn.add_entry('preference', 'web,color', '「网页要大胆」', '对话', todo='放大字号')
        learn.add_entry('preference', 'deck', '「幻灯片要安静」', '对话')
        learn.add_entry('preference', 'direction', '「别像AI」', '对话')
        out = learn.brief(['web', '修鞋'])
        self.assertIn('网页要大胆', out)
        self.assertIn('放大字号', out)
        self.assertIn('别像AI', out)
        self.assertNotIn('幻灯片要安静', out)
        self.assertIn('1 条只讲别的媒介', out)
        self.assertNotIn('证据', out)


class FetchImages(Tmp):
    ITEMS = [{'q': 'awl', 'title': f'Awl {k}.jpg', 'w': 800, 'h': 600, 'url': f'https://img.test/{k}.jpg', 'thumb': f'https://img.test/t{k}.jpg',
              'license': 'CC0', 'author': 'A', 'page': 'https://img.test/p'} for k in range(8)]

    def setUp(self):
        super().setUp()
        from PIL import Image
        buf = io.BytesIO()
        Image.new('RGB', (320, 240), (180, 40, 40)).save(buf, 'JPEG')
        self.jpg = buf.getvalue()

    def cli(self, *args):
        with mock.patch.object(sys, 'argv', ['fetch_images.py', '--out', str(self.d / 'img'), *args]):
            return quiet(fi.main)

    def test_look_then_take(self):
        asked = []

        def fake(url, **kw):
            asked.append(url)
            if url.endswith('t3.jpg'):
                raise RuntimeError('404')      # 一张缩略图挂了，不影响其他
            return self.jpg, 'image/jpeg'
        with mock.patch.object(fi, 'search', return_value=self.ITEMS), mock.patch.object(fi, 'get', fake):
            rc, out = self.cli('--query', 'awl', '--look')
            self.assertEqual(rc, 0, out)
            self.assertTrue((self.d / 'img' / '_候选.jpg').exists())
            self.assertEqual(len(json.loads((self.d / 'img' / '_候选.json').read_text(encoding='utf-8'))), 8)
            self.assertTrue(all('/t' in u for u in asked))      # 看的时候不下原图
            asked.clear()
            rc, out = self.cli('--take', '3', '7')
        self.assertEqual(rc, 0, out)
        self.assertEqual(asked, ['https://img.test/2.jpg', 'https://img.test/6.jpg'])
        self.assertEqual((self.d / 'img' / '图片来源.md').read_text(encoding='utf-8').count('CC0'), 2)

    def test_take_out_of_range_or_before_look(self):
        self.assertEqual(self.cli('--take', '1')[0], 2)
        (self.d / 'img' / '_候选.json').write_text(json.dumps(self.ITEMS), encoding='utf-8')
        self.assertEqual(self.cli('--take', '99')[0], 2)

    def test_threads_still_queue_per_host(self):
        fi._last.clear()
        starts = []

        class R:
            headers = {'Content-Type': 'image/jpeg'}
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b'x'
        import time
        from concurrent.futures import ThreadPoolExecutor
        with mock.patch.object(fi.urllib.request, 'urlopen', lambda *a, **k: (starts.append(time.time()), R())[1]):
            with ThreadPoolExecutor(4) as ex:
                list(ex.map(lambda k: fi.get(f'https://q.test/{k}', gap=0.05), range(4)))
        starts.sort()
        self.assertGreater(starts[-1] - starts[0], 0.12)


if __name__ == '__main__':
    unittest.main()
