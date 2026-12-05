import sys, re
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
t = Path('dist/a/1.html').read_text('utf-8')
cards = re.findall(r'<a class="acard".*?</a>', t, re.S)
print(f'第1页卡片 {len(cards)} 个')
c = cards[0]
print('含封面图:', 'acard-cv' in c and '<img' in c)
m = re.search(r'<img[^>]*>', c)
print('  img:', m.group(0) if m else '无')
print('含日期:', bool(re.search(r'acard-dt">\d{4}年', c)))
print()
# 详情页
import json
cov = json.load(open('data/covers.json', encoding='utf-8'))
slug = list(cov)[0]
f = Path('dist/a') / f'{slug}.html'
d = f.read_text('utf-8')
print('详情页:', slug[:24])
print('  封面 figure:', 'post-cv' in d)
print('  署名:', bool(re.search(r'figcaption>图：', d)))
m = re.search(r'<figure class="post-cv">.*?</figure>', d, re.S)
print('  片段:', m.group(0)[:230] if m else '无')
print('  og:image:', bool(re.search(r'og:image" content="[^"]*covers/', d)))
print('  日期:', bool(re.search(r'post-date">\d{4}年', d)))
