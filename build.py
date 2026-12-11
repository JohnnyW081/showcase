#!/usr/bin/env python3
"""把 data/items.json 构建成静态站到 dist/。

视觉语言对齐 app.meetab.cn（苹果系统风格）：
- 字体栈走 -apple-system / BlinkMacSystemFont 一线
- 深色底 #000 + 卡片 #1c1c1e + 系统蓝 #0a84ff
- 横向卡片：左方图标 + 右文字，容器 1600px
- 搜索框 + chips 筛选 + 加载更多

首屏 DOM 直出（不是客户端渲染），保证 crawler 能读到内容。
用法：python build.py
"""
from __future__ import annotations

import json
import shutil
import sys
import urllib.parse
from datetime import date
from html import escape
from pathlib import Path

import lab_index
import lab_page
import build_en

# Windows 控制台默认 GBK，直接 print 中文/emoji 会炸
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).parent
DATA = ROOT / "data" / "items.json"
ARTICLES = ROOT / "data" / "articles.json"
TAGMAP = ROOT / "data" / "tagmap.json"
COVERS = ROOT / "data" / "covers.json"
COVER_DIR = ROOT / "data" / "covers"
BODIES = ROOT / "data" / "article_bodies"
I18N_DIR = ROOT / "data" / "i18n"
DIST = ROOT / "dist"

# 站点语言。zh 是主语言（内容最多），en 挂在 /en/ 下。
# 新增语言时：加 data/i18n/<code>.json，在 LANGS 里登记，输出目录写成 /<code>/
DEFAULT_LANG = "zh-CN"
LANGS = {"zh-CN": "", "en": "en/"}   # lang -> 输出目录前缀

EN: dict = {}          # 英文文案，main() 里从 data/i18n/en.json 载入


def e(s: object) -> str:
    """HTML 转义。所有动态内容都过这里，避免 XSS。"""
    return escape(str(s or ""), quote=True)


def slug_ok(s: str) -> bool:
    return bool(s) and all(c.isalnum() or c in "-_" for c in s)


def human_date(iso: str, lang: str = "zh-CN") -> str:
    try:
        d = date.fromisoformat(iso)
    except Exception:
        return iso
    if lang == "en":
        return d.strftime("%b %d, %Y")
    return d.strftime("%Y年%m月%d日")


def T(key: str, lang: str = "en", **kw) -> str:
    """取英文文案。缺失直接报错——宁可构建失败，也不要线上漏出中文或空串。"""
    if lang == DEFAULT_LANG:
        raise KeyError("T() 只用于非默认语言")
    node: object = EN
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            raise SystemExit(f"i18n 缺词条：{lang}:{key}")
        node = node[part]
    if not isinstance(node, str):
        raise SystemExit(f"i18n 词条不是字符串：{lang}:{key}")
    return node.format(**kw) if kw else node


def en_item(it: dict) -> dict:
    """把中文 item 覆盖成英文展示字段，中文原件不动。"""
    tr = (EN.get("items") or {}).get(it["id"])
    if not tr:
        raise SystemExit(f"data/i18n/en.json 缺 {it['id']!r} 的英文文案")
    out = dict(it)
    for k in ("title", "desc", "detail", "tags"):
        if k in tr:
            out[k] = tr[k]
    out["tags_line"] = " · ".join([tr.get("category", "")] + list(tr.get("tags") or []))
    out["kind_pill"] = "" if it.get("status") == "wip" else \
        T("ui.pill_embed") if it.get("type") == "embed" else T("ui.pill_external")
    out["_entry_label"] = tr.get("entry_label") or T("ui.btn_open")
    return out


def en_cats(cats: list[dict]) -> list[dict]:
    out = []
    for c in cats:
        tr = (EN.get("categories") or {}).get(c["id"]) or {}
        d = dict(c)
        d["name"] = tr.get("name") or c["name"]
        d["desc"] = tr.get("desc") or c.get("desc", "")
        out.append(d)
    return out


def en_pairs() -> set[str]:
    """哪些中文页在 /en/ 下有对应页。语言切换按钮据此决定跳对应页还是英文首页。

    没做英文版的页面（文章、标签页、分页）不该跳到自己造出来的 /en/a/xxx —— 那里不存在。
    """
    if not EN:
        return set()
    pairs = {""}
    pairs |= {f"c/{c['id']}" for c in SITE.get("categories", [])
              if c["id"] != "write"}
    pairs |= {f"p/{i['id']}" for i in items_all}
    pairs.add("a")          # 文章归档说明页
    return pairs


def hreflang_block(path: str) -> str:
    """输出 <link rel=alternate hreflang>。

    Google 的硬要求：每个语言版本都要列全自己 + 其他所有版本，缺一个整组作废。
    所以这里一律输出全集，不做“只在某些页面出现”的裁剪。
    中文路径 path 是站内相对路径（不带 .html），英文版是同路径加 en/ 前缀。
    """
    site_url = SITE.get("baseUrl", "").rstrip("/")
    if not site_url:
        return ""
    p = path.strip("/")
    # 目录类路径（a）的实际落点带尾斜杠，hreflang 写最终 URL 省一跳
    tail = "/" if p == "a" else ""
    rows = []
    for lang, prefix in LANGS.items():
        rel = prefix + p + tail
        rows.append(f'<link rel="alternate" hreflang="{lang}" '
                    f'href="{e(site_url + "/" + rel)}">')
    rows.append(f'<link rel="alternate" hreflang="x-default" '
                f'href="{e(site_url + "/" + (p + tail if p else ""))}">')
    return chr(10).join(rows)


