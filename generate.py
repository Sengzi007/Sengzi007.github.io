# -*- coding: utf-8 -*-
"""Generate team travel index + city pages from extracted Word content."""
import os
import re
import json

BASE = os.path.dirname(os.path.abspath(__file__))

CITIES = [
    {"slug": "chaoshan", "name": "潮汕", "tagline": "古城烟火 · 舌尖盛宴 · 海岛浪漫",
     "accent": "#D4521A", "accent_bg": "#FAE8DE", "bg": "#F2F0EB",
     "plan": "3天2晚", "transport": "高铁 / 打车包车", "budget": "1800–2100 元"},
    {"slug": "jiaxing", "name": "嘉兴", "tagline": "江南水乡 · 粽香月河 · 古镇夜景",
     "accent": "#2E7D4F", "accent_bg": "#E3F2E8", "bg": "#F0F4F0",
     "plan": "3天2晚", "transport": "高铁（沪杭 1h）", "budget": "1600–2100 元"},
    {"slug": "qingdao", "name": "青岛", "tagline": "红瓦绿树 · 碧海蓝天 · 啤酒海鲜",
     "accent": "#1565C0", "accent_bg": "#E3EEF8", "bg": "#F0F4FA",
     "plan": "3天2晚", "transport": "飞机 / 高铁", "budget": "2000–2400 元"},
    {"slug": "xiamen", "name": "厦门", "tagline": "鼓浪屿 · 环岛路 · 闽南味道",
     "accent": "#00838F", "accent_bg": "#E0F4F5", "bg": "#EFF8F8",
     "plan": "3天2晚", "transport": "高铁 / 飞机", "budget": "2000–2800 元"},
    {"slug": "suzhou", "name": "苏州", "tagline": "园林之城 · 姑苏味道 · 水乡慢活",
     "accent": "#6B4C8A", "accent_bg": "#EDE8F2", "bg": "#F5F2F8",
     "plan": "3天2晚", "transport": "高铁（苏州站）", "budget": "1100–1800 元"},
    {"slug": "zhangjiajie", "name": "张家界", "tagline": "阿凡达秘境 · 天门奇景 · 湘西风味",
     "accent": "#2D6A4F", "accent_bg": "#E2F0E8", "bg": "#EFF5F0",
     "plan": "3天2晚", "transport": "高铁", "budget": "2600–3300 元"},
]

TIPS_HEAD = re.compile(
    r"^(住宿建议|住宿[：:]|交通指南|交通与住宿|交通[：:]|厦门住宿|花费[：:]|"
    r"避坑|小贴士|旅行小贴士|人均费用|人均花费|旅行小贴士)"
)
NON_SPOT_IN_NAME = ("住宿", "交通指南", "避坑", "人均", "花费", "小贴士", "推荐优先")


def clean_name(name):
    return re.sub(r"^\d+[.、．]\s*", "", name.strip())


def extract_foods(food_text):
    food_text = re.sub(r"^.+?吃喝[：:]", "", food_text).strip()
    items = []
    for m in re.finditer(
        r"[（(](\d+)[)）]([^：:]+)[：:](.+?)(?=[（(]\d+[)）]|街头小吃|甜品|特色小吃|必吃特色菜|早餐篇|玩乐|$)",
        food_text,
        re.S,
    ):
        items.append({"name": clean_name(m.group(2)), "desc": m.group(3).strip().rstrip("。")})
    if len(items) < 3:
        items = []
        for m in re.finditer(
            r"(\d+)[.、．]\s*([^：:]+)[：:](.+?)(?=\d+[.、．]|玩乐|$)", food_text, re.S
        ):
            items.append({"name": clean_name(m.group(2)), "desc": m.group(3).strip().rstrip("。")})
    if len(items) < 3:
        items = []
        for m in re.finditer(
            r"(\d+)\.\s*([^：:]+)[：:](.+?)(?=\d+\.|玩乐|$)", food_text, re.S
        ):
            items.append({"name": clean_name(m.group(2)), "desc": m.group(3).strip().rstrip("。")})
    return items


def parse_spots_from_text(t):
    found = []
    for m in re.finditer(
        r"[（(](\d+)[)）][.、．]?\s*([^：:]+)[：:](.*?)(?=[（(]\d+[)）]|$)", t, re.S
    ):
        found.append({"name": clean_name(m.group(2)), "desc": m.group(3).strip().rstrip("。")})
    if not found:
        m = re.match(r"^([^：:]+)[：:](.*)$", t.strip(), re.S)
        if m:
            found.append({"name": clean_name(m.group(1)), "desc": m.group(2).strip().rstrip("。")})
    return found


