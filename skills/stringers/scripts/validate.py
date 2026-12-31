#!/usr/bin/env python3
"""A box of data for judging an app idea: what earns, who is in it, what they charge, what their users say. It looks things up and decides nothing.

    python3 validate.py waves "sleep sounds" --dir DIR              # proven niches (one app earned, others followed), searched by meaning
    python3 validate.py wave ios_6751476834 --dir DIR               # one niche in full: its analysis, everyone in it, who entered when
    python3 validate.py early-birds "sleep" --dir DIR               # new apps that earn already and that nobody has followed yet
    python3 validate.py apps "fall asleep to stories" --dir DIR     # 2.6M+ apps by name or by meaning [--recent-days N] [--rev-min N] [--limit 30]
    python3 validate.py apps "sleep story|bedtime" --scope all --dir DIR   # and every charted app with these very words in its texts, biggest first
    python3 validate.py app "Calm" --dir DIR                        # one app: figures, research, prices, onboarding and paywall screens, 1-2 star reviews
    python3 validate.py aso "sleep sounds,white noise" --country us --dir DIR    # is it searched for in the App Store, and who holds the top
    python3 validate.py playbooks "定价 pricing"                     # 54 how-to guides with real figures; then: playbook <slug> [--section WORDS]
    python3 validate.py social reddit_search --arg query="sleep app" --dir DIR   # ads and posts of today, free key needed, 25 credits per DIR

DIR is one folder for the whole validation. Each answer is kept in full in DIR/data/ and printed as a digest that names its file; pictures go
to DIR/evidence/, ready for validate-report.py; every call adds a line to DIR/trace.jsonl. Several agents may work in the same DIR: --by NAME
notes who asked.

A key is read from STRINGERS_API_KEY or ~/.config/stringers/key; without one the zero-login trial answers, 50 calls a day. Revenue is a
third-party estimate of store income. "≤" is a ceiling, not income; "not charted" means it is on no grossing chart, so its figure is a rough guess.
Standard library only. Exit codes, as in stringers.py: 0 ok, 2 bad input or network, 3 a key is needed or the quota is used up.
"""
import argparse
import datetime
import html
import importlib.util
import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def sibling(name):
    """A script next to this one as a module: their names have hyphens."""
    spec = importlib.util.spec_from_file_location(re.sub(r'\W', '_', name[:-3]), os.path.join(HERE, name))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def die(message, code=2):
    print('validate.py: ' + message, file=sys.stderr)
    sys.exit(code)


kit = sibling('teardown.py')             # its logged calls, store pages, saved pictures and credit budget serve this tool too
waves, birds = kit.waves, kit.birds
kit.die = waves.die = birds.die = die
money, one_line = waves.money, kit.one_line

SITE = 'https://stringers.io/appdb/'
KEY_URL = 'https://stringers.io/start.html#key'
ICONS = 16               # icons saved per search
FOUND = {'rows': None}   # how many rows the command brought, for the trace
ROOM = {'waves': 5000, 'wave': 8000, 'early-birds': 5000, 'apps': 7500, 'app': 6500, 'aso': 6500, 'playbooks': 4500, 'playbook': 9000, 'social': 5500}      # bytes printed: a few answers fit in one shell call (30,000)


# ---------------------------------------------------------------- small helpers

def ask(tool, **args):
    """One call to the Stringers API, kept for 6 hours. It failed: say so, instead of an empty answer that reads like 'there is nothing'."""
    text = kit.stringers(tool, {k: v for k, v in args.items() if v not in (None, '')})
    if text is None:
        die('%s could not be read (%s). That is a failed lookup, not an empty market: try again' % (tool, kit.LOG[-1].get('error')))
    return text


def save_icons(keys):
    """evidence/icons/<key>.jpg of these apps: the report puts them next to the links by itself."""
    keys = [k for k in dict.fromkeys(keys) if re.fullmatch(r'(ios|play)_[\w.]+', k) and not [x for x in ('jpg', 'png', 'webp') if os.path.exists(os.path.join(kit.OUT, 'evidence', 'icons', '%s.%s' % (k, x)))]]
    urls = waves.read_icons(keys) if keys else {}
    return [p for p in kit.save_images([([kit.sized(urls[k], '128x128')], 'icons', k) for k in keys if urls.get(k)]) if p]