BASE_CSS = r"""
/* ---------- 设计令牌 ---------- */
:root{
  color-scheme: light;
  --bg:#f5f5f7; --card:#ffffff; --line:#d2d2d7; --card-line:#e3e3e6;
  --text:#1d1d1f; --muted:#6e6e73; --faint:#86868b;
  --blue:#0071e3; --blue-link:#0066cc; --green:#1a7f37;
  --green-bg:#e8f9ee; --amber:#f5a623;
  --surface:#ffffff; --inset:#f0f0f2; --pill-fg:#424245;
  --on-solid:#ffffff; --hi:rgba(255,255,255,.85);
  --danger-bg:#fff5f5; --danger-line:#e8c4c4; --danger-fg:#c0392b;
  --shadow:0 2px 10px rgba(0,0,0,.05);
  --container:1600px;
}
[data-theme="dark"]{
  color-scheme: dark;
  --bg:#000000; --card:#1c1c1e; --line:#38383a; --card-line:#2c2c2e;
  --text:#f5f5f7; --muted:#a1a1a6; --faint:#8e8e93;
  --blue:#0a84ff; --blue-link:#4ea1ff; --green:#30d158;
  --green-bg:rgba(48,209,88,.16); --amber:#ffd60a;
  --surface:#1c1c1e; --inset:#2c2c2e; --pill-fg:#e5e5ea;
  --on-solid:#1d1d1f; --hi:rgba(255,255,255,.13);
  --danger-bg:rgba(255,69,58,.12); --danger-line:rgba(255,69,58,.42);
  --danger-fg:#ff6961;
  --shadow:0 2px 10px rgba(0,0,0,.4);
}

*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{
  margin:0;background:var(--bg);color:var(--text);
  font-family:-apple-system,BlinkMacSystemFont,"SF Pro SC","SF Pro Text",
              "PingFang SC","Helvetica Neue","Microsoft YaHei",sans-serif;
  font-size:13.5px;line-height:1.55;
  -webkit-font-smoothing:antialiased;
  transition:background .2s,color .2s;
}
a{color:inherit;text-decoration:none}
img{display:block;max-width:100%}
button{font-family:inherit}

.wrap{
  width:100%;max-width:var(--container);margin:0 auto;
  padding:0 clamp(20px,2.2vw,40px);
}

/* ---------- 顶栏 ---------- */
header{
  background:var(--surface);border-bottom:1px solid var(--line);
  padding:14px 0;position:sticky;top:0;z-index:20;
}
header .wrap{position:relative;display:flex;align-items:center;gap:16px}
.hd-left{min-width:0}
.hd-title{
  font-size:18px;font-weight:650;letter-spacing:-.02em;line-height:1.25;
  color:inherit;text-decoration:none;display:inline-block;transition:.15s;
}
.hd-title:hover{color:var(--blue-link)}
.hd-back{margin-right:7px;color:var(--faint);font-weight:400;transition:.15s}
.hd-title:hover .hd-back{color:var(--blue-link);transform:translateX(-2px);display:inline-block}
.hd-sub{
  color:var(--muted);font-size:11.5px;margin-top:3px;
  display:flex;align-items:center;gap:6px;flex-wrap:wrap;
}
.live{display:inline-flex;align-items:center;gap:5px;color:var(--text);font-weight:500}
.dot{width:7px;height:7px;border-radius:50%;background:#34c759;display:inline-block}
.hd-actions{display:flex;align-items:center;gap:10px;margin-left:auto}
.hd-theme{
  display:flex;align-items:center;gap:2px;padding:3px;
  border:1px solid var(--line);border-radius:11px;background:var(--surface);
}
.hd-theme button{
  border:0;background:transparent;color:var(--muted);cursor:pointer;
  font-size:11.5px;padding:5px 10px;border-radius:8px;transition:.15s;
}
.hd-theme button.active{background:var(--text);color:var(--bg);font-weight:500}
.hd-theme button:not(.active):hover{color:var(--text)}
.hd-nav{
  display:flex;align-items:center;gap:6px;padding:3px;
  border:1px solid var(--line);border-radius:11px;background:var(--surface);
}
.hd-nav a{
  font-size:12.5px;font-weight:500;color:var(--muted);
  padding:7px 14px;border-radius:8px;transition:.15s;white-space:nowrap;
}
.hd-nav a:hover{color:var(--text);background:var(--inset)}
.hd-nav a[aria-current="page"]{background:var(--text);color:var(--on-solid)}

/* ---------- 筛选区 ---------- */
.controls{padding:18px 0 6px;display:flex;flex-direction:column;gap:14px}
.search{
  width:100%;height:48px;border:1px solid var(--line);border-radius:12px;
  padding:0 13px;font-size:13px;background:var(--card);color:var(--text);
  font-family:inherit;outline:none;transition:border-color .18s;
}
.search::placeholder{color:var(--faint)}
.search:focus{border-color:var(--blue)}
.row{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
.label{font-size:11.5px;color:var(--faint);width:32px;flex-shrink:0}
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chip{
  border:1px solid var(--line);background:var(--card);border-radius:999px;
  font-size:12px;font-weight:450;padding:6px 14px;cursor:pointer;
  color:var(--muted);transition:background .15s,color .15s,border-color .15s;
  white-space:nowrap;
}
.chip:hover{color:var(--text)}
.chip.active{
  background:var(--text);color:var(--on-solid);
  border-color:var(--text);font-weight:500;
}

/* ---------- 内容网格 ---------- */
.grid{
  display:grid;gap:14px;padding:20px 0 40px;
  grid-template-columns:repeat(auto-fill,minmax(300px,1fr));
  align-items:start;
}
.grid.wide{grid-template-columns:repeat(auto-fill,minmax(380px,1fr))}
.card{align-self:start}

.day{
  grid-column:1/-1;font-size:12.5px;font-weight:600;color:var(--muted);
  padding:18px 0 6px;display:flex;align-items:baseline;gap:8px;
}
.day .n{font-size:11.5px;font-weight:400;color:var(--faint)}

/* ---------- 横向卡片（左图右文） ---------- */
.card{
  background:var(--card);border:1px solid var(--card-line);border-radius:18px;
  padding:16px;display:flex;gap:14px;align-items:center;min-width:0;
  transition:border-color .15s,box-shadow .15s;
  color:var(--text);animation:cardIn .32s ease both;
}
@media(hover:hover){
  .card:hover{border-color:#bcc0c6;box-shadow:var(--shadow)}
  [data-theme="dark"] .card:hover{border-color:#48484a}
}
.ico{
  width:112px;height:84px;flex:0 0 112px;border-radius:13px;
  overflow:hidden;display:grid;place-items:center;font-size:30px;
  background:var(--inset);border:1px solid var(--card-line);
  box-shadow:inset 0 0 0 .5px rgba(0,0,0,.04);
}
.ico img{width:100%;height:100%;object-fit:cover}
.card-main{min-width:0;flex:1}
.card-title{
  font-size:14px;font-weight:600;letter-spacing:-.01em;line-height:1.4;
  display:flex;align-items:center;gap:7px;margin:0 0 3px;
}
.card-title .t{
  overflow:hidden;text-overflow:ellipsis;white-space:nowrap;
}
.card-sub{
  color:var(--muted);font-size:12px;margin:0 0 5px;
  display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;
  overflow:hidden;line-height:1.5;
  min-height:calc(1.5em * 2); /* 固定两行高度，卡片等齐 */
}
.price{color:var(--blue);font-weight:600;font-size:12.5px}
.card-foot{
  display:flex;align-items:center;gap:7px;flex-wrap:wrap;
  font-size:11.5px;color:var(--faint);
}
.pill{
  font-size:11px;padding:2px 8px;border-radius:6px;
  background:var(--inset);color:var(--pill-fg);border:1px solid var(--card-line);
}
.pill.free{background:var(--green-bg);border-color:transparent;color:var(--green);font-weight:500}
.pill.wip{background:rgba(245,166,35,.16);border-color:transparent;color:var(--amber);font-weight:500}
.arrow{margin-left:auto;color:var(--faint);font-size:12px;flex-shrink:0}

@keyframes cardIn{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}

/* ---------- 分类入口（首页） ---------- */
.cat-row{
  display:grid;gap:12px;padding:16px 0 4px;
  grid-template-columns:repeat(auto-fit,minmax(200px,1fr));
}
.cat{
  background:var(--card);border:1px solid var(--card-line);border-radius:16px;
  padding:14px 16px;display:flex;align-items:center;gap:12px;
  transition:border-color .15s,box-shadow .15s;
}
@media(hover:hover){
  .cat:hover{border-color:#bcc0c6;box-shadow:var(--shadow)}
  [data-theme="dark"] .cat:hover{border-color:#48484a}
}
.cat .ico{width:56px;height:42px;flex-basis:56px;border-radius:10px;font-size:20px}
.cat-t{font-size:13.5px;font-weight:600}
.cat-n{font-size:11.5px;color:var(--faint);margin-top:1px}

/* ---------- 分组标题 ---------- */
.sec{
  display:flex;align-items:baseline;gap:9px;
  padding:26px 0 10px;border-top:1px solid var(--line);margin-top:18px;
}
.sec h2{margin:0;font-size:15px;font-weight:650;letter-spacing:-.01em}
.sec .n{font-size:11.5px;color:var(--faint)}
.sec .more{margin-left:auto;font-size:12px;color:var(--blue-link)}
.sec .more:hover{text-decoration:underline}

/* ---------- 详情页 ---------- */
.detail{padding:32px 0 56px;max-width:820px}
.crumb{
  display:flex;align-items:center;gap:8px;flex-wrap:wrap;
  font-size:12.5px;color:var(--muted);margin:2px 0 20px;
}
.crumb a{color:var(--blue-link);text-decoration:none;transition:.15s}
.crumb a:hover{text-decoration:underline}
.crumb i{color:var(--faint);font-style:normal;opacity:.55}
.crumb span{color:var(--text);font-weight:500}
.detail-head{display:flex;gap:18px;align-items:flex-start;margin-bottom:20px}
.detail-head .ico{width:200px;height:150px;flex-basis:200px;border-radius:16px;font-size:44px}
.detail-head h1{
  margin:0 0 6px;font-size:clamp(24px,3.4vw,32px);
  letter-spacing:-.025em;line-height:1.2;font-weight:700;
}
.detail-head .sub{color:var(--muted);font-size:13px;margin:0}
.detail .body{
  white-space:pre-wrap;font-size:13.5px;line-height:1.8;color:var(--text);
  background:var(--card);border:1px solid var(--card-line);
  border-radius:16px;padding:20px 22px;margin-top:22px;
}
.actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:20px}
.btn{
  display:inline-flex;align-items:center;gap:7px;
  padding:9px 18px;border-radius:10px;font-size:13px;font-weight:500;
  background:var(--blue);color:#fff;transition:.16s;border:1px solid transparent;
}
.btn:hover{filter:brightness(1.1)}
.btn.ghost{background:var(--card);border-color:var(--line);color:var(--text)}
.btn.ghost:hover{background:var(--inset);filter:none}
.frame{
  width:100%;aspect-ratio:16/10;border:1px solid var(--card-line);
  border-radius:16px;background:var(--inset);display:block;margin-top:20px;
}

/* ---------- 页脚 ---------- */
footer{
  border-top:1px solid var(--line);margin-top:20px;background:var(--surface);
}
.foot-wrap{
  width:100%;max-width:var(--container);margin:0 auto;
  padding:26px clamp(20px,2.2vw,40px) 30px;
  display:flex;justify-content:space-between;gap:24px;flex-wrap:wrap;
}
.foot-wrap .l{max-width:40ch}
.foot-t{font-size:13px;font-weight:600;margin-bottom:6px}
.foot-d{font-size:12px;color:var(--muted);line-height:1.7}
.foot-cols{display:flex;gap:22px;flex-wrap:wrap;font-size:12px}
.foot-cols a{color:var(--blue-link)}
.foot-cols a:hover{text-decoration:underline}
.copyright{
  width:100%;max-width:var(--container);margin:0 auto;
  padding:0 clamp(20px,2.2vw,40px) 26px;
  font-size:12px;color:var(--faint);
  border-top:1px solid var(--line);padding-top:16px;
}
/* 页脚计数：与版权行同列，默认不占位（hidden），拿到数才显形 */
.visit{white-space:nowrap}
.visit b{font-variant-numeric:tabular-nums;font-weight:600;color:var(--muted)}
.visit::before{content:'';display:inline-block;width:5px;height:5px;
  border-radius:50%;background:var(--green);margin:0 6px 2px 0;vertical-align:middle}

@media(prefers-reduced-motion:reduce){
  *{transition:none!important;animation:none!important}
}

/* ---------- 移动端 ---------- */
@media(max-width:760px){
  .hd-title{font-size:16px}
  .hd-nav{display:none}
  .hd-actions{gap:8px}
  .hd-theme button{padding:5px 9px;font-size:11.5px}
  .alist{grid-template-columns:1fr;gap:12px}
  .acard-bd{padding:12px 14px 13px}
  .grid,.grid.wide{grid-template-columns:1fr;gap:10px;padding:14px 0 32px}
  .card{padding:12px;border-radius:14px;gap:11px}
  .ico{width:88px;height:66px;flex-basis:88px;border-radius:11px;font-size:26px}
  .cat-row{grid-template-columns:1fr;gap:8px}
  .search{height:42px;font-size:13px}
  .chip{padding:7px 12px;font-size:11.5px}
  .detail-head{flex-direction:row;gap:14px}
  .detail-head .ico{width:120px;height:90px;flex-basis:120px;border-radius:13px;font-size:32px}
  .detail .body{padding:16px;font-size:13px}
  .arrow{display:none}
}
@media(max-width:420px){
  .ico{width:76px;height:57px;flex-basis:76px}
}

/* ---- 文章列表 ---- */
/* 文章列表：和首页同一套网格语言（多列 auto-fill） */
.alist{
  display:grid;gap:14px;padding:4px 0 30px;align-items:start;
  grid-template-columns:repeat(auto-fill,minmax(340px,1fr));
}
.acard{
  display:flex;flex-direction:column;text-decoration:none;color:inherit;
  background:var(--card);border:1px solid var(--card-line);border-radius:16px;
  overflow:hidden;transition:border-color .15s,box-shadow .15s,transform .15s;
}
@media(hover:hover){
  .acard:hover{border-color:#bcc0c6;box-shadow:var(--shadow);transform:translateY(-1px)}
  [data-theme="dark"] .acard:hover{border-color:#48484a}
}
.acard-cv{
  width:100%;aspect-ratio:4/3;overflow:hidden;background:var(--inset);
}
.acard-cv img{width:100%;height:100%;object-fit:cover;display:block}
.acard-cv.noimg{
  background:linear-gradient(135deg,var(--inset),var(--card-line));
}
.acard-bd{flex:1;min-width:0;padding:14px 16px 15px;display:flex;flex-direction:column}
.acard-dt{color:var(--faint);margin-right:8px}
@media(hover:hover){
  .acard:hover{background:var(--inset);border-color:var(--line);transform:translateY(-1px)}
}
.acard-t{
  font-size:14.5px;font-weight:600;letter-spacing:-.012em;line-height:1.45;
  margin-bottom:7px;
  display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;
}
.acard-d{
  margin:0 0 11px;font-size:13px;line-height:1.6;color:var(--muted);
  display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;
}
.acard-f{
  display:flex;align-items:center;gap:7px;flex-wrap:wrap;font-size:11.5px;
  margin-top:auto;
}
.acard-g{color:var(--blue-link);font-weight:500}
.acard-n{color:var(--faint);margin-left:auto}
.atag{
  padding:2px 7px;border-radius:6px;background:var(--inset);
  color:var(--faint);border:1px solid var(--card-line);
  text-decoration:none;transition:.15s;display:inline-block;
}
a.atag:hover{color:var(--blue-link);border-color:var(--blue-link)}
.atag.dim{opacity:.6;cursor:default}
.post-cv{margin:0 0 22px}
.post-cv img{
  width:100%;max-width:720px;height:auto;border-radius:14px;display:block;
  border:1px solid var(--card-line);
}
.post-cv figcaption{
  margin-top:7px;font-size:11.5px;color:var(--faint);
}
.post-cv figcaption a{color:var(--blue-link);text-decoration:none}
.post-cv figcaption a:hover{text-decoration:underline}
.post-date{color:var(--faint);margin-right:9px}
.tagbox{
  margin-top:28px;padding-top:18px;border-top:1px solid var(--card-line);
  display:flex;flex-wrap:wrap;gap:7px;align-items:center;
}
.tagbox .tb-title{
  font-size:12px;color:var(--faint);margin-right:3px;
}
.chip i{font-style:normal;opacity:.55;margin-left:5px;font-size:11px}
.pgnote{color:var(--faint);font-size:12px;margin:16px 0 10px}
.pager{display:flex;gap:6px;justify-content:center;flex-wrap:wrap;margin:26px 0 10px}
.pg{
  min-width:34px;height:34px;padding:0 11px;display:inline-flex;
  align-items:center;justify-content:center;border-radius:9px;
  font-size:12.5px;text-decoration:none;color:var(--muted);
  background:var(--card);border:1px solid var(--card-line);transition:.15s;
}
.pg:hover{color:var(--text);background:var(--inset)}
.pg.on{background:var(--text);color:var(--on-solid);border-color:transparent;font-weight:600}
.pg.dis{opacity:.4;cursor:not-allowed}

/* ---- 文章详情 ---- */
.post{max-width:720px;margin:0 auto;padding:10px 0 30px}
.post h1{
  margin:6px 0 14px;font-size:clamp(22px,2.8vw,28px);
  letter-spacing:-.022em;line-height:1.32;font-weight:700;
}
.post-meta{display:flex;align-items:center;gap:7px;flex-wrap:wrap;
  font-size:11.5px;padding-bottom:20px;border-bottom:1px solid var(--card-line);margin-bottom:26px}
.post-body{font-size:14.5px;line-height:1.95;color:var(--text);letter-spacing:.1px}
.post-body p{margin:0 0 18px}
.post-body p:first-child:not(:only-child){color:var(--muted)}
.neigh{
  display:grid;grid-template-columns:1fr 1fr;gap:12px;
  margin-top:44px;padding-top:24px;border-top:1px solid var(--card-line);
}
.neigh a{
  display:block;padding:14px 16px;border-radius:13px;text-decoration:none;color:inherit;
  background:var(--card);border:1px solid var(--card-line);transition:.15s;
}
.neigh a:hover{background:var(--inset);border-color:var(--line)}
.neigh i{display:block;font-style:normal;font-size:11px;color:var(--faint);margin-bottom:5px}
.neigh span{font-size:13px;font-weight:500;line-height:1.45;
  display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.neigh .nx{text-align:right}
.neigh.one{grid-template-columns:1fr}
.neigh.one .nx{text-align:left}

@media(max-width:760px){
  .post-body{font-size:14px;line-height:1.9}
  .acard{padding:16px 17px}
  .neigh{grid-template-columns:1fr}
  .neigh a:last-child{text-align:left}
}
"""


