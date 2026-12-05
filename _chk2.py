import sys, json, hashlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from PIL import Image
from pathlib import Path
cov = json.load(open('data/covers.json', encoding='utf-8'))
# 同一 file 被多篇引用？
from collections import Counter
c = Counter(v['file'] for v in cov.values())
dup_file = [(f, n) for f, n in c.items() if n > 1]
print('同一文件被多用:', len(dup_file))
for f, n in dup_file[:5]:
    print('  ', f, n, [s for s,v in cov.items() if v['file']==f][:3])
# 像素重复
ph = {}
for s, v in cov.items():
    with Image.open(Path('dist')/v['file']) as im:
        h = hashlib.md5(im.convert('RGB').resize((16,16)).tobytes()).hexdigest()
    ph.setdefault(h, []).append((s, v['file']))
dups = {h:v for h,v in ph.items() if len(v)>1}
print('像素重复组:', len(dups))
for h, v in list(dups.items())[:3]:
    for s, f in v:
        print('   ', f, s[:30])
