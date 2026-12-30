"""Imports and refreshes prices from suppliers whose terms do not forbid automated collection.

A price is taken only when product, size and price are all unambiguous. Anything else is skipped.
A supplier that fails keeps its old rows, so one broken site never breaks the build.
"""
import csv, datetime as dt, gzip, html, json, os, re, time, urllib.parse, urllib.request, urllib.robotparser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRODUCTS = os.path.join(ROOT, "data", "products.csv")
CATALOG = os.path.join(ROOT, "data", "catalog.csv")
UA = "SoapSupplyPrices/1.0 (+https://soap-supplies-au.pages.dev; support@luvoratech.com.au)"
TODAY = dt.date.today().isoformat()

SIZE = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)[\s-]*(millilitres?|mls?|litres?|ltrs?|lt|l|kilograms?|kilos?|kgs?|grams?|gms?|g)\b", re.I)
DESCRIPTORS = ["extra virgin", "unrefined", "refined", "virgin", "cold pressed", "pomace", "deodorised"]
FILLER = r"\b(pure|premium|natural|bulk|cosmetic|food|grade|pearls?|flakes?|micropearls?|beads?)\b"


def size_of(text):
    """(value, unit) when the text names exactly one size, otherwise None. Multipacks are refused."""
    if re.search(r"\d\s*x\s*\d", text, re.I):
        return None
    found = set()
    for number, word in SIZE.findall(text):
        w = word.lower()
        unit = "ml" if w.startswith("m") else "kg" if w.startswith("k") else "g" if w.startswith("g") else "l"
        found.add((float(number), unit))
    return found.pop() if len(found) == 1 else None


def load_catalog():
    with open(CATALOG, encoding="utf-8-sig", newline="") as f:
        return {a: (r["category"], r["product"]) for r in csv.DictReader(f) for a in r["aliases"].split("|")}


def match(title, catalog):
    """(category, product name) for an exact catalogue match, otherwise None."""
    t = html.unescape(title)
    t = re.sub(r"\((?:[A-Z][a-z]+ [a-z]{3,}|[A-Z][a-z]+ spp)[^)]*\)", " ", t)  # botanical name
    t = re.sub(r"(?i)\bprice drop\b|\bNF\b|\bBP\b", " ", t)
    t = SIZE.sub(" ", t.lower())
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    organic = "certified organic" if "certified organic" in t else "organic" if re.search(r"\borganic\b", t) else ""
    t = re.sub(r"\b(certified )?organic\b", " ", t)
    words = []
    for d in DESCRIPTORS:
        if re.search(rf"\b{d}\b", t):
            words.append(d)
            t = re.sub(rf"\b{d}\b", " ", t)
    t = " ".join(re.sub(FILLER, " ", t).split())
    if t not in catalog:
        return None
    category, name = catalog[t]
    if name.startswith("Caustic"):
        return category, name
    extra = " ".join(words + ([organic] if organic else []))
    return category, f"{name}, {extra}" if extra else name


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as res:
        data = res.read()
        headers = res.headers
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    return data.decode("utf-8", "replace"), headers


def robots_for(base):
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(get(base + "/robots.txt")[0].splitlines())
    return rp


def item(cat_name, url, price, size, in_stock):
    return {"category": cat_name[0], "product": cat_name[1], "url": url, "price_aud": f"{price:.2f}",
            "size_value": f"{size[0]:g}", "unit": size[1], "status": "sold_out" if not in_stock else "pickup" if "pick-up" in url else "ok"}


def range_products(catalog):
    base = "https://www.rangeproducts.com.au"
    rp, out = robots_for(base), []
    for kind in ("variation", "simple"):
        page, pages = 1, 1
        while page <= pages:
            url = f"{base}/wp-json/wc/store/v1/products?type={kind}&per_page=100&page={page}"
            if not rp.can_fetch(UA, url):
                raise RuntimeError("robots.txt does not allow the product feed")
            text, headers = get(url)
            pages = int(headers.get("X-WP-TotalPages") or 1)
            for p in json.loads(text):
                prices = p["prices"]
                label = p.get("variation") or ""
                if prices["currency_code"] != "AUD" or "," in label:
                    continue
                found = match(p["name"], catalog)
                size = size_of(label if kind == "variation" else p["name"])
                price = int(prices["price"]) / 10 ** prices["currency_minor_unit"]
                if found and size and price > 0:
                    out.append(item(found, p["permalink"], price, size, p["is_in_stock"]))
            page += 1
            time.sleep(1)
    return out


