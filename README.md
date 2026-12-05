# 作品橱窗站

静态站，零依赖。数据在 `data/items.json`，跑 `python build.py` 生成 `dist/`。

视觉参考 app.meetab.cn：苹果系统风格、深色底、横向卡片、chips 筛选。

## 本地预览

```bash
python build.py
cd dist && python -m http.server 8099
```

## 部署到 Cloudflare Pages

1. 推到 GitHub
2. Cloudflare Pages → Connect to Git
3. Build command: `python build.py`
4. Build output directory: `dist`

免备案，免费额度每月 500 次构建。

## 加项目

编辑 `data/items.json` 的 `items`，追加一条：

```json
{
  "id": "my-thing",
  "title": "名字",
  "category": "tool",
  "type": "external",
  "status": "done",
  "date": "2026-01-01",
  "desc": "一句话简介",
  "detail": "详情正文，\\n 换行",
  "tags": ["标签1", "标签2"],
  "thumb": null,
  "entry": { "kind": "link", "label": "打开应用" },
  "repo": "https://github.com/..."
}
```

- `id` 只允许字母数字和 `-_`（用作文件名）
- `category` 必须是 `site.categories` 里已有的 id
- `type`：`embed` 走 iframe 内嵌，`external` 走跳转
- `status`：`done` / `wip`（后者显示「进行中」黄标）
- `thumb`：`null` 用分类图形占位；填 `thumbs/x.png` 会覆盖

当前 5 个项目 / 4 个分类。

## 文章创作（214 篇）

源稿在 `D:/Agent/Cherry Studio内容工厂/output/archive`，六个子目录。
**原文件只读，不改**。构建时由 `extract_articles.py` 抽取：

```bash
python extract_articles.py   # 源稿更新后重跑
python build.py
```

产出：

- `data/articles.json` —— 索引（标题/slug/分组/标签/摘要/字数）
- `data/article_bodies/<slug>.html` —— 正文（已清理）
- `dist/a/*.html` —— 列表页，每页 30 篇
- `dist/a/g/<group>/` —— 按分组各一套
- `dist/a/<slug>.html` —— 详情页

### 抽取时做的清理

1. 删掉文末的 `本文由 AI 辅助整理，关键参数经人工核验。` 一行
2. 剥掉源稿的全内联样式（`color:#333` `#477DB6` 等在深色主题下会瞎），改由 `.post-body` 控制
3. 丢掉 `✦ ✦ ✦` 装饰符、重复的正文标题、`#标签` 行（标签转存到 `tags` 字段）

注意 `clean_body()` 的 AI 声明正则带 `\s*`，因为原文是 `本文由 AI 辅助整理`（中间有空格）。
写死成 `本文由AI` 会匹配不到，这点踩过。

### 分组

| 代码 | 名称 | 篇数 |
|---|---|---|
| a | 趋势改写 | 34 |
| b | 鞋与脚 | 56 |
| c | 技术与选购 | 34 |
| d | 场景与观念 | 49 |
| e | 九国数据 | 40 |
| f | 特稿 | 1 |

分组筛选用的是**跳转**（`/a/g/b/`）不是当前页过滤。
因为文章按分组顺序排，第 1 页全是 a 组，在第 1 页点「鞋与脚」筛出来是 0 条——
这个坑一开始就是这么踩的，改成独立路由后每篇都能点到。

### slug 规则

文件名去掉序号前缀（`03_` / `F_特01_` / `A_`）和下划线，保留中文。
中文 slug 在 URL 里会被百分号编码，Cloudflare 和浏览器都认，只是复制出来很长。
