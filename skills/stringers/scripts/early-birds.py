#!/usr/bin/env python3
"""List small apps launched in the last year that already earn, with the fake newcomers taken out.

    python3 early-birds.py                                    # no limit given: the strongest, across kinds
    python3 early-birds.py --genre "Health & Fitness,Medical"  # Apple's own category names, comma separated
    python3 early-birds.py --match "sleep|睡眠|助眠"            # regex over name, summary and store description
    python3 early-birds.py --exclude "\\bAI\\b|人工智能"         # leave a kind out
    python3 early-birds.py --skip 6812126412,6785421077        # another batch: leave out what was already shown
    python3 early-birds.py --all --out DIR/data                # every early bird, iPhone and Android, by score: files to read, and catalog.json for the board
    python3 early-birds.py --briefs ios_6831825458,play_com.anthropic.aibo   # each app in about 500 characters, 20 to one API call; --out DIR keeps briefs.json
    python3 early-birds.py --check ios_6831825458,play_com.anthropic.aibo --out DIR   # the close look at these, plus DIR/facts.json for the report
    python3 early-birds.py --article ios_6831825458            # the full Stringers research on up to 5 apps, one API call each

Source: the Stringers API, tool list_early_apps: every early bird scored 60 or more, about 2 calls, kept for 6 hours.
With a key (STRINGERS_API_KEY, else ~/.config/stringers/key, read the way stringers.py next to this file does) the
calls count against its quota; without one they go to the zero-login trial, 50 calls a day. Each iOS app is then checked at Apple (itunes.apple.com/lookup): exact launch
date, ratings, and everything else the same developer sells. Android apps get their icon, stars and screenshots from
Google Play. Promo videos and long-running ads come from the Stringers API (`lookup_app_ads`) and are the
evidence for why an app took off. Reads only, writes nothing but its cache in ~/.cache/stringers/ and the files in DIR.
Standard library only. Rules and thresholds are the constants below.
Exit codes, as in stringers.py: 0 ok, 2 bad input or network, 3 a key is needed or the quota is used up.
"""
import argparse
import collections
import concurrent.futures
import datetime
import io
import json
import math
import os
import re
import shutil
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stringers  # noqa: E402  the same key rules and the same help as the CLI

API = 'https://stringers.io/mcp/call'
TRIAL = 'https://stringers.io/mcp/trial/call'       # no key: 50 calls a day
LOOKUP = 'https://itunes.apple.com/lookup?'
PLAY = 'https://play.google.com/store/apps/details?id='
APP_PAGE = 'https://stringers.io/appdb/#app/'
CACHE_DIR = os.environ.get('STRINGERS_CACHE_DIR') or os.path.join(os.path.expanduser('~'), '.cache', 'stringers')
CACHE_TTL = 6 * 3600
USER_AGENT = 'stringers-skill/1.13 (+https://stringers.io)'

MAX_AGE = 365            # days since launch
BIRD_AGE = 180           # --all: past this an early bird is no longer early
FRESH_AGE = 120          # "just launched": at least 60% of the list is this new when enough of them pass
MIN_REVENUE = 1000       # estimated US$ a month
MAX_REVENUE = 100000     # above this it is no longer a small app one person could follow
FILLER_REPEATS = 6       # the same revenue on this many apps is a model default, not an estimate
MIN_RATINGS = 25         # fewer ratings than this: nothing backs the revenue figure
MIN_SCORE = 60           # the "worth a look" score (0-100) the site's own selection starts at
MIN_STARS = 3.0          # lots of installs under 3 stars is mostly bought traffic
MAX_ARTICLES = 5         # --article: apps per run
BRIEFS_PER_CALL = 20     # --briefs: apps the API takes in one call
MAX_OTHER_APPS = 9       # more apps than this next to the new one is a studio
MAX_NEW_SIBLINGS = 4     # this many other launches within a year is a batch of re-skins
OLD_AUDIENCE = 5000      # ratings on the developer's older apps: the new one started with their users
STOREFRONTS = ('us', 'gb', 'jp', 'kr', 'de', 'fr', 'br', 'es', 'tr', 'ru', 'it', 'mx', 'in', 'tw', 'cn')
COMPANY = re.compile(r'\b(bank|banco|government|ministry|minist[eè]re|university|airlines?|roku|disney|netflix|google|'
                     r'microsoft|openai|anthropic|bytedance|tencent|alibaba|samsung|adobe)\b', re.I)


def die(message, code=2):
    print('early-birds.py: ' + message, file=sys.stderr)
    sys.exit(code)


