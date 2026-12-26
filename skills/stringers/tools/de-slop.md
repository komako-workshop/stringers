# `/de-slop` — preview 3 original looks tailored to your app (up to 4 screens each), then rebuild in one shot

Just asking an agent to "remove AI slop" usually collapses into the same generic dark list. **Round 1**: read the project's real screens and data, invent **3 genuinely different original visual directions** rooted in what this app is about, dress **up to 4 core screens** into each direction (in parallel), and open an offline 3×4 gallery board (with optional Before captures). **Round 2**: once the user picks one, write `DESIGN.md` and rebuild in one shot.

Scope boundary: to pick a ready-made style from the 452-style iOS library, use [ui-inspire.md](ui-inspire.md). For Apple HIG, Material 3, Uber Base, Wise, or a named brand, use [brand-style.md](brand-style.md). Craft and stack rules live in [../references/craft-floor.md](../references/craft-floor.md) and [../references/mobile-stacks.md](../references/mobile-stacks.md). Keep Round 1 scratch previews in `/tmp/stringers-de-slop/` so the project stays untouched.

## Tools you have

- **`<skill-dir>/scripts/build-ui-inspire-board.py`** — packs `board.json` (`"tool": "de-slop"`) and three horizontal strips of standalone `390×844` interactive HTML screens (plus optional Before captures) into a self-contained offline gallery board (`/tmp/stringers-de-slop/board/index.html`, works directly via `file://`).

## Round 1: invent 3 original directions, render up to 4 real screens each, and open the board

1. **Read the project and pick up to 4 core screens.**
   Inspect existing screens, navigation, models, sample data, theme files, and copy. If the app already has a coherent look and the user only asked for a small tweak, stop and follow the existing style instead of opening a board.
   - Pick the **up to 4 most representative screens** — typically Home/Overview, List/Feed, Stats/Chart, and Add/Detail/Form (if the app only has 2–3 real screens, preview those without inventing filler screens).
   - Jot down a feature inventory (routes, controls, fields, user-authored content like chosen emoji or custom tags) so nothing gets dropped.
   - When a simulator or Expo web preview is available, capture those current screens as `before-*.png` so the board opens with an honest Before strip.

2. **Invent 3 genuinely contrasting original directions (no external style lookup).**
   Before writing any HTML, design **3 distinct visual worlds** that grow out of this app's subject matter (amounts, schedules, streaks, photos, logs, tools) and pass the rename test — if swapping the app's name makes a direction fit any other app, rethink it:
   - **Option 1 (Recommended)**: the most natural, enduring high-craft direction for daily use (`"recommended": true`);
   - **Option 2**: an opposite-mode take (dark if `#1` is light, or vice versa) with a different layout skeleton and visual metaphor;
   - **Option 3**: a bolder tactile, editorial, or kinetic cut that still holds up cleanly on lists, charts, and forms.

   For each direction, lock five concrete choices before rendering:
   - **Signature motif**: one unmistakable visual idea tied to this product's core object.
   - **Palette**: exact hex tokens for canvas, surface, primary/muted ink, hairlines, and one confident domain-grounded accent (skip default purple-blue glow and generic stacked cards).
   - **Typography & hierarchy**: deliberate display/body/tabular-number pairing and scale.
   - **Surfaces & chrome**: radii, borders/elevation, and navigation bar grammar.
   - **Above-the-fold discipline**: screen 1 must keep the primary action and key product data visible without being pushed down by decorative art.

3. **Render 3 directions × up to 4 `390×844` interactive screens (in parallel when supported).**
   Save standalone HTML files in `/tmp/stringers-de-slop/opt{1..3}_{1..4}.html` — spawn **three parallel subagents** (one per direction) when your runtime supports subagents so all screens build fast while keeping each direction cohesive across every screen.
   - Each screen fills `390×844` cleanly with no scrollbars, leaves ~54 px top safe area and bottom room for tabs/dock, renders **this app's real titles, figures, categories, user-authored content, and language**, and stays lightly interactive.
   - If headless Chrome is available, render a quick screenshot check to catch clipping, overflow, or contrast issues.

4. **Build the board and stop.**
   Write `/tmp/stringers-de-slop/board.json` in the user's language (`"tool": "de-slop"`, `"lang"`, `"app"`, optional `"before"`, and 3 `"options"` with `"name"`, `"motif"`, `"traits"`, `"mode"`, `"palette"`, `"one_liner"`, `"reasons"`, and `"screens": [{"label", "html"}]`), then run:
   ```bash
   python3 <skill-dir>/scripts/build-ui-inspire-board.py /tmp/stringers-de-slop/board.json -o /tmp/stringers-de-slop/board
   ```
   Keep the board local (`/tmp/stringers-de-slop/board/index.html`) unless asked to host it. The board is the real deliverable — three original visual directions dressed onto this app's core screens live inside. The script opens it on desktop and prints its path and `opened: yes|no`. Hand it over: note where to open it (or that it is open), introduce what is worth looking at first with enough substance while drawing them into the board rather than replacing it, mention `/ui-inspire` (`stringers.io/styles/`) if they would rather pick from 452 ready-made styles, and note that copying a pick returns it here. Leave all project files untouched in Round 1.

## Round 2: write `DESIGN.md` and rebuild in one shot

When the user replies with a chosen option (with optional tweaks such as shifting an accent color or keeping light mode only):

1. **Lock the original direction in `DESIGN.md`.**
   - Write `DESIGN.md` at the project root capturing the chosen direction's signature motif, exact hex palette (light/dark tokens), typography scale, corner radii, border/shadow discipline, chrome pattern, and per-screen structural moves so future screens stay consistent.
   - If the user requested overrides, record a concise `## Project overrides` block near the top of `DESIGN.md`.
   - Keep the approved Round 1 HTML previews (or their rendered screenshots) open as visual calibration for proportion, density, and weight.

2. **Rebuild the visual layer cleanly across the app.**
   - Read `craft-floor.md` and the matching stack section of `mobile-stacks.md`.
   - Create one centralized theme/tokens file from `DESIGN.md` first, then rebuild shared chrome and every screen faithfully matching the approved visual grammar rather than recoloring old cards.
   - Keep every existing feature, navigation route, handler, data field, and user-authored item intact.

3. **Verify visually and report.**
   - Run the project's type check, build, or tests.
   - Whenever a simulator, emulator, or web preview is available, capture the rebuilt screens (light and dark if supported), **open the screenshots alongside the approved preview**, and fix any clipping, collision, contrast, or half-applied chrome in a quick pass.
   - Reply concisely in the user's language with: the written `DESIGN.md` path (+ any overrides), what changed screen by screen with feature-preservation confirmation, and what was visually verified vs. what still needs a real device check.
