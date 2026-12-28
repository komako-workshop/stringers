#!/usr/bin/env python3
"""Neighbours, pick board and export for App icons drawn as SVG. Standard library + headless Chrome.

    icon-kit.py neighbors --search "cat food scanner" -o design/icon/neighbors    # real icons a user would see next to it
    icon-kit.py neighbors "Food & Drink" -o design/icon/neighbors     # or: top-earning apps in a category
    icon-kit.py board design/icon                                     # board.json + *.svg -> index.html + sheet.png
    icon-kit.py export design/icon/final/icon.svg --dark design/icon/final/icon-dark.svg \\
        --xcode App/Assets.xcassets/AppIcon.appiconset                # or: --expo assets/icon

An icon SVG is 1024x1024, square and full-bleed, with top-level <g id="background">, <g id="..."> layers.
"""
import argparse
import base64
import glob
import html
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from concurrent.futures import ThreadPoolExecutor

SVG = 'http://www.w3.org/2000/svg'
ET.register_namespace('', SVG)
ET.register_namespace('xlink', 'http://www.w3.org/1999/xlink')
LOOKUP = 'https://itunes.apple.com/lookup?country=us&id='
SEARCH = 'https://itunes.apple.com/search?country=us&entity=software&limit=%d&term=%s'

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stringers  # noqa: E402  unified Stringers API client


def find_chrome():
    for name in ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser'):
        if shutil.which(name):
            return shutil.which(name)
    home = os.path.expanduser('~')
    paths = ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
             '/Applications/Chromium.app/Contents/MacOS/Chromium',
             '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge']
    for cache in ('.cache/ms-playwright', 'Library/Caches/ms-playwright'):
        for exe in ('chrome', 'chrome-headless-shell', 'Chromium', 'Google Chrome for Testing'):
            paths += sorted(glob.glob(os.path.join(home, cache, '**', exe), recursive=True), reverse=True)
    return next((p for p in paths if os.path.isfile(p) and os.access(p, os.X_OK)), None)


def shoot(chrome, page, png, w, h, transparent=False):
    if not chrome:
        sys.exit('error: no Chrome / Chromium found. Install Google Chrome, or run `npx playwright install chromium`, '
                 'or pass --chrome PATH')
    with tempfile.TemporaryDirectory(dir='/tmp' if os.path.isdir('/tmp') else None) as tmp:     # Chrome aborts on a long profile path
        src = os.path.join(tmp, 'page.html')
        with open(src, 'w', encoding='utf-8') as f:
            f.write(page)
        cmd = [chrome, '--headless', '--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1',
               '--force-color-profile=srgb', '--window-size=%d,%d' % (max(w, 600), h + 200), '--user-data-dir=' + os.path.join(tmp, 'p'),
               '--screenshot=' + os.path.abspath(png)]
        if transparent:
            cmd.append('--default-background-color=00000000')
        for last in (False, True):       # Chrome sometimes dies or hangs at start-up on a busy machine
            try:
                code = subprocess.run(cmd + ['file://' + src], timeout=90, stdout=subprocess.DEVNULL,
                                      stderr=subprocess.DEVNULL, env=dict(os.environ, TMPDIR=tmp)).returncode
            except subprocess.TimeoutExpired:
                code = 'timeout'
            if code == 0 and os.path.exists(png):
                break
            if last:
                sys.exit('error: %s could not render %s (%s). Run the same command again.' % (chrome, png, code))
    crop(png, w, h, transparent)         # the headless viewport is shorter than the window, so shoot larger and cut


# ---------------------------------------------------------------- PNG: App Store Connect rejects an alpha channel

def png_info(path):
    with open(path, 'rb') as f:
        head = f.read(26)
    return struct.unpack('>II', head[16:24]) + (head[25],)      # width, height, color type (2 = RGB, 6 = RGBA)


