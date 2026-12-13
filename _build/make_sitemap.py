"""Generate site/sitemap.xml from every rendered page. Canonical URL forms:
no trailing slash except the root (matches the pages' own canonical tags)."""
import datetime
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
ORIGIN = "https://nestlingdental.com"

urls = []
for page in sorted(SITE.rglob("index.html")):
    rel = page.parent.relative_to(SITE).as_posix()
    urls.append(ORIGIN + "/" if rel == "." else f"{ORIGIN}/{rel}")

today = datetime.date.today().isoformat()
items = "\n".join(
    f"  <url><loc>{u}</loc><lastmod>{today}</lastmod></url>" for u in urls
)
(SITE / "sitemap.xml").write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    f"{items}\n</urlset>\n"
)
print(f"sitemap: {len(urls)} urls")
