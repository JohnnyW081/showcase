import sys, re
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
for f, expect in [('dist/a/1.html', '../covers/'),
                  ('dist/a/g/b/1.html', '../../../covers/'),
                  (None, None)]:
    if f is None:
        import glob
        tp = glob.glob('dist/t/*/index.html')[0]
        f, expect = tp, '../../covers/'
    t = Path(f).read_text('utf-8')
    m = re.search(r'<img src="([^"]*covers/[^"]*)"', t)
    src = m.group(1) if m else '无'
    ok = src.startswith(expect)
    print(f"{f:26s} {src[:46]:48s} {'OK' if ok else '✗ 期望 ' + expect}")
    # 实际文件存在？
    from urllib.parse import unquote
    p = (Path(f).parent / src).resolve()
    print(f"  文件存在: {p.exists()}")