def sitemap_shop(base, sitemap, delay, read_page):
    def fetch(catalog):
        rp, out = robots_for(base), []
        urls = [html.unescape(u) for u in re.findall(r"<loc>([^<]+)</loc>", get(sitemap)[0])]
        wanted = []
        for u in urls:
            slug = urllib.parse.urlparse(u).path.strip("/").split("/")[-1].replace("-", " ")
            if match(slug, catalog):
                wanted.append(u)
        print(f"  {len(wanted)} product pages to check")
        for u in wanted:
            if not rp.can_fetch(UA, u):
                continue
            time.sleep(delay)
            try:
                got = read_page(get(u)[0])
            except Exception as ex:
                print("  skipped", u, ex)
                continue
            if got:
                title, price, in_stock = got
                slug = urllib.parse.urlparse(u).path.strip("/").split("/")[-1].replace("-", " ")
                found, size = match(title, catalog), size_of(title)
                if found and size and price > 0:
                    out.append(item(found, u, price, size, in_stock))
        return out
    return fetch


def meta(page, prop):
    m = re.search(rf'<meta[^>]*property="{prop}"[^>]*content="([^"]*)"', page)
    return html.unescape(m.group(1)) if m else None


def read_aussie_soap(page):
    title, price = meta(page, "og:title"), meta(page, "product:price:amount")
    if not title or not price or meta(page, "product:price:currency") != "AUD":
        return None
    if "data-product-attribute-value" in page:  # options change the price, so it is ambiguous
        return None
    return title, float(price), "outofstock" not in meta(page, "og:availability").lower() if meta(page, "og:availability") else True


def read_green_living(page):
    model = re.search(r'name="model" value="([^"]*)"', page)  # names the size the shown price is for
    title = html.unescape(model.group(1)) if model else None
    prices = re.findall(r'<div class="h1" itemprop="price" content="([\d.]+)"', page)
    stock = re.search(r'itemprop="availability" content="http://schema.org/(\w+)"', page)
    if not title or len(prices) != 1 or not stock:
        return None
    return title, float(prices[0]), stock.group(1) == "InStock"


SUPPLIERS = {
    "Range Products (Perth WA)": range_products,
    "Aussie Soap Supplies": sitemap_shop("https://aussiesoapsupplies.com.au",
        "https://aussiesoapsupplies.com.au/xmlsitemap.php?type=products&page=1", 10, read_aussie_soap),
    "Green Living Australia": sitemap_shop("https://www.greenlivingaustralia.com.au",
        "https://www.greenlivingaustralia.com.au/sitemap_1.xml.gz", 2, read_green_living),
}


def key(r):
    base = {"g": ("g", 1), "kg": ("g", 1000), "ml": ("ml", 1), "l": ("ml", 1000)}[r["unit"].lower()]
    return r["url"].split("?")[0].rstrip("/"), base[0], round(float(r["size_value"]) * base[1], 3)


def merge(rows, supplier, fetched):
    """Updates rows in place with one supplier's fresh data. Returns the merged list."""
    fresh = {key(r): r for r in fetched}
    names = {r["url"].split("?")[0].rstrip("/"): (r["category"], r["product"]) for r in rows if r["supplier"] == supplier}
    for row in rows:
        if row["supplier"] != supplier:
            continue
        new = fresh.pop(key(row), None)
        if new is None:
            if row["auto"] == "yes":
                row["source"] = "gone"
            continue
        old, price = float(row["price_aud"] or 0), float(new["price_aud"])
        if row["source"] in ("page", "review") and old and abs(price - old) / old > .3:
            row["source"] = "review"
            print(f"  REVIEW {row['product']} {old} -> {price}: held back until checked by hand")
            continue
        row.update(price_aud=new["price_aud"], status=new["status"], source="page", checked=TODAY, auto="yes", note="")
    for new in fresh.values():
        url = new["url"].split("?")[0].rstrip("/")
        if url in names:
            new["category"], new["product"] = names[url]
        rows.append({**new, "supplier": supplier, "note": "", "source": "page", "checked": TODAY, "auto": "yes"})
    return rows


def main():
    catalog = load_catalog()
    with open(PRODUCTS, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fields, rows = reader.fieldnames, list(reader)
    for supplier, fetch in SUPPLIERS.items():
        print(supplier)
        try:
            fetched = list({key(r): r for r in fetch(catalog)}.values())
            had = sum(1 for r in rows if r["supplier"] == supplier and r["auto"] == "yes" and r["source"] == "page")
            if not fetched or len(fetched) < had / 2:
                raise RuntimeError(f"only {len(fetched)} prices found, had {had}")
        except Exception as ex:
            print("  FAILED, old rows kept:", ex)
            continue
        rows = merge(rows, supplier, fetched)
        print(f"  {len(fetched)} prices read")
    tmp = PRODUCTS + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, PRODUCTS)


if __name__ == "__main__":
    main()
