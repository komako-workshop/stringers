# Google Material 3 Expressive (`/brand-style`, Material 3)

How to make an existing phone app read as if Google's Android team built it in **Material 3 Expressive** (m3.material.io, 2025–2026): warm tonal surfaces, Dynamic Color roles derived from the product's own seed hue, expressive rounded geometry, segmented card lists, pill active indicators, and a tactile Floating Action Button.

Do not mimic Material 2 (heavy drop shadows, bright purple app bars, sharp 4dp cards) and do not mimic Apple iOS (no floating frosted glass tab bar, no `#F2F2F7` cool grey with hairline-divided white groups).

## 1. What makes it read as Material 3 Expressive

1. **Tonal surface elevation, never drop shadows.** Hierarchy comes from tinted neutral surface steps (`surface` → `surfaceContainerLow` → `surfaceContainer` → `surfaceContainerHigh`), subtly warmed or cooled by the app's seed hue. Cards and bars lift by tone, not shadow or borders.
2. **Expressive shape contrast.** Generous 24–28 dp outer containers paired with pill buttons (`999`), squircle FABs (`16–20 dp`), and **segmented list items** where the first and last row take `20–24 dp` outer corners while inner rows use tight `4–6 dp` corners separated by `2–3 dp` background gaps instead of hairlines.
3. **One seed hue, harmonious container roles.** Derive `primary` (high-emphasis fills), `primaryContainer` (soft tinted hero or FAB surface with deep `onPrimaryContainer` ink), and `secondaryContainer` (pill indicators and chips) from the product's own hue. Never mix unrelated neon colors.
4. **Docked tonal Navigation Bar with pill active indicator.** A grounded bottom bar (`surfaceContainer`, 72–80 dp tall) where the active tab wears a `64×32 dp` `secondaryContainer` pill behind a filled icon, and inactive tabs use outline icons. Never a floating iOS glass capsule.
5. **Bold editorial scale.** Oversized expressive display figures (`44–56 pt` bold) and crisp `28–32 pt` top headlines paired with calm `16 pt` body copy and `12–14 pt` medium labels.

## 2. Pick the archetype for each screen

Match each screen to its Material 3 Expressive pattern so sibling tabs never collapse into the same layout:

| The screen's job | Build it as | What carries it |
|---|---|---|
| Overview of a number (balance, streak, usage) | **Tonal Summary** | A soft `primaryContainer` or `surfaceContainerHigh` hero block (`28 dp` radius) holding the `48–56 pt` bold figure and two tonal sub-metrics, followed by a quick-action connected pill strip and the first day's segmented list above the fold. |
| Things that happened, newest first | **Segmented Log** | One date label (`今天`, `昨天`, `12月20日`) in `onSurfaceVariant` above a **segmented list**: light rows sit on `surfaceContainerLowest` (`#FFFFFF`), **dark rows sit on `surfaceContainer` (lighter than `surface` canvas so segments stay legible)**, separated by a `2 dp` gap (no hairlines), outer corners `20 dp`, inner corners `4 dp`. Leading `40 dp` tonal circle icon, title + note, trailing tabular amount. |
| Trends and shares | **Metric Cards** | Soft tonal cards (`24–28 dp` radius) with a thick `16–20 dp` segmented capsule bar (with `3 dp` gaps between segments, M3 Expressive style) or wide rounded bars (`10–12 dp` top radius), paired with tonal category rows. |
| Places, media, products with photos | **Hero Carousel** | One large `28 dp` rounded feature photo with clean bottom gradient scrim and bold white headline + tonal countdown pill; below it, a **Material Multi-browse horizontal carousel** (one wide card + peeking next card, `24 dp` radius) instead of plain thumbnail rows. |
| One item in depth | **Collapsing Detail** | Full-bleed hero image (`300–360 dp`) with a `40 dp` tonal circle back button (`surfaceContainerLowest` at 88% opacity, no glass blur), rounded `28 dp` sheet-like content rise overlapping the photo's bottom edge, then segmented day sections. |
| A plan or schedule | **Timeline Cards** | Day headers in `primary` / `onSurfaceVariant` bold; each item is a segmented row with a tonal time badge (`secondaryContainer` pill) leading, title + place beside it, and a Material rounded checkbox (`6 dp` radius, `primary` fill when checked). |
| Things to tick off | **Expressive Checklist** | Prominent `0/19` headline with a thick `10 dp` rounded linear progress indicator (`primary` track + `surfaceContainerHighest` remainder) with subtle stop-dot at the end; segmented checkable rows grouped by category. |
| Preferences, account | **Tonal Settings** | Grouped segmented rows (`20 dp` outer / `4 dp` inner corners, `2 dp` gaps) with Material 3 pill switches (`52×32 dp` track with an oversized `24 dp` white thumb when ON and `16 dp` grey thumb when OFF) and `24 dp` icon badges in `secondaryContainer`. |
| Enter something | **Modal Bottom Sheet** | `28 dp` top corners, `32×4 dp` centered drag handle, `surfaceContainerLow` fill. Large hero numeric input in a `20 dp` `surfaceContainerHighest` box, pill filter chips for categories (with checkmark on selected chip), and a full-width `52 dp` pill `primary` CTA at the bottom. |