def parse_content(slug):
    path = os.path.join(BASE, slug, "content.txt")
    with open(path, encoding="utf-8") as f:
        raw = f.read()

    blocks = []
    for part in re.split(r"\n(?=\[\d+\])", raw.strip()):
        m = re.match(r"\[(\d+)\] (TEXT|IMAGE):?\s*(.*)", part, re.S)
        if not m:
            continue
        kind, body = m.group(2), m.group(3).strip()
        if kind == "TEXT":
            blocks.append({"type": "text", "content": body})
        else:
            blocks.append({"type": "image", "file": body.split()[0]})

    full_text = " ".join(b["content"] for b in blocks if b["type"] == "text")
    play_start = re.search(r"玩乐[：:]", full_text)
    tips_start = re.search(
        r"(住宿建议|住宿[：:]|交通指南|交通与住宿|交通[：:]|厦门住宿|花费[：:]|避坑|小贴士|旅行小贴士|人均费用|人均花费)",
        full_text,
    )

    food_text = full_text[: play_start.start()] if play_start else full_text
    foods = extract_foods(food_text)

    spots = []
    current = None
    in_play = False
    in_tips = False
    tips_text = ""

    def flush():
        nonlocal current
        if current:
            spots.append(current)
            current = None

    for b in blocks:
        if b["type"] == "text":
            t = b["content"]
            if TIPS_HEAD.match(t):
                flush()
                in_tips = True
                tips_text = t
                continue
            if in_tips:
                tips_text = (tips_text + " " + t).strip()
                continue
            if "玩乐" in t and not in_play:
                in_play = True
                t = re.split(r"玩乐[：:]", t, 1)[-1].strip()
            if not in_play:
                continue
            entries = parse_spots_from_text(t)
            for i, entry in enumerate(entries):
                if i > 0 or (current and current.get("images")):
                    flush()
                if current and not current.get("images"):
                    current["name"] = entry["name"]
                    current["desc"] = entry["desc"]
                else:
                    current = {"name": entry["name"], "desc": entry["desc"], "images": []}
        else:
            if not in_play or in_tips:
                continue
            img = f"images/web/{os.path.splitext(b['file'])[0]}.jpg"
            if not current:
                current = {"name": "景点", "desc": "", "images": []}
            current["images"].append(img)

    flush()

    spots = [s for s in spots if not any(k in s["name"] for k in NON_SPOT_IN_NAME)]

    if not tips_text.strip() and tips_start:
        tips_text = full_text[tips_start.start() :]
    tips = re.sub(r"\s+", " ", tips_text.strip())
    # readable tips: insert breaks before keywords
    for kw in ["住宿", "交通", "避坑", "花费", "人均", "小贴士", "旅行小贴士"]:
        tips = tips.replace(kw, f"\n\n{kw}")
    tips = tips.strip()
    return {"foods": foods[:40], "spots": spots, "tips": tips}


def esc(s):
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def render_city(city, data):
    slug = city["slug"]
    foods_html = ""
    for f in data["foods"]:
        foods_html += f"""
        <div class="food-card">
          <h3>{esc(f['name'])}</h3>
          <p>{esc(f['desc'])}</p>
        </div>"""

    spots_html = ""
    for s in data["spots"]:
        imgs = s.get("images") or []
        if len(imgs) >= 2:
            inner = "".join(
                f'<img src="{esc(i)}" alt="{esc(s["name"])}" loading="lazy" />'
                for i in imgs[:2]
            )
            img_html = f'<div class="spot-img dual">{inner}</div>'
        elif len(imgs) == 1:
            img_html = f'<div class="spot-img"><img src="{esc(imgs[0])}" alt="{esc(s["name"])}" loading="lazy" /></div>'
        else:
            img_html = f'<div class="spot-img placeholder"><span>{esc(s["name"][:2])}</span></div>'
        spots_html += f"""
        <article class="spot-card">
          {img_html}
          <div class="spot-body">
            <h3>{esc(s['name'])}</h3>
            <p>{esc(s['desc'])}</p>
          </div>
        </article>"""

    chips = "".join(f'<span class="chip">{esc(c)}</span>' for c in city.get("chips", []))

    hero_img = ""
    for s in data["spots"]:
        if s.get("images"):
            hero_img = s["images"][0]
            break
    hero_bg = f"background-image: url('{esc(hero_img)}');" if hero_img else ""

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(city['name'])}团建攻略</title>
  <link rel="stylesheet" href="../assets/style.css" />
  <style>
    :root {{
      --color-bg: {city['bg']};
      --color-accent: {city['accent']};
      --color-accent-bg: {city['accent_bg']};
      --hero-accent: {city['accent']};
    }}
    .hero-card {{
      {hero_bg}
    }}
  </style>
