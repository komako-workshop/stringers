#!/usr/bin/env python3
"""Render HTML slides to App Store screenshots: exact 1290x2796 RGB PNGs.

    python3 render-aso.py slide1.html slide2.html slide3.html -o out/
    python3 render-aso.py out/1290x2796/*.png -o out/1206x2622 --size 1206x2622   # same images, another accepted size
    python3 render-aso.py slides/*.html -o out/1290x2796 --strip out/set.png   # plus the whole set in one row
    python3 render-aso.py --compare out/option-1 out/option-2 out/option-3 -o out/compare_options.png

Uses headless Chrome / Chromium (auto-detected, or pass --chrome). Every PNG is checked before it is
reported: exact pixels, 8-bit RGB, no alpha (App Store Connect rejects alpha). With Pillow installed,
3+ slides also get a search_3up_preview.png, or the --strip sheet when that is asked for.
"""
import argparse
import glob
import html as html_lib
import json
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import zlib
from concurrent.futures import ThreadPoolExecutor

W, H = 1290, 2796

try:
    from PIL import Image, ImageDraw
except ImportError:
    Image = ImageDraw = None


def find_chrome():
    for name in ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser'):
        if shutil.which(name):
            return shutil.which(name)
    home = os.path.expanduser('~')
    candidates = ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
                  '/Applications/Chromium.app/Contents/MacOS/Chromium']
    for cache in ('.cache/ms-playwright', 'Library/Caches/ms-playwright'):
        for exe in ('chrome-headless-shell', 'chrome', 'Chromium', 'Google Chrome for Testing'):
            candidates += sorted(glob.glob(os.path.join(home, cache, '**', exe), recursive=True), reverse=True)
    for path in candidates:
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return None


def png_info(path):
    """(width, height, bit depth, colour type, has a tRNS chunk). Colour type 2 is RGB, 6 is RGBA."""
    with open(path, 'rb') as f:
        data = f.read()
    w, h, depth, colour = struct.unpack('>IIBB', data[16:26])
    return w, h, depth, colour, b'tRNS' in (tag for tag, _ in png_chunks(data))


def png_chunks(data):
    pos = 8
    while pos < len(data):
        size, tag = struct.unpack('>I4s', data[pos:pos + 8])
        yield tag, data[pos + 8:pos + 8 + size]
        pos += size + 12


def drop_alpha(path):
    """RGBA -> RGB with the standard library only, for machines without Pillow. Slides are opaque."""
    with open(path, 'rb') as f:
        chunks = list(png_chunks(f.read()))
    w, h, depth, colour = struct.unpack('>IIBB', chunks[0][1][:10])
    if (depth, colour) != (8, 6):
        return
    raw = zlib.decompress(b''.join(body for tag, body in chunks if tag == b'IDAT'))
    stride, prev, out = w * 4, bytearray(w * 4), bytearray()
    for y in range(h):
        kind = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        if kind == 2:
            line = bytearray((a + b) & 255 for a, b in zip(line, prev))
        elif kind:
            for i in range(stride):
                left, up = (line[i - 4] if i >= 4 else 0), prev[i]
                if kind == 1:
                    guess = left
                elif kind == 3:
                    guess = (left + up) >> 1
                else:
                    corner = prev[i - 4] if i >= 4 else 0
                    base = left + up - corner
                    pa, pb, pc = abs(base - left), abs(base - up), abs(base - corner)
                    guess = left if pa <= pb and pa <= pc else up if pb <= pc else corner
                line[i] = (line[i] + guess) & 255
        prev = line
        rgb = bytearray(w * 3)
        rgb[0::3], rgb[1::3], rgb[2::3] = line[0::4], line[1::4], line[2::4]
        out += b'\0' + rgb
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n')
        for tag, body in ((b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)),
                          (b'IDAT', zlib.compress(bytes(out), 6)), (b'IEND', b'')):
            f.write(struct.pack('>I', len(body)) + tag + body + struct.pack('>I', zlib.crc32(tag + body)))