## 3. Type

Clean sans-serif (system default / Roboto / Inter / PingFang SC; do not force decorative serif). Express hierarchy through bold display/headline contrasts:

| Role | Size / line | Weight | Use |
|---|---|---|---|
| Display Large | 48–56 / 56–64 | Bold (700) | Hero balance, primary count, tabular figures |
| Headline Large | 30–32 / 38 | Bold (700) | Top-level screen title (left-aligned, generous top margin) |
| Title Large | 20–22 / 28 | Bold (700) | Section titles, photo headlines |
| Title Medium | 16 / 22 | Semibold (600) | Row primary title, card heading |
| Body Medium | 14–15 / 20 | Regular (400) | Notes, metadata, secondary descriptions |
| Label Large | 14 / 20 | Semibold (600) | Buttons, filter chips, segmented tabs |
| Label Medium | 12 / 16 | Semibold (600) | Bottom Navigation Bar labels, section overlines |

Chinese keeps letter spacing `0`; Latin and numbers ≥ 28 pt take `-0.4`. Use `fontVariant: ['tabular-nums']` on amounts, counts, and times.

## 4. Color, shape, spacing

Derive the tonal palette from the product's own seed hue (e.g. Indigo/Violet for finance `#4F46E5`, Ocean Blue for travel `#0E639C`, Botanical Green for growth `#146C2E`). Never drop raw `#000000` text on `#F2F2F7` grey — use tinted neutrals:

### Example Seed A — Indigo / Finance (`#4F46E5` family)

| Role | Light | Dark |
|---|---|---|
| `surface` (screen canvas) | `#FBF8FF` | `#121318` |
| `surfaceContainerLowest` (light segmented row) | `#FFFFFF` | `#0D0E13` |
| `surfaceContainerLow` (sheets, secondary cards) | `#F4F2FA` | `#1A1B22` |
| `surfaceContainer` (nav bar, **dark segmented row**) | `#EEECF6` | `#20222B` |
| `surfaceContainerHigh` (input box, pressed row) | `#E8E6F0` | `#2A2C36` |
| `primary` (main CTA, active bar, checked state) | `#4C57C8` | `#BEC2FF` |
| `onPrimary` | `#FFFFFF` | `#1A237E` |
| `primaryContainer` (FAB, hero summary container) | `#E0E0FF` | `#333EB0` |
| `onPrimaryContainer` | `#08116B` | `#E0E0FF` |
| `secondaryContainer` (nav active pill, selected chip) | `#DFE0F9` | `#40435E` |
| `onSecondaryContainer` | `#181A33` | `#DFE0F9` |
| `onSurface` (primary text) | `#1B1B21` | `#E4E1EB` |
| `onSurfaceVariant` (secondary text, inactive icon) | `#46464F` | `#C7C5D0` |
| `outlineVariant` (subtle divider/chip border only) | `#C7C5D0` | `#46464F` |

### Example Seed B — Ocean Blue / Travel (`#0E6BA8` family)

| Role | Light | Dark |
|---|---|---|
| `surface` | `#F7FAFE` | `#101418` |
| `surfaceContainerLowest` | `#FFFFFF` | `#0B0F13` |
| `surfaceContainerLow` | `#F1F5FA` | `#181C21` |
| `surfaceContainer` (nav bar, **dark segmented row**) | `#EBF0F6` | `#1E242B` |
| `surfaceContainerHigh` | `#E5EAF1` | `#282E36` |
| `primary` | `#0E639C` | `#94CCFF` |
| `onPrimary` | `#FFFFFF` | `#003355` |
| `primaryContainer` | `#CEE5FF` | `#004A78` |
| `onPrimaryContainer` | `#001D33` | `#CEE5FF` |
| `secondaryContainer` | `#D4E4F5` | `#35495C` |
| `onSecondaryContainer` | `#0F2438` | `#D4E4F5` |
| `onSurface` | `#181C20` | `#E1E2E8` |
| `onSurfaceVariant` | `#42474E` | `#C2C7CF` |
| `outlineVariant` | `#C2C7CF` | `#42474E` |

