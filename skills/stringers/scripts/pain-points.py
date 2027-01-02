#!/usr/bin/env python3
"""A box of data for finding what users keep asking for and nobody fixes. It looks things up and decides nothing.

    python3 pain-points.py waves "recipe manager" --dir DIR                  # proven niches, searched by meaning; then: wave <key>, every player in one
    python3 pain-points.py apps "save recipes from instagram" --dir DIR      # 2.6M+ apps by name or meaning [--recent-days N] [--rev-min N]
    python3 pain-points.py apps "recipe keeper|save recipes" --scope all --sort newest --rev-max 1000 --dir DIR     # every app with these very words in
                                                                             # its texts, sorted: rev | newest | ratings. Those that stayed small are in here
    python3 pain-points.py app ios_360593530 "Paprika" --dir DIR             # one app or several: income, launch, its last 25 releases, prices, and what else its publisher earns
    python3 pain-points.py app ios_360593530 --grep "sync|share" --dir DIR   # only the releases that speak of it: was it ever fixed?
    python3 pain-points.py reviews ios_360593530 --dir DIR                   # up to 1,400 public reviews a country, sorted by how often such reviews hold a product gap
                                                                             # [--country us,gb] [--days 365] [--all-stars]; Google Play: reviews play_com.example.app
    python3 pain-points.py reviews all --grep "grocery|shopping list" --dir DIR     # among the reviews saved here: how many people, which versions, since when
    python3 pain-points.py screenshots ios_360593530 --dir DIR               # icon and store pictures, to look at and to show [--country us] [--limit 6]

DIR is one folder for the whole job: full answers in DIR/data/, pictures in DIR/evidence/, every call in DIR/trace.jsonl. Several agents may share
it: --by NAME notes who asked. Every review has an id, such as r14984068099: pain-points-report.py quotes it by that id, in its own words.

Reviews, releases, prices and pictures come from the public pages of the App Store and Google Play: no login, no quota. Names of reviewers are not kept.
Income and niches come from Stringers, 50 calls a day without a key; when they are used up the rest goes on. Income is a third-party estimate of store
income; "≤" is a ceiling. Standard library only. Exit codes: 0 ok, 2 bad input or network, 3 a key is needed or the quota is used up.
"""
import argparse
import collections
import concurrent.futures
import datetime
import hashlib
import html
import importlib.util
import json
import os
import random
import re
import sys
import threading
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
    print('pain-points.py: ' + message, file=sys.stderr)
    sys.exit(code)


geo = sibling('geo-gap.py')              # the same lookups, digests and trace, and its patience with Apple
angle, tool, kit, birds, money, one_line, FOUND = geo.angle, geo.tool, geo.kit, geo.birds, geo.money, geo.one_line, geo.FOUND
geo.die = angle.die = tool.die = kit.die = angle.waves.die = birds.die = die
tool.ROOM.update({'apps': 14000, 'app': 26000, 'reviews': 29000, 'screenshots': 9000})
NEWEST, HELPFUL = 1000, 400              # reviews read per country: the newest ones, and those others found most helpful, which reach back years
PAGES, ROUNDS, IDLE = 10, 6, 2           # the review feed: ten pages of fifty; how often blank ones are asked for again; rounds without news that end it
LONG, LIKED = 160, 10                    # letters that make a review long; thumbs that say "not only me"
KEEP = 6 * 3600                          # seconds saved reviews count as fresh
LINE = threading.Semaphore(4)            # requests for reviews at a time, for all apps together
FRONTS = dict(us=143441, gb=143444, ca=143455, au=143460, nz=143461, ie=143449, de=143443, fr=143442, es=143454, it=143450, nl=143452, se=143456, ch=143459, at=143445, pl=143478, jp=143462, kr=143466, cn=143465, tw=143470, hk=143463,
              sg=143464, id=143476, th=143475, vn=143471, ph=143474, my=143473, br=143503, mx=143468, tr=143480, sa=143479, ru=143469, **{'in': 143467})         # what Apple calls its storefronts


# ---------------------------------------------------------------- what is known of the apps of this folder

