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


def main() -> None:
    dist = Path(__file__).parent / "dist"
    if not dist.is_dir():
        raise SystemExit("没有 dist/，先跑 python build.py")
    check_hreflang(dist)
    check_en(dist)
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
