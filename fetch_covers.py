#!/usr/bin/env python3
"""给文章抓封面图。

图源只用 **CC 授权 / 公有领域** 的 Openverse（聚合 Flickr、Wikimedia 等），
可商用，且保留作者与许可信息写进 data/covers.json，页面上显示来源。

做法不是「每篇搜一个词」——214 次请求又慢又容易撞限流，
而是「按主题建图池，再把图池里的图分给文章」：
  1. 每个主题抓 1~2 页候选（只拿元数据，不下载）
  2. 过滤：尺寸、比例、关键词黑名单（成人/无关内容）
  3. 按标签亲密度给文章分配未用过的图
  4. 只下载真正用到的图，中心裁剪 4:3 → 720px 宽 webp

用法：
    python fetch_covers.py            # 抓并分配
    python fetch_covers.py --dry-run  # 只看候选质量，不下载
    python fetch_covers.py --refetch  # 忽略已有缓存，重新抓元数据
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import random
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).parent
ARTICLES = ROOT / "data" / "articles.json"
TAGMAP = ROOT / "data" / "tagmap.json"
DIST = ROOT / "dist"
# 存到 data/covers，构建时由 build.py 拷进 dist，保证 dist 可重建
OUT_DIR = ROOT / "data" / "covers"
CACHE = ROOT / "data" / "cover_pool.json"       # 候选元数据缓存
COVERS = ROOT / "data" / "covers.json"          # 最终分配结果
DEAD = ROOT / "data" / "cover_dead.json"        # 死链黑名单（Openverse 索引过期）
UA = {"User-Agent": "JohnnyLab-CoverBot/1.0 (personal static site)"}
API = "https://api.openverse.org/v1/images/"

# 分主题映射。顺序即优先级：先匹配越具体的规则。
# ⚠️ 刻意不用 "tights"/"pantyhose"/"stockings" 这类词——
# CC 图库里这些查询的结果绝大多数是 crossdress/lingerie 标签的真人私照，
# 既不适合公开展示，也涉及他人肖像。丝袜类文章统一配织物/材质图。
RULES: list[tuple[tuple[str, ...], tuple[str, ...]]] = [
    # (命中这些标签或标题词 -> 用这些查询)
    (("灰丝袜", "灰色"), ("grey wool texture", "knit fabric")),
    (("黑丝袜", "黑色丝袜"), ("black fabric texture", "leather texture")),
    (("红丝袜", "红丝"), ("wool fabric", "color palette fabric")),
    (("白袜",), ("white socks", "knit fabric")),
    (("菱格袜", "菱格"), ("argyle socks", "knit fabric")),
    (("袜套短靴", "袜套"), ("ankle boots",)),
    (("过膝靴", "过膝"), ("over the knee boots", "knee high boots")),
    (("长靴", "靴"), ("knee high boots", "ankle boots")),
    (("小猫跟",), ("kitten heels",)),
    (("玛丽珍鞋",), ("mary jane shoes",)),
    (("乐福鞋",), ("loafers shoes",)),
    (("粗跟",), ("block heel shoes",)),
    (("高跟鞋",), ("high heel shoes",)),
    (("裤袜", "加绒丝袜", "透视丝袜", "设计师丝袜"),
     ("knit fabric", "textile texture", "fabric swatches")),
    # 丝袜是大主题，放在鞋类之前，否则会被「高跟鞋」抢走全部题材
    (("丝袜", "丝襪"),
     ("textile texture", "knit fabric", "fabric swatches",
      "wool fabric", "denim fabric", "loom weaving")),
    # 工艺/技术/材料
    (("工艺", "编织", "织机", "纱线", "材质", "无缝", "尼龙", "再生"),
     ("loom weaving", "yarn spools", "textile mill")),
    (("色彩", "配色", "低饱和", "色"), ("color palette fabric", "fabric swatches")),
    # 商业/市场/定价
    (("定价", "市场", "渠道", "电商", "供应链", "品牌", "营销", "成本", "品类"),
     ("shoe store interior", "shoes on shelf")),
    # 技术/工具/AI
    (("AI", "算法", "数据", "设计", "建模", "试穿", "客服", "修图", "摄影", "产品图"),
     ("sewing machine", "craft workshop")),
    # 场景
    (("婚礼",), ("wedding shoes",)),
    (("职场", "通勤", "办公"), ("office shoes",)),
    (("旅行", "出差", "徒步"), ("travel luggage shoes",)),
    # 潮流
    (("复古", "80年代", "90年代", "Y2K", "千禧", "老钱", "马术"),
     ("vintage fashion 1980s", "fashion boutique")),
    # 泛穿搭
    (("穿搭技巧", "搭配", "比例", "显瘦", "显高"),
     ("womens shoes", "ballet flats", "clothing rack", "shoes display")),
]
# 全兜底
FALLBACK_QUERIES = ["shoes display", "clothing rack", "fashion boutique",
                    "fabric swatches", "shoes on shelf"]

# 命这些词的图直接丢掉——图库里有不少无关/不适合公开展示的内容
BLOCK = [
    "crossdress", "cross-dress", "cross dressing", "sissy", "feminiz",
    "fetish", "bondage", "lingerie", "underwear", "bikini", "nude",
    "naked", "sexy", "erotic", "bodycon", "butt", "crotch", "upskirt",
    "porn", "adult", "nylons", "pantyhose", "stockings",
    "constantine", "neo", "police", "constabulary", "war", "weapon",
    "gun", "rifle", "soldier", "hitler", "nazi", "child labor",
]

MIN_W, MIN_H = 600, 450


def fetch_json(url: str, tries: int = 3) -> dict:
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except Exception as ex:                      # noqa: BLE001
            last = ex
            time.sleep(1.5 * (i + 1))                # 空响应/429 都靠退避
    raise RuntimeError(str(last))


def good(r: dict) -> bool:
    """尺寸、比例、内容三重过滤。"""
    w, h = r.get("width") or 0, r.get("height") or 0
    if w < MIN_W or h < MIN_H:
        return False
    ratio = w / h
    if not (0.6 <= ratio <= 2.2):                    # 太窄或太扁的裁出来难看
        return False
    text = " ".join(str(r.get(k) or "") for k in
                    ("title", "description", "tags")).lower()
    if any(b in text for b in BLOCK):
        return False
    if not (r.get("url") or "").startswith("http"):
        return False
    return True


def collect(queries: list[str], pages: int = 3) -> list[dict]:
    """抓候选元数据，按 image id 去重。"""
    out: dict[str, dict] = {}
    for q in queries:
        for page in range(1, pages + 1):
            u = (API + "?q=" + urllib.parse.quote(q)
                 + "&page_size=20&page=" + str(page)
                 + "&license=cc0,pdm,by,by-sa&mature=false")
            try:
                d = fetch_json(u)
            except Exception as ex:                  # noqa: BLE001
                print(f"    ! {q} p{page} 失败：{str(ex)[:60]}")
                continue
            got = 0
            for r in d.get("results", []):
                if not good(r):
                    continue
                rid = r["id"]
                if rid in out:
                    continue
                out[rid] = {
                    "id": rid,
                    "query": q,
                    "url": r["url"],
                    "page": r.get("foreign_landing_url") or "",
                    "title": (r.get("title") or "").strip()[:80],
                    "creator": (r.get("creator") or "").strip()[:60],
                    "license": (r.get("license") or "").upper(),
                    "license_version": r.get("license_version") or "",
                }
                got += 1
            print(f"    {q} p{page}: +{got} 合格")
            time.sleep(0.8)
    return list(out.values())


def pick_queries(a: dict, tagmap: dict) -> list[str]:
    """按标签 + 标题词挑查询，返回候选查询链（第一个不够用就顺延）。"""
    tags = set(tagmap.get(a["slug"], [])) | set(a.get("tags", []))
    hay = a["title"]
    for keys, qs in RULES:
        if tags & set(keys) or any(k in hay for k in keys):
            return list(qs) + FALLBACK_QUERIES
    return list(FALLBACK_QUERIES)


def _try(url: str, timeout: int = 45) -> bytes | None:
    try:
        return urllib.request.urlopen(
            urllib.request.Request(url, headers=UA), timeout=timeout).read()
    except Exception:                                # noqa: BLE001
        return None


def download_image(pic: dict) -> bytes | None:
    """按图源分流下载。

    实测（2026-12）：
      - live.staticflickr.com 对连续请求直接 429，IP 级封，重试也没用
      - api.openverse.org/v1/images/<id>/thumb/ 能拿到 Flickr 图的 600px 版本
      - upload.wikimedia.org 不限流，但 /thumb/ 只接受白名单尺寸，原图反而更省事
    所以：Flickr 走 Openverse 缩略图，Wikimedia 走原图。
    """
    url = pic["url"]
    if "staticflickr" in url:
        raw = _try(f"https://api.openverse.org/v1/images/{pic['id']}/thumb/")
        if raw and len(raw) > 3000:
            return raw
        return None
    if "upload.wikimedia.org" in url:
        raw = _try(url)
        if raw and len(raw) > 3000:
            return raw
        return _try(f"https://api.openverse.org/v1/images/{pic['id']}/thumb/")
    raw = _try(url)
    if raw and len(raw) > 3000:
        return raw
    return _try(f"https://api.openverse.org/v1/images/{pic['id']}/thumb/")


def crop_webp(raw: bytes, dest: Path, width: int = 720) -> bool:
    """中心裁剪成 4:3，转 webp。和缩略图脚本保持同一套尺寸。"""
    from PIL import Image
    try:
        im = Image.open(io.BytesIO(raw))
        im = im.convert("RGB")
    except Exception:                                # noqa: BLE001
        return False
    w, h = im.size
    target = 4 / 3
    if w / h > target:                               # 太宽，裁两边
        nw = int(h * target)
        im = im.crop(((w - nw) // 2, 0, (w + nw) // 2, h))
    else:                                            # 太高，裁上下
        nh = int(w / target)
        im = im.crop((0, (h - nh) // 2, w, (h + nh) // 2))
    if im.width > width:
        im = im.resize((width, int(width / target)), Image.LANCZOS)
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.save(dest, "WEBP", quality=84, method=6)
    return True


def pix_hash(dest: Path) -> str:
    """同内容不同图 ID 的情况不少（Openverse 索引里有重复条目），靠这个去重。"""
    from PIL import Image
    with Image.open(dest) as im:
        return hashlib.md5(im.convert("RGB").resize((16, 16)).tobytes()).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--refetch", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()

    arts = json.loads(ARTICLES.read_text("utf-8"))
    tagmap = (json.loads(TAGMAP.read_text("utf-8"))["by_article"]
              if TAGMAP.exists() else {})

    # ---- 1. 候选池 ----
    if CACHE.exists() and not a.refetch:
        pool = json.loads(CACHE.read_text("utf-8"))
        print(f"[1/4] 用缓存候选池：{len(pool)} 张")
    else:
        queries = []
        for _, qs in RULES:
            for q in qs:
                if q not in queries:
                    queries.append(q)
        for q in FALLBACK_QUERIES:
            if q not in queries:
                queries.append(q)
        print(f"[1/4] 抓候选元数据，{len(queries)} 个主题 x 2 页")
        pool = collect(queries)
        CACHE.write_text(json.dumps(pool, ensure_ascii=False, indent=1), "utf-8")
        print(f"      合格候选 {len(pool)} 张 -> {CACHE.name}")

    if a.dry_run:
        print("\n[dry-run] 候选样例：")
        for r in pool[:12]:
            print(f"  {r['license']:6s} {r['query'][:22]:24s} {r['title'][:34]}")
        return

    # ---- 2. 分配 ----
    dead: set[str] = set()
    if DEAD.exists():
        dead = set(json.loads(DEAD.read_text("utf-8")))
        print(f"      跳过已知死链 {len(dead)} 张")
    live_pool = [r for r in pool if r["id"] not in dead]

    by_query: dict[str, list[dict]] = {}
    for r in live_pool:
        by_query.setdefault(r["query"], []).append(r)
    for lst in by_query.values():
        random.Random(42).shuffle(lst)               # 固定种子，结果可复现

    # 上一轮已成功的，直接复用（续传）
    prev = {}
    if COVERS.exists():
        try:
            prev = json.loads(COVERS.read_text("utf-8"))
        except Exception:                            # noqa: BLE001
            prev = {}

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    used: set[str] = set()
    seen_pix: set[str] = set()                       # 已用图片的像素哈希
    assign: dict[str, dict] = {}
    newly_dead: list[str] = []
    ok = fail = 0
    todo = arts[:a.limit] if a.limit else arts
    MAX_TRY = 15                                     # 单篇最多试这么多候选

    print("[2/4] 分配并下载")
    for n, art in enumerate(todo, 1):
        slug = art["slug"]
        old = prev.get(slug)
        if old:
            f = ROOT / "data" / old["file"]
            if f.exists() and f.stat().st_size > 2000:
                ph = pix_hash(f)
                if ph in seen_pix:
                    # 续传时也要查重，否则「前一篇复用、后一篇新下」会撞成同一张
                    f.unlink(missing_ok=True)
                else:
                    assign[slug] = old
                    seen_pix.add(ph)
                    ok += 1
                    continue

        got = None
        tried = 0
        for q in pick_queries(art, tagmap):
            if got or tried >= MAX_TRY:
                break
            for pic in by_query.get(q, []):
                if got or tried >= MAX_TRY:
                    break
                if pic["id"] in used:
                    continue
                tried += 1
                used.add(pic["id"])
                raw = download_image(pic)
                if not raw or len(raw) < 3000:
                    newly_dead.append(pic["id"])     # 死链，下一轮不再用
                    continue
                stem = hashlib.md5(slug.encode()).hexdigest()[:12]
                dst = OUT_DIR / f"{stem}.webp"
                if not crop_webp(raw, dst):
                    continue
                ph = pix_hash(dst)
                if ph in seen_pix:                   # 同内容换一张
                    dst.unlink(missing_ok=True)
                    continue
                seen_pix.add(ph)
                got = pic
                time.sleep(0.4)
        if not got:
            # 主题池全废，从全站活池里随便捞一张能下的
            for pic in live_pool:
                if tried >= 40:
                    break
                if pic["id"] in used:
                    continue
                tried += 1
                used.add(pic["id"])
                raw = download_image(pic)
                if not raw or len(raw) < 3000:
                    newly_dead.append(pic["id"])
                    continue
                stem = hashlib.md5(slug.encode()).hexdigest()[:12]
                dst = OUT_DIR / f"{stem}.webp"
                if crop_webp(raw, dst):
                    ph = pix_hash(dst)
                    if ph in seen_pix:
                        dst.unlink(missing_ok=True)
                        continue
                    seen_pix.add(ph)
                    got = pic
                    break
        if got:
            assign[slug] = got
            ok += 1
        else:
            fail += 1
            print(f"    ! 放弃 {slug[:24]}")
        if n % 25 == 0:
            print(f"    {n}/{len(todo)} … 成功 {ok}")

    print(f"      成功 {ok}，失败 {fail}，共 {len(todo)}，用图 {len(assign)} 张")
    if newly_dead:
        dead |= set(newly_dead)
        DEAD.write_text(json.dumps(sorted(dead), ensure_ascii=False, indent=1),
                        "utf-8")
        print(f"      记下死链 {len(newly_dead)} 张 -> {DEAD.name}")

    # ---- 4. 落盘 ----
    out = {}
    for slug, pic in assign.items():
        if "file" in pic:                            # 复用的旧记录
            out[slug] = pic
            continue
        stem = hashlib.md5(slug.encode()).hexdigest()[:12]
        f = OUT_DIR / f"{stem}.webp"
        if not f.exists():
            continue
        out[slug] = {
            "file": f"covers/{stem}.webp",
            "credit": pic["creator"],
            "license": pic["license"] + (f" {pic['license_version']}".strip()
                                         if pic["license_version"] else ""),
            "source": pic["page"] or pic["url"],
            "title": pic["title"],
            "query": pic["query"],
        }
    COVERS.write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf-8")
    print(f"[4/4] 封面映射 -> {COVERS}（{len(out)} 篇）")
    print(f"      图片 -> {OUT_DIR}（{len(list(OUT_DIR.glob('*.webp')))} 个 webp）")


if __name__ == "__main__":
    main()