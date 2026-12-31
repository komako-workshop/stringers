#!/usr/bin/env python3
"""A box of data on a niche, for finding the ways to win in it that are still open. It looks things up and decides nothing.

    python3 compare.py waves "meeting notes" --dir DIR              # proven niches, searched by meaning
    python3 compare.py wave ios_6670175056 --dir DIR                # one niche: its analysis and every player, biggest first
    python3 compare.py apps "record and sum up meetings" --dir DIR  # 2.6M+ apps by name or meaning [--recent-days N] [--rev-min N] [--limit 30]
    python3 compare.py apps "meeting notes|議事録" --scope all --dir DIR      # and every charted app with these very words, biggest first
    python3 compare.py compare KEY KEY [KEY] [KEY] --dir DIR        # two to four apps side by side, both stores of each added up
    python3 compare.py app "Otter" --dir DIR                        # one app: figures, research, store description, prices, onboarding and paywall screens, 1-2 star reviews
                                                                    # both save the Meta ads that have run longest, with a key: evidence/<key>/ad-1.jpg
    python3 compare.py aso "議事録,文字起こし" --country jp --dir DIR   # what a storefront searches for and who holds the top; --country us,jp,kr asks each
    python3 compare.py playbooks "retention"                        # how-to guides with real figures; then: playbook <slug> [--section WORDS]
    python3 compare.py social reddit_search --arg query="otter ai" --dir DIR     # ads and posts of today, free key needed, 25 credits per DIR

DIR is one folder for the whole job, laid out as by validate.py, whose lookups these are: full answers in DIR/data/, pictures in DIR/evidence/,
every call in DIR/trace.jsonl. Several agents may share it: --by NAME notes who asked.

Revenue is a third-party estimate of store income: what is sold on the web or as hardware is not in it. "≤" is a ceiling, not income.
Standard library only. Exit codes: 0 ok, 2 bad input or network, 3 a key is needed or the quota is used up.
"""
import argparse
import concurrent.futures
import datetime
import html
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def sibling(name):
    """A script next to this one as a module: their names have hyphens."""
    spec = importlib.util.spec_from_file_location(re.sub(r'\W', '_', name[:-3]), os.path.join(HERE, name))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def die(message, code=2):
    print('compare.py: ' + message, file=sys.stderr)
    sys.exit(code)


tool = sibling('validate.py')            # the same lookups, digests, trace and budget
kit, waves, birds, money, one_line, ask, FOUND = tool.kit, tool.waves, tool.birds, tool.money, tool.one_line, tool.ask, tool.FOUND
tool.die = kit.die = waves.die = birds.die = die
tool.ROOM.update({'waves': 6000, 'wave': 17000, 'apps': 12000, 'app': 17000, 'compare': 20000, 'aso': 12000, 'playbooks': 6000, 'playbook': 15000, 'social': 11000})
FACES = 40               # icons saved for the players of a niche
ADS = 2                  # ad pictures saved per app
OWN_CREDITS = 13         # of the 25 credits of a folder, so many are never spent on ad pictures: they are for the lookups the agent asks for
SAVE = kit.save_images


# ---------------------------------------------------------------- a niche