def download(url, timeout=40, payload=None, key=None, seen=None):
    """GET, or POST when there is a payload. HTTP errors come as HTTPError, body included. `seen` is filled with the response headers, names in lower case."""
    seen = {} if seen is None else seen
    headers = {'User-Agent': USER_AGENT}
    if payload is not None:
        headers['Content-Type'] = 'application/json'
    body = None if payload is None else json.dumps(payload).encode('utf-8')
    request = urllib.request.Request(url, data=body, headers=headers)
    if key:
        headers['Authorization'] = 'Bearer ' + key                              # for curl, which drops it on a redirect to another host
        request.add_unredirected_header('Authorization', headers['Authorization'])
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            seen.update((k.lower(), v) for k, v in resp.headers.items())
            return resp.read().decode('utf-8')
    except urllib.error.URLError as exc:
        curl = shutil.which('curl')
        if not curl or not isinstance(getattr(exc, 'reason', None), ssl.SSLError):
            raise
        config = ''.join('header = "%s: %s"\n' % h for h in headers.items())         # on stdin: a key in the arguments shows in `ps`
        out = subprocess.run([curl, '-sSLi', '--max-time', str(timeout), '-w', '\n%{http_code}', '-K', '-', url] + (['--data-binary', body.decode('utf-8')] if body else []),
                             input=config.encode('utf-8'), capture_output=True)
        if out.returncode != 0:
            raise
        text, status = out.stdout.rsplit(b'\n', 1)
        while text.startswith(b'HTTP/'):                  # one block of headers per redirect or proxy, the last one counts
            head, _, text = text.partition(b'\r\n\r\n')
            seen.clear()
            seen.update((k.strip().lower(), v.strip()) for k, _, v in (h.partition(':') for h in head.decode('latin-1').split('\r\n')[1:]))
        if int(status) >= 400:
            raise urllib.error.HTTPError(url, int(status), 'HTTP error', None, io.BytesIO(text))
        return text.decode('utf-8')


def call_api(tool, args):
    """One counted call to the Stringers API; returns its text. A refused key or a spent quota ends the run with the server's own words."""
    seen = {}
    try:
        key = stringers.find_key()[0] or None
        text = download(API if key else TRIAL, 60, {'tool': tool, 'args': args}, key, seen)
    except urllib.error.HTTPError as exc:
        if exc.code not in (401, 403, 429):
            raise
        said = stringers.redact(exc.read().decode('utf-8', 'replace').strip())
        if exc.code == 429 and re.search(r'too many calls|per[- ]minute|每分钟', said, re.I):
            die('too many calls this minute: wait a minute, then retry once. ' + said, 3)
        die('the Stringers API answered HTTP %d. %s%s' % (exc.code, said, '' if 'start.html#key' in said else '\n' + stringers.key_help()), 3)
    except stringers.Failure as exc:               # a malformed key
        die(str(exc), exc.code)
    if not key:                                    # the trial counts in a header; under plain text it also adds a line
        answer, mark, note = text.rpartition('\n\n---\n[Stringers ')
        if mark:
            print('[Stringers ' + note.strip(), file=sys.stderr)
            return answer
        if seen.get('x-trial-used'):
            print('[Stringers zero-login trial: %s calls used today]' % seen['x-trial-used'], file=sys.stderr)
    return text


