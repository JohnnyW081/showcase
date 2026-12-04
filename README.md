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

当前 5 个项目 / 3 个分类。

## 部署（已上线）

线上地址：**https://showcase-art.279293606.workers.dev**

用的是 Cloudflare **Workers 静态资源**（不是 Pages）。
wrangler 4.x 已把 Pages 合并进 Workers，`pages project create` 会直接转投 Workers，
硬走 Pages 只会反复失败。配置在 `wrangler.jsonc`。

```bash
python build.py && npx wrangler deploy
```

注意必须带上账号 ID（你有两个 Cloudflare 账号）：

```bash
export CLOUDFLARE_ACCOUNT_ID=6908eec897b9140c329fabc150951a6d
```

### 无后缀 URL

站点生成的是 `/p/fish` 而不是 `/p/fish.html`。
Cloudflare 对 `.html` 会强制 307 跳到无后缀，直接生成无后缀就省掉一次往返。

本地预览要用 `serve.py`，`python -m http.server` 不认无后缀路径：

```bash
python serve.py 8123
```

### 改域名后

改 `data/items.json` 的 `site.baseUrl` → `python build.py`，sitemap/canonical 会自动跟着变。
