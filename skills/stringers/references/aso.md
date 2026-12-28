# Store Listing & ASO Track (`stringers.io/en/aso/` · `stringers.io/aso/`)

Use this track when the user wants to **optimize App Store metadata** (Title, Subtitle, Keywords, Promotional Text), **design and render App Store screenshots** (pixel-exact `1290×2796` 24-bit RGB PNGs ready for App Store Connect), or **audit an existing listing**.

The library contains **1,000 earning US iOS app storefronts** across 24 categories (median est. revenue ~$178K/mo) with real Titles/Subtitles, real screenshot galleries, and slide-by-slide Markdown teardowns — **free, zero login**. Use `/aso/` instead of `/en/aso/` when working in Chinese.

## 1. Inspect the user's real app first

Read the workspace first (app code, palette/fonts, existing metadata, and real simulator/device UI screenshots). Never invent features, fake UI, or fabricate star ratings / download counts / awards the app does not have. Keep temporary downloads in `/tmp/stringers-aso/`, never inside the user's repo.

## 2. Check live keywords & SERP competitors

Before finalizing metadata or screenshots, test candidate keywords via the Stringers CLI (`check_aso_keywords`, max 5 comma-separated terms per call; supports `us`, `gb`, `jp`, `de`, `cn`, etc.):
```bash
python3 <skill-dir>/scripts/stringers.py aso keywords "snore recorder,sleep tracker,stop snoring" --country us
```
Each term returns: **Apple Ads official Top-500 popularity** (11 countries: US/GB/JP/DE/CN/TW/HK/KR/FR/CA/AU), **live Apple Search autocomplete long-tails**, **Top-10 revenue ceiling & ratings difficulty**, and the **Top-3 live ranking apps' Slide #1 screenshot URLs**. Download and inspect those SERP rival thumbnails visually so your screenshots stand out next to real search neighbors. If the trial limit is hit, state that honestly and do not invent popularity numbers.

Verify exact Apple character limits in Python before delivering metadata:
- **Title (`≤30`)** + **Subtitle (`≤30`)** + **Keywords (`≤100`, comma-separated, zero spaces after commas)** + **Promotional Text (`≤170`)**.
- Apple indexes each word once across Title, Subtitle, Keywords, and primary category — avoid wasting characters on repeated words or unsearchable filler.

## 3. Visually calibrate on 3 high-revenue storefronts from the library

Search the 1,000-app storefront library via `stringers.py aso` (hits the unified Stringers API `search_aso_apps` / `get_aso_app`):
```bash
python3 <skill-dir>/scripts/stringers.py aso search "sleep" --lang en --limit 15
```

For **3 visually distinct top-earning references**, read their teardowns (`python3 <skill-dir>/scripts/stringers.py aso get <app-id> --lang en`), download their real Slide #1–#3 images (`python3 <skill-dir>/scripts/stringers.py aso images <app-id> --lang en -o /tmp/stringers-aso/refs/<app-id>`), and **inspect the images visually** for framing, type scale, breakout details, and negative space. Borrow layout craft only — never copy competitor brand, UI, or text.

## 4. Deliver 3 complete `1290×2796` screenshot options ready to pick

When the user wants **App Store screenshots**, do not block on a pre-pick questionnaire — finish and deliver **3 genuinely distinct, ready-to-upload 5-slide options** (`option-1/`, `option-2/`, `option-3/`) in one pass so they can simply pick `1`, `2`, or `3` and upload immediately:

1. Build HTML/CSS slides at exact **`1290×2796`** (`--window-size=1290,2796 --force-device-scale-factor=1`) using the user's **real app UI screenshots**. Make the 3 options clearly distinct visual directions (not minor recolors of one layout) and ensure headlines + key proof stay crisp at 110pt App Store search-result thumbnail scale.
2. Render all 3 sets and stitch a side-by-side comparison sheet with the bundled helper (auto-detects Chrome/Chromium, strips alpha for App Store Connect, checks exact `1290×2796`, writes `search_3up_preview.png` and `compare_options.png`):
   ```bash
   python3 <skill-dir>/scripts/render-aso.py opt1/*.html -o /tmp/stringers-aso/out/option-1
   python3 <skill-dir>/scripts/render-aso.py opt2/*.html -o /tmp/stringers-aso/out/option-2
   python3 <skill-dir>/scripts/render-aso.py opt3/*.html -o /tmp/stringers-aso/out/option-3
   python3 <skill-dir>/scripts/render-aso.py --compare /tmp/stringers-aso/out/option-1 /tmp/stringers-aso/out/option-2 /tmp/stringers-aso/out/option-3 -o /tmp/stringers-aso/out/compare_options.png
   ```
   Apple's [screenshot specifications](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications/) list `1290×2796` under the large Dynamic Island display and name the **medium** one (`1206×2622` or `1179×2556`) as the required iPhone size (checked 2026-12-22). Once the user picks, render that set a second time with `--size 1206x2622`; the layout is scaled, not reflowed.
3. **Visually inspect** `compare_options.png` (and any tight slide) yourself. Fix clipped headlines, overlapping cards, orphan characters, or unreadable small copy before delivering.
4. Present the comparison sheet, the 3 ready-to-upload folders, and verified metadata (do not overwrite existing project metadata files until the user picks). Append an optional `?pick=` link (`https://stringers.io/en/aso/?pick=<id1>,<id2>,...` or `/aso/?pick=...`) at the end in case they want to swap in another storefront reference. *(Only send `?pick=` up front if the user explicitly asks to browse references first; only render 1 set if they explicitly ask for 1.)*
