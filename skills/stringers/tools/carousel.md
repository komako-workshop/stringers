# `/carousel`

The user wants ready-to-post photo carousels (TikTok Photo Mode, Instagram Carousel, or Xiaohongshu) for an app they are building or planning. They may give an app name, a store link, a one-line idea, or drop in real screenshots.

The deliverable is **5–6 distinct creative sets** (a full week of ready-to-post angles, 5–8 crisp vertical PNG slides each) compiled into an offline warm-paper preview board (`board.html`) with a phone swipe player, 3 cached TikTok/Douyin hot-song previews per set, provenance links to the real Stringers carousels that inspired each angle, and ready-to-copy posting captions.

## What makes a photo carousel actually drive installs

1. **Cross-pollinate real mechanisms, not rigid templates.**
   Stringers' merged photo-carousel library holds ~250 real TikTok carousels (both organic virals and paid/Spark-boosted winners). Their creative skeletons are largely interchangeable — boosted winners often have the sharpest conversion structures (widget progress timelines, roasting push notifications, problem-trap-to-UI payoffs), while organic virals show what naturally earns saves and shares. Search both together, keep the `boost` signal visible so inflated view counts are never mistaken for organic baselines, and fuse mechanisms across categories that genuinely fit this app's product DNA.

2. **Bind the hook to the product so views convert.**
   Carousels that stay funny or useful when the app is removed earn views without downloads. Each set should earn the swipe on Slide 1 with a specific situation, search query, identity callout, or contrast — then bring the real app UI or recognizable icon cleanly into the frame (typically by Slide 4, or tucked right before the final payoff in ranking/checklist formats). Never lead with pricing; leave monetization to the paywall.

3. **Real visuals beat generic AI filler.**
   Where the user gave real screenshots or photos, use them. Otherwise pull real store screens, icons, or flows from Stringers (`flows`, `aso`, `market app`) or public Apple iTunes Lookup (`https://itunes.apple.com/lookup?id=<app_id>&country=cn|us`) before generating any supporting scene imagery. Render slides at **1080×1350 (4:5)** with clean hierarchy, one clear point per slide, and legible type sized for phone screens.

4. **Sound fits the reading pace.**
   Photo carousels need no voiceover; users swipe at their own reading speed with a trending or mood-matched track picked in the phone app at upload time. Pair each set with **3 cached TikTok/Douyin tracks** from `carousel-board.py --list-bgm` so the user can audition the vibe in one click and know which track name (and Commercial Music Library note for Business/Spark accounts) to pick when posting.

## Data sources available

- **Stringers warehouse** (`python3 <skill-dir>/scripts/stringers.py`, full guide in [../references/data-layer.md](../references/data-layer.md); works with no login on the 50/day trial):
  - `ads search [query] --kind photo --sort like_rate --limit 15` — searches the merged organic + boosted photo-carousel library; browse both the user's category and high-converting neighboring categories;
  - `ads get c_<id>` — reads the full slide-by-slide teardown, where the app enters, and why it works or fails;
  - `market app` / `aso` / `flows` — fetches real app positioning, screenshots, icons, and paywall context when the user names an existing app.
- **Cached hot-song catalog**: run `python3 <skill-dir>/scripts/carousel-board.py --list-bgm` to pick 3 matching track IDs per set (real 30s Apple iTunes previews, zero extra API calls).

## Render slides and compile the board

Create a fresh folder (such as `carousel-<date>`), render each set's 5–8 vertical PNG slides (`set-1/slide-1.png` … `set-1/slide-6.png`, e.g. HTML/CSS rendered via headless Chromium at 1080×1350), and write `<folder>/carousel.json` in the user's language:

```json
{
  "title": "Main board title",
  "app": "App name",
  "icon": "optional relative path or URL to app icon",
  "subtitle": "Target market & platform",
  "asof": "YYYY-MM-DD",
  "lang": "zh",
  "sets": [
    {
      "id": "set-1",
      "name": "方案 1",
      "angle": "Short angle label",
      "thesis": "Why this angle fits the product and drives store searches",
      "app_entry": "第 4 张（产品 UI 揭晓）",
      "app_slides": [4],
      "platform": "TikTok Photo Mode",
      "handle": "@app.official",
      "caption": "Ready-to-post caption",
      "hashtags": "#tag1 #tag2 #tag3",
      "caveat": "Optional honest note (e.g. needs real screenshot swap)",
      "inspirations": [
        {"id": "c_...", "app": "Reference App", "url": "https://...", "stats": "879万播 · 1.43%赞", "boost": false, "borrowed": "What mechanic was adapted"}
      ],
      "bgm": ["eatin-good", "seasons", "past-lives"],
      "slides": [
        {"image": "set-1/slide-1.png", "role": "钩子", "note": "One-line summary of this slide"}
      ]
    }
  ]
}
```

Compile the offline board:

```bash
python3 <skill-dir>/scripts/carousel-board.py <folder>
```

Inspect the rendered slides and `board.html` (check legible text, zero cropping, zero broken images).

Hand the board over in the user's language: tell them where to open `board.html` (or that it is already open), summarize the 5–6 angles briefly, and mention they can preview each set in the iPhone player with the 3-song switcher, copy captions directly, or click 复制方案发给 Agent / Copy set for Agent on a favorite set to tweak copy, swap in real screenshots, or spin more variants in the same style (and if they later bring back post metrics or screenshots, iterate from what worked).
