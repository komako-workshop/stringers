# Uber Base Design System (`/brand-style`, Uber Base)

How to make an existing phone app read as if Uber's mobile design team built it with **Base** (`base.uber.com`): stark monochrome contrast (pure white & pure black), crisp geometric corners (`12–16 pt`), bold utilitarian typography built for 1-second scanning in motion, solid black primary actions, and extreme color discipline.

Do not mimic Apple iOS (no floating glass tab bars, no `26 pt` soft white cards on cool `#F2F2F7` grey, no pastel rainbow category tiles) and do not mimic Material 3 (no pastel tonal containers or squircle FABs).

## 1. What makes it read as Uber Base

1. **Monochrome canvas, zero noise.** Pure white `#FFFFFF` background (dark: pure `#000000`), pure black `#000000` primary ink (dark: `#FFFFFF`), flat neutral `#F3F3F3` / `#EEEEEE` secondary tiles (dark: `#1F1F1F` / `#2B2B2B`), and crisp `1 px` `#E2E2E2` dividers (dark: `#333333`).
2. **Primary actions are solid black (dark: solid white).** The single boldest interactive affordance on screen is a high-contrast `#000000` fill with `#FFFFFF` semibold label (`height 52–56`, `radius 10–12` or pill `999`). Uber Signature Blue `#276EF1` is reserved strictly for a single interactive focus, link, or active indicator — never painted across every icon.
3. **Color is earned, not decorative.** Do not put bright rainbow icon tiles on every list row. In lists and quick-actions, icons are crisp `#000000` (dark `#FFFFFF`) glyphs inside neutral `#F3F3F3` (dark `#262626`) circles or rounded tiles. Semantic color appears ONLY where it encodes status or chart data (positive `#048848`, negative `#E11900`, accent `#276EF1`, distinct chart fills).
4. **“Go Big” geometric hierarchy.** Heavy, tight-tracked bold display titles (`32–36 pt`) and oversized tabular numbers (`44–56 pt` bold) sit directly on the pure white canvas with clean horizontal hairlines — no cards wrapping cards, no soft shadows, no frosted blur.
5. **Fast, grounded chrome.** A flat `#FFFFFF` (dark `#000000`) docked tab bar separated by a `1 px` top border (`#E2E2E2` / `#2B2B2B`), with `#000000` filled active icons and `#757575` outline inactive icons.

## 2. Pick the archetype for each screen

Give every tab a distinct utilitarian structure tuned for rapid scanning:

