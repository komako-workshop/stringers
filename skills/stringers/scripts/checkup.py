#!/usr/bin/env python3
"""A box of data for checking up on an existing mobile app against strong peers. It looks things up and decides nothing.

    python3 checkup.py self "https://apps.apple.com/us/app/id6831580003" --dir DIR
                                                                  # your app across storefronts (works even if brand-new / not in DB)
    python3 checkup.py waves "business learning" --dir DIR        # proven niches, searched by meaning
    python3 checkup.py wave ios_6670175056 --dir DIR              # one niche: its analysis and every player
    python3 checkup.py apps "startup trends" --dir DIR            # 2.6M+ apps by name or meaning [--recent-days N] [--rev-min N] [--scope all]
    python3 checkup.py app "Empirio" --dir DIR                    # one peer app in depth: figures, research, prices, flow, screenshots, 1-2★ reviews
    python3 checkup.py compare KEY KEY [KEY] --dir DIR            # two to four peer apps side by side
    python3 checkup.py aso "term1,term2" --country us,cn --dir DIR  # live App Store search demand and top holders by country
    python3 checkup.py storefronts "business" --dir DIR           # curated high-revenue App Store pages (1,000+ apps)
    python3 checkup.py storefront 6759285666 --dir DIR            # one storefront teardown + slides 1-3 into evidence/storefronts/<id>/
    python3 checkup.py flows "business" --dir DIR                 # 913+ real-device onboarding and paywall captures
    python3 checkup.py flow empirio --screens 1,2,12 --dir DIR    # one FLOW.md + selected screens into evidence/flows/<slug>/
    python3 checkup.py styles "editorial" --dir DIR               # 452 iOS UI styles
    python3 checkup.py style spine-still --dir DIR                # one style DESIGN.md + 4-screen strip into evidence/styles/<slug>.jpg
    python3 checkup.py pricing "business" --dir DIR               # 5,500+ app IAP pricing benchmarks (P25 / Median / P75)
    python3 checkup.py playbooks "onboarding" --dir DIR           # 54 empirical guides with real figures; then: playbook <slug>
    python3 checkup.py social reddit_search --arg query="…" --dir DIR  # live ads & posts, free key needed, 25 credits per DIR

DIR is one folder for the whole checkup: full answers in DIR/data/, pictures in DIR/evidence/, every call in DIR/trace.jsonl.
Revenue is a third-party estimate of store income; "≤" is a ceiling, not income. Standard library only.
Exit codes: 0 ok, 2 bad input or network, 3 a key is needed or the quota is used up.
"""
import argparse
import concurrent.futures
import glob
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))


def sibling(name):
    """A script next to this one as a module: their names have hyphens."""
    spec = importlib.util.spec_from_file_location(re.sub(r'\W', '_', name[:-3]), os.path.join(HERE, name))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def die(message, code=2):
    print('checkup.py: ' + message, file=sys.stderr)
    sys.exit(code)


ang = sibling('angle.py')
tool, kit, waves, birds = ang.tool, ang.kit, ang.waves, ang.birds
money, one_line, ask, FOUND = ang.money, ang.one_line, ang.ask, ang.FOUND
ang.die = tool.die = kit.die = waves.die = birds.die = die
tool.ROOM.update({
    'self': 18000, 'storefronts': 6500, 'storefront': 9000,
    'flows': 6500, 'flow': 10000, 'styles': 6500, 'style': 9000, 'pricing': 7500,
})

DEFAULT_COUNTRIES = ('us', 'gb', 'cn', 'jp', 'kr', 'de', 'fr', 'es', 'it', 'br')
COUNTRY_NAMES = {
    'us': 'US', 'gb': 'UK', 'ca': 'CA', 'au': 'AU', 'cn': 'CN', 'tw': 'TW', 'hk': 'HK',
    'jp': 'JP', 'kr': 'KR', 'de': 'DE', 'fr': 'FR', 'es': 'ES', 'it': 'IT', 'br': 'BR', 'mx': 'MX', 'in': 'IN',
}
CJK_RE = re.compile(r'[\u4e00-\u9fff]')
KANA_RE = re.compile(r'[\u3040-\u30ff]')
HANGUL_RE = re.compile(r'[\uac00-\ud7af]')


def script_of(text):
    """Rough script label of a store title so localization mismatches stand out immediately."""
    if not text:
        return ''
    if HANGUL_RE.search(text):
        return 'Korean'
    if KANA_RE.search(text):
        return 'Japanese'
    if CJK_RE.search(text):
        return 'Chinese'
    return 'Latin'


def concise_error(raw, code):
    """Turn a verbose bilingual CLI error into one clear line for logs and stderr."""
    text = (raw or '').strip()
    if code == 3 or '429' in text or 'quota' in text.lower() or '额度' in text:
        return 'Stringers API quota reached or key needed (HTTP 429). Get a free key in 30s: https://stringers.io/start.html#key (save to ~/.config/stringers/key)'
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    return lines[0] if lines else 'stringers.py failed (exit %d)' % code


