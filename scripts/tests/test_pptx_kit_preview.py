"""pptx_kit.py 写出来的文件、pptx_preview.py 报的事实、deck 逐页截图和多文件转 PPTX。

python3 -m unittest discover -s scripts/tests -p test_pptx_kit_preview.py -v
不依赖 LibreOffice：只查事实，不渲染。
"""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "assets")]

import polish  # noqa: E402
import pptx_preview  # noqa: E402

try:
    from PIL import Image  # noqa: E402
    from pptx import Presentation  # noqa: E402
    from pptx.util import Inches, Pt  # noqa: E402
    from pptx_kit import Kit  # noqa: E402
    HAVE_PPTX = True
except ImportError:
    HAVE_PPTX = False

try:
    import playwright  # noqa: F401
    HAVE_PW = True
except ImportError:
    HAVE_PW = False

COLORS = dict(dk1="101B2B", lt1="FFFFFF", dk2="0B3B5A", lt2="DDE6EC", accent1="1668A8", accent2="F0642F")


@unittest.skipUnless(HAVE_PPTX, "需要 python-pptx 和 pillow")
class KitAndFacts(unittest.TestCase):
    def test_kit_deck_is_native_and_clean(self):
        with tempfile.TemporaryDirectory() as d:
            Image.new("RGB", (400, 300), (20, 90, 60)).save(Path(d) / "a.png")
            k = Kit(COLORS, number={})
            s = k.slide(bg="dk2", notes="开场")
            pic = k.image(s, Path(d) / "a.png", 0, 0, 5, 7.5, focus=(0, .5), alt="样图")
            self.assertAlmostEqual(pic.crop_left, 0)
            self.assertAlmostEqual(pic.crop_right, .5, places=3)
            s = k.slide("损耗降了4.4个百分点", notes="讲损耗")
            k.chart(s, "column", ["一", "四"], {"损耗": (.112, .068)}, .7, 1.7, 5, 5, colors=["accent1"], fmt="0.0%", highlight={0: "lt2"})
            k.chart(s, "line", ["一", "四"], {"订单": (120, 614)}, 6, 1.7, 6, 3, colors=["accent2"])
            f = Path(d) / "t.pptx"
            k.save(f)
            lines, red, yellow = pptx_preview.facts(f)
            self.assertEqual((red, yellow), ([], []))
            self.assertIn("原生图表 2 个；每页都有备注", lines[-1])
            self.assertIn("614", "".join(sh.chart._chartSpace.xml for sh in Presentation(f).slides[1].shapes if sh.has_chart))

    def test_facts_flag_small_missing_font_and_offpage(self):
        with tempfile.TemporaryDirectory() as d:
            p = Presentation()
            p.slide_width, p.slide_height = Inches(13.333), Inches(7.5)
            s = p.slides.add_slide(p.slide_layouts[6])
            for text, size, x, y in (("太小了", 6, 1, 1), ("跑到右边外面去了", 40, 12, 3)):
                r = s.shapes.add_textbox(Inches(x), Inches(y), Inches(6), Inches(1)).text_frame.paragraphs[0].add_run()
                r.text, r.font.size, r.font.name = text, Pt(size), "Arial"
            f = Path(d) / "bad.pptx"
            p.save(f)
            red = "\n".join(pptx_preview.facts(f)[1])
            for want in ("只有 6pt", "跑出画面", "中文没设字体"):
                self.assertIn(want, red)

    def test_template_mode_supports_default_titled_and_blank_slides(self):
        with tempfile.TemporaryDirectory() as d:
            tpl = Path(d) / "tpl.pptx"
            p = Presentation()
            p.slides.add_slide(p.slide_layouts[0])
            p.save(tpl)
            k = Kit(template=str(tpl))
            s1 = k.slide("使用模板默认标题页")
            s2 = k.slide()
            self.assertEqual(s1.shapes.title.text, "使用模板默认标题页")
            self.assertEqual((s1.slide_layout.name, s2.slide_layout.name), ("Title Only", "Blank"))   # 不能落到封面版和竖排版
            out = Path(d) / "from_tpl.pptx"
            k.save(out)
            self.assertEqual(len(Presentation(out).slides), 2)


@unittest.skipUnless(HAVE_PPTX and HAVE_PW, "需要 playwright、python-pptx 和 pillow")
class Deck(unittest.TestCase):
    """默认的多文件架构：看图要逐页截到，相同的页要报红；转 PPTX 每个文件一页，底色、渐变、备注都在。"""

    def test_multi_file_deck(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "slides").mkdir()
            page = "<!doctype html><meta charset=utf-8><style>body{margin:0;width:1920px;height:1080px;background:%s}</style><body><h1 style='font-size:120px'>%s</h1></body>"
            for n, (bg, t) in enumerate([("#0B3B5A", "封面"), ("linear-gradient(red,blue)", "渐变"), ("linear-gradient(red,blue)", "渐变")], 1):
                (d / "slides" / f"0{n}.html").write_text(page % (bg, t), encoding="utf-8")
            shell = (ROOT / "assets" / "deck_index.html").read_text(encoding="utf-8")
            entries = ",".join('{file:"slides/0%d.html",label:"%d"}' % (n, n) for n in (1, 2, 3))
            start = shell.index("window.DECK_MANIFEST = [") + len("window.DECK_MANIFEST = [")
            (d / "index.html").write_text(shell[:start] + entries + shell[shell.index("];", start):], encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = polish.main(["shot", str(d / "index.html"), "--wait", "200"])
            self.assertEqual(code, 1, out.getvalue())
            self.assertIn("幻灯片 3 页，每页 1920x1080", out.getvalue())
            self.assertIn("第 2 页和第 3 页截图完全一样", out.getvalue())

            (d / "notes.json").write_text(json.dumps(["第一页的话"]), encoding="utf-8")
            r = subprocess.run([sys.executable, str(ROOT / "scripts" / "pptx_from_rendered.py"), "--slides", str(d / "slides"),
                                "-o", str(d / "o.pptx"), "--notes", str(d / "notes.json")], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            slides = list(Presentation(d / "o.pptx").slides)
            self.assertEqual(len(slides), 3)
            self.assertEqual(str(slides[0].background.fill.fore_color.rgb), "0B3B5A")
            self.assertEqual(slides[0].notes_slide.notes_text_frame.text, "第一页的话")
            self.assertEqual([sh.shape_type for sh in slides[1].shapes].count(13), 1)      # 渐变底截成一张图


if __name__ == "__main__":
    unittest.main()
