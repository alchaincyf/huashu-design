#!/usr/bin/env python3
"""
fetch_images.py — 从 Wikimedia Commons 和 Openverse 找开放许可的真图，先看再挑，不盲下。

  ① 看：python3 fetch_images.py --query "shoe repair" "cobbler hands" --out 项目/assets/img --look
        每个关键词取十来张候选，拼成一张带编号的总览图 _候选.jpg（打开看），清单写进 _候选.json
  ② 取：python3 fetch_images.py --out 项目/assets/img --take 3 7 12
        只下载看中的几张原图，许可和作者写进 图片来源.md

找视频加 --video（只有 Wikimedia Commons，NASA、USGS 等机构的公共领域影像也在里面），用法一样，单子里多一栏秒数。

不想挑就省掉 --look：每个关键词直接下前 --count 张（内容不保证对题，下完要逐张打开看）。
英文关键词命中率高；写具体的东西（"leather awl"），别写抽象词（"craftsmanship"）。
两个图库都按 IP 限流：脚本已经排队、遇到 429 会等，别自己开并发去抓。
退出码 1 = 一张都没拿到。
"""
import argparse
import io
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

COMMONS = "https://commons.wikimedia.org/w/api.php"
OPENVERSE = "https://api.openverse.org/v1/images/"
UA = "huashu-design-image-fetcher/2.0 (https://github.com/alchaincyf/huashu-design)"   # Wikimedia 要求带能辨认的 UA，否则 429
CTYPE_EXT = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif", "image/svg+xml": ".svg",
             "video/webm": ".webm", "video/mp4": ".mp4", "video/ogg": ".ogv", "application/ogg": ".ogv"}
_direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_last, _closed, _lock = {}, {}, threading.Lock()


class Busy(RuntimeError):
    """图库限流或太忙：和「没有这种图」是两回事，换关键词没用。"""


def get(url, timeout=20, tries=3, gap=0.0):
    """取一个网址：同一站点隔开 gap 秒；429/503 按 Retry-After 等；走代理连不上就直连再试一次。"""
    host, err = urllib.parse.urlparse(url).netloc, None
    if host in _closed:
        raise Busy(_closed[host])
    for n in range(tries):
        with _lock:   # 几个线程一起取缩略图时，同一站点仍按 gap 排队出发
            start = max(time.time(), _last.get(host, 0) + gap)
            _last[host] = start
        time.sleep(max(0, start - time.time()))
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with (urllib.request.urlopen if n % 2 == 0 else _direct.open)(req, timeout=timeout) as r:
                return r.read(), (r.headers.get("Content-Type") or "").split(";")[0]
        except urllib.error.HTTPError as e:
            err = e
            if e.code not in (429, 500, 502, 503):
                break
            ra = e.headers.get("Retry-After") or ""
            wait = int(ra) if ra.isdigit() else 4 * (n + 1)
            if wait > 15:   # 要等好几分钟：这一轮别再碰它，马上换下一个图库
                _closed[host] = f"被限流，约 {-(-wait // 60)} 分钟后恢复"
                raise Busy(_closed[host])
            time.sleep(wait)
        except Exception as e:
            err = e
    raise RuntimeError(err)


