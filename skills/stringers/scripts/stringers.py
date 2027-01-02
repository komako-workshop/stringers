#!/usr/bin/env python3
"""One command for every Stringers library and the live app-market API. One file, Python 3 standard library only.

    stringers.py auth status                              is a key set up, and which API door is in use (never prints the key)
    stringers.py aso search "sleep" --limit 5             1,000 App Store pages: search | categories | get | images | keywords
    stringers.py flows search "fitness" --max-backlash 25 real-device onboarding & paywalls: search | get | img
    stringers.py styles search "list schedule" --tier S   452 iOS UI styles (DESIGN.md + 4-screen strips): search | get | ref | sheet
    stringers.py pricing search "fitness"                 5,500+ apps real IAP pricing benchmarks: search | categories
    stringers.py brands search "linear"                   brand DESIGN.md files: search | get | ref
    stringers.py playbooks grep "paywall pricing"         how-to guides with real figures: list | grep | read
    stringers.py motion search "celebration"              60fps SwiftUI / Expo motions: search | get
    stringers.py ads search "sleep" --platform tiktok     promo-video teardowns: search | get
    stringers.py skills search "landing page"             tested open-source design Skills: search | get | excluded | board
    stringers.py market search "sleep sounds"             live data on 2.6M+ apps: search | app | waves | feed | plays | sql | call ...

Every command uses the unified Stringers API: the key in STRINGERS_API_KEY or ~/.config/stringers/key when there is one
(POST /mcp/call), and the zero-login trial (POST /mcp/trial/call, 50 read-only calls a day) otherwise.
Exit codes: 0 ok, 1 nothing found, 2 bad input or network, 3 a key is needed or the quota is used up.
"""
import argparse
import base64
import glob
import html as html_mod
import json
import math
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = (os.environ.get('STRINGERS_BASE_URL') or 'https://stringers.io').rstrip('/')
USER_AGENT = 'stringers-skill/1.0'            # Cloudflare answers the default Python-urllib agent with error 1010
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
    return (
        '免费领 key（约 30 秒，无需绑卡，大幅提升每日额度并解锁 1,800 万评论库 / 实时广告 / 竞品对比 / SQL）：%s\n'
        'Get a free key (~30s, no card — much higher daily quota + 18M+ reviews, live ads, comparisons & SQL): %s\n'
        '页面自带 30 秒向导，用户不懂终端也能跟着点完（手动配置则存到 ~/.config/stringers/key 并 chmod 600，或设 STRINGERS_API_KEY；不要把 key 贴进聊天）。\n'
        'The page has a guided 30s setup for non-technical users (manual path: ~/.config/stringers/key with chmod 600 or STRINGERS_API_KEY; '
        'never paste it into the chat).' % (KEY_URL['zh'], KEY_URL['en'])
    )


# ---------------------------------------------------------------- HTTP + unified API

def http(url, payload=None, key='', timeout=30):
    """GET (or POST `payload` as JSON) and return the body as bytes; retries brief 502/503/504."""
    data = json.dumps(payload, ensure_ascii=False).encode('utf-8') if payload is not None else None
    delays = (1.5, 3.0)
    for attempt in range(len(delays) + 1):
        req = urllib.request.Request(url, data=data, headers={'User-Agent': USER_AGENT})
        if data is not None:
            req.add_header('Content-Type', 'application/json')
        if key:
            req.add_unredirected_header('Authorization', 'Bearer ' + key)     # a redirect must not carry the key along
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            body = exc.read().decode('utf-8', 'replace')
            if exc.code in (502, 503, 504) and attempt < len(delays):
                time.sleep(delays[attempt])
                continue
            raise HTTPFailure(exc.code, body)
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


def write_file(path, data):
    """Write through a temp file, so a failed download never leaves half a file or clobbers a good one."""
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, suffix='.tmp')
    with os.fdopen(fd, 'wb') as f:
        f.write(data)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def live(tool, args):
    """One call to a Stringers API tool: the key's door when there is a key, the zero-login trial otherwise."""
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


def live_json(tool, args):
    """Call a Stringers API tool with `format="json"` and return the decoded dict."""
    call_args = dict(args)
    call_args['format'] = 'json'
    raw = live(tool, call_args)
    try:
        data = json.loads(raw)
    except ValueError:
        raise Failure('%s returned unexpected non-JSON output: %s' % (tool, cut(raw, 200)))
    if not isinstance(data, dict):
        raise Failure('%s returned unexpected JSON shape.' % tool)
    return data


# ---------------------------------------------------------------- shared helpers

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


def csv(value):
    return [part.strip() for part in re.split('[,，]', value or '') if part.strip()]


def show_api(items, matched, total, args, noun, line):
    """Header + compact entries returned by an API search call. Returns the exit code."""
    query = getattr(args, 'query', '') or ''
    if not items or not matched:
        say('No %s matches%s. Try fewer or broader words%s.' % (
            noun, ' "%s"' % query if query else '', ', in Chinese or English' if noun != 'flow' else ' (this index is in English)'))
        return 1
    say('%d of %d %ss%s, showing %d:' % (matched, total, noun, ' match "%s"' % query if query else '', len(items)))
    for n, row in enumerate(items, 1):
        say('%d. %s' % (n, line(row)))
    return 0


def clean_slug(value):
    """A slug, or a pasted page link that ends in one."""
    slug = re.sub(r'/?(index)?\.(md|html|jpg)$', '', value.strip().split('#')[0]).rstrip('/')
    slug = re.split(r'[/=]', slug)[-1]
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', slug):
        raise Failure('"%s" is not a valid slug. Run the matching search command to get one.' % value)
    return slug


def format_missing(kind, slug, suggestions=None):
    close = list(suggestions or [])
    return 'No %s "%s".%s' % (kind, slug, ' Did you mean: %s?' % ', '.join(close) if close else
                              ' Run the search command to find the right slug.')