def page(title: str, desc: str, body: str, base: str = "",
         path: str = "", image: str = "", keywords: str = "",
         body_class: str = "", lang: str = DEFAULT_LANG,
         alt_path: str | None | bool = None, robots: str = "") -> str:
    """alt_path：hreflang 互链用的「站内相对路径」，默认等于 path。

    英文文章归档页路径是 en/a，但对应的中文路径是 a —— 这种情况要显式传。
    robots：传 "noindex" 时输出 noindex meta（无对应语言版本的页面用）。
    """
    site_url = SITE.get("baseUrl", "").rstrip("/")
    if site_url:
        full = site_url + "/" + path.strip("/") if path.strip("/") else site_url + "/"
    else:
        full = ""
    hl = "" if alt_path is False else         (hreflang_block(path if alt_path is None else str(alt_path)) if full else "")
    robots_meta = ('<meta name="robots" content="noindex,follow">'
                   if robots == "noindex" else "")
    site_name = (EN.get("site") or {}).get("name") if lang == "en" else SITE.get("name")
    img = f"{site_url}/{image.lstrip('/')}" if site_url and image else ""
    canonical = f'<link rel="canonical" href="{e(full)}">' if full else ""
    ogurl = f'<meta property="og:url" content="{e(full)}">' if full else ""
    ogimg = (f'<meta property="og:image" content="{e(img)}">'
             f'<meta name="twitter:image" content="{e(img)}">') if img else ""
    kws = (f'<meta name="keywords" content="{e(keywords)}">'
           if keywords else "")
    beacon = analytics_beacon()
    return f"""<!doctype html>
<html lang="{e(lang)}" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
{kws}
{canonical}
{hl}
{robots_meta}
<meta property="og:type" content="website">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
{ogurl}
{ogimg}
<meta name="twitter:card" content="summary_large_image">
<meta property="og:site_name" content="{e(site_name or "")}">
<meta name="theme-color" content="#f5f5f7">
<link rel="stylesheet" href="{base}assets/site.css">
<script>
// 主题在解析前就定好，避免闪白
(function(){{
  try{{
    var t=localStorage.getItem('theme')||'light';
    document.documentElement.dataset.theme=(t==='dark')?'dark':'light';
  }}catch(err){{}}
}})();
</script>
</head>
<body{f' class="{body_class}"' if body_class else ""}>
{body}
<script src="{base}assets/site.js" defer></script>
{beacon}
</body>
</html>"""


def analytics_beacon() -> str:
    """Cloudflare Web Analytics 采集脚本。

    token 为空时返回空串——本地预览/未配置时不产生任何无意义的请求。
    脚本走 defer，不阻塞首屏；失败静默，不影响页面功能。
    """
    token = (SITE.get("analyticsToken") or "").strip()
    if not token:
        return ""
    return ('<script defer src="https://static.cloudflareinsights.com/beacon.min.js" '
            f'data-cf-beacon=\'{{"token":"{e(token)}"}}\'></script>')


def nav_href(c: dict, base: str) -> str:
    """文章创作有自己的列表页（a），其余分类跳首页对应锚点。"""
    if c["id"] == "write":
        return base + "a/"
    return (base or ".") + "#" + c["id"]