def cached(name, fetch):
    path = os.path.join(CACHE_DIR, name)
    try:
        if time.time() - os.path.getmtime(path) < CACHE_TTL:
            with open(path, encoding='utf-8') as f:
                return json.load(f)
    except (OSError, ValueError):
        pass
    data = fetch()
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(path + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(data, f)
        os.replace(path + '.tmp', path)
    except OSError:
        pass
    return data


# ---------------------------------------------------------------- the pool

def early_birds(min_score):
    """Every early bird with at least this score, best first, 100 to a call. The service puts apps it has not scored yet at the end: stop there."""
    data = {'items': []}
    while data.get('has_more', True):
        page = json.loads(call_api('list_early_apps', {'all_ages': True, 'min_score': min_score, 'cloneable_only': True, 'sort': 'score',
                                                       'limit': 100, 'offset': len(data['items']), 'format': 'json'}))
        data = dict(page, items=data['items'] + page['items'], has_more=bool(page['has_more'] and page['items'] and (page['items'][-1].get('sc') is not None or min_score <= 0)))
    return data


def filler_values(pool):
    counts = collections.Counter(a['rv'] for a in pool.values() if a['rv'] >= MIN_REVENUE)
    return {v for v, n in counts.items() if n >= FILLER_REPEATS}


POSTED_BY = {'official': "the developer's own account", 'matrix': 'an account run for the app',
             'undisclosed_creator_or_user': 'a creator or user, paid or not is unknown'}


def promos_for(targets):
    """Look up promo videos & long-running Meta ads via the Stringers API (`lookup_app_ads`), batched up to 200 per call."""
    pairs = []
    seen = set()
    for key, name in targets:
        if key and key not in seen:
            seen.add(key)
            pairs.append((key, name or ''))
    if not pairs:
        return {}
    found = {}
    for i in range(0, len(pairs), 200):
        batch = pairs[i:i + 200]
        try:
            res = json.loads(call_api('lookup_app_ads', {
                'keys': [k for k, _ in batch],
                'names': [n for _, n in batch],
                'format': 'json',
            }))
            found.update(res.get('results') or {})
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return found


def proof(evidence, key, name):
    return dict(evidence.get(key) or {})


def lookup(params):
    try:
        return json.loads(download(LOOKUP + urllib.parse.urlencode(params), 20)).get('results', [])
    except (OSError, ValueError):
        return []


def store_facts(ids):
    """Apple's own record of each app, from the first storefront that carries it."""
    facts, missing = {}, list(ids)
    for country in STOREFRONTS:
        if not missing:
            break
        chunks = [missing[i:i + 150] for i in range(0, len(missing), 150)]
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            for rows in ex.map(lambda c: lookup({'id': ','.join(c), 'country': country}), chunks):
                for r in rows:
                    if r.get('kind') == 'software':
                        facts[str(r['trackId'])] = {k: r.get(k) for k in (
                            'trackName', 'releaseDate', 'artistId', 'artistName', 'sellerName', 'primaryGenreName', 'genres',
                            'userRatingCount', 'averageUserRating', 'description', 'artworkUrl512', 'trackViewUrl', 'sellerUrl', 'screenshotUrls')}
                        facts[str(r['trackId'])]['country'] = country
        missing = [i for i in missing if i not in facts]
    return facts


def play_page(package):
    """Icon, average stars and up to three screenshots from the Google Play page; nothing when it cannot be read."""
    try:
        page = download(PLAY + package + '&hl=en&gl=us', 20)
    except (OSError, ValueError):
        return None, None, []
    icon = re.search(r'<meta property="og:image" content="(https://play-lh\.googleusercontent\.com/[^"=]+)', page)
    stars = re.search(r'itemprop="starRating".{0,200}?Rated ([\d.]+) stars', page, re.S)      # the app's own, not those of one review
    found = (re.search(r'\ssrc="(https://play-lh\.googleusercontent\.com/[^"=]+)', tag) for tag in re.findall(r'<img [^>]*alt="Screenshot[^>]*>', page))
    shots = list(dict.fromkeys(m.group(1) + '=w1386-h1386' for m in found if m))[:3]
    return icon and icon.group(1), stars and float(stars.group(1)), shots


def play_row(row):
    """An Android row whose 30-day ratings do not exceed all its ratings: that figure is projected for an app younger than a month."""
    return dict(row, rn=min(row.get('rn') or 0, row['rat'])) if row.get('rat') else dict(row)


def play_app(key, row):
    """An Android app as (library row, store record in the shape of Apple's)."""
    app, package = play_row(row), key[5:]
    icon, stars, shots = play_page(package)
    developer = app.get('dev') or 'unknown'
    return app, {'trackName': app['n'], 'releaseDate': app['rel_day'], 'artistName': developer, 'sellerName': developer,
                 'country': 'Google Play', 'primaryGenreName': app.get('cat') or 'Android', 'userRatingCount': app.get('rat') or 0,
                 'averageUserRating': stars, 'artworkUrl512': icon, 'trackViewUrl': PLAY + package, 'screenshotUrls': shots,
                 'description': None, 'devApps': app.get('dev_apps'), 'adsActive': app.get('ads_active')}


def app_keys(text):
    """The apps named on the command line, as library keys: play_<package> as it is, any other number is an App Store id."""
    keys = []
    for word in re.split(r'[,\s]+', text or ''):
        number = re.search(r'\d+', word)
        if re.fullmatch(r'play_[A-Za-z0-9_.]+', word):
            keys.append(word)
        elif number:
            keys.append('ios_' + number.group())
    return list(dict.fromkeys(keys))


def ratings(app, fact):
    """One storefront undercounts an app that sells elsewhere, so take the largest of Apple's count, the library's, and
    the library's last 30 days (counted later than its total, so now and then the larger of the two)."""
    return max(fact.get('userRatingCount') or 0, app.get('rat') or 0, app.get('rn') or 0)


def days_since(stamp, today):
    return (today - datetime.date.fromisoformat(stamp[:10])).days


# ---------------------------------------------------------------- the checks

def quick_reject(app, fact, today, filler, older):
    if days_since(fact['releaseDate'], today) > MAX_AGE:
        return 'launched %s, not new' % fact['releaseDate'][:10]
    if app['rv'] > MAX_REVENUE:
        return 'over %s a month, not a small app' % money(MAX_REVENUE)
    if older.get(stem(fact['trackName']), '9999') < (today - datetime.timedelta(days=MAX_AGE + 31)).isoformat()[:7]:
        return 'same name on Google Play since %s, a second release' % older[stem(fact['trackName'])]
    if app.get('cloneable') is False or COMPANY.search(fact['sellerName'] or '') or COMPANY.search(fact['artistName'] or ''):
        return 'official app or big company (%s)' % fact['artistName']
    if ratings(app, fact) < MIN_RATINGS:
        return 'only %d ratings, nothing backs the revenue' % ratings(app, fact)
    if fact['userRatingCount'] and fact['averageUserRating'] and fact['averageUserRating'] < MIN_STARS:      # no average known is not a bad rating
        return '%.1f stars, looks like bought installs' % fact['averageUserRating']
    if app.get('fl'):                                      # last: this one only says that the money is unproven
        return 'revenue is a capped ceiling, the app is not on the grossing charts'
    if app['rv'] in filler:
        return 'revenue is a filler value shared by many apps'
    return None


def stem(name):
    return re.sub(r'[^\w]', '', re.split(r'[:\-–—|(]', name or '')[0]).lower()


def developer_reject(app_id, fact, siblings, today):
    others = [s for s in siblings if str(s['trackId']) != app_id]
    old = [s for s in others if days_since(s['releaseDate'], today) > MAX_AGE]
    twin = next((s for s in old if stem(s['trackName']) == stem(fact['trackName'])), None)
    if twin:
        return 'same app by the same developer since %s' % twin['releaseDate'][:10]
    audience = sum(s.get('userRatingCount') or 0 for s in old)
    if audience >= OLD_AUDIENCE:
        return 'developer already had an audience: %d ratings on older apps' % audience
    fresh = len(others) - len(old)
    if fresh >= MAX_NEW_SIBLINGS:
        return 'developer launched %d other apps within a year, a batch' % fresh
    if len(others) > MAX_OTHER_APPS:
        return 'studio with %d other apps' % len(others)
    return None


def score(app, fact, today):
    age = max(days_since(fact['releaseDate'], today), 7)
    monthly = ratings(app, fact) / age * 30
    low = app.get('lo') or app['rv'] / 8              # 8: the usual gap between the estimate and its low end
    money_made = math.sqrt(min(app['rv'], 50000) * min(low, 50000))
    return math.log10(money_made) + math.log10(1 + min(monthly, 3000)) + (0.3 if app.get('promo') else 0)


def pick(candidates, limit, per_genre=3):
    """Best first, at most `per_genre` per store category; fresh ones lead."""
    chosen, genres = [], collections.Counter()

    def take(group, room):
        for c in group:
            genre = c['fact']['primaryGenreName']
            if room > 0 and c not in chosen and genres[genre] < per_genre:
                chosen.append(c)
                genres[genre] += 1
                room -= 1

    take([c for c in candidates if c['age'] <= FRESH_AGE], math.ceil(limit * 0.6))
    take([c for c in candidates if c['age'] > FRESH_AGE], limit - len(chosen))
    take(candidates, limit - len(chosen))
    return chosen


def money(v):
    return '$%s' % format(int(v), ',')


def thousands(v):
    return '%.1fM' % (v / 1e6) if v >= 1e6 else '%.1fK' % (v / 1000) if v >= 1000 else str(int(v))


def tagline(app):
    """What it is in a few words: the library's Chinese label, or its longer line where the label only repeats the name."""
    label = app.get('name') or ''
    return label if label and label != app['n'] else app.get('zh') or label


def store_url(app, fact):
    url = fact['trackViewUrl'] or ''
    return url if app['k'].startswith('play_') else url.split('?')[0]          # on Google Play the query names the app


def show(c, today):
    app, fact, age = c['app'], c['fact'], days_since(c['fact']['releaseDate'], today)
    line = '%s | %s\n' % (fact['trackName'], APP_PAGE + app['k'])
    line += '  store: %s\n' % store_url(app, fact)
    line += '  launched %s (%d days ago) | ' % (fact['releaseDate'][:10], age)
    if app.get('fl'):
        line += 'revenue unknown: capped ceiling (not on grossing)'
    elif not c.get('known', True):
        line += 'revenue unknown: %s' % ('too few ratings to back the estimate' if c.get('thin') else 'default value (not on grossing)')
    else:
        line += 'est. %s a month' % money(app['rv'])
        if app.get('lo'):
            line += ', range %s to %s' % (money(app['lo']), money(app['hi']))
    signals = ['score %d/100' % app['sc'] if app.get('sc') is not None else '', '+%s ratings in 30 days' % format(app['rn'], ',') if app.get('rn') else '',
               '%s downloads a month' % thousands(app['dl']) if app.get('dl') else '']
    if any(signals):
        line += '\n  ' + ' | '.join(x for x in signals if x)
    line += '\n  %s stars from %d ratings (%s) | %s\n' % (
        round(fact['averageUserRating'], 1) if fact['averageUserRating'] is not None else 'unknown', fact['userRatingCount'], fact['country'] if app['k'].startswith('play_') else fact['country'] + ' store', fact['primaryGenreName'])
    others = [s for s in c['siblings'] if str(s['trackId']) != c['id']]
    if app['k'].startswith('play_'):
        count = (fact['devApps'] or 1) - 1
        line += '  developer: %s, %s\n' % (fact['artistName'], 'other apps unknown' if fact['devApps'] is None else 'no other app' if not count else '%d other app%s' % (count, 's' if count > 1 else ''))
        if fact.get('adsActive'):
            line += '  evidence: %d ad%s running now\n' % (fact['adsActive'], 's' if fact['adsActive'] > 1 else '')
    else:
        line += '  developer: %s, %s\n' % (fact['artistName'], 'no other app' if not others else '%d other app%s: %s' % (
        len(others), 's' if len(others) > 1 else '', '; '.join('%s (%s)' % (s['trackName'][:30], s['releaseDate'][:7]) for s in others[:4])))
    if fact.get('sellerUrl'):
        line += '  site: %s\n' % fact['sellerUrl']
    promo = app.get('promo') or {}
    if promo.get('video'):
        v = promo['video']
        line += '  evidence: %s plays on %s, posted %s by %s%s, %s (%d such videos on file) | %s\n' % (
            format(v['plays'], ','), v['plat'], v['time'], POSTED_BY.get(v['label'], 'a paid creator' if 'paid' in (v['label'] or '') else 'a creator'),
            ', plays look bought' if v['boost'] else '', v['url'], promo['videos'], v['one'])
    if promo.get('ad'):
        line += '  evidence: one Meta ad has been running for %d days\n' % promo['ad']['days']
    line += '  %s\n' % app['zh']
    if app.get('rs') or app.get('rse'):
        line += '  Stringers review: %s\n' % (app.get('rs') or app['rse'])
    return line + ('  says: %s' % re.sub(r'\s+', ' ', fact['description'])[:170] if fact['description'] else '  what it is: %s' % app['zh'])


PART = 24000             # characters per file of --all, so one file is one read


def write_parts(folder, name, blocks):
    parts, size = [[]], 0
    for b in blocks:
        if size + len(b) > PART and parts[-1]:
            parts.append([])
            size = 0
        parts[-1].append(b)
        size += len(b) + 1
    paths = []
    for i, part in enumerate(parts, 1):
        paths.append(os.path.join(folder, '%s-%d.txt' % (name, i)))
        with open(paths[-1], 'w', encoding='utf-8') as f:
            f.write('\n'.join(part) + '\n')
    return paths


def catalog_entry(app, fact, filler, today):
    """One early bird for the board, without a look at its store page. A capped figure is a ceiling, never revenue."""
    play, v = app['k'].startswith('play_'), app['rv']
    app = play_row(app) if play else app
    launched, estimate = (fact.get('releaseDate') or app['rel_day'])[:10], bool(v and not app.get('fl') and v not in filler)
    known = estimate and ratings(app, fact) >= MIN_RATINGS
    about = re.sub(r'\s+', ' ', fact.get('description') or '').strip()
    return {'key': app['k'], 'store': 'play' if play else 'ios', 'name': fact.get('trackName') or app['n'], 'tagline': tagline(app), 'zh': app.get('zh') or '', 'hook': app.get('hook') or '',
            'about': about[:160], 'score': app.get('sc'), 'launched': launched, 'days': days_since(launched, today), 'genre': fact.get('primaryGenreName') or app.get('cat') or '',
            'revenue': v if known else None, 'cap': v if v and app.get('fl') else None, 'thin': estimate and not known,
            'ratings': ratings(app, fact), 'rn': app.get('rn') or 0, 'stars': fact.get('averageUserRating') or None, 'dl': app.get('dl'),
            'review': app.get('rs') or '', 'review_en': app.get('rse') or '', 'developer': fact.get('artistName') or app.get('dev') or '',
            'icon': fact.get('artworkUrl512'), 'url': PLAY + app['k'][5:] if play else store_url(app, fact) if fact.get('trackViewUrl') else 'https://apps.apple.com/app/id' + app['k'][4:]}


def bird_line(app, c):
    """The same as one line to read."""
    review = c['review'] or 'store text: ' + (c['about'] or 'none')                  # no review yet: the maker's own text
    return ' | '.join(x for x in (
        '[%s] %s' % (c['key'], c['name'][:40]), ('Android' if c['store'] == 'play' else 'iOS') + ('/' + c['genre'] if c['genre'] else ''),
        'score %d/100' % c['score'] if c['score'] is not None else 'no score', 'launched ' + c['launched'],
        'launched again: the library has it from %s' % app['rel_day'] if c['days'] > BIRD_AGE else '',
        'about %s a month' % money(c['revenue']) if c['revenue'] else 'at most %s a month' % money(c['cap']) if c['cap'] else 'revenue unknown',
        '%d ratings%s' % (c['ratings'], ' (+%d/30d)' % c['rn'] if c['rn'] else '') if c['ratings'] else 'no ratings yet',
        'dl %s/mo' % thousands(c['dl']) if c['dl'] else '', '%.1f stars' % c['stars'] if c['stars'] else '', c['tagline'], c['hook'], review) if x)


def write_all(data, pool, facts, filler, today, folder, min_score):
    """Every early bird, the strongest first: birds-*.txt to read, catalog.json for the board. None is judged here."""
    young = [a for a in pool.values() if days_since(a['rel_day'], today) <= BIRD_AGE]                # by the library's date, as on the site
    birds = [catalog_entry(a, facts.get(a['k'][4:]) or {}, filler, today) for a in young]
    os.makedirs(folder, exist_ok=True)
    for name in os.listdir(folder):                        # a shorter list must not leave the end of the last one behind
        if re.fullmatch(r'birds-\d+\.txt', name):
            os.remove(os.path.join(folder, name))
    paths = write_parts(folder, 'birds', [bird_line(a, c) for a, c in zip(young, birds)])
    with open(os.path.join(folder, 'catalog.json'), 'w', encoding='utf-8') as f:
        json.dump({'asof': data['asof'], 'min_score': min_score, 'items': birds}, f, ensure_ascii=False, indent=1)
    print('data date: %s | early birds scored %d or more: %d (%d left out, launched over %d days ago)' % (data['asof'], min_score, len(birds), len(pool) - len(birds), BIRD_AGE))
    print('for the board: ' + os.path.join(folder, 'catalog.json'))
    print('read every one of these files to the end:\n' + '\n'.join(paths))


def close_look(keys, wanted, facts, filler, older, today, folder, asof):
    """Print what is known about each app and save it. facts.json names an iPhone app by its bare id, an Android app by its key."""
    saved = {}
    for key in keys:
        play = key.startswith('play_')
        app_id = key if play else key[4:]
        fact, app = facts.get(app_id), wanted.get(app_id)
        if not fact or not app:
            print('%s: not in this list of early birds (a lower --min-score widens it), or not in the store\n' % app_id)
            continue
        rows = [] if play else lookup({'id': fact['artistId'], 'entity': 'software', 'limit': 200, 'country': fact['country']})
        estimate = bool(app['rv'] and not app.get('fl') and app['rv'] not in filler)
        known = estimate and ratings(app, fact) >= MIN_RATINGS                                  # else the report gives no figure
        c = {'id': app_id, 'app': app, 'fact': fact, 'known': known, 'thin': estimate and not known, 'siblings': [s for s in rows if s.get('kind') == 'software']}
        studio = 'studio with %d other apps' % (fact['devApps'] - 1) if play and (fact['devApps'] or 0) - 1 > MAX_OTHER_APPS else None
        warning = studio or (developer_reject(app_id, fact, c['siblings'], today) if c['siblings'] else None) or quick_reject(app, fact, today, filler, older)
        print(show(c, today) + '\n  warning: %s\n' % (warning or 'none'))
        shots = fact.get('screenshotUrls') or []
        saved[app_id] = {'key': key, 'store': 'play' if play else 'ios', 'name': fact['trackName'], 'icon': fact['artworkUrl512'],
                         'shots': [u.replace('320x480bb', '640x1386bb') for u in shots[:3]],
                         'launched': fact['releaseDate'][:10], 'days': days_since(fact['releaseDate'], today), 'genre': fact['primaryGenreName'],
                         'revenue': app['rv'] if known else None, 'lo': app.get('lo') if known else None, 'hi': app.get('hi') if known else None,
                         'ratings': ratings(app, fact), 'stars': fact['averageUserRating'], 'developer': fact['artistName'],
                         'url': store_url(app, fact), 'video': (app.get('promo') or {}).get('video'), 'installs': None, 'ads': fact.get('adsActive'),
                         'thin': estimate and not known, 'score': app.get('sc'), 'dl': app.get('dl'), 'rn': app.get('rn'), 'review': app.get('rs'),
                         'niche': None}
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, 'facts.json'), 'w', encoding='utf-8') as f:
        json.dump({'asof': asof, 'apps': saved}, f, ensure_ascii=False, indent=1)
    print('saved: %s' % os.path.join(folder, 'facts.json'))


