# Open-source design Skills: reading the tested library

The library behind [/pick-skill](../tools/pick-skill.md) and `stringers.io/skills/` (English: `stringers.io/en/skills/`). Each of 1,000+ open-source design Skills was run on the same brief with and without it. Those worth considering have a test card; the rest are on an excluded list with the reason and replacements. Free, no login. The tool file leads the job; this page is what to know while judging.

`S` below is `python3 <skill-dir>/scripts/stringers.py`. The library grows, so take a current count from the first line of `S skills search` and `S skills excluded` when a number matters.

## What a card says

| Field | How to use it |
|---|---|
| `Tier` | S, A or B: how much the Skill improved the result in testing. B is not bad; many B cards are the right tool for one narrow job. |
| `Category` | `ui-app` mobile apps · `ui-product` dashboards and tools · `ui-web` landing pages and sites · `motion` · `video` · `print` slides, posters, diagrams, logos |
| `Compare` | What the board plays: `gpu60` a 60fps recording, `video`, `image`, or `none` (no with/without pair, so the board has less to show) |
| `Stack` | What it is tied to. `web-any` and `mobile-any` are written guidance with no framework lock-in. |
| `License` | As found in testing. `未检出` no license file · `自定义协议` custom terms · `非商用/需授权` no commercial use · GPL / AGPL copyleft |
| `Flags` | What it asks of the user, below |
| `Summary` | The verdict, including where the same model does as well without the Skill |
| `Best for` / `Avoid` | Tested situations. A match in `Avoid` outweighs one in `Best for`. |

Flags: `需自备 API` bring your own API key · `需付费生成素材` paid asset generation · `需本地 Blender/GPU` needs local Blender or a GPU · `限 macOS` macOS only · `需点名调用` does nothing until called by name · `非商用/需授权` not for commercial use without permission.

## What the search options do

- `--stack` takes the project's stack. A Skill tied to another framework is left out; framework-free guidance stays in. With `swiftui`, a card tagged `ios` and `html` usually produces an HTML prototype that still has to be written in SwiftUI. Next.js counts as React, Expo and React Native count as each other. For slides and video, name the format or renderer (`pptx`, `remotion`) or leave it off.
- `--commercial` keeps MIT, Apache, BSD, ISC, CC0 and CC-BY. When the user did not raise licensing, leave it off and state the license instead. The repository's own LICENSE file has the last word.
- `--free` leaves out Skills that need an API key or a paid image or video model. Many Skills in `video` only write prompts for such a model, so this matters most there. It goes by flags and stack; an optional paid service may still be mentioned under `Avoid`.
- `--without` takes any stack or flag word: `blender`, `mcp`, `macos`.
- A query that names an excluded Skill prints a `!` notice above the results. Pass it on when the user was asking about that Skill; ordinary words sometimes coincide with a name.

## Search words that work

Keywords on the cards are bilingual. Mix both languages, plain words and technical names:

- less AI-looking: 去 AI 味, anti-ai-slop, non-generic
- parallax scroll: 视差滚动, 滚动叙事, scrollytelling
- micro-interactions: 微交互, hover, transition
- dashboard: 后台, 仪表盘, admin
- landing page: 落地页, 官网, hero
- mobile app: 手机 App, iOS, SwiftUI, Expo
- UI review: UI 质检, design review, audit, accessibility
- launch video: 发布会视频, 产品发布片, promo
- explainer: 讲解视频 · voiceover: 配音, TTS · sound effects: 音效, SFX
- slides: PPT, 可编辑 PPT, deck, pptx
- diagram: 架构图, 流程图, mermaid, excalidraw, draw.io
- paper figure: 论文图, 学术 · component library: 组件库, shadcn

Few hits: use broader words, or drop an option and check that limit on the cards. A brief with several needs ("voiceover and sound effects") gets one search each, and a need nothing covers is said plainly.

## The shortlist board

Use `scripts/build-pick-skill-board.py` to generate a self-contained offline board (`/tmp/stringers-pick-skill/board/index.html`) matching Stringers' other tool boards. It validates every picked slug against the tested library, embeds the with/without comparison screenshots or 60fps videos, and lets you write full project-specific rationales without URL-length truncation. Keep any online fallback link short (`https://stringers.io/skills/?pick=slug1,slug2,...`). `S skills board` remains available when a standalone web URL is specifically requested.