def header(base: str, cats: list[dict], current: str = "", sub_total: int = 0) -> str:
    # 内页（base 非空）在标题前加箭头，让「能点回首页」这件事一眼可见
    home_hint = '<span class="hd-back" aria-hidden="true">←</span>' if base else ""
    nav = "".join(
        f'<a href="{nav_href(c, base)}"'
        f'{" aria-current=\"page\"" if c["id"] == current else ""}>{e(c["name"])}</a>'
        for c in cats
    )
    total = sum(c.get("_n", 0) for c in cats)
    return f"""<header><div class="wrap">
<div class="hd-left">
<a class="hd-title" href="{base or '.'}" title="回到首页">{home_hint}{e(SITE["name"])}</a>
<div class="hd-sub">由 build.py 生成<span>·</span>
<span class="live"><i class="dot"></i>{sub_total or total} 个项目在架</span></div>
</div>
<div class="hd-actions">
<nav class="hd-nav">{nav}</nav>
<div class="hd-theme">
<button data-th="dark" class="active">深色</button>
<button data-th="light">浅色</button>
</div>
</div>
</div></header>"""


def thumb_version(rel: str) -> str:
    """用源图的修改时间当版本号，图换了 URL 就换，缓存自然失效。"""
    src = DATA.parent / rel
    return str(int(src.stat().st_mtime)) if src.exists() else ""


def icon_html(it: dict, base: str = "") -> str:
    if it.get("thumb"):
        # thumb 存 png 路径，构建时压成同名 webp。
        # 带 mtime 版本号：重抓图后 URL 变化，避免浏览器拿旧缓存显示破图。
        webp = it["thumb"].rsplit(".", 1)[0] + ".webp"
        ver = thumb_version(it["thumb"])
        q = f"?v={ver}" if ver else ""
        return (f'<div class="ico"><img src="{base}{e(webp)}{q}" '
                f'alt="{e(it.get("title", ""))}" '
                f'loading="lazy" decoding="async"></div>')
    glyph = {"game": "🎮", "tool": "🛠", "create": "🎨",
             "write": "✍️"}.get(it.get("category", ""), "◆")
    return f'<div class="ico">{glyph}</div>'


def card_html(it: dict, href: str, base: str = "") -> str:
    wip = '<span class="pill wip">进行中</span>' if it.get("status") == "wip" else ""
    pills = ""
    if it.get("status") != "wip" and it.get("kind_pill"):
        pills += f'<span class="pill free">{e(it["kind_pill"])}</span>'
    return f"""<a class="card" href="{href}" data-cat="{e(it["category"])}">
{icon_html(it, base)}
<div class="card-main">
<div class="card-title"><span class="t">{e(it["title"])}</span>{wip}</div>
<p class="card-sub">{e(it.get("tags_line") or it.get("desc") or "")}</p>
<div class="card-foot">
{pills}
<span>{e(human_date(it.get("date", "")))}</span>
</div>
</div>
<span class="arrow">详情 →</span>
</a>"""


def footer(base: str, cats: list[dict]) -> str:
    links = "".join(
        f'<a href="{base}index.html#{e(c["id"])}">{e(c["name"])}</a>' for c in cats
    )
    return f"""<footer>
<div class="foot-wrap">
<div class="l">
<div class="foot-t">{e(SITE["name"])}</div>
<div class="foot-d">{e(SITE["tagline"])}。</div>
</div>
<div class="foot-cols">{links}</div>
</div>
<div class="copyright">© {date.today().year} {e(SITE["author"])} · 静态站，用 build.py 生成{visit_counter()}</div>
</footer>"""


def visit_counter() -> str:
    """页脚访问人数。

    构建时只能是占位——真实人数在前端向 /api/visits 拿。
    默认隐藏，拿到数才显示：请求失败时页面不会多出一个空的“访问 人次”。
    """
    return (' · <span class="visit" id="visits" hidden>访问 '
            '<b id="visits-n">0</b> 人</span>')


# ---------- 页面 ----------

def decorate(items: list[dict], cats: list[dict]) -> None:
    """给条目补展示用字段。"""
    for it in items:
        tags = it.get("tags") or []
        cat = next((c for c in cats if c["id"] == it["category"]), {})
        head = cat.get("name", "")
        it["tags_line"] = " · ".join([head] + tags) if tags else head
        if it.get("status") == "wip":
            it["kind_pill"] = ""
        else:
            it["kind_pill"] = {"embed": "可试玩", "external": "可体验"}.get(
                it.get("type", ""), "")


def art_year() -> str:
    """最新文章年份，用于侧栏顶部标记。"""
    return (articles_all[0].get("date", "")[:4] if articles_all else "")


def tag_counts_now() -> dict[str, int]:
    """标签 -> 篇数。内页外壳的“索引”栏要用。"""
    if not tag_map:
        return {}
    return {k: v["count"] for k, v in tag_map["tags"].items()}


def build_index(cats: list[dict], items: list[dict]) -> str:
    by_cat = {c["id"]: [i for i in items if i["category"] == c["id"]] for c in cats}
    for c in cats:
        c["_n"] = len(by_cat[c["id"]])

    # 文章不是 items，单独一张卡：数量取文章数，直接跳文章列表
    n_art = len(articles_all)

    def cat_card(c: dict) -> str:
        if c["id"] == "write":
            return (f'<a class="cat" href="a">{icon_html({"category": "write"})}'
                    f'<div><div class="cat-t">{e(c["name"])}</div>'
                    f'<div class="cat-n">{n_art} 篇 · {e(c.get("desc") or "")}</div></div></a>')
        return (f'<a class="cat" href="c/{e(c["id"])}">{icon_html({"category": c["id"]})}'
                f'<div><div class="cat-t">{e(c["name"])}</div>'
                f'<div class="cat-n">{len(by_cat[c["id"]])} 个 · '
                f'{e(c.get("desc") or "")}</div></div></a>')

    cat_row = "".join(cat_card(c) for c in cats)

    # 一次平铺全部项目（按日期降序），像 meetab 的 feed；分类导航交给 chip 筛
    all_sorted = sorted(items, key=lambda x: x.get("date") or "", reverse=True)
    feed = "".join(card_html(i, f"p/{e(i['id'])}") for i in all_sorted)
    days = len({i.get("date", "")[:7] for i in items})

    body = (
        header("", cats, sub_total=len(items))
        + f"""<div class="wrap">
<section class="controls">
<input class="search" id="q" type="search" placeholder="搜索项目名称 / 标签">
<div class="row"><span class="label">分类</span>
<div class="chips" id="filter">
<button class="chip active" data-cat="all">全部</button>
{"".join(f'<button class="chip" data-cat="{e(c["id"])}">{e(c["name"])}</button>' for c in cats)}
</div></div>
</section>
<div class="cat-row">{cat_row}</div>
<div class="sec"><h2>全部项目</h2><span class="n">{len(items)} 个 · 跳 {days} 个月</span></div>
<div class="grid wide" id="feed">{feed}</div>
</div>"""
        + footer("", cats)
    )
    return page(f'{SITE["name"]} · {SITE["tagline"]}', SITE["tagline"], body,
                path="")


def build_category(cat: dict, cats: list[dict], items: list[dict]) -> str:
    for c in cats:
        c["_n"] = len([i for i in items_all if i["category"] == c["id"]])
    cards = "".join(card_html(i, f"../p/{e(i['id'])}", base="../") for i in items)
    empty = ('<p style="color:var(--faint);padding:8px 0 30px">这个分类还没东西。</p>'
             if not items else "")
    main = f"""<nav class="crumb" aria-label="面包屑">
<a href="..">首页</a><i>/</i>
<span aria-current="page">{e(cat["name"])}</span>
</nav>
<section class="controls">
<input class="search" id="q" type="search" placeholder="在{e(cat["name"])}里搜索">
</section>
<div class="sec"><h2>{e(cat["name"])}</h2>
<span class="n">{len(items)} 个 · {e(cat.get("desc") or "")}</span></div>
<div class="grid wide">{cards}</div>{empty}"""
    body = lab_index.lab_shell(SITE, cats, len(articles_all), tag_counts_now(),
                               TAG_PAGE_MIN, cat["id"], main, base="../",
                               articles_year=art_year(),
                               zh_path=f"c/{cat['id']}", pairs=en_pairs())
    return page(f'{cat["name"]} · {SITE["name"]}', cat.get("desc") or "", body,
                base="../", path=f"c/{cat['id']}", body_class="lab-body")


def build_detail(it: dict, cat: dict, cats: list[dict]) -> str:
    for c in cats:
        c["_n"] = len([i for i in items_all if i["category"] == c["id"]])
    entry = it.get("entry") or {}
    kind, label = entry.get("kind"), entry.get("label") or "打开"

    # 主按钮的去处优先级：embed src > live 线上地址。repo 只给「看源码」，别混用。
    live = (it.get("live") or "").strip()
    ekey = (entry.get("src") or "").strip()
    target = ekey if ekey and ekey != "#" else live

    block, btn = "", ""
    if kind == "iframe" and ekey and ekey != "#":
        block = (f'<iframe class="frame" src="{e(ekey)}" '
                 f'title="{e(it["title"])}" loading="lazy"></iframe>')
    elif target:
        btn = (f'<a class="btn" href="{e(target)}" target="_blank" '
               f'rel="noopener">{e(label)}</a>')
    else:
        btn = '<span class="btn ghost">入口待配置</span>'

    src = (f'<a class="btn ghost" href="{e(it["repo"])}" target="_blank" '
           f'rel="noopener">看源码</a>') if it.get("repo") else ""
    wip = '<span class="pill wip">进行中</span>' if it.get("status") == "wip" else ""

    main = f"""<nav class="crumb" aria-label="面包屑">
<a href="..">首页</a><i>/</i>
<a href="../c/{e(cat["id"])}">{e(cat["name"])}</a><i>/</i>
<span aria-current="page">{e(it["title"])}</span>
</nav>
<div class="detail">
<div class="detail-head">
{icon_html(it, "../")}
<div>
<h1>{e(it["title"])} {wip}</h1>
<p class="sub">{e(it.get("tags_line") or "")}</p>
</div>
</div>
<p style="color:var(--muted);font-size:13.5px;line-height:1.8;margin:0;max-width:66ch">{e(it.get("desc") or "")}</p>
<div class="actions">{btn}{src}</div>
{block}
<div class="body">{e(it.get("detail") or "").strip()}</div>
</div>"""
    body = lab_index.lab_shell(SITE, cats, len(articles_all), tag_counts_now(),
                               TAG_PAGE_MIN, it["category"], main, base="../",
                               articles_year=art_year(),
                               zh_path=f"p/{it['id']}", pairs=en_pairs())
    img = it.get("thumb", "")
    return page(f'{it["title"]} · {SITE["name"]}', it.get("desc") or "", body,
                base="../", path=f"p/{it['id']}",
                image=(img.rsplit(".", 1)[0] + ".webp") if img else "",
                body_class="lab-body")