</head>
<body>
  <nav class="nav">
    <div class="nav-inner">
      <a class="nav-brand" href="../index.html">← 团建目的地</a>
      <a class="nav-link" href="#food">美食</a>
      <a class="nav-link" href="#spots">景点</a>
      <a class="nav-link" href="#tips">实用信息</a>
    </div>
  </nav>

  <header class="hero">
    <div class="hero-card">
      <div class="hero-overlay" style="background: linear-gradient(135deg, {city['accent']}d4 0%, {city['accent']}a8 42%, rgba(0,0,0,0.58) 100%);"></div>
      <div class="hero-content">
        <div class="hero-eyebrow">公司团建 · {esc(city['name'])}</div>
        <h1>{esc(city['name'])}攻略</h1>
        <p class="hero-desc">{esc(city['tagline'])}</p>
        <div class="hero-stats">
          <div class="hero-stat">
            <span class="stat-label">旅行计划</span>
            <span class="stat-value">{esc(city['plan'])}</span>
          </div>
          <div class="hero-stat">
            <span class="stat-label">出行方式</span>
            <span class="stat-value">{esc(city['transport'])}</span>
          </div>
          <div class="hero-stat">
            <span class="stat-label">人均预算</span>
            <span class="stat-value">{esc(city['budget'])}</span>
          </div>
        </div>
      </div>
    </div>
  </header>

  <main class="container">
    <section id="food" class="section">
      <div class="section-header">
        <h2>特色美食</h2>
        <p>来自团建方案文档</p>
      </div>
      <div class="food-grid">{foods_html}</div>
    </section>

    <section id="spots" class="section">
      <div class="section-header">
        <h2>必去景点</h2>
        <p>文档原图配套</p>
      </div>
      <div class="spot-grid">{spots_html}</div>
    </section>

    <section id="tips" class="section">
      <div class="section-header">
        <h2>实用信息</h2>
        <p>交通 · 住宿 · 预算 · 避坑</p>
      </div>
      <div class="tips-card"><p style="white-space:pre-line">{esc(data['tips'])}</p></div>
    </section>
  </main>

  <footer class="footer">数据来源：团建方案 Word 文档 · {esc(city['name'])}</footer>
  <script src="../assets/nav.js"></script>
