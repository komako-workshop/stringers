#!/usr/bin/env python3
"""One command for every Stringers library and the live app-market API. One file, Python 3 standard library only.

    stringers.py auth status                              is a key set up, and which live door is in use (never prints the key)
    stringers.py aso search "sleep" --limit 5             1,000 App Store pages: search | categories | get | images | keywords
    stringers.py flows search "fitness" --max-backlash 25 real-device onboarding & paywalls: search | get | img
    stringers.py styles search "list schedule" --tier S   452 iOS UI styles (DESIGN.md + 4-screen strips): search | get | ref | sheet
    stringers.py pricing search "fitness"                 5,500+ apps real IAP pricing benchmarks: search | categories
    stringers.py brands search "linear"                   brand DESIGN.md files: search | get | ref
    stringers.py playbooks grep "paywall pricing"         how-to guides with real figures: list | grep | read
    stringers.py motion search "confetti"                 60fps SwiftUI / Expo motions: search | get
    stringers.py ads search "sleep" --platform tiktok     promo-video teardowns: search | get (live)
    stringers.py skills search "landing page"             tested open-source design Skills: search | get | excluded | board
    stringers.py market search "sleep sounds"             live data on ~520k apps: search | app | waves | feed | plays | sql | call ...

Libraries are free static files: indexes are cached for 24 h in /tmp/stringers-cache (STRINGERS_CACHE_DIR overrides,
--refresh re-downloads) and searched locally. Live commands (`ads`, `market`, `aso keywords`) use the key in
STRINGERS_API_KEY or ~/.config/stringers/key when there is one, and the zero-login trial otherwise.
Exit codes: 0 ok, 1 nothing found, 2 bad input or network, 3 a key is needed or the quota is used up.
"""
import argparse
import base64
import difflib
import glob
import html as html_mod
import io
import json
import math
import os
import re
import shutil
import ssl
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = (os.environ.get('STRINGERS_BASE_URL') or 'https://stringers.io').rstrip('/')
USER_AGENT = 'stringers-skill/1.0'            # Cloudflare answers the default Python-urllib agent with error 1010
TTL = 24 * 3600
KEY_ENV = ('STRINGERS_API_KEY', 'STRINGER_KEY')
KEY_FILES = ('~/.config/stringers/key', '~/.config/stringer/key')
KEY_URL = {'zh': 'https://stringers.io/start.html#key', 'en': 'https://stringers.io/en/start.html#key'}
CJK = r'\u3400-\u9fff'


class Failure(Exception):
    """Something the user should read; `code` becomes the exit code."""

    def __init__(self, message, code=2):
        super().__init__(message)
        self.code = code


class HTTPFailure(Exception):
    def __init__(self, status, body=''):
        super().__init__('HTTP %s' % status)
        self.status, self.body = status, body


# ---------------------------------------------------------------- key + output

def find_key():
    """(key, where it came from). Accepts a bare key or a whole https://stringers.io/mcp/<key> address."""
    sources = [('env ' + name, os.environ.get(name, '')) for name in KEY_ENV]
    for path in KEY_FILES:
        try:
            with open(os.path.expanduser(path), encoding='utf-8', errors='replace') as f:
                sources.append((path, f.read()))
        except OSError:
            pass
    for where, raw in sources:
        raw = raw.strip().strip('\'"')
        if not raw:
            continue
        found = re.search(r'/mcp/([^/\s?#\'"]+)', raw) or re.search(r'\b(wt_[\w-]+)', raw)
        key = found.group(1) if found else raw
        if not re.fullmatch(r'[\x21-\x7e]+', key):     # would end up inside a header error message
            raise Failure('The key in %s is malformed (spaces or line breaks). Save it again: %s' % (where, KEY_URL['en']), 3)
        return key, where
    return '', ''


def redact(text):
    secrets = {v.strip() for v in (os.environ.get(n, '') for n in KEY_ENV) if v.strip()}
    try:
        secrets.add(find_key()[0])
    except Failure:
        pass
    for secret in sorted(filter(None, secrets), key=len, reverse=True):
        text = text.replace(secret, '[key hidden]')
    return re.sub(r'\bwt_[\w-]{8,}', '[key hidden]', text)


def say(text=''):
    print(redact(str(text)))


def key_help():
    return ('免费领 key(约 30 秒):%s\nGet a free key (about 30 seconds): %s\n'
            '存到本机 ~/.config/stringers/key 并 chmod 600(或 export STRINGERS_API_KEY),不要把 key 贴进聊天。\n'
            'Save it in your own terminal to ~/.config/stringers/key (chmod 600) or export STRINGERS_API_KEY; '
            'never paste it into the chat.' % (KEY_URL['zh'], KEY_URL['en']))


# ---------------------------------------------------------------- HTTP

def http(url, payload=None, key='', timeout=30):
    """GET (or POST `payload` as JSON) and return the body as bytes; HTTPFailure on an error status."""
    data = json.dumps(payload, ensure_ascii=False).encode('utf-8') if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={'User-Agent': USER_AGENT})
    if data is not None:
        req.add_header('Content-Type', 'application/json')
    if key:
        req.add_unredirected_header('Authorization', 'Bearer ' + key)     # a redirect must not carry the key along
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except urllib.error.HTTPError as exc:
        raise HTTPFailure(exc.code, exc.read().decode('utf-8', 'replace'))
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, ssl.SSLError) and shutil.which('curl'):
            return http_curl(url, data, key, timeout)
        raise Failure('Cannot reach %s (%s).' % (url, exc.reason))
    except OSError as exc:                                                 # timeout or reset while reading
        raise Failure('Cannot reach %s (%s).' % (url, exc))


def http_curl(url, data, key, timeout):
    """For Python builds without CA certificates (python.org installers on macOS). The key goes in on stdin, not argv."""
    def quoted(value):
        return '"%s"' % value.replace('\\', '\\\\').replace('"', '\\"')
    config = ['url = ' + quoted(url), 'user-agent = ' + quoted(USER_AGENT), 'write-out = "\\n%{http_code}"']
    if data is not None:
        config += ['header = "Content-Type: application/json"', 'data-raw = ' + quoted(data.decode('utf-8'))]
    if key:
        config.append('header = ' + quoted('Authorization: Bearer ' + key))
    done = subprocess.run(['curl', '-sSL', '--max-time', str(timeout), '-K', '-'],
                          input='\n'.join(config).encode('utf-8'), capture_output=True)
    if done.returncode:
        raise Failure('Cannot reach %s (%s).' % (url, done.stderr.decode('utf-8', 'replace').strip()))
    body, _, status = done.stdout.rpartition(b'\n')
    if int(status) >= 400:
        raise HTTPFailure(int(status), body.decode('utf-8', 'replace'))
    return body


def cache_dir():
    path = os.environ.get('STRINGERS_CACHE_DIR')
    if path:
        os.makedirs(path, exist_ok=True)
        return path
    path = os.path.join('/tmp' if os.path.isdir('/tmp') else tempfile.gettempdir(), 'stringers-cache')
    if hasattr(os, 'getuid'):
        try:
            os.mkdir(path, 0o700)
        except OSError:
            pass
        if os.path.islink(path) or not os.path.isdir(path) or os.stat(path).st_uid != os.getuid():
            path += '-%d' % os.getuid()        # another account on this machine owns the shared name
    os.makedirs(path, mode=0o700, exist_ok=True)
    return path


def write_file(path, data):
    """Write through a temp file, so a failed download never leaves half a file or clobbers a good one."""
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, suffix='.tmp')
    with os.fdopen(fd, 'wb') as f:
        f.write(data)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def fetch(path, refresh=False):
    """A static file under BASE as bytes: fresh cache, else download, else (offline) the stale cached copy."""
    local = os.path.join(cache_dir(), re.sub(r'[^\w.-]+', '_', path.strip('/')))
    age = time.time() - os.path.getmtime(local) if os.path.isfile(local) else None
    if age is None or age >= TTL or refresh:
        try:
            data = http(BASE + path)
            write_file(local, data)
            return data
        except (Failure, HTTPFailure) as exc:
            if isinstance(exc, HTTPFailure) and (exc.status == 404 or age is None):
                raise
            if age is None:
                raise
            print('stringers.py: %s Using the copy cached %.0f h ago.' % (exc, age / 3600), file=sys.stderr)
    with open(local, 'rb') as f:
        return f.read()


def fetch_text(path, refresh=False):
    return fetch(path, refresh).decode('utf-8', 'replace')


def live(tool, args):
    """One call to a live tool: the key's door when there is a key, the zero-login trial otherwise."""
    key, _where = find_key()
    url = BASE + ('/mcp/call' if key else '/mcp/trial/call')
    try:
        return http(url, {'tool': tool, 'args': args}, key, timeout=90).decode('utf-8', 'replace')
    except HTTPFailure as exc:
        server = ' '.join(redact(exc.body).split())[:600]
        if exc.status in (401, 403):
            head = ('当前 key 无效或无权限。 / The saved key was refused.' if key else
                    '「%s」需要免费 key。 / "%s" needs a free key.' % (tool, tool))
        elif exc.status == 429 and re.search(r'too many calls|per[- ]minute|每分钟', server, re.I):
            raise Failure('调用太快,等一分钟再试一次。 / Too many calls this minute: wait a minute, then retry once.\n' + server, 3)
        elif exc.status == 429:
            head = ('今天的额度用完了。 / Today\'s quota for this key is used up.' if key else
                    '今天的免登录试用额度用完了。 / Today\'s zero-login trial quota is used up.')
        else:
            raise Failure('%s: HTTP %s %s' % (tool, exc.status, server))
        raise Failure('%s (HTTP %s)\n%s%s' % (head, exc.status, key_help(), '\n[server] ' + server if server else ''), 3)