def image(url_or_path):
    """Download a binary image asset (URL returned by the API); anything that is not an image is refused."""
    url = url_or_path if url_or_path.startswith(('https://', 'http://')) else BASE + url_or_path
    data = http(url)
    if not (data[:3] == b'\xff\xd8\xff' or data[:4] == b'\x89PNG' or data[8:12] == b'WEBP'):
        raise Failure('%s did not return an image.' % url_or_path)
    return data


def prefix(lang):
    return '/en' if lang == 'en' else ''


def compile_term(term):
    if re.fullmatch(r'[A-Za-z0-9]+', term):
        stem = term[:-1] + 's?' if len(term) > 3 and term[-1] in 'sS' else term
        return re.compile(r'(?<![A-Za-z0-9])' + stem, re.I)
    try:
        return re.compile(term, re.I)
    except re.error:
        return re.compile(re.escape(term), re.I)


# ---------------------------------------------------------------- auth

def auth_status(args):
    key, where = find_key()
    if key:
        say('Key: configured (%s)' % where)
        path = os.path.expanduser(where)
        if where.startswith('~') and os.name == 'posix' and os.stat(path).st_mode & 0o077:
            say('Note: other accounts on this machine can read that file. Run: chmod 600 %s' % where)
        say('API mode: formal (POST %s/mcp/call, all tools)' % BASE)
    else:
        say('Key: not configured')
        say('API mode: trial (POST %s/mcp/trial/call, 50 read-only calls a day, no login)' % BASE)
    say('All libraries (aso, flows, styles, pricing, brands, playbooks, motion, ads, skills, market) use this unified API.')
    if args.check:
        live('list_waves', {'limit': 1})
        say('Connection: ok (used one API call)')
    if not key:
        say('\n' + key_help())
    return 0


# ---------------------------------------------------------------- aso

def aso_link(app_id, lang):
    return 'https://stringers.io%s/aso/?app=%s' % (prefix(lang), app_id)


def aso_search(args):
    data = live_json('search_aso_apps', {'q': args.query, 'cat': args.cat or '', 'lang': args.lang, 'limit': args.limit})
    if data.get('error'):
        raise Failure(data['error'])
    code = show_api(data.get('items') or [], data.get('matched', 0), data.get('total', 0), args, 'app',
                    lambda a: '%s  %s  [%s]  %s★ (%s)  %s\n   %s | %s\n   %s\n   %s' % (
                        a['id'], money(a.get('rev')), a.get('cat', ''), a.get('rat', ''),
                        format(int(a.get('ratn') or 0), ','), a.get('tone', ''),
                        a.get('title', ''), a.get('sub', ''), cut(a.get('one', ''), 140),
                        ', '.join(a.get('plays') or [])))
    if not code:
        say('\nNext: aso get <id> (teardown) · aso images <id> (slides 1-3)')
    return code


def aso_categories(args):
    data = live_json('search_aso_apps', {'lang': args.lang, 'categories_only': True})
    for row in data.get('categories') or []:
        say('%4d  %s  (median $%s/mo est.)' % (row['count'], row['category'], format(int(row.get('median_rev') or 0), ',')))
    return 0


def aso_fetch_app(app_id, args):
    app_id = re.sub(r'^(ios_|id)', '', app_id.strip())
    if not app_id.isdigit():
        raise Failure('"%s" is not an App Store id (digits only, as printed by `aso search`).' % app_id)
    data = live_json('get_aso_app', {'app_id': app_id, 'lang': args.lang})
    if data.get('error'):
        raise Failure('App %s is not among the store pages in this library. Find one with `aso search`, '
                      'or look it up live with `market app ios_%s`.' % (app_id, app_id))
    return app_id, data


def aso_get(args):
    app_id, data = aso_fetch_app(args.app_id, args)
    say('Store page with all screenshots: %s\n' % (data.get('page_url') or aso_link(app_id, args.lang)))
    say((data.get('report') or '').strip())
    return 0


def aso_images(args):
    app_id, data = aso_fetch_app(args.app_id, args)
    urls = data.get('slide_urls') or []
    if not urls:
        raise Failure('The teardown of %s lists no slide images. See %s' % (app_id, aso_link(app_id, args.lang)))
    folder = args.output or os.path.join('/tmp/stringers-aso/refs', app_id)
    for n, url in enumerate(urls[:3], 1):
        ext = os.path.splitext(url.split('?')[0])[1].lower()
        path = os.path.join(folder, 'slide_%d%s' % (n, ext if ext in ('.jpg', '.jpeg', '.png', '.webp') else '.jpg'))
        write_file(path, image(url))
        say(path)
    say('Reference: %s' % (data.get('page_url') or aso_link(app_id, args.lang)))
    return 0


def aso_keywords(args):
    terms = [t.strip() for t in ' '.join(args.terms).split(',') if t.strip()]
    if not 1 <= len(terms) <= 5:
        raise Failure('Give 1 to 5 keywords separated by commas, e.g. "sleep tracker,snore recorder".')
    say(live('check_aso_keywords', {'terms': ','.join(terms), 'country': args.country.lower(), 'lang': args.lang}).strip())
    return 0


# ---------------------------------------------------------------- flows

def flows_search(args):
    call = {'q': args.query, 'category': args.cat or '', 'limit': args.limit}
    if args.max_backlash is not None:
        call['max_backlash'] = args.max_backlash
    if args.min_backlash is not None:
        call['min_backlash'] = args.min_backlash
    if args.has_paywall:
        call['has_paywall'] = True
    if args.has_pricing:
        call['has_pricing'] = True
    data = live_json('query_flows', call)
    if data.get('error'):
        raise Failure(data['error'])
    code = show_api(data.get('items') or [], data.get('matched', 0), data.get('total', 0), args, 'flow',
                    lambda r: '%s  %s  [%s]\n   %s · %s screens · paywall %s · backlash %s\n   %s%s' % (
                        r['slug'], r.get('name', ''), r.get('category_en', ''), money(r.get('mrr_usd')), r.get('screens', ''),
                        'at screen ' + r['main_paywall'] if r.get('main_paywall') else 'not captured',
                        r['backlash_pct'] + '%' if r.get('backlash_pct') else 'n/a', r.get('pricing') or 'no visible pricing',
                        '  (%s)' % r['flags'] if r.get('flags') else ''))
    if not code:
        say('\nbacklash = share of the app\'s 1-2★ reviews that complain about paywall, trial or charges.'
            '\nNext: flows get <slug> (screen-by-screen table) · flows img <slug> <NN> (one screenshot)')
    return code