def run_stringers(*args):
    """Run bundled stringers.py and record the call (and any error) in trace."""
    cmd = [sys.executable, os.path.join(HERE, 'stringers.py')] + list(args)
    done = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')
    err = concise_error(done.stderr or done.stdout, done.returncode) if done.returncode > 1 else ''
    entry = {'layer': 'stringers', 'call': 'stringers.py ' + ' '.join(args[:2]), 'what': ' '.join(args[2:4]), 'status': done.returncode}
    if err:
        entry['error'] = err
    kit.LOG.append(entry)
    if done.returncode == 3:
        FOUND['status'] = 'quota/key needed (429)'
        die(err, 3)
    if done.returncode > 1:
        FOUND['status'] = 'failed'
        die(err, done.returncode)
    return done.stdout.strip()


def try_db_app(key):
    """Best-effort Stringers DB lookup for `self`: never lets a 429/quota exit block live store inspection."""
    try:
        raw_db = kit.read_app(key)
        db_app = raw_db if (raw_db and (raw_db.get('figures') or '').strip()) else None
        db_flow = kit.read_flow([db_app]) if db_app else None
        return db_app, db_flow, ''
    except SystemExit as exc:
        if exc.code == 3:
            kit.LOG.append({'layer': 'stringers', 'call': 'get_app', 'what': key, 'status': 3, 'error': 'HTTP 429 / quota reached'})
            return None, None, 'Stringers DB lookup skipped (trial quota reached / key needed: https://stringers.io/start.html#key). Live store data below is unaffected.'
        raise


def parse_target(target):
    """Identify store ('ios'|'play'|None) and native id from URL, key, or raw Apple ID."""
    t = target.strip()
    m = re.search(r'apps\.apple\.com/(?:([a-z]{2})/)?app/(?:[^?#]*/)?id(\d{6,12})', t, re.I)
    if m:
        return 'ios', m.group(2), (m.group(1) or '').lower() or None
    m = re.search(r'play\.google\.com/store/apps/details\?[^#]*\bid=([A-Za-z0-9._]+)', t, re.I)
    if m:
        return 'play', m.group(1), None
    if re.fullmatch(r'ios_(\d{6,12})', t):
        return 'ios', t[4:], None
    if re.fullmatch(r'play_([A-Za-z0-9._]+)', t):
        return 'play', t[5:], None
    if re.fullmatch(r'\d{8,12}', t):
        return 'ios', t, None
    key = kit.given_key(t)
    if key:
        return ('ios', key[4:], None) if key.startswith('ios_') else ('play', key[5:], None)
    return None, None, None


def lookup_ios_country(app_id, country):
    """Fetch iTunes Lookup JSON for one storefront."""
    raw = kit.store('itunes.lookup', '%s, %s' % (app_id, country),
                    birds.LOOKUP + urllib.parse.urlencode({'id': app_id, 'country': country}))
    rows = (kit.as_json(raw).get('results') or []) if raw else []
    return country, rows[0] if rows else None


def parse_ios_page_shots(page):
    """Extract live iPhone screenshot URLs from apps.apple.com serialized-server-data JSON."""
    m = re.search(r'<script[^>]+id="serialized-server-data"[^>]*>(.*?)</script>', page or '', re.S)
    if not m:
        return []
    try:
        blob = json.loads(m.group(1))
    except (ValueError, TypeError):
        return []
    data = blob.get('data') if isinstance(blob, dict) else (blob if isinstance(blob, list) else [])
    if not isinstance(data, list) or not data:
        return []
    shelf = ((data[0].get('data') or {}).get('shelfMapping') or {}).get('product_media_phone_') or {}
    urls = []
    for item in shelf.get('items') or []:
        shot = item.get('screenshot') or {}
        tpl = shot.get('template') or ''
        if not tpl:
            continue
        w = str(shot.get('width') or 600)
        h = str(shot.get('height') or 1300)
        c = shot.get('crop') or 'bb'
        url = tpl.replace('{w}', w).replace('{h}', h).replace('{c}', c).replace('{f}', 'jpg')
        if url not in urls:
            urls.append(url)
    return urls


def read_ios_page_prices(app_id, country):
    """Scrape in-app purchase list, subtitle, and live iPhone screenshots from apps.apple.com HTML."""
    page = kit.store('apps.apple.com', '%s (%s)' % (app_id, country),
                     'https://apps.apple.com/%s/app/id%s' % (country, app_id)) or ''
    listed = kit.one(r'"title":"In-App Purchases"(.*?)"shouldAlwaysPresentExpanded"', page) or ''
    prices = [{'name': json.loads('"%s"' % n), 'price': json.loads('"%s"' % v)}
              for n, v in re.findall(r'"leadingText":"((?:[^"\\]|\\.)*)","trailingText":"((?:[^"\\]|\\.)*)"', listed)]
    sub = (kit.one(r'<p[^>]*class="[^"]*\bsubtitle\b[^"]*"[^>]*>(.*?)</p>', page)
           or kit.one(r'<h2[^>]*class="[^"]*product-header__subtitle[^"]*"[^>]*>(.*?)</h2>', page) or '')
    sub = ang.html.unescape(re.sub(r'<[^>]+>', '', sub)).strip()
    shots = parse_ios_page_shots(page)
    return prices, sub, shots


