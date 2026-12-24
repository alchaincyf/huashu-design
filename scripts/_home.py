"""本机记忆放哪：平时在 ~/.huashu-design；工作区沙箱不让写主目录时，改记在当前目录的 .huashu-design/。

读：两处都读，合在一起（沙箱里也看得到主目录里的真实偏好）。
写：直接写主目录，写不了才落到工作区——不先试探，几个脚本并行时试探文件会互相踩。
设了 HUASHU_DESIGN_HOME 就只认它。
"""

import os
from pathlib import Path


def homes():
    env = os.environ.get('HUASHU_DESIGN_HOME')
    if env:
        return [Path(env)]
    main, here = Path.home() / '.huashu-design', Path.cwd() / '.huashu-design'
    return [main] if main == here else [main, here]


def files(name):
    """已经存在的那几份，主目录在前。"""
    return [h / name for h in homes() if (h / name).is_file()]


def save(name, write):
    """write(path) 负责真正写入。返回 (写到哪, 要不要告诉用户的一句话)。"""
    places = homes()
    for h in places:
        try:
            h.mkdir(parents=True, exist_ok=True)
            if h != places[0]:
                (h / '.gitignore').write_text('*\n', encoding='utf-8')   # 里面有用户原话，别被提交进他的仓库
            write(h / name)
            return h / name, '' if h == places[0] else f'（主目录写不了，记在 {h / name}；下次在同一个目录里开工能读到）'
        except OSError as e:
            err = e
    raise err
