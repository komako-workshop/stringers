# iOS system look (`/brand-style`, Apple)

How to make an existing phone app read as if it shipped with the phone: the iOS 26–27 system-app language, for SwiftUI and Expo / React Native. Not apple.com on a phone (black hero, giant slogan), and not a clone of one Apple app.

Type sizes and system colors below are Apple's published values (Human Interface Guidelines, read 2026-12-22). Radii, spacing and glass numbers are working values chosen for this file; Apple does not publish them. When a system component is available, use it and let the system supply the value.

## 1. What makes it read as Apple

1. **Two layers.** Content is opaque, edge to edge, and scrolls. Controls float above it on glass: tab bar, toolbar buttons, one primary action. Content never becomes glass; a glass card or glass row is the fastest way to look like an imitation.
2. **One big thing per screen.** A 34 pt title, a photo, or a 48–64 pt figure. Everything else is 17 pt or smaller. Hierarchy comes from size, weight and grey, not from boxes.
3. **Groups, not cards.** Related rows share one container with hairlines. One row per container is the web habit to remove.
4. **One tint, and it means "you can tap this" or "this is selected".** Titles, figures and icons that do nothing are black or grey. Other system colors appear only when the color carries data (a category, a status) and is reused for the same thing everywhere.
5. **Quiet copy.** No eyebrow above the title, no sentence that explains the obvious, no label repeating the value next to it.

## 2. Pick the archetype for each screen

Do not turn every screen into Settings. Match each screen to the system pattern that does the same job, then build that one:

| The screen's job | Build it as | What carries it |
|---|---|---|
| Overview of a number (balance, streak, usage) | **Summary** | The figure sits directly on the background, left aligned, no card. Its parts follow as one quiet row of label + value pairs. The first list starts above the fold. |
| Things that happened, newest first | **Log** | One inset group per day; the date is the group header (今天, 昨天, 12 月 20 日) and leaves the rows. Row: glyph, title, note under it, value trailing. |
| Trends and shares | **Chart page** | Each chart in its own white group: a grey caption, the headline figure, then the plot. See §5. |
| Places, media, products with photos | **Browse** | One large photo, near screen width, with its title on the photo; below it, a horizontal shelf or thumbnail rows. Photos stay bright: a gradient behind the text only, never a full-image dark veil. |
| One item in depth | **Detail** | If a photo exists it runs under the status bar, 300–380 pt tall, with glass buttons on it; title on or just under it. Then grouped facts. |
| A plan or schedule | **Agenda** | One section per day. Time in a fixed leading column (tabular), event beside it, place and note in grey under the title. No calendar / clock / pin icon in front of every fact. |
| Things to tick off | **Checklist** | Plain or grouped rows with a 22–24 pt open circle that fills with the tint; done rows turn grey. The count (3/19) sits under the title at 28 pt semibold, with a thin bar at most. |
| Preferences, account | **Settings** | Grouped rows, 17 pt label, grey trailing value or switch. A 30 pt colored icon square (radius 7, white glyph) belongs here and only here. |
| Enter something | **Form sheet** | Sheet with ✕ leading, title centered, ✓ or 完成 trailing in tint. The main value is large; the rest are grouped rows. |

Two tabs that end up with the same skeleton means one was misclassified.

## 3. Type

System font only: SF Pro / PingFang SC, reached by not setting `fontFamily`. No serif, no rounded except a single hero figure.

| Style | Size / line | Weight | Use |
|---|---|---|---|
| Large Title | 34 / 41 | Bold | Screen title at the top of a tab |
| Title 2 | 22 / 28 | Bold | Section title in Browse and Chart pages |
| Title 3 | 20 / 25 | Semibold | Title of one group or photo tile |
| Body | 17 / 22 | Regular | Rows, fields. Semibold = Headline, for the one row that matters |
| Subheadline | 15 / 20 | Regular | Second line of a row, trailing meta |
| Footnote | 13 / 18 | Regular | Group headers and footers, chart axis |
| Tab label | 10–11 | Medium | Tab bar only; nothing else goes under 11 |

Figures: 48–64 pt, semibold or bold, tabular, with the currency mark or unit at about half the size. Row titles are Regular: a list of semibold titles is the loudest sign of generated UI. Chinese keeps letter spacing 0; Latin and digits from 28 pt up take about −0.4.

## 4. Color, shape, spacing

| Role | Light | Dark |
|---|---|---|
| Grouped background (Log, Settings, Chart page, Checklist) | `#F2F2F7` | `#000000` |
| Plain background (Browse, Detail without groups) | `#FFFFFF` | `#000000` |
| Group / cell | `#FFFFFF` | `#1C1C1E` |
| Label | `#000000` | `#FFFFFF` |
| Secondary label | `#6C6C70` | `#98989F` |
| Tertiary: chevrons, placeholders, never real text | `#C7C7CC` | `#48484A` |
| Separator (hairline) | `rgba(60,60,67,0.22)` | `rgba(84,84,88,0.6)` |
| Neutral fill: segmented track, quiet buttons | `rgba(118,118,128,0.12)` | `rgba(118,118,128,0.24)` |

**Tint.** Keep the product's own hue if it has one, moved to the nearest system color; otherwise blue. Two values per hue, because the bright one fails as text on white:

| Hue | Icons, bars, large fills | Text, and fills with white text on them | Dark mode |
|---|---|---|---|
| Blue | `#0088FF` | `#1E6EF4` | `#0091FF` |
| Indigo | `#6155F5` | `#564ADE` | `#6D7CFF` |
| Green | `#34C759` | `#008932` | `#30D158` |
| Teal | `#00C3D0` | `#008198` | `#00D2E0` |
| Orange | `#FF8D28` | `#C55300` | `#FF9230` |
| Red | `#FF383C` | `#E9152D` | `#FF4245` |
| Pink | `#FF2D55` | `#E7124D` | `#FF375F` |
| Purple | `#CB30E0` | `#B02FC2` | `#DB34F2` |

