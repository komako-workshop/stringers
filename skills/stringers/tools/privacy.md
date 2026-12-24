# `/privacy` — privacy policy and App Store privacy labels, from what the code really does

The user is about to submit and has to fill in App Store Connect's App Privacy page and give a privacy policy URL. They do not know what counts as "collecting". They want three things they can use as they are: what to tick, a policy page to put online, and the privacy manifest the build is missing. A wrong answer hurts both ways: a missed item is a false statement to Apple and to users, an invented one scares people off.

Two rounds. Round one reads and asks. Round two writes. Definitions, what each SDK sends, and the file format are in [../references/privacy.md](../references/privacy.md); read it now. The checker is `<skill-dir>/scripts/privacy-kit.py`, where `<skill-dir>` holds `SKILL.md`; it is offline and only `build` writes into the project.

## 1. Find out what leaves the device

```bash
python3 <skill-dir>/scripts/privacy-kit.py scan .          # SDKs in use, SDKs only installed, every line that can send data
python3 <skill-dir>/scripts/stringer-preflight .           # required reason APIs, missing manifest, tracking setup
curl -sL https://developer.apple.com/app-store/app-privacy-details/ -o /tmp/apple-privacy.html      # today's types and rules
```

Then read the code, all of it when the app is small. For every line the scan printed, answer: what exactly is in it, who receives it, how long can they read it, is an account id attached. Follow data past the first hop: a server function in the repo that forwards a photo and a body weight to an AI API is two more facts. Read the database schema: each user column is a collected thing.

Open the official page of each SDK in use (links in the reference) and compare it with the setup in this project. The code wins over the SDK's default: `setUser({email})` makes crash data linked, whatever its own manifest says.

Four places people get caught:

- **Installed or commented out is not collected.** Name an unused package once as something to remove.
- **A permission is not collection.** Camera, photos or location used only on the device stays off the label.
- **What the vendor adds.** Country from an IP address appears in no source file.
- **What "delete" leaves behind.** Read the deletion code and the schema: which tables, stored files and outside services does it not reach? The policy may only promise what it does.

Write a fresh inventory to `/tmp/privacy-<app>.json` (overwrite one left from an earlier run without reading it) and run the check until it is clean. A complaint about a line that really sends nothing goes in `skipped` with the reason; never cite a line to silence it.

```bash
python3 <skill-dir>/scripts/privacy-kit.py check /tmp/privacy-<app>.json .
```

## 2. First reply, then stop

Nothing in the project has changed yet. Reply in the language the user wrote in, answer first. Hard limit: 40 lines and 1,500 characters in Chinese, paths included (700 words in English), half that when nothing is collected. Count before sending; cut words, not rows.

1. **The answer in one line**: "Tick 12 of Apple's data types, 11 linked to the user, none for tracking", or "Choose *Data Not Collected*".
2. **One table**, every Apple type under the name the user sees in App Store Connect (`privacy-kit.py types` lists the Chinese and English ones), what it is in this app, who gets it, one `file:line`. Types with the same receiver and source share a row (crash, performance and diagnostics to Sentry are one). Mark rows that come from an SDK's official page instead of the code. Say linked / not linked once above the table and only mark the exceptions. If tracking is "no" throughout, say it once above the table. Nothing collected means no table, just two or three lines on what looks like collection and why it is not.
3. **What is missing**: manifest and reason codes, in one or two lines.
4. **What the policy will have to admit** (at most 3, one sentence each): things in the code a user would mind, such as files that survive account deletion, or data sent to an AI company with no consent screen. Give `file:line`; do not fix them.
5. **3–5 questions, all at once, numbered**, each answerable in a few words, with your default where one is safe. Only what the code cannot tell: name and contact email for the policy, how long data is kept, countries and languages, whether children use it, vendor settings that change an answer (AI log retention, GeoIP).

End with: this is not legal advice. Add one line, only if it applies, that children, health data or EU users are a reason to have someone qualified read it. Then wait.

## 3. After the answers: write, build, check

Put the policy text in the inventory and build. This writes `privacy/privacy-policy.html` (one self-contained page, languages switch at the top) and `privacy/app-store-labels.html` (what to click, plus a preview of the store page).

```bash
python3 <skill-dir>/scripts/privacy-kit.py build /tmp/privacy-<app>.json .
```

**The policy** covers what 5.1.1(i) asks: what is collected and how, every use, who receives it, how long it is kept, how to delete it or take back consent, contact. Short sentences a user can read in three minutes.

- Every sentence traces to the code, a vendor page, or the user's answer. Name each receiving company and what it gets.
- No promises on the user's behalf. "We never sell your data", "encrypted", "deleted within 30 days", "you can request a copy", "we answer within…" go in only if the code shows it or they said it. Need one? Ask.
- 5.1.1(i) also wants a statement that third parties protect data equally. Only the user can confirm that, so raise it in the reply.
- Describe deletion as the code does it: say what stays and how to have it removed by email.
- An app that collects nothing gets a policy of half a page. Do not pad it with services it does not use.
- No file names, no type names, no TODO in the page. An unanswered question is asked again, not left as a blank.

**The manifest**: add it only if it is missing or incomplete; keep entries already there. `privacy-kit.py manifest` prints it.

- Native: `PrivacyInfo.xcprivacy` in the app's folder, and one for each extension that uses such an API (`manifest --extension UserDefaults=1C8F.1`). If the Xcode project does not pick up new files by itself, tell the user to tick the target.
- Expo: merge the `--expo` output into `app.json` under `expo.ios`, including the reasons its packages need. No loose file.

Then open the policy page yourself if a browser is at hand, run `git status --porcelain`, and make sure only `privacy/` and the manifest changed. Do not touch app code, and do not publish: no deploy, no push, no App Store Connect.

## 4. Second reply

At most 25 lines:

1. The files, one line each on what to do with it.
2. What the policy says that they should read twice: the uncomfortable parts, and anything taken from their answers.
3. What only they can do, in order: put the page online, paste the URL into App Store Connect **and** link it inside the app (say whether the app has a link today and where), click through the labels.
4. If they named countries: any AI vendor in the code that does not serve one of them, checked on its own supported-countries page.
5. What you did not check: vendor dashboards, the built archive (Xcode's Generate Privacy Report shows what the SDKs declare).
6. Not legal advice, once.

## Later

- **"I do not want to declare X"**: the label is theirs, but say what the code sends, with `file:line`; the honest way out is to remove that call. Offer it as a separate change.
- **A new SDK or feature**: run round one again and report only what changed. The label can be edited without a new build.
- **Code fixes** (consent screen, a complete deletion) are [preflight.md](preflight.md) and [security-audit.md](security-audit.md) work.