def cmd_wave(a):
    """The analysis Stringers has published, marked as such, then every player in one table, biggest first."""
    text = ask('get_wave', key=a.key, lang=a.lang)
    data = kit.as_json(ask('get_wave', key=a.key, lang=a.lang, format='json'))
    members = data.get('members') or []
    if not members:
        return text
    def said(key):
        line = next((x for x in text.split('\n') if '(%s)' % key in x), '')
        return [x for x in (y.strip() for y in line.split('·')) if re.match('在投|有调查稿|小团队|公司|矩阵', x)]
    real = sorted((m for m in members if m.get('rv') and not m.get('fl')), key=lambda m: -m['rv'])
    rest = sorted((m for m in members if not m.get('rv') or m.get('fl')), key=lambda m: -(m.get('rv') or 0))
    total, run, rows = sum(m['rv'] for m in real), 0, []
    for i, m in enumerate(real, 1):
        run += m['rv']
        rows.append(' · '.join(['%d. %s a month' % (i, money(m['rv'])), 'top %d hold %d%%' % (i, round(100 * run / total)) if i in (3, 5, 10, 20) else '', m['rel'], m['plat'], '%s [%s]' % (one_line(m['n'], 48), m['k'])] + said(m['k'])).replace(' ·  · ', ' · '))
    rows += ['- %s · %s · %s · %s [%s]' % ('≤%s' % money(m['rv']) if m.get('rv') else 'no estimate', m['rel'], m['plat'], one_line(m['n'], 48), m['k']) for m in rest]
    FOUND.update(rows=len(members), full=text)
    if a.dir:
        tool.save_icons([m['k'] for m in real[:FACES]])
    head = re.split(r'\n核心指标[:：]', text)[0]
    later = [x for x in text.split('\n') if re.match('更早的同类|核心指标|  2\\d{3}-', x)]
    return '\n'.join(['## Published by Stringers: from here to the next "## Data" is its own analysis of this niche, open to every reader. Credit what you use of it to Stringers (%s); it is not your finding' % (data.get('url') or 'stringers.io'), re.sub('(?m)^## ', '### ', head.strip()), '', '## Data, all %d players, biggest first: %s a month together, as of %s. An app on both stores is listed with one of them' % (len(members), money(total), data.get('asof'))] + rows + ['', '## Data, when they came'] + later + [data.get('url') or ''])


# ---------------------------------------------------------------- side by side

def folder_of(key, run):
    """The pictures run() saves go to evidence/<key>/, as `app` keeps them."""
    save = kit.save_images
    kit.save_images = lambda jobs: save([(urls, key, '%s-%s' % (kind, n) if n != 'icon' else 'icon') for urls, kind, n in jobs])
    try:
        return run()
    finally:
        kit.save_images = save


def add_up(apps):
    """What both stores of an app make together; a ceiling is no income and stays out of the sum."""
    amount = kit.board.amount
    paid = [x for x in apps if x['revenue'] and not x['ceiling']]
    each = lambda f: ' + '.join('%s %s' % ('iOS' if x['store'] == 'ios' else 'Android', f(x)) for x in apps)
    revenue, downloads = sum(amount(x['revenue']) for x in paid), sum(x['downloads'] or 0 for x in paid)
    return {'revenue': (money(revenue) if revenue else '?') + ' (%s)' % each(lambda x: ('≤' if x['ceiling'] else '') + (x['revenue'] or '?')),
            'range': each(lambda x: '–'.join(x['revenue_range']) or '?'),
            'downloads': each(lambda x: format(x['downloads'], ',') if x['downloads'] else '?'),
            'per': '$%.2f' % (revenue / downloads) if revenue and downloads else '?',
            'ratings': each(lambda x: '%s★ %s (+%s in 30 days)' % (x['stars'] or '?', format(x['ratings'] or 0, ','), format(x['ratings30'] or 0, ','))),
            'growth': each(lambda x: x['growth30'] or '?'), 'since': each(lambda x: x['launched'] or '?')}


def ad_words(apps):
    """What to search the ad library for: a name that is a plain word ("Pocket") finds everybody's ads, "Pocket AI" finds the app's."""
    brand = kit.brand_of(apps[:1])
    return brand + ' AI' if len(brand.split()) == 1 and len(brand) < 8 and re.search(r'\bAI\b', apps[0]['name']) and 'ai' not in brand.lower() else kit.asked_as(apps[:1])