def flows_get(args):
    slug = clean_slug(args.slug)
    data = live_json('get_flow_card', {'slug': slug})
    if data.get('error'):
        raise Failure(format_missing('flow', slug, data.get('suggestions')))
    say((data.get('card') or '').strip())
    return 0


def flows_img(args):
    slug = clean_slug(args.slug)
    if not re.fullmatch(r'\d{1,2}', args.screen):
        raise Failure('The screen number is the # column of `flows get %s`, e.g. 06.' % slug)
    screen = args.screen.zfill(2)
    data = live_json('get_flow_card', {'slug': slug})
    if data.get('error'):
        raise Failure(format_missing('flow', slug, data.get('suggestions')))
    images = {str(it.get('screen', '')).zfill(2): it.get('url', '') for it in (data.get('images') or [])}
    url = images.get(screen)
    if not url:
        raise Failure('No screenshot %s for "%s". `flows get %s` lists the screens it has.' % (screen, slug, slug))
    path = args.output or '/tmp/stringers-flows/%s/%s.jpg' % (slug, screen)
    write_file(path, image(url))
    say(path)
    return 0


# ---------------------------------------------------------------- styles

def styles_url(slug, lang='zh'):
    return 'https://stringers.io%s/styles/?s=%s' % (prefix(lang), slug)


def styles_pick_url(slugs, lang='zh'):
    return 'https://stringers.io%s/styles/?pick=%s' % (prefix(lang), ','.join(slugs))


def styles_search(args):
    call = {'q': args.query, 'limit': args.limit}
    for k, v in (('skeleton', args.skeleton), ('mode', args.mode), ('tier', args.tier),
                 ('material', args.material), ('mood', args.mood)):
        if v:
            call[k] = v
    data = live_json('query_styles', call)
    if data.get('error'):
        raise Failure(data['error'])
    code = show_api(data.get('items') or [], data.get('matched', 0), data.get('total', 0), args, 'style',
                    lambda r: '%s  [%s · %s (%s) · %s]  %s\n   %s · %s · %s\n   %s' % (
                        r['slug'], r.get('tier', ''), r.get('mode', ''), r.get('variants', ''), r.get('accent', ''),
                        r.get('skeleton', ''), r.get('mood', ''), r.get('material', ''), r.get('typeface', ''),
                        cut(r.get('reskin_fits', ''), 160)))
    if not code:
        say('\nNext: styles sheet <slug1,slug2,...> (4-screen contact sheet) · styles get <slug> [-o DESIGN.md] · styles ref <slug>')
    return code


def styles_get(args):
    slug = clean_slug(args.slug)
    data = live_json('get_styles', {'slugs': slug, 'include_refs': False})
    items = data.get('items') or []
    if not items or not items[0].get('card'):
        raise Failure(format_missing('style', slug, (data.get('suggestions') or {}).get(slug)))
    card = items[0]['card']
    if args.output:
        write_file(args.output, card.encode('utf-8'))
        say(args.output)
    else:
        say(card.strip())
    return 0


def _download_style_media(item, prefer_quad=False):
    """Download either ('strip', bytes) from item['ref_url'] or ('quad', [(name, bytes), ...]) from item['screen_urls']."""
    ref_url = item.get('ref_url') or ''
    screen_urls = item.get('screen_urls') or []

    def load_strip():
        if not ref_url:
            return None
        return 'strip', image(ref_url)

    def load_quad():
        if not screen_urls:
            return None
        out = []
        for idx, u in enumerate(screen_urls, 1):
            base = os.path.splitext(os.path.basename(urllib.parse.urlsplit(u).path))[0]
            role = base.rsplit('-', 1)[-1] if '-' in base else str(idx)
            out.append((role, image(u)))
        return 'quad', out

    for loader in ((load_quad, load_strip) if prefer_quad else (load_strip, load_quad)):
        res = loader()
        if res is not None:
            return res
    raise Failure('No reference image available for style "%s".' % item.get('slug', ''))


def styles_ref(args):
    slug = clean_slug(args.slug)
    data = live_json('get_styles', {'slugs': slug, 'include_refs': True})
    items = data.get('items') or []
    if not items:
        raise Failure(format_missing('style', slug, (data.get('suggestions') or {}).get(slug)))
    kind, payload = _download_style_media(items[0], prefer_quad=False)
    if kind == 'strip':
        path = args.output or '/tmp/stringers-styles/%s.jpg' % slug
        write_file(path, payload)
        say(path)
    else:
        folder = args.output or '/tmp/stringers-styles/%s' % slug
        if folder.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
            folder = os.path.splitext(folder)[0]
        os.makedirs(folder, exist_ok=True)
        for name, img_bytes in payload:
            p = os.path.join(folder, '%s-%s.webp' % (slug, name))
            write_file(p, img_bytes)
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
    data = live_json('get_styles', {'slugs': ','.join(slugs), 'include_refs': True})
    if data.get('missing'):
        s = data['missing'][0]
        raise Failure(format_missing('style', s, (data.get('suggestions') or {}).get(s)))
    by_slug = {it['slug']: it for it in (data.get('items') or [])}

    out_dir = args.output or '/tmp/stringers-styles/sheet'
    refs_dir = os.path.join(out_dir, 'refs')
    os.makedirs(refs_dir, exist_ok=True)

    cards_html = []
    saved = []
    for n, slug in enumerate(slugs, 1):
        item = by_slug.get(slug)
        if not item:
            raise Failure(format_missing('style', slug))
        kind, payload = _download_style_media(item, prefer_quad=True)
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
                mime = 'image/webp' if sbytes[8:12] == b'WEBP' else 'image/png' if sbytes[:4] == b'\x89PNG' else 'image/jpeg'
                imgs.append('<img src="data:%s;base64,%s" alt="%s %s">' % (mime, b64, html_mod.escape(slug), sname))
            media_html = '<div class="quad">%s</div>' % ''.join(imgs)
        row = item.get('meta') or {}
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
        env = dict(os.environ, TMPDIR='/tmp') if os.path.isdir('/tmp') else None
        try:
            res = subprocess.run(cmd, capture_output=True, timeout=30, env=env)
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
        row['key'], row['name'], ' / '.join(cat_bits) or 'Other', row.get('store', ''), row.get('confidence', ''),
        money(row.get('rev_usd')), price_str, (' · ' + ' · '.join(extra)) if extra else '')


