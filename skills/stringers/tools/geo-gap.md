# `/geo-gap` — apps worth taking across a language border

The user wants mobile app opportunities that travel: proven in one language market, in real demand in another, still unserved or badly served there, and able to pay a small team that brings them over. Just as useful: the gaps that only look empty.

## What you have

`python3 <skill-dir>/scripts/geo-gap.py <command> … --dir <folder>` — full answers land in `data/`, pictures in `evidence/`: look at them.

**A library of work already done.** `pool` is updated daily. At the start of 2027 it held 2,392 market cells in 9 countries: 314 checked openings and 1,264 traps that look open and are taken.

- `pool --summary` — countries, tracks, the best ones, what it all taught
- `pool [--target jp] [--tier B,C] [--track …] [--limit 30]` — openings, best first
- `pool --q "宠物|dog"` — openings, traps and drop-outs with these words
- `pool --item <id>` — one in full: demand, rivals, substitutes, complaints, localization, a two-week test
- `pool --crowded [--target jp]` — the traps, and who holds them

**Live tools**, any market:

- `countries <app>` — one iPhone app in 10 countries: ratings, charts, translation (run sequentially, not several `countries` calls in parallel, to avoid Apple storefront rate limits)
- `aso "<term>,<term>" --country jp` — native search demand and the real top 10
- `app <app> --country jp` — one app in depth: prices, pictures, paywalls, ads, local 1–2★ reviews
- `apps "…"` · `waves "…"` · `wave <key>` — 2.6M+ apps and proven niches
- `social <action> --arg k=v` — live Meta ads (`country=JP`), TikTok, YouTube, Reddit; 25 credits a job
- `playbooks "…"` · `playbook <slug>` — guides with figures

The web is yours too, in the local language. How to read the numbers: [../references/data-layer.md](../references/data-layer.md).

## How they fit together

- **An open question** ("what is worth doing now?"), with or without a country or a background: the pool answers it. Choose and re-rank by what this person can really build, sell and keep up; a pool score knows nothing about them. With no country named, judge across all nine. Don't stop to ask.
- **A direction, an app, or a market outside the nine**: see what `pool --q` already knows, then dig live.
- The pool is dated. What you are about to recommend deserves a quick live look: who has come since `checked`, and the real store pictures, paywalls and ads that let the reader see it. Hand over the likeliest traps as well.
- An empty-looking market often hides a low-ranked app launched months ago, a local rival under another name, or a winner outside the App Store (a website, mini program, shop, class, a feature of a big app). Search by the wedge's own phrasing and look inside those results.
- Translating the interface alone rarely works; the opening is usually something local.

## The bar

Write a deep, professional, richly illustrated report (with real screenshots, paywalls, ads and charts) from which the user can pick one or two opportunities and start testing them: real evidence, honest doubts, a judgement on each.

## Hand it over

Write `<folder>/geo-gap.json` in the user's language and run `python3 <skill-dir>/scripts/geo-gap-report.py <folder>` (`--help` has every field, picture and chart). On a desktop it opens the report and prints its full path and `opened: yes|no`. In the chat, give a guide to it with a judgement of your own.