def cmd_self(a):
    """Inspect the user's own app across storefronts and Stringers DB (works even when brand-new or uncharted)."""
    store, native_id, hint_cc = parse_target(a.target)
    remark = ''
    if not store:
        key = None
        try:
            key, remark = ang.known_as(a.target)
        except SystemExit as exc:
            if exc.code != 3:
                raise
            kit.LOG.append({'layer': 'stringers', 'call': 'search_apps', 'what': a.target, 'status': 3, 'error': 'HTTP 429 / quota reached'})
        if key:
            store, native_id = ('ios', key[4:]) if key.startswith('ios_') else ('play', key[5:])
        else:
            # Fallback to iTunes Search API by name so even brand-new apps or quota-limited runs resolve cleanly
            raw = kit.store('itunes.search', a.target,
                            'https://itunes.apple.com/search?' + urllib.parse.urlencode({'term': a.target, 'entity': 'software', 'limit': 5, 'country': 'us'}))
            hits = (kit.as_json(raw).get('results') or []) if raw else []
            if not hits:
                FOUND.update(rows=0, status='no such app')
                return 'Could not find "%s" on the App Store or in Stringers. Pass the App Store / Google Play link or numeric App ID.' % a.target
            store, native_id = 'ios', str(hits[0]['trackId'])
            remark = 'Matched "%s" via iTunes Search: %s [ios_%s]' % (a.target, hits[0]['trackName'], native_id)

    key = ('ios_' if store == 'ios' else 'play_') + native_id
    countries = [x.strip().lower() for x in re.split(r'[,|，\s]+', a.countries) if x.strip()] or list(DEFAULT_COUNTRIES)
    if hint_cc and hint_cc not in countries:
        countries.insert(0, hint_cc)

    # Check Stringers DB (optional: tiny/new apps often aren't indexed yet, and quota exhaustion must not block store lookup)
    db_app, db_flow, db_note = try_db_app(key)

    out = []
    if remark:
        out.append(remark)

    self_meta = {'key': key, 'store': store, 'id': native_id, 'links': [], 'meta': []}

    if store == 'ios':
        with concurrent.futures.ThreadPoolExecutor(min(8, len(countries))) as ex:
            results = dict(ex.map(lambda cc: lookup_ios_country(native_id, cc), countries))
        live = [(cc, results[cc]) for cc in countries if results.get(cc)]
        if not live:
            FOUND.update(rows=0, status='not found on App Store')
            return 'App ID %s was not found in any checked App Store storefront (%s).' % (native_id, ', '.join(countries))

        primary_cc, primary = next(((cc, r) for cc, r in live if cc == (hint_cc or 'us')), live[0])
        cn_entry = next(((cc, r) for cc, r in live if cc == 'cn'), None)
        us_entry = next(((cc, r) for cc, r in live if cc == 'us'), None)

        # Fetch live store HTML for IAPs, subtitles, and live screenshots on primary (and CN if different)
        prices_main, sub_main, shots_main = read_ios_page_prices(native_id, primary_cc)
        prices_cn, sub_cn, shots_cn = read_ios_page_prices(native_id, 'cn') if cn_entry and primary_cc != 'cn' else ([], '', [])
        live_shots_by_cc = {}
        if shots_main:
            live_shots_by_cc[primary_cc] = shots_main
        if shots_cn:
            live_shots_by_cc['cn'] = shots_cn

        # Developer portfolio
        dev_id = primary.get('artistId')
        portfolio = []
        if dev_id:
            raw_dev = kit.store('itunes.lookup', 'apps of developer %s' % dev_id,
                                birds.LOOKUP + urllib.parse.urlencode({'id': dev_id, 'entity': 'software', 'limit': 50, 'country': primary_cc}))
            for r in (kit.as_json(raw_dev).get('results') or []):
                if r.get('kind') == 'software' and str(r.get('trackId')) != native_id:
                    portfolio.append({
                        'id': str(r['trackId']), 'name': r.get('trackName') or '',
                        'since': (r.get('releaseDate') or '')[:10],
                        'ratings': r.get('userRatingCount') or 0,
                        'stars': r.get('averageUserRating'),
                        'url': (r.get('trackViewUrl') or '').split('?')[0],
                    })

        # Save icon and screenshots into evidence/self/ (prefer live apps.apple.com HTML screenshots over stale iTunes Lookup URLs)
        jobs = []
        if primary.get('artworkUrl512'):
            jobs.append(([primary['artworkUrl512']], 'self', 'icon'))
        shots_for = lambda cc_code, rec: live_shots_by_cc.get(cc_code) or (rec.get('screenshotUrls') or [])
        primary_shots = shots_for(primary_cc, primary)
        saved_locales = set()
        for label, entry in ([('us', us_entry)] if us_entry else [(primary_cc, (primary_cc, primary))]) + ([('cn', cn_entry)] if cn_entry and (not us_entry or shots_for('cn', cn_entry[1]) != shots_for('us', us_entry[1])) else []):
            if not entry:
                continue
            cc_code, rec = entry
            saved_locales.add(cc_code)
            urls = shots_for(cc_code, rec)[:8]
            for idx, u in enumerate(urls, 1):
                jobs.append(([kit.sized(u, '600x1300'), u], 'self', '%s-%d' % (label, idx)))
        for cc_code, rec in live:
            if cc_code in saved_locales:
                continue
            urls = shots_for(cc_code, rec)
            if urls and urls != primary_shots:
                jobs.append(([kit.sized(urls[0], '600x1300'), urls[0]], 'self', '%s-1' % cc_code))
        saved = [p for p in kit.save_images(jobs) if p] if a.dir else []

        # Best-effort check for a matching Google Play twin via bundleId
        bundle_id = primary.get('bundleId') or ''
        play_twin = kit.read_play(bundle_id) if bundle_id else None

        # Pull recent reviews if there are any ratings
        total_ratings = sum((r.get('userRatingCount') or 0) for _, r in live)
        reviews = kit.read_reviews(native_id, primary_cc) if total_ratings > 0 else {'items': [], 'glad': [], 'read': 0}

        # Populate self.json for checkup-report.py
        self_meta.update({
            'name': (cn_entry[1]['trackName'] if cn_entry and a.lang == 'zh' else primary['trackName']),
            'name_en': primary['trackName'],
            'name_cn': cn_entry[1]['trackName'] if cn_entry else '',
            'subtitle': sub_cn if (cn_entry and a.lang == 'zh' and sub_cn) else sub_main,
            'icon': 'self/icon.jpg' if any(p.endswith('self/icon.jpg') or p.endswith('self/icon.png') for p in saved) else '',
            'developer': primary.get('artistName') or '',
            'bundle_id': primary.get('bundleId') or '',
            'version': primary.get('version') or '',
            'released': (primary.get('releaseDate') or '')[:10],
            'updated': (primary.get('currentVersionReleaseDate') or '')[:10],
            'price': primary.get('formattedPrice') or 'Free',
            'genres': primary.get('genres') or [],
            'languages': list(dict.fromkeys(primary.get('languageCodesISO2A') or [])),
            'seller_url': primary.get('sellerUrl') or '',
            'meta': [
                'iOS · v%s' % (primary.get('version') or '?'),
                primary.get('formattedPrice') or 'Free',
                '%s 首发' % (primary.get('releaseDate') or '')[:10] if a.lang == 'zh' else 'Launched %s' % (primary.get('releaseDate') or '')[:10],
                primary.get('primaryGenreName') or '',
            ],
            'links': [x for x in (
                {'label': 'App Store (US)', 'url': (us_entry[1].get('trackViewUrl') or '').split('?')[0]} if us_entry else None,
                {'label': 'App Store (CN)', 'url': (cn_entry[1].get('trackViewUrl') or '').split('?')[0]} if cn_entry else None,
                {'label': 'App Store (%s)' % primary_cc.upper(), 'url': (primary.get('trackViewUrl') or '').split('?')[0]} if not us_entry and not cn_entry else None,
                {'label': 'Website', 'url': primary.get('sellerUrl')} if primary.get('sellerUrl') else None,
                {'label': 'Stringers DB', 'url': db_app['page']} if db_app else None,
            ) if x and x['url']],
            'storefronts': [
                {
                    'country': cc,
                    'title': r.get('trackName') or '',
                    'script': script_of(r.get('trackName') or ''),
                    'price': r.get('formattedPrice') or '',
                    'ratings': r.get('userRatingCount') or 0,
                    'stars': round(r['averageUserRating'], 2) if r.get('averageUserRating') else 0,
                    'released': (r.get('releaseDate') or '')[:10],
                    'updated': (r.get('currentVersionReleaseDate') or '')[:10],
                    'shots': len(shots_for(cc, r)),
                }
                for cc, r in live
            ],
            'in_stringers_db': bool(db_app),
        })
        if a.dir:
            kit.write('data/self.json', json.dumps(self_meta, ensure_ascii=False, indent=2) + '\n')

        out += [
            '# %s [%s]' % (primary['trackName'], key),
            'Developer: %s · Bundle: %s · Version: %s (updated %s, launched %s)' % (
                primary.get('artistName') or '?', primary.get('bundleId') or '?',
                primary.get('version') or '?', (primary.get('currentVersionReleaseDate') or '')[:10],
                (primary.get('releaseDate') or '')[:10]),
            'Category: %s · Price: %s · Declared languages: %s · Website: %s' % (
                ' / '.join(primary.get('genres') or []), primary.get('formattedPrice') or '?',
                ', '.join(dict.fromkeys(primary.get('languageCodesISO2A') or [])) or '?',
                primary.get('sellerUrl') or 'none'),
        ]
        if sub_main or sub_cn:
            out.append('Subtitles: ' + ' · '.join(x for x in ('US/main: ' + sub_main if sub_main else '', 'CN: ' + sub_cn if sub_cn else '') if x))
        if prices_main or prices_cn:
            tiers = {}
            for p in prices_main or prices_cn:
                tiers.setdefault(p['name'], []).append(p['price'])
            out.append('In-app purchases on store page: ' + '; '.join('%s %s' % (k, ' / '.join(dict.fromkeys(v))) for k, v in tiers.items()))
        else:
            out.append('In-app purchases on store page: none listed')

        # Storefront localization matrix (including description & screenshot divergence vs primary)
        primary_desc_norm = re.sub(r'\s+', ' ', (primary.get('description') or '').strip())[:160]
        out += ['', '## Global Storefront Matrix (%d of %d checked countries live)' % (len(live), len(countries))]
        out.append('| Country | Live Title | Script | Desc vs %s | Shots vs %s | Ratings | Stars | Price |' % (primary_cc.upper(), primary_cc.upper()))
        out.append('|---|---|---|---|---|---:|---:|---|')
        for cc in countries:
            r = results.get(cc)
            if not r:
                out.append('| %s | (not available) | — | — | — | — | — | — |' % cc.upper())
            else:
                title = (r.get('trackName') or '').replace('|', '/')
                desc_norm = re.sub(r'\s+', ' ', (r.get('description') or '').strip())[:160]
                desc_cmp = 'primary' if cc == primary_cc else ('same' if desc_norm == primary_desc_norm else 'diff (%s)' % script_of(desc_norm[:60]))
                shots_cc = shots_for(cc, r)
                shots_cmp = '%d (primary)' % len(shots_cc) if cc == primary_cc else ('same (%d)' % len(shots_cc) if shots_cc == primary_shots else 'diff (%d)' % len(shots_cc))
                out.append('| %s | %s | %s | %s | %s | %s | %s | %s |' % (
                    cc.upper(), title, script_of(title), desc_cmp, shots_cmp,
                    format(r.get('userRatingCount') or 0, ','),
                    '%.2f★' % r['averageUserRating'] if r.get('averageUserRating') else '—',
                    r.get('formattedPrice') or '?'))
        if play_twin:
            out += ['', '## Matching Google Play Twin [play_%s]' % bundle_id,
                    'Installs: %s · IAP range: %s · URL: %s' % (play_twin.get('installs') or '?', play_twin.get('iap_range') or 'none shown', birds.PLAY + bundle_id)]

        # Stringers DB status
        if db_app:
            out += ['', '## Stringers DB Record (%s)' % db_app['page'], db_app['figures'].strip()]
            if db_app.get('niche') and not db_app['niche'].startswith('不在我们归出'):
                out.append('Niche: ' + one_line(db_app['niche'], 500))
            if db_flow:
                out += ['', '## Real-device flow on record (%d screens): %s' % (db_flow['total'], db_flow['url']),
                        'Prices on screen: ' + (db_flow['pricing'] or '?')]
        else:
            out += ['', '## Stringers DB Record',
                    db_note or 'Not indexed in Stringers 2.6M+ charted DB yet (common for newly launched or low-volume apps). Use live store metadata above plus peer benchmarks from Stringers libraries.']

        # Descriptions (US + CN)
        for label, entry in ([('US/Primary (%s)' % primary_cc.upper(), primary)] + ([('CN', cn_entry[1])] if cn_entry and primary_cc != 'cn' else [])):
            desc = (entry.get('description') or '').strip()
            if desc:
                if a.dir:
                    kit.write('data/self-desc-%s.txt' % ('cn' if label == 'CN' else primary_cc), desc + '\n')
                out += ['', '## Store Description — %s (%d chars)' % (label, len(desc)), desc[:1400] + ('…' if len(desc) > 1400 else '')]

        # Developer portfolio
        if portfolio:
            out += ['', '## Same Developer Portfolio (%d other apps)' % len(portfolio)]
            for p in sorted(portfolio, key=lambda x: -x['ratings'])[:8]:
                out.append('- %s [ios_%s] · since %s · %s ratings%s · %s' % (
                    p['name'], p['id'], p['since'], format(p['ratings'], ','),
                    ' (%.2f★)' % p['stars'] if p['stars'] else '', p['url']))

        # Reviews
        if reviews['items']:
            out += ['', '## Recent 1-2★ App Store Reviews (%d found out of %d read)' % (len(reviews['items']), reviews['read'])]
            for r in reviews['items'][:20]:
                out.append('- %d★ %s: %s' % (r['stars'], r['date'], one_line((r['title'] + ' ' + r['text']).strip(), 350)))
        elif total_ratings == 0:
            out += ['', '## Reviews', '0 ratings across all checked storefronts (no user reviews yet).']
        elif reviews['read'] == 0:
            out += ['', '## Reviews', 'App has %s ratings across checked storefronts, but the public App Store RSS review feed returned no entries (often HTTP 403 or temporary throttle), which does not mean zero reviews.' % format(total_ratings, ',')]
        else:
            out += ['', '## Reviews', '0 low-star (1-2★) reviews found among %d recent reviews read.' % reviews['read']]

        # Saved pictures
        if saved:
            out += ['', '## Saved Evidence Pictures (in evidence/)',
                    ', '.join(p.split('/', 1)[1] if p.startswith('evidence/') else p for p in saved)]
        FOUND['rows'] = len(live)

    else:
        # Google Play
        play = kit.read_play(native_id)
        if not play:
            FOUND.update(rows=0, status='not found on Google Play')
            return 'Google Play app %s could not be read.' % native_id
        jobs = ([([play['icon']], 'self', 'icon')] if play.get('icon') else []) + [
            ([kit.sized(u, '600x1300'), u], 'self', 'play-%d' % i) for i, u in enumerate((play.get('shots') or [])[:6], 1)
        ]
        saved = [p for p in kit.save_images(jobs) if p] if a.dir else []
        self_meta.update({
            'name': (db_app or {}).get('name') or native_id,
            'icon': 'self/icon.jpg' if any('self/icon' in p for p in saved) else '',
            'meta': ['Android', play.get('installs') or '?', play.get('iap_range') or 'Free / no IAP shown'],
            'links': [{'label': 'Google Play', 'url': birds.PLAY + native_id}],
            'in_stringers_db': bool(db_app),
        })
        if a.dir:
            kit.write('data/self.json', json.dumps(self_meta, ensure_ascii=False, indent=2) + '\n')
        out += [
            '# %s [%s]' % (self_meta['name'], key),
            'Google Play · Installs: %s · IAP range: %s' % (play.get('installs') or '?', play.get('iap_range') or 'none shown'),
        ]
        if db_app:
            out += ['', '## Stringers DB Record (%s)' % db_app['page'], db_app['figures'].strip()]
        else:
            out += ['', '## Stringers DB Record', 'Not indexed in Stringers 2.6M+ charted DB yet.']
        if play.get('reviews'):
            out += ['', '## Sample 1-2★ Reviews'] + ['- %d★: %s' % (r['stars'], one_line(r['text'], 350)) for r in play['reviews'][:15]]
        if saved:
            out += ['', '## Saved Evidence Pictures (in evidence/)',
                    ', '.join(p.split('/', 1)[1] if p.startswith('evidence/') else p for p in saved)]
        FOUND['rows'] = 1

    return '\n'.join(out)