def crop(path, w, h, alpha):
    """Keep the top-left w x h pixels and drop the alpha channel unless asked not to."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            im.convert('RGBA' if alpha else 'RGB').crop((0, 0, w, h)).save(path)
        return
    except ImportError:
        pass                             # same result in plain Python, a few seconds slower
    full, _, ctype = png_info(path)
    bpp = {2: 3, 6: 4}[ctype]
    with open(path, 'rb') as f:
        data, pos, idat = f.read(), 8, b''
    while pos < len(data):
        n, kind = struct.unpack('>I4s', data[pos:pos + 8])
        if kind == b'IDAT':
            idat += data[pos + 8:pos + 8 + n]
        pos += n + 12
    stride = full * bpp
    raw, prev, out, keep = zlib.decompress(idat), bytearray(stride), bytearray(), 4 if alpha else 3
    for y in range(h):
        f, row = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride if f else 0):
            a, b, c = (row[i - bpp] if i >= bpp else 0), prev[i], (prev[i - bpp] if i >= bpp else 0)
            if f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                a = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
            row[i] = (row[i] + (b if f == 2 else (a + b) // 2 if f == 3 else a)) & 255
        line = bytearray(b'\xff' * (w * keep))
        for c in range(min(keep, bpp)):
            line[c::keep] = row[c:w * bpp:bpp]
        out += b'\0' + line
        prev = row

    def chunk(kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6 if alpha else 2, 0, 0, 0))
                + chunk(b'IDAT', zlib.compress(bytes(out), 9)) + chunk(b'IEND', b''))


# ---------------------------------------------------------------- SVG

def lint(path):
    """Problems that make an icon unshippable, whatever it looks like."""
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as e:
        return ['is not valid XML: %s' % e]
    bad = []
    if root.get('viewBox') != '0 0 1024 1024':
        bad.append('viewBox must be "0 0 1024 1024"')
    tags = [e.tag.split('}')[-1] for e in root.iter()]
    if {'text', 'tspan', 'textPath'} & set(tags):
        bad.append('contains text: no words or letters in the icon')
    if {'image', 'foreignObject', 'script'} & set(tags):
        bad.append('contains <image>, <foreignObject> or <script>: draw it as vector shapes')
    layers = [e for e in root if e.tag == '{%s}g' % SVG]
    if not layers or layers[0].get('id') != 'background':
        bad.append('the first top-level group must be <g id="background">')
    elif len(layers) < 2:
        bad.append('needs at least one foreground <g id="..."> after the background')
    loose = [t for t in (e.tag.split('}')[-1] for e in root) if t not in ('g', 'defs', 'title', 'desc', 'style', 'metadata')]
    if loose:
        bad.append('shapes outside a layer group: %s' % ', '.join(loose))
    return bad


def layer_svg(path, keep, viewbox='0 0 1024 1024', effects=True):
    root = ET.parse(path).getroot()
    for e in root.iter() if not effects else ():
        e.attrib.pop('filter', None)
    for g in [e for e in root if e.tag == '{%s}g' % SVG]:
        if not keep(g.get('id')):
            root.remove(g)
    root.set('viewBox', viewbox)
    root.set('width', '1024')
    root.set('height', '1024')
    return ET.tostring(root, encoding='unicode')


def uri(path=None, text=None):
    if text is None:
        with open(path, 'rb') as f:
            data = f.read()
        mime = 'image/svg+xml' if path.endswith('.svg') else 'image/png' if data[:4] == b'\x89PNG' else 'image/jpeg'
    else:
        data, mime = text.encode('utf-8'), 'image/svg+xml'
    return 'data:%s;base64,%s' % (mime, base64.b64encode(data).decode())


def squircle():
    """Rounded square with continuous corners, close to the iOS mask, as a CSS mask image."""
    box, n, pts = 32.0, 2.9, []
    for cx, cy, start in ((100 - box, 100 - box, 0), (box, 100 - box, 1), (box, box, 2), (100 - box, box, 3)):
        for i in range(25):
            t = math.pi / 2 * (start + i / 24)
            c, s = math.cos(t), math.sin(t)
            pts.append('%.2f,%.2f' % (cx + box * math.copysign(abs(c) ** (2 / n), c), cy + box * math.copysign(abs(s) ** (2 / n), s)))
    return uri(text='<svg xmlns="%s" viewBox="0 0 100 100"><path d="M%sZ"/></svg>' % (SVG, 'L'.join(pts)))


def full_page(svg_text, bg='transparent', css=''):
    return ('<!doctype html><meta charset="utf-8"><style>*{margin:0}body{width:1024px;height:1024px;overflow:hidden;background:%s}'
            'img{display:block;width:1024px;height:1024px;%s}</style><img src="%s">' % (bg, css, uri(text=svg_text)))


# ---------------------------------------------------------------- neighbors

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'stringers-icon-kit'}), timeout=40) as r:
        return r.read()


def neighbors(args):
    results = None
    if args.search:
        results = json.loads(get(SEARCH % (args.n + 4, urllib.parse.quote(args.search))))['results']
        ids = [str(r['trackId']) for r in results]
    elif args.ids:
        ids = args.ids.split(',')
    else:
        try:
            cats_data = stringers.live_json('search_aso_apps', {'lang': 'en', 'categories_only': True})
            cats = sorted(c['category'] for c in (cats_data.get('categories') or []))
            if args.category not in cats:
                sys.exit('error: category must be one of: ' + ', '.join(cats))
            res = stringers.live_json('search_aso_apps', {'cat': args.category, 'lang': 'en', 'limit': args.n + 4})
        except stringers.Failure as exc:
            print('icon-kit.py: ' + stringers.redact(str(exc)), file=sys.stderr)
            sys.exit(exc.code)
        apps = [a for a in (res.get('items') or []) if a.get('cat') == args.category]
        ids = [str(a['id']) for a in sorted(apps, key=lambda a: -(a.get('rev') or 0))][:args.n + 4]
    os.makedirs(args.out, exist_ok=True)
    found = {str(r['trackId']): r for r in results or json.loads(get(LOOKUP + ','.join(ids)))['results'] if r.get('artworkUrl512')}
    if len(found) < 5:
        sys.exit('error: only %d apps found, use a broader search or a category' % len(found))
    rows = []
    for i in [i for i in ids if i in found][:args.n]:
        name = re.split(r'\s*[:\-–—|]\s+|:', found[i]['trackName'])[0].strip()
        with open(os.path.join(args.out, i + '.jpg'), 'wb') as f:
            f.write(get(found[i]['artworkUrl512'].replace('512x512bb', '256x256bb')))
        rows.append({'file': i + '.jpg', 'name': name})
        print(i, name)
    with open(os.path.join(args.out, 'neighbors.json'), 'w', encoding='utf-8') as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    imgs = ''.join('<figure><i style="background-image:url(%s)"></i>%s</figure>' % (uri(os.path.join(args.out, r['file'])), html.escape(r['name'])) for r in rows)
    shoot(args.chrome, '<!doctype html><meta charset="utf-8"><style>body{margin:0;padding:20px;width:1160px;display:grid;grid-template-columns:repeat(6,1fr);gap:18px;'
          'font:15px sans-serif;background:#fff}figure{margin:0;text-align:center}i{display:block;width:170px;height:170px;margin:0 auto 6px;background-size:cover;'
          '-webkit-mask:url(%s) 0 0/100%% 100%%}</style>%s' % (squircle(), imgs), os.path.join(args.out, 'neighbors.png'), 1200, 60 + 220 * math.ceil(len(rows) / 6))
    print(os.path.join(args.out, 'neighbors.png'))


# ---------------------------------------------------------------- board

TEXT = {
    'zh': {'title': '%s 的图标方向', 'pick': '看中哪个，回到对话里回复编号就行，也可以说「2 号的形，配 1 号的颜色」。', 'small': '缩小看',
           'light': '浅色桌面', 'dark': '深色桌面', 'note': '旁边是同类 App 的真实图标，只用来比较，不会进你的项目。', 'gray': '去掉颜色'},
    'en': {'title': 'Icon directions for %s', 'pick': 'Reply in the chat with a number. Mixing is fine: "the shape of 2 in the colors of 1".', 'small': 'Smaller',
           'light': 'Light home screen', 'dark': 'Dark home screen', 'note': 'The icons around it are real apps in the category, for comparison only. They never enter your project.', 'gray': 'No color'},
}
CSS = '''*{box-sizing:border-box;margin:0}body{background:#f4f3f0;color:#161615;font:17px/1.6 -apple-system,"PingFang SC","Noto Sans CJK SC",system-ui,sans-serif}
main{max-width:1120px;margin:0 auto;padding:56px 24px 96px}h1{font-size:34px;line-height:1.25;letter-spacing:-.01em}.pick{margin-top:10px;color:#5b5a56}
i.k{display:block;background-size:cover;-webkit-mask:url(MASK) 0 0/100% 100%;mask:url(MASK) 0 0/100% 100%}
.row{display:grid;grid-template-columns:repeat(4,1fr);gap:32px;margin:40px 0 72px}.row a{color:inherit;text-decoration:none;font-weight:600}.row i{width:100%;aspect-ratio:1;margin-bottom:12px}
section{padding:56px 0;border-top:1px solid #dcdad4;display:grid;grid-template-columns:400px 1fr;gap:56px;align-items:start}.big{width:400px;height:400px}
h2{font-size:26px;margin-top:22px}h2 b{color:#9b988f;margin-right:10px}p.idea{margin-top:4px;color:#45443f}
.sizes{display:flex;flex-wrap:wrap;align-items:flex-end;gap:14px 20px;margin-top:22px}.sizes span{font-size:13px;color:#7d7b74;text-align:center}.sizes i{margin:0 auto 4px}
.phones{display:grid;grid-template-columns:1fr 1fr;gap:20px}.phone{border-radius:34px;padding:26px 18px 22px;display:grid;grid-template-columns:repeat(4,1fr);gap:20px 8px}
.phone i{width:60px;height:60px;margin:0 auto 5px}.phone span{font-size:11px;line-height:1.3;text-align:center;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.l{background:linear-gradient(160deg,#dfe9ee,#f1e7dc)}.d{background:linear-gradient(160deg,#1c2430,#0c0d11);color:#fff}.cap{font-size:13px;color:#7d7b74;margin-top:8px;text-align:center}.note{margin-top:8px;font-size:14px;color:#7d7b74}
@media(max-width:900px){.row{grid-template-columns:1fr 1fr;gap:20px}section{grid-template-columns:1fr;gap:28px}.big{width:min(100%,400px);height:auto;aspect-ratio:1}}
@media(max-width:560px){.phones{grid-template-columns:1fr}}'''


def board(args):
    root = os.path.abspath(args.dir)
    with open(os.path.join(root, 'board.json'), encoding='utf-8') as f:
        spec = json.load(f)
    t, app, options = TEXT['zh' if spec.get('lang') == 'zh' else 'en'], spec['app'], spec['options']
    failed = False
    for o in options:
        for problem in lint(os.path.join(root, o['svg'])):
            failed = True
            print('FIX %s: %s' % (o['svg'], problem))
    if failed:
        sys.exit(1)
    ignore = os.path.join(root, '.gitignore')            # other companies' icons, and the pages that embed them, stay out of the repo
    if not os.path.exists(ignore):
        with open(ignore, 'w', encoding='utf-8') as f:
            f.write('neighbors/\nindex.html\nsheet.png\n')
    nd, near = os.path.join(root, 'neighbors'), []
    if os.path.exists(os.path.join(nd, 'neighbors.json')):
        with open(os.path.join(nd, 'neighbors.json'), encoding='utf-8') as f:
            near = [(uri(os.path.join(nd, r['file'])), r['name']) for r in json.load(f)][:11]
    icon = [uri(os.path.join(root, o['svg'])) for o in options]
    dark = [uri(os.path.join(root, o['dark'])) if o.get('dark') else u for o, u in zip(options, icon)]

    def k(u, style='', cls='k'):
        return '<i class="%s" style="background-image:url(%s);%s"></i>' % (cls, u, style)

    def phone(u, mode):
        cells = near[:5] + [(u, app)] + near[5:]
        return '<div><div class="phone %s">%s</div><div class="cap">%s</div></div>' % (
            mode, ''.join('<span>%s%s</span>' % (k(a), html.escape(n)) for a, n in cells), t['light' if mode == 'l' else 'dark'])
    body = '<h1>%s</h1><p class="pick">%s</p><div class="row">%s</div>' % (
        html.escape(t['title'] % app), t['pick'],
        ''.join('<a href="#o%d">%s%d · %s</a>' % (n, k(u), n, html.escape(o['name'])) for n, (o, u) in enumerate(zip(options, icon), 1)))
    for n, (o, u, d) in enumerate(zip(options, icon, dark), 1):
        sizes = ''.join('<span>%s%dpx</span>' % (k(u, 'width:%dpx;height:%dpx' % (s, s)), s) for s in (120, 60, 40, 29))
        sizes += '<span>%s%s</span>' % (k(u, 'width:60px;height:60px;filter:grayscale(1)'), t['gray'])
        body += ('<section id="o%d"><div>%s<h2><b>%d</b>%s</h2><p class="idea">%s</p></div><div><div class="phones">%s%s</div><div class="sizes">%s</div>%s</div></section>' % (
            n, k(u, cls='k big'), n, html.escape(o['name']), html.escape(o['idea']), phone(u, 'l'), phone(d, 'd'), sizes,
            '<p class="note">%s</p>' % t['note'] if near and n == 1 else ''))
    page = '<!doctype html><html lang="%s"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%s</title><style>%s</style><main>%s</main></html>' % (
        'zh-CN' if spec.get('lang') == 'zh' else 'en', html.escape(t['title'] % app), CSS.replace('MASK', squircle()), body)
    out = os.path.join(root, 'index.html')
    with open(out, 'w', encoding='utf-8') as f:
        f.write(page)
    print(out)

    # The sheet is for the agent's own eyes: every option large, then real 60 / 40 / 29 px renders blown up, gray, black silhouette test.
    chrome, cells = args.chrome, ''
    with tempfile.TemporaryDirectory() as tmp:
        strip = os.path.join(tmp, 'small.png')         # one real-size render of everything, then cropped and enlarged with CSS
        shoot(chrome, '<style>*{margin:0}i{position:absolute;background-size:cover;-webkit-mask:url(%s) 0 0/100%% 100%%}</style>%s' % (squircle(), ''.join(
            '<i style="background-image:url(%s);width:%dpx;height:%dpx;left:%dpx;top:%dpx"></i>' % (u, s, s, x * 60, y * 60)
            for y, u in enumerate(icon) for x, s in enumerate((60, 40, 29)))), strip, 180, 60 * len(icon))
        strip = uri(strip)
        for n, (o, u, d) in enumerate(zip(options, icon, dark), 1):
            small = ''.join('<u style="background:url(%s) %.2fpx %.2fpx/%.2fpx auto"></u>' % (
                strip, -x * 60 * 150 / s, -(n - 1) * 60 * 150 / s, 180 * 150 / s) for x, s in enumerate((60, 40, 29)))
            cells += '<div><b>%d</b>%s<div class="s">%s</div><div class="s">%s%s%s</div></div>' % (
                n, k(u, 'width:480px;height:480px'), small, k(d, 'width:150px;height:150px'), k(u, 'width:150px;height:150px;filter:grayscale(1)'),
                k(u, 'width:150px;height:150px;filter:blur(5px)'))
        w = 2 if len(options) > 1 else 1
        if near:                                       # every option between two real icons, all the same size
            row = [x for n, u in enumerate(icon) for x in (near[2 * n % len(near)][0], u, near[(2 * n + 1) % len(near)][0])]
            size = (480 * w + 36 * (w - 1) - 10 * (len(row) - 1)) // len(row)
            cells += '<div class="s" style="grid-column:1/-1;gap:10px;margin:0">%s</div>' % ''.join(k(u, 'width:%dpx;height:%dpx' % (size, size)) for u in row)
        shoot(chrome, '<!doctype html><style>body{margin:0;padding:20px;display:grid;grid-template-columns:repeat(%d,480px);gap:36px;background:#e9e8e4;font:20px sans-serif}'
              'i.k{display:block;background-size:cover;-webkit-mask:url(%s) 0 0/100%% 100%%}u{display:block;width:150px;height:150px;image-rendering:pixelated!important}.s{display:flex;gap:15px;margin-top:14px}</style>%s' % (w, squircle(), cells),
              os.path.join(root, 'sheet.png'), 40 + 480 * w + 36 * (w - 1), 20 + 868 * math.ceil(len(options) / w) + (size + 20 if near else 0))
    print(os.path.join(root, 'sheet.png'))


# ---------------------------------------------------------------- export

def keep_old(path, backup):
    """Copy the user's file aside once; a second export must not replace that copy with our own first one."""
    copy = os.path.join(backup, os.path.basename(path))
    if os.path.exists(path) and not os.path.exists(copy):
        os.makedirs(backup, exist_ok=True)
        shutil.copy2(path, copy)


