#!/usr/bin/env python3
"""
hd.py — 一次设计任务只需要记三条命令：开工、初稿体检、收工。

  python3 hd.py start  web 修鞋铺                          开工：用户偏好＋最近交付过的样子＋这台机器有什么、这个环境里怎么做
  python3 hd.py drafts dir-1.html dir-2.html dir-3.html --kind web [--brand]
                                                          三方向做完：逐屏截图＋体检＋三版撞没撞＋和最近项目撞没撞
  python3 hd.py finish <交付文件或目录…> --kind web --project 名 [--note 来源]
                                                          收工：体检→打磨记录→断网能开的单文件→记外观账
  python3 hd.py steady web --out 项目/design-demos          稳妥轨道：从三份样张改起（同 steady.py）

--kind 决定画布和字号下限，不用再记数字：web / app（含小程序展示板）/ deck / info（1080 宽长图）/ xhs / motion。
finish 认得 .html、.pptx、.mp4／.mov、目录（取里面的 index.html）；一次可以给几个，如 index.html 汇报.pptx。
中途单独看一张图用 polish.py shot <文件>；这里合并的几个脚本也都能单独跑。
退出码：0 没有红灯，1 有要修的，2 参数或文件不对。
"""

import argparse
import contextlib
import io
import os
import re
import subprocess
import sys
from argparse import Namespace
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _pyenv  # noqa: F401,E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
KINDS = {   # 视口, 正文下限, 标签下限, 是否加截手机
    'web': ((1440, 900), 14, 12, True),
    'app': ((1440, 900), 14, 12, False),
    'deck': ((1920, 1080), 24, 16, False),
    'info': ((1080, 1350), 36, 28, False),
    'xhs': ((1242, 1660), 42, 32, False),
    'motion': ((1920, 1080), 24, 16, False),
}


# ---------- 跑一步，挂了只说一句 ----------

def run(script, *args, timeout=300):
    """跑同目录的一个脚本，返回 (退出码, 输出)。超时、脚本不在、解释器起不来都变成一行字。"""
    exe = ['bash'] if script.endswith('.sh') else [sys.executable]
    try:
        r = subprocess.run([*exe, str(HERE / script), *map(str, args)], capture_output=True, text=True, timeout=timeout,
                           encoding='utf-8', errors='replace', env={**os.environ, 'PYTHONIOENCODING': 'utf-8'})
    except subprocess.TimeoutExpired:
        return 1, f'（{script} 跑了 {timeout} 秒没结束，停掉了；单独跑一次看卡在哪）'
    except OSError as e:
        return 0, f'（{script} 没跑成，跳过：{e}）'
    out = (r.stdout + ('\n' + r.stderr if r.stderr.strip() else '')).strip()
    if 'Traceback (most recent call last)' in out:   # 脚本自己崩了：留最后一行就够，整段栈对 agent 没用
        last = out.splitlines()[-1][:200]
        return 0, (r.stdout.strip() + f'\n（{script} 出错，这一步没有结果：{last}）').strip()
    return r.returncode, out


def call(fn, *args):
    """在本进程里跑 design_lint 的一个命令，收下它打印的东西。"""
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = fn(*args)
    except SystemExit:
        rc = 0   # 缺依赖时它自己说明并退出，不算红灯
    except Exception as e:
        rc = 0
        buf.write(f'（{fn.__name__} 出错，这一步没有结果：{e}）')
    return rc, buf.getvalue().strip()


def measure(files, kind):
    """开一次浏览器把几个文件都量好，后面的体检、比较、记账共用。返回 (结果, 说明)。"""
    import design_lint
    vp, body, label, _ = KINDS[kind]
    box = []
    rc, note = call(lambda: box.append(design_lint.collect([str(f) for f in files], vp, body, label)) or 0)
    return (box[0] if box else None), note


def lint_ns(kind, **kw):
    vp, body, label, _ = KINDS[kind]
    return Namespace(**{'viewport': vp, 'min_body': body, 'min_label': label, 'json': False, 'brand': False,
                        'ignore_layout': False, 'last': 8, 'project': None, 'note': None, 'files': [], **kw})


def waiver(folder):
    """图单.md 里写的「不用图：理由」。只认两种：用户说不要，或做的是文档站、代码工具、字体样张。

    别的理由一律不认：「纯工具界面」「没有需要被看见的实物」这种话，轻量模型会写来绕过体检。
    """
    for d in (Path(folder), Path(folder).parent):
        try:
            got = re.search(r'^[\s\-*]*不用图[:：]\s*((?:用户|文档|代码|终端|字体).{4,})', (d / '图单.md').read_text(encoding='utf-8'), re.M)
        except OSError:
            continue
        if got:
            return got.group(1).strip()
    return ''