def slug(text):
    return re.sub(r'[^\w.]+', '-', text.lower()).strip('-')[:60] or 'all'


STEPS = ((420, 40), (420, 30), (360, 18), (300, 12), (260, 9), (220, 7), (180, 5), (140, 4), (110, 3))
ROWS = tuple((230, n) for n in (30, 26, 22, 18, 14, 10))                 # a list of apps loses its last rows, not the middle of every line


def digest(text, room, steps=STEPS):
    """The answer in at most `room` bytes: every chapter keeps its first lines, long lines are cut, and what was left out is counted."""
    size = lambda x: len(x.encode('utf-8', 'replace'))
    if size(text) <= room:
        return text
    parts = re.split(r'\n(?=## )', text)
    for width, most in steps:
        out = []
        for part in parts:
            rows = most * (3 if part.startswith('## Research') else 2 if part.startswith('## The newest') else 1)            # how it was built and sells, and what its users say, are worth more room
            lines = [x if len(x) <= width or x.startswith(('! ', '# ', '## ', 'in-app purchases')) else x[:width].rstrip() + '…' for x in part.split('\n') if x.strip()]
            out.append('\n'.join(lines[:rows + 1] + (['… %d more lines' % (len(lines) - rows - 1)] if len(lines) > rows + 1 else [])))
        brief = '\n\n'.join(out)
        if size(brief) <= room:
            break
    return brief.encode('utf-8', 'replace')[:room].decode('utf-8', 'ignore')


# ---------------------------------------------------------------- niches and new apps

def nearest(data, what, q):
    """The library has nothing on it and says so; what it holds next door may have nothing to do with the idea."""
    near = ['- %s [%s]' % (x['name'], x['key']) for x in data.get('adjacent') or []]
    return ['No %s here is about "%s" (%d looked through).' % (what, q, data['pool_total'])] + (['The nearest by meaning, which may have nothing to do with it:'] + near if near else [])


def cmd_waves(a):
    data = json.loads(ask('list_waves', q=a.query, all_ages=True, limit=a.limit, format='json'))
    rows = [waves.niche(w) for w in data['items']]
    FOUND['rows'] = len(rows)
    if not rows:
        return '\n'.join(nearest(data, 'proven niche', a.query) + ['That is no verdict on the market: a niche is listed only when followers of a recent hit earn too. `apps` finds the players.'])
    if a.dir:
        save_icons([w['key'] for w in rows])
    out = ['%d of %d niches match "%s", closest first. Data of %s. "earning" = $1K a month or more' % (data['total'], data['pool_total'], a.query, data['asof'])]
    for w in rows:
        out += ['', waves.head(w), waves.numbers(w), 'what: ' + w['what'], 'review: ' + w['review'], SITE + '#wave/' + w['key']]
    return '\n'.join(out)


def cmd_wave(a):
    text = ask('get_wave', key=a.key, lang=a.lang)
    keys = re.findall(r'key=((?:ios|play)_[\w.]+)', text)
    FOUND['rows'] = len(set(keys))
    if a.dir:
        save_icons(keys[:ICONS])
    return text


def cmd_early_birds(a):
    data = json.loads(ask('list_early_apps', q=a.query, all_ages=True, min_score=0, limit=a.limit, format='json'))
    FOUND['rows'] = len(data['items'])
    if not data['items']:
        return '\n'.join(nearest(data, 'early bird', a.query))
    if a.dir:
        save_icons([x['k'] for x in data['items']])
    out = ['%d of %d early birds match "%s", closest first. Data of %s' % (data['total'], data['pool_total'], a.query, data['asof'])]
    for x in data['items']:
        figure = ('≤' if x.get('fl') else '') + money(x['rv']) if x.get('rv') else '?'
        spread = ' (%s-%s)' % (money(x['lo']), money(x['hi'])) if x.get('lo') and x.get('hi') and not x.get('fl') else ''
        out += ['', '[%s] %s / %s | score %s | %s | since %s' % (x['k'], x['n'], x.get('name') or '', x.get('sc'), x.get('plat'), x.get('rel_day')),
                '%s a month%s | %s ratings, %s in 30 days | by %s' % (figure, spread, x.get('rat') or 0, x.get('rn') or 0, x.get('dev')), 'point: ' + (x.get('hook') or x.get('zh') or ''), 'review: ' + (x.get('rs') or 'none yet'), SITE + '#app/' + x['k']]
    return '\n'.join(out)


