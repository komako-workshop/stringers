# App icon craft (SVG)

How to draw an App icon in SVG that reads as a finished product and not as clip art. Used by [../tools/icon.md](../tools/icon.md); no login and no image model needed.

SVG icons look cheap for five reasons, and each has a concrete cure: flat shapes with an outline (→ light), a symbol floating small in the middle (→ scale), two or three symbols glued together (→ one idea), parts that do not belong to one object (→ one radius family, one light), and the first metaphor everybody in the category already uses (→ a better idea).

## 1. The idea

- **One object, one twist.** A noun from this App's own world, plus the one thing this App does to it. "A tide table" is a noun; "a shell the water has half covered" is an idea. If explaining it takes "and", drop one half.
- **Describable in one short sentence** that a stranger could draw from. If two of your directions share a sentence, one of them is a recolor.
- **Skip the category default**: magnifier for search, bell for reminders, chart for finance, brain or sparkle for AI, leaf for wellness, fork and knife for food, moon with stars for sleep, shield for privacy. They are allowed only when the twist makes them unrecognizable as the default.
- Four routes that produce ideas which really differ:
  1. **The thing itself**, close up: the physical object the user handles, cropped or seen from an unusual side.
  2. **The moment**: the change the App causes, frozen halfway (rising, opening, splitting, filling).
  3. **A character**: an animal or object with a minimal face, if the App has any warmth. Two eyes and one feature; no arms, no smile by default.
  4. **The mechanism as pure form**: the App's logic as 2–4 geometric solids, with no literal object at all. The hardest of the four, and the usual weak spot of a set. Something has to happen between the solids: one holds, splits, lifts or completes another, with a real overlap and a contact shadow. Stripes, rainbows, concentric rings, orbiting dots and stacked bars are wallpaper; if that is all you find, take a second idea from another route.
- No words, letters, numbers or currency signs. No screenshots or UI parts. No Apple hardware. Nothing that resembles an existing App's icon or another company's mark, including the ones you looked at for comparison.

## 2. Form and proportion (1024 canvas)

- **Big.** The subject's longer side is 620–760 (60–74%), or it deliberately runs off one or two edges. Keep everything that carries meaning inside the middle 840, because the corners are cut.
- **Solid.** Build from 1 dominant mass (about 70% of the subject), 1 secondary, at most 1 small accent. Three to six shapes in total. Do not outline shapes; edges come from light and color difference.
- **Nothing thin.** No positive shape or gap under 44 units (it is 2.5 px at 60 px). No detail that exists only at full size.
- **One radius family.** Pick a large radius and derive the rest (for example 160 / 80 / 40). A hard corner next to a soft one looks like two clip-art files. Nested corners: inner radius = outer radius − gap.
- **Draw curves on purpose.** Use `C` / `S` curves with handles along the tangent, few nodes, extremes at the top, bottom, left and right. Compute symmetric halves with `transform="matrix(-1 0 0 1 1024 0)"` instead of retyping them. Real objects need their characteristic proportion (a jar is taller than wide, its lid overhangs); look it up in your head as numbers before writing the path.
- **Optical center.** Place the visual mass 8–20 units above the geometric center. A shape that points or leans needs shifting against its tip. A slight tilt (6–12°) wakes up a static object; zero or one tilted element, not all.
- **Silhouette test.** Filled with one flat color, the subject must still be recognizable. If only the inner drawing explains it, change the shape.

## 3. Light and depth

One light, straight above and slightly in front, for every shape. Three effects do the work, always tinted with the scene's own hue and never pure black or gray:

1. **Body gradient**: lighter on top, darker at the bottom, 10–18 points of lightness apart; shift the hue a little too (toward yellow in the light, toward red or blue in the shade). `gradientUnits="userSpaceOnUse"`. Keep the shade **saturated**: coral goes to `#D9432B`, not to maroon `#8E2230`; a dark, dull lower half is what makes a drawing look dirty. Dark enough to separate comes from the shadow under the part, not from the part itself.
2. **Edge light and core shade** inside the shape: a thin bright line along the top edge, a soft dark band along the bottom.
3. **Contact shadow**: where one part rests on another, short and soft; the whole subject on the background, longer and softer. A shadow falls only downward.

Reusable filters. Set the three colors for your palette; keep `dy` and blur in this range:

