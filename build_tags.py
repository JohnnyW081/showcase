"""从 JAI 时尚话题标签库抽取标签词表，给 214 篇文章打标签。

标签库是「运营手册」，里面混着策略、合规红线、A/B 实测方法——那些不能进公开网页。
只取第 3~6 章的**词表**：标签名 + 层级 + 适用分组。

产出 data/tagmap.json：
  {
    "tags": { "灰丝袜": {"level":"C", "note":"..."} , ... },
    "by_article": { "<slug>": ["穿搭","丝袜穿搭","灰丝袜"] }
  }
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).parent
SRC = Path("D:/Agent/Cherry Studio内容工厂/output/JAI时尚话题标签库_2026-11-30.md")
OUT = ROOT / "data" / "tagmap.json"
ARTICLES = ROOT / "data" / "articles.json"

# 层级 -> 该层最多带几个。按标签库「1+2+1」配比：
# 1 个 S 泛流量 + 1~2 个 B 垂类 + 0~1 个 C 时效 + 0~1 个 A 场景
LEVEL_QUOTA = {"S": 1, "B": 2, "C": 1, "A": 1}
MIN_TAGS, MAX_TAGS = 3, 5

# 标签库里的「卷」对应我们的分组代码
GROUP_ALIAS = {
    "a": "A", "b": "B", "c": "C", "d": "D", "e": "E", "f": "F",
}

# 标签库第 3~6 章逐节抄下来的词表（章节号 -> 层级）
# 之所以硬编码而不是正则解析 markdown 表格：原文件表头和内容混着说明性文字，
# 联表正则很容易把「热度依据」列的半句话吃进标签名里。
S_TAGS = ["穿搭", "时尚", "变美", "穿搭技巧", "好物推荐", "穿搭日记"]
A_TAGS = ["通勤穿搭", "职场穿搭", "秋冬穿搭", "显瘦穿搭",
          "平价好物", "婚礼穿搭", "约会穿搭", "旅行穿搭"]
B_CORE = ["丝袜穿搭", "高跟鞋"]
B_SUB = ["丝袜", "黑丝袜", "灰丝袜", "裤袜", "显瘦", "乐福鞋", "玛丽珍鞋",
         "小猫跟", "粗跟", "长靴", "过膝靴", "袜套短靴", "菱格袜", "白袜",
         "袜子穿搭"]
C_TAGS = ["灰丝袜", "老钱风", "复古穿搭", "Y2K", "红丝袜", "加绒丝袜",
          "设计师丝袜", "透视丝袜", "袜靴", "紫色鞋"]

LEVEL_OF: dict[str, str] = {}
for t in S_TAGS:
    LEVEL_OF[t] = "S"
for t in A_TAGS:
    LEVEL_OF[t] = "A"
for t in B_CORE + B_SUB:
    LEVEL_OF.setdefault(t, "B")
for t in C_TAGS:
    # 灰丝袜同时是 B 级细类和 C 级时效词，按时效词算（窗口期热度更高）
    LEVEL_OF[t] = "C"

# 分组 -> 默认标签组合（第 6 章映射表）
GROUP_DEFAULT = {
    "a": ["穿搭", "丝袜穿搭", "时尚"],
    "b": ["穿搭", "高跟鞋"],
    "c": ["穿搭技巧", "丝袜", "好物推荐"],
    "d": ["穿搭", "丝袜穿搭"],
    "e": ["穿搭", "秋冬穿搭"],
    "f": ["穿搭"],
}

# 具体标签的触发词。命中标题才算，避免误伤。
# 每条 (标签, [关键词...])，关键词用标题里真实出现的写法。
TRIGGERS: list[tuple[str, list[str]]] = [
    ("灰丝袜", ["灰丝", "灰色丝袜", "灰色褲襪", "灰褲襪"]),
    ("黑丝袜", ["黑丝", "黑色丝袜"]),
    ("红丝袜", ["红丝", "红色丝袜"]),
    ("白袜", ["白袜", "白色袜"]),
    ("菱格袜", ["菱格"]),
    ("袜套短靴", ["袜套", "襪套"]),
    ("加绒丝袜", ["加绒", "保暖", "绒"]),
    ("透视丝袜", ["透视", "透光", "sheer", "薄透"]),
    ("设计师丝袜", ["设计师", "奢侈", "高定"]),
    ("裤袜", ["裤袜", "褲襪", "タイツ"]),
    ("小猫跟", ["小猫跟", "小貓跟", "kitten"]),
    ("玛丽珍鞋", ["玛丽珍", "瑪莉珍", "mary jane"]),
    ("乐福鞋", ["乐福", "樂福", "loafer"]),
    ("过膝靴", ["过膝", "過膝"]),
    ("长靴", ["长靴", "黑靴", "靴"]),
    ("袜靴", ["袜靴", "襪靴"]),
    ("粗跟", ["粗跟"]),
    ("紫色鞋", ["紫色", "lila"]),
    ("老钱风", ["老钱", "old money", "马术"]),
    ("复古穿搭", ["复古", "复刻", "80年代", "90年代", "2010"]),
    ("Y2K", ["y2k", "千禧"]),
    ("通勤穿搭", ["通勤", "地铁", "办公室"]),
    ("职场穿搭", ["职场", "着装规范", "上班"]),
    ("秋冬穿搭", ["秋冬", "冬季", "冬天", "季节"]),
    ("显瘦穿搭", ["显瘦", "显腿细", "显高", "不显矮"]),
    ("平价好物", ["平价", "便宜", "省钱", "性价比", "学生"]),
    ("婚礼穿搭", ["婚礼", "新娘", "宾客"]),
    ("约会穿搭", ["约会", "派对", "晚宴"]),
    ("旅行穿搭", ["旅行", "出差", "徒步"]),
    ("好物推荐", ["推荐", "清单", "实测", "测评", "避坑"]),
    ("穿搭技巧", ["技巧", "公式", "怎么", "如何", "为什么", "指南", "方法"]),
    ("高跟鞋", ["高跟鞋", "高跟"]),
    ("丝袜穿搭", ["丝袜", "丝襪", "tights"]),
    ("丝袜", ["丝袜", "丝襪"]),
    ("变美", ["变美", "腿精", "美腿"]),
    ("时尚", ["趋势", "潮流", "秀场", "2026", "2027"]),
]


# 分组默认标签是「兜底」，但分组里混着不同题材的文章——
# B 卷（鞋与脚）就有 AI 技术、内容营销、电商运营等，硬打「高跟鞋」是错的。
# 标题命中这些词说明讲的是工具/商业/技术，不是穿鞋本身。
NOT_APPAREL = ["AI", "算法", "数据", "营销", "电商", "供应链", "渠道",
               "品牌", "市场", "定价", "商业", "运营", "模特", "摄影",
               "产品图", "肖像权", "版权", "标识", "规则", "成本"]
APPAREL = ["丝袜", "丝襪", "高跟鞋", "鞋", "袜", "襪", "裤", "靴",
           "穿搭", "搭配", "造型", "裙子", "外套"]


def is_apparel(title: str) -> bool:
    """标题更像「穿衣搭配」还是「工具/商业/技术」。"""
    low = title.lower()
    n_off = sum(1 for k in NOT_APPAREL if k.lower() in low)
    n_on = sum(1 for k in APPAREL if k in title)
    return n_on >= n_off


def pick(tags: list[str]) -> list[str]:
    """按 1+2+1 配比裁剪，保持原顺序。"""
    out: list[str] = []
    used = {"S": 0, "A": 0, "B": 0, "C": 0}
    for t in tags:
        lv = LEVEL_OF.get(t)
        if not lv:
            continue
        quota = LEVEL_QUOTA[lv]
        if quota == 1 and used[lv] >= 1:
            continue
        if used[lv] >= quota:
            continue
        used[lv] += 1
        out.append(t)
    # 不足 3 个时放宽配额补足，否则 2 个标签撑不起聚合页
    if len(out) < MIN_TAGS:
        for t in tags:
            if len(out) >= MIN_TAGS:
                break
            if t not in out and t in LEVEL_OF:
                out.append(t)
    return out[:MAX_TAGS]


def tags_for(article: dict) -> list[str]:
    """给单篇文章算标签。new_article.py 直接调这个。"""
    title = article["title"]
    cand: list[str] = []

    # 1. 分组默认组合打底；非穿搭题材不套用服饰类默认标签
    base = list(GROUP_DEFAULT.get(article["group"], ["穿搭"]))
    if not is_apparel(title):
        # 讲工具/商业的文章，「穿搭」这个大词跟正文关系太弱，
        # 换成「时尚」这个更宽的口径，避免被判不相关标签
        base = [t for t in base if t in ("时尚", "穿搭技巧")]
        if "时尚" not in base:
            base.insert(0, "时尚")
    cand += base

    # 2. 标题命中具体标签
    low = title.lower()
    hits: list[str] = []
    for tag, kws in TRIGGERS:
        if tag in cand:
            continue
        if any(k.lower() in low for k in kws):
            hits.append(tag)
    # 命中词多的（更贴合标题的）排前面
    hits.sort(key=lambda x: -sum(1 for k in dict(TRIGGERS)[x]
                                 if k.lower() in low))
    cand += hits

    # 3. 原有提取标签里的词若属标签库，也带上
    for t in article.get("tags", []):
        if t in LEVEL_OF and t not in cand:
            cand.append(t)

    chosen = pick(cand)
    if not chosen:
        chosen = ["穿搭"]
    return chosen


def write_map(by_article: dict[str, list[str]]) -> None:
    """按 by_article 重算每个标签的篇数并落盘。new_article.py 也走这里。"""
    tags_meta = {t: {"level": lv, "count": 0} for t, lv in LEVEL_OF.items()}
    for lst in by_article.values():
        for t in lst:
            if t in tags_meta:
                tags_meta[t]["count"] += 1
            else:
                tags_meta[t] = {"level": "", "count": 1}
    OUT.write_text(json.dumps(
        {"tags": tags_meta, "by_article": by_article},
        ensure_ascii=False, indent=1), "utf-8")


def load_map() -> dict[str, list[str]]:
    if OUT.exists():
        return json.loads(OUT.read_text("utf-8"))["by_article"]
    return {}


def main() -> None:
    arts = json.loads(ARTICLES.read_text("utf-8"))
    by_article: dict[str, list[str]] = {}
    hit_stat: dict[str, int] = {t: 0 for t in LEVEL_OF}

    for a in arts:
        chosen = tags_for(a)
        by_article[a["slug"]] = chosen
        for t in chosen:
            hit_stat[t] = hit_stat.get(t, 0) + 1

    # 每个标签的记录
    tags_meta = {}
    for t, lv in LEVEL_OF.items():
        n = hit_stat.get(t, 0)
        tags_meta[t] = {"level": lv, "count": n}

    write_map(by_article)

    print(f"[OK] 标签库 -> {OUT}")
    print(f"     标签 {len(LEVEL_OF)} 个，文章 {len(by_article)} 篇")
    dist = {}
    for t, v in tags_meta.items():
        if v["count"]:
            dist.setdefault(v["level"], []).append((t, v["count"]))
    for lv in ("S", "A", "B", "C"):
        if lv in dist:
            lst = sorted(dist[lv], key=lambda x: -x[1])
            print(f"     {lv} 级 {len(lst)} 个："
                  + "、".join(f"{t}({n})" for t, n in lst[:8]))
    zero = [t for t, v in tags_meta.items() if not v["count"]]
    if zero:
        print(f"     未命中：{'、'.join(zero)}")
    avg = sum(len(v) for v in by_article.values()) / len(by_article)
    print(f"     平均每篇 {avg:.1f} 个标签")


if __name__ == "__main__":
    main()