def pictures(res, kind):
    """真的画面够不够。返回 (有没有红灯, 要打印的话)。信息图和动画不拦，只报数。"""
    import design_lint as dl
    has = [bool((f.get('media') or {}).get('pics') or (f.get('media') or {}).get('vids')) for f in res]
    lines, bad = [], False
    for f in res:
        p = Path(f['path'])
        # 别的版本有图，说明这个题材有画面可用，这一版没有就是没做
        say, red, yellow = dl.media_verdict(f, kind, '' if any(has) else waiver(p.parent))
        if not say:
            continue
        if red and kind in ('info', 'motion'):
            red = ''
        try:
            blank = p.read_text(encoding='utf-8').count('____') if p.suffix == '.html' else 0
        except OSError:
            blank = 0
        if blank:
            red = (red + '\n  🔴 ' if red else '') + f'页面里还留着 {blank} 处 ____ 没换成真内容'
        bad = bad or bool(red)
        lines.append(f'{p.parent.name if p.stem == "index" else p.stem}：{say}' + (f'\n  🔴 {red}' if red else '') + (f'\n  🟡 {yellow}' if yellow else ''))
    if not all(has) and bad and kind not in ('info', 'motion'):
        here = Path(res[0]['path']).parent
        if (here / '图单.json').exists():
            import steady
            lines.append('没有图的那几版，现在就补：' + steady.how_to_get_images(here, Path(__file__).resolve().parent))
    return bad, '\n'.join(lines)


def section(title, text):
    if text:
        print(f'\n━━ {title}\n{text}')


# ---------- 开工 ----------

def new_version():
    """有没有新版本。只读远程标签，30 天最多一次；.last-update-check 写 off 就永不检查。"""
    stamp, today = ROOT / '.last-update-check', date.today()
    try:
        old = stamp.read_text(encoding='utf-8').split()
    except OSError:
        old = []
    if old[:1] == ['off'] or not (ROOT / '.git').exists():
        return ''
    try:
        if (today - date.fromisoformat(old[0])).days < (7 if old[1:] == ['failed'] else 30):
            return ''
    except (IndexError, ValueError):
        pass
    try:   # 先记上再联网：沙箱里写不了标记就不查，免得每次开工都白等一次超时
        stamp.write_text(f'{today.isoformat()} failed\n', encoding='utf-8')
        r = subprocess.run(['git', '-C', str(ROOT), 'ls-remote', '--tags', '--refs', '--sort=-v:refname', 'origin', 'v*'],
                           capture_output=True, text=True, timeout=5, env={**os.environ, 'GIT_TERMINAL_PROMPT': '0'})
        if r.returncode:
            return ''
        stamp.write_text(f'{today.isoformat()} ok\n', encoding='utf-8')
        tag = next(iter(re.findall(r'refs/tags/v(\d+\.\d+\.\d+)\s*$', r.stdout, re.M)), '')
        m = re.search(r'^\s*version:\s*"?([\d.]+)', (ROOT / 'SKILL.md').read_text(encoding='utf-8'), re.M)
    except (OSError, subprocess.SubprocessError):
        return ''
    num = lambda v: tuple(int(x) for x in v.split('.'))  # noqa: E731
    if tag and m and num(tag) > num(m.group(1)):
        return (f'huashu-design 有新版本 v{tag}（现在 v{m.group(1)}）。先做完用户的任务，交付时顺带说一句：更新用 '
                f'`git -C "{ROOT}" pull --ff-only`，不想再收到提醒就把 {stamp} 的内容改成 off。不要自动更新。')
    return ''


def cmd_start(a):
    with ThreadPoolExecutor() as ex:
        learn = ex.submit(run, 'learn.py', '--brief', *a.topics)
        ledger = ex.submit(run, 'design_lint.py', 'ledger', '--last', 6)
        caps = ex.submit(run, 'capabilities.py')
        ver = ex.submit(new_version)
    print(f'HD={ROOT}   手册里的 $HD 换成它')
    section('这台机器', caps.result()[1])
    section('这个用户，和过去的教训', learn.result()[1])
    section('最近交付过的样子（这次避开）', ledger.result()[1])
    section('新版本', ver.result())
    kind = next((t for t in a.topics if t in ('web', 'deck', 'app', 'info', 'xhs')), None)
    if kind:   # 轻量模型读完手册照样会从白纸写起，给它一条能直接跑的命令比一段劝告管用
        section('下一步', f'心里已经有想法：翻一下模块手册就动手。\n'
                f'你是轻量档模型（haiku / flash / mini / lite），或看不了图、上下文吃紧：别从白纸写，现在就跑\n'
                f'  python3 "{HERE / "hd.py"}" steady {kind} --out <项目目录>/design-demos\n'
                f'  它给你三份做到位的样张和一张填空表，照它打印的五步做。')
    return 0