def cmd_storefronts(a):
    """Search Stringers' 1,000+ curated high-revenue App Store pages."""
    args = ['aso', 'search', a.query, '--limit', str(a.limit), '--lang', a.lang]
    if a.cat:
        args += ['--cat', a.cat]
    text = run_stringers(*args)
    FOUND['rows'] = len(re.findall(r'(?m)^\d+\.\s+\d+', text))
    return text.replace('Next: aso get <id> (teardown) · aso images <id> (slides 1-3)',
                        'Next: checkup.py storefront <id> --dir DIR (reads teardown and saves slides 1-3 into evidence/storefronts/<id>/)')


def cmd_storefront(a):
    """Read one curated storefront teardown and download its slides 1-3 into evidence/storefronts/<id>/."""
    app_id = re.sub(r'^(?:ios_|id)', '', a.app_id.strip())
    teardown = run_stringers('aso', 'get', app_id, '--lang', a.lang)
    saved = []
    if a.dir:
        dest = os.path.join(kit.OUT, 'evidence', 'storefronts', app_id)
        os.makedirs(dest, exist_ok=True)
        run_stringers('aso', 'images', app_id, '-o', dest)
        saved = sorted(os.path.relpath(p, os.path.join(kit.OUT, 'evidence'))
                       for p in glob.glob(os.path.join(dest, '*')) if os.path.isfile(p))
    FOUND['rows'] = 1
    tail = '\n\n## Saved Storefront Slides (in evidence/)\n' + ', '.join(saved) if saved else ''
    return teardown + tail