# ---------------------------------------------------------------- apps

def income(line, revenue):
    """The revenue of a search row in short, with what the server says about it: a ceiling, a guess off the charts, or an estimate."""
    if not revenue:
        return 'no estimate'
    said = re.search(r'月(?:收)?入([^$·]*)\$[\d.,]+[KMB]?(?:[(（]([^)）]*)[)）])?', line)
    lead, note = (said.group(1), said.group(2) or '') if said else ('', '')
    if re.search('上限|≤', lead):
        return '≤%s ceiling, not income' % revenue
    return '~%s guess, not charted' % revenue if '未上榜' in note else revenue + (' (%s)' % note if note else '')


def app_line(r):
    days = re.search(r'上架 ([\d,]+) 天', r['line'])
    bits = [income(r['line'], r['revenue']), days and days.group(1) + ' days old', '%s★ %s' % (r['stars'], format(r['ratings'], ',')) if r['ratings'] and r['stars'] else '']
    bits += [x.group(0) for x in (re.search(r'近 30 天 [+-][\d.]+%', r['line']), re.search(r'累计安装 [\d,]+', r['line']), re.search(r'在投 \d+ 条广告', r['line'])) if x] + (['有调查稿'] if '有调查稿' in r['line'] else [])
    return '[%s] %s%s | %s%s' % (r['key'], one_line(r['name'], 60), ' — ' + one_line(html.unescape(r['tagline']), 44) if r['tagline'] else '', ' · '.join(x for x in bits if x), ' · by ' + one_line(r['developer'], 28) if r['developer'] else '')


def filmed(query):
    """Keys of the apps near these words whose onboarding and paywall were captured on a real phone."""
    words = [x.strip() for x in query.split('|')] if '|' in query else re.findall(r'[^\W_]{4,}|[%s]{2,}' % birds.stringers.CJK, query)
    return {k for w in list(dict.fromkeys(words))[:4] for k in re.findall(r'key=((?:ios|play)_[\w.]+)', kit.stringers('search_flows', {'q': w, 'limit': 20}) or '')}


def cmd_apps(a):
    limits = {'age_max_days': a.recent_days or None, 'rev_min': a.rev_min or None}
    said = ' '.join(x.strip() for x in a.query.split('|'))
    text = ask('search_apps', query=said, limit=a.limit, **limits)
    main, _, tail = text.partition('\n\n另有 ')
    rows, seen, raw = kit.found_apps(main), set(), [text]
    found = [('By name and meaning, closest first', rows)]
    if a.scope == 'all':
        words = ask('list_apps', keywords='|'.join(x.strip() for x in a.query.split('|') if x.strip()), scope='all', limit=a.limit, **limits)
        raw.append(words)
        found.append(('With these words anywhere in name or store text, highest revenue first (%s)' % one_line(words.split('\n')[0], 60), kit.found_apps(words)))
    out = ['"%s"%s' % (a.query, ''.join(', %s=%s' % x for x in limits.items() if x[1]))]
    if '没有名字里带' in main and len(said.split()) < 3:
        out.append('No app has "%s" in its name: if it is the name of an app, it is gone or not in the library. These are only near in meaning or spelling' % said)
        rows = rows if a.scope == 'all' or len(said.split()) > 1 else rows[:8]
        found[0] = (found[0][0], rows)
    near = re.search(r'相关赛道[^:]*:(.+)', main)
    if near:
        out.append('niches close to it: ' + near.group(1))
    screens = filmed(a.query)
    for title, part in found:
        fresh = [r for r in part if r['key'] not in seen]
        seen.update(r['key'] for r in fresh)
        out += ['', '## %s: %d%s' % (title, len(part), ', %d of them listed above' % (len(part) - len(fresh)) if len(fresh) < len(part) else '')] + [app_line(r) + (' · real screens: `app %s`' % r['key'] if r['key'] in screens else '') for r in fresh]
    others = [r for r in kit.found_apps('\n' + tail) if r['key'] not in seen] if tail else []
    if others:
        out += ['', '## Name matches that are on no chart: no estimate, which is not zero'] + [app_line(dict(r, revenue=None)) for r in others]
    FOUND.update(rows=len(seen) + len(others), full='\n\n'.join(raw))
    if a.dir:
        save_icons([r['key'] for _, part in found for r in part[:ICONS]])
    return '\n'.join(out)