# ---------- 三方向 ----------

def missing(files):
    miss = [f for f in files if not Path(f).exists()]
    for f in miss:
        print(f'找不到文件：{f}', file=sys.stderr)
    return miss


def cmd_drafts(a):
    import design_lint as dl
    a.files = dl.expand(a.files)
    if missing(a.files):
        return 2
    vp, _, _, mobile = KINDS[a.kind]
    for d in {Path(f).resolve().parent for f in a.files}:   # 先建好抬头，几个截图进程同时追加时不会重复写
        log = d / 'polish-log.md'
        if not log.exists():
            log.write_text('# 打磨记录\n\n每一轮：逐屏看原尺寸截图，写下最伤的三处，改，再截。\n', encoding='utf-8')
    with ThreadPoolExecutor(max_workers=3) as ex:
        shots = [ex.submit(run, 'polish.py', 'shot', f, '--viewport', f'{vp[0]}x{vp[1]}', *(['--mobile'] if mobile else [])) for f in a.files]
        res, note = measure(a.files, a.kind)
    import steady
    for d in {Path(f).resolve().parent for f in a.files}:
        left = steady.blanks(d)
        if left:
            print(f'⚠ {d / "plan.md"} 还有 {left} 处 ____ 没填：每一屏讲什么、主角是什么没定，页面往下就会空。先填完，再照着改这几版\n')
    print('━━ 截图')
    for s in shots:
        print(re.split(r'\n\s*(?:有连续几屏|现在逐张打开)', s.result()[1])[0] + '\n')
    if res is None:
        section('体检', note)
        return 0
    ns = lint_ns(a.kind, files=a.files, brand=a.brand, ignore_layout=a.kind == 'app')
    rc, out = call(dl.cmd_check, ns, res)
    section('体检（红灯必修）', out)
    short, out = pictures(res, a.kind)
    section('画面（红灯必修）', out)
    rc = rc or short
    rc2 = 0
    if len(a.files) > 1:
        rc2, out = call(dl.cmd_compare, ns, res)
        section('几版拉开了吗', out)
    ns.action = 'check'
    if dl.ledger_read(1):
        section('和最近的项目', call(dl.cmd_ledger, ns, res)[1])
    print('\n下一步：逐张打开上面的截图看原图，每版改掉最伤的三处并写进 polish-log.md，再摆给用户选。数字代替不了看图。')
    return 1 if rc or rc2 else 0


# ---------- 收工 ----------

def deliverables(files):
    """目录 → 里面的 index.html（没有就取唯一的那个 html）。返回按类型分好的路径，或 None（有东西找不到）。"""
    out = {'html': [], 'pptx': [], 'video': [], 'other': []}
    if missing(files):
        return None
    for f in map(Path, files):
        f = f.resolve()
        if f.is_dir():
            hits = [f / 'index.html'] if (f / 'index.html').is_file() else [p for p in sorted(f.glob('*.html')) if '.offline.' not in p.name]
            if len(hits) != 1:
                print(f'{f} 里没有 index.html，也不是只有一个 HTML：直接给文件名', file=sys.stderr)
                return None
            f = hits[0]
        ext = f.suffix.lower()
        out['html' if ext in ('.html', '.htm') else 'pptx' if ext == '.pptx' else 'video' if ext in ('.mp4', '.mov', '.webm') else 'other'].append(f)
    return out


def needs_offline(html):
    """要不要另打单文件：引了外链脚本／字体／图片，或相对路径图片，双击就可能缺东西。"""
    text = html.read_text(encoding='utf-8', errors='replace')
    if 'DECK_MANIFEST' in text and re.search(r'DECK_MANIFEST\s*=\s*\[\s*\{', text):
        return 'deck'
    ext = r'<script\b[^>]*\bsrc=["\'][^"\']+|<link\b[^>]*rel=["\']?stylesheet|@import|<img\b[^>]*\bsrc=["\'](?!data:)|url\(["\']?(?!data:|#|["\')])'
    return 'yes' if re.search(ext, text, re.I) else ''


def polished(main_file):
    """交付的这份有没有打磨记录、每一轮都写了看到什么。"""
    log = next((d for d in (main_file.parent, main_file.parent.parent) if (d / 'polish-log.md').is_file()), None)
    text = (log / 'polish-log.md').read_text(encoding='utf-8') if log else ''
    if not re.search(r'^## ' + re.escape(main_file.name) + r' · 第 \d+ 轮', text, re.M):
        return 1, (f'✗ 还没有 {main_file.name} 的记录：跑 python3 "{HERE / "polish.py"}" shot "{main_file}"，'
                   '逐张看原图，把最伤的三处和改动写进 polish-log.md')
    rc, out = run('polish.py', 'log', log)
    lines = out.splitlines()   # 只看交付的这份：没选中的方向稿空着不拦
    mine = [l for l in lines if main_file.name in l]
    return int(any('✗' in l for l in mine)) if mine else rc, '\n'.join(mine) or out


