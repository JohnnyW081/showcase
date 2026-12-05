import sys, json
from collections import Counter
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, '.')
import fetch_covers as fc

pool = json.load(open('data/cover_pool.json', encoding='utf-8'))
arts = json.load(open('data/articles.json', encoding='utf-8'))
tm = json.load(open('data/tagmap.json', encoding='utf-8'))['by_article']

wm = [r for r in pool if 'upload.wikimedia.org' in r['url']]
by_q = Counter(r['query'] for r in wm)
print('Wikimedia 可用数（按查询）：')
for q, n in by_q.most_common():
    print(f'  {q:24s} {n}')

need = Counter()
for a in arts:
    for q in fc.pick_queries(a, tm):
        need[q] += 1
        break
print('\n各查询文章需求量 vs Wikimedia 可用：')
for q, n in need.most_common():
    have = by_q.get(q, 0)
    mark = "" if have >= n else "  <-- 不足，会溢出"
    print(f'  {q:24s} 需{n:3d} 有{have:3d}{mark}')
