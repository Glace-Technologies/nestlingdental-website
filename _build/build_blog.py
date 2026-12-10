"""Stamp the blog from content JSON through the derived templates.

This is the rendering path the future portal publisher calls: a post dict in,
static pages out — post pages, the blog index, per-tag pages, localized images.

  python3 _build/build_blog.py
"""

from __future__ import annotations

import datetime as dt
import html as html_mod
import json
import pathlib
import re
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import clean_static as cs  # asset localizer (writes site/assets/ext)

ROOT = pathlib.Path(__file__).resolve().parent.parent
TPL = ROOT / "_build" / "templates"
OUT = ROOT / "site"
EXPORT = ROOT / "export" / "blog"
ORIGIN = "https://nestlingdental.com"
LOGO_COVER = "/dashboard/resource/clinic/logo"

T = {p.stem: p.read_text() for p in TPL.glob("*.html")}

_BYLINE_HEAD = re.compile(r"\*{0,2}\s*By\s+Dr\.?\s*Pun\w*toya\s+Sahoo", re.I)
_BYLINE_JUNK = re.compile(
    r"^\s*(?:,|\||—|–|-|\.|:|BDS|MDS|Paedodontics|Preventive\s+Dentistry|"
    r"Nestling\s+Dental(?:\s+(?:Trend\s+Zone)?\s*Clinic)?|AECS\s+Layout|"
    r"Bangalore|Bengaluru)\s*",
    re.I,
)


def strip_byline(s: str) -> str:
    out = s or ""
    m = _BYLINE_HEAD.search(out)
    while m:
        rest = out[m.end():]
        while True:
            m2 = _BYLINE_JUNK.match(rest)
            if not m2 or not m2.group(0).strip():
                break
            rest = rest[m2.end():]
        out = out[:m.start()] + rest
        m = _BYLINE_HEAD.search(out)
    return out


def render(t: str, **kw) -> str:
    for k, v in kw.items():
        t = t.replace("{{%s}}" % k, str(v))
    return t


def esc(s) -> str:
    return html_mod.escape(str(s or ""), quote=True)


def clean_title(s: str) -> str:
    return strip_byline(s or "").split("**")[0].strip(" *–-|")


def clean_excerpt(s: str, title: str = "") -> str:
    s = strip_byline(s or "").strip()
    if title and s.lower().startswith(title.lower()[:40]):
        s = s[len(title):].lstrip(" :–-—.")
    return s[:160].rsplit(" ", 1)[0] + "…" if len(s) > 160 else s


def human(iso: str) -> tuple[str, str]:
    d = dt.datetime.fromisoformat(iso)
    return iso, f"{d.day} {d.strftime('%b %Y')}"


def localize_html(body: str) -> str:
    return re.sub(
        r'(src=["\'])(/[^"\']+|https?://[^"\']+)(["\'])',
        lambda m: m.group(1) + (cs.localize(m.group(2)) or m.group(2)) + m.group(3),
        body,
    )


def tag_url(slug: str) -> str:
    return f"/blog/tag/{slug}/"


def tags_li(tags: list[dict]) -> str:
    return "".join(
        f'<li><a class="blog-tag" href="{tag_url(t["slug"])}">{esc(t["name"])}</a></li>'
        for t in tags
    )


def post_slug(p: dict) -> str:
    return str(p.get("url") or "").rstrip("/").split("/")[-1]