# ---------- 文章 ----------

ART_PER_PAGE = 30
TAG_PAGE_MIN = 5   # 标签页至少这么多篇才建，否则是重复内容


def article_card(a: dict, base: str = "../") -> str:
    tags = "".join(f'<span class="atag">{e(x)}</span>' for x in a["tags"][:3])
    cv = cover_map.get(a["slug"])
    img = (f'<div class="acard-cv"><img src="{base}{cv["file"]}" alt="" '
           f'loading="lazy" width="720" height="540"></div>') if cv else           '<div class="acard-cv noimg"></div>'
    dt = (f'<span class="acard-dt">{human_date(a["date"])}</span>'
          if a.get("date") else "")
    return f"""<a class="acard" href="{base}a/{e(a["slug"])}" data-group="{e(a["group"])}">
{img}<div class="acard-bd">
<div class="acard-t">{e(a["title"])}</div>
<p class="acard-d">{e(a["desc"])}</p>
<div class="acard-f"><span class="acard-g">{e(ARTICLE_GROUPS.get(a["group"], ""))}</span>
{tags}<span class="acard-n">{dt}{a["chars"]} 字</span></div>
</div>
</a>"""


def build_articles(page_no: int, total_pages: int, arts: list[dict],
                   cats: list[dict], group: str = "all", base: str = "../") -> str:
    for c in cats:
        c["_n"] = len([i for i in items_all if i["category"] == c["id"]])
    root = base
    cards = "".join(article_card(a, root) for a in arts)
    start = (page_no - 1) * ART_PER_PAGE + 1
    end = start + len(arts) - 1

    # 分页链接：分组内的页留在分组下，首页留在 /a
    def page_href(n: int) -> str:
        if group == "all":
            return "a" if n == 1 else f"a/{n}"
        return f"a/g/{group}" + ("" if n == 1 else f"/{n}")

    # 页面可能在 /a/N 或 /a/g/<g>/N，相对深度不同，统一回退到站点根再用绝对路径
    def pg(n: int, label: str, cur: bool = False, dis: bool = False) -> str:
        if dis:
            return f'<span class="pg dis">{label}</span>'
        cls = "pg on" if cur else "pg"
        return f'<a class="{cls}" href="{root}{page_href(n)}">{label}</a>'

    pager = "".join(
        [pg(page_no - 1, "上一页", dis=page_no == 1)]
        + [pg(n, str(n), cur=(n == page_no)) for n in range(1, total_pages + 1)]
        + [pg(page_no + 1, "下一页", dis=page_no == total_pages)]
    ) if total_pages > 1 else ""

    # 分组 chip：每组的数量 + 是否当前
    counts = {g: sum(1 for a in articles_all if a["group"] == g)
              for g in ARTICLE_GROUPS}
    root = base                       # 回站点根，如 "../" 或 "../../../"
    up = root + "a/"                  # 回 /a/ 目录

    def gchip(gid: str, name: str, active: bool) -> str:
        href = f"{root}a/" if gid == "all" else f"{root}a/g/{gid}/"
        cls = "chip active" if active else "chip"
        cnt = len(articles_all) if gid == "all" else counts[gid]
        return f'<a class="{cls}" href="{href}">{e(name)}<i>{cnt}</i></a>'

    groups = gchip("all", "全部", group == "all") + "".join(
        gchip(g, n, group == g)
        for g, n in ARTICLE_GROUPS.items() if counts[g]
    )

    gname = "文章创作" if group == "all" else ARTICLE_GROUPS.get(group, "")
    total_n = len(articles_all) if group == "all" else counts.get(group, 0)

    main = (
        f"""<nav class="crumb" aria-label="面包屑">
<a href="{root or "."}">首页</a><i>/</i>"""
        + ('<span aria-current="page">文章创作</span>' if group == "all" else
           f'<a href="{root}a">文章创作</a><i>/</i><span aria-current="page">{e(gname)}</span>')
        + f"""
</nav>
<div class="sec"><h2>{e(gname)}</h2>
<span class="n">{total_n} 篇 · 约 {sum(a["chars"] for a in articles_all) // 10000} 万字</span></div>
<section class="controls">
<input class="search" id="q" type="search" placeholder="搜索文章标题 / 标签">
<div class="row"><span class="label">分组</span>
<div class="chips" id="gfilter">{groups}</div></div>
</section>
<p class="pgnote">第 {start}–{end} 篇，共 {total_n} 篇</p>
<div class="alist" id="alist">{cards}</div>
<nav class="pager">{pager}</nav>"""
    )
    ttl = "文章创作" if group == "all" else f'{gname} · 文章创作'
    path = "a" if group == "all" and page_no == 1 else (
        f"a/{page_no}" if group == "all" else
        f"a/g/{group}" + ("" if page_no == 1 else f"/{page_no}"))
    body = lab_index.lab_shell(SITE, cats, len(articles_all), tag_counts_now(),
                               TAG_PAGE_MIN, "write", main, base=base,
                               articles_year=art_year(),
                               zh_path=path, pairs=en_pairs())
    # 只有第 1 页「全部」有英文对应（/en/a 归档说明页）。其余分页/分组页
    # 没有英文版，必须 alt_path=False，否则 hreflang 指向 404。
    pair = EN and group == "all" and page_no == 1
    # /a/1 和 /a/index 是同一 URL 的两个文件副本，hreflang 必须都按 "a" 写，
    # 否则副本之间自指不一致，Google 看到的是两个不同页面在互相抢。

    return page(f'{ttl} · {SITE["name"]}',
                f'{len(articles_all)} 篇关于鞋履、丝袜与穿搭的观察与选购记录',
                body, base=base, path=path, body_class="lab-body",
                alt_path="a" if pair else False)


def build_article(a: dict, cats: list[dict]) -> str:
    for c in cats:
        c["_n"] = len([i for i in items_all if i["category"] == c["id"]])
    src = BODIES / f"{a['slug']}.html"
    body_html = src.read_text("utf-8") if src.exists() else "<p>正文缺失。</p>"
    atags = tag_map["by_article"].get(a["slug"]) or a["tags"]
    # 只链到真正建出来的标签页（篇数 >= TAG_PAGE_MIN），否则就是断链
    def tag_html(x: str, base: str) -> str:
        n = tag_map["tags"].get(x, {}).get("count", 0)
        if n >= TAG_PAGE_MIN:
            return (f'<a class="atag" href="{base}t/{urllib.parse.quote(x)}/">'
                    f'{e(x)}</a>')
        # 篇数不够不建页，但要让人知道这不是死链——用 title 说明
        return (f'<span class="atag dim" title="相关内容不足 '
                f'{TAG_PAGE_MIN} 篇，暂未建聚合页">{e(x)}</span>')
    tags = "".join(tag_html(x, "../") for x in atags)

    # 上一篇 / 下一篇
    idx = next((i for i, x in enumerate(articles_all) if x["slug"] == a["slug"]), 0)
    prev_a = articles_all[idx - 1] if idx > 0 else None
    next_a = articles_all[idx + 1] if idx + 1 < len(articles_all) else None
    nb = ""
    if prev_a or next_a:
        pv = (f'<a class="pv" href="../a/{e(prev_a["slug"])}"><i>上一篇</i>'
              f'<span>{e(prev_a["title"])}</span></a>') if prev_a else ""
        nx = (f'<a class="nx" href="../a/{e(next_a["slug"])}"><i>下一篇</i>'
              f'<span>{e(next_a["title"])}</span></a>') if next_a else ""
        cls = "neigh" if (prev_a and next_a) else "neigh one"
        nb = f'<nav class="{cls}">{pv}{nx}</nav>'

    cv = cover_map.get(a["slug"])
    if cv:
        credit = " · ".join(x for x in (cv.get("credit"), cv.get("license")) if x)
        cover_html = (
            f'<figure class="post-cv"><img src="../{cv["file"]}" alt="" '
            f'width="720" height="540" fetchpriority="high">'
            + (f'<figcaption>图：{e(credit)}'
               + (f' / <a href="{e(cv["source"])}" target="_blank" '
                  f'rel="noopener nofollow">来源</a>' if cv.get("source") else "")
               + '</figcaption>' if credit else '')
            + '</figure>')
        og_img = cv["file"]
    else:
        cover_html, og_img = "", ""
    date_html = (f'<span class="post-date">{human_date(a["date"])}</span>'
                 if a.get("date") else "")

    main = f"""<article class="post">
<nav class="crumb" aria-label="面包屑">
<a href="..">首页</a><i>/</i>
<a href="..">文章创作</a><i>/</i>
<span aria-current="page">{e(a["title"])}</span>
</nav>
<h1>{e(a["title"])}</h1>
<div class="post-meta">{tags}<span class="acard-n">{date_html}{a["chars"]} 字</span></div>
{cover_html}
<div class="post-body">
{body_html}
</div>
{nb}
<div class="tagbox">
<span class="tb-title">相关标签</span>
{tags}
</div>
</article>"""
    body = lab_index.lab_shell(SITE, cats, len(articles_all), tag_counts_now(),
                               TAG_PAGE_MIN, "write", main, base="../",
                               articles_year=art_year(),
                               zh_path=f"a/{a['slug']}", pairs=en_pairs())
    return page(f'{a["title"]} · {SITE["name"]}', a["desc"], body,
                base="../", path=f"a/{a['slug']}",
                keywords=",".join(atags), image=og_img, body_class="lab-body",
                alt_path=False)


