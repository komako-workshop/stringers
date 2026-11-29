# Onboarding & Paywall Teardown Track (`stringers.io/flows/`)

Use this track when the user wants to design, benchmark, or build a mobile app **onboarding flow**, **subscription paywall**, **trial timeline**, **exit-intent discount**, or **pre-paywall permission / rating sequence**.

All references in this library are **real iPhone-captured sequences (10–26 screens per app)** paired with verified monthly revenue, download, and ad-activity numbers — delivered as **objective `FLOW.md` fact sheets** (verbatim UI copy + full-resolution screenshot URLs, zero subjective filler) so you form your own product judgment for the user's exact app.

## Step 1 — Pull 2–3 real revenue-backed benchmarks (works zero-login!)

1. **If the `stringer` MCP IS connected:** call `search_flows(q="...", category="...", min_rev=...)`, then call `get_flow(key_or_slug="...")` on the 2–3 closest earning apps.
2. **If `stringer` MCP is NOT connected yet:** either fetch the compact starter index (~6KB, zero login):
   ```bash
   curl -s https://stringers.io/flows/index.tsv
   ```
   and pull the exact `FLOW.md` card directly (zero login):
   ```bash
   curl -s https://stringers.io/flows/cards/<slug>.md
   ```
   Or query via the 3/day zero-login trial (`POST https://stringers.io/mcp/trial/call` with `{"tool":"search_flows","args":{"q":"..."}}`).

## Step 2 — Inspect ONLY the key screenshot URLs you need

Each `FLOW.md` gives you a 1-line-per-screen objective table with direct full-resolution screenshot URLs (`https://stringers.io/flows/img/<slug>/NN.jpg`).

- Read the full table first so you understand step count, pacing, permission/rating placement, pricing tiers, and exit offers without blowing context tokens.
- Download and visually inspect **the 2–4 critical screens** you actually want to calibrate proportions from (typically the Hook `#01`, key proof/quantification screen, Paywall screen, and Exit Offer if present):
  ```bash
  curl -s https://stringers.io/flows/img/<slug>/<NN>.jpg -o /tmp/stringers-flow-<slug>-<NN>.jpg
  ```
- Never copy the reference app's brand, copy verbatim, or dark patterns — extract structural patterns and adapt them to the user's actual product and value proposition.

## Step 3 — Propose a concise 1-page Flow & Pricing Spec before coding

Before writing screens, align with the user in one concise message:
- **Step sequence**: total steps (e.g. 6–12 focused screens), which questions actually personalize the product, where value proof / quantification sits, and where notification / ATT permission warm-ups belong.
- **Paywall structure**: hard vs soft paywall, pricing tiers & trial length anchored against the real benchmarks you just pulled, trial timeline copy, and whether to include a post-dismiss exit offer.
- **App Store / Play compliance floor**: always include clear auto-renewal billing terms, a visible Restore Purchases button, Terms & Privacy links, and never fabricate countdown timers or fake ratings.

## Step 4 — Build using the project's visual system (`design.md`)

Once the user confirms the flow & pricing spec:
- Follow the project's existing `DESIGN.md` (or load [design.md](design.md) if the app doesn't have a visual style locked yet) plus [craft-floor.md](craft-floor.md) and the Paywall section of [mobile-stacks.md](mobile-stacks.md).
- Wire clean placeholders for StoreKit 2 / RevenueCat / Superwall offerings so the user can connect real product IDs cleanly.
