import sys, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
cov = json.load(open('data/covers.json', encoding='utf-8'))
arts = json.load(open('data/articles.json', encoding='utf-8'))
miss = [a for a in arts if a['slug'] not in cov]
print(f'缺 {len(miss)} 篇')
pool = json.load(open('data/cover_pool.json', encoding='utf-8'))
dead = set(json.load(open('data/cover_dead.json', encoding='utf-8')))
print(f'死链 {len(dead)}，活池 {len([r for r in pool if r["id"] not in dead])}')
sys.path.insert(0, '.')
import fetch_covers as fc
tm = json.load(open('data/tagmap.json', encoding='utf-8'))['by_article']
for a in miss:
    print(' ', a['slug'], '->', fc.pick_queries(a, tm)[:3])
