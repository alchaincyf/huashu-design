#!/usr/bin/env python3
"""
steady.py — 稳妥轨道的起点：不从白纸开始，从三份做到位的样张改起。

  python3 steady.py web --out 项目/design-demos      web / deck / info / app / xhs

它做三件事：从风格库挑三份彼此拉得最开的样张（避开最近交付过的样子，也避开本来就像 AI 默认页面的几份）；
把每份的源码和图复制到 <out>/start/；生成一张要填的 plan.md——三个方向各自换什么、每一屏讲什么。
填完 plan.md 再写 dir-1.html、dir-2.html、dir-3.html。样张只借骨架和手艺，字、颜色、主角图形全部要换成这个项目的。

已经有清楚想法的，不用跑这个。换一组：再跑一次并加 --force。
"""

import argparse
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import design_lint  # noqa: E402
import style  # noqa: E402

# 这几份就是 AI 页面最常见的样子（暗色侧栏、暖纸衬线、发光 Bento、斜切渐变、文档站、终端），从它们起步只会更像
SKIP = {'web-11', 'web-12', 'web-13', 'web-14', 'web-15', 'web-16'}
FORMS = '一句大字 / 满版大图 / 图文对开 / 剖面或地图（字标在图上）/ 时间轴 / 前后对比 / 数据画成图像 / 细线清单 / 能动手玩的演示 / 窄栏长段 / 行动收尾'


def pick(entries, sec, now, rows):
    """三份：本分区一份、东亚一份、再来一份离前两份最远的。"""
    looks = style.looks()
    main = [k for k in entries if k.startswith(sec + '-') and k not in SKIP]
    east = [k for k in entries if k.startswith('east-')]
    first, _ = style.draw(main, now.second % len(main), rows, looks)
    chosen = [first]

    def far(k):
        me, score = looks.get(k, {}), 0
        for c in chosen:
            o = looks.get(c, {})
            score += 2 * (me.get('bg_class') != o.get('bg_class')) + (me.get('serif') != o.get('serif')) + (me.get('display') != o.get('display'))
        warm = '暖纸' in (me.get('bg_class') or '')
        return score - 3 * (warm and any('暖纸' in (looks.get(c, {}).get('bg_class') or '') for c in chosen)) - 4 * bool(style.clash(k, me, rows))

    for pool, shift in ((main if sec == 'xhs' else east, now.minute), (main, now.minute + 7)):
        pool = [k for k in pool if k not in chosen]
        pool = pool[shift % len(pool):] + pool[:shift % len(pool)]   # 同分时每次不一样
        chosen.append(max(pool, key=far))
    return chosen


def plan(chosen, entries, sec):
    unit = {'ppt': '页', 'app': '屏', 'xhs': '张'}.get(sec, '屏')
    out = ['# 三个方向的填空表', '', '每个 ____ 都填上再写代码。填不出来的地方，就是还没设计到的地方。', '']
    for n, k in enumerate(chosen, 1):
        out += [f'## 方向 {n} · 从 {k} {entries[k]["title"]} 起步', '',
                f'源码 `start/{n}-{k}.html`，图 `start/{n}-{k}.jpg`', '',
                '- 给它起个名字，一句话说清想法：____',
                '- 主角：换成这个题材世界里的哪样东西（真照片、画出来的物件、数据画成的图、巨字）：____',
                '- 这样东西从哪来（取图命令 / 代码画 / 用户给的）：____',
                '- 颜色从题材的哪里采（材料、器物、产地、真图里的主色），写色值：____',
                '- 留下样张的什么（骨架、字号关系、线条、节奏）：____', '',
                f'| {unit} | 讲用户给的哪条内容 | 用什么形式 | 这一{unit}的主角 |', '|---|---|---|---|',
                *[f'| {i} | ____ | ____ | ____ |' for i in range(1, 3 if sec == 'ppt' else 6)], '']
    return '\n'.join(out + [f'形式可以从这里挑，相邻两{unit}不用同一种：{FORMS}', '',
                            '用户给的每一条内容都要落在某一格里；他没给的数字、评价、电话不编，写「待补」。', ''])


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('kind', help='web / deck / info / app / xhs')
    ap.add_argument('--out', required=True, help='三方向初稿的目录，建议 项目/design-demos')
    ap.add_argument('--force', action='store_true', help='已经有 plan.md 也重抽一组（旧的留成 plan-旧时间.md）')
    a = ap.parse_args(argv)
    sec = style.section(a.kind)
    if sec == 'east':
        ap.error('kind 用 web / deck / info / app / xhs')
    out, now = Path(a.out), datetime.now()
    dest = out / 'plan.md'
    if dest.exists() and not a.force:
        print(f'{dest} 已经在了，接着填它。要换一组就加 --force。')
        return 0
    entries = style.load()
    chosen = pick(entries, sec, now, design_lint.ledger_read(3))
    (out / 'start').mkdir(parents=True, exist_ok=True)
    if dest.exists():
        dest.rename(out / f'plan-{now:%H%M%S}.md')
    for n, k in enumerate(chosen, 1):
        for f in ('html', 'jpg'):
            shutil.copyfile(entries[k][f], out / 'start' / f'{n}-{k}.{f}')
    dest.write_text(plan(chosen, entries, sec), encoding='utf-8')
    kind = {'ppt': 'deck'}.get(sec, sec)
    hd = Path(__file__).resolve().parent
    print('三份起点：' + '、'.join(f'{k} {entries[k]["title"]}' for k in chosen) + f'\n\n按顺序做：\n'
          f'1. 打开这三张图，再读同名 .html 的源码（看它怎么做到位的）：\n' + '\n'.join(f'   {(out / "start" / f"{n}-{k}.jpg").resolve()}' for n, k in enumerate(chosen, 1)) + '\n'
          f'2. 填满 {dest.resolve()}，一个 ____ 都不留\n'
          f'3. 先把图取回来，再写页面：题材里有地方、东西、人，就现在跑\n'
          f'   python3 "{hd}/fetch_images.py" --query "英文关键词" "另一个关键词" --out "{out.resolve()}/img" --look\n'
          f'   打开总览图挑，再把 --look 换成 --take 编号。取来的是同类场景的示意图，交付时说一句等用户换实拍\n'
          f'   真没有合适的图，那一屏就改用字、数、线来当主角；写着「照片待补」的大空框会让整页像没做完\n'
          f'4. 写 dir-1.html、dir-2.html、dir-3.html。第一屏从样张源码改起，样张是固定 1200×750 的一屏：去掉写死的宽高和 overflow:hidden，改成能随屏幕伸缩\n'
          f'   样张里的字、颜色、主角图形一样都不留；往下每一屏照填空表做，别退回「小标题＋一排卡片」\n'
          f'5. python3 "{hd}/hd.py" drafts "{out.resolve()}"/dir-*.html --kind {kind}，逐张看截图，每版改掉最伤的三处')
    return 0


def blanks(folder):
    """plan.md 里还有几处没填；没有这个文件返回 0。"""
    try:
        return len(re.findall(r'_{4,}', (Path(folder) / 'plan.md').read_text(encoding='utf-8').split('填上再写代码', 1)[-1]))
    except OSError:
        return 0


if __name__ == '__main__':
    sys.exit(main())
