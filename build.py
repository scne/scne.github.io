#!/usr/bin/env python3
"""Build the site.

    content/*.yml  +  templates/  +  static/   ->   _site/

Usage:
    python build.py            build into _site/
    python build.py --serve    build, then preview on http://localhost:8000

Everything the site shows comes from the YAML files in content/, plus one
Markdown file per news post in content/news/. The same data feeds the home
page, the publication list, the CV, the vCard, the BibTeX file, the news
feed and the structured data for search engines.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html as html_lib
import json
import re
import shutil
import sys
import unicodedata
import urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import markdown
import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from markupsafe import Markup

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
NEWS = CONTENT / "news"
TEMPLATES = ROOT / "templates"
STATIC = ROOT / "static"
OUT = ROOT / "_site"

PUB_TYPES = {
    # type: (label on an entry, filter label, heading in the CV, BibTeX entry type)
    "journal": ("Journal", "Journals", "Journal articles", "article"),
    "conference": ("Conference", "Conferences", "Conference papers", "inproceedings"),
    "workshop": ("Workshop", "Workshops", "Workshop papers", "inproceedings"),
    "chapter": ("Book chapter", "Chapters", "Book chapters", "incollection"),
    "preprint": ("Preprint", "Preprints", "Preprints", "misc"),
    "organisation": ("Overview", "Overviews", "Challenge, workshop and tutorial overviews", "inproceedings"),
    "thesis": ("Thesis", "Thesis", "Thesis", "phdthesis"),
}
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]


class ContentError(Exception):
    """A problem in content/*.yml that the author can fix."""


# --------------------------------------------------------------- helpers ---

def load(name: str):
    path = CONTENT / name
    try:
        with path.open(encoding="utf-8") as fh:
            return yaml.safe_load(fh)
    except yaml.YAMLError as exc:
        raise ContentError(f"{path.relative_to(ROOT)} is not valid YAML:\n{exc}") from exc


def fill(entries, **defaults):
    """Give optional fields a value so templates can rely on them."""
    for entry in entries or []:
        for name, value in defaults.items():
            entry.setdefault(name, value)
    return entries or []


def ascii_fold(text: str) -> str:
    text = text.replace("Ł", "L").replace("ł", "l").replace("ø", "o").replace("Ø", "O")
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")


def slugify(text: str, limit: int = 60) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_fold(text).lower()).strip("-")
    return slug[:limit].rstrip("-")


def parse_when(value) -> tuple[int, int | None] | None:
    """2023 -> (2023, None); '2023-05' -> (2023, 5); empty -> None."""
    if value in (None, ""):
        return None
    match = re.fullmatch(r"(\d{4})(?:-(\d{1,2}))?", str(value).strip())
    if not match:
        raise ContentError(f"Cannot read the date {value!r}. Use a year (2024) or YYYY-MM (2024-05).")
    return int(match.group(1)), int(match.group(2)) if match.group(2) else None


def period(start, end) -> str:
    """Human-readable period, e.g. 'May to October 2023' or 'Since 2026'."""
    s, e = parse_when(start), parse_when(end)
    if s is None and e is None:
        raise ContentError("An experience entry needs a start or an end.")

    def show(when, with_year=True):
        year, month = when
        if month:
            return f"{MONTHS[month - 1]} {year}" if with_year else MONTHS[month - 1]
        return str(year)

    if e is None:
        return f"Since {show(s)}"
    if s is None:
        return f"Until {show(e)}"
    if s == e:
        return show(s)
    if s[0] == e[0] and s[1] and e[1]:
        return f"{show(s, with_year=False)} to {show(e)}"
    return f"{show(s)} to {show(e)}"


def newest_first(entry) -> tuple:
    """Sort key: current roles first, then by end year, then by start year."""
    start, end = parse_when(entry.get("start")), parse_when(entry.get("end"))
    current = end is None and start is not None
    return (current, (end or (0, 0))[0], (start or (0, 0))[0])


# ---------------------------------------------------------- publications ---

def bibtex_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("&", "\\&").replace("%", "\\%").replace("#", "\\#")


def bibtex_key(pub, taken: set[str]) -> str:
    surname = ascii_fold(pub["authors"][0].split()[-1]).lower()
    surname = re.sub(r"[^a-z]", "", surname)
    words = [w for w in re.findall(r"[a-z]+", ascii_fold(pub["title"]).lower()) if len(w) > 3]
    base = f"{surname}{pub['year']}{words[0] if words else ''}"
    key, n = base, 0
    while key in taken:
        n += 1
        key = f"{base}{chr(96 + n)}"
    taken.add(key)
    return key


def bibtex(pub) -> str:
    kind = PUB_TYPES[pub["type"]][3]
    fields = [
        ("author", " and ".join(pub["authors"])),
        ("title", "{" + pub["title"] + "}"),
    ]
    venue = pub.get("venue") or ""
    if kind == "article":
        fields.append(("journal", venue))
    elif kind in ("inproceedings", "incollection"):
        booktitle = venue + (f" ({pub['short']})" if pub.get("short") else "")
        fields.append(("booktitle", booktitle))
    elif kind == "phdthesis":
        fields.append(("school", venue.replace("PhD thesis, ", "")))
    elif venue:
        fields.append(("howpublished", venue))
    fields.append(("year", str(pub["year"])))
    if pub.get("doi"):
        fields.append(("doi", pub["doi"]))
    elif pub.get("url"):
        fields.append(("url", pub["url"]))
    body = ",\n".join(f"  {name:<9} = {{{bibtex_escape(value)}}}" for name, value in fields if value)
    return f"@{kind}{{{pub['key']},\n{body}\n}}"


def prepare_publications(raw, owner: str):
    if not isinstance(raw, list):
        raise ContentError("content/publications.yml must be a list of entries.")
    pubs, drafts, taken_keys, seen = [], 0, set(), {}
    for n, pub in enumerate(raw, start=1):
        where = f"publications.yml, entry {n} ({str(pub.get('title', '?'))[:50]})"
        for field in ("title", "authors", "year", "type"):
            if not pub.get(field):
                raise ContentError(f"{where}: missing '{field}'.")
        if pub["type"] not in PUB_TYPES:
            raise ContentError(f"{where}: unknown type '{pub['type']}'. Use one of: {', '.join(PUB_TYPES)}.")
        if not isinstance(pub["authors"], list):
            raise ContentError(f"{where}: 'authors' must be a list, e.g. [Ada Lovelace, Alan Turing].")
        if not isinstance(pub["year"], int):
            raise ContentError(f"{where}: 'year' must be a number.")
        doi = str(pub.get("doi") or "").strip()
        if doi.lower().startswith("http"):
            raise ContentError(f"{where}: write the DOI without the https://doi.org/ prefix.")
        fingerprint = doi.lower() or slugify(pub["title"], 200)
        if fingerprint in seen:
            raise ContentError(f"{where}: duplicate of entry {seen[fingerprint]}.")
        seen[fingerprint] = n
        if pub.get("draft"):
            drafts += 1
            continue

        pub = dict(pub, order=n, doi=doi or None)
        fill([pub], venue=None, short=None, url=None, code=None, selected=False)
        pub["href"] = f"https://doi.org/{doi}" if doi else pub.get("url")
        pub["type_label"] = PUB_TYPES[pub["type"]][0]
        pub["key"] = bibtex_key(pub, taken_keys)
        pub["id"] = pub["key"]
        pub["bibtex"] = bibtex(pub)
        pub["author_list"] = [{"name": a, "me": a == owner} for a in pub["authors"]]
        pub["search"] = ascii_fold(
            " ".join([pub["title"], " ".join(pub["authors"]), pub.get("venue") or "",
                      pub.get("short") or "", str(pub["year"])])
        ).lower()
        pubs.append(pub)

    pubs.sort(key=lambda p: (-p["year"], p["order"]))
    return pubs, drafts


# ------------------------------------------------------------------ news ---

def long_date(day: dt.date) -> str:
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"


def site_zone(site) -> ZoneInfo:
    """The time zone for dates in metadata (site.yml: timezone)."""
    name = str(site.get("timezone") or "UTC")
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ContentError(f"site.yml: timezone '{name}' is not known. Use a name such as Europe/Rome.") from exc


def stamp(day: dt.date, zone) -> str:
    """A day as a full timestamp: the start of that day in the site's time
    zone, e.g. 2026-12-11T00:00:00+01:00. Search engines ask for the zone."""
    return dt.datetime.combine(day, dt.time(), tzinfo=zone).isoformat()


def plain_text(markup, limit: int = 160) -> str:
    """The first words of a piece of HTML as plain text, cut at a word."""
    text = re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", str(markup)))).strip()
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:.") + "…"


def load_news(zone, notes: list[str]):
    """Read content/news/*.md: a YAML header between '---' lines, then Markdown."""
    posts, drafts = [], 0
    for path in sorted(NEWS.glob("*.md")) if NEWS.exists() else []:
        where = f"content/news/{path.name}"
        match = re.match(r"\A---[ \t]*\n(.*?)\n---[ \t]*\n?(.*)\Z", path.read_text(encoding="utf-8"), re.S)
        if not match:
            raise ContentError(f"{where}: start the file with a header between two '---' lines "
                               "(title, date, summary), then write the text.")
        try:
            meta = yaml.safe_load(match.group(1)) or {}
        except yaml.YAMLError as exc:
            raise ContentError(f"{where}: the header is not valid YAML:\n{exc}") from exc
        if not isinstance(meta, dict):
            raise ContentError(f"{where}: the header must be a YAML mapping with title, date and summary fields.")
        if not meta.get("title"):
            raise ContentError(f"{where}: the header needs a 'title'.")
        day = meta.get("date")
        if isinstance(day, dt.datetime):
            day = day.date()
        if not isinstance(day, dt.date):
            raise ContentError(f"{where}: the header needs a 'date' written as YYYY-MM-DD (no quotes).")
        if meta.get("draft"):
            drafts += 1
            continue
        slug = slugify(re.sub(r"^\d{4}-\d{2}-\d{2}-", "", path.stem)) or slugify(str(meta["title"]))
        if not slug:
            raise ContentError(f"{where}: the filename or title must contain letters a-z or digits to form a news address.")
        updated = meta.get("updated")
        if isinstance(updated, dt.datetime):
            updated = updated.date()
        if updated is not None and not isinstance(updated, dt.date):
            raise ContentError(f"{where}: 'updated' must be a date written as YYYY-MM-DD (no quotes).")
        if updated and updated < day:
            raise ContentError(f"{where}: 'updated' is earlier than 'date'.")
        if updated == day:
            updated = None
        body = markdown.markdown(match.group(2), output_format="html")
        summary = re.sub(r"\s+", " ", str(meta.get("summary") or "")).strip()
        if not summary:
            notes.append(f"{where}: add a 'summary' (one or two sentences). Search engines and link "
                         "previews show it; without it they get the first lines of the post.")
        elif len(summary) > 200:
            notes.append(f"{where}: the summary is {len(summary)} characters long. Search results cut "
                         "long descriptions, so put the point in the first 150.")
        first = re.search(r"<p>(.*?)</p>", body, re.S)
        dois = [urllib.parse.unquote(doi).lower()
                for doi in re.findall(r'href="https?://(?:dx\.)?doi\.org/([^"#?]+)', body)]
        posts.append({
            "title": str(meta["title"]),
            "summary": summary,
            # what search engines and link previews show under the title
            "description": summary or plain_text(first.group(1) if first else body) or plain_text(body),
            "date": day,
            "date_long": long_date(day),
            "date_short": f"{day.day} {MONTHS[day.month - 1]}",
            "updated": updated,
            "updated_long": long_date(updated) if updated else None,
            "changed": updated or day,
            "published_stamp": stamp(day, zone),
            "modified_stamp": stamp(updated or day, zone),
            "dois": list(dict.fromkeys(dois)),
            "slug": slug,
            "path": f"/news/{slug}/",
            "html": Markup(body),
        })
    posts.sort(key=lambda post: (post["date"], post["slug"]), reverse=True)
    seen = set()
    for post in posts:
        if post["slug"] in seen:
            raise ContentError(f"content/news: two posts would share the address {post['path']}. Rename one file.")
        seen.add(post["slug"])
    for i, post in enumerate(posts):
        post["newer"] = posts[i - 1] if i > 0 else None
        post["older"] = posts[i + 1] if i + 1 < len(posts) else None
    return posts, drafts


def atom_feed(site, profile, posts, zone) -> str:
    def esc(text):
        return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    updated = stamp(max(post["changed"] for post in posts) if posts else dt.date.today(), zone)
    entries = "".join(
        "  <entry>\n"
        f"    <title>{esc(post['title'])}</title>\n"
        f"    <link href=\"{site['url']}{post['path']}\"/>\n"
        f"    <id>{site['url']}{post['path']}</id>\n"
        f"    <published>{post['published_stamp']}</published>\n"
        f"    <updated>{post['modified_stamp']}</updated>\n"
        + (f"    <summary>{esc(post['summary'])}</summary>\n" if post["summary"] else "")
        + f"    <content type=\"html\" xml:base=\"{site['url']}{post['path']}\">{esc(post['html'])}</content>\n"
        "  </entry>\n"
        for post in posts
    )
    return ('<?xml version="1.0" encoding="utf-8"?>\n'
            '<feed xmlns="http://www.w3.org/2005/Atom">\n'
            f"  <title>{esc(profile['name'])}, news</title>\n"
            f"  <link href=\"{site['url']}/news/\"/>\n"
            f"  <link rel=\"self\" href=\"{site['url']}/news/feed.xml\"/>\n"
            f"  <id>{site['url']}/news/</id>\n"
            f"  <updated>{updated}</updated>\n"
            f"  <author><name>{esc(profile['name'])}</name></author>\n"
            f"{entries}</feed>\n")


# ------------------------------------------------------- derived outputs ---

def vcard(profile, site) -> str:
    def esc(text):
        return str(text).replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", "\\n")

    lines = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        f"N:{esc(profile['family_name'])};{esc(profile['given_name'])};;;",
        f"FN:{esc(profile['name'])}",
        f"TITLE:{esc(profile['role'])}",
        f"ORG:{esc(profile['affiliation']['name'])}",
        f"EMAIL;TYPE=INTERNET:{profile['email']}",
        f"URL:{site['url']}/",
    ]
    lines += [f"URL:{link['url']}" for link in profile.get("links", [])]
    lines += [f"REV:{dt.datetime.now(dt.timezone.utc):%Y%m%dT%H%M%SZ}", "END:VCARD"]
    return "\r\n".join(lines) + "\r\n"


def dump_ld(data) -> Markup:
    """Structured data (schema.org, JSON-LD) ready for a <script> element."""
    # "</" must not appear inside a <script> element.
    return Markup(json.dumps(data, ensure_ascii=False, indent=2).replace("</", "<\\/"))


def author_ld(profile, site) -> dict:
    """The author as news pages name him. The @id is the same on every page,
    so search engines join the posts to the full profile on the home page."""
    return {
        "@type": "Person",
        "@id": site["url"] + "/#person",
        "name": profile["name"],
        "url": site["url"] + "/",
    }


def home_ld(profile, site) -> dict:
    person = author_ld(profile, site) | {
        "givenName": profile["given_name"],
        "familyName": profile["family_name"],
        "description": re.sub(r"\s+", " ", site["description"]).strip(),
        "jobTitle": profile["role"],
        "affiliation": {
            "@type": "CollegeOrUniversity",
            "name": profile["affiliation"]["name"],
            "url": profile["affiliation"].get("url"),
        },
        "sameAs": [link["url"] for link in profile.get("links", [])],
        "knowsAbout": [i["name"] for i in profile.get("interests", [])],
    }
    if profile.get("orcid"):
        person["identifier"] = f"https://orcid.org/{profile['orcid']}"
    return {
        "@context": "https://schema.org",
        "@type": "ProfilePage",
        "url": site["url"] + "/",
        "inLanguage": site["language"],
        "mainEntity": person,
    }


def blog_ref(profile, site) -> dict:
    return {
        "@type": "Blog",
        "@id": site["url"] + "/news/#blog",
        "name": f"News, {profile['name']}",
        "url": site["url"] + "/news/",
    }


def news_ld(posts, profile, site, description) -> dict:
    author = author_ld(profile, site)
    return {"@context": "https://schema.org"} | blog_ref(profile, site) | {
        "description": description,
        "inLanguage": site["language"],
        "author": author,
        "blogPost": [{
            "@type": "BlogPosting",
            "headline": post["title"],
            "url": site["url"] + post["path"],
            "datePublished": post["published_stamp"],
            "dateModified": post["modified_stamp"],
            "author": {"@id": author["@id"]},
        } for post in posts],
    }


def post_ld(post, profile, site, by_doi) -> list[dict]:
    url = site["url"] + post["path"]
    article = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "@id": url + "#post",
        "url": url,
        "mainEntityOfPage": url,
        "headline": post["title"],
        "description": post["description"],
        "datePublished": post["published_stamp"],
        "dateModified": post["modified_stamp"],
        "inLanguage": site["language"],
        "author": author_ld(profile, site),
        "isPartOf": blog_ref(profile, site),
    }
    # Papers from the publication list that the post links to by DOI.
    cited = [by_doi[doi] for doi in post["dois"] if doi in by_doi]
    if cited:
        article["citation"] = [
            {"@type": "ScholarlyArticle", "name": pub["title"], "url": f"https://doi.org/{pub['doi']}"}
            for pub in cited
        ]
    trail = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": profile["name"], "item": site["url"] + "/"},
            {"@type": "ListItem", "position": 2, "name": "News", "item": site["url"] + "/news/"},
            {"@type": "ListItem", "position": 3, "name": post["title"]},
        ],
    }
    # Two separate blocks: every parser reads them, not all read "@graph".
    return [article, trail]


# Words that tell which service an icon file in static/icons/ belongs to, so
# that files can keep the names they were downloaded with.
ICON_WORDS = {
    "github": ("github",),
    "linkedin": ("linkedin", "inbug", "in-bug"),
    "orcid": ("orcid",),
    "scholar": ("scholar",),
    "dblp": ("dblp",),
    "email": ("email", "mail"),
}
ICON_DARK_WORDS = ("white", "dark")       # a version meant for dark backgrounds
ICON_SKIP_WORDS = ("lockup", "wordmark")  # logo plus name: too wide for an icon


def custom_icons(link_ids, notes: list[str]) -> dict:
    """Icon files the owner added to static/icons/, keyed by link id.

    A file is matched to a link by its name: either exactly "<id>.svg" (or
    "<id>-dark.svg" for the dark theme), or any name containing one of the
    words above, e.g. "GitHub_Invertocat_White.svg". Files are shown as they
    are. A one-colour SVG with no dark version is inverted in the dark theme.
    """
    folder = STATIC / "icons"
    ids = list(dict.fromkeys(["email", *link_ids]))
    candidates: dict[tuple[str, str], list] = {}
    for path in sorted(folder.iterdir()) if folder.exists() else []:
        stem, suffix = path.stem.lower(), path.suffix.lower()
        if suffix not in (".svg", ".png") or any(word in stem for word in ICON_SKIP_WORDS):
            continue
        exact = next((i for i in ids if stem in (i, f"{i}-dark")), None)
        key = exact or next(
            (i for i in ids if any(word in stem for word in ICON_WORDS.get(i, (i,)))), None)
        if not key:
            notes.append(f"static/icons/{path.name} does not match any link and is not used.")
            continue
        dark = stem.endswith("-dark") if exact else any(word in stem for word in ICON_DARK_WORDS)
        rank = (not exact, "clearspace" in stem, suffix != ".svg", path.name)
        candidates.setdefault((key, "dark" if dark else "src"), []).append((rank, path))

    icons: dict[str, dict] = {}
    for (key, variant), found in candidates.items():
        found.sort()
        chosen = found[0][1]
        icons.setdefault(key, {"src": None, "dark": None, "invert": False})[variant] = (
            "/icons/" + urllib.parse.quote(chosen.name))
        if len(found) > 1:
            notes.append(f"static/icons: several files fit '{key}'; using {chosen.name}.")
    for key in [k for k, files in icons.items() if not files["src"]]:
        notes.append(f"static/icons: '{key}' has only a dark-theme icon; add a regular variant. Using the generic icon.")
        del icons[key]
    for key, files in icons.items():
        if files["dark"] or not files["src"].lower().endswith(".svg"):
            continue
        text = (folder / urllib.parse.unquote(files["src"].rsplit("/", 1)[1])).read_text(encoding="utf-8", errors="ignore")
        colours = {c.lower() for c in re.findall(r"#[0-9a-fA-F]{3,8}\b", text)} - {"#000", "#000000"}
        files["invert"] = not colours and "rgb(" not in text and "url(#" not in text
    return icons


def robots_txt(site) -> str:
    ai = site["ai"]
    lines = ["User-agent: *", "Allow: /", ""]
    if ai.get("reserve_tdm_rights"):
        lines.append("# Text-and-data-mining rights are reserved (Directive (EU) 2019/790, Art. 4(3)).")
        lines.append("# AI training crawlers: please stay out.")
        for agent in ai.get("training_crawlers", []):
            lines += [f"User-agent: {agent}", "Disallow: /", ""]
    lines.append(f"Sitemap: {site['url']}/sitemap.xml")
    return "\n".join(lines) + "\n"


def sitemap_xml(site, entries) -> str:
    """entries: (path, day of the last real change, or None when it is not
    known). A date that moves at every build teaches search engines to ignore
    all of them, so a page gets one only where the content says when it changed."""
    urls = "\n".join(
        f"  <url><loc>{site['url']}{path}</loc>"
        + (f"<lastmod>{changed.isoformat()}</lastmod>" if changed else "")
        + "</url>"
        for path, changed in entries
    )
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            f"{urls}\n</urlset>\n")


def asset_version() -> str:
    digest = hashlib.sha1()
    for path in sorted(STATIC.rglob("*")):
        if path.is_file() and path.suffix in (".css", ".js"):
            digest.update(path.read_bytes())
    return digest.hexdigest()[:8]


# ----------------------------------------------------------------- build ---

def build() -> list[str]:
    site = load("site.yml")
    profile = load("profile.yml")
    experience = load("experience.yml")
    activities = load("activities.yml")
    notes: list[str] = []

    site["url"] = site["url"].rstrip("/")
    ai = site.setdefault("ai", {})
    fill([ai], assisted=False, tool="a generative AI assistant", assisted_on=None, reviewed_on=None,
         synthetic_media=False, reserve_tdm_rights=False, training_crawlers=[])
    fill([profile], photo=None, orcid=None, links=[], interests=[], bio=[])
    fill([profile["affiliation"]], url=None)
    for group in ("positions", "industry"):
        experience[group] = fill(experience.get(group), start=None, end=None, detail=None, place=None)
    for group in ("education", "qualifications"):
        experience[group] = fill(experience.get(group), detail=None, org=None)
    activities["software"] = fill(activities.get("software"), role=None, paper=None)
    activities["teaching"] = fill(activities.get("teaching"), level=None, org=None)
    activities["projects"] = fill(activities.get("projects"), role=None, summary=None, url=None)
    activities["service"] = fill(activities.get("service"))
    reviewed = ai.get("reviewed_on")
    if reviewed and not isinstance(reviewed, dt.date):
        raise ContentError("site.yml: ai.reviewed_on must be a date written as YYYY-MM-DD (no quotes).")
    if ai.get("assisted") and not reviewed:
        notes.append("AI notice says 'author review pending'. After you have checked every page, "
                     "set ai.reviewed_on in content/site.yml.")

    pubs, drafts = prepare_publications(load("publications.yml"), profile["name"])
    if drafts:
        notes.append(f"{drafts} draft publication(s) are hidden. Remove 'draft: true' to publish them.")
    zone = site_zone(site)
    news, news_drafts = load_news(zone, notes)
    if news_drafts:
        notes.append(f"{news_drafts} draft news post(s) are hidden. Remove 'draft: true' to publish them.")
    news_description = f"News from {profile['name']}: papers, software and events."

    by_doi = {p["doi"].lower(): p for p in pubs if p["doi"]}
    for post in news:
        post["json_ld"] = [dump_ld(block) for block in post_ld(post, profile, site, by_doi)]
    for tool in activities.get("software", []):
        tool["paper_pub"] = by_doi.get(str(tool.get("paper", "")).lower())

    for group in ("positions", "industry"):
        for entry in experience.get(group, []):
            entry["period"] = period(entry.get("start"), entry.get("end"))
            if not entry.get("start"):
                notes.append(f"experience.yml: '{entry['role']}, {entry['org']}' has no start year.")
        experience[group] = sorted(experience.get(group, []), key=newest_first, reverse=True)

    years = [
        {"year": year, "pubs": [p for p in pubs if p["year"] == year]}
        for year in sorted({p["year"] for p in pubs}, reverse=True)
    ]

    by_type = []
    for kind, (_, chip, heading, _) in PUB_TYPES.items():
        group = [p for p in pubs if p["type"] == kind]
        if group:
            by_type.append({"type": kind, "chip": chip, "heading": heading, "pubs": group})

    today = dt.date.today()
    photo = profile.get("photo")
    if photo and not (STATIC / photo.lstrip("/")).exists():
        raise ContentError(f"profile.yml: photo '{photo}' was not found under static/.")

    context = {
        "site": site,
        "profile": profile,
        "experience": experience,
        "activities": activities,
        "pubs": pubs,
        "selected": [p for p in pubs if p.get("selected")],
        "news": news,
        "custom_icons": custom_icons([link["id"] for link in profile["links"]], notes),
        "news_years": [
            {"year": year, "posts": [post for post in news if post["date"].year == year]}
            for year in sorted({post["date"].year for post in news}, reverse=True)
        ],
        "years": years,
        "by_type": by_type,
        "pub_types": [{"type": g["type"], "label": g["chip"], "count": len(g["pubs"])} for g in by_type],
        "first_year": min(p["year"] for p in pubs),
        "last_year": max(p["year"] for p in pubs),
        "json_ld": dump_ld(home_ld(profile, site)),
        "news_ld": dump_ld(news_ld(news, profile, site, news_description)),
        "news_description": news_description,
        "today": today,
        "today_long": f"{today.day} {MONTHS[today.month - 1]} {today.year}",
        "reviewed_long": f"{reviewed.day} {MONTHS[reviewed.month - 1]} {reviewed.year}" if reviewed else None,
        "version": asset_version(),
        "vcard_file": f"{slugify(profile['name'])}.vcf",
    }

    env = Environment(
        loader=FileSystemLoader(TEMPLATES),
        autoescape=select_autoescape(["html"]),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )

    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(STATIC, OUT, ignore=shutil.ignore_patterns(".gitkeep"))

    pages = {
        "index.html": ("index.html", "/"),
        "publications.html": ("publications/index.html", "/publications/"),
        "cv.html": ("cv/index.html", "/cv/"),
        "news.html": ("news/index.html", "/news/"),
        "ai-transparency.html": ("ai-transparency/index.html", "/ai-transparency/"),
        "404.html": ("404.html", "/404.html"),
    }
    for template, (target, path) in pages.items():
        html = env.get_template(template).render(**context, path=path)
        destination = OUT / target
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(html, encoding="utf-8")
    for post in news:
        html = env.get_template("post.html").render(**context, post=post, path=post["path"])
        destination = OUT / "news" / post["slug"] / "index.html"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(html, encoding="utf-8")
    (OUT / "news" / "feed.xml").write_text(atom_feed(site, profile, news, zone), encoding="utf-8")

    reserved = 1 if ai.get("reserve_tdm_rights") else 0
    (OUT / ".well-known").mkdir(exist_ok=True)
    (OUT / ".well-known" / "tdmrep.json").write_text(
        json.dumps([{"location": "/*", "tdm-reservation": reserved}], indent=2) + "\n", encoding="utf-8")
    (OUT / context["vcard_file"]).write_text(vcard(profile, site), encoding="utf-8", newline="")
    (OUT / "publications.bib").write_text("\n\n".join(p["bibtex"] for p in pubs) + "\n", encoding="utf-8")
    (OUT / "robots.txt").write_text(robots_txt(site), encoding="utf-8")
    latest_news = max((post["changed"] for post in news), default=None)
    (OUT / "sitemap.xml").write_text(
        sitemap_xml(site,
                    [(p, latest_news if p == "/news/" else None) for _, p in pages.values() if p != "/404.html"]
                    + [(post["path"], post["changed"]) for post in news]),
        encoding="utf-8")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")

    print(f"Built {len(pages)} pages, {len(news)} news posts and {len(pubs)} publications "
          f"into {OUT.relative_to(ROOT)}/")
    return notes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--serve", action="store_true", help="preview on http://localhost:8000 after building")
    args = parser.parse_args()
    try:
        notes = build()
    except ContentError as exc:
        print(f"\nCould not build the site.\n{exc}", file=sys.stderr)
        return 1
    for note in notes:
        print(f"note: {note}")
    if args.serve:
        import functools
        import http.server
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(OUT))
        print("Preview on http://localhost:8000 (Ctrl+C to stop)")
        with http.server.ThreadingHTTPServer(("127.0.0.1", 8000), handler) as server:
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
