# `/aso-copy` — App Store title, subtitle, keywords and description

Two rounds. **Round 1**: read the app, check live search data and peers, and propose copy in chat without touching project files (scratch files go in `/tmp/stringers-aso-copy/<project>/`). **Round 2**: refine to the user's picks and write the agreed metadata into the project.

This command focuses on store **copy** — screenshots belong to [screenshots.md](screenshots.md). See [../references/aso.md](../references/aso.md) for the Storefront Library and live keyword API details.

## Tools and data

- **Local search & checker (`<skill-dir>/scripts/aso-copy.py`, no key needed)**
  - `python3 <skill-dir>/scripts/aso-copy.py rank "term one" "term two" … --name "App Name" --country us --save rank.json`
    Fetches Apple's public search top-10 (rating counts and release dates, showing real intent and whether newer or low-rating apps have room) plus search-box autocomplete. `--name` checks for namesakes locally against returned apps so an unreleased name is never sent to Apple.
  - `python3 <skill-dir>/scripts/aso-copy.py check draft.json --rivals rank.json --category Finance`
    Accepts `draft.json` (format in `--help`) or a `fastlane/metadata/<locale>/` folder. Reports exact character counts and flags limit overruns, comma/space issues, cross-field or plural duplicates, rival brands, price terms, and the UTF-8 100-byte cutoff for CJK keywords.
- **Live popularity (`check_aso_keywords`, see [../references/aso.md](../references/aso.md))**
  Via `/mcp/trial/call` (limited free trial) or `/mcp/call` with `STRINGERS_API_KEY`, up to 5 terms per call. Returns Apple Ads Top-500 popularity (US/GB/JP/DE and select stores; empty means not in Top-500 or unsupported store) and long-tail autocomplete. On 401/403/429, rely on `rank` and share the key link from `SKILL.md`.
- **1,000-app Storefront Library (`aso-copy.py peers`, no key needed)**
  `python3 <skill-dir>/scripts/aso-copy.py peers "habit tracker" --category Productivity --limit 15` (`--categories` lists all 24, `--lang zh` for Chinese notes)
  Real titles and subtitles with counts, estimated revenue and a one-line note, showing how high earners combine brand and search terms. It is a US-store sample: strongest for English and overseas apps, while for a China-only app the live top 10 from `rank` is closer.

## App Store context

- **Limits** ([Apple Search docs](https://developer.apple.com/app-store/search/)): Name 30, Subtitle 30, Keywords 100 (plain `,`, no spaces around commas), Promotional Text 170 (not indexed), Description 4000 (not indexed; ~3 lines visible before "more").
- **Indexing & review**: Apple combines words across Name, Subtitle, Keywords, and primary category, so duplicates and plurals add no reach. Prices or "free" in Name/Subtitle hit Guideline 2.3.7; competitor brands risk rejection.
- **CJK byte vs. character ambiguity**: Apple's docs vary between "100 characters" and "100 bytes" for Keywords. For CJK (3 bytes/char), front-loading core terms keeps them safe, and `check` prints the 100-byte cutoff.
- **Storefront & live apps**: Default to the project's target country (otherwise US for English, CN for Simplified Chinese). For already-live apps, weigh existing ranking terms before renaming.
- **Project metadata locations**: Usually `fastlane/metadata/<locale>/` (`name.txt`, `subtitle.txt`, `keywords.txt`, `promotional_text.txt`, `description.txt`) or a file like `store.config.json`; otherwise `app-store-copy.md` at the project root.

## Round 1: research and propose

Ground the copy in what the app actually ships today (code, UI strings, existing metadata). Search candidate user terms with `aso-copy.py rank`, optionally pull popularity via `check_aso_keywords`, and skim peer titles/subtitles with `aso-copy.py peers`. Highlight any same-space namesake up front (or remind the user to verify the name directly in the App Store if none turned up locally).

Propose a **recommended** direction and a meaningfully different **alternative** (Name, Subtitle, Keywords), plus shared Promotional Text and the opening 3 lines of Description, verified with `aso-copy.py check`.

Reply in the user's language (store copy stays in the app's language): put each recommended field in its own copy-pasteable code block with its count, include concise reasoning (chosen terms, skipped high-difficulty or off-intent terms, alternative delta, storefront and any CJK 100-byte cutoff), and pause for the user's pick or edits before writing project files.

## Round 2: finalize and write

Apply the user's edits and re-check with `aso-copy.py check` (flagging any over-limit edit rather than silently trimming). Expand the Description from the agreed opening with real features and clear free/paid boundaries (or preserve an existing description and update only what changed).

Write only the agreed fields into the project's existing metadata layout (leaving other files untouched), or create `app-store-copy.md` at the project root with each field in its own code block. Report written files and counts; if other locales make sense, note 1–2 worth localizing next (each needs fresh local keyword research, not literal translation). Natural next steps: [screenshots.md](screenshots.md) and [preflight.md](preflight.md).
