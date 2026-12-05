#!/usr/bin/env python3
"""从 Cherry Studio 内容工厂的 archive 目录抽取文章，生成 data/articles.json 与正文 html。

原文件不改（只读）。构建时处理两件事：
  1. 去掉文末那行「本文由 AI 辅助整理」声明
  2. 正文内联样式统一交给站点的 .post-body 控制，源稿的 #333/#477DB6 硬编码色会跟深色主题冲突

用法：
    python extract_articles.py            # 全量重抽
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SRC = Path("D:/Agent/Cherry Studio内容工厂/output/archive")
OUT_JSON = Path("data/articles.json")
OUT_DIR = Path("dist/articles")

# 源目录 -> 站点分类 id
GROUPS = {
    "A_原爆款改写": "a",
    "B_鞋与脚": "b",
    "C_技术与选购": "c",
    "D_场景与观念": "d",
    "E_九国数据新增": "e",
    "F_特稿": "f",
}


def strip_ai_disclaimer(html: str) -> str:
    """删掉文末的 AI 声明。原文形如『本文由 AI 辅助整理，关键参数经人工核验。』"""
    return re.sub(r"<p[^>]*>\s*本文由\s*AI[^<]*</p>\s*", "", html)


def clean_body(raw: str, title: str) -> str:
    """源稿是全内联样式的碎片 HTML。抽成干净结构，样式交给站点 CSS。"""
    body = re.sub(r"<head>.*?</head>", "", raw, flags=re.S)
    body = re.sub(r"<title>.*?</title>", "", body, flags=re.S)
    body = strip_ai_disclaimer(body)

    out: list[str] = []
    # 逐段落取纯文本，丢掉重复标题、装饰符、标签行
    for m in re.finditer(r"<p[^>]*>(.*?)</p>", body, re.S):
        txt = re.sub(r"<[^>]+>", "", m.group(1))
        txt = txt.replace("&nbsp;", " ").strip()
        if not txt:
            continue
        if "✦" in txt:                      # 装饰分隔符
            continue
        if txt.startswith("#"):             # 标签行，单独存 tags 字段
            continue
        if txt == title:                    # 正文里重复的标题
            continue
        out.append(f"<p>{txt}</p>")

    # 列表单独抽。原来只认 <p>，Markdown 导入的 <ul> 会被整段丢掉。
    for m in re.finditer(r"<ul[^>]*>(.*?)</ul>", body, re.S | re.I):
        items = []
        for li in re.finditer(r"<li[^>]*>(.*?)</li>", m.group(1), re.S | re.I):
            txt = re.sub(r"<[^>]+>", "", li.group(1)).strip()
            if txt:
                items.append(f"<li>{txt}</li>")
        if items:
            out.append("<ul>" + "".join(items) + "</ul>")
    return "\n".join(out)


def extract_tags(raw: str) -> list[str]:
    m = re.search(r"<p[^>]*>((?:#[^\s<]+\s*)+)</p>", raw)
    return re.findall(r"#([^\s#]+)", m.group(1)) if m else []


def pick_desc(paras: list[str], fallback: str) -> str:
    """取第一个够长的段落当摘要，避开『2027 工艺：无缝编织』这种副标题。"""
    for p in paras:
        if len(p) >= 40:
            return p[:110].rstrip() + ("…" if len(p) > 110 else "")
    return fallback[:110]


def slugify(name: str) -> str:
    """文件名转 slug：保留中文，去掉序号前缀与不安全字符。"""
    s = re.sub(r"\.html?$", "", name)
    s = re.sub(r"^[A-Za-z]?_\d+[_-]?", "", s)     # F_特01_ / 03_ / A_
    s = re.sub(r"^\d+[_-]", "", s)
    s = s.replace("_", "-")
    s = re.sub(r"[^\w\u4e00-\u9fff\-]", "", s, flags=re.UNICODE)
    return s.strip("-") or "article"


def parse_one(path: Path, group_id: str, slug: str | None = None) -> dict:
    """解析单篇 html 成 item dict（含 _body，由调用方落盘）。

    new_article.py 也走这里，保证单篇导入和全量抽取用的是同一套清洗规则。
    """
    raw = path.read_text("utf-8")
    m = re.search(r"<title>(.*?)</title>", raw, re.S)
    title = m.group(1).strip() if m else path.stem
    body = clean_body(raw, title)
    paras = re.findall(r"<p>(.*?)</p>", body)
    # 发布日期取源文件 mtime。这批稿子是批量生成的，mtime 不等于真实写作时间，
    # 但它能保证「新导入的文章排在前面」——这正是要的排序信号。
    import datetime
    mtime = datetime.date.fromtimestamp(path.stat().st_mtime).isoformat()
    return {
        "slug": slug or slugify(path.stem),
        "title": title,
        "group": group_id,
        "date": mtime,
        "tags": extract_tags(raw),
        "desc": pick_desc(paras, title),
        "paras": len(paras),
        "chars": sum(len(p) for p in paras),
        "_body": body,
    }


def main() -> None:
    if not SRC.is_dir():
        raise SystemExit(f"源目录不存在：{SRC}")

    files = sorted(SRC.rglob("*.html"))
    if not files:
        raise SystemExit("没找到 html 文件")

    articles: list[dict] = []
    seen: set[str] = set()

    for f in files:
        group = f.parent.name
        if group not in GROUPS:
            print(f"[跳过] 未知目录 {group}: {f.name}")
            continue

        slug = slugify(f.stem)
        if slug in seen:                 # 同名去重，加序号
            i = 2
            while f"{slug}-{i}" in seen:
                i += 1
            slug = f"{slug}-{i}"
        seen.add(slug)
        articles.append(parse_one(f, GROUPS[group], slug))

    # 正文单独写文件，避免 articles.json 膨胀到几 MB
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    body_dir = Path("data/article_bodies")
    body_dir.mkdir(parents=True, exist_ok=True)
    for a in articles:
        (body_dir / f"{a['slug']}.html").write_text(a.pop("_body"), "utf-8")

    # 排序：日期倒序（新的在前），同日按标题，保证结果稳定
    articles.sort(key=lambda a: (a["date"], a["title"]), reverse=True)

    OUT_JSON.write_text(
        json.dumps(articles, ensure_ascii=False, indent=1) + "\n", "utf-8")

    total_chars = sum(a["chars"] for a in articles)
    print(f"[OK] 抽取 {len(articles)} 篇")
    print(f"     总字数约 {total_chars // 10000} 万字，平均 {total_chars // len(articles)} 字/篇")
    print(f"     正文 -> {body_dir}")
    print(f"     索引 -> {OUT_JSON}")
    for g, gid in GROUPS.items():
        n = sum(1 for a in articles if a["group"] == gid)
        print(f"     {gid} {g}: {n} 篇")


if __name__ == "__main__":
    main()
