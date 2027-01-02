# `/pricing` — show 3 data-backed pricing ladders on a picker board, then output the launch sheet or wire the chosen plans

Picking subscription tiers in the dark is stressful until you see concrete ladders side by side with real peer percentiles and exact unit margins. **Round 1**: read the app's current IAP setup (or product description), query real pricing across 5,500+ earning apps and monetization playbooks, run deterministic margin and PPP math, and open a clean offline picker board with **3 genuinely distinct pricing ladders** — each beside its design rationale and a direct copy button. **Round 2**: once the user pastes their pick back, generate the complete App Store Connect product & global PPP sheet, and (if a project is present) update the IAP plan config cleanly.

Read [../references/flows.md](../references/flows.md) and [../references/research.md](../references/research.md) for library context and native purchase patterns. Keep scratch files in `/tmp/stringers-pricing/` so Round 1 leaves the user's repo untouched. `S` below is `python3 <skill-dir>/scripts/stringers.py`.

## Tools you have

- **Real App Pricing Library (5,500+ earning apps, 4,400+ with explicit billing periods)** — computes category P25 / Median / P75 and Annual/Monthly multiples across iOS & Google Play (run `pricing categories` first and pass `--cat` when a multi-word query spans unrelated categories):
  ```bash
  S pricing categories --limit 30
  S pricing search "expense tracker" --cat finance --explicit-only --limit 15
  ```
- **Real-Device Paywalls & Monetization Playbooks** — real preselected plans, `backlash_pct` (share of 1–2★ reviews citing paywalls, trials, or charges), and category margin/wall research:
  ```bash
  S flows search "health scanner" --has-pricing --limit 10
  S playbooks read subscription-app-pricing-tiers --section "02 ·"
  S playbooks read hard-vs-soft-paywall-placement
  S playbooks read subscription-app-real-net-margin --section "03 ·"
  ```
- **Deterministic Pricing & PPP Calculator** — exact 15% Small Business / 30% Standard net proceeds, real margin after variable AI/API cost, plan multiples, price-change break-even, and 11-market App Store PPP starting tiers:
  ```bash
  python3 <skill-dir>/scripts/pricing-calc.py --week 4.99 --month 9.99 --year 39.99 --api-cost-mo 0.35 --json
  python3 <skill-dir>/scripts/pricing-calc.py --old-price 29.99 --new-price 39.99 --api-cost-mo 0.35   # break-even drop
  ```
- **Offline Pricing Board Builder** — packs `board.json` into a clean editorial gallery (`/tmp/stringers-pricing/board/index.html`, works directly via `file://`):
  ```bash
  python3 <skill-dir>/scripts/build-pricing-board.py /tmp/stringers-pricing/board.json -o /tmp/stringers-pricing/board
  ```

## Round 1: benchmark peers, calculate margins, and open the 3-option board

1. **Understand the product and cost structure first.**
   With a project, inspect existing IAP/subscription files (`*Paywall*`, `*Purchase*`, `*Subscription*`, `*.storekit`, RevenueCat/Superwall config) and note current plans, prices, trial wording, and wall type (`file:line`). Without a project, work directly from the user's description. Either way, ground two fundamentals that shape the skeleton: how long a user keeps needing the product (one-off, a few weeks, or year-round), and whether usage incurs variable AI/API/storage cost per active paid user.

2. **Pull real category benchmarks and comparable peers.**
   Run `S pricing categories` first to identify the right category slug, then run `S pricing search "<query>" --cat <category> --explicit-only` so P25 / Median / P75 benchmarks stay inside the app's true category (multi-word queries without `--cat` can mix unrelated trackers or utilities); pair with `S flows search` (for `backlash_pct` and real paywall flags) and the three playbooks above (for tier skeleton, wall placement, and category revenue-per-download context). Frame the numbers clearly: revenue is a third-party estimate, `backlash_pct` tracks paywall complaints within 1–2★ reviews, and conversion/LTV stay open for post-launch measurement.

3. **Design 3 genuinely distinct pricing ladders and run exact math on each.**
   Run `pricing-calc.py --json` for every candidate ladder so net proceeds, margins after variable API cost, plan multiples, and 11-market PPP tiers are computed deterministically (surfacing any AI-cost pressure automatically). Give the user three clear strategic choices tailored to their category — for example:
   - **Option 1 (Recommended)**: Annual-anchored value ladder (e.g., Annual preselected with trial or free allowance + Monthly anchor, positioned near category median with healthy net margin and low backlash risk).
   - **Option 2**: High-velocity weekly / short-horizon ladder (Weekly + Annual for episodic or impulse-driven usage, openly noting the higher `backlash_pct` tradeoff seen in peer flows).
   - **Option 3**: Low-friction entry or Lifetime-assisted ladder (Annual + Monthly + Lifetime or introductory promo for subscription-fatigued buyers; when per-user AI cost is meaningful, pair Lifetime with usage caps or use a lower-barrier subscription tier).

4. **Build the offline board and wait.**
   Write `/tmp/stringers-pricing/board.json` in the user's language (`lang`, `app: {name, subtitle}`, `options: [...]`, `peers: [...]`), where each option includes:
   - `n`, `name`, `recommended`, `card_tag`, `wall_short`, `one_liner`
   - `tiers`: list of `{name, price, equiv, trial, badge, preselected}`
   - `benchmark`: `{label, p25, median, p75, current, note}` from `S pricing search`
   - `economics`: `{metrics: [{label, value, sub}], warning}` and `ppp` directly from `pricing-calc.py --json`
   - `wall`, `fit`, and 3 crisp `reasons` (`[[Title, Detail], ...]`) citing the peers and playbooks

   Run `build-pricing-board.py` and keep the board local (`/tmp/stringers-pricing/board/index.html`) unless the user asks to publish it online. The board is the real deliverable — peer percentiles, exact net margins after store cut and AI cost, 11-market PPP tiers, and source peers are all inside. The script tries to open it in a browser on desktop and prints its full path and `opened: yes|no`. Hand the board over in the user's language: make sure they know where to open it (or that it is already open), introduce what you found and which ladder is worth looking at first (including any big gap vs. current pricing) — with enough substance to be useful while drawing them into the board rather than replacing it — and mention that clicking copy on any ladder brings it back here to finalize. Leave project files untouched in Round 1.

## Round 2: deliver the App Store Connect sheet and wire approved IAP config

When the user pastes back a chosen option (or adjusts any price — re-run `pricing-calc.py` first to verify updated multiples and margins):

1. **Output the ready-to-enter launch sheet.**
   Provide the exact App Store Connect / RevenueCat product table (reference name, product ID, billing period, US USD price, intro/trial offer, preselected flag), the 11-market PPP localized price table from `pricing-calc.py`, the chosen wall rule in one line, and the key post-launch metrics to track.

2. **With a project, wire the agreed plans cleanly.**
   Wire the chosen ladder into the app's IAP layer (`flows.md` Step 4): centralize product IDs and plan config (keeping retired IDs recognized for existing subscribers), pull live prices and trial eligibility directly from StoreKit 2 or RevenueCat, and run the project's tests or build. Hand paywall visual design and onboarding flows to [paywall.md](paywall.md) and [onboarding.md](onboarding.md), and suggest [preflight.md](preflight.md) before submission.