| The screen's job | Build it as | What carries it |
|---|---|---|
| Overview of a number (balance, streak, usage) | **Stark Summary** | Pure white canvas (`#FFFFFF`). Large `48–56 pt` bold tabular figure directly under the title, two neutral `#F3F3F3` (`12 pt` radius) metric tiles side by side, a bold solid-black `52 pt` primary CTA (`+ 记一笔`, `radius 10–12`), quick-action `#F3F3F3` icon chips, then flat hairline-divided day sections. |
| Things that happened, newest first | **Utilitarian Ledger** | Flat on the canvas (no outer card box!). Bold `14 pt` date subheader (`今天`, `昨天`, `12月20日`) with a `6–8 pt` `#F3F3F3` section band or crisp spacing, followed by full-bleed rows separated by indented `1 px` `#E2E2E2` hairlines. Leading `40 pt` `#F3F3F3` circle with crisp monochrome glyph, `16 pt` medium title + `#545454` subtitle, trailing bold tabular amount. |
| Trends and shares | **Data Strip** | High-contrast white canvas with `1 px` `#E2E2E2` framed or `#F3F3F3` flat metric header; one crisp `14 pt` stacked horizontal bar (sharp `4 pt` radius, restrained high-contrast architectural palette) or crisp black/blue vertical bar chart (`radius 4` top), followed by hairline-divided breakdown rows. |
| Places, media, products with photos | **Bold Editorial** | Sharp `16 pt` rounded hero photo with high-contrast black-to-transparent bottom scrim and a crisp `#FFFFFF` pill badge (`还有 3 天` in black bold text) at top-left; below it, clean `12 pt` photo cards in a 2-column grid or bold thumbnail rows with right chevron arrows (`→` / `chevron.right`). |
| One item in depth | **Map/Photo Detail** | Edge-to-edge hero photo (`280–340 pt`) with a `40 pt` solid white circle back button (`#FFFFFF`, subtle border, black chevron — no glass), bold title directly beneath on white canvas, `#F3F3F3` 2-column date strip, clean hairline timeline rows, and a pinned `#000000` `52 pt` CTA bar at the bottom. |
| A plan or schedule | **Transit Itinerary** | Vertical time-rail feel: fixed-width bold tabular time on the left (`14:00`), crisp vertical connecting line or subtle dot marker, event title (`16 pt` semibold) and `#545454` location/note on the right, clean square/circle check control. |
| Things to tick off | **Compact Checklist** | Crisp `0/19` bold counter with a razor-clean `6 pt` black progress bar on `#EEEEEE` track, right-aligned `+ 添加` black pill button in the header row, and flat hairline-divided checkable rows grouped by bold `18 pt` category headers. |
| Preferences, account | **Base Settings** | Pure white canvas with crisp `16–18 pt` bold section headers, flat full-width rows with `1 px` `#E2E2E2` dividers, monochrome `22 pt` leading icons (no colored squares), `#F3F3F3` pill edit buttons, and high-contrast black/white pill switches. |
| Enter something | **Crisp Sheet** | `16–20 pt` top corners, `40×4 pt` `#CBCBCB` grabber, pure `#FFFFFF` (dark `#141414`) surface. Top row: `✕` close button leading, bold title centered. Giant `44 pt` bold numeric input on a `#F3F3F3` (`12 pt` radius) field, crisp `#F3F3F3` category pills (selected turns solid `#000000` with `#FFFFFF` text!), and a full-width solid `#000000` `52 pt` submit button at bottom. |

## 3. Type

Clean geometric sans-serif (system default / Inter / PingFang SC). Strong weight contrast between bold display headers and medium/regular body rows:

| Role | Size / line | Weight | Use |
|---|---|---|---|
| Display Large | 44–56 / 52–62 | Bold / ExtraBold (700–800) | Hero balance, key metrics |
| Heading Large | 32–36 / 40 | Bold (700) | Top screen title (left-aligned, tight tracking) |
| Heading Small | 20–22 / 28 | Bold (700) | Section titles, photo headlines |
| Label Large | 16 / 22 | Semibold (600) | Row primary titles, primary button labels |
| Paragraph Medium | 14–15 / 20 | Regular (400) | Subtitles, notes, descriptions (`#545454`) |
| Label Small | 13 / 18 | Semibold (600) | Chips, badges, date section headers |
| Tab Label | 11 / 14 | Semibold (600) | Docked bottom tab bar |

Chinese letter spacing `0`; Latin and numerals ≥ 28 pt take `-0.6`. Always set `fontVariant: ['tabular-nums']` on prices, dates, and times.

## 4. Color, shape, spacing

| Role | Light | Dark |
|---|---|---|
| `backgroundPrimary` (canvas) | `#FFFFFF` | `#000000` |
| `backgroundSecondary` (metric tile, input, icon circle) | `#F3F3F3` | `#1F1F1F` |
| `backgroundTertiary` (pressed state, secondary pill) | `#EEEEEE` | `#2B2B2B` |
| `backgroundInversePrimary` (primary CTA, active chip) | `#000000` | `#FFFFFF` |
| `contentPrimary` (primary ink) | `#000000` | `#FFFFFF` |
| `contentSecondary` (subtitles, meta) | `#545454` | `#AFAFAF` |
| `contentTertiary` (placeholders, disabled, chevrons) | `#757575` | `#8A8A8A` |
| `contentInversePrimary` (text on primary CTA) | `#FFFFFF` | `#000000` |
| `borderOpaque` (dividers, docked tab bar top rule) | `#E2E2E2` | `#333333` |
| `accent` (Uber Blue — use sparingly, ≤ 1 focus/screen) | `#276EF1` | `#5B91F5` |
| `positive` (income, active confirmation) | `#048848` | `#3AA76D` |
| `negative` (destructive delete, alert) | `#E11900` | `#F25138` |
| `warning` | `#FFC043` | `#FFC043` |

