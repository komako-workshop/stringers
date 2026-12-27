#!/usr/bin/env python3
"""Read every proven niche ("wave"): who entered when, what each of them earns now, and whether followers earn too.

    python3 waves.py --all --out DIR/data              # every niche scored 40 or more: files to read, and catalog.json for the board
    python3 waves.py --deep KEY,KEY --out DIR          # the close look at up to 20 of them: the analysis of each niche, and its players month by month

Source: the Stringers API. --all is list_waves, 100 niches to a call (2 calls), kept for 6 hours; --deep is one call of
get_briefs(kind="wave") for the whole batch, joined with the players in DIR/data/catalog.json. With a key
(STRINGERS_API_KEY, else ~/.config/stringers/key, read the way stringers.py next to this file does) the calls count
against its quota; without one they go to the zero-login trial, 20 calls a day. Icons come from Apple and Google Play.
Revenue is a third-party estimate. "Earning" is an estimate of $1K a month or more. Where an app is not on the grossing
charts only a ceiling is known, written "≤$1.4K": never revenue.
Reads only, writes nothing but its cache in ~/.cache/stringers/ and the files in DIR. Standard library only.
Exit codes, as in stringers.py: 0 ok, 2 bad input or network, 3 a key is needed or the quota is used up.
"""
import argparse
import concurrent.futures
import hashlib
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


MIN_SCORE = 40           # the "worth following" score (0-100) a niche needs to be on the list
EARNS = 1000             # estimated US$ a month from which the service counts an app as earning
RECENT = 3               # months that count as "lately", this one included, as the service counts them
MAX_DEEP = 20            # --deep: niches per run
STORY = 5                # --all: players named per niche
PART = 40000             # characters per file
PLATFORMS = {'安卓': 'Android', '网页': 'Web', '其他': 'Other'}


def die(message, code=2):
    print('waves.py: ' + message, file=sys.stderr)
    sys.exit(code)


birds = sibling('early-birds.py')     # its counted call, cache and store lookups serve this tool too
birds.die = die                       # and what goes wrong is said in this script's name


# ---------------------------------------------------------------- the list

def list_waves(min_score):
    """Every niche with at least this score, best first, 100 to a call."""
    data = {'items': []}
    while data.get('has_more', True):
        page = json.loads(birds.call_api('list_waves', {'all_ages': True, 'sort': 'score', 'min_score': min_score, 'limit': 100, 'offset': len(data['items']), 'format': 'json'}))
        data = dict(page, items=data['items'] + page['items'], has_more=bool(page['has_more'] and page['items']))
    return data


def months_back(asof, n):
    year, month = divmod(int(asof[:4]) * 12 + int(asof[5:7]) - 1 - n, 12)
    return '%04d-%02d' % (year, month + 1)


def player(m):
    """One app of a niche. A capped figure is a ceiling, never revenue."""
    rv = int(m.get('rv') or 0)
    platform = m.get('plat') or ''
    for zh, en in PLATFORMS.items():
        platform = platform.replace(zh, en)
    return {'key': m['k'], 'name': m.get('n') or m['k'], 'since': (m.get('rel') or '')[:7], 'revenue': None if m.get('fl') else rv or None, 'cap': rv or None if m.get('fl') else None,
            'platform': platform, 'role': m.get('role') or 'follower', 'removed': bool(m.get('removed'))}


def catalog_entry(w, icon=None):
    """One niche for the board, with everyone in it in the order they entered."""
    players = sorted((player(m) for m in w['members']), key=lambda p: (p['since'] or '9999', p['role'] != 'leader', -(p['revenue'] or 0), -(p['cap'] or 0)))
    return {'key': w['k'], 'name': w.get('name') or w['n'], 'name_en': w.get('name_en') or '', 'leader': w['n'], 'developer': w.get('dev') or '', 'direction': w.get('dir_name') or '', 'score': w['wsc'],
            'since': w['rel'][:7], 'months': w['span'], 'what': w.get('pos') or '', 'twist': w.get('twist') or '', 'review': w.get('wrs') or '', 'review_en': w.get('wrse') or '',
            'all': w['all'], 'earning': w['ne'], 'capped': w['nc'], 'ios_earning': w.get('ios_e') or 0, 'play_earning': w.get('play_e') or 0, 'recent': w['r3'], 'recent_earning': w['r3e'], 'top': int(w.get('toprv') or 0) or None, 'top_cap': int(w.get('captop') or 0) or None,
            'omitted': w.get('members_omitted') or 0, 'by_month': [m for m in w.get('months') or [] if m[1]], 'icon': icon, 'players': players}


