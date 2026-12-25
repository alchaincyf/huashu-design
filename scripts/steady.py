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
import json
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


# 样张只有字、色和图形，照着改容易改出一页没有画面的东西。网页另给一份整页骨架：图放哪、哪里动，都写好了
PAGES = (('scene', '满版场景', '一个地方、一段时间'), ('object', '一件主角', '一样东西，看它变'), ('set', '几样并排', '三四样东西，各有各的好'))


def plan(chosen, entries, sec):
    unit = {'ppt': '页', 'app': '屏', 'xhs': '张'}.get(sec, '屏')
    out = ['# 三个方向的填空表', '', '每个 ____ 都填上再写代码。填不出来的地方，就是还没设计到的地方。', '']
    for n, k in enumerate(chosen, 1):
        page = [f'`dir-{n}.html` 已经放好了一份整页骨架（{PAGES[n - 1][1]}：{PAGES[n - 1][2]}），预览 `start/page-{n}-{PAGES[n - 1][0]}.jpg`。版式和动效在它上面改；字体、颜色、线条的脾气从样张拿', ''] if sec == 'web' else []
        out += [f'## 方向 {n} · 从 {k} {entries[k]["title"]} 起步', '',
                f'样张源码 `start/{n}-{k}.html`，图 `start/{n}-{k}.jpg`', '', *page,
                '- 给它起个名字，一句话说清想法：____',
                '- 主视觉：这个题材世界里的哪个画面（照片、生成图、视频），远中近各想一张：____',
                '- 这样东西从哪来（取图命令 / 代码画 / 用户给的）：____',
                '- 颜色从题材的哪里采（材料、器物、产地、真图里的主色），写色值：____',
                '- 留下样张的什么（骨架、字号关系、线条、节奏）：____', '',
                f'| {unit} | 讲用户给的哪条内容 | 用什么形式 | 画面里看得见什么（图从哪来） |', '|---|---|---|---|',
                *[f'| {i} | ____ | ____ | ____ |' for i in range(1, 3 if sec == 'ppt' else 6)], '']
    return '\n'.join(out + [f'形式可以从这里挑，相邻两{unit}不用同一种：{FORMS}', '',
                            '用户给的每一条内容都要落在某一格里；他没给的数字、评价、电话不编，写「待补」。', ''])


def image_list(sec):
    """一张要填的图单：三个方向各一张主视觉，再加三张大家都能用的；网页多两张同机位换时刻的。填完直接交给 gen_image.py --batch。"""
    wide, tall = ('1600x1000', '1000x1250') if sec not in ('app', 'xhs') else ('1200x1500', '1200x1500')
    rows = [(f'hero-{n}.jpg', wide, f'方向 {n} 的主视觉：____（主体、角度、光线、材质写具体，三个方向要不一样{room if sec == "web" else ""}）')
            for n, room in ((1, '；天空或地面留一片安静的地方放标题'), (2, '；主体靠右，左边三分之一留空放字'), (3, '；一样东西居中，底色单一'))]
    rows += [('close.jpg', tall, '近景细节，看得见材质和用过的痕迹：____'), ('people.jpg', wide, '有人在做这件事，手或背影，不露正脸：____'),
             ('place.jpg', wide, '这个地方本身，和上面几张同一个季节、同一种光：____')]
    rows = [{'out': f'img/{o}', 'size': s, 'prompt': p} for o, s, p in rows]
    if sec == 'web':   # 骨架里钉住换画面要用：同一个机位，只变一件事
        rows += [{'out': f'img/hero-{n}b.jpg', 'size': wide, 'ref': f'img/hero-{n}.jpg', 'prompt': f'和参考图同一个机位、同一个构图，只变一件事：____（{hint}）'}
                 for n, hint in ((1, '时间、天气或季节'), (2, '打开了、装满了或正在用'))]
    return json.dumps(rows, ensure_ascii=False, indent=1)