def articles(keys):
    """The full research on each app, as the API gives it: one counted call per app."""
    if not 1 <= len(keys) <= MAX_ARTICLES:
        die('--article takes 1 to %d app keys, comma separated' % MAX_ARTICLES)
    for key in keys:
        try:
            print(call_api('get_app', {'key': key, 'sections': 'research'}).strip() + '\n')
        except (OSError, ValueError) as exc:
            die('could not read %s (%s)' % (key, exc))


def briefs(keys, folder=None):
    """The research on each app cut to about 500 characters, many apps to one counted call."""
    if not keys:
        die('--briefs takes app keys, comma separated: ios_<id> or play_<package>')
    rows = []
    for i in range(0, len(keys), BRIEFS_PER_CALL):
        try:
            rows += json.loads(call_api('get_briefs', {'keys': ','.join(keys[i:i + BRIEFS_PER_CALL]), 'format': 'json'}))['rows']
        except (OSError, ValueError, KeyError, TypeError) as exc:
            die('could not read the briefs (%s)' % exc)
    for r in rows:
        if r.get('brief'):
            print('## %s | %s | checked %s\n%s\n' % (r['key'], r.get('title') or 'no title', r.get('checked_at') or 'at an unknown date', r['brief'].strip()))
        else:
            print('## %s | no brief (%s): go by its review in birds-*.txt\n' % (r['key'], r.get('status') or 'unknown'))
    missing = [k for k in keys if k not in {r['key'] for r in rows}]
    if missing:
        print('not answered: %s\n' % ', '.join(missing))
    print('%d of %d read' % (sum(bool(r.get('brief')) for r in rows), len(keys)))
    if folder:
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, 'briefs.json'), 'w', encoding='utf-8') as f:
            json.dump({'rows': rows}, f, ensure_ascii=False, indent=1)
        print('saved: %s' % os.path.join(folder, 'briefs.json'))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--genre', help="Apple category names, comma separated")
    p.add_argument('--match', help='keep apps whose name, summary or description matches this regex')
    p.add_argument('--exclude', help='drop apps that match this regex')
    p.add_argument('--skip', help='app ids or keys already shown, comma separated')
    p.add_argument('--limit', type=int, default=14)
    p.add_argument('--all', action='store_true', help='write every early bird to --out, to be read in full, and catalog.json for the board')
    p.add_argument('--briefs', help='the research on these apps, about 500 characters each, printed; %d apps to one API call; with --out also briefs.json' % BRIEFS_PER_CALL)
    p.add_argument('--check', help='apps for a close look, comma separated: ios_<id>, a bare App Store id, or play_<package>; also writes facts.json to --out')
    p.add_argument('--article', help='the full research on up to %d apps, comma separated, printed; one API call each' % MAX_ARTICLES)
    p.add_argument('--min-score', type=int, default=MIN_SCORE, help='lowest "worth a look" score to ask for (default %(default)s)')
    p.add_argument('--out', help='folder for --all, --check and --briefs')
    a = p.parse_args()
    if a.article:
        return articles(app_keys(a.article))
    if a.briefs is not None:
        return briefs(app_keys(a.briefs), a.out)
    if (a.all or a.check) and not a.out:
        die('--all and --check need --out DIR')
    try:
        keep = re.compile(a.match, re.I) if a.match else None
        drop = re.compile(a.exclude, re.I) if a.exclude else None
    except re.error as exc:
        die('bad pattern: %s' % exc)
    try:
        data = cached('early-birds-api-v2-%d.json' % a.min_score, lambda: early_birds(a.min_score))
    except (OSError, ValueError) as exc:
        die('could not load the early birds from the Stringers API (%s)' % exc)
    today = datetime.date.fromisoformat(data['asof'])
    rows = {row['k']: dict(row, rv=int(row.get('rv') or 0), rel_day=(row.get('rel_day') or row['rel'])[:10]) for row in data['items']}
    for app in rows.values():
        if len(app['rel_day']) == 7:                 # only the month is known
            app['rel_day'] += '-01'
    filler = filler_values(rows)                 # the unscored rows still help to tell a default figure
    pool = {k: v for k, v in rows.items() if a.min_score <= 0 or (v.get('sc') is not None and v['sc'] >= a.min_score)}
    older = {}                                   # earliest Google Play release under the same name
    for k, v in rows.items():
        if k.startswith('play_') and len(stem(v['n'])) >= 5:
            older[stem(v['n'])] = min(v['rel'][:7], older.get(stem(v['n']), '9999'))
    oldest = (today - datetime.timedelta(days=MAX_AGE + 31)).isoformat()[:7]
    wanted = {k[4:]: v for k, v in pool.items() if k.startswith('ios_') and v['rel'][:7] >= oldest and v['rv'] >= MIN_REVENUE}
    facts = cached('early-birds-apple4-%s-%d.json' % (data['asof'], a.min_score), lambda: store_facts([k[4:] for k in pool if k.startswith('ios_')]))
    if a.all:
        return write_all(data, pool, facts, filler, today, a.out, a.min_score)
    if a.check:
        keys = app_keys(a.check)
        ids = [k[4:] for k in keys if k.startswith('ios_')]
        extra = {i: dict(pool['ios_' + i]) for i in ids if i not in wanted and 'ios_' + i in pool}
        facts.update(store_facts([i for i in ids if i not in facts]))
        android = [k for k in keys if k.startswith('play_') and k in pool]
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            for key, found in zip(android, ex.map(lambda k: play_app(k, pool[k]), android)):
                extra[key], facts[key] = found
        all_apps = dict(extra, **wanted)
        targets = []
        for k in keys:
            aid = k if k.startswith('play_') else k[4:]
            app = all_apps.get(aid)
            if app:
                nm = (facts.get(aid) or {}).get('trackName') or app.get('n') or ''
                targets.append((k, nm))
        evidence = promos_for(targets)
        for k, nm in targets:
            aid = k if k.startswith('play_') else k[4:]
            all_apps[aid]['promo'] = proof(evidence, k, nm)
        return close_look(keys, all_apps, facts, filler, older, today, a.out, data['asof'])
    evidence = promos_for([('ios_' + aid, (facts.get(aid) or {}).get('trackName') or app['n']) for aid, app in wanted.items()])
    for app_id, app in wanted.items():
        app['promo'] = proof(evidence, 'ios_' + app_id, (facts.get(app_id) or {}).get('trackName') or app['n'])
    genres = {g.strip().lower() for g in (a.genre or '').split(',') if g.strip()}
    skip = set(app_keys(a.skip))
    dropped, passed, in_scope = [], [], 0
    for app_id, app in wanted.items():
        fact = facts.get(app_id)
        if not fact or 'ios_' + app_id in skip:
            continue
        text = ' '.join(str(x) for x in (fact['trackName'], fact['description'], app.get('name'), app.get('zh')))
        if genres and not genres & {g.lower() for g in (fact.get('genres') or [])}:
            continue
        if (keep and not keep.search(text)) or (drop and drop.search(text)):
            continue
        in_scope += 1
        reason = quick_reject(app, fact, today, filler, older)
        if reason:
            dropped.append((app['rv'], fact['trackName'], reason))
        else:
            passed.append({'id': app_id, 'app': app, 'fact': fact, 'age': days_since(fact['releaseDate'], today), 'score': score(app, fact, today)})
    passed.sort(key=lambda c: -c['score'])
    near = max(a.limit * 2, 20)                  # as many of each age group get the closer look
    checked = [c for c in passed if c['age'] <= FRESH_AGE][:near] + [c for c in passed if c['age'] > FRESH_AGE][:near]
    short = []
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        apps = list(ex.map(lambda c: lookup({'id': c['fact']['artistId'], 'entity': 'software', 'limit': 200, 'country': c['fact']['country']}), checked))
    for c, rows in zip(checked, apps):
        c['siblings'] = [s for s in rows if s.get('kind') == 'software']
        reason = developer_reject(c['id'], c['fact'], c['siblings'], today) if c['siblings'] else 'developer page could not be read'
        if reason:
            dropped.append((c['app']['rv'], c['fact']['trackName'], reason))
        else:
            short.append(c)
    chosen = pick(short, a.limit, a.limit if genres else 3)      # one category asked for: no cap on it
    if not in_scope:
        counts = collections.Counter(f['primaryGenreName'] for f in facts.values())
        die('nothing in scope. Categories: ' + ', '.join('%s (%d)' % g for g in counts.most_common()))
    print('data date: %s | iPhone apps launched in the last %d days with est. revenue of %s+ a month, in scope: %d' % (
        data['asof'], MAX_AGE, money(MIN_REVENUE), in_scope))
    print('passed every check: %d of the %d looked at closely | shown: %d\n' % (len(short), len(checked), len(chosen)))
    for i, c in enumerate(chosen, 1):
        print('%d. %s\n' % (i, show(c, today)))
    print('taken out: %d. The biggest:' % len(dropped))
    for rv, name, reason in sorted(dropped, key=lambda d: -d[0])[:12]:
        print('- %s (%s): %s' % (name[:40], money(rv), reason))


if __name__ == '__main__':
    main()
