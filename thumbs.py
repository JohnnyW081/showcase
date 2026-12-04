#!/usr/bin/env python3
"""批量给项目抓缩略图，存到 data/thumbs/。

依赖 agent-browser CLI（已装）。每张图抓首屏 1200x750，存 PNG。

用法：
    python thumbs.py              # 抓全部
    python thumbs.py puzzle-game  # 只抓指定项目

抓完 items.json 里的 thumb 字段要填成 "thumbs/<id>.png"，
build.py 会把它复制到 dist/thumbs/ 并自动接线。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).parent
DATA = ROOT / "data" / "items.json"
THUMBS = ROOT / "data" / "thumbs"

VIEWPORT = ("1200", "750", "2")  # 2x 高清，卡片里缩放后更清晰
SETTLE_SECONDS = 3                # 等页面动画/首屏请求落定
TIMEOUT = 180


import shutil

# Windows 下 npm 装的是 agent-browser.cmd，subprocess 直接调不到，需要 shell=True 或绕 cmd /c
_AB = shutil.which("agent-browser")


def run(cmd: list[str], timeout: int = TIMEOUT) -> tuple[bool, str]:
    if not _AB:
        return False, "找不到 agent-browser，请确认已安装"
    full = [_AB] + cmd[1:]
    use_shell = _AB.lower().endswith((".cmd", ".bat"))
    try:
        r = subprocess.run(
            subprocess.list2cmdline(full) if use_shell else full,
            capture_output=True, text=True, shell=use_shell,
            timeout=timeout, encoding="utf-8", errors="replace",
        )
        out = (r.stdout or "") + (r.stderr or "")
        return r.returncode == 0, out.strip()
    except subprocess.TimeoutExpired:
        return False, f"超时（>{timeout}s）"
    except OSError as exc:
        return False, f"执行失败：{exc}"


def thumb_one(item: dict) -> bool:
    iid = item["id"]
    url = (item.get("live") or "").strip()
    if not url:
        print(f"  [跳过] {iid}：没配 live 地址")
        return False

    out = THUMBS / f"{iid}.png"
    print(f"  [抓取] {iid} <- {url}")

    ok, msg = run(["agent-browser", "set", "viewport", *VIEWPORT])
    if not ok:
        print(f"     viewport 设置失败：{msg[:120]}")

    ok, msg = run(["agent-browser", "open", url])
    if not ok:
        print(f"     [失败] 打不开：{msg[:160]}")
        return False

    # 让首屏跑一会儿：字体、图片、入场动画
    try:
        import time
        time.sleep(SETTLE_SECONDS)
    except Exception:
        pass

    ok, msg = run(["agent-browser", "screenshot", "--full=false",
                   str(out.resolve())])
    if not ok:
        # 有些版本不接受 --full=false，退回不带参数
        ok, msg = run(["agent-browser", "screenshot", str(out.resolve())])
    if not ok or not out.exists():
        print(f"     [失败] 截图：{msg[:160]}")
        return False

    size = out.stat().st_size
    if size < 8_000:
        print(f"     [警告] 图只有 {size}B，可能是空白页（懒加载/白屏站）")
    print(f"     [完成] {out.relative_to(ROOT)}  {size // 1024}KB")
    return True


def main() -> None:
    payload = json.loads(DATA.read_text("utf-8"))
    items = payload["items"]
    only = set(sys.argv[1:])
    if only:
        items = [i for i in items if i["id"] in only]
        if not items:
            raise SystemExit(f"没找到这些 id：{', '.join(only)}")

    THUMBS.mkdir(parents=True, exist_ok=True)

    print(f"开始抓 {len(items)} 个项目的缩略图")
    done, failed = [], []
    for it in items:
        (done if thumb_one(it) else failed).append(it["id"])

    print()
    print(f"成功 {len(done)} / 失败 {len(failed)}")
    if failed:
        print("失败：", ", ".join(failed))
    print()
    print("下一步：把 items.json 里对应项目的 thumb 填成 thumbs/<id>.png")
    print("然后跑 python build.py")


if __name__ == "__main__":
    main()
