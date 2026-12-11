/**
 * showcase-art 边缘 Worker
 *
 * 职责只有一件事：给静态站提供「访问人数」计数接口。
 * 静态资源仍由 assets 直接服务，这里只接管 /api/*。
 *
 * 为什么不用 Cloudflare Web Analytics 在前端取数：
 *   GraphQL Analytics 必须带 Authorization 头，前端直连等于把 API Token
 *   印在页面上发给每个访客。所以计数逻辑必须留在服务端。
 *
 * 计数口径：
 *   - UV（访问人数）：按 IP + UA 的哈希去重，同一访客只算一次
 *   - PV（浏览量）：每次 /api/visits 调用计 1
 *   - 过滤掉爬虫/扫描器：UA 为空或命中 bot 特征不计入
 *
 * 存储：KV 命名空间 VISITS
 *   visits:uv:<hash>   → 该访客首次访问时间戳（用于去重，TTL 90 天）
 *   visits:total_uv    → 累计访问人数
 *   visits:total_pv    → 累计浏览量
 */

const BOT_UA = /bot|crawl|spider|scrape|curl|wget|python|java|go-http|headless|scan|monitor|uptime|facebookexternalhit|slack|discord|telegram|whatsapp/i;

const CORS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
  'Access-Control-Allow-Headers': 'Content-Type',
  'Access-Control-Max-Age': '86400',
};

function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { ...CORS, 'Content-Type': 'application/json; charset=utf-8' },
  });
}

/** 判断是否真实浏览器访客。宁可少算，也不把爬虫算进「人数」。 */
function isHuman(req) {
  const ua = req.headers.get('User-Agent') || '';
  if (!ua) return false;                 // 空 UA 基本都是脚本
  if (BOT_UA.test(ua)) return false;
  // Cloudflare 自身健康检查节点，不是访客
  const cfRayIp = req.headers.get('CF-Connecting-IP') || '';
  if (cfRayIp.startsWith('2a06:98c0:')) return false;
  return true;
}

async function sha256(str) {
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(str));
  return [...new Uint8Array(buf)].slice(0, 8)
    .map((b) => b.toString(16).padStart(2, '0')).join('');
}

/** KV 没有原子自增，读-改-写存在竞态；这里只用于展示型计数，误差可接受。 */
async function bump(env, key) {
  const cur = parseInt((await env.VISITS.get(key)) || '0', 10) || 0;
  const next = cur + 1;
  await env.VISITS.put(key, String(next));
  return next;
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);

    if (req.method === 'OPTIONS') return new Response(null, { headers: CORS });

    if (url.pathname === '/api/visits') {
      // 读计数：前端页脚调用。不写库，纯读。
      if (req.method === 'GET' && url.searchParams.get('mode') === 'read') {
        const [uv, pv] = await Promise.all([
          env.VISITS.get('visits:total_uv'),
          env.VISITS.get('visits:total_pv'),
        ]);
        return json({ uv: parseInt(uv || '0', 10), pv: parseInt(pv || '0', 10) });
      }

      // 记一次访问
      if (!isHuman(req)) {
        const uv = await env.VISITS.get('visits:total_uv');
        return json({ uv: parseInt(uv || '0', 10), counted: false });
      }

      const ip = req.headers.get('CF-Connecting-IP') || '0';
      const ua = req.headers.get('User-Agent') || '';
      const vid = await sha256(ip + '|' + ua);   // 不落原始 IP，只存哈希

      const seenKey = `visits:uv:${vid}`;
      const seen = await env.VISITS.get(seenKey);

      let uv;
      if (seen) {
        const cur = await env.VISITS.get('visits:total_uv');
        uv = parseInt(cur || '0', 10);
      } else {
        await env.VISITS.put(seenKey, String(Date.now()), { expirationTtl: 60 * 60 * 24 * 90 });
        uv = await bump(env, 'visits:total_uv');
      }
      await bump(env, 'visits:total_pv');

      return json({ uv, counted: !seen });
    }

    return env.ASSETS.fetch(req);
  },
};