def cmd_flows(a):
    """Search Stringers' 913+ real-device onboarding and paywall captures."""
    args = ['flows', 'search', a.query, '--limit', str(a.limit)]
    if a.has_pricing:
        args.append('--has-pricing')
    text = run_stringers(*args)
    FOUND['rows'] = len(re.findall(r'(?m)^\d+\.\s+', text))
    return text


def cmd_flow(a):
    """Read one FLOW.md and optionally save screens into evidence/flows/<slug>/."""
    text = run_stringers('flows', 'get', a.slug)
    saved = []
    if a.dir and a.screens:
        dest = os.path.join(kit.OUT, 'evidence', 'flows', a.slug)
        os.makedirs(dest, exist_ok=True)
        nums = [x.strip() for x in re.split(r'[,，\s]+', a.screens) if x.strip()]
        for n in nums[:8]:
            nn = n.zfill(2) if n.isdigit() else n
            out_path = os.path.join(dest, '%s.jpg' % nn)
            run_stringers('flows', 'img', a.slug, nn, '-o', out_path)
            if os.path.isfile(out_path):
                saved.append('flows/%s/%s.jpg' % (a.slug, nn))
    FOUND['rows'] = 1
    tail = '\n\n## Saved Flow Screens (in evidence/)\n' + ', '.join(saved) if saved else ''
    return text + tail


