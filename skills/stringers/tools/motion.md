# `/motion` — add motion where it earns its place

The user's app works but feels dead: things snap, numbers jump, finishing something feels like nothing. They want to know which one or two moments deserve motion, feel it first, then have it wired in with their own colors and data. Too much motion is worse than none, so most of the job is choosing.

The catalog, preview links and performance rules live in [../references/motion.md](../references/motion.md). Read it now. Where it says to implement at once or offer three candidates, this file wins.

## 1. Read the screens

Find the stack (`package.json`, or the deployment target for SwiftUI), the theme file, and motion the project already has (`grep -rnE "Animated|withSpring|withTiming|LayoutAnimation|Lottie|withAnimation|\.transition\("`). Then read the main screens and list the moments where something changes in front of the user. Four kinds are worth motion:

- **Finishing**: a goal met, an order placed, a session done. Rare, and the user cares.
- **A number they caused**: a total, a balance, a progress bar that moves because they tapped.
- **A switch**: one state or screen replacing another with no hint of where the first went.
- **A wait** of about a second or more on something they started.

A wait that ends in a finish (a button that submits, then a success screen) is **one** moment, usually the best in the app. Plan it from the tap to the settled result, so what they pressed turns into what they got; polishing only the last frame leaves the dead wait and the hard cut in place.

Test each candidate: how often does one person see it in a day, and what does the motion tell them that a still screen does not? Many times an hour, or no answer to the second question, means leave it alone. So do tab bars, long lists, settings, text being read or typed, system controls, and warnings, errors or prices at the moment of paying.

Keep 1–3, normally two, and at most one celebration in the whole app. If nothing passes, say so and stop; that is a real answer.

## 2. Match each one to the library

```bash
curl -fsS https://stringers.io/motion/index.tsv -o /tmp/stringers-motion-index.tsv
curl -fsS https://stringers.io/motion/posters/<slug>.webp -o /tmp/stringers-motion-<slug>.webp   # Read it: titles do not tell you what it looks like
curl -fsS https://stringers.io/motion/code/expo/<slug>.tsx | cut -c1-200 > /tmp/stringers-motion-<slug>.tsx      # or code/swiftui/<slug>.swift
```

`cut` matters: the files carry baked letter outlines, thousands of characters per line.

Choose by what the motion *does* (a digit rolls, a ring closes, a button collapses into a tick), not by subject. Look at two or three posters per moment, then open the source of the one you keep, and find the part worth taking. Every file is a full-screen showpiece, so one behaviour is usually enough: the digit roll out of a stock card, the closing ring out of a health score. If no entry fits, say that and describe a plain transition instead of forcing one in.

## 3. Reply, then stop

In the user's language, short enough to read on one screen. No code, no spring constants, no column names from the catalog. In this order:

1. One sentence: where the app feels dead, and what you would do first.
2. For each pick, a numbered block of four short lines:
   - **Where**: the moment in the user's words, plus `file:line` (from numbered output, never counted by hand).
   - **Now → then**: what happens today; what they will see, hear or feel, and about how long it lasts. The time comes from the source; if you shortened it for this screen, say so.
   - **From**: the motion's name as a link, `https://stringers.io/motion/?m=<slug>` (`/en/motion/` for English), what to look at there, and what will *not* come along (the oranges, the ocean, the 3D). The preview is a showpiece; without this line they expect all of it.
   - **Cost**: new packages (aim for none) and files touched.
3. **Leave these alone**: two to four places in *this* app, each with its reason in a few words.
4. One question: which ones to wire in.

Then wait. Do not edit any file in this turn, even when the request says to wire it in: feel is personal, and the preview link is there so they can try it first.

## 4. After they answer: wire it in

Build only what they approved. If they want it calmer, faster or somewhere else, that is the new plan.

**Take the behaviour, leave the stage.** Read the source for its states, their order, springs, delays and haptics. Rebuild the drawing with the project's own views and theme tokens. Never carry over the simulated finger, the autoplay loop and its cue times, the hidden status bar, the backdrop, `@main`, sample data, English accessibility labels, or the letter outlines (they hold only the demo's own words, so the user's text would vanish).

**Use what is installed.**

| Project has | Build with |
|---|---|
| Reanimated | shared values, `withSpring` / `withTiming`, `useAnimatedStyle` |
| neither Reanimated nor Skia | React Native's own `Animated`, `useNativeDriver: true` for transform and opacity |
| Skia already in `package.json` | the source's drawing code is an option too |
| SwiftUI | system APIs at the project's deployment target (`sensoryFeedback`, `phaseAnimator`, `keyframeAnimator` need iOS 17) |

Nearly every Expo file imports Skia, but almost none of the feel depends on it. Do not add it, or anything else, unless they agreed to it.

**Convert springs, do not guess them.** Look at the source's step function to see which form it uses:

- stiffness `k`, damping `c`: use as they are, mass 1 (SwiftUI `.interpolatingSpring(stiffness:damping:)`).
- frequency `w`, ratio `z`: stiffness `w²`, damping `2·z·w`.
- response `r`, ratio `z`: stiffness `(2π/r)²`, damping `4π·z/r` (SwiftUI `.spring(response:dampingFraction:)`).

Put the values in named constants at the top of the component, with one comment giving the preview link and which values you changed and why.

**Pace it.** A finish is over in about a second and a number roll in half that, so shorten a slower source. Start each beat before the last one has settled: a closed ring that waits for its tick looks stuck. When one thing replaces another in the same place, the old one is gone before the new one is readable; two labels showing through each other is a bug.

**Make it safe in a real app:**

- The action happens at once; motion follows. Never hold back a save, a tap or a navigation for an animation, and let a second tap retarget the first.
- The settled frame shows the exact value and matches today's layout: nothing overlaps, shifts its neighbours or gets clipped, also when a number gains a digit. Text stays real text, so it scales and screen readers get the final value, not the rolling digits.
- A celebration fires on the change from not done to done. Not on mount, not when they come back to the tab, not when saved data loads.
- A waiting motion runs exactly as long as the real wait, and never shows made-up progress. Failure ends it too: the control returns to where it was, ready to press again. If the code has no failure path, add the smallest one and say so.
- **Reduce Motion is your job**; the Expo files ignore it. Remove travel, bounce, rolling and particles; keep the final state and a short fade. Reanimated `useReducedMotion()`, React Native `AccessibilityInfo.isReduceMotionEnabled()` plus its `reduceMotionChanged` event, SwiftUI `accessibilityReduceMotion`.
- One light haptic at the finish, only if the haptics package is already there.

**Check it.** Run the project's typecheck or build, re-read the diff against the list above, and confirm no dependency was added. If the project has `react-native-web`, also check that every React Native export you use exists there (`useAnimatedValue` does not): types pass, and the screen goes blank.

**Reply**, short: what now moves and how to see it (which screen, which taps), files changed, the one constant to change if it feels too fast or too bouncy, and what you did not verify. Feel on a real phone is always in that last part.