def shoot(chrome, url, png, w, h, tries=3, wait=30):
    """One screenshot. Headless Chrome sometimes hangs without using CPU, so a stuck one is killed and retried."""
    code = None
    for _ in range(tries):
        if os.path.exists(png):
            os.remove(png)
        profile = tempfile.mkdtemp(dir='/tmp' if os.path.isdir('/tmp') else None)
        env = os.environ.copy()
        if os.path.isdir('/tmp'):
            env['TMPDIR'] = '/tmp'
        proc = subprocess.Popen([chrome, '--headless', '--no-sandbox', '--disable-gpu', '--hide-scrollbars',
                                 '--no-first-run', '--disable-extensions', '--disable-sync',
                                 '--disable-background-networking', '--disable-component-update',
                                 '--force-device-scale-factor=1', '--window-size=%d,%d' % (w, h),
                                 '--user-data-dir=' + profile, '--screenshot=' + png, url],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, env=env)
        try:
            code = proc.wait(timeout=wait)
        except subprocess.TimeoutExpired:
            code = 'no answer in %ds' % wait
            if hasattr(os, 'killpg'):
                os.killpg(proc.pid, signal.SIGKILL)      # its helper processes too
            else:
                proc.kill()
            proc.wait()
        shutil.rmtree(profile, ignore_errors=True)
        if os.path.exists(png):
            with open(png, 'rb') as f:
                if f.read()[-8:-4] == b'IEND':               # complete, even if Chrome hung on the way out
                    return
    sys.exit('error: Chrome made no screenshot of %s in %d tries (last: %s)' % (url, tries, code))


def render(chrome, src, png, size=(W, H)):
    """src is a slide (.html, always laid out at 1290x2796) or a finished 1290x2796 .png.
    Another size is that image scaled, so nothing reflows."""
    with tempfile.TemporaryDirectory() as tmp:
        master = os.path.join(tmp, 'master.png')
        if src.lower().endswith('.png'):
            shutil.copy(src, master)
        else:
            shoot(chrome, 'file://' + os.path.abspath(src), master, W, H)
        if Image:
            with Image.open(master) as im:
                im = im.convert('RGB')
                (im if im.size == size else im.resize(size, Image.LANCZOS)).save(png)
        elif png_info(master)[:2] == size:
            shutil.copy(master, png)
            drop_alpha(png)
        else:
            page = os.path.join(tmp, 'page.html')
            with open(page, 'w') as f:
                f.write('<body style="margin:0"><img src="master.png" style="display:block;width:%dpx;height:%dpx">' % size)
            shoot(chrome, 'file://' + page, png, *size)
            drop_alpha(png)
    info = png_info(png)
    if info != size + (8, 2, False):
        sys.exit('error: %s is %dx%d, %d-bit, colour type %d, tRNS %s; expected %dx%d 8-bit RGB without alpha'
                 % ((png,) + info + size))


def strip(pngs, out):
    """The whole set in one row, the way it reads when someone swipes the product page."""
    tw, gap = 400, 28
    rows = [Image.open(p) for p in pngs]
    th = tw * rows[0].height // rows[0].width
    sheet = Image.new('RGB', (len(rows) * (tw + gap) + gap, th + 2 * gap), 'white')
    for i, im in enumerate(rows):
        sheet.paste(im.resize((tw, th), Image.LANCZOS), (gap + i * (tw + gap), gap))
        im.close()
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    sheet.save(out)


def preview_3up(pngs, out):
    """First three slides side by side at search-result thumbnail scale."""
    tw, gap = 330, 24
    th = tw * H // W
    sheet = Image.new('RGB', (3 * tw + 4 * gap, th + 2 * gap), 'white')
    for i, png in enumerate(pngs[:3]):
        with Image.open(png) as im:
            sheet.paste(im.resize((tw, th), Image.LANCZOS), (gap + i * (tw + gap), gap))
    sheet.save(out)


