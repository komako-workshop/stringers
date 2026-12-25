# Wise Design System (`/brand-style`, Wise Design)

How to make an existing phone app read as if Wise's product design team built it with **Wise Design** (`wise.design`): bright, radically clear consumer utility anchored by signature **Bright Green (`#9FE870`)** + **Deep Forest Green (`#163300`)**, confident billboard-scale bold figures, clean white canvas with soft subtle borders, iconic circular action buttons, and fully-rounded pill CTAs.

Do not mimic Apple iOS (no floating frosted glass tab bar, no cool `#F2F2F7` Settings grey) and do not drench the entire screen in neon green (80%+ of the screen stays crisp white `#FFFFFF` in light mode or deep forest charcoal `#0E140C` in dark mode).

## 1. What makes it read as Wise Design

1. **Bright Green (`#9FE870`) + Deep Forest Green (`#163300`), never white text on bright green.** Every primary CTA pill and key positive highlight uses `#9FE870` paired with high-contrast `#163300` bold text (contrast > 11:1). Deep Forest Green `#163300` anchors active tabs, strong badges, and dark-accent cards.
2. **80% crisp white canvas, flat subtle-bordered containers.** Light mode uses pure `#FFFFFF` canvas with `#F2F5F7` / `#EDEFEC` soft neutral chips and `1 px` `rgba(14,15,12,0.10)` outlined `20–24 pt` cards — flat, airy, zero drop shadows, zero frosted glass.
3. **Confident bold typography.** Oversized `800` ExtraBold display figures (`44–56 pt`, tight tracking) and bold `28–32 pt` titles paired with confident **`600` Semibold** row titles (unlike iOS's Regular row titles) and crisp `#454745` metadata. Everything feels unmistakable and direct.
4. **Signature Circular Action Row & Pill CTAs.** Wise's most recognizable mobile pattern is a row of `48–52 pt` circular action buttons (first/primary circle in `#9FE870` with `#163300` glyph, siblings in `#EDEFEC` with `#0E0F0C` glyph, short bold label centered underneath) alongside `48–52 pt` full-pill (`999`) Bright Green primary buttons.
5. **Fresh, grounded dark mode.** Dark mode shifts to deep near-black charcoal-forest (`#0E140C` canvas, `#182116` cards, `#253322` subtle borders) so `#9FE870` Bright Green glows cleanly with `#163300` ink on CTAs and `#9FE870` active icons on the dark bar.

## 2. Pick the archetype for each screen

Give each screen a distinct Wise product layout:

| The screen's job | Build it as | What carries it |
|---|---|---|
| Overview of a number (balance, streak, usage) | **Account Hero** | Crisp `#FFFFFF` canvas. Giant `48–56 pt` ExtraBold tabular figure left-aligned directly on canvas (e.g. `¥2,875.60`), quiet inline income/expense summary pills (`#F2F5F7`), followed by Wise's signature **row of 4–5 circular action buttons** (`#9FE870` primary `+ 记一笔` circle + `#EDEFEC` quick-category circles with short labels below), then clean day-grouped activity rows. |
| Things that happened, newest first | **Activity Feed** | Date headers (`今天`, `昨天`, `12月20日`) in `13 pt` semibold `#454745` with a crisp `1 px` divider underneath, followed by airy rows directly on the white canvas (no heavy card wrapper around every row). Leading `44 pt` `#EDEFEC` circle with crisp `#163300` icon (or `#9FE870` tint circle for income!), `16 pt` **Semibold** title + `#454745` note, trailing `16 pt` Semibold tabular amount (income in `#163300` bold on soft `#E6F9D8` pill or `#1F6E00` text). |
| Trends and shares | **Clarity Card** | Crisp `24 pt` bordered cards (`1 px` `rgba(14,15,12,0.12)`) or one deep Forest Green `#163300` summary card with `#9FE870` progress bar and white/bright-green figures for dramatic contrast, followed by a clean `16 pt` stacked pill breakdown bar and airy category rows with right-aligned amounts and percentages. |
| Places, media, products with photos | **Bold Showcase** | Large `24–28 pt` rounded feature photo with clean bottom gradient, bold white title, and a signature `#9FE870` pill badge (`还有 3 天` in `#163300` bold text!); below it, crisp `20 pt` bordered horizontal cards or spacious photo rows with bold titles and clean `#EDEFEC` circular arrow indicators. |
| One item in depth | **Clean Detail** | Full-bleed hero photo (`300–350 pt`) with a `40 pt` crisp white circle back button (`#0E0F0C` arrow), bold `28 pt` ExtraBold title, a `20 pt` `#F2F5F7` date summary strip, clean day-grouped itinerary rows, and a pinned `#9FE870` `52 pt` full-pill CTA (`添加安排`, `#163300` bold text) at the bottom. |
| A plan or schedule | **Clear Itinerary** | Day headers in `#163300` bold; airy rows with `#EDEFEC` pill time badge (`14:00`), `16 pt` Semibold title, `#454745` place/note, and a crisp `24 pt` circular check button that fills `#9FE870` with `#163300` checkmark when done. |
| Things to tick off | **Progress Checklist** | Giant `0/19` ExtraBold counter + thick `10 pt` pill progress bar (`#9FE870` fill on visible `#EDEFEC` / dark `#263323` track) + right-aligned `#9FE870` pill `+ 添加` button; clean bordered `20 pt` category cards with generous checkable rows. |
| Preferences, account | **Wise Settings** | Crisp `#FFFFFF` canvas with bold `20 pt` section headings, clean `20 pt` bordered groups (`1 px` `rgba(14,15,12,0.10)`), `40 pt` `#EDEFEC` circular monochrome icons (in `#163300`), `16 pt` Semibold labels, `#EDEFEC` pill edit buttons, and Forest Green `#163300` (dark `#9FE870`) toggle switches. |
| Enter something | **Clean Sheet** | `28 pt` top corners, `#FFFFFF` (dark `#141C12`) surface, top `✕` circle button (`#EDEFEC`). Giant `48 pt` ExtraBold amount input inside a `16 pt` bordered box (`2 px` `#163300` focus border), `#EDEFEC` pill category chips arranged cleanly (avoid 1-orphan trailing row; selected fills `#163300` with `#9FE870` text!), and a full-width `#9FE870` `52 pt` pill submit button (`#163300` bold text) at the bottom. |

## 3. Type

Clean bold sans-serif (system default / Inter / PingFang SC). Wise's typographic signature is **heavy display impact + confident Semibold body**:

| Role | Size / line | Weight | Use |
|---|---|---|---|
| Display Hero | 44–56 / 50–62 | ExtraBold (800) | Balance, headline count, tabular numbers |
| Screen Title | 28–32 / 36 | ExtraBold (800) | Top screen title, tight tracking |
| Section Title | 20–22 / 26 | Bold (700) | Group headers, photo headlines |
| Body Semibold | 16 / 22 | Semibold (600) | List row titles, button labels, field values |
| Body Secondary | 14 / 20 | Regular / Medium (400–500) | Notes, subtitles, dates (`#454745`) |
| Label Small | 12–13 / 16 | Semibold (600) | Circular action labels, chips, date headers |
| Tab Label | 11 / 14 | Semibold (600) | Bottom tab bar |

Chinese keeps letter spacing `0`; Latin and numerals ≥ 28 pt take `-0.6`. Use `fontVariant: ['tabular-nums']` on all amounts, counts, and times.

## 4. Color, shape, spacing

| Role | Light | Dark |
|---|---|---|
| `canvas` (screen background) | `#FFFFFF` | `#0E140C` |
| `surfaceCard` (bordered cards, sheets) | `#FFFFFF` | `#172115` |
| `surfaceNeutral` (circular buttons, chips, pills, progress track) | `#EDEFEC` | `#243121` |
| `brandBright` (primary CTA fill, bright badge, progress) | `#9FE870` | `#9FE870` |
| `brandForest` (text on bright green, active tab light, dark hero card) | `#163300` | `#163300` |
| `brandForestSoft` (soft green highlight pill) | `#E6F9D8` | `#213818` |
| `inkPrimary` | `#0E0F0C` | `#F4F7F2` |
| `inkSecondary` | `#454745` | `#A9B5A5` |
| `inkTertiary` (chevrons, placeholders) | `#767A75` | `#6F7A6C` |
| `borderSubtle` (card outlines, hairlines) | `rgba(14,15,12,0.12)` | `rgba(255,255,255,0.12)` |
| `borderStrong` (focused input) | `#163300` | `#9FE870` |
| `positive` | `#1F6E00` | `#9FE870` |
| `negative` | `#A8200D` | `#FF7B6B` |

- **Shape:** Primary buttons, chips, badges, switches `999` (full pill); circular action buttons `999` (`48–52 pt`); cards `20–24`; photo heroes & sheets `24–28`; inputs `14–16`. Flat surfaces with `1 px` subtle borders — zero heavy shadows, zero blur.
- **Spacing:** Screen horizontal margin `16–20`, section gap `24–28`, airy row height `60–68`, bottom scroll padding `96`.

## 5. Parts

- **Header.** Crisp `#FFFFFF` (dark `#0E140C`) canvas, `28–32 pt` ExtraBold title left-aligned; optional `#EDEFEC` or `#9FE870` compact pill button trailing. Always keep an opaque top status-bar backdrop so scrolled content never cuts awkwardly under the status bar.
- **Tab Bar.** Grounded `#FFFFFF` (dark `#0E140C`) docked bar, `60 pt` + bottom safe area, `1 px` top `borderSubtle`. Active icon & label in `#163300` (dark `#9FE870`) with a subtle top pill or bold fill; inactive in `#6A6C6A` (dark `#859182`).
- **Primary Button.** `48–52 pt` full pill (`999`), `#9FE870` background, `#163300` `16 pt` Bold text. Always readable, never white-on-green.
- **Circular Action Strip.** 4–5 evenly spaced `48–52 pt` circles with `22 pt` crisp icons and `12–13 pt` Semibold label below (`marginTop: 6`). Primary circle (`+ 记一笔`) uses `#9FE870` + `#163300`; quick-category circles use `#EDEFEC` + `#163300` (dark `#243121` + `#9FE870`).
- **Switches.** `48×28` pill: `#163300` track + `#9FE870` or `#FFFFFF` thumb when ON (dark: `#9FE870` track + `#163300` thumb), `#D6DAD4` (dark `#2F3C2B`) when OFF.
- **Charts.** Deep Forest `#163300` hero summary card with `#9FE870` fill progress bar, OR white bordered card with `#163300` / `#9FE870` / `#3B7A1A` / `#7EA862` / `#C4D9B5` / `#6E786A` cohesive botanical-earth palette on bars and stacked shares.

## 6. Cross-stack engineering notes

- **Expo / React Native (SDK 54–58).** Centralize light and dark tokens in `src/theme/tokens.ts` using `useColorScheme()`. Build shared `WiseButton`, `WiseCircleAction`, `WiseCard`, `WiseTabBar`, `WiseSwitch`, `Icon` (never name any wrapper `Symbol` — shadows JS global `Symbol` and white-screens React Compiler; type `Icon`'s `color` prop strictly as `string` so `tsc --noEmit` stays 0 errors).
- **Accessible custom switch on web.** Build `WiseSwitch` with `Pressable` and always include `accessibilityRole="switch"`, `accessibilityState={{ checked: value }}`, and web `aria-checked={value}` so web renders the exact Forest/Bright Green toggle with full accessibility state.
- **Safe areas & no frosted glass.** Apply `useSafeAreaInsets()` on headers (including an opaque scrolled status-bar guard) and the docked bottom tab bar. Wise is flat, razor-crisp, tactile modern fintech — never wrap cards or bars in `BlurView` or `expo-glass-effect`.

## 7. Tells that it is an imitation

- White text on `#9FE870` Bright Green (unreadable — ALWAYS use `#163300` Deep Forest Green text on `#9FE870`!).
- Flooding the whole screen background with bright neon green instead of keeping 80%+ clean white (or deep dark charcoal-forest).
- Apple floating frosted glass tab bar or `#F2F2F7` cool grey Settings look.
- Rainbow pastel icon tiles on every row instead of Wise's cohesive `#EDEFEC` + `#163300` circles.
- Weak/thin Regular typography on headings, heavy drop shadows under cards, or scrolled content colliding with the status bar.
- Emoji used as icons.
