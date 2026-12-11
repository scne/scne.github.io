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
| Software, teaching, service, projects  | `content/activities.yml`    |
| Site address, menu, AI and TDM policy  | `content/site.yml`          |

Commit and push to `master`. The site rebuilds in about a minute.

The same data feeds the home page, `/publications/`, `/cv/` (print it to get a
PDF), the vCard behind "Save contact", `publications.bib` and the structured
data read by search engines. Lines marked `TODO` in the YAML files are the
places where a detail is still missing.

To add a portrait, put a square image in `static/img/` and set
`photo: /img/your-file.jpg` in `content/profile.yml`.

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

## AI Act and privacy checklist

The site is built to stay on the right side of Article 50 of the EU AI Act
(Regulation (EU) 2024/1689, transparency duties applicable since 2 August
2026) and to need no cookie banner.

What is already in place:

- **No AI system faces the visitor.** No chatbot, recommender or profiling,
  so the duty to announce an AI interaction (Art. 50(1)) does not arise.
- **AI assistance is disclosed** in the footer of every page and on
  `/ai-and-privacy/`. The wording follows `ai.reviewed_on` in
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
- **Privacy.** No cookies, no analytics, no third-party requests: fonts and
  scripts are served from the site itself.
- **Accessibility.** Keyboard and screen-reader friendly, reduced-motion
  aware, contrast checked in light and dark mode.

What would change the picture, and what to do then:

- You add a chatbot or any AI feature that talks to visitors: say so clearly
  at first contact.
- You publish AI-written text on matters of public interest without reviewing
  it: label it as AI-generated.
- You add analytics, embeds or anything that sets cookies: update
  `/ai-and-privacy/` and check whether consent is needed.

This is a practical checklist, not legal advice.

## How it is put together

```
content/      the data (YAML)
templates/    Jinja2 templates, one per page
static/       CSS, a little JavaScript, fonts, images
tools/        optional helpers (publication sync, share image)
build.py      content + templates + static -> _site/
```

Design notes: the Libertinus family (the typefaces of ACM proceedings) for all
text, and the viridis colour scale reserved for one job, showing time. Each
dot on the card is a publication, coloured by year.

`tools/make_card_image.py` regenerates `static/img/card.png`, the preview
image used when the site is shared. It is optional and needs Playwright.

## Credits

Fonts: Libertinus Serif, Libertinus Serif Display and Libertinus Sans, under
the SIL Open Font License (see `static/fonts/LICENSE.txt`). Publication
metadata: OpenAlex (CC0). Layout and code drafted with Claude (Anthropic).
