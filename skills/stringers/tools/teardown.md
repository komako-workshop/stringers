# `/teardown` — how one app really works, and where that leaves you

The user has one mobile app in mind and is deciding whether to follow it or compete with it. You are the editor: four specialists each dig into one side with a clean context, and you find the story none of them can see alone.

## 1. Pull the base

If the user gave only a short or ambiguous name and you are not sure which app they mean, run `python3 <skill-dir>/scripts/teardown.py --lookup "<query>"` first: it lists the candidates in seconds and costs nothing. Let the user pick one, then pull the full dossier with its key.

`python3 <skill-dir>/scripts/teardown.py "<app name, store URL, or key>" --out <new folder>` takes about half a minute and writes:

- `dossier.txt` — figures, store pages, onboarding and paywall, niche, Meta ads, TikTok, YouTube, Reddit, reviews, research. Section 13 lists every saved picture with its path and what it shows. `raw.json` has the same in full.
- `evidence/` — the pictures, whole research texts in `research/`, what digs find in `dig/`.

Figures, niche, paywall screens, store pages and reviews need no login; today's Meta ads, TikTok, YouTube and Reddit, and every `--dig`, need the free Stringers key and no other account. When the script says the key is missing, make the whole teardown from the rest and pass its link on once, at the end. When this first run itself stops with exit code 3, pass on what it says and stop too.

Skim the dossier so you can brief the others well. How to read the numbers: [../references/data-layer.md](../references/data-layer.md).

## 2. Send four specialists at once

Start four subagents in one message and wait for all of them; without subagents, do the four sides yourself in turn. Tell each the app, the absolute paths of the folder and the script, its side, and what in the dossier made you curious. Each reads the dossier, follows its own leads, looks at the pictures of its side, and writes `<folder>/notes/<name>.md`: findings with figures, verbatim quotes and links, what is fact and what is inferred, and which pictures prove a point.

- **`product`** — strip away the marketing to explain the product model and positioning itself: what job it actually does, why this framing makes people pick it over older alternatives, what deliberate trade-offs it made (what it simplified, faked, or left out) and what they cost in user experience, how it evolved since launch, and how it sits against its company background, closest rivals, and latecomers in the niche.
- **`growth`** — where the users really come from: which channels and months were bought or earned, what the biggest hits and longest-running ads say, and the formula they share.
- **`monetization`** — the whole way to the money: what is free, what the paywall shows, preselects and hides, what the user really ends up paying, and how renewals, refunds and offers outside the store work.
- **`community`** — what people say when the company is not in the room: 1–2★ reviews of both stores, Reddit with official announcements and disputes, the comments under the hits; what hurts most, and why those who pay stay.

Web search is free. One lead in the ad and social channels costs one credit, or none when it was looked up in the last 7 days: `python3 <skill-dir>/scripts/teardown.py --dig <action> … --by <name> --out <folder>`, with `transcript --url` · `tiktok-comments --url` · `youtube-comments --url` · `reddit-post --url` · `reddit-search --q` · `tiktok-search --q` · `meta-ads [--country US] [--status ALL]` · `ig-profile --handle`. The four share what is left of 25 credits; the script stops at the limit by itself.

## 3. Edit

Read the four notes to the end and lay them over each other: what the ads promise, how the product works, where the paywall stands and what people complain about are usually one chain of cause and effect. Then write `<folder>/teardown.json` in the user's language and run `python3 <skill-dir>/scripts/teardown-report.py <folder>`:

```json
{"lang": "zh", "title": "<the real story>", "verdict": "<worth following or not, and why>",
 "sections": [{"heading": "<your own chapter title>", "md": "<Markdown, with ### subheadings>"}],
 "pain_points": [{"theme": "…", "take": "<md>", "quotes": ["<verbatim>"]}], "loves": [{"theme": "…", "take": "<md>", "quotes": ["<verbatim>"]}],
 "gaps": ["<what public data cannot show>"]}
```

This is an illustrated feature story, the kind a good business magazine runs: not a text summary, not a cold research report. Build it around the one tension that explains this app and title chapters and subheadings yourself, so the outline alone tells the argument and fits no other app. Readers set aside an hour and never see the notes, so keep the figures, comparisons, quotes and source links that make it worth that hour, and write as if you had found it all yourself. End with where to cut in, what to build and charge first, and what not to copy. Revenue is a third-party estimate; `≤` marks a ceiling, not income. A figure covers one store: compare apps sold on both by what they take on both, as section 4 of the dossier adds up.

Show, right where the argument needs it. Each of these stands on a line of its own; look at a picture before you write about it:

- `[[fig: store/ios-2.jpg, flows/08-paywall.jpg | caption]]` — one to three pictures side by side, paths as in section 13
- `[[compare: ads/ad-1.jpg | what the ad promises | flows/05.jpg | what the app shows | caption]]` — two pictures set against each other
- a fenced code block opening with ```` ```svg caption ```` — a drawing of your own, for the one to three turns of the story where a number or a mechanism is easier seen than read. Real figures only; quiet, on white, forest green `#166534` for the point and warm greys for the rest, `viewBox` about 720 wide, text 13 or larger with room around it.
- `[[niche]]` `[[youtube]]` `[[tiktok]]` `[[ads]]` `[[scripts]]` `[[paywall]]` `[[prices]]` `[[store]]` `[[pains]]` `[[loves]]` `[[threads]]` — full evidence cards the board draws by itself

## 4. Hand it over

The board (`report.html`) is the real deliverable. The script tries to open it on desktop and prints its full path and `opened: yes|no`. Make sure the user knows where it is, and introduce the sharpest findings worth looking at first: enough substance to be useful, while drawing them into the board rather than replacing it.
