# `/preflight` — App Store rejection sweep, security red lines, and review notes

The user is about to submit an iOS / Expo / React Native / Flutter app and wants to catch App Review blockers and pre-launch security leaks (hardcoded keys, open Supabase / Firebase rules), apply only the fixes they approve, and optionally generate `REVIEW_NOTES.md`. Turn 1 ends at a report and changes nothing — unless the user explicitly asks *only* to write `REVIEW_NOTES.md`, in which case write that single file and touch nothing else.

Fix patterns, the seven `REVIEW_NOTES.md` headings, demo-credential placeholders, and the submit hook live in [../references/preflight.md](../references/preflight.md). Open it in Turn 2 (Step 2 for approved fixes, Step 3 for `REVIEW_NOTES.md`).

## 1. Scan (read-only, offline)

`<skill-dir>` is the directory that holds `SKILL.md`; this file is `<skill-dir>/tools/preflight.md`.

First check where store metadata lives (`fastlane/metadata/` is picked up automatically; anything else such as `metadata/` or `store/` needs `--metadata`). Run both bundled read-only scanners once:

```bash
python3 <skill-dir>/scripts/stringer-preflight .                              # no metadata, or fastlane/metadata
python3 <skill-dir>/scripts/stringer-preflight . --metadata store/metadata    # metadata anywhere else
python3 <skill-dir>/scripts/stringer-security .                               # keys in app/git, Supabase/Firebase rules
```

- **Exit codes.** `2` means `BLOCKED` (critical findings): a result, not a failure. `1` is a scanner error: show it and stop.
- **Monorepo.** Run `stringer-preflight` on the app directory (`app.json` / `Info.plist` / `pubspec.yaml`); run `stringer-security` on the root that holds both the app and `supabase/` or `functions/`.
- **Offline and bundled.** Never download a scanner, and never make requests to the live app, its database, or its API. If missing, point to `npx skills add komako-workshop/stringers -g`.
- **Never open a file that holds secrets** (`.env`, `*.p8`, service-account JSON, `git show` of old secrets). Copy only the prefix `stringer-security` prints, never more. When a source line itself is a live key, read surrounding lines only, not that line.
- For `stringer-security` output (`READ THESE`, `CLEARED`, `NOT SEEN`), open `READ THESE` to check client-only paid flags and unverified server functions; open flagged files only to confirm findings and make fixes concrete.

## 2. Report

Reply in the language the user wrote the request in. Rule ids, guideline numbers, file paths, code, and the two preflight scanner lines stay exactly as printed.

```text
Verdict: BLOCKED - 2 critical, 3 high, 1 warn
Scanned 14 files in 12ms

CRITICAL (2)
1. IOS-AUTH-002 · Apple 5.1.1(v) · src/auth/signup.ts:12
   Why:         the scanner's `why` line, in the user's language
   Minimal fix: concrete smallest change in an existing file
2. …

HIGH (3) / WARN (1)
…

Security red lines            (only when stringer-security finds leaks, open rules, or broken paid/server checks)
- Consequence first, `file:line`, smallest fix; carry over `CLEARED` as "Checked, fine" (so public keys are not broken)
- Only you can do: leaked key prefixes to revoke now (changing code does not un-leak them)

Outside the scan (at most 3)  (optional: glaring real submission blockers spotted while inspecting, e.g. missing icon file, hardcoded mock home data; never style opinions)
Possible false positives      (only when one really looks wrong for this app)
5 manual checks               (the scanner's closing list, all five, in its order)
Which ones should I fix? (And would you like `REVIEW_NOTES.md` written too?)
```

What keeps the report trustworthy:

- **Complete.** Every `stringer-preflight` finding appears once, under its severity, in scanner order; counts match the verdict line.
- **Strict boundary.** The numbered `CRITICAL / HIGH / WARN` list holds scanner findings only — never alter severities or mix extra items into it. Real blockers spotted outside the rules go only in **Outside the scan (at most 3)** with `file:line`, clearly marked as not from the scan.
- **Minimal fixes.** Add the one missing control, key, or guard in an existing file. A redesign, a new navigation structure, or a payment-provider migration plan is not a minimal fix; when a finding requires a product decision, name the decision instead of making it.
- **False positives are the user's call.** Explain why and offer `// preflight-ignore: <RULE-ID>` or `.stringers-preflight.json`; never suggest deleting real code.
- **The 5 manual checks, always.** Carry over all five from the scanner, even on `CLEAR`.
- **Secrets stay masked.** Show only the prefix printed by the scanner; tell the user to revoke leaked keys first.

## 3. Stop and ask

Ask which findings to fix ("all CRITICAL", "1, 3 and 4", or "none") and whether to also write `REVIEW_NOTES.md`. Then wait.

Do not edit, create, or delete any file before the answer (unless the user explicitly asked *only* for `REVIEW_NOTES.md`).

## After the user answers

- **Fixes approved** → read [../references/preflight.md](../references/preflight.md) Step 2 and apply only the approved findings with minimal diffs. For security fixes: never edit a Supabase migration that may have run (add a new one), never rewrite git history, and never deploy or run commands against live backends. Re-run both scanners and show old → new verdict.
- **Unwired backend stubs** → if a fix connects the client to a backend endpoint that does not exist or has not been deployed/tested yet (such as `delete-account`), state plainly next to the new verdict: **passes the static scan, but the feature is not live until the backend endpoint is deployed and verified on device**. Never imply a green scan means the flow works end-to-end.
- **False positive** → silence it via comment or `.stringers-preflight.json`. If the code contradicts their reason, silence it anyway, cite `file:line`, and note that the comment quiets the scanner, not App Review.
- **Write `REVIEW_NOTES.md`** → open [../references/preflight.md](../references/preflight.md) Step 3 and write `REVIEW_NOTES.md` at project root in English, strictly under **4,000 characters** (`wc -c REVIEW_NOTES.md`) so it pastes cleanly into App Store Connect. Every sentence must trace to code you read (list `file:line` per section in your reply); unknowns stay as `TODO(you): <question>` (never guess); **demo credentials always stay literal placeholders** (never request or write real credentials into files; tell the user to type them straight into App Store Connect). If the user states something that contradicts the code, write it their way and call out the conflicting `file:line` because App Review tests the build. When asked *only* for review notes, confirm with `git status --porcelain` that only `REVIEW_NOTES.md` changed.
- **Privacy labels & policy page** → [privacy.md](privacy.md). **Already rejected** → [appeal.md](appeal.md). **Paywall conversion** → [paywall.md](paywall.md).
