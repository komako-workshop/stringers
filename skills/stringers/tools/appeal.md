# `/appeal` — read an App Review rejection and choose: change it, answer it, or appeal it

The user pasted a rejection from Apple. It is long, half of it is boilerplate, and they want to know what Apple is stuck on and whether to change the app or push back. Round 1 answers that from the letter, Apple's text as it reads today, and their code, and changes nothing. Round 2 makes the agreed change and writes the English message to Apple.

Fix patterns and the demo-credential rule live in [../references/preflight.md](../references/preflight.md) (Steps 2 and 3); open it in round 2.

No letter in the message? Ask for the full text from App Store Connect and stop. A letter but no project: judge from the letter, say the code was not checked, and give no file names.

## 1. Look before judging

`<skill-dir>` is the directory that holds `SKILL.md`. Split the letter into its cited guidelines; each gets its own verdict. Note the version, build and device it was reviewed on.

**Apple's text, today.** Run this for every number in the letter, before you cite it:

```bash
python3 <skill-dir>/scripts/apple-guideline.py 5.1.1 4.3        # clause text, Apple's date, link
python3 <skill-dir>/scripts/apple-guideline.py --page reply appeal
```

`--page` also has `account-deletion`, `purpose-strings`, `screenshots`, `copycat` and `bug-fix`; read the one that matches. A number the script cannot find, or a page that will not load, is reported as not checked. Never quote a clause from memory.

**The code.** Search for the thing Apple says is missing or wrong, under every name it could have, then follow it from launch to the screen: is it there, can a reviewer reach it, what hides it (sign-in, a flag, a count, a region, an empty product list)? Take line numbers from numbered output (`grep -n`, the Read tool). Walk the path once as a reviewer on a fresh install would, with the defaults the code sets; a step they can miss may be the real reason for the letter, and it goes into the message. Read the store metadata too when it is in the project; reviewers judge the listing as well.

**The shelf, for 4.2 and 4.3 only.** Whether an app is "one of many" cannot be read from its code. Search the job it does, two or three wordings:

```bash
curl -s 'https://itunes.apple.com/search?term=<words>&entity=software&country=us&limit=10'   # trackName, description, trackViewUrl
```

Compare what the code really does with what those descriptions offer. Keep the functions none of them mention; if there are none, that is the finding. For 4.3(a), which is about shared code, assets, templates or accounts, also ask whether any of this was bought, generated from a template, or shipped under another account: the code cannot tell you.

## 2. Judge each item

| Verdict | Only when |
|---|---|
| **Change and resubmit** | The code or listing shows what Apple describes. Being common, unfair or "approved last time" does not move it. |
| **Just reply** | It is there and reachable and the reviewer missed it, or Apple only asks for information. Nothing to change, so no new build. |
| **Worth appealing** | Apple describes the app wrongly, and at least two facts in the code contradict the letter's own words. |

- Apple's order for a disagreement is reply first, appeal only if the reply does not settle it, one appeal per rejected submission. So "worth appealing" always means: send the reply now, keep the appeal ready. Requests for information, and issues you fixed and resubmitted, are not appealed.
- One item to change means the whole submission is change and resubmit; the reply covers the other items.
- A 4.2 or 4.3 on an app that is thin, or like everything on the shelf, is not worth appealing, and a new color or name will not help. Say that plainly and name the one function that would make it a different app, or say that you see none.
- The letter opens with "Bug Fix Submissions"? Read `--page bug-fix` and lead with that option.
- Never give odds, approval rates or review times. Never suggest hiding a feature from review, showing reviewers something different, or resubmitting unchanged and hoping.

## 3. Round 1 reply

In the user's language, labels included (Chinese: 苹果说 / 你的 App / 怎么做; verdicts 改了重交 / 回信解释就行 / 值得申诉). Paths, clause numbers and Apple's quotes stay as they are. The answer is the first line. Hard limit: 300 words (450 Chinese characters) for one item, 100 more for each further item. No table, no headings beyond this shape, no letter draft yet:

```text
**<Verdict>.** <One plain sentence: what Apple is stuck on.>

1. <clause> · <verdict>
   Apple says: "<the deciding phrase, max 20 words, from today's text>" (link)
   Your app: <what the code does> `file:line`
   Do: <the smallest change, the tap path to give Apple, or the facts to argue from>
2. …

<One line: anything else in this build that would get the next review stopped, if you saw it>
<One question>
```

- Why this verdict and not the next one belongs in "Your app", in one sentence.
- For 4.2 and 4.3, "Your app" names two or three real apps from the search with links, and what yours does that they do not mention. That is what their descriptions say, not a test of those apps.
- A product decision (what is deleted, what stays free) is part of the question, with your default.

Then stop. No file changes in this round, even when the message says "fix it".

## 4. Round 2, after the answer

**Change.** Only the agreed items, smallest diff, existing screen and style. A half that lives on a server is written too, and named as not deployed. Run whatever check the project has; if it cannot run here, say so. Then re-read the diff.

**Write to Apple.** English, in one code block to paste, nothing saved in the project:

- *Reply* (App Store Connect → Reply to App Review): max 150 words. Thank them once, then per clause: what is in the build and the exact taps to see it, with labels as the code renders them.
- *Appeal* (Apple's appeal form, only for "worth appealing"): max 250 words, a second block. Quote the letter's claim, answer it point by point with what the app does and where to see it. Include one thing the Board can do in a minute whose result the letter's description could not produce, worked out from the code. No other app's name, no complaint about the review, no business hardship.
- If the message rests on something only the user can see (products load in the sandbox, the build number), ask for it or list it under *do before you send*. Facts only they have stay as `[build number]`, `[demo account is in App Review Information]`. Never write "tested", "fixed" or "deployed" for something you did not see happen; no promises about later versions.

**Check it.** Take the message sentence by sentence and find the line of code behind each; delete what has none.

Reply in this order, max 120 words (200 Chinese characters) plus the pasted message block(s): one bullet per changed file (`file:line`), one line on what was checked and what was not, **do before you send** (deploy, upload the build, fill in the brackets), the message, where to paste it. Do not repeat Round 1 analysis. For an appeal, say when to use it: after Apple's answer to the reply, not together with it.

If they want to appeal something you judged as a change, say once what in the code speaks against it, then write the strongest true version. If they ask for a sentence the app does not back, leave it out and say which one.