def pricing_search(args):
    call = {'q': args.query, 'cat': args.cat or '', 'store': args.store or '',
            'explicit_only': bool(args.explicit_only), 'limit': args.limit}
    data = live_json('search_pricing', call)
    if data.get('error'):
        raise Failure(data['error'])
    items = data.get('items') or []
    matched = data.get('matched', 0)
    if not items or not matched:
        say('No pricing matches%s. Try broader Chinese/English keywords or check `pricing categories`.' % (
            ' "%s"' % args.query if args.query else ''))
        return 1
    explicit_count = data.get('explicit_count', 0)
    say('%d of %d apps%s (%d with explicit billing period):' % (
        matched, data.get('total', 0), ' match "%s"' % args.query if args.query else '', explicit_count))
    stats = data.get('stats') or {}
    if explicit_count:
        say('Benchmarks (US USD, explicit-period apps in this match):')
        for key, label in (('weekly', 'Weekly  '), ('monthly', 'Monthly '), ('yearly', 'Annual  '), ('lifetime', 'Lifetime')):
            st = stats.get(key) or {}
            n = st.get('n') or 0
            if n >= 3:
                say('  %s (n=%3d): P25 $%.2f · Median $%.2f · P75 $%.2f' % (label, n, st['p25'], st['median'], st['p75']))
            elif n > 0:
                vals = st.get('values') or ([st['median']] if st.get('median') is not None else [])
                say('  %s (n=%3d): %s' % (label, n, ', '.join('$%.2f' % v for v in vals)))
        mult = stats.get('annual_monthly_multiple') or {}
        if (mult.get('n') or 0) >= 3:
            say('  Annual/Monthly multiple (n=%d): Median %.1fx (P25 %.1fx · P75 %.1fx)' % (
                mult['n'], mult['median'], mult['p25'], mult['p75']))
        if args.query and len(args.query.split()) > 1 and not args.cat and matched >= 40:
            say('  (tip: multi-word queries match broadly across categories; add --cat <category> from `pricing categories` for tighter category benchmarks)')
        say('')
    say('Showing top %d:' % len(items))
    for n, row in enumerate(items, 1):
        say('%d. %s' % (n, pricing_line(row)))
    say('\nconfidence: verified_flows (real-device paywall) > verified_appres (audited) > explicit_iap_title (store title states period) > raw_iap_only (period not inferred).')
    return 0


def pricing_categories(args):
    data = live_json('search_pricing', {'categories_only': True})
    cats = data.get('categories') or []
    ranked = cats[:args.limit]
    say('%d categories across %d priced apps (showing top %d):' % (len(cats), data.get('total', 0), len(ranked)))
    for row in ranked:
        mo_s = '$%.2f/mo' % row['monthly_median'] if row.get('monthly_median') is not None else 'n/a'
        yr_s = '$%.2f/yr' % row['yearly_median'] if row.get('yearly_median') is not None else 'n/a'
        say('%4d (%3d explicit)  %-22s  median %s · %s' % (
            row['count'], row.get('explicit', 0), row['category'], mo_s, yr_s))
    return 0


# ---------------------------------------------------------------- brands

def brands_search(args):
    data = live_json('search_brands', {'q': args.query, 'limit': args.limit})
    code = show_api(data.get('items') or [], data.get('matched', 0), data.get('total', 0), args, 'brand',
                    lambda b: '%s  %s  [%s]' % (
                        b['slug'], b.get('name', ''), ' / '.join(filter(None, (b.get('zh'), b.get('en'))))))
    if not code:
        say('\nSearch covers brand names and categories. Next: brands get <slug> (DESIGN.md) · brands ref <slug> (4 example screens)')
    return code


def brands_get(args):
    slug = clean_slug(args.slug)
    data = live_json('get_brand', {'slug': slug, 'lang': args.lang})
    if data.get('error'):
        raise Failure(format_missing('brand', slug, data.get('suggestions')))
    md = data.get('design_md') or ''
    if args.output:
        write_file(args.output, md.encode('utf-8'))
        say(args.output)
    else:
        say(md.strip())
    return 0


def brands_ref(args):
    slug = clean_slug(args.slug)
    data = live_json('get_brand', {'slug': slug, 'lang': args.lang})
    if data.get('error'):
        raise Failure(format_missing('brand', slug, data.get('suggestions')))
    ref_url = data.get('ref_url') or ''
    if not ref_url:
        raise Failure('No reference image available for brand "%s".' % slug)
    path = args.output or '/tmp/stringers-brands/%s-%s.jpg' % (slug, args.lang)
    write_file(path, image(ref_url))
    say(path)
    return 0


# ---------------------------------------------------------------- playbooks

def playbook_url(slug, lang):
    return 'https://stringers.io%s/playbooks/%s/' % (prefix(lang), slug)


def playbooks_list(args):
    data = live_json('search_playbooks', {'cat': args.cat or '', 'lang': args.lang, 'list_all': True})
    if data.get('error'):
        raise Failure(data['error'])
    rows = data.get('items') or []
    groups = {}
    for row in rows:
        groups.setdefault(row.get('category', ''), []).append(row)
    say('%d playbooks' % len(rows))
    for category, items in groups.items():
        say('\n%s (%d)' % (category, len(items)))
        for row in items:
            say('  %s  %s' % (row['slug'], row.get('title', '')))
    return 0


