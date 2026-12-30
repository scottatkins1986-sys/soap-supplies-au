# Soap Supply Prices AU
- `run.cmd`  build and open on this PC (http://localhost:8080). Needs Python.
- `deploy.cmd`  publish to Cloudflare Pages. Needs Node; first run asks you to log in. If Cloudflare gives a different address, edit BASE_URL.
- Prices: edit data/products.csv (status ok/sold_out/pickup, unit g/kg/ml/l, checked YYYY-MM-DD).
- Only rows with source=page (price read on the supplier's own page) are published. Others stay hidden.
- Affiliate links: add templates in data/suppliers.csv.
- Automatic refresh (optional): public GitHub repo, secrets CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID, variable BASE_URL, and auto=yes on permitted rows.
