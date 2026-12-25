#!/usr/bin/env python3
"""Facts for App Store text: who ranks for a term, how high earners word theirs, whether a draft fits. Standard library only.

  aso-copy.py rank "budget for couples" "split expenses" --name "Twofold" --country us [--save FILE]
      Per term: the first apps Apple's public search returns, how many ratings they have, how new they are, and
      whether Apple's own search box suggests the term. No key, no quota. It is NOT a popularity score.
      --name lists apps with the same or nearly the same name among everything these searches return. The comparison
      runs on this machine: the name of an unreleased app is never sent anywhere.

  aso-copy.py peers "habit tracker" [--category Productivity] [--limit 15] [--lang en|zh]
  aso-copy.py peers --categories
      Real titles and subtitles from the Stringers library of 1,000 high-revenue US App Store pages: closest match first,
      then by estimated monthly revenue. No key. The library is kept in /tmp for a day; --refresh fetches it again.

  aso-copy.py check draft.json [--rivals FILE] [--category Finance]
  aso-copy.py check fastlane/metadata/en-US [--rivals FILE] [--category Finance]
      Counts every field and lists what breaks a limit or wastes space. Exit 0 = fits, 1 = something must change.

draft.json is one set of fields, or several by label:
  {"A": {"name": "...", "subtitle": "...", "keywords": "a,b,c", "promotional_text": "...", "description": "..."}, "B": {...}}
"""
import argparse
import datetime
import difflib
import json
import os
import plistlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

FIELDS = ('name', 'subtitle', 'keywords', 'promotional_text', 'description')
LIMITS = {'name': 30, 'subtitle': 30, 'keywords': 100, 'promotional_text': 170, 'description': 4000}
INDEXED = ('name', 'subtitle', 'keywords')
FILLER = {'a', 'an', 'and', 'for', 'in', 'my', 'of', 'on', 'or', 'the', 'to', 'with', 'your'}
WASTED = {'app', 'apps', 'game', 'games', 'free', 'best', 'iphone', 'ios', '应用', '软件', '免费'}
PRICE = re.compile(r'[$€£¥￥]\s*\d|\d\s*(?:元|块|美元|usd|dollars?)\b|\d+\s*% off|\bfree\b|免费|限免|打折|半价', re.I)
CJK = r'\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af'
STOREFRONTS = {'us': '143441-1', 'gb': '143444-2', 'au': '143460', 'ca': '143455-6', 'de': '143443-4', 'fr': '143442-3',
               'jp': '143462-9', 'kr': '143466-13', 'cn': '143465-19', 'tw': '143470-18', 'hk': '143463-45'}
LIBRARY = {'en': 'https://stringers.io/en/aso/aso_1000_slim.json', 'zh': 'https://stringers.io/aso/aso_1000_slim.json'}
CACHE = '/tmp/stringers-aso-copy'
WEIGHTS = {'title': 3, 'sub': 3, 'cat': 2, 'one': 1, 'plays': 1}


def is_cjk(text):
    return re.search('[%s]' % CJK, text) is not None


def singular(word):
    if len(word) > 4 and word.endswith('ies'):
        return word[:-3] + 'y'
    if len(word) > 4 and re.search(r'(?:ss|sh|ch|x|z)es$', word):
        return word[:-2]
    if len(word) > 3 and word.endswith('s') and not word.endswith(('ss', 'us', 'is', 'news')):
        return word[:-1]
    return word


def latin_words(text):
    return [singular(w.replace("'", '')) for w in re.findall(r"[^\W_]+(?:'[^\W_]+)?", re.sub('[%s]' % CJK, ' ', text.lower()))]


def shared_cjk(a, b):
    """Longest piece of 2+ characters found in both: Chinese and Japanese have no spaces, so a repeat is a piece."""
    best = ''
    for run in re.findall('[%s]+' % CJK, a):
        for i in range(len(run)):
            for j in range(len(run), i + max(1, len(best)), -1):
                if run[i:j] in b:
                    best = run[i:j]
                    break
    return best


