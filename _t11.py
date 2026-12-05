import sys, json, urllib.request
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
# 池子里只存了 url，这里回查 API 看 thumbnail 字段
UA = {"User-Agent": "JohnnyLab-CoverBot/1.0"}
u = "https://api.openverse.org/v1/images/?q=loafers%20shoes&page_size=3&license=cc0,pdm,by,by-sa&mature=false"
d = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30).read())
for r in d["results"]:
    print("thumb:", (r.get("thumbnail") or "")[:95])
    print("  url:", (r.get("url") or "")[:95])