# ---------------------------------------------------------------- local search (shared by every library)

def split_terms(query):
    """Whitespace and top-level `|` separate terms; `(a|b)` and `[a|b]` stay intact."""
    terms, buf, depth = [], '', 0
    for ch in query:
        depth += (ch in '([') - (ch in ')]' and depth > 0)
        if depth == 0 and (ch == '|' or ch.isspace()):
            terms.append(buf)
            buf = ''
        else:
            buf += ch
    return list(dict.fromkeys(t.lower() for t in terms + [buf] if t))


def compile_term(term):
    if re.fullmatch(r'[A-Za-z0-9]+', term):
        # a plain word matches from its start ("ads" is not in "downloads"), and a plural finds the singular
        stem = term[:-1] + 's?' if len(term) > 3 and term[-1] in 'sS' else term
        return re.compile(r'(?<![A-Za-z0-9])' + stem, re.I)
    try:
        return re.compile(term, re.I)
    except re.error:
        return re.compile(re.escape(term), re.I)


def rank(rows, query, fields, repeat=0.0, boost=None):
    """Rows matching any term, best first; equal scores keep the index order (revenue, tier, ...).

    `fields` = [(weight, row -> text)]. Rare terms count more; `repeat` adds a little for every further mention;
    `boost` (row -> factor) favours some rows among close matches.
    An unbroken Chinese phrase that matches nothing whole is cut into the longest pieces the index knows.
    """
    if not (query or '').strip():
        return list(rows)
    texts = [[(weight, get(row) or '') for weight, get in fields] for row in rows]
    scores = [0.0] * len(rows)
    queue = [(term, 1.0) for term in split_terms(query)]
    while queue:
        term, share = queue.pop(0)
        rx = compile_term(term)
        weights = []
        for row in texts:
            weight = sum(w for w, text in row if rx.search(text))
            if weight and repeat:
                weight += repeat * min(5, sum(len(rx.findall(text)) for _w, text in row))
            weights.append(weight if share == 1.0 else min(weight, 1.0))
        hits = sum(1 for w in weights if w)
        if hits:
            idf = math.log(1 + len(rows) / hits)
            scores = [s + share * idf * w for s, w in zip(scores, weights)]
        elif share == 1.0 and re.search('[%s]{3,}' % CJK, term):
            queue += [(piece, 0.4) for piece in cjk_pieces(term, texts)]
    if boost:
        scores = [s and s * boost(row) for s, row in zip(scores, rows)]
    order = sorted((i for i, s in enumerate(scores) if s > 0), key=lambda i: (-scores[i], i))
    return [rows[i] for i in order]


def cjk_pieces(term, texts):
    corpus = '\n'.join(text for row in texts for _w, text in row)
    pieces = []
    for run in re.findall('[%s]+' % CJK, term):
        i = 0
        while i < len(run) - 1:
            size = next((n for n in range(min(6, len(run) - i), 1, -1) if run[i:i + n] in corpus), 0)
            if size:
                pieces.append(run[i:i + size])
            i += size or 1
    return pieces


def read_tsv(text, required='slug'):
    lines = [line.rstrip('\r') for line in text.split('\n') if line.strip()]
    header = lines[0].lstrip('\ufeff').split('\t') if lines else []
    if required and required not in header:
        raise Failure('Unexpected index format (no %s column). Retry with --refresh.' % required)
    rows = []
    for line in lines[1:]:
        row = dict.fromkeys(header, '')
        row.update(zip(header, line.split('\t')))
        rows.append(row)
    return rows


def by_category(rows, wanted, *labels):
    """Rows whose category (any of `labels`) contains `wanted`; an unknown category lists the real ones."""
    if not wanted:
        return rows
    needle = wanted.lower()
    for probe in (needle, needle.rstrip('s')):         # "verticals" still finds "Vertical Niches"
        hits = [r for r in rows if probe and any(probe in (r.get(label) or '').lower() for label in labels)]
        if hits:
            return hits
    known = sorted({' / '.join(filter(None, (r.get(label) for label in labels))) for r in rows})
    raise Failure('No category matches "%s". Categories: %s' % (wanted, '; '.join(known)))


def cut(text, size):
    text = ' '.join(str(text or '').split())
    return text if len(text) <= size else text[:size - 1] + '…'


def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def money(value):
    return '$%s/mo est.' % format(int(number(value) or 0), ',') if number(value) else 'revenue unknown'


def show(hits, total, args, noun, line):
    """Header + at most --limit compact entries. Returns the exit code."""
    query = getattr(args, 'query', '') or ''
    if not hits:
        say('No %s matches%s. Try fewer or broader words%s.' % (
            noun, ' "%s"' % query if query else '', ', in Chinese or English' if noun != 'flow' else ' (this index is in English)'))
        return 1
    shown = hits[:args.limit]
    say('%d of %d %ss%s, showing %d:' % (len(hits), total, noun, ' match "%s"' % query if query else '', len(shown)))
    for n, row in enumerate(shown, 1):
        say('%d. %s' % (n, line(row)))
    return 0


def clean_slug(value):
    """A slug, or a pasted page link that ends in one."""
    slug = re.sub(r'/?(index)?\.(md|html|jpg)$', '', value.strip().split('#')[0]).rstrip('/')
    slug = re.split(r'[/=]', slug)[-1]
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', slug):
        raise Failure('"%s" is not a valid slug. Run the matching search command to get one.' % value)
    return slug


def missing(kind, slug, known):
    close = difflib.get_close_matches(slug, known, n=3, cutoff=0.5)
    return Failure('No %s "%s".%s' % (kind, slug, ' Did you mean: %s?' % ', '.join(close) if close else
                                      ' Run the search command to find the right slug.'))


def image(url_or_path):
    """Download an image; anything that is not one (an error page, say) is refused."""
    data = http(url_or_path if url_or_path.startswith('https://') else BASE + url_or_path)
    if not (data[:3] == b'\xff\xd8\xff' or data[:4] == b'\x89PNG' or data[8:12] == b'WEBP'):
        raise Failure('%s did not return an image.' % url_or_path)
    return data


def prefix(lang):
    return '/en' if lang == 'en' else ''


# ---------------------------------------------------------------- auth

def auth_status(args):
    key, where = find_key()
    if key:
        say('Key: configured (%s)' % where)
        path = os.path.expanduser(where)
        if where.startswith('~') and os.name == 'posix' and os.stat(path).st_mode & 0o077:
            say('Note: other accounts on this machine can read that file. Run: chmod 600 %s' % where)
        say('Live mode: formal (POST %s/mcp/call, all tools)' % BASE)
    else:
        say('Key: not configured')
        say('Live mode: trial (POST %s/mcp/trial/call, 20 read-only calls a day, no login)' % BASE)
    say('Libraries (aso, flows, styles, pricing, brands, playbooks, motion, skills): free, no key needed')
    if args.check:
        live('list_waves', {'limit': 1})
        say('Connection: ok (used one live call)')
    if not key:
        say('\n' + key_help())
    return 0


# ---------------------------------------------------------------- aso

def aso_apps(lang, refresh=False):
    return json.loads(fetch_text(prefix(lang) + '/aso/aso_1000_slim.json', refresh))['apps']


def aso_link(app_id, lang):
    return 'https://stringers.io%s/aso/?app=%s' % (prefix(lang), app_id)


def aso_search(args):
    apps = aso_apps(args.lang, args.refresh)
    rows = apps
    if args.cat:
        try:
            rows = by_category(apps, args.cat, 'cat')
        except Failure:                                # "--cat health" on the Chinese index: ask the other language
            twins = {a['id']: a['cat'] for a in aso_apps('en' if args.lang == 'zh' else 'zh', args.refresh)}
            rows = by_category([dict(a, twin=twins.get(a['id'], '')) for a in apps], args.cat, 'cat', 'twin')
    hits = rank(rows, args.query, [(3, lambda a: a['title']), (3, lambda a: a['sub']), (1, lambda a: a['cat']),
                                   (1, lambda a: ' '.join(a.get('plays') or []).replace('-', ' ')), (1, lambda a: a['one'])])
    code = show(hits, len(apps), args, 'app', lambda a: '%s  %s  [%s]  %s★ (%s)  %s\n   %s | %s\n   %s\n   %s' % (
        a['id'], money(a['rev']), a['cat'], a['rat'], format(int(a['ratn'] or 0), ','), a.get('tone', ''),
        a['title'], a['sub'], cut(a['one'], 140), ', '.join(a.get('plays') or [])))
    if not code:
        say('\nNext: aso get <id> (teardown) · aso images <id> (slides 1-3)')
    return code


