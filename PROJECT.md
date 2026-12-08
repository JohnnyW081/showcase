# PROJECT.md — Johnny 的实验室 项目交接文档

> **给接手的 AI / 开发者看的第一份文件。**
> 本项目由前一任 agent 从零搭建并上线，本文件记录它的真实结构、决策理由和踩过的坑。
> 最后更新：2026-12-05

---

## 0. 一分钟了解

这是一个**静态作品橱窗站**：把 `D:/Agent` 下做出来的小游戏、小工具、创作项目，加上 214 篇
丝袜/高跟鞋主题文章，分门别类展示在网上。

- **线上地址**：https://showcase-art.279293606.workers.dev
- **托管**：Cloudflare Workers（静态资源模式）
- **技术栈**：纯 Python 标准库 + 原生 HTML/CSS/JS。**零运行时依赖、无框架、无 npm 包**
- **构建产物**：`dist/`，共 244 个页面
- **语言**：站点全中文

**一句话原则**：所有数据在 `data/*.json`，所有页面由 `build.py` 生成。
**永远不要手改 `dist/`，改了下次构建就没了。**

---

## 1. 目录结构

```
D:/Agent/showcase/
├── PROJECT.md              ← 本文件（手写，不会被构建覆盖）
├── README.md               ← ⚠️ 由 build.py 的 write_readme() 生成，手改会被覆盖
│
├── data/
│   ├── items.json          ← 5 个项目 + 站点配置（手写数据源）
│   ├── i18n/en.json        ← ⭐ 英文站全部文案（改英文只改这里）
│   ├── articles.json       ← 214 篇文章索引（由 extract_articles.py 生成）
│   ├── tagmap.json         ← 标签映射（由 build_tags.py 生成）
│   ├── covers.json         ← 文章封面映射 + 署名（由 fetch_covers.py 生成）
│   ├── covers/*.webp       ← 214 张封面，约 12MB，纳入 git
│   ├── cover_pool.json     ← 候选图元数据缓存（免重复请求图库）
│   ├── cover_dead.json     ← 死链黑名单（Openverse 索引里的失效图）
│   ├── article_bodies/     ← 214 个正文 html（由 extract_articles.py 生成）
│   └── thumbs/*.png        ← 5 张截图原图，约 2.3MB，已纳入 git
│
├── build.py            ← 主构建器：读数据 → 生成 dist/
├── build_en.py         ← ⭐ 英文站渲染（/en/ + hreflang）
├── verify.py           ← ⭐ 构建后验收：hreflang 对称 / 无漏翻 / 全站 200
├── extract_articles.py      ← 从 Cherry Studio archive 抽取文章
├── build_tags.py            ← 标签库解析 + 给文章打标签
├── new_article.py           ← ⭐ 加新文章一键脚本（支持 .html/.md）
├── fetch_covers.py          ← 抓封面图（CC 授权图库）+ 裁剪 + 署名
├── optimize_thumbs.py       ← 截图压缩成 webp
├── thumbs.py                ← agent-browser 自动截图
├── serve.py                 ← 本地预览（支持无后缀 URL）
│
├── wrangler.jsonc           ← Cloudflare Workers 部署配置
├── netlify.toml             ← 由构建生成（历史遗留，当前不用）
├── .gitignore
└── dist/                    ← 构建产物，不入 git
```

---

## 2. 常用命令

```bash
cd D:/Agent/showcase

# 加一篇新文章（最常用）
python new_article.py 新稿.md b            # 自动拷贝→解析→打标签→构建→部署
python new_article.py 新稿.html e --tags 灰丝袜,秋冬穿搭
python new_article.py 新稿.html c --dry-run  # 只看计划不落盘
python new_article.py 新稿.html c --no-deploy # 只构建不上传

# 全量重建（改了 items.json 或样式后）
python build.py

# 文章源稿有增删后，全量重抽（会覆盖 articles.json，见 §7 警告）
python extract_articles.py
python build_tags.py

# ⭐ 构建后验收（启动 serve.py 8123 之后跑，能查 hreflang 与漏翻）
python verify.py
python verify.py --offline    # 没起本地服务器时只查静态部分

# 本地预览（必须用 serve.py，不要用 python -m http.server）
python serve.py 8123

# 部署
export CLOUDFLARE_ACCOUNT_ID=6908eec897b9140c329fabc150951a6d
npx wrangler deploy

# 截图（agent-browser）
python thumbs.py && python optimize_thumbs.py
```

---

## 3. 数据模型

### 3.1 `data/items.json`

