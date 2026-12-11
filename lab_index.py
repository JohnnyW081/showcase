"""首页渲染：分栏（V3）。只影响 dist/index.html。"""
from __future__ import annotations

from html import escape as e

from lab_page import LAB_CSS   # noqa: F401  (CSS 由 build.py 注入)

RECENT_N = 12          # 首页列出的最近记录条数


def _d(iso: str) -> str:
    """2025-11-28 -> 2025.11.28"""
    return (iso or "").replace("-", ".")


def lang_switch(base: str, current: str = "zh-CN", zh_path: str = "",
                pairs: set[str] | None = None) -> str:
    """中/英切换。当前语言渲染成不可点的 span，避免点自己刷新。

    base：回站根的相对前缀；zh_path：当前页在中文站的相对路径（不带 .html）；
    pairs：有英文对应页的路径集合 —— 显式传入，不跨模块读全局
    （跨模块读 build.EN 时会在导入时序上拿到空值，踩过一次）。
    """
    p = zh_path.strip("/")
    if pairs and p and p in pairs:
        # 文章归档 /en/a 的实际落点是 /en/a/（目录下有 index.html），
        # 少写斜杠会多一次 307，链接直接给最终地址
        en_href = base + "en/" + p + ("/" if p == "a" else "")
    else:
        en_href = base + "en/"
    zh_href = base or "./"
    zs = ('<span class="lg-on" aria-current="true">中文</span>'
          if current.startswith("zh") else
          f'<a href="{zh_href}">中文</a>')
    es = ('<span class="lg-on" aria-current="true">EN</span>'
          if current == "en" else f'<a href="{en_href}">EN</a>')
    return f'<div class="lab-lang">{zs}<i>/</i>{es}</div>'


def build_lab_index(site: dict, cats: list[dict], items: list[dict],
                    articles: list[dict], tag_counts: dict[str, int],
                    tag_page_min: int, page, thumb_version,
                    pairs: set[str] | None = None) -> str:
    """V3：左侧固定栏 + 右侧滚动画廊。

    编号是真实序号（记录 #214 倒序），供定位不供装饰。
    """
    for c in cats:
        c["_n"] = len([i for i in items if i["category"] == c["id"]])
    cat_name = {c["id"]: c["name"] for c in cats}
    n_art = len(articles)

    # ---------------- 作品卡 ----------------
    works = sorted(items, key=lambda x: x.get("date") or "", reverse=True)
    cards = []
    for it in works:
        th = it.get("thumb")
        pic = ""
        if th:
            v = thumb_version(th)
            q = f"?v={v}" if v else ""
            pic = f'<img src="thumbs/{e(it["id"])}.webp{q}" alt="" loading="lazy">'
        wip = " wip" if it.get("status") == "wip" else ""
        flag = '<span class="flag">进行中</span>' if wip else ""
        meta = f'{cat_name.get(it["category"], "")} · {_d(it.get("date", ""))}'
        cards.append(
            f'<a class="wc{wip}" href="p/{e(it["id"])}" data-cat="{e(it["category"])}">'
            f'<div class="p">{pic}{flag}</div>'
            f'<div class="b"><div class="t">{e(it["title"])}</div>'
            f'<div class="m">{e(meta)}</div></div></a>'
        )
    wall = "".join(cards)

    # ---------------- 记录列表 ----------------
    total_art = len(articles)
    arows = []
    for i, a in enumerate(articles[:RECENT_N]):
        arows.append(
            f'<a class="arow" href="a/{e(a["slug"])}">'
            f'<span class="n">#{total_art - i}</span>'
            f'<span class="t">{e(a["title"])}</span>'
            f'<span class="d">{_d(a.get("date", ""))}</span></a>'
        )
    art_rows = "".join(arows)

    # ---------------- 左栏标签 ----------------
    tags = [(t, n) for t, n in sorted(tag_counts.items(), key=lambda kv: -kv[1])
            if n >= tag_page_min][:12]
    tag_html = "".join(f'<a href="t/{e(t)}/">{e(t)} {n}</a>' for t, n in tags)

    # ---------------- 左栏导航（分类 + 记录） ----------------
    nav = []
    for c in cats:
        href = "a/" if c["id"] == "write" else f"c/{c['id']}"
        cnt = n_art if c["id"] == "write" else c["_n"]
        unit = "篇" if c["id"] == "write" else ""
        nav.append(f'<a href="{href}">{e(c["name"])}<b>{cnt}{unit}</b></a>')
    nav_html = "".join(nav)

    year = (articles[0].get("date", "")[:4] if articles else "")

    body = f"""<div id="lab">
<aside class="lab-side">
<span class="lab-mark">LAB / {year}</span>
<h1>{e(site["name"])}</h1>
<p class="lab-lead">{len(items)} 件作品<br>{n_art} 篇记录</p>
<nav class="lab-nav">{nav_html}</nav>
<div class="lab-side-foot">
{lang_switch("", "zh-CN", "", pairs)}
<p class="h">索引</p>
<div class="lab-tgs">{tag_html}</div>
<div class="lab-theme">
<button data-th="light">浅色</button>
<button data-th="dark">深色</button>
</div>
</div>
</aside>

<main class="lab-main">
<div class="lab-bar">
<input class="lab-search" id="q" type="search" placeholder="搜索标题">
<div class="lab-filter" id="filter">
<button class="active" data-cat="all">全部</button>
{"".join(f'<button data-cat="{e(c["id"])}">{e(c["name"])}</button>' for c in cats if c["id"] != "write")}
</div>
</div>

<h2 class="lab-sec-h">作品 <span class="c">{len(items)}</span></h2>
<div class="lab-wall" id="feed">{wall}</div>

<h2 class="lab-sec-h">记录 <span class="c">{n_art} 篇</span>
<span class="more"><a href="a/">全部记录</a></span></h2>
<div class="lab-list">{art_rows}</div>
<div class="lab-foot">
<a href="sitemap.xml">sitemap</a>
<a href="a/">全部 {n_art} 篇</a>
<span>build.py 生成</span>
<span class="visit" id="visits" hidden>访问 <b id="visits-n">0</b> 人</span>
</div>
</main>
</div>"""

    return page(f'{site["name"]} · {site["tagline"]}', site["tagline"],
                body, path="", body_class="lab-body")

