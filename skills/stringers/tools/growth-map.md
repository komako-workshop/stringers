# `/growth-map` — how apps in this direction actually acquire users

The user has already decided to build — or is already building — an app in a direction, and wants to know one thing: **how are apps in this direction actually getting users in the real market today?** Whether a niche is worth entering belongs to the direction tools; this command focuses purely on **user acquisition** and delivers one self-contained warm-paper editorial board (`report.html`) with a folding left outline and embedded real creatives.

## What the reader wants to see clearly

1. **Every acquisition engine that actually works, and how it turns attention into installs.**
   Look with an open mind across organic short video and carousels, paid ads (Meta, TikTok, Google, Apple Search Ads), creator promo codes, web-to-app quiz funnels, invite/credit referrals, competitor-switching hooks, store search, and vertical communities. Within the same direction, zero-budget cold start, small-budget validation, and scaled spend often run on completely different engines — make those situational differences clear so the reader can locate themselves.

2. **Real numbers and unit-economics analysis, not channel labels.**
   Put concrete figures side by side and work out the math: monthly downloads alongside estimated revenue per download, social sample distributions (median views, 100K+ hit rate, like rate, suspected-boost share), active ad counts and longest-running evergreen creatives, before-and-after install or rank drops when ads pause, and what paywall or price point each acquisition channel needs to pay back. Explain the cause-and-effect behind the numbers.

3. **Named apps, live creatives, and reusable mechanics.**
   Ground claims in specific apps, accounts, creators, and ads. Unpack the hook structure, when the app enters the frame, and the product or monetization hooks that make acquisition work (onboarding quizzes that double as scripts, per-creator promo codes, referral credits, free-tier boundaries). Surface high-view low-conversion noise, pause-and-drop ad dependency, review backlash, and account-ban traps just as plainly.

4. **Honest scope and data limits.**
   Revenue figures are third-party estimates — read order of magnitude only (and note when web/Stripe revenue sits outside store estimates). Suspected boost labels and timing correlations are inferences. Where real CPI, ad spend, retention, or private community channels cannot be observed, state that directly.

## Data sources available

- **Stringers warehouse** (`python3 <skill-dir>/scripts/stringers.py`, full guide in [../references/data-layer.md](../references/data-layer.md); works with no login on the 50/day trial, and on exit code 3 pass on the free key link):
  - `market list --keywords "term1|term2, term3"` — fast field-scoped grep over 2.6M+ apps (searches name, summary, category, and wave by default so long marketing copy does not pollute results; add `--scope all` to include full store descriptions, or `--scope name` for exact names); pairs cleanly with `--rev-min`, `--age-max`, `--small-team`, and `--sort`;
  - `market waves` / `wave` / `app` / `search` — inspect niche cohorts, peer scale, monthly downloads and revenue estimates, active ad counts, and full research briefs (`get_app`);
  - `plays` — searches both distilled acquisition playbooks and thousands of real growth cases in one query (e.g. `market plays "calorie|卡路里"`), plus `--case-key` for a case's full channel evidence;
  - `ads` — TikTok/Reels videos, photo carousels, and evergreen Meta ads with frame-by-frame teardowns, raw `.mp4` / slide URLs, and suspected-boost or paid-creator flags;
  - `aso` / `playbooks` — search demand and relevant growth playbooks.
- **Live social/ad lookup and web verification**: directions already covered in the Stringers warehouse can usually be analyzed thoroughly at zero extra cost. For thinner directions or checking recent live ads and creator activity, a configured free key unlocks `social_lookup` (7-day cached proxy), alongside standard web search and public store endpoints.

## Organize and hand over

Write `<folder>/report.md` in the user's language inside a new folder (such as `growth-map-<date>`). Structure chapters and headings freely around the patterns you find in the real data: `##` headings automatically become chapters in the folding left outline, and `###` headings become sub-entries that unfold as the reader scrolls through each chapter.

Add a brief frontmatter block at the top, use standard Markdown tables for numerical comparisons, and embed playable `.mp4` videos or carousel images using plain Markdown media syntax — two or three consecutive media lines render automatically as a side-by-side card grid:

```markdown
---
title: Main report title
direction: App or direction name
asof: YYYY-MM-DD
lang: zh
---

> One or several crisp opening acquisition takeaways (highlighted as the lead verdict)

## Chapter heading

Analysis, numbers, and Markdown tables…

![315.9万播 · 2.3万粉｜Title: short note](https://stringers.io/ads-media/om/7654996077086510349.mp4?v=3)
![Meta 131d｜Title: short note](https://stringers.io/media/mv/example-ad-id.mp4)
```

Compile `report.md` into the offline warm-paper board:

```bash
python3 <skill-dir>/scripts/growth-map-report.py <folder>
```

The board (`report.html`) is the primary deliverable — every numerical table, folding outline chapter, playable creative, and data-limit note lives inside it. The script tries to open it on desktop and prints its full path and `opened: yes|no`. Hand the board over in the user's language: make sure they know where to open it (or that it is already open), highlight the sharpest acquisition findings to draw them into the board rather than replacing it, and mention that clicking 复制给 Agent / Copy for Agent brings the conclusions back here to draft scripts, creatives, or a concrete test plan for their chosen route.
