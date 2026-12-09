"""Derive the blog {{token}} templates FROM the cleaned real pages, so look-parity
is guaranteed by construction. Writes to _build/templates/:
  post.html, blog-index.html, blog-card.html, blog-featured-item.html, blog-tag.html
Run after `clean_static.py blog blog__<master-post>` whenever the design changes."""

from __future__ import annotations

import pathlib

from bs4 import BeautifulSoup

ROOT = pathlib.Path(__file__).resolve().parent.parent
TPL = ROOT / "_build" / "templates"
MASTER_POST = ROOT / "site" / "blog" / "10-signs-you-should-visit-a-dentist-immediately-dont-ignore-these-dental-warning-signs" / "index.html"
MASTER_INDEX = ROOT / "site" / "blog" / "index.html"


def _head_tokens(soup: BeautifulSoup) -> None:
    soup.title.string = "{{meta_title}}"
    soup.find("meta", attrs={"name": "description"})["content"] = "{{meta_description}}"
    soup.find("link", rel="canonical")["href"] = "{{canonical}}"


def tokenize_post() -> None:
    soup = BeautifulSoup(MASTER_POST.read_text(), "html.parser")
    _head_tokens(soup)
    h1 = soup.select_one("h1.page-hero__title")
    h1.clear(); h1.append("{{title}}")
    meta = soup.select_one(".blog-meta")
    av = meta.select_one("img.blog-meta__avatar")
    av["src"] = "{{author_avatar}}"; av["alt"] = "{{author_name}}"
    ns = meta.select_one(".blog-meta__author span")
    ns.clear(); ns.append("{{author_name}}")
    t = meta.find("time")
    t["datetime"] = "{{date_iso}}"; t.clear(); t.append("{{date_human}}")
    rd = t.find_next_sibling("span")
    rd.clear(); rd.append("{{reading_time}} min read")
    body = soup.select_one(".ds-page-content")
    container = body.parent
    body.decompose()
    container.clear(); container.append("{{body_html}}")
    tags = soup.select_one("ul.blog-tags")
    tags.clear(); tags.append("{{tags_html}}")
    (TPL / "post.html").write_text(str(soup))
    print("post.html")


def tokenize_index() -> None:
    soup = BeautifulSoup(MASTER_INDEX.read_text(), "html.parser")
    _head_tokens(soup)

    # ---- card template (keeps classes, structure, is-logo convention)
    card = BeautifulSoup(str(soup.select_one(".blog-card")), "html.parser").find(True)
    for a in card.find_all("a", href=True):
        a["href"] = "{{url}}"
    cover = card.select_one(".blog-card__cover img") or card.find("img")
    cover["src"] = "{{cover}}"; cover["alt"] = "{{title}}"; cover["class"] = "{{cover_class}}"
    ct = card.select_one("ul.blog-tags")
    ct.clear(); ct.append("{{card_tags}}")
    ttl = card.select_one(".blog-card__title"); ttl.clear(); ttl.append("{{title}}")
    exc = card.select_one(".blog-card__excerpt"); exc.clear(); exc.append("{{excerpt}}")
    m = card.select_one(".blog-meta")
    av = m.select_one("img")
    av["src"] = "{{author_avatar}}"; av["alt"] = "{{author_name}}"
    ns = m.select_one(".blog-meta__author span"); ns.clear(); ns.append("{{author_name}}")
    tm = m.find("time")
    tm["datetime"] = "{{date_iso}}"; tm.clear(); tm.append("{{date_human}}")
    rd = tm.find_next_sibling("span")
    if rd: rd.clear(); rd.append("{{reading_time}} min read")
    (TPL / "blog-card.html").write_text(str(card))

    # ---- featured item template (the compact sidebar list entry)
    item = BeautifulSoup(str(soup.select_one(".blog-featured li")), "html.parser").find(True)
    a = item.find("a"); a["href"] = "{{url}}"
    img = item.find("img")
    img["src"] = "{{cover}}"; img["alt"] = "{{title}}"; img["class"] = "{{cover_class}}"
    sp = item.find("span"); sp.clear(); sp.append("{{title}}")
    (TPL / "blog-featured-item.html").write_text(str(item))

    # ---- tag-cloud entry template
    tag = BeautifulSoup(str(soup.select_one(".blog-tags--cloud .blog-tag")), "html.parser").find(True)
    tag["href"] = "{{tag_url}}"
    cnt = tag.select_one(".blog-tag__count")
    if cnt: cnt.clear(); cnt.append("{{count}}")
    for s2 in list(tag.find_all(string=True, recursive=False)):
        if s2.strip():
            s2.replace_with("{{tag_name}} ")
    (TPL / "blog-tag.html").write_text(str(tag))

    # ---- hollow the dynamic regions
    soup.select_one("h1, .page-hero__title")  # title stays "Blog" for index; tag pages override heading via token below
    hero_h1 = soup.select_one("h1.page-hero__title") or soup.find("h1")
    hero_h1.clear(); hero_h1.append("{{page_heading}}")
    lst = soup.select_one(".blog-list"); lst.clear(); lst.append("{{cards_html}}")
    feat = soup.select_one("ul.blog-featured"); feat.clear(); feat.append("{{featured_html}}")
    cloud = soup.select_one(".blog-tags--cloud"); cloud.clear(); cloud.append("{{tagcloud_html}}")
    pager = soup.select_one(".blog-pager"); pager.clear(); pager.append("{{pager_html}}")
    (TPL / "blog-index.html").write_text(str(soup))
    print("blog-index.html, blog-card.html, blog-featured-item.html, blog-tag.html")


if __name__ == "__main__":
    TPL.mkdir(parents=True, exist_ok=True)
    tokenize_post()
    tokenize_index()
