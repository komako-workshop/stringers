#!/usr/bin/env python3
"""Facts for App Store text: who ranks for a term, and whether a draft fits. Standard library only.

  aso-copy.py rank "budget for couples" "split expenses" --name "Twofold" --country us [--save FILE]
      Per term: the first apps Apple's public search returns, how many ratings they have, how new they are, and
      whether Apple's own search box suggests the term. No key, no quota. It is NOT a popularity score.
      --name lists apps with the same or nearly the same name among everything these searches return. The comparison
      runs on this machine: the name of an unreleased app is never sent anywhere.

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
from concurrent.futures import ThreadPoolExecutor

FIELDS = ('name', 'subtitle', 'keywords', 'promotional_text', 'description')
LIMITS = {'name': 30, 'subtitle': 30, 'keywords': 100, 'promotional_text': 170, 'description': 4000}
INDEXED = ('name', 'subtitle', 'keywords')
FILLER = {'a', 'an', 'and', 'for', 'in', 'my', 'of', 'on', 'or', 'the', 'to', 'with', 'your'}
WASTED = {'app', 'apps', 'game', 'games', 'free', 'best', 'iphone', 'ios', '应用', '软件', '免费'}
PRICE = re.compile(r'[$€£¥￥]\s*\d|\d\s*(?:元|块|美元|usd|dollars?)\b|\d+\s*% off|\bfree\b|免费|限免|打折|半价', re.I)
NON_PRICE_FREE = re.compile(
    r'(?:-|\b(?:gluten|sugar|dairy|nut|lactose|soy|carb|fat|caffeine|alcohol|smoke|nicotine|'
    r'hands|stress|worry|debt|ad|ads|clutter|distraction|guilt|pain|hassle|friction|error|bug|duty|tax)\s+)free\b', re.I)


def has_price(text):
    return PRICE.search(NON_PRICE_FREE.sub('', text)) is not None
CJK = r'\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af'
STOREFRONTS = {'us': '143441-1', 'gb': '143444-2', 'au': '143460', 'ca': '143455-6', 'de': '143443-4', 'fr': '143442-3',
               'jp': '143462-9', 'kr': '143466-13', 'cn': '143465-19', 'tw': '143470-18', 'hk': '143463-45'}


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
        short = [t for t in terms if t and not is_cjk(t) and len(t) <= 2]
        if short:
            look.append('keywords of 2 characters or fewer (Apple asks for more than two): ' + ', '.join(short))

    for key in ('name', 'subtitle'):
        if has_price(fields[key]):
            must.append('%s mentions a price or "free"' % key)
    if has_price(raw):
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

    own = re.sub(r'[\W_]+', '', brand_of(fields['name']).lower())
    text = {key: ' %s ' % ' '.join(latin_words(fields[key])) for key in INDEXED}
    for rival in rivals:
        brand = brand_of(rival)
        if own and re.sub(r'[\W_]+', '', brand.lower()) == own:
            continue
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
    for wait in (3, 8, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=15) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 403 or wait is None:
                raise
            time.sleep(wait)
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
            'category': a.get('primaryGenreName', ''), 'url': a.get('trackViewUrl', '').split('?')[0],
            'icon': a.get('artworkUrl100', ''), 'shots': (a.get('screenshotUrls') or [])[:3]}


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
        return ('Apps named like "%s": none %s. This is NOT a full App Store clearance — '
                'do not mark the name safe until you also search "%s" directly in the App Store.' % (name, scope, name))
    return '\n'.join(['Apps named like "%s", %s:' % (name, scope)] + [
        '  %s · %s · %s ratings · %s · %s' % (a['name'], a['category'], format(a['ratings'], ','), a['released'], a['url']) for a in alike])


def title_matches(term, title):
    low_t, low_title = term.strip().lower(), title.lower()
    if not low_t:
        return False
    if low_t in low_title:
        return True
    parts = [p for p in re.split(r'\s+', low_t) if p]
    return len(parts) > 1 and all(p in low_title for p in parts)


def rank_one(term, country):
    try:
        found = [app_row(a) for a in search(term, country, 200)]
    except Exception as e:
        return {'term': term, 'error': str(e)[:120]}
    hints = suggestions(term, country)
    suggest_rank = None
    if hints is not None:
        low_hints = [h.lower() for h in hints]
        if term.lower() in low_hints:
            suggest_rank = low_hints.index(term.lower()) + 1
    top10 = found[:10]
    title_hits = sum(1 for a in top10 if title_matches(term, a['name']))
    return {'term': term, 'suggested': None if hints is None else suggest_rank is not None,
            'suggest_rank': suggest_rank, 'suggestions': (hints or [])[:8],
            'title_hits': title_hits, 'apps': top10, 'all': found}


def describe(row, today):
    if 'error' in row:
        return '%s\n  search failed: %s' % (row['term'], row['error'])
    apps = row['apps']
    year_ago = (today - datetime.timedelta(days=365)).isoformat()
    lines = [row['term'], '  first %d: %d have under 100 ratings, %d came out in the last 12 months, %d have the term in their title' % (
        len(apps), sum(a['ratings'] < 100 for a in apps), sum(a['released'] > year_ago for a in apps), row.get('title_hits', 0))]
    lines += ['  %d. %s · %s ratings · %s' % (i, a['name'], format(a['ratings'], ','), a['released'])
              for i, a in enumerate(apps[:5], 1)]
    if row['suggested'] is None:
        state = 'could not be read'
    elif row['suggested']:
        state = 'yes (#%d)' % row['suggest_rank'] if row.get('suggest_rank') else 'yes'
    else:
        state = 'no'
    lines.append('  suggested by the search box: ' + state + ('; it offers: ' + ' / '.join(row['suggestions']) if row['suggestions'] else ''))
    return '\n'.join(lines)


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
    args = p.parse_args(argv)

    if args.cmd == 'rank':
        pace = 0.25 if len(args.terms) > 2 else 0.0
        def _rank_paced(item):
            idx, term = item
            if pace and idx:
                time.sleep(pace)
            return rank_one(term, args.country.lower())
        with ThreadPoolExecutor(2) as pool:
            rows = list(pool.map(_rank_paced, enumerate(args.terms)))
        today = datetime.date.today()
        print('Apple search, %s store, %s. Ratings are totals in that store. This is not a popularity score.\n' % (
            args.country.upper(), today))
        failed = [row['term'] for row in rows if 'error' in row]
        if failed:
            print('WARNING: %d of %d terms failed (Apple rate-limit or network error — failed terms are NOT zero-demand; '
                  're-run in smaller batches or use stringers.py aso keywords): %s\n' % (
                      len(failed), len(rows), ', '.join(failed)))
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
