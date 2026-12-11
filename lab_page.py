"""首页样式：分栏（V3）。

左侧固定栏（简介/导航/标签/主题），右侧滚动区（作品卡 + 记录列表）。
命名空间仍用 #lab，避免影响其他页面。
"""
from __future__ import annotations

LAB_CSS = r"""
/* ================= 分栏首页 ================= */
:root{
  --lab-paper:#FBFAF7; --lab-ink:#1A1A18; --lab-line:#D6D3CB;
  --lab-note:#8A6D3B;  --lab-pen:#26547C; --lab-dim:#6F6B63;
  --lab-wash:rgba(26,26,24,.04); --lab-img:#EFEDE7;
}
[data-theme="dark"]{
  --lab-paper:#16150F; --lab-ink:#EDEAE0; --lab-line:#3A382F;
  --lab-note:#C9A961;  --lab-pen:#7FB0D8; --lab-dim:#9A968C;
  --lab-wash:rgba(237,234,224,.05); --lab-img:#221F18;
}

body.lab-body{
  background:var(--lab-paper);color:var(--lab-ink);
  -webkit-font-smoothing:antialiased;
}

#lab{
  display:grid;grid-template-columns:264px 1fr;min-height:100vh;
  font-feature-settings:"tnum" 1;
  font-family:-apple-system,BlinkMacSystemFont,"SF Pro SC","PingFang SC","Segoe UI",sans-serif;
}
#lab a{text-decoration:none;color:inherit}

/* ---------------- 左栏（固定） ---------------- */
#lab .lab-side{
  position:sticky;top:0;height:100vh;overflow-y:auto;
  padding:34px 24px 26px;border-right:1px solid var(--lab-line);
  display:flex;flex-direction:column;
}
#lab .lab-mark{
  font-family:ui-monospace,"SF Mono",Menlo,monospace;
  font-size:11px;letter-spacing:.14em;color:var(--lab-note);
}
#lab .lab-side h1{
  font-size:22px;line-height:1.32;letter-spacing:-.022em;font-weight:600;
  margin:16px 0 9px;
}
#lab .lab-lead{
  font-family:ui-monospace,"SF Mono",Menlo,monospace;
  font-size:11.5px;color:var(--lab-dim);line-height:1.75;margin:0 0 26px;
}
#lab .lab-nav{display:grid;gap:1px}
#lab .lab-nav a{
  display:flex;align-items:baseline;padding:7px 0;font-size:13.5px;
  border-bottom:1px solid transparent;transition:border-color .12s;
}
#lab .lab-nav a:hover{border-bottom-color:var(--lab-note);color:var(--lab-note)}
#lab .lab-nav a b{
  font-family:ui-monospace,"SF Mono",Menlo,monospace;
  font-size:11px;color:var(--lab-dim);font-weight:400;margin-left:auto;
}
/* 底部区：标签 + 主题 */
#lab .lab-side-foot{margin-top:auto;padding-top:22px}
#lab .lab-side-foot .h{
  font-family:ui-monospace,"SF Mono",Menlo,monospace;
  font-size:10.5px;letter-spacing:.14em;color:var(--lab-note);
  text-transform:uppercase;margin:0 0 10px;
}
#lab .lab-tgs{display:flex;flex-wrap:wrap;gap:6px}
#lab .lab-tgs a{
  font-size:11.5px;padding:3px 8px;border:1px solid var(--lab-line);
  border-radius:3px;color:var(--lab-dim);transition:.12s;
}
#lab .lab-tgs a:hover{border-color:var(--lab-note);color:var(--lab-note)}
#lab .lab-theme{display:flex;gap:12px;margin-top:20px;
  font-family:ui-monospace,"SF Mono",Menlo,monospace;font-size:11px}
#lab .lab-theme button{
  border:0;background:none;padding:2px 0;cursor:pointer;font:inherit;
  color:var(--lab-dim);border-bottom:1px solid transparent;
}
#lab .lab-theme button.active{color:var(--lab-ink);border-bottom-color:var(--lab-note)}
#lab .lab-theme button:hover{color:var(--lab-ink)}

/* 语言切换：当前语言是 span（不可点），其他是链接 */
#lab .lab-lang{display:flex;align-items:center;gap:8px;
  font-family:ui-monospace,"SF Mono",Menlo,monospace;font-size:11px;
  letter-spacing:.04em;margin-bottom:16px}
#lab .lab-lang i{font-style:normal;color:var(--lab-line)}
#lab .lab-lang a{color:var(--lab-dim);text-decoration:none;
  border-bottom:1px solid transparent;padding-bottom:1px}
#lab .lab-lang a:hover{color:var(--lab-ink);border-bottom-color:var(--lab-note)}
#lab .lab-lang .lg-on{color:var(--lab-ink);border-bottom:1px solid var(--lab-note);
  padding-bottom:1px}

/* ---------------- 右栏（滚动） ---------------- */
#lab .lab-main{padding:36px 40px 90px;min-width:0}

#lab .lab-bar{
  display:flex;align-items:center;gap:18px;flex-wrap:wrap;
  padding-bottom:9px;border-bottom:1px solid var(--lab-line);margin-bottom:34px;
}
#lab .lab-search{
  flex:1;min-width:160px;border:0;background:transparent;outline:none;
  font-family:inherit;font-size:13px;color:var(--lab-ink);padding:3px 0;
}
#lab .lab-search::placeholder{color:var(--lab-dim)}
#lab .lab-filter{display:flex;gap:14px}
#lab .lab-filter button{
  border:0;background:none;cursor:pointer;padding:2px 0;font-family:inherit;
  font-size:12.5px;color:var(--lab-dim);border-bottom:1px solid transparent;
}
#lab .lab-filter button:hover{color:var(--lab-ink)}
#lab .lab-filter button.active{color:var(--lab-ink);border-bottom-color:var(--lab-note)}

/* 小节标题 */
#lab .lab-sec-h{
  display:flex;align-items:baseline;gap:12px;margin:0 0 14px;
  font-family:ui-monospace,"SF Mono",Menlo,monospace;
  font-size:11px;letter-spacing:.16em;color:var(--lab-note);
  text-transform:uppercase;font-weight:500;
}
#lab .lab-sec-h .c{font-size:11px;color:var(--lab-dim);letter-spacing:0;text-transform:none}
#lab .lab-sec-h .more{margin-left:auto;letter-spacing:0;text-transform:none;font-size:12px;color:var(--lab-pen)}

/* 作品卡：细边框、4px 圆角、无阴影 */
#lab .lab-wall{
  display:grid;gap:16px;margin-bottom:46px;
  grid-template-columns:repeat(auto-fill,minmax(236px,1fr));
  align-items:start;
}
#lab .wc{
  display:block;border:1px solid var(--lab-line);border-radius:4px;
  overflow:hidden;transition:border-color .14s,transform .14s;
}
#lab .wc:hover{border-color:var(--lab-note);transform:translateY(-2px)}
#lab .wc .p{aspect-ratio:4/3;overflow:hidden;background:var(--lab-img)}
#lab .wc .p img{width:100%;height:100%;object-fit:cover;display:block}
#lab .wc .b{padding:11px 12px 13px}
#lab .wc .t{
  font-size:14px;font-weight:600;letter-spacing:-.008em;line-height:1.45;
  margin:0 0 3px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;
}
#lab .wc .m{
  font-family:ui-monospace,"SF Mono",Menlo,monospace;
  font-size:10.5px;color:var(--lab-dim);
}
#lab .wc.wip .p{position:relative}
#lab .wc .flag{
  position:absolute;top:8px;left:8px;font-family:ui-monospace,monospace;
  font-size:10px;padding:2px 6px;border-radius:3px;
  background:rgba(251,250,247,.92);color:var(--lab-note);
  border:1px solid var(--lab-line);
}
[data-theme="dark"] #lab .wc .flag{background:rgba(22,21,15,.92)}

/* 记录列表 */
#lab .lab-list{border-top:1px solid var(--lab-line)}
#lab .arow{
  display:grid;grid-template-columns:60px 1fr 92px;gap:14px;align-items:baseline;
  padding:13px 3px;border-bottom:1px solid var(--lab-line);transition:background .12s;
}
#lab .arow:hover{background:var(--lab-wash)}
#lab .arow .n{
  font-family:ui-monospace,"SF Mono",Menlo,monospace;font-size:11.5px;color:var(--lab-dim);
}
#lab .arow .t{
  font-size:14.5px;line-height:1.5;letter-spacing:-.005em;
  overflow:hidden;text-overflow:ellipsis;white-space:nowrap;
}
#lab .arow .d{
  font-family:ui-monospace,"SF Mono",Menlo,monospace;
  font-size:11.5px;color:var(--lab-dim);text-align:right;white-space:nowrap;
}
#lab .lab-empty{
  padding:20px 3px;font-size:13px;color:var(--lab-dim);
  font-family:ui-monospace,"SF Mono",Menlo,monospace;
}

/* 页脚 */
#lab .lab-foot{
  margin-top:64px;padding-top:14px;border-top:1px solid var(--lab-line);
  font-family:ui-monospace,monospace;font-size:11px;color:var(--lab-dim);
  display:flex;gap:16px;flex-wrap:wrap;
}
#lab .lab-foot a:hover{color:var(--lab-pen)}
/* 页脚访问人数：与 lab 页脚同字号同色，靠右收尾 */
#lab .lab-foot .visit{margin-left:auto;white-space:nowrap}
#lab .lab-foot .visit b{font-variant-numeric:tabular-nums;font-weight:600;color:var(--muted)}
#lab .lab-foot .visit::before{content:'';display:inline-block;width:5px;height:5px;
  border-radius:50%;background:var(--lab-pen);margin:0 6px 2px 0;vertical-align:middle}

/* ---------------- 移动端 ---------------- */
@media(max-width:860px){
  #lab{grid-template-columns:1fr}
  #lab .lab-side{
    position:static;height:auto;overflow:visible;
    border-right:0;border-bottom:1px solid var(--lab-line);
    padding:26px 20px 20px;
  }
  #lab .lab-side h1{font-size:20px}
  #lab .lab-side-foot{margin-top:20px;padding-top:16px;border-top:1px solid var(--lab-line)}
  #lab .lab-main{padding:26px 20px 70px}
  #lab .lab-wall{grid-template-columns:repeat(2,1fr);gap:12px}
  #lab .wc .t{font-size:13px}
  #lab .arow{grid-template-columns:44px 1fr 78px;gap:10px}
}
@media(max-width:360px){
  #lab .lab-wall{grid-template-columns:1fr}
}
"""

