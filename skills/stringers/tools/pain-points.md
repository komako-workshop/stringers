# `/pain-points` — what users keep asking for and nobody fixes

The user names a category, a direction or a few apps that earn. Out of real user reviews, find the product gaps that have stayed open for long, and tell apart: what everyone in this field must get right, what new rivals have taken already or users praise and don't pay for, and the one or two wedges still worth testing.

## What you have

`python3 <skill-dir>/scripts/pain-points.py <command> … --dir <folder>` — full answers land in `data/`, pictures in `evidence/`: look at them.

- `waves "<query>"` · `wave <key>` — proven niches and every player in them
- `apps "<query>" [--rev-min N]` — 2.6M+ apps by meaning; `apps "a|b" --sort newest [--rev-max 1000]` — by these very words: old leaders, newcomers, and those that stayed small
- `app <app>…` — income, launch, last 25 releases, prices, what else the publisher earns; `--grep "sync|share"` shows only the releases that speak of it
- `reviews <app>… [--country us,gb]` — up to 1,400 public reviews a country, no login, most telling first; `reviews all --grep "a|b"` counts who says it, since when, through which versions
- `screenshots <app>…` — icon and store pictures

Income is a third-party estimate; Stringers allows 50 calls a day without a key, reviews don't use them. More: [../references/data-layer.md](../references/data-layer.md). The web is yours too.

## What we learned

We read 1,500 reviews blind and traced 60 pairs of old and new apps:

- People call this "digging in 1★ reviews", yet 91% of 1★ is charges, crashes and venting. Long 3–4★ reviews (160+ characters) hold a product gap 38% of the time, 1★ 9%. 2★ and Google Play reviews with many thumbs are good too. In 1★, look for "it got worse", a rival's name, and prices or free limits: many new earners won by being less stingy than the leader.
- **Reviews prove that a pain is real, never that solving it pays.** The same pain has winners at hundreds of thousands a month and losers at a few hundred. What set them apart was the publisher: 45% of winners had other earning apps, none of the losers did. So no odds and no opportunity scores.
- Two things settle what a pain is worth. Has the original fixed it in recent releases? And who has gone for it already: those that made it and those that didn't, with launch, income, what else their publisher earns, and what people use outside the App Store. An app needs a year before it can count as one that didn't, while one at $10K a month or more has made it, however young; the report checks both.
- The reader needs to know whose users these are: say what the leaders under study earn. And "none of the old players fixed it" holds only once the free and unlimited products have been checked against it too.

## The bar

Write a deep, professional, richly illustrated report (with real screenshots, charts and verbatim user quotes) from which the user can decide which pain points are baseline table stakes, which are traps, and which 1–2 wedges are worth testing: real evidence, honest doubts, a judgement on each.

## Hand it over

Write `<folder>/pain-points.json` in the user's language and run `python3 <skill-dir>/scripts/pain-points-report.py <folder>`. `--help` has every field and block: reviews are quoted by id, and the rivals of a pain stand side by side. On a desktop it opens the report and prints its full path and `opened: yes|no`. In the chat, give a guide to it with a judgement of your own.
