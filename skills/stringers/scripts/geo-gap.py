#!/usr/bin/env python3
"""A box of data for finding apps worth taking from one language market to another. It looks things up and decides nothing.

    python3 geo-gap.py pool --target jp --dir DIR                       # Stringers' own pre-checked matrix: what it kept, threw out and never checked in Japan [--q "knitting|编织"]
    python3 geo-gap.py waves "pregnancy tracker" --dir DIR              # proven niches, searched by meaning; then: wave <key>, every player in one
    python3 geo-gap.py apps "scan a plant" --rev-min 20000 --dir DIR    # 2.6M+ apps by name or meaning [--recent-days N] [--limit 30]
    python3 geo-gap.py apps "薬|お薬手帳" --scope all --dir DIR             # and every charted app with these very words, in any language, biggest first
    python3 geo-gap.py countries ios_6738537088 --dir DIR               # one iOS app in US JP KR TW CN DE FR BR ES: ratings, chart places, languages, whether its page is translated
    python3 geo-gap.py aso "編み物,編み図" --country jp --dir DIR           # does that country search for it, and the ten apps its App Store really answers with
    python3 geo-gap.py app ios_1055947417 --country jp --dir DIR        # one app in full, read in that country's store: description, prices there, its users' newest 1-2 star reviews,
                                                                        # real paywall screens where captured, longest-running Meta ads
    python3 geo-gap.py social meta_ads_search --arg query="編み物 アプリ" --arg country=JP --dir DIR     # ads and posts of today, free key needed, 25 credits per DIR
    python3 geo-gap.py playbooks "localization"                         # how-to guides with real figures; then: playbook <slug> [--section WORDS]

DIR is one folder for the whole job: full answers in DIR/data/, pictures in DIR/evidence/, every call in DIR/trace.jsonl. Several agents may share
it: --by NAME notes who asked. Calls to Apple are spaced out and kept for a day in DIR/data/.apple/.

Revenue is a third-party estimate of store income, worldwide unless a line says otherwise. "≤" is a ceiling, not income. Ratings are those of the
named country. Standard library only. Exit codes: 0 ok, 2 bad input or network, 3 a key is needed or the quota is used up.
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
tool.ROOM.update({'pool': 26000, 'countries': 9000, 'aso': 20000})
POOL = os.path.join(HERE, '..', 'data', 'geo_gaps.json')
MARKETS = {'us': 'US', 'jp': 'Japan', 'kr': 'Korea', 'tw': 'Taiwan', 'cn': 'Mainland China', 'de': 'Germany', 'fr': 'France', 'br': 'Brazil', 'es': 'Spain'}
TONGUE = {'jp': 'JA', 'kr': 'KO', 'tw': 'ZH', 'cn': 'ZH', 'de': 'DE', 'fr': 'FR', 'br': 'PT', 'es': 'ES', 'us': 'EN'}
SCRIPT = {'jp': r'[\u3040-\u30ff]', 'kr': r'[\uac00-\ud7af]', 'tw': r'[\u4e00-\u9fff]', 'cn': r'[\u4e00-\u9fff]'}
DAY = 86400
TERMS = 10                               # search words one run of `aso` looks up; the rest are named, never dropped in silence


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
    words = {'de': r'\b(?:und|der|die|mit|für|deine?)\b', 'fr': r'\b(?:les|des|une|vous|votre|pour)\b', 'br': r'\b(?:você|seu|sua|com|para|não)\b', 'es': r'\b(?:los|las|una|para|con|tus?)\b', 'us': r'\b(?:the|and|your|with|for)\b'}[country]
    return 'page in the local language' if len(re.findall(words, page, re.I)) > 6 else 'page NOT in the local language'


def spoken(fact):
    langs = fact.get('languageCodesISO2A') or []
    return ','.join(sorted(set(langs))[:40]) or '?'


# ---------------------------------------------------------------- the pre-checked pool

def cmd_pool(a):
    """What Stringers kept, threw out and never looked at in one market, or over all eight."""
    with open(POOL, encoding='utf-8') as f:
        pool = json.load(f)
    want = [x.strip().lower() for x in re.split(r'[|,，]', a.q or '') if x.strip()]
    hit = lambda x: not want or any(w in ' '.join(str(x.get(k) or '') for k in ('play', 'en', 'definition')).lower() for w in want)
    code = (a.target or '').upper()
    gaps = [g for g in pool['gaps'] if (not code or g['market'] == code) and hit(g)]
    gone = [g for g in pool['eliminated'] if (not code or g['market'] == code) and hit(g)]
    plays = [p for p in pool['plays'] if hit(p)]
    FOUND['rows'] = len(gaps)
    app = lambda r: '%s [ios_%s] %s ratings there%s%s' % (one_line(r['name'], 50), r['id'], format(r.get('ratings') or 0, ','), ', ~%s a month there' % money(r['local_rev']) if r.get('local_rev') else '', ', released %s' % r['released'] if r.get('released') else '')
    blind = ['%s is NOT one of the eight markets of this pool: nothing below was checked there. It only lists what earns elsewhere' % MARKETS[a.target]] if code and code not in pool['plays'][0]['cells'] else []
    out = blind + ['# Stringers geo-gap pool, data of %s (%s). A starting point, not the whole market: %d ways to play were laid over eight markets, %d market cells checked with two native search words each' % (pool['data_date'], pool['version'], pool['funnel']['plays_in_matrix'], pool['funnel']['cells_checked']),
           'How to read it: "there" = in that market; income there is the worldwide estimate split by share of ratings, good for comparing sizes only. Rivals outside the top 10 of the two words can be missing.']
    if a.q and not (gaps or gone or plays):
        out += ['', 'Nothing here about "%s", which says nothing about the market.' % a.q]
    for g in gaps:
        out += ['', '## Kept: %s / %s, in %s (%s) %s' % (g['play'], g['en'], g['market'], {'blank': 'hardly any rival', 'weak': 'weak rivals'}.get(g['tier'], g['tier']), g['id']),
                g['definition'] + ' | earns in ' + ', '.join(g['verified_markets']), 'why: ' + g['gap_summary'], 'doubt: ' + g['judge_note'], 'to localize: ' + g['must_localize'],
                'searched: ' + '; '.join('%s %s' % (k['term'], 'heat %s/100' % k['heat'] if k.get('heat') else k.get('heat_note') or 'no figure') for k in g['keywords']),
                'earners elsewhere: ' + '; '.join('%s [ios_%s] %s a month in %s' % (one_line(b['name'], 44), b['id'], money(b['local_rev']), b['market']) for b in g['benchmarks'] if b.get('local_rev')),
                'rivals there (%d in all, %d new in the last year): ' % (g['rival_count'], g['recent']) + '; '.join(app(r) for r in g['rivals'])]
        out += ['bigger apps that do it on the side: ' + '; '.join('%s, %s ratings' % (one_line(x['name'], 40), format(x['ratings'], ',')) for x in g['partial_top'])] if g.get('partial_top') else []
    if gone:
        out += ['', '## Thrown out: looks empty or tempting, is not'] + ['- %s%s: %s. Biggest: %s. Searched: %s' % (g['play'], '' if code else ' in ' + g['market'], g['reason'], one_line(g.get('top_rival') or '?', 50), ', '.join(g['terms'])) for g in gone]
    if code:
        cell = lambda p: p['cells'].get(code) or {}
        proven = [p for p in plays if cell(p).get('status') == 'proven']
        silent = [p for p in plays if cell(p).get('status') in (None, 'none')]
        out += ['', '## Already earning there, somebody local or foreign holds it'] + ['- %s: %s' % (p['play'], '; '.join('%s [ios_%s] ~%s a month there' % (one_line(t['name'], 36), t['id'], money(t.get('local_rev'))) for t in cell(p)['top'][:2])) for p in proven] if proven else []
        out += ['', '## Earns in other markets, no verdict for %s in this pool: nobody has checked' % code] + ['- %s / %s, earns in %s' % (p['play'], p['en'], ', '.join(p['verified_markets'])) for p in silent] if silent else []
    else:
        out += ['', '## All ways to play, market by market'] + ['- %s / %s: %s' % (p['play'], p['en'], ' '.join('%s=%s' % (k, 'unchecked' if v['status'] == 'none' else v['status']) for k, v in p['cells'].items())) for p in plays]
    if a.dir:
        tool.save_icons(list(dict.fromkeys('ios_%s' % x['id'] for g in gaps for x in g['benchmarks'] + g['rivals']))[:60])
    return '\n'.join(out)


# ---------------------------------------------------------------- one app, nine countries

def cmd_countries(a):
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
        FOUND.update(rows=0, status='not in any of the nine stores')
        return 'id %s is in none of the nine stores: gone, or not an iPhone app' % number if not any(p is None for p in pages.values()) else 'Apple could not be read, which is not "not there": try again in a minute'
    total = sum(f.get('userRatingCount') or 0 for f in there.values())
    any_page = home or next(iter(there.values()))
    genre = str(any_page.get('primaryGenreId') or '')
    charts_of = dict(zip(there, side_by_side(lambda cc: grossing(genre, cc) if genre else None, there)))
    record = kit.read_app(key) or {}
    out = ['# %s [%s], %s' % (any_page['trackName'], key, any_page.get('primaryGenreName'))] + ([remark.strip()] if remark else [])
    out += ['worldwide, iPhone: %s a month (estimate) | released %s, last update %s' % (('≤' if record.get('ceiling') else '') + (record.get('revenue') or '?'), any_page['releaseDate'][:10], (any_page.get('currentVersionReleaseDate') or '?')[:10]),
            'languages in the app, as the maker declares them: %s. Many declare too few or too many: the page and the reviews tell more' % spoken(any_page), '',
            '| store | ratings | share of the nine | stars | grossing chart of its category | page | declares the language |', '|---|---|---|---|---|---|---|']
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
        tool.save_icons([key])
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
            tool.save_icons(['ios_' + i for ids, _ in found.values() for i in ids[:5]])
            shots = [(i, ((pages or {}).get(i) or {}).get('screenshotUrls') or []) for i in dict.fromkeys(i for ids, _ in found.values() for i in ids[:3])]
            paths = kit.save_images([([kit.sized(s[0], '600x1300')], 'aso', 'ios_%s-%s' % (i, country)) for i, s in shots if s])
            out += ['', 'First store picture of the leaders, as that country sees it: ' + ', '.join(p.split('/', 1)[1] for p in paths if p)] if any(paths) else []
    FOUND['rows'], a.arg = rows, countries
    return '\n'.join(out)


# ---------------------------------------------------------------- one app, read in one country

def cmd_app(a):
    """`app` of angle.py, with the store page, the prices and the reviews of --country instead of the US."""
    cc = a.country.lower()
    if re.fullmatch(r'\d{6,11}', a.key.strip()):
        a.key = 'ios_' + a.key.strip()
    birds.STOREFRONTS = (cc,) + tuple(x for x in birds.STOREFRONTS if x != cc)
    fetch, live = kit.store, kit.social

    def local(call, what, url):
        """Only the reviews of this country: others would hide what people there say."""
        return '{}' if call == 'App Store reviews' and '/rss/customerreviews/' in url and not what.endswith(', ' + cc) else fetch(call, what, url)
    kit.store = local
    kit.social = lambda action, **asked: live(action, **(asked if cc == 'us' else dict({'country': cc.upper()}, **asked)))      # the ads running there
    try:
        text = angle.cmd_app(a)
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
    add('pool', cmd_pool, 'the pre-checked matrix of eight markets', (('--target',), {'choices': sorted(MARKETS), 'help': 'the market to move to; without it, all eight'}), (('--q',), {'help': 'only plays with these words (a|b), Chinese or English'}))
    add('waves', tool.cmd_waves, 'search the proven niches', (('query',), {}), limit(8))
    add('wave', angle.cmd_wave, 'one niche, every player', (('key',), {'help': 'key of a niche or of any app'}), lang)
    add('apps', angle.cmd_apps, 'search all apps', (('query',), {'help': 'a name, or what it does, in any language; a|b with --scope all'}), (('--recent-days',), {'type': int, 'metavar': 'N', 'help': 'released in the last N days'}),
        (('--rev-min',), {'type': float, 'metavar': 'USD', 'help': 'estimated revenue a month at least'}), (('--scope',), {'choices': ('default', 'all'), 'default': 'default', 'help': 'all: also apps of any age with these very words in their texts'}), limit(30))
    add('app', cmd_app, 'one app in full', (('key',), {'help': 'key, App Store id, store link or name'}), (('--country',), {'default': 'us', 'help': 'read its store page, prices and reviews in this country (default us)'}))
    add('countries', cmd_countries, 'one iPhone app in nine countries', (('key',), {'help': 'key, App Store id, store link or name'}))
    add('aso', cmd_aso, 'what a country searches for, and its real top ten', (('terms',), {'help': 'comma separated, in the language of the country, %d a run' % TERMS}), (('--country',), {'required': True, 'help': 'storefront, or several: jp,kr'}))
    add('playbooks', cmd_playbooks, 'search the how-to guides', (('query',), {}), lang)
    add('playbook', tool.cmd_playbook, 'read one guide', (('slug',), {}), (('--section',), {}), lang)
    add('social', tool.cmd_social, 'one live lookup of ads or posts, usually 1 credit', (('action',), {'help': 'meta_ads_search (country=JP), meta_company_ads, tiktok_search, tiktok_comments, youtube_search, youtube_comments, youtube_transcript, reddit_search, reddit_comments (url=…), ig_profile …'}), (('--arg',), {'action': 'append', 'default': [], 'metavar': 'NAME=VALUE'}))
    return p


if __name__ == '__main__':
    tool.parser = parser
    tool.main()
