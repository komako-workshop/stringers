#!/usr/bin/env python3
"""Search and read the 54 Stringers Playbooks - hands-on guides for indie app builders via the Stringers API.

    python3 research.py grep "付费墙 硬墙 软墙"                # rank playbooks by title, slug, category and description
    python3 research.py grep "hard paywall|freemium" --cat monetization --limit 5
    python3 research.py list                                  # the 6 pillars; add --cat growth for titles + slugs
    python3 research.py read hard-vs-soft-paywall-placement   # key takeaways + section outline (Chinese)
    python3 research.py read hard-vs-soft-paywall-placement --lang en --section "hard paywall"
    python3 research.py read hard-vs-soft-paywall-placement --full

Uses the unified Stringers API (`search_playbooks` / `read_playbook` via POST /mcp/call with STRINGERS_API_KEY
or ~/.config/stringers/key, else zero-login trial POST /mcp/trial/call). Standard library only.
The file keeps its historical name: this track used to serve the research reports that the playbooks replaced
(https://stringers.io/research/ now redirects to /playbooks/).
"""
import argparse
import difflib
import json
import math
import os
import re
import shutil
import ssl
import subprocess
import sys
import urllib.error
import urllib.request

BASE = (os.environ.get('STRINGERS_PLAYBOOKS_BASE') or os.environ.get('STRINGERS_RESEARCH_BASE')
        or os.environ.get('STRINGERS_BASE_URL') or 'https://stringers.io').rstrip('/')
PREFIX = {'zh': '/playbooks/', 'en': '/en/playbooks/'}
USER_AGENT = 'stringers-skill/1.13 (+https://stringers.io)'
KEY_ENV = ('STRINGERS_API_KEY', 'STRINGER_KEY')
KEY_FILES = ('~/.config/stringers/key', '~/.config/stringer/key')

TITLE_FIELDS = ('slug', 'title', 'alt_title')
CAT_FIELDS = ('category', 'alt_category')
DESC_FIELDS = ('description', 'alt_description')
SEARCH_FIELDS = TITLE_FIELDS + CAT_FIELDS + DESC_FIELDS
W_TITLE, W_DESC, W_CAT, W_PARTIAL = 3.0, 1.0, 0.5, 0.4
CJK = r'\u3400-\u9fff'


class FetchError(Exception):
    def __init__(self, message, code=2):
        super().__init__(message)
        self.code = code


def key_help():
    return ('免费领 key(约 30 秒):https://stringers.io/start.html#key\n'
            'Get a free key (about 30 seconds): https://stringers.io/en/start.html#key\n'
            '存到本机 ~/.config/stringers/key 并 chmod 600(或 export STRINGERS_API_KEY),不要把 key 贴进聊天。')


def die(message, code=2):
    print('research.py: ' + message, file=sys.stderr)
    sys.exit(code)


# ---------------------------------------------------------------- unified API

def find_key():
    sources = [os.environ.get(name, '') for name in KEY_ENV]
    for path in KEY_FILES:
        try:
            with open(os.path.expanduser(path), encoding='utf-8', errors='replace') as f:
                sources.append(f.read())
        except OSError:
            pass
    for raw in sources:
        raw = raw.strip().strip('\'"')
        if not raw:
            continue
        found = re.search(r'/mcp/([^/\s?#\'"]+)', raw) or re.search(r'\b(wt_[\w-]+)', raw)
        key = found.group(1) if found else raw
        if re.fullmatch(r'[\x21-\x7e]+', key):
            return key
    return ''


