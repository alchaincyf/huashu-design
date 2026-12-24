#!/usr/bin/env python3
"""
style.py — 从风格库里只取要用的几条，不用整份读 references/design-styles.md。

  python3 style.py --draw web          秒数轮盘：本分区抽一个、east 抽一个，避开外观账本最近 3 个的同类
  python3 style.py web-07 east-03      打印这几条全文＋样张图和源码的绝对路径
  python3 style.py --list web          只列编号、名字、适合什么
  python3 style.py --color             只打印色彩推导协议

分区：web / ppt（写 deck 也行）/ info / app / xhs / east（中文与东亚，跨媒介）。
--draw xhs 在小红书的 8 个范式里抽两个；--draw east 只抽一个。
「同类」按样张的样子判断（底色类＋标题字体有无衬线，加 design_lint 的撞脸规则）；样张的样子由
build_specimens.py 量好存在 assets/style-specimens/looks.json，这里不用开浏览器。
"""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import design_lint  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / 'references' / 'design-styles.md'
SPECIMENS = ROOT / 'assets' / 'style-specimens'
SECTIONS = ('web', 'ppt', 'info', 'app', 'xhs', 'east')
ALIAS = {'deck': 'ppt', 'slides': 'ppt', 'infographic': 'info', 'xiaohongshu': 'xhs'}
ENTRY = re.compile(r'^\*\*((?:web|ppt|info|app|xhs|east)-\d\d) (.+?)\*\* `(.+?)`$')


def load():
    """编号 → {title, tag, text, html, jpg}，顺序同文档。"""
    out, cur = {}, None
    for line in DOC.read_text(encoding='utf-8').splitlines():
        m = ENTRY.match(line)
        if m:
            cur = m[1]
            out[cur] = {'title': m[2], 'tag': m[3], 'lines': [line]}
        elif cur and line.startswith('- '):
            out[cur]['lines'].append(line)
            s = re.match(r'- 样张:(\S+\.jpg)$', line)
            if s:
                out[cur]['jpg'] = ROOT / s[1]
                out[cur]['html'] = (ROOT / s[1]).with_suffix('.html')
        else:
            cur = None
    return out


def section(name):
    name = ALIAS.get(name.lower(), name.lower())
    if name not in SECTIONS:
        raise SystemExit(f'没有「{name}」这个分区。可用：{" / ".join(SECTIONS)}')
    return name


def fits(entry):
    return next((x[5:] for x in entry['lines'] if x.startswith('- 适配:')), '')


def show(key, e):
    print('\n'.join(x for x in e['lines'] if not x.startswith('- 样张:')))
    print(f'- 先看样张图：{e["jpg"]}')
    print(f'- 源码（读它的 CSS）：{e["html"]}\n')


def looks():
    try:
        return json.loads((SPECIMENS / 'looks.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def clash(key, look, rows):
    """这条风格和最近哪个交付是同类；没有返回空串。"""
    for r in rows:
        if key in (r.get('note') or ''):
            return f'{r["project"]} 用过它'
        if not look:
            continue
        same = look['bg_class'] == r.get('bg_class') and look['serif'] == r.get('serif') and '有色' not in look['bg_class']
        # 样张只有一屏，骨架和整页没有可比性，只比颜色和字体
        if same or design_lint.similar({**look, 'layout': r['layout']}, r, ignore_layout=True)[0]:
            return f'和 {r["project"]} 同类（{r["bg_class"]}底、{"衬线" if r["serif"] else "无衬线"}标题）'
    return ''


def draw(keys, start, rows, seen, taken=()):
    """从 start 号起顺延到第一条不同类的；全都同类就用原来那条并照实说。"""
    skipped = []
    order = [keys[(start + i) % len(keys)] for i in range(len(keys))]
    order = [k for k in order if k not in taken]
    for k in order:
        why = clash(k, seen.get(k), rows)
        if not why:
            return k, skipped
        skipped.append((k, why))
    return order[0], [('全部', '都和最近的交付同类，用抽到的原号，做的时候主动换底色或字体')]


def cmd_draw(sec, entries, now=None, rows=None):
    now = now or datetime.now()
    rows = design_lint.ledger_read(3) if rows is None else rows
    seen = looks()
    of = lambda s: [k for k in entries if k.startswith(s + '-')]  # noqa: E731
    main = of(sec)
    picks = [draw(main, now.second % len(main), rows, seen)]
    # 第二个用分钟取号：和秒数同余的话，12 条的 app 与 east 会永远抽到同一个号码
    if sec == 'xhs':
        picks.append(draw(main, now.minute % len(main), rows, seen, taken=(picks[0][0],)))
    elif sec != 'east':
        east = of('east')
        picks.append(draw(east, now.minute % len(east), rows, seen))
    print(f'秒数轮盘 {now:%H:%M:%S} → ' + '、'.join(k for k, _ in picks))
    for k, skipped in picks:
        for s, why in skipped:
            print(f'  跳过 {s}：{why}')
    print()
    for k, _ in picks:
        show(k, entries[k])
    print('先打开样张图看它做到位的样子，再写方向卡。借版式和气质；颜色从题材里推（style.py --color），字体过一遍 references/typography.md。')
    return [k for k, _ in picks]


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('ids', nargs='*', help='编号，如 web-07 east-03')
    ap.add_argument('--draw', metavar='分区')
    ap.add_argument('--list', metavar='分区')
    ap.add_argument('--color', action='store_true')
    a = ap.parse_args(argv)
    if a.color:
        doc = DOC.read_text(encoding='utf-8')
        i = doc.index('## 色彩推导协议')
        print(doc[i:doc.index('\n---', i)].rstrip())
        return 0
    entries = load()
    if a.list:
        sec = section(a.list)
        print(f'总览图：{SPECIMENS / f"sheet-{sec}.jpg"}')
        for k, e in entries.items():
            if k.startswith(sec + '-'):
                print(f'{k} {e["title"]}｜{e["tag"]}｜{fits(e)}')
        return 0
    if a.draw:
        cmd_draw(section(a.draw), entries)
        return 0
    if not a.ids:
        ap.print_help()
        return 2
    bad = 0
    for raw in a.ids:
        m = re.fullmatch(r'([a-z]+)-?(\d{1,2})', raw.strip().lower())
        key = f'{ALIAS.get(m[1], m[1])}-{int(m[2]):02d}' if m else raw
        if key in entries:
            show(key, entries[key])
        else:
            bad = 1
            print(f'没有「{raw}」。用 --list <分区> 看有哪些编号。', file=sys.stderr)
    return 2 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
