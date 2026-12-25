# `/ui-inspire` — preview your app in 5 real iOS styles on a local board, then rebuild in one shot

Looking at someone else's demo screenshots rarely tells you how a style will feel on *your* app. **Round 1**: read the project's real screens and data, search the full 452-style library, inspect 4-screen contact sheets, dress **your app's real home screen** into **5 genuinely distinct directions**, and open an offline picker board (with a fallback `?pick=` link to browse more on stringers.io). **Round 2**: once the user picks one (or replies with any slug from the gallery), lock `DESIGN.md` and rebuild the app cleanly in one shot.

Scope boundary: if the user asked for Apple HIG, Material 3, Uber Base, Wise, or a named brand, use [brand-style.md](brand-style.md); if they want an original cleanup with no library style, use [de-slop.md](de-slop.md). Track rules live in [../references/design.md](../references/design.md), [../references/craft-floor.md](../references/craft-floor.md), and [../references/mobile-stacks.md](../references/mobile-stacks.md). Keep Round 1 scratch previews in `/tmp/stringers-ui-inspire/` so the project stays untouched. `S` below is `python3 <skill-dir>/scripts/stringers.py`.

## Tools you have

- **452 iOS Simulator-Rendered Styles** (full `index.tsv`, `DESIGN.md` cards, 4-screen strips, and dynamic contact sheets):
  ```bash
  S styles search "editorial list schedule" --skeleton editorial-list,timeline-tracker --tier S,A --limit 20
  S styles sheet <slug1,slug2,...> -o /tmp/stringers-ui-inspire/sheet   # 4-screen PNG + HTML contact sheet (up to 20 slugs)
  S styles get <slug> [-o DESIGN.md]                                    # full numerical DESIGN.md (atomic write)
  S styles ref <slug> [-o /tmp/stringers-ui-inspire/ref-<slug>]         # 4-screen reference image(s) to inspect
  ```
- **`<skill-dir>/scripts/build-ui-inspire-board.py`** — packs `board.json` + five `390×844` interactive home-screen HTML previews into a self-contained offline board (`/tmp/stringers-ui-inspire/board/index.html`, works directly via `file://`).

## Round 1: search all 452 styles, dress your real home screen in 5 directions, and open the board

1. **Read the project first.**
   Inspect existing screens, navigation, models, sample data, theme files, and copy (or the user's product brief if greenfield). Write yourself a quiet inventory of the home screen's real content: screen title, key numbers or rows, primary action, tabs/dock, and tone. If the project already has a coherent style and the user only asked for a small tweak, stop and follow the existing look instead of opening a picker.

2. **Search the full 452-style pool and visually inspect 4-screen strips.**
   Map the app's primary content to 1–2 layout skeletons from `design.md` (`hero-metric`, `editorial-list`, `visual-grid`, `tactile-tool`, `atmosphere-media`, `timeline-tracker`, `playful-guide`, `data-console`).
   - Run 1–2 `S styles search` queries across `--tier S,A` using concrete layout/content words (matching visual structure rather than industry labels — a cinema diary or weather instrument can fit a tracker or intelligence feed brilliantly).
   - Shortlist **12–16 diverse candidates** spanning both light and dark modes.
   - Run `S styles sheet <slugs...>` and **open the rendered 4-screen `sheet.png`** (or the saved strips if headless Chrome is absent) so you judge real feed, stats, and detail screens rather than welcome covers alone.

3. **Pick 5 contrasting anchors and fetch their `DESIGN.md` cards.**
   Choose **5 distinct styles** from the sheet:
   - **Option 1 (Recommended)**: the most natural high-craft fit (`"recommended": true`);
   - **Option 2**: a strong opposite-mode take (dark if `#1` is light, or vice versa);
   - **Option 3**: an editorial or tactile craft direction;
   - **Option 4**: a data-forward or crisp high-contrast direction;
   - **Option 5**: a bold, unexpected cut that still fits the app's layout skeleton.

   Fetch each of the five cards with `S styles get <slug>` so every preview uses the style's real hex palette, surface hierarchy, typography scale, corner radii, and signature structural move — never five recolors of the same box layout. Also keep 5 extra strong slugs from your sheet for the board's bottom `?pick=` fallback link (10 slugs total).

4. **Render 5 `390×844` interactive previews of *this app's* real home screen.**
   Save five standalone HTML files in `/tmp/stringers-ui-inspire/option-{1..5}.html`. Each fills `390×844` cleanly with no scrollbars, leaves ~54 px top safe area for the status bar / Dynamic Island and bottom room for the tab bar or dock, renders **this app's real titles, items, figures, and language** (never copying the reference card's demo product or copy), and includes light working interactivity (tab/filter switching or row selection). If headless Chrome is available, render a quick screenshot check so none of the five previews clips, overflows, or suffers low contrast.

5. **Build the board and stop.**
   Write `/tmp/stringers-ui-inspire/board.json` in the user's language (`"lang": "zh"` or `"en"`, `"app": {"name", "subtitle"}`, `"pick_slugs": [...]`, and `"options": [{"n", "name", "slug", "recommended", "mode", "palette": [["Label", "#HEX"], ...], "traits", "one_liner", "reasons": [["Title", "Concrete reason tied to this app"], ...], "html": "option-1.html"}]`), then run:
   ```bash
   python3 <skill-dir>/scripts/build-ui-inspire-board.py /tmp/stringers-ui-inspire/board.json -o /tmp/stringers-ui-inspire/board
   ```
   Keep the board local (`/tmp/stringers-ui-inspire/board/index.html`) unless the user asks to host it online. Reply concisely in the user's language with the local board path, a 5-line summary (noting `#1`), and the fallback `stringers.io/styles/?pick=...` link. Leave all project files untouched in Round 1.

## Round 2: lock `DESIGN.md` and rebuild in one shot

When the user replies with a chosen option (or any `<slug>` from stringers.io, with optional tweaks such as swapping an accent color or keeping light mode only):

1. **Lock the spec and study the 4-screen reference.**
   - Save the chosen card atomically with `S styles get <slug> -o DESIGN.md` and read it in full.
   - Download and inspect its 4-screen reference with `S styles ref <slug>` to calibrate visual weight, spacing density, and component proportions.
   - If the user requested overrides or the product needs controls not in the card (forms, sheets, extra tabs), record a concise `## Project overrides` block right below the YAML front matter of `DESIGN.md`.

2. **Rebuild the visual layer cleanly across the app.**
   - Read `craft-floor.md` and the matching stack section of `mobile-stacks.md`.
   - Create one centralized theme/tokens file from `DESIGN.md` first, then rebuild shared chrome and every screen using the style's real surfaces, typography, spacing, and signature patterns rather than swapping colors on old cards.
   - Keep every existing feature, navigation route, handler, and data field intact.

3. **Verify visually and report.**
   - Run the project's type check, build, or tests.
   - Whenever a simulator, emulator, or web preview is available, capture the rebuilt screens (light and dark if supported), **open the screenshots alongside the 4-screen reference**, and fix any clipping, collision, contrast, or half-applied chrome in a quick pass.
   - Reply concisely in the user's language with: the locked style (`DESIGN.md` path + any overrides), what changed screen by screen with feature-preservation confirmation, and what was visually verified vs. what still needs a real device check.