def post_json(url, payload, key=''):
    body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(url, data=body, headers={'User-Agent': USER_AGENT, 'Content-Type': 'application/json'})
    if key:
        req.add_unredirected_header('Authorization', 'Bearer ' + key)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as exc:
        body_txt = exc.read().decode('utf-8', 'replace')[:400]
        if exc.code in (401, 403):
            raise FetchError('HTTP %d: %s\n%s' % (exc.code, body_txt, key_help()), 3)
        if exc.code == 429:
            if re.search(r'too many calls|per[- ]minute|每分钟', body_txt, re.I):
                raise FetchError('Too many calls this minute; wait a minute and retry once.\n' + body_txt, 3)
            raise FetchError('Daily quota used up (HTTP 429).\n%s\n[server] %s' % (key_help(), body_txt), 3)
        raise FetchError('HTTP %d from %s: %s' % (exc.code, url, body_txt))
    except urllib.error.URLError as exc:
        curl = shutil.which('curl')
        if not curl or not isinstance(getattr(exc, 'reason', None), ssl.SSLError):
            raise FetchError('cannot reach %s (%s)' % (url, exc.reason))
        def q(v):
            return '"%s"' % v.replace('\\', '\\\\').replace('"', '\\"')
        cfg = ['url = ' + q(url), 'user-agent = ' + q(USER_AGENT), 'header = "Content-Type: application/json"',
               'data-raw = ' + q(body.decode('utf-8')), 'write-out = "\\n%{http_code}"']
        if key:
            cfg.append('header = ' + q('Authorization: Bearer ' + key))
        out = subprocess.run([curl, '-sSL', '--max-time', '30', '-K', '-'],
                             input='\n'.join(cfg).encode('utf-8'), capture_output=True)
        if out.returncode != 0:
            raise FetchError('cannot reach %s (%s)' % (url, out.stderr.decode('utf-8', 'replace').strip()))
        text, _, status = out.stdout.rpartition(b'\n')
        if int(status) >= 400:
            raise FetchError('HTTP %s from %s' % (status.decode('ascii', 'replace'), url))
        return text.decode('utf-8', 'replace')


def api_call(tool, args):
    key = find_key()
    url = BASE + ('/mcp/call' if key else '/mcp/trial/call')
    raw = post_json(url, {'tool': tool, 'args': dict(args, format='json')}, key)
    try:
        return json.loads(raw)
    except ValueError:
        raise FetchError('unexpected non-JSON response from %s' % tool)


def other(lang):
    return 'en' if lang == 'zh' else 'zh'


def page_url(slug, lang):
    return '%s%s%s/' % (BASE, PREFIX[lang], slug)


def load_index(lang='zh', refresh=False):
    data = api_call('search_playbooks', {'lang': lang, 'list_all': True})
    if data.get('error'):
        raise FetchError(data['error'])
    rows = []
    for row in data.get('items') or []:
        r = dict(row)
        for field in ('title', 'category', 'description', 'alt_title', 'alt_category', 'alt_description'):
            r.setdefault(field, '')
        rows.append(r)
    return rows


def cat_label(row):
    return ' / '.join(filter(None, (row.get('category'), row.get('alt_category'))))


def filter_cat(rows, cat):
    if not cat:
        return rows
    needle = cat.lower()
    for probe in (needle, needle.rstrip('s')):
        hits = [r for r in rows if probe and any(probe in r.get(f, '').lower() for f in CAT_FIELDS)]
        if hits:
            return hits
    cats = []
    for row in rows:
        if cat_label(row) not in cats:
            cats.append(cat_label(row))
    die('no category matches "%s". Categories: %s' % (cat, '; '.join(cats)))


# ---------------------------------------------------------------- grep

def split_terms(pattern):
    terms, buf, depth, escaped = [], '', 0, False
    for ch in pattern:
        if escaped:
            buf, escaped = buf + ch, False
        elif ch == '\\':
            buf, escaped = buf + ch, True
        elif ch in '([':
            buf, depth = buf + ch, depth + 1
        elif ch in ')]':
            buf, depth = buf + ch, max(0, depth - 1)
        elif depth == 0 and (ch == '|' or ch.isspace()):
            terms.append(buf)
            buf = ''
        else:
            buf += ch
    terms.append(buf)
    seen, out = set(), []
    for term in terms:
        if term and term.lower() not in seen:
            seen.add(term.lower())
            out.append(term)
    return out


def compile_term(term):
    if re.fullmatch(r'[A-Za-z0-9]+', term):
        stem = term[:-1] + 's?' if len(term) > 3 and term[-1] in 'sS' else term
        return re.compile(r'(?<![A-Za-z0-9])' + stem, re.I)
    try:
        return re.compile(term, re.I)
    except re.error:
        return re.compile(re.escape(term), re.I)


def term_weight(rx, row):
    weight = 0.0
    if any(rx.search(row.get(f, '')) for f in TITLE_FIELDS) or rx.search(row.get('slug', '').replace('-', ' ')):
        weight += W_TITLE
    if any(rx.search(row.get(f, '')) for f in DESC_FIELDS):
        weight += W_DESC
    if any(rx.search(row.get(f, '')) for f in CAT_FIELDS):
        weight += W_CAT
    if weight:
        weight += 0.1 * min(5, sum(len(rx.findall(row.get(f, ''))) for f in SEARCH_FIELDS))
    return weight