def ad_pictures(key, apps):
    """Lines on the Meta ads of an app that have run longest, their pictures in evidence/<key>/ad-N: from the ads Stringers has on record (free),
    else from one live search (1 credit). Kept in the folder, so an app is asked for once."""
    if not kit.has_key():
        return []
    memo = os.path.join(kit.OUT, 'data', '.ads-%s.json' % key)
    if os.path.exists(memo):
        with open(memo, encoding='utf-8') as f:
            return json.load(f)
    lines, record = [], next((m.group(0) for m in (re.search(r'【Meta.*?(?=\n【|\Z)', x['ads'] or '', re.S) for x in apps) if m and '封面' in m.group(0)), '')
    for block in re.split(r'\n(?=\s+- \d{4}-)', record)[1:]:
        at = lambda word: (re.search(word + r'[:：]\s*(\S[^\n]*)', block) or [None, ''])[1]
        path = SAVE([([at('封面')], key, 'ad-%d' % (len(lines) + 1))])[0] if at('封面') and at('原页') not in ' '.join(lines) else None
        lines += ['%s | %s | "%s" | %s' % (path.split('/', 1)[1], one_line(block.split('\n')[0].strip(' -'), 90), one_line(at('文案'), 200), at('原页'))] if path else []
        if len(lines) == ADS:
            break
    if not lines:
        if kit.BOOK.read()['left'] <= OWN_CREDITS:
            return ['not looked up: the credits left are for your own lookups (`social meta_ads_search`)']
        found = kit.social('meta_ads_search', query=ad_words(apps), search_type='keyword_exact_phrase', status='ACTIVE')
        if not found:
            return ['the ad library could not be read, which is not "no ads"']
        read = [kit.creative(x, datetime.date.today()) for x in found.get('searchResults') or []]
        mine = kit.by_text([x for x in read if kit.ours(x, apps)])
        for c, path in zip(mine, SAVE([(c['pictures'], key, 'ad-%d' % i) for i, c in enumerate(mine[:ADS], 1)])):
            lines += ['%s | %s' % (path.split('/', 1)[1] if path else 'no picture', kit.ad_line(c).lstrip('- '))]
        lines += ['searched "%s": %s running ads have these words, %d of the first %d are its own%s' % (ad_words(apps), format(found.get('searchResultsCount') or 0, ','), sum(kit.ours(x, apps) for x in read), len(read), '' if mine else ', which is not proof of "no ads"')]
    with open(memo, 'w', encoding='utf-8') as f:
        json.dump(lines, f, ensure_ascii=False)
    return lines


def versions(key):
    """Its keys in both stores. Some are named a little differently there ("Otter", "OtterAI"): the same maker and the same first letters will do."""
    chosen, others = kit.identify(key)
    keys, main = [c['key'] for c in chosen], chosen[0]
    words = lambda x: set(re.findall(r'\w{4,}', (x or '').lower())) - {'limited', 'software', 'technology', 'apps', 'studio', 'company', 'mobile'}
    first = kit.plain(re.split(r'[\s:–—-]', main['name'].strip())[0])
    for r in others if len(keys) == 1 and len(first) >= 4 else []:
        if r['key'].split('_')[0] != key.split('_')[0] and words(main.get('developer')) & words(r['developer']) and kit.plain(r['name']).startswith(first):
            return keys + [r['key']]
    return keys


def side_by_side(keys):
    """{key: {row title: value}} and {key: text} of compare_apps, which takes three apps at a time."""
    cells, texts = {}, {}
    groups = [keys[:3], keys[-2:]] if len(keys) > 3 else [keys]
    for group in groups:
        text = ask('compare_apps', keys=group)
        rows = [[c.strip() for c in x.strip('|').split('|')] for x in text.split('\n') if x.startswith('| ') and not x.startswith('|--')]
        order = [re.search(r'#app/((?:ios|play)_[\w.]+)', c) for c in rows[0][1:]] if rows else []
        for i, k in enumerate(order):
            if k:
                cells.setdefault(k.group(1), {r[0]: r[i + 1] for r in rows[1:] if len(r) > i + 1})
        for block in re.split(r'\n(?=## )', text)[1:]:
            k = re.search(r'`((?:ios|play)_[\w.]+)`', block.split('\n')[0])
            if k:
                texts.setdefault(k.group(1), re.split(r'\n分析提示[:：]', '\n'.join(block.split('\n')[1:]))[0].strip())
    return cells, texts