def named(query):
    """(key, remark) of the app a name stands for, as the server settles it; (None, its words) when there is no such app."""
    text = ask('get_app', key=query, sections='wave')
    key = re.search(r'(?m)^# (.+?)\((?:[^\n]*) · (?:App Store|Google Play)\)key=((?:ios|play)_[\w.]+)', text)
    if not key:
        near = re.findall(r'[:：;；]\s*([^;；。]+?) key=((?:ios|play)_[\w.]+)', text)
        return None, '\n'.join(['No app called "%s" in the library: renamed, gone, or never listed. Nothing was read.' % query] + (['Near in name or meaning, NOT the same app:'] + ['- %s [%s]' % x for x in near] if near else [one_line(text, 600)]) + ['If one of them is meant, ask again with its key; a store link works too.'])
    others = re.search(r'其他候选[^:：]*[:：](.+)', text)
    loose = '没有名字恰好叫' in text
    return key.group(2), '%s "%s": %s [%s]%s' % ('! No app is called exactly' if loose else 'Asked for', query, 'the closest is ' + key.group(1) if loose else 'took ' + key.group(1), key.group(2), '. Others: ' + one_line(others.group(1), 420) if others else '')


def cmd_app(a):
    key, remark = (a.key, '') if kit.given_key(a.key) else named(a.key)
    if not key:
        FOUND.update(rows=0, status='no such app')
        return remark
    chosen, others = kit.identify(key)
    keys = [c['key'] for c in chosen]
    apps = [x for x in map(kit.read_app, keys) if x]
    if not apps:
        die('Stringers could not give any figures for ' + a.key)
    name, save = keys[0], kit.save_images
    kit.save_images = lambda jobs: save([(urls, name, '%s-%s' % (kind, n) if n != 'icon' else 'icon') for urls, kind, n in jobs])      # one folder an app
    shop, flow = kit.read_stores(keys), kit.read_flow(apps)
    kit.save_images = save
    save_icons(keys)
    out = ['# %s' % ' + '.join('%s [%s]' % (x['name'], x['key']) for x in apps)] + ([remark] if remark else [])
    for x in apps:
        lead = x['figures'].split('\n')[0]
        out += ['', '## Figures, %s %s' % (kit.board.OS[x['store']], x['page']), re.sub(r'(?m)^(?:商店页|支持语言)[^\n]*\n?', '', x['figures']).strip()] + (['! the revenue is a ceiling, not income'] if x['ceiling'] else ['! on no grossing chart: the revenue is a rough guess'] if '未上榜' in lead and '$' in lead else [])
        out += ['niche: ' + one_line(x['niche'], 500)] if x['niche'] and not x['niche'].startswith('不在我们归出') else []
    for x in apps:
        research = kit.clean(x['research'])
        if len(research) > 200:
            out += ['', '## Research, %s (%d characters)' % (kit.board.OS[x['store']], len(research)), re.sub(r'(?m)^(?:https?://\S+\n|# )|^## (?=\S)', lambda m: '### ' if m.group(0) == '## ' else '', research)]
    ads = next((x['ads'] for x in apps if x['ads']), '')
    ads = '\n'.join(x for x in ads.split('\n') if not re.match(r'\s*(封面|视频|原页)[:：]', x))
    ads = re.sub(r'(?m)^(?:【[^\n]*】暂未查过。|有平台暂未查过[^\n]*)\n?', '', ads)                       # a network nobody has looked at yet says nothing about the app
    out += ['', '## Ads on record (networks not named here were never checked, which is not "no ads")', ads[:6000]] if ads else []
    apple, google, r = shop['apple'], shop['google'], shop['reviews']
    if apple:
        out += ['', '## App Store: %s stars, %s ratings, since %s, version of %s, %s' % (apple['stars'] and round(apple['stars'], 2), format(apple['ratings'] or 0, ','), apple['released'], apple['updated'], apple['genre'])]
        tiers = {}
        for p in apple['prices']:
            tiers.setdefault(p['name'], []).append(p['price'])
        out += ['in-app purchases: ' + '; '.join('%s %s' % (k, ' / '.join(dict.fromkeys(v))) for k, v in tiers.items())] if tiers else []
        out += ['same developer: ' + '; '.join('%s (%s ratings)' % (p['name'], format(p['ratings'], ',')) for p in sorted(apple['portfolio'], key=lambda p: -p['ratings'])[:6])] if apple['portfolio'] else []
    if google:
        out += ['', '## Google Play: %s installs, in-app purchases %s' % (google['installs'], google['iap_range'] or 'none shown')]
    if flow:
        out += ['', '## Onboarding and paywall on a real iPhone, %d screens: %s' % (flow['total'], flow['url']), 'prices on screen: ' + (flow['pricing'] or '?'), flow['complaints']]
        out += ['PAYWALL screens: ' + ', '.join(s['file'].split('/', 1)[1] for s in flow['screens'] if s['paywall'])] if any(s['paywall'] for s in flow['screens']) else []
        out += ['%s | %s%s' % (s['file'].split('/', 1)[1], 'PAYWALL ' if s['paywall'] else '', one_line(s['copy'], 160)) for s in flow['screens']]
    else:
        out += ['', '## No real-phone capture of its onboarding and paywall on record: prices and store pictures below are what there is']
    pictures = {}
    for p in ([shop['icon']] if shop['icon'] else []) + shop['shots']:
        pictures.setdefault(os.path.dirname(p), []).append(os.path.basename(p))
    out += ['', '## Store pictures: ' + '; '.join('%s/ %s' % (k, ' '.join(v)) for k, v in pictures.items())] if pictures else []
    low = [x for store, room in (('ios', 40), ('play', 40)) for x in sorted((x for x in r['items'] if x['store'] == store), key=lambda x: x['date'], reverse=True)[:room]]
    low = [x for pair in itertools.zip_longest(*[[x for x in low if x['store'] == s] for s in ('ios', 'play')]) for x in pair if x]        # both stores near the top
    out += ['', '## The newest 1-2 star reviews: %d of %d found%s' % (len(low), len(r['items']), '; the App Store ones are out of %d recent reviews' % r['read'] if apple and r['read'] else '')]
    out += ['- %d★ %s %s%s: %s' % (x['stars'], 'iOS' if x['store'] == 'ios' else 'Android', x['date'], ', %d found it helpful' % x['likes'] if x.get('likes') else '', one_line(' '.join((x['title'], x['text'])).strip(), 420)) for x in low]
    out += ['', '## What those who stay say'] + ['- %d★ %s: %s' % (x['stars'], x['date'], one_line(' '.join((x['title'], x['text'])).strip(), 300)) for x in r['glad'][:12]] if r['glad'] else []
    out += ['', '## Also near: ' + '; '.join('%s [%s]' % (x['name'], x['key']) for x in others[:4])] if others else []
    out += ['', 'could not be read: ' + '; '.join(kit.GAPS)] if kit.GAPS else []
    FOUND['rows'] = len(low)
    return '\n'.join(out)