def brand_of(store_name):
    return re.split(r'\s*[:|·•(（,，：]\s*|\s+[-–—]\s*|\s*[–—]\s*', store_name.strip())[0].strip()


def check(fields, rivals=(), category=''):
    """Return (counts, must_fix, look_at). A must_fix breaks a limit or a written Apple rule."""
    fields = {k: (fields.get(k) or '').strip() for k in FIELDS}
    counts, must, look = {}, [], []
    for key in FIELDS:
        n = len(fields[key])
        counts[key] = n
        if n > LIMITS[key]:
            must.append('%s is %d characters, %d over the limit of %d' % (key, n, n - LIMITS[key], LIMITS[key]))
    if fields['name'] and len(fields['name']) < 2:
        must.append('name needs at least 2 characters')

    raw = fields['keywords']
    terms = [t.strip() for t in re.split('[,，、]', raw)]
    if raw:
        if re.search('[，、]', raw):
            must.append('keywords: separate with the plain comma "," only')
        if re.search(r',\s|\s,', raw):
            must.append('keywords: %d character(s) lost to spaces next to commas' % len(re.findall(r'(?<=,)\s+|\s+(?=,)', raw)))
        if '' in terms:
            must.append('keywords: empty entry (two commas in a row, or one at the end)')
        if re.search(r'[#@]', raw):
            look.append('keywords: # and @ carry no weight unless they are part of your brand')
        size = len(raw.encode('utf-8'))
        if size > 100 >= counts['keywords']:
            fits = []
            while len(','.join(fits + [terms[len(fits)]]).encode('utf-8')) <= 100:
                fits.append(terms[len(fits)])
            look.append('keywords: %d characters but %d bytes. One Apple page says 100 characters, another 100 bytes; if App Store '
                        'Connect refuses it, stop after "%s"' % (counts['keywords'], size, fits[-1] if fits else ''))
        short = [t for t in terms if t and len(t) <= 2]
        if short:
            look.append('keywords of 2 characters or fewer (Apple asks for more than two): ' + ', '.join(short))

    for key in ('name', 'subtitle'):
        if PRICE.search(fields[key]):
            must.append('%s mentions a price or "free"' % key)
    if PRICE.search(raw):
        look.append('keywords mention a price or "free"')

    seen = {}
    for key in INDEXED:
        for word in latin_words(fields[key]):
            if word not in FILLER:
                seen.setdefault(word, []).append(key)
    for word, where in sorted(seen.items()):
        if len(where) > 1:
            look.append('"%s" is used %d times (%s); a plural counts as the same word' % (word, len(where), ' + '.join(where)))
    pieces = [(key, fields[key]) for key in ('name', 'subtitle')] + [('keywords', t) for t in terms]
    for i, (where, one) in enumerate(pieces):
        for other, two in pieces[i + 1:]:
            piece = shared_cjk(one, two)
            if piece:
                look.append('"%s" is used twice (%s + %s)' % (piece, where, other if where != other else 'another keyword'))

    wasted = WASTED | set(latin_words(category)) | ({category.strip()} if is_cjk(category) else set())
    hit = sorted({w for t in terms for w in latin_words(t) + [t] if w in wasted and w not in FILLER})
    if hit:
        look.append('keywords spent on the category or a word Apple calls too generic: ' + ', '.join(hit))
    filler = sorted({w for t in terms for w in latin_words(t) if w in FILLER})
    if filler:
        look.append('filler words in keywords: ' + ', '.join(filler))

    text = {key: ' %s ' % ' '.join(latin_words(fields[key])) for key in INDEXED}
    for rival in rivals:
        brand = brand_of(rival)
        words = ' '.join(latin_words(brand))
        for key in INDEXED:
            same = (' %s ' % words) in text[key] if words and not is_cjk(brand) else len(brand) > 1 and brand in fields[key]
            if same:
                look.append('%s contains "%s", the name of a ranking app (%s): remove it if it is a brand, '
                            'keep it if it is an everyday word' % (key, brand, rival))
    return counts, must, look