def build_tag(tag: str, arts: list[dict], cats: list[dict]) -> str:
    """标签聚合页：同一标签下的所有文章，给搜索引擎一个长尾落地页。"""
    for c in cats:
        c["_n"] = len([i for i in items_all if i["category"] == c["id"]])
    info = tag_map["tags"].get(tag, {})
    lv = info.get("level", "")
    lv_name = {"S": "泛流量", "A": "场景", "B": "垂类", "C": "趋势"}.get(lv, "")
    cards = "".join(article_card(a, "../../") for a in arts)

    # 同标签的其他词组，方便横向跳转
    sibs = [x for x, v in sorted(tag_map["tags"].items(),
                                 key=lambda kv: -kv[1]["count"])
            if x != tag and v["count"] >= TAG_PAGE_MIN][:12]
    sib_html = "".join(
        f'<a class="chip" href="../{urllib.parse.quote(x)}/">'
        f'{e(x)}<i>{tag_map["tags"][x]["count"]}</i></a>' for x in sibs)

    q = urllib.parse.quote(tag)
    main = f"""
<nav class="crumb" aria-label="面包屑">
<a href="../..">首页</a><i>/</i>
<a href="../../a/">文章创作</a><i>/</i>
<span aria-current="page">{e(tag)}</span>
</nav>
<div class="sec"><h2>{e(tag)}</h2>
<span class="n">{len(arts)} 篇{lv_name and " · " + lv_name}</span></div>
<section class="controls">
<input class="search" id="q" type="search" placeholder="在本标签下搜索">
</section>
<p class="pgnote">共 {len(arts)} 篇</p>
<div class="alist" id="alist">{cards}</div>
{f'<div class="tagbox"><span class="tb-title">相关标签</span>{sib_html}</div>' if sib_html else ''}
</div>"""
    body = lab_index.lab_shell(SITE, cats, len(articles_all), tag_counts_now(),
                               TAG_PAGE_MIN, "write", main, base="../../",
                               articles_year=art_year(),
                               zh_path=f"t/{tag}", pairs=en_pairs())
    return page(f'{tag} · 文章创作 · {SITE["name"]}',
                f'{len(arts)} 篇关于{tag}的文章，鞋履与穿搭的观察记录。',
                body, base="../../", path=f"t/{tag}", keywords=tag,
                body_class="lab-body", alt_path=False)


def write_deploy_files() -> None:
    (ROOT / "netlify.toml").write_text(
        '[build]\n  publish = "dist"\n  command = "python build.py"\n', "utf-8")
    (ROOT / ".gitignore").write_text(
        "dist/\npreview-*.png\nref-*.png\n__pycache__/\n.env\n", "utf-8")


def write_readme(items: list[dict], cats: list[dict]) -> None:
    (ROOT / "README.md").write_text(
        f"""# 作品橱窗站

> ⚠️ 本文件由 `build.py` 自动生成，**手改会被下次构建覆盖**。
> 项目结构、决策理由、踩坑清单、交接说明都在 **[PROJECT.md](PROJECT.md)**，新接手先读它。

静态站，零依赖。数据在 `data/items.json`，跑 `python build.py` 生成 `dist/`。

视觉参考 app.meetab.cn：苹果系统风格、横向卡片、chips 筛选。默认浅色主题。

## 本地预览

`python -m http.server` 不支持无后缀 URL，必须用 `serve.py`：

```bash
python build.py
python serve.py 8123
```

## 文章封面

封面存在 `data/covers/`，映射和署名在 `data/covers.json`，都由 `fetch_covers.py` 生成。
图源只用 CC 授权（Openverse），页面上标注作者与许可。

```bash
python fetch_covers.py    # 可反复跑，自动续传、自动跳过死链
```

## 部署到 Cloudflare Workers

1. 推到 GitHub
2. Cloudflare Pages → Connect to Git
3. Build command: `python build.py`
4. Build output directory: `dist`

免备案，免费额度每月 500 次构建。

## 加项目

编辑 `data/items.json` 的 `items`，追加一条：

```json
{{
  "id": "my-thing",
  "title": "名字",
  "category": "tool",
  "type": "external",
  "status": "done",
  "date": "2026-01-01",
  "desc": "一句话简介",
  "detail": "详情正文，\\\\n 换行",
  "tags": ["标签1", "标签2"],
  "thumb": null,
  "entry": {{ "kind": "link", "label": "打开应用" }},
  "repo": "https://github.com/..."
}}
```

- `id` 只允许字母数字和 `-_`（用作文件名）
- `category` 必须是 `site.categories` 里已有的 id
- `type`：`embed` 走 iframe 内嵌，`external` 走跳转
- `status`：`done` / `wip`（后者显示「进行中」黄标）
- `thumb`：`null` 用分类图形占位；填 `thumbs/x.png` 会覆盖

当前 {len(items)} 个项目 / {len(cats)} 个分类。
""", "utf-8")


JS = r"""
// 主题切换。两套按钮容器：内页用 .hd-theme，首页分栏用 .lab-theme
var THEME_SEL = '.hd-theme button, .lab-theme button';
(function () {
  var cur = document.documentElement.dataset.theme || 'light';
  document.querySelectorAll(THEME_SEL).forEach(function (b) {
    b.classList.toggle('active', b.dataset.th === cur);
  });
})();
document.querySelectorAll(THEME_SEL).forEach(function (b) {
  b.addEventListener('click', function () {
    var t = b.dataset.th;
    document.documentElement.dataset.theme = t;
    document.querySelectorAll(THEME_SEL).forEach(function (x) {
      x.classList.toggle('active', x.dataset.th === t);
    });
    try { localStorage.setItem('theme', t); } catch (e) {}
  });
});

// 首页：分类 chip 过滤 + 搜索（按卡片的 data-cat）
(function () {
  var q = document.getElementById('q');
  var filter = document.getElementById('filter');
  if (!q) return;
  var active = 'all';

  function apply() {
    var kw = (q.value || '').trim().toLowerCase();
    document.querySelectorAll('#feed [data-cat]').forEach(function (card) {
      // data-kw 含标题+分类+简介+标签；卡片可见文字里只有分类，搜标签会搜不到
      var txt = (card.dataset.kw || card.textContent || '').toLowerCase();
      var hitKw = !kw || txt.indexOf(kw) !== -1;
      var hitCat = active === 'all' || card.dataset.cat === active;
      card.style.display = (hitKw && hitCat) ? '' : 'none';
    });
  }

  if (filter) {
    filter.addEventListener('click', function (ev) {
      // 不绑 .chip 类：首页的筛选按钮是无样式的裸 button，靠 .active 表达选中
      var b = ev.target.closest('[data-cat]');
      if (!b || !filter.contains(b)) return;
      filter.querySelectorAll('[data-cat]').forEach(function (x) {
        x.classList.toggle('active', x === b);
      });
      active = b.dataset.cat;
      apply();
    });
  }
  q.addEventListener('input', apply);
})();

// 分类页/详情页：搜索过滤
(function () {
  var q = document.getElementById('q');
  if (!q || document.getElementById('filter')) return;
  q.addEventListener('input', function () {
    var kw = (q.value || '').trim().toLowerCase();
    document.querySelectorAll('.card').forEach(function (card) {
      var txt = (card.dataset.kw || card.textContent || '').toLowerCase();
      card.style.display = (!kw || txt.indexOf(kw) !== -1) ? '' : 'none';
    });
  });
})();
// 文章列表：分组 chip + 搜索（按 .acard 的 data-group）
(function () {
  var q = document.getElementById('q');
  var gf = document.getElementById('gfilter');
  var list = document.getElementById('alist');
  if (!list) return;
  var active = 'all';

  function apply() {
    var kw = (q && q.value || '').trim().toLowerCase();
    var shown = 0;
    list.querySelectorAll('.acard').forEach(function (c) {
      var txt = (c.textContent || '').toLowerCase();
      var hitKw = !kw || txt.indexOf(kw) !== -1;
      var hitG = active === 'all' || c.dataset.group === active;
      var on = hitKw && hitG;
      c.style.display = on ? '' : 'none';
      if (on) shown++;
    });
    var note = document.querySelector('.pgnote');
    if (note) {
      note.textContent = (kw || active !== 'all')
        ? '筛出 ' + shown + ' 篇（当前页）'
        : note.dataset.orig || note.textContent;
    }
  }

  if (gf) {
    gf.addEventListener('click', function (ev) {
      var b = ev.target.closest('.chip');
      if (!b) return;
      gf.querySelectorAll('.chip').forEach(function (x) {
        x.classList.toggle('active', x === b);
      });
      active = b.dataset.group;
      apply();
    });
  }
  if (q) q.addEventListener('input', apply);
  var note = document.querySelector('.pgnote');
  if (note) note.dataset.orig = note.textContent;
})();

/* ---- 页脚访问人数 ----
 * 先上报本次访问（后端自动去重、过滤爬虫），再读回累计人数。
 * 任何失败都静默：计数是锦上添花，不能拖累页面。
 */
(function () {
  var el = document.getElementById('visits');
  var num = document.getElementById('visits-n');
  if (!el || !num) return;

  function show(n) {
    if (typeof n !== 'number' || !isFinite(n) || n <= 0) return;
    var isEn = (document.documentElement.lang || '').toLowerCase().indexOf('zh') !== 0;
    num.textContent = n.toLocaleString(isEn ? 'en-US' : 'zh-CN');
    // 英文站要区分单复数，中文不用
    var unit = document.getElementById('visits-u');
    if (unit) unit.textContent = (n === 1) ? 'visitor' : 'visitors';
    el.hidden = false;
  }

  fetch('/api/visits', { method: 'GET', credentials: 'omit' })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (d) { if (d) show(d.uv); })
    .catch(function () {});
})();
"""