def known_as(asked):
    """(key, remark) for a key, a link or a name. Many apps share a name: the biggest that starts with it is the one people mean."""
    if kit.given_key(asked):
        return kit.given_key(asked), ''
    rows = [r for r in kit.found_apps(ask('search_apps', query=asked, limit=20)) if kit.plain(r['name']).startswith(kit.plain(asked))]
    if not rows:
        return tool.named(asked)
    best = max(rows, key=kit.worth)
    others = [r for r in rows if r is not best][:4]
    return best['key'], 'Asked for "%s": took %s [%s]' % (asked, best['name'], best['key']) + ('. Others: ' + '; '.join('%s [%s]' % (r['name'], r['key']) for r in others) if others else '')


PROMISE = re.compile(r"""\bfree\b|unlimited|\bno[ -](?:ads?|limits?|subscription|sign|account|login|filters?)\b|ad-free|without (?:ads|limits)|offline|on[- ]device|subscription|premium|credits
    |免费|免費|不限|无限|無限|無制限|无广告|無廣告|広告なし|広告無し|無料|オフライン|離線|离线|订阅|訂閱|会员|會員|무료|무제한|광고 없|오프라인|구독|gratis|gratuit|kostenlos|ilimitad|illimit|unbegrenzt""", re.I | re.X)


def store_words(run):
    """What run() returns, and the full descriptions on the store pages it read: {key: text}. Nothing is asked for twice."""
    fetch, words = kit.store, {}

    def keep(call, what, url):
        page = fetch(call, what, url)
        if call == 'itunes.lookup' and not what.startswith('apps of'):
            for r in (kit.as_json(page).get('results') or [])[:1]:
                words['ios_' + what.split(',')[0]] = r.get('description') or ''
        if call == 'play.google.com':
            about = re.search(r'data-g-id="description">(.*?)</div>', page or '', re.S)
            words['play_' + what] = html.unescape(re.sub(r'<[^>]+>', '', re.sub(r'<br\s*/?>', '\n', about.group(1)))) if about else ''
        return page
    kit.store = keep
    try:
        return run(), words
    finally:
        kit.store = fetch


def own_words(words, a):
    """The opening of each store description and its lines on price and limits, in the app's own words; the whole text in data/."""
    out, seen = [], set()
    for key, text in words.items():
        about = text.strip() or (kit.SEEN.get(key) or {}).get('about') or ''
        if not about:
            continue
        path = 'data/description-%s.txt' % key
        kit.write(path, about + '\n')
        lines = [x for x in (one_line(y, 400) for y in about.split('\n')) if x and kit.plain(x) and not re.match(r'https?://\S+$', x)]
        lines = [x for i, x in enumerate(lines) if i < 6 or PROMISE.search(x)]
        fresh = [x for x in dict.fromkeys(lines) if x not in seen][:14]
        seen.update(fresh)
        out += ['', '## Its own description on %s, %s characters%s: the opening, then its lines on price and limits' % ('the App Store' if key.startswith('ios_') else 'Google Play', format(len(about), ','), ', in full: ' + os.path.join(a.dir, path) if a.dir else '')] + (fresh or ['the same as above'])
    return '\n'.join(out)