def compare_grid(dirs, out):
    """Stitch multiple rendered option directories into one labeled comparison sheet."""
    if not Image:
        sys.exit('error: --compare requires Pillow (pip install pillow)')
    rows = []
    for d in dirs:
        pngs = sorted(p for p in glob.glob(os.path.join(d, '*.png'))
                      if os.path.basename(p) not in ('search_3up_preview.png', os.path.basename(out)))[:5]
        if pngs:
            rows.append((os.path.basename(os.path.normpath(d)), pngs))
    if not rows:
        sys.exit('error: no rendered PNGs found in --compare directories')
    cols = max(len(p) for _, p in rows)
    tw, gap, hdr = 260, 20, 38
    th = tw * H // W
    sheet = Image.new('RGB', (cols * tw + (cols + 1) * gap, len(rows) * (th + hdr + gap) + gap), '#f6f5f1')
    draw = ImageDraw.Draw(sheet)
    for r, (label, pngs) in enumerate(rows):
        y0 = gap + r * (th + hdr + gap)
        draw.text((gap, y0 + 10), f'Option {r + 1} - {label}', fill='#121211')
        for c, png in enumerate(pngs):
            with Image.open(png) as im:
                sheet.paste(im.resize((tw, th), Image.LANCZOS), (gap + c * (tw + gap), y0 + hdr))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    sheet.save(out)
    return os.path.abspath(out)


LAYOUT_PROBE_JS = r"""
<script>
(function(){
  try {
    var W = window.innerWidth || 1290, H = window.innerHeight || 2796;
    var issues = [], headings = [];
    var textEls = Array.prototype.slice.call(document.querySelectorAll('h1,h2,h3,p,.headline,.title,.sub,.subtitle'));
    var devEls = Array.prototype.slice.call(document.querySelectorAll('.device,.phone,.mockup,.frame,.device-wrap,img')).filter(function(el){
      var r = el.getBoundingClientRect();
      return r.width >= 260 && r.height >= 260;
    });
    function getLines(el) {
      var fs = parseFloat(getComputedStyle(el).fontSize) || 40;
      var tol = Math.max(8, fs * 0.45);
      var walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, null, false);
      var lines = [], node;
      while ((node = walker.nextNode())) {
        var txt = node.nodeValue || '';
        for (var i = 0; i < txt.length; i++) {
          var ch = txt[i];
          if (/^\s$/.test(ch)) continue;
          var range = document.createRange();
          range.setStart(node, i);
          range.setEnd(node, i + 1);
          var r = range.getBoundingClientRect();
          if (!r || (!r.width && !r.height)) continue;
          var line = null;
          for (var li = 0; li < lines.length; li++) {
            if (Math.abs(lines[li].top - r.top) <= tol) { line = lines[li]; break; }
          }
          if (!line) { line = {top: r.top, chars: ''}; lines.push(line); }
          line.chars += ch;
        }
      }
      lines.sort(function(a, b){ return a.top - b.top; });
      return lines.map(function(l){ return l.chars; });
    }
    textEls.forEach(function(el){
      var st = getComputedStyle(el);
      if (st.display === 'none' || st.visibility === 'hidden') return;
      var txt = (el.innerText || '').trim();
      if (!txt) return;
      var r = el.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) return;
      var fs = Math.round(parseFloat(st.fontSize) || 0);
      var tag = el.tagName.toLowerCase();
      if (el.scrollWidth > el.clientWidth + 3 || r.left < 8 || r.right > W - 8) {
        issues.push({type: 'overflow', tag: tag, text: txt.slice(0, 60), detail: 'text exceeds container or canvas edge'});
      }
      if (r.bottom > H - 8) {
        issues.push({type: 'clip_bottom', tag: tag, text: txt.slice(0, 60), detail: 'text clips past bottom edge'});
      }
      devEls.forEach(function(dev){
        if (dev.contains(el) || el.contains(dev)) return;
        var dr = dev.getBoundingClientRect();
        var ox = Math.min(r.right, dr.right) - Math.max(r.left, dr.left);
        var oy = Math.min(r.bottom, dr.bottom) - Math.max(r.top, dr.top);
        if (ox > 4 && oy > 4) {
          issues.push({type: 'overlap', tag: tag, text: txt.slice(0, 60), detail: 'overlaps device/image by ' + Math.round(oy) + 'px'});
        }
      });
      var isHead = tag === 'h1' || tag === 'h2' || /\b(headline|title)\b/i.test(el.className || '');
      if (isHead) {
        var lines = getLines(el);
        headings.push({tag: tag, fontSize: fs, lineCount: lines.length, lines: lines});
        if (lines.length >= 2) {
          var last = lines[lines.length - 1];
          var prev = lines[lines.length - 2];
          var isCjkOrphan = last.length === 1 && /[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]/.test(last) && prev.length >= 3;
          var isLatinOrphan = /^[A-Za-z0-9]{1,3}[.!?]?$/.test(last) && prev.length >= 8;
          if (isCjkOrphan || isLatinOrphan) {
            issues.push({type: 'orphan', tag: tag, text: last, detail: 'orphan on last line ("' + last + '")'});
          }
        }
      }
    });
    var meta = document.createElement('meta');
    meta.id = '__aso_layout_report__';
    meta.setAttribute('content', JSON.stringify({issues: issues, headings: headings}));
    document.head.appendChild(meta);
  } catch (e) {
    var m = document.createElement('meta');
    m.id = '__aso_layout_report__';
    m.setAttribute('content', JSON.stringify({issues: [{type: 'probe_error', detail: String(e)}], headings: []}));
    document.head.appendChild(m);
  }
})();
</script>
"""


