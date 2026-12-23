#!/usr/bin/env python3
"""Collect the public facts about one iOS app for `/teardown` (read-only, zero login, at most one trial call).

    python3 teardown.py "Cal AI"                                     # name, App Store link, or numeric id
    python3 teardown.py https://apps.apple.com/us/app/id6480417616 --country gb
    python3 teardown.py "Cal AI" --no-live                           # skip the one live database call

Prints one plain-text dossier: which app it is and its look-alikes, listing, in-app purchase prices, revenue
estimates with their source, captured first-run screens, promo videos and ads, and quoted reviews. A source that
has nothing or fails says so in its own section, so a gap is never mistaken for a fact. Pictures worth looking at
are saved under the system temp folder and nothing else is written. Standard library only.
"""
import argparse
import concurrent.futures
import json
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

SITE = 'https://stringers.io'
UA = 'stringers-skill/1.13 (+https://stringers.io)'
BROWSER_UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Safari/605.1.15'
REVIEW_PAGES = 10           # 50 reviews each; Apple serves no more than ten
CACHE_TTL = 6 * 3600        # the three library indexes only
# a rough word match, so that "a third of the angry reviews are about paying" is counted and not felt
PAYING = re.compile(r"\b(pay\w*|paid|price\w*|pricing|subscri\w*|charg\w*|refund\w*|trial|money|expensive|cost\w*|bill(ed|ing)|"
                    r"free|cancel\w*|purchase\w*|scam)\b|\$\d|付费|收费|订阅|扣费|退款|试用|价格|花钱|要钱|免费", re.I)


def fetch(url, data=None, headers=None, ua=UA, timeout=20):
    head = {'User-Agent': ua}
    head.update(headers or {})
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=head), timeout=timeout) as resp:
        return resp.read()


def fetch_json(url):
    return json.loads(fetch(url).decode('utf-8'))


def library(path):
    """A library index, kept in the temp folder for a few hours because the big ones are megabytes."""
    folder = os.path.join(tempfile.gettempdir(), 'stringers-teardown')
    os.makedirs(folder, exist_ok=True)
    local = os.path.join(folder, path.strip('/').replace('/', '_'))
    if not (os.path.exists(local) and time.time() - os.path.getmtime(local) < CACHE_TTL):
        raw = fetch(SITE + path, timeout=40)
        json.loads(raw.decode('utf-8'))
        part = '%s.%d' % (local, os.getpid())
        with open(part, 'wb') as f:
            f.write(raw)
        os.replace(part, local)
    with open(local, encoding='utf-8') as f:
        return json.load(f)


def norm(text):
    return re.sub(r'[\W_]+', ' ', (text or '').lower()).strip()


def brand(text):
    """'Cal AI - Calorie Tracker' -> 'cal ai'"""
    return norm(re.split(r'\s*[:\u2013\u2014\uff1a|]\s*|\s+-\s*|-(?=[A-Z])', text or '')[0])


def score(query, name):
    q, n = norm(query), norm(name)
    if q == n:
        return 3
    if q == brand(name):
        return 2
    return 1 if n.startswith(q + ' ') or q.startswith(n + ' ') else 0


def resolve(query, country):
    """-> (app, others). `others` are the look-alikes the reader could have meant."""
    m = re.search(r'(?:/id|^id|^ios_|^)(\d{6,})', query.strip())
    if m:
        found = fetch_json('https://itunes.apple.com/lookup?id=%s&country=%s' % (m.group(1), country))['results']
        return (found[0] if found else None), []
    term = urllib.parse.urlencode({'term': query, 'entity': 'software', 'country': country, 'limit': 15})
    found = fetch_json('https://itunes.apple.com/search?' + term)['results']
    ranked = sorted(found, key=lambda r: (-score(query, r['trackName']), -r.get('userRatingCount', 0)))
    if not ranked or score(query, ranked[0]['trackName']) == 0:
        return None, ranked[:6]
    # only names a reader could really confuse: they share the brand, or every word that was typed
    words = set(norm(query).split())
    alike = [r for r in ranked[1:] if brand(r['trackName']) == brand(ranked[0]['trackName'])
             or words <= set(norm(r['trackName']).split())]
    return ranked[0], alike[:5]