def playbooks_grep(args):
    data = live_json('search_playbooks', {'q': args.query, 'cat': args.cat or '', 'lang': args.lang, 'limit': args.limit})
    if data.get('error'):
        raise Failure(data['error'])
    code = show_api(data.get('items') or [], data.get('matched', 0), data.get('total', 0), args, 'playbook',
                    lambda r: '%s  [%s]\n   %s\n   %s\n   %s' % (
                        r['slug'], r.get('category', ''), r.get('title', ''),
                        cut(r.get('description', ''), 220), r.get('url') or playbook_url(r['slug'], args.lang)))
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
    data = live_json('read_playbook', {'slug': slug, 'lang': args.lang, 'full': True})
    if data.get('error'):
        raise Failure(format_missing('playbook', slug, data.get('suggestions')))
    text = data.get('content') or ''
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
    say('\nWeb page with charts, link it in the answer: %s' % (data.get('url') or playbook_url(slug, args.lang)))
    return code


# ---------------------------------------------------------------- motion

MOTION_GPU_CATEGORIES = {'shader_material', 'ai_orb_living'}
MOTION_GPU_SLUG_RE = re.compile(
    r'(?:shader|metal|particle|nebula|orb|liquid-glass|aurora|mesh|prism|ember|neon|pow|glow|smoke|flame)', re.I
)
MOTION_WIDGET_CATEGORIES = {'action_buttons', 'controls_nav', 'menus_sheets', 'numbers_pricing', 'card_layout'}
MOTION_INTENT_MAP = (
    (re.compile(r'打卡|完成|提交|保存|成功|庆祝|对勾|finish|complete|submit|save|confirm|success|celebrat|check', re.I),
     ('confirm', 'button')),
    (re.compile(r'等待|加载|思考|请求|loading|wait|think|sonar|shimmer|pulse|progress', re.I),
     ('pulse', 'loading')),
    (re.compile(r'余额|数字|涨|跌|价格|金额|计数|统计|balance|number|count|price|chart|metric|roll', re.I),
     ('drum', 'number')),
    (re.compile(r'左滑|侧滑|滑动|删除|置顶|抽屉|弹窗|菜单|swipe|delete|drawer|sheet|modal|menu|toast', re.I),
     ('swipe', 'sheet')),
    (re.compile(r'发送|消息|聊天|纸飞机|send|message|chat|plane', re.I),
     ('send',)),
    (re.compile(r'书架|卡片|叠卡|翻转|3d|shelf|card|wallet|flip|deck|book', re.I),
     ('card',)),
    (re.compile(r'搜索|筛选|切换|网格|列表|search|filter|toggle|grid|list|tab', re.I),
     ('morph', 'tab')),
)


def motion_link(slug, lang):
    return 'https://stringers.io%s/motion/?m=%s' % (prefix(lang), slug)


def motion_profile(row):
    """Classify renderer sensitivity (spring/geometry vs gpu/shader) and stage footprint (widget vs showcase)."""
    cat = str(row.get('category') or '').strip().lower()
    tier = str(row.get('tier') or '').strip().lower()
    slug = str(row.get('slug') or '').strip().lower()
    if row.get('uses_gpu') is not None:
        needs_gpu = bool(row['uses_gpu'])
    else:
        needs_gpu = (cat in MOTION_GPU_CATEGORIES) or bool(MOTION_GPU_SLUG_RE.search(slug))
    renderer = 'gpu/shader' if needs_gpu else 'spring/geometry'
    footprint = 'widget' if (tier == 'essential' or cat in MOTION_WIDGET_CATEGORIES) else 'showcase'
    return renderer, footprint


def extract_motion_summary(src):
    """Pull readable spring parameters, renderer imports, and haptic cues from a motion demo file."""
    if not src:
        return {}
    springs = []
    seen = set()
    patterns = (
        (r'\.spring\(\s*response:\s*([^,\)]+),\s*dampingFraction:\s*([^\)]+)\)', lambda m: 'response=%s, z=%s' % (m.group(1).strip(), m.group(2).strip())),
        (r'\.interpolatingSpring\(\s*stiffness:\s*([^,\)]+),\s*damping:\s*([^\)]+)\)', lambda m: 'k=%s, c=%s' % (m.group(1).strip(), m.group(2).strip())),
        (r'\bwithSpring\([^,]+,\s*\{([^}]{1,90})\}', lambda m: 'withSpring({%s})' % re.sub(r'\s+', ' ', m.group(1).strip())),
        (r'\bspring\(\s*[^,\)]+,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*\)', lambda m: 'spring(%s, %s)' % (m.group(1), m.group(2))),
    )
    for pat, fmt in patterns:
        for m in re.finditer(pat, src):
            item = fmt(m)
            if item not in seen:
                seen.add(item)
                springs.append(item)
            if len(springs) >= 5:
                break
        if len(springs) >= 5:
            break
    renderer_notes = []
    if '@shopify/react-native-skia' in src:
        renderer_notes.append('Skia')
    if 'Metal' in src or 'colorEffect' in src or 'layerEffect' in src:
        renderer_notes.append('Metal/Shader')
    if 'react-native-reanimated' in src:
        renderer_notes.append('Reanimated')
    if 'expo-haptics' in src or 'UIImpactFeedbackGenerator' in src or 'sensoryFeedback' in src:
        renderer_notes.append('Haptics')
    return {'springs': springs, 'uses': renderer_notes}


def expand_motion_queries(query):
    """Map everyday Chinese/English UI task phrasing to ordered catalog fallback terms."""
    q = (query or '').strip()
    if not q:
        return ()
    out = []
    for rx, fallbacks in MOTION_INTENT_MAP:
        if rx.search(q):
            for fb in (fallbacks if isinstance(fallbacks, tuple) else (fallbacks,)):
                if fb.lower() not in q.lower() and fb not in out:
                    out.append(fb)
    return tuple(out)


def expand_motion_query(query):
    """Return the first catalog fallback term for everyday UI task phrasing, or empty string."""
    cands = expand_motion_queries(query)
    return cands[0] if cands else ''


