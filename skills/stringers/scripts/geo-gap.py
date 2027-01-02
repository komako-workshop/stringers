#!/usr/bin/env python3
"""A box of data for finding apps worth taking from one language market to another. It looks things up and decides nothing.

    python3 geo-gap.py pool --summary --dir DIR                         # what Stringers has checked already, 2,392 market cells: by country and track, the best ones, what it taught
    python3 geo-gap.py pool --target jp --tier B,C --dir DIR            # the openings in Japan, best first [--track wave_2geo] [--limit 30]; without --target in all nine markets
    python3 geo-gap.py pool --q "宠物|dog" --target de --dir DIR          # openings, traps (who holds them) and drop-outs with these words; then: pool --item <id>, one in full
    python3 geo-gap.py pool --crowded --target kr --dir DIR             # what looks open there and is taken
    python3 geo-gap.py waves "pregnancy tracker" --dir DIR              # proven niches, searched by meaning; then: wave <key>, every player in one
    python3 geo-gap.py apps "scan a plant" --rev-min 20000 --dir DIR    # 2.6M+ apps by name or meaning [--recent-days N] [--limit 30]
    python3 geo-gap.py apps "薬|お薬手帳" --scope all --dir DIR             # and every charted app with these very words, in any language, biggest first
    python3 geo-gap.py countries ios_6738537088 --dir DIR               # one iOS app in US JP KR TW CN DE FR BR VN ES: ratings, chart places, languages, whether its page is translated
    python3 geo-gap.py aso "編み物,編み図" --country jp --dir DIR           # does that country search for it, and the ten apps its App Store really answers with
    python3 geo-gap.py app ios_1055947417 --country jp --dir DIR        # one app in full, read in that country's store: description, prices there, its users' newest 1-2 star reviews,
                                                                        # real paywall screens where captured, longest-running Meta ads
    python3 geo-gap.py social meta_ads_search --arg query="編み物 アプリ" --arg country=JP --dir DIR     # ads and posts of today, free key needed, 25 credits per DIR
    python3 geo-gap.py playbooks "localization"                         # how-to guides with real figures; then: playbook <slug> [--section WORDS]

DIR is one folder for the whole job: full answers in DIR/data/, pictures in DIR/evidence/, every call in DIR/trace.jsonl. Several agents may share
it: --by NAME notes who asked. Calls to Apple are spaced out and kept for a day in DIR/data/.apple/.

Revenue is a third-party estimate of store income, worldwide unless a line says otherwise. "≤" is a ceiling, not income. Ratings are those of the
named country. The pool is updated daily; it comes from GEO_GAPS_POOL_URL (default: Stringers) and is kept for a day. Standard library only. Exit codes: 0 ok, 2 bad input or network, 3 a key is needed or the quota is used up.
"""
import argparse
import concurrent.futures
import hashlib
import http.client
import importlib.util
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))


def sibling(name):
    """A script next to this one as a module: their names have hyphens."""
    spec = importlib.util.spec_from_file_location(re.sub(r'\W', '_', name[:-3]), os.path.join(HERE, name))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def die(message, code=2):
    print('geo-gap.py: ' + message, file=sys.stderr)
    sys.exit(code)


angle = sibling('angle.py')              # the same lookups, digests, trace and budget
tool, kit, birds, money, one_line, ask, FOUND = angle.tool, angle.kit, angle.birds, angle.money, angle.one_line, angle.ask, angle.FOUND
angle.die = tool.die = kit.die = angle.waves.die = birds.die = die
tool.ROOM.update({'pool': 36000, 'countries': 9000, 'aso': 20000})
POOL_URL = os.environ.get('GEO_GAPS_POOL_URL') or 'https://stringers.io/appdb/geo-gaps-pool.json'        # or the path of a copy
TRACKS = {'wave_2geo': 'earns in several languages already', 'untranslated_leak': 'untranslated, yet rated there by itself', 'sunset_window': 'the old favourite is no longer updated'}
TRACK_OF = {'wave': 'wave_2geo', 'leak': 'untranslated_leak', 'sunset': 'sunset_window'}
MARKETS = {'us': 'US', 'jp': 'Japan', 'kr': 'Korea', 'tw': 'Taiwan', 'cn': 'Mainland China', 'de': 'Germany', 'fr': 'France', 'br': 'Brazil', 'vn': 'Vietnam', 'es': 'Spain'}
TONGUE = {'jp': 'JA', 'kr': 'KO', 'tw': 'ZH', 'cn': 'ZH', 'de': 'DE', 'fr': 'FR', 'br': 'PT', 'vn': 'VI', 'es': 'ES', 'us': 'EN'}
SCRIPT = {'jp': r'[\u3040-\u30ff]', 'kr': r'[\uac00-\ud7af]', 'tw': r'[\u4e00-\u9fff]', 'cn': r'[\u4e00-\u9fff]'}
DAY = 86400
TERMS = 10                               # search words one run of `aso` looks up; the rest are named, never dropped in silence


SPENT = []                               # the Stringers calls of today are used up


