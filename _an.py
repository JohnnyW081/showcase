import sys, json, random
from collections import Counter
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, '.')
import fetch_covers as fc

pool = json.load(open('data/cover_pool.json', encoding='utf-8'))
arts = json.load(open('data/articles.json', encoding='utf-8'))
tm = json.load(open('data/tagmap.json', encoding='utf-8'))['by_article']

by_q = {}
for r in pool:
    by_q.setdefault(r['query'], []).append(r)
for v in by_q.values():
    random.Random(42).shuffle(v)

used, assign, miss = set(), {}, []
for a in arts:
    pic = None
    for q in fc.pick_queries(a, tm):
        c = [r for r in by_q.get(q, []) if r['id'] not in used]
        if c:
            pic = c[0]; break
    if pic is None:
        miss.append(a['slug']); continue
    used.add(pic['id'])
    assign[a['slug']] = pic

print(f"分配 {len(assign)}/{len(arts)}，用图 {len(used)} 张，未分配 {len(miss)}")
print("\n实际用到的查询分布：")
for q, n in Counter(p['query'] for p in assign.values()).most_common():
    avail = len(by_q.get(q, []))
    flag = "  <-- 池子耗尽，部分溢出到别的查询" if n >= avail else ""
    print(f"  {q:24s} 用{n:3d} / 池{avail:3d}{flag}")
