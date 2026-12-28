# `/pick-skill` — search 1,000+ tested design Skills for a direction, compare them, then install the chosen one

Stringers tested 1,000+ open-source design Skills on the same brief with and without each Skill, and keeps the results as cards plus an excluded list. When the user wants design Skills for a direction (landing pages, 3D/shaders, motion, micro-interactions, PPT slides, launch videos, diagrams, dashboards), search the tested library, read the strongest matches, and hand over a local comparison board (`index.html`). Nothing gets installed until they pick one.

For a new iOS app look without installing anything, [ui-inspire.md](ui-inspire.md) is the shorter road; for one animation, [motion.md](motion.md). Card fields and search words live in [../references/design-skills.md](../references/design-skills.md). `S` below is `python3 <skill-dir>/scripts/stringers.py`.

## 1. Search the direction

```bash
S skills search "落地页 landing page SaaS" --stack next.js,tailwind --commercial --free --limit 15
S skills search "滚动叙事 scrollytelling" --gpu60
S skills get <slug1,slug2,...>
S skills excluded
```

Start from what they asked to find. If they are working inside a project (or asked what fits the current project), take a quick read-only glance at the stack (`package.json`, `Package.swift`, `pubspec.yaml`) so `--stack` and your notes stay relevant; otherwise do not force a project check.

Run 1–3 searches with bilingual synonyms and sub-facets of the direction, putting hard limits in flags (`--stack`, `--cat`, `--commercial`, `--free`, `--without`, `--gpu60`). Read 12–20 full cards with `S skills get` before choosing — the one-line summary hides most `Avoid` caveats. If they asked about a named Skill, check `S skills get <name>` first; if it is excluded, explain why in the summary or chat instead of putting it on the board.

## 2. Build the board

Shortlist **5–10 distinct routes** (fewer only when the direction is genuinely narrow) and write `/tmp/stringers-pick-skill/board.json` in the user's language, then run `python3 <skill-dir>/scripts/build-pick-skill-board.py /tmp/stringers-pick-skill/board.json -o /tmp/stringers-pick-skill/board`:

```json
{"lang": "zh", "title": "…", "query": "<direction searched>", "matched": 122, "filters": ["optional stack / constraints"],
 "summary": "<how these picks split by route and which one to try first>",
 "picks": [{"slug": "<slug>", "hook": "<one-line highlight>", "why": "<one flowing paragraph: what it does well in this direction, how it differs from the rest, and any caveat to watch>"}]}
```

`why` is one flowing paragraph, as you would say it to them. No numbered parts, no fixed headings, no formula repeated from card to card. Weave any caveat (invoking by name, slow runs, style drift, license) naturally into the paragraph. The script validates every slug and fills in real ratings, metadata, and with/without screenshots or 60fps videos.

## 3. Hand it over, then install their pick

The board (`index.html`) is the real deliverable — the shortlisted Skills, side-by-side with/without diffs, and how they compare are all inside. The script tries to open it in a browser on desktop and prints its full path and `opened: yes|no`.

Hand the board over in the user's language: make sure they know where to open it (or that it is already open), introduce what you found and which Skill is worth looking at first — give it enough substance to be useful while drawing them into the board rather than replacing it — and mention that clicking 复制给 Agent / Copy for Agent on any card brings it back here to install.

When they pick one, check its card and repository README for the current install command, install it into the project (unless they ask for global), confirm how it triggers, and offer to test it on one small real slice.