Semantic accents: positive/income `#146C2E` (dark `#80DA88`), destructive/error `#BA1A1A` (dark `#FFB4AB`).

- **Shape:** Hero containers & sheets `28`, cards `20–24`, FAB `16–20`, segmented list inner corners `4–6`, pills/chips/buttons `999`. No heavy shadows anywhere (FAB may use one soft elevation shadow `0 4 12 rgba(0,0,0,0.14)`).
- **Spacing:** Screen horizontal padding `16`, section gap `24`, segmented row gap `2–3`, row min height `56` (1-line) or `68` (2-line), generous scroll bottom padding (`120` on FAB screens so content never hides behind the FAB or Navigation Bar).

## 5. Parts

- **Top App Bar.** Clean `surface` background (same as canvas, no hard bottom border); `30–32 pt` bold title (`Headline Large`), optional `40 dp` tonal circle action button on trailing edge. Keep a solid `surface` / `surfaceContainer` status-bar backdrop at the top when scrolling so scrolled rows never slice directly through the status bar.
- **Navigation Bar.** Grounded docked bar (`surfaceContainer`, height `68–76 dp` + bottom safe area). Each tab has a `64×32 dp` pill indicator (`secondaryContainer` when selected, transparent otherwise), `22–24 dp` icon (filled when active, outline when inactive), and `12 pt` semibold label underneath.
- **Primary Action (Extended FAB / FAB).** On action-heavy tabs (like logging an expense or adding a packing item), use an **Extended FAB** (`height 56`, `radius 16`, `primaryContainer` fill + `onPrimaryContainer` icon & bold label, soft elevation) pinned bottom-right `16 dp` above the Navigation Bar — **or** on a detail screen without tabs, a `52 dp` full-width pill (`primary` fill) pinned cleanly in a bottom container with safe area inset. Always add `120 dp` bottom scroll padding so the last rows can scroll clear of the FAB.
- **Filter Chips & Segmented Buttons.** `36–40 dp` tall pills (`999` radius). Selected chip gets `secondaryContainer` fill + leading checkmark icon + no border; unselected chip gets `surface` fill + `1 px` `outlineVariant` border. In a Connected Button Group, the active segment morphs into a full pill (`999`) while siblings keep softer `10–12 dp` corners.
- **Switches.** M3 Expressive pill track (`52×32`, `primary` ON / `surfaceContainerHighest` + `outline` border OFF) with clear thumb size contrast (`24 dp` `onPrimary` thumb ON / `16 dp` `outline` thumb OFF).
- **Charts.** Thick `18–20 dp` segmented horizontal bar with `3 dp` gaps between colored segments (rounded `6 dp` each), or vertical bars with `10 dp` top radius (`primary` active bar, `primaryContainer` other bars) and dashed budget reference line. When showing > 3 categories, use distinct, well-separated M3 harmonized hues (e.g. primary, teal, amber, coral, sage, slate) rather than 6 nearly identical shades of purple/blue.

## 6. Cross-stack engineering notes

- **Expo / React Native (SDK 54–58).** Build every tonal surface, segmented list wrapper (`SegmentedGroup` / `SegmentedRow` taking `isFirst` and `isLast`), `MaterialNavBar`, `MaterialFab`, and `MaterialSwitch` once in shared components. Never name an icon wrapper `Symbol` (shadows JS global `Symbol` and crashes React Compiler to a white screen — call it `Icon`).
- **Accessible custom switch on web.** When building `MaterialSwitch` with `Pressable`, always set `accessibilityRole="switch"`, `accessibilityState={{ checked: value }}`, and on web `aria-checked={value}` so screen readers and automated checks read the toggle state reliably.
- **Safe areas & chrome.** Always apply `useSafeAreaInsets()` to the top header and the docked Navigation Bar bottom padding. Never rely on `expo-router/native-tabs` or iOS `TabView` chrome for Material 3 — draw a crisp shared `MaterialNavBar` instead.
- **Dark mode.** Every color token must read from `useColorScheme()` via one centralized `tokens.ts`. Remember that in dark mode, segmented list rows use `surfaceContainer` (slightly lighter than `surface`), never `surfaceContainerLowest`.

## 7. Tells that it is an imitation

- Floating translucent glass iOS tab bar or blurred glass toolbar circles.
- Flat `#F2F2F7` cool iOS grey canvas with `#FFFFFF` cards and hairline dividers on every row.
- Heavy Material 2 drop shadows or a solid dark-purple header banner at the top of the screen.
- Dark mode segmented rows darker than the canvas (invisible cards).
- White text on `primaryContainer` (pastel container fills ALWAYS take deep `onPrimaryContainer` ink).
- Emoji used as icons, or an unstyled default web `<input type="checkbox">` switch.
