"""Intro text, schema.org data and guide pages. Everything is worked out from the price rows."""
import json

GUIDES = [  # (file, nav title, h2, intro, product-name test)
    ("compare-soap-oils.html", "Soap oils and butters compared for cold process",
     "Oils and butters often used in cold process soap, sorted by lowest unit price. Price is only one factor: each oil changes the recipe and needs its own lye amount, so run every recipe through a lye calculator before you make it.",
     lambda n: n.startswith(("Olive oil", "Coconut oil", "Castor oil", "Rice bran oil", "Sunflower oil", "Soybean oil",
                             "Avocado oil", "Sweet almond oil", "Shea butter", "Cocoa butter", "Mango butter"))),
    ("compare-waxes.html", "Waxes compared",
     "Waxes for candles, balms and soap bars, sorted by lowest unit price. Waxes behave differently, so test before swapping one for another.",
     lambda n: n.startswith(("Soy wax", "Beeswax", "Candelilla", "Carnauba"))),
    ("compare-essential-oils.html", "Essential oils compared",
     "Essential oils sorted by lowest unit price. Small bottles usually cost more per 100 mL than large ones. Check the supplier's safety data and safe usage limits before use.",
     lambda n: "essential oil" in n),
    ("compare-clays.html", "Clays and charcoal compared",
     "Cosmetic clays and activated charcoal, sorted by lowest unit price.",
     lambda n: "clay" in n.lower() or n == "Activated charcoal"),
]

def money(v): return f"${v:,.2f}"

def intro(e, name, rows, best):
    """Paragraphs written only from this product's own rows."""
    suppliers = sorted({r["supplier"] for r in rows})
    text = [f"We list {len(rows)} price{'s' if len(rows) != 1 else ''} for {name} from "
            f"{', '.join(suppliers[:-1]) + ' and ' + suppliers[-1] if len(suppliers) > 1 else suppliers[0]}."]
    for basis, b in best.items():
        live = [r for r in rows if r["basis"] == basis and r["status"] == "ok"]
        text.append(f"The lowest listed unit price in stock was {money(b['unit_price'])} per 100 {basis}, "
                    f"for the {b['size_text']} pack at {b['supplier']}, checked {b['date']:%d %B %Y}.")
        small = min(live, key=lambda r: (r["price"] / r["unit_price"], r["unit_price"]))
        if small is not b and small["unit_price"] > b["unit_price"] * 1.05:
            saving = round((1 - b["unit_price"] / small["unit_price"]) * 100)
            text.append(f"The smallest pack in stock ({small['size_text']}, {money(small['price'])}) works out to "
                        f"{money(small['unit_price'])} per 100 {basis}, so the best-value pack is {saving}% cheaper per 100 {basis} before shipping.")
    out = sum(r["status"] == "sold_out" for r in rows)
    if out: text.append(f"{out} of these {'was' if out == 1 else 'were'} sold out when checked.")
    if not best: text.append("None was available to order online when checked.")
    return f"<p>{e(' '.join(text))}</p>"

def script(data):
    return '<script type="application/ld+json">' + json.dumps(data).replace("<", "\\u003c") + "</script>"

def schema(base, name, category, path, cat_path, rows):
    avail = {"ok": "InStock", "sold_out": "OutOfStock", "pickup": "InStoreOnly"}
    product = {"@context": "https://schema.org", "@type": "Product", "name": name, "category": category,
               "offers": {"@type": "AggregateOffer", "priceCurrency": "AUD", "offerCount": len(rows),
                          "lowPrice": f"{min(r['price'] for r in rows):.2f}", "highPrice": f"{max(r['price'] for r in rows):.2f}",
                          "offers": [{"@type": "Offer", "name": f"{name}, {r['size_text']}", "price": f"{r['price']:.2f}",
                                      "priceCurrency": "AUD", "availability": "https://schema.org/" + avail[r["status"]],
                                      "url": r["url"], "seller": {"@type": "Organization", "name": r["supplier"]}} for r in rows]}}
    out = script(product)
    if base:
        trail = [("Home", ""), (category, cat_path), (name, path)]
        out += script({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i, "name": n, "item": f"{base}/{p}"} for i, (n, p) in enumerate(trail, 1)]})
    return out

