# `/motion` — add 60fps motion where it earns its place

Most apps feel flat in a few specific moments: a number snaps to its new value, a save finishes with no weight, a view switches with no hint of where it came from, or a real wait looks frozen. **Round 1**: inspect the app's screens and stack, pick 1–3 high-value moments grounded in the 100-motion library, and open a self-contained board so the user can feel each upgrade first (with one button per card to wire just that moment, plus a global "do all" button). **Round 2**: wire the approved picks into the real app with the source's spring physics and Reduce Motion support.

Track overview and catalog categories live in [../references/motion.md](../references/motion.md). If the user already named a specific motion slug or explicitly asked to code it right away, skip the board and go straight to Round 2. `S` below is `python3 <skill-dir>/scripts/stringers.py`.

## Tools you have

- **100 real-device 60fps motions** (SwiftUI + Expo source, poster stills, live interactive previews, and automatic renderer/footprint tags):
  ```bash
  S motion search "balance roll" --stack expo --fit widget --no-gpu --limit 10
  S motion get <slug> --stack expo -o /tmp/stringers-motion
  ```
  `motion search` tags each match as `spring/geometry` vs `gpu/shader` and `widget` vs `showcase`, and expands common Chinese/English UI intents (like 完成打卡, 保存, 等待, 余额, 左滑, 发送) when an exact keyword misses. `motion get` saves the source and poster still, and prints extracted spring parameters and renderer/haptics imports.
- **`<skill-dir>/scripts/build-motion-board.py`** — builds `/tmp/stringers-motion/board/index.html` (works offline via `file://`, opens automatically on desktop, prints the path and `opened: yes|no`). Supports interactive HTML prototypes (for fast Round 1 feel previews using the same springs) or synchronized before/after simulator videos.

## Round 1: pick 1–3 moments and open the board

1. **Read the app's stack, theme, and key screens.**
   Check `package.json` (Reanimated, Gesture Handler, Skia, Haptics) or the SwiftUI deployment target, existing animations, and theme tokens. Read the main screens to spot moments where motion genuinely helps the user read what just happened:
   - **A finish**: saving, checking off a habit, completing a task, sending a message.
   - **A number the user caused**: a balance, streak, total, or chart reacting to their action.
   - **A state or layout switch**: toggling views, expanding a card, swiping a row for quick actions.
   - **A real wait (~1s+)**: an AI query or sync that needs quiet proof of progress.

   Keep it focused — 1–3 moments is plenty, leaving high-frequency reading and navigation surfaces (tab bars, long feeds, settings) calm.

2. **Match each moment to the right kind of source.**
   Run `S motion search` and open 2–3 poster stills / sources with `S motion get` to judge the actual motion rather than its title.
   - **`spring/geometry` vs `gpu/shader`**: Motions built on springs, transforms, and vector paths (`spring/geometry`) port cleanly into Reanimated or SwiftUI with zero extra native dependencies. Particle rings, liquid orbs, and shaders (`gpu/shader`) get their polish from Skia or Metal itself — great when the project already uses Skia/Metal (or the user wants to add it), whereas rebuilding a 1,000-bead particle shader with a handful of plain circles loses the craft; pick a `spring/geometry` source instead when staying lightweight.
   - **`widget` vs `showcase`**: Match the source's footprint to the UI slot — lightweight controls, buttons, rows, and confirmation pills fit `widget` motions, while full-screen reveals and hero moments fit `showcase`.

3. **Build the board and hand it over.**
   Put Round 1 prototypes in `/tmp/stringers-motion/` so project files stay untouched. For each pick, build a small interactive before/after HTML prototype dressed in **this app's own copy, colors, and proportions** using the exact spring parameters from `motion get` (or record synchronized before/after simulator clips when a simulator is handy). Write `/tmp/stringers-motion/board.json` in the user's language, then run:
   ```json
   {
     "lang": "zh",
     "app": {"name": "App", "stack": "Expo 54"},
     "summary": "Overview of why these 1–3 moments were chosen",
     "items": [{"id": "balance", "name": "...", "specs": [["Spring", "..."]], "refs": [{"slug": "..."}], "before_html": "b1.html", "after_html": "a1.html", "why": "...", "copy_prompt": "..."}],
     "leave_alone": [["Tab bar", "Already responsive"]],
     "notes": ["Confirm haptics and 60fps feel on a real phone."]
   }
   ```
   ```bash
   python3 <skill-dir>/scripts/build-motion-board.py /tmp/stringers-motion/board.json -o /tmp/stringers-motion/board
   ```
   The board is the real deliverable — interactive previews (or synced recordings), spring parameters, reference links (`https://stringers.io/motion/?m=<slug>`), and per-card plus global copy buttons all live inside. The script tries to open it on desktop and prints the file path and `opened: yes|no`. Hand it over with a helpful introduction pointing to what is worth trying first, mention that web previews cannot reproduce phone haptics, and note that each card has its own copy button to wire just that moment alongside the global button to wire them all.

## Round 2: wire the approved moments into the app

When the user picks one, several, or all moments (or sends a specific slug):

1. **Translate the source's real physics.**
   Read the downloaded source for its state sequence, delays, haptics, and spring constants, and convert them directly rather than guessing durations:
   - `stiffness k, damping c` → use directly with `mass: 1` (SwiftUI `.interpolatingSpring(stiffness:damping:)`).
   - `frequency w, ratio z` → `stiffness = w²`, `damping = 2·z·w` (SwiftUI `.spring(response: 2π/w, dampingFraction: z)`).
   - `response r, ratio z` → `stiffness = (2π/r)²`, `damping = 4π·z/r` (SwiftUI `.spring(response: r, dampingFraction: z)`).

   Keep the component clean and styled with the project's own theme tokens, dropping standalone demo scaffolding (autoplay loops, fake touches, hardcoded sample data).

2. **Keep real-app ergonomics intact.**
   - **Immediate action**: fire the real save, copy, send, or navigation right on tap while the motion plays alongside it.
   - **Clean layering & settled layout**: keep modals/overlays visually separated from background text (opaque or frosted surfaces so underlying figures do not bleed through), and keep final text as real accessible text with no clipping or layout jump when numbers gain a digit.
   - **Reduce Motion & haptics**: wire `useReducedMotion()` (Reanimated), `AccessibilityInfo.isReduceMotionEnabled()` (RN Animated), or `@Environment(\.accessibilityReduceMotion)` (SwiftUI) to skip travel, rolling, and particles in favor of a calm fade to the settled state. Pair finish or snap thresholds with subtle haptics when the haptics package is available.

3. **Verify and report.**
   Run the project's typecheck, build, or tests. Whenever a simulator or preview is available, inspect a screenshot or short recording of the peak animation frame to catch overlap, bleed-through, or clipped digits before finishing. Reply concisely with what moves and where to trigger it, files changed, the main spring constant to tweak if they want it calmer or snappier, and remind them that final 60fps feel and haptics should be checked on a real device.
