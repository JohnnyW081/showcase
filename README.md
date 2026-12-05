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

## 标签聚合（SEO）

`build_tags.py` 从 `Cherry Studio内容工厂/output/JAI时尚话题标签库_2026-11-30.md`
抽出 40 个标签词，给 214 篇各打 3~5 个，产出 `data/tagmap.json`。

```bash
python build_tags.py   # 标签库或文章变动后重跑
python build.py
```

**标签库是运营手册，里面有策略、合规红线、A/B 实测方法——那些不能进公开网页。**
脚本只取第 3~6 章的词表，其余（尤其第 8 章提到的绝对化词示例）一律不进 HTML。

### 打标规则

1. 分组默认组合打底（第 6 章映射表）
2. 标题命中 `TRIGGERS` 里的关键词就加对应标签
3. 按「1+2+1」配比裁剪：S 泛流量 1 个 + B 垂类最多 2 个 + C 时效 1 个 + A 场景 1 个
4. 不足 3 个时放宽配额补足（2 个标签撑不起聚合页）

**踩过的坑**：B 组（鞋与脚）混着 AI 技术、内容营销、电商运营类文章，
直接套用 `高跟鞋` 是错的。加了 `is_apparel()` 判断标题更像穿衣还是工具/商业，
非服饰题材改用 `时尚` 打底。改完 `高跟鞋` 从 65 降到 50。

### 标签页

- 路径 `/t/<标签>/`，只建**篇数 >= 5** 的（`TAG_PAGE_MIN`），太薄的既没 SEO 价值又算重复内容
- 只进 sitemap 的也是这批
- 文章详情页底部「相关标签」只链到已建出来的页，不足 5 篇的渲染成不可点的 span

### 一个自检 bug

`check_output()` 原来拿 href 原文去比对文件系统，中文标签是百分号编码的，
导致 1286 个假断链。加了 `urllib.parse.unquote()` 才对。
