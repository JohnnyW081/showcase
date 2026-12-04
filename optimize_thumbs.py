#!/usr/bin/env python3
"""把 data/thumbs/ 的原图压成站点用的小图。

卡片里图标位只有 64px，详情页 84px，2x 屏最多需要 ~360px 宽。
原图 2400px 宽、动辄 1MB，直接放进去纯属浪费流量。

产出：dist/thumbs/<id>.webp（360px 宽、中心裁剪 16:9、质量 82）
     同时保留 <id>.png 作为不支持 webp 时的兜底。

在 build.py 里自动调用；也可单独跑：python optimize_thumbs.py
"""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).parent
SRC = ROOT / "data" / "thumbs"
OUT = ROOT / "dist" / "thumbs"

TARGET_W = 720
RATIO = (4, 3)  # 与 .ico 的视觉比例接近，中心裁剪
QUALITY = 88


def optimize() -> int:
    try:
        from PIL import Image
    except ImportError:
        print("[WARN] 没装 Pillow，跳过压缩（pip install Pillow）")
        return 0

    if not SRC.is_dir():
        return 0

    OUT.mkdir(parents=True, exist_ok=True)
    made = 0
    for src in sorted(SRC.glob("*.png")):
        try:
            im = Image.open(src).convert("RGB")
        except Exception as exc:
            print(f"  [跳过] {src.name}: {exc}")
            continue

        # 中心裁剪到目标比例
        w, h = im.size
        want = RATIO[0] / RATIO[1]
        if w / h > want:
            new_w = int(h * want)
            im = im.crop(((w - new_w) // 2, 0, (w - new_w) // 2 + new_w, h))
        elif w / h < want:
            new_h = int(w / want)
            im = im.crop((0, (h - new_h) // 2, w, (h - new_h) // 2 + new_h))

        if im.width > TARGET_W:
            im = im.resize((TARGET_W, int(TARGET_W / want)), Image.LANCZOS)

        dst = OUT / f"{src.stem}.webp"
        im.save(dst, "WEBP", quality=QUALITY, method=6)
        before = src.stat().st_size // 1024
        after = dst.stat().st_size // 1024
        print(f"  {src.name}: {before}KB -> {after}KB (webp)")
        made += 1
    return made


if __name__ == "__main__":
    n = optimize()
    print(f"完成 {n} 张")
