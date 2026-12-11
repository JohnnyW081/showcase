"""英文站渲染（/en/）。中文站由 build.py 负责，这里只读英文文案。

设计原则：
1. 不复制中文站的构建逻辑，只覆盖「有英文文案的部分」——首页、分类页、项目详情。
2. 文章区不翻译，只出一页归档说明，并用 hreflang 把读者送回中文正文。
3. 所有内链都带 en/ 前缀，回到站根的链接走 base="../../" 这类相对前缀。
"""
from __future__ import annotations

from html import escape as e
from urllib.parse import quote

RECENT_N = 6


def _d(iso: str) -> str:
    return (iso or "").replace("-", ".")


def shell(site_en: dict, cats: list[dict], n_items: int, n_art: int,
          current: str, main_html: str, base: str, ui,
          zh_path: str = "") -> str:
    """英文版分栏外壳。结构照搬 lab_shell，文案全走 ui()。

    base：回中文站根的相对前缀，英文页在 /en/ 下一层，所以至少 "../../"。
    """
    # base 语义：本页回到「中文站根」的相对前缀。
    #   /en/index.html  -> "../"
    #   /en/p/x.html    -> "../../"
    # 英文站内部链接 = base + "en/"
    def url(p: str) -> str:
        return base + p if p else base

    def en_url(p: str) -> str:
        return base + "en/" + p if p else base + "en/"

    # 回中文版的链接：base 已指向中文站根，再拼对应中文路径。
    # 目录类（a）的落点带尾斜杠，少写会多一次 307。
    z = (zh_path or "").strip("/")
    zh_link = base + (z + ("/" if z == "a" else "") if z else "")

    nav = []
    for c in cats:
        href = en_url("a") if c["id"] == "write" else en_url(f"c/{c['id']}")
        cnt = n_art if c["id"] == "write" else c.get("_n", 0)
        unit = " " + ui("ui.unit_records") if c["id"] == "write" else ""
        cur = ' aria-current="page"' if c["id"] == current else ""
        nav.append(f'<a href="{href}"{cur}>{e(c["name"])}<b>{cnt}{unit}</b></a>')

    return f"""<div id="lab">
<aside class="lab-side">
<span class="lab-mark">{ui("ui.lab_mark")} / EN</span>
<a href="{en_url("")}" style="text-decoration:none;color:inherit">
<h1>{e(site_en["name"])}</h1></a>
<p class="lab-lead">{n_items} {ui("ui.unit_projects")}<br>{n_art} {ui("ui.unit_records")}</p>
<nav class="lab-nav">{"".join(nav)}</nav>
<div class="lab-side-foot">
<div class="lab-lang">
<a href="{zh_link}" title="{ui("ui.lang_switch_title")}">中文</a><i>/</i><span class="lg-on" aria-current="true">EN</span>
</div>
<div class="lab-theme">
<button data-th="light">{ui("ui.theme_light")}</button>
<button data-th="dark">{ui("ui.theme_dark")}</button>
</div>
</div>
</aside>
<main class="lab-main">{main_html}
<div class="lab-foot">
<a href="{url("sitemap.xml")}">sitemap</a>
<span class="visit" id="visits" hidden><b id="visits-n">0</b> <span id="visits-u">visitors</span></span>
</div>
</main>
</div>"""