def _filter_motion_items(items, no_gpu, fit):
    if not (no_gpu or fit):
        return list(items)
    filtered = []
    for r in items:
        renderer, footprint = motion_profile(r)
        if no_gpu and renderer == 'gpu/shader':
            continue
        if fit and footprint != fit:
            continue
        filtered.append(r)
    return filtered


def motion_search(args):
    call = {'q': args.query, 'limit': args.limit}
    if getattr(args, 'category', None):
        call['category'] = args.category
    if getattr(args, 'stack', None):
        call['stack'] = args.stack
    no_gpu = bool(getattr(args, 'no_gpu', False))
    fit = getattr(args, 'fit', None)
    if no_gpu:
        call['no_gpu'] = True
    if no_gpu or fit:
        call['limit'] = max(args.limit * 3, 30)
    data = live_json('query_motions', call)
    filtered = _filter_motion_items(data.get('items') or [], no_gpu, fit)
    matched = len(filtered) if (no_gpu or fit) else data.get('matched', 0)
    fallback_used = ''
    if not filtered and args.query:
        for fb in expand_motion_queries(args.query):
            fb_call = dict(call, q=fb)
            fb_data = live_json('query_motions', fb_call)
            fb_filtered = _filter_motion_items(fb_data.get('items') or [], no_gpu, fit)
            if fb_filtered:
                data = fb_data
                filtered = fb_filtered
                matched = len(fb_filtered) if (no_gpu or fit) else fb_data.get('matched', len(fb_filtered))
                fallback_used = fb
                break
    items = filtered[:args.limit]
    if fallback_used:
        say('(no exact match for "%s"; showing intent matches for "%s")' % (args.query, fallback_used))

    def fmt_row(r):
        renderer, footprint = motion_profile(r)
        return '%s  %s  [%s]\n   %s · %s · %s · %s · %s%s\n   %s' % (
            r['slug'], r.get('en') if args.lang == 'en' else r.get('title', ''), r.get('category', ''),
            r.get('tier', ''), r.get('gesture', ''), r.get('stacks', ''),
            renderer, footprint,
            ' · playable preview' if str(r.get('interactive')) == '1' else '',
            r.get('preview_url_en' if args.lang == 'en' else 'preview_url') or motion_link(r['slug'], args.lang))

    code = show_api(items, matched, data.get('total', 0), args, 'motion', fmt_row)
    if not code:
        say('\nNext: motion get <slug> (saves the SwiftUI / Expo source, still, and extracted spring summary)')
    return code


def motion_get(args):
    slug = clean_slug(args.slug)
    call = {'slug': slug, 'lang': args.lang}
    if getattr(args, 'stack', None):
        call['stack'] = args.stack
    if getattr(args, 'max_line_len', 0):
        call['max_line_len'] = args.max_line_len
    data = live_json('get_motion', call)
    if data.get('error'):
        raise Failure(format_missing('motion', slug, data.get('suggestions')))
    row = data.get('meta') or {}
    renderer, footprint = motion_profile(row or {'slug': slug})
    say('%s  [%s] · %s · %s · %s · %s' % (
        row.get('en') if args.lang == 'en' else row.get('title', slug),
        row.get('category', ''), row.get('tier', ''), row.get('gesture', ''), renderer, footprint))
    say('Preview: %s' % (data.get('preview_url') or motion_link(slug, args.lang)))
    folder = args.output or '/tmp/stringers-motion'
    code_map = data.get('code') or {}
    combined_springs, combined_uses = [], []
    for stack, ext, label in (('swiftui', '.swift', 'SwiftUI'), ('expo', '.tsx', 'Expo')):
        src = code_map.get(stack)
        if src:
            path = os.path.join(folder, slug + ext)
            raw = src.encode('utf-8')
            write_file(path, raw)
            say('%s source: %s (%d lines)' % (label, path, raw.count(b'\n') + 1))
            summary = extract_motion_summary(src)
            for sp in summary.get('springs') or []:
                if sp not in combined_springs:
                    combined_springs.append(sp)
            for u in summary.get('uses') or []:
                if u not in combined_uses:
                    combined_uses.append(u)
    if combined_uses:
        say('Uses: %s' % ', '.join(combined_uses))
    if combined_springs:
        say('Springs: %s' % ' ; '.join(combined_springs[:5]))
    poster_url = data.get('poster_url') or ''
    if poster_url:
        try:
            path = os.path.join(folder, slug + '.webp')
            write_file(path, image(poster_url))
            say('Still: %s' % path)
        except (Failure, HTTPFailure):
            pass                                               # the source is what matters
    return 0


# ---------------------------------------------------------------- ads

def ads_search(args):
    call = {'platform': args.platform, 'track': args.track, 'limit': args.limit, 'lang': args.lang}
    if args.query:
        call['q'] = args.query
    if getattr(args, 'kind', None) and args.kind != 'all':
        call['kind'] = args.kind
    if getattr(args, 'category', None):
        call['category'] = args.category
    if getattr(args, 'sort', None) and args.sort != 'smart':
        call['sort'] = args.sort
    if args.boost_only:
        call['boost_only'] = True
    if getattr(args, 'small_acct', False):
        call['small_acct_only'] = True
    if getattr(args, 'worth', False):
        call['worth_only'] = True
    say(live('search_ad_plays', call).strip())
    return 0


def ads_get(args):
    ad_id = args.ad_id.strip()
    if not re.fullmatch(r'[a-z]_[\w-]+', ad_id):
        raise Failure('"%s" is not an ad id. `ads search` prints them as ad_id=o_… / c_… / p_….' % ad_id)
    say(live('get_ad_teardown', {'ad_id': ad_id, 'lang': args.lang}).strip())
    return 0


# ---------------------------------------------------------------- skills