def cmd_styles(a):
    """Search Stringers' 452 iOS UI styles."""
    args = ['styles', 'search', a.query, '--limit', str(a.limit)]
    if a.skeleton:
        args += ['--skeleton', a.skeleton]
    text = run_stringers(*args)
    FOUND['rows'] = len(re.findall(r'(?m)^\d+\.\s+', text))
    return text


def cmd_style(a):
    """Read one style DESIGN.md and save its 4-screen reference strip (or individual screens) into evidence/styles/."""
    text = run_stringers('styles', 'get', a.slug)
    saved = []
    if a.dir:
        dest_dir = os.path.join(kit.OUT, 'evidence', 'styles')
        os.makedirs(dest_dir, exist_ok=True)
        out_path = os.path.join(dest_dir, '%s.jpg' % a.slug)
        run_stringers('styles', 'ref', a.slug, '-o', out_path)
        ev_root = os.path.join(kit.OUT, 'evidence')
        if os.path.isfile(out_path):
            saved.append(os.path.relpath(out_path, ev_root))
        elif os.path.isdir(out_path):
            for p in sorted(glob.glob(os.path.join(out_path, '*'))):
                if os.path.isfile(p):
                    saved.append(os.path.relpath(p, ev_root))
        if not saved:
            for p in sorted(glob.glob(os.path.join(dest_dir, '%s*' % a.slug))):
                if os.path.isfile(p):
                    saved.append(os.path.relpath(p, ev_root))
                elif os.path.isdir(p):
                    for q in sorted(glob.glob(os.path.join(p, '*'))):
                        if os.path.isfile(q):
                            saved.append(os.path.relpath(q, ev_root))
    FOUND['rows'] = 1
    tail = ('\n\n## Saved Style Reference Images (in evidence/)\n' + ', '.join(saved)) if saved else ''
    return text + tail