In dark mode a fill that carries white text keeps the middle column; the dark value is for icons, text and bars.

Spending is not an error: amounts stay black, income may be green. Red is for destructive actions.

- **Shape:** groups 26, photos 26–30, thumbnails 12, buttons and fields in a toolbar capsule or circle. Inner radius = outer radius − inset. Add `borderCurve: 'continuous'` in React Native. Groups have no border and no shadow; contrast with `#F2F2F7` is enough.
- **Spacing:** screen margin 16 for groups, 20 for free text and titles; group header indented to the row text; rows at least 52 tall with one line, 64 with two; 28–32 between groups. Hairlines start at the text column, and the last row has none.

## 5. Parts

- **Large title.** On the scrolling content, not in a colored header block: 34 bold, 20 from the edge, in a 44 pt row that starts 8 below the status bar; no subtitle unless it is data. After it scrolls away a 17 pt semibold title appears centered between the toolbar buttons, with no line under it. Behind it the background color is solid down to the bottom of the title and only then fades out over about 24 pt: a title floating over the photo's own title is a bug.
- **Toolbar buttons.** 44 pt glass circles, glyph 20 pt in label color. Related ones share one capsule. Back is `chevron.left` with no text.
- **Tab bar.** A floating glass capsule, not a docked bar: 21 pt from the sides and 21 from the physical bottom edge of the screen (over the home indicator area, not added on top of the safe area), 62 tall, items 25 pt filled glyph + label; selected item in tint on a grey capsule inside the bar, others in label color. Content scrolls visibly beneath it, so give the scroll view about 110 of bottom padding.
- **Primary action.** One per screen. On a tab, a tinted 44 pt glass circle with a white `plus` at the trailing end of the toolbar row, level with the large title and still there after scrolling. A floating button above the tab bar is only for content with nothing at its trailing edge; over rows it hides the amounts, times and checkboxes. A screen with no tab bar puts a 52 pt tinted capsule at the bottom, inset 20, with the content fading out behind it. Never a full-width bar in the middle of the content.
- **Segmented control.** Track 36 tall, capsule, neutral fill; the selected segment is a white capsule with a faint shadow and semibold label.
- **Switch.** System green when on, unless the app tint is used throughout. In React Native leave `thumbColor` unset on iOS.
- **Sheet.** Top corners 34, grabber 36×5, screen behind dimmed about 20%. Light: grouped background. Dark: `#1C1C1E` with `#2C2C2E` groups, so it lifts off a black screen. Fields are rows in one group (label leading, value trailing), not outlined boxes with labels above.
- **Charts.** Bars 60–70% of their slot, rounded 4 at the top only; selected or current bar in tint, others at 30% of it; three hairline gridlines with grey values on the trailing side; a dashed line for average or budget. Values are not printed over each bar. A share breakdown is one 20 pt stacked bar plus rows that share its colors, not a donut and not a percentage list alone.
- **Glyphs.** SF Symbols, filled in tab bars and colored squares, regular elsewhere. In a Log, category glyphs are 36 pt circles in the category's color with a white glyph, and those same colors return in the chart.
- **Press.** Rows flash `#D1D1D6`; glass scales to about 1.04; nothing else moves.

## 6. Glass, per stack

- **SwiftUI (iOS 26+).** `TabView`, `NavigationStack` with `.toolbar`, `.sheet` bring it for free: delete custom bar backgrounds. Custom floating control: `.buttonStyle(.glass)` / `.glassProminent`, or `.glassEffect(.regular.interactive(), in: .capsule)`; neighbours go in one `GlassEffectContainer`. Lists: `.listStyle(.insetGrouped)`; titles: `.navigationTitle` with the large display mode.
- **Expo, iOS.** `expo-glass-effect`: `GlassView` with `isInteractive` (and `tintColor` for the primary action), drawn only when `isLiquidGlassAvailable()`. `expo-symbols`: `SymbolView`, `name={{ ios, android, web }}`. Call the wrapper `Icon`, never `Symbol`: that name hides JavaScript's global `Symbol`, which React Compiler output calls, and the app opens to a white screen although type check and bundling pass. Expo Router projects get the real tab bar from `expo-router/native-tabs`.
- **Everywhere else (web, Android, older iOS).** One shared `Glass` component with the same props: `BlurView` or `backdropFilter: 'blur(24px) saturate(180%)'` over `rgba(255,255,255,0.72)` (dark: `rgba(30,30,32,0.66)`), a hairline `rgba(255,255,255,0.7)` edge (dark: 0.14), and one wide faint shadow `0 8 32 rgba(0,0,0,0.12)`. The blur view must be clipped to the capsule. With Reduce Transparency on, use the opaque cell color.
- `native-tabs` draws a plain bar on web. If the project also runs on web, put the native version in `x.tsx` and a hand-drawn floating bar in `x.web.tsx`.

## 7. Tells that it is an imitation

- White cards with a shadow on grey, or a border and a shadow together.
- Every row in its own box; every row with a colored icon tile outside Settings.
- A tinted or gradient header block; a full-width rounded rectangle button.
- Pastel stat tiles in different colors; green, red and blue figures side by side.
- Emoji or outline icons of mixed weight where a symbol belongs.
- Cream background with a serif title, purple gradients, a colored stripe down the side of a card. These are a different generated look, not a more refined one.
- Glass over a blank background, where there is nothing to see through it.