def pptx_pictures(f):
    """PPTX 里像样的图片有几张（图标、小于 20KB 的不算）。"""
    import zipfile
    if not zipfile.is_zipfile(f):   # 打不开的文件由 pptx_preview.py 去报
        return 0
    with zipfile.ZipFile(f) as z:
        return sum(i.file_size > 20000 and i.filename.startswith('ppt/media/') and i.filename.lower().endswith(('.png', '.jpg', '.jpeg', '.webp'))
                   for i in z.infolist())


def cmd_finish(a):
    import design_lint as dl
    got = deliverables(a.files)
    if got is None:
        return 2
    bad, res = 0, None
    if got['html']:
        res, note = measure(got['html'], a.kind)
        rc, out = call(dl.cmd_check, lint_ns(a.kind, files=got['html']), res) if res else (0, note)
        bad |= bool(rc)
        section('体检（红灯必修）', out)
        if res:
            short, out = pictures(res, a.kind)
            bad |= short
            section('画面（红灯必修）', out)
    for f in got['pptx']:
        rc, out = run('pptx_preview.py', f)
        bad |= bool(rc)
        n, why = pptx_pictures(f), waiver(Path(f).resolve().parent)
        bad |= not n and not why
        section(f'画面 {Path(f).name}', f'图片 {n} 张' + (f'（图单写明不用图：{why}）' if not n and why else '' if n else
                '\n  🔴 整份只有字、色块和图表。封面、现场、产品、人这些页该有画面，见 references/modules/deck.md'))
        section(f'PPT 逐页预览 {f.name}（打开看图）', out)
    for f in got['video']:
        rc, out = run('verify-video.sh', f)
        bad |= bool(rc)
        section(f'视频校验 {f.name}', out)
    main_file = (got['html'] + got['pptx'] + got['video'] + got['other'])[0]
    if got['html'] or got['pptx']:
        rc, out = polished((got['html'] + got['pptx'])[0])
        bad |= bool(rc)
        section('打磨记录', out)
    if bad:
        print('\n有要修的：修完重跑这条命令。离线版和外观账等过了再做。')
        return 1
    for f in [] if a.no_offline else got['html']:   # 体检过了才打包：先打包的话，一改源文件它就过期
        need = needs_offline(f)
        if need == 'deck':
            section('离线版', f'{f.name} 是多文件幻灯片：整个文件夹一起交，或导出 PDF／PPTX')
        elif need:
            rc, out = run('offline.py', f, '--inline-local')
            bad |= bool(rc)
            section('离线版（发给用户的是这份，源文件留着改）', out)
        else:
            section('离线版', f'不用另打：{f.name} 没有外链，双击就能开')
    if res:
        ns = lint_ns(a.kind, action='add', files=[str(main_file)], project=a.project, note=a.note)
        section('外观账', call(dl.cmd_ledger, ns, res)[1])
    else:
        section('外观账', '没有 HTML 可量，没记账；PPT 有源 HTML 的话一起传进来')
    print('\n他这次对品味有明确表态（「太素了」「A 的结构加 C 的颜色」）就逐字记下，并告诉他记了什么：\n'
          f'  python3 "{HERE / "learn.py"}" add \'用户说「太素了」，适用：落地页\' --kind preference --topics {a.kind},color '
          f'--evidence \'{a.project}/{main_file.name}，{date.today().isoformat()}\'')
    return 1 if bad else 0


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ['steady']:
        return subprocess.run([sys.executable, str(HERE / 'steady.py'), *argv[1:]]).returncode
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('start', help='开工')
    s.add_argument('topics', nargs='*', help='媒介词＋题材词')
    sub.add_parser('steady', help='稳妥轨道，参数同 steady.py')
    for name in ('drafts', 'finish'):
        s = sub.add_parser(name, help={'drafts': '三方向做完', 'finish': '收工'}[name])
        s.add_argument('files', nargs='+')
        s.add_argument('--kind', required=True, choices=list(KINDS))
        if name == 'drafts':
            s.add_argument('--brand', action='store_true', help='颜色字体受品牌约束，几版只比骨架')
        else:
            s.add_argument('--project', required=True, help='项目名，记外观账用')
            s.add_argument('--note', help='来源：设计师 / 作品 / 风格，下次连参照一起避开')
            s.add_argument('--no-offline', action='store_true', help='本来就要在线部署的页面，不打离线版')
    a = ap.parse_args(argv)
    return {'start': cmd_start, 'drafts': cmd_drafts, 'finish': cmd_finish}[a.cmd](a)


if __name__ == '__main__':
    sys.exit(main())
