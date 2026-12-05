import sys, json, random
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
cov = json.load(open('data/covers.json', encoding='utf-8'))
arts = {a['slug']: a for a in json.load(open('data/articles.json', encoding='utf-8'))}
keys = list(cov)
random.Random(3).shuffle(keys)
print('文章标题 -> 封面图标题（图库原名）')
for s in keys[:16]:
    print(f"  {arts[s]['title'][:30]:32s} | {(cov[s].get('title') or '(无题)')[:34]}")
