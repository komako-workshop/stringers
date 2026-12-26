# `/ui-inspire` — preview your app across 4 real iOS styles (4 screens each), then rebuild in one shot

Looking at one hero mock rarely shows whether a style holds up across real charts, lists, and forms. **Round 1**: read the project's screens and data, search the 452-style library, inspect 4-screen contact sheets, dress **up to 4 core screens** into **4 distinct directions** (in parallel), and open an offline 4×4 gallery board (with optional Before captures and a `?pick=` fallback link). **Round 2**: once the user picks one (or sends any slug), lock `DESIGN.md` and rebuild in one shot.

Scope boundary: for Apple HIG, Material 3, Uber Base, Wise, or a named brand, use [brand-style.md](brand-style.md); for 3 original looks without a style library, use [de-slop.md](de-slop.md). Track rules live in [../references/design.md](../references/design.md), [../references/craft-floor.md](../references/craft-floor.md), and [../references/mobile-stacks.md](../references/mobile-stacks.md). Keep Round 1 scratch previews in `/tmp/stringers-ui-inspire/` so the project stays untouched. `S` below is `python3 <skill-dir>/scripts/stringers.py`.

## Tools you have

- **452 iOS Simulator-Rendered Styles** (full `index.tsv`, `DESIGN.md` cards, 4-screen strips, and dynamic contact sheets):
  ```bash
  S styles search "ledger balance chart" --skeleton hero-metric,editorial-list --tier S,A --limit 20
  S styles sheet <slug1,slug2,...> -o /tmp/stringers-ui-inspire/sheet   # 4-screen PNG + HTML contact sheet (up to 20 slugs)
  S styles get <slug> [-o DESIGN.md]                                    # full numerical DESIGN.md (atomic write)
  S styles ref <slug> [-o /tmp/stringers-ui-inspire/ref-<slug>.jpg]     # 4-screen reference image(s) to inspect
  ```
- **`<skill-dir>/scripts/build-ui-inspire-board.py`** — packs `board.json` + four 4-screen horizontal strips (`390×844` interactive HTML screens, plus optional Before captures) into a self-contained offline gallery board (`/tmp/stringers-ui-inspire/board/index.html`, works directly via `file://`).

## Round 1: search all 452 styles, render 4 directions × 4 real screens, and open the board

1. **Read the project and pick up to 4 core screens.**
   Inspect existing screens, navigation, models, sample data, theme files, and copy (or the user's product brief if greenfield). If the app already has a coherent look and the user only asked for a small tweak, stop and follow the existing style instead of opening a picker.
   - Pick the **up to 4 most representative screens** — typically Home/Overview, List/Feed, Stats/Chart, and Add/Detail/Form (if the app only has 2–3 real screens, preview those without inventing filler screens).
   - When redesigning an existing app and a simulator or Expo web preview is available, capture those current screens as `before-*.png` so the board opens with an honest Before strip.

2. **Search the full 452-style pool and visually inspect 4-screen strips.**
   Map the app's primary content to 1–2 layout skeletons from `design.md` (`hero-metric`, `editorial-list`, `visual-grid`, `tactile-tool`, `atmosphere-media`, `timeline-tracker`, `playful-guide`, `data-console`).
   - Run 1–2 `S styles search` queries across `--tier S,A` using concrete layout/content words (matching structure rather than industry labels).
   - Shortlist **12–16 diverse candidates** spanning both light and dark modes, then run `S styles sheet <slugs...>` and **open the rendered 4-screen `sheet.png`** (or the saved strips if headless Chrome is absent) so you judge real feed, stats, and detail screens rather than welcome covers alone.

3. **Pick 4 contrasting anchors and fetch their `DESIGN.md` cards.**
   Choose **4 distinct styles** from the sheet:
   - **Option 1 (Recommended)**: the most natural high-craft fit (`"recommended": true`);
   - **Option 2**: a strong opposite-mode take (dark if `#1` is light, or vice versa);
   - **Option 3**: a fresh editorial, tactile, or high-energy consumer direction;
   - **Option 4**: a bold, unexpected cut that still fits every core screen.

   Fetch all four cards with `S styles get <slug>` so each direction uses its real hex palette, typography scale, corner radii, chart/list grammar, and signature structural move — never four recolors of one template. Keep 4–6 extra strong slugs from your sheet for the board's bottom `?pick=` fallback link (8–10 slugs total).

4. **Render 4 directions × up to 4 `390×844` interactive screens (in parallel when supported).**
   Save standalone HTML files in `/tmp/stringers-ui-inspire/opt{1..4}_{1..4}.html` — spawn **four parallel subagents** (one per direction) when your runtime supports subagents so all 16 screens build fast while keeping each direction visually cohesive across all 4 screens. Each screen fills `390×844` cleanly with no scrollbars, leaves ~54 px top safe area and bottom room for tabs/dock, renders **this app's real titles, figures, categories, fields, and language** (never copying demo card content), and stays lightly interactive. If headless Chrome is available, render a quick screenshot check to catch clipping, overflow, or contrast issues.

5. **Build the board and stop.**
   Write `/tmp/stringers-ui-inspire/board.json` in the user's language (`"lang"`, `"app"`, optional `"before"`, `"pick_slugs"`, and `"options"` with `"screens": [{"label", "html"}]`), then run:
   ```bash
   python3 <skill-dir>/scripts/build-ui-inspire-board.py /tmp/stringers-ui-inspire/board.json -o /tmp/stringers-ui-inspire/board
   ```
   Keep the board local (`/tmp/stringers-ui-inspire/board/index.html`) unless asked to host it. The board is the real deliverable — four real styles dressed onto this app's core screens live inside. The script opens it on desktop and prints its path and `opened: yes|no`. Hand it over: note where to open it (or that it is open), introduce what is worth looking at first with enough substance while drawing them into the board rather than replacing it, include the `stringers.io/styles/?pick=...` fallback link, and note that copying a pick returns it here. Leave all project files untouched in Round 1.

## Round 2: lock `DESIGN.md` and rebuild in one shot

When the user replies with a chosen option (or any `<slug>` from stringers.io, with optional tweaks such as swapping an accent color or keeping light mode only):

1. **Lock the spec and study the 4-screen reference.**
   - Save the chosen card atomically with `S styles get <slug> -o DESIGN.md` and read it in full.
   - Download and inspect its 4-screen reference with `S styles ref <slug>` alongside the approved 4-screen preview to calibrate visual weight, spacing density, and component proportions.
   - If the user requested overrides or the product needs controls not in the card (forms, sheets, extra tabs), record a concise `## Project overrides` block right below the YAML front matter of `DESIGN.md`.

2. **Rebuild the visual layer cleanly across the app.**
   - Read `craft-floor.md` and the matching stack section of `mobile-stacks.md`.
   - Create one centralized theme/tokens file from `DESIGN.md` first, then rebuild shared chrome and every screen faithfully matching the approved 4-screen grammar rather than recoloring old cards.
   - Keep every existing feature, navigation route, handler, and data field intact.

3. **Verify visually and report.**
   - Run the project's type check, build, or tests.
   - Whenever a simulator, emulator, or web preview is available, capture the rebuilt screens (light and dark if supported), **open the screenshots alongside the 4-screen reference**, and fix any clipping, collision, contrast, or half-applied chrome in a quick pass.
   - Reply concisely in the user's language with: the locked style (`DESIGN.md` path + any overrides), what changed screen by screen with feature-preservation confirmation, and what was visually verified vs. what still needs a real device check.