# ============================================================================
# 内页统一外壳：左栏（导航/标签/主题）+ 右栏（页面内容）
# ============================================================================
def lab_shell(site: dict, cats: list[dict], n_art: int,
              tag_counts: dict[str, int], tag_page_min: int,
              current: str, main_html: str, base: str = "",
              articles_year: str = "", zh_path: str = "",
              pairs: set[str] | None = None) -> str:
    """把任意页面内容包进「分栏」外壳。

    base 是回站根的相对前缀（"" / "../" / "../../"），左栏链接都用它拼。
    current 用来标记当前分类（aria-current）。
    """
    def url(p: str) -> str:
        return (base or ".") + ("/" + p if p else "")

    # 分类导航
    nav = []
    for c in cats:
        href = url("a") if c["id"] == "write" else url(f"c/{c['id']}")
        cnt = n_art if c["id"] == "write" else c.get("_n", 0)
        unit = " 篇" if c["id"] == "write" else ""
        cur = ' aria-current="page"' if c["id"] == current else ""
        nav.append(f'<a href="{href}"{cur}>{e(c["name"])}<b>{cnt}{unit}</b></a>')

    tags = [(t, n) for t, n in sorted(tag_counts.items(), key=lambda kv: -kv[1])
            if n >= tag_page_min][:12]
    tag_html = "".join(
        f'<a href="{url("t/" + t)}/">{e(t)} {n}</a>' for t, n in tags)

    # 顶部标记：有文章就用最新年份，否则只写 LAB（避免出现 "LAB / " 这样的空尾巴）
    year = (articles_year or "")
    mark = f'LAB / {year}' if year else 'LAB'
    return f"""<div id="lab">
<aside class="lab-side">
<span class="lab-mark">LAB / {year}</span>
<a href="{url("")}" style="text-decoration:none;color:inherit">
<h1>{e(site["name"])}</h1></a>
<p class="lab-lead">{len([c for c in cats])} 个分类<br>{n_art} 篇记录</p>
<nav class="lab-nav">{"".join(nav)}</nav>
<div class="lab-side-foot">
{lang_switch(base, "zh-CN", zh_path, pairs)}
<p class="h">索引</p>
<div class="lab-tgs">{tag_html}</div>
<div class="lab-theme">
<button data-th="light">浅色</button>
<button data-th="dark">深色</button>
</div>
</div>
</aside>
<main class="lab-main">{main_html}
<div class="lab-foot">
<a href="{url("sitemap.xml")}">sitemap</a>
<a href="{url("a")}/">全部 {n_art} 篇</a>
<span>build.py 生成</span>
<span class="visit" id="visits" hidden>访问 <b id="visits-n">0</b> 人</span>
</div>
</main>
</div>"""
