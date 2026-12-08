#!/usr/bin/env python3
"""构建后验收：hreflang 对称 + 英文站内容 + 全站 HTTP 200。

build.py 的内置自检只管「链接/资源/SEO」，不管 hreflang 是否双向、
也不管英文页有没有漏翻。这三件事以前都是人工看的，现在固化成脚本。

用法：python verify.py [--offline]
  --offline  跳过 HTTP 检查（没起 serve.py 时用）
"""
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_URL = "https://showcase-art.279293606.workers.dev"
LOCAL = "http://127.0.0.1:8123"
EXPECT_LANGS = {"zh-CN", "en", "x-default"}
problems: list[str] = []


def canon(u: str) -> str:
    u = u[len(BASE_URL):] if u.startswith(BASE_URL) else u
    u = __import__("urllib.parse", fromlist=["unquote"]).unquote(u).strip("/")
    if u.endswith("index.html"):
        u = u[: -len("index.html")].strip("/")
    if u.endswith(".html"):
        u = u[:-5]
    if u == "a/1":
        u = "a"
    return u


def collect_alts(dist: Path) -> dict:
    alts = {}
    for f in dist.rglob("*.html"):
        txt = f.read_text("utf-8")
        a = re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)"', txt)
        if a:
            rel = f.relative_to(dist).as_posix()
            alts[canon("/" + rel)] = a
    return alts


def check_hreflang(dist: Path) -> None:
    alts = collect_alts(dist)
    for own, a in alts.items():
        for lang, href in a:
            t = canon(href)
            if t not in alts:
                problems.append(f"hreflang: {own} -> {t}（目标页没有 hreflang，单向会整组失效）")
                continue
            if not any(canon(h) == own for _l, h in alts[t]):
                problems.append(f"hreflang: {own} <-> {t} 未互指")
        if {l for l, _ in a} != EXPECT_LANGS:
            problems.append(f"hreflang: {own} 语言标签不全 {sorted(l for l,_ in a)}")
    print(f"hreflang：{len(alts)} 个页面有标签，问题 {len([p for p in problems if p.startswith('hreflang')])}")


CJK = re.compile(r"[一-鿿]")


def check_en(dist: Path) -> None:
    n = 0
    for f in sorted((dist / "en").rglob("*.html")):
        n += 1
        txt = f.read_text("utf-8")
        body = txt.split("<body", 1)[1]
        stripped = re.sub(r"<script.*?</script>", "", body, flags=re.S)
        # 中文原文链接与语言切换按钮是允许保留的（改标题即造假）
        stripped = re.sub(r'<[^>]*lang="zh-CN"[^>]*>.*?</(?:a|span|p|div)>', "", stripped, flags=re.S)
        text_only = re.sub(r"<[^>]+>", " ", stripped)
        real = CJK.findall(re.sub("中文", "", text_only))
        if real:
            problems.append("en: %s 可见文本残留中文 %d 字 %s" % (f.name, len(real), "".join(real[:20])))
        # 分栏样式的作用域靠 body.lab-body，漏了会整页塌成黑屏（踩过一次）
        if 'class="lab-body"' not in txt:
            problems.append(f"en: {f.name} 缺 body.lab-body（分栏样式会失效）")
        if 'lang="en"' not in txt.split("<html", 1)[1][:60]:
            problems.append(f"en: {f.name} <html> 不是 lang=en")
        if 'hreflang="en"' not in txt:
            problems.append(f"en: {f.name} 缺 hreflang=en")
        if not re.search(r'title="阅读中文版"|中文归档', txt):
            problems.append(f"en: {f.name} 没有切回中文的入口")
    print(f"英文站：{n} 页，问题 {len([p for p in problems if p.startswith('en:')])}")


def check_http(dist: Path) -> None:
    import subprocess
    import urllib.parse
    urls = []
    for f in dist.rglob("*.html"):
        rel = f.relative_to(dist).as_posix()
        u = rel[: -len("index.html")] if rel.endswith("index.html") else rel[: -len(".html")]
        urls.append("/" + urllib.parse.quote(u).rstrip("/") if u else "/")
    bad = []
    for u in urls:
        r = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}",
                            "-A", "Mozilla/5.0 Chrome/131.0", LOCAL + u],
                           capture_output=True, text=True)
        if r.stdout.strip() != "200":
            bad.append(f"http: {r.stdout.strip()} {u}")
    problems.extend(bad)
    print(f"HTTP：{len(urls)} 条，非 200 {len(bad)} 条")


