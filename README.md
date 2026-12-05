# 作品橱窗站

> ⚠️ 本文件由 `build.py` 自动生成，**手改会被下次构建覆盖**。
> 项目结构、决策理由、踩坑清单、交接说明都在 **[PROJECT.md](PROJECT.md)**，新接手先读它。

静态站，零依赖。数据在 `data/items.json`，跑 `python build.py` 生成 `dist/`。

视觉参考 app.meetab.cn：苹果系统风格、横向卡片、chips 筛选。默认浅色主题。

## 本地预览

`python -m http.server` 不支持无后缀 URL，必须用 `serve.py`：

```bash
python build.py
python serve.py 8123
```

## 文章封面

封面存在 `data/covers/`，映射和署名在 `data/covers.json`，都由 `fetch_covers.py` 生成。
图源只用 CC 授权（Openverse），页面上标注作者与许可。

```bash
python fetch_covers.py    # 可反复跑，自动续传、自动跳过死链
```

## 部署到 Cloudflare Workers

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