def cmd_pricing(a):
    """Search 5,500+ app IAP pricing benchmarks."""
    args = ['pricing', 'search', a.query, '--limit', str(a.limit)]
    text = run_stringers(*args)
    FOUND['rows'] = len(re.findall(r'(?m)^\d+\.\s+', text))
    return text


def self_rank_lines(terms, countries, folder):
    """Check where the user's own iOS app (from data/self.json) ranks in Apple's public iTunes Search top-100."""
    if not folder:
        return []
    self_path = os.path.join(folder, 'data', 'self.json')
    if not os.path.isfile(self_path):
        return []
    try:
        with open(self_path, encoding='utf-8') as f:
            meta = json.load(f)
    except (OSError, ValueError):
        return []
    if meta.get('store') != 'ios' or not meta.get('id'):
        return []
    aid = str(meta['id'])
    lines = ['', '## Your App Rank in Apple Search API (top 100, API-side reference)']
    first = True
    for cc in countries:
        for term in terms:
            if not first:
                time.sleep(0.35)
            first = False
            url = 'https://itunes.apple.com/search?' + urllib.parse.urlencode({'term': term, 'country': cc, 'entity': 'software', 'limit': 100})
            raw = kit.store('itunes.search', 'rank %s (%s)' % (term, cc), url)
            if raw is None:
                time.sleep(1.5)
                raw = kit.store('itunes.search', 'rank %s (%s) retry' % (term, cc), url)
            if raw is None:
                lines.append('- %s / "%s": lookup failed (Apple Search API rate-limited or blocked — does not mean unranked)' % (cc.upper(), term))
                continue
            hits = kit.as_json(raw).get('results') or []
            pos = next((i for i, r in enumerate(hits, 1) if str(r.get('trackId')) == aid), None)
            lines.append('- %s / "%s": %s (of %d results)' % (cc.upper(), term, '#%d' % pos if pos else 'not in top %d' % len(hits), len(hits)))
    return lines


def cmd_aso_resilient(a):
    """Run Stringers ASO lookup (plus user's own live Apple Search rank), falling back cleanly on 429."""
    countries = [x.strip().lower() for x in re.split(r'[,|，]', a.country) if x.strip()] or ['us']
    terms = [x.strip() for x in re.split(r'[,，]', a.terms) if x.strip()]
    try:
        text = ang.cmd_aso(a)
        extra = self_rank_lines(terms, countries, a.dir)
        return text + ('\n' + '\n'.join(extra) if extra else '')
    except SystemExit as exc:
        if exc.code != 3:
            raise
    kit.LOG.append({'layer': 'stringers', 'call': 'check_aso_keywords', 'what': a.terms, 'status': 3, 'error': 'HTTP 429 / quota reached'})
    out = ['Note: Stringers Apple Ads popularity unavailable (trial quota reached / key needed: https://stringers.io/start.html#key). Falling back to Apple public iTunes Search top-10 (positions are API-side reference only).']
    rows = 0
    for cc in countries:
        for term in terms:
            raw = kit.store('itunes.search', '%s (%s)' % (term, cc),
                            'https://itunes.apple.com/search?' + urllib.parse.urlencode({'term': term, 'country': cc, 'entity': 'software', 'limit': 10}))
            if raw is None:
                out += ['', '## "%s" (%s App Store — Apple Search API lookup failed; rate-limited or blocked)' % (term, cc.upper())]
                continue
            hits = kit.as_json(raw).get('results') or []
            out += ['', '## "%s" (%s App Store — Apple Search API top %d)' % (term, cc.upper(), len(hits))]
            for i, r in enumerate(hits, 1):
                out.append('%d. %s [ios_%s] · %s★ (%s) · %s' % (
                    i, r.get('trackName') or '?', r.get('trackId'),
                    '%.2f' % r['averageUserRating'] if r.get('averageUserRating') else '—',
                    format(r.get('userRatingCount') or 0, ','),
                    r.get('formattedPrice') or '?'))
            rows += len(hits)
    out += self_rank_lines(terms, countries, a.dir)
    FOUND['rows'], a.arg = rows, countries
    return '\n'.join(out)


