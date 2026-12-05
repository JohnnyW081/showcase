import sys, json, hashlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from PIL import Image
from pathlib import Path
cov = json.load(open('data/covers.json', encoding='utf-8'))
def h(p, n):
    with Image.open(p) as im:
        return hashlib.md5(im.convert('RGB').resize((n,n)).tobytes()).hexdigest()
for n in (16, 32, 64):
    seen, dups = {}, 0
    for s, v in cov.items():
        k = h(Path('dist')/v['file'], n)
        if k in seen: dups += 1
        else: seen[k] = s
    print(f'  {n}x{n} 哈希重复: {dups}')
