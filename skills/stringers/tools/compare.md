# `/compare` — where the real opening is in a niche

The user has a niche, direction, or set of competing mobile apps in mind and wants to know whether there is still a real way in today — and if so, what kind of winning play actually has room. Existing leaders are background, not the point; if the space has no easy opening left for a small team, say so plainly. If the request is too vague to look anything up, ask one short question; otherwise start.

## What you have

`python3 <skill-dir>/scripts/compare.py <command> … --dir <folder>` — full answers land in `data/`, pictures in `evidence/`: look at them.

- `waves "<query>"` · `wave <key>` — proven niches: Stringers' published analysis and every player, biggest first
- `apps "<query>" [--recent-days N] [--rev-min N] [--scope all]` — 2.6M+ apps by name or meaning
- `compare <k1> <k2> [k3] [k4]` — side by side: revenue, prices, real paywalls, longest-running Meta ads, complaints
- `app <key, link or name>` — one app in depth: story, ads, onboarding and paywall screens, newest 1–2★ reviews
- `aso "<term>,<term>" [--country us,jp,kr,de…]` — search demand and top holders by country
- `playbooks "<query>"` · `playbook <slug>` — empirical guides with real figures
- `social <action> --arg k=v` — live Meta ads, TikTok, YouTube, Reddit; 25 credits a job

Revenue is a third-party estimate of store income (web and hardware sales are outside it); `≤` is a ceiling. How to read the numbers: [../references/data-layer.md](../references/data-layer.md). The web is yours too.

## The bar

Write a deep, rigorous, richly illustrated report that a sharp founder or investor would actually base an entry decision on — clear conclusions grounded in real evidence (screenshots, ads, paywalls, figures, charts, users' own words), written for someone deciding what to do next, not summarizing history; for the opening you recommend, name the closest precedents, including those that tried it and stayed small.

## Hand it over

Write `<folder>/compare.json` in the user's language, then `python3 <skill-dir>/scripts/compare-report.py <folder>` (`--help` shows every field, picture and chart block):

```json
{"lang": "zh", "topic": "…", "title": "…", "call": "…", "tone": "go|change|careful|stop", "verdict": "…",
 "facts": [{"label": "…", "value": "…", "note": "…"}], "sections": [{"heading": "…", "md": "…"}], "gaps": ["…"]}
```

The report is what the user really wants. On a desktop the script opens it and prints its full path and `opened: yes|no`. Give them a guide to it with a judgement of your own.
