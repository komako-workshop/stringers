# `/de-slop` — take the AI look out of an app and give it its own

The app works, but one glance says an AI wrote it. The user wants to know what gives it away in *their* screens, and then a UI that looks designed for this app, with every function still there. This is not a reskin from a library: skip the style picker and style cards in `design.md`, and do not imitate a named brand.

## 1. Read it, then look at it

Read every screen, shared component, theme file, the data model with its sample data, the README and the image assets. Take line numbers from numbered output (Read, `grep -n`), never by counting.

Then see what the user sees. With a simulator running, screenshot that. For Expo, use the web build and any installed Chrome:

```bash
D=$(mktemp -d); npx expo export -p web --output-dir $D/web     # serve that folder on a free port, unknown paths falling back to index.html
google-chrome --headless --screenshot=$D/home.png --window-size=390,844 --virtual-time-budget=4000 http://localhost:<port>/
```

One image per screen, plus a tall one (`390,1800`) for screens that scroll. Open them. If nothing can render, say so in the report and work from code.

Write yourself an inventory per screen: every control, state, field and fact on it. That list is the contract in step 6.

## 2. Name the tells

Report the 5–8 that do the most damage, worst first, each with `file:line`. Look for:

| Tell | Where it hides |
|---|---|
| **Stock palette** | indigo / violet / pink, or emerald / sky on slate navy; raw Tailwind hexes (`#6366F1`, `#8B5CF6`, `#34D399`, `#0F172A`); a gradient on headers and buttons |
| **Emoji doing an icon's job** | tab bar, headings, buttons, categories, avatars, checkboxes |
| **Everything is a floating card** | each list row with its own radius + shadow or border + gap; a card per form field; cards in cards |
| **One shape for all** | the same 16–24 radius everywhere, pills for buttons, chips and badges alike |
| **Stat trio** | three equal boxes of icon + number + label, usually counting what the list below already shows |
| **Stripes, tints, badges** | a coloured left bar, a pastel square behind each icon, a pastel pill around each value |
| **Prime space spent on chatter** | greeting, slogan, spaced-caps kicker, "smart" / "did you know" box above the thing the user came for |
| **No hierarchy** | all text 11–18pt at weight 600–800, secondary text in low-contrast grey, everything centred |

## 3. Work out how *this* app should look

Answer these from the project, in order. Each answer has to use a noun from the app's own data.

1. **What does the user handle here, and what is its natural form?** Amounts people compare want one right-aligned column of tabular figures. Photos someone took want to be big and uncropped by circles. Times want an axis. Steps want an order. That form is the layout; build the screen out of it instead of out of cards.
2. **What is each screen opened for?** One answer per screen. That thing gets the size, the position and the contrast. Everything else steps back, by a lot.
3. **Where and when is it used?** Sunlight, a bar, bed, one hand, gloves. That decides light or dark, density and target size.
4. **Which colour belongs to it?** Take the hue from the thing itself (its material, place, light, or the user's own photos) and say what it came from. One hue for actions and selection; a second only if the data has two sides to tell apart. Give it enough surface or saturation to be remembered: a timid accent on grey is another default.
5. **What is the one move?** A single structural idea made of the app's data that would identify it with the name covered. Not an ornament. Every screen carries it or its colour, so none falls back to a plain form.

Two checks before you write the plan down:

- **Swap test.** Put another kind of app's name on the plan. If it still reads fine, it is a skin; go back to 1.
- **Second-slop test.** These are what an AI reaches for when told not to look like AI. Refuse them all: cream or paper ground with a serif headline and terracotta or forest green; white page, hairlines everywhere and tiny grey captions; near-black with one neon; black on signal yellow; spaced-caps or monospace labels; props that act out a metaphor (receipt edges, ticket notches, stamps, ruled paper, field-notebook styling). Take the structure from the subject, never its costume.

## 4. Report, then stop

In the user's language, short enough to decide on in a minute, no design jargon:

1. **What gives it away** — the tells, one line each: what it is, `file:line`, why it reads as AI.
2. **The direction** — two or three sentences on what this app is and so how it will look, then the values: each colour with hex, role and where it comes from; type sizes and weights; radii; spacing steps; light, dark or both.
3. **Screen by screen** — what leads, what the layout becomes, which decoration goes.
4. **What stays** — functions, navigation, data and wording. List separately any text you want to cut or move (a greeting, a slogan) and any package you want to add.

Finish by asking whether to go ahead, and with all of it or only some screens. Change no project file before the answer, even though the request already says "redo": a look is the user's call.

## 5. Build it

Read [../references/craft-floor.md](../references/craft-floor.md) and the matching section of [../references/mobile-stacks.md](../references/mobile-stacks.md) now. Put the values in one theme file first, then rebuild each screen's layout; recolouring the old boxes is not the job. On top of the floor:

- **Type**: at most five sizes. The lead is at least twice body size; nothing under 12pt. Two weights carry almost everything.
- **Space**: the gap between groups is at least twice the gap inside one. Align everything to one left edge and, for figures, one right edge.
- **Boxes**: a list is one surface with rows, not a stack of boxes. A fill, border or shadow has to mean "you can pick this up" or "this is separate"; never two of them at once. Radius follows size: small controls small, large surfaces larger, photos and full-width bands can be square.
- **Colour**: actions, selection and meaning only. One filled button per screen. Disabled is a quiet solid, not a faded version, and must not look like one more input field.
- **Ground**: near white, near black, or a colour people would call by name. A greyed tint with darker tints of itself on every field turns muddy.
- **Edges**: a web render has no notch. Pad headers by the safe-area inset, and let a top photo or colour band run up behind the status bar.
- **Icons and people**: one vector family at one weight, no tile behind it, and only where it is faster than the word. A person is a name or an initial, not a cartoon.
- **Facts**: a stat trio becomes one line of text beside the thing it describes. No fact disappears, no new one is invented.
- **Words**: strip emoji and shouting; labels keep their meaning.

## 6. Look again, and fix

Render every screen as in step 1 and open the images next to the old ones. For each: what do you read first with your eyes half shut, and is it the answer to question 2? Is the page dull, muddy, empty or lopsided? Does the user's own content start in the top half of the first screen? Does anything clip, wrap badly, collide or hide behind a bar? Would the thumbnail pass for a template, old or new? Fix what you find and render again, at least once, and until you would show it to a designer.

Then walk the inventory control by control, and run the project's type check. Anything missing goes back in.

Close with what changed: one line per tell from the report, with where it is now; then what you could not check (a real device, dark mode, large text), and anything the user should decide. Do not claim a screen looks right if you did not open its image.