</body>
</html>"""


def render_index(cities_data):
    cards = ""
    for city in CITIES:
        d = cities_data[city["slug"]]
        hero_img = ""
        if d["spots"] and d["spots"][0].get("images"):
            hero_img = d["spots"][0]["images"][0]
        cards += f"""
    <a class="city-card" href="{city['slug']}/index.html" style="--card-accent:{city['accent']};--card-accent-bg:{city['accent_bg']}">
      <div class="city-cover">{f'<img src="{city["slug"]}/{hero_img}" alt="{city["name"]}" loading="lazy" />' if hero_img else f'<span class="city-initial">{city["name"][:2]}</span>'}
      </div>
      <div class="city-body">
        <h2>{city['name']}</h2>
        <p>{city['tagline']}</p>
        <div class="city-meta">{city['plan']} · {city['transport']} · {len(d['foods'])} 道美食 · {len(d['spots'])} 个景点</div>
        <span class="city-cta">查看攻略 →</span>
      </div>
    </a>"""

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>团建旅游目的地</title>
  <link rel="stylesheet" href="assets/style.css" />
  <style>
    body {{ background: #F5F3EF; }}
    .home-hero {{
      max-width: 1200px; margin: 32px auto 8px; padding: 0 16px;
      text-align: center;
    }}
    .home-hero h1 {{ font-size: clamp(28px, 5vw, 40px); margin-bottom: 8px; }}
    .home-hero p {{ color: var(--color-text-secondary); }}
    .city-grid {{
      max-width: 1200px; margin: 24px auto 48px; padding: 0 16px;
      display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
      gap: 20px;
    }}
    .city-card {{
      display: block; text-decoration: none; color: inherit;
      background: var(--color-surface); border-radius: var(--radius-lg);
      overflow: hidden; border: 1px solid var(--color-border-light);
      box-shadow: var(--shadow-sm); transition: transform .2s, box-shadow .2s;
    }}
    .city-card:hover {{ transform: translateY(-4px); box-shadow: var(--shadow-md); }}
    .city-cover {{
      height: 180px; overflow: hidden; background: var(--card-accent-bg);
      display: flex; align-items: center; justify-content: center;
    }}
    .city-cover img {{ width: 100%; height: 100%; object-fit: cover; }}
    .city-initial {{ font-size: 48px; font-weight: 700; color: var(--card-accent); opacity: .5; }}
    .city-body {{ padding: 20px; }}
    .city-body h2 {{ font-size: 22px; margin-bottom: 6px; color: var(--card-accent); }}
    .city-body p {{ font-size: 14px; color: var(--color-text-secondary); margin-bottom: 12px; line-height: 1.6; }}
    .city-meta {{ font-size: 12px; color: var(--color-text-caption); margin-bottom: 12px; }}
    .city-cta {{ font-size: 14px; font-weight: 600; color: var(--card-accent); }}
  </style>
</head>
<body>
  <div class="home-hero">
    <h1>团建旅游目的地</h1>
    <p>点击城市卡片，查看对应团建攻略（美食 · 景点 · 实用信息）</p>
  </div>
  <div class="city-grid">{cards}</div>
  <footer class="footer">内容均来自团建方案 Word 文档 · 2026</footer>
</body>
</html>"""


