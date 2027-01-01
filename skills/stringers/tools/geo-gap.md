# `/geo-gap` — apps worth taking across a language border

The user wants mobile app opportunities that travel: proven in one language market, in real demand in another, still unserved or badly served there, and able to pay a small team that brings them over. They may name only a language or a country, or a direction too; into the US counts as well. Just as useful: the gaps that only look empty. If it is too vague to look anything up, ask one short question; otherwise start.

## What we have learned

- Two kinds of demand leave different traces. Apps people **search for** (tools, niche jobs) show in native search words and in how strong the local top 10 is. Apps people **stumble on** (AI, entertainment, trends) hardly show in search: look for money already made in two or more markets, for the untranslated original gathering ratings or income there by itself, and for category charts and native-language ads that are still empty.
- An empty-looking market often hides a local rival under another name, a feature inside a big local app, or a foreign app that has already localized well. The real winner may not be in the App Store: a website, mini program, shop or class. The specific wedge you come up with often already has a low-ranked app launched months ago; search by the wedge's own phrasing and look inside those results.
- Translating the interface alone rarely works. The opening is usually something local: a food database, drug names, exams, laws, a data source, a social channel, or an original that has shut down or left.

## What you have

`python3 <skill-dir>/scripts/geo-gap.py <command> … --dir <folder>` — full answers land in `data/`, pictures in `evidence/`: look at them.

- `pool [--target jp] [--q "…"]` — our dated, pre-checked matrix of 50 plays in 8 markets: kept, thrown out, never checked. A starting point to doubt and go beyond
- `waves "…"` · `wave <key>` — proven niches and every player
- `apps "…" [--recent-days N] [--rev-min N] [--scope all]` — 2.6M+ apps by name or meaning, any language
- `countries <app>` — ratings, chart places and translation of one iPhone app in 9 countries, `cn` included
- `aso "<term>,<term>" --country jp` — native search demand and the real top 10
- `app <app> --country jp` — one app in depth: description, prices, paywalls, longest-running ads, that country's 1–2★ reviews
- `social <action> --arg k=v` — live Meta ads (`country=JP`), TikTok, YouTube, Reddit; 25 credits a job
- `playbooks "…"` · `playbook <slug>` — guides with figures

Revenue is a third-party estimate; `≤` is a ceiling. How to read the numbers: [../references/data-layer.md](../references/data-layer.md). The web is yours too, in the local language.

## The bar

Write a deep, professional, richly illustrated report (with real screenshots, paywalls, ads and charts) from which the user can pick one or two opportunities and start testing them: real evidence, honest doubts, a judgement on each.

## Hand it over

Write `<folder>/geo-gap.json` in the user's language and run `python3 <skill-dir>/scripts/geo-gap-report.py <folder>` (`--help` has every field, picture and chart). On a desktop it opens the report and prints its full path and `opened: yes|no`. In the chat, give a guide to it with a judgement of your own.
