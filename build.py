"""Builds the static site from data/*.csv into site/. Run: python build.py"""
import csv, datetime as dt, html, os, re, shutil, sys
from urllib.parse import quote
import seo

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "site")
SITE = "Soap Supply Prices AU"
BASE_URL = os.environ.get("BASE_URL", "").rstrip("/")
APP_URL = "https://play.google.com/store/apps/details?id=com.atkins.batchguardpro"
EMAIL = "support@luvoratech.com.au"
STALE_DAYS = 30
UNITS = {"g": ("g", 1), "kg": ("g", 1000), "ml": ("mL", 1), "l": ("mL", 1000)}
# unit_price is always per 100 g or per 100 mL

def e(s): return html.escape(str(s))
def slug(s): return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
def money(v): return f"${v:,.2f}"
def read(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def load():
    aff = {r["supplier"]: r["affiliate_link_template"] for r in read("suppliers.csv")}
    rows, errors, today = read("products.csv"), [], dt.date.today()
    for n, r in enumerate(rows, 2):
        try:
            price, size = float(r["price_aud"]), float(r["size_value"])
            basis, factor = UNITS[r["unit"].lower()]
            assert price > 0 and size > 0, "price and size must be above 0"
            assert r["url"].startswith("https://"), "url must start https://"
            assert r["status"] in ("ok", "sold_out", "pickup"), "status: ok, sold_out or pickup"
            checked = dt.date.fromisoformat(r["checked"])
        except (ValueError, KeyError, AssertionError) as ex:
            errors.append(f"products.csv line {n}: {ex!r}"); continue
        t = aff.get(r["supplier"], "")
        r.update(price=price, basis=basis, unit_price=price / (size * factor) * 100,
                 size_text=f'{size:g} {"L" if r["unit"] == "l" else "mL" if r["unit"] == "ml" else r["unit"]}',
                 stale=(today - checked).days > STALE_DAYS, date=checked, aff=bool(t),
                 link=t.replace("{url_encoded}", quote(r["url"], safe="")).replace("{url}", r["url"]) if t else r["url"])
    if errors: sys.exit("BUILD STOPPED\n" + "\n".join(errors))
    # Only prices read from the supplier's own product page are published.
    verified = [r for r in rows if r["source"] == "page"]
    print(f"{len(rows) - len(verified)} unverified rows held back")
    if not verified: sys.exit("BUILD STOPPED: no verified prices")
    return verified

CSS = """:root{--bg:#fbfaf7;--card:#fff;--ink:#1f2421;--mute:#5d665f;--line:#e4e0d8;--acc:#2f6b4f;--best:#e6f3ea;--warn:#8a4b00}
@media(prefers-color-scheme:dark){:root{--bg:#141714;--card:#1d211e;--ink:#e9ede9;--mute:#a3ada5;--line:#323833;--acc:#86cfa9;--best:#21382b;--warn:#f0b35f}}
*{box-sizing:border-box}body{font:16px/1.55 system-ui,sans-serif;background:var(--bg);color:var(--ink);max-width:880px;margin:0 auto;padding:1rem}
a{color:var(--acc)}h1{font-size:1.15rem;margin:0}h2{font-size:1.5rem}nav{display:flex;flex-wrap:wrap;gap:.25rem 1rem;margin:.5rem 0;border-bottom:1px solid var(--line);padding-bottom:.75rem}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:.75rem 1rem;margin:.6rem 0}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid var(--line);padding:.55rem .5rem;text-align:left;vertical-align:top}
.best{background:var(--best)}.off{opacity:.65}small,.mute{color:var(--mute)}.warn{color:var(--warn)}
input{width:100%;font:inherit;padding:.6rem .8rem;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--ink)}
footer{font-size:.85rem;color:var(--mute);margin-top:2rem;border-top:1px solid var(--line)}"""

def page(path, title, desc, body, cats, affiliate, head=""):
    canon = f'<link rel="canonical" href="{BASE_URL}/{"" if path == "index.html" else path[:-5]}">' if BASE_URL else ""
    nav = "".join(f'<a href="{slug(c)}.html">{e(c)}</a>' for c in cats)
    nav += '<a href="guides.html">Guides</a><a href="labelling-basics.html">Labelling</a><a href="about.html">About</a>'
    disc = "Some links are affiliate links; we may earn a commission at no extra cost to you. " if affiliate else "Supplier links are not affiliate links. "
    doc = f"""<!doctype html><html lang="en-AU"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}">{canon}{head}<style>{CSS}</style></head><body>
<header><h1><a href="index.html">{e(SITE)}</a></h1><nav>{nav}</nav></header><main>{body}
<div class="card"><strong>Know your true cost per bar.</strong> SoapTech HQ, our Android app, does lye calculation, batch costing and safety checks.
<br><a href="{APP_URL}">Get SoapTech HQ on Google Play</a></div></main>
<footer><p>{disc}<a href="about.html">How this site works</a>. Prices are in AUD, checked on the date shown, exclude shipping and can change; confirm on the supplier's site. General information only, not safety or legal advice.</p>
<p>A Luvora Tech site. Price wrong, or want your store listed? <a href="mailto:{EMAIL}">{EMAIL}</a></p></footer></body></html>"""
    with open(os.path.join(OUT, path), "w", encoding="utf-8") as f: f.write(doc)

def best_of(rows):
    live = [r for r in rows if r["status"] == "ok"]
    out = {}
    for r in sorted(live, key=lambda r: r["unit_price"]): out.setdefault(r["basis"], r)
    return out

def build():
    rows = load()
    cats = sorted({r["category"] for r in rows})
    products = {}
    for r in rows: products.setdefault((r["category"], r["product"]), []).append(r)
    shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
    cards, urls = {}, [""]
    affiliate = any(r["aff"] for r in rows)
    for (cat, name), rs in sorted(products.items()):
        best = best_of(rs)
        summary = " · ".join(f"from {money(r['unit_price'])} per 100 {b}" for b, r in best.items()) or "none available online"
        cards.setdefault(cat, []).append(f'<div class="card item"><a href="{slug(name)}.html">{e(name)}</a><br><small>{summary}</small></div>')
        tables = ""
        for basis in sorted({r["basis"] for r in rs}):
            body = ""
            for r in sorted((r for r in rs if r["basis"] == basis), key=lambda r: (r["status"] != "ok", r["unit_price"])):
                flags = [{"sold_out": "Sold out when checked", "pickup": "Pickup only"}.get(r["status"], ""), r["note"],
                         "Check is over 30 days old" if r["stale"] else ""]
                flags = "; ".join(dict.fromkeys(f for f in flags if f and not (f.startswith("Pickup") and r["note"].startswith(("Pickup", "In-store")))))
                cls = "best" if r is best.get(basis) else "off" if r["status"] != "ok" else ""
                rel = "nofollow noopener" + (" sponsored" if r["aff"] else "")
                body += (f'<tr class="{cls}"><td><a href="{e(r["link"])}" target="_blank" rel="{rel}">{e(r["supplier"])}</a><br><small class="warn">{e(flags)}</small></td>'
                         f'<td>{e(r["size_text"])}</td><td>{money(r["price"])}</td><td><strong>{money(r["unit_price"])}</strong></td><td><small>{r["date"]:%d %b %Y}</small></td></tr>')
            tables += f'<h3>Sold by {"weight" if basis == "g" else "volume"}</h3><div class="scroll"><table><tr><th>Supplier</th><th>Size</th><th>Price</th><th>Per 100 {basis}</th><th>Checked</th></tr>{body}</table></div>'
        safety = '<p class="card warn">Caustic soda causes severe burns. Wear eye protection and gloves, add it to water (never water to it) and keep it away from children.</p>' if "caustic" in name.lower() else ""
        two = '<p class="mute">Weight and volume are listed separately because 1 L of oil does not weigh 1 kg.</p>' if len({r["basis"] for r in rs}) > 1 else ""
        crumb = f'<p><small><a href="index.html">Home</a> / <a href="{slug(cat)}.html">{e(cat)}</a></small></p>'
        others = [n for c, n in sorted(products) if c == cat]
        i = others.index(name)
        near = (others[i + 1:] + others[:i])[:6]
        related = "".join(f'<li><a href="{slug(n)}.html">{e(n)}</a></li>' for n in near)
        related = f"<h3>More {e(cat.lower())}</h3><ul>{related}</ul>" if near else ""
        related += "".join(f'<p><a href="{f}">{e(t)}</a></p>' for f, t, _, test in seo.GUIDES if test(name))
        low = " and ".join(f"from {money(r['unit_price'])} per 100 {b}" for b, r in best.items())
        desc = f"{name} prices in Australia {low}. Compare {len(rs)} listed prices with dates checked." if low else f"{name} listed prices from Australian suppliers, with dates checked."
        page(f"{slug(name)}.html", f"{name}: prices in Australia", desc,
             f"{crumb}<h2>{e(name)}</h2>{safety}{seo.intro(e, name, rs, best)}{two}{tables}{related}", cats, affiliate,
             seo.schema(BASE_URL, name, cat, slug(name), slug(cat), rs))
        urls.append(slug(name))
    for cat in cats:
        page(f"{slug(cat)}.html", f"{cat}: unit prices in Australia", f"Compare {cat.lower()} prices per 100 g or 100 mL from Australian suppliers.",
             f"<h2>{e(cat)}</h2>{''.join(cards[cat])}", cats, affiliate)
        urls.append(slug(cat))
    links = ""
    for f, title, text, test in seo.GUIDES:
        body = seo.guide(e, slug, products, best_of, text, test)
        if not body: continue
        page(f, f"{title}: Australian prices", text[:155], f"<h2>{e(title)}</h2>{body}", cats, affiliate)
        links += f'<div class="card"><a href="{f}">{e(title)}</a></div>'
        urls.append(f[:-5])
    page("guides.html", "Ingredient price guides", "Side by side unit price comparisons for soap and candle ingredients.", f"<h2>Guides</h2>{links}", cats, affiliate)
    page("labelling-basics.html", "Australian soap and cosmetic labelling basics", "General information on ingredient lists, weight marking, claims and AICIS for Australian soap makers. Not legal advice.", seo.LABELLING, cats, affiliate)
    page("about.html", "How this site works and disclosure", "Who runs this site, where prices come from and how links are handled.", seo.about(e, EMAIL), cats, affiliate)
    urls += ["guides", "labelling-basics", "about"]
    home = ('<p>The real price per 100 g or 100 mL for soap and skincare ingredients from Australian suppliers.</p>'
            '<input id="q" type="search" placeholder="Search ingredients" aria-label="Search ingredients">'
            + "".join(f"<section><h2>{e(c)}</h2>{''.join(cards[c])}</section>" for c in cats)
            + """<script>q.oninput=()=>{const v=q.value.toLowerCase();document.querySelectorAll('section').forEach(s=>{let n=0;s.querySelectorAll('.item').forEach(i=>{const m=i.textContent.toLowerCase().includes(v);i.hidden=!m;n+=m});s.hidden=!n})}</script>""")
    page("index.html", f"{SITE}: compare soap making ingredients", "Compare unit prices for soap and skincare ingredients from Australian suppliers.", home, cats, affiliate)
    robots = "User-agent: *\nAllow: /\n"
    if BASE_URL:
        with open(os.path.join(OUT, "sitemap.xml"), "w") as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                    + "".join(f"<url><loc>{BASE_URL}/{u}</loc></url>" for u in urls) + "</urlset>")
        robots += f"Sitemap: {BASE_URL}/sitemap.xml\n"
    with open(os.path.join(OUT, "robots.txt"), "w") as f: f.write(robots)
    print(f"{len(urls)} pages, {len(rows)} prices -> {OUT}")

if __name__ == "__main__": build()