def build() -> None:
    idx = json.loads((EXPORT / "index.json").read_text())
    posts = sorted(idx["posts"], key=lambda p: p.get("published_date") or "", reverse=True)
    featured = idx.get("featured") or []
    if isinstance(featured, dict):
        featured = [featured]

    cards, by_tag, tag_names = {}, {}, {}
    for p in posts:
        slug = post_slug(p)
        full = json.loads((EXPORT / f"{slug}.json").read_text())
        author = full.get("author") or {}
        date_iso, date_h = human(full["published_date"])
        raw_cover = full.get("cover") or ""
        # Portal-uploaded images already live in site/assets/ — serve as-is.
        cover = raw_cover if raw_cover.startswith("/assets/") else (cs.localize(raw_cover) or "")
        cover_class = "is-logo" if raw_cover.endswith(LOGO_COVER) else ""
        raw_av = str(author.get("avatar") or "")
        avatar = raw_av if raw_av.startswith("/assets/") else (cs.localize(raw_av) or "")
        tags = full.get("tags") or []
        title = clean_title(full["title"])
        for t in tags:
            by_tag.setdefault(t["slug"], []).append(slug)
            tag_names[t["slug"]] = t["name"]

        desc = (full.get("description") or "").strip()
        if not 110 <= len(desc) <= 165:
            desc = clean_excerpt(full.get("excerpt") or "", title)[:155]

        page = render(
            T["post"],
            meta_title=esc(f"{title} | Nestling Dental Blog"),
            meta_description=esc(desc),
            canonical=f"{ORIGIN}/blog/{slug}",
            title=esc(title),
            author_name=esc(author.get("name") or "Nestling Dental"),
            author_avatar=avatar,
            date_iso=date_iso,
            date_human=date_h,
            reading_time=esc(full.get("reading_time") or "3"),
            body_html=localize_html(full.get("html") or ""),
            tags_html=tags_li(tags),
        )
        dest = OUT / "blog" / slug / "index.html"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(page)

        cards[slug] = render(
            T["blog-card"],
            url=f"/blog/{slug}",
            cover=cover,
            cover_class=cover_class,
            title=esc(title),
            excerpt=esc(clean_excerpt(full.get("excerpt") or "", title)),
            card_tags=tags_li(tags),
            author_name=esc(author.get("name") or ""),
            author_avatar=avatar,
            date_iso=date_iso,
            date_human=date_h,
            reading_time=esc(full.get("reading_time") or "3"),
        )
    print(f"posts: {len(cards)}")

    feat_items = []
    for f in (featured or posts[:3]):
        slug = post_slug(f)
        raw_cover = f.get("cover") or ""
        feat_items.append(render(
            T["blog-featured-item"],
            url=f"/blog/{slug}",
            cover=raw_cover if raw_cover.startswith("/assets/") else (cs.localize(raw_cover) or ""),
            cover_class="is-logo" if raw_cover.endswith(LOGO_COVER) else "",
            title=esc(clean_title(f.get("title") or "")),
        ))

    def cloud(current: str | None = None) -> str:
        return "".join(
            render(T["blog-tag"], tag_url=tag_url(s), tag_name=esc(tag_names[s]),
                   count=len(slugs))
            for s, slugs in sorted(by_tag.items(), key=lambda kv: -len(kv[1]))
        )

    def index_page(heading, title, desc, canon, card_slugs):
        return render(
            T["blog-index"],
            page_heading=esc(heading),
            meta_title=esc(title),
            meta_description=esc(desc),
            canonical=canon,
            cards_html="".join(cards[s] for s in card_slugs if s in cards),
            featured_html="".join(feat_items),
            tagcloud_html=cloud(),
            pager_html='<span class="blog-pager__status">Page 1 of 1</span>',
        )

    all_slugs = [post_slug(p) for p in posts]
    (OUT / "blog" / "index.html").write_text(index_page(
        "Blog",
        "Blog | Nestling Dental Trend Zone Clinic, AECS Layout",
        "Dental health articles from Dr. Punyatoya Sahoo and the Nestling Dental team: "
        "kids' dentistry, braces, root canals and everyday oral care.",
        f"{ORIGIN}/blog", all_slugs,
    ))
    for slug, members in by_tag.items():
        name = tag_names[slug]
        d = OUT / "blog" / "tag" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(index_page(
            f"Posts tagged “{name}”",
            f"{name} articles | Nestling Dental Blog",
            f"Nestling Dental articles about {name.lower()}: advice from Dr. Punyatoya "
            f"Sahoo and the team at our AECS Layout, Bengaluru clinic.",
            f"{ORIGIN}/blog/tag/{slug}/", members,
        ))

    # Prune: a deleted/unpublished post's page (and an emptied tag's page) must stop
    # being served, not linger as an orphan reachable by direct URL.
    keep = set(all_slugs) | {"tag"}
    pruned = 0
    for child in (OUT / "blog").iterdir():
        if child.is_dir() and child.name not in keep:
            shutil.rmtree(child)
            pruned += 1
    tag_dir = OUT / "blog" / "tag"
    if tag_dir.exists():
        for child in tag_dir.iterdir():
            if child.is_dir() and child.name not in by_tag:
                shutil.rmtree(child)
                pruned += 1
    print(f"index + {len(by_tag)} tag pages" + (f", pruned {pruned} orphan page(s)" if pruned else ""))


if __name__ == "__main__":
    build()
