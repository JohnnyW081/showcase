import sys, json, hashlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from PIL import Image
from pathlib import Path

cov = json.load(open('data/covers.json', encoding='utf-8'))
seen, drop = {}, []
for slug, c in cov.items():
    f = Path('dist') / c['file']
    with Image.open(f) as im:
        h = hashlib.md5(im.convert('RGB').resize((16,16)).tobytes()).hexdigest()
    if h in seen:
        drop.append(slug)
    else:
        seen[h] = slug
print(f'重复 {len(drop)} 篇，删除以便重新分配')
for s in drop:
    f = Path('dist') / cov[s]['file']
    f.unlink(missing_ok=True)
    cov.pop(s)
json.dump(cov, open('data/covers.json','w',encoding='utf-8'), ensure_ascii=False, indent=1)
print('剩余', len(cov))