def cmd_playbooks(a):
    return tool.cmd_playbooks(a).replace('validate.py', 'checkup.py')


def parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, epilog=tool.key_state())
    sub = p.add_subparsers(dest='cmd', required=True)

    def add(name, run, what, *args):
        s = sub.add_parser(name, help=what)
        for flags, more in args:
            s.add_argument(*flags, **more)
        s.add_argument('--dir', help='folder of this checkup: answers, pictures and trace.jsonl are kept there')
        s.add_argument('--by', help='who is asking, when several agents share the folder')
        s.set_defaults(run=run)

    limit = lambda n: (('--limit',), {'type': int, 'default': n, 'help': 'rows (default %d)' % n})
    lang = (('--lang',), {'choices': ('zh', 'en'), 'default': 'zh'})

    add('self', cmd_self, 'inspect your own app across storefronts and Stringers DB',
        (('target',), {'help': 'App Store / Google Play URL, ios_<id>, play_<pkg>, numeric App ID, or app name'}),
        (('--countries',), {'default': ','.join(DEFAULT_COUNTRIES), 'help': 'comma-separated storefronts (default: us,gb,cn,jp,kr,de,fr,es,it,br)'}),
        lang)
    add('waves', tool.cmd_waves, 'search proven niches', (('query',), {}), limit(8))
    add('wave', ang.cmd_wave, 'one niche, every player', (('key',), {'help': 'key of a niche or any app'}), lang)
    add('apps', ang.cmd_apps, 'search 2.6M+ apps',
        (('query',), {'help': 'a name, or what it does, in any language; a|b with --scope all'}),
        (('--recent-days',), {'type': int, 'metavar': 'N', 'help': 'released in the last N days'}),
        (('--rev-min',), {'type': float, 'metavar': 'USD', 'help': 'estimated revenue a month at least'}),
        (('--scope',), {'choices': ('default', 'all'), 'default': 'default'}), limit(30))
    add('app', ang.cmd_app, 'one peer app in depth', (('key',), {'help': 'key, store link or name'}))
    add('compare', ang.cmd_compare, 'two to four peer apps side by side', (('keys',), {'nargs': '+', 'help': 'keys, store links or names'}))
    add('aso', cmd_aso_resilient, 'App Store search demand and top holders', (('terms',), {'help': 'comma separated'}), (('--country',), {'default': 'us', 'help': 'storefront, or several: us,cn,jp'}))
    add('storefronts', cmd_storefronts, 'search 1,000+ curated high-revenue App Store pages', (('query',), {}), (('--cat',), {}), limit(6), lang)
    add('storefront', cmd_storefront, 'read one curated storefront teardown and save slides 1-3', (('app_id',), {'help': 'App Store numeric id'}), lang)
    add('flows', cmd_flows, 'search 913+ real-device onboarding and paywall captures', (('query',), {}), (('--has-pricing',), {'action': 'store_true'}), limit(6))
    add('flow', cmd_flow, 'read one FLOW.md and optionally save screens', (('slug',), {}), (('--screens',), {'help': 'comma-separated screen numbers to save, e.g. 1,2,12'}))
    add('styles', cmd_styles, 'search 452 iOS UI styles', (('query',), {}), (('--skeleton',), {}), limit(6))
    add('style', cmd_style, 'read one style DESIGN.md and save its 4-screen strip', (('slug',), {}), lang)
    add('pricing', cmd_pricing, 'search 5,500+ app IAP pricing benchmarks', (('query',), {}), limit(8))
    add('playbooks', cmd_playbooks, 'search 54 empirical playbooks', (('query',), {}), lang)
    add('playbook', tool.cmd_playbook, 'read one playbook', (('slug',), {}), (('--section',), {}), lang)
    add('social', tool.cmd_social, 'one live lookup of ads or posts (free key, 1 credit)',
        (('action',), {'help': 'meta_ads_search, tiktok_search, youtube_search, reddit_search, reddit_comments …'}),
        (('--arg',), {'action': 'append', 'default': [], 'metavar': 'NAME=VALUE'}))
    return p


if __name__ == '__main__':
    tool.parser = parser
    tool.main()