def cmd_app(a):
    key, remark = known_as(a.key)
    if not key:
        FOUND.update(rows=0, status='no such app')
        return remark
    text, words = store_words(lambda: tool.cmd_app(argparse.Namespace(**dict(vars(a), key=key))))
    text = text.replace('\n', '\n' + remark + '\n', 1) if remark else text
    text = re.sub(r'(?m)^## Research, ', '## Research published by Stringers, credit it as theirs, ', text)
    apps = [x for x in kit.SEEN.values() if x and '[%s]' % x['key'] in text.split('\n')[0]]
    ads = ad_pictures(apps[0]['key'], apps) if a.dir and apps else []
    place = re.search(r'\n\n## (?:App Store:|Google Play:|Onboarding and|No real-phone|Store pictures|The newest)', text)
    more = ('\n\n## Meta ads running longest\n' + '\n'.join(ads) if ads else '') + ('\n' + own_words(words, a) if words else '')
    return text[:place.start()] + more + text[place.start():] if place else text + more


def cmd_compare(a):
    if not 2 <= len(a.keys) <= 4:
        die('compare takes two to four apps')
    keys, remarks = [], []
    for asked in a.keys:
        key, remark = known_as(asked)
        remarks += [remark] if remark else []
        if key and key not in keys:
            keys.append(key)
    if len(keys) < 2:
        FOUND.update(rows=0, status='no such app')
        return '\n'.join(remarks + ['Fewer than two apps were found, nothing to set side by side.'])
    pairs = [versions(k) for k in keys]
    single = [k for pair in pairs for k in pair]
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        read = dict(zip(single, ex.map(kit.read_app, single)))
        shops = dict(zip(single, ex.map(lambda k: kit.read_apple(k[4:]) if k.startswith('ios_') else kit.read_play(k[5:]), single)))
    cells, texts = side_by_side(keys)
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        ads = dict(zip(keys, ex.map(lambda k, pair: ad_pictures(k, [read[x] for x in pair if read.get(x)]) if a.dir and any(read.get(x) for x in pair) else [], keys, pairs)))
    tool.save_icons(single)
    table, below, names = {}, [], []

    def put(title, value):
        table.setdefault(title, {})[key] = one_line(value or '?', 330).replace('|', '/')
    for key, pair in zip(keys, pairs):
        apps = [read[k] for k in pair if read.get(k)]
        if not apps:
            die('Stringers could not give any figures for ' + key)
        names.append(apps[0]['name'])
        total, more = add_up(apps), cells.get(key) or {}
        apple, google = next((shops[k] for k in pair if k.startswith('ios_')), None), next((shops[k] for k in pair if k.startswith('play_')), None)
        flow = folder_of(key, lambda: kit.read_flow(apps))
        shots = ((apple or {}).get('shots') or (google or {}).get('shots') or [])[:3]
        shown = [p for p in folder_of(key, lambda: kit.save_images([([kit.sized(u, '600x1300')], 'store', '%s-%d' % ('ios' if (apple or {}).get('shots') else 'play', i)) for i, u in enumerate(shots, 1)])) if p] if a.dir else []
        put('keys', ' + '.join(pair))
        put('revenue a month', total['revenue'])
        put('likely range', total['range'])
        put('downloads a month', total['downloads'])
        put('revenue per download of the month', total['per'])
        put('growth in 30 days', total['growth'])
        put('ratings', total['ratings'])
        put('live since', total['since'])
        put('maker', (more.get('开发者体量') if any(x['revenue'] and not x['ceiling'] for x in apps) else None) or apps[0]['developer'])
        put('top markets', more.get('主力市场(Top3)'))
        put('ads now', more.get('投放状态'))
        tiers = {}
        for p in (apple or {}).get('prices') or []:
            tiers.setdefault(p['name'], []).append(p['price'])
        put('prices', '; '.join('%s %s' % (k, ' / '.join(dict.fromkeys(v))) for k, v in tiers.items()) or (google or {}).get('iap_range') or 'none shown in the store')
        walls = [s['file'].split('/', 1)[1] for s in flow['screens'] if s['paywall']] if flow else []
        put('paywall on a real phone', '%d screens captured, %d of the paywall: %s' % (flow['total'], len(walls), ', '.join(walls)) if flow else 'not captured')
        below += ['', '## %s [%s]' % (apps[0]['name'], key)] + (['prices on screen: %s' % flow['pricing'], flow['complaints']] if flow else [])
        below += ['PAYWALL %s: %s' % (s['file'].split('/', 1)[1], one_line(s['copy'], 300)) for s in flow['screens'] if s['paywall']] if flow else []
        below += ['Meta ads running longest:'] + ['  ' + x for x in ads[key]] if ads[key] else []
        below += ['store pictures: ' + ', '.join(p.split('/', 1)[1] for p in shown)] if shown else []
        below += [x for x in (texts.get(key) or '').split('\n') if x.strip()]
    FOUND['rows'] = len(keys)
    a.query = ' '.join(re.sub(r'\W+', ' ', x).split()[0] if re.search(r'\w', x) else k for x, k in zip(names, keys))         # names the saved answer
    out = remarks + ['| | ' + ' | '.join(one_line(n, 40).replace('|', '/') for n in names) + ' |', '|---' * (len(keys) + 1) + '|']
    out += ['| %s | %s |' % (title, ' | '.join(row.get(k, '?') for k in keys)) for title, row in table.items()]
    out += ['Revenue per download counts the renewals of earlier users too: high with few downloads means old subscribers carry it.']
    return '\n'.join(out + below + (['', 'could not be read: ' + '; '.join(kit.GAPS)] if kit.GAPS else []))