def _inject_layout_probe(html_text, base_href):
    base_tag = '<base href="%s">' % html_lib.escape(base_href, quote=True)
    if re.search(r'<head[^>]*>', html_text, re.I):
        out = re.sub(r'(<head[^>]*>)', lambda m: m.group(1) + base_tag, html_text, count=1, flags=re.I)
    else:
        out = base_tag + html_text
    if re.search(r'</body>', out, re.I):
        out = re.sub(r'</body>', lambda _: LAYOUT_PROBE_JS + '</body>', out, count=1, flags=re.I)
    else:
        out = out + LAYOUT_PROBE_JS
    return out


def parse_layout_dom(dom_text):
    """Extract the JSON layout report injected into --dump-dom output."""
    m = re.search(r'<meta[^>]*id="__aso_layout_report__"[^>]*content="([^"]*)"', dom_text)
    if not m:
        m = re.search(r'<meta[^>]*content="([^"]*)"[^>]*id="__aso_layout_report__"', dom_text)
    if not m:
        return {'issues': [{'type': 'probe_missing', 'detail': 'layout probe did not run'}], 'headings': []}
    return json.loads(html_lib.unescape(m.group(1)))


def check_layout(chrome, html_path, size=(W, H), wait=30):
    """Run headless Chrome DOM inspection on an HTML slide to catch text overflow,
    device overlaps, and orphan characters on the final headline line."""
    abs_path = os.path.abspath(html_path)
    with open(abs_path, encoding='utf-8') as f:
        src = f.read()
    base_href = 'file://' + os.path.dirname(abs_path).rstrip('/') + '/'
    probed = _inject_layout_probe(src, base_href)
    with tempfile.TemporaryDirectory() as tmp:
        probe_file = os.path.join(tmp, 'probe.html')
        with open(probe_file, 'w', encoding='utf-8') as f:
            f.write(probed)
        profile = os.path.join(tmp, 'profile')
        cmd = [chrome, '--headless', '--no-sandbox', '--disable-gpu', '--hide-scrollbars',
               '--no-first-run', '--disable-extensions', '--disable-sync',
               '--disable-background-networking', '--disable-component-update',
               '--force-device-scale-factor=1', '--window-size=%d,%d' % size,
               '--user-data-dir=' + profile, '--dump-dom', 'file://' + probe_file]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=wait)
        report = parse_layout_dom(proc.stdout)
    report['file'] = abs_path
    return report


