"""Refreshes rows marked auto=yes from the product page's structured data (JSON-LD).
Set auto=yes only where the supplier's terms allow it. A row is updated only when the page
gives exactly one AUD price; changes above 30% are reported, not applied."""
import csv, datetime as dt, json, os, re, urllib.request
PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "products.csv")

def offers(node):
    if isinstance(node, dict):
        if "price" in node and node.get("priceCurrency") == "AUD": yield float(node["price"])
        for v in node.values(): yield from offers(v)
    elif isinstance(node, list):
        for v in node: yield from offers(v)

def price_of(url):
    req = urllib.request.Request(url, headers={"User-Agent": "SoapSupplyPrices/1.0 (support@luvoratech.com.au)"})
    page = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    found = set()
    for block in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', page, re.S):
        try: found.update(offers(json.loads(block)))
        except ValueError: pass
    if len(found) != 1: raise ValueError(f"{len(found)} prices on page, check by hand")
    return found.pop()

def main():
    with open(PATH, encoding="utf-8-sig", newline="") as f: rows = list(csv.DictReader(f))
    done = 0
    for r in rows:
        if r["auto"] != "yes": continue
        try:
            new, old = price_of(r["url"]), float(r["price_aud"])
            if abs(new - old) / old > .3: print("REVIEW", r["supplier"], r["product"], old, "->", new); continue
            r.update(price_aud=f"{new:.2f}", checked=dt.date.today().isoformat(), source="page"); done += 1
        except Exception as ex: print("skip", r["url"], ex)
    with open(PATH, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
    print(done, "rows refreshed")

if __name__ == "__main__": main()
