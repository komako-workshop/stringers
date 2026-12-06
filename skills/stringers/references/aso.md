# Store Listing & ASO Track (`stringers.io/en/aso/` · `stringers.io/aso/`)

Use this track when the user wants to **write or optimize App Store ASO metadata** (30-char Title, 30-char Subtitle, 100-char Keyword field, Promotional Text), **design or generate App Store screenshots** (pixel-exact `1290×2796` 6.7"/6.9" RGB PNGs ready for App Store Connect), **audit an existing App Store listing**, or **benchmark how top-earning apps convert search impressions into installs**.

All **1,000 earning iOS storefronts** in this library come from non-game US App Store apps across **24 categories** (median est. revenue ~$178K/mo), pairing **real Apple Storefront Titles & Subtitles** + **real App Store screenshot galleries (mixed 6.5"–6.9")** with **individual Markdown teardowns** and **22 unnumbered, parallel, cross-category conversion patterns** — **100% free, zero login.**

## Step 1 — Inspect the user's real app first (never fabricate UI or ratings)

Before touching any benchmark or template, inspect the current workspace (app code, existing metadata, brand colors/fonts, and real raw simulator/device UI screenshots) to establish:
1. The **single clearest outcome** a searcher wants to confirm in the first 3 App Store search-result thumbnails (~110pt wide each).
2. The app's authentic **visual identity** (palette, typography, real UI screens — never invent features, never fabricate star ratings or "Trusted by 1M+" claims the app doesn't have!).
3. Existing ASO weaknesses (wasted Title/Subtitle chars, repeated words across Title & Subtitle, poetic slogans with zero search intent, spaces wasted in the 100-char keyword field).

**Pre-launch / 0-rating apps:**
- Skip the laurel, rating, and "Trusted by" patterns (`laurel-trust-stack`, `borrowed-authority` badges) — there is no proof to stack yet.
- Lead with `outcome-first-hero`, `search-echo-headline`, or `number-over-adjective` using facts the app itself can back.
- Prefer real simulator screenshots; if a screen is not built yet, label any mock UI clearly as a mock in your delivery.

## Step 2 — Pull 2–3 fitting Patterns & real App Storefront teardowns (zero login!)

Do **not** create download folders or scratch files inside the user's workspace (e.g. `.dl/`). Read `.md` files directly from `curl -s` stdout; if you need to save temporary files (such as the JSON index or reference images), write only to `/tmp/stringers-aso/`. Use `/aso/` instead of `/en/aso/` when working in Chinese.

**Pattern-first fetch order (lightweight, ~3KB each — do NOT fetch the full JSON index unless you need strict category/revenue filtering):**