def load_draft(path):
    if os.path.isdir(path):
        fields = {}
        for key in FIELDS:
            target = os.path.join(path, key + '.txt')
            if os.path.isfile(target):
                with open(target, encoding='utf-8') as f:
                    fields[key] = f.read()
        if not fields:
            raise SystemExit('no name.txt / subtitle.txt / keywords.txt in ' + path)
        return {os.path.basename(os.path.normpath(path)): fields}
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    return data if all(isinstance(v, dict) for v in data.values()) else {'draft': data}


def get(url, headers=None):
    for wait in (2, 5, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=15) as r:
                return r.read()
        except (urllib.error.URLError, OSError):
            if wait is None:
                raise
            time.sleep(wait)


def suggestions(term, country):
    """What Apple's search box completes; None when this storefront is not known or the call fails."""
    if country not in STOREFRONTS:
        return None
    url = 'https://search.itunes.apple.com/WebObjects/MZSearchHints.woa/wa/hints?' + urllib.parse.urlencode(
        {'clientApplication': 'Software', 'term': term})
    try:
        return [h['term'] for h in plistlib.loads(get(url, {'X-Apple-Store-Front': STOREFRONTS[country] + ',29'})).get('hints', [])]
    except Exception:
        return None


def search(term, country, limit):
    url = 'https://itunes.apple.com/search?' + urllib.parse.urlencode(
        {'term': term, 'country': country, 'entity': 'software', 'limit': limit})
    return json.loads(get(url).decode('utf-8'))['results']


def app_row(a):
    return {'name': a.get('trackName', ''), 'ratings': a.get('userRatingCount', 0), 'released': a.get('releaseDate', '')[:10],
            'category': a.get('primaryGenreName', ''), 'url': a.get('trackViewUrl', '').split('?')[0]}


def looks_alike(mine, store_name):
    a, b = (re.sub(r'[\W_]+', '', s.lower()) for s in (brand_of(mine), brand_of(store_name)))
    if not a or not b:
        return False
    if is_cjk(a):                                   # short names: the same first two characters already read alike
        return a[:2] == b[:2] or difflib.SequenceMatcher(None, a, b).ratio() >= 0.6
    return a == b or (len(a) > 3 and b.startswith(a)) or difflib.SequenceMatcher(None, a, b).ratio() >= 0.85


def describe_namesakes(name, rows):
    seen = {a['url'] or a['name']: a for row in rows for a in row.get('all', [])}
    alike = [a for a in seen.values() if looks_alike(name, a['name'])]
    scope = 'among the %s apps these searches returned; compared here, the name was not sent to Apple' % format(len(seen), ',')
    if not alike:
        return 'Apps named like "%s": none %s.' % (name, scope)
    return '\n'.join(['Apps named like "%s", %s:' % (name, scope)] + [
        '  %s · %s · %s ratings · %s · %s' % (a['name'], a['category'], format(a['ratings'], ','), a['released'], a['url']) for a in alike])


def rank_one(term, country):
    try:
        found = [app_row(a) for a in search(term, country, 200)]
    except Exception as e:
        return {'term': term, 'error': str(e)[:120]}
    hints = suggestions(term, country)
    return {'term': term, 'suggested': None if hints is None else term.lower() in [h.lower() for h in hints],
            'suggestions': (hints or [])[:6],
            'apps': found[:10], 'all': found}


def describe(row, today):
    if 'error' in row:
        return '%s\n  search failed: %s' % (row['term'], row['error'])
    apps = row['apps']
    year_ago = (today - datetime.timedelta(days=365)).isoformat()
    lines = [row['term'], '  first %d: %d have under 100 ratings, %d came out in the last 12 months' % (
        len(apps), sum(a['ratings'] < 100 for a in apps), sum(a['released'] > year_ago for a in apps))]
    lines += ['  %d. %s · %s ratings · %s' % (i, a['name'], format(a['ratings'], ','), a['released'])
              for i, a in enumerate(apps[:5], 1)]
    state = {None: 'could not be read', True: 'yes', False: 'no'}[row['suggested']]
    lines.append('  suggested by the search box: ' + state + ('; it offers: ' + ' / '.join(row['suggestions']) if row['suggestions'] else ''))
    return '\n'.join(lines)


