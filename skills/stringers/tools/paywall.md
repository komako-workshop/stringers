# `/paywall` — show 5 real paywall options on a picker board, then build the chosen one in one shot

Most developers do not have a strong feel for paywall design until they see real options for their own app. **Round 1**: read the project, study comparable earners in the real-device library, design **5 genuinely distinct, review-ready paywall options** for this app, and open a clean one-per-row picker board (each phone beside its design rationale and a direct copy button). **Round 2**: once the user pastes their pick back, build it in one shot — UI, pricing tiers, StoreKit 2 / RevenueCat wiring, and compliance floor.

The compliance floor, anti-backlash lessons, and StoreKit 2 / RevenueCat build rules live in [../references/flows.md](../references/flows.md). Read it now. Keep scratch previews in `/tmp/stringers-paywall/` so Round 1 leaves the user's repo untouched. `S` below is `python3 <skill-dir>/scripts/stringers.py`.

## Tools you have

- **Real-Device Paywall Library (480+ earning apps)** — pricing, estimated monthly revenue, `backlash_pct` (share of 1–2★ reviews complaining about paywalls, trials, or surprise charges), and captured screenshots:
  ```bash
  S flows search "pet food scanner" --has-paywall --has-pricing --limit 15
  S flows search --cat health --max-backlash 25 --has-paywall --has-pricing --limit 15
  S flows get <slug>                 # full screen-by-screen FLOW.md and pricing breakdown
  S flows img <slug> <NN>            # downloads screenshot to /tmp/stringers-flows/<slug>/<NN>.jpg so you can inspect it
  ```
- **Monetization Playbooks** (optional quick lookup for pricing tiers, trial structure, or hard vs. soft wall tradeoffs):
  ```bash
  S playbooks grep "paywall trial pricing"
  S playbooks read hard-vs-soft-paywall-placement
  ```
- **`<skill-dir>/scripts/build-paywall-board.py`** — packs `board.json` + five `390×844` interactive HTML screens into a single offline editorial board (`/tmp/stringers-paywall/board/index.html`, works directly via `file://`).

## Round 1: research, design 5 options, and open the picker board

1. **Read the project first.**
   Inspect existing `*Paywall*`, `*Onboarding*`, `*Subscription*`, `*Purchase*`, `*Pricing*`, `*Trial*` files, the app entry/root navigator, theme tokens, and real product features/screens. Quietly note existing issues (locked cold-start wall, hidden renewal price, missing Restore / Terms / Privacy, fake countdowns, unbacked claims, hardcoded prices, missing trial-eligibility checks) so all five options fix them automatically — no need to lecture the user with a long audit table first. If no paywall code exists yet, work from the app's screens or the user's description.

2. **Ground pricing and patterns in real earning apps.**
   Run `S flows search` for the app's real job (not just broad category label), pull 4–6 strong comparables (low-backlash earners plus at least one high-backlash warning so you see what triggers 1★ reviews), read their cards (`S flows get`), and open their paywall screenshots (`S flows img` + Read) to study visual hierarchy, price anchoring, and trial framing. Keep the library research behind the scenes: the board presents *this app's* five tailored options and the reasoning behind them, without cluttering the page with third-party reference screenshots.

3. **Design 5 genuinely distinct `390×844` interactive HTML options.**
   Save five standalone HTML screens in `/tmp/stringers-paywall/option-{1..5}.html` (each fills a `390×844` viewport cleanly with no scrollbars, leaves ~52 px top safe area for the status bar / Dynamic Island so controls never collide, includes real plan-selection interactivity in JS, and uses this app's authentic features, tone, and language). Vary both the top hero **and** the lower pricing/CTA layout, palette, and typography across the five options so they feel like five truly different visual directions with balanced vertical rhythm (no hollow mid-screen gaps) — for example:
   - **Option 1 (Recommended)**: Value-anchor dual-plan (lead with the app's real output or result card, warm/on-brand palette, stacked annual-with-trial + secondary tier).
   - **Option 2**: Trial-timeline trust layout (Today $0 → reminder day → billing day, paired with clean explicit plan cards — avoid free-trial toggle switches, which trigger App Review rejections).
   - **Option 3**: Dark high-craft multi-tier (premium dark surface, bold visual focal graphic, 3-column horizontal Monthly / Annual / Lifetime ladder for subscription-averse buyers).
   - **Option 4**: Visual-hero or live-demo sheet (top half shows the product in action, crisp rounded bottom sheet holds side-by-side plan tiles such as annual trial + low-friction intro offer).
   - **Option 5**: Free-vs-Pro comparison table (crisp single-screen matrix with segmented billing switcher for utility-minded users, listing only features that actually exist in the project).

   Every option fixes the compliance floor right inside the screen: visible Close and Restore controls, legible full-price and auto-renewal disclosure directly above the CTA, Terms & Privacy links, honest product claims only, and no fake urgency. If a Chromium binary is available, render a quick screenshot check so none of the five screens clips or overflows `390×844`.

4. **Build the board and wait.**
   Write `/tmp/stringers-paywall/board.json` in the user's language (`"lang": "zh"` or `"en"`, with `"app": {"name", "subtitle"}`, `"options": [{"n", "name", "recommended", "one_liner", "pricing", "strategy", "reasons": [["Title", "Plain-language rationale"], ...], "html": "option-1.html"}]` — 3 crisp reasons per option explaining *why* the layout and pricing work), then run:
   ```bash
   python3 <skill-dir>/scripts/build-paywall-board.py /tmp/stringers-paywall/board.json -o /tmp/stringers-paywall/board
   ```
   Keep the board local (`/tmp/stringers-paywall/board/index.html`) unless the user asks to publish it online. Reply concisely in the user's language with the local path, a 5-line summary (noting your top pick), and invite them to paste back their choice. Leave project files untouched in Round 1.

## Round 2: implement the chosen option in one shot

When the user replies with a chosen option (or asks for the recommended one, optionally with price/copy tweaks):

1. **Build the full paywall end-to-end.**
   Follow `flows.md` Step 4 and the project's native stack (SwiftUI / React Native / Flutter):
   - Recreate the chosen option's visual layout, hierarchy, dark/light surfaces, plan cards, trial timeline, and responsive fit faithfully in real app components (pulling prices and intro-offer eligibility live from StoreKit 2 or RevenueCat — never hardcoded CTA prices or stub alerts).
   - Fix any surrounding paywall-entry blockers automatically (e.g., wiring dismiss / free allowance if the chosen option is a soft wall, removing fake countdowns or unbacked claims, adding loading/retry/error states, and keeping existing subscriber entitlements intact when retiring old tiers).
   - Only promise features that are actually built (if the chosen option includes a trial-ending reminder notification, wire the local notification scheduling too).

2. **Verify and deliver.**
   Run the project's type check, build, or tests; if a simulator or web preview is available, render and visually inspect the new paywall screen (with trial-eligible, non-eligible, and load-error states). Reply concisely with:
   - What changed in the codebase and how the paywall now behaves;
   - Verification results (and clearly note anything not tested on a real device/sandbox);
   - The short **only you can do** list: product IDs to create in App Store Connect / RevenueCat, Privacy & Terms URLs to supply, sandbox purchase/restore check, and running [preflight.md](preflight.md) before App Review.
