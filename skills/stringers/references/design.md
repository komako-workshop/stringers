# Mobile UI Design Track (`stringers.io/styles/`)

Give any mobile app (SwiftUI, Expo / React Native, Flutter) an intentional, non-AI-slop visual identity backed by 452 iOS Simulator-rendered `DESIGN.md` style specs and 4-screen demo strips. For the full interactive workflow (4 tailored directions × 4 real screens of the user's app on an offline gallery board, then one-shot build), follow [../tools/ui-inspire.md](../tools/ui-inspire.md).

## Step 0 — Classify the task before doing anything

Inspect the workspace first (`DESIGN.md`, existing views/screens, theme files).

| Workspace & request | Mode | What to do |
|---|---|---|
| `DESIGN.md` exists AND user is NOT asking to redesign/reskin | **Continue** | Follow `DESIGN.md` + existing tokens silently. Skip Step 1. |
| Existing app screens already establish a coherent style (even without `DESIGN.md`), AND user asks for a small tweak or to add a screen | **Extend / Refine** | Inherit the existing visual world silently. **Never** pop a style picker. Skip Step 1. |
| Greenfield mobile app/screen (no `DESIGN.md`, no real screens yet) | **New (0→1)** | Run **Step 1 (Visual Pick)** once. |
| User explicitly says the UI looks ugly / AI-generated / asks to reskin, OR explicitly asks `stringers` to pick/redesign the style | **Redesign** | Freeze all existing features, navigation, and user data (never delete real functionality!). Run **Step 1 (Visual Pick)** once. |

## Step 1 — Visual Pick (once per project)

Do **not** ask "would you like to pick a style?" as an empty extra turn. Go straight to delivering value:

1. Search the full 452-style Visual-DNA index through the bundled CLI (cached locally for 24 h):
   ```bash
   python3 <skill-dir>/scripts/stringers.py styles search "<layout keywords>" --skeleton <skeleton> --tier S,A --limit 20
   ```
   *(Columns in `index.tsv`: `slug`, `tier`, `mode`, `variants`, `accent`, `skeleton`, `mood`, `material`, `typeface`, `reskin_fits`. `variants` is `light+dark`, `light`, or `dark` — which color schemes the `DESIGN.md` defines. Every row is an iOS Simulator-rendered demo style with a full numerical `DESIGN.md` card and 4-screen reference. Rows are shuffled inside `S` / `A` / `B` craft tiers — never rely on row order.)*

2. **Map the user's app to 1–2 UI layout skeletons** (match visual structure, not narrow industry keywords — e.g. a sleek sleep or music style can reskin a finance or habit app brilliantly if the layout skeleton fits):
   - `hero-metric` — KPI ring / gauge / big stat hero + metric cards
   - `editorial-list` — airy reading, notes, journal, feed, or clean list hierarchy
   - `visual-grid` — photo / cover / album / inspiration cards in a 2–3 col grid
   - `tactile-tool` — calculator, converter, timer, recorder, physical hardware feel
   - `atmosphere-media` — full-bleed artwork, ambient player, wellness / audio mood
   - `timeline-tracker` — calendar, streak, schedule, daily log, habit / health timeline
   - `playful-guide` — friendly companion, gamified coaching, illustrated cards
   - `data-console` — dense multi-metric dashboard, trading / analytics / pro instrument

3. **Visually inspect a 4-screen contact sheet of your top 12–16 candidates (whenever you can view images):**
   ```bash
   python3 <skill-dir>/scripts/stringers.py styles sheet <slug1,slug2,...> -o /tmp/stringers-styles/sheet
   ```
   Open `/tmp/stringers-styles/sheet/sheet.png` (or the downloaded 4-screen strips if headless Chrome is unavailable) so you see all 4 screens — including real feed, stats, and detail layouts, not just welcome covers. Shortlist diverse, high-craft styles that fit this brief:
   - Prefer `S` and `A` tiers; skip `native` (the user already has `skip` for native defaults).
   - **Span both `light` and `dark`** (unless the user explicitly asked for one mode only) and mix moods/materials — never return near-clones, and in Redesign mode never lock every option to the app's current mode.
   - For the standard `/ui-inspire` flow, dress up to 4 real screens of the user's app into **4 contrasting styles** on an offline 4×4 gallery board ([../tools/ui-inspire.md](../tools/ui-inspire.md)), with a `?pick=` fallback link at the bottom. If only sending a web shortlist link (e.g. headless or text-only fallback), present the `?pick=` board link and full gallery link below:
   - Chinese users:
     - Shortlist board: `https://stringers.io/styles/?pick=<s1>,<s2>,...`
     - Full gallery (452 styles): `https://stringers.io/styles/`
   - English users:
     - Shortlist board: `https://stringers.io/en/styles/?pick=<s1>,<s2>,...`
     - Full gallery (452 styles): `https://stringers.io/en/styles/`
   - **Single or multi-style follow-up:** If the user sends back 1 style (or any slug from the gallery — lowercased & hyphenated, e.g. `Oat Margin` → `oat-margin`), lock it in Step 2. If the user selects multiple styles to compare, fetch each selected style's card and 4-screen reference via `stringers.py styles` and build a local visual preview board so they can compare and pick one to lock in as `DESIGN.md`.

5. **Unattended / benchmark runs** (when no human can reply): state the top candidates + full gallery URL, auto-select `#1`, and continue directly to Step 2.

## Step 2 — Lock `DESIGN.md` + View 4-Screen Reference Strip

The card (`DESIGN.md`) is the exact numerical spec, and the 4-screen reference image gives visual calibration for proportion, density, and visual weight. Once a style (`<slug>`) is locked:

1. Fetch ONLY that style's card via the CLI (writes atomically through a temp file so a 404 never clobbers an existing `DESIGN.md`):
   ```bash
   python3 <skill-dir>/scripts/stringers.py styles get <slug> -o DESIGN.md
   ```
   If the slug is not found, ask the user for the exact slug shown in the gallery instead of continuing. Otherwise read `DESIGN.md` in full before writing code.
2. **View the 4-screen reference image(s) (default whenever you can inspect images):**
   ```bash
   python3 <skill-dir>/scripts/stringers.py styles ref <slug> -o /tmp/stringers-styles/ref-<slug>
   ```
   Open and view the downloaded strip (or 4 screen `.webp` files) before coding to calibrate visual weight, spacing density, and component proportions.
   - Exact colors, font sizes, radii, and spacing always come from `DESIGN.md`, not from eyeballing the image.
   - The image's subject matter, copy, and brand belong to the reference app — never copy its content.
   - If your runtime cannot view images, skip this step gracefully; `DESIGN.md` alone is verified to work.
3. If the user asked for any customization (e.g. "swap the amber accent for espresso brown") or you resolved a conflict between the card and the product's needs (e.g. adding tabs), record a short `## Project overrides` block **immediately after the YAML front matter (`---`)** at the top of `DESIGN.md` — **the user's brief always wins**. If the app genuinely needs forms, input sheets, tab bars, or user photos that the card doesn't cover (or discourages), keep those product controls and dress them in the card's surface, typography, spacing, and border tokens.
4. Create **one centralized theme/tokens file** (`Theme.swift`, `src/theme/tokens.ts`, etc.) from `DESIGN.md` before writing screen code.

## Step 3 — Build with Craft Floor

1. Read [craft-floor.md](craft-floor.md) silently before editing UI code (never print the checklist to the user).
2. Read ONLY the matching section(s) of [mobile-stacks.md](mobile-stacks.md):
   - SwiftUI → SwiftUI section
   - Expo / React Native → Expo / RN section
   - Chinese / Japanese / Korean UI → CJK Typography section
   - Paywall / Pricing screen → Paywall section
3. In **Redesign** mode: preserve every existing feature, state, control, and data field — replace the visual layer cleanly rather than stripping the product down into a mock.
4. **Optional commercial check (when building a paywall or new app):** if the user hasn't locked pricing or positioning yet, you can optionally run one quick `search_apps` or `list_waves` lookup via [market.md](market.md) (works zero-login via the live trial, or with `STRINGERS_API_KEY`) to anchor paywall tiers and value framing against real earning apps in the same niche.

## Step 4 — Visual Self-Check (when preview is available)

- If an iOS Simulator, Android Emulator, or mobile viewport preview is available in this environment: build, capture screenshot(s), **open and inspect them visually** against `DESIGN.md` + `craft-floor.md`, fix every defect you spot, and re-shoot once.
- If no simulator/preview is available: run a quick static check on tokens, contrast, safe areas, and the card's `Never` list — do not block or fail because of missing simulator tooling.
