import sys, json, random
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from PIL import Image
from pathlib import Path

cov = json.load(open('data/covers.json', encoding='utf-8'))
items = list(cov.items())
random.Random(7).shuffle(items)
items = items[:24]
COLS, ROWS, W = 6, 4, 260
H = int(W * 3 / 4)
sheet = Image.new('RGB', (COLS * W, ROWS * H), 'white')
for i, (slug, c) in enumerate(items):
    im = Image.open(Path('dist') / c['file']).convert('RGB')
    im = im.resize((W, H), Image.LANCZOS)
    sheet.paste(im, ((i % COLS) * W, (i // COLS) * H))
sheet.save('_mt.png')
print('已生成 _mt.png', sheet.size)
print('样例配额:', len(cov), '张')
from collections import Counter
print(Counter(c.get('query','?') for c in cov.values()).most_common(10))