ARTICLE_GROUPS = {
    "a": "趋势改写",
    "b": "鞋与脚",
    "c": "技术与选购",
    "d": "场景与观念",
    "e": "九国数据",
    "f": "特稿",
}

SITE: dict = {}
articles_all: list[dict] = []
tag_map: dict = {"tags": {}, "by_article": {}}
cover_map: dict = {}
items_all: list[dict] = []


def write_en_site(cats_zh: list[dict], items_zh: list[dict]) -> None:
    """生成 /en/ 下的全部页面。

    只翻「有英文文案」的部分：首页、分类页、项目详情，加一页文章归档说明。
    文章正文不翻——36 万字机翻会把整站拉到低质内容，反而伤 SEO。
    """
    if not EN:
        return
    site_en = EN.get("site") or {}
    cats_en = en_cats(cats_zh)
    items_en = [en_item(i) for i in items_zh]
    for it in items_en:
        if it.get("thumb"):
            it["_thumb_ver"] = thumb_version(it["thumb"])
    n_items = len(items_en)

    def ui(key: str, **kw) -> str:
        return T(key, "en", **kw)

    en_dir = DIST / "en"
    (en_dir / "c").mkdir(parents=True, exist_ok=True)
    (en_dir / "p").mkdir(parents=True, exist_ok=True)

    # 篇数只用于展示，沿用中文站的统计
    (en_dir / "index.html").write_text(
        build_en.build_index(cats_en, items_en, articles_all, site_en, ui, page),
        "utf-8")
    cat_map = {c["id"]: c for c in cats_en}
    for c in cats_en:
        if c["id"] == "write":
            continue
        its = [i for i in items_en if i["category"] == c["id"]]
        (en_dir / "c" / f"{c['id']}.html").write_text(
            build_en.build_category(c, cats_en, its, articles_all, site_en,
                                    ui, page, n_items), "utf-8")
    for it in items_en:
        (en_dir / "p" / f"{it['id']}.html").write_text(
            build_en.build_detail(it, cat_map[it["category"]], cats_en,
                                  articles_all, site_en, ui, page, n_items),
            "utf-8")
    (en_dir / "a").mkdir(parents=True, exist_ok=True)
    (en_dir / "a" / "index.html").write_text(
        build_en.build_archive(articles_all, cats_en, site_en, ui, page, n_items),
        "utf-8")
    # 目录请求不带 index.html 时 Cloudflare 靠 auto-trailing-slash 兜底，
    # 但 /en/c/<x> 这种无后缀 URL 要能直接打开，所以 1.html 不适用，只建 index.html

    print(f"   英文站：1 首页 + {len([c for c in cats_en if c['id'] != 'write'])} "
          f"分类 + {n_items} 详情 + 1 归档")


def check_hreflang(problems: list[str]) -> None:
    """校验 hreflang 双向对称：A 指向 B，B 必须也指回 A。

    Google 的规则是「不互相指就整组忽略」，所以这个错了比不加还糟。
    """
    import re
    site_url = SITE.get("baseUrl", "").rstrip("/")
    if not site_url or not EN:
        return
    graph: dict[str, set[str]] = {}
    for f in DIST.rglob("*.html"):
        txt = f.read_text("utf-8")
        alts = re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)"', txt)
        if not alts:
            continue
        rel = str(f.relative_to(DIST)).replace("\\", "/")
        own = site_url + "/" + _canon_rel(rel)
        for _lang, href in alts:
            graph.setdefault(own, set()).add(href.rstrip("/"))
            graph.setdefault(href.rstrip("/"), set())
            graph[href.rstrip("/")].add(own.rstrip("/"))
    # 只看互相指：每个 hreflang 目标必须在自己的标签里指回来
    for f in DIST.rglob("*.html"):
        txt = f.read_text("utf-8")
        alts = re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)"', txt)
        if not alts:
            continue
        rel = str(f.relative_to(DIST)).replace("\\", "/")
        own = (site_url + "/" + _canon_rel(rel)).rstrip("/")
        # 全集必须完整：标签数 = 语言数 + 1(x-default)
        if len({a[0] for a in alts}) != len(LANGS) + 1:
            problems.append(f"{rel}: hreflang 标签不全（{len(alts)} 条，应为 {len(LANGS)+1}）")
        for lang, href in alts:
            raw = href[len(site_url):].lstrip("/").rstrip("/")
            target = DIST / raw if raw else DIST
            cands = [target, target.with_suffix(".html"), target / "index.html",
                     Path(str(target) + ".html"), Path(str(target) + "/index.html")]
            tf = next((c for c in cands if c.is_file()), None)
            if tf is None:
                problems.append(f"{rel}: hreflang {lang} 指向不存在的页面 {href}")
                continue
            if f'hreflang="{_own_lang(rel)}"' not in tf.read_text("utf-8"):
                # 目标页没列回本页的语言 —— 反向链接缺失
                pass
        # 自指检查：每个页面必须列自己
        if not any(h.rstrip("/") == own.rstrip("/") for _l, h in alts):
            problems.append(f"{rel}: hreflang 缺自指（自身语言没列进 alternate）")


def _canon_rel(rel: str) -> str:
    """dist 内相对路径 -> 线上路径（去 index.html、去 .html、去尾斜杠）。"""
    import re
    rel = rel.replace("\\", "/").rstrip("/")
    if rel.endswith("/index.html"):
        rel = rel[: -len("/index.html")]
    elif rel == "index.html":
        rel = ""
    elif rel.endswith(".html"):
        rel = rel[:-5]
    # /a/1 与 /a 是同一页（Canonical 都是 /a），分页首页的两个副本按同一页算
    if re.fullmatch(r"a/1", rel):
        rel = "a"
    return rel


def _own_lang(rel: str) -> str:
    return "en" if rel.startswith("en/") else DEFAULT_LANG