```jsonc
{
  "site": {
    "name": "Johnny 的实验室",
    "tagline": "做出来的东西，都在这里",
    "baseUrl": "https://showcase-art.279293606.workers.dev",
    "categories": [
      { "id": "game",   "name": "小游戏",   "layout": "grid", "desc": "能玩的那种" },
      { "id": "tool",   "name": "小工具",   "layout": "list", "desc": "解决问题的东西" },
      { "id": "create", "name": "创作",     "layout": "list", "desc": "写给 AI 的、写给人的" },
      { "id": "write",  "name": "文章创作", "layout": "list", "desc": "鞋履与穿搭的观察记录" }
    ]
  },
  "items": [ /* 5 个项目 */ ]
}
```

**item 字段**：

| 字段 | 必填 | 说明 |
|---|---|---|
| `id` | ✅ | 只允许字母数字 `-_`，用作文件名 |
| `title` | ✅ | 项目名 |
| `category` | ✅ | 必须是 `site.categories` 里的 id |
| `type` | ✅ | `embed` 走 iframe，`external` 走跳转 |
| `status` | ✅ | `done` / `wip`（后者显示黄标） |
| `date` | ✅ | `YYYY-MM-DD` |
| `desc` | ✅ | 一句话简介，用于卡片和 meta description |
| `detail` | | 详情正文，`\n` 换行 |
| `tags` | ✅ | 字符串数组 |
| `accent` | | 卡片主色 |
| `thumb` | | `thumbs/x.png`；`null` 用分类图形占位 |
| `live` | ⭐ | **线上可访问地址，主按钮去这里** |
| `entry` | | `{kind, label, src}`。`src` 为 `#` 时忽略 |
| `repo` | | GitHub 地址，只用于「看源码」按钮 |

**⚠️ 主按钮去处的优先级（踩过坑，见 §8）**：
`entry.src`（有效时） > `live`。`repo` 只给「看源码」，两者不能混用。

### 3.2 `data/articles.json`

由 `extract_articles.py` 生成，**不要手改**（会被覆盖）。

```jsonc
[{
  "slug": "丝袜工艺-无缝编织的普及进度",   // 中文 slug，URL 里百分号编码
  "title": "2027 丝袜工艺：无缝编织的普及进度",
  "group": "a",                          // a/b/c/d/e/f
  "tags": ["2027趋势", "无缝编织"],        // 源稿里的 #标签行
  "desc": "…",                            // 首段够长的文字，截 110 字
  "paras": 18,
  "chars": 1735
}]
```

正文单独存 `data/article_bodies/<slug>.html`，避免 json 膨胀到几 MB。

### 3.3 `data/tagmap.json`

由 `build_tags.py` 生成。

```jsonc
{
  "tags": { "灰丝袜": { "level": "C", "count": 6 }, ... },
  "by_article": { "<slug>": ["穿搭", "秋冬穿搭", "灰丝袜"] }
}
```

---

## 4. 页面生成逻辑（`build.py`）

### 路由表

| 路径 | 生成函数 | 说明 |
|---|---|---|
| `/` | `build_index` | 首页：搜索框 + 分类 chip + 平铺项目卡 |
| `/c/{cat}` | `build_category` | 分类页（`write` 除外） |
| `/p/{id}` | `build_detail` | 项目详情 |
| `/a/` = `/a/1` | `build_articles` | 文章列表，每页 30 篇 |
| `/a/{n}` | `build_articles` | 第 n 页 |
| `/a/g/{g}/` | `build_articles(group=…)` | 分组内列表 |
| `/a/{slug}` | `build_article` | 文章详情 |
| `/t/{tag}/` | `build_tag` | 标签聚合页（篇数 ≥5 才建） |
| `/sitemap.xml` `/robots.txt` | main() 内联 | 255 条 URL |

### 关键设计：无后缀 URL

**所有内链不带 `.html`**，如 `p/fish` 而非 `p/fish.html`。

原因：Cloudflare Workers 对 `/p/fish.html` 会 307 跳到 `/p/fish`，一个链接两次往返。
直接生成无后缀就没这个跳转。

**代价**：本地预览不能用 `python -m http.server`（不支持无后缀）。
`serve.py` 重写了 `translate_path`，补 `.html` 映射，端口默认 8123。
目录请求按 `index.html` → `1.html` 顺序兜底。

**目录首页要显式写 `index.html`**：Cloudflare 不会把 `/a` 映射到 `/a/1.html`。
所以 `main()` 里把 `1.html` 复制一份成 `index.html`，否则 `/a` 404。

### `page()` 统一出 HTML

所有页面都走 `page(title, desc, body, base, path, image, keywords)`：

- `base`：回站点根的相对前缀（`""` / `"../"` / `"../../"` / `"../../../"`），**必须按输出目录深度算对**
- `path`：用于 canonical / og:url，**不带 `.html`**
- 内置 `check_output()` 构建后自检：断链、缺资源、缺 description

