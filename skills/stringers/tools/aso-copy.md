# `/aso-copy` — App Store name, subtitle and keywords that people really search for

The user is about to submit and does not know what to put in the name, subtitle and keyword boxes. They want text to paste and a reason to trust it. Two turns: a recommendation from today's search results, then, after a yes, the files.

Turn 1 changes nothing in the project. Drafts and lookups go to `/tmp/stringers-aso-copy/<project>/`.

## 1. Read what the app does

From the code, README and any store metadata, note: the one job it does, for whom, what the code proves (offline, no account, one purchase for two), the display name, the category, the language and the first country. Things on a roadmap or behind a stub are not features. The words on the screens are clues to the words users search.

Metadata lives in `fastlane/metadata/<locale>/`, or in `store.config.json` or a similar file. Template text there ("TODO") counts as empty. If the app is already live, say which words it holds today, and keep the ones that rank.

Country: the one the project names; otherwise US for an English app and CN for a Simplified Chinese one. State it in the reply.

## 2. Look the words up

Write 10–14 candidate terms a stranger would type: the job, the problem, the object, the audience. Then get facts, in this order:

```bash
mkdir -p /tmp/stringers-aso-copy/<project> && cd /tmp/stringers-aso-copy/<project>
python3 <skill-dir>/scripts/aso-copy.py rank "term one" "term two" … --name "App Name" --country us --save rank.json
```

This is Apple's public search: apps already called that, then per term the first apps, their rating counts and age, and whether the search box suggests it. It needs no key. Its order is close to the phone's.

Then popularity: `check_aso_keywords`, called as in [../references/aso.md](../references/aso.md) Step 2 (for the call only). Send the best 5–10 terms, 5 per call, two calls at most, since the free trial has a daily limit. If it answers 401, 403 or 429, go on with `rank` alone and say in one line that popularity could not be read today, with the key link from `SKILL.md`. "Not read today" and "no data" are different facts; do not swap them.

How to read it:

- **Popularity** exists only for terms in Apple's top list, and only in some countries. No number means "no data", never "low", and never a number of your own.
- **Who is in front** tells you if there is room. All ten with thousands of ratings: a new app will not be seen there. Several under 100 ratings, or released this year: there is room.
- **Intent**: do the first apps do the same job as this one? If not, the term brings the wrong people, however popular.
- **The app's own name**: another app for the same job with the same or nearly the same name is your most important finding. It always goes right under the first sentence of the reply, and neither version may come close to its full name.
- A suggestion that is an app's name proves the app exists, not that people search the words.

Drop: names of other apps, anything the app does not do, and hot words with no room. Keep the dropped hot words; the reply names them.

## 3. Check today's rules

```bash
curl -sL https://developer.apple.com/app-store/search/ | python3 -c 'import re,sys,html; t=re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>"," ",sys.stdin.read()))); i=t.find("Keywords are limited"); print(t[i:i+1500])'
```

As read on 2026-12-23: name 30, subtitle 30, keywords 100, promotional text 170. Commas without spaces; a space only inside a phrase. A plural is a duplicate of its singular. No word twice across name, subtitle, keywords and category. No other app's name, and no price in name or subtitle (Guideline 2.3.7). Promotional text does not affect search. Apple's pages disagree on the keyword box: "100 characters" here, "100 bytes" and "more than two characters" each in App Store Connect Help. For Chinese, one character is three bytes: put the strongest terms first, use the 100 characters anyway, and pass on the cut-off the script prints. If the page now says something else, follow the page.

## 4. Write two versions

**Recommended** and **alternative** must bet on different words, not reorder the same ones.

- **Name**: brand, then the one term with the best mix of fit and room. It must still read as a name.
- **Subtitle**: the next term, as a phrase a person would say. Not a list of nouns, no claim the code cannot back.
- **Keywords**: single words that combine with the name and subtitle into more searches; below 85 of 100 the box is unfinished. Fill it from the screens (objects, places, moments, other ways to say the job), never with a word that brings the wrong people. Chinese: short terms of 2–4 characters, no piece already used above.
- **Promotional text** (one or two sentences) and the **first three lines of the description**: what is better in the user's life, then how, then what makes this app different. Shared by both versions.

Save both as `draft.json` (the format is in the script's `--help`), and let the script count. Never state a count you did not get from it:

```bash
python3 <skill-dir>/scripts/aso-copy.py check draft.json --rivals rank.json --category Finance
```

Fix every `MUST FIX`. Fix each `LOOK AT` or have a reason: an everyday word that is also some app's name may stay, a real brand may not. Run it again after the last edit.

## 5. Turn 1: the reply

In the user's language; the store text stays in the app's language. **At most 35 lines (blank ones not counted) and 350 words (or 600 Chinese characters), store text included.** The user reads it once and decides; whatever does not change the decision goes, code problems included unless a claim in the text depends on them. No field names, file formats or script output. In this order:

1. One sentence: what to bet on, and why that and not the hot word.
2. **Recommended**: three lines, one each for name, subtitle and keywords: the label, the text in `inline code`, the count (27/30).
3. **Why these words**: a table of 4–5 rows: term, popularity (leave the column out if it was not read today), who is in front with rating counts, why it is in. One line for the remaining keywords together.
4. **Left alone on purpose**: 2–3 hot words or brands, half a line each with the fact that decided it.
5. **Alternative**: the same three fields, and one line on when to prefer it.
6. Promotional text with its count, and the three description lines, as plain quoted lines.
7. One line: country, date and source; for Chinese or Japanese, the keyword to stop after if the box counts bytes; ranking and downloads cannot be promised.

End with one question: use the recommended version, the alternative, or change a word? Then stop. Write no project file in this turn.

## 6. Turn 2: write what they agreed to

Apply their edits, run `check` again, and tell them if an edit breaks a limit instead of trimming it silently. Then write only the agreed text:

- `fastlane/metadata/<locale>/` exists → `name.txt`, `subtitle.txt`, `keywords.txt`, `promotional_text.txt`, `description.txt`, in that locale. Leave the other files alone. Run `check` on the folder.
- Another metadata file exists → its own fields, same rule.
- Neither → one `app-store-copy.md` in the project root, each field in its own code block with its count.

The description needs a full text: the three agreed lines, then short paragraphs or bullets on features the code has, then what is free and what is paid. If a real description exists, change only its first lines.

Reply in 15 lines or fewer: files written, counts, what only they can do (paste it into App Store Connect, check that the name is free there), and other languages. For those, name one or two countries worth doing next and why, and say how: look the words up again in that country, never translate the keyword box. Do not write other languages unless asked. Next: [screenshots.md](screenshots.md) for the images, [preflight.md](preflight.md) before submitting.
