#!/usr/bin/env python3
"""本地预览服务器，模拟 Cloudflare 的无后缀 URL 行为。

python -m http.server 不支持 /p/fish -> p/fish.html，
导致 build 后本地点链接全 404。这个脚本补上映射，让本地和线上一模一样。

用法：python serve.py [端口]   默认 8123
"""
from __future__ import annotations

import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).parent / "dist"


class Handler(SimpleHTTPRequestHandler):
    def translate_path(self, path: str) -> str:
        p = Path(super().translate_path(path))
        if p.is_dir():
            # 目录下优先 index.html，其次 1.html（文章分页第一页）
            for name in ("index.html", "1.html"):
                f = p / name
                if f.exists():
                    return str(f)
            return str(p)
        if not p.exists():
            html = p.parent / (p.name + ".html")
            if html.exists():
                return str(html)
        return str(p)

    def log_message(self, fmt, *args):  # 静音，只报错
        if not str(args[1] if len(args) > 1 else "").startswith(("2", "3")):
            super().log_message(fmt, *args)


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8123
    if not ROOT.is_dir():
        raise SystemExit("dist/ 不存在，先跑 python build.py")

    srv = ThreadingHTTPServer(("127.0.0.1", port), partial(Handler, directory=str(ROOT)))
    print(f"预览 -> http://127.0.0.1:{port}/")
    print("无后缀 URL 已映射到 .html，与线上一致。Ctrl+C 停止。")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")


if __name__ == "__main__":
    main()