- **Shape:** Primary buttons `10–12` (full width) or `999` (compact action pills); cards & photo frames `12–16`; chips & toggles `999`; bars & thumbnails `8`. Zero drop shadows (except at most a hairline `1 px` border on light floating photo buttons).
- **Spacing:** Strict 4/8 pt grid — screen horizontal margin `16`, section gap `24–28`, row height `56–64`, bottom scroll padding `96`.

## 5. Parts

- **Header.** Pure white (`#FFFFFF`, dark `#000000`) with `32–36 pt` bold left-aligned title; optional compact `#F3F3F3` or `#000000` pill button on the trailing edge (`height 36`, `radius 999`, e.g. `+ 添加`). Always keep an opaque top status-bar backdrop (plus a `1 px` hairline once scrolled) so scrolled content never cuts awkwardly under the status bar.
- **Tab Bar.** Grounded `#FFFFFF` (dark `#000000`) docked bar, `56–60 pt` + bottom safe area, `1 px` top border (`#E2E2E2` / `#333333`). Active icon filled `#000000` (dark `#FFFFFF`) + bold label; inactive `#757575` outline icon.
- **Primary Button.** `52–56 pt` tall solid `#000000` (dark `#FFFFFF`) with `#FFFFFF` (dark `#000000`) `16 pt` semibold label, `radius 10–12`. Unmistakable tap target.
- **Secondary / Quick Chips.** `#F3F3F3` (dark `#1F1F1F`) pill or `12 pt` tile with `#000000` (dark `#FFFFFF`) icon + label. Selected state flips cleanly to solid `#000000` (dark `#FFFFFF`) with inverted text.
- **Switches.** Clean `48×28` pill track: `#000000` (dark `#FFFFFF`) when ON with crisp white (dark black) thumb, `#D4D4D4` (dark `#3D3D3D`) when OFF.
- **Charts.** Architectural high-contrast charts: active/current bar in `#000000` (dark `#FFFFFF`) or `#276EF1`, other bars `#D8D8D8` (dark `#333333`). For > 3 categories in a stacked share bar, alternate distinctly separated hues (ink `#111111`, Uber Blue `#276EF1`, emerald `#048848`, amber `#D97706`, slate `#64748B`, coral `#E11900`) so adjacent dots and segments never blur into near-identical greys.

## 6. Cross-stack engineering notes

- **Expo / React Native (SDK 54–58).** Centralize every Base token in `src/theme/tokens.ts` supporting light and dark via `useColorScheme()`. Build shared `BaseButton`, `BaseRow`, `BaseTabBar`, `BaseSwitch`, `Icon` (never name any component `Symbol` — it shadows JS global `Symbol` and causes a white screen under React Compiler).
- **Accessible custom switch on web.** Build `BaseSwitch` with `Pressable` and always include `accessibilityRole="switch"`, `accessibilityState={{ checked: value }}`, and web `aria-checked={value}` so web renders the crisp black/white Base toggle while preserving full accessibility state.
- **Safe areas & no accidental iOS chrome.** Apply `useSafeAreaInsets()` on top headers (including an opaque scrolled status-bar guard) and the docked bottom tab bar. Do not use `expo-glass-effect`, `BlurView`, or iOS floating `TabView` chrome for Uber Base.

## 7. Tells that it is an imitation

- Soft `#F2F2F7` grey background with `26 pt` white iOS cards or floating frosted glass tab bar.
- Rainbow colored icon squares/circles on every list row (Uber Base keeps list icons strictly monochrome neutral `#F3F3F3` + `#000000`).
- Gradients, pastel tinted containers, or fuzzy drop shadows anywhere on screen.
- Blue or purple full-width primary buttons when Base's signature primary CTA is stark solid black (`#000000` light / `#FFFFFF` dark).
- Low-contrast grey-on-grey text or scrolled content colliding with the status bar.
- Emoji used as icons.
