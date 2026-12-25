# `/brand-style` — rebuild the app's look in Apple's or another top design system's style

The user has a working app that looks generated, and wants it to look as if a top mobile design team had made it, with every feature still there. The only test is the screen itself: someone who sees before and after for one second should prefer the after. This command changes the visual layer. Features, information structure and what the copy says stay as they are.

Apple is the default. **Pinned mobile design systems** (read the matching spec now, in full):

| Requested style | Spec file |
|---|---|
| **Apple / iOS** (default) | [../references/apple-ios.md](../references/apple-ios.md) |
| **Google / Material 3 / Material 3 Expressive** | [../references/material-3.md](../references/material-3.md) |
| **Uber / Uber Base** | [../references/uber-base.md](../references/uber-base.md) |
| **Wise / Wise Design** | [../references/wise-design.md](../references/wise-design.md) |

Commit fully to the chosen system's navigation bar, surfaces, primary action, type weight and color discipline — never mix Apple's floating glass tab bar into Material 3, Uber Base or Wise. [../references/craft-floor.md](../references/craft-floor.md) and the one matching section of [../references/mobile-stacks.md](../references/mobile-stacks.md) come in at step 4. Skip the style picker in `design.md`: the user has already chosen.

**Another brand named** (Linear, Craft, Notion, Aesop, Spotify, Airbnb … from the 300+ library): find its slug and fetch its spec (`--lang en` for an English user):

```bash
python3 <skill-dir>/scripts/stringers.py brands search "linear"
python3 <skill-dir>/scripts/stringers.py brands get <slug> -o /tmp/stringers-brand.md
python3 <skill-dir>/scripts/stringers.py brands ref <slug> -o /tmp/stringers-brand.jpg   # 4 example phone screens; Read it
```

Take color, type, density, shape and signature parts from that file, and screen patterns, platform behavior and tap sizes from `apple-ios.md` §2 and §5. Borrow none of the example product's content. If the brand is not listed, say so and offer the nearest one. The library's `apple` card describes one particular app, so always use the pinned specs above when they match.

## 1. Read the project

Open every screen, navigation, theme file, shared components and `package.json` (or Xcode project). Write down for yourself:

- **Feature inventory:** per screen, each thing shown and each thing that can be tapped, typed, toggled, deleted or opened, including empty, error and editing states. This list is the contract; step 5 checks against it.
- **Stack:** framework, navigation library, and which of glass, blur, symbols, safe area and svg packages are installed. Build with those. A new package is a question for the user, not a default.
- **What makes it look generated**, with `file:line` from numbered output (Read, `grep -n`): cite lines, not the genre.

## 2. Decide

For each screen choose one archetype from the chosen spec's §2 (or `apple-ios.md` §2 for library brands) and name the single largest thing on it. Then settle once for the whole app: accent/tint, light and dark backgrounds, and where the primary action sits.

Check the set side by side before reporting. If two screens share a skeleton, or swapping the app's name would make the plan fit another app, go back to what this product shows that others do not (photos, amounts, days) and give that the space.

## 3. First reply: the plan, then stop

In the user's language, short enough to read on a phone, without design jargon:

1. **One sentence** on what it will look like.
2. **What gives it away today:** 3–5 points, each with `file:line`.
3. **Screen by screen:** a table with screen, what it becomes, and the biggest visible change. Include sheets and dialogs.
4. **App-wide:** accent/tint with hex and why, background, tab bar, primary action, icons, dark mode.
5. **What stays:** features, order of information, wording. If something moves (a button into the toolbar), name it here.
6. **Files:** new, changed, deleted; packages to add, or "none".

End by asking whether to go ahead, and for all screens or some. Then wait: no file is edited, created or deleted in this turn, even when the request says "redo".

## 4. Build, once they agree

Read `craft-floor.md` and the stack section now. Where they differ from the chosen spec, the spec wins, except for hard bans.

Work in this order so screens cannot drift apart:

1. **Tokens:** one theme file with light/dark colors, type styles, radii and spacing. Screens use no other hex or font size; replace old theme files.
2. **Shared parts:** write the chosen system's primitives once — screen container, navigation/tab bar, primary action, list group/row, switch (with `accessibilityRole="switch"` and `aria-checked` on web), segmented control/chips, sheet, `Icon` (plus `Glass` only for Apple); none takes the name of a JavaScript or framework global (`Symbol`, `Map`, `Text`). The screen container owns safe areas, scrolled status-bar guard and bottom padding.
3. **Screens**, one archetype each. Rewrite the layout rather than recoloring it: same data and handlers, new structure.
4. **Sheets, editing and empty states**, in the same parts.

Rules that decide whether it looks right:

- **Fill the first screen with the product.** The largest element and real content both start above the fold.
- **Remove before adding.** Delete duplicate titles, helper sentences, borders, dividers next to gaps, redundant icons, and field prefixes (`备注:`). Data and controls are never decoration.
- **Never invent** numbers, photos, badges or features. Figures derived from on-screen data are fine.
- **Screen titles and tab names stay** word for word; so do button names, as text or `accessibilityLabel`.
- **Format for people:** `12月25日 周五`, not `2026-12-25`; `¥2,875.60` with separators.
- **Everything still works:** every handler stays connected, tap targets ≥ 44 pt, icon-only buttons have an `accessibilityLabel`, visible actions never hide behind gestures alone.
- **No brand assets:** no logo, brand name, product image or copied screen, and no affiliation claim with Apple, Google, Uber, Wise or any brand.

## 5. Check, then report

- Run type check and build. Fix what you broke; list pre-existing errors. Passing both does not prove that the app opens.
- If a simulator or browser is available, capture every screen in light and dark, scrolled and unscrolled, **open the images**, and fix what you see: blank screen, text under tab/status bar, floating button covering a value, clipped labels, awkward title wrap, cut-off sheet, or empty look. If none is available, say it was not seen rendered.
- Walk the feature inventory line by line in the new code. Remove leftover emoji icons, old hex values and unused old components.
- Go through the chosen spec's §7 (or `apple-ios.md` §7) and remove every tell that applies.

Report in the user's language: one line per screen on what changed; features checked and any that moved; what was not verified (real device, real glass, large text sizes); and what only the user can do. Offer a next step only if relevant (e.g. `/paywall`).

**A partial yes** covers those screens plus needed shared parts; the rest must stay working and unbroken — say which screens keep the old look.

**They dislike the result:** ask which screen and what about it, change that theme or archetype choice, and leave the rest alone.
