#!/usr/bin/env python3
"""Find publications that are on OpenAlex but not yet on the site.

    python tools/sync_publications.py            list what is missing
    python tools/sync_publications.py --write    append them to
                                                 content/publications.yml

New records are added with "draft: true", so nothing reaches the site until
you have checked the entry and removed that line. Existing entries are never
changed. Records are matched by DOI first, then by title.

The ORCID iD is read from content/profile.yml. Only the Python standard
library and PyYAML are needed.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PUBLICATIONS = ROOT / "content" / "publications.yml"
PROFILE = ROOT / "content" / "profile.yml"
API = "https://api.openalex.org/works"
FIELDS = "id,doi,title,publication_year,type,primary_location,authorships"

# OpenAlex work type -> type used in publications.yml
TYPES = {
    "article": "journal",
    "review": "journal",
    "conference-paper": "conference",
    "proceedings-article": "conference",
    "book-chapter": "chapter",
    "preprint": "preprint",
    "posted-content": "preprint",
    "dissertation": "thesis",
    "editorial": "organisation",
}


def normalise_doi(doi: str | None) -> str:
    return re.sub(r"^https?://(dx\.)?doi\.org/", "", (doi or "").strip(), flags=re.I).lower()


def normalise_title(title: str | None) -> str:
    text = unicodedata.normalize("NFKD", title or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def fetch(orcid: str) -> list[dict]:
    """All works of one author, following OpenAlex cursor pagination."""
    works, cursor = [], "*"
    while cursor:
        query = urllib.parse.urlencode({
            "filter": f"author.orcid:{orcid}",
            "select": FIELDS,
            "per-page": 200,
            "cursor": cursor,
        })
        request = urllib.request.Request(
            f"{API}?{query}", headers={"User-Agent": "personal-site-publication-sync/1.0"})
        with urllib.request.urlopen(request, timeout=30) as response:
            page = json.load(response)
        works.extend(page.get("results", []))
        cursor = page.get("meta", {}).get("next_cursor") if page.get("results") else None
    return works


def to_entry(work: dict) -> dict:
    source = ((work.get("primary_location") or {}).get("source") or {})
    kind = TYPES.get(work.get("type") or "", "conference")
    if kind == "journal" and source.get("type") == "conference":
        kind = "conference"
    return {
        "title": re.sub(r"\s+", " ", work.get("title") or "").strip().rstrip("."),
        "authors": [
            (a.get("author") or {}).get("display_name") or a.get("raw_author_name") or "?"
            for a in work.get("authorships", [])
        ],
        "year": work.get("publication_year"),
        "type": kind,
        "venue": source.get("display_name"),
        "doi": normalise_doi(work.get("doi")) or None,
    }


def to_yaml(entry: dict, today: dt.date) -> str:
    quote = lambda text: json.dumps(text, ensure_ascii=False)  # noqa: E731
    lines = [
        f"- title: {quote(entry['title'])}",
        f"  authors: [{', '.join(quote(name) for name in entry['authors'])}]",
        f"  year: {entry['year']}",
        f"  type: {entry['type']}",
    ]
    if entry["venue"]:
        lines.append(f"  venue: {quote(entry['venue'])}")
    if entry["doi"]:
        lines.append(f"  doi: {entry['doi']}")
    lines.append(f"  draft: true   # imported from OpenAlex on {today.isoformat()}. Check, then delete this line.")
    return "\n".join(lines)


def missing(works: list[dict], existing: list[dict]) -> list[dict]:
    dois = {normalise_doi(p.get("doi")) for p in existing if p.get("doi")}
    titles = {normalise_title(p.get("title")) for p in existing}
    found = []
    for work in works:
        entry = to_entry(work)
        if not entry["title"] or not entry["year"]:
            continue
        doi, title = entry["doi"] or "", normalise_title(entry["title"])
        if (doi and doi in dois) or title in titles:
            continue
        dois.add(doi)
        titles.add(title)
        found.append(entry)
    found.sort(key=lambda e: (-e["year"], e["title"]))
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--write", action="store_true", help="append new records to content/publications.yml as drafts")
    parser.add_argument("--from-file", metavar="JSON", help="read a saved OpenAlex response instead of calling the API")
    args = parser.parse_args()

    profile = yaml.safe_load(PROFILE.read_text(encoding="utf-8"))
    existing = yaml.safe_load(PUBLICATIONS.read_text(encoding="utf-8")) or []

    if args.from_file:
        works = json.loads(Path(args.from_file).read_text(encoding="utf-8")).get("results", [])
    else:
        orcid = profile.get("orcid")
        if not orcid:
            print("Add your ORCID iD to content/profile.yml first (orcid: 0000-0000-0000-0000).", file=sys.stderr)
            return 1
        try:
            works = fetch(orcid)
        except OSError as error:
            print(f"Could not reach OpenAlex: {error}", file=sys.stderr)
            return 1

    new = missing(works, existing)
    print(f"OpenAlex lists {len(works)} works. The site has {len(existing)}. New: {len(new)}.")
    if not new:
        return 0

    today = dt.date.today()
    block = "\n\n".join(to_yaml(entry, today) for entry in new)
    if args.write:
        with PUBLICATIONS.open("a", encoding="utf-8") as handle:
            handle.write(f"\n# ------------------------------------ imported {today.isoformat()}, to check ----\n\n{block}\n")
        print(f"Added {len(new)} draft(s) to {PUBLICATIONS.relative_to(ROOT)}. Check them, then remove 'draft: true'.")
    else:
        print("\n" + block + "\n\nRun again with --write to add these to content/publications.yml as drafts.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