def unhindered(call):
    """kit.stringers for the commands that live mostly on Apple's own pages: when the Stringers quota is used up they go on without its half."""
    def run(name, args):
        if SPENT:
            return None
        try:
            return call(name, args)
        except SystemExit as exc:
            if exc.code != 3:
                raise
            SPENT.append(name)
    return run


def half(text):
    """Say what is missing, so that nobody reads it as "none"."""
    return text + '\n\n! The Stringers calls of today are used up: income, search heat, research, paywall captures and ads are missing above, which is not "none". All the rest comes from Apple. `pool` needs no calls' if SPENT else text


# ---------------------------------------------------------------- Apple, politely

def apple(what, url, gap=0.7):
    """One page of Apple's public store, kept for a day. Agents sharing the folder start their calls `gap` seconds apart, host by host; the lock only hands out turns, so a slow page holds nobody up."""
    shelf = os.path.join(kit.OUT, 'data', '.apple')
    os.makedirs(shelf, exist_ok=True)
    path, clock = os.path.join(shelf, hashlib.sha256(url.encode()).hexdigest()[:20]), os.path.join(shelf, 'next-' + urllib.parse.urlsplit(url).netloc)

    def kept():
        if os.path.exists(path) and time.time() - os.path.getmtime(path) < DAY:
            with open(path, encoding='utf-8') as f:
                return f.read()

    def turn(busy):
        """Wait for the next free start and book `busy` seconds after it."""
        with kit.locked('apple'):
            try:
                with open(clock) as f:
                    start = max(time.time(), min(float(f.read()), time.time() + 300))
            except (OSError, ValueError):
                start = time.time()
            with open(clock, 'w') as f:
                f.write(repr(start + busy))
        time.sleep(max(0, start - time.time()))

    def fetch():
        for pause in (15, 40, None):
            turn(gap)
            text = kept()                            # another agent may have brought it meanwhile
            if text is not None:
                return text, {'cached': True}
            try:
                return kit.fetch_bytes(url).decode('utf-8', 'replace'), {}
            except urllib.error.HTTPError as exc:
                if exc.code not in (403, 429, 502, 503) or pause is None:
                    raise
                turn(pause)                          # Apple asks for a breather: everybody takes it
            except (http.client.HTTPException, OSError) as exc:      # the line broke in the middle of a page
                if pause is None:
                    raise OSError(type(exc).__name__) from exc
    text = kept()
    if text is not None:
        return text
    text = kit.logged('store', 'apple', what, fetch)
    if text:
        spare = '%s.%d-%d' % (path, os.getpid(), time.time_ns())
        with open(spare, 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(spare, path)
    return text


def side_by_side(run, items):
    """[run(item)] in order. apple() still spaces the calls out."""
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        return list(ex.map(run, items))


def facts(ids, country):
    """{id: what the store of this country says} for up to 50 ids; None when it could not be read."""
    text = apple('lookup of %d apps, %s' % (len(ids), country), birds.LOOKUP + urllib.parse.urlencode({'id': ','.join(ids), 'country': country, 'entity': 'software'}))
    return None if text is None else {str(r['trackId']): r for r in kit.as_json(text).get('results') or [] if r.get('kind') == 'software'}


def faces(found):
    """evidence/icons/ios_<id>.jpg of {id: what the store says}: the address is in the answer already, so Apple is not asked again."""
    jobs = {'ios_' + i: f['artworkUrl512'] for i, f in found.items() if f.get('artworkUrl512')}
    kit.save_images([([kit.sized(url, '128x128')], 'icons', key) for key, url in jobs.items() if not os.path.exists(os.path.join(kit.OUT, 'evidence', 'icons', key + '.jpg'))])


def grossing(genre, country):
    """{id: place} on the top grossing chart of a category in a country, the first 100."""
    text = apple('grossing chart %s, %s' % (genre, country), 'https://itunes.apple.com/%s/rss/topgrossingapplications/limit=100/genre=%s/json' % (country, genre))
    rows = (kit.as_json(text).get('feed') or {}).get('entry') or []
    return {r['id']['attributes']['im:id']: n for n, r in enumerate(rows if isinstance(rows, list) else [rows], 1)} if text else None


def translated(fact, country, home=None):
    """What language the store page of a country is in, as far as its letters and the US page tell."""
    page = '%s\n%s' % (fact.get('trackName') or '', fact.get('description') or '')
    if country in SCRIPT:
        share = len(re.findall(SCRIPT[country], page)) / max(1, len(re.findall(r'\w', page)))
        if country in ('tw', 'cn') and re.search(SCRIPT['jp'], page):
            share = 0
        return 'page in the local language' if share > .15 else 'page NOT in the local language'
    if home and (fact.get('description') or '') == (home.get('description') or ''):
        return 'page NOT translated, same text as in the US' if country != 'us' else ''
    words = {'de': r'\b(?:und|der|die|mit|für|deine?)\b', 'fr': r'\b(?:les|des|une|vous|votre|pour)\b', 'br': r'\b(?:você|seu|sua|com|para|não)\b', 'es': r'\b(?:los|las|una|para|con|tus?)\b', 'us': r'\b(?:the|and|your|with|for)\b', 'vn': r'\b(?:và|của|cho|với|các|bạn|không|những)\b'}.get(country)
    if not words:
        return ''
    return 'page in the local language' if len(re.findall(words, page, re.I)) > 6 else 'page NOT in the local language'


def spoken(fact):
    langs = fact.get('languageCodesISO2A') or []
    return ','.join(sorted(set(langs))[:40]) or '?'


# ---------------------------------------------------------------- the pool: what has been checked already

def the_pool():
    """(pool, remark): the whole library, kept for a day in DIR/data/.pool-v2.json. A copy that is older serves when the net does not."""
    shelf = os.path.join(kit.OUT, 'data', '.pool-v2.json')
    age = time.time() - os.path.getmtime(shelf) if os.path.exists(shelf) else None
    remark = ''
    if age is None or age > DAY:
        try:
            raw = kit.fetch_bytes(POOL_URL, timeout=60) if '://' in POOL_URL else open(POOL_URL, 'rb').read()
            if not json.loads(raw.decode('utf-8')).get('open'):
                raise ValueError('no opportunities in it')
            keep(shelf, raw)
        except (OSError, ValueError, http.client.HTTPException) as exc:
            if age is None:
                die('the pool could not be read from %s (%s). Every other command works without it' % (POOL_URL, exc))
            remark = 'The pool could not be refreshed (%s): this is the copy of %s' % (type(exc).__name__, time.strftime('%Y-%m-%d %H:%M', time.localtime(time.time() - age)))
    with open(shelf, encoding='utf-8') as f:
        return json.load(f), remark


def keep(path, raw):
    spare = '%s.%d' % (path, os.getpid())
    with open(spare, 'wb') as f:
        f.write(raw)
    os.replace(spare, path)


def matcher(q):
    """(test, loose test) for --q. "a b|c" means both a and b, or c. The loose one asks for most of the letter pairs: 修图 finds 图片修图, 宠物训练 finds 训练宠物."""
    wanted = [x.split() for x in re.split(r'[|,，]', (q or '').lower()) if x.strip()]
    pairs = [[w for w in re.findall(r'[a-z0-9]{2,}', x)] + [c[i:i + 2] for c in re.findall(r'[\u3040-\u9fff\uac00-\ud7af]{2,}', x) for i in range(len(c) - 1)] for x in (' '.join(w) for w in wanted)]
    return (lambda text: any(all(w in text for w in words) for words in wanted)), (lambda text: any(p and sum(w in text for w in p) >= max(1, .6 * len(p)) for p in pairs))


def pool_line(o, here):
    """One opportunity in a list."""
    alike = sorted((r for r in o['rivals'] if r[2]), key=lambda r: -(r[3] or 0))
    strong = '; '.join('%s [%s] %s ratings' % (one_line(r[1], 30), r[0], format(r[3] or 0, ',')) for r in alike[:3]) + (' and %d more' % (len(alike) - 3) if len(alike) > 3 else '') or 'none found for this very wedge'
    return ['', '## [%s] %s%s' % (o['tier'], o['title'], '' if here else ', in ' + MARKETS[o['cc']]),
            'id %s | priority %s | %s, %s | checked %s%s' % (o['id'], o['pri'], TRACKS[o['track']], o['cat'], o['verified_at'], ', OVERDUE: check again' if o['refresh_at'] < time.strftime('%Y-%m-%d') else ''),
            'for: ' + one_line(o['slice'], 110), 'original: %s [%s] %s a month worldwide | %s' % (one_line(o['origin']['name'], 40), o['origin']['key'], money(o['origin']['rev']) if o['origin']['rev'] else '?', one_line(o['signal'], 130)),
            'demand: ' + one_line(o['demand'], 150), 'same wedge there: ' + strong, 'risk: ' + one_line(o['risk'], 110)] + (['note: ' + o['note']] if o.get('note') else [])


def trap_line(x, here):
    return '- %s%s: %s%s | tempting because of %s [%s], %s a month | %s' % (x['title'], '' if here else ' in ' + MARKETS[x['cc']], one_line(x['occupied_by_zh'], 260), ' | does it all outside the store: ' + ', '.join(x['full_subs']) if x.get('full_subs') else '',
                                                             one_line(x['origin'][1], 34), x['origin'][0], money(x['origin'][2]) if x['origin'][2] else '?', x['id'])


def cmd_pool(a):
    """The library of checked market cells: openings, traps, and what the first screen threw out."""
    pool, remark = the_pool()
    meta, out = pool['meta'], [remark] if remark else []
    a.query = ' '.join(str(x) for x in ('summary' if a.summary else '', a.item or '', a.target or '', a.tier or '', a.track or '', a.q or '', 'crowded' if a.crowded else '', 'orig' if a.orig_only else '') if x) or 'top'       # names the saved answer
    head = '# Stringers geo-gap pool, updated %s: %s market cells, %d openings, %s traps' % (meta['updated_at'][:16].replace('T', ' '), format(meta['cells'], ','), meta['open'], format(meta['crowded'], ','))
    if a.item:
        return '\n'.join(out + pool_item(a, pool))
    if a.summary:
        FOUND['rows'] = meta['open']
        out += [head, 'tiers: ' + '; '.join('%s %s: %s' % (k, meta['tiers'].get(k, meta['crowded']), v) for k, v in meta['tier_rules'].items()), '', '## By market (share = openings among the cells checked in depth)', '| market | cells | openings | A | B | C | traps | dropped at the first screen | share |', '|---|---|---|---|---|---|---|---|---|']
        out += ['| %s `%s` | %d | %d | %d | %d | %d | %d | %d | %s%% |' % (MARKETS[k], k, v['cells'], v['open'], v['A'], v['B'], v['C'], v['crowded'], v['pruned'], v['open_pct_of_deep']) for k, v in meta['by_country'].items()]
        out += ['', '## By track'] + ['- %s `%s`: %d openings, %d traps, %d dropped; %s%% of those checked in depth hold' % (TRACKS[k], k, v['open'], v['crowded'], v['pruned'], v['open_pct_of_deep']) for k, v in meta['by_track'].items()]
        out += ['', '## By category, openings / checked in depth', '; '.join('%s %d/%d' % (c[0], c[1], c[1] + c[2]) for c in meta['by_category'])]
        out += ['', '## What the whole library says'] + ['%d. %s' % (n, x) for n, x in enumerate(meta['laws'], 1)] + ['', '## How to read it'] + ['- ' + x for x in meta['notes'][:3]]
        for o in pool['open']:
            out += pool_line(o, False) if o['tier'] in 'AB' else []
        return '\n'.join(out + ['', 'The %d of tier C: `pool --target jp`, `pool --tier C --limit 40`. One in full: `pool --item <id>`' % meta['tiers']['C']])
    tiers, limit = {x.strip().upper() for x in re.split(r'[,，]', a.tier or '') if x.strip()}, a.limit or (20 if a.crowded else 30)
    fits = lambda o: (not a.target or o['cc'] == a.target) and (not a.track or o.get('track', TRACK_OF.get(o['id'].split(':')[0])) == a.track)
    good = [o for o in pool['open'] if fits(o) and (not tiers or o['tier'] in tiers) and not (a.orig_only and o.get('resliced_from'))]
    bad = [x for x in pool['crowded'] if fits(x)]
    gone = [x for x in pool['pruned'] if not a.target or x[0] == a.target]
    short = lambda o: ' '.join(str(o.get(k) or '') for k in ('title', 'slice', 'cat', 'what')).lower() + ' ' + (o['origin']['name'] if isinstance(o['origin'], dict) else o['origin'][1]).lower()
    if a.q:
        exact, loose = matcher(a.q)
        hits = [[x for x in rows if exact(t(x))] for rows, t in ((good, short), (bad, short), (gone, lambda x: ' '.join(x[1:3]).lower()))]
        near = [] if any(hits) else ['No line has just these words; these come close']
        good, bad, gone = hits if any(hits) else [[x for x in rows if loose(t(x))] for rows, t in ((good, short), (bad, short), (gone, lambda x: ' '.join(x[1:3]).lower()))]
        out += near if good or bad or gone else []
    FOUND['rows'] = len(good) + (len(bad) if a.q or a.crowded else 0)
    out.append(head + (' | asked: ' + a.query))
    if a.q and not (good or bad or gone):
        return '\n'.join(out + ['', 'Nothing here about "%s", which says nothing about the market. Try other words (a|b), Chinese and English both, or look live.' % a.q])
    if not a.crowded:
        out.append('%d openings%s. Ratings are those of that market on the day of the check; rivals come up every month' % (len(good), ', the first %d' % limit if len(good) > limit else ''))
        for o in good[:limit]:
            out += pool_line(o, a.target)
        if a.dir:
            pool_faces(good[:limit])
    if a.crowded or a.q:
        most = limit if a.crowded else max(12, limit)
        out += ['', '## Traps: %d looked open and are taken%s' % (len(bad), ', the first %d' % most if len(bad) > most else '')] + [trap_line(x, a.target) for x in bad[:most]]
    if a.q and gone:
        out += ['', '## Dropped at the first screen, %d: too strong a top 10, a flood of new apps, or too much for a small team' % len(gone)] + ['- %s%s, as %s: %s' % (x[1], '' if a.target else ' in ' + MARKETS[x[0]], one_line(x[2], 30), x[3]) for x in gone[:15]]
    elif not (a.crowded or a.q):
        out += ['', 'Traps %s: `pool --crowded%s`. One opening in full: `pool --item <id>`' % ('there' if a.target else 'everywhere', ' --target ' + a.target if a.target else '')]
    return '\n'.join(out)


def pool_faces(rows):
    """evidence/icons/<key>.jpg of the originals, from the addresses the pool has."""
    jobs = {o['origin']['key']: o['origin_icon'] for o in rows if o.get('origin_icon') and o['origin'].get('key')}
    kit.save_images([([kit.sized(url, '128x128'), url], 'icons', key) for key, url in jobs.items() if not os.path.exists(os.path.join(kit.OUT, 'evidence', 'icons', key + '.jpg'))])


def pool_item(a, pool):
    """Everything known of one opening: the evidence, the rivals, what is used outside the store, the complaints, and how to test it in two weeks."""
    asked = a.item.strip()
    same = lambda o: asked in (o['id'], o['id'].split('@')[0]) or asked == (o['origin']['key'] if isinstance(o['origin'], dict) else o['origin'][0])
    found, traps = [o for o in pool['open'] if same(o)], [x for x in pool['crowded'] if same(x)]
    FOUND['rows'] = len(found) + len(traps)
    if not found and not traps:
        return ['No such id in the pool: %s. `pool --q "<words>"` prints ids' % asked]
    if len(found) + len(traps) > 1:
        return ['# %s in %d markets; ask for one with its whole id' % (asked, len(found) + len(traps))] + [x for o in found for x in pool_line(o, False)] + (['', '## Traps'] + [trap_line(x, False) for x in traps] if traps else [])
    if traps:
        x = traps[0]
        return ['# TRAP: ' + trap_line(x, False)[2:], 'checked ' + x['at'] + '. A narrower group of users may still be open']
    o = found[0]
    rev = lambda v: '%s a month worldwide' % money(v) if v else 'no income known'
    out = ['# [%s] %s, in %s' % (o['tier'], o['title'], MARKETS[o['cc']]), 'id %s | priority %s | %s, %s | confidence %s | checked %s, due again %s' % (o['id'], o['pri'], TRACKS[o['track']], o['cat'], o['confidence'], o['verified_at'], o['refresh_at']),
           'for: ' + o['slice']] + (['narrowed from: %s, which was taken' % o['resliced_from']] if o.get('resliced_from') else []) + (['note: ' + o['note']] if o.get('note') else [])
    out += ['', '## The original', '%s [%s], %s, biggest in %s' % (o['origin']['name'], o['origin']['key'], rev(o['origin']['rev']), (o['origin']['cc'] or '?').upper()), 'what it does: ' + (o.get('what') or '?'), 'signal: ' + o['signal'], 'icon: %s' % (o.get('origin_icon') or 'none')]
    out += ['', '## Demand', o['demand'], '', '## Why it is %s' % o['tier'], o['reason'], '', '## Rivals there (* = the same wedge)']
    out += ['- %s%s [%s] | %s ratings there, %s★ | since %s | %s | %s' % ('* ' if r[2] else '', r[1], r[0], format(r[3] or 0, ','), round(r[4], 2) if r[4] else '-', r[5] or '?', rev(r[6]), r[7]) for r in o['rivals']]
    out += ['', '## What people use instead, outside the store'] + (['- %s, %s (%s cover): %s %s' % (s[0], s[1], s[3], s[2], s[4]) for s in o['subs']] or ['- none found'])
    out += ['', '## 1-2 star reviews there, translated'] + (['- ' + x for x in o['low_reviews']] or ['- none kept'])
    out += ['', '## To localize', o['act']] + ['- ' + x for x in o['hooks']] + ['', '## Two weeks of testing'] + ['- ' + x for x in o['validate_2w']] + ['', '## The risk', o['risk'], '', 'searched there: ' + ', '.join(o['searched'])]
    if a.dir:
        pool_faces([o])
        out += ['', 'the icon of the original is in evidence/icons/. Since the check new rivals may have come: `aso` with the words of the wedge shows them, and saves their icons and first store pictures']
    return out


# ---------------------------------------------------------------- one app, ten countries

def cmd_countries(a):
    return half(ten_countries(a))


def ten_countries(a):
    asked, remark = a.key.strip(), ''
    key = 'ios_' + asked if re.fullmatch(r'\d{6,11}', asked) else None
    if not key:
        key, remark = angle.known_as(asked)
        if key and key.startswith('play_'):
            twin = next((k for k in angle.versions(key) if k.startswith('ios_')), None)
            remark, key = remark + ' %s is the Android one%s' % (key, '; its iPhone version is used' if twin else ' and no iPhone version of it was found: Google Play does not tell ratings by country'), twin
    if not key:
        FOUND.update(rows=0, status='no such app')
        return remark
    number = key[4:]
    pages = dict(zip(MARKETS, side_by_side(lambda cc: facts([number], cc), MARKETS)))
    home, there = (pages['us'] or {}).get(number), {cc: p[number] for cc, p in pages.items() if p and number in p}
    if not there:
        FOUND.update(rows=0, status='not in any of the ten stores')
        return 'id %s is in none of the ten stores: gone, or not an iPhone app' % number if not any(p is None for p in pages.values()) else 'Apple could not be read, which is not "not there": try again in a minute'
    total = sum(f.get('userRatingCount') or 0 for f in there.values())
    any_page = home or next(iter(there.values()))
    genre = str(any_page.get('primaryGenreId') or '')
    charts_of = dict(zip(there, side_by_side(lambda cc: grossing(genre, cc) if genre else None, there)))
    record = kit.read_app(key) or {}
    out = ['# %s [%s], %s' % (any_page['trackName'], key, any_page.get('primaryGenreName'))] + ([remark.strip()] if remark else [])
    out += ['worldwide, iPhone: %s a month (estimate) | released %s, last update %s' % (('≤' if record.get('ceiling') else '') + (record.get('revenue') or '?'), any_page['releaseDate'][:10], (any_page.get('currentVersionReleaseDate') or '?')[:10]),
            'languages in the app, as the maker declares them: %s. Many declare too few or too many: the page and the reviews tell more' % spoken(any_page), '',
            '| store | ratings | share of the ten | stars | grossing chart of its category | page | declares the language |', '|---|---|---|---|---|---|---|']
    for cc, name in MARKETS.items():
        f = there.get(cc)
        if not f:
            out.append('| %s | %s | | | | | |' % (name, 'could not be read' if pages[cc] is None else 'NOT SOLD HERE'))
            continue
        chart, n = charts_of[cc], f.get('userRatingCount') or 0
        place = 'could not be read' if chart is None else '#%d' % chart[number] if number in chart else 'not in the top 100'
        out.append('| %s | %s | %s | %s | %s | %s | %s |' % (name, format(n, ','), '%.1f%%' % (100 * n / total) if total else '-', '%.1f' % f['averageUserRating'] if f.get('averageUserRating') else '-', place, translated(f, cc, home) or '-', 'yes' if TONGUE[cc] in (f.get('languageCodesISO2A') or []) else 'NO'))
    out += ['', '## Its name and first words in each store']
    for cc, f in there.items():
        out.append('- %s: %s — %s' % (MARKETS[cc], f['trackName'], one_line(f.get('description'), 170)))
    charts = [x for x in (record.get('charts') or '').split('\n') if x.startswith('- ')]
    out += ['', '## Charts and new ratings by country, from the Stringers record'] + charts[:14] if charts else []
    FOUND['rows'] = len(there)
    if a.dir:
        faces({number: any_page})
    return '\n'.join(out)


# ---------------------------------------------------------------- what a country searches for

def shelf(term, country):
    """(ids in the order the App Store of this country shows them for a term, where that was read)."""
    page = apple('search page "%s", %s' % (term, country), 'https://apps.apple.com/%s/iphone/search?%s' % (country, urllib.parse.urlencode({'term': term})), 1.2)
    ids = list(dict.fromkeys(re.findall(r'href="https://apps\.apple\.com/%s/app/[^"?]*?id(\d+)' % country, page or ''))) or list(dict.fromkeys(re.findall(r'/app/[^"?\s]*?id(\d{6,11})', page or '')))
    if len(ids) >= 3:
        return ids[:10], 'the search page of the store'
    text = apple('search "%s", %s' % (term, country), 'https://itunes.apple.com/search?' + urllib.parse.urlencode({'term': term, 'country': country, 'entity': 'software', 'limit': 10}), 3.2)
    return [str(r['trackId']) for r in kit.as_json(text).get('results') or []], 'the search API, whose order differs a little from the phone' if text else None


def cmd_aso(a):
    return half(searched(a))


def searched(a):
    all_terms = [x.strip() for x in re.split(r'[,，、|]', a.terms) if x.strip()]
    terms, skipped = all_terms[:TERMS], all_terms[TERMS:]
    countries = [x.strip().lower() for x in re.split(r'[,，|]', a.country) if x.strip()]
    out, rows = [], 0
    if skipped:
        note = '! %d terms were given and one run looks up %d. NOT looked up, which says nothing about them: %s. Run `aso` again with these' % (len(all_terms), TERMS, ', '.join(skipped))
        print('geo-gap.py: ' + note[2:], file=sys.stderr)
        out += [note, '']
    for country in countries:
        said = '\n\n'.join(kit.stringers('check_aso_keywords', {'terms': ','.join(terms[i:i + 5]), 'country': country}) or '' for i in range(0, len(terms), 5))
        blocks = {m.group(1).strip(): m.group(2) for m in re.finditer(r'(?ms)^## (.+?)\n(.*?)(?=^## |\Z)', said)}
        earns = {m.group(1): m.group(2) for m in re.finditer(r'（id (\d+)）\s*·\s*月入([^·\n]*)', said)}
        earns = {k: re.sub(r'^上限\s*(\$[\d.,]+[KMB]?).*', r'≤\1, never charted', v.strip()).replace('未知', '?') for k, v in earns.items()}
        out += ['# What the App Store of %s is searched for. Ratings are those of that country; income is worldwide, a month, "?" when there is no estimate' % country.upper()]
        found = dict(zip(terms, side_by_side(lambda t: shelf(t, country), terms)))
        pages = facts(list(dict.fromkeys(i for ids, _ in found.values() for i in ids)), country) if any(ids for ids, _ in found.values()) else {}
        for t in terms:
            ids, source = found[t]
            head = [x.strip() for x in blocks.get(t, '').split('\n') if x.startswith('- ')]
            out += ['', '## %s' % t] + (head or ['- demand could not be read, which is not "no demand"'])
            if source is None:
                out.append('the results could not be read, which is not "no rivals"')
                continue
            known = [(i, pages[i]) for i in ids if i in (pages or {})]
            counts = sorted(f.get('userRatingCount') or 0 for _, f in known)
            out.append('top %d from %s; most ratings %s, middle %s' % (len(ids), source, format(counts[-1], ',') if counts else '?', format(counts[len(counts) // 2], ',') if counts else '?'))
            for n, i in enumerate(ids, 1):
                f = (pages or {}).get(i)
                out.append('%d. [ios_%s] could not be looked up' % (n, i) if not f else '%d. [ios_%s] %s | %s ratings, %s★ | income%s | %s | %s–%s | %s | %s' % (
                    n, i, one_line(f['trackName'], 70), format(f.get('userRatingCount') or 0, ','), '%.1f' % (f.get('averageUserRating') or 0), (' ' + earns[i].strip()) if i in earns else ' ?', translated(f, country), f['releaseDate'][:7], (f.get('currentVersionReleaseDate') or '?')[:7], one_line(f.get('primaryGenreName'), 20), one_line(f.get('artistName'), 30)))
            rows += len(ids)
        if a.dir:
            faces({i: pages[i] for ids, _ in found.values() for i in ids if i in (pages or {})})
            shots = [(i, ((pages or {}).get(i) or {}).get('screenshotUrls') or []) for i in dict.fromkeys(i for ids, _ in found.values() for i in ids[:3])]
            paths = kit.save_images([([kit.sized(s[0], '600x1300')], 'aso', 'ios_%s-%s' % (i, country)) for i, s in shots if s])
            out += ['', 'First store picture of the leaders, as that country sees it: ' + ', '.join(p.split('/', 1)[1] for p in paths if p)] if any(paths) else []
    FOUND['rows'], a.arg = rows, countries
    return '\n'.join(out)


# ---------------------------------------------------------------- one app, read in one country

def apple_page(key, cc):
    """What Apple alone says of an app: for the day when the Stringers calls are used up."""
    save = kit.save_images
    kit.save_images = lambda jobs: save([(urls, key, '%s-%s' % (kind, n) if n != 'icon' else 'icon') for urls, kind, n in jobs])
    try:
        shop = kit.read_stores([key])
    finally:
        kit.save_images = save
    fact, low = shop['apple'], shop['reviews']
    if not fact:
        die('%s could not be read at Apple' % key)
    about, tiers = (facts([key[4:]], cc) or {}).get(key[4:]) or {}, {}
    faces({key[4:]: about})
    for p in fact['prices']:
        tiers.setdefault(p['name'], []).append(p['price'])
    out = ['# %s [%s]' % (about.get('trackName') or key, key), '', '## App Store of %s: %s stars, %s ratings, since %s, version of %s, %s, by %s' % (fact['country'].upper(), fact['stars'] and round(fact['stars'], 2), format(fact['ratings'] or 0, ','), fact['released'], fact['updated'], fact['genre'], fact['developer'])]
    out += ['in-app purchases: ' + '; '.join('%s %s' % (k, ' / '.join(dict.fromkeys(v))) for k, v in tiers.items())] if tiers else ['in-app purchases: none shown on its page']
    out += ['same developer: ' + '; '.join('%s (%s ratings)' % (p['name'], format(p['ratings'], ',')) for p in sorted(fact['portfolio'], key=lambda p: -p['ratings'])[:6])] if fact['portfolio'] else []
    out += ['', '## In its own words', (about.get('description') or '?')[:2500], '', '## Store pictures: ' + ' '.join(p.split('/', 1)[1] for p in shop['shots'])]
    out += ['', '## The newest 1-2 star reviews: %d of %d recent reviews' % (len(low['items']), low['read'])] + ['- %d★ %s: %s' % (x['stars'], x['date'], one_line(' '.join((x['title'], x['text'])).strip(), 420)) for x in low['items'][:40]]
    out += ['', '## What those who stay say'] + ['- %d★ %s: %s' % (x['stars'], x['date'], one_line(x['text'], 300)) for x in low['glad'][:10]] if low['glad'] else []
    FOUND['rows'] = len(low['items'])
    return half('\n'.join(out))


def cmd_app(a):
    """`app` of angle.py, with the store page, the prices and the reviews of --country instead of the US."""
    cc = a.country.lower()
    if re.fullmatch(r'\d{6,11}', a.key.strip()):
        a.key = 'ios_' + a.key.strip()
    birds.STOREFRONTS = (cc,) + tuple(x for x in birds.STOREFRONTS if x != cc)
    fetch, live = kit.store, kit.social

    def local(call, what, url):
        """Only the reviews of this country: others would hide what people there say."""
        if call == 'App Store reviews' and '/rss/customerreviews/' in url and not what.endswith(', ' + cc):
            return '{}'
        page = fetch(call, what, url)
        if call == 'apps.apple.com' and '"leadingText":"' in (page or ''):           # the price list is headed in the local language there, and the reader knows the English heading
            head, rest = page.split('"leadingText":"', 1)
            at = head.rfind('"title":"')
            page = (head[:at] + re.sub(r'"title":"(?:[^"\\]|\\.)*"', '"title":"In-App Purchases"', head[at:], count=1) if at >= 0 else head) + '"leadingText":"' + rest
        return page
    kit.store = local
    kit.social = lambda action, **asked: live(action, **(asked if cc == 'us' else dict({'country': cc.upper()}, **asked)))      # the ads running there
    try:
        text = apple_page(a.key, cc) if a.key.startswith('ios_') and not kit.read_app(a.key) and SPENT else angle.cmd_app(a)
    finally:
        kit.store, kit.social = fetch, live
    charts = [x for s in kit.SEEN.values() for x in ((s or {}).get('charts') or '').split('\n') if x.startswith('- ') and '[%s]' % s['key'] in text.split('\n')[0]]
    mine = [x for x in charts if '(%s)' % cc in x]
    note = 'App Store page, prices and App Store reviews below are those of %s, if it is sold there' % cc.upper()
    return text.replace('\n', '\n' + note + ''.join('\ncharts there: ' + x[2:] for x in mine) + '\n', 1)


def cmd_playbooks(a):
    return tool.cmd_playbooks(a).replace('validate.py', 'geo-gap.py')


def parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, epilog=tool.key_state())
    sub = p.add_subparsers(dest='cmd', required=True)

    def add(name, run, what, *args):
        s = sub.add_parser(name, help=what)
        for flags, more in args:
            s.add_argument(*flags, **more)
        s.add_argument('--dir', help='folder of this job: answers, pictures and trace.jsonl are kept there')
        s.add_argument('--by', help='who is asking, when several agents share the folder')
        s.set_defaults(run=run)
    limit = lambda n: (('--limit',), {'type': int, 'default': n, 'help': 'rows (default %d)' % n})
    lang = (('--lang',), {'choices': ('zh', 'en'), 'default': 'zh'})
    add('pool', cmd_pool, 'openings and traps checked already in nine markets', (('--summary',), {'action': 'store_true', 'help': 'the whole library in one page'}), (('--target',), {'choices': ['us', 'cn', 'jp', 'kr', 'de', 'fr', 'br', 'tw', 'vn'], 'help': 'the market to move to; without it, all nine'}),
        (('--tier',), {'help': 'A,B,C: A nobody does it, B weak rivals, C demand or payment not proven yet'}), (('--track',), {'choices': list(TRACKS), 'help': 'how it was found'}), (('--q',), {'help': 'these words (a|b), Chinese or English: openings, traps and drop-outs'}),
        (('--item',), {'metavar': 'ID', 'help': 'one opening in full; the key of an original shows all its markets'}), (('--crowded',), {'action': 'store_true', 'help': 'the traps'}),
        (('--orig-only',), {'action': 'store_true', 'help': 'leave out the few whose wedge was narrowed after the first one proved taken'}), (('--limit',), {'type': int, 'metavar': 'N', 'help': 'rows (default 30, traps 20)'}))
    add('waves', tool.cmd_waves, 'search the proven niches', (('query',), {}), limit(8))
    add('wave', angle.cmd_wave, 'one niche, every player', (('key',), {'help': 'key of a niche or of any app'}), lang)
    add('apps', angle.cmd_apps, 'search all apps', (('query',), {'help': 'a name, or what it does, in any language; a|b with --scope all'}), (('--recent-days',), {'type': int, 'metavar': 'N', 'help': 'released in the last N days'}),
        (('--rev-min',), {'type': float, 'metavar': 'USD', 'help': 'estimated revenue a month at least'}), (('--scope',), {'choices': ('default', 'all'), 'default': 'default', 'help': 'all: also apps of any age with these very words in their texts'}), limit(30))
    add('app', cmd_app, 'one app in full', (('key',), {'help': 'key, App Store id, store link or name'}), (('--country',), {'default': 'us', 'help': 'read its store page, prices and reviews in this country (default us)'}))
    add('countries', cmd_countries, 'one iPhone app in ten countries', (('key',), {'help': 'key, App Store id, store link or name'}))
    add('aso', cmd_aso, 'what a country searches for, and its real top ten', (('terms',), {'help': 'comma separated, in the language of the country, %d a run' % TERMS}), (('--country',), {'required': True, 'help': 'storefront, or several: jp,kr'}))
    add('playbooks', cmd_playbooks, 'search the how-to guides', (('query',), {}), lang)
    add('playbook', tool.cmd_playbook, 'read one guide', (('slug',), {}), (('--section',), {}), lang)
    add('social', tool.cmd_social, 'one live lookup of ads or posts, usually 1 credit', (('action',), {'help': 'meta_ads_search (country=JP), meta_company_ads, tiktok_search, tiktok_comments, youtube_search, youtube_comments, youtube_transcript, reddit_search, reddit_comments (url=…), ig_profile …'}), (('--arg',), {'action': 'append', 'default': [], 'metavar': 'NAME=VALUE'}))
    return p


def main():
    if {'countries', 'aso', 'app'} & set(sys.argv[1:2]):
        kit.stringers = unhindered(kit.stringers)
    tool.parser = parser
    tool.main()


if __name__ == '__main__':
    main()
