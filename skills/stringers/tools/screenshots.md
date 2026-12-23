# `/screenshots` — a five-image App Store set made from the app's real screens

The app is nearly ready and the listing is stuck on the images: the user cannot design them, and raw captures look dull. They want images they would be proud to upload. This takes two turns: the plan and a finished **first image**, then, once they like the direction, all five at Apple's sizes.

[../references/aso.md](../references/aso.md) holds the storefront library (Step 3). Read it for that; this command replaces its Step 4: one direction instead of three options, and one image before five.

Everything goes in one new folder, `app-store-screenshots/`, at the project root. No other project file changes.

## 1. Read the app, then get real screens

From the code, README and any store metadata, note what the app does, who for, the claims the code proves (offline, no account), the language it ships in, its colors, fonts and icon.

Then find captures: portrait PNG/JPGs in the repo (`Screenshots/`, `fastlane/screenshots/`, `docs/`). **Open every one.** With no usable capture, get them in this order:

1. **Simulator** (Mac with Xcode): run the app with believable data, `xcrun simctl status_bar booted override --time 9:41 --batteryLevel 100 --batteryState charged`, then `xcrun simctl io booted screenshot 01.png`.
2. **The project's own code on the web** (Expo, React Native Web, Flutter): build into a temp folder, never into the repo, and capture each screen in Chrome, 430×932 at device scale 3. Headless Chrome will not go narrower than 500 px, so emulate the device or put the app in a 430 px iframe. Tell the user these are web renders, and that simulator captures should replace them if anything looks different on the phone.
3. **Neither works**: give the plan and a list of the screens to capture (which screen, in what state, file name, the two commands above), and stop there.

A SwiftUI screen redrawn in HTML from reading its code is not a capture. Never retype, recolor or "improve" the UI. Cropping and enlarging are fine.

## 2. Look at what the neighbors do

Search the slim index as in `aso.md` Step 3 for the same job, then pick three storefronts that look different from one another. Download their images 1–3 and look at them. Take one layout idea from each, and note what they all have in common: that is what the first image has to break to be noticed in a row of search results. The live keyword check is not needed here; it spends the user's trial quota.

## 3. Decide what the five say

- **Image 1**: the result the user came for, or the pain that goes away. It is judged alone, and often it is the only one seen.
- **Images 2–3**: how that happens and what only this app does. Search shows up to three portrait images, so 1–3 must work as one thought.
- **Images 4–5**: the next two reasons to install, each a different screen. The last one can be a fact the code proves, such as "no account".

One idea per image. Headlines are 2–6 words, or 4–12 Chinese characters, in the app's language and the words its users say. Break lines by meaning. Name the outcome, not the screen ("Know what to load", not "Plate calculator"). Leave out prices, other platforms, ratings, download counts, awards, "#1", and any feature you cannot point to in the code.

**The visual idea.** Write one sentence for what ties the set together, taken from the app's own subject (its objects, its chart, its colors) so that it would make no sense for another app. Then fix two or three flat colors, one display face with character, and one plain face.

**Five compositions, not one template.** Put them side by side in words before building:

- at most two show a whole phone, and never in the same position;
- at least two enlarge one real piece of the UI until it fills the width, without a phone;
- the headline is not always on top, and its size changes with its weight in the story;
- one image flips the ground color, and no two neighbors share a ground;
- an object may run across the seam between two neighbors if each half still makes sense alone. A cut-off chart, card or line of text does not: it looks like a mistake.

What marks a set as a template: gradient or glowing-blob backgrounds, tilted phones, a centered headline over a centered phone five times, pill badges, rows of icons with captions, emoji, decoration that says nothing about the app.

## 4. Build and look

One HTML file per image in `app-store-screenshots/slides/`, `body` exactly 1290×2796 with `overflow: hidden`, captures and font files copied beside it. Use the app's own bundled fonts or open-licence ones; for Chinese, a font that has every glyph.

- Headline at least 150 px, usually 180–300. A supporting line only if it adds something, at least 60 px. Nothing you write goes below that.
- The part of the UI that proves the headline must be readable: crop and scale until its key text is at least 45 px tall on the canvas, and stay within the capture's real pixels (about 1.6× at most before it blurs).
- Crop on purpose: keep a card whole or cut well inside it. No half-cut line of text, no sliver of the next card, no background showing in a rounded corner.
- Keep text 90 px from the edges. A phone frame is a plain dark rounded border; no invented hardware.

```bash
cd app-store-screenshots
python3 <skill-dir>/scripts/render-aso.py slides/01-*.html -o 1290x2796                       # turn 1
python3 <skill-dir>/scripts/render-aso.py slides/*.html -o 1290x2796 --strip preview.png      # turn 2, all five
python3 <skill-dir>/scripts/render-aso.py 1290x2796/0*.png -o 1206x2622 --size 1206x2622      # turn 2, second size
```

Open the PNG at full size, then a copy shrunk to 200 px wide, which is about what search shows. Cover the headline: can you still tell what the app is for? Is anything clipped, blurred, empty, colliding, or breaking a word badly? Would you stop at it? Fix and render again until yes; expect two or three passes, and rebuild the composition when nudging does not help.

## 5. Turn 1: show the first image and stop

Reply in the user's language, about 20 lines:

1. The path of image 1, and one line on why it looks the way it does.
2. The visual idea, and a table of the five: number, headline, which real screen it shows, composition in a few words.
3. The three storefronts you looked at, linked (`https://apps.apple.com/us/app/id<id>`), with what you took from each. Revenue figures are estimates; say so if you quote one.
4. Where the screens came from, and any screen that is missing or weak.

Ask whether to go on in this direction or change the headline, the color or the plan. Then wait: do not build images 2–5 in this turn.

## 6. Turn 2: the full set

Apply what they said. If they reject the direction, redo image 1 and ask again. Otherwise build the other four, then look at `preview.png`: do any two share a layout, does it read as one set, is any image weaker than the first? Rebuild the weakest one before you deliver.

Check sizes against Apple's page, since they change:

```bash
curl -sL https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications/ | python3 -c 'import re,sys,html; t=re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>"," ",sys.stdin.read()))); i=t.find("Required device sizes"); print(t[i:i+3200])'
```

If the required iPhone size is not one of the two you rendered, render that one as well. If the page cannot be read, say the sizes were not confirmed today. If the app also runs on iPad (`TARGETED_DEVICE_FAMILY` has 2, `supportsTablet: true`), say that iPad images are required and are not in this set.

Reply with the folder to upload for each display size, `preview.png`, one line per image (headline and the screen behind it), what Apple's page says today, and what the user should check, such as web renders to replace. The script has already checked pixels, 24-bit RGB and no alpha; report that, and do not claim App Review will accept them.