def core_players(players, room, since):
    """The few that tell the story, in the order they entered: the leader, the strongest follower, the newest ones that earn (from month `since` on), then the other earners."""
    others = sorted((p for p in players if p['role'] != 'leader'), key=lambda p: (-(p['revenue'] or 0), -(p['cap'] or 0)))
    earn = [p for p in others if (p['revenue'] or 0) >= EARNS]
    late = sorted(earn, key=lambda p: p['since'], reverse=True)
    lately = [p for p in others if p['since'] >= since]
    first = [p for p in players if p['role'] == 'follower' and p['since']][:1] if room > 4 else []
    news = [p for p in lately if p in earn]
    ranked = [p for p in players if p['role'] == 'leader'] + earn[:1] + late[:1] + first + earn[1:2] + news[:1] + earn[2:3] + news[1:3] + earn + lately[:1] + others
    chosen = {id(p) for p in list({id(p): p for p in ranked}.values())[:room]}
    return [p for p in players if id(p) in chosen]


def money(v):
    return '$' + re.sub(r'\.0(?=[KM]$)', '', '%.1fM' % (v / 1e6) if v >= 999500 else '%.1fK' % (v / 1000) if 1000 <= v < 9950 else '%dK' % round(v / 1000) if v >= 9950 else '%d' % v)


def figure(p):
    return money(p['revenue']) if p['revenue'] else '≤' + money(p['cap']) if p['cap'] else '?'


def named(p, room):
    """One player with its figure, as short as it can be said."""
    name = re.split(r' [-–—|·] |[:：] ?', p['name'])[0].strip() or p['name']
    return name[:room].strip() + ' ' + figure(p) + (' (leader)' if p['role'] == 'leader' else '')


def head(w):
    return '[%s] %s%s | score %d%s' % (w['key'], w['name'], ' / ' + w['name_en'] if w.get('name_en') else '', w['score'], ' | ' + w['direction'] if w['direction'] else '')


def numbers(w):
    """The figures of a niche in one line."""
    stores = ', '.join('%s %d' % x for x in (('iOS', w['ios_earning']), ('Android', w['play_earning'])) if x[1])
    return '%d apps, %d earning%s%s | last %d months: %d new, %d earning | best %s | since %s, %d months' % (
        w['all'], w['earning'], ' (%s)' % stores if stores else '', ', %d ceiling only' % w['capped'] if w['capped'] else '', RECENT, w['recent'], w['recent_earning'],
        money(w['top']) if w['top'] else '≤' + money(w['top_cap']) if w['top_cap'] else '?', w['since'], w['months'])


def review(w, lang):
    return (w['review_en'] if lang == 'en' else '') or w['review'] or 'none yet'


def legend(asof):
    return 'Data of %s. Revenue is a month, estimated. "Earning" = $1K or more; "≤" = only a ceiling is known, not income; "?" = unknown.\n' % asof


def wave_lines(w, since, lang):
    """A niche in five short lines, for the first reading of all of them. A follower whose revenue is unknown says nothing here."""
    known = [p for p in w['players'] if p['role'] == 'leader' or p['revenue'] or p['cap']]
    story = ' > '.join((p['since'] or '?') + ' ' + named(p, 24) for p in core_players(known, STORY, since))
    return '\n'.join(x for x in (head(w), numbers(w), 'entered: ' + story, 'what: ' + w['what'] if w['what'] else '', 'review: ' + review(w, lang)) if x) + '\n'


