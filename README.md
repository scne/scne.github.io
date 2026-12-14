# scne.github.io

Personal site of Claudio Pomo: an e-card, a publication list and a CV, all
generated from a handful of YAML files.

No theme, no framework, no JavaScript dependencies. One Python script turns
`content/` into static HTML, and GitHub Actions publishes it.

## Edit the content

| To change                              | Edit                        |
| -------------------------------------- | --------------------------- |
| Name, role, bio, links, interests      | `content/profile.yml`       |
| Positions, education, qualifications   | `content/experience.yml`    |
| Publications                           | `content/publications.yml`  |
| News posts                             | `content/news/*.md`         |
| Software, teaching, service, projects  | `content/activities.yml`    |
| Site address, menu, AI and TDM policy  | `content/site.yml`          |

Commit and push to `master`. The site rebuilds in about a minute.

The same data feeds the home page, `/publications/`, `/news/`, `/cv/` (print
it to get a PDF), the vCard behind "Save contact", `publications.bib` and the
structured data read by search engines. Lines marked `TODO` in the YAML files are the
places where a detail is still missing.

To add a portrait, put a square image in `static/img/` and set
`photo: /img/your-file.jpg` in `content/profile.yml`.

The contact links show a plain, generic icon next to each name. To show a
service's own icon instead, download it from the service and put the file in
`static/icons/`. There is no need to rename it: a file is matched to its link
by a word in its name (`github`, `linkedin` or `in-bug`, `orcid`, `scholar`,
`dblp`, `mail`), so `GitHub_Invertocat_Black.svg` or `ORCID_iD.svg` work as
they are. SVG and PNG are accepted. Files are shown exactly as provided, at
24 px.

- **Dark theme.** A file with `white` or `dark` in its name is used on the
  dark theme, next to the regular one. A one-colour SVG with no such partner
  is inverted there, so it stays visible.
- **ORCID.** With ORCID's own icon in place, the link shows your iD number
  next to it, as the ORCID display guidelines ask.
- **Email.** `email.svg` is an envelope drawn for this site, not taken from an
  icon set. To use another one, replace it with a file that has `mail` in its
  name.
- **Rules of use.** Each service publishes its icon with its own rules. Read
  them before adding a file. Files with `lockup` in the name (a logo with the
  name beside it) are ignored, because they are too wide for an icon.

The build prints which file it picked when several fit the same link.

## Write a news post

Add a Markdown file to `content/news/`, named `YYYY-MM-DD-short-title.md`:

```
---
title: Paper accepted at RecSys
date: 2027-07-01
summary: One or two sentences that say what the post is about.
---

The text of the post, in Markdown. Links, lists and images work.
```

The post appears on `/news/` and in the feed at `/news/feed.xml`. Add
`draft: true` to the header to keep a post
off the site until it is ready, for example while you are still checking a
text that was drafted with AI.

### What search engines get

Each post page carries its own metadata, built from the header. There is
nothing to fill in besides `title`, `date` and `summary`.

- **Summary.** It is shown in the news list and the feed, and it is also the
  description that search engines and link previews show under the title.
  Write it for someone who has not seen the post, and keep it under about 150
  characters. The build warns when it is missing or very long.
- **Updated.** When you change a post in a way that matters, add
  `updated: 2027-07-10` to the header. The page then shows both dates, and
  search engines and feed readers are told the post changed.
- **Structured data.** The page describes itself as a blog post (schema.org
  `BlogPosting`) with headline, description, dates and you as the author. A
  paper that the post links to by DOI and that is in
  `content/publications.yml` is listed as a citation.
- **Sitemap.** `/sitemap.xml` gives each post the date of its last change.
  Other pages get no date, because a date that moves at every build is
  ignored.
- **Time zone.** Dates are given with the time zone set in
  `content/site.yml` (`timezone`).

To check a page after it is published, paste its address into Google's Rich
Results Test. To have Google read the sitemap, add the site in Google Search
Console and submit `sitemap.xml` there.

## Preview on your computer

```
pip install -r requirements.txt
python build.py --serve
```

Then open http://localhost:8000. If a YAML file has a problem, the build stops
and says which entry to fix.

## Publish (one-time setup)

In the repository on GitHub, open **Settings > Pages** and set **Source** to
**GitHub Actions**. From then on `.github/workflows/deploy.yml` builds and
deploys on every push to `master`.

## Keep publications up to date

```
python tools/sync_publications.py           # what is on OpenAlex but not here
python tools/sync_publications.py --write   # add those records as drafts
```

Imported records carry `draft: true` and stay hidden until you check them and
delete that line. Existing entries are never modified. OpenAlex metadata is
sometimes rough (venue names, title capitals, preprints that duplicate a
published paper), which is why nothing is published automatically.

Set `selected: true` on a publication to feature it on the home page.

## AI Act checklist

The site is built to stay on the right side of Article 50 of the EU AI Act
(Regulation (EU) 2024/1689, transparency duties applicable since 2 August
2026).

What is already in place:

- **No AI system faces the visitor.** No chatbot or recommender, so the duty
  to announce an AI interaction (Art. 50(1)) does not arise.
- **AI assistance is disclosed** in the footer of every page, under the
  title of each news post, and on `/ai-transparency/`. The wording follows
  `ai.reviewed_on` in
  `content/site.yml`: until you set a date it says "author review pending";
  after that it states that you reviewed the content and hold editorial
  responsibility, which is the condition under which AI-drafted text needs no
  label (Art. 50(4)).
- **No deepfakes.** If you ever add an AI-generated or AI-edited photo, audio
  or video, set `ai.synthetic_media: true` and label the item where it
  appears.
- **Machine-readable policy for AI crawlers.** `ai.reserve_tdm_rights`
  switches the text-and-data-mining opt-out (Directive (EU) 2019/790,
  Art. 4(3), the reservation that AI model providers must honour under AI Act
  Art. 53(1)(c)). It drives `/.well-known/tdmrep.json`, a meta tag and
  `robots.txt`.
- **Accessibility.** Keyboard and screen-reader friendly, reduced-motion
  aware, contrast checked in light and dark mode.

What would change the picture, and what to do then:

- You add a chatbot or any AI feature that talks to visitors: say so clearly
  at first contact.
- You publish AI-written text on matters of public interest without reviewing
  it: label it as AI-generated.

This is a practical checklist, not legal advice.

## How it is put together

```
content/      the data (YAML) and the news posts (Markdown)
templates/    Jinja2 templates, one per page
static/       CSS, a little JavaScript, fonts
tools/        optional helper (publication sync)
build.py      content + templates + static -> _site/
```

Design notes: deliberately plain. One type family (Libertinus, the typefaces
of ACM proceedings), black on white, one link colour, a light and a dark
theme, no images.

## Credits

Fonts: Libertinus Serif and Libertinus Sans, under
the SIL Open Font License (see `static/fonts/LICENSE.txt`). Publication
metadata: OpenAlex (CC0). Layout and code drafted with Claude (Anthropic).
