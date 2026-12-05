#!/usr/bin/env python3
"""加一篇新文章，全流程一键跑完。

用法：
    python new_article.py <源文件> [分组] [选项]

    <源文件>   支持 .html / .htm / .md
    [分组]     a=趋势改写 b=鞋与脚 c=技术与选购 d=场景与观念 e=九国数据 f=特稿
               省略则交互询问

选项：
    --slug 名字     自定义 URL slug（默认从文件名推导）
    --title 标题    覆盖文章标题
    --tags 词1,词2  手动指定标签，优先级高于自动匹配
    --no-deploy     只构建不上传
    --dry-run       只显示会做什么，不落盘

例子：
    python new_article.py 新稿.html b
    python new_article.py ./文章.md e --tags 灰丝袜,秋冬穿搭
    python new_article.py 稿.html c --slug 乐福鞋选码 --dry-run

它做的事：
    1. 拷贝/转换源文件到 archive 对应分组目录（保留原件）
    2. 只增量解析这一篇，不动其他 214 篇
    3. 打标签并写入 tagmap
    4. 重建全站 + 自检
    5. wrangler 部署（除非 --no-deploy）
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

import build_tags                                    # noqa: E402
import extract_articles as ex                        # noqa: E402

ARCHIVE = ex.SRC
ARTICLES = ex.OUT_JSON
BODIES = ROOT / "data" / "article_bodies"
GROUP_NAMES = {
    "a": "A_原爆款改写", "b": "B_鞋与脚", "c": "C_技术与选购",
    "d": "D_场景与观念", "e": "E_九国数据新增", "f": "F_特稿",
}
ACCOUNT_ID = "6908eec897b9140c329fabc150951a6d"


# ---------------- Markdown -> 源稿 html ----------------

def md_to_html(md: str, fallback_title: str) -> str:
    """把 Markdown 转成 archive 那种碎片 html。

    不引第三方库：脚本只需要处理标题/段落/列表/粗体/引用这几种。
    """
    lines = md.replace("\r\n", "\n").split("\n")
    title = ""
    out: list[str] = []
    buf: list[str] = []
    in_list = False

    def flush() -> None:
        nonlocal buf
        if buf:
            txt = " ".join(x.strip() for x in buf).strip()
            buf = []
            if txt:
                out.append(f"<p>{txt}</p>")

    def close_list() -> None:
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False

    for raw in lines:
        line = raw.rstrip()
        # 一级标题当文章标题，不重复进正文
        if line.startswith("# ") and not title:
            title = line[2:].strip()
            continue
        if re.match(r"^#{2,6}\s", line):
            flush()
            close_list()
            h = re.sub(r"^#+\s*", "", line).strip()
            out.append(f"<p><strong>{h}</strong></p>")
            continue
        if not line.strip():
            flush()
            close_list()
            continue
        if line.lstrip().startswith(("- ", "* ")) or re.match(r"^\s*\d+\.\s", line):
            flush()
            if not in_list:
                out.append("<ul>")
                in_list = True
            item = re.sub(r"^\s*(?:[-*]|\d+\.)\s*", "", line)
            out.append(f"<li>{item}</li>")
            continue
        close_list()
        buf.append(line)

    flush()
    close_list()

    body = "\n".join(out)
    return (
        "<!doctype html>\n<html>\n<head>\n<meta charset=\"utf-8\">\n"
        f"<title>{title or fallback_title}</title>\n</head>\n<body>\n"
        f"{body}\n</body>\n</html>\n"
    )


# ---------------- 主流程 ----------------

def pick_group(arg: str | None) -> str:
    if arg:
        g = arg.strip().lower()
        if g in GROUP_NAMES:
            return g
        raise SystemExit(f"分组只能是 {list(GROUP_NAMES)}，收到 {arg!r}")
    if not sys.stdin.isatty():
        raise SystemExit("非交互环境必须指定分组，例如：python new_article.py 稿.html b")
    print("选分组：")
    for k, v in GROUP_NAMES.items():
        print(f"  {k}) {v}")
    while True:
        g = input("输入字母：").strip().lower()
        if g in GROUP_NAMES:
            return g


def next_index(group_id: str) -> int:
    """扫已有文件名前缀，取最大序号 +1，让新文章排在最后。"""
    d = ARCHIVE / GROUP_NAMES[group_id]
    mx = 0
    if d.is_dir():
        for f in d.iterdir():
            m = re.match(r"^(\d+)[_-]", f.name)
            if m:
                mx = max(mx, int(m.group(1)))
    return mx + 1


def main() -> None:
    ap = argparse.ArgumentParser(
        description="加一篇新文章并重建站点",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", help="源文件 .html / .htm / .md")
    ap.add_argument("group", nargs="?", help="a/b/c/d/e/f，省略则询问")
    ap.add_argument("--slug", help="自定义 URL slug")
    ap.add_argument("--title", help="覆盖标题")
    ap.add_argument("--tags", help="手动标签，逗号分隔，如 灰丝袜,秋冬穿搭")
    ap.add_argument("--no-deploy", action="store_true", help="只构建不上传")
    ap.add_argument("--dry-run", action="store_true", help="只看计划不落盘")
    a = ap.parse_args()

    src = Path(a.source).expanduser()
    if not src.exists():
        raise SystemExit(f"源文件不存在：{src}")
    suf = src.suffix.lower()
    if suf not in (".html", ".htm", ".md"):
        raise SystemExit(f"只支持 .html/.htm/.md，收到 {suf or '(无后缀)'}")

    gid = pick_group(a.group)
    gdir = ARCHIVE / GROUP_NAMES[gid]
    idx = next_index(gid)

    # 目标文件名：序号_标题。标题先粗取，稍后解析出真标题也没关系——
    # 文件名只用于排序和 slug 推导，正文标题以 <title>/md 一级标题为准。
    raw_text = src.read_text("utf-8", errors="replace")
    if suf == ".md":
        m = re.search(r"^#\s+(.+)$", raw_text, re.M)
        stem_title = m.group(1).strip() if m else src.stem
        html = md_to_html(raw_text, stem_title)
    else:
        m = re.search(r"<title>(.*?)</title>", raw_text, re.S)
        stem_title = m.group(1).strip() if m else src.stem
        html = raw_text

    # 中文标点也要过滤：：｜，等在 Windows 文件名里能用，但会让 URL 更难看
    safe = re.sub(r'[\/:*?"<>|：；，。！？、（）【】《》]', "-",
                  stem_title)[:40].strip("-") or "未命名"
    safe = re.sub(r"-{2,}", "-", safe)
    dest = gdir / f"{idx:02d}_{safe}.html"

    slug = a.slug or ex.slugify(dest.stem)
    if a.title:
        html = re.sub(r"<title>.*?</title>",
                      f"<title>{a.title}</title>", html, flags=re.S, count=1)

    print(f"源文件  : {src}")
    print(f"分组    : {gid} ({GROUP_NAMES[gid]})")
    print(f"存档到  : {dest}")
    print(f"slug    : {slug}")
    print(f"标题    : {a.title or stem_title}")

    arts = json.loads(ARTICLES.read_text("utf-8")) if ARTICLES.exists() else []
    if any(x["slug"] == slug for x in arts):
        raise SystemExit(f"slug 已存在：{slug}。换一个 --slug，或先确认是否重复导入。")

    if a.dry_run:
        print("\n[dry-run] 未写入任何文件。")
        return

    # 1. 落存档
    gdir.mkdir(parents=True, exist_ok=True)
    dest.write_text(html, "utf-8")

    # 2. 增量解析单篇
    item = ex.parse_one(dest, gid, slug)
    if a.title:
        item["title"] = a.title
    body = item.pop("_body")
    BODIES.mkdir(parents=True, exist_ok=True)
    (BODIES / f"{slug}.html").write_text(body, "utf-8")

    # 3. 并入索引，保持「分组顺序 + 组内标题」的既有排法
    order = {g: i for i, g in enumerate(ex.GROUPS.values())}
    arts.append(item)
    arts.sort(key=lambda x: (order.get(x["group"], 9), x["title"]))
    ARTICLES.write_text(
        json.dumps(arts, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(f"\n[OK] 索引已更新：{len(arts)} 篇（本次 +1）")

    # 4. 打标签：手动指定优先
    tmap = build_tags.load_map()
    if a.tags:
        chosen = [t.strip().lstrip("#") for t in a.tags.split(",") if t.strip()]
        print(f"     标签（手动）：{'、'.join(chosen)}")
    else:
        chosen = build_tags.tags_for(item)
        print(f"     标签（自动）：{'、'.join(chosen)}")
        print("     ^^ 标题没命中关键词时可能偏泛，不满意就重跑加 --tags")
    tmap[slug] = chosen
    build_tags.write_map(tmap)

    # 5. 重建
    print("\n--- 构建 ---")
    r = subprocess.run([sys.executable, "build.py"], cwd=ROOT)
    if r.returncode != 0:
        raise SystemExit("构建失败，已停下，没有部署。")

    if a.no_deploy:
        print("\n[跳过部署] --no-deploy")
        return

    # 6. 部署
    print("\n--- 部署 ---")
    env = {"CLOUDFLARE_ACCOUNT_ID": ACCOUNT_ID, "PATH": ""}
    import os
    env["PATH"] = os.environ.get("PATH", "")
    npx = shutil.which("npx") or shutil.which("npx.cmd")
    if not npx:
        raise SystemExit("找不到 npx，跳过部署。构建产物在 dist/ 可直接手动上传。")
    r = subprocess.run([npx, "wrangler", "deploy"], cwd=ROOT, env=env,
                       shell=(sys.platform == "win32"))
    if r.returncode != 0:
        raise SystemExit("部署失败。构建产物已在 dist/，可重试。")
    print("\n[完成] 线上地址：https://showcase-art.279293606.workers.dev")


if __name__ == "__main__":
    main()