def build_index(cats: list[dict], items: list[dict], articles: list[dict],
                site_en: dict, ui, page) -> str:
    for c in cats:
        c["_n"] = len([i for i in items if i["category"] == c["id"]])
    cat_name = {c["id"]: c["name"] for c in cats}
    n_art = len(articles)

    works = sorted(items, key=lambda x: x.get("date") or "", reverse=True)
    cards = []
    for it in works:
        pic = (f'<img src="../{e(it["thumb"].rsplit(".", 1)[0])}.webp" '
               f'alt="" loading="lazy">') if it.get("thumb") else ""
        wip = " wip" if it.get("status") == "wip" else ""
        flag = f'<span class="flag">{ui("ui.status_wip")}</span>' if wip else ""
        meta = f'{cat_name.get(it["category"], "")} · {_d(it.get("date", ""))}'
        kw = " ".join([it["title"], it.get("category", ""), it.get("desc", "")]
                      + list(it.get("tags") or [])).lower()
        cards.append(
            f'<a class="wc{wip}" href="p/{e(it["id"])}" data-cat="{e(it["category"])}" '
            f'data-kw="{e(kw)}">'
            f'<div class="p">{pic}{flag}</div>'
            f'<div class="b"><div class="t">{e(it["title"])}</div>'
            f'<div class="m">{e(meta)}</div></div></a>')
    wall = "".join(cards)

    # 记录：只列最近的几篇，标题仍用中文原文——改标题会与正文不符，属于造假
    rows = "".join(
        f'<a class="arow" href="../a/{e(a["slug"])}">'
        f'<span class="n">#{n_art - i}</span>'
        f'<span class="t" lang="zh-CN">{e(a["title"])}</span>'
        f'<span class="d">{_d(a.get("date", ""))}</span></a>'
        for i, a in enumerate(articles[:RECENT_N]))

    body = f"""<div class="lab-bar">
<input class="lab-search" id="q" type="search" placeholder="{ui("ui.search_placeholder")}">
<div class="lab-filter" id="filter">
<button class="active" data-cat="all">{ui("ui.filter_all")}</button>
{"".join(f'<button data-cat="{e(c["id"])}">{e(c["name"])}</button>' for c in cats if c["id"] != "write")}
</div>
</div>

<h2 class="lab-sec-h">{ui("ui.sec_works")} <span class="c">{len(items)}</span></h2>
<div class="lab-wall" id="feed">{wall}</div>

<h2 class="lab-sec-h">{ui("ui.sec_records")} <span class="c">{n_art}</span>
<span class="more"><a href="../a/">{ui("ui.more_records")}</a></span></h2>
<div class="lab-list">{rows}</div>
</main>
</div>"""

    tip = f'{site_en["name"]} · {site_en["tagline"]}'
    # /en/ 首页回中文站根
    # /en/index.html 在 dist/en/ 下一层，回站根只需 ../
    main = shell(site_en, cats, len(items), n_art, "", body, "../", ui,
                 zh_path="")
    return page(tip, site_en["tagline"], main, base="../", path="en",
                lang="en", body_class="lab-body", alt_path="")


def build_category(cat: dict, cats: list[dict], items: list[dict],
                   articles: list[dict], site_en: dict, ui, page,
                   n_items_total: int = 0) -> str:
    cards = "".join(_card(it, ui) for it in items)
    empty = (f'<p style="color:var(--faint);padding:8px 0 30px">'
             f'{ui("ui.empty_category")}</p>') if not items else ""
    body = f"""<nav class="crumb" aria-label="breadcrumb">
<a href="../">{ui("ui.crumb_home")}</a><i>/</i>
<span aria-current="page">{e(cat["name"])}</span>
</nav>
<section class="controls">
<input class="search" id="q" type="search" placeholder="{ui("ui.search_in", cat=cat["name"])}">
</section>
<div class="sec"><h2>{e(cat["name"])}</h2>
<span class="n">{len(items)} · {e(cat.get("desc") or "")}</span></div>
<div class="grid wide">{cards}</div>{empty}"""
    main = shell(site_en, cats, n_items_total or len(items), len(articles),
                 cat["id"], body, "../../", ui, zh_path=f"c/{cat['id']}")
    return page(f'{cat["name"]} · {site_en["name"]}', cat.get("desc") or "",
                main, base="../../", path=f"en/c/{cat['id']}", lang="en", body_class="lab-body",
                alt_path=f"c/{cat['id']}")


def _card(it: dict, ui) -> str:
    wip = (f'<span class="pill wip">{ui("ui.status_wip")}</span>'
           if it.get("status") == "wip" else "")
    pills = (f'<span class="pill free">{e(it["kind_pill"])}</span>'
             if it.get("status") != "wip" and it.get("kind_pill") else "")
    pic = (f'<div class="ico"><img src="../../{e(it["thumb"].rsplit(".", 1)[0])}.webp" '
           f'alt="{e(it["title"])}" loading="lazy"></div>') if it.get("thumb") else ""
    kw = " ".join([it["title"], it.get("category", ""), it.get("desc", "")]
                  + list(it.get("tags") or [])).lower()
    return f"""<a class="card" href="../p/{e(it["id"])}" data-cat="{e(it["category"])}" data-kw="{e(kw)}">
{pic}
<div class="card-main">
<div class="card-title"><span class="t">{e(it["title"])}</span>{wip}</div>
<p class="card-sub">{e(it.get("tags_line") or it.get("desc") or "")}</p>
<div class="card-foot">{pills}</div>
</div>
</a>"""