def cmd_aso(a):
    terms = [x.strip() for x in re.split(r'[,，]', a.terms) if x.strip()]
    texts = [ask('check_aso_keywords', terms=','.join(terms[i:i + 5]), country=a.country) for i in range(0, len(terms), 5)]
    FOUND['rows'] = len(terms)
    text = '\n\n'.join(texts)
    links = list(dict.fromkeys(re.findall(r'（id (\d+)）[^\n]*?首屏图：(https://\S+)', text)))
    paths = kit.save_images([([kit.sized(u, '600x1300')], 'aso', 'ios_' + i) for i, u in links]) if a.dir else [None] * len(links)
    for (i, u), path in zip(links, paths):
        text = text.replace(' · 首屏图：' + u, '' if path else ' · no picture')
    return re.sub(r'（id (\d+)）', r' [ios_\1]', text) + ('\n\n## First screens of these apps: evidence/aso/ios_<id>.jpg' if any(paths) else '')


# ---------------------------------------------------------------- playbooks

def research(*args):
    """research.py next to this file, as it is."""
    done = subprocess.run([sys.executable, os.path.join(HERE, 'research.py')] + list(args), capture_output=True, text=True, encoding='utf-8')
    kit.LOG.append({'layer': 'stringers', 'call': 'research.py ' + args[0], 'what': args[1], 'status': done.returncode})
    if done.returncode > 1:
        die(done.stderr.strip() or 'research.py failed', done.returncode)
    return done.stdout.replace('python3 research.py read', 'python3 validate.py playbook')


