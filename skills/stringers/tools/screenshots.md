# `/screenshots` — six App Store screenshot directions from the app's real screens

Two rounds. **Round 1**: build six distinct five-slide screenshot directions (`1290×2796` RGB PNG) in parallel and put them on a clean interactive picker board (`app-store-listing/board/index.html`) so the user can inspect each set, preview how it looks on an iPhone App Store page, and pick one. **Round 2**: apply any slide notes from the board and export upload-ready files.

This command focuses strictly on **screenshots** — App Store ASO (titles, subtitles, keywords, and descriptions) belongs to `/aso`. Read [../references/aso.md](../references/aso.md) for the storefront library details; this command replaces its Step 4 with six parallel directions and the interactive picker board. Everything lands inside `app-store-listing/` at the project root (scratch files in `/tmp/stringers-aso/`), leaving existing project files untouched. `S` below is `<skill-dir>/scripts`.

## Tools you have

- **1,000-app Storefront Library** — real high-revenue store pages and their Slide 1–3 images (add `--lang en` when working in English):
  ```bash
  python3 <skill-dir>/scripts/stringers.py aso search "sleep" --cat health --limit 15   # id, revenue, tone, title, verdict
  python3 <skill-dir>/scripts/stringers.py aso get <id>       # full teardown
  python3 <skill-dir>/scripts/stringers.py aso images <id>    # Slides 1–3 → /tmp/stringers-aso/refs/<id>/
  ```
- **`stringers.py aso keywords "term one,term two"`** (optional, up to 5 terms, one live call) — returns Slide #1 thumbnails of the live top-3 search rivals so your cover stands out next to search neighbors.
- **`S/render-aso.py`** — renders `1290×2796` HTML slides to alpha-free 24-bit RGB PNGs and scales approved sets to `1206×2622` when needed.
- **`S/build-aso-board.py`** — turns `app-store-listing/board.json` into a browsable offline board (`app-store-listing/board/index.html`) with an iPhone App Store preview modal, single-slide note capture, and copy-back Agent prompt.

## Round 1: build six directions and open the picker board

1. **Understand the app and gather real screens.**
   Read the README, source code, and existing store metadata, then open every real screenshot in the repo (`Screenshots/`, `fastlane/screenshots/`, `docs/`). If no usable captures exist, capture real screens from iOS Simulator (`xcrun simctl status_bar booted override --time 9:41 --batteryLevel 100 --batteryState charged` → `xcrun simctl io booted screenshot 01.png`) or from a temporary web build at 430×932 @3×; if neither is possible, list the 5 screens to capture and stop.
   Read the project's theme and style files (`Theme.swift`, CSS tokens, app icon) and note its light/dark palette and heading font in `/tmp/stringers-aso/theme.md`. If the app is already live on the App Store, save its current store screenshots to `app-store-listing/current/` for preview comparison.

2. **Pick six relevant references.**
   Search by category, job, and audience relevance first (`aso search`), then choose six visually distinct high-revenue storefronts, read their teardowns (`aso get`), and open their Slide 1–3 images (`aso images`):
   - Aim for **4 closely relevant peers** (same category or audience) plus up to **2 tone-compatible cross-category inspirations**, so every set feels right at home for this app.
   - **2 on-brand sets + 4 reference-led styles:** `option-1` (the app's dark palette) and `option-2` (the app's light palette) use the colours and typography from `theme.md`, borrowing only layout craft from their references; `option-3` through `option-6` follow their reference's visual style.

3. **Build six sets in parallel.**
   Create `app-store-listing/option-{1..6}` and `/tmp/stringers-aso/option-{1..6}`, run one quick test render with `render-aso.py` to confirm Chrome and fonts are ready, then launch **six parallel subagents** (if subagents aren't available, build three sets yourself: own dark, own light, and one peer-inspired direction):
   - Give each subagent one reference, one audience/value angle, the app's real screenshots and facts, and its own folders — let each choose its own opening hook, slide order, and visual craft.
   - Each subagent builds five `1290×2796` HTML slides from real captures, renders them with `render-aso.py`, opens every PNG (checking readability at search-thumbnail size) to polish clipping, overlaps, stray platform words, or unsupported claims, keeps scratch files in `/tmp/stringers-aso/option-N/`, and **keeps each set's final HTML next to its PNGs in `option-N/`** so Round 2 edits work reliably later.
   - Keep headlines punchy and backed by the visible UI; for data or curation apps, keep the subject clear when quoting third-party product numbers.

4. **Review and build the board.**
   Skim all 30 PNGs (redo any set that collides in hook, misses the app's palette on options 1–2, or has rough edges). Write `app-store-listing/board.json`:
   ```json
   {
     "lang": "zh",
     "app": {
       "name": "App Name", "icon": "icon.png", "category": "Business", "age": "4+",
       "developer": "Dev Name", "language_code": "ZH", "language": "+ 2",
       "store": { "name": "Store Title", "subtitle": "Subtitle", "description": "Description" }
     },
     "sets": [
       { "n": 1, "name": "Set Title", "tag": "本家深色", "desc": "One-line visual note",
         "why": "1-2 short sentences on why this direction fits",
         "dir": "app-store-listing/option-1" }
     ]
   }
   ```
   Give every set a `why`: one or two plain sentences on who it suits and what makes it catch the eye, based on what is really in the images, with no jargon or invented numbers. The board shows it under the set's title; reference apps stay off the board.
   Include `"current": { "dir": "app-store-listing/current" }` when live store screenshots were saved. Then build the board:
   ```bash
   python3 <skill-dir>/scripts/build-aso-board.py app-store-listing/board.json          # local offline board
   python3 <skill-dir>/scripts/build-aso-board.py app-store-listing/board.json --upload # hosted 7-day link (ask first)
   ```
   By default the board stays local (`app-store-listing/board/index.html`). Only pass `--upload` after letting the user know that compressed preview images will be uploaded to `stringers.io`, anyone with the link can view them, and the board auto-deletes after 7 days (if upload fails, fall back cleanly to the local board).
   Reply in the user's language with the board link/path, a one-line summary of each of the six directions, your top pick, and the reference apps used. Then stop and wait for the user to pick a set from the board.

## Round 2: polish and export finals

When the user pastes their chosen set and any slide notes from the board:

1. **Apply slide notes cleanly.**
   For each noted slide, back up the original PNG to `option-N/before/`, update the saved HTML in `option-N/`, re-render with `python3 <skill-dir>/scripts/render-aso.py`, and visually inspect before vs. after. Leave untouched slides unchanged.

2. **Export upload-ready files.**
   Copy the five final `1290×2796` 24-bit RGB PNGs (no alpha) into `app-store-listing/final/1290x2796/`. Check Apple's [screenshot specifications](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications/) — if Apple requires a second iPhone size or the user requests it, also render `final/1206x2622/` via `render-aso.py --size 1206x2622`. If the project supports iPad (`TARGETED_DEVICE_FAMILY` includes `2` or `supportsTablet: true`), note that iPad screenshots are also required.

3. **Mark the board final and deliver.**
   Update `board.json` (`done: [N]`), re-run `build-aso-board.py`, and report the final upload directory, pixel/RGB check results, and any capture caveats. Leave the other `option-*` folders intact in case the user wants to revisit them.
