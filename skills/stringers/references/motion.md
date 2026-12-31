# Mobile Motion Track (`stringers.io/motion/`)

Use this track when the user wants to add, upgrade, or prototype **on-device 60fps mobile animations, micro-interactions, spring physics, gesture drawers, celebratory feedback, 3D card tilts, kinetic typography, shader materials, or living AI orbs** in **SwiftUI** or **Expo / React Native**.

All 100 motions in this library are brand-neutral, single-file, on-device 60fps implementations (**82 signature + 18 essential**; **100 SwiftUI + 100 Expo**; **66 marked playable**), verified on real devices and available **100% free with zero login**.

## Step 1 — Search the Motion Catalog via the Stringers CLI

Use `stringers.py motion` (which calls the unified Stringers API `query_motions` / `get_motion`):

```bash
python3 <skill-dir>/scripts/stringers.py motion search "<keyword>" [--stack swiftui|expo] [--fit widget|showcase] [--no-gpu] --limit 10
```

*Fields: `slug`, `tier` (`signature` | `essential`), `category`, `interactive` (`1` | `0`), `gesture` (`tap` | `drag` | `hold` | `ambient`), `title` (ZH), `en` (EN), `stacks` (`swiftui,expo`). The CLI also labels each hit as `spring/geometry` vs `gpu/shader` and `widget` vs `showcase`, and expands common Chinese/English UI intents when an exact keyword has zero hits.*

### 13 Categories in the Catalog
- `card_3d_physics` (13) — 3D tilts, flips, stacked decks, tactile physical cards
- `kinetic_typography` (11) — morphing clocks, rolling numbers, expressive text reveals
- `shader_material` (11) — Metal / Skia liquid glass, metallic reflections, refractive surfaces
- `fluid_matrix_micro` (10) — fluid morphs, dot matrices, subtle micro-states
- `gesture_drawer_nav` (10) — spring drawers, drag-to-dismiss sheets, elastic nav bars
- `feedback_celebration` (10) — confetti, streak bursts, haptic-paired completion moments
- `ai_orb_living` (9) — voice / thinking orbs, nebula pulses, living AI presence
- `narrative_onboarding` (8) — choreographed onboarding steps and hero transitions
- `menus_sheets` (5) — morphing context menus, expanding action sheets
- `numbers_pricing` (4) — 3D drum counters, paywall price flips, metric tickers
- `card_layout` (4) — hero card expansions, bento rearrangements
- `action_buttons` (3) — spring CTAs, hold-to-confirm, morphing submit buttons
- `controls_nav` (2) — tactile toggles, segmented pill springs

## Step 2 — Inspect Candidates & Fetch Source

1. Match by **`category`**, **`gesture`**, **`--fit`** (`widget` for buttons/rows/cards/dialogs, `showcase` for full-screen reveals), and **`--no-gpu`** when the target project does not use Skia or Metal shaders.
   - Live previews: `https://stringers.io/motion/?m=<slug>` (ZH) · `https://stringers.io/en/motion/?m=<slug>` (EN).
   - Full gallery: `https://stringers.io/motion/` (ZH) · `https://stringers.io/en/motion/` (EN).
2. Fetch source, poster still, and extracted spring/renderer summary via the CLI:
   ```bash
   python3 <skill-dir>/scripts/stringers.py motion get <slug> --stack swiftui -o /tmp/stringers-motion
   python3 <skill-dir>/scripts/stringers.py motion get <slug> --stack expo -o /tmp/stringers-motion
   ```
3. When proposing options before editing project code, pack the board with `build-motion-board.py` so the user can test each candidate or view synced before/after recordings and copy either one card or all picks back into the chat:
   ```bash
   python3 <skill-dir>/scripts/build-motion-board.py /tmp/stringers-motion/board.json -o /tmp/stringers-motion/board
   ```

## Step 3 — Integrate Cleanly into the User's App

The downloaded source is a self-contained demo file so anyone can preview it standalone. Extract the reusable motion component and drop standalone demo scaffolding (`@main` wrappers, autoplay loops, sample data):

1. **Match the rendering path to the project:**
   - `spring/geometry` motions port cleanly into standard `react-native-reanimated` + `react-native-gesture-handler` or SwiftUI views with no extra native libraries.
   - `gpu/shader` motions rely on Skia or Metal for their look; use them when the project already includes Skia/Metal (or the user approves adding it) rather than downgrading a dense particle shader into plain circles.
2. **Inherit the project's visual identity:**
   - Style with the project's own theme tokens, typography, and corner radii while keeping overlays visually separated from background text.
   - Keep all existing features, navigation routes, and data bindings intact.
3. **Keep 60fps discipline & accessibility:**
   - Run animations on the UI thread / GPU (`withSpring` / `withTiming` worklets on RN; SwiftUI springs / `TimelineView` / `.drawingGroup()`).
   - Wire Reduce Motion (`@Environment(\.accessibilityReduceMotion)` in SwiftUI; `useReducedMotion()` in Reanimated) with a calm fade to the settled state, and pair finish or snap moments with subtle native haptics when available.
