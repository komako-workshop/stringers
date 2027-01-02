# `/aso` — App Store ASO (title, subtitle, keywords & decision board)

Two rounds. **Round 1**: read what the app ships, research real user search demand across four angles, verify one focused ASO direction (Name, Subtitle, Keywords), and open a lightweight offline **App Store ASO** decision board (`/tmp/stringers-aso/<project>/board/index.html`) without touching project files. **Round 2**: apply the user's pasted direction notes, draft Promotional Text and full Description alongside the verified ASO fields, and write the metadata into the project.

This command focuses on **App Store ASO** (the three search-indexed fields first, then listing copy on save) — screenshots belong to [screenshots.md](screenshots.md). See [../references/data-layer.md](../references/data-layer.md) for shared CLI flags, quotas and exit codes, and [../references/aso.md](../references/aso.md) for the ASO track.

## Tools and data

- **Local Apple search & draft checker (`<skill-dir>/scripts/aso-copy.py`, no key needed)**
  - `python3 <skill-dir>/scripts/aso-copy.py rank "term one" "term two" … --name "App Name" --country us --save rank.json`
    Fetches Apple's public search top-10 (rating counts, release dates, how many top-10 titles carry the term, plus rival icons/screenshots) and search-box autocomplete with its suggestion rank. Keep batches modest (~10–15 terms per call) to avoid Apple rate limits, and fall back to `stringers.py aso keywords` if Apple throttles. `--name` checks for namesakes locally against returned apps so an unreleased name is never sent to Apple — a local "none" is **not** full clearance, so never set `safe: true` without also verifying the name directly in the App Store.
  - `python3 <skill-dir>/scripts/aso-copy.py check draft.json --rivals rank.json --category Finance`
    Accepts `draft.json` (format in `--help`) or a `fastlane/metadata/<locale>/` folder. Reports exact character counts and flags limit overruns, comma/space issues, cross-field or plural duplicates, rival brands, price terms, and the UTF-8 100-byte cutoff for CJK keywords.
- **Stringers ASO library & live popularity (`<skill-dir>/scripts/stringers.py aso`, add `--lang en` when working in English)**
  - `python3 <skill-dir>/scripts/stringers.py aso keywords "term one,term two" --country us`
    Live Apple Ads Top-500 popularity across 11 stores (`US/GB/JP/DE/CN/TW/HK/KR/FR/CA/AU`; empty means not in Top-500 or unsupported store) and autocomplete long-tails, up to 5 comma-separated terms per call. On exit code 3, share the link printed by the CLI and continue with `rank` alone.
  - `python3 <skill-dir>/scripts/stringers.py aso search "budget" --cat finance --limit 10` (plus `aso categories` and `aso get <id>`)
    Searches 1,000 high-revenue US App Store pages locally (cached 24h) to see how earning peers weave brand and search terms into 30 characters.
- **Offline App Store ASO decision board (`<skill-dir>/scripts/build-aso-copy-board.py`)**
  - `python3 <skill-dir>/scripts/build-aso-copy-board.py /tmp/stringers-aso/<project>/board.json -o /tmp/stringers-aso/<project>/board --rank rank.json`
    Packs the single verified ASO direction (Name, Subtitle, Keywords with 100-byte line), full per-term lookup evidence, skipped traps, namesake check, and a true-ratio `393:852` iPhone search preview with real rival neighbors into one offline `index.html` with a copy-back decision bar.

## App Store ASO context

- **What affects search vs. conversion** ([Apple Search docs](https://developer.apple.com/app-store/search/)): **Name** (30), **Subtitle** (30), and **Keywords** (100, plain `,`, no spaces around commas) are indexed and combined across fields + primary category, so duplicates and plurals add no reach. **Promotional Text** (170) and **Description** (4000; ~3 lines before "more") are not indexed on iOS and can wait for Round 2 finalization.
- **Review & CJK byte ambiguity**: Prices or "free" in Name/Subtitle hit Guideline 2.3.7; competitor brands risk rejection. For CJK keywords (3 bytes/char), Apple's docs vary between "100 characters" and "100 bytes" — front-loading core terms keeps them safe, and `check` prints the 100-byte cutoff.
- **User-first keyword discovery**: Think like someone opening App Store search, not like the codebase. Cast wide across four angles — (1) how users describe their **problem or job**, (2) **audience or moment**, (3) terms recurring in **closest competitors' titles**, and (4) **second-round expansion** from Apple's round-1 autocomplete hints. Keep only terms where most searchers want this app, and verify every chosen keyword with `rank` so nothing is filler.
- **Storefront & project metadata**: Default to the project's target country (otherwise US for English, CN for Simplified Chinese). Metadata usually lives in `fastlane/metadata/<locale>/` (`name.txt`, `subtitle.txt`, `keywords.txt`, `promotional_text.txt`, `description.txt`) or a config like `store.config.json`; otherwise `app-store-copy.md` at the project root.

## Round 1: research and open the decision board

Ground the research in what the app actually ships today (code, UI strings, existing metadata). Run broad two-round `aso-copy.py rank` lookups across the four angles, check `stringers.py aso keywords` for official Top-500 popularity where relevant, and skim peer titles with `stringers.py aso search` when helpful. Surface any same-space namesake prominently (or remind the user to double-check the name directly in the App Store if none turned up locally).

Assemble **one** verified ASO direction (Name, Subtitle, Keywords) checked via `aso-copy.py check`, write `board.json` with every chosen term's real lookup evidence and key skipped traps, and build the offline board with `build-aso-copy-board.py --rank ...`.

The board is the real deliverable — the real search preview, verified counts and 100-byte line, and per-term lookup evidence are all inside. The script tries to open it in a browser on desktop and prints its full path and `opened: yes|no`. Hand the board over in the user's language: make sure they know where to open it (or that it is already open), introduce your recommended direction and namesake verdict with enough substance to be useful while drawing them into the board rather than replacing it, and mention that clicking copy in the board brings their decision back here to finalize and write metadata. Pause before writing any project file.

## Round 2: finalize and write

Apply the user's pasted decision (kept/dropped/swapped terms and any direction note), re-check with `aso-copy.py check` (flagging any over-limit edit rather than silently trimming), and write the companion Promotional Text and full Description (real features, clear free/paid boundaries; preserve an existing description's body if appropriate).

Write only the agreed fields into the project's existing metadata layout (leaving other files untouched), or create `app-store-copy.md` at the project root with each field in its own code block. Report written files and counts; if other locales make sense, note 1–2 worth localizing next (each needs fresh local keyword research, not literal translation). Natural next steps: [screenshots.md](screenshots.md) and [preflight.md](preflight.md).