def library(lang, refresh=False):
    """Return (apps, note). A copy under a day old is reused; an older one still serves when the site cannot be reached."""
    path = os.path.join(CACHE, 'aso_1000_slim_%s.json' % lang)
    try:
        with open(path, encoding='utf-8') as f:
            kept, age = json.load(f)['apps'], time.time() - os.path.getmtime(path)
    except (OSError, ValueError, KeyError, TypeError):
        kept, age = None, 0
    if kept and age < 86400 and not refresh:
        return kept, ''
    try:
        raw = get(LIBRARY[lang], {'User-Agent': 'stringers-aso-copy'})    # the site refuses Python's default one
        apps = json.loads(raw.decode('utf-8'))['apps']
    except Exception as e:
        if kept:
            return kept, 'could not refresh the library (%s); using the copy from %s' % (
                str(e)[:120], datetime.date.fromtimestamp(time.time() - age))
        raise SystemExit('could not download %s: %s' % (LIBRARY[lang], str(e)[:120]))
    try:
        os.makedirs(CACHE, exist_ok=True)
        part = '%s.%d' % (path, os.getpid())
        with open(part, 'wb') as f:
            f.write(raw)
        os.replace(part, path)
    except OSError:
        pass                                       # no cache, the search itself still works
    return apps, ''


def root(word):
    """track, tracker and tracking are the same word when searching."""
    m = re.match(r'(.{4,})(?:er|or|ing|ed)$', word)
    if m:
        word = re.sub(r'([^ls])\1$', r'\1', m.group(1))
    return word[:-1] if len(word) > 4 and word.endswith('e') else word


def roots(text):
    return ' %s ' % ' '.join(root(w) for w in latin_words(text))


def find_peers(apps, terms):
    """[(score, every word is in the title or subtitle, app)], best first. Words count once, in their best field; phrases add to that."""
    text = ' '.join(terms).lower()
    words = {w for w in latin_words(text) if w not in FILLER} or set(latin_words(text))
    wanted = {' %s ' % root(w) for w in words}
    for run in re.findall('[%s]+' % CJK, text):    # no spaces to split on: look for each pair of characters
        wanted |= {run[i:i + 2] for i in range(max(1, len(run) - 1))}
    phrases = {t.lower() if is_cjk(t) else roots(t) for t in terms + [text]} - wanted if len(wanted) > 1 else set()
    found = []
    for a in apps:
        fields = {k: ' '.join(a[k]) if k == 'plays' else a[k] for k in WEIGHTS}
        fields = {k: (v.lower(), roots(v)) for k, v in fields.items()}

        def best(piece):
            return max(WEIGHTS[k] if piece.strip() and piece in v[not is_cjk(piece)] else 0 for k, v in fields.items())
        hits = [best(w) for w in wanted]
        if any(hits):
            found.append((sum(hits) + sum(map(best, phrases)), min(hits) == WEIGHTS['title'], a))
    return sorted(found, key=lambda f: (-f[0], -f[2]['rev']))


def money(n):
    return '$%.1fM/mo' % (n / 1e6) if n >= 999500 else '$%.0fK/mo' % (n / 1e3)


def describe_peer(i, a):
    one = re.sub(r'^(?:The )?conversion essence[^:]*:\s*', '', a['one'], flags=re.I)
    width = 60 if is_cjk(one) else 110
    if len(one) > width:
        one = (one[:width] if is_cjk(one) else one[:width].rsplit(' ', 1)[0]).rstrip(' ,.…') + '…'
    return '%d. %s · %s · %s (%d/30) | %s (%d/30)\n   %s' % (
        i, money(a['rev']), a['cat'], a['title'], len(a['title']), a['sub'], len(a['sub']), one)