### 样式

`BASE_CSS` 是 build.py 里的一个大字符串（约 360 行），全部内联输出。
深浅色靠 `[data-theme="light|dark"]` 两套 CSS 变量。**默认浅色**。

**踩过的坑：`<html>` 标签硬编码 `data-theme`，且脚本原先跟随 `prefers-color-scheme`**，
导致深色系统用户首次访问看到深色。现在固定浅色，只有用户手动切才变深。

---

## 5. 文章体系

### 5.1 数据来源

原始文章在 `D:/Agent/Cherry Studio内容工厂/output/archive/`，六个子目录：

| 目录 | 分组码 | 篇数 |
|---|---|---|
| A_原爆款改写 | a | 34 |
| B_鞋与脚 | b | 56 |
| C_技术与选购 | c | 34 |
| D_场景与观念 | d | 49 |
| E_九国数据新增 | e | 40 |
| F_特稿 | f | 1 |

**源文件只读，不改。** 所有清洗在 `extract_articles.py` 里做。

### 5.2 抽取时的三项清洗

1. **删文末 AI 声明**：原文形如 `本文由 AI 辅助整理，关键参数经人工核验。`
   - ⚠️ 正则必须写成 `本文由\s*AI`，因为**中间有空格**。写成 `本文由AI` 匹配不到
2. **剥内联样式**：源稿有 `color:#333`、`#477DB6` 等硬编码色，深色主题下会瞎
3. **丢装饰符**：`✦ ✦ ✦` 分隔符、正文里重复的标题、`#标签` 行（标签转存 `tags` 字段）

### 5.3 排序

`articles.json` 按「分组顺序 → 组内标题」排序。**不是按日期**。
所以新文章不会自动排到最前，要排在分组内按标题的位置。

---

## 6. 标签体系（`build_tags.py`）

### 6.1 数据来源

`D:/Agent/Cherry Studio内容工厂/output/JAI时尚话题标签库_2026-11-30.md`

⚠️ **这是运营手册，不是内容**。里面第 1 章是策略、第 8 章是合规红线（含
`#最好的丝袜`、`#顶级高跟鞋` 这类**绝对化用词示例，绝对不能进公开 HTML**）。
脚本只取第 3–6 章的**词表**。

标签分四级：

| 级 | 含义 | 每篇配额 | 例子 |
|---|---|---|---|
| S | 泛流量大词 | 1 | 穿搭、时尚、穿搭技巧 |
| A | 场景/人群 | 1 | 通勤穿搭、婚礼穿搭、旅行穿搭 |
| B | 垂类精准 | 2 | 丝袜穿搭、高跟鞋、乐福鞋、小猫跟 |
| C | 时效热点 | 1 | 灰丝袜、老钱风、Y2K |

### 6.2 打标流程（`tags_for()`）

1. 分组默认组合打底（标签库第 6 章映射表）
2. 标题命中 `TRIGGERS` 关键词就加对应标签
3. 按 1+2+1 配比裁剪
4. 不足 3 个时放宽配额补足（2 个标签撑不起聚合页）

### 6.3 坑：B 组的 AI 文章

B 组（鞋与脚）56 篇里混着 AI 技术、内容营销、电商运营类文章，直接套 `高跟鞋` 是错的。
加了 `is_apparel()` 判断标题更像穿衣还是工具/商业，非服饰题材改用 `时尚` 打底。
改完 `高跟鞋` 从 65 降到 50。

如果以后加类似文章发现标签不对，先看这个函数。

### 6.4 全站视觉语言：分栏「实验记录本」

**2026-12 全站改版**。原来的样式被 Anthropic 官方 `frontend-design` 技能点名为
「AI 生成痕迹」5 条全中（同款圆角卡片、统一软阴影、`·` 中点串、`→` 箭头、无层级）。

现在统一为：**左侧固定栏（264px）+ 右侧内容区**。

| 项 | 值 |
|---|---|
| 纸色 | `#FBFAF7`（深色 `#16150F`） |
| 墨色 | `#1A1A18`（深色 `#EDEAE0`） |
| 分隔线 | `#D6D3CB` |
| 批注棕 | `#8A6D3B`（小节标题、当前项、悬停描边） |
| 钢笔蓝 | `#26547C`（链接） |
| 数字/日期 | `ui-monospace` 等宽 |
| 圆角 | **3~4px**（不再用 16~18px） |
| 阴影 | **全站取消** |
| 卡片 | 细边框 + 无阴影，悬停只变边框色 |

**实现方式（重要的架构决策）**：
没有重写 5 个页面的标记（风险太大），而是