# ============================================================================
# 内页样式：把旧标记（.card/.acard/.post/.chip…）纳入「分栏」语言
#
# 思路：不重写 5 个页面的标记（风险大），而是
#   1) 在 body.lab-body 上重映射基础令牌 -> 全站配色立刻统一
#   2) 对 #lab 内的旧 class 做结构性覆盖 -> 圆角/阴影/字重/边框对齐首页
# ============================================================================
LAB_PAGES_CSS = r"""
/* ---- 令牌重映射：内页沿用旧 class，但取新色板 ---- */
body.lab-body{
  --bg:var(--lab-paper); --card:var(--lab-paper); --surface:var(--lab-paper);
  --line:var(--lab-line); --card-line:var(--lab-line);
  --text:var(--lab-ink); --muted:var(--lab-dim); --faint:var(--lab-dim);
  --inset:var(--lab-img);
  --blue:var(--lab-pen); --blue-link:var(--lab-pen);
  --shadow:none;
}

/* ---- 容器：内页不再用 1600px 宽容器 ---- */
#lab .lab-main .wrap{max-width:none;padding:0;margin:0}

/* ---- 面包屑 ---- */
#lab .lab-main .crumb{
  font-family:ui-monospace,"SF Mono",Menlo,monospace;
  font-size:11.5px;color:var(--lab-dim);margin:0 0 26px;
  display:flex;align-items:center;gap:7px;flex-wrap:wrap;
}
#lab .lab-main .crumb a{color:var(--lab-dim);border-bottom:1px solid transparent}
#lab .lab-main .crumb a:hover{color:var(--lab-pen);border-bottom-color:var(--lab-pen)}
#lab .lab-main .crumb i{font-style:normal;opacity:.45}
#lab .lab-main .crumb span[aria-current]{color:var(--lab-ink)}

/* ---- 小节标题：与首页 .lab-sec-h 同一套 ---- */
#lab .lab-main .sec{
  display:flex;align-items:baseline;gap:12px;
  margin:0 0 16px;padding:0;border:0;
}
#lab .lab-main .sec h2{
  font-family:ui-monospace,"SF Mono",Menlo,monospace;
  font-size:11px;letter-spacing:.16em;color:var(--lab-note);
  text-transform:uppercase;font-weight:500;margin:0;
}
#lab .lab-main .sec .n{
  font-size:11px;color:var(--lab-dim);letter-spacing:0;
}

/* ---- 搜索 / 筛选：与首页 同一条细线 ---- */
#lab .lab-main .controls{
  display:flex;align-items:center;gap:18px;flex-wrap:wrap;
  padding:0 0 9px;margin:0 0 30px;border-bottom:1px solid var(--lab-line);
  background:none;border-radius:0;
}
#lab .lab-main .search{
  flex:1;min-width:160px;border:0;background:transparent;outline:none;
  font-family:inherit;font-size:13px;color:var(--lab-ink);padding:3px 0;
  border-radius:0;
}
#lab .lab-main .search::placeholder{color:var(--lab-dim)}
#lab .lab-main .controls .row{display:flex;align-items:center;gap:12px}
#lab .lab-main .controls .label{
  font-family:ui-monospace,monospace;font-size:10.5px;letter-spacing:.14em;
  color:var(--lab-note);text-transform:uppercase;
}
#lab .lab-main .chips{display:flex;gap:14px;flex-wrap:wrap;background:none;padding:0;border:0}
#lab .lab-main .chip{
  border:0;background:none;padding:2px 0;cursor:pointer;font-family:inherit;
  font-size:12.5px;color:var(--lab-dim);
  border-bottom:1px solid transparent;border-radius:0;
}
#lab .lab-main .chip:hover{color:var(--lab-ink)}
#lab .lab-main .chip.active{
  background:none;color:var(--lab-ink);font-weight:400;
  border-bottom-color:var(--lab-note);
}
#lab .lab-main .chip i{color:var(--lab-dim)}

/* ---- 项目卡 / 文章卡：4px 圆角、细边框、无阴影 ---- */
#lab .lab-main .card,
#lab .lab-main .acard{
  background:transparent;border:1px solid var(--lab-line);border-radius:4px;
  box-shadow:none;color:var(--lab-ink);
}
#lab .lab-main .card:hover,
#lab .lab-main .acard:hover{border-color:var(--lab-note);box-shadow:none;transform:none;background:transparent}
#lab .lab-main .card .ico{border-radius:3px;border-color:var(--lab-line);background:var(--lab-img)}
#lab .lab-main .acard-cv{border-radius:0;background:var(--lab-img)}
#lab .lab-main .card-title,#lab .lab-main .acard-t{letter-spacing:-.008em}
#lab .lab-main .atag{
  border:1px solid var(--lab-line);border-radius:3px;background:transparent;
  color:var(--lab-dim);font-size:11.5px;
}
#lab .lab-main a.atag:hover{border-color:var(--lab-note);color:var(--lab-note)}
#lab .lab-main .atag.dim{opacity:.45}

/* ---- 分页 ---- */
#lab .lab-main .pager{display:flex;gap:10px;flex-wrap:wrap;margin-top:30px}
#lab .lab-main .pg{
  border:1px solid var(--lab-line);border-radius:3px;padding:5px 11px;
  font-family:ui-monospace,monospace;font-size:11.5px;color:var(--lab-dim);
  background:transparent;
}
#lab .lab-main .pg.on{border-color:var(--lab-note);color:var(--lab-note)}
#lab .lab-main .pg.dis{opacity:.35}
#lab .lab-main .pgnote{
  font-family:ui-monospace,monospace;font-size:11px;color:var(--lab-dim);
  margin:0 0 14px;
}

/* ---- 项目详情 ---- */
#lab .lab-main .detail{max-width:none}
#lab .lab-main .detail-head{display:flex;align-items:center;gap:16px;margin-bottom:14px}
#lab .lab-main .detail-head h1{
  font-size:clamp(24px,3.4vw,34px);letter-spacing:-.026em;line-height:1.25;margin:0;
}
#lab .lab-main .detail .sub{
  font-family:ui-monospace,monospace;font-size:11.5px;color:var(--lab-dim);margin:6px 0 0;
}
#lab .lab-main .actions{display:flex;gap:10px;flex-wrap:wrap;margin:22px 0}
#lab .lab-main .btn{
  border:1px solid var(--lab-line);border-radius:3px;background:transparent;
  padding:7px 14px;font-family:ui-monospace,monospace;font-size:11.5px;
  color:var(--lab-ink);letter-spacing:.02em;
}
#lab .lab-main .btn:hover{border-color:var(--lab-note);color:var(--lab-note)}
#lab .lab-main .btn.ghost{color:var(--lab-dim)}
#lab .lab-main .frame{
  width:100%;border:1px solid var(--lab-line);border-radius:4px;background:var(--lab-img);
}
#lab .lab-main .body{
  font-size:14px;line-height:1.85;color:var(--lab-ink);max-width:66ch;margin-top:22px;
  white-space:pre-wrap;
}

/* ---- 文章阅读：单栏、限宽 68 字符 ---- */
#lab .lab-main .post{max-width:68ch;margin:0 auto;padding:0;background:none;border:0;box-shadow:none}
#lab .lab-main .post h1{
  font-size:clamp(24px,3.6vw,34px);line-height:1.32;letter-spacing:-.028em;
  font-weight:600;margin:0 0 14px;
}
#lab .lab-main .post-meta{
  display:flex;align-items:center;gap:8px;flex-wrap:wrap;
  padding-bottom:16px;border-bottom:1px solid var(--lab-line);margin-bottom:26px;
}
#lab .lab-main .post-date,#lab .lab-main .acard-n{
  font-family:ui-monospace,monospace;font-size:11.5px;color:var(--lab-dim);
}
#lab .lab-main .post-cv{margin:0 0 30px}
#lab .lab-main .post-cv img{border-radius:3px;border:1px solid var(--lab-line)}
#lab .lab-main .post-cv figcaption{
  font-family:ui-monospace,monospace;font-size:10.5px;color:var(--lab-dim);margin-top:7px;
}
#lab .lab-main .post-body{
  font-size:15.5px;line-height:1.9;color:var(--lab-ink);
}
#lab .lab-main .post-body p{margin:0 0 1.15em}
#lab .lab-main .post-body ul{margin:0 0 1.15em;padding-left:1.2em}
#lab .lab-main .post-body li{margin:0 0 .45em}
#lab .lab-main .post-body strong{font-weight:600}

/* 上下篇 */
#lab .lab-main .neigh{
  display:grid;grid-template-columns:1fr 1fr;gap:14px;
  margin:44px 0 0;padding-top:18px;border-top:1px solid var(--lab-line);
}
#lab .lab-main .neigh.one{grid-template-columns:1fr}
#lab .lab-main .neigh a{
  display:block;padding:0;border:0;background:none;
}
#lab .lab-main .neigh a i{
  display:block;font-style:normal;font-family:ui-monospace,monospace;
  font-size:10.5px;color:var(--lab-dim);margin-bottom:5px;
}
#lab .lab-main .neigh a span{
  font-size:14px;line-height:1.5;letter-spacing:-.005em;color:var(--lab-ink);
}
#lab .lab-main .neigh a:hover span{color:var(--lab-pen)}
#lab .lab-main .neigh .nx{text-align:right}
#lab .lab-main .neigh.one .nx{text-align:left}

/* 相关标签 */
#lab .lab-main .tagbox{
  margin-top:38px;padding-top:16px;border-top:1px solid var(--lab-line);
  display:flex;flex-wrap:wrap;gap:7px;align-items:center;
}
#lab .lab-main .tagbox .tb-title{
  font-family:ui-monospace,monospace;font-size:10.5px;letter-spacing:.14em;
  color:var(--lab-note);text-transform:uppercase;margin-right:4px;
}

/* ---- 内页中若残留旧页头/页脚，直接隐藏（新外壳已提供） ---- */
body.lab-body > header,body.lab-body > footer{display:none}

@media(max-width:860px){
  #lab .lab-main .neigh{grid-template-columns:1fr}
  #lab .lab-main .post{max-width:none}
}
"""
