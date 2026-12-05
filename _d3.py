import sys, json, random
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, '.')
import fetch_covers as fc

pool = json.load(open('data/cover_pool.json', encoding='utf-8'))
dead = set(json.load(open('data/cover_dead.json', encoding='utf-8')))
live = [r for r in pool if r['id'] not in dead]
by_q = {}
for r in live:
    by_q.setdefault(r['query'], []).append(r)
for v in by_q.values():
    random.Random(42).shuffle(v)

for q in ('shoe store interior', 'block heel shoes'):
    print(f'--- {q} 前5个候选 ---')
    for r in by_q.get(q, [])[:5]:
        raw = fc.download_image(r)
        print(f"   {len(raw) if raw else 0:8d}B  {r['url'][:70]}")