def cmd_playbooks(a):
    text = research('grep', a.query, '--lang', a.lang, '--limit', '6')
    FOUND['rows'] = len(re.findall(r'(?m)^\d+\. ', text))
    return text


def cmd_playbook(a):
    return research('read', a.slug, '--lang', a.lang, *(['--section', a.section] if a.section else []))


# ---------------------------------------------------------------- ads and posts of today

def told(action, data):
    """(lines, how many rows) of a social_lookup answer in the few fields a judgement needs; pictures of ads and videos are saved."""
    today, lines = datetime.date.today(), []
    ads = [kit.creative(x, today) for x in data.get('searchResults') or data.get('results') or [] if x.get('ad_archive_id')]
    videos = [kit.video(x.get('aweme_info') or x) for x in data.get('search_item_list') or data.get('aweme_list') or [] if (x.get('aweme_info') or x).get('aweme_id')]
    tubes = [kit.tube(x) for k in ('videos', 'shorts') for x in data.get(k) or [] if isinstance(x, dict) and x.get('id')]
    posts = [kit.thread(x) for x in data.get('posts') or [] if x.get('id')] if action.startswith('reddit') else []
    kit.PHASE = 'validate'                                             # pictures are named by id: several lookups share a folder
    if ads:
        ads = kit.by_text(ads)
        kit.with_pictures(ads[:4], 'ads', 'pictures')
        lines += ['%s ads in the library, %d different texts read' % (format(data.get('searchResultsCount') or len(ads), ','), len(ads))] + ['- page "%s" (id %s) ' % (c['page'], c['page_id']) + kit.ad_line(c).lstrip('- ') + (' | saved: ' + c['file'].split('/', 1)[1] if c.get('file') else '') for c in ads]
    if videos:
        videos.sort(key=lambda v: -v['plays'])
        kit.with_pictures(videos[:4], 'tiktok', 'covers')
        lines += [kit.video_line(v, 240) + (' | saved: ' + v['file'].split('/', 1)[1] if v.get('file') else '') for v in videos]
    if tubes:
        lines += ['- %s plays | about %s | %s, %s | %s | %s' % (format(v['plays'], ','), v['date'] or '?', v['channel'], v['length'], v['title'], v['url']) for v in sorted(tubes, key=lambda v: -v['plays'])]
    if posts:
        lines += ['- %d up, %d comments | %s | r/%s | %s%s | %s' % (p['ups'], p['comments'], p['date'], p['sub'], p['title'], ' : ' + one_line(p['text'], 500) if p['text'] else '', p['url']) for p in posts]
    if lines:
        return lines, len(ads) + len(videos) + len(tubes) + len(posts)
    said = []

    def walk(items, depth):
        for c in items if isinstance(items, list) else []:
            if isinstance(c, dict):
                words = c.get('body') or c.get('text') or c.get('content')
                if words:
                    said.append('%s- %s up: %s' % ('  ' * depth, c.get('ups') or c.get('digg_count') or (c.get('engagement') or {}).get('likes') or 0, one_line(words, 500)))
                walk((c.get('replies') or {}).get('items') if isinstance(c.get('replies'), dict) else [], min(depth + 1, 3))
    post = data.get('post') or {}
    walk(data.get('comments'), 0)
    if post.get('title') or said:
        return (['"%s" r/%s, %s up: %s' % (post.get('title'), post.get('subreddit'), post.get('ups'), (post.get('selftext') or '')[:2500])] if post.get('title') else []) + said[:200], len(said)
    speech = data.get('transcript') or ''
    speech = ' '.join(str(x.get('text') or '') for x in speech) if isinstance(speech, list) else speech
    if speech:
        return [one_line(speech, 20000)], 1
    return [json.dumps(data, ensure_ascii=False)[:20000]], len(data)