def main():
    ap = argparse.ArgumentParser(description='Render HTML slides to 1290x2796 RGB App Store screenshots.')
    ap.add_argument('slides', nargs='*', help='HTML slides (or finished 1290x2796 PNGs), in gallery order')
    ap.add_argument('--compare', nargs='+', metavar='DIR', help='stitch rendered option dirs into one comparison PNG')
    ap.add_argument('-o', '--out', default='.', help='output directory (or PNG path with --compare)')
    ap.add_argument('--size', default='%dx%d' % (W, H), metavar='WxH',
                    help='output pixels; the 1290x2796 layout is scaled to it (e.g. 1206x2622)')
    ap.add_argument('--strip', metavar='PNG', help='also stitch every slide into one row at this path (needs Pillow)')
    ap.add_argument('--check-layout', action='store_true',
                    help='inspect HTML slides in headless Chrome for text overflow, device overlap, and orphan characters')
    ap.add_argument('--layout-json', metavar='FILE', help='save --check-layout results as JSON')
    ap.add_argument('--chrome', help='path to a Chrome / Chromium binary (default: auto-detect)')
    args = ap.parse_args()

    if args.compare:
        out = args.out if args.out.lower().endswith('.png') else os.path.join(args.out, 'compare_options.png')
        print(compare_grid(args.compare, out))
        return
    if not args.slides:
        ap.error('slides are required unless --compare is given')

    try:
        size = tuple(int(n) for n in args.size.lower().split('x'))
        ratio = size[0] / size[1]
    except (ValueError, IndexError, ZeroDivisionError):
        ap.error('--size takes WIDTHxHEIGHT, e.g. 1206x2622')
    if len(size) != 2 or abs(ratio / (W / H) - 1) > 0.01:
        ap.error('--size %s has another aspect ratio than %dx%d; lay the slides out again for it' % (args.size, W, H))

    chrome = args.chrome or find_chrome()
    if not chrome:
        sys.exit('error: no Chrome / Chromium found; install one or pass --chrome /path/to/chrome')
    if not Image:
        print('warning: Pillow not installed - no preview sheet is made (pip install pillow)', file=sys.stderr)

    os.makedirs(args.out, exist_ok=True)
    pngs = [os.path.join(os.path.abspath(args.out), os.path.splitext(os.path.basename(html))[0] + '.png')
            for html in args.slides]
    with ThreadPoolExecutor(3) as pool:          # each slide is its own Chrome with its own profile
        list(pool.map(lambda job: render(chrome, job[0], job[1], size), zip(args.slides, pngs)))
    for png in pngs:
        print('%s  %dx%d, 24-bit RGB, no alpha' % ((png,) + size))

    if args.check_layout or args.layout_json:
        html_slides = [s for s in args.slides if s.lower().endswith('.html')]
        reports = []
        with ThreadPoolExecutor(3) as pool:
            reports = list(pool.map(lambda s: check_layout(chrome, s, (W, H)), html_slides))
        for rep in reports:
            base = os.path.basename(rep['file'])
            if rep['issues']:
                summary = '; '.join('%s: %s' % (i['type'], i.get('detail', '')) for i in rep['issues'])
                print('LAYOUT WARN  %s  %s' % (base, summary))
            else:
                hinfo = ', '.join('%dpx/%dL' % (h['fontSize'], h['lineCount']) for h in rep.get('headings', [])[:1])
                print('LAYOUT OK    %s  %s' % (base, hinfo))
        if args.layout_json:
            os.makedirs(os.path.dirname(os.path.abspath(args.layout_json)), exist_ok=True)
            with open(args.layout_json, 'w', encoding='utf-8') as f:
                json.dump(reports, f, ensure_ascii=False, indent=2)

    if Image and args.strip:
        strip(pngs, args.strip)
        print(os.path.abspath(args.strip))
    elif Image and len(pngs) >= 3 and size == (W, H):
        preview = os.path.join(os.path.abspath(args.out), 'search_3up_preview.png')
        preview_3up(pngs, preview)
        print(preview)


if __name__ == '__main__':
    main()
