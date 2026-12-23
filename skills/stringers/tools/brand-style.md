# `/brand-style` — rebuild the app's look in Apple's system style (or another brand's)

The user has a working app that looks generated, and wants it to look as if Apple had made it, with every feature still there. The only test is the screen itself: someone who sees before and after for one second should prefer the after. This command changes the visual layer. Features, information structure and what the copy says stay as they are.

Apple is the default. Its spec is [../references/apple-ios.md](../references/apple-ios.md): read it now, in full. [../references/craft-floor.md](../references/craft-floor.md) and the one matching section of [../references/mobile-stacks.md](../references/mobile-stacks.md) come in at step 4. For this command, skip the style picker in `design.md`: the user has already chosen.

**Another brand named** (Linear, Craft, Notion …): find its slug in the list at `https://stringers.io/brands/index.md`, then

```bash
curl -fsS https://stringers.io/brands/md/<slug>.md -o /tmp/stringers-brand.md
curl -fsS https://stringers.io/brands/refs-zh/<slug>.jpg -o /tmp/stringers-brand.jpg   # 4 example phone screens; Read it
```

Take color, type, density, shape and signature parts from that file, and the screen patterns, platform behavior and tap sizes from `apple-ios.md` §2 and §5. The examples there show another product: borrow none of its content. If the brand is not in the list, say so and offer the nearest one that is. The library also has an `apple` card; it describes one particular app, so use `apple-ios.md` instead.

## 1. Read the project

Open every screen, the navigation, the theme file, shared components and `package.json` (or the Xcode project). Write down for yourself:

- **Feature inventory:** per screen, each thing shown and each thing that can be tapped, typed, toggled, deleted or opened, including empty, error and editing states. This list is the contract; step 5 checks against it.
- **Stack:** framework, navigation library, and which of glass, blur, symbols, safe area and svg packages are already installed. Build with those. A new package is a question for the user, not a default.
- **What makes it look generated**, with `file:line` taken from numbered output (Read, `grep -n`): cite the lines, do not describe the genre.

## 2. Decide

For each screen choose one archetype from `apple-ios.md` §2 and name what will be the single largest thing on it. Then settle, once for the whole app: the tint (from the product's own color), the background, light and dark, and where the primary action sits.

Check the set side by side before you report. If two screens share a skeleton, or if swapping the app's name would make the plan fit any other app, the plan is too generic: go back to what this product shows that others do not (its photos, its amounts, its days) and give that the space.

## 3. First reply: the plan, then stop

In the user's language, short enough to read on a phone, without design jargon:

1. **One sentence** on what it will look like.
2. **What gives it away today:** 3–5 points, each with `file:line`.
3. **Screen by screen:** a table with the screen, what it becomes, and the biggest visible change. Include sheets and dialogs.
4. **App-wide:** tint with its hex and why, background, tab bar, primary action, icons, dark mode.
5. **What stays:** features, order of information, wording. If something has to move (a button into the toolbar), name it here.
6. **Files:** new, changed, deleted; packages to add, or "none".

End by asking whether to go ahead, and for all screens or some. Then wait: no file is edited, created or deleted in this turn, even when the request says "redo".

## 4. Build, once they agree

Read `craft-floor.md` and the stack section now. Where they differ from the brand's spec, the spec wins, except for hard bans.

Work in this order, so the screens cannot drift apart:

1. **Tokens:** one theme file with colors for light and dark, type styles, radii and spacing. Screens use no other hex or font size. An old theme file is replaced, not kept beside the new one.
2. **Shared parts:** `Glass`, toolbar button, tab bar, large-title screen container, `Group` and `Row`, segmented control, sheet, `Icon`. Each is written once, and none takes the name of a JavaScript or framework global (`Symbol`, `Map`, `Text`). The screen container owns the safe areas, the collapsing title and the bottom padding.
3. **Screens**, one archetype each. Rewrite the layout rather than recoloring it: same data and handlers, new structure. If a screen still has its old boxes in new colors, it is not done.
4. **Sheets, editing and empty states**, in the same parts.

Rules that decide whether it looks right:

- **Fill the first screen with the product.** The largest element and the start of real content are both visible without scrolling. Large empty areas are not restraint.
- **Remove before adding.** Delete duplicate titles, helper sentences, borders, dividers next to gaps, icons that repeat the text beside them, and field names in front of text that reads without them (`备注:`). Data and controls are never "decoration".
- **Never invent** numbers, photos, badges or features to fill a layout. Figures derived from data already on screen are fine.
- **Screen titles and tab names stay** word for word; so do button names, as text or as the `accessibilityLabel`.
- **Format for people:** `12月25日 周五`, not `2026-12-25`; `¥2,875.60` with separators. Same value, readable form.
- **Everything still works:** every handler stays connected, tap targets are at least 44 pt, icon-only buttons have an `accessibilityLabel`, and an action that was visible does not become hidden behind a gesture alone.
- **No brand assets:** no logo, brand name, product image or copied screen, and no comment or label that calls the app Apple's.

## 5. Check, then report

- Run the project's type check and build. Fix what you broke; list errors that were there before. Passing both does not prove that the app opens.
- If a simulator or browser is available, capture every screen in light and dark, scrolled and unscrolled, **open the images**, and fix what you see: a blank screen, text under the tab bar or status bar, a floating button on top of a value, clipped labels, a title that wraps badly, a sheet cut off at the bottom, a screen that looks empty. If none is available, say the result has not been seen rendered.
- Walk the feature inventory line by line and find each item in the new code. Search for leftovers: emoji used as icons, old hex values, unused old components.
- Go through `apple-ios.md` §7 and remove every tell that applies.

Report in the user's language: what changed, one line per screen; the features you checked and where any of them moved; what was not verified (real device, real glass, large text sizes); and what only the user can do. Offer the next step only if there is one, such as `/paywall` when the app has a paywall that this pass restyled but did not rethink.

**A partial yes** covers those screens plus the shared parts they need. The rest must keep working and must not look broken next to them: say which screens still have the old look.

**They dislike the result:** ask which screen and what about it, change that decision in the theme or the archetype, and leave the rest alone.