1. Pick **2–3 fitting patterns** from the 22-pattern table below and read their full Markdown specs directly to stdout (each already links the top 10 highest-earning real apps' teardown `.md` & slide `#1` image URLs):
   ```bash
   curl -s https://stringers.io/en/aso/patterns/<pattern-id>.md
   ```
2. Fetch **2–3 actual app teardowns** linked inside those pattern files (1,200–1,800 words each with exact 60-char Title/Subtitle math, slide-by-slide conversion table, and 3 stealable micro-craft moves):
   ```bash
   curl -s https://stringers.io/en/aso/reports/<app-id>.md
   ```
3. **Only when you need to look up or filter apps** (a vertical, a category, `rev >= 100000`), download the slim index (`aso_1000_slim.json`, ~220KB) to `/tmp/stringers-aso/` and search across `title`, `sub`, `one`, AND `cat` — vertical apps often sit in an adjacent category (e.g. Medical vs Health & Fitness), so never filter on `cat` alone:
   ```bash
   mkdir -p /tmp/stringers-aso && curl -sf https://stringers.io/en/aso/aso_1000_slim.json -o /tmp/stringers-aso/slim.json && python3 -c '
   import json
   apps = json.load(open("/tmp/stringers-aso/slim.json"))["apps"]
   q = "sleep"
   hits = [a for a in apps if q in " ".join([a["title"], a["sub"], a["one"], a["cat"]]).lower()]
   for a in sorted(hits, key=lambda a: -a["rev"])[:15]:
       print(a["id"], a["rev"], a["cat"], "|", a["title"], "|", a["sub"])
   '
   ```
   The full `aso_1000_index.json` is **~2.9MB** (adds screenshot URLs, `tone`, `vid`, `plays`): fetch it only when you need those fields, always with `-o` to a file under `/tmp/stringers-aso/`, and **never dump it to stdout**.
   *(If the `stringer` MCP is connected, you can also call `search_aso_patterns` and `get_aso_teardown` directly.)*
4. **When screenshots are wanted, shortlist 6–8 visually distinct high-revenue storefronts** (ids from the slim index) for the Step 4 `?pick=` board: **2 direct vertical comparables + 4–6 cross-category layout standouts** spanning light/dark, frameless, bold-type, and breakout/split, so the user sees genuine structural variety — never near-clones. Order your top 3 first: `#1` best natural fit, `#2` opposite palette/framing, `#3` bold pattern-break.

### The 22 Parallel Store Listing & ASO Patterns (combine freely — zero hierarchy)

| Pattern ID | Pattern Name (EN / 中文) | Proof | Essence |
|---|---|---|---|
| `outcome-first-hero` | **Outcome-First Hero** / 成品先行 | 403 apps · 23 cats · med $167K/mo | Show the finished result first; desire comes before curiosity about how. |
| `laurel-trust-stack` | **Laurel Trust Stack** / 麦穗信任叠 | 289 apps · 20 cats · med $183K/mo | Stack two or three different kinds of proof up front to answer "can I trust this?" before doubt forms. |
| `number-over-adjective` | **Numbers Over Adjectives** / 数字代形容 | 219 apps · 21 cats · med $175K/mo | Replace "fast, accurate, smart" with one verifiable number or a before-and-after pair. |
| `search-echo-headline` | **Search-Echo Headline** / 搜词回声首屏 | 173 apps · 20 cats · med $171K/mo | Echo the exact search phrase as your hero headline so users confirm "this is it" in one glance. |
| `frameless-pattern-break` | **Frameless Pattern-Break** / 无框截停 | 171 apps · 20 cats · med $212K/mo | When every rival shows framed white UI, make slide #1 a frameless hero or opposite palette. |
| `lived-in-specifics` | **Lived-In Specifics** / 颗粒感代入 | 149 apps · 23 cats · med $173K/mo | Swap placeholder data for real merchants, amounts, and lines until it reads like the user's last week. |
| `audience-call-out` | **Audience Call-Out** / 人群点名 | 142 apps · 20 cats · med $180K/mo | Name your exact audience up front; the named convert harder and everyone else self-filters. |
| `category-reframe` | **Category Reframe** / 品类换壳 | 140 apps · 20 cats · med $192K/mo | Rewrap a chore, a guilty habit, or a costly alternative in a familiar, fun frame. |
| `borrowed-authority` | **Borrowed Authority** / 借名背书 | 139 apps · 21 cats · med $231K/mo | Unknown brand? Put the models, agencies, media, or standards users already trust on slide #1. |
| `single-point-breakout` | **Single-Point Breakout** / 单点破框 | 137 apps · 19 cats · med $157K/mo | Let exactly one result card or data metric burst out of the device frame as the eye's pointer. |
| `three-slide-sentence` | **Three-Slide Sentence** / 三屏一句话 | 122 apps · 20 cats · med $158K/mo | Make slides #1–#3 read as one continuous story so users experience the flow right inside search results. |
| `abundance-wall` | **Abundance Wall** / 量感活人墙 | 118 apps · 18 cats · med $234K/mo | Fill the canvas with covers, templates, or real faces plus one big number to prove depth. |
| `objection-killer-first` | **Objection Killer First** / 首屏拆雷 | 117 apps · 19 cats · med $174K/mo | Make the denial of your category's biggest fear the largest words on screen, before any feature. |
| `keyword-visual-lockstep` | **Keyword-Visual Lockstep** / 图文对账 | 114 apps · 21 cats · med $166K/mo | Every metadata keyword gets a matching screen, and every headline selling point gets indexed. |
| `prompt-to-output-proof` | **Prompt-to-Output Proof** / 一句出成品 | 90 apps · 18 cats · med $232K/mo | Put what you type and what you get on one screen, turning capability into simple arithmetic. |
| `voice-of-user-hook` | **Voice-of-User Hook** / 说出心里话 | 87 apps · 17 cats · med $188K/mo | Headline the exact sentence in your user's head; once seen, they keep scrolling for the answer. |
| `split-before-after` | **Split Before/After** / 同框劈屏 | 79 apps · 11 cats · med $212K/mo | Slice one subject into "bad" and "fixed" halves so the effect reads in half a second. |
| `compatibility-shelf` | **Compatibility Shelf** / 兼容货架 | 77 apps · 16 cats · med $196K/mo | Line up brands/devices/platforms users already own so they spot theirs in one second. |
| `fear-then-fix` | **Fear Then Fix** / 先吓后救 | 52 apps · 16 cats · med $198K/mo | Make the threat personal in red, then hand over the cure on the very next screen. |
| `dollar-tag-hook` | **Dollar-Tag Hook** / 价签勾贪念 | 32 apps · 11 cats · med $132K/mo | Stick a to-the-cent dollar figure on a real object and an identifier becomes a treasure hunt. |
| `notification-as-proof` | **Notification as Proof** / 推送卡作证 | 27 apps · 14 cats · med $141K/mo | Write the payoff as a native-looking push notification so users read it as their own. |
| `zero-dup-keyword-weave` | **Zero-Dup Keyword Weave** / 零重词拼长尾 | 13 apps · 8 cats · med $197K/mo | Title and subtitle index as one pool where repeats count once — weave 60 chars with zero duplicates (a strong default, not a law). |

### 6 Golden Title + Subtitle 60-Char Formulas
1. **Brand-Colon Category** (`[Brand ≤8 chars]: [Core Category Phrase]` | `[Non-dup Adjacent Intent A, B & C]`)
2. **Keyword First, Brand Last** (`[High-Intent Category Phrase] - [Short Brand]` | `[Synonym or Next-Step Intent]`)
3. **Brand as Keyword** (`[Keyword-Rooted Brand]: [Core Phrase]` | `[Verbs/Objects missing from Title]`)
4. **Category + Entity List** (`[Brand] - [Broad Category]` | `[Entity A] [Entity B] [Entity C] [Entity D]`)
5. **Category + Niche Qualifier** (`[Brand]: [Category]` | `[Audience/Region/Scenario] + [Outcome]`)
6. **Symptom & Trust Hook** (`[Category]: [Colloquial Pain / Year / Authority]` | `[Category Synonym]`)

## Step 3 — Deliver Verified ASO Metadata (programmatically character-counted!)

**Validate candidate keywords live before finalizing the 160 chars** (Title + Subtitle + Keyword field) with `check_aso_keywords(terms, country="us")` — max 5 terms per call — via the connected `stringer` MCP or the zero-login trial:
```bash
curl -sX POST https://stringers.io/mcp/trial/call -H 'Content-Type: application/json' \
  -d '{"tool":"check_aso_keywords","args":{"terms":"snore recorder,sleep tracker,stop snoring","country":"us"}}'
```
Per term it returns: **Apple Ads official Top-500 popularity** (1–100 + genre rank), **live Apple Search autocomplete long-tails**, and the **Top-10 revenue ceiling & ratings difficulty** from the 520k-app DB. Put popular, winnable terms in the Title/Subtitle, mine the long-tails for the Keyword field, and drop terms with no popularity or a Top-10 you cannot out-rate.

Always cite the 2–3 real benchmarks you fetched and verify exact character counts in Python before outputting:
- **Title (`≤30 chars`)** + **Subtitle (`≤30 chars`)**: no repeated words between Title and Subtitle as a strong default (Apple indexes each word once across the pool, though ~29% of top apps deliberately repeat a brand or core word); avoid empty filler (`App`, `Pro`, `Ultimate`, `Smart`, `Your`, `& More`) and poetic slogans with zero search volume.
- **Keywords (`≤100 chars`)**: comma-separated with **ZERO spaces after commas**, ZERO words already present in Title, Subtitle, or primary category name.
- **Promotional Text (`≤170 chars`)** + **5-Slide Conversion Storyboard**: headline (≤2 lines, 1 colored keyword per slide), exact real UI screen mapped to each slide, and psychological job.
- **Reject all 10 Anti-Patterns**: *Category-Name Subtitle*, *Slogan Subtitle*, *Keyword Stuffing Illusion*, *Brand-Only Title*, *Selling Without Indexing*, *Promising Without Showing*, *Hollow Self-Praise*, *Homoglyph/Lookalike Tricks*, *Raw-Screen Hero (bare naked simulator dump)*, and *Typos That Kill Trust*.

## Step 4 — Pick a direction on the `?pick=` board, then render pixel-exact `1290×2796` screenshots

When the user wants **actual App Store screenshots** (not just metadata copy), do not spend a turn on an empty question and do not render local PNGs before a direction is chosen:

1. **Board first.** Send ONE concise message, in the user's language, with the live board of your Step 2 shortlist at the top, then the top 3 and the verified Step 3 metadata:
   - EN: `https://stringers.io/en/aso/?pick=<id1>,<id2>,<id3>,<id4>,<id5>,<id6>`
   - ZH: `https://stringers.io/aso/?pick=<id1>,<id2>,<id3>,<id4>,<id5>,<id6>`
   ```
   I shortlisted <N> top-earning storefronts as screenshot directions (click one to copy, or tick 2–3 to compare):
   https://stringers.io/en/aso/?pick=<id1>,<id2>,<id3>,<id4>,<id5>,<id6>

   Top 3 standouts:
   1. <App> — <framing, and why it fits this app>
   2. <App> (opposite palette/framing) — <…>
   3. <App> (bold pattern-break) — <…>

   Reply 1 / 2 / 3, paste the prompt from the board (1 storefront → full 5-slide deck in its framing; 2–3 → one Slide #1 concept each to compare first), or `direct` to go straight to all 5 slides.
   ```
   `direct` locks `#1`.
2. **Unattended / explicit one-shot runs** (no human can reply, or the user said "generate all 5 directly"): state the `?pick=` URL + top 3, auto-lock `#1`, and render all 5 slides directly.
3. **Calibrate on each locked reference.** Fetch its `reports/<app-id>.md`, download its real Slide #1–#3 (the `Slide 1-3 URLs` header), and **inspect the images visually** for layout framing, typography scale, negative space, and deck rhythm. Borrow the structure only — the UI, brand palette, and copy are always the user's own; never copy competitor content.
   ```bash
   mkdir -p /tmp/stringers-aso/refs && curl -sf "<slide-url>" -o /tmp/stringers-aso/refs/<app-id>-1.jpg
   ```
4. **Render by how many refs are locked:**
   - **1 ref** → the full 5-slide deck in its framing.
   - **2–3 refs** → one bespoke Slide #1 per ref; once the user picks, render slides #2–#5 consistently in that direction.
5. Build clean HTML/CSS templates at exact **`1290×2796`** (`--window-size=1290,2796 --force-device-scale-factor=1`, 6.7"/6.9" iPhone spec) using the user's **real app UI screenshots** framed cleanly (plus optional `single-point-breakout` callout cards lifted directly from real data in those screens — never fabricate numbers or ratings!).
6. Render with the bundled helper (headless Chrome / Chromium, auto-detected): `python3 <skill-dir>/scripts/render-aso.py slide1.html slide2.html slide3.html -o /tmp/stringers-aso/out`. It writes **24-bit RGB PNGs (alpha stripped — App Store Connect rejects transparent PNGs!)**, verifies exact `1290×2796` dimensions, and stitches `search_3up_preview.png` when given 3+ slides.
7. **Visually inspect** every rendered screenshot and the 3-up thumbnail preview yourself. Fix any text clipping, orphan punctuation, duplicate rows behind floating cards, or unreadable small copy before delivering the final PNGs.
