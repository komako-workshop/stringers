# `/security-audit` — what a stranger could do to this app, before launch

The user is about to ship a mobile app, probably one an AI wrote most of, and worries about two things: a key leaking, and somebody reading their users' data. They want a short list they can act on today, in minutes. The first turn ends at that list: nothing in the project changes.

This covers the app and the backend folder next to it (Supabase, Firebase, server functions). It is not a penetration test and it does not replace [preflight.md](preflight.md), which is about App Review.

## Ground rules

- **Only this project, only by reading.** No request to the live app, its database, or its API, and no test login, even to confirm a finding. The code and rules are enough to say what is open.
- **Never open a file that holds secrets** (`.env`, `*.p8`, a service-account JSON, `git show` of an old one): its content would land in this chat. The scan reads them and prints only the first characters of each key. Copy those, never more. When a source line is itself the key, read the lines around it (offset and limit), not that line.
- Do not install or download a scanner.

## 1. Scan

`<skill-dir>` is the directory that holds `SKILL.md`. Run it once from the project root, the folder that holds both the app and its `supabase/` or `functions/`:

```bash
python3 <skill-dir>/scripts/stringer-security .
```

Exit code `2` means it found something critical; `1` is a real error, show it and stop. The output has four parts: findings, `READ THESE`, `CLEARED`, `NOT SEEN`.

## 2. Read what a scan cannot decide

Open every place under `READ THESE`, then answer these from the code. Each one is a file or two:

1. **Who decides that a user has paid?** Follow the paid check from the screen to its source. A flag saved on the phone that nothing re-checks against StoreKit / RevenueCat entitlements is a finding (refunds and expired plans stay unlocked, and the flag can be edited). A cache refreshed from entitlements on launch is not.
2. **Whose data does each server function touch?** With an admin key or the Admin SDK, rules do not apply. If the user id comes from the request body instead of the verified token, a caller can name anyone: say whose data they get.
3. **Does a purchase count without proof?** Look for an unlock on an unverified transaction, or an app that writes its own paid status to the database. Then check the honest path: does anything create the row the webhook updates? If not, a paying user is never recorded, and moving the check to the server locks them out.
4. **What do the flagged keys and rows really hold?** Diaries, passports and children's data are worse than a list of colours. Put it in the finding.

Confirm each scan finding by opening the line it names. If the code shows it is harmless, move it to "checked, fine" and say why. Findings you add need `file:line` from numbered output, like the rest. Stop there: no style remarks, no "consider adding", no theoretical attack that needs a stolen unlocked phone.

## 3. Report

Reply in the language of the request. Lead with the conclusion, keep each finding to three short lines, use no rule names or severity codes from the scan. The skeleton:

```text
Don't ship yet. 8 problems, 4 to fix before launch. The worst: anyone can read every user's diary.

Fix before launch
1. Anyone can read, change and delete every diary entry
   supabase/migrations/…_init.sql:9 · `entries` has no row level security
   Fix: switch it on and add owner-only policies (new migration)
2. …

Fix soon
…

Can wait
…

Checked, fine          one line each: what looks alarming and why it is not
Could not check        what lives only in a dashboard, and where to look
Only you can do        keys to revoke now, whatever you decide about the code
Which ones should I fix?
```

- **The title is the consequence**, in words a non-specialist understands: what a stranger can do, to whom. The mechanism goes on the second line.
- **Order by damage.** *Before launch*: a stranger or any free account can reach other people's data, or spend the owner's money, or holds a server key. *Soon*: users can give themselves paid features, a login token is stored unprotected, a key sits only in the repository or its history. *Can wait*: the rest. Move a scan finding up or down when what you read justifies it.
- **One problem, one number.** The same key in the bundle and in git history is one leak with two places: one finding, both places. Omit an empty group.
- **Short.** The whole report fits on two phone screens or so. Three lines per finding means three: details wait until the user picks it. One line per item in the last three sections.
- **"Checked, fine" matters.** Carry over every `CLEARED` line. A Supabase anon key or a Firebase config key is meant to ship; saying so saves the user from "fixing" it.
- **"Could not check" is not "safe".** Rules can differ from the files in the repository once somebody edits them in the dashboard; say it once.
- **Only you can do**: one line per leaked key: its first characters (or key id), which provider's dashboard, and that changing the code does not un-leak it. If the app is already in people's hands, revoking breaks the feature for installed versions until they update; say that so they can choose the moment.

## 4. Stop and ask

End by asking which numbers to fix, and wait. Edit nothing before the answer, even the one-line ones: a policy that is wrong in the other direction locks real users out.

## After the user answers

Fix only the approved numbers, smallest change that closes the hole, in this order: server side, database rules, then the app. The restraint rules in [../references/preflight.md](../references/preflight.md) Step 2 apply here too.

- **Before touching a rule, list what the app does with that table or path** (`grep` its name) and give each of those actions an owner policy. Closing the hole and breaking the save button is not a fix.
- **Supabase**: a new migration file; never edit one that may have run. Owner checks in both `using` and `with check`. For paid status, take the column away from the client (`revoke update`, then `grant update` on the harmless columns) and remove the app code that wrote it, or the next purchase throws.
- **Firebase**: the owner in the path or in a field, checked on the stored document for read / update / delete and on the incoming one for create. Queries must carry the same filter or they fail.
- **A key in the app**: move the call into a server function that reads the key from a server secret, verifies the user's token, takes the user id from it, and counts calls per user per day in a table only the server can write. Say what limit you chose. Then delete the key and its public variable name from the app; for the leftover line in `.env`, tell the user which line to delete.
- **Paid status**: ask StoreKit / RevenueCat entitlements on launch and after purchase; unlock only on a verified transaction. The server decides on what the store or its webhook told it.
- **Tokens**: if the Firebase or Supabase SDK already keeps the session, delete the extra copy instead of moving it. Otherwise Keychain / SecureStore. Clear the old value on next launch.
- **Keys and history**: never type a real key anywhere, and never rewrite git history. A revoked key in an old commit is harmless.

Do not deploy, push a migration, or run anything that reaches the live project. Then run the scan again and re-read your own diff once for a caller you broke.

Close with: which numbers are fixed (old count → new count), which are still open, and what only they can do, in the order that keeps the app working: create the new key and set the server secret, deploy functions and rules (give the exact commands), release the app, revoke the old key. If a leaked key can reach user data, revoking comes first. Say plainly what was not run: no device, no database.