def how_to_get_images(out, hd):
    """这台机器走哪条路就只打印哪条：轻量模型照着命令走，给两条它会挑看起来省事的那条。"""
    import capabilities
    got = capabilities.detect()
    fetch = (f'python3 "{hd}/fetch_images.py" --query "英文关键词" "另一个关键词" --out "{out.resolve()}/img" --look\n'
             '   打开总览图挑，再把 --look 换成 --take 编号')
    listing = out.resolve() / '图单.json'
    if got['native_image']:
        return (f'这个环境自带生图工具：把 {listing} 里的 ____ 填满，用你的生图工具照它一条条生成，存到写好的位置，逐张打开看\n'
                f'   某个真实地点、真实产品不能生成，用真图：{fetch}')
    if got['codex_cli'] or got['image_api']:
        return (f'这台机器能生图：把 {listing} 里的 ____ 填满，然后跑（三张同时出，约三五分钟，放后台，等的时候填 plan.md）\n'
                f'   python3 "{hd}/gen_image.py" --batch "{listing}"\n'
                f'   逐张打开看，不对的删掉、改提示词、重跑同一条。某个真实地点、真实产品不能生成，用真图：{fetch}')
    skills = '、'.join(got['image_skills'])
    if skills:
        return f'装了生图 skill（{skills}）：把 {listing} 里的 ____ 填满，照那个 skill 的方法一条条生成\n   用不了再去图库：{fetch}'
    return f'这台机器不能生图，先告诉用户一声，再从公共图库取：\n   {fetch}'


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
    for n, (page, *_) in enumerate(PAGES if sec == 'web' else (), 1):
        src = Path(__file__).resolve().parent.parent / 'assets' / 'picture-pages'
        shutil.copyfile(src / f'{page}.jpg', out / 'start' / f'page-{n}-{page}.jpg')
        shutil.copyfile(src / 'motion.js', out / 'motion.js')
        if not (out / f'dir-{n}.html').exists():   # 直接放成初稿：叫它「复制一份来改」，轻量模型会跳过，自己从头写
            shutil.copyfile(src / f'{page}.html', out / f'dir-{n}.html')
    dest.write_text(plan(chosen, entries, sec), encoding='utf-8')
    if not (out / '图单.json').exists():
        (out / '图单.json').write_text(image_list(sec), encoding='utf-8')
    kind = {'ppt': 'deck'}.get(sec, sec)
    hd = Path(__file__).resolve().parent
    look = [f'{n}-{k}' for n, k in enumerate(chosen, 1)] + [f'page-{n}-{p[0]}' for n, p in enumerate(PAGES, 1) if sec == 'web']   # page 是整页骨架的预览
    print('三份起点：' + '、'.join(f'{k} {entries[k]["title"]}' for k in chosen) + f'\n\n按顺序做：\n'
          f'1. 打开这几张图，再读编号样张同名 .html 的源码（看它怎么做到位的）：\n' + '\n'.join(f'   {(out / "start" / f"{x}.jpg").resolve()}' for x in look) + '\n'
          f'2. 填满 {dest.resolve()}，一个 ____ 都不留\n'
          f'3. 先把图拿到手，再写页面。{how_to_get_images(out, hd)}\n'
          + (f'4. {out.resolve()}/dir-1.html、dir-2.html、dir-3.html 已经放好了：满版的图、滚动换画面都写好，图名和图单对得上。先读再改，别删了重写；动效在旁边的 motion.js，最后那行引用别丢\n'
             f'   每个 ____ 换成真内容，内容比格子多就照着加屏，图保持满宽，别缩成窄栏里的插图\n'
             f'   字体、颜色、线条的脾气换成那一版样张的，三版别长成一套换皮\n' if sec == 'web' else
             f'4. 写 dir-1.html、dir-2.html、dir-3.html。第一屏从样张源码改起，样张是固定 1200×750 的一屏：去掉写死的宽高和 overflow:hidden，改成能随屏幕伸缩\n'
             f'   样张里的字、颜色、主角图形一样都不留；往下每一屏照填空表做，别退回「小标题＋一排卡片」\n') +
          f'   首屏和往下多数屏都要看得见图；一张图都没有，体检是红灯\n'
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