def guide(e, slug, products, best_of, text, test):
    """One comparison table per basis: cheapest in-stock pack of each matching product."""
    found = {}
    for (_, name), rows in products.items():
        if test(name):
            for basis, r in best_of(rows).items(): found.setdefault(basis, []).append((r["unit_price"], name, r))
    body = f"<p>{e(text)}</p>"
    for basis in sorted(found):
        trs = "".join(f'<tr><td><a href="{slug(n)}.html">{e(n)}</a></td><td><strong>{money(u)}</strong></td>'
                      f'<td>{e(r["size_text"])}, {money(r["price"])}</td><td><small>{e(r["supplier"])}<br>{r["date"]:%d %b %Y}</small></td></tr>'
                      for u, n, r in sorted(found[basis], key=lambda x: x[:2]))
        body += (f'<h3>Sold by {"weight" if basis == "g" else "volume"}</h3><div class="scroll"><table><tr><th>Ingredient</th>'
                 f'<th>Per 100 {basis}</th><th>Best-value pack</th><th>Supplier</th></tr>{trs}</table></div>')
    return body if found else None

def about(e, email):
    return f"""<h2>How this site works</h2>
<h3>Disclosure</h3>
<p>This site is run by Luvora Tech in Western Australia. Luvora Tech also makes SoapTech HQ, the Android app promoted on these pages.
If a supplier link earns us a commission, the page footer says so. Commission does not change the order of prices: tables are sorted by stock status and unit price.</p>
<h3>Where prices come from</h3>
<p>Prices come from suppliers' own product pages and store data, each with the date checked. Some are collected automatically each week and some are checked by hand.
A price is left out when the product or pack size is unclear. Prices exclude shipping.</p>
<h3>Corrections</h3>
<p>Email <a href="mailto:{e(email)}">{e(email)}</a> to correct a price, add your store or ask us to remove it.</p>"""

LABELLING = """<h2>Australian labelling basics for soap and cosmetics</h2>
<p class="card warn"><strong>General information only, not legal advice.</strong> Rules change and there are exceptions. Read the official pages linked below before you sell. Last checked 30 December 2026.</p>
<h3>Ingredient list</h3>
<p>Cosmetics supplied in Australia, including most soaps, fall under the Consumer Goods (Cosmetics) Information Standard 2020.</p>
<ul><li>List ingredients in descending order by mass or volume, with colour additives last. Another option is to list those at 1% or more in descending order, then those under 1% in any order, then colour additives.</li>
<li>Percentages are not required.</li>
<li>Put the list on the container, or on the product if there is no container. If the item is too small or awkwardly shaped, show the list prominently beside it where it is sold.</li></ul>
<p>Source: <a href="https://www.productsafety.gov.au/business/search-mandatory-standards/cosmetics-ingredients-labelling-mandatory-standard">Product Safety Australia</a></p>
<h3>Weight and your details</h3>
<ul><li>Pre-packaged goods need the net quantity (without packaging) on the main display panel, in units such as g, kg, mL or L.</li>
<li>Goods packed in Australia need the name and Australian street address of the packer, or of who they were packed for. A PO box, email or website is not enough.</li>
<li>Soap loses moisture after packing. Allow for that loss when you state the weight. The guide explains the special rules for soap marked "mass when packed".</li></ul>
<p>Source: <a href="https://industry.gov.au/publications/guide-sale-pre-packaged-goods">Guide to the sale of pre-packaged goods</a></p>
<h3>Claims</h3>
<p>What you say about a product affects how it is regulated. A product presented as treating or preventing a condition may be a therapeutic good, with much stricter rules.</p>
<p>Source: <a href="https://www.tga.gov.au/resources/guidance/determining-if-your-product-cosmetic-or-therapeutic-good">Therapeutic Goods Administration</a></p>
<h3>Registering with AICIS</h3>
<p>If you make or import soap or cosmetics to sell, you may need to register your business with the Australian Industrial Chemicals Introduction Scheme, depending on your ingredients and where you buy them. Some soap makers are exempt.</p>
<p>Source: <a href="https://www.industrialchemicals.gov.au/node/257">AICIS information for soap makers</a></p>"""