REJECTED = '实测后不推荐安装 / Tested and NOT recommended:'
FACTS_EN = (('需自备 API', 'bring your own API key'), ('需付费生成素材', 'paid asset generation'), ('需本地 Blender/GPU', 'needs local Blender or a GPU'),
            ('非商用/需授权', 'non-commercial, or ask for a license'), ('限 macOS', 'macOS only'), ('需点名调用', 'must be called by name'),
            ('需要 GPU 加速', 'needs a GPU'), ('未检出', 'no license file found'), ('自定义协议', 'custom license, read it first'), ('、', ', '))


def in_english(text):
    """A License or Flags value for an English reader; the Chinese notes in brackets are left out."""
    for zh, en in FACTS_EN:
        text = text.replace(zh, en)
    return re.sub(r'\([^)]*[%s][^)]*\)' % CJK, '', text).strip()


def skills_search(args):
    tiers = {w.upper() for w in csv(args.tier)}
    if tiers - {'S', 'A', 'B'}:
        raise Failure('--tier takes S, A or B, e.g. --tier S,A')
    call = {'q': args.query, 'limit': args.limit}
    for k, v in (('cat', args.cat), ('stack', args.stack), ('tier', args.tier), ('without', args.without)):
        if v:
            call[k] = v
    for k, v in (('commercial', args.commercial), ('free', args.free), ('gpu60', args.gpu60)):
        if v:
            call[k] = True
    data = live_json('search_skills', call)
    if data.get('error'):
        raise Failure(data['error'])
    named = data.get('named_excluded') or []
    for ex in named:
        say('! %s: %s\n  %s\n  Full verdict and replacements: skills get %s\n' % (
            ex['slug'], REJECTED.rstrip(':'), ex.get('reason', ''), ex['slug']))
    items = data.get('items') or []
    if named and not items:
        return 0

    def line(row):
        flags = row.get('flags', '')
        return '%s  [%s · Tier %s · %s★ · %s]  %s%s%s\n   %s\n   避坑 / avoid: %s' % (
            row['slug'], row.get('cat', ''), row.get('tier', ''), row.get('stars', ''),
            row.get('license') or 'license unknown', row.get('stack', ''),
            '' if flags in ('', 'none') else '  ⚑ ' + flags,
            '  · 60fps recording' if row.get('compare') == 'gpu60' else '',
            cut(row.get('summary', ''), 100), cut(row.get('caveat', ''), 80))

    code = show_api(items, data.get('matched', 0), data.get('total', 0), args, 'Skill', line)
    if not code:
        say('\nNext: skills get <slug1,slug2,...> (test verdict, best for, avoid)')
    return code


def skills_get(args):
    slugs = list(dict.fromkeys(clean_slug(s) for item in args.slugs for s in csv(item)))
    if not slugs:
        raise Failure('Give at least one slug from `skills search`.')
    data = live_json('get_skills', {'slugs': ','.join(slugs), 'include_media': False})
    by_slug = {it['slug']: it for it in (data.get('items') or [])}
    rej = {e['slug']: e for e in (data.get('excluded') or [])}
    found = []
    for s in slugs:
        if s in by_slug and by_slug[s].get('card'):
            found.append(by_slug[s]['card'].strip())
        elif s in rej:
            found.append(REJECTED + '\n\n' + (rej[s].get('raw') or rej[s].get('reason', '')))
    if found:
        say('\n\n---\n\n'.join(found))
    unknown = data.get('missing') or [s for s in slugs if s not in by_slug and s not in rej]
    if unknown:
        sugg = data.get('suggestions') or {}
        raise Failure('\n'.join(format_missing('Skill', s, sugg.get(s)) for s in unknown))
    return 0


def skills_excluded(args):
    data = live_json('list_excluded_skills', {'q': args.query})
    items = data.get('items') or []
    total = data.get('total', 0)
    if not items:
        say('"%s" is not on the excluded list (%d entries).' % (args.query, total))
        return 1
    if len(items) == 1 and args.query:
        say(REJECTED + '\n\n' + (items[0].get('raw') or items[0].get('reason', '')))
        return 0
    say('%d of %d excluded Skills. %s' % (len(items), total, REJECTED))
    for e in items:
        say('- %s: %s' % (e['slug'], e.get('reason', '')))
    return 0


BOARD_MAX = 12                                 # the page shows 12 cards and drops the rest without a word
BOARD_TEXT = {'--title': 60, '--summary': 180, 'a reason': 140, 'a tag': 24}      # longer text is cut off on the page


def board_text(value, label):
    text = ' '.join((value or '').split())
    if len(text) > BOARD_TEXT[label]:
        raise Failure('%s is %d characters; the page shows %d. Shorten: %s' % (label, len(text), BOARD_TEXT[label], cut(text, 60)))
    return text


def skills_board(args):
    """Check every pick against the API, then print the link and the facts to quote beside it."""
    raw_pairs = [(item.partition('=')[0].strip(), item.partition('=')[2]) for item in args.pick]
    unique_slugs = list(dict.fromkeys(s for s, _ in raw_pairs if s))
    data = live_json('get_skills', {'slugs': ','.join(unique_slugs[:20]), 'include_media': False}) if unique_slugs else {}
    known = {it['slug']: it for it in (data.get('items') or [])}
    rejected = {e['slug']: e.get('reason', '') for e in (data.get('excluded') or [])}
    sugg = data.get('suggestions') or {}
    picks, problems = {}, []
    for slug, raw_reason in raw_pairs:
        reason = board_text(raw_reason, 'a reason')
        if slug in rejected:
            problems.append('%s was tested and excluded (%s); pick a replacement from `skills get %s`.' % (slug, rejected[slug], slug))
        elif slug not in known:
            problems.append(format_missing('Skill', slug, sugg.get(slug)))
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
        flags, terms = told(row.get('flags', '')), told(row.get('license', ''))
        say('#%d %s · Tier %s · %s★ · %s%s' % (n, slug, row.get('tier', ''), row.get('stars', ''),
                                              terms or 'license unknown', '' if flags in ('', 'none') else ' · ⚑ ' + flags))
    return 0


# ---------------------------------------------------------------- market (live)