```svg
<!-- volume: edge light on top, shade at the bottom, both inside the shape -->
<filter id="vol" x="-10%" y="-10%" width="120%" height="120%" color-interpolation-filters="sRGB">
  <feOffset in="SourceAlpha" dy="-26"/><feGaussianBlur stdDeviation="24" result="a"/>
  <feComposite in="SourceAlpha" in2="a" operator="out" result="b"/>
  <feFlood flood-color="DARK_OF_THIS_SHAPE" flood-opacity=".5"/><feComposite in2="b" operator="in" result="shade"/>
  <feOffset in="SourceAlpha" dy="9"/><feGaussianBlur stdDeviation="6" result="c"/>
  <feComposite in="SourceAlpha" in2="c" operator="out" result="d"/>
  <feFlood flood-color="LIGHT_OF_THIS_SHAPE" flood-opacity=".85"/><feComposite in2="d" operator="in" result="edge"/>
  <feMerge><feMergeNode in="SourceGraphic"/><feMergeNode in="shade"/><feMergeNode in="edge"/></feMerge>
</filter>
<!-- cast: subject on background; for part-on-part use dy 12, blur 12 -->
<filter id="cast" x="-30%" y="-30%" width="160%" height="170%" color-interpolation-filters="sRGB">
  <feDropShadow dx="0" dy="34" stdDeviation="34" flood-color="DARK_OF_THE_BACKGROUND" flood-opacity=".4"/>
</filter>
```

- **Carved in** instead of raised: same filter with the shade offset downward (`dy="14"`) and no edge light.
- **Glass or liquid**: fill opacity 35–65%, a clearly visible object behind it, a brighter top edge. If nothing is behind it, it is just a pale shape.
- **Shapes cut by another** (liquid in a jar, a face in a hood): `clip-path` on an outer group, the filter on the shape inside, so shadows are not cut off square.
- **One material cue**, on the one part that has it: wet, glassy or polished things (an egg yolk, an eye, a bead, a droplet, enamel) get a single small soft highlight at the upper left, an ellipse or short curved stroke of about 3–6% of that part, white at 70–90%, clear of the edge. Paper gets a curl or a fold with its lighter back side; cloth and rubber get nothing. Eyes always get the catchlight; without it they look dead.
- **Air behind the subject**: a wide radial gradient in the background, centered behind the upper half of the subject, 5–8 points lighter than the rest. It lifts the subject without a glow.
- Volume on the 2–3 large masses only. Small accents stay flat with at most a contact shadow. Bevel, glossy bands across the whole shape, lens flares, sparkles and long shadows are what makes it look like 2009 or like clip art.
- A flat direction is legitimate: then no filter anywhere, and the shape has to be strong enough alone.

## 4. Color

- Background: one hue, two stops, 8–15 points of lightness apart, lighter at the top or behind the subject. It fills the canvas; it is not a wallpaper with patterns.
- Subject against background: at least 3:1 luminance contrast at the silhouette. Check the version with color removed; if the subject disappears there, hue was doing all the work.
- One accent under 10% of the area, on the thing the idea is about.
- Prefer the App's own brand color when the project has one. Otherwise take a hue the neighboring icons do not already own. Blue-to-purple gradients are the default everyone recognizes as generated; avoid them unless they are the brand.
- **Dark version**: same shapes in the same places. The background goes to a deep tone of the same hue (lightness 8–16%), the subject loses a little brightness, shadows get weaker, edge light carries the form. Never just invert.

## 5. File shape and platform facts

- Square, 1024×1024, full-bleed, no rounded corners, no transparency in the final PNG: the system cuts the corners.
- Top-level groups in back-to-front order: `<g id="background">`, then one group per part that could float separately (2–4). Shadows and light belong to the group they fall from.
- iOS 26 layered glass icons are assembled in Apple's Icon Composer from these layers (SVG or PNG, 1024, at most four groups). The system adds highlight, blur and shadow itself, so for that route the layers go in **without** the filters above (`icon-kit.py export` writes them that way). This needs a Mac and a person's eye; hand over the layers and say so. A flat 1024 PNG still ships on every iOS version.
- Asset catalogs take one 1024 image for each of light, dark and tinted; the tinted one is grayscale. Android masks to a circle or squircle and shows about the middle two thirds of the adaptive canvas.
- Apple's own pages: [App icons, Human Interface Guidelines](https://developer.apple.com/design/human-interface-guidelines/app-icons), [Icon Composer](https://developer.apple.com/documentation/xcode/creating-your-app-icon-using-icon-composer).

## 6. Judging the sheet

Look at the picture, not at the code. Go through every icon and answer honestly:

1. At 60 px, what is it? If you have to say "you can tell because…", it fails.
2. Look at the bottom strip: does it hold its own between the real icons, or is it the amateur in the row? Name the reason: too small, too many parts, thin parts, wrong proportions, muddy or maroon shade, no volume, dead background.
3. Is any part drawn wrong: a handle that does not connect, uneven gaps, a kink in a curve, a shadow with a straight edge, something accidentally looking like something else (a face, a body part, another App)?
4. With color removed and blurred, is there still one clear shape?
5. Are the four really four ideas?

Fix the drawing in this order: idea → silhouette → scale → proportion → light → color. More detail never rescues a weak silhouette. If two rounds of fixes do not save an icon, throw the idea away and draw another.