SHARED_CSS = """:root {
  --color-bg: #F2F0EB;
  --color-surface: #FFFFFF;
  --color-surface-alt: #FAF9F6;
  --color-border: #E5E2DC;
  --color-border-light: #F0EDE8;
  --color-text-primary: #1A1A1A;
  --color-text-secondary: #888580;
  --color-text-caption: #AAA69F;
  --color-accent: #D4521A;
  --color-accent-bg: #FAE8DE;
  --font-family: -apple-system, "PingFang SC", "Helvetica Neue", sans-serif;
  --font-size-heading: 28px;
  --font-size-subheading: 18px;
  --font-size-body: 15px;
  --font-size-caption: 12px;
  --font-weight-heavy: 700;
  --font-weight-medium: 500;
  --space-sm: 16px;
  --space-md: 24px;
  --space-lg: 32px;
  --radius-md: 12px;
  --radius-lg: 16px;
  --shadow-sm: 0 1px 3px rgba(0,0,0,0.05);
  --shadow-md: 0 4px 20px rgba(0,0,0,0.08);
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: var(--font-family); background: var(--color-bg); color: var(--color-text-primary); line-height: 1.6; font-size: var(--font-size-body); }
.nav { position: sticky; top: 0; z-index: 100; background: rgba(255,255,255,.96); backdrop-filter: blur(10px); border-bottom: 1px solid var(--color-border-light); }
.nav-inner { max-width: 1200px; margin: 0 auto; padding: 0 16px; display: flex; gap: 8px; overflow-x: auto; }
.nav-brand, .nav-link { padding: 16px 8px; text-decoration: none; font-size: 15px; white-space: nowrap; }
.nav-brand { font-weight: 700; color: var(--color-accent); }
.nav-link { color: var(--color-text-secondary); border-bottom: 2px solid transparent; }
.nav-link:hover, .nav-link.active { color: var(--color-accent); border-bottom-color: var(--color-accent); }
.hero { max-width: 1200px; margin: 24px auto; padding: 0 16px; }
.hero-card {
  position: relative; color: #fff; border-radius: var(--radius-lg);
  min-height: 300px; box-shadow: var(--shadow-md); overflow: hidden;
  background-size: cover; background-position: center;
  background-color: var(--color-accent);
}
.hero-overlay {
  position: absolute; inset: 0;
}
.hero-content { position: relative; z-index: 1; padding: 36px 32px; }
.hero-eyebrow { display: inline-block; background: rgba(255,255,255,.2); border: 1px solid rgba(255,255,255,.25); border-radius: 999px; padding: 6px 12px; font-size: 12px; margin-bottom: 12px; }
.hero h1 { font-size: clamp(26px, 5vw, 36px); margin-bottom: 8px; text-shadow: 0 2px 12px rgba(0,0,0,.25); }
.hero-desc { opacity: .95; margin-bottom: 20px; max-width: 640px; font-size: 15px; text-shadow: 0 1px 8px rgba(0,0,0,.2); }
.hero-stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; max-width: 620px; }
.hero-stat {
  background: rgba(255,255,255,0.14); backdrop-filter: blur(10px);
  border: 1px solid rgba(255,255,255,0.28); border-radius: 10px; padding: 14px 16px;
}
.stat-label { display: block; font-size: 11px; opacity: 0.88; margin-bottom: 4px; letter-spacing: 0.04em; }
.stat-value { display: block; font-size: 15px; font-weight: 600; line-height: 1.3; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.chip { background: rgba(255,255,255,.16); border-radius: 999px; padding: 6px 12px; font-size: 13px; }
@media (max-width: 640px) {
  .hero-stats { grid-template-columns: 1fr; max-width: 100%; }
  .hero-content { padding: 28px 20px; }
}
.container { max-width: 1200px; margin: 0 auto; padding: 0 16px 48px; }
.section { margin-bottom: 32px; }
.section-header { margin-bottom: 20px; }
.section-header h2 { font-size: var(--font-size-heading); margin-bottom: 4px; }
.section-header p { color: var(--color-text-secondary); font-size: 14px; }
.food-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 16px; }
.food-card { background: var(--color-surface); border: 1px solid var(--color-border-light); border-radius: var(--radius-md); padding: 20px; }
.food-card h3 { font-size: 16px; margin-bottom: 6px; color: var(--color-accent); }
.food-card p { font-size: 13px; color: var(--color-text-secondary); }
.spot-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 16px; }
.spot-card { background: var(--color-surface); border-radius: var(--radius-md); overflow: hidden; border: 1px solid var(--color-border-light); box-shadow: var(--shadow-sm); }
.spot-img { height: 200px; overflow: hidden; background: var(--color-surface-alt); }
.spot-img img { width: 100%; height: 100%; object-fit: cover; display: block; }
.spot-img.dual { display: grid; grid-template-columns: 1fr 1fr; gap: 2px; }
.spot-img.placeholder { display: flex; align-items: center; justify-content: center; font-size: 32px; font-weight: 700; color: var(--color-accent); opacity: .4; }
.spot-body { padding: 20px; }
.spot-body h3 { font-size: 18px; margin-bottom: 8px; }
.spot-body p { font-size: 14px; color: var(--color-text-secondary); }
.tips-card { background: var(--color-surface); border: 1px solid var(--color-border-light); border-radius: var(--radius-md); padding: 24px; line-height: 1.8; font-size: 14px; color: var(--color-text-secondary); }
.footer { text-align: center; padding: 24px; font-size: 12px; color: var(--color-text-caption); border-top: 1px solid var(--color-border-light); }
@media (max-width: 768px) { .spot-grid, .food-grid { grid-template-columns: 1fr; } }
"""

NAV_JS = """document.querySelectorAll('.nav-link[href^="#"]').forEach(link => {
  link.addEventListener('click', e => {
    document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
    link.classList.add('active');
  });
});
const sections = [...document.querySelectorAll('section[id]')];
window.addEventListener('scroll', () => {
  let cur = '';
  sections.forEach(s => { if (scrollY >= s.offsetTop - 80) cur = s.id; });
  document.querySelectorAll('.nav-link').forEach(a => {
    a.classList.toggle('active', a.getAttribute('href') === '#' + cur);
  });
});
"""


def main():
    os.makedirs(os.path.join(BASE, "assets"), exist_ok=True)
    with open(os.path.join(BASE, "assets", "style.css"), "w", encoding="utf-8") as f:
        f.write(SHARED_CSS)
    with open(os.path.join(BASE, "assets", "nav.js"), "w", encoding="utf-8") as f:
        f.write(NAV_JS)

    all_data = {}
    for city in CITIES:
        data = parse_content(city["slug"])
        all_data[city["slug"]] = data
        out = os.path.join(BASE, city["slug"], "index.html")
        with open(out, "w", encoding="utf-8") as f:
            f.write(render_city(city, data))
        print(city["slug"], len(data["foods"]), "foods", len(data["spots"]), "spots")

    with open(os.path.join(BASE, "index.html"), "w", encoding="utf-8") as f:
        f.write(render_index(all_data))
    print("index.html done")


if __name__ == "__main__":
    main()
