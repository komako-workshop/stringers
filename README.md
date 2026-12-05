# Stringers — Indie Mobile App Builder's AI Skill & MCP

[![GitHub stars](https://img.shields.io/github/stars/komako-workshop/stringers?style=flat-square&label=Star)](https://github.com/komako-workshop/stringers/stargazers)
[![License: MIT](https://img.shields.io/badge/License-MIT-black?style=flat-square)](LICENSE)
[![Stringers MCP connector](https://glama.ai/mcp/connectors/io.stringers/stringers/badges/score.svg)](https://glama.ai/mcp/connectors/io.stringers/stringers)

<p align="center">
  <a href="https://stringers.io/en/styles/">
    <img src="brand/png/readme-hero.png" alt="Stringers — 300+ iOS UI Styles, 100 60fps Motions, 166 Paywall Flows, App Store Preflight & 520k-App MCP" width="100%">
  </a>
</p>

**300+ curated iOS UI design systems (`DESIGN.md` + simulator demo screens) + 100 on-device 60fps SwiftUI & Expo motions + 166+ real iPhone-captured onboarding & paywall flows (`FLOW.md`) + 814 evergreen winning app promo video ads (frame-by-frame `.md` teardowns + 26 creative plays) + a 26-rule offline App Store rejection scanner (`stringer-preflight`) + a 520k-app database & 15-tool OAuth 2.1 MCP — all six pillars work immediately with zero login.**

[English](README.md) · [中文文档](README.zh-CN.md) · [UI Styles](https://stringers.io/en/styles/) · [Mobile Motions](https://stringers.io/en/motion/) · [Onboarding & Paywalls](https://stringers.io/en/flows/) · [Promo Videos](https://stringers.io/en/ads/) · [App Store Preflight](https://stringers.io/en/preflight/) · [Configure MCP (30s)](https://stringers.io/en/start.html)

| | Mobile UI Styles | Mobile Motions | Onboarding & Paywalls | Promo Videos | 520k-App Market Intelligence | App Store Preflight |
|---|---|---|---|---|---|---|
| **What it gives your AI** | 300+ curated iOS UI design systems (`DESIGN.md` + 4 simulator demo screens per style + anti-AI-slop craft floor) for SwiftUI, Expo & RN | 100 on-device 60fps motions with copy-paste source: SwiftUI for all 100, Expo for 97 | 166+ real iPhone-captured onboarding flows & paywalls backed by monthly revenue, ads, App Store billing-backlash rate, and objective `FLOW.md` sheets | 814 evergreen winning mobile app video ads (60–865d live, ≥$10K/mo apps) with frame-by-frame `.md` teardowns, raw `.mp4` URLs, and 26 creative plays | 520k apps' revenue, downloads, 7d growth, 430+ niches, 300+ early birds, 12.4M reviews, 4-platform ads & playbooks | Deterministic Python stdlib scanner for iOS, Expo, RN & Flutter: 26 rejection rules with `file:line`, Apple guideline, and fix |
| **Zero-login experience** | **100% free & zero login** | **100% free & zero login** (browse, preview, copy the source) | **100% free & zero login** (`index.tsv` + `cards/*.md` + full-res screenshots) | **100% free & zero login** (`ads_814_index.json` + `plays/*.md` + `reports/*.md` + MP4s) | **3 live read-only trial queries/day per IP** (`POST /mcp/trial/call`) | **100% free & zero login** (runs locally, read-only, no network) |
| **Full unlock** | Included via `npx skills add` | Open on the web: preview each motion, then copy its SwiftUI or Expo source | Included via `npx skills add` + `search_flows` / `get_flow` MCP | Included via `npx skills add` (all 814 teardowns + 26 plays) | Full **15-tool remote MCP** (30s free sign-in, no card) | Scanner + PreToolUse submit hook + Review Notes / appeal workflow, all included |
| **Install** | `npx skills add komako-workshop/stringers` | [Browse Mobile Motions](https://stringers.io/en/motion/) | [Browse Onboarding & Paywalls](https://stringers.io/en/flows/) | [Browse Promo Videos](https://stringers.io/en/ads/) | [Get your personal MCP URL](https://stringers.io/en/start.html) | [See App Store Preflight](https://stringers.io/en/preflight/) · [`cli/stringer-preflight`](cli/stringer-preflight) (one file) |

---

## Free Online Tools & Guides (Zero Login)

Nothing to install: these run in the browser, and the four tools are 100% client-side, so what you paste or drop never leaves your machine.

| Free tool | What it does |
|---|---|
| [Info.plist / app.json Checker](https://stringers.io/en/guides/info-plist-app-store-checker/) | Paste an `Info.plist` or Expo `app.json`, get a Blocker / Warning / Passed report with Apple guideline numbers and copyable fixes |
| [PrivacyInfo.xcprivacy Generator](https://stringers.io/en/guides/privacyinfo-xcprivacy-generator/) | Tick the Required Reason APIs you use, copy a valid privacy manifest as Xcode XML or Expo JSON (fixes `ITMS-91053`) |
| [2026 App Store Screenshot Validator](https://stringers.io/en/guides/app-store-screenshot-sizes-calculator/) | Drop screenshots to verify exact pixel sizes and catch PNG transparency, with the full 2026 size table |
| [iOS Subscription Proceeds Calculator](https://stringers.io/en/guides/ios-subscription-proceeds-calculator/) | Net proceeds per 1,000 installs after the 15% or 30% commission and refunds, 12-month LTV and break-even CPI |

**Browse the libraries:** [UI Styles](https://stringers.io/en/styles/) (`DESIGN.md` per style) · [Onboarding & Paywall Flows](https://stringers.io/en/flows/) (`FLOW.md` per app) · [Promo Videos](https://stringers.io/en/ads/) (814 winning ads + 26 plays) · [Mobile Motion](https://stringers.io/en/motion/) (60fps, SwiftUI + Expo source) · [App Store Preflight](https://stringers.io/en/preflight/) (26 rejection rules)

**Read the guides:** [stringers.io/en/guides](https://stringers.io/en/guides/) has 28 practical references: App Store rejection fixes by guideline number (2.1, 3.1.1, 3.1.2, 4.2, 4.3, 5.1.1), Expo EAS `ITMS-` error fixes, review notes and appeal templates, paywall benchmarks, and `CLAUDE.md` / Cursor rules starter packs.

---

## Why Stringers?

Coding agents like Claude Code, Cursor, and Codex already write code well — what they lack is **real-world mobile taste** and **commercial truth**:

- Without real iOS references, AI-generated mobile screens default to generic web-style cards and purple gradients.
- Without live App Store / Google Play revenue and ad data, AI guesses which niches make money and how top apps price their paywalls.
- Without a deterministic check, AI "reviews" an app for App Store compliance by guessing, and the missing privacy manifest or Restore Purchases button surfaces as a rejection days later.

Stringers packs all of it into **one unified Skill + MCP** that loads only the track you need.

---

## Quickstart 1: Mobile UI Design (Zero Login)

```bash
npx skills add komako-workshop/stringers
```

Then, in **Claude Code**, **Cursor**, **Codex**, or any agent supporting Agent Skills:

1. **Prompt:** *"redesign this screen with stringers"* (works for a greenfield app, an ugly prototype, or a screen that looks AI-generated).
2. **Pick a look:** Your AI picks **3 contrasting styles** (light, dark, and one bold option) and sends a live `?pick=` link with 4 real iOS screens per style. Want more? Browse the full gallery at [stringers.io/en/styles](https://stringers.io/en/styles/) and reply with any style name or slug.
3. **Ship real code:** It fetches that style's exact numerical `DESIGN.md` + 4-screen reference strip, applies the anti-AI-slop craft floor, and writes clean **SwiftUI / Expo / React Native** UI without deleting a single existing feature. On routine follow-up edits it stays silent and preserves your style.

Example `?pick=` link: <https://stringers.io/en/styles/?pick=oat-margin,amber-roundel,citron-kite>

> Already using the Claude Code plugin? Nothing extra to install — the plugin ships the exact same skill.

---

## Quickstart 2: 520k-App Market Intelligence (Zero-Login Trial + 30s MCP)

Stringers indexes ~520,000 iOS & Android apps across five complementary data layers so your agent can validate ideas, benchmark paywall pricing, and study real growth playbooks:

- **Profitable niches (`list_waves` / `get_wave`)**: 430+ active niches grouped from recent App Store & Google Play launches doing the same job — who broke out first, who followed in what order, and how many entrants from the last 3 months earn ≥ $1K/mo.
- **Early-bird apps (`list_early_apps`)**: 300+ recently launched apps already generating revenue with zero look-alikes in the library yet.
- **Full 520k-app database & deep research (`search_apps` / `list_apps` / `get_app` / `get_reviews` / `research_app` / `compare_apps` / `query_sql`)**: monthly revenue, downloads, 7-day growth & velocity, ratings, languages, IAP price ranges, developer portfolios, **12.41M real user reviews** (with 1–2★ pain points), multi-country chart history, release notes, and **4-platform ad creatives** (Meta / Google / TikTok / Apple).
- **Daily market feed (`feed`)**: small apps that spiked unexpectedly each day, with an investigation of why.
- **Growth playbooks (`plays`)**: reusable acquisition, cold-start, and monetization plays distilled from real cases, searchable by tactic.

### Try immediately with zero login (3 calls/day per IP)

Once you run `npx skills add komako-workshop/stringers`, your agent can immediately query live data via `POST https://stringers.io/mcp/trial/call` across **8 read-only discovery tools** (`list_waves`, `get_wave`, `list_early_apps`, `search_apps`, `list_apps`, `get_app`, `feed`, `plays`).

### Connect the full 15-tool MCP in 30 seconds (free during beta)

1. Open [stringers.io/en/start.html](https://stringers.io/en/start.html) and sign in (Google or phone number; no card required).
2. Copy the setup prompt and paste it into your agent — or configure manually below.

Your personal MCP URL looks like:

```text
https://stringers.io/mcp/wt_xxxxxxxxxxxxxxxxxxxxxxxx
```

Keep this URL private (it is your token). If it leaks, rotate it on the same page and the old token stops working immediately.

**Prefer OAuth?** The token-less endpoint `https://stringers.io/mcp` also supports standard **OAuth 2.1** — add it as a remote MCP server / custom connector in Claude, Cursor, ChatGPT, or [Glama](https://glama.ai/mcp/connectors/io.stringers/stringers) and sign in with one click, no token in the URL.

#### Claude Code Plugin (Skill + MCP together)

```bash
/plugin marketplace add komako-workshop/stringers
/plugin install stringer@stringers
```

#### Manual MCP Setup

**Claude Code**

```bash
claude mcp add --transport http --scope user stringer https://stringers.io/mcp/<token>
```

**Cursor** (`~/.cursor/mcp.json`)

```json
{ "mcpServers": { "stringer": { "url": "https://stringers.io/mcp/<token>" } } }
```

**Codex** (`~/.codex/config.toml`)

```toml
[mcp_servers.stringer]
url = "https://stringers.io/mcp/<token>"
```

**ChatGPT Deep Research / connectors supporting `search` + `fetch` only:** use `https://stringers.io/mcp/oai/<token>`.

**stdio-only clients:** install the single-file Python CLI below and run `stringer mcp`.

---

## Quickstart 3: App Store Preflight (Zero Login, Runs Locally)

`stringer-preflight` is one Python 3 file with no dependencies. It reads your project, never edits it, and never touches the network.

```bash
# Option A — installed the skill / plugin? The scanner is already bundled; nothing to download:
#   python3 <skill-dir>/scripts/stringer-preflight .
# Option B — clone the repository (review it, or check out a tagged release / pinned commit) and run it in place:
git clone https://github.com/komako-workshop/stringers && alias stringer-preflight="python3 $PWD/stringers/cli/stringer-preflight"

stringer-preflight .                                  # scan an iOS / Expo / React Native / Flutter app
stringer-preflight . --json                           # machine-readable report
stringer-preflight . --strict                         # exit 2 on HIGH as well as CRITICAL
stringer-preflight . --metadata fastlane/metadata     # also audit name / subtitle / keywords / description / URLs
```

It reports each finding as `CRITICAL` / `HIGH` / `WARN` with the rule id, Apple guideline, `file:line`, and a fix, then prints `Verdict: BLOCKED | HIGH | WARN | CLEAR` (exit code `2` when blocked). The 26 rules cover:

- **Privacy & permissions** — missing or incomplete `PrivacyInfo.xcprivacy` for Required Reason APIs, tracking SDKs without ATT, camera / photos / location / microphone used without a usage description, vague or placeholder usage strings.
- **Accounts, AI & purchases** — social login without Sign in with Apple, sign-up without in-app account deletion, external AI providers without disclosure, purchases without Restore Purchases, paywalls without Terms / Privacy links.
- **Build hygiene** — `localhost` / ngrok hosts, hardcoded live API secrets, `Lorem ipsum`, login or paywall bypass flags, private APIs, plain `http://` URLs, `UIWebView`, global ATS exceptions.
- **Store metadata** — over-length name / subtitle / keywords, mentions of other platforms, placeholder or missing privacy and support URLs.

Comments, `#if DEBUG` blocks, `#Preview`, `__DEV__` / `kDebugMode` branches, tests, and dependencies are excluded, so what it flags is what ships. A 2,000-file repo scans in about a second. Silence a confirmed false positive with `// preflight-ignore: IOS-BUILD-005` on the line, or project-wide in `.stringers-preflight.json`.

With the skill installed, just ask your agent: *"preflight this app for App Store review"*. It runs the scanner first, fixes only the findings you approve with minimal diffs, then writes `REVIEW_NOTES.md` (or, after a rejection, drafts a factual Resolution Center reply).

### Optional: block `eas submit` / `fastlane deliver` while CRITICAL findings remain

The hook only scans on submission and archive commands (`eas submit`, `fastlane deliver` / `pilot` / `release`, `xcrun altool --upload-app`, `xcodebuild archive`, `flutter build ipa`); everything else passes straight through.

**Claude Code** (`.claude/settings.json`)

```json
{
  "hooks": {
    "PreToolUse": [
      { "matcher": "Bash", "hooks": [{ "type": "command", "command": "stringer-preflight --hook" }] }
    ]
  }
}
```

**Cursor** (`.cursor/hooks.json`)

```json
{ "version": 1, "hooks": { "beforeShellExecution": [{ "command": "stringer-preflight --hook" }] } }
```

Override once with `STRINGER_PREFLIGHT_OK=1 eas submit ...`.

---

## Example Prompts

- *"Redesign this SwiftUI screen with stringers so it doesn't look AI-generated."*
- *"Which mobile app niches still have newcomers earning $1K+/mo in the last 3 months? Which early-bird apps have zero copycats yet?"*
- *"How many apps help users plan a week of budget dinners? What does each earn, who entered when, and who is buying ads?"*
- *"Research this app (paste App Store / Google Play URL): revenue, 1–2 star review pain points, and active ads on Meta / Google / TikTok / Apple."*
- *"I shipped a utility app nobody knows about — show me real cold-start growth plays and case studies I can copy."*
- *"Preflight this Expo app for App Store review: run the scanner, show me what would get it rejected, and fix only what I approve."*
- *"Apple rejected my build under 5.1.1(v) — here is the Resolution Center message. Find the cause and draft a reply."*

---

## MCP Tools (15)

Read-only tools are annotated with `readOnlyHint: true`, so clients like Codex don't prompt on every query.

| Tool | Trial | What it does |
|---|:---:|---|
| `search_flows` | Yes | Search 166+ real iPhone-captured Onboarding & Paywall flows by niche, revenue, exit-intent discount, trial timeline, or early rating prompt (includes App Store paywall-backlash %) |
| `get_flow` | Yes | Objective `FLOW.md` fact sheet for one app (commercial truth header + App Store paywall-backlash % & sample 1★ quote + screen-by-screen copy table + full-res screenshot URLs) |
| `list_waves` | Yes | Profitable niches ranked by recent earning entrants; supports `q`, `category`, `store`, `detail=true`, `offset` |
| `get_wave` | Yes | Full niche dossier: positioning, month-by-month entry pace, every earning member; pass any app to find its niche & entry rank |
| `list_early_apps` | Yes | Recently launched apps already earning with no look-alike yet; supports `q`, `category`, `store`, `min_rev`, sorting |
| `search_apps` | Yes | Hybrid semantic + keyword search across ~520k apps with filters (`rev_min`, `downloads_min`, `delta_7d_min`, `wow_min`, `dev_apps_max`, `ads_max`, `small_team`, etc.) |
| `list_apps` | Yes | Filter & sort apps by revenue, growth, velocity, or age; returns total counts, supports regex `pattern` and paging |
| `get_app` | Yes | Single-app dossier; optional `sections` (`reviews`, `charts`, `release_notes`, `ads`, `research`, `description`, `developer`, `daily`, `wave`, `all`); live Apple + Meta ad check (`check_ads=true` with MCP) |
| `feed` | Yes | Daily breakout apps with root-cause investigations (`day`, `q`, `slug`) |
| `plays` | Yes | Distilled acquisition, cold-start, and monetization playbooks (`id`, `q`, `case_q`, `case_key`) |
| `get_reviews` | MCP | Batch real user review text & star distribution for 1–10 apps (`keys`, `max_rating`, `days`, `per_app`) to surface shared 1–2★ pain points |
| `compare_apps` | MCP | 2–3 competitors side by side: revenue, downloads, top markets, ad activity, and real 1–2★ reviews |
| `research_app` | MCP | Full single-app research bundle (revenue, reviews, charts, release notes, 4-platform ads, existing write-ups) + web verification checklist |
| `query_sql` | MCP | Read-only DuckDB SQL across the 520k-app database for distributions, percentiles, and custom cross-category analysis |
| `publish_board` | MCP | Packs your selected niches, early birds, and apps into an interactive shareable web board (`https://stringers.io/appdb/#b/<id>`) |

---

## Optional Market Data CLI (Single Python File, Stdlib Only)

```bash
curl -fsSL https://raw.githubusercontent.com/komako-workshop/stringers/main/cli/stringer -o ~/.local/bin/stringer && chmod +x ~/.local/bin/stringer
export STRINGER_KEY=wt_…
stringer waves
stringer waves --solo
stringer search "plan a week of dinners from supermarket prices"
stringer apps --key https://apps.apple.com/us/app/…/id6759298323
stringer feed
stringer plays
```

---

## Repository Structure

This repository is the public access layer (docs, Claude Code plugin, Agent Skill, and CLI). Data collection and backend services live privately.

- [`skills/stringers/SKILL.md`](skills/stringers/SKILL.md) — unified routing skill that loads only the track you need:
  - [`references/design.md`](skills/stringers/references/design.md), [`craft-floor.md`](skills/stringers/references/craft-floor.md), [`mobile-stacks.md`](skills/stringers/references/mobile-stacks.md) for mobile UI work
  - [`references/flows.md`](skills/stringers/references/flows.md) for onboarding & paywall teardowns
  - [`references/market.md`](skills/stringers/references/market.md) for market intelligence & zero-login trial
  - [`references/preflight.md`](skills/stringers/references/preflight.md) for App Store preflight, Review Notes & rejection appeals
- [`cli/stringer-preflight`](cli/stringer-preflight) — the App Store preflight scanner and submit hook; [`tests/test_preflight.py`](tests/test_preflight.py) is its regression suite (`python3 -m unittest discover -s tests -v`)
- [`cli/stringer`](cli/stringer) — market data CLI and stdio MCP bridge

## License

Code in this repository is MIT. Articles, judgments, and datasets on [stringers.io](https://stringers.io/en/) belong to Stringers; please credit and link when quoting.

---

## Star History & Support

If Stringers saved you design hours or caught an App Store rejection before submission, consider giving this repo a ★ Star — it helps other indie mobile builders find it.

<p align="center">
  <a href="https://star-history.com/#komako-workshop/stringers&Date">
    <img src="https://api.star-history.com/svg?repos=komako-workshop/stringers&type=Date" alt="Star History of komako-workshop/stringers" width="640">
  </a>
</p>