def export(args):
    for p in filter(None, (args.svg, args.dark)):
        problems = lint(p)
        if problems:
            sys.exit('\n'.join('FIX %s: %s' % (p, x) for x in problems))
    if not (args.xcode or args.expo):
        sys.exit('error: pass --xcode <AppIcon.appiconset> or --expo <assets dir>')
    here = os.path.dirname(os.path.abspath(args.svg))
    out, backup = os.path.abspath(args.xcode or args.expo), os.path.join(here, 'previous')
    os.makedirs(out, exist_ok=True)
    everything, dark = (lambda i: True), args.dark or args.svg
    names = {'light': 'AppIcon.png', 'dark': 'AppIcon-dark.png', 'tinted': 'AppIcon-tinted.png'} if args.xcode else \
            {'light': 'icon.png', 'dark': 'icon-dark.png', 'tinted': 'icon-tinted.png'}
    jobs = [(names['light'], full_page(layer_svg(args.svg, everything)), False),
            (names['dark'], full_page(layer_svg(dark, everything)), False),
            (names['tinted'], full_page(layer_svg(dark, lambda i: i != 'background'), '#000', 'filter:grayscale(1)'), False)]
    if args.expo:
        wide = '-256 -256 1536 1536'       # Android shows the middle 72 of 108 dp: a 1.5x canvas keeps the icon the same size there
        jobs += [('adaptive-foreground.png', full_page(layer_svg(args.svg, lambda i: i != 'background', wide)), True),
                 ('adaptive-background.png', full_page(layer_svg(args.svg, lambda i: i == 'background')), False)]
    for name, _, _ in jobs:
        keep_old(os.path.join(out, name), backup)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda j: shoot(args.chrome, j[1], os.path.join(out, j[0]), 1024, 1024, j[2]), jobs))
    for name, _, transparent in jobs:
        path = os.path.join(out, name)
        w, h, ctype = png_info(path)
        if (w, h) != (1024, 1024) or (ctype != 2 and not transparent):
            sys.exit('error: %s came out %dx%d, color type %d' % (path, w, h, ctype))
        print('%s  %dx%d  %s' % (path, w, h, 'transparent' if transparent else 'RGB, no alpha'))
    if args.xcode:
        contents = os.path.join(out, 'Contents.json')
        keep_old(contents, backup)
        images = []
        for mode in ('light', 'dark', 'tinted'):
            image = {'filename': names[mode], 'idiom': 'universal', 'platform': 'ios', 'size': '1024x1024'}
            if mode != 'light':
                image['appearances'] = [{'appearance': 'luminosity', 'value': mode}]
            images.append(image)
        with open(contents, 'w', encoding='utf-8') as f:
            json.dump({'images': images, 'info': {'author': 'xcode', 'version': 1}}, f, indent=2)
            f.write('\n')
        print(contents)
    layers = os.path.join(here, 'layers')
    os.makedirs(layers, exist_ok=True)
    ids = [e.get('id') for e in ET.parse(args.svg).getroot() if e.tag == '{%s}g' % SVG]
    for n, i in enumerate(ids):
        path = os.path.join(layers, '%d-%s.svg' % (n, i))
        with open(path, 'w', encoding='utf-8') as f:
            f.write(layer_svg(args.svg, lambda x, i=i: x == i, effects=False))       # Icon Composer adds light and shadow itself
        print(path)


def main():
    ap = argparse.ArgumentParser(description='Neighbours, pick board and export for App icons drawn as SVG.')
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('neighbors')
    p.add_argument('category', nargs='?', default='')
    p.add_argument('--search', help='App Store search words instead of a category')
    p.add_argument('--ids', help='comma-separated App Store ids instead of a category')
    p.add_argument('-n', type=int, default=11)
    p.add_argument('-o', '--out', required=True)
    p.set_defaults(run=neighbors)
    p = sub.add_parser('board')
    p.add_argument('dir')
    p.set_defaults(run=board)
    p = sub.add_parser('export')
    p.add_argument('svg')
    p.add_argument('--dark')
    p.add_argument('--xcode', metavar='APPICONSET')
    p.add_argument('--expo', metavar='ASSETS_DIR')
    p.set_defaults(run=export)
    for p in sub.choices.values():
        p.add_argument('--chrome', default=find_chrome())
    args = ap.parse_args()
    args.run(args)


if __name__ == '__main__':
    main()