def peers(args):
    apps, note = library(args.lang, args.refresh)
    if note:
        print('Note: ' + note)
    source = 'Stringers library, %s high-revenue US App Store pages' % format(len(apps), ',')
    counts = Counter(a['cat'] for a in apps)
    listing = ' · '.join('%s %d' % c for c in counts.most_common())
    if args.categories or not (args.terms or args.category):
        print('%s, by category:\n%s' % (source, listing))
        return 0
    asked = args.category.strip().lower()
    cats = [c for c in counts if c.lower() == asked] or [c for c in counts if asked in c.lower()]
    if not cats:
        print('No category matches "%s". Categories in the library:\n%s' % (args.category, listing))
        return 0
    pool = [a for a in apps if a['cat'] in cats]
    found = find_peers(pool, args.terms) if args.terms else [(0, True, a) for a in sorted(pool, key=lambda a: -a['rev'])]
    what = ' + '.join(['"%s"' % t for t in args.terms] + ([' / '.join(cats)] if asked else []))
    if not found:
        print('%s · %s · 0 matches. Titles and subtitles there are mostly English: try a broader or different '
              'English word, or see --categories.' % (source, what))
        return 0
    shown = found[:max(args.limit, 1)]
    print('%s · %s · %d matches%s · showing %d · revenue is estimated\n' % (
        source, what, len(found), ', %d with every word in the title or subtitle' % sum(f[1] for f in found) if args.terms else '', len(shown)))
    print('\n'.join(describe_peer(i, f[2]) for i, f in enumerate(shown, 1)))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('rank')
    r.add_argument('terms', nargs='+')
    r.add_argument('--name', help='the name of the app, compared on this machine only')
    r.add_argument('--country', default='us')
    r.add_argument('--save', help='write the full result as JSON, for check --rivals')
    c = sub.add_parser('check')
    c.add_argument('draft')
    c.add_argument('--rivals', help='the file saved by rank --save')
    c.add_argument('--category', default='')
    s = sub.add_parser('peers')
    s.add_argument('terms', nargs='*')
    s.add_argument('--category', default='', help='the full name or part of it')
    s.add_argument('--categories', action='store_true', help='list the categories and how many apps each has')
    s.add_argument('--limit', type=int, default=15)
    s.add_argument('--lang', choices=sorted(LIBRARY), default='en', help='language of the categories and notes')
    s.add_argument('--refresh', action='store_true', help='download the library again')
    args = p.parse_args(argv)

    if args.cmd == 'peers':
        return peers(args)

    if args.cmd == 'rank':
        with ThreadPoolExecutor(3) as pool:
            rows = list(pool.map(lambda t: rank_one(t, args.country.lower()), args.terms))
        today = datetime.date.today()
        print('Apple search, %s store, %s. Ratings are totals in that store. This is not a popularity score.\n' % (
            args.country.upper(), today))
        if args.name:
            print(describe_namesakes(args.name, rows) + '\n')
        print('\n\n'.join(describe(row, today) for row in rows))
        for row in rows:
            row.pop('all', None)
        if args.save:
            with open(args.save, 'w', encoding='utf-8') as f:
                json.dump(rows, f, ensure_ascii=False, indent=1)
        return 1 if all('error' in row for row in rows) else 0

    rivals = []
    if args.rivals:
        with open(args.rivals, encoding='utf-8') as f:
            rivals = sorted({a['name'] for row in json.load(f) for a in row.get('apps', [])})
    bad = False
    for label, fields in load_draft(args.draft).items():
        counts, must, look = check(fields, rivals, args.category)
        print('[%s] ' % label + ' · '.join('%s %d/%d' % (k, counts[k], LIMITS[k]) for k in FIELDS if fields.get(k)))
        for line in must:
            print('  MUST FIX  ' + line)
        for line in look:
            print('  LOOK AT   ' + line)
        if not must and not look:
            print('  nothing to fix')
        bad = bad or bool(must)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
