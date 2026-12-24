#!/usr/bin/env python3
"""Build a local (and optionally hosted) App Store screenshot picker board.

    python3 build-aso-board.py app-store-listing/board.json
    python3 build-aso-board.py app-store-listing/board.json -o app-store-listing/board
    python3 build-aso-board.py app-store-listing/board.json --upload

Reads a board manifest (`board.json`), resizes each set's PNG slides into lightweight
480px thumbnails (`-t.jpg`) and 900px large previews (`-l.jpg`) under `<out>/img/`,
writes `<out>/board-data.json`, and emits `<out>/index.html` with `board.css` and
`board.js`. The local `index.html` embeds `window.__BOARD_DATA__` so opening it via
`file://` works offline with no local web server.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.request

try:
    from PIL import Image
except ImportError:
    Image = None

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = os.path.join(HERE, 'aso-board-template')
DEFAULT_UPLOAD_URL = os.environ.get('STRINGERS_ASO_BOARD_UPLOAD_URL', 'https://stringers.io/api/aso-board')

THUMB_W = 480
LARGE_W = 900


def short_hash(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()[:8]


def export_image(src_path, dst_path, width, quality=84):
    """Resize src_path to `width` px JPEG (or copy as-is if Pillow is unavailable)."""
    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    if Image is None:
        shutil.copy2(src_path, dst_path)
        return dst_path
    with Image.open(src_path) as im:
        if im.mode != 'RGB':
            im = im.convert('RGB')
        w, h = im.size
        if w > width:
            nh = max(1, round(h * width / w))
            im = im.resize((width, nh), Image.Resampling.LANCZOS)
        im.save(dst_path, 'JPEG', quality=quality, optimize=True)
    return dst_path


def find_slides(folder):
    """Return sorted PNG/JPG slide filenames inside `folder`."""
    if not os.path.isdir(folder):
        return []
    files = [
        n for n in sorted(os.listdir(folder))
        if os.path.isfile(os.path.join(folder, n))
        and os.path.splitext(n)[1].lower() in ('.png', '.jpg', '.jpeg', '.webp')
        and not n.startswith(('preview', 'search_3up', 'compare', '.'))
    ]
    return files


def normalize_ref(ref, lang='zh'):
    """Rewrite App Store URLs to region-free stringers.io/aso/?app=<id> links when an ID is present."""
    if not isinstance(ref, dict):
        return None
    name = (ref.get('name') or '').strip()
    url = (ref.get('url') or '').strip()
    app_id = str(ref.get('id') or '').strip()
    if not app_id and url:
        m = re.search(r'(?:[?&]app=|/id)(\d{6,})', url)
        if m:
            app_id = m.group(1)
    if app_id:
        prefix = 'https://stringers.io/en/aso/?app=' if str(lang).lower().startswith('en') else 'https://stringers.io/aso/?app='
        url = prefix + app_id
    if not name or not url:
        return None
    return {'name': name, 'url': url}


def resolve_path(base_dir, rel_or_abs):
    if not rel_or_abs:
        return ''
    if os.path.isabs(rel_or_abs):
        return rel_or_abs
    cand = os.path.normpath(os.path.join(base_dir, rel_or_abs))
    if os.path.exists(cand):
        return cand
    parent = os.path.normpath(os.path.join(os.path.dirname(base_dir), rel_or_abs))
    if os.path.exists(parent):
        return parent
    return cand


def build_board(manifest_path, out_dir=None):
    manifest_path = os.path.abspath(manifest_path)
    base_dir = os.path.dirname(manifest_path)
    with open(manifest_path, encoding='utf-8') as f:
        raw = json.load(f)

    if out_dir is None:
        out_dir = os.path.join(base_dir, 'board')
    out_dir = os.path.abspath(out_dir)
    img_dir = os.path.join(out_dir, 'img')
    os.makedirs(img_dir, exist_ok=True)

    lang = raw.get('lang', 'zh')
    app_in = dict(raw.get('app') or {})
    app_name = app_in.get('name') or 'App'
    icon_out_rel = 'img/brand.svg'
    icon_src = resolve_path(base_dir, app_in.get('icon') or '')
    if icon_src and os.path.isfile(icon_src):
        ext = '.jpg' if Image is not None else (os.path.splitext(icon_src)[1].lower() or '.png')
        icon_dst = os.path.join(img_dir, 'icon' + ext)
        export_image(icon_src, icon_dst, 256, quality=90)
        icon_out_rel = 'img/icon' + ext + '?' + short_hash(icon_dst)

    store_in = dict(app_in.get('store') or {})
    app_out = {
        'name': app_name,
        'icon': icon_out_rel,
        'category': app_in.get('category', ''),
        'age': app_in.get('age', ''),
        'developer': app_in.get('developer', ''),
        'developer_short': app_in.get('developer_short') or app_in.get('developer', ''),
        'language_code': app_in.get('language_code', ''),
        'language': app_in.get('language', ''),
        'store': {
            'name': store_in.get('name') or app_name,
            'subtitle': store_in.get('subtitle', ''),
            'description': store_in.get('description', ''),
        },
    }
    if store_in.get('promotional_text'):
        app_out['store']['promotional_text'] = store_in['promotional_text']

    sets_out = []
    for idx, s in enumerate(raw.get('sets') or [], 1):
        n = int(s.get('n') or idx)
        s_dir_rel = s.get('dir') or f'option-{n}'
        s_dir_abs = resolve_path(base_dir, s_dir_rel)
        slide_entries = s.get('slides')
        if not slide_entries:
            slide_entries = [{'file': fn} for fn in find_slides(s_dir_abs)]
        slides_out = []
        for si, sl in enumerate(slide_entries, 1):
            fname = sl['file'] if isinstance(sl, dict) else str(sl)
            src_img = sl.get('src') if isinstance(sl, dict) and sl.get('src') else os.path.join(s_dir_abs, fname)
            src_img = resolve_path(base_dir, src_img)
            if not os.path.isfile(src_img):
                raise FileNotFoundError(f'Missing slide image: {src_img}')
            ext = '.jpg' if Image is not None else (os.path.splitext(src_img)[1].lower() or '.png')
            t_name = f'o{n}-{si}-t{ext}'
            l_name = f'o{n}-{si}-l{ext}'
            t_dst = export_image(src_img, os.path.join(img_dir, t_name), THUMB_W, quality=82)
            l_dst = export_image(src_img, os.path.join(img_dir, l_name), LARGE_W, quality=86)
            slides_out.append({
                'file': fname,
                't': f'img/{t_name}?{short_hash(t_dst)}',
                'l': f'img/{l_name}?{short_hash(l_dst)}',
            })
        item = {
            'n': n,
            'name': s.get('name') or f'方案 {n}',
            'desc': s.get('desc') or '',
            'dir': s_dir_rel,
            'slides': slides_out,
        }
        if s.get('tag'):
            item['tag'] = s['tag']
        ref = normalize_ref(s.get('ref'), lang=lang)
        if ref:
            item['ref'] = ref
        sets_out.append(item)

    if not sets_out:
        raise ValueError('board.json has no sets')

    current_out = None
    cur_in = raw.get('current')
    if cur_in:
        cur_dir_rel = cur_in.get('dir') or 'current'
        cur_dir_abs = resolve_path(base_dir, cur_dir_rel)
        cur_entries = cur_in.get('slides') or [{'file': fn} for fn in find_slides(cur_dir_abs)]
        cur_slides = []
        for si, sl in enumerate(cur_entries, 1):
            fname = sl['file'] if isinstance(sl, dict) else str(sl)
            src_img = sl.get('src') if isinstance(sl, dict) and sl.get('src') else os.path.join(cur_dir_abs, fname)
            src_img = resolve_path(base_dir, src_img)
            if not os.path.isfile(src_img):
                continue
            ext = '.jpg' if Image is not None else (os.path.splitext(src_img)[1].lower() or '.png')
            t_name = f'now-{si}-t{ext}'
            l_name = f'now-{si}-l{ext}'
            t_dst = export_image(src_img, os.path.join(img_dir, t_name), THUMB_W, quality=82)
            l_dst = export_image(src_img, os.path.join(img_dir, l_name), LARGE_W, quality=86)
            cur_slides.append({
                'file': fname,
                't': f'img/{t_name}?{short_hash(t_dst)}',
                'l': f'img/{l_name}?{short_hash(l_dst)}',
            })
        if cur_slides:
            current_out = {'name': cur_in.get('name') or '现在线上版', 'slides': cur_slides}

    slug = re.sub(r'[^a-zA-Z0-9_-]+', '-', app_name.lower()).strip('-') or 'app'
    data = {
        'v': 1,
        'key': raw.get('key') or f'{slug}-{short_hash(manifest_path)}',
        'beta': bool(raw.get('beta', False)),
        'spec': raw.get('spec') or '1290×2796 RGB',
        'ttl_days': raw.get('ttl_days', 7),
        'expires_at': raw.get('expires_at'),
        'app': app_out,
        'root': raw.get('root') or os.path.basename(base_dir) or 'app-store-listing',
        'picked': {'sets': list((raw.get('picked') or {}).get('sets') or [])[:1]},
        'done': list(raw.get('done') or []),
        'sets': sets_out,
    }
    if current_out:
        data['current'] = current_out

    with open(os.path.join(out_dir, 'board-data.json'), 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)

    for asset in ('board.css', 'board.js'):
        shutil.copy2(os.path.join(TEMPLATE_DIR, asset), os.path.join(out_dir, asset))
    shutil.copy2(os.path.join(TEMPLATE_DIR, 'brand.svg'), os.path.join(img_dir, 'brand.svg'))

    with open(os.path.join(TEMPLATE_DIR, 'index.html'), encoding='utf-8') as f:
        html = f.read()

    # Inline window.__BOARD_DATA__ so local file:// works without a web server.
    safe_json = json.dumps(data, ensure_ascii=False).replace('</', '<\\/')
    inline_tag = f'<script>window.__BOARD_DATA__={safe_json};</script>\n<script src="board.js'
    html = html.replace('<script src="board.js', inline_tag, 1)
    with open(os.path.join(out_dir, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(html)

    return out_dir, data


def read_api_key():
    key = os.environ.get('STRINGERS_API_KEY', '').strip()
    if key:
        return key
    key_file = os.path.expanduser('~/.config/stringers/key')
    if os.path.isfile(key_file):
        with open(key_file, encoding='utf-8') as f:
            return f.read().strip()
    return ''


def main():
    ap = argparse.ArgumentParser(description='Build an App Store screenshot comparison board.')
    ap.add_argument('manifest', help='Path to board.json')
    ap.add_argument('-o', '--out', help='Output board directory (default: <manifest-dir>/board)')
    ap.add_argument('--upload', action='store_true', help='Upload compressed preview board to stringers.io (requires STRINGERS_API_KEY)')
    ap.add_argument('--endpoint', default=DEFAULT_UPLOAD_URL, help='Override upload endpoint URL')
    args = ap.parse_args()

    out_dir, data = build_board(args.manifest, args.out)
    total_slides = sum(len(s['slides']) for s in data['sets'])
    print(f'Board built: {os.path.join(out_dir, "index.html")} ({len(data["sets"])} sets, {total_slides} slides)')

    if args.upload:
        key = read_api_key()
        if not key:
            print('Missing STRINGERS_API_KEY (set env or save to ~/.config/stringers/key). Local board is ready.', file=sys.stderr)
            sys.exit(2)
        import base64
        files = {}
        img_dir = os.path.join(out_dir, 'img')
        for fn in sorted(os.listdir(img_dir)):
            fp = os.path.join(img_dir, fn)
            if os.path.isfile(fp):
                with open(fp, 'rb') as f:
                    files[f'img/{fn}'] = base64.b64encode(f.read()).decode('ascii')
        payload = json.dumps({'board': data, 'files': files}, ensure_ascii=False).encode('utf-8')
        req = urllib.request.Request(
            args.endpoint,
            data=payload,
            headers={'Content-Type': 'application/json', 'Authorization': f'Bearer {key}'},
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = json.loads(resp.read().decode('utf-8'))
                url = body.get('url') or body.get('board_url') or ''
                print(f'Uploaded board: {url}' if url else f'Uploaded board: {body}')
        except urllib.error.HTTPError as e:
            print(f'Upload failed (HTTP {e.code}). Local board is still ready at {os.path.join(out_dir, "index.html")}', file=sys.stderr)
            sys.exit(1)
        except Exception as e:
            print(f'Upload failed ({e}). Local board is still ready at {os.path.join(out_dir, "index.html")}', file=sys.stderr)
            sys.exit(1)


if __name__ == '__main__':
    main()