def leader_icons(keys):
    """The icon of every leader. One that cannot be read is simply missing: the board shows a letter."""
    icons = {'ios_' + i: f.get('artworkUrl512') for i, f in birds.store_facts([k[4:] for k in keys if k.startswith('ios_')]).items()}
    android = [k for k in keys if k.startswith('play_')]
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        icons.update(zip(android, ex.map(lambda k: birds.play_page(k[5:])[0], android)))
    return {k: v for k, v in icons.items() if v}


def write_all(folder, min_score, lang):
    data = birds.cached('waves-api-v2-%d.json' % min_score, lambda: list_waves(min_score))
    rows = list({w['k']: w for w in data['items']}.values())
    icons = birds.cached('waves-icons-%s-%d.json' % (data['asof'], min_score), lambda: leader_icons([w['k'] for w in rows]))
    waves = [catalog_entry(w, icons.get(w['k'])) for w in rows]
    since = months_back(data['asof'], RECENT - 1)
    os.makedirs(folder, exist_ok=True)
    paths = write_parts(folder, 'waves', legend(data['asof']), [wave_lines(w, since, lang) for w in waves])
    with open(os.path.join(folder, 'catalog.json'), 'w', encoding='utf-8') as f:
        json.dump({'asof': data['asof'], 'min_score': min_score, 'recent_since': since, 'items': waves}, f, ensure_ascii=False, indent=1)
    print('data date: %s | niches scored %d or more: %d (60+: %d, 50-59: %d), with %d apps in them' % (
        data['asof'], min_score, len(waves), sum(w['score'] >= 60 for w in waves), sum(50 <= w['score'] < 60 for w in waves), sum(w['all'] for w in waves)))
    print('for the board: ' + os.path.join(folder, 'catalog.json'))
    print('read every one of these files to the end:\n' + '\n'.join(paths))


def write_parts(folder, name, top, blocks):
    """name-01.txt, name-02.txt …, each opening with `top`. What a longer run left behind goes away."""
    for old in os.listdir(folder):
        if re.fullmatch(name + r'-\d+\.txt', old):
            os.remove(os.path.join(folder, old))
    parts = [[]]
    for b in blocks:
        if parts[-1] and sum(map(len, parts[-1])) + len(b) > PART:
            parts.append([])
        parts[-1].append(b)
    paths = [os.path.join(folder, '%s-%02d.txt' % (name, i)) for i in range(1, len(parts) + 1)]
    for path, part in zip(paths, parts):
        with open(path, 'w', encoding='utf-8') as f:
            f.write('\n'.join([top] + part))
    return paths


# ---------------------------------------------------------------- the close look

