# `/icon` — design an App icon the user would be proud of on the home screen

The user has an App whose icon was generated in a hurry or is still the framework placeholder, and it looks like a toy next to real Apps. They want to see a few genuinely different directions, pick one with their eyes, and get it installed in the project. They are usually not a designer and usually have no image model, so you draw in SVG.

Two turns. The first ends with a local page showing four directions, and nothing in the App changed. The second refines the chosen one, exports it and puts it in place.

Read [../references/app-icon.md](../references/app-icon.md) before drawing: ideas, proportions, light, color, and how to judge the result. The quality of this command is decided there. `<skill-dir>` is the directory that holds `SKILL.md`.

## 1. Understand the App (a few minutes, silently)

Read the README, store metadata if any, the main screens and the theme file. Then settle for yourself:

- what the user of this App does, with which physical things, and the moment it pays off;
- the brand color and mood the interface already has (exact hex, from the code);
- the project type and where its icon lives: Xcode `*.xcassets/AppIcon.appiconset`, or Expo `app.json` → `icon`, `ios.icon`, `android.adaptiveIcon`. Open the current icon image if there is one: what is wrong with it is your brief.

No project, only an idea? Work from what they describe and skip the installing part.

Then fetch the icons it will sit among, and look at the picture:

```bash
python3 <skill-dir>/scripts/icon-kit.py neighbors --search "cat food scanner" -o design/icon/neighbors   # what a user would type in the App Store; writes neighbors.png
python3 <skill-dir>/scripts/icon-kit.py neighbors "Food & Drink" -o design/icon/neighbors                # fallback: top earners of a category
```

Note which colors and symbols are already everywhere, so yours are not. These icons are other companies' work: comparison only, never a source of shapes. If the download fails, carry on without them and say so.

## 2. Draw four directions

Write four one-sentence ideas first, one from each route in the reference (the thing itself, the moment, a character, pure form), and cut any idea a competitor could use unchanged. Swap a route that does not suit the App for a second idea from another one. Vary the background color and the treatment too, so the page is a real choice: at least one light background, at least one in the brand color, and not four centered objects.

Draw each as `design/icon/1.svg` … `4.svg`: `viewBox="0 0 1024 1024"`, first group `<g id="background">`, then 1–3 named groups. Write `design/icon/board.json`; `lang` is the language the user writes in:

```json
{"app": "Tidepool", "lang": "zh",
 "options": [{"svg": "1.svg", "name": "半露的贝壳", "idea": "潮水退到一半，贝壳刚露出来，正好是该出门的时候。"}]}
```

```bash
python3 <skill-dir>/scripts/icon-kit.py board design/icon      # checks the files, writes index.html (for the user) and sheet.png (for you)
```

**Open `sheet.png` and judge it** with the last section of the reference: large, then real 60 / 40 / 29 px renders enlarged, the dark version, no color, blurred, and a strip where they stand between the real icons. The first drawing is almost never good enough; expect to redraw at least two of the four, and to run `board` two to four times. An icon that is unclear at 60 px does not go on the page. Stop when you would put any of the four in the App Store yourself.

If the environment already has an image model the user has set up, you may offer it afterwards as an extra ("I can also render direction 2 with it"). Never make the page depend on it, and never ask for a key.

## 3. Hand over the page and stop

Reply in the user's language, short, in this order:

1. The full path of `design/icon/index.html`, first line, with the command that opens it (`open …` on a Mac).
2. The four directions: number, name, one sentence each on the idea.
3. Your recommendation and the one reason for it. Mention its honest weakness. No list of flaws for the other three.
4. The question: which number? Say that mixing is fine ("the shape of 2 in the color of 1") and that "none, because …" is a useful answer too.

Then wait. The App's own files, including the current icon, are untouched in this turn, even if the request says "replace" or "redo": the choice is theirs. Do not describe gradients, filters or file formats. The whole reply fits on one phone screen.

## 4. After they pick

Refine before exporting. Copy the choice to `design/icon/final/icon.svg`, apply what they asked for, then improve it as a single piece: recheck proportions and gaps, the curves at full size, the edge where shadow meets background. Draw `final/icon-dark.svg` with the same shapes and a deep background. Put both in a `design/icon/final/board.json` (one option: `"svg": "icon.svg", "dark": "icon-dark.svg"`), run `board design/icon/final`, look at the sheet, fix, repeat until the only remaining changes are matters of taste.

Export into the place found in step 1. Old files are copied to `design/icon/final/previous/` first:

```bash
python3 <skill-dir>/scripts/icon-kit.py export design/icon/final/icon.svg --dark design/icon/final/icon-dark.svg --xcode <App>/Assets.xcassets/AppIcon.appiconset
python3 <skill-dir>/scripts/icon-kit.py export design/icon/final/icon.svg --dark design/icon/final/icon-dark.svg --expo assets/icon
```

- **Xcode**: writes light, dark and tinted 1024 PNGs plus `Contents.json`. Check that the target's App Icon name is the set you wrote to, and delete size-specific PNGs in that set only if `Contents.json` no longer names them and they are in `previous/`.
- **Expo**: point `app.json` at the new files and change nothing else there: `icon`; `ios.icon` with `light`, `dark`, `tinted`; `android.adaptiveIcon` with `foregroundImage`, `backgroundImage`. With an `app.config.js` / `.ts`, edit that instead.
- **Flutter, bare React Native, others**: run the export for the matching iOS folder, hand over the 1024 PNG, and name the project's own icon tool for the rest.

Open the exported 1024 PNG once: full square, nothing cut off, no transparent corner.

Reply in at most ten short lines: the path of the finished 1024 PNG first, what you changed on the drawing in one sentence, which project files changed, where the old icon and the editable source are. Then what is left to them: rebuild to see it (Expo Go keeps showing its own icon, a new native build is needed), and optionally assemble `design/icon/final/layers/` in Apple's Icon Composer for the layered glass look on iOS 26, which only works on a Mac. Say that you have not seen it on a device, and that you did not run a trademark search.

- **They want changes, not a pick** → change what they named, keep the numbers of the untouched directions, run `board` again, stop again.
- **"None of these"** → ask nothing; use their reason, draw four new ideas, and do not recycle a rejected one in another color.
- **Store screenshots or the rest of the listing** → a different job: [../references/aso.md](../references/aso.md).