# alias -> (tool, help, positional or None, {flag: (tool argument, type or choices or True for a switch)})
APP_FILTERS = {'--category': ('category', str), '--store': ('store', ('ios', 'play')), '--rev-min': ('rev_min', float),
               '--rev-max': ('rev_max', float), '--age-max': ('age_max_days', int), '--small-team': ('small_team', True),
               '--keywords': ('keywords', str), '--scope': ('scope', ('meta', 'name', 'all')),
               '--offset': ('offset', int), '--limit': ('limit', int)}
NICHE_FILTERS = {'--category': ('category', str), '--store': ('store', ('ios', 'play')), '--min-rev': ('min_rev', float),
                 '--all-ages': ('all_ages', True), '--sort': ('sort', str), '--offset': ('offset', int), '--limit': ('limit', int)}
MARKET = {
    'search': ('search_apps', 'find apps by meaning or fuzzy name (use list --keywords for exact grep)', ('query', None), APP_FILTERS),
    'list': ('list_apps', 'grep apps by keywords/pattern (scope=meta|name|all) and filter by numbers', None,
             dict(APP_FILTERS, **{'--pattern': ('pattern', str), '--sort': ('sort', str)})),
    'app': ('get_app', 'everything on one app (key, store link or name)', ('key', None),
            {'--sections': ('sections', str), '--check-ads': ('check_ads', True)}),
    'waves': ('list_waves', 'niches where newcomers still earn', ('q', '?'), NICHE_FILTERS),
    'wave': ('get_wave', 'one niche in full; any app key finds its niche', ('key', None), {}),
    'early': ('list_early_apps', 'new apps already earning, with no look-alike yet', ('q', '?'), NICHE_FILTERS),
    'feed': ('feed', 'what suddenly moved, and why', ('q', '?'),
             {'--day': ('day', str), '--slug': ('slug', str), '--offset': ('offset', int), '--limit': ('limit', int)}),
    'plays': ('plays', 'growth plays and real acquisition cases (q searches both)', ('q', '?'),
              {'--id': ('id', str), '--case-q': ('case_q', str), '--case-key': ('case_key', str),
               '--offset': ('offset', int), '--limit': ('limit', int)}),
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
            parser.add_argument('--refresh', action='store_true', help='accepted for compatibility (API responses are always live)')
        if output:
            parser.add_argument('-o', '--output', help=output)
        parser.set_defaults(func=func)

    query = ('query', {'nargs': '?', 'default': '', 'help': 'a few keywords; leave out to list from the top'})
    slug = ('slug', {'help': 'slug from the search command, or a page link'})
    cat = ('--cat', {'help': 'category name or part of it'})

    auth = group('auth', 'key and API-mode status')
    command(auth, 'status', auth_status, 'show whether a key is set up and which API door is used; never prints the key',
            ('--check', {'action': 'store_true', 'help': 'also test the connection (uses one API call)'}))

    aso = group('aso', 'App Store pages of 1,000 earning apps, plus live keyword checks')
    app_id = ('app_id', {'help': 'App Store id from `aso search`'})
    command(aso, 'search', aso_search, 'search titles, subtitles, categories, patterns and one-line verdicts',
            query, cat, lang=True, limit=10, refresh=True)
    command(aso, 'categories', aso_categories, 'categories with app counts and median revenue', lang=True, refresh=True)
    command(aso, 'get', aso_get, 'print one store-page teardown', app_id, lang=True, refresh=True)
    command(aso, 'images', aso_images, 'download screenshots 1-3 of one store page', app_id, lang=True, refresh=True,
            output='folder (default /tmp/stringers-aso/refs/<id>/)')
    command(aso, 'keywords', aso_keywords, 'live popularity, autocomplete and top rivals for up to 5 keywords (one API call)',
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
    command(motion, 'search', motion_search, 'search names, categories, gestures and UI intents', query,
            ('--category', {'help': 'filter by motion category'}),
            ('--stack', {'help': 'filter by stack (swiftui or expo)'}),
            ('--fit', {'choices': ('widget', 'showcase'), 'help': 'filter by stage footprint (widget = control/card, showcase = full-screen hero)'}),
            ('--no-gpu', {'action': 'store_true', 'help': 'keep only spring/geometry motions that port cleanly without Skia or Metal shaders'}),
            lang=True, limit=10, refresh=True)
    command(motion, 'get', motion_get, 'save the source files and a still, print the preview link and spring summary', slug,
            ('--stack', {'help': 'stack(s) to fetch: swiftui, expo, or swiftui,expo (default both)'}),
            ('--max-line-len', {'type': int, 'default': 0, 'help': 'cap each source line length (0 = full)'}),
            lang=True, refresh=True, output='folder (default /tmp/stringers-motion/)')

    ads = group('ads', 'promo-video and photo-carousel teardowns: TikTok, Reels, Meta')
    command(ads, 'search', ads_search, 'search promo videos and photo carousels (one API call)',
            ('query', {'nargs': '?', 'default': '', 'help': 'search keywords (optional when using --kind or --category)'}),
            ('--platform', {'choices': ('all', 'meta', 'tiktok', 'instagram'), 'default': 'all'}),
            ('--track', {'choices': ('all', 'ads', 'social'), 'default': 'all', 'help': 'paid ads, social posts, or both'}),
            ('--kind', {'choices': ('all', 'video', 'photo'), 'default': 'all', 'help': 'all, video, or photo (TikTok carousels, organic + boosted)'}),
            ('--category', {'help': 'app category filter'}),
            ('--sort', {'choices': ('smart', 'plays', 'like_rate', 'days', 'rev'), 'default': 'smart'}),
            ('--boost-only', {'action': 'store_true', 'help': 'only posts that look paid or boosted'}),
            ('--small-acct', {'action': 'store_true', 'help': 'only accounts under 10k followers'}),
            ('--worth', {'action': 'store_true', 'help': 'only teardowns judged worth copying'}), lang=True, limit=5)
    command(ads, 'get', ads_get, 'print one teardown (one API call)', ('ad_id', {'help': 'ad_id from `ads search`'}), lang=True)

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

    market = group('market', 'live data on 2.6M+ apps; each command is one API call')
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