def check_sitemap(dist: Path) -> None:
    """sitemap 里每条 URL 都必须在 dist 里有对应文件。

    以前漏过：write 分类不建页面却写进了 sitemap，线上直接 404。
    目录类 URL 必须带尾斜杠（Cloudflare 会把 /x 307 到 /x/，写最终 URL 省一跳）。
    """
    import urllib.parse
    sm = dist / "sitemap.xml"
    if not sm.is_file():
        return
    txt = sm.read_text("utf-8")
    locs = re.findall(r"<loc>([^<]+)</loc>", txt)
    bad = 0
    for loc in locs:
        rel = urllib.parse.unquote(loc.split("/", 3)[3]) if loc.count("/") >= 3 else ""
        rel = rel.strip("/")
        cands: list[Path] = []
        if rel:
            cands = [dist / rel, dist / (rel + ".html"), dist / rel / "index.html"]
        else:
            cands = [dist / "index.html"]
        if not any(c.is_file() for c in cands):
            problems.append(f"sitemap: {loc} 在 dist 里没有对应文件（线上 404）")
            bad += 1
        # Cloudflare auto-trailing-slash 的真实规则：
        #   目录下有 index.html -> 必须带斜杠；目录下只有 x.html -> 必须不带斜杠
        if rel and not rel.endswith((".xml", ".txt")):
            d = dist / rel
            if d.is_dir() and (d / "index.html").is_file() and not loc.endswith("/"):
                problems.append(f"sitemap: {loc} 应带尾斜杠（会 307）")
                bad += 1
            elif (dist / (rel + ".html")).is_file() and loc.endswith("/"):
                problems.append(f"sitemap: {loc} 不应带尾斜杠（会 307）")
                bad += 1
    print(f"sitemap：{len(locs)} 条，问题 {bad}")


def check_lang_switch(dist: Path) -> None:
    """每个页面都要有语言切换入口，且中英互跳必须对等。

    踩过一次：英文站全建好了，中文站却没有切过去的入口 —— 用户永远到不了 /en/。
    另一次：英文页的「中文 →」href 算成 "./"，点了原地不动。
    """
    import urllib.parse
    n_zh = n_en = 0
    for f in dist.rglob("*.html"):
        txt = f.read_text("utf-8")
        if 'class="lab-lang"' not in txt:
            problems.append(f"lang-switch: {f.relative_to(dist).as_posix()} 没有语言切换")
            continue
        m = re.search(r'<div class="lab-lang">(.*?)</div>', txt, re.S)
        href = re.search(r'href="([^"]*)"', m.group(1)) if m else None
        if not href:
            problems.append(f"lang-switch: {f.relative_to(dist).as_posix()} 切换里没有可点的他语言")
            continue
        rel = f.relative_to(dist).as_posix()
        # 解析相对链接，确认目标页存在
        base_dir = (dist / rel).parent
        target = (base_dir / urllib.parse.unquote(href.group(1))).resolve()
        cands = [target, target.with_suffix(".html"), target / "index.html"]
        if not any(c.is_file() for c in cands):
            problems.append(f"lang-switch: {rel} -> {href.group(1)} 目标不存在")
        if rel.startswith("en/"):
            n_en += 1
        else:
            n_zh += 1
    print(f"语言切换：中文页 {n_zh} / 英文页 {n_en}")


def main() -> None:
    dist = Path(__file__).parent / "dist"
    if not dist.is_dir():
        raise SystemExit("没有 dist/，先跑 python build.py")
    check_hreflang(dist)
    check_en(dist)
    check_sitemap(dist)
    check_lang_switch(dist)
    if "--offline" not in sys.argv:
        check_http(dist)
    print()
    if problems:
        print(f"[FAIL] {len(problems)} 个问题")
        for p in problems[:25]:
            print("  -", p)
        raise SystemExit(1)
    print("[OK] 验收通过：hreflang 双向对称 / 英文站无漏翻 / 全站 200")


if __name__ == "__main__":
    main()