def cjk_pieces(term, rows):
    corpus = '\n'.join(row.get(f, '') for row in rows for f in SEARCH_FIELDS)
    pieces = []
    for run in re.findall('[%s]+' % CJK, term):
        i = 0
        while i < len(run) - 1:
            for size in range(min(6, len(run) - i), 1, -1):
                if run[i:i + size] in corpus:
                    pieces.append(run[i:i + size])
                    i += size
                    break
            else:
                i += 1
    return pieces


def search(rows, pattern):
    scores = [0.0] * len(rows)
    queue = [(term, False) for term in split_terms(pattern)]
    pieces = []
    while queue:
        term, is_piece = queue.pop(0)
        weights = [term_weight(compile_term(term), row) for row in rows]
        df = sum(1 for w in weights if w)
        if not df:
            if not is_piece and re.search('[%s]{3,}' % CJK, term):
                found = cjk_pieces(term, rows)
                pieces += found
                queue += [(piece, True) for piece in found]
            continue
        idf = math.log(1 + len(rows) / df)
        for i, w in enumerate(weights):
            scores[i] += idf * (W_PARTIAL * min(w, 1.0) if is_piece else w)
    ranked = sorted((i for i, s in enumerate(scores) if s > 0), key=lambda i: (-scores[i], i))
    return [(rows[i], scores[i]) for i in ranked], pieces


def cmd_grep(args):
    rows = filter_cat(load_index(args.lang, args.refresh), args.cat)
    hits, pieces = search(rows, args.pattern)
    if not hits:
        print('No playbook matches "%s". Try 2-4 shorter keywords in Chinese or English '
              '(e.g. "付费墙 paywall"), or run `list` to browse the categories.' % args.pattern)
        return 1
    shown = hits[:args.limit]
    print('%d of %d playbooks match "%s"%s - top %d:\n' % (
        len(hits), len(rows), args.pattern, ' in "%s"' % args.cat if args.cat else '', len(shown)))
    if pieces:
        print('(no playbook contains the whole phrase; matched its pieces: %s - '
              'space-separated keywords rank better)\n' % ' '.join(pieces))
    for n, (row, score) in enumerate(shown, 1):
        print('%d. %s  [%s]  score %.1f' % (n, row['slug'], cat_label(row), score))
        print('   %s' % ' | '.join(filter(None, (row['title'], row['alt_title']))))
        print('   %s' % row['description'])
        print('   zh: %s\n   en: %s\n' % (page_url(row['slug'], 'zh'), page_url(row['slug'], 'en')))
    print('Next: python3 %s read <slug> [--lang en] [--section <keyword>]  -> the steps, real figures and examples.'
          % os.path.basename(sys.argv[0]))
    return 0


# ---------------------------------------------------------------- list

def cmd_list(args):
    rows = load_index(args.lang, args.refresh)
    if args.cat:
        hits = filter_cat(rows, args.cat)
        print('%d playbooks in "%s":\n' % (len(hits), args.cat))
        for row in hits:
            print('%s\n   %s' % (row['slug'], ' | '.join(filter(None, (row['title'], row['alt_title'])))))
        return 0
    cats = {}
    for row in rows:
        cats.setdefault(cat_label(row), []).append(row)
    print('%d Stringers playbooks, %d categories:\n' % (len(rows), len(cats)))
    for label, items in cats.items():
        print('%-3d %s' % (len(items), label))
    print('\nlist --cat <category>   -> every title + slug in one category (zh or en name, substring ok)')
    print('grep "<keywords>"       -> rank playbooks for a question')
    return 0


# ---------------------------------------------------------------- read

def split_frontmatter(text):
    meta = {}
    match = re.match(r'---\n(.*?)\n---\n', text, re.S)
    if match:
        for line in match.group(1).split('\n'):
            key, _, value = line.partition(':')
            meta[key.strip()] = value.strip().strip('"')
        text = text[match.end():]
    return meta, text


def headings(body):
    out = []
    for n, line in enumerate(body.split('\n')):
        match = re.match(r'(#{2,4}) +(.*)', line)
        if match:
            out.append((n, len(match.group(1)), match.group(2).strip()))
    return out


def section_span(heads, idx, total):
    start, level = heads[idx][0], heads[idx][1]
    for line_no, lvl, _title in heads[idx + 1:]:
        if lvl <= level:
            return start, line_no
    return start, total


def outline(heads):
    return '\n'.join('%s%s' % ('  ' * (lvl - 2), title) for _n, lvl, title in heads if lvl <= 3)


