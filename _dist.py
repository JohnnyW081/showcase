import json, sys
from collections import Counter
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
arts = json.load(open('data/articles.json', encoding='utf-8'))
tm = json.load(open('data/tagmap.json', encoding='utf-8'))['by_article']

# 拟定的安全映射
TAG_QUERY = [
    (("灰丝袜","黑丝袜","红丝袜","丝袜","丝袜穿搭"), "textile"),
    (("裤袜","加绒丝袜","透视丝袜","设计师丝袜"), "textile"),
    (("白袜","菱格袜"), "socks"),
    (("袜套短靴","长靴","过膝靴"), "boots"),
    (("小猫跟","粗跟","高跟鞋"), "heels"),
    (("玛丽珍鞋","乐福鞋"), "flats"),
    (("婚礼穿搭",), "wedding"),
    (("职场穿搭","通勤穿搭"), "office"),
    (("穿搭技巧",), "shoes"),
    (("复古穿搭","Y2K","老钱风"), "vintage"),
]
qcount = Counter()
for a in arts:
    tags = set(tm.get(a['slug'], [])) | set(a.get('tags', []))
    hit = "default"
    for keys, q in TAG_QUERY:
        if tags & set(keys):
            hit = q; break
    qcount[hit] += 1
for k, v in qcount.most_common():
    print(f"  {k:10s} {v:3d} 篇")
print("  合计", sum(qcount.values()))