def plain(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def from_commons(q, n, width):
    url = COMMONS + "?" + urllib.parse.urlencode({
        "action": "query", "format": "json", "generator": "search", "gsrsearch": f"{q} filetype:bitmap", "gsrnamespace": 6,
        "gsrlimit": n, "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": width})
    for k in range(3):   # 搜索太忙时它回 200 加一个 error，不是空结果
        data = json.loads(get(url, gap=1.0)[0])
        if "error" not in data:
            break
        time.sleep(3 * (k + 1))
    else:
        raise Busy(data["error"].get("code", "error"))
    pages = sorted(((data.get("query") or {}).get("pages") or {}).values(), key=lambda p: p.get("index", 0))
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        url = ii.get("thumburl") or ii.get("url")
        if url:
            m = ii.get("extmetadata") or {}
            yield {"q": q, "title": p.get("title", "").replace("File:", ""), "w": ii.get("width"), "h": ii.get("height"), "url": url,
                   "thumb": re.sub(r"/\d+px-", "/330px-", url), "license": plain((m.get("LicenseShortName") or {}).get("value")) or "?",
                   "author": plain((m.get("Artist") or {}).get("value")) or "?", "page": ii.get("descriptionurl", "")}


def from_commons_video(q, n, width):
    """视频：挑宽度不超过 width 的最大那档转码，原片常有几百 MB。"""
    url = COMMONS + "?" + urllib.parse.urlencode({
        "action": "query", "format": "json", "generator": "search", "gsrsearch": f"{q} filetype:video", "gsrnamespace": 6, "gsrlimit": n,
        "prop": "videoinfo", "viprop": "url|size|extmetadata|derivatives", "viurlwidth": 330})
    data = json.loads(get(url, gap=1.0)[0])
    if "error" in data:
        raise Busy(data["error"].get("code", "error"))
    for p in sorted(((data.get("query") or {}).get("pages") or {}).values(), key=lambda p: p.get("index", 0)):
        vi = (p.get("videoinfo") or [{}])[0]
        ds = [d for d in vi.get("derivatives") or [] if d.get("src") and "video" in (d.get("type") or "") and int(d.get("width") or 0) <= width]
        best = max(ds, key=lambda d: (int(d.get("width") or 0), "vp9" in d.get("type", "")), default=None)
        if not best:
            continue
        m = vi.get("extmetadata") or {}
        src = best["src"] if best["src"].startswith("http") else "https:" + best["src"]
        yield {"q": q, "title": p.get("title", "").replace("File:", ""), "w": best.get("width"), "h": best.get("height"), "url": src, "sec": round(vi.get("duration") or 0),
               "thumb": vi.get("thumburl") or "", "license": plain((m.get("LicenseShortName") or {}).get("value")) or "?",
               "author": plain((m.get("Artist") or {}).get("value")) or "?", "page": vi.get("descriptionurl", "")}


def from_openverse(q, n, width):
    data = json.loads(get(OPENVERSE + "?" + urllib.parse.urlencode(
        {"q": q, "license": "by,by-sa,cc0,pdm", "page_size": n}), gap=3.0)[0])
    for x in data.get("results") or []:
        yield {"q": q, "title": x.get("title") or "", "w": x.get("width"), "h": x.get("height"), "url": x["url"], "thumb": x.get("thumbnail") or x["url"],
               "license": f'{(x.get("license") or "?").upper()} {x.get("license_version") or ""}'.strip(), "author": x.get("creator") or "?",
               "page": x.get("foreign_landing_url") or ""}


def search(queries, n, width, video=False):
    out, seen, busy = [], set(), False
    for q in queries:
        got, hit = [], False
        for name, fn in ((("Commons", from_commons_video),) if video else (("Commons", from_commons), ("Openverse", from_openverse))):
            if len(got) >= n:
                break
            try:
                got += list(fn(q, n - len(got), width))
            except Exception as e:
                hit = hit or isinstance(e, Busy)
                print(f"[跳过] {name}「{q}」：{e}", file=sys.stderr)
        fresh = [g for g in got if g["url"] not in seen]
        seen |= {g["url"] for g in fresh}
        if not fresh and not hit:
            print(f"[没有] 「{q}」没找到，换个更具体的英文词", file=sys.stderr)
        busy = busy or hit
        out += fresh
    if busy:
        print("图库限流或太忙，不是关键词的问题：先去写方向卡和版面，几分钟后重跑同一条命令；别写脚本并发去抓，会等得更久", file=sys.stderr)
    return out


def contact_sheet(items, path):
    from PIL import Image, ImageDraw

    def thumb(it):
        try:
            return get(it["thumb"], tries=2, gap=0.1)[0]
        except Exception:
            return b""
    with ThreadPoolExecutor(4) as ex:
        thumbs = list(ex.map(thumb, items))
    cols, w, h = 6, 300, 250
    sheet = Image.new("RGB", (cols * w, -(-len(items) // cols) * h), "white")
    d = ImageDraw.Draw(sheet)
    for k, it in enumerate(items):
        x, y = k % cols * w, k // cols * h
        try:
            im = Image.open(io.BytesIO(thumbs[k])).convert("RGB")
            im.thumbnail((w - 10, h - 30))
            sheet.paste(im, (x + 5, y + 24))
        except Exception:
            d.text((x + 8, y + 100), "thumb failed", fill="gray")
        d.text((x + 6, y + 6), f'#{k + 1}  {it["w"]}x{it["h"]}  {it["license"][:18]}'.encode("ascii", "replace").decode(), fill="black")
    sheet.save(path, quality=85)


def download(it, out):
    body, ctype = get(it["url"], timeout=300 if it.get("sec") else 60, gap=0.5)
    ext = CTYPE_EXT.get(ctype) or os.path.splitext(urllib.parse.urlparse(it["url"]).path)[1].lower()
    ext = ext if ext in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg", ".webm", ".mp4", ".ogv") else ".jpg"
    stem = re.sub(r"[^\w\-]+", "_", f'{it["q"]}_{os.path.splitext(it["title"])[0]}')[:55].strip("_")
    path = out / (stem + ext)
    k = 2
    while path.exists():
        path, k = out / f"{stem}-{k}{ext}", k + 1
    path.write_bytes(body)
    print(f'[OK] {path}  | {it["license"]} | {it["author"][:60]} | {it["page"]}')
    src = out / "图片来源.md"
    with src.open("a", encoding="utf-8") as f:
        f.write(("" if src.stat().st_size else "# 图片来源\n\n") + f'- `{path.name}`：{it["title"]}，{it["author"]}，{it["license"]}，{it["page"]}\n')
    return path


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--query", nargs="+", help="一个或多个英文关键词")
    ap.add_argument("--out", required=True, help="输出目录（建议 项目/assets/img）")
    ap.add_argument("--look", action="store_true", help="只拼候选总览图，不下载原图")
    ap.add_argument("--take", nargs="+", type=int, help="下载上次 --look 里的第几张")
    ap.add_argument("--video", action="store_true", help="找视频（Wikimedia Commons）")
    ap.add_argument("--count", type=int, help="每个关键词几张（直接下载默认 2，--look 默认 12）")
    ap.add_argument("--width", type=int, default=1600, help="下载宽度 px（默认 1600）")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cand = out / "_候选.json"
    if a.take:
        if not cand.exists():
            print(f"没有 {cand}：先用 --look 看候选", file=sys.stderr)
            return 2
        items = json.loads(cand.read_text(encoding="utf-8"))
        bad = [k for k in a.take if not 1 <= k <= len(items)]
        if bad:
            print(f"没有这几号：{bad}（一共 {len(items)} 张）", file=sys.stderr)
            return 2
        items = [items[k - 1] for k in a.take]
    elif a.query:
        items = search(a.query, a.count or (12 if a.look else 2), a.width, a.video)
        if a.look and items:
            cand.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
            try:
                contact_sheet(items, out / "_候选.jpg")
                print(f"候选 {len(items)} 张 → 打开看：{out / '_候选.jpg'}")
            except ImportError:
                print("没装 Pillow，拼不了总览图（pip install pillow）；先看清单挑：")
            for k, it in enumerate(items, 1):
                print(f'  #{k}  {it["w"]}x{it["h"]}{"  %d秒" % it["sec"] if it.get("sec") else ""}  {it["license"]}  {it["q"]} | {it["title"][:70]}')
            print(f'看中的：python3 "{os.path.abspath(__file__)}" --out "{out}" --take 编号 编号')
            return 0
    else:
        ap.error("要么给 --query，要么给 --take")
    got = []
    for it in items:
        try:
            got.append(download(it, out))
        except Exception as e:
            print(f'[下载失败] {it["title"][:60]}：{e}', file=sys.stderr)
    print(f"\n共下载 {len(got)} 张到 {out}。逐张打开看：对不对题、清不清楚；不合适的删掉。来源和许可在 图片来源.md，CC BY 的要在页面或交付说明里署名。")
    if not got:
        print("一张都没拿到：换关键词，或照 references/materials.md「图从哪来」换下一个来源", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
