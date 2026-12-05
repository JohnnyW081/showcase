import sys, json, hashlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from PIL import Image, ImageStat
from pathlib import Path

cov = json.load(open('data/covers.json', encoding='utf-8'))
sizes, pixhash, problems = [], {}, []

for slug, c in cov.items():
    f = Path('dist') / c['file']
    im = Image.open(f).convert('RGB')
    sizes.append((im.width, im.height, f.stat().st_size))
    # 像素哈希查重
    h = hashlib.md5(im.resize((16, 16)).tobytes()).hexdigest()
    pixhash.setdefault(h, []).append(slug)
    # 空白/纯色检测：标准差过低说明没内容
    st = ImageStat.Stat(im.convert('L'))
    if st.stddev[0] < 8:
        problems.append((slug, f'近乎纯色 std={st.stddev[0]:.1f}'))

ws = [s[0] for s in sizes]; hs = [s[1] for s in sizes]
ks = [s[2] // 1024 for s in sizes]
print(f"共 {len(cov)} 张")
print(f"  尺寸 {min(ws)}x{min(hs)} ~ {max(ws)}x{max(hs)}")
print(f"  体积 {min(ks)}KB ~ {max(ks)}KB，平均 {sum(ks)//len(ks)}KB")
dups = {h: v for h, v in pixhash.items() if len(v) > 1}
print(f"  重复图 {len(dups)} 组")
for h, v in list(dups.items())[:5]:
    print("   ", v[:3])
print(f"  纯色/空白 {len(problems)} 张")
for p in problems[:5]: print("   ", p)
