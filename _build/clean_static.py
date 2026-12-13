"""Turn a rendered-SPA snapshot into a clean, self-contained raw-HTML page.

Follows the urgentcareofnewark pattern's spirit: the output is plain HTML + local
assets, no framework, no client-side rendering. Per page:
  - strip every <script> (React bundle, trackers) and <noscript>
  - head rebuilt: real <title>, meta description, canonical to the FINAL domain,
    optional noindex (staging builds), charset/viewport kept
  - all external assets (css/img/fonts incl. url() refs inside css) downloaded to
    site/assets/ and references rewritten to local paths
  - booking links (/appointment, dentostack booking) -> our booking page
  - internal links kept as-is (same URL structure as today)

Usage: python3 _build/clean_static.py <route> [...]   routes like: home page__root-canal-treatment
       python3 _build/clean_static.py --all
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import re
import sys
import urllib.parse
import urllib.request

from bs4 import BeautifulSoup

ROOT = pathlib.Path(__file__).resolve().parent.parent
SNAP = ROOT / "snapshots" / "html"
OUT = ROOT / "site"
ASSETS = OUT / "assets" / "ext"
FINAL_ORIGIN = "https://nestlingdental.com"
BOOKING_URL = "https://app.glace.sh/book/nestlingdental"
STAGING_NOINDEX = False  # PRODUCTION BUILD (cutover): pages are indexable

UA = {"User-Agent": "Mozilla/5.0"}
_asset_cache: dict[str, str] = {}


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=25).read()


def localize(url: str) -> str | None:
    """Download an asset once; return its local site-relative path."""
    url = url.split("#")[0]
    if not url or url.startswith("data:"):
        return None
    if url.startswith("//"):
        url = "https:" + url
    if url.startswith("/"):
        url = FINAL_ORIGIN + url
    if not url.startswith("http"):
        return None
    if url in _asset_cache:
        return _asset_cache[url]
    path = urllib.parse.urlparse(url).path
    ext = pathlib.Path(path).suffix.lower() or ".bin"
    name = hashlib.sha1(url.encode()).hexdigest()[:14] + ext
    dest = ASSETS / name
    rel = "/assets/ext/" + name
    if not dest.exists():
        try:
            data = fetch(url)
        except Exception as exc:
            print(f"    asset FAIL {url[:90]} :: {exc}")
            _asset_cache[url] = url  # keep original ref rather than break the page
            return None
        if ext == ".css":
            css = data.decode("utf-8", "replace")
            css = re.sub(
                r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)",
                lambda m: f"url({localize(urllib.parse.urljoin(url, m.group(1))) or m.group(1)})",
                css,
            )
            data = css.encode()
        dest.write_bytes(data)
    _asset_cache[url] = rel
    return rel


_DESCRIPTIONS = json.loads((ROOT / "_build" / "descriptions.json").read_text())
_EXPORT_PAGES = ROOT / "export" / "pages"


def _exported_description(slug: str) -> str | None:
    f = _EXPORT_PAGES / f"{slug}.json"
    if not f.exists():
        return None
    d = (json.loads(f.read_text()).get("description") or "").strip()
    return d if 110 <= len(d) <= 165 else None


def title_desc_for(route: str, soup: BeautifulSoup) -> tuple[str, str]:
    h1 = soup.find(["h1", "h2"])
    head = (h1.get_text(" ", strip=True) if h1 else "").strip()
    base = "Nestling Dental Trend Zone Clinic"
    area = "AECS Layout, Marathahalli, Bengaluru"
    if route == "home":
        return f"{base} | Pediatric & Family Dentist, {area}", (
            "Pediatric-led family dental clinic in AECS Layout, Marathahalli, Bengaluru. "
            "Kids' dentistry, braces and aligners, root canal, implants. Open 7 days."
        )
    page_title = head or route.split("__")[-1].replace("-", " ").title()
    title = f"{page_title} | {base}, {area.split(',')[0]}"
    slug = route.split("__")[-1]
    # Hand-written first, then DentoStack's own when it was already good,
    # then the auto-cut as last resort.
    manual = _DESCRIPTIONS.get(route) or _DESCRIPTIONS.get(slug)
    if manual:
        return title, manual
    exported = _exported_description(slug) if route.startswith("page__") else None
    if exported:
        return title, exported
    text = soup.get_text(" ", strip=True)
    desc = re.sub(r"\s+", " ", text)[:300]
    cut = desc[:157]
    cut = cut[: cut.rfind(" ")] + "…" if len(desc) > 157 else desc
    return title, cut


def clean(route: str) -> None:
    src = SNAP / f"{route}.html"
    html = src.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup.find_all(["script", "noscript"]):
        tag.decompose()
    # SPA leftovers the audit flagged: broken manifest reference, staff Dashboard
    # link in the public nav (points at the old vendor's login).
    for tag in soup.find_all("link", href=True):
        if "manifest" in tag["href"]:
            tag.decompose()
    for a in soup.find_all("a", href=True):
        href = a["href"].lower()
        # The staff "Dashboard" nav link (vendor login) goes; a LIGHTBOX link to
        # /dashboard/resource/... (gallery full-size images) is content and stays —
        # its target gets localized like any asset, so clicking opens our copy.
        if "/dashboard/resource/" in href:
            new = localize(a["href"])
            if new:
                a["href"] = new
        elif "/dashboard" in href:
            holder = a.find_parent("li") or a
            holder.decompose()
    for tag in soup.find_all("iframe"):
        s = str(tag.get("src") or "")
        if "dentostack" in s:
            tag.decompose()

    # head rebuild
    path = "/" if route == "home" else "/" + route.replace("__", "/")
    title, desc = title_desc_for(route, soup)
    if soup.title:
        soup.title.string = title
    else:
        t = soup.new_tag("title"); t.string = title
        (soup.head or soup).append(t)
    for sel, attrs in (("meta[name=description]", {"name": "description"}),
                       ("link[rel=canonical]", {"rel": "canonical"})):
        for old in soup.select(sel):
            old.decompose()
    m = soup.new_tag("meta", attrs={"name": "description", "content": desc})
    soup.head.append(m)
    c = soup.new_tag("link", rel="canonical", href=FINAL_ORIGIN + path)
    soup.head.append(c)
    if STAGING_NOINDEX:
        soup.head.append(soup.new_tag("meta", attrs={"name": "robots", "content": "noindex"}))

    # Static-build overrides: the source site reveals sections on scroll (wow.js) and
    # drives sliders with JS; with scripts stripped, content must simply be visible.
    # Glace website analytics (the portal's Website module reads this site id).
    if not soup.find("script", attrs={"data-site": True}):
        tag = soup.new_tag("script", src="https://t.glace.sh/s.js")
        tag.attrs["async"] = ""
        tag.attrs["data-site"] = "30069b8f2b03ec63"
        soup.head.append(tag)

    ov = soup.new_tag("style")
    ov.string = (
        ".wow{visibility:visible!important;opacity:1!important;"
        "animation:none!important;transform:none!important}"
        ".owl-nav,.owl-dots{pointer-events:none}"
    )
    soup.head.append(ov)

    # assets
    for tag, attr in (("link", "href"), ("img", "src"), ("source", "src"), ("source", "srcset")):
        for el in soup.find_all(tag):
            v = el.get(attr)
            if not v:
                continue
            if tag == "link" and "stylesheet" not in (el.get("rel") or []) and "icon" not in (el.get("rel") or []):
                continue
            new = localize(v)
            if new:
                el[attr] = new
    for el in soup.find_all(style=True):
        el["style"] = re.sub(
            r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)",
            lambda m: f"url({localize(m.group(1)) or m.group(1)})",
            el["style"],
        )

    # one H1 per page (audit: homepage had three): keep the first, demote the rest
    h1s = soup.find_all("h1")
    for extra in h1s[1:]:
        extra.name = "h2"

    # alt-text backfill (audit: 134 of 188 content images had none): a descriptive
    # default beats empty; a human pass can refine wording later.
    page_label = (h1s[0].get_text(" ", strip=True)[:70] if h1s else "Nestling Dental")
    n_alt = 0
    for img in soup.find_all("img"):
        if not (img.get("alt") or "").strip():
            img["alt"] = f"{page_label} — Nestling Dental Trend Zone Clinic"
            n_alt += 1

    # booking links -> ours
    for a in soup.find_all("a", href=True):
        h = a["href"]
        if "/appointment" in h or "book-appointment" in h or "dentostack" in h and "book" in h:
            a["href"] = BOOKING_URL

    dest = OUT / ("index.html" if route == "home" else route.replace("__", "/") + "/index.html")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(str(soup), encoding="utf-8")
    print(f"  {route} -> {dest.relative_to(ROOT)}  ({dest.stat().st_size//1024} KB)")


if __name__ == "__main__":
    ASSETS.mkdir(parents=True, exist_ok=True)
    args = sys.argv[1:]
    routes = ([p.stem for p in sorted(SNAP.glob('*.html'))] if args == ["--all"] else args)
    for r in routes:
        clean(r)
    print(f"assets localized: {len(list(ASSETS.iterdir()))}")
