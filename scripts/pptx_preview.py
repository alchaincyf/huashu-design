#!/usr/bin/env python3
"""
pptx_preview.py — 给 PPTX 一双眼睛：渲成逐页 PNG＋接触表，顺手报几件能核对的事。

用法：
  python3 scripts/pptx_preview.py 汇报.pptx [--out 目录] [--pdf 备用.pdf] [--facts-only]
      一般不直接跑：`polish.py shot 汇报.pptx` 会调它，并把这一轮记进 polish-log.md。

渲染用本机的 LibreOffice，全程无界面、不抢前台。PPT 里写的字体这台机器没有时，只在临时副本里换成
本机的中文字体来预览，交付文件不动。
报的事实：每页最小字号、低于下限的字、字压字和出画、中文没设字体、图表是不是原生、有没有备注、相邻页是否一样。
字号下限和 HTML deck 同一把尺：画布宽按 1920 折算（13.333 英寸宽的页面上 1pt = 2px）。

依赖：python-pptx pillow，外加 pypdfium2 / PyMuPDF / poppler 任一种（PDF 转图）。
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

CJK = re.compile(r'[\u3400-\u9fff\uf900-\ufaff]')
WIDE = re.compile(r'[\u2e80-\u9fff\uf900-\ufaff\uff00-\uffef\u3000-\u303f]')
NO_OFFICE = """没找到能用的 LibreOffice，出不了图。请用户装一次（免费，约 1GB）：
  macOS   brew install --cask libreoffice      或从 libreoffice.org 下载
  Windows winget install TheDocumentFoundation.LibreOffice
  Linux   sudo apt install libreoffice-impress fonts-noto-cjk