# ---------------------------------------------------------------- small changes to the shared lookups

def cmd_apps(a):
    a.arg = ['min %g' % a.rev_min] if a.rev_min else []                # two searches that differ in this are two saved answers
    return tool.cmd_apps(a)


def cmd_aso(a):
    countries, texts, rows = [x.strip().lower() for x in re.split(r'[,|，]', a.country) if x.strip()], [], 0
    for country in countries:
        texts.append(tool.cmd_aso(argparse.Namespace(**dict(vars(a), country=country))))
        rows += FOUND['rows']
    FOUND['rows'], a.arg = rows, countries
    return '\n\n'.join(texts)


def cmd_playbooks(a):
    return tool.cmd_playbooks(a).replace('validate.py', 'compare.py')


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
    add('waves', tool.cmd_waves, 'search the proven niches', (('query',), {}), limit(8))
    add('wave', cmd_wave, 'one niche, every player', (('key',), {'help': 'key of a niche or of any app'}), lang)
    add('apps', cmd_apps, 'search all apps', (('query',), {'help': 'a name, or what it does, in any language; a|b with --scope all'}), (('--recent-days',), {'type': int, 'metavar': 'N', 'help': 'released in the last N days'}),
        (('--rev-min',), {'type': float, 'metavar': 'USD', 'help': 'estimated revenue a month at least'}), (('--scope',), {'choices': ('default', 'all'), 'default': 'default', 'help': 'all: also apps of any age with these very words in their texts'}), limit(30))
    add('compare', cmd_compare, 'two to four apps side by side', (('keys',), {'nargs': '+', 'help': 'keys, store links or names'}))
    add('app', cmd_app, 'one app in full', (('key',), {'help': 'key, store link or name'}))
    add('aso', cmd_aso, 'App Store search terms', (('terms',), {'help': 'comma separated'}), (('--country',), {'default': 'us', 'help': 'storefront, or several: us,jp,kr'}))
    add('playbooks', cmd_playbooks, 'search the how-to guides', (('query',), {}), lang)
    add('playbook', tool.cmd_playbook, 'read one guide', (('slug',), {}), (('--section',), {}), lang)
    add('social', tool.cmd_social, 'one live lookup of ads or posts, usually 1 credit', (('action',), {'help': 'meta_ads_search, meta_company_ads, tiktok_search, tiktok_comments, youtube_search, youtube_comments, youtube_transcript, reddit_search, reddit_comments (url=…), ig_profile …'}), (('--arg',), {'action': 'append', 'default': [], 'metavar': 'NAME=VALUE'}))
    return p


if __name__ == '__main__':
    tool.parser = parser
    tool.main()
