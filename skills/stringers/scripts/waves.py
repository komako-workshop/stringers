#!/usr/bin/env python3
"""Read every proven niche ("wave"): who entered when, what each of them earns now, and whether followers earn too.

    python3 waves.py --all --out DIR/data              # every niche scored 40 or more: files to read, and catalog.json for the board
    python3 waves.py --deep KEY,KEY --out DIR          # the close look at up to 20 of them: every player, and what is known about the ones that earn

Source: the Stringers API. --all is list_waves, about 3 calls, kept for 6 hours; --deep reads the players from
DIR/data/catalog.json and asks get_briefs once or twice, 20 apps to a call. With a key (STRINGERS_API_KEY, else
~/.config/stringers/key, read the way stringers.py next to this file does) the calls count against its quota; without
one they go to the zero-login trial, 20 calls a day. Icons come from Apple and Google Play.
Revenue is a third-party estimate. "Earning" is an estimate of $1K a month or more. Where an app is not on the grossing
charts only a ceiling is known, written "at most $1.4K": never revenue.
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
BRIEF_CALLS = 2          # --deep: calls spent on briefs at most
BRIEFS_PER_WAVE = 4      # --deep: the leader and the followers that earn most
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
        page = json.loads(birds.call_api('list_waves', {'all_ages': True, 'min_score': min_score, 'limit': 100, 'offset': len(data['items']), 'format': 'json'}))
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
    return {'key': w['k'], 'name': w.get('name') or w['n'], 'leader': w['n'], 'developer': w.get('dev') or '', 'direction': w.get('dir_name') or '', 'score': w['wsc'],
            'since': w['rel'][:7], 'months': w['span'], 'what': w.get('pos') or '', 'twist': w.get('twist') or '', 'review': w.get('wrs') or '', 'review_en': w.get('wrse') or '',
            'all': w['all'], 'earning': w['ne'], 'capped': w['nc'], 'recent': w['r3'], 'recent_earning': w['r3e'], 'top': int(w.get('toprv') or 0) or None, 'top_cap': int(w.get('captop') or 0) or None,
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


def figure(p):
    return birds.money(p['revenue']) if p['revenue'] else 'at most ' + birds.money(p['cap']) if p['cap'] else 'revenue unknown'


def numbers(w):
    """The figures of a niche in one line."""
    return '%d apps, %d earning $1K+ a month%s | last %d months: %d entered, %d of them earning | best %s' % (
        w['all'], w['earning'], ', %d more only known to be under a ceiling' % w['capped'] if w['capped'] else '', RECENT, w['recent'], w['recent_earning'],
        birds.money(w['top']) + ' a month' if w['top'] else 'at most %s a month' % birds.money(w['top_cap']) if w['top_cap'] else 'unknown')


def head(w):
    return '[%s] %s | score %d/100 | %sled by %s since %s (%d months)' % (w['key'], w['name'], w['score'], w['direction'] + ' | ' if w['direction'] else '', w['leader'][:40], w['since'], w['months'])


def wave_lines(w, since):
    """The same to read, before any judgement."""
    story = ' > '.join('%s %s %s%s' % (p['since'] or 'month unknown', p['name'][:28], figure(p), ' (leader)' if p['role'] == 'leader' else '') for p in core_players(w['players'], 6, since))
    return '\n'.join(x for x in (head(w), '  ' + numbers(w), '  entered: ' + story, '  what: ' + w['what'] if w['what'] else '', '  new in it: ' + w['twist'] if w['twist'] else '', '  review: ' + (w['review'] or 'none')) if x)


def leader_icons(keys):
    """The icon of every leader. One that cannot be read is simply missing: the board shows a letter."""
    icons = {'ios_' + i: f.get('artworkUrl512') for i, f in birds.store_facts([k[4:] for k in keys if k.startswith('ios_')]).items()}
    android = [k for k in keys if k.startswith('play_')]
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        icons.update(zip(android, ex.map(lambda k: birds.play_page(k[5:])[0], android)))
    return {k: v for k, v in icons.items() if v}


def write_all(folder, min_score):
    data = birds.cached('waves-api-v1-%d.json' % min_score, lambda: list_waves(min_score))
    rows = list({w['k']: w for w in data['items']}.values())
    icons = birds.cached('waves-icons-%s-%d.json' % (data['asof'], min_score), lambda: leader_icons([w['k'] for w in rows]))
    waves = [catalog_entry(w, icons.get(w['k'])) for w in rows]
    since = months_back(data['asof'], RECENT - 1)
    os.makedirs(folder, exist_ok=True)
    clear(folder, 'waves')
    paths = birds.write_parts(folder, 'waves', [wave_lines(w, since) + '\n' for w in waves])
    with open(os.path.join(folder, 'catalog.json'), 'w', encoding='utf-8') as f:
        json.dump({'asof': data['asof'], 'min_score': min_score, 'recent_since': since, 'items': waves}, f, ensure_ascii=False, indent=1)
    print('data date: %s | niches scored %d or more: %d, with %d apps in them' % (data['asof'], min_score, len(waves), sum(w['all'] for w in waves)))
    print('for the board: ' + os.path.join(folder, 'catalog.json'))
    print('read every one of these files to the end:\n' + '\n'.join(paths))


def clear(folder, name):
    """A shorter run must not leave the end of the last one behind."""
    for old in os.listdir(folder):
        if re.fullmatch(name + r'-\d+\.txt', old):
            os.remove(os.path.join(folder, old))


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


def brief_keys(waves):
    """The apps to read up on, wave by wave in turns: every leader, every strongest earning follower, then the next ones while the calls have room."""
    lines = []
    for w in waves:
        known = [p for p in w['players'] if re.match(r'(ios|play)_', p['key'])]                 # the few found on the web have no research
        earn = sorted((p for p in known if p['role'] != 'leader' and (p['revenue'] or 0) >= EARNS), key=lambda p: (p['removed'], -p['revenue']))
        lines.append([p['key'] for p in [p for p in known if p['role'] == 'leader'] + earn][:BRIEFS_PER_WAVE])
    turns = [line[i] for i in range(BRIEFS_PER_WAVE) for line in lines if i < len(line)]
    return list(dict.fromkeys(turns))[:BRIEF_CALLS * birds.BRIEFS_PER_CALL]


def read_briefs(keys):
    def fetch():
        rows = []
        for i in range(0, len(keys), birds.BRIEFS_PER_CALL):
            rows += json.loads(birds.call_api('get_briefs', {'keys': ','.join(keys[i:i + birds.BRIEFS_PER_CALL]), 'format': 'json'}))['rows']
        return rows
    return {r['key']: r for r in birds.cached('waves-briefs-%s.json' % hashlib.sha1(','.join(keys).encode('utf-8')).hexdigest()[:16], fetch)}


def deep_text(w, briefs):
    """Everyone in the niche in the order they entered, then what is known about the leader and the strongest followers."""
    out = ['## ' + head(w), numbers(w), 'entered (of these, earning now) by month: ' + ', '.join('%s %d (%d)' % tuple(m) for m in w['by_month']), '']
    for i, p in enumerate(w['players'], 1):
        out.append(' | '.join(x for x in ('%d. %s' % (i, p['since'] or 'month unknown'), p['name'][:44], p['platform'], figure(p), {'leader': 'leader', 'co': 'started the same month'}.get(p['role'], ''), 'removed from the store' if p['removed'] else '') if x))
    if w['omitted']:
        out.append('and %d more, not listed one by one' % w['omitted'] + (': none is known to earn $1K a month' if everyone_earning_is_listed(w) else ''))
    for p in w['players']:
        if p['key'] in briefs:
            said = briefs[p['key']]
            out.append('\n### %s | %s | since %s, %s\n%s' % (p['name'], p['key'], p['since'] or 'an unknown month', figure(p), (said.get('brief') or '').strip() or 'no brief (%s)' % (said.get('status') or 'unknown')))
    return '\n'.join(out) + '\n'


def everyone_earning_is_listed(w):
    return sum((p['revenue'] or 0) >= EARNS for p in w['players']) >= w['earning'] and sum((p['cap'] or 0) >= EARNS for p in w['players']) >= w['capped']


def deep(keys, folder):
    catalog = load_catalog(folder)
    known = {w['key']: w for w in catalog['items']}
    wrong = [k for k in keys if k not in known]
    if wrong or not 1 <= len(keys) <= MAX_DEEP:
        die('not in catalog.json, copy the key from waves-*.txt: ' + ', '.join(wrong) if wrong else '--deep takes 1 to %d niche keys, comma separated' % MAX_DEEP)
    waves = [known[k] for k in keys]
    briefs = read_briefs(brief_keys(waves))
    icons = leader_icons([w['key'] for w in waves if not w.get('icon')])
    data = os.path.join(folder, 'data')
    os.makedirs(data, exist_ok=True)
    clear(data, 'deep')
    paths = birds.write_parts(data, 'deep', [deep_text(w, briefs) for w in waves])
    saved = {w['key']: {'icon': w.get('icon') or icons.get(w['key']), 'briefs': {p['key']: briefs[p['key']].get('brief') or '' for p in w['players'] if p['key'] in briefs}} for w in waves}
    with open(os.path.join(folder, 'facts.json'), 'w', encoding='utf-8') as f:
        json.dump({'asof': catalog['asof'], 'waves': saved}, f, ensure_ascii=False, indent=1)
    print('%d niches, %d players, %d of %d briefs found' % (len(waves), sum(len(w['players']) for w in waves), sum(bool(b.get('brief')) for b in briefs.values()), len(briefs)))
    print('for the board: ' + os.path.join(folder, 'facts.json'))
    print('read every one of these files to the end:\n' + '\n'.join(paths))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--all', action='store_true', help='write every niche to --out, to be read in full, and catalog.json for the board')
    p.add_argument('--deep', metavar='KEYS', help='a close look at up to %d niches, comma separated: every player and the briefs; also writes facts.json to --out' % MAX_DEEP)
    p.add_argument('--min-score', type=int, default=MIN_SCORE, help='lowest "worth following" score to ask for (default %(default)s)')
    p.add_argument('--out', help='folder: DIR/data for --all, DIR for --deep')
    a = p.parse_args()
    if bool(a.all) == (a.deep is not None) or not a.out:
        die('use --all --out DIR/data, or --deep KEYS --out DIR')
    try:
        if a.all:
            write_all(a.out, a.min_score)
        else:
            deep(list(dict.fromkeys(k for k in re.split(r'[,\s]+', a.deep) if k)), a.out)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        die('could not read the Stringers API (%s: %s)' % (type(exc).__name__, exc))


if __name__ == '__main__':
    main()