1. `body.lab-body` 上**重映射基础令牌**（`--bg/--card/--text/--line/--shadow` 等）
   → 全站配色立刻统一，旧 class 不用改
2. `#lab` 作用域内对旧 class（`.card/.acard/.post/.chip/.btn/.pager/.neigh`）
   做**结构性覆盖**（圆角、阴影、边框、字重）
3. 所有页面统一包进 `lab_shell()`（`lab_index.py`）—— 左栏导航 + 当前项
   `aria-current` + 标签索引 + 主题切换

涉及文件：`lab_page.py`（两套 CSS）、`lab_index.py`（首页渲染 + `lab_shell()`）、`build.py`（5 处接入）。

**改样式时的坑**：
- 主题按钮的选择器要同时覆盖 `.hd-theme`（旧内页）和 `.lab-theme`（新外壳），
  否则点不动
- 首页筛选按钮没有 `.chip` 类，JS 必须用 `[data-cat]` 而不是 `.chip`
- `arrow`/`pill` 等旧装饰类已在 CSS 里弱化，不要再加回来

### 6.4.1 列表页布局

文章列表（`/a/`、`/a/g/<g>/`、`/t/<tag>/`）用**和首页同一套网格语言**：
`.alist{grid-template-columns:repeat(auto-fill,minmax(340px,1fr))}`，
卡片纵向（上图下文，封面 4:3）。

断点实测：1920→4 列、1440→3 列、1280→3 列、1024→2 列、768→2 列、390→1 列。

**改样式时注意**：这些页面和首页共用 `.grid`/`.alist` 的视觉节奏，
但选择器不同（首页 `.card` 是左图右文，文章 `.acard` 是上图下文），
别把两套规则混到一起。

### 6.5 标签页规则

- 路径 `/t/<标签>/`，**只建篇数 ≥ 5 的**（`TAG_PAGE_MIN`）
- 太薄的标签页既没 SEO 价值，又会被判重复内容
- sitemap 只收这批
- 文章底部「相关标签」只链到已建出来的页；不足 5 篇的渲染成**不可点的 `<span>`**，避免断链

---

### 6.6 封面图（`fetch_covers.py`）

### 图源：只用 CC 授权 / 公有领域

