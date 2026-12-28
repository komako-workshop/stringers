# `/aso-localize` — multi-locale App Store copy & screenshot localization

Two lightweight steps: **Step 0** reads the project, judges how broadly this app should localize, and proposes a tailored scope right in chat; **Round 1** auto-runs local keyword research, `1290×2796` screenshot layout, automated checks, and visual QA, then opens one offline spot-check board (`/tmp/stringers-aso-localize/<project>/board/index.html`) without touching project files; **Round 2** applies any notes (or accepts the verified batch as-is), drafts Promotional Text and full Description per locale, and writes upload-ready files.

Literal translation misses how locals search and breaks screenshot typography — German and French run 30–50% longer than English, while CJK scripts need native fonts, clean breaks, and 100-byte keyword awareness. Because users rarely read every target language, automated checks (`aso-copy.py check`, `render-aso.py --check-layout`) plus your visual inspection carry the quality bar while the board serves as a fast spot-check surface. See [../references/data-layer.md](../references/data-layer.md), [aso.md](aso.md), and [screenshots.md](screenshots.md).

## Tools you have

- **Live 11-store Apple Ads popularity & autocomplete** (`US/GB/JP/DE/CN/TW/HK/KR/FR/CA/AU`, up to 5 comma-separated terms/call):
  ```bash
  python3 <skill-dir>/scripts/stringers.py aso keywords "家計簿,貯金,予算" --country jp
  ```
  On exit code 3, share the printed link and continue with `aso-copy.py rank`. Outside the 11 stores, rely on `rank` top-10 search results and set `data_scope: "search_only"`.
- **Free local Apple search, namesake check & field checker**:
  ```bash
  python3 <skill-dir>/scripts/aso-copy.py rank "家計簿" "かけいぼ" --name "App" --country jp --save jp-rank.json
  python3 <skill-dir>/scripts/aso-copy.py check draft.json --rivals jp-rank.json --category Finance
  ```
- **Screenshot rendering with layout inspection** (`1290×2796` 24-bit RGB PNGs + overflow/overlap/orphan check):
  ```bash
  python3 <skill-dir>/scripts/render-aso.py slides/*.html -o <dir> --check-layout --layout-json layout.json
  ```
- **Offline multi-locale board**:
  ```bash
  python3 <skill-dir>/scripts/build-aso-localize-board.py /tmp/stringers-aso-localize/<project>/board.json -o <dir>/board
  ```

## Step 0: assess the app and recommend a localization scope (skip if locked)

If the user explicitly locked an exact list or scope (e.g. "only Japan and Germany", "all 39 locales"), jump straight to Round 1. Broad or illustrative phrasing like "overseas markets" or "英/日/韩/德等市场" still goes through Step 0.

Read the project first and judge how widely it makes sense to localize using one general principle: **if someone who only reads the local language downloads this app from a localized store page, can they actually use it smoothly without leaving a 1★ review?**
- The lower the reading barrier (visual/minimal-text flows, or UI and content already translated into many languages), the wider you should recommend going — up to the ~11–14 core high-revenue markets (with cross-localization slots like `es-MX` in US and `fr-CA` in CA) or even all **39 App Store locales** (full slides for core markets, `ui_status: "text_only"` locally researched copy for long-tail locales so App Store Connect inherits primary screenshots).
- The more the experience depends on untranslated dynamic content, regional services, or heavy reading in one language, the tighter you should keep the recommendation around languages and markets where users can actually read it (and be candid about 1★ risk if testing extra markets).
- Factor in **upload friction** (`fastlane/`, `store.py`, or ASC API makes 14–39 locales effortless; manual web copy-paste favors a focused batch) and **visual assets** (`/screenshots` HTML, finished graphics to crop, or `ui_status: "no_shots"`).

Probe a few flagship terms for key markets, then propose **one recommended scope with a plain-language reason** plus 1–2 tighter or broader alternatives along that spectrum. Wait for a one-line go-ahead (or native selection) before running Round 1 automatically end to end.

## Round 1: auto-run research, screenshots, QA, and open the board

Keep Round 1 artifacts under `/tmp/stringers-aso-localize/<project>/` (parallelize research and rendering in batches when localizing many markets).

1. **Local keyword research per locale.**
   Research native search phrasing instead of translating English. Verify with `aso-copy.py rank --country <cc>` and `stringers.py aso keywords --country <cc>` (for the 11 stores), check local namesakes, and pass `aso-copy.py check` for Name (30), Subtitle (30), and Keywords (100). Front-load strongest CJK terms inside the 100-byte UTF-8 safe zone. Record skipped literal traps and short back-translations.

2. **Per-script screenshot layout & automated + visual QA.**
   Skip rendering for `text_only` long-tail locales (App Store Connect inherits primary screenshots) or `no_shots` projects (list needed captures). For full-slide locales, rewrite headlines idiomatically:
   - **German / French / Spanish / Portuguese**: scale headline size down for 30–50% longer strings and keep native casing.
   - **Japanese / Korean / Traditional Chinese**: use native CJK fonts (`Noto Sans CJK JP/KR/TC`, Hiragino, Apple SD Gothic Neo, PingFang TC) with `word-break: keep-all` so katakana never splits mid-word and no orphan character drops onto the last line.
   - **Honest UI boundary**: use real localized screens when supported (`ui_status: "native"`); otherwise keep real original screens inside the frame, localize outer headlines only, and mark `ui_status: "outer_only"`.

   Run `render-aso.py ... --check-layout`, fix every overflow, device overlap, or orphan warning, and **open rendered PNGs with your own eyes**.

3. **Build and hand over the spot-check board.**
   Write `board.json` (base locale on top, all target locales below, plus `live` titles/screenshots when live) and run `build-aso-localize-board.py`.

   The board (`index.html`) is the real deliverable — verified metadata, 100-byte line, back-translations, per-term evidence, risk flags (`outer_only`, `search_only`, `text_only`), and 5-slide comparisons live inside, defaulting to approved-after-QA so the user only spot-checks flagged items. The script tries to open it on desktop and prints its full path and `opened: yes|no`. Hand the board over in the user's language: make sure they know where to open it (or that it is already open), highlight top real-data wins and risk flags with enough substance to be useful while drawing them into the board rather than replacing it, and note that confirming (or pasting tweaks from the bottom bar) runs Round 2 write-out. Stop before touching project files.

## Round 2: apply tweaks and write upload-ready files

Apply any pasted notes (or write directly when the user accepts the verified batch): re-check edited locales with `aso-copy.py check`, re-render and inspect noted slides, and draft idiomatic **Promotional Text** (≤170) and **Description** (≤4000, noting UI language plainly for `outer_only` markets).

Write finalized metadata into `fastlane/metadata/<locale>/` (or the repo's existing config) and export `1290×2796` 24-bit RGB PNGs + HTML sources to `app-store-listing/<locale>/` (plus `1206×2622` via `render-aso.py --size 1206x2622` if needed). When writing many locales without automated upload, note how `fastlane deliver` avoids manual pasting. Report written paths, counts, and caveats. Natural next step: [preflight.md](preflight.md).