def cmd_read(args):
    slug = re.sub(r'/?index\.md$', '', args.slug.strip()).rstrip('/').split('/')[-1]
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', slug):
        die('invalid slug "%s" - run `grep` or `list --cat` to get one' % args.slug)
    data = api_call('read_playbook', {'slug': slug, 'lang': args.lang, 'full': True})
    if data.get('error'):
        close = data.get('suggestions') or []
        total = data.get('total') or 54
        die('unknown slug "%s" (the library is now the %d playbooks; earlier research-report slugs were retired).%s '
            'Run `grep "<keywords>"` to find the right one.' % (
                slug, total, ' Did you mean: %s?' % ', '.join(close) if close else ''))
    meta, body = split_frontmatter(data.get('content') or '')
    lines = body.split('\n')
    heads = headings(body)
    page = page_url(slug, args.lang)
    code = 0

    print(' | '.join(filter(None, ('Stringers Playbook', meta.get('category'), meta.get('published_at'), slug))))
    if args.full:
        print(body.strip())
    elif args.outline:
        print(lines[0] if lines and lines[0].startswith('# ') else '# ' + meta.get('title', slug))
        print('\n' + outline(heads))
    elif args.section:
        rx = compile_term(args.section)
        matched = [i for i, h in enumerate(heads) if rx.search(h[2])]
        picked = [i for i in matched if heads[i][1] <= 3] or matched
        note = ''
        if not picked:
            tops = [i for i, h in enumerate(heads) if h[1] == 2]
            counts = [(len(rx.findall('\n'.join(lines[slice(*section_span(heads, i, len(lines)))]))), -i) for i in tops]
            if counts and max(counts)[0] > 0:
                picked = [-max(counts)[1]]
                note = '(no heading matches "%s"; showing the section that mentions it most)\n' % args.section
        if not picked:
            print('No section mentions "%s". Sections:\n\n%s' % (args.section, outline(heads)))
            code = 1
        else:
            print(lines[0] + '\n' if lines and lines[0].startswith('# ') else '', end='')
            print(note, end='')
            covered = -1
            for i in picked:
                start, end = section_span(heads, i, len(lines))
                if start < covered:
                    continue
                covered = end
                print('\n'.join(lines[start:end]).strip() + '\n')
    else:
        end = section_span(heads, 0, len(lines))[1] if heads else len(lines)
        print('\n'.join(lines[:end]).strip())
        rest = [h for h in heads[1:] if h[1] <= 3]
        if rest:
            print('\n---\nMore sections (read one with --section "<keyword>", everything with --full):\n')
            print(outline(rest))
    print('\n---\nWeb page with charts & screenshots (link this in your answer): %s' % page)
    print('%s: %s' % ('中文版' if args.lang == 'en' else 'English', page_url(slug, other(args.lang))))
    return code


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')
    ap = argparse.ArgumentParser(
        description='Search and read the 54 Stringers Playbooks for indie app builders via the Stringers API.',
        epilog='Typical use: grep "<keywords>" -> read <slug> -> answer with its steps and figures, link the web page.')
    sub = ap.add_subparsers(dest='cmd')

    g = sub.add_parser('grep', help='rank playbooks by keyword / regex over title, slug, category and description')
    g.add_argument('pattern', help='regex ("付费墙|paywall") or space-separated keywords, case-insensitive')
    g.add_argument('--cat', help='limit to a category (zh or en, substring)')
    g.add_argument('--limit', type=int, default=10, help='max results (default 10)')
    g.set_defaults(func=cmd_grep)

    ls = sub.add_parser('list', help='category overview, or every playbook in --cat')
    ls.add_argument('--cat', help='category (zh or en, substring)')
    ls.set_defaults(func=cmd_list)

    r = sub.add_parser('read', help='print a playbook: key takeaways + outline by default')
    r.add_argument('slug')
    r.add_argument('--section', help='only the section(s) whose heading matches this keyword / regex')
    r.add_argument('--full', action='store_true', help='the whole playbook (35-65 KB)')
    r.add_argument('--outline', action='store_true', help='only the section headings')
    r.set_defaults(func=cmd_read)

    for p in (g, ls, r):
        p.add_argument('--lang', choices=('zh', 'en'), default='zh',
                       help='zh = /playbooks/ (default), en = /en/playbooks/: language of the index, text and links')
        p.add_argument('--refresh', action='store_true', help='accepted for compatibility (API responses are always live)')
    args = ap.parse_args()
    if not args.cmd:
        ap.print_help()
        return 2
    try:
        code = args.func(args)
        sys.stdout.flush()
        return code
    except FetchError as exc:
        die(str(exc), exc.code)
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 0


if __name__ == '__main__':
    sys.exit(main())
