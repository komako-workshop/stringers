# `/aso-localize` — multi-locale App Store copy & screenshot localization

Two lightweight decisions: **Step 0** picks target markets in chat; **Round 1** re-researches local search demand and re-lays out `1290×2796` screenshots for each chosen market on one offline review board (`/tmp/stringers-aso-localize/<project>/board/index.html`) without touching project files; **Round 2** applies the user's pasted notes, drafts Promotional Text and full Description per locale, and writes upload-ready files into the project.

Literal translation misses how locals search and breaks screenshot typography — German and French run 30–50% longer than English, while Japanese, Korean, and Traditional Chinese need native fonts, deliberate line breaks, and 100-byte keyword awareness. See [../references/data-layer.md](../references/data-layer.md) for CLI flags and quotas, [aso.md](aso.md) for single-market ASO, and [screenshots.md](screenshots.md) for initial screenshots. `S` below is `<skill-dir>/scripts`.

## Tools you have

- **Live 11-store Apple Ads popularity & autocomplete** (`US/GB/JP/DE/CN/TW/HK/KR/FR/CA/AU`, up to 5 comma-separated terms/call):
  ```bash
  python3 <skill-dir>/scripts/stringers.py aso keywords "家計簿,貯金,予算" --country jp
  ```
  On exit code 3, share the link printed by the CLI and continue with `aso-copy.py rank`. Outside the 11 stores, rely on `rank` top-10 search results and set `data_scope: "search_only"` on the board.
- **Free local Apple search, namesake check & field checker**:
  ```bash
  python3 <skill-dir>/scripts/aso-copy.py rank "家計簿" "かけいぼ" --name "App" --country jp --save jp-rank.json
  python3 <skill-dir>/scripts/aso-copy.py check draft.json --rivals jp-rank.json --category Finance
  ```
- **Screenshot rendering with layout inspection** (`1290×2796` alpha-free 24-bit RGB PNGs + overflow/overlap/orphan check):
  ```bash
  python3 <skill-dir>/scripts/render-aso.py slides/*.html -o <dir> --check-layout --layout-json layout.json
  ```
- **Offline multi-locale review board**:
  ```bash
  python3 <skill-dir>/scripts/build-aso-localize-board.py /tmp/stringers-aso-localize/<project>/board.json -o <dir>/board
  ```

## Step 0: pick markets in chat (skip if already named)

Read the project first to inventory what ships, which in-app i18n languages exist, and what visual assets are on hand:
- **After `/aso` and `/screenshots`**: reuse the finalized copy and HTML slide templates directly.
- **Store screenshots only**: rebuild editable HTML from raw captures when present, or cleanly crop the inner device screen from finished graphics (ask for raw captures if a crop would look rough).
- **Code or App Store link only**: localize the three indexed fields first and list the 5 screens to capture (`ui_status: "no_shots"`).

If the user already named target markets (e.g. `/aso-localize Japan Germany`), jump straight to Round 1. Otherwise probe 1–2 core terms across relevant 11-store markets and show a short Markdown table in chat: market + locale (`ja`, `ko`, `de-DE`, `zh-Hant` TW vs HK, `fr-CA` vs `en-CA`), real local search term, official popularity, competition feel, and whether the app ships that UI language. Recommend 3 contrasting markets by default (no hard cap; batch larger sets). Where the client offers a native multi-select prompt, attach it below the table; otherwise wait for a one-line reply ("looks good" or "1, 3, plus France").

## Round 1: research, re-lay out screenshots, and open the board

Keep all Round 1 artifacts under `/tmp/stringers-aso-localize/<project>/` so the repo stays clean.

1. **Re-research every chosen market locally.**
   Discover how native users search for this job instead of translating the English list. Verify candidates with `aso-copy.py rank --country <cc>` and `stringers.py aso keywords --country <cc>`, run the local namesake check, and validate Name (30), Subtitle (30), and Keywords (100) with `aso-copy.py check`. For Japanese, Korean, and Chinese, front-load the strongest terms inside the 100-byte UTF-8 safe zone. Record both selected terms and skipped literal-translation traps, and include a concise back-translation in the user's language for every foreign field.

2. **Re-lay out and inspect screenshots per script.**
   Rewrite slide headlines idiomatically around the researched local terms and tune typography per language:
   - **German / French / Spanish**: step headline size down and adjust line height for 30–50% longer phrasing; follow native casing (e.g. German nouns capitalized, prepositions lowercase).
   - **Japanese / Korean / Traditional Chinese**: use native CJK fonts (`Noto Sans CJK JP/KR/TC`, Hiragino, Apple SD Gothic Neo, PingFang TC) with `word-break: keep-all` or intentional line breaks so katakana words never split mid-word and no orphan character drops onto the last line.
   - **Honest UI boundary**: use real localized in-app screens when the app supports that language (`ui_status: "native"`); when the app UI is not translated yet, keep real original screens inside the phone frame, localize outer headlines only, and mark `ui_status: "outer_only"`.

   Run `render-aso.py ... --check-layout`, fix any flagged overflow, device overlap, or orphan line, and **open every rendered PNG with your own eyes** before building the board.

3. **Build and hand over the multi-locale board.**
   Write `board.json` with the base locale on top and every target market below (including `live` current titles/screenshots when already on the App Store), then run `build-aso-localize-board.py`.

   The board (`index.html`) is the real deliverable — every locale's verified metadata, 100-byte line, back-translations, per-term evidence, and 5-slide comparisons live inside. The script tries to open it in a browser on desktop and prints its full path and `opened: yes|no`. Hand the board over in the user's language: make sure they know where to open it (or that it is already open), highlight the biggest real-data findings and typography fixes with enough substance to be useful while drawing them into the board rather than replacing it, and mention that copying from the bottom bar returns their per-locale approvals and notes here for Round 2. Stop before editing project files.

## Round 2: refine and write upload-ready files

Apply the user's pasted approvals, dropped keywords, copy notes, and slide notes:
- Re-check every edited locale with `aso-copy.py check` (flag over-limit edits rather than silently trimming).
- Update HTML for any noted slide, re-render with `render-aso.py --check-layout`, and visually verify the PNG.
- Draft idiomatic **Promotional Text** (≤170) and full **Description** (≤4000, grounded in shipped features) per approved locale.

Write finalized outputs cleanly into the project:
- Metadata to `fastlane/metadata/<locale>/` (`name.txt`, `subtitle.txt`, `keywords.txt`, `promotional_text.txt`, `description.txt`) or the existing metadata folder, leaving untouched locales intact.
- Approved `1290×2796` 24-bit RGB PNGs (and HTML sources) to `app-store-listing/<locale>/` (plus `1206×2622` via `render-aso.py --size 1206x2622` if needed).

Report every written path, final counts, and any honest caveats (`outer_only` UI or stores outside the 11-country Apple Ads set). Natural next step: [preflight.md](preflight.md).