装在别处就设环境变量 HD_SOFFICE=/完整/路径/soffice。装不了时：把 PPTX 发给用户，请他打开后截图回来，你照图改；
别用脚本去遥控 Keynote 或 PowerPoint，会抢走用户正在用的窗口。"""


# ── 渲染 ─────────────────────────────────────────────
def find_soffice():
    """PATH 里的 soffice 可能是个指向已卸载程序的空壳，所以每个候选都真跑一次 --version。"""
    cands = [os.environ.get('HD_SOFFICE'), shutil.which('soffice'), shutil.which('libreoffice'),
             '/Applications/LibreOffice.app/Contents/MacOS/soffice', str(Path.home() / 'Applications/LibreOffice.app/Contents/MacOS/soffice'),
             r'C:\Program Files\LibreOffice\program\soffice.com', '/usr/lib/libreoffice/program/soffice', '/snap/bin/libreoffice']

    def works(c):
        try:
            r = subprocess.run([c, '--version'], capture_output=True, text=True, timeout=30)
            return r.returncode == 0 and 'office' in r.stdout.lower()
        except (OSError, subprocess.SubprocessError):
            return False

    for c in cands:
        if c and (Path(c).exists()) and works(c):
            return c
    if sys.platform == 'darwin':
        try:
            r = subprocess.run(['mdfind', "kMDItemCFBundleIdentifier == 'org.libreoffice.script'"], capture_output=True, text=True, timeout=15)
            for app in r.stdout.splitlines():
                c = Path(app) / 'Contents/MacOS/soffice'
                if c.exists() and works(str(c)):
                    return str(c)
        except (OSError, subprocess.SubprocessError):
            pass
    return None


def font_swaps(names):
    """这台机器没有的字体 → 换成哪个来预览。查不到已装字体清单时（没有 fc-list）按系统猜。"""
    names = {n for n in names if n and not n.startswith('+')}
    default = {'darwin': 'Hiragino Sans GB', 'win32': 'Microsoft YaHei'}.get(sys.platform, 'Noto Sans CJK SC')
    try:
        have = subprocess.run(['fc-list', ':', 'family'], capture_output=True, text=True, timeout=30).stdout
        have = {f.strip().lower() for line in have.splitlines() for f in line.split(',')}
    except (OSError, subprocess.SubprocessError):
        have = set()
    if not have:
        missing_on = {'darwin': ('yahei', '雅黑', '等线', 'dengxian', 'pingfang', '苹方')}.get(sys.platform, () if sys.platform == 'win32' else ('yahei', '雅黑', '等线', 'pingfang', '苹方'))
        return {n: default for n in names if any(k in n.lower() for k in missing_on)}
    swaps = {}
    for n in names:
        if n.lower() in have:
            continue
        serif = any(k in n.lower() for k in ('宋', 'song', 'simsun', 'serif', '楷', 'kai'))
        pick = next((f for f in (['Songti SC', 'Noto Serif CJK SC'] if serif else []) if f.lower() in have), default)
        swaps[n] = pick
    return swaps


def deck_fonts(pptx):
    out = set()
    with zipfile.ZipFile(pptx) as z:
        for n in z.namelist():
            if n.startswith('ppt/') and n.endswith('.xml') and ('/slides/' in n or '/theme/' in n or '/slideLayouts/' in n or '/slideMasters/' in n or '/charts/' in n):
                x = z.read(n).decode('utf8', 'replace')
                out |= set(re.findall(r'<a:(?:latin|ea)\b[^>]*\btypeface="([^"]+)"', x)) | set(re.findall(r'script="Hans" typeface="([^"]+)"', x))
    return out


def render(pptx, out, width=1600, pdf=None):
    """→ (PNG 路径列表, {换掉的字体: 预览字体})。没有 LibreOffice 返回 (None, {})。"""
    exe = find_soffice()
    if not exe:
        return None, {}
    swaps = font_swaps(deck_fonts(pptx))
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / 'deck.pptx'
        with zipfile.ZipFile(pptx) as zi, zipfile.ZipFile(src, 'w', zipfile.ZIP_DEFLATED) as zo:
            for it in zi.infolist():
                b = zi.read(it.filename)
                if swaps and it.filename.endswith('.xml'):
                    b = re.sub(r'typeface="([^"]+)"', lambda m: f'typeface="{swaps.get(m.group(1), m.group(1))}"', b.decode('utf8')).encode('utf8')
                zo.writestr(it, b)
        r = subprocess.run([exe, f'-env:UserInstallation={(Path(d) / "profile").as_uri()}', '--headless', '--norestore', '--convert-to', 'pdf', '--outdir', d, str(src)],
                           capture_output=True, text=True, timeout=300)
        made = Path(d) / 'deck.pdf'
        if not made.exists():
            raise RuntimeError(f'LibreOffice 没有转出 PDF：{(r.stderr or r.stdout).strip()[-300:]}')
        if pdf:
            shutil.copy(made, pdf)
        return pdf_to_png(made, out, width), swaps


def pdf_to_png(pdf, out, width):
    try:
        import pypdfium2 as pdfium
        doc, files = pdfium.PdfDocument(str(pdf)), []
        for i in range(len(doc)):
            pg = doc[i]
            f = out / f'第{i + 1:02d}页.png'
            pg.render(scale=width / pg.get_width()).to_pil().convert('RGB').save(f)
            files.append(f)
        doc.close()
        return files
    except ImportError:
        pass
    try:
        import fitz
        files = []
        with fitz.open(str(pdf)) as doc:
            for i, pg in enumerate(doc):
                f = out / f'第{i + 1:02d}页.png'
                z = width / pg.rect.width
                pg.get_pixmap(matrix=fitz.Matrix(z, z)).save(str(f))
                files.append(f)
        return files
    except ImportError:
        pass
    if not shutil.which('pdftoppm'):
        raise RuntimeError('PDF 转图缺工具，装一个就行：pip install pypdfium2')
    subprocess.run(['pdftoppm', '-png', '-scale-to-x', str(width), '-scale-to-y', '-1', str(pdf), str(out / 'p')], check=True)
    files = []
    for i, f in enumerate(sorted(out.glob('p-*.png'))):
        files.append(f.rename(out / f'第{i + 1:02d}页.png'))
    return files


def contact_sheet(files, out, cols=3, w=760):
    """接触表看节奏（几页是不是一个样），原图看细节。"""
    from PIL import Image
    ims = []
    for f in files:
        with Image.open(f) as im:
            ims.append(im.convert('RGB').resize((w, round(im.height * w / im.width))))
    gap, h, rows = 10, max(i.height for i in ims), -(-len(ims) // cols)
    sheet = Image.new('RGB', (cols * (w + gap) + gap, rows * (h + gap) + gap), (128, 128, 128))
    for n, im in enumerate(ims):
        sheet.paste(im, (gap + n % cols * (w + gap), gap + n // cols * (h + gap)))
    sheet.save(out)
    return out


def same_neighbours(files):
    """相邻两张截图像素完全一样的页对：多半是翻页没生效，或者复制了一页忘了改。"""
    from PIL import Image, ImageChops
    out, prev = [], None
    for i, f in enumerate(files):
        with Image.open(f) as im:
            cur = im.convert('RGB').resize((480, 270))
        if prev is not None and ImageChops.difference(prev, cur).getbbox() is None:
            out.append((i, i + 1))
        prev = cur
    return out


# ── 事实 ─────────────────────────────────────────────
def flat(shapes, qn):
    """展开组合。组里的子形状用的是组内坐标，这里不换算，只用来查字号和字体。"""
    for sh in shapes:
        if sh.shape_type == 6:
            for x, _ in flat(sh.shapes, qn):
                yield x, True
        else:
            yield sh, False


def _style_chain(sh, slide, qn):
    """一个文本框的字号和中文字体从哪继承：自己的 lstStyle → 版式占位符 → 母版占位符 → 母版文字样式。"""
    chain = [sh._element.txBody.find(qn('a:lstStyle'))]
    is_title = False
    if sh.is_placeholder:
        ph = sh.placeholder_format
        is_title = 'TITLE' in str(ph.type)
        for holder in (slide.slide_layout, slide.slide_layout.slide_master):
            for q in holder.placeholders:
                if q.placeholder_format.idx == ph.idx if holder is slide.slide_layout else q.placeholder_format.type == ph.type:
                    chain.append(q._element.txBody.find(qn('a:lstStyle')))
        tx = slide.slide_layout.slide_master._element.find(qn('p:txStyles'))
        if tx is not None:
            chain.append(tx.find(qn('p:titleStyle' if is_title else 'p:bodyStyle')))
    return [c for c in chain if c is not None], is_title


def _runs(sh, slide, qn):
    """→ 每段 [(文字, 字号pt, 中文字体或 None)]，行距倍数或 pt。"""
    chain, is_title = _style_chain(sh, slide, qn)
    for p in sh.text_frame.paragraphs:
        lvl = f'a:lvl{p.level + 1}pPr'
        inherited = [d for c in chain for d in [c.find(f'{qn(lvl)}/{qn("a:defRPr")}')] if d is not None]
        rows = [[]]
        for r in p._p:
            if r.tag == qn('a:br'):
                rows.append([])
            if r.tag not in (qn('a:r'), qn('a:fld')):
                continue
            rpr = r.find(qn('a:rPr'))
            props = ([rpr] if rpr is not None else []) + inherited
            sz = next((int(q.get('sz')) / 100 for q in props if q.get('sz')), 18)
            ea = next((e.get('typeface') for q in props for e in [q.find(qn('a:ea'))] if e is not None and e.get('typeface')), None)
            t = r.find(qn('a:t'))
            rows[-1].append((t.text or '' if t is not None else '', sz, ea))
        ls = p.line_spacing
        if ls is None:
            pct = next((e.get('val') for c in chain for e in c.iter(qn('a:spcPct'))), None)
            ls = int(pct) / 100000 if pct else 1.0
        for row in rows:
            yield row, ls, is_title


def _measure(sh, slide, qn, W):
    """估算文字实际占多宽多高（英寸）。按全角一个字宽、西文半个多字宽算，够用来报「可能」。"""
    f = sh.text_frame
    pad = lambda v, d: (v if v is not None else d) / 914400  # noqa: E731
    l, r, t, b = pad(f.margin_left, 91440), pad(f.margin_right, 91440), pad(f.margin_top, 45720), pad(f.margin_bottom, 45720)
    room = max(.05, sh.width / 914400 - l - r)
    need_w = need_h = 0
    for row, ls, _ in _runs(sh, slide, qn):
        size = max([s for _, s, _ in row] or [12])
        wide = sum((1 if WIDE.match(c) else .3 if c == ' ' else .62 if c.isupper() else .55) * s / 72 for t_, s, _ in row for c in t_)
        lines = 1 if f.word_wrap is False else max(1, -(-(wide * .97) // room))
        need_w = max(need_w, wide if lines == 1 else room)
        need_h += lines * (size * 1.2 * ls if isinstance(ls, float) or isinstance(ls, int) and ls < 10 else ls.pt) / 72
    return need_w, need_h, (l, r, t, b)


def _theme_ea(master):
    from pptx.opc.constants import RELATIONSHIP_TYPE as RT
    try:
        x = master.part.part_related_by(RT.THEME).blob.decode('utf8')
    except KeyError:
        return ''
    m = re.search(r'<a:minorFont>.*?<a:ea typeface="([^"]*)"', x, re.S)
    return m.group(1) if m else ''


def facts(pptx, min_body=24, min_label=16):
    """→ (每页一行的事实, 红灯, 黄灯)。min_* 是 1920 宽画布上的 px，和 HTML deck 同一把尺。"""
    from pptx import Presentation
    from pptx.oxml.ns import qn
    prs = Presentation(str(pptx))
    W, H = prs.slide_width / 914400, prs.slide_height / 914400
    to_px = 1920 / (W * 72)
    lines, red, yellow, charts, no_notes = [], [], [], 0, []
    for n, slide in enumerate(prs.slides, 1):
        theme_ea = _theme_ea(slide.slide_layout.slide_master)
        sizes, pics, native, nofont, boxes, words = [], 0, 0, [], [], 0
        for sh, grouped in flat(slide.shapes, qn):
            if getattr(sh, 'has_chart', False) and sh.has_chart:
                native += 1
                for d in sh.chart._chartSpace.iter(qn('a:defRPr'), qn('a:rPr')):
                    if d.get('sz'):
                        sizes.append((int(d.get('sz')) / 100, f'图表「{sh.name}」里的字'))
                continue
            if sh.shape_type == 13:
                pics += 1
            if getattr(sh, 'has_table', False) and sh.has_table:
                for cell in (c for r in sh.table.rows for c in r.cells):
                    for p in cell.text_frame.paragraphs:
                        for r in p.runs:
                            if r.font.size:
                                sizes.append((r.font.size.pt, r.text[:14]))
                continue
            if not sh.has_text_frame or not sh.text_frame.text.strip():
                continue
            txt = re.sub(r'\s+', '', sh.text_frame.text)
            words += len(txt)
            num_ph = sh.is_placeholder and 'SLIDE_NUMBER' in str(sh.placeholder_format.type)
            for row, _, _ in _runs(sh, slide, qn):
                line_len = len(''.join(t for t, _, _ in row).strip())
                for t, s, ea in row:
                    if not t.strip():
                        continue
                    if not num_ph:                    # 页码小是应该的，别让它占了「最小字号」
                        sizes.append((s, t[:14]))
                    px = s * to_px
                    if px < min_label:
                        red.append(f'第 {n} 页：「{t[:14]}」只有 {s:g}pt，投出来看不清')
                    elif px < min_body and line_len > 24 and not num_ph:
                        yellow.append(f'第 {n} 页：成句的字「{t[:14]}…」{s:g}pt，低于正文下限 {min_body / to_px:g}pt')
                    if CJK.search(t) and not (ea if ea and not ea.startswith('+') else theme_ea):
                        nofont.append(t[:10])
            if grouped or num_ph or sh.rotation:
                continue
            nw, nh, (l, r, tp, bt) = _measure(sh, slide, qn, W)
            x, y, w, h = (v / 914400 for v in (sh.left, sh.top, sh.width, sh.height))
            va = str(sh.text_frame.vertical_anchor or '')
            top = y + tp if 'MIDDLE' not in va and 'BOTTOM' not in va else y + (h - nh) / 2 if 'MIDDLE' in va else y + h - bt - nh
            boxes.append((txt[:12], x + l, top, nw, nh))
            painted = sh._element.spPr.find(qn('a:solidFill')) is not None or sh._element.spPr.find(qn('a:ln')) is not None
            if nh > h * 1.12 and painted and sh.shape_type != 17:
                yellow.append(f'第 {n} 页：「{txt[:12]}」可能从自己的色块里溢出来')
            if x + l < -.02 or x + l + nw > W + .12 or top + nh > H + .08:
                red.append(f'第 {n} 页：「{txt[:12]}」跑出画面')
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                ox = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
                oy = min(a[2] + a[4], b[2] + b[4]) - max(a[2], b[2])
                if ox > .15 and oy > .3 * min(a[4], b[4]) and oy > .1:
                    yellow.append(f'第 {n} 页：「{a[0]}」和「{b[0]}」可能叠在一起')
        if nofont:
            red.append(f'第 {n} 页：「{nofont[0]}」等 {len(nofont)} 处中文没设字体（a:ea），对方电脑会回退成宋体或等线')
        note = slide.notes_slide.notes_text_frame.text.strip() if slide.has_notes_slide and slide.notes_slide.notes_text_frame else ''
        if not note:
            no_notes.append(n)
        charts += native
        small = min(sizes, default=(0, ''))
        lines.append(f'第 {n:02d} 页  文字 {words} 字  最小 {small[0]:g}pt「{small[1]}」  图片 {pics}  原生图表 {native}  备注 {len(note)} 字')
    lines.append(f'共 {len(prs.slides)} 页，{W:.2f}×{H:.2f} 英寸，原生图表 {charts} 个' + (f'；没有备注的页：{no_notes}' if no_notes else '；每页都有备注'))
    if not charts:
        lines.append('整份没有原生图表。有数据的页如果贴的是图，对方改不了数。')
    return lines, red, yellow


def preview(pptx, out, width=1600, pdf=None, render_it=True, min_body=24, min_label=16):
    """给 polish.py、verify.py 调。→ (要打印的行, 红灯数)。"""
    lines, red, yellow = facts(pptx, min_body, min_label)
    if render_it:
        files, swaps = render(pptx, out, width, pdf)
        if files is None:
            lines.append(NO_OFFICE)
        else:
            contact_sheet(files, Path(out) / '接触表.png')
            red += [f'第 {a} 页和第 {b} 页截图完全一样' for a, b in same_neighbours(files)]
            lines.insert(0, f'{len(files)} 页 PNG 和 接触表.png 在 {out}')
            if swaps:
                lines.append('预览时临时换了这台机器没有的字体（交付文件没动，折行可能差一两个字）：' + '，'.join(f'{a} → {b}' for a, b in sorted(swaps.items())))
    lines += [f'✗ {x}' for x in dict.fromkeys(red)] + [f'△ {x}，看图确认' for x in dict.fromkeys(yellow)]
    return lines, len(red)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('pptx')
    ap.add_argument('--out', help='默认 <同目录>/polish/<文件名>/preview')
    ap.add_argument('--pdf', help='顺手存一份 PDF（字体按本机有的来）')
    ap.add_argument('--width', type=int, default=1600)
    ap.add_argument('--facts-only', action='store_true', help='不渲染，只报事实')
    ap.add_argument('--min-body', type=float, default=24)
    ap.add_argument('--min-label', type=float, default=16)
    a = ap.parse_args(argv)
    f = Path(a.pptx).resolve()
    if not f.is_file():
        print(f'找不到文件：{f}', file=sys.stderr)
        return 2
    try:
        lines, red = preview(f, Path(a.out) if a.out else f.parent / 'polish' / f.stem / 'preview', a.width, a.pdf, not a.facts_only, a.min_body, a.min_label)
    except ImportError as e:
        print(f'缺依赖：{e.name}。安装：pip install python-pptx pillow pypdfium2')
        return 2
    print('\n'.join(lines))
    return 1 if red else 0


if __name__ == '__main__':
    sys.exit(main())