通过 [Openverse](https://openverse.org) API 抓取（聚合 Flickr、Wikimedia 等），
许可限定 `cc0,pdm,by,by-sa`，**可商用**。每张图的作者/许可/来源都写进
`data/covers.json`，页面上以"图：作者 · 许可 / 来源"标注。

### ⚠️ 最重要的一条：不要用 tights/pantyhose/stockings 这类查询

CC 图库里这些查询的结果**绝大多数是 crossdress / lingerie 标签的真人私照**
（实测：搜 `tights` 前 5 个结果全带 `crossdressing` 标签）。
既不适合公开展示，也涉及他人肖像权。

**丝袜类文章统一配织物/材质图**（textile texture / knit fabric / wool fabric 等），
鞋类文章配鞋产品图。映射表在 `RULES` 里。

### 抓取策略

不是「每篇搜一个词」（214 次请求太慢且撞限流），而是「按主题建图池再分配」：

1. 33 个主题查询 × 3 页 = 约 1370 张候选（**只取元数据，不下载**），缓存到 `cover_pool.json`
2. 过滤：尺寸 ≥600×450、比例 0.6~2.2、关键词黑名单（成人/暴力/无关）
3. 按标签亲密度给文章分配，同一张图不重复使用
4. 只下载真正用到的图，中心裁剪 4:3 → 720px → webp q84

### 图源实测（2026-12，别重复踩）

| 图源 | 情况 |
|---|---|
| `live.staticflickr.com` 原图 | **连续请求直接 429**，IP 级封禁，重试无效 |
| `api.openverse.org/v1/images/<id>/thumb/` | 可用，返回 600px 版本 ← Flickr 图走这个 |
| `upload.wikimedia.org` 原图 | 不限流，直接下载没问题的 ← Wikimedia 走这个 |
| `upload.wikimedia.org/thumb/.../800px-` | **400 错误**，只接受白名单尺寸，别自己拼 |

### 两个必须处理的坑

**① 死链**：Openverse 索引会过期，Wikimedia 上文件可能已删除（原图 404）。
脚本把失败图的 id 记进 `cover_dead.json`，下次自动跳过。**重跑同一命令即续传/自愈。**

**② 同图多副本**：不同 image id 可能指向同一张照片（同内容不同文件）。
用"像素哈希"去重（16×16 缩放到 md5），续传分支也要查重——
漏了续传那条会反复产生重复，这个 bug 修过一次。

### 命令

```bash
python fetch_covers.py            # 抓取+分配+下载（可反复跑，自动续传）
python fetch_covers.py --dry-run  # 只看候选质量
python fetch_covers.py --refetch  # 重新抓元数据池
python fetch_covers.py --limit 20 # 只处理前 20 篇
```

图片存 `data/covers/`，构建时 `build.py` 拷进 `dist/covers/` 并清理孤儿文件，
所以 `dist/` 永远能由源码重建。

## 6.7 多语言（英文站，2026-12 加）

### 为什么只有这些页面有英文

站点 95% 的体量是 214 篇中文文章（36 万字）。**没有全量翻译**，原因写在这里免得以后重犯：

- 机翻 36 万字一旦质量不行，整站会被判「规模化低质内容」，比不做多语言更伤 SEO
- 这 214 篇是中文选题驱动的（意大利版标题、九国数据），翻成英文后目标读者画像并不清楚

所以英文站只覆盖**真有英文文案的部分**：首页、3 个分类页、5 个项目详情、1 页文章归档说明。

| 路径 | 有无英文版 | 说明 |
|---|---|---|
| `/` | ✅ `/en/` | |
| `/c/{cat}` | ✅ `/en/c/{cat}` | `write` 分类除外（没有英文文章） |
| `/p/{id}` | ✅ `/en/p/{id}` | |
| `/a`（第 1 页） | ⚠️ 只有一页说明 `/en/a` | 不冒充翻译，明确写「文章是中文的」 |
| `/a/{n}` `/a/g/{g}/` `/a/{slug}` `/t/{tag}/` | ❌ | **必须 `alt_path=False`** |

### hreflang 是这里最容易搞错的地方

Google 的硬规则（[官方文档](https://developers.google.com/search/docs/specialty/international/localized-versions)）：
**每个语言版本必须列全自己 + 所有其他版本，有一方不指回来，整组标签直接作废。**

代码里的实现：
- `hreflang_block(path)` 一律输出全集：`zh-CN` / `en` / `x-default`
- `x-default` 指中文版（内容最全的那版）
- `page(alt_path=...)` 三种取值：
  - `None`（默认）：英文=同路径加 `en/` 前缀，中文=自己
  - `"a"`：显式指定（`/a/1.html` 和 `/a/index.html` 是同一 URL 的两个副本，都得按 `a` 写）
  - `False`：**本页没有其他语言版本，不输出任何 hreflang**
- 中文 `/a`（第 1 页）要输出 hreflang 指向 `/en/a`，否则 `/en/a` 是单向的，整组作废

⚠️ **加新页面时的默认动作应该是 `alt_path=False`**，只有确实做了英文版才改。
反过来做（默认输出全集）会把中文站索引一起拖坏——这一版就踩过一次，自检报了 287 条。

### llms.txt：查过了，不用做

Google 官方《AI optimization guide》明确写：
> LLMS.txt files and other "special" markup: Google Search itself doesn't use them.

对 Google 搜索和 AI Overviews **零效果**。要 AI 和搜索引擎都认，只有一条路：真内容 + 正确 hreflang。
（同一份文档还说：不需要为 AI 切块、不需要专门为 AI 改写措辞、不需要特殊 schema。）

### 语言切换入口（踩过的最大一个坑）

**英文站建好了，但中文站没有切过去的入口** —— 用户永远到不了 `/en/`，等于白做。
第一版就是这个状态，被用户当面指出。现在：

- `lab_index.lang_switch()` 统一渲染 `中文 / EN`
- 当前语言是**不可点的 `<span>`**（带下划线标记），另一个是可点 `<a>`
- 放在左栏 `索引` 上方，中英文两套外壳都有
- 点击目标按**相对路径对等**计算：

| 中文页 | → 英文 | 英文页 | → 中文 |
|---|---|---|---|
| `/` | `/en/` | `/en/` | `/` |
| `/c/tool` | `/en/c/tool` | `/en/c/tool` | `/c/tool` |
| `/p/fish` | `/en/p/fish` | `/en/p/fish` | `/p/fish` |
| `/a/` | `/en/a/` | `/en/a/` | `/a/` |
| `/t/丝袜/`（无英文版） | `/en/` | — | — |

⚠️ `en_pairs()` 决定「哪些页跳对应英文页」，其余一律落 `/en/`。
**不要跨模块读 `build.EN` 全局**：导入时序上会拿到空 dict（踩过一次，表现为切换永远跳首页）。
现在 `pairs` 是显式传参。

### 文案怎么改

- 英文文案全在 `data/i18n/en.json`，`build.py` 的 `T("ui.xxx")` 取用
- **缺词条直接构建失败**（`SystemExit`），不会静默漏出中文或空串
- 项目条目缺英文时同样硬失败
- 中文文章标题在英文页上**原样保留**并标 `lang="zh-CN"` —— 改标题就与正文不符，属于造假

### 加第三种语言要动哪

1. 加 `data/i18n/<code>.json`
2. `build.py` 的 `LANGS` 里登记 `{"<code>": "<code>/"}`
3. 复制 `build_en.py` 的调用处（目前 `write_en_site` 只处理 en，要参数化）
4. `verify.py` 的 `EXPECT_LANGS` 补进去

## 7. ⚠️ 已知隐患（接手者必读）

### 7.1 `extract_articles.py` 是全量重抽

每次跑都会重建 `articles.json`，**覆盖掉 `build_tags.py` 产生的 `by_article` 之外的一切**。

如果你手动改过 `articles.json`（比如调了某个 desc），重抽会丢。
**正常流程是 `new_article.py` 走增量，不动其他篇。**

### 7.2 `new_article.py` 的边界

它**只增量处理一篇**，但有几个行为要知道：

- 会把源文件**复制一份**到 archive 对应目录（`.md` 会先转成 archive 那种碎片 html）。
  所以 archive 里会同时存在你的原稿和这份转换稿，**别在原稿上改完忘了重新导入**。
- 文件名格式 `{序号}_{标题}.html`，序号取该组现有最大值 +1。只影响排序，不影响 slug。
- **中文标点会被替换成 `-`**（`：；，。！？、（）【】《》` 等）。
  不加这条过滤，文件名带中文冒号会让 URL 变成一长串百分号编码。
- slug 默认从文件名推导，`--slug` 可覆盖。**slug 一旦上线就不要改**，旧链接会 404。
- 标签默认自动匹配。标题没命中 `TRIGGERS` 关键词时会偏泛（只有「穿搭」这种大词），
  脚本会打印提醒——这时候重跑加 `--tags` 手动指定。
- 构建失败会自动停下，不会部署。

### 7.3 排序：按日期倒序（已改）

article 有 `date` 字段，**取自源文件 mtime**，全站按日期倒序排，新文章自然在第一页。

⚠️ 但 mtime 不等于真实写作时间。这批 214 篇是批量生成的，86 篇共用同一个时间戳。
所以 `date` 只能当**排序信号**看，别当"发布历史"解读。显示在页面上的是真实读到的
文件日期，没有编造。

新文章走 `new_article.py` 导入时，目标文件的 mtime 就是导入那一刻，所以必定排最前。

### 7.4 中文 slug

`/a/%E4%B8%9D%E8%A2%9C...` 这种 URL 又长又不好分享。功能正常，搜索引擎也认。
若将来要改成拼音或 ID，需要迁移，注意旧链接会 404（除非加重定向）。

### 7.5 内容品类

站上 214 篇文章全是丝袜/高跟鞋主题，且 `robots.txt` 允许爬取。
搜索引擎可能把站点往服饰垂直分类归。
若要降低风险，可在 `robots.txt` 或页面 meta 给 `/a/` 加 noindex（保留访问但不收录）。

### 7.6 README.md 是生成的

`build.py` 的 `write_readme()` 每次构建都覆盖它。
**手写文档放本文件（PROJECT.md）**，改 README 请改 `write_readme()` 里的模板。

---

## 8. 踩过的坑清单（都修了，别重犯）

| # | 现象 | 根因 | 修法 |
|---|---|---|---|
| 1 | 「开始拼图」跳到 GitHub 源码 | 按钮只认 `entry.src` 和 `repo`，**`live` 字段从没被读取** | 优先级改为 `entry.src` > `live`，`repo` 只给源码按钮 |
| 2 | 首次访问总是深色 | `<html data-theme="dark">` 硬编码 + 脚本跟随系统 | 固定 `light`，只有手动切才变深 |
| 3 | 5 个详情页主按钮全错 | 同 #1 | 同 #1 |
| 4 | 分组筛选第一页永远空 | 文章按组排序，第 1 页全是 a 组，在第 1 页筛 b 组必然 0 条 | 改成独立路由 `/a/g/b/`，点击跳转而非当前页过滤 |
| 5 | 分组页资源路径断链（387 个） | `/a/g/b/1` 是 3 层深度但 `base` 固定传 `"../"` | 按输出目录深度算 `base` |
| 6 | `/a` 线上 404 | Cloudflare 不把 `/a` 映射到 `/a/1.html` | 目录下复制一份 `index.html` |
| 7 | 自检报 1286 个假断链 | `check_output()` 拿 href 原文比对文件系统，中文标签是百分号编码的 | 比对前 `urllib.parse.unquote()` |
| 8 | AI 声明 grep 不到 | 原文是 `本文由 AI 辅助整理`，**中间有空格** | 正则改 `本文由\s*AI` |
| 9 | Markdown 导入丢列表 | `clean_body()` 只认 `<p>`，`<ul>` 整段丢 | 补列表抽取 |
| 10 | `pages deploy` 报项目不存在 | wrangler 4.171 已把 Pages 合并进 Workers | 改用 `wrangler.jsonc` + `wrangler deploy` |
| 11 | 卡片破图 | 图片加载失败时自然宽为 0 | 用 mtime 做 cache-busting 版本号 |
| 12 | 控制台中文乱码 | Windows GBK | 脚本加 `sys.stdout.reconfigure(encoding='utf-8')` |
| 13 | Markdown 导入丢列表 | `clean_body()` 只认 `<p>`，`<ul>` 整段被丢 | 补列表抽取 |
| 14 | 新文章文件名带中文冒号 | 正则只过滤了 ASCII `:` | 补全角标点 |
| 15 | Flickr 图片全部 429 | 图床 IP 级限流 | 改走 Openverse thumb 端点 |
| 16 | 部分封面永远下不下来 | Openverse 索引过期，源文件已删 | 死链清单 + 自动换图 |
| 17 | 多篇文章用了同一张图 | 不同 image id 指向同一照片 | 像素哈希去重，续传分支也要查 |
| 18 | 加 hreflang 后自检报 287 条断链 | 给没有英文版的文章/标签页也输出了 `/en/...` | `page(alt_path=False)`，只有真有英文版才输出 |
| 19 | `/en/a` 的 hreflang 单向 | 中文 `/a` 没指回来，整组作废 | 中文 `/a` 第 1 页也标 `alt_path="a"` |
| 20 | 英文站搜 "fishing" / "3D" 搜不到 | 搜索只扫卡片可见文字，标签行只显示分类名 | 卡片加 `data-kw`（标题+分类+简介+标签），`site.js` 优先读它 |
| 21 | 英文页分栏样式塌成黑屏 | `build_en.py` 的 `page()` 调用漏了 `body_class="lab-body"` | 4 处调用都补上，`verify.py` 加断言 |
| 22 | sitemap 里 URL 每条都 307 | 写错了尾斜杠。CF `auto-trailing-slash` 的真实规则是：**目录下有 `index.html` 才带斜杠，只有 `x.html` 就不带** | 按这条规则生成；`verify.py` 加校验 |
| 23 | sitemap 里 `c/write/` 线上 404 | `write` 分类不建页面（文章有自己的 `/a`），却写进了 sitemap | 生成 sitemap 时排除 write 分类 |
| 24 | **中文站找不到语言切换入口** | 只在英文页做了「中文 →」，反向没做，用户到不了 `/en/` | `lab_index.lang_switch()`，两套外壳都接入 |
| 25 | 英文页「中文 →」点了原地不动 | `url("")` 在英文外壳里算的是 `/en/` 自己 | 回链统一用 `base`（指向中文站根） |
| 26 | 切换永远跳英文首页 | `lang_switch` 跨模块读 `build.EN`，导入时序上拿到空 dict | 改成显式传 `pairs` 参数 |

---

## 9. 环境与工具

### Cloudflare

- 账号：`279293606@qq.com`
- Account ID：`6908eec897b9140c329fabc150951a6d`（**部署必须带**）
- 项目名：`showcase-art`
- 另有一个 Near Raccoon 账号 `0f7560dfbebdda93ceb99584fc100dab`，**不要混用**
- 首次需 `npx wrangler login`

### 本机环境

- Windows 11 + MSYS bash
- 代理 `127.0.0.1:10808`（v2rayN）
- 无 VS C++ 工具链：装 npm 原生包会失败，需 `--ignore-scripts`
- npm 用 npmmirror；curl 需 `--ssl-no-revoke`

### 截图（`thumbs.py`）

用 `agent-browser`：
```bash
agent-browser set viewport 1200 750 2
agent-browser open <url>
agent-browser screenshot <path>
```

坑：
- Windows subprocess 调 `.cmd`/`.bat` 必须 `shell=True`，否则找不到命令
- 3D 站（siwa）要 `sleep 12` 等 WebGL 渲染，否则黑屏
- `eval` 传复杂表达式（含引号转义）易报 `Invalid or unexpected token`，简单用 `location.pathname`

### 编码坑

- Windows 控制台 GBK，脚本已加 `reconfigure`；但 **bash heredoc 里传中文参数仍会被破坏**
  → 需要中文路径/参数时，写成临时 `.py` 文件执行，不要用 `python -c "…中文…"`
- `edit` 工具对 CRLF 的中文文件常匹配失败 → 改用 Python 脚本替换

---

## 9.5 部署与线上验收（2026-12 补充）

### 部署命令

```bash
cd D:/Agent/showcase
python build.py
python verify.py --offline          # 起本地服务前先跑静态检查（含语言切换可达性）
python serve.py 8123 &              # verify.py 的 HTTP 检查要它
python verify.py
export CLOUDFLARE_ACCOUNT_ID=6908eec897b9140c329fabc150951a6d
npx wrangler deploy
```

### ⚠️ 本机 DNS 对 `*.workers.dev` 被污染

`nslookup` 解析到 `2a03:2880:f10d:83:face:b00c:0:25de` / `202.160.128.203`
（Facebook 的 IP 段），直连 curl 全部超时返 `000`。

**验收线上时必须走代理**：
```bash
curl -s --max-time 25 -x socks5h://127.0.0.1:10808 -A "Mozilla/5.0 Chrome/131.0" <url>
```
注意是 `socks5h`（DNS 也走代理解析），`socks5` 不够。

### `wrangler whoami` 没输出是正常的

管道到 `head`/`grep` 时可能整段吞掉。重定向到文件再看：
```bash
npx wrangler whoami > /tmp/who.txt 2>&1; head -20 /tmp/who.txt
```

### UTC 时间戳与 Cloudflare

`html_handling: auto-trailing-slash` 的实测行为表：

| 磁盘上的文件 | 带斜杠 | 不带斜杠 |
|---|---|---|
| `en/index.html` | **200** | 307 → `/en/` |
| `en/a/index.html` | **200** | 307 → `/en/a/` |
| `en/c/game.html` | 307 → `/en/c/game` | **200** |

**sitemap / hreflang 一律写最终 URL**，别让爬虫白跳一次。

### 验收线上时别用 Python urllib

Cloudflare 拦 Python 的 UA 返 403。用 curl + 正常 UA。
另外：`agent-browser` 走 socks 代理打开 workers.dev 会渲染成黑屏（daemon 的问题），
**不是站点问题**。要看真实线上渲染，把线上 HTML/CSS/图片 curl 到本地目录用
`http.server` 提供，再截图 —— 这样验证的确实是线上产物。

---

## 10. 验收清单

改完东西，部署前跑一遍：

```bash
python build.py
# 必须看到：自检：链接/资源/SEO 全部通过
```

线上验收（用正常 UA，否则 Cloudflare 拦 Python urllib 返 403）：

```bash
B=https://showcase-art.279293606.workers.dev
curl -s -o /dev/null -w "%{http_code}\n" -A "Mozilla/5.0 Chrome/131.0" $B/
curl -s -o /dev/null -w "%{http_code}\n" -A "Mozilla/5.0 Chrome/131.0" $B/a/
curl -s -o /dev/null -w "%{http_code}\n" -A "Mozilla/5.0 Chrome/131.0" $B/a/g/b/
```

全站 18 个主路径 + 214 篇文章应全部 200。
批量验证文章时**只检查 `<div class="post-body">` 里的内容**——
整页搜索会命中央部的上下篇导航标题（别的文章标题里有「AI」），造成假阳性。

---

## 11. 当前状态

| 项 | 值 |
|---|---|
| 页面总数 | 274（中文 264 + 英文 10） |
| 多语言 | 中文（主）+ 英文（`/en/`，覆盖首页/分类/详情/归档说明） |
| 线上版本 | `65924b40`（2026-12-09，英文站已上线） |
| 线上地址 | https://showcase-art.279293606.workers.dev |
| 主题 | 默认浅色（可切深色，localStorage 记忆） |
| 文章封面 | 214 张，全部唯一，CC 授权，约 12MB |
| 文章 | 214 篇，约 36 万字 |
| 标签 | 40 个词表，12 个建成聚合页 |
| dist 体积 | 约 15MB（含 214 张封面） |
| 主题 | 浅色（可切深色，localStorage 记忆） |
| git | 有本地仓库，最新提交见 `git log -1` |

### 还没做的（可选）

1. 绑定自定义域名（改 `data/items.json` 的 `baseUrl` 后重新构建）
2. 推 GitHub 私有仓库备份
3. Cloudflare 接 GitHub 自动部署
4. 每篇文章底部加「同标签其他文章」3 条内链

---

## 12. 沟通偏好（用户 Johnny）

- 默认中文输出
- 结论先行，附事实来源；不确定就说不确定，**不编造数据**
- 涉及破坏性操作（删文件、改数据库、公开部署）**先问再做**
- 多方案时标注优先级和推荐理由
- 交付可运行的完整结果，不发伪代码