def load_catalog(folder):
    for path in (os.path.join(folder, 'data', 'catalog.json'), os.path.join(folder, 'catalog.json')):
        try:
            with open(path, encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            continue
        except (OSError, ValueError) as exc:
            die('cannot read %s: %s' % (path, exc))
    die('no catalog.json in %s: run waves.py --all --out %s first' % (folder, os.path.join(folder, 'data')))


def read_briefs(keys, lang):
    """The analysis of each niche, about 500 characters, all of them in one call."""
    name = 'waves-briefs-v2-%s-%s.json' % (lang, hashlib.sha1(','.join(keys).encode('utf-8')).hexdigest()[:16])
    rows = birds.cached(name, lambda: json.loads(birds.call_api('get_briefs', {'keys': ','.join(keys), 'kind': 'wave', 'lang': lang, 'format': 'json'}))['rows'])
    return {r['key']: r for r in rows}


def has_brief(row):
    return bool(row and row.get('status') == 'ok' and (row.get('brief') or '').strip())


def timeline(w, since):
    """Month by month, everyone confirmed to earn and everyone who came lately; the others are only counted."""
    told = [p for p in w['players'] if p['role'] == 'leader' or (p['revenue'] or 0) >= EARNS or p['since'] >= since]
    months = {}
    for p in told:
        months.setdefault(p['since'] or 'month unknown', []).append(named(p, 32))
    lines = ['%s  %s' % (month, ' · '.join(names)) for month, names in months.items()]
    left = w['all'] - len(told)
    return lines + (['and %d more, %s' % (left, 'none confirmed earning' if everyone_earning_is_listed(w) else 'not listed one by one')] if left > 0 else [])


def deep_text(w, brief, since, lang):
    """The analysis of a niche, then who entered when and what each of them earns now."""
    if has_brief(brief):
        analysis = ['analysis: ' + (brief.get('title') or '').strip(), re.sub(r'\n\s*\n', '\n', brief['brief'].replace('**', '')).strip()]
    else:
        analysis = ['analysis: none for this niche yet (%s), judge by the review and the players' % ((brief or {}).get('status') or 'not returned'), 'review: ' + review(w, lang)]
    return '\n'.join(['## ' + head(w), numbers(w), ''] + analysis + ['', 'players by month of entry:'] + timeline(w, since)) + '\n'


def everyone_earning_is_listed(w):
    return sum((p['revenue'] or 0) >= EARNS for p in w['players']) >= w['earning'] and sum((p['cap'] or 0) >= EARNS for p in w['players']) >= w['capped']


def deep(keys, folder, lang):
    catalog = load_catalog(folder)
    known = {w['key']: w for w in catalog['items']}
    wrong = [k for k in keys if k not in known]
    if wrong or not 1 <= len(keys) <= MAX_DEEP:
        die('not in catalog.json, copy the key from waves-*.txt: ' + ', '.join(wrong) if wrong else '--deep takes 1 to %d niche keys, comma separated' % MAX_DEEP)
    waves = [known[k] for k in keys]
    briefs = read_briefs(keys, lang)
    icons = leader_icons([w['key'] for w in waves if not w.get('icon')])
    data = os.path.join(folder, 'data')
    os.makedirs(data, exist_ok=True)
    paths = write_parts(data, 'deep', legend(catalog['asof']) + 'Counts in an analysis can be a few days older than the line above it: quote the line.\n', [deep_text(w, briefs.get(w['key']), catalog['recent_since'], lang) for w in waves])
    saved = {w['key']: {'icon': w.get('icon') or icons.get(w['key']), 'brief': briefs[w['key']]['brief'] if has_brief(briefs.get(w['key'])) else ''} for w in waves}
    with open(os.path.join(folder, 'facts.json'), 'w', encoding='utf-8') as f:
        json.dump({'asof': catalog['asof'], 'waves': saved}, f, ensure_ascii=False, indent=1)
    missing = [k for k in keys if not saved[k]['brief']]
    print('%d niches, %d with an analysis%s' % (len(waves), len(waves) - len(missing), ', none yet for: ' + ', '.join(missing) if missing else ''))
    print('for the board: ' + os.path.join(folder, 'facts.json'))
    print('read every one of these files to the end:\n' + '\n'.join(paths))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--all', action='store_true', help='write every niche to --out, to be read in full, and catalog.json for the board')
    p.add_argument('--deep', metavar='KEYS', help='a close look at up to %d niches, comma separated: the analysis of each and its players; also writes facts.json to --out' % MAX_DEEP)
    p.add_argument('--min-score', type=int, default=MIN_SCORE, help='lowest "worth following" score to ask for (default %(default)s)')
    p.add_argument('--lang', choices=('zh', 'en'), default='zh', help='language of the analyses and reviews (default %(default)s)')
    p.add_argument('--out', help='folder: DIR/data for --all, DIR for --deep')
    a = p.parse_args()
    if bool(a.all) == (a.deep is not None) or not a.out:
        die('use --all --out DIR/data, or --deep KEYS --out DIR')
    try:
        if a.all:
            write_all(a.out, a.min_score, a.lang)
        else:
            deep(list(dict.fromkeys(k for k in re.split(r'[,\s]+', a.deep) if k)), a.out, a.lang)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        die('could not read the Stringers API (%s: %s)' % (type(exc).__name__, exc))


if __name__ == '__main__':
    main()