def aso_categories(args):
    count = {}
    for app in aso_apps(args.lang, args.refresh):
        count.setdefault(app['cat'], []).append(number(app['rev']) or 0)
    for cat, revs in sorted(count.items(), key=lambda kv: -len(kv[1])):
        say('%4d  %s  (median $%s/mo est.)' % (len(revs), cat, format(int(sorted(revs)[len(revs) // 2]), ',')))
    return 0


def aso_report(app_id, args):
    app_id = re.sub(r'^(ios_|id)', '', app_id.strip())
    if not app_id.isdigit():
        raise Failure('"%s" is not an App Store id (digits only, as printed by `aso search`).' % app_id)
    try:
        return app_id, fetch_text('%s/aso/reports/%s.md' % (prefix(args.lang), app_id), args.refresh)
    except HTTPFailure as exc:
        if exc.status == 404:
            raise Failure('App %s is not among the store pages in this library. Find one with `aso search`, '
                          'or look it up live with `market app ios_%s`.' % (app_id, app_id))
        raise


def aso_get(args):
    app_id, text = aso_report(args.app_id, args)
    say('Store page with all screenshots: %s\n' % aso_link(app_id, args.lang))
    say(text.strip())
    return 0


def aso_images(args):
    app_id, text = aso_report(args.app_id, args)
    header = re.search(r'Slide 1-3 URLs:(.*?)-->', text, re.S)
    urls = re.findall(r'https://[^\s|<>"]+', header.group(1)) if header else []
    if not urls:
        raise Failure('The teardown of %s lists no slide images. See %s' % (app_id, aso_link(app_id, args.lang)))
    folder = args.output or os.path.join('/tmp/stringers-aso/refs', app_id)
    for n, url in enumerate(urls[:3], 1):
        ext = os.path.splitext(url.split('?')[0])[1].lower()
        path = os.path.join(folder, 'slide_%d%s' % (n, ext if ext in ('.jpg', '.jpeg', '.png', '.webp') else '.jpg'))
        write_file(path, image(url))
        say(path)
    say('Reference: %s' % aso_link(app_id, args.lang))
    return 0


def aso_keywords(args):
    terms = [t.strip() for t in ' '.join(args.terms).split(',') if t.strip()]
    if not 1 <= len(terms) <= 5:
        raise Failure('Give 1 to 5 keywords separated by commas, e.g. "sleep tracker,snore recorder".')
    say(live('check_aso_keywords', {'terms': ','.join(terms), 'country': args.country.lower(), 'lang': args.lang}).strip())
    return 0


# ---------------------------------------------------------------- flows

def flows_index(refresh=False):
    return read_tsv(fetch_text('/flows/index.tsv', refresh))


def flows_search(args):
    index = flows_index(args.refresh)
    rows = by_category(index, args.cat, 'category_en')
    if args.max_backlash is not None:
        rows = [r for r in rows if number(r['backlash_pct']) is not None and number(r['backlash_pct']) <= args.max_backlash]
    if args.min_backlash is not None:
        rows = [r for r in rows if number(r['backlash_pct']) is not None and number(r['backlash_pct']) >= args.min_backlash]
    if args.has_paywall:
        rows = [r for r in rows if r['main_paywall']]
    if args.has_pricing:
        rows = [r for r in rows if r['pricing']]
    hits = rank(rows, args.query, [(3, lambda r: r['name']), (2, lambda r: r['category_en']), (1, lambda r: r['slug']),
                                   (1, lambda r: r['flags'].replace('_', ' ') + ' ' + r['flags']), (1, lambda r: r['pricing'])])
    code = show(hits, len(index), args, 'flow', lambda r: '%s  %s  [%s]\n   %s · %s screens · paywall %s · backlash %s\n   %s%s' % (
        r['slug'], r['name'], r['category_en'], money(r['mrr_usd']), r['screens'],
        'at screen ' + r['main_paywall'] if r['main_paywall'] else 'not captured',
        r['backlash_pct'] + '%' if r['backlash_pct'] else 'n/a', r['pricing'] or 'no visible pricing',
        '  (%s)' % r['flags'] if r['flags'] else ''))
    if not code:
        say('\nbacklash = share of the app\'s 1-2★ reviews that complain about paywall, trial or charges.'
            '\nNext: flows get <slug> (screen-by-screen table) · flows img <slug> <NN> (one screenshot)')
    return code


def flows_get(args):
    slug = clean_slug(args.slug)
    try:
        say(fetch_text('/flows/cards/%s.md' % slug, args.refresh).strip())
    except HTTPFailure as exc:
        raise missing('flow', slug, [r['slug'] for r in flows_index()]) if exc.status == 404 else exc
    return 0


def flows_img(args):
    slug = clean_slug(args.slug)
    if not re.fullmatch(r'\d{1,2}', args.screen):
        raise Failure('The screen number is the # column of `flows get %s`, e.g. 06.' % slug)
    screen = args.screen.zfill(2)
    path = args.output or '/tmp/stringers-flows/%s/%s.jpg' % (slug, screen)
    try:
        write_file(path, image('/flows/img/%s/%s.jpg' % (slug, screen)))
    except HTTPFailure as exc:
        if exc.status == 404:
            raise Failure('No screenshot %s for "%s". `flows get %s` lists the screens it has.' % (screen, slug, slug))
        raise
    say(path)
    return 0


# ---------------------------------------------------------------- styles

STYLE_TIER_RANK = {'S': 0, 'A': 1, 'B': 2}


def styles_index(refresh=False):
    return [r for r in read_tsv(fetch_text('/styles/index.tsv', refresh)) if r.get('slug') != 'native']


def styles_url(slug, lang='zh'):
    return 'https://stringers.io%s/styles/?s=%s' % (prefix(lang), slug)


def styles_pick_url(slugs, lang='zh'):
    return 'https://stringers.io%s/styles/?pick=%s' % (prefix(lang), ','.join(slugs))


def cached_image(path, refresh=False):
    data = fetch(path, refresh)
    if not (data[:3] == b'\xff\xd8\xff' or data[:4] == b'\x89PNG' or data[8:12] == b'WEBP'):
        raise Failure('%s did not return an image.' % path)
    return data


def styles_search(args):
    index = styles_index(args.refresh)
    rows = list(index)
    if args.skeleton:
        known = sorted({s.strip() for r in index for s in r.get('skeleton', '').split(',') if s.strip()})
        wanted = [s.strip().lower() for s in args.skeleton.split(',') if s.strip()]
        bad = [s for s in wanted if s not in known]
        if bad:
            raise Failure('Unknown skeleton "%s". Skeletons: %s' % (', '.join(bad), ', '.join(known)))
        rows = [r for r in rows if any(w in [x.strip().lower() for x in r.get('skeleton', '').split(',')] for w in wanted)]
    if args.mode:
        rows = [r for r in rows if (r.get('mode') or '').lower() == args.mode]
    if args.tier:
        tiers = {t.strip().upper() for t in args.tier.split(',') if t.strip()}
        rows = [r for r in rows if (r.get('tier') or '').upper() in tiers]
    if args.material:
        needle = args.material.lower()
        rows = [r for r in rows if needle in (r.get('material') or '').lower()]
    if args.mood:
        needle = args.mood.lower()
        rows = [r for r in rows if needle in (r.get('mood') or '').lower()]
    # Keep S > A > B priority while preserving the index's pre-shuffled order inside each tier.
    rows.sort(key=lambda r: STYLE_TIER_RANK.get((r.get('tier') or '').upper(), 9))
    hits = rank(rows, args.query, [
        (3, lambda r: r.get('reskin_fits', '')),
        (2, lambda r: r.get('skeleton', '').replace('-', ' ') + ' ' + r.get('skeleton', '')),
        (2, lambda r: r.get('mood', '')),
        (2, lambda r: r.get('material', '')),
        (1, lambda r: r.get('typeface', '') + ' ' + r.get('slug', '').replace('-', ' ')),
    ])
    code = show(hits, len(index), args, 'style', lambda r: '%s  [%s · %s (%s) · %s]  %s\n   %s · %s · %s\n   %s' % (
        r['slug'], r.get('tier', ''), r.get('mode', ''), r.get('variants', ''), r.get('accent', ''),
        r.get('skeleton', ''), r.get('mood', ''), r.get('material', ''), r.get('typeface', ''),
        cut(r.get('reskin_fits', ''), 160)))
    if not code:
        say('\nNext: styles sheet <slug1,slug2,...> (4-screen contact sheet) · styles get <slug> [-o DESIGN.md] · styles ref <slug>')
    return code


def styles_get(args):
    slug = clean_slug(args.slug)
    try:
        data = fetch('/styles/cards/%s.md' % slug, args.refresh)
    except HTTPFailure as exc:
        raise missing('style', slug, [r['slug'] for r in styles_index()]) if exc.status == 404 else exc
    if args.output:
        write_file(args.output, data)
        say(args.output)
    else:
        say(data.decode('utf-8', 'replace').strip())
    return 0


STYLE_SCREENS = ('cover', 'feed', 'stats', 'detail')


def fetch_style_screens(slug, refresh=False, prefer_quad=False):
    """Return ('strip', bytes) from refs/<slug>.jpg, or ('quad', [(name, bytes), ...]) from assets/<slug>-*.webp."""
    def load_strip():
        return 'strip', cached_image('/styles/refs/%s.jpg' % slug, refresh)

    def load_quad():
        screens = []
        for name in STYLE_SCREENS:
            try:
                screens.append((name, cached_image('/styles/assets/%s-%s.webp' % (slug, name), refresh)))
            except HTTPFailure as exc:
                if exc.status == 404:
                    continue
                raise
        if not screens:
            raise HTTPFailure(404)
        return 'quad', screens

    loaders = (load_quad, load_strip) if prefer_quad else (load_strip, load_quad)
    for idx, loader in enumerate(loaders):
        try:
            return loader()
        except HTTPFailure as exc:
            if exc.status == 404 and idx == 0:
                continue
            raise


def styles_ref(args):
    slug = clean_slug(args.slug)
    try:
        kind, payload = fetch_style_screens(slug, args.refresh)
    except HTTPFailure as exc:
        raise missing('style', slug, [r['slug'] for r in styles_index()]) if exc.status == 404 else exc
    if kind == 'strip':
        path = args.output or '/tmp/stringers-styles/%s.jpg' % slug
        write_file(path, payload)
        say(path)
    else:
        folder = args.output or '/tmp/stringers-styles/%s' % slug
        if folder.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
            folder = os.path.splitext(folder)[0]
        os.makedirs(folder, exist_ok=True)
        for name, data in payload:
            p = os.path.join(folder, '%s-%s.webp' % (slug, name))
            write_file(p, data)
            say(p)
    say('Gallery: %s' % styles_url(slug, args.lang))
    return 0


def find_browser():
    for name in ('google-chrome', 'chromium', 'chromium-browser', 'chrome'):
        hit = shutil.which(name)
        if hit:
            return hit
    candidates = [
        '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
        '/Applications/Chromium.app/Contents/MacOS/Chromium',
    ]
    home = os.path.expanduser('~')
    for pat in (
        os.path.join(home, '.cache/ms-playwright/chromium-*/chrome-linux*/chrome'),
        os.path.join(home, '.cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell'),
        os.path.join(home, 'Library/Caches/ms-playwright/chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium'),
    ):
        candidates.extend(sorted(glob.glob(pat), reverse=True))
    return next((p for p in candidates if os.path.isfile(p) and os.access(p, os.X_OK)), '')


def styles_sheet(args):
    raw = [part.strip() for item in args.slugs for part in item.split(',') if part.strip()]
    slugs = list(dict.fromkeys(clean_slug(s) for s in raw))
    if not 1 <= len(slugs) <= 20:
        raise Failure('Give 1 to 20 style slugs (comma- or space-separated).')
    rows = {r['slug']: r for r in styles_index(args.refresh)}
    for slug in slugs:
        if slug not in rows:
            raise missing('style', slug, list(rows))

    out_dir = args.output or '/tmp/stringers-styles/sheet'
    refs_dir = os.path.join(out_dir, 'refs')
    os.makedirs(refs_dir, exist_ok=True)

    cards_html = []
    saved = []
    for n, slug in enumerate(slugs, 1):
        try:
            kind, payload = fetch_style_screens(slug, args.refresh, prefer_quad=True)
        except HTTPFailure as exc:
            raise missing('style', slug, list(rows)) if exc.status == 404 else exc
        if kind == 'strip':
            ref_path = os.path.join(refs_dir, slug + '.jpg')
            write_file(ref_path, payload)
            saved.append(ref_path)
            b64 = base64.b64encode(payload).decode('ascii')
            media_html = '<img class="strip" src="data:image/jpeg;base64,%s" alt="%s">' % (b64, html_mod.escape(slug))
        else:
            imgs = []
            for sname, sbytes in payload:
                ref_path = os.path.join(refs_dir, '%s-%s.webp' % (slug, sname))
                write_file(ref_path, sbytes)
                saved.append(ref_path)
                b64 = base64.b64encode(sbytes).decode('ascii')
                imgs.append('<img src="data:image/webp;base64,%s" alt="%s %s">' % (b64, html_mod.escape(slug), sname))
            media_html = '<div class="quad">%s</div>' % ''.join(imgs)
        row = rows[slug]
        accent = html_mod.escape(row.get('accent') or '#888888')
        meta = html_mod.escape(' · '.join(filter(None, (
            row.get('tier'), row.get('mode'), row.get('skeleton'), row.get('material')))))
        fits = html_mod.escape(cut(row.get('reskin_fits', ''), 95))
        cards_html.append(
            '<article class="c"><div class="hd"><span class="n">#%d</span>'
            '<i class="sw" style="background:%s"></i><b>%s</b><span class="m">%s</span></div>'
            '%s<p class="f">%s</p></article>'
            % (n, accent, html_mod.escape(slug), meta, media_html, fits)
        )

    cols = 1 if len(slugs) == 1 else 2
    sheet_html = (
        '<!doctype html><html><head><meta charset="utf-8"><style>'
        '*{box-sizing:border-box;margin:0;padding:0}'
        'body{background:#121214;color:#f4f4f5;font:14px/1.35 -apple-system,BlinkMacSystemFont,"SF Pro Text",sans-serif;padding:18px}'
        '.g{display:grid;grid-template-columns:repeat(%d,minmax(0,1fr));gap:16px}'
        '.c{background:#1c1c20;border:1px solid #2c2c32;border-radius:12px;padding:10px;overflow:hidden}'
        '.hd{display:flex;align-items:center;gap:8px;margin-bottom:8px;white-space:nowrap;overflow:hidden}'
        '.n{font-weight:700;color:#a1a1aa}.sw{width:11px;height:11px;border-radius:50%%;border:1px solid rgba(255,255,255,.35);flex:none}'
        '.hd b{font-size:15px;color:#fff}.m{font-size:12px;color:#a1a1aa;margin-left:auto;overflow:hidden;text-overflow:ellipsis}'
        '.strip{display:block;width:100%%;max-height:430px;object-fit:contain;border-radius:6px;background:#09090b}'
        '.quad{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;background:#09090b;padding:6px;border-radius:6px}'
        '.quad img{display:block;width:100%%;height:auto;border-radius:4px}'
        '.f{margin-top:6px;font-size:11.5px;color:#a1a1aa;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'
        '</style></head><body><div class="g">%s</div></body></html>'
        % (cols, ''.join(cards_html))
    )
    html_path = os.path.join(out_dir, 'sheet.html')
    write_file(html_path, sheet_html.encode('utf-8'))

    png_path = ''
    browser = '' if args.no_png else find_browser()
    if browser:
        rows_count = math.ceil(len(slugs) / cols)
        width = 960 if cols == 1 else 1640
        height = max(580, rows_count * 520 + 60)
        target = os.path.join(out_dir, 'sheet.png')
        cmd = [browser, '--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars',
               '--window-size=%d,%d' % (width, height), '--screenshot=' + target, 'file://' + os.path.abspath(html_path)]
        try:
            res = subprocess.run(cmd, capture_output=True, timeout=30)
            if res.returncode == 0 and os.path.isfile(target) and os.path.getsize(target) > 0:
                png_path = target
        except (OSError, subprocess.SubprocessError):
            png_path = ''

    if png_path:
        say('Sheet PNG: %s' % png_path)
    else:
        say('4-screen strips (%d):' % len(saved))
        for p in saved:
            say('  %s' % p)
    say('Sheet HTML: %s' % html_path)
    say('Gallery board: %s' % styles_pick_url(slugs, args.lang))
    return 0


# ---------------------------------------------------------------- pricing

def pricing_index(refresh=False):
    return read_tsv(fetch_text('/pricing/index.tsv', refresh), required='key')


def quartile(values, q):
    if not values:
        return None
    s = sorted(values)
    idx = (len(s) - 1) * q
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    return s[lo] if lo == hi else s[lo] + (s[hi] - s[lo]) * (idx - lo)


def pricing_line(row):
    parts = []
    for col, suffix in (('week', '/wk'), ('month', '/mo'), ('year', '/yr'), ('lifetime', ' lifetime')):
        v = number(row.get(col))
        if v is not None and v > 0:
            parts.append('$%.2f%s' % (v, suffix))
    price_str = ' · '.join(parts) if parts else (
        'raw IAPs ($%s–$%s): %s' % (row.get('iap_min') or '?', row.get('iap_max') or '?', cut(row.get('raw_top3'), 100))
    )
    cat_bits = [b for b in (row.get('genre'), row.get('category')) if b]
    extra = []
    if row.get('backlash_pct'):
        extra.append('backlash %s%%' % row['backlash_pct'])
    if row.get('flows_flags'):
        extra.append(row['flows_flags'])
    if row.get('flows_slug'):
        extra.append('flow:%s' % row['flows_slug'])
    return '%s  %s  [%s]  (%s · %s)\n   %s · %s%s' % (
        row['key'], row['name'], ' / '.join(cat_bits) or 'Other', row['store'], row['confidence'],
        money(row.get('rev_usd')), price_str, (' · ' + ' · '.join(extra)) if extra else '')


def pricing_search(args):
    index = pricing_index(args.refresh)
    rows = by_category(index, args.cat, 'genre', 'category')
    if args.store:
        rows = [r for r in rows if (r.get('store') or '').lower() == args.store]
    if args.explicit_only:
        rows = [r for r in rows if r.get('confidence') in ('verified_flows', 'verified_appres', 'explicit_iap_title')]
    hits = rank(rows, args.query, [
        (3, lambda r: r['name']),
        (3, lambda r: r['category']),
        (2, lambda r: r['genre']),
        (1, lambda r: r['flows_slug'].replace('-', ' ')),
        (1, lambda r: r['flows_flags'].replace('_', ' ')),
        (1, lambda r: r['raw_top3']),
    ])
    if not hits:
        say('No pricing matches%s. Try broader Chinese/English keywords or check `pricing categories`.' % (
            ' "%s"' % args.query if args.query else ''))
        return 1
    explicit = [r for r in hits if r.get('confidence') in ('verified_flows', 'verified_appres', 'explicit_iap_title')]
    say('%d of %d apps%s (%d with explicit billing period):' % (
        len(hits), len(index), ' match "%s"' % args.query if args.query else '', len(explicit)))
    if explicit:
        say('Benchmarks (US USD, explicit-period apps in this match):')
        for col, label in (('week', 'Weekly  '), ('month', 'Monthly '), ('year', 'Annual  '), ('lifetime', 'Lifetime')):
            vals = [number(r.get(col)) for r in explicit if number(r.get(col)) and number(r.get(col)) > 0]
            if len(vals) >= 3:
                say('  %s (n=%3d): P25 $%.2f · Median $%.2f · P75 $%.2f' % (
                    label, len(vals), quartile(vals, 0.25), quartile(vals, 0.5), quartile(vals, 0.75)))
            elif vals:
                say('  %s (n=%3d): %s' % (label, len(vals), ', '.join('$%.2f' % v for v in sorted(vals))))
        mo_yr = [number(r['year']) / number(r['month']) for r in explicit
                 if number(r.get('month')) and number(r.get('year')) and number(r['month']) > 0 and number(r['year']) > 0]
        if len(mo_yr) >= 3:
            say('  Annual/Monthly multiple (n=%d): Median %.1fx (P25 %.1fx · P75 %.1fx)' % (
                len(mo_yr), quartile(mo_yr, 0.5), quartile(mo_yr, 0.25), quartile(mo_yr, 0.75)))
        say('')
    shown = hits[:args.limit]
    say('Showing top %d:' % len(shown))
    for n, row in enumerate(shown, 1):
        say('%d. %s' % (n, pricing_line(row)))
    say('\nconfidence: verified_flows (real-device paywall) > verified_appres (audited) > explicit_iap_title (store title states period) > raw_iap_only (period not inferred).')
    return 0


def pricing_categories(args):
    index = pricing_index(args.refresh)
    groups = {}
    for row in index:
        label = row.get('category') or row.get('genre') or 'Other'
        groups.setdefault(label, []).append(row)
    ranked = sorted(groups.items(), key=lambda kv: -len(kv[1]))[:args.limit]
    say('%d categories across %d priced apps (showing top %d):' % (len(groups), len(index), len(ranked)))
    for label, lst in ranked:
        exp = [r for r in lst if r.get('confidence') in ('verified_flows', 'verified_appres', 'explicit_iap_title')]
        mos = [number(r['month']) for r in exp if number(r.get('month')) and number(r['month']) > 0]
        yrs = [number(r['year']) for r in exp if number(r.get('year')) and number(r['year']) > 0]
        mo_s = '$%.2f/mo' % quartile(mos, 0.5) if mos else 'n/a'
        yr_s = '$%.2f/yr' % quartile(yrs, 0.5) if yrs else 'n/a'
        say('%4d (%3d explicit)  %-22s  median %s · %s' % (len(lst), len(exp), label, mo_s, yr_s))
    return 0


# ---------------------------------------------------------------- brands

def brands_index(refresh=False):
    """Every brand in both index pages: slug, name, and its category heading in each language."""
    brands = {}
    for lang in ('zh', 'en'):
        heading = ''
        for line in fetch_text(prefix(lang) + '/brands/index.md', refresh).split('\n'):
            if line.startswith('#'):
                heading = line.lstrip('# ').strip()
            for name, slug in re.findall(r'(?:^|[、,])\s*([^、,`]+?)\s*\(`([a-z0-9-]+)`\)', line):
                brands.setdefault(slug, {'slug': slug, 'name': name, 'zh': '', 'en': ''})[lang] = heading
    if not brands:
        raise Failure('Unexpected brand index format. Retry with --refresh.')
    return list(brands.values())


def brands_search(args):
    rows = brands_index(args.refresh)
    hits = rank(rows, args.query, [(3, lambda b: b['name']), (3, lambda b: b['slug'].replace('-', ' ')),
                                   (1, lambda b: b['zh'] + ' ' + b['en'])])
    code = show(hits, len(rows), args, 'brand', lambda b: '%s  %s  [%s]' % (
        b['slug'], b['name'], ' / '.join(filter(None, (b['zh'], b['en'])))))
    if not code:
        say('\nSearch covers brand names and categories. Next: brands get <slug> (DESIGN.md) · brands ref <slug> (4 example screens)')
    return code


def brand_file(slug, paths, getter):
    for path in paths:
        try:
            return getter(path)
        except HTTPFailure as exc:
            if exc.status != 404:
                raise
    raise missing('brand', slug, [b['slug'] for b in brands_index()])


def brands_get(args):
    slug = clean_slug(args.slug)
    paths = ['/brands/md/%s.md' % slug]
    if args.lang == 'en':                              # only part of the library has an English edition
        paths.insert(0, '/brands/md-en/%s.md' % slug)
    data = brand_file(slug, paths, lambda path: fetch(path, args.refresh))
    if args.output:
        write_file(args.output, data)
        say(args.output)
    else:
        say(data.decode('utf-8', 'replace').strip())
    return 0


def brands_ref(args):
    slug = clean_slug(args.slug)
    path = args.output or '/tmp/stringers-brands/%s-%s.jpg' % (slug, args.lang)
    write_file(path, brand_file(slug, ['/brands/%s/%s.jpg' % ('refs' if args.lang == 'en' else 'refs-zh', slug)], image))
    say(path)
    return 0


# ---------------------------------------------------------------- playbooks

def playbooks_index(lang, refresh=False):
    """The `lang` index; each row also carries the other language's title / category / description to search in."""
    rows = read_tsv(fetch_text(prefix(lang) + '/playbooks/index.tsv', refresh))
    try:
        twins = {r['slug']: r for r in read_tsv(fetch_text(prefix('zh' if lang == 'en' else 'en') + '/playbooks/index.tsv', refresh))}
    except (Failure, HTTPFailure):
        twins = {}
    for row in rows:
        for field in ('title', 'category', 'description'):
            row['alt_' + field] = twins.get(row['slug'], {}).get(field, '')
    return rows


def playbook_url(slug, lang):
    return 'https://stringers.io%s/playbooks/%s/' % (prefix(lang), slug)


def playbooks_list(args):
    rows = by_category(playbooks_index(args.lang, args.refresh), args.cat, 'category', 'alt_category')
    groups = {}
    for row in rows:
        groups.setdefault(row['category'], []).append(row)
    say('%d playbooks' % len(rows))
    for category, items in groups.items():
        say('\n%s (%d)' % (category, len(items)))
        for row in items:
            say('  %s  %s' % (row['slug'], row['title']))
    return 0


def playbooks_grep(args):
    index = playbooks_index(args.lang, args.refresh)
    rows = by_category(index, args.cat, 'category', 'alt_category')
    hits = rank(rows, args.query, [(3, lambda r: ' '.join((r['slug'], r['title'], r['alt_title']))),
                                   (1, lambda r: r['description'] + ' ' + r['alt_description']),
                                   (0.5, lambda r: r['category'] + ' ' + r['alt_category'])], repeat=0.1)
    code = show(hits, len(index), args, 'playbook', lambda r: '%s  [%s]\n   %s\n   %s\n   %s' % (
        r['slug'], r['category'], r['title'], cut(r['description'], 220), playbook_url(r['slug'], args.lang)))
    if not code:
        say('\nNext: playbooks read <slug> [--section "<keyword>"]')
    return code


def sections(lines):
    """[(first line, end line, level, title)] for ## .. #### headings."""
    heads = [(n, len(m.group(1)), m.group(2).strip()) for n, m in
             ((n, re.match(r'(#{2,4}) +(.*)', line)) for n, line in enumerate(lines)) if m]
    return [(n, next((m for m, lvl, _t in heads[i + 1:] if lvl <= level), len(lines)), level, title)
            for i, (n, level, title) in enumerate(heads)]


def playbooks_read(args):
    slug = clean_slug(args.slug)
    try:
        text = fetch_text('%s/playbooks/%s/index.md' % (prefix(args.lang), slug), args.refresh)
    except HTTPFailure as exc:
        raise missing('playbook', slug, [r['slug'] for r in playbooks_index(args.lang)]) if exc.status == 404 else exc
    lines = re.sub(r'\A---\n.*?\n---\n', '', text, flags=re.S).strip().split('\n')
    parts = sections(lines)
    outline = '\n'.join('%s%s' % ('  ' * (level - 2), title) for _a, _b, level, title in parts if level <= 3)
    code = 0
    if args.full or not parts:
        say('\n'.join(lines))
    elif args.section:
        rx = compile_term(args.section)
        found = [p for p in parts if rx.search(p[3])]
        found = [p for p in found if p[2] <= 3] or found       # chapters win over exhibit captions
        if not found:                                          # no such heading: the chapter that mentions it most
            best = max((p for p in parts if p[2] == 2), default=None,
                       key=lambda p: len(rx.findall('\n'.join(lines[p[0]:p[1]]))))
            if best and rx.search('\n'.join(lines[best[0]:best[1]])):
                found = [best]
                say('(no heading matches "%s"; this section mentions it most)\n' % args.section)
        if not found:
            say('No section mentions "%s". Sections:\n\n%s' % (args.section, outline))
            code = 1
        done = -1
        for start, end, _level, _title in found:
            if start >= done:                                  # not already printed inside its parent
                say('\n'.join(lines[start:end]).strip() + '\n')
                done = end
    else:                                                      # title + key takeaways, then what else there is
        say('\n'.join(lines[:parts[0][1]]).strip())
        say('\nMore sections (--section "<keyword>", or --full):\n' + outline)
    say('\nWeb page with charts, link it in the answer: %s' % playbook_url(slug, args.lang))
    return code


# ---------------------------------------------------------------- motion

def motion_index(refresh=False):
    return read_tsv(fetch_text('/motion/index.tsv', refresh))


def motion_link(slug, lang):
    return 'https://stringers.io%s/motion/?m=%s' % (prefix(lang), slug)


def motion_search(args):
    rows = motion_index(args.refresh)
    hits = rank(rows, args.query, [(3, lambda r: r['title'] + ' ' + r['en']), (2, lambda r: r['slug'].replace('-', ' ')),
                                   (2, lambda r: r['category'].replace('_', ' ') + ' ' + r['category']),
                                   (1, lambda r: ' '.join((r['gesture'], r['tier'], r['stacks'])))])
    code = show(hits, len(rows), args, 'motion', lambda r: '%s  %s  [%s]\n   %s · %s · %s%s\n   %s' % (
        r['slug'], r['en'] if args.lang == 'en' else r['title'], r['category'], r['tier'], r['gesture'], r['stacks'],
        ' · playable preview' if r['interactive'] == '1' else '', motion_link(r['slug'], args.lang)))
    if not code:
        say('\nNext: motion get <slug> (saves the SwiftUI / Expo source and a still)')
    return code


def motion_get(args):
    slug = clean_slug(args.slug)
    rows = motion_index(args.refresh)
    row = next((r for r in rows if r['slug'] == slug), None)
    if not row:
        raise missing('motion', slug, [r['slug'] for r in rows])
    say('%s  [%s] · %s · %s' % (row['en'] if args.lang == 'en' else row['title'], row['category'], row['tier'], row['gesture']))
    say('Preview: %s' % motion_link(slug, args.lang))
    folder = args.output or '/tmp/stringers-motion'
    for stack, column in (('swiftui', 'swiftui_code'), ('expo', 'expo_code')):
        if row.get(column, '').startswith('/'):
            path = os.path.join(folder, slug + os.path.splitext(row[column])[1])
            data = fetch(row[column], args.refresh)
            write_file(path, data)
            say('%s source: %s (%d lines)' % ({'swiftui': 'SwiftUI', 'expo': 'Expo'}[stack], path, data.count(b'\n') + 1))
    try:
        path = os.path.join(folder, slug + '.webp')
        write_file(path, image('/motion/posters/%s.webp' % slug))
        say('Still: %s' % path)
    except (Failure, HTTPFailure):
        pass                                                   # the source is what matters
    say('The files are standalone demos: take the component, not the app wrapper or its colors.')
    return 0


# ---------------------------------------------------------------- ads (live)

def ads_search(args):
    call = {'platform': args.platform, 'track': args.track, 'limit': args.limit, 'lang': args.lang}
    if args.query:
        call['q'] = args.query
    if args.boost_only:
        call['boost_only'] = True
    say(live('search_ad_plays', call).strip())
    return 0


def ads_get(args):
    ad_id = args.ad_id.strip()
    if not re.fullmatch(r'[a-z]_[\w-]+', ad_id):
        raise Failure('"%s" is not an ad id. `ads search` prints them as ad_id=o_… / c_… / p_….' % ad_id)
    try:
        text = live('get_ad_teardown', {'ad_id': ad_id, 'lang': args.lang})
    except Failure as exc:
        if exc.code != 3:
            raise
        try:                                                   # quota gone: the same teardown is also a free static file
            text = fetch_text('%s/ads/reports/%s.md' % (prefix(args.lang), ad_id))
        except (Failure, HTTPFailure):
            raise exc
    say(text.strip())
    return 0


# ---------------------------------------------------------------- skills

def skills_library(refresh=False):
    """(rows of index.tsv with each card's text, excluded.md), read from the archive without unpacking it."""
    with tarfile.open(fileobj=io.BytesIO(fetch('/skills/data/skills-cards.tar.gz', refresh)), mode='r:gz') as tar:
        files = {re.sub(r'^\./', '', m.name): tar.extractfile(m).read().decode('utf-8', 'replace') for m in tar if m.isfile()}
    rows = read_tsv(files.get('index.tsv', ''))
    for row in rows:
        row['card'] = files.get('cards/%s.md' % row['slug'], '')
    return rows, files.get('excluded.md', '')


def card_line(card, label):
    found = re.search(r'^- .*?\b%s: ([^|\n]*)' % label, card, re.M)
    return found.group(1).strip() if found else ''


def card_section(card, heading):
    found = re.search(r'^## %s\n(.*?)(?=^## |\Z)' % heading, card, re.M | re.S)
    return [re.sub(r'^- ', '', line).strip() for line in found.group(1).splitlines() if line.strip()] if found else []


STACK_ALIASES = {'nextjs': 'next.js', 'next': 'next.js', 'threejs': 'three.js', 'three': 'three.js', 'tailwindcss': 'tailwind',
                 'reactnative': 'react-native', 'rn': 'react-native', 'swift': 'swiftui', 'uikit': 'swiftui', 'vue.js': 'vue',
                 'vuejs': 'vue', 'react.js': 'react', 'reactjs': 'react', 'sveltekit': 'svelte'}
STACK_ALSO = {'next.js': ('react',), 'nuxt': ('vue',), 'expo': ('react-native',), 'react-native': ('expo',)}
WEB_FRAMEWORKS = {'react', 'next.js', 'vue', 'nuxt', 'svelte', 'astro'}
APP_FRAMEWORKS = {'swiftui', 'react-native', 'expo', 'flutter'}
WEB_NEUTRAL = {'web-any', 'html', 'css'}
COMMERCIAL_OK = re.compile(r'(MIT|Apache-2\.0|ISC|BSD-[23]-Clause|0BSD|CC0-1\.0|CC-BY-\d\.\d|Unlicense)\b', re.I)


def csv(value):
    return [part.strip() for part in re.split('[,，]', value or '') if part.strip()]


def fits_stack(tags, wanted):
    """Can a project on `wanted` use a Skill tagged `tags`? One tied to other frameworks is out; a neutral one is in."""
    wanted = {STACK_ALIASES.get(w, w) for w in wanted}
    wanted |= {also for w in wanted for also in STACK_ALSO.get(w, ())}
    frameworks = WEB_FRAMEWORKS | APP_FRAMEWORKS
    mine, theirs = wanted & frameworks, tags & frameworks
    if mine and theirs:
        return bool(mine & theirs)
    neutral = set()
    if mine & WEB_FRAMEWORKS or wanted & WEB_NEUTRAL:
        neutral |= WEB_NEUTRAL
    if mine & APP_FRAMEWORKS:
        neutral.add('mobile-any')
    if 'swiftui' in mine:
        neutral.add('ios')
    return bool(tags & (wanted | neutral))


def skills_filter(rows, args):
    """The hard limits of a brief, applied before ranking."""
    stack = {w.lower() for w in csv(args.stack)}
    tiers = {w.upper() for w in csv(args.tier)}
    drop = [w.lower() for w in csv(args.without)]
    if tiers - {'S', 'A', 'B'}:
        raise Failure('--tier takes S, A or B, e.g. --tier S,A')
    kept = []
    for row in rows:
        if row['slug'] == 'stringers':         # this very Skill: whoever runs the search already has it
            continue
        tags, flags = {t.lower() for t in csv(row['stack'])}, card_line(row['card'], 'Flags')
        if stack and not fits_stack(tags, stack):
            continue
        if tiers and row['tier'] not in tiers:
            continue
        if args.commercial and (not COMMERCIAL_OK.match(card_line(row['card'], 'License')) or '非商用' in flags):
            continue
        if args.free and (re.search('自备 API|付费', flags) or any(t.endswith('-gen-api') for t in tags)):
            continue
        if args.gpu60 and row['compare'] != 'gpu60':
            continue
        if any(d in tags or d in flags.lower() for d in drop):
            continue
        kept.append(row)
    return kept


def excluded_entries(text):
    """[(slug, name, reason, whole entry)] of the Skills that were tested and turned down."""
    entries = []
    for entry in re.findall(r'^## .*?(?=^## |\Z)', text, re.M | re.S):
        head = re.match(r'## (.*?)\s*\(`([^`]+)`\)', entry)
        if head:
            entries.append((head.group(2), head.group(1), card_line(entry, '为什么被排除'), entry.strip()))
    return entries


def squash(text):
    return re.sub(r'[^a-z0-9%s]' % CJK, '', text.lower())


def named_excluded(entries, query):
    """Excluded Skills the query calls by name, however it is spaced ("super design" is superdesign)."""
    words = re.findall(r'[a-z0-9%s]+' % CJK, query.lower())
    runs = {''.join(words[i:j]) for i in range(len(words)) for j in range(i + 1, min(len(words), i + 7) + 1)}
    return [e for e in entries if {squash(e[0]), squash(re.sub(r'\(.*?\)', '', e[1]))} & runs]


REJECTED = '实测后不推荐安装 / Tested and NOT recommended:'


def skills_search(args):
    index, excluded = skills_library(args.refresh)
    named = named_excluded(excluded_entries(excluded), args.query)
    for slug, _name, reason, _entry in named:
        say('! %s: %s\n  %s\n  Full verdict and replacements: skills get %s\n' % (slug, REJECTED.rstrip(':'), reason, slug))
    rows = skills_filter(by_category(index, args.cat, 'cat'), args)
    hits = rank(rows, args.query, [(3, lambda r: r['slug'].replace('-', ' ') + ' ' + r['card'].split('\n', 1)[0]),
                                   (3, lambda r: card_line(r['card'], 'Keywords')),
                                   (2, lambda r: ' '.join(card_section(r['card'], 'Best for'))),
                                   (1, lambda r: r['summary'] + ' ' + r['stack']),
                                   (1, lambda r: r['cat'].replace('-', ' '))],
                boost=lambda r: {'S': 1.25, 'A': 1.12}.get(r['tier'], 1.0))
    if named and not hits:
        return 0

    def line(row):
        card, flags = row['card'], card_line(row['card'], 'Flags')
        return '%s  [%s · Tier %s · %s★ · %s]  %s%s%s\n   %s\n   避坑 / avoid: %s' % (
            row['slug'], row['cat'], row['tier'], row['stars'], card_line(card, 'License') or 'license unknown', row['stack'],
            '' if flags in ('', 'none') else '  ⚑ ' + flags, '  · 60fps recording' if row['compare'] == 'gpu60' else '',
            cut(' '.join(card_section(card, 'Summary')) or row['summary'], 100),
            cut('；'.join(card_section(card, 'Avoid')) or row['caveat'], 80))
    code = show(hits, len(index), args, 'Skill', line)
    if not code:
        say('\nNext: skills get <slug1,slug2,...> (test verdict, best for, avoid)')
    return code


def skills_get(args):
    rows, excluded = skills_library(args.refresh)
    cards = {r['slug']: r['card'] for r in rows if r['card']}
    rejected = {e[0]: e[3] for e in excluded_entries(excluded)}
    slugs = list(dict.fromkeys(clean_slug(s) for item in args.slugs for s in csv(item)))
    if not slugs:
        raise Failure('Give at least one slug from `skills search`.')
    found = [cards[s].strip() if s in cards else REJECTED + '\n\n' + rejected[s] for s in slugs if s in cards or s in rejected]
    if found:
        say('\n\n---\n\n'.join(found))
    unknown = [s for s in slugs if s not in cards and s not in rejected]
    if unknown:
        raise Failure('\n'.join(str(missing('Skill', s, list(cards) + list(rejected))) for s in unknown))
    return 0


def skills_excluded(args):
    _rows, excluded = skills_library(args.refresh)
    entries = excluded_entries(excluded)
    hits = named_excluded(entries, args.query) or rank(entries, args.query, [(3, lambda e: e[0] + ' ' + e[1]), (1, lambda e: e[3])])
    if not hits:
        say('"%s" is not on the excluded list (%d entries).' % (args.query, len(entries)))
        return 1
    if len(hits) == 1:
        say(REJECTED + '\n\n' + hits[0][3])
        return 0
    say('%d of %d excluded Skills. %s' % (len(hits), len(entries), REJECTED))
    for slug, _name, reason, _entry in hits:
        say('- %s: %s' % (slug, reason))
    return 0


FACTS_EN = (('需自备 API', 'bring your own API key'), ('需付费生成素材', 'paid asset generation'), ('需本地 Blender/GPU', 'needs local Blender or a GPU'),
            ('非商用/需授权', 'non-commercial, or ask for a license'), ('限 macOS', 'macOS only'), ('需点名调用', 'must be called by name'),
            ('需要 GPU 加速', 'needs a GPU'), ('未检出', 'no license file found'), ('自定义协议', 'custom license, read it first'), ('、', ', '))


def in_english(text):
    """A License or Flags value for an English reader; the Chinese notes in brackets are left out."""
    for zh, en in FACTS_EN:
        text = text.replace(zh, en)
    return re.sub(r'\([^)]*[%s][^)]*\)' % CJK, '', text).strip()


BOARD_MAX = 12                                 # the page shows 12 cards and drops the rest without a word
BOARD_TEXT = {'--title': 60, '--summary': 180, 'a reason': 140, 'a tag': 24}      # longer text is cut off on the page


def board_text(value, label):
    text = ' '.join((value or '').split())
    if len(text) > BOARD_TEXT[label]:
        raise Failure('%s is %d characters; the page shows %d. Shorten: %s' % (label, len(text), BOARD_TEXT[label], cut(text, 60)))
    return text


def skills_board(args):
    """Check every pick against the library, then print the link and the facts to quote beside it."""
    rows, excluded = skills_library(args.refresh)
    known = {r['slug']: r for r in rows if r['card']}
    rejected = {e[0]: e[2] for e in excluded_entries(excluded)}
    picks, problems = {}, []
    for item in args.pick:
        slug, _, reason = item.partition('=')
        slug, reason = slug.strip(), board_text(reason, 'a reason')
        if slug in rejected:
            problems.append('%s was tested and excluded (%s); pick a replacement from `skills get %s`.' % (slug, rejected[slug], slug))
        elif slug not in known:
            problems.append(str(missing('Skill', slug, list(known))))
        elif slug in picks:
            problems.append('%s is picked twice.' % slug)
        elif not reason or '|' in reason:
            problems.append('%s needs a reason without "|": --pick \'%s=why it fits this user\'' % (slug, slug))
        else:
            picks[slug] = reason
    if len(args.pick) > BOARD_MAX:
        problems.append('%d picks; the page shows at most %d.' % (len(args.pick), BOARD_MAX))
    if problems:
        raise Failure('No link made:\n' + '\n'.join('- ' + p for p in problems))
    title, summary = board_text(args.title, '--title'), board_text(args.summary, '--summary')
    tags = [board_text(t, 'a tag') for t in csv(args.tags)]
    if not title or not summary:
        raise Failure('--title and --summary need text.')
    if len(tags) > 6:
        raise Failure('%d tags; the page shows at most 6.' % len(tags))
    fields = [('q', title), ('s', summary), ('w', '|'.join(picks.values()))] + ([('tags', ','.join(tags))] if tags else [])
    say('%s%s/skills/?pick=%s&%s' % (BASE, prefix(args.lang), ','.join(picks),
                                    '&'.join('%s=%s' % (k, urllib.parse.quote(v, safe='')) for k, v in fields)))
    say('')
    for n, slug in enumerate(picks, 1):
        row, told = known[slug], in_english if args.lang == 'en' else str
        flags, terms = told(card_line(row['card'], 'Flags')), told(card_line(row['card'], 'License'))
        say('#%d %s · Tier %s · %s★ · %s%s' % (n, slug, row['tier'], row['stars'], terms or 'license unknown',
                                              '' if flags in ('', 'none') else ' · ⚑ ' + flags))
    return 0


# ---------------------------------------------------------------- market (live)

# alias -> (tool, help, positional or None, {flag: (tool argument, type or choices or True for a switch)})
APP_FILTERS = {'--category': ('category', str), '--store': ('store', ('ios', 'play')), '--rev-min': ('rev_min', float),
               '--rev-max': ('rev_max', float), '--age-max': ('age_max_days', int), '--small-team': ('small_team', True),
               '--offset': ('offset', int), '--limit': ('limit', int)}
NICHE_FILTERS = {'--category': ('category', str), '--store': ('store', ('ios', 'play')), '--min-rev': ('min_rev', float),
                 '--all-ages': ('all_ages', True), '--sort': ('sort', str), '--offset': ('offset', int), '--limit': ('limit', int)}
MARKET = {
    'search': ('search_apps', 'find apps by what they do, or by name', ('query', None), APP_FILTERS),
    'list': ('list_apps', 'filter apps by numbers', None,
             dict(APP_FILTERS, **{'--pattern': ('pattern', str), '--sort': ('sort', str)})),
    'app': ('get_app', 'everything on one app (key, store link or name)', ('key', None),
            {'--sections': ('sections', str), '--check-ads': ('check_ads', True)}),
    'waves': ('list_waves', 'niches where newcomers still earn', ('q', '?'), NICHE_FILTERS),
    'wave': ('get_wave', 'one niche in full; any app key finds its niche', ('key', None), {}),
    'early': ('list_early_apps', 'new apps already earning, with no look-alike yet', ('q', '?'), NICHE_FILTERS),
    'feed': ('feed', 'what suddenly moved, and why', ('q', '?'),
             {'--day': ('day', str), '--slug': ('slug', str), '--limit': ('limit', int)}),
    'plays': ('plays', 'growth tactics distilled from real cases', ('q', '?'),
              {'--id': ('id', str), '--case-q': ('case_q', str), '--limit': ('limit', int)}),
    'reviews': ('get_reviews', 'real 1-2★ reviews of 1-10 apps (key needed)', ('keys', '+'),
                {'--max-rating': ('max_rating', int), '--days': ('days', int), '--per-app': ('per_app', int)}),
    'compare': ('compare_apps', '2-3 apps side by side (key needed)', ('keys', '+'), {}),
    'sql': ('query_sql', 'one read-only DuckDB query (key needed)', ('sql', None), {}),
}


def market_alias(args):
    tool, _help, positional, options = MARKET[args.action]
    names = ([positional[0]] if positional else []) + [target for target, _kind in options.values()]
    call = {name: getattr(args, name) for name in names if getattr(args, name) not in (None, '', False, [])}
    if positional and positional[1] == '+':                    # `reviews a b` and `reviews a,b` both work
        call['keys'] = [k.strip() for item in call['keys'] for k in item.split(',') if k.strip()]
    say(live(tool, call).strip())
    return 0


def market_call(args):
    try:
        call = json.loads(args.json_args or '{}')
    except ValueError as exc:
        raise Failure('The arguments are not valid JSON (%s). Example: market call search_apps \'{"query":"sleep","limit":5}\'' % exc)
    if not isinstance(call, dict):
        raise Failure('The arguments must be a JSON object, e.g. \'{"limit":5}\'.')
    if not re.fullmatch(r'\w+', args.tool):
        raise Failure('"%s" is not a tool name.' % args.tool)
    say(live(args.tool, call).strip())
    return 0


# ---------------------------------------------------------------- command line

def positive(value):
    if not value.isdigit() or int(value) < 1:
        raise argparse.ArgumentTypeError('must be a whole number above 0')
    return int(value)


def build_parser():
    top = argparse.ArgumentParser(prog='stringers.py', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    groups = top.add_subparsers(dest='group', metavar='<library>', required=True)

    def group(name, text):
        parser = groups.add_parser(name, help=text, description=text)
        return parser.add_subparsers(dest='action', metavar='<action>', required=True)

    def command(parent, name, func, text, *arguments, lang=False, limit=0, refresh=False, output=''):
        parser = parent.add_parser(name, help=text, description=text)
        for names, options in arguments:
            parser.add_argument(*names.split(), **options)
        if lang:
            parser.add_argument('--lang', choices=('zh', 'en'), default='zh', help='language of the text and links (default zh)')
        if limit:
            parser.add_argument('--limit', type=positive, default=limit, help='most results to print (default %d)' % limit)
        if refresh:
            parser.add_argument('--refresh', action='store_true', help='ignore the 24 h cache and download again')
        if output:
            parser.add_argument('-o', '--output', help=output)
        parser.set_defaults(func=func)

    query = ('query', {'nargs': '?', 'default': '', 'help': 'a few keywords; leave out to list from the top'})
    slug = ('slug', {'help': 'slug from the search command, or a page link'})
    cat = ('--cat', {'help': 'category name or part of it'})

    auth = group('auth', 'key and live-mode status')
    command(auth, 'status', auth_status, 'show whether a key is set up and which live door is used; never prints the key',
            ('--check', {'action': 'store_true', 'help': 'also test the connection (uses one live call)'}))

    aso = group('aso', 'App Store pages of 1,000 earning apps, plus live keyword checks')
    app_id = ('app_id', {'help': 'App Store id from `aso search`'})
    command(aso, 'search', aso_search, 'search titles, subtitles, categories, patterns and one-line verdicts',
            query, cat, lang=True, limit=10, refresh=True)
    command(aso, 'categories', aso_categories, 'categories with app counts and median revenue', lang=True, refresh=True)
    command(aso, 'get', aso_get, 'print one store-page teardown', app_id, lang=True, refresh=True)
    command(aso, 'images', aso_images, 'download screenshots 1-3 of one store page', app_id, lang=True, refresh=True,
            output='folder (default /tmp/stringers-aso/refs/<id>/)')
    command(aso, 'keywords', aso_keywords, 'live popularity, autocomplete and top rivals for up to 5 keywords (one live call)',
            ('terms', {'nargs': '+', 'help': 'comma-separated keywords'}),
            ('--country', {'default': 'us', 'help': 'store country (default us)'}), lang=True)

    flows = group('flows', 'real-device onboarding flows and paywalls')
    command(flows, 'search', flows_search, 'search apps; highest estimated revenue first among equal matches', query, cat,
            ('--max-backlash', {'type': float, 'metavar': 'PCT', 'help': 'only apps at or below this paywall-complaint share'}),
            ('--min-backlash', {'type': float, 'metavar': 'PCT', 'help': 'only apps at or above it'}),
            ('--has-paywall', {'action': 'store_true', 'help': 'only flows with a captured paywall'}),
            ('--has-pricing', {'action': 'store_true', 'help': 'only flows with readable prices'}), limit=10, refresh=True)
    command(flows, 'get', flows_get, 'print one FLOW.md: every screen with its copy and screenshot link', slug, refresh=True)
    command(flows, 'img', flows_img, 'download one screenshot', slug, ('screen', {'metavar': 'NN', 'help': 'screen number'}),
            output='file (default /tmp/stringers-flows/<slug>/<NN>.jpg)')

    styles = group('styles', '452 iOS Simulator-rendered UI design styles (DESIGN.md + 4-screen strips)')
    command(styles, 'search', styles_search, 'search all styles by layout, mood, material and reskin fit (S/A tiers first)',
            query,
            ('--skeleton', {'help': 'layout skeleton(s), comma-separated (e.g. editorial-list,timeline-tracker)'}),
            ('--mode', {'choices': ('light', 'dark'), 'help': 'filter by primary light or dark mode'}),
            ('--tier', {'help': 'craft tier(s), comma-separated (e.g. S or S,A)'}),
            ('--material', {'help': 'material keyword (e.g. paper, glass, photo-poster, illustrated)'}),
            ('--mood', {'help': 'mood keyword (e.g. calm, editorial, bold, warm)'}),
            limit=20, refresh=True)
    command(styles, 'get', styles_get, 'print or save one style DESIGN.md', slug, refresh=True, output='file to write')
    command(styles, 'ref', styles_ref, 'download one 4-screen reference strip', slug, lang=True, refresh=True,
            output='file (default /tmp/stringers-styles/<slug>.jpg)')
    command(styles, 'sheet', styles_sheet, 'build a 4-screen contact sheet (PNG + HTML) for 1-20 candidate slugs',
            ('slugs', {'nargs': '+', 'help': '1-20 style slugs, comma- or space-separated'}),
            ('--no-png', {'action': 'store_true', 'help': 'skip headless Chrome PNG render and write HTML + strips only'}),
            lang=True, refresh=True, output='folder (default /tmp/stringers-styles/sheet/)')

    pricing = group('pricing', '5,500+ earning apps real IAP pricing benchmarks (US USD)')
    command(pricing, 'search', pricing_search, 'search peers and compute P25/Median/P75 subscription benchmarks', query, cat,
            ('--store', {'choices': ('ios', 'googleplay'), 'help': 'filter by store'}),
            ('--explicit-only', {'action': 'store_true', 'help': 'only apps with an explicit billing period (not raw IAP only)'}),
            limit=12, refresh=True)
    command(pricing, 'categories', pricing_categories, 'list niches/categories with app counts and median monthly/annual prices',
            limit=30, refresh=True)

    brands = group('brands', 'DESIGN.md files in the style of well-known brands')
    command(brands, 'search', brands_search, 'search brand names and categories', query, limit=10, refresh=True)
    command(brands, 'get', brands_get, 'print or save one DESIGN.md', slug, lang=True, refresh=True, output='file to write')
    command(brands, 'ref', brands_ref, 'download the picture with 4 example screens', slug, lang=True,
            output='file (default /tmp/stringers-brands/<slug>-<lang>.jpg)')

    playbooks = group('playbooks', 'how-to guides for indie apps, with real figures')
    command(playbooks, 'list', playbooks_list, 'every playbook by category', cat, lang=True, refresh=True)
    command(playbooks, 'grep', playbooks_grep, 'rank playbooks for a question (Chinese and English words both work)',
            ('query', {'help': '2-5 short keywords'}), cat, lang=True, limit=5, refresh=True)
    command(playbooks, 'read', playbooks_read, 'key takeaways and outline, or one section', slug,
            ('--section', {'help': 'print the section whose heading matches this word'}),
            ('--full', {'action': 'store_true', 'help': 'print everything (35-65 KB)'}), lang=True, refresh=True)

    motion = group('motion', '60fps motions with SwiftUI and Expo source')
    command(motion, 'search', motion_search, 'search names, categories and gestures', query, lang=True, limit=10, refresh=True)
    command(motion, 'get', motion_get, 'save the source files and a still, print the preview link', slug, lang=True, refresh=True,
            output='folder (default /tmp/stringers-motion/)')

    ads = group('ads', 'promo-video teardowns: TikTok, Reels, Meta (live)')
    command(ads, 'search', ads_search, 'search promo videos (one live call)', query,
            ('--platform', {'choices': ('all', 'meta', 'tiktok', 'instagram'), 'default': 'all'}),
            ('--track', {'choices': ('all', 'ads', 'social'), 'default': 'all', 'help': 'paid ads, social posts, or both'}),
            ('--boost-only', {'action': 'store_true', 'help': 'only posts that look paid or boosted'}), lang=True, limit=5)
    command(ads, 'get', ads_get, 'print one teardown (one live call)', ('ad_id', {'help': 'ad_id from `ads search`'}), lang=True)

    skills = group('skills', 'open-source design Skills, each tested with and without')
    command(skills, 'search', skills_search, 'search tested Skills by the job; hard limits go in the options', query, cat,
            ('--stack', {'metavar': 'A,B', 'help': "the project's stack, e.g. next.js,tailwind or swiftui: leaves out Skills tied to another framework"}),
            ('--tier', {'metavar': 'S,A', 'help': 'only these test tiers (S, A, B)'}),
            ('--commercial', {'action': 'store_true', 'help': 'only licenses that allow commercial use (MIT, Apache, BSD, ISC, CC0, CC-BY)'}),
            ('--free', {'action': 'store_true', 'help': 'leave out Skills that need your own API key or paid generation'}),
            ('--gpu60', {'action': 'store_true', 'help': 'only Skills with a 60fps recording on the site'}),
            ('--without', {'metavar': 'A,B', 'help': 'leave out Skills whose stack or flags name these, e.g. blender,mcp'}),
            limit=10, refresh=True)
    command(skills, 'get', skills_get, 'print test cards, or why a Skill was rejected',
            ('slugs', {'nargs': '+', 'metavar': 'slug', 'help': 'one or more slugs, comma or space separated'}), refresh=True)
    command(skills, 'excluded', skills_excluded, 'Skills tested and turned down, with the reason', query, refresh=True)
    command(skills, 'board', skills_board, 'check the picks and print a stringers.io comparison link',
            ('--title', {'required': True, 'help': 'the brief in one line (60 characters at most)'}),
            ('--summary', {'required': True, 'help': 'which to install first and how to choose among the rest (180 at most)'}),
            ('--pick', {'required': True, 'action': 'append', 'metavar': 'SLUG=REASON',
                        'help': 'one per Skill, best first, up to 12; the reason is 140 characters at most'}),
            ('--tags', {'default': '', 'help': 'up to 6 short comma-separated labels, e.g. "Next.js 15,Tailwind"'}), lang=True, refresh=True)

    market = group('market', 'live data on ~520k apps; each command is one live call')
    command(market, 'call', market_call, 'call any live tool by name', ('tool', {'help': 'e.g. search_apps, get_app, list_waves'}),
            ('json_args', {'nargs': '?', 'default': '{}', 'metavar': "'<json>'", 'help': 'arguments as a JSON object'}))
    for name, (tool, text, positional, options) in MARKET.items():
        arguments = []
        if positional:
            arguments.append((positional[0], {'nargs': positional[1]} if positional[1] else {}))
        for flag, (target, kind) in options.items():
            spec = {'dest': target}
            if kind is True:
                spec['action'] = 'store_true'
            elif isinstance(kind, tuple):
                spec['choices'] = kind
            else:
                spec['type'] = positive if target == 'limit' else kind
            arguments.append((flag, spec))
        command(market, name, market_alias, '%s (%s)' % (text, tool), *arguments)
    return top


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')
    args = build_parser().parse_args(argv)
    try:
        code = args.func(args)
        sys.stdout.flush()
        return code
    except Failure as exc:
        print('stringers.py: ' + redact(str(exc)), file=sys.stderr)
        return exc.code
    except HTTPFailure as exc:
        print('stringers.py: the site answered HTTP %s. Try again in a minute.' % exc.status, file=sys.stderr)
        return 2
    except BrokenPipeError:                                    # `stringers.py ... | head`
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 0


if __name__ == '__main__':
    sys.exit(main())