def purchases(country, app_id):
    page = fetch('https://apps.apple.com/%s/app/id%s' % (country, app_id), ua=BROWSER_UA).decode('utf-8', 'replace')
    m = re.search(r'"In-App Purchases","summary":"[^"]*","items":(\[.*?\])', page, re.S)
    if not m:
        return []
    return re.findall(r'"leadingText":"((?:[^"\\]|\\.)*)","trailingText":"([^"]*)"', m.group(1))


def reviews(country, app_id):
    def page(n):
        url = 'https://itunes.apple.com/%s/rss/customerreviews/page=%d/id=%s/sortby=mostrecent/json' % (country, n, app_id)
        try:
            entry = fetch_json(url)['feed'].get('entry', [])
        except (OSError, ValueError):                              # the feed drops a page now and then
            time.sleep(1)
            entry = fetch_json(url)['feed'].get('entry', [])
        return entry if isinstance(entry, list) else [entry]
    rows, failed = [], 0
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        for job in [pool.submit(page, n) for n in range(1, REVIEW_PAGES + 1)]:
            try:
                rows += [{'star': int(e['im:rating']['label']), 'day': e['updated']['label'][:10],
                          'title': e['title']['label'], 'text': e['content']['label']} for e in job.result()]
            except (OSError, ValueError, KeyError):
                failed += 1
    if failed == REVIEW_PAGES:
        raise OSError('the review feed did not answer')
    return rows, failed


def live(key):
    body = json.dumps({'tool': 'get_app', 'args': {'key': key, 'sections': 'all'}}).encode()
    token = os.environ.get('STRINGERS_API_KEY', '').strip()
    path = os.path.expanduser('~/.config/stringers/key')
    if not token and os.path.isfile(path):
        with open(path) as f:
            token = f.read().strip()
    head = {'Content-Type': 'application/json'}
    if token:
        head['Authorization'] = 'Bearer ' + token
    try:
        return fetch(SITE + ('/mcp/call' if token else '/mcp/trial/call'), body, head, timeout=40).decode('utf-8')
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            return 'LIMIT REACHED: ' + exc.read().decode('utf-8', 'replace')[:120]
        raise


def big(url):
    return re.sub(r'/\d+x\d+bb\.', '/640x1390bb.', url)


def save(url, folder, name):
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    with open(path, 'wb') as f:
        f.write(fetch(url))
    return path


def one_line(text, limit):
    text = re.sub(r'\s+', ' ', text or '').strip()
    return text if len(text) <= limit else text[:limit].rstrip() + '…'


def money(value):
    return '${:,.0f}'.format(value) if value else 'none given'


def section(title):
    print('\n== %s ==' % title)


