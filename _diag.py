import sys, json, hashlib
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, '.')
import fetch_covers as fc

cov = json.load(open('data/covers.json', encoding='utf-8'))
pool = json.load(open('data/cover_pool.json', encoding='utf-8'))
arts = json.load(open('data/articles.json', encoding='utf-8'))
tm = json.load(open('data/tagmap.json', encoding='utf-8'))['by_article']

# 重算分配找出缺哪些
import random
by_q = {}
for r in pool:
    by_q.setdefault(r['query'], []).append(r)
for v in by_q.values():
    random.Random(42).shuffle(v)
used, assign = set(), {}
for a in arts:
    pic = None
    for q in fc.pick_queries(a, tm):
        c = [r for r in by_q.get(q, []) if r['id'] not in used]
        if c:
            pic = c[0]; break
    if pic is None:
        c = [r for r in pool if r['id'] not in used]
        if not c: continue
        pic = c[0]
    used.add(pic['id']); assign[a['slug']] = pic

missing = [(s, p) for s, p in assign.items() if s not in cov]
print(f'缺封面 {len(missing)} 篇')
from collections import Counter
print(Counter('wikimedia' if 'wikimedia' in p['url'] else
              ('flickr' if 'flickr' in p['url'] else 'other')
              for _, p in missing))
for s, p in missing[:5]:
    print(' ', s[:22], '|', p['query'], '|', p['url'][:60])