def ledger():
    try:
        with open(os.path.join(kit.OUT, 'data', 'apps.json'), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def enter(found):
    """Add to DIR/data/apps.json, from which the report fills its cards. A search row never replaces what `app` has read."""
    with kit.locked('apps'):
        known = ledger()
        for key, new in found.items():
            old = known.get(key) or {}
            known[key] = dict(new, **old) if old.get('read') and not new.get('read') else dict(old, **new)
        kit.write('data/apps.json', json.dumps(known, ensure_ascii=False, indent=1))


def key_for(asked, cc='us'):
    """(key, remark) for a key, a link, a package or a name. Names are looked up in Apple's public search: the one with the most ratings that starts with it."""
    asked = asked.strip()
    if kit.given_key(asked) or re.fullmatch(r'\d{6,11}', asked):
        return kit.given_key(asked) or 'ios_' + asked, ''
    if re.fullmatch(r'[A-Za-z]\w*(\.\w+){2,}', asked):
        return 'play_' + asked, ''
    rows = [r for r in searched(asked, cc) if kit.plain(r['trackName']).startswith(kit.plain(asked))]
    if not rows:
        return None, 'No app called "%s" in the App Store of %s: try its key, its store link, or `apps`.' % (asked, cc.upper())
    best = max(rows, key=lambda r: r.get('userRatingCount') or 0)
    others = ['%s [ios_%s]' % (r['trackName'], r['trackId']) for r in rows if r is not best][:4]
    return 'ios_%s' % best['trackId'], 'Asked for "%s": took %s [ios_%s]' % (asked, best['trackName'], best['trackId']) + ('. Others: ' + '; '.join(others) if others else '')


def searched(words, cc='us'):
    text = geo.apple('search "%s", %s' % (words, cc), 'https://itunes.apple.com/search?' + urllib.parse.urlencode({'term': words, 'entity': 'software', 'country': cc, 'limit': 50}))
    return [r for r in kit.as_json(text).get('results') or [] if r.get('kind') == 'software']


def chosen(a):
    """The keys asked for, each once, and what there is to say about how they were found."""
    found = [key_for(x, a.country.split(',')[0].strip().lower()) for x in a.key]
    return list(dict.fromkeys(k for k, _ in found if k)), [r for _, r in found if r]


# ---------------------------------------------------------------- searching apps

def since(days):
    return (datetime.date.today() - datetime.timedelta(days=days)).isoformat()


def cmd_apps(a):
    """By meaning, or with these very words and sorted. One call either way."""
    words = a.scope == 'all' or a.sort or a.rev_max
    limits = {k: v for k, v in (('age_max_days', a.recent_days), ('rev_min', a.rev_min), ('rev_max', a.rev_max)) if v}
    a.arg = ['%s %g' % x for x in limits.items()] + ([a.sort] if a.sort else [])
    parts = [x.strip() for x in a.query.split('|') if x.strip()]
    if words:
        text = kit.stringers('list_apps', dict(limits, keywords='|'.join(parts), scope='all', sort=a.sort or 'rev', limit=a.limit))
    else:
        text = kit.stringers('search_apps', dict(limits, query=' '.join(parts), limit=a.limit))
    if text is None and geo.SPENT:
        return apple_apps(a, parts)
    if text is None:
        die('the search failed (%s). That is a failed lookup, not an empty market: try again' % kit.LOG[-1].get('error'))
    rows = kit.found_apps(text.partition('\n\n另有 ')[0])
    lines, found = [], {}
    for r in rows:
        days = kit.one(r'上架 ([\d,]+) 天', r['line'], int)
        found[r['key']] = {'name': html.unescape(r['name']), 'developer': r['developer'], 'revenue': r['revenue'], 'ceiling': r['ceiling'], 'guess': '未上榜' in r['line'], 'launched': since(days)[:7] if days else None, 'stars': r['stars'], 'ratings': r['ratings']}
        niche = re.search(r'赛道「([^」]+)」', r['line'])
        lines.append(re.sub(r'([\d,]+) days old', lambda m: 'since %s' % since(int(m.group(1).replace(',', '')))[:7], tool.app_line(r)) + (' · niche: ' + niche.group(1) if niche else ''))
    enter(found)
    FOUND.update(rows=len(rows), full=text)
    tool.save_icons(list(found)[:tool.ICONS])
    head = '"%s", %s: %d apps%s' % (a.query, 'these very words in name or store text, sorted by %s' % (a.sort or 'rev') if words else 'by name and meaning, closest first', len(rows), ''.join(', %s=%g' % x for x in limits.items()))
    return '\n'.join([head, one_line(text.split('\n')[0], 160)] + lines + calls())


def apple_apps(a, parts):
    """The calls of today are used up: Apple's own search still tells who is there, since when, and how many rated it."""
    rows = {str(r['trackId']): r for x in parts for r in searched(x)}.values()
    order = {'newest': lambda r: r['releaseDate'], 'ratings': lambda r: r.get('userRatingCount') or 0}.get(a.sort)
    rows = (sorted(rows, key=order, reverse=True) if order else list(rows))[:max(a.limit, 25)]
    enter({'ios_%s' % r['trackId']: {'name': r['trackName'], 'developer': r['artistName'], 'launched': r['releaseDate'][:10], 'stars': r.get('averageUserRating') and round(r['averageUserRating'], 2), 'ratings': r.get('userRatingCount')} for r in rows})
    geo.faces({str(r['trackId']): r for r in rows[:tool.ICONS]})
    FOUND['rows'] = len(rows)
    return '\n'.join(['"%s", from Apple\'s public search: %d apps. The Stringers calls of today are used up, so income is unknown here, which is not "none"' % (a.query, len(rows))] +
                     ['[ios_%s] %s | since %s · %s★ %s · by %s' % (r['trackId'], r['trackName'], r['releaseDate'][:7], round(r.get('averageUserRating') or 0, 1), format(r.get('userRatingCount') or 0, ','), r['artistName']) for r in rows])


def calls():
    used = next((x for x in reversed(kit.LOG) if x.get('trial_used')), None)
    return ['', 'Stringers calls of today: %d of %d used' % (used['trial_used'], used['trial_limit'])] if used else []


# ---------------------------------------------------------------- one app: what it earns, what it changed, who stands behind it

RELEASE = re.compile(r'<!-- HTML_TAG_START -->((?:(?!HTML_TAG_START).)*?)<!-- HTML_TAG_END -->(?:(?!HTML_TAG_START).)*?<span[^>]*>([\w.]+)</span>\s*<time datetime="(\d{4}-\d\d-\d\d)"', re.S)


def shop_of(key, cc):
    """(what Apple says of an app, its releases on the store page)."""
    fetch, fronts, page = kit.store, birds.STOREFRONTS, []
    birds.STOREFRONTS = (cc,) + tuple(x for x in fronts if x != cc)

    def keep(call, what, url):
        text = geo.apple(what, url)
        page.extend([text] if call == 'apps.apple.com' and text else [])
        return text
    kit.store = keep
    try:
        fact = kit.read_apple(key[4:])
    finally:
        kit.store, birds.STOREFRONTS = fetch, fronts
    return fact, [{'version': v, 'date': d, 'text': html.unescape(re.sub(r'<[^>]+>', ' ', t)).strip()} for t, v, d in RELEASE.findall(page[0] if page else '')]


def library(key):
    """(the figures of an app at Stringers, the whole answer), in one call."""
    fetch, whole = kit.stringers, []

    def more(name, args):
        text = fetch(name, dict(args, sections='wave,release_notes,developer,description,research'))
        whole.extend([text] if text else [])
        return text
    kit.stringers = more
    try:
        app = kit.read_app(key)
    finally:
        kit.stringers = fetch
    text = whole[0] if whole else ''
    return (app, text) if text.startswith('# ') or '\n# ' in text else (None, text)


def cousins(text, name, key):
    """(the other apps of a publisher with what they earn, this same app in the other store)."""
    stem = lambda x: kit.plain(re.split(r'\s*[:：|(（]|\s[–—-]\s', x.strip())[0])
    mine = stem(name)
    rows = [{'name': n.strip(), 'key': k, 'ceiling': bool(re.search('≤|上限', rest)), 'revenue': kit.one(r'(\$[\d.,]+[KMB]?)', rest)} for n, k, rest in re.findall(r'(?m)^- (.+?)\(((?:ios|play)_[\w.]+) · ([^\n]*)\)', kit.part(text, '同一开发者的其他 App').split('\n## ')[0])]
    twin = lambda r: r['key'].split('_')[0] != key.split('_')[0] and len(mine) > 2 and (stem(r['name']).startswith(mine) or mine.startswith(stem(r['name'])) and len(stem(r['name'])) > 2)
    return [r for r in rows if not twin(r)], [r for r in rows if twin(r)]


def read_one(key, cc):
    app, text = library(key)
    fact, releases = shop_of(key, cc) if key.startswith('ios_') else (None, [])
    play = kit.read_play(key[5:]) if key.startswith('play_') else None
    if not app and not fact and not play:
        return None, 'Neither Stringers nor the store knows %s: check the key' % key
    app = app or {}
    name = html.unescape(app.get('name') or '') or (ledger().get(key) or {}).get('name') or ''
    if fact:
        name = (kit.as_json(geo.apple('name of ' + key, birds.LOOKUP + urllib.parse.urlencode({'id': key[4:], 'country': fact['country']}))).get('results') or [{}])[0].get('trackName') or name
    others, twins = cousins(text, name, key)
    sums = sum(kit.board.amount(r['revenue']) for r in others if r['revenue'] and not r['ceiling'])
    entry = {'read': True, 'name': name or key, 'developer': app.get('developer') or (fact or {}).get('developer'), 'launched': app.get('launched') or (fact or {}).get('released'), 'store': key.split('_')[0],
             'stars': app.get('stars') or ((fact or {}).get('stars') and round(fact['stars'], 2)), 'ratings': app.get('ratings') or (fact or {}).get('ratings'), 'updated': (fact or {}).get('updated') or None}
    if app:
        lead = app['figures'].split('\n')[0]
        entry.update(revenue=app['revenue'], ceiling=app['ceiling'], guess='未上榜' in lead, others=len(others), others_income=round(sums), twin=[{k: r[k] for k in ('key', 'revenue', 'ceiling')} for r in twins])
    enter({key: {k: v for k, v in entry.items() if v is not None}})
    out = ['# %s [%s]' % (name or key, key), '']
    if app:
        out += ['## Figures, %s' % app['page'], re.sub(r'(?m)^(?:商店页|支持语言)[^\n]*\n?', '', app['figures']).strip()] + (['! the revenue is a ceiling, not income'] if app['ceiling'] else [])
        out += ['niche: ' + one_line(app['niche'], 400)] if app['niche'] and not app['niche'].startswith('不在我们归出') else []
        out += ['! the same app in the other store: %s [%s] %s a month, not in the figure above' % (one_line(r['name'], 50), r['key'], ('≤' if r['ceiling'] else '') + (r['revenue'] or 'no estimate')) for r in twins]
        out += ['', '## Its publisher, %s: %d other apps on record, together %s a month' % (app['developer'], len(others), money(sums) if sums else '$0 or no estimate')]
        out += ['- %s [%s] %s' % (one_line(r['name'], 50), r['key'], ('≤' if r['ceiling'] else '') + (r['revenue'] or 'no estimate')) for r in others[:12]]
    else:
        out += ['! no income here: %s' % ('the Stringers calls of today are used up, which is not "earns nothing"' if geo.SPENT else 'not in the Stringers library')]
    if fact:
        out += ['', '## App Store of %s: %s stars, %s ratings, since %s, version %s of %s, %s' % (fact['country'].upper(), fact['stars'] and round(fact['stars'], 2), format(fact['ratings'] or 0, ','), fact['released'], fact['version'], fact['updated'], fact['genre'])]
        tiers = {}
        for p in fact['prices']:
            tiers.setdefault(p['name'], []).append(p['price'])
        out += ['in-app purchases: ' + ('; '.join('%s %s' % (k, ' / '.join(dict.fromkeys(v))) for k, v in tiers.items()) or 'none shown on its page')]
        out += ['same developer there: ' + '; '.join('%s (%s ratings)' % (p['name'], format(p['ratings'], ',')) for p in sorted(fact['portfolio'], key=lambda p: -p['ratings'])[:8])] if fact['portfolio'] else []
    if play:
        out += ['', '## Google Play: %s installs, in-app purchases %s' % (play['installs'], play['iap_range'] or 'none shown')]
    if not releases:
        releases = [{'version': v, 'date': d, 'text': t} for v, d, t in re.findall(r'(?m)^- v?([\w.]+) \((\d{4}-\d\d-\d\d)\): (.*)$', app.get('releases') or '')]
    kit.write('data/releases-%s.json' % key, json.dumps(releases, ensure_ascii=False, indent=1))
    return (key, out, releases, app), ''


def release_lines(releases, pattern=None, most=330):
    """What was released, newest first; with words, only the lines that have them."""
    out = []
    for r in releases:
        said = [x.strip(' -•*·') for x in r['text'].split('\n') if x.strip()]
        said = [x for x in said if pattern.search(x)] if pattern else said
        out += ['- v%s %s: %s' % (r['version'], r['date'], one_line(' / '.join(said), most))] if said else []
    return out


def cmd_app(a):
    keys, out = chosen(a)
    pattern, read = words_of(a.grep) if a.grep else None, 0
    for key in keys:
        made, why = read_one(key, a.country.split(',')[0].strip().lower())
        if not made:
            out.append(why)
            continue
        key, lines, releases, app = made
        read += 1
        tool.save_icons([key]) if not geo.SPENT or key.startswith('play_') else None
        span = '%d releases on record, %s to %s' % (len(releases), releases[-1]['date'], releases[0]['date']) if releases else 'no releases on record'
        if pattern:
            hits = release_lines(releases, pattern, 900)
            out += ['# %s' % lines[0].lstrip('# '), '## Releases that speak of "%s": %d; %s' % (a.grep, len(hits), span)] + (hits or ['none of them says so. Notes such as "bug fixes" hide things: this is no proof that nothing was done'])
            continue
        out += lines + ['', '## Releases, newest first: ' + span] + release_lines(releases)
        about, research = (app.get('about') or '').strip(), kit.clean(app.get('research') or '')
        out += ['', '## In its own words', one_line(about, 900)] if about else []
        out += ['', '## Research published by Stringers, credit it as theirs', one_line(research, 1800)] if len(research) > 200 else []
        out.append('')
    FOUND['rows'], a.key, a.arg = read, ' '.join(keys), ['words ' + a.grep] if a.grep else []
    return '\n'.join(out + calls())


# ---------------------------------------------------------------- reviews

def words_of(text):
    try:
        return re.compile(text, re.I)
    except re.error:
        return re.compile('|'.join(re.escape(x) for x in text.split('|')), re.I)


def either(text):
    """A pattern written over several lines, its spaces kept."""
    return re.compile(re.sub(r'\n\s*', '', text), re.I)


# Rough readings of a review by its words. They sort and count; they do not judge.
FEES = either(r"""refund|charged|overcharg|billed|billing|cancel\w* (?:my |the |your )?(?:subscription|trial|membership)|free trial|auto.?renew|scam|rip.?off|money back|stole
    |退款|扣费|扣款|扣了|乱收费|自动续费|骗钱|骗子|返金|課金され|解約|환불|결제|kündig|abgebucht|rückerstattung|remboursement|prélev|reembolso|cobrar""")
BROKEN = either(r"""crash|freez|froze|won'?t (?:open|load|start|launch|let me (?:log|sign))|not (?:open|load)ing|(?:doesn|don|didn)['’]?t (?:even )?(?:open|load|work)|stopped working|log ?in|sign ?in|black screen|white screen|glitch|\bbugs?\b|\bbuggy\b|laggy
    |闪退|崩溃|打不开|登录不|登不上|卡死|白屏|黑屏|落ちる|開かない|起動しない|ログイン|튕|안 열|stürzt|absturz|öffnet nicht|plante|ne s'ouvre|se cierra|no abre""")
WORSE = either(r"""used to (?:be|love|have|let|work|like)|(?:since|after|with) (?:the |this |that |your )?(?:\w+ ){0,2}(?:update|version|redesign|upgrade)|(?:new|latest|recent) (?:update|version|ui|interface|design|layout|look)|old(?:er)? (?:version|one|ui|interface|design|layout)
    |(?:bring|brought|put|give (?:me|us)|want|go(?:ing)?) (?:\w+ ){0,3}back|got(?:ten)? worse|(?:took|taken|taking) away|remov(?:ed|ing)|no longer|downgrad|ruined|revert
    |改版|旧版|老版本|新版|更新(?:后|之后|完)|变差|变难用|越来越|砍掉|取消了|改回|アップデート(?:後|して|で)|前の(?:バージョン|方)|改悪|戻して|업데이트|예전|nach dem (?:letzten )?update|früher|depuis la (?:dernière )?mise|avant|desde la (?:última )?actualización|antes""")
LEAVING = either(r"""switch(?:ed|ing)? (?:\w+ )?(?:to|from|back|over)|mov(?:ed|ing) (?:\w+ )?(?:to|from|over)|(?:better|worse|cheaper|easier|more \w+|less \w+) than|alternative|compared (?:to|with)|unlike|(?:went|going|gone) (?:back )?to|(?:other|another|different|better) (?:\w+ )?apps?\b|competit
    |换成|换到|转(?:到|用|投)|不如|比不上|替代|竞品|別のアプリ|他のアプリ|乗り換え|다른 (?:앱|어플)|갈아|wechs|andere apps?|autre (?:app|application)|otra (?:app|aplicación)""")
PRICED = either(r"""pay ?wall|subscription|too expensive|overpriced|greed|(?:free|basic) (?:version|tier|plan|account)|limit(?:ed|s)? (?:\w+ ){0,3}(?:free|recipes?|notes?|notebooks?|uses?|scans?|items?)|only (?:lets?|allows?|get|gives?)|(?:have|need|want\w*|forc\w*|make\w*) (?:\w+ ){0,3}(?:to )?(?:pay|upgrade|subscribe)|one.?time (?:purchase|payment|fee)|lifetime|behind a
    |付费|收费|订阅|会员|太贵|免费版|免费额度|限制|买断|サブスク|有料|無料版|高すぎ|買い切り|구독|유료|무료|비싸|abo\b|abonnement|kostenpflichtig|zu teuer|payant|trop cher|suscripción|de pago|muy caro""")
ASKING = either(r"""\bwish|would (?:be (?:so |really |very |even )?(?:nice|great|good|better|helpful|awesome|perfect|amazing|useful|cool)|love|like (?:to|it|a|the))|could (?:you|we|they) (?:please )?(?:add|bring|make|have|get)|should (?:add|have|allow|let|be able)
    |(?:please|pls) (?:add|fix|bring|make|let|give|allow|consider|put|stop)|need(?:s)? (?:a|an) (?:way|option|button|feature|better)|missing|\black(?:s|ing)?\b|no (?:way|option|ability) (?:to|for)|(?:can(?:no|'|’)?t|unable to|can not) (?:even )?(?!believe|recommend|open|log|sign|wait|stand|say|get (?:in|it to)|use (?:it|the app|this))\w+|there(?:'|’)?s no (?:way|option|ability)
    |if (?:only|there was|there were|you could)|feature request|suggest(?:ion|ed)?\b|only (?:complaint|issue|problem|downside|drawback)|\bhope (?:you|they|the dev)
    |希望|建议|建議|要是|如果能|没有|沒有|不能|无法|無法|缺少|最好|能不能|ほしい|欲しい|できない|できれば|お願い|したい|いいのに|했으면|좋겠|없어|안 되|wünsch|fehlt|leider|wäre|könnte|j'aimerais|dommage|manque|il faudrait|ojalá|falta|me gustaría|deberían""")


def weight(text):
    """Length in letters; Chinese, Japanese and Korean say as much in half of them."""
    return len(text) + len(re.findall(r'[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]', text))


def whole(r):
    return (r['title'] + ' — ' if r['title'] else '') + r['text']


def feed(app_id, cc, sort):
    """({page: rows}, requests made, trouble). Only the feed tells the version a review was written on. Most of its answers are blank though there are reviews,
    for hours at times, and a blank one stays blank under its address: the missing pages are asked for again under fresh addresses, a few times."""
    got, made, idle, trouble = {}, 0, 0, ''

    def page(n):
        url = 'https://itunes.apple.com/%s/rss/customerreviews/page=%d/id=%s/sortBy=%s/json?x=%d' % (cc, n, app_id, sort, random.randrange(10 ** 9))
        with LINE:
            try:
                rows = (kit.as_json(kit.fetch_bytes(url, timeout=20).decode('utf-8', 'replace')).get('feed') or {}).get('entry') or []
            except urllib.error.HTTPError as exc:
                return exc.code
            except (OSError, ValueError) as exc:
                return type(exc).__name__
        rows = [r for r in (rows if isinstance(rows, list) else [rows]) if 'im:rating' in r]
        return [{'id': 'r' + r['id']['label'], 'stars': int(r['im:rating']['label']), 'title': r['title']['label'].strip(), 'text': r['content']['label'].strip(), 'date': r['updated']['label'][:10], 'version': (r.get('im:version') or {}).get('label') or '',
                 'likes': int((r.get('im:voteSum') or {}).get('label') or 0), 'country': cc, 'store': 'ios', 'by': 'recent' if sort == 'mostRecent' else 'helpful'} for r in rows]
    throttled = 0
    with concurrent.futures.ThreadPoolExecutor(5) as ex:
        for n in range(ROUNDS):
            last = min([p for p, rows in got.items() if len(rows) < 50], default=PAGES)              # a page that is not full is the last one
            top = min(last, max(got) + 3) if got else 4
            todo = [p for p in range(1, top + 1) if p not in got] * 2
            if not todo or idle >= IDLE:
                break
            time.sleep(0.3 if n else 0)
            before, answers = len(got), list(ex.map(page, todo))
            made += len(todo)
            for p, rows in zip(todo, answers):
                if isinstance(rows, list) and rows:
                    got[p] = rows
            bad = [x for x in answers if not isinstance(x, list)]
            if 403 in bad or 429 in bad:                     # Apple asks for a breather; do not hang for minutes
                trouble = 'Apple asked to slow down'
                throttled += 1
                if (403 in bad and not got) or throttled >= 2:
                    break
                time.sleep(3)
            elif len(bad) == len(answers):
                trouble = str(bad[0])
            idle = 0 if len(got) > before else idle + 1
    return got, made, trouble if not got or 'slow' in trouble else ''


def listed(app_id, cc, sort, most):
    """(the reviews the iTunes app itself lists for this storefront, trouble): newest (4) or most helpful (1), 200 to a request. No login; it does not tell the version."""
    rows, trouble = [], ''
    for start in range(0, most, 200):
        url = 'https://itunes.apple.com/WebObjects/MZStore.woa/wa/userReviewsRow?id=%s&displayable-kind=11&startIndex=%d&endIndex=%d&sort=%d&appVersion=all' % (app_id, start, start + 200, sort)
        for pause in (2, 15, None):
            try:
                with LINE:
                    part = json.loads(kit.fetch_bytes(url, {'User-Agent': 'iTunes/12.13 (Macintosh; OS X 10.15.7) AppleWebKit/605.1.15', 'X-Apple-Store-Front': '%d,29' % FRONTS[cc]}, 30).decode('utf-8', 'replace')).get('userReviewList') or []
                break
            except (OSError, ValueError) as exc:
                part, trouble = None, 'HTTP %d' % exc.code if isinstance(exc, urllib.error.HTTPError) else type(exc).__name__
                if pause is None:
                    return rows, trouble
                time.sleep(pause)
        rows += [{'id': 'r' + str(r['userReviewId']), 'stars': int(r['rating']), 'title': (r.get('title') or '').strip(), 'text': (r.get('body') or '').strip(), 'date': r['date'][:10], 'version': '', 'likes': int(r.get('voteSum') or 0),
                  'country': cc, 'store': 'ios', 'by': 'recent' if sort == 4 else 'helpful'} for r in part]
        if len(part) < 200:
            break
    return rows, '' if rows else trouble


def from_apple(app_id, countries):
    """(rows, remarks): the newest reviews of each country and its most helpful ones, with the version where the feed tells it."""
    rows, notes = {}, []
    span = lambda part: '%d, %s to %s' % (len(part), min(r['date'] for r in part), max(r['date'] for r in part)) if part else 'none'
    for cc in countries:
        with concurrent.futures.ThreadPoolExecutor(4) as ex:
            jobs = [ex.submit(listed, app_id, cc, sort, most) for sort, most in ((4, NEWEST), (1, HELPFUL))] if cc in FRONTS else []
            feeds = [ex.submit(feed, app_id, cc, sort) for sort in ('mostRecent', 'mostHelpful')]
            came, (new, old) = [j.result() for j in jobs] or [([], 'not listed for %s' % cc)] * 2, [[r for page in f.result()[0].values() for r in page] for f in feeds]
        for r in came[0][0] + came[1][0] + new + old:
            known = rows.setdefault(r['id'], r)
            known['version'] = known['version'] or r['version']
        for what, (part, trouble), spare in (('newest', came[0], new), ('most helpful', came[1], old)):
            kit.LOG.append(dict({'layer': 'store', 'call': 'App Store reviews', 'what': '%s %s, %s' % (app_id, what, cc), 'status': 200, 'ms': 0}, **({'error': trouble} if trouble and not spare else {})))
            notes.append('%s %s: %s' % (cc.upper(), what, span(part or spare) if part or spare else 'none came (%s), which is not "no reviews"' % trouble if trouble else 'none'))
    return list(rows.values()), notes


def dated(key, rows, cc):
    """A review without its version gets `near`: the version that was the newest in the store on its day, as far back as the release notes go."""
    bare = [r for r in rows if not r['version']]
    releases = sorted(shop_of(key, cc)[1], key=lambda x: x['date'], reverse=True) if bare else []
    for r in bare:
        near = next((x['version'] for x in releases if x['date'] <= r['date']), '')
        if near:
            r['near'] = near
    return ['versions: %d of %d as the reviewer had them; ~v marks the newest one in the store on that day' % (len(rows) - len(bare), len(rows))] if bare else []


def from_play(package):
    """Google Play's most relevant recent reviews, 150 a star: they have the thumbs of other users."""
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        came = list(ex.map(lambda s: kit.read_play_reviews(package, s, 150), (1, 2, 3, 4, 5)))
    rows = [dict({'version': ''}, **r, country='us', by='relevant') for part in came for r in part]
    for r in rows:
        r.update(id='p' + hashlib.sha256((package + str(r.pop('id', None) or r['text'])).encode()).hexdigest()[:10], version=r['version'] or '', likes=r.get('likes') or 0)
    return rows, ['Google Play US: %d, %s to %s, the most relevant ones of each star, so their numbers say nothing about the share of stars' % (len(rows), min(r['date'] for r in rows), max(r['date'] for r in rows)) if rows else 'Google Play: none came']


def from_library(key, days):
    """With a key, the reviews Stringers keeps, 1-4 stars, over a longer time than the feed. It shortens them."""
    if not kit.has_key():
        return [], []
    text = kit.stringers('get_app', {'key': key, 'sections': 'reviews,release_notes', 'review_max_rating': 4, 'review_days': days or 3650})
    rows = [{'id': 'l' + hashlib.sha256((key + date + words).encode()).hexdigest()[:10], 'stars': int(stars), 'title': title.strip(), 'text': words.strip(), 'date': date, 'version': kit.one(r'\bv([\d.]+)', more) or '', 'likes': kit.one(r'(\d+) ?(?:赞|人觉得)', more, int) or 0,
             'country': '', 'store': key.split('_')[0], 'by': 'library'} for date, stars, more, title, words in re.findall(r'(?m)^- \[(\d{4}-\d\d-\d\d) · (\d)★([^\]]*)\]\s*(?:「(.*?)」)?(.*)$', text or '') if words.strip()]
    return rows, ['Stringers library: %d, shortened' % len(rows)] if rows else []


def shelf(key):
    return os.path.join(kit.OUT, 'data', 'reviews-%s.json' % key)


def saved(key):
    try:
        with open(shelf(key), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def collect(key, countries, days):
    """The reviews of one app, kept in DIR/data/reviews-<key>.json; asked for again only for a new country or after six hours."""
    old = saved(key)
    fresh = old and time.time() - os.path.getmtime(shelf(key)) < KEEP
    need = [c for c in countries if not fresh or c not in old['countries']] if key.startswith('ios_') else [] if fresh else ['us']
    if not need:
        return old
    rows, notes = from_apple(key[4:], need) if key.startswith('ios_') else from_play(key[5:])
    notes += dated(key, rows, need[0]) if key.startswith('ios_') and rows else []
    more, said = from_library(key, days)
    rows = {r['id']: r for r in (old['rows'] if old else []) + rows}
    seen = {kit.plain(r['text'])[:80] for r in rows.values()}
    rows.update({r['id']: r for r in more if kit.plain(r['text'])[:80] not in seen})
    once = {(kit.plain(r['text']) or r['id'], r['stars']): r for r in sorted(rows.values(), key=lambda r: r['date'])}          # one person who posts the same words twice is one person
    name = (ledger().get(key) or {}).get('name') or (key.startswith('ios_') and ((geo.facts([key[4:]], need[0]) or {}).get(key[4:]) or {}).get('trackName')) or ''
    data = {'key': key, 'name': name, 'asof': datetime.date.today().isoformat(), 'countries': sorted(set((old or {}).get('countries') or []) | set(need)) if any(r['store'] == 'ios' or key.startswith('play_') for r in rows.values()) else [],
            'notes': ((old or {}).get('notes') or [] if fresh else []) + notes + said, 'rows': sorted(once.values(), key=lambda r: (r['date'], r['id']), reverse=True)}
    if rows:
        kit.write('data/reviews-%s.json' % key, json.dumps(data, ensure_ascii=False, indent=0))
    return data


def brands(key):
    """Names of the other apps of this folder that stand for nothing else: a review that has one names a rival."""
    plain = {'recipe', 'recipes', 'notes', 'simple', 'daily', 'smart', 'super', 'photo', 'video', 'music', 'meal', 'note', 'cooking', 'kitchen', 'grocery', 'health', 'habit', 'sleep', 'money', 'budget'}
    first = {re.split(r'[\s:–—\-,|]', x.get('name', '').strip())[0] for k, x in ledger().items() if k != key}
    mine = re.split(r'[\s:–—\-,|]', (ledger().get(key) or {}).get('name', '').strip())[0].lower()
    return [x for x in first if len(x) > 4 and x.lower() not in plain and x.lower() != mine]


def buckets(rows, key, days):
    """The reviews in the order in which they are worth reading: a blind reading of 1,500 found a product gap in 38% of the long 3-4 star ones, in 9% of the 1 star ones."""
    start, names = since(days) if days else '', brands(key)
    rival = re.compile(r'\b(?:%s)\b' % '|'.join(map(re.escape, names)), re.I) if names else None
    parts = collections.OrderedDict((k, []) for k in ('mid', 'two', 'one', 'past', 'glad'))
    for r in rows:
        text, tags = whole(r), []
        tags += ['worse'] if WORSE.search(text) else []
        tags += ['rival'] if LEAVING.search(text) or rival and rival.search(text) else []
        tags += ['price'] if PRICED.search(text) else []
        r = dict(r, tags=tags, asks=bool(ASKING.search(text)))
        long = weight(r['text']) >= LONG
        if r['stars'] == 5:
            if long and r['asks'] and r['date'] >= start:
                parts['glad'].append(r)
        elif r['date'] < start:
            if long and r['stars'] > 1 or r['likes'] >= LIKED:
                parts['past'].append(r)
        elif r['stars'] in (3, 4) and long:
            parts['mid'].append(r)
        elif r['likes'] >= LIKED or r['stars'] == 2 and long:
            parts['two'].append(r)
        elif r['stars'] == 1 and tags and weight(r['text']) >= 60 and not (BROKEN.search(text) and tags == ['price']):
            parts['one'].append(r)
    for name, part in parts.items():
        part.sort(key=lambda r: ((r['likes'], r['date']) if name == 'past' else (len(r['tags']) + 2 * r['asks'], r['date']) if name == 'one' else (r['likes'] >= LIKED, r['asks'], r['date'])), reverse=True)
    return parts


TITLES = {'mid': '3-4 stars and long: read these first', 'two': '2 stars and long, and whatever %d or more others found helpful' % LIKED, 'one': '1 star that says it got worse, names another app, or hits the price or the free limit (charges and crashes alone left out)',
          'past': 'Older than that, 2-4 stars and long, most helpful first: is it an old wound?', 'glad': '5 stars that still ask for something'}


def version(r):
    return 'v' + r['version'] if r['version'] else '~v' + r['near'] if r.get('near') else ''


def review_line(r, most=650):
    tags = ''.join(' #' + x for x in r.get('tags') or [])
    return '[%s] %d★ %s%s%s%s%s: %s' % (r['id'], r['stars'], r['date'], ' ' + version(r) if version(r) else '', ' ' + r['country'] if r['country'] else '', ' +%d' % r['likes'] if r['likes'] else '', tags, one_line(whole(r), most))


def fit(rows, room, most=650):
    """As many lines as the room holds, and a word on the rest."""
    out, used = [], 0
    for i, r in enumerate(rows):
        line = review_line(r, most)
        used += len(line.encode()) + 1
        if used > room and i > 2:
            return out + ['… %d more in the file' % (len(rows) - i)]
        out.append(line)
    return out


def counted(rows):
    """A table of the stars and of what the words point at."""
    out = ['| | reviews | long | charges or price | crashes, bugs, login | asks for something |', '|---|---|---|---|---|---|']
    for s in (1, 2, 3, 4, 5):
        part = [r for r in rows if r['stars'] == s]
        share = lambda test: '%d%%' % round(100 * sum(bool(test(r)) for r in part) / len(part)) if part else '-'
        out.append('| %d★ | %d | %s | %s | %s | %s |' % (s, len(part), share(lambda r: weight(r['text']) >= LONG), share(lambda r: FEES.search(whole(r)) or PRICED.search(whole(r))), share(lambda r: BROKEN.search(whole(r))), share(lambda r: ASKING.search(whole(r)))))
    return out


def noise(rows):
    """What of it is money, breakdowns and venting, said aloud so that nobody takes the count of reviews for a count of wishes."""
    def one(stars):
        part = [r for r in rows if r['stars'] in stars]
        loud = sum(bool(FEES.search(whole(r)) or PRICED.search(whole(r)) or BROKEN.search(whole(r))) and not ASKING.search(whole(r)) for r in part)
        brief = sum(not (FEES.search(whole(r)) or PRICED.search(whole(r)) or BROKEN.search(whole(r)) or ASKING.search(whole(r))) and weight(r['text']) < LONG for r in part)
        return '%d%% (%d money or breakdowns, %d short and general, of %d)' % (round(100 * (loud + brief) / len(part)), loud, brief, len(part)) if part else '-'
    return 'Likely noise, asking for nothing: 1★ %s; 3-4★ %s. Counted by words, which misses much: read one by one, 91%% of 1★ and 72%% of 3-4★ held no product gap' % (one((1,)), one((3, 4)))


def about(data, a, room):
    key, rows = data['key'], data['rows']
    name = '%s [%s]' % (data['name'], key) if data['name'] else '[%s]' % key
    if not rows:
        return ['# %s: no reviews came' % name] + data['notes'], ''
    recent = [r for r in rows if not a.days or r['date'] >= since(a.days)]
    parts = buckets(rows, key, a.days)
    head = ['# %s: %d reviews read, %d of them from the last %s days' % (name, len(rows), len(recent), a.days or 'all')] + ['- ' + x for x in data['notes']] + ['', 'The last %s days:' % (a.days or 'all')] + counted(recent) + [noise(recent)]
    shown = [k for k in parts if k != 'glad' or a.all_stars]
    shares = {'mid': .46, 'two': .2, 'one': .2, 'past': .14, 'glad': .12}
    left = room - len('\n'.join(head).encode()) - 700
    short, full = list(head), list(head)
    for i, k in enumerate(shown, 1):
        title = ['', '## %d. %s: %d' % (i, TITLES[k], len(parts[k]))]
        short += title + fit(parts[k], left * shares[k] / sum(shares[x] for x in shown))
        full += title + [review_line(r, 9000) for r in parts[k]]
    taken = {r['id'] for k in shown for r in parts[k]}
    rest = [r for r in rows if r['id'] not in taken and (r['stars'] < 5 or a.all_stars)]
    full += ['', '## The rest, newest first: %d' % len(rest)] + [review_line(r, 9000) for r in rest]
    return short, '\n'.join(full)


def saved_keys():
    return sorted(x[8:-5] for x in os.listdir(os.path.join(kit.OUT, 'data')) if re.fullmatch(r'reviews-(?:ios|play)_[\w.]+\.json', x))


def cmd_reviews(a):
    countries = [x.strip().lower() for x in re.split(r'[,|，]', a.country) if x.strip()]
    keys, out = (saved_keys(), []) if a.key == ['all'] else chosen(a)
    if not keys:
        FOUND.update(rows=0, status='no such app')
        return '\n'.join(out or ['No reviews are saved in this folder yet: run `reviews <key>` first.'])
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        read = list(ex.map(lambda k: collect(k, countries, a.days) if a.key != ['all'] else saved(k), keys))
    FOUND['rows'] = sum(len(d['rows']) for d in read)
    if a.grep:
        out += grepped(read, a)
    else:
        made = [about(d, a, (tool.ROOM['reviews'] - 1200) // len(read)) for d in read]
        out += [x for short, _ in made for x in short + ['']]
        FOUND['full'] = '\n\n'.join(full for _, full in made)
    a.key, a.arg = ' '.join(keys) if a.key != ['all'] else 'all', (['words ' + a.grep] if a.grep else []) + (['all stars'] if a.all_stars else [])
    return '\n'.join(out)


def grepped(read, a):
    """Who says it: how many people, how many stars they gave, since when and through which versions. A hit is a word, so the lines are there to be read."""
    pattern, out, full, total = words_of(a.grep), [], [], 0
    room = (tool.ROOM['reviews'] - 1500) // len(read)
    for d in read:
        hits = [r for r in d['rows'] if pattern.search(whole(r)) and (r['stars'] < 5 or a.all_stars)]
        base = [r for r in d['rows'] if r['stars'] < 5 or a.all_stars]
        total += len(hits)
        name = '%s [%s]' % (d['name'], d['key']) if d['name'] else '[%s]' % d['key']
        if not hits:
            out += ['', '## %s: nobody among %d%s' % (name, len(base), '' if a.all_stars else ' (1-4 stars)')]
            continue
        versions = list(dict.fromkeys(version(r).lstrip('~') for r in reversed(hits) if version(r)))
        year = [r for r in hits if r['date'] >= since(365)]
        out += ['', '## %s: %d people of %d%s' % (name, len(hits), len(base), '' if a.all_stars else ' (1-4 stars)'),
                'stars %s | first %s, last %s, %d in the last 365 days | %d versions%s' % (' '.join('%d★ %d' % (s, sum(r['stars'] == s for r in hits)) for s in range(1, 6) if any(r['stars'] == s for r in hits)), hits[-1]['date'], hits[0]['date'], len(year), len(versions), ', %s to %s' % (versions[0], versions[-1]) if versions else '')]
        order = sorted(hits, key=lambda r: (r['stars'] in (3, 4) and weight(r['text']) >= LONG, r['likes'] >= LIKED, r['date']), reverse=True)
        out += fit([dict(r, text=around(r, pattern)) for r in order], room - 300, 420)
        full += ['', '## ' + name] + [review_line(r, 9000) for r in order]
    FOUND.update(rows=total, full='\n'.join(full))
    return ['"%s": %d people in %d app%s. One review is one person. These are word hits: read them, take out those that mean something else, and count again before you quote a number' % (a.grep, total, len(read), 's' * (len(read) != 1))] + out


def around(r, pattern, room=330):
    """The part of a long review where the words are."""
    m = pattern.search(r['text'])
    at = m.start() if m else 0
    start = max(0, at - room // 2) if len(r['text']) > room + 60 else 0
    return ('…' if start else '') + r['text'][start:]


# ---------------------------------------------------------------- pictures

def cmd_screenshots(a):
    cc = a.country.split(',')[0].strip().lower()
    keys, out = chosen(a)
    facts = geo.facts([k[4:] for k in keys if k.startswith('ios_')], cc) or {} if any(k.startswith('ios_') for k in keys) else {}
    geo.faces(facts)
    for key in keys:
        if key.startswith('ios_'):
            fact = facts.get(key[4:]) or {}
            icon, name = fact.get('artworkUrl512'), fact.get('trackName')
            sets = [('ios', fact.get('screenshotUrls') or [], '600x1300', a.limit), ('ipad', fact.get('ipadScreenshotUrls') or [], '1100x1100', max(2, a.limit // 2))]
        else:
            page = kit.read_play(key[5:]) or {}
            icon, name, sets = page.get('icon'), (ledger().get(key) or {}).get('name'), [('play', page.get('shots') or [], '600x1300', a.limit)]
            tool.save_icons([key])
        jobs = [([kit.sized(icon, '256x256')] if icon else [], key, 'icon')] + [([kit.sized(u, box)], key, 'store-%s-%d' % (side, i)) for side, urls, box, most in sets for i, u in enumerate(urls[:most], 1)]
        paths = [p for p in kit.save_images(jobs) if p]
        FOUND['rows'] = (FOUND['rows'] or 0) + len(paths)
        out += ['%s [%s], store of %s: %s' % (name or '?', key, cc.upper(), ' '.join(p.split('/', 1)[1] for p in paths) or 'no pictures came: not sold there, or the key is wrong')]
    a.key = ' '.join(keys)
    return '\n'.join(out + ['', 'Paths are from evidence/, as the report takes them. Look at them before you show them.'])


# ---------------------------------------------------------------- the run

def parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, epilog=tool.key_state().replace('`social` works here', 'the longer review library is open').replace('`social` needs one', 'all commands work, 50 Stringers calls a day'))
    sub = p.add_subparsers(dest='cmd', required=True)

    def add(name, run, what, *args):
        s = sub.add_parser(name, help=what)
        for flags, more in args:
            s.add_argument(*flags, **more)
        s.add_argument('--dir', help='folder of this job: answers, pictures and trace.jsonl are kept there')
        s.add_argument('--by', help='who is asking, when several agents share the folder')
        s.set_defaults(run=run)
    keys = (('key',), {'nargs': '+', 'help': 'key, store link, package or name; several at once'})
    country = (('--country',), {'default': 'us', 'help': 'storefront (default us)'})
    grep = lambda what: (('--grep',), {'metavar': 'WORDS', 'help': what})
    add('waves', tool.cmd_waves, 'search the proven niches', (('query',), {}), (('--limit',), {'type': int, 'default': 8}))
    add('wave', angle.cmd_wave, 'one niche, every player', (('key',), {'help': 'key of a niche or of any app'}), (('--lang',), {'choices': ('zh', 'en'), 'default': 'zh'}))
    add('apps', cmd_apps, 'search all apps, also those that stayed small', (('query',), {'help': 'a name, or what it does, in any language; a|b with --scope all'}), (('--rev-min',), {'type': float, 'metavar': 'USD', 'help': 'estimated revenue a month at least'}), (('--rev-max',), {'type': float, 'metavar': 'USD', 'help': 'at most: who tried it and stayed small'}),
        (('--recent-days',), {'type': int, 'metavar': 'N', 'help': 'released in the last N days'}), (('--scope',), {'choices': ('default', 'all'), 'default': 'default', 'help': 'all: these very words in name or store text, instead of by meaning'}), (('--sort',), {'choices': ('rev', 'newest', 'ratings'), 'help': 'with these very words, in this order (implies --scope all)'}),
        (('--limit',), {'type': int, 'default': 30, 'help': 'rows (default 30; without a key Stringers gives 10)'}))
    add('app', cmd_app, 'one app or several: income, publisher, releases, prices', keys, country, grep('only the releases that have these words (a|b)'))
    add('reviews', cmd_reviews, 'public reviews, the telling ones first', (keys[0], dict(keys[1], help=keys[1]['help'] + '; all = every app read in this folder')), (country[0], dict(country[1], help='storefront, or several: us,gb,ca')), (('--days',), {'type': int, 'default': 365, 'metavar': 'N', 'help': 'what counts as recent (default 365, 0 = all)'}),
        (('--all-stars',), {'action': 'store_true', 'help': 'the 5 star ones too'}), grep('count and show the saved reviews that have these words (a|b)'))
    add('screenshots', cmd_screenshots, 'icon and store pictures', keys, country, (('--limit',), {'type': int, 'default': 6, 'help': 'pictures an app (default 6)'}))
    return p


def main():
    if {'apps', 'app', 'reviews', 'screenshots'} & set(sys.argv[1:2]):
        kit.stringers = geo.unhindered(kit.stringers)
    tool.parser = parser
    tool.main()


if __name__ == '__main__':
    main()
