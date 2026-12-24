"""style.py：92 个编号、样张文件、总览图格子、looks.json 对得上；轮盘会避开最近交付的同类。"""
import contextlib
import io
import json
import sys
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import style  # noqa: E402

SPEC = ROOT / 'assets' / 'style-specimens'
ENTRIES = style.load()


def row(key, note=''):
    look = style.looks()[key]
    return {**look, 'layout': [0.0] * 640, 'project': '上一个', 'note': note}


def quiet(fn, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        return fn(*args), out.getvalue()


class Style(unittest.TestCase):
    def test_numbers_match_files(self):
        count = {s: sum(k.startswith(s + '-') for k in ENTRIES) for s in style.SECTIONS}
        self.assertEqual(count, {'web': 20, 'ppt': 20, 'info': 20, 'app': 12, 'xhs': 8, 'east': 12})
        for s in style.SECTIONS:
            files = sorted(p.stem for p in (SPEC / s).glob('*.html'))   # 总览图按这个顺序拼格子
            self.assertEqual([e['html'].stem for k, e in ENTRIES.items() if k.startswith(s + '-')], files)
        for k, e in ENTRIES.items():
            self.assertTrue(e['jpg'].exists() and e['html'].exists(), k)
            self.assertEqual(k, f'{e["html"].parent.name}-{e["html"].stem[:2]}')
            for field in ('参考', '适配', '视觉DNA', 'HTML实现', '字体', '样张'):
                self.assertTrue(any(x.startswith(f'- {field}:') for x in e['lines']), (k, field))

    def test_looks_cover_every_entry(self):
        self.assertEqual(set(json.loads((SPEC / 'looks.json').read_text(encoding='utf-8'))), set(ENTRIES))

    def test_draw_skips_recent_look(self):
        now = datetime(2026, 1, 1, 10, 0, 11)   # 秒 11 → web-12
        self.assertEqual(quiet(style.cmd_draw, 'web', ENTRIES, now, [])[0][0], 'web-12')
        got, out = quiet(style.cmd_draw, 'web', ENTRIES, now, [row('web-12')])
        self.assertNotEqual(got[0], 'web-12')
        self.assertIn('跳过 web-12', out)

    def test_draw_skips_by_note(self):
        self.assertTrue(style.clash('web-01', None, [row('ppt-03', note='风格 web-01')]))

    def test_draw_counts(self):
        for sec, n in (('xhs', 2), ('east', 1), ('app', 2)):
            got, _ = quiet(style.cmd_draw, sec, ENTRIES, datetime(2026, 1, 1, 8, 8, 8), [])
            self.assertEqual((len(got), len(set(got))), (n, n), sec)

    def test_alias_and_unknown(self):
        self.assertEqual(quiet(style.main, ['deck-3', 'web7'])[0], 0)
        self.assertEqual(quiet(style.main, ['web-99'])[0], 2)
        with self.assertRaises(SystemExit):
            quiet(style.section, 'poster')


if __name__ == '__main__':
    unittest.main()