def _icon(it: dict, base: str) -> str:
    """详情页缩略图。走 it["thumb"] 字段，不要硬拼 id —— 两者不一定同名。"""
    th = it.get("thumb")
    if th:
        webp = th.rsplit(".", 1)[0] + ".webp"
        ver = (it.get("_thumb_ver") or "")
        q = f"?v={ver}" if ver else ""
        return (f'<div class="ico"><img src="{base}{e(webp)}{q}" '
                f'alt="{e(it["title"])}" loading="lazy" decoding="async"></div>')
    glyph = {"game": "🎮", "tool": "🛠", "create": "🎨", "write": "✍️"}.get(
        it.get("category", ""), "◆")
    return f'<div class="ico">{glyph}</div>'


def build_detail(it: dict, cat: dict, cats: list[dict], articles: list[dict],
                 site_en: dict, ui, page, n_items_total: int = 0) -> str:
    entry = it.get("entry") or {}
    live = (it.get("live") or "").strip()
    ekey = (entry.get("src") or "").strip()
    target = ekey if ekey and ekey != "#" else live
    label = it.get("_entry_label") or ui("ui.btn_open")

    block, btn = "", ""
    if entry.get("kind") == "iframe" and ekey and ekey != "#":
        block = (f'<iframe class="frame" src="{e(ekey)}" '
                 f'title="{e(it["title"])}" loading="lazy"></iframe>')
    elif target:
        btn = (f'<a class="btn" href="{e(target)}" target="_blank" '
               f'rel="noopener">{e(label)}</a>')
    else:
        btn = f'<span class="btn ghost">{ui("ui.btn_pending")}</span>'
    src = (f'<a class="btn ghost" href="{e(it["repo"])}" target="_blank" '
           f'rel="noopener">{ui("ui.btn_source")}</a>') if it.get("repo") else ""
    wip = (f'<span class="pill wip">{ui("ui.status_wip")}</span>'
           if it.get("status") == "wip" else "")

    body = f"""<nav class="crumb" aria-label="breadcrumb">
<a href="../">{ui("ui.crumb_home")}</a><i>/</i>
<a href="../c/{e(cat["id"])}">{e(cat["name"])}</a><i>/</i>
<span aria-current="page">{e(it["title"])}</span>
</nav>
<div class="detail">
<div class="detail-head">
{_icon(it, "../../")}
<div><h1>{e(it["title"])} {wip}</h1>
<p class="sub">{e(it.get("tags_line") or "")}</p></div>
</div>
<p style="color:var(--muted);font-size:13.5px;line-height:1.8;margin:0;max-width:66ch">{e(it.get("desc") or "")}</p>
<div class="actions">{btn}{src}</div>
{block}
<div class="body">{e(it.get("detail") or "").strip()}</div>
</div>"""
    main = shell(site_en, cats, n_items_total or len(cats), len(articles),
                 it["category"], body, "../../", ui, zh_path=f"p/{it['id']}")
    return page(f'{it["title"]} · {site_en["name"]}', it.get("desc") or "",
                main, base="../../", path=f"en/p/{it['id']}", lang="en", body_class="lab-body",
                alt_path=f"p/{it['id']}")


def build_archive(articles: list[dict], cats: list[dict], site_en: dict,
                  ui, page, n_items_total: int = 0, base: str = "../../") -> str:
    """文章区英文归档页。不冒充英文内容，明确说明为何保留中文。"""
    n = len(articles)
    body = f"""<div class="detail">
<h1>{ui("ui.archive_heading")}</h1>
<p style="color:var(--muted);font-size:13.5px;line-height:1.9;margin:14px 0 0;max-width:68ch">{ui("ui.archive_body")}</p>
<div class="actions">
<a class="btn" href="../a/">{ui("ui.archive_cta")}</a>
<span class="btn ghost" aria-disabled="true">{ui("ui.archive_cta_note")}</span>
</div>
<p style="color:var(--faint);font-size:12.5px;line-height:1.9;margin:18px 0 0;max-width:68ch">{ui("ui.archive_note")}</p>
</div>"""
    main = shell(site_en, cats, n_items_total, n, "write", body, base, ui,
                 zh_path="a")
    return page(f'{ui("ui.archive_title")} · {site_en["name"]}',
                ui("ui.archive_desc"), main, base="../../", path="en/a",
                lang="en", body_class="lab-body", alt_path="a")