def budget():
    b = kit.BOOK.read()
    return 'credits: %d of %d used, %d left in this folder%s' % (b['used'], b['limit'], b['left'], ', %d answers came free from the cache' % b['cache_hits'] if b['cache_hits'] else '')


def key_state():
    """Whether live lookups work on this machine: a missing key file says nothing when the key is in the environment."""
    return 'Stringers key: ' + ('found, `social` works here' if kit.has_key() else 'none on this machine, `social` needs one: ' + KEY_URL)


def cmd_social(a):
    if not kit.has_key():
        FOUND['status'] = 'needs a key'
        return ('Live ads, TikTok, YouTube, Reddit and Instagram need a free Stringers key; everything else here works without it. The user gets one in 30 seconds at %s '
                'and saves it on their own machine in ~/.config/stringers/key (never in the chat). Nothing was spent.' % KEY_URL)
    if not a.dir:
        die('social needs --dir: the budget of %d credits is counted there' % kit.BUDGET)
    asked = dict(x.split('=', 1) for x in a.arg if '=' in x)
    if len(asked) < len(a.arg):
        die('--arg takes name=value, such as --arg query="learn to sing"')
    data = kit.social(a.action, **asked)
    entry = next((x for x in reversed(kit.LOG) if x['layer'] == 'social'), {})
    if not data and (entry.get('error') or not entry):
        FOUND['status'] = 'failed' if entry else 'budget spent'
        return 'This lookup failed, which does not mean there is nothing: %s\n%s' % ('; '.join(kit.GAPS) or entry.get('error'), budget())
    lines, FOUND['rows'] = told(a.action, data) if data else (['checked, and there is nothing'], 0)
    return '\n'.join(['# %s %s (%s)' % (a.action, ', '.join('%s=%s' % x for x in asked.items()), 'from the shared cache, free' if entry.get('cached') else '%s credit' % entry.get('credits'))] + lines + ['', budget()])


# ---------------------------------------------------------------- the run

def trace(a, began, status):
    """One line of DIR/trace.jsonl: what was asked, what came back, what it cost."""
    asked = {k: v for k, v in vars(a).items() if k not in ('run', 'dir', 'by', 'cmd') and v not in (None, '', [])}
    line = {'at': time.strftime('%Y-%m-%dT%H:%M:%S'), 'cmd': a.cmd, 'args': asked, 'ms': round((time.time() - began) * 1000), 'rows': FOUND['rows'], 'status': FOUND.get('status') or status,
            'credits': sum(x.get('credits') or 0 for x in kit.LOG), 'cached': any(x.get('cached') for x in kit.LOG if x['layer'] in ('stringers', 'social')),
            'calls': {k: sum(x['layer'] == k and not x.get('cached') for x in kit.LOG) for k in ('stringers', 'store', 'social', 'image')},
            'errors': ['%s %s: %s' % (x['call'], x['what'], x['error']) for x in kit.LOG if x.get('error')][:8]}
    if a.by:
        line['by'] = a.by
    with open(os.path.join(kit.OUT, 'trace.jsonl'), 'a', encoding='utf-8') as f:
        f.write(birds.stringers.redact(json.dumps(line, ensure_ascii=False)) + '\n')       # one short write: several agents append side by side


def parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, epilog=key_state())
    sub = p.add_subparsers(dest='cmd', required=True)

    def add(name, run, what, *args):
        s = sub.add_parser(name, help=what)
        for flags, more in args:
            s.add_argument(*flags, **more)
        s.add_argument('--dir', help='folder of this validation: answers, pictures and trace.jsonl are kept there')
        s.add_argument('--by', help='who is asking, when several agents share the folder')
        s.set_defaults(run=run)
    limit = lambda n: (('--limit',), {'type': int, 'default': n, 'help': 'rows (default %d)' % n})
    lang = (('--lang',), {'choices': ('zh', 'en'), 'default': 'zh'})
    add('waves', cmd_waves, 'search the proven niches', (('query',), {}), limit(8))
    add('wave', cmd_wave, 'one niche in full', (('key',), {'help': 'key of a niche or of any app'}), lang)
    add('early-birds', cmd_early_birds, 'search new apps nobody has followed yet', (('query',), {}), limit(8))
    add('apps', cmd_apps, 'search all apps', (('query',), {'help': 'a name, or what it does, in any language; a|b with --scope all'}), (('--recent-days',), {'type': int, 'metavar': 'N', 'help': 'released in the last N days'}),
        (('--rev-min',), {'type': float, 'metavar': 'USD', 'help': 'estimated revenue a month at least'}), (('--scope',), {'choices': ('default', 'all'), 'default': 'default', 'help': 'all: also apps of any age with these very words in their texts'}), limit(30))
    add('app', cmd_app, 'one app in full', (('key',), {'help': 'key, store link or name'}))
    add('aso', cmd_aso, 'App Store search terms', (('terms',), {'help': 'comma separated'}), (('--country',), {'default': 'us'}))
    add('playbooks', cmd_playbooks, 'search the how-to guides', (('query',), {}), lang)
    add('playbook', cmd_playbook, 'read one guide', (('slug',), {}), (('--section',), {}), lang)
    add('social', cmd_social, 'one live lookup of ads or posts, usually 1 credit', (('action',), {'help': 'meta_ads_search, meta_company_ads, tiktok_search, tiktok_comments, youtube_search, youtube_comments, youtube_transcript, reddit_search, reddit_comments (url=…), ig_profile …'}), (('--arg',), {'action': 'append', 'default': [], 'metavar': 'NAME=VALUE'}))
    return p


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')
    a, began, status = parser().parse_args(), time.time(), 'failed'
    with tempfile.TemporaryDirectory() as spare:                       # without --dir the pictures and the text are not kept
        kit.OUT = os.path.abspath(a.dir) if a.dir else spare
        os.makedirs(os.path.join(kit.OUT, 'data'), exist_ok=True)
        kit.BOOK, kit.BY = kit.Budget(), a.by or ''
        try:
            text, status, kept = a.run(a).strip(), 'ok', ''
            brief = digest(text, ROOM[a.cmd], ROWS if a.cmd == 'apps' else STEPS)
            if a.dir:
                first = next((str(getattr(a, k)) for k in ('query', 'key', 'terms', 'slug', 'action') if getattr(a, k, None)), '')
                extra = ' '.join(str(x) for x in [getattr(a, 'recent_days', None), getattr(a, 'scope', '').replace('default', '')] + list(getattr(a, 'arg', [])) if x)
                kept = 'data/%s-%s.txt' % (a.cmd, slug(first + ' ' + extra))
                kit.write(kept, text + '\n' + ('\n# As the server gave it\n\n%s\n' % FOUND['full'] if FOUND.get('full') else ''))
            if a.cmd == 'social' and brief != text:
                brief += '\n' + budget()
            print(birds.stringers.redact(brief))
            if kept and (brief != text or FOUND.get('full')):
                print('\nin full: %s' % os.path.join(a.dir, kept))
            if a.cmd in ('waves', 'early-birds', 'apps', 'aso'):
                print('\n' + key_state() + (' · ' + budget() if a.dir and kit.has_key() else ''))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            status = 'failed: %s' % type(exc).__name__
            die('%s could not be read (%s: %s)' % (a.cmd, type(exc).__name__, exc))
        finally:
            if a.dir:
                trace(a, began, status)


if __name__ == '__main__':
    main()