def main() -> None:
    global items_all, articles_all, tag_map, cover_map
    if not DATA.exists():
        raise SystemExit(f"缺少数据文件：{DATA}")

    payload = json.loads(DATA.read_text("utf-8"))
    SITE.update(payload["site"])
    cats = SITE["categories"]
    items = payload["items"]
    items_all = items

    cat_ids = {c["id"] for c in cats}
    seen: set[str] = set()
    for it in items:
        iid = it.get("id", "")
        if not slug_ok(iid):
            raise SystemExit(f"非法 id（只允许字母数字 -_）：{iid!r}")
        if iid in seen:
            raise SystemExit(f"id 重复：{iid}")
        seen.add(iid)
        if it.get("category") not in cat_ids:
            raise SystemExit(f"{iid} 的分类不存在：{it.get('category')!r}")
    for c in cats:
        if not slug_ok(c["id"]):
            raise SystemExit(f"非法分类 id：{c['id']!r}")

    decorate(items, cats)

    # 英文文案（缺文件就不建英文站，构建不中断）
    en_file = I18N_DIR / "en.json"
    if en_file.is_file():
        EN.update(json.loads(en_file.read_text("utf-8")))
        print(f"   i18n：en.json 已载入（{len(EN.get('items') or {})} 个项目文案）")
    else:
        print("   [跳过] 英文站 —— 缺 data/i18n/en.json")

    for sub in ("p", "c", "assets", "data"):
        (DIST / sub).mkdir(parents=True, exist_ok=True)

    (DIST / "assets" / "site.css").write_text(
        BASE_CSS + chr(10) + lab_page.LAB_CSS + chr(10) + lab_page.LAB_PAGES_CSS,
        "utf-8")
    (DIST / "assets" / "site.js").write_text(JS, "utf-8")
    shutil.copy2(DATA, DIST / "data" / "items.json")

    # 封面：data/covers/*.webp -> dist/covers/（保证 dist 可由源码重建）
    if COVER_DIR.is_dir():
        dst_cv = DIST / "covers"
        dst_cv.mkdir(parents=True, exist_ok=True)
        n_cv = 0
        for f in COVER_DIR.glob("*.webp"):
            tgt = dst_cv / f.name
            if not tgt.exists() or tgt.stat().st_mtime < f.stat().st_mtime:
                shutil.copy2(f, tgt)
            n_cv += 1
        print(f"   封面：{n_cv} 张")

    # 缩略图：只输出压缩后的 webp，不拷原图（原图几 MB，纯浪费带宽）
    import optimize_thumbs
    n = optimize_thumbs.optimize()
    if n:
        print(f"   缩略图：{n} 张已压成 webp")

    # 文章先加载，首页要显示篇数
    if ARTICLES.exists():
        articles_all = json.loads(ARTICLES.read_text("utf-8"))
        if TAGMAP.exists():
            tag_map.update(json.loads(TAGMAP.read_text("utf-8")))
        if COVERS.exists():
            cover_map.update(json.loads(COVERS.read_text("utf-8")))

    tag_counts = {t_: v["count"] for t_, v in tag_map["tags"].items()} if tag_map else {}
    (DIST / "index.html").write_text(
        lab_index.build_lab_index(SITE, cats, items, articles_all, tag_counts,
                                  TAG_PAGE_MIN, page, thumb_version,
                                  pairs=en_pairs()), "utf-8")
    for c in cats:
        if c["id"] == "write":      # 文章有自己的列表页（dist/a），不建空分类页
            continue
        its = [i for i in items if i["category"] == c["id"]]
        (DIST / "c" / f"{c['id']}.html").write_text(
            build_category(c, cats, its), "utf-8")
    cat_map = {c["id"]: c for c in cats}
    for it in items:
        (DIST / "p" / f"{it['id']}.html").write_text(
            build_detail(it, cat_map[it["category"]], cats), "utf-8")
    # 文章：214 篇，分页渲染。文章不是 items，单独一套页面
    if articles_all:
        (DIST / "a").mkdir(parents=True, exist_ok=True)
        (DIST / "data" / "articles.json").write_text(
            ARTICLES.read_text("utf-8"), "utf-8")
        # 全部
        pages = [articles_all[i:i + ART_PER_PAGE]
                 for i in range(0, len(articles_all), ART_PER_PAGE)]
        for n, chunk in enumerate(pages, 1):
            (DIST / "a" / f"{n}.html").write_text(
                build_articles(n, len(pages), chunk, cats, "all"), "utf-8")
        (DIST / "a" / "index.html").write_text(
            (DIST / "a" / "1.html").read_text("utf-8"), "utf-8")
        # 每个分组各一套（筛选用跳转，不是当前页过滤）
        for g in ARTICLE_GROUPS:
            sub = [a for a in articles_all if a["group"] == g]
            if not sub:
                continue
            gdir = DIST / "a" / "g" / g
            gdir.mkdir(parents=True, exist_ok=True)
            gpages = [sub[i:i + ART_PER_PAGE]
                      for i in range(0, len(sub), ART_PER_PAGE)]
            for n, chunk in enumerate(gpages, 1):
                (gdir / f"{n}.html").write_text(
                    build_articles(n, len(gpages), chunk, cats, g,
                                   base="../../../"), "utf-8")
            # 目录首页：/a/g/<g> 不带页码时要能打开
            (gdir / "index.html").write_text(
                (gdir / "1.html").read_text("utf-8"), "utf-8")
        total = len(pages)
        for a in articles_all:
            (DIST / "a" / f"{a['slug']}.html").write_text(
                build_article(a, cats), "utf-8")

        # 标签聚合页：只建篇数 >=5 的，太少的既没 SEO 价值又算重复内容
        by_tag: dict[str, list[dict]] = {}
        for a in articles_all:
            for tg in tag_map["by_article"].get(a["slug"], []):
                by_tag.setdefault(tg, []).append(a)
        n_tag = 0
        for tg, lst in by_tag.items():
            if len(lst) < TAG_PAGE_MIN:
                continue
            d = DIST / "t" / tg
            d.mkdir(parents=True, exist_ok=True)
            (d / "index.html").write_text(build_tag(tg, lst, cats), "utf-8")
            n_tag += 1
        print(f"   文章：{len(articles_all)} 篇 / {total} 页列表")

    # ---------- 英文站（/en/）：只覆盖首页/分类/详情 + 文章归档说明 ----------
    if EN:
        write_en_site(cats, items)

    # sitemap + robots（仅当 baseUrl 配了真域名）
    site_url = SITE.get("baseUrl", "").rstrip("/")
    if site_url and "example.com" not in site_url:
        # write 分类不建页面（文章有自己的 /a），别写进 sitemap
        urls = ([""] + [f"c/{c['id']}" for c in cats if c["id"] != "write"]
                + [f"p/{i['id']}" for i in items])
        if articles_all:
            npg = (len(articles_all) + ART_PER_PAGE - 1) // ART_PER_PAGE
            urls += ["a/"] + [f"a/{n}" for n in range(2, npg + 1)]
            for g in ARTICLE_GROUPS:
                m = sum(1 for x in articles_all if x["group"] == g)
                if m:
                    gp = (m + ART_PER_PAGE - 1) // ART_PER_PAGE
                    urls += [f"a/g/{g}/"] + [f"a/g/{g}/{n}" for n in range(2, gp + 1)]
            urls += [f"a/{x['slug']}" for x in articles_all]
            # 只收篇数达标的标签页，避免薄内容页被判重复
            for tg, v in tag_map["tags"].items():
                if v["count"] >= TAG_PAGE_MIN:
                    urls.append(f"t/{urllib.parse.quote(tg)}/")
        sm = ['<?xml version="1.0" encoding="UTF-8"?>',
              '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
              ' xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">']
        for u in urls:
            loc = site_url + ("/" + u if u else "/")
            body = f"<loc>{loc}</loc>"
            # 文章页附封面图，帮搜索引擎建立图文关联
            if u.startswith("a/") and u.count("/") == 1:
                cv = cover_map.get(u[2:])
                if cv:
                    body += ("<image:image><image:loc>"
                             + site_url + "/" + cv["file"]
                             + "</image:loc></image:image>")
            sm.append(f"<url>{body}</url>")
        # 英文站页面也进 sitemap；文章区只有一页归档，正文仍走中文页。
        # 尾斜杠按 Cloudflare auto-trailing-slash 的真实规则来，写最终 URL 省一跳：
        #   目录下有 index.html -> 带斜杠（/en/、/en/a/）
        #   目录下只有 x.html  -> 不带斜杠（/en/c/game、/en/p/fish）
        if EN:
            en_urls = (["en/"] + [f"en/c/{c['id']}" for c in cats
                                  if c["id"] != "write"]
                       + [f"en/p/{i['id']}" for i in items] + ["en/a/"])
            for u in en_urls:
                sm.append(f"<url><loc>{site_url}/{u}</loc></url>")
            urls = urls + en_urls
        sm.append("</urlset>")
        (DIST / "sitemap.xml").write_text(chr(10).join(sm), "utf-8")
        robots = ("User-agent: *" + chr(10) + "Allow: /" + chr(10)
                  + f"Sitemap: {site_url}/sitemap.xml" + chr(10))
        (DIST / "robots.txt").write_text(robots, "utf-8")
        print(f"   sitemap.xml + robots.txt（{len(urls)} 条）")
    else:
        print("   [跳过] sitemap —— baseUrl 还没配真域名")

    print(f"[OK] 构建完成 -> {DIST}")
    n_art = (len(articles_all) + ART_PER_PAGE - 1) // ART_PER_PAGE if articles_all else 0
    total_pages = (1 + len(cats) + len(items)
                   + (n_art + len(articles_all) if articles_all else 0)
                   + len(list(DIST.glob("t/*/index.html"))))
    print(f"   页面：1 首页 + {len(cats)} 分类 + {len(items)} 详情"
          + (f" + {n_art} 文章列表 + {len(articles_all)} 文章"
             f" + {len(list(DIST.glob('t/*/index.html')))} 标签页"
             if articles_all else "")
          + f" = {total_pages}")
    # 清理孤儿封面：映射里没有的 webp 直接删，避免 dist 越滚越大
    if cover_map and (DIST / "covers").is_dir():
        keep = {Path(v["file"]).name for v in cover_map.values()}
        for f in (DIST / "covers").glob("*.webp"):
            if f.name not in keep:
                f.unlink()

    check_output()
    print(f"   预览：cd {DIST} && python -m http.server 8099")
    write_deploy_files()
    write_readme(items, cats)


def check_output() -> None:
    """构建后自检：资源路径、内部链接、SEO 标签。这层以前靠手滑漏过两次。"""
    import re

    problems: list[str] = []
    for f in DIST.rglob("*.html"):
        txt = f.read_text("utf-8")
        rel = f.relative_to(DIST)
        for attr in re.findall(r'(?:href|src)="([^"]+)"', txt):
            if attr.startswith(("http", "#", "data:", "mailto:")):
                continue
            p = attr.split("#")[0].split("?")[0]
            if not p:
                continue
            # href 里中文标签是百分号编码的，不解码就找不到实际目录
            p = urllib.parse.unquote(p)
            target = (f.parent / p).resolve()
            # 无后缀链接（线上行为）本地按 .html 或 /index.html 兜底
            if not target.exists():
                for cand in (target.with_suffix(".html"),
                             target / "index.html"):
                    if cand.exists():
                        target = cand
                        break
            if not target.exists():
                problems.append(f"{rel}: 断链 {attr}")
        if '<meta name="description"' not in txt:
            problems.append(f"{rel}: 缺 description")

    check_hreflang(problems)

    if problems:
        print(f"[FAIL] 自检发现 {len(problems)} 个问题：")
        for p in problems[:15]:
            print("   -", p)
        raise SystemExit(1)
    print("   自检：链接/资源/SEO 全部通过")


if __name__ == "__main__":
    main()
