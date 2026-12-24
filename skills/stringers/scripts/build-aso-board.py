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

With `--upload`, packs `board-data.json` + its referenced raster images into a zip
and POSTs it to `https://stringers.io/mcp/aso-board` (requires `STRINGERS_API_KEY`).
Uploaded boards are visible to anyone with the link and auto-delete after 7 days;
always inform the user before passing `--upload`.
"""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.request
import zipfile

try:
    from PIL import Image
except ImportError:
    Image = None

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = os.path.join(HERE, 'aso-board-template')
DEFAULT_UPLOAD_URL = os.environ.get('STRINGERS_ASO_BOARD_UPLOAD_URL', 'https://stringers.io/mcp/aso-board')
UPLOAD_USER_AGENT = 'stringers-skill/1.0'
UPLOAD_TIMEOUT = 180
MAX_ZIP_BYTES = 20 * 1024 * 1024
MAX_IMAGE_BYTES = 2 * 1024 * 1024
RASTER_EXTS = ('.jpg', '.jpeg', '.png', '.webp')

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
    return [
        n for n in sorted(os.listdir(folder))
        if os.path.isfile(os.path.join(folder, n))
        and os.path.splitext(n)[1].lower() in RASTER_EXTS
        and not n.startswith(('preview', 'search_3up', 'compare', '.'))
    ]


def safe_rel(value, fallback):
    """Keep clean relative paths accepted by the hosted board validator."""
    val = str(value or '').strip().replace('\\', '/').strip('/')
    if not val or val.startswith('.') or '..' in val.split('/'):
        return fallback
    return val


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
        s_dir_rel = safe_rel(s.get('dir'), f'option-{n}')
        s_dir_abs = resolve_path(base_dir, s.get('dir') or f'option-{n}')
        slide_entries = s.get('slides')
        if not slide_entries:
            slide_entries = [{'file': fn} for fn in find_slides(s_dir_abs)]
        slides_out = []
        for si, sl in enumerate(slide_entries, 1):
            fname = safe_rel(sl['file'] if isinstance(sl, dict) else str(sl), f'{si:02d}.png')
            src_img = sl.get('src') if isinstance(sl, dict) and sl.get('src') else os.path.join(s_dir_abs, fname)
            src_img = resolve_path(base_dir, src_img)
            if not os.path.isfile(src_img):
                raise FileNotFoundError(f'Missing slide image: {src_img}')
            if Image is not None:
                t_name = f'o{n}-{si}-t.jpg'
                l_name = f'o{n}-{si}-l.jpg'
                t_dst = export_image(src_img, os.path.join(img_dir, t_name), THUMB_W, quality=82)
                l_dst = export_image(src_img, os.path.join(img_dir, l_name), LARGE_W, quality=86)
                slides_out.append({
                    'file': fname,
                    't': f'img/{t_name}?{short_hash(t_dst)}',
                    'l': f'img/{l_name}?{short_hash(l_dst)}',
                })
            else:
                ext = os.path.splitext(src_img)[1].lower() or '.png'
                raw_name = f'o{n}-{si}{ext}'
                raw_dst = export_image(src_img, os.path.join(img_dir, raw_name), LARGE_W)
                rel = f'img/{raw_name}?{short_hash(raw_dst)}'
                slides_out.append({'file': fname, 't': rel, 'l': rel})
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
        cur_dir_abs = resolve_path(base_dir, cur_in.get('dir') or 'current')
        cur_entries = cur_in.get('slides') or [{'file': fn} for fn in find_slides(cur_dir_abs)]
        cur_slides = []
        for si, sl in enumerate(cur_entries, 1):
            fname = safe_rel(sl['file'] if isinstance(sl, dict) else str(sl), f'{si:02d}.png')
            src_img = sl.get('src') if isinstance(sl, dict) and sl.get('src') else os.path.join(cur_dir_abs, fname)
            src_img = resolve_path(base_dir, src_img)
            if not os.path.isfile(src_img):
                continue
            if Image is not None:
                t_name = f'now-{si}-t.jpg'
                l_name = f'now-{si}-l.jpg'
                t_dst = export_image(src_img, os.path.join(img_dir, t_name), THUMB_W, quality=82)
                l_dst = export_image(src_img, os.path.join(img_dir, l_name), LARGE_W, quality=86)
                cur_slides.append({
                    'file': fname,
                    't': f'img/{t_name}?{short_hash(t_dst)}',
                    'l': f'img/{l_name}?{short_hash(l_dst)}',
                })
            else:
                ext = os.path.splitext(src_img)[1].lower() or '.png'
                raw_name = f'now-{si}{ext}'
                raw_dst = export_image(src_img, os.path.join(img_dir, raw_name), LARGE_W)
                rel = f'img/{raw_name}?{short_hash(raw_dst)}'
                cur_slides.append({'file': fname, 't': rel, 'l': rel})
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
        'root': safe_rel(raw.get('root') or os.path.basename(base_dir), 'app-store-listing'),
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


def pack_upload_zip(out_dir, data):
    """Pack board-data.json and referenced raster images (JPEG/PNG/WebP) into a zip payload."""
    upload_data = json.loads(json.dumps(data))
    referenced = []

    icon_ref = (upload_data.get('app') or {}).get('icon') or ''
    icon_rel = icon_ref.split('?', 1)[0]
    if icon_rel and os.path.splitext(icon_rel)[1].lower() in RASTER_EXTS:
        referenced.append(icon_rel)
    else:
        # Server only accepts JPEG/PNG/WebP; omit fallback SVG icon from upload payload.
        upload_data.setdefault('app', {})['icon'] = ''

    groups = list(upload_data.get('sets') or [])
    if upload_data.get('current'):
        groups.append(upload_data['current'])
    for grp in groups:
        for sl in grp.get('slides') or []:
            for field in ('t', 'l'):
                rel = (sl.get(field) or '').split('?', 1)[0]
                if rel:
                    referenced.append(rel)

    seen = set()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_STORED) as zf:
        zf.writestr('board-data.json', json.dumps(upload_data, ensure_ascii=False, indent=1).encode('utf-8'))
        for rel in referenced:
            if rel in seen:
                continue
            seen.add(rel)
            if os.path.splitext(rel)[1].lower() not in RASTER_EXTS:
                raise ValueError(f'Unsupported image format for upload: {rel}')
            fp = os.path.join(out_dir, rel)
            if not os.path.isfile(fp):
                raise FileNotFoundError(f'Missing referenced image for upload: {fp}')
            if os.path.getsize(fp) > MAX_IMAGE_BYTES:
                raise ValueError(f'Image exceeds 2MB upload limit: {rel}')
            zf.write(fp, arcname=rel)

    payload = buf.getvalue()
    if len(payload) > MAX_ZIP_BYTES:
        hint = ' (install Pillow via `pip install pillow` to compress preview images)' if Image is None else ''
        raise ValueError(f'Upload zip exceeds 20MB limit ({len(payload)} bytes){hint}')
    return payload


def upload_board(out_dir, data, endpoint=DEFAULT_UPLOAD_URL, api_key=None, timeout=UPLOAD_TIMEOUT):
    """Upload the built board zip to stringers.io and return the parsed JSON response."""
    key = api_key if api_key is not None else read_api_key()
    if not key:
        raise RuntimeError('Missing STRINGERS_API_KEY (set env or save to ~/.config/stringers/key)')
    payload = pack_upload_zip(out_dir, data)
    req = urllib.request.Request(
        endpoint,
        data=payload,
        headers={
            'Authorization': f'Bearer {key}',
            'Content-Type': 'application/zip',
            'User-Agent': UPLOAD_USER_AGENT,
        },
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        raw_body = ''
        try:
            raw_body = e.read().decode('utf-8', errors='replace')
            err_json = json.loads(raw_body)
            msg = err_json.get('message') or err_json.get('error') or raw_body
        except Exception:
            msg = raw_body or str(e)
        raise RuntimeError(f'HTTP {e.code}: {msg}') from e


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
    ap.add_argument('--upload', action='store_true', help='Upload compressed preview zip to stringers.io (requires STRINGERS_API_KEY)')
    ap.add_argument('--endpoint', default=DEFAULT_UPLOAD_URL, help='Override upload endpoint URL')
    args = ap.parse_args()

    out_dir, data = build_board(args.manifest, args.out)
    local_index = os.path.join(out_dir, 'index.html')
    total_slides = sum(len(s['slides']) for s in data['sets'])
    print(f'Local board built: {local_index} ({len(data["sets"])} sets, {total_slides} slides)')

    if args.upload:
        if Image is None:
            print('Note: Pillow is not installed; run `pip install pillow` if preview upload exceeds 20MB.', file=sys.stderr)
        try:
            body = upload_board(out_dir, data, endpoint=args.endpoint)
            url = body.get('url') or ''
            exp = body.get('expires_at') or ''
            if url:
                print(f'Hosted board URL: {url}' + (f' (expires {exp})' if exp else ''))
            else:
                print(f'Uploaded board: {body}')
        except Exception as e:
            print(f'Upload failed ({e}). Falling back to local board: {local_index}', file=sys.stderr)
            sys.exit(0)


if __name__ == '__main__':
    main()