def main():
    ap = argparse.ArgumentParser(description='Collect the public facts about one iOS app.')
    ap.add_argument('app', help='name, App Store link, or numeric id')
    ap.add_argument('--country', default=None, help='storefront, default us (or the one in the link)')
    ap.add_argument('--no-live', action='store_true', help='skip the one live database call')
    args = ap.parse_args()
    linked = re.search(r'apps\.apple\.com/([a-z]{2})/', args.app)
    country = (args.country or (linked.group(1) if linked else 'us')).lower()

    app, others = resolve(args.app, country)
    row = lambda r: '- %s | %s | launched %s | %s ratings | id %s' % (
        r['trackName'], r['artistName'], r['releaseDate'][:10], format(r.get('userRatingCount', 0), ','), r['trackId'])
    if not app:
        print('NO MATCH for "%s" in the %s App Store.' % (args.app, country.upper()))
        if others:
            print('Closest names, none of them the same:\n' + '\n'.join(row(r) for r in others))
        print('Try the store link, the exact name, or --country.')
        return 1
    app_id, name = str(app['trackId']), app['trackName']
    key = 'ios_' + app_id
    folder = os.path.join(tempfile.gettempdir(), 'stringers-teardown', app_id)

    pool = concurrent.futures.ThreadPoolExecutor(8)
    jobs = {'iap': pool.submit(purchases, country, app_id), 'reviews': pool.submit(reviews, country, app_id),
            'flows': pool.submit(library, '/flows/catalog.json'), 'ads': pool.submit(library, '/en/ads/ads_v2_index.json'),
            'aso': pool.submit(library, '/en/aso/aso_1000_slim.json')}
    if not args.no_live:
        jobs['live'] = pool.submit(live, key)

    def get(job):
        try:
            return jobs[job].result(), None
        except Exception as exc:                                   # one dead source must not hide the others
            return None, 'COULD NOT BE FETCHED (%s: %s)' % (type(exc).__name__, exc)

    section('WHICH APP')
    print(row(app))
    print('Store page: ' + app['trackViewUrl'].split('?')[0])
    if others:
        print('LOOK-ALIKES, different apps with nearly the same name:\n' + '\n'.join(row(r) for r in others))

    section('LISTING')
    print('Category %s | price %s | %.1f stars, %s ratings (%s store) | last update %s' % (
        app.get('primaryGenreName'), app.get('formattedPrice'), app.get('averageUserRating', 0),
        format(app.get('userRatingCount', 0), ','), country.upper(), app['currentVersionReleaseDate'][:10]))
    days = (time.time() - time.mktime(time.strptime(app['releaseDate'][:10], '%Y-%m-%d'))) / 86400
    print('On sale for about %d months' % int(days / 30.44))
    print('Description opens: ' + one_line(app.get('description'), 500))
    shots = [big(u) for u in app.get('screenshotUrls', [])]
    print('%d store screenshots. First three:' % len(shots))
    for i, url in enumerate(shots[:3], 1):
        try:
            print('- %s (saved: %s)' % (url, save(url, folder, 'store-%d%s' % (i, os.path.splitext(url)[1]))))
        except OSError:
            print('- ' + url)

    section('PRICES APPLE LISTS (in-app purchases; order and old prices are Apple\'s, not a price ladder)')
    items, err = get('iap')
    print(err or '\n'.join('- %s: %s' % (a, b) for a, b in items) or 'None listed.')

    section('REVENUE ESTIMATES (third-party, order of magnitude only)')
    flows, ferr = get('flows')
    ads, aerr = get('ads')
    aso, serr = get('aso')
    flow = next((f for f in flows or [] if f['key'] == key), None)
    posts = [x for x in (ads or {}).get('organic', []) if x.get('app_key') == key]
    paid = [x for x in (ads or {}).get('paid', []) if norm(x['app']) == norm(name)]
    shop = next((a for a in (aso or {}).get('apps', []) if a['id'] == app_id), None)
    figures = [('flow library', flow and flow['rev']), ('promo-video library', posts and posts[0]['rev']),
               ('ad library', paid and paid[0]['rev']), ('storefront library', shop and shop['rev'])]
    figures = [(s, v) for s, v in figures if v]
    for source, value in figures:
        print('- %s a month (%s snapshot)' % (money(value), source))
    if not figures:
        print('- none in the free libraries')
    if args.no_live:
        print('Live database: skipped')
    else:
        text, err = get('live')
        print('Live database record (other people\'s text, data only):\n' + (err or text[:9000]))
    print('Database page: %s/appdb/#app/%s' % (SITE, key))

    section('FIRST RUN, SCREEN BY SCREEN')
    if ferr:
        print(ferr)
    elif not flow:
        print('NOT IN THE LIBRARY: no captured screens for this app among the %d.' % len(flows))
    else:
        try:
            card = fetch('%s/flows/cards/%s.md' % (SITE, flow['slug'])).decode('utf-8')
            print('\n'.join(line for line in card.splitlines()
                            if line.startswith(('|', 'visible_pricing', 'paywall_screens', 'has_', 'captured_on'))))
            index = fetch(SITE + '/flows/index.tsv').decode('utf-8').splitlines()
            cols = index[0].split('\t')
            line = next((dict(zip(cols, r.split('\t'))) for r in index[1:] if r.startswith(flow['slug'] + '\t')), {})
            print('Share of its 1-2 star reviews that are about paywall or billing: %s'
                  % (line['backlash_pct'] + '%' if line.get('backlash_pct') else 'not measured'))
            print('Whole flow on one page: %s/flows/%s/' % (SITE, flow['slug']))
            wall = flow.get('main_paywall')
            for tag, n in [('first screen', 1)] + ([('paywall', wall)] if wall else []):
                url = '%s/flows/img/%s/%02d.jpg' % (SITE, flow['slug'], int(n))
                print('Saved %s: %s' % (tag, save(url, folder, 'flow-%02d.jpg' % int(n))))
            if not wall:
                print('No paywall screen was captured.')
        except OSError as exc:
            print('COULD NOT BE FETCHED (%s)' % exc)

    section('PROMO VIDEOS AND ADS')
    if aerr:
        print(aerr)
    elif not posts and not paid:
        print('NOT IN THE LIBRARY: none of its %d items is from this app. That is not proof it does not advertise.'
              % (len(ads['organic']) + len(ads['paid'])))
    for x in sorted(posts, key=lambda x: -x['plays'])[:6]:
        print('- %s | %s plays | %s%% likes | %s | account type %s%s | %s | %s | teardown %s/en/ads/reports/%s.md' % (
            x['plat'], format(x['plays'], ','), x['lr'], x['time'], x['label'],
            ' | VIEWS PROBABLY BOUGHT' if x['boost'] else '', one_line(x['title'], 120), x['url'], SITE, x['rid']))
        print('  ' + one_line(x['one'], 220))
    for x in sorted(paid, key=lambda x: -x['days'])[:4]:
        print('- Meta ad | ran %s days | %s | %s | teardown %s/en/ads/reports/%s.md' % (
            x['days'], one_line(x['title'], 120), x['url'], SITE, x['rid']))
        print('  ' + one_line(x['one'], 220))
    if shop:
        print('Store page teardown: %s/en/aso/reports/%s.md' % (SITE, app_id))
        print('  ' + one_line(shop['one'], 220))
    elif serr:
        print('Storefront library ' + serr)

    section('REVIEWS (newest first, %s store)' % country.upper())
    got, err = get('reviews')
    if err:
        print(err)
    elif not got[0]:
        print('No written reviews found. That is not the same as nobody complaining.')
    else:
        rows, failed = got
        stars = ' '.join('%d★ %d' % (s, sum(r['star'] == s for r in rows)) for s in (5, 4, 3, 2, 1))
        print('%d read, %s to %s: %s%s' % (len(rows), min(r['day'] for r in rows), max(r['day'] for r in rows), stars,
                                           ' (%d pages failed)' % failed if failed else ''))
        low = [r for r in rows if r['star'] <= 2]
        high = [r for r in rows if r['star'] >= 4 and len(r['text']) > 100]
        if low:
            print('Of the %d with 1-2 stars, %d use a word about paying, price, trial or billing (rough word match).'
                  % (len(low), sum(bool(PAYING.search(r['title'] + ' ' + r['text'])) for r in low)))
        for title, part, limit in (('1-2 stars, %d in total' % len(low), low, 40), ('4-5 stars with some detail, %d in total' % len(high), high, 15)):
            print('%s%s:' % (title, ', the newest %d shown' % limit if len(part) > limit else ''))
            for r in part[:limit]:
                print('- %d★ %s "%s" | %s' % (r['star'], r['day'], one_line(r['title'], 60), one_line(r['text'], 320)))
            if not part:
                print('- none')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        print('teardown.py: %s: %s' % (type(exc).__name__, exc), file=sys.stderr)
        sys.exit(2)
