# `/onboarding` — show 5 first-run onboarding flows on a picker board, then build the chosen one in one shot

Most teams do not feel how their first 60 seconds land until they see the whole screen sequence side by side. **Round 1**: read the project's cold start, study real pre-paywall flows and onboarding playbooks, design **5 genuinely distinct onboarding flows** (2–5 screens each, ending right before the paywall), and open a clean offline gallery board where each flow displays horizontally above its specs, design rationale, and a direct copy button. **Round 2**: once the user pastes their chosen flow back, implement it in one shot.

**Scope.** Everything from cold start up to the screen before the paywall: opening hook, questions or interactive sample, value proof, permission pre-prompts, and sign-up timing. The paywall itself (plans, prices, trial wording, purchase calls) belongs to [paywall.md](paywall.md) — show where the paywall enters, and leave the paywall's own content alone.

Read [../references/flows.md](../references/flows.md) for the library vocabulary and native build rules. Keep scratch previews in `/tmp/stringers-onboarding/` so Round 1 leaves the user's repo untouched. `S` below is `python3 <skill-dir>/scripts/stringers.py`.

## Tools you have

- **Real-Device Flows Library (480+ earning apps)** — complete cold-start sequences, stage order, permission/login placement, and real screenshots:
  ```bash
  S flows search "news research indie" --has-paywall --limit 15
  S flows get <slug>                 # screen-by-screen stages (Hook, Onboarding, Proof & Value, Permission, Account, Paywall)
  S flows img <slug> <NN>            # downloads screenshot to /tmp/stringers-flows/<slug>/<NN>.jpg to inspect
  ```
- **Onboarding Playbooks** — library-wide patterns for first-60-second pacing, quiz length, permission/rating timing, and guest-first vs. login:
  ```bash
  S playbooks read onboarding-first-60-seconds
  S playbooks read quiz-onboarding-length-guide
  S playbooks read permission-rating-prompt-timing
  S playbooks read guest-first-vs-login-onboarding
  ```
- **`<skill-dir>/scripts/build-onboarding-board.py`** — packs `board.json` + each flow's `390×844` interactive HTML screens into a single offline gallery board (`/tmp/stringers-onboarding/board/index.html`, works directly via `file://`).

## Round 1: map the current start, design 5 flows, and open the picker board

1. **Read the project's cold start and real product value.**
   Inspect the app entry point, root navigator, existing `*Onboarding*` / `*Welcome*` / `*Quiz*` / `*SignUp*` / `*Login*` / `*Permission*` / `*Paywall*` screens, permission or rating calls (`request…Permission`, `requestReview`), and the app's real content, theme, and features. Quietly note friction (premature login walls, cold system permission dialogs, unanswered quiz questions, fake loading rituals, unbacked claims) so every option fixes them automatically. If no onboarding code exists yet, design from the app's core screens or the user's description.

2. **Study comparable earning flows behind the scenes.**
   Use `S flows search` + `S flows get` on 3–5 apps doing a similar job (and open key screenshots with `S flows img` + Read), plus the matching onboarding playbooks above. Use what you learn to shape pacing, first-value timing, and permission/login placement — keep third-party reference screenshots off the board so the page stays focused on *this app's* five flows.

3. **Design 5 genuinely distinct onboarding flows (2–5 screens each).**
   Save standalone `390×844` interactive HTML screens under `/tmp/stringers-onboarding/opt-{1..5}/01.html` … (each fills `390×844` cleanly with ~52 px top safe area for the Dynamic Island, zero scrollbars, legible body type ≥16–17 px so it stays crisp at ~0.55× gallery scale, and real lightweight interactivity like selectable quiz chips, tappable sample items, or pre-prompt dialogs). Vary step count, pacing, visual atmosphere, and first-value mechanics across all five — for example:
   - **Option 1 (Recommended)**: Value-first fast track (show a real sample or live product output on Screen 1, earn trust, then reach the first user action before the wall).
   - **Option 2**: Lightweight 2–3 question personalization (every question visibly shapes a real preference, filter, or feed shown right away — never a dead quiz or fake progress bar).
   - **Option 3**: Ultra-fast utility start (2 screens max, guest-first, straight into the core screen with zero fluff).
   - **Option 4**: Contrast / proof-led trust flow (show a vivid before/after or concrete comparison from the app's real domain, explain how it works cleanly, then onboard).
   - **Option 5**: Interactive sandbox / try-before-setup (let a first-time user tap a built-in example or live prompt right away even when they aren't ready to sign in or grant permissions).

   Keep every screen honest: ground all content, cards, and capabilities in what the app actually does, request system permissions only with a plain-language pre-prompt when needed, and end every flow cleanly before the paywall (or home screen).

4. **Build the board and wait.**
   Write `/tmp/stringers-onboarding/board.json` in the user's language (`lang`, `app: {name, subtitle}`, `options: [{n, name, recommended, one_liner, wall_bridge, gate_label, specs: {steps, first_value, perm_account}, reasons: [[Title, Detail], ...], screens: [{label, html}, ...]}]`), then run:
   ```bash
   python3 <skill-dir>/scripts/build-onboarding-board.py /tmp/stringers-onboarding/board.json -o /tmp/stringers-onboarding/board
   ```
   Keep the board local (`/tmp/stringers-onboarding/board/index.html`) unless the user asks to publish it online. The board is the delivery — the script opens it on a desktop and prints its full path and `opened: yes|no`. Reply briefly in the user's language (3–5 lines total, without retelling every flow): first line in **bold** noting the 5-flow onboarding board is ready and already open (`opened: yes`) or where to open it (`opened: no`), plus one sentence on what is inside (5 interactive multi-screen flows side by side before the paywall); next, highlight your top pick and 1–2 contrasting paces in a few words; last line, invite them to click copy on their chosen flow and paste it back. Leave project files untouched in Round 1.

## Round 2: implement the chosen flow in one shot

When the user pastes back a chosen option (with any tweaks):

1. **Build the full first-run flow end-to-end.**
   Implement the chosen screen sequence cleanly in the project's native stack using its existing design tokens (`flows.md` Step 4):
   - Wire real persistence for onboarding completion and any kept preferences so every answer visibly shapes the app; remove unused state from dropped screens.
   - Move system permission or review prompts out of the cold entry point into the moment the user taps the action that needs them, preceded by a plain-language explanation.
   - Route cleanly into the existing paywall or home screen without changing the paywall's own plans, prices, copy, or purchase calls (those belong to [paywall.md](paywall.md)).

2. **Verify and deliver.**
   Run type check / build / tests and visually inspect rendered screens if a simulator or web preview is available. Reply concisely with the new step sequence, files changed, verification results, and any follow-ups (such as [paywall.md](paywall.md) or [preflight.md](preflight.md)).
