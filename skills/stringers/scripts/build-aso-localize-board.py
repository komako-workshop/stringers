#!/usr/bin/env python3
"""Build a self-contained offline multi-locale App Store localization review board.

    python3 build-aso-localize-board.py /tmp/stringers-aso-localize/<project>/board.json
    python3 build-aso-localize-board.py board.json -o /tmp/stringers-aso-localize/<project>/board

Reads a multi-locale manifest (`board.json`) describing the base locale plus one or more
target markets (researched Name/Subtitle/Keywords with 100-byte cutoff, back-translations,
live-store comparison, per-term lookup evidence & skipped literal traps, local namesake
checks, and re-laid-out 1290x2796 screenshots with typography checks). Embeds compressed
JPEG thumbnails/lightboxes into a single offline `index.html` that opens cleanly via
`file://` and copies per-locale approve/tweak instructions back into the chat.
Standard library only (optional Pillow for thumbnail compression).
"""
import argparse
import base64
import hashlib
import io
import json
import mimetypes
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request

try:
    from PIL import Image
except ImportError:
    Image = None

USER_AGENT = 'stringers-aso-localize-board/1.0'
THUMB_W = 420
LARGE_W = 820
MAX_RAW_EMBED_BYTES = 260 * 1024

BRAND_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200">'
    '<clipPath id="c"><rect width="200" height="200" rx="45"/></clipPath>'
    '<g clip-path="url(#c)"><rect width="200" height="200" fill="#0A0A0B"/>'
    '<g transform="translate(89.93,146.1) scale(1.12)">'
    '<path d="M1.15 1.44Q-9.19 1.44 -15.85 -1.36Q-22.51 -4.15 -25.91 -9.05Q-29.3 -13.94 -29.78 -20.26'
    'L-11.52 -20.9Q-10.7 -16.3 -7.79 -13.81Q-4.87 -11.33 1.22 -11.33Q6.05 -11.33 8.58 -12.92'
    'Q11.11 -14.52 11.11 -17.76Q11.11 -19.78 10.15 -21.1Q9.19 -22.42 6.44 -23.42Q3.7 -24.43 -1.63 -25.34'
    'Q-11.74 -27.1 -17.46 -29.54Q-23.18 -31.99 -25.51 -35.77Q-27.84 -39.55 -27.84 -45.17'
    'Q-27.84 -54.41 -20.64 -60.08Q-13.44 -65.76 0.82 -65.76Q10.51 -65.76 16.72 -62.86'
    'Q22.92 -59.95 26.11 -54.95Q29.3 -49.94 29.76 -43.63L11.71 -42.91Q11.62 -45.91 10.38 -48.19'
    'Q9.14 -50.47 6.74 -51.73Q4.34 -52.99 0.58 -52.99Q-4.18 -52.99 -6.73 -51.04Q-9.29 -49.08 -9.29 -45.79'
    'Q-9.29 -43.46 -8.24 -41.95Q-7.2 -40.44 -4.63 -39.5Q-2.06 -38.57 2.3 -37.9Q12.46 -36.48 18.46 -33.94'
    'Q24.46 -31.39 27.06 -27.49Q29.66 -23.59 29.66 -18.05Q29.66 -8.64 22.02 -3.6Q14.38 1.44 1.15 1.44Z" fill="#FFFFFF"/>'
    '<circle cx="34.76" cy="-70.76" r="13" fill="#12B76A"/></g></g></svg>'
)

STRINGS = {
    'zh': {
        'page_title': '多语种商店本地化 · {app} · Stringers',
        'brand_sub': '多语种商店本地化',
        'jump_lbl': '市场：',
        'base_tag': '底稿参照',
        'tog_tr': '显示中文回译',
        'tog_live': '对照现线上版本',
        'tr_badge': '译',
        'name_lbl': '标题 Name',
        'sub_lbl': '副标题 Subtitle',
        'kw_lbl': '关键词 Keywords',
        'chars': '字符',
        'bytes': '字节',
        'copy': '复制',
        'copied': '已复制',
        'byte_line': '100B 线',
        'byte_split': '前 {in_n} 词稳在 100B 安全区内，后 {out_n} 词在线外',
        'byte_ok': '全部 {in_n} 词都在 100B 安全区内',
        'click_hint': '点词看实查依据 · 点 × 标删',
        'click_hint_base': '点词看实查依据',
        'skip_prefix': '避坑直译：',
        'ev_empty': '点击上方任意实查词胶囊，查看官方热度、搜索框联想、排头竞品与选词理由。',
        'ev_title': '「{term}」实查依据',
        'ev_pop': 'Apple Ads 热度',
        'ev_sug': '搜索框联想',
        'ev_th': '前 10 标题命中',
        'ev_rivals': '排头竞品：',
        'ev_reason': '判定理由：',
        'slot_name': '标题',
        'slot_subtitle': '副标题',
        'slot_keywords': '关键词',
        'slot_skipped': '已淘汰直译',
        'ui_native': 'App 内自带本语种 UI',
        'ui_outer': '壳内保留原文 UI · 仅本地化外围大字',
        'ui_text_only': '纯文字长尾 · 后台自动继承主语言截图',
        'ui_noshots': '待补原图 · 本轮先定文案',
        'text_only_box': '该市场按「长尾纯文字」模式处理：已通过真词调研与字符/字节校验，上传 App Store Connect 后自动继承主语言截图，无需重复制作 5 张图。',
        'flt_all': '全部',
        'flt_flag': '需留意',
        'flt_text': '纯文字长尾',
        'qa_ready': '全部 {n} 个市场已过自检，直接确认即可落盘',
        'scope_search': '11 国外 · 无官方热度（仅查搜索前 10）',
        'approve': '采用',
        'tweak': '写意见',
        'note_lbl': '给 Agent 的「{country}」微调意见（自动同步到底栏指令）：',
        'note_ph': '例如：标题换掉某个词、第 2 屏大字调小一点…',
        'shots_title': '商店截图',
        'shots_hint': '点任意图放大并与底稿 / 线上原版并排对照',
        'zoom': '放大对比',
        'has_note': '有意见',
        'todo_title': '本轮未提供原始截屏，待补拍以下屏幕后即可批量重排出图：',
        'lb_cmp_base': '对比：底稿',
        'lb_cmp_raw': '对比：线上原版',
        'lb_prev': '← 上一屏',
        'lb_next': '下一屏 →',
        'lb_close': '✕ 关闭',
        'lb_left_raw': '现线上 App Store 原版',
        'lb_left_base': '底稿参照',
        'lb_right': '本地化重排成品',
        'lb_note_ph': '对这一屏有微调意见？直接写这里，自动记入底栏指令…',
        'lb_note_save': '记入意见',
        'reset': '还原',
        'preview': '看指令',
        'send': '复制发回给 Agent',
        'toast_copy': '已复制到剪贴板',
        'toast_send': '已复制多语种定稿指令，直接粘贴回对话给 Agent 即可',
        'toast_reset': '已还原全部默认采用状态',
        'toast_fail': '复制失败，请手动选中复制',
        'toast_note': '已将第 {idx} 屏意见记入底栏指令',
        'cmd_head': '确认 /aso-localize 第 1 轮方案（{app}），请按以下意见进入第 2 轮精修并落盘：',
        'cmd_ok': '- {country} ({locale})：直接采用，补齐宣传语与完整简介后落盘。',
        'cmd_edit': '- {country} ({locale})：微调后落盘 — {details}。',
        'cmd_drop': '删掉关键词：{terms}',
        'cmd_slides': '截图微调（{notes}）',
        'cmd_foot': '定稿后请写入 fastlane/metadata/<locale>/ 与 app-store-listing/<locale>/。',
        'live_prefix': '现线上：',
        'namesake_ok': '撞名检查通过',
        'namesake_warn': '发现近似名称，建议核对',
        'del_n': '删{n}词',
        'note_n': '{n}条意见',
        'slide_n': '第 {n} 屏',
    },
    'en': {
        'page_title': 'App Store Localization · {app} · Stringers',
        'brand_sub': 'App Store Localization',
        'jump_lbl': 'Markets:',
        'base_tag': 'Base Locale',
        'tog_tr': 'Show back-translation',
        'tog_live': 'Compare live store title',
        'tr_badge': 'TR',
        'name_lbl': 'Name',
        'sub_lbl': 'Subtitle',
        'kw_lbl': 'Keywords',
        'chars': 'chars',
        'bytes': 'bytes',
        'copy': 'Copy',
        'copied': 'Copied',
        'byte_line': '100B line',
        'byte_split': '{in_n} terms inside 100B safe zone, {out_n} beyond',
        'byte_ok': 'All {in_n} terms fit within 100 bytes',
        'click_hint': 'Click any term for evidence · × to mark drop',
        'click_hint_base': 'Click any term for evidence',
        'skip_prefix': 'Skipped literal traps:',
        'ev_empty': 'Click any researched term pill above to inspect Apple Ads popularity, autocomplete, top rivals, and rationale.',
        'ev_title': 'Evidence for "{term}"',
        'ev_pop': 'Apple Ads Pop',
        'ev_sug': 'Autocomplete',
        'ev_th': 'Top-10 Title Hits',
        'ev_rivals': 'Top rivals: ',
        'ev_reason': 'Why: ',
        'slot_name': 'Name',
        'slot_subtitle': 'Subtitle',
        'slot_keywords': 'Keywords',
        'slot_skipped': 'Skipped trap',
        'ui_native': 'Native localized in-app UI',
        'ui_outer': 'Original UI kept inside frame · headlines localized only',
        'ui_text_only': 'Copy-only long tail · inherits primary screenshots',
        'ui_noshots': 'Copy only · captures needed for screenshots',
        'text_only_box': 'Long-tail copy-only locale: locally researched and checked. App Store Connect automatically inherits your primary screenshots — no extra slide set needed.',
        'flt_all': 'All',
        'flt_flag': 'Needs attention',
        'flt_text': 'Copy-only',
        'qa_ready': 'All {n} locales passed QA — confirm to write files',
        'scope_search': 'Outside 11-store Ads data · top-10 search only',
        'approve': 'Approve',
        'tweak': 'Add note',
        'note_lbl': 'Tweak notes for {country} (synced to bottom command):',
        'note_ph': 'e.g. swap one keyword, tighten slide 2 headline…',
        'shots_title': 'Screenshots',
        'shots_hint': 'Click any slide to compare side-by-side with base / live store',
        'zoom': 'Compare',
        'has_note': 'Noted',
        'todo_title': 'No raw captures provided yet — capture these screens to generate localized slides:',
        'lb_cmp_base': 'Compare: Base',
        'lb_cmp_raw': 'Compare: Live',
        'lb_prev': '← Prev',
        'lb_next': 'Next →',
        'lb_close': '✕ Close',
        'lb_left_raw': 'Current Live App Store',
        'lb_left_base': 'Base Reference',
        'lb_right': 'Localized Slide',
        'lb_note_ph': 'Tweak note for this slide? Synced to bottom command…',
        'lb_note_save': 'Save note',
        'reset': 'Reset',
        'preview': 'Preview',
        'send': 'Copy decision for Agent',
        'toast_copy': 'Copied to clipboard',
        'toast_send': 'Copied decision — paste back to your Agent',
        'toast_reset': 'Reset all locale decisions',
        'toast_fail': 'Copy failed — please select and copy manually',
        'toast_note': 'Saved note for slide {idx}',
        'cmd_head': 'Approve /aso-localize Round 1 ({app}) — proceed to Round 2 and write metadata:',
        'cmd_ok': '- {country} ({locale}): approve as-is, complete promotional text & description and save.',
        'cmd_edit': '- {country} ({locale}): apply tweaks then save — {details}.',
        'cmd_drop': 'drop keywords: {terms}',
        'cmd_slides': 'slides ({notes})',
        'cmd_foot': 'Write finalized files to fastlane/metadata/<locale>/ and app-store-listing/<locale>/.',
        'live_prefix': 'Live now: ',
        'namesake_ok': 'No same-space namesake',
        'namesake_warn': 'Similar app name found — verify',
        'del_n': '-{n} kw',
        'note_n': '{n} note(s)',
        'slide_n': 'Slide {n}',
    },
}


def resolve_path(base_dir, src):
    if not src or not isinstance(src, str):
        return ''
    s = src.strip()
    if s.startswith(('data:', 'http://', 'https://')):
        return s
    if os.path.isabs(s):
        return s
    cand = os.path.normpath(os.path.join(base_dir, s))
    if os.path.exists(cand):
        return cand
    parent = os.path.normpath(os.path.join(os.path.dirname(base_dir), s))
    return parent if os.path.exists(parent) else cand


def _resize_to_jpeg_bytes(raw, max_width, quality=84):
    """Resize raw image bytes to a compact JPEG using Pillow, macOS sips, or ffmpeg; None if unavailable."""
    if Image is not None:
        try:
            with Image.open(io.BytesIO(raw)) as im:
                im = im.convert('RGB')
                if max_width and im.width > max_width:
                    nh = max(1, round(im.height * max_width / im.width))
                    im = im.resize((max_width, nh), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                im.save(buf, format='JPEG', quality=quality, optimize=True)
                return buf.getvalue()
        except Exception:
            pass
    sips = shutil.which('sips')
    if sips and max_width:
        try:
            with tempfile.TemporaryDirectory() as tmp:
                inp = os.path.join(tmp, 'in.img')
                out = os.path.join(tmp, 'out.jpg')
                with open(inp, 'wb') as f:
                    f.write(raw)
                subprocess.run([sips, '-Z', str(max_width), '-s', 'format', 'jpeg',
                                '-s', 'formatOptions', str(quality), inp, '--out', out],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=15)
                if os.path.isfile(out):
                    with open(out, 'rb') as f:
                        return f.read()
        except Exception:
            pass
    ffmpeg = shutil.which('ffmpeg')
    if ffmpeg and max_width:
        try:
            with tempfile.TemporaryDirectory() as tmp:
                inp = os.path.join(tmp, 'in.img')
                out = os.path.join(tmp, 'out.jpg')
                with open(inp, 'wb') as f:
                    f.write(raw)
                qval = max(2, min(31, round((100 - quality) / 3.2)))
                subprocess.run([ffmpeg, '-y', '-loglevel', 'error', '-i', inp,
                                '-vf', f"scale='min({max_width},iw)':-2", '-q:v', str(qval), out],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=15)
                if os.path.isfile(out):
                    with open(out, 'rb') as f:
                        return f.read()
        except Exception:
            pass
    return None


def encode_image(src, base_dir, max_width=None, quality=84, embed=True, asset_dir=None):
    """Turn a local path or URL into a compact base64 data URI, or a relative file under
    `asset_dir` when no resizer is available and the raw file would bloat index.html."""
    if not src or not isinstance(src, str):
        return ''
    s = src.strip()
    if s.startswith('data:'):
        return s
    if not embed:
        return s
    raw = None
    ctype = 'image/jpeg'
    ext = '.jpg'
    if s.startswith(('http://', 'https://')):
        try:
            req = urllib.request.Request(s, headers={'User-Agent': USER_AGENT})
            with urllib.request.urlopen(req, timeout=12) as resp:
                raw = resp.read()
                ctype = (resp.headers.get('Content-Type') or 'image/jpeg').split(';')[0].strip()
                ext = mimetypes.guess_extension(ctype) or '.jpg'
        except Exception:
            return ''
    else:
        path = resolve_path(base_dir, s)
        if not os.path.isfile(path):
            return ''
        try:
            with open(path, 'rb') as f:
                raw = f.read()
            ctype = mimetypes.guess_type(path)[0] or 'image/png'
            ext = os.path.splitext(path)[1].lower() or '.png'
        except OSError:
            return ''

    if max_width and raw:
        resized = _resize_to_jpeg_bytes(raw, max_width, quality=quality)
        if resized is not None:
            return 'data:image/jpeg;base64,' + base64.b64encode(resized).decode('ascii')

    if asset_dir and len(raw) > MAX_RAW_EMBED_BYTES:
        os.makedirs(asset_dir, exist_ok=True)
        name = hashlib.sha256(raw).hexdigest()[:12] + ext
        dst = os.path.join(asset_dir, name)
        if not os.path.exists(dst):
            with open(dst, 'wb') as f:
                f.write(raw)
        return os.path.basename(asset_dir) + '/' + name

    return 'data:%s;base64,%s' % (ctype, base64.b64encode(raw).decode('ascii'))


def normalize_terms(terms_in):
    """Accept either a list of term dicts or a dict {term: info}."""
    out = []
    if isinstance(terms_in, dict):
        for k, v in terms_in.items():
            item = dict(v or {})
            item.setdefault('term', k)
            out.append(item)
    elif isinstance(terms_in, list):
        for entry in terms_in:
            if isinstance(entry, dict) and entry.get('term'):
                out.append(dict(entry))
    normalized = []
    for item in out:
        normalized.append({
            'term': str(item.get('term', '')).strip(),
            'slot': str(item.get('slot', 'keywords')).strip().lower(),
            'pop': str(item.get('pop', '—')),
            'pop_rank': str(item.get('pop_rank', '')),
            'suggest': str(item.get('suggest', item.get('sug', '—'))),
            'title_hits': str(item.get('title_hits', '—')),
            'rivals': str(item.get('rivals', '')),
            'reason': str(item.get('reason', '')),
            'skipped': bool(item.get('skipped', False) or item.get('slot') == 'skipped'),
        })
    return normalized


def normalize_locale(loc_in, base_dir, is_base=False, embed=True, asset_dir=None):
    slides_out = []
    for i, sl in enumerate(loc_in.get('slides') or [], 1):
        s = dict(sl or {})
        src = s.get('src') or s.get('file') or ''
        raw_src = s.get('raw') or ''
        thumb = encode_image(src, base_dir, max_width=THUMB_W, quality=80, embed=embed, asset_dir=asset_dir) if src else ''
        if thumb.startswith('img/'):
            large = thumb
        else:
            large = encode_image(src, base_dir, max_width=LARGE_W, quality=85, embed=embed, asset_dir=asset_dir) if src else ''
        raw_uri = encode_image(raw_src, base_dir, max_width=LARGE_W, quality=82, embed=embed, asset_dir=asset_dir) if raw_src else ''
        slides_out.append({
            'idx': int(s.get('idx') or i),
            't': thumb,
            'l': large or thumb,
            'raw': raw_uri,
            'headline': str(s.get('headline', '')),
            'tr': str(s.get('tr', s.get('zh', ''))),
            'size': str(s.get('size', '')),
            'delta': str(s.get('delta', '')),
            'note': str(s.get('note', '')),
            'checks': [str(c) for c in (s.get('checks') or [])],
        })

    live_in = loc_in.get('live') or {}
    ns_in = loc_in.get('namesake') or {}
    return {
        'locale': str(loc_in.get('locale') or ('en-US' if is_base else 'xx')),
        'country': str(loc_in.get('country') or loc_in.get('locale') or ''),
        'flag': str(loc_in.get('flag') or ''),
        'is_base': is_base,
        'ui_status': str(loc_in.get('ui_status') or ('native' if slides_out else 'no_shots')),
        'ui_note': str(loc_in.get('ui_note', '')),
        'data_scope': str(loc_in.get('data_scope', 'apple_ads')),
        'highlight': str(loc_in.get('highlight', '')),
        'font': str(loc_in.get('font', '')),
        'name': str(loc_in.get('name', '')).strip(),
        'name_tr': str(loc_in.get('name_tr', loc_in.get('name_zh', ''))).strip(),
        'subtitle': str(loc_in.get('subtitle', '')).strip(),
        'subtitle_tr': str(loc_in.get('subtitle_tr', loc_in.get('subtitle_zh', ''))).strip(),
        'keywords': str(loc_in.get('keywords', '')).strip(),
        'keywords_tr': str(loc_in.get('keywords_tr', loc_in.get('keywords_zh', ''))).strip(),
        'live': {
            'name': str(live_in.get('name', '')).strip(),
            'note': str(live_in.get('note', '')).strip(),
        } if live_in.get('name') else None,
        'namesake': {
            'safe': bool(ns_in.get('safe', True)),
            'summary': str(ns_in.get('summary', ns_in.get('text', ''))).strip(),
        },
        'terms': normalize_terms(loc_in.get('terms')),
        'slides': slides_out,
        'shots_todo': [str(x) for x in (loc_in.get('shots_todo') or [])],
    }


def prepare_payload(manifest, base_dir, embed=True, asset_dir=None):
    lang = 'en' if str(manifest.get('lang', 'zh')).lower().startswith('en') else 'zh'
    app_in = manifest.get('app') or {}
    icon_uri = encode_image(app_in.get('icon', ''), base_dir, max_width=160, quality=88, embed=embed, asset_dir=asset_dir)

    rows = []
    if manifest.get('base'):
        rows.append(normalize_locale(manifest['base'], base_dir, is_base=True, embed=embed, asset_dir=asset_dir))
    for loc in manifest.get('locales') or []:
        rows.append(normalize_locale(loc, base_dir, is_base=False, embed=embed, asset_dir=asset_dir))
    if not rows:
        raise ValueError('board.json must include at least one entry in "locales" (or "base")')

    return {
        'lang': lang,
        'strings': STRINGS[lang],
        'app': {
            'name': str(app_in.get('name') or 'App'),
            'category': str(app_in.get('category') or ''),
            'date': str(app_in.get('date') or ''),
            'icon': icon_uri,
        },
        'rows': rows,
    }


HTML_TEMPLATE = r'''<!doctype html>
<html lang="__LANG_ATTR__">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>__PAGE_TITLE__</title>
<meta name="robots" content="noindex,nofollow">
<meta name="color-scheme" content="light">
<meta name="theme-color" content="#faf9f5">
<style>
:root{
  --bg:#faf9f5;--card:#ffffff;--chip:#f1f0ec;--stage:#f3f1ea;
  --ink:#121211;--ink2:#4a4945;--ink3:#84827b;--line:#e5e2d9;--line-hi:#bfbaad;
  --pri:#121211;--pri-ink:#ffffff;
  --up:#0d7a53;--up-bg:rgba(13,122,83,.09);--up-line:rgba(13,122,83,.25);
  --warn:#b45309;--warn-bg:rgba(180,83,9,.09);--warn-line:rgba(180,83,9,.26);
  --err:#c22525;--err-bg:rgba(194,37,37,.08);--err-line:rgba(194,37,37,.24);
  --sh:0 1px 2px rgba(18,18,17,.04),0 10px 26px -18px rgba(18,18,17,.22);
  --sans:-apple-system,BlinkMacSystemFont,"SF Pro Display","SF Pro Text","Inter","Segoe UI","PingFang SC","Hiragino Sans GB","Noto Sans CJK SC",sans-serif;
  --mono:ui-monospace,"SF Mono",SFMono-Regular,Menlo,Consolas,monospace;
  --ease:cubic-bezier(.2,.7,.2,1);
}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:var(--bg);color:var(--ink);font-family:var(--sans);-webkit-font-smoothing:antialiased;overflow-x:clip}
button,input,textarea{font:inherit;color:inherit}
button{cursor:pointer;border:0;background:none;-webkit-tap-highlight-color:transparent}
[hidden]{display:none!important}
:focus-visible{outline:2px solid var(--up);outline-offset:2px}

.top{position:sticky;top:0;z-index:50;background:rgba(250,249,245,.92);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);border-bottom:1px solid var(--line)}
.top-in{max-width:1420px;margin:0 auto;padding:10px 24px;display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:9px;font-size:13.5px;color:var(--ink2);white-space:nowrap}
.brand svg{width:24px;height:24px;border-radius:6px;display:block;flex:none}
.brand b{font-weight:750;color:var(--ink)}
.brand em{font-style:normal;color:var(--ink3)}
.app-meta{display:flex;align-items:center;gap:8px;font-size:12.5px;color:var(--ink2)}
.app-meta img,.app-meta .ic-fb{width:24px;height:24px;border-radius:6px;object-fit:cover;box-shadow:0 0 0 1px var(--line);flex:none}
.app-meta .ic-fb{display:grid;place-items:center;background:var(--pri);color:#fff;font-size:11px;font-weight:700}

.wrap{max-width:1420px;margin:0 auto;padding:18px 24px 138px}
.toolbar{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:18px;padding:11px 16px;background:var(--card);border:1px solid var(--line);border-radius:16px;box-shadow:var(--sh)}
.tb-left{display:flex;align-items:center;gap:7px;flex-wrap:wrap}
.tb-lbl{font-size:12px;font-weight:650;color:var(--ink3)}
.jump{height:29px;padding:0 11px;border-radius:999px;font-size:12.5px;font-weight:600;border:1px solid var(--line);background:var(--bg);color:var(--ink2);transition:all .14s;display:inline-flex;align-items:center;gap:5px}
.jump:hover{border-color:var(--ink);color:var(--ink);background:var(--card)}
.jump .st-dot{width:7px;height:7px;border-radius:50%;background:var(--up)}
.jump .st-dot.edit{background:var(--warn)}
.flt-seg{display:inline-flex;background:var(--chip);padding:2px;border-radius:999px;border:1px solid var(--line);gap:2px}
.flt-seg button{padding:4px 10px;border-radius:999px;font-size:12px;font-weight:650;color:var(--ink2);transition:all .14s}
.flt-seg button.on{background:var(--card);color:var(--ink);box-shadow:0 1px 2px rgba(0,0,0,.08)}
.tb-right{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.tog{display:inline-flex;align-items:center;gap:6px;font-size:12.5px;font-weight:600;color:var(--ink2);cursor:pointer;user-select:none}
.tog input{accent-color:var(--up);width:15px;height:15px;cursor:pointer}

.loc-list{display:flex;flex-direction:column;gap:20px}
.loc-card{background:var(--card);border:1px solid var(--line);border-radius:20px;box-shadow:var(--sh);overflow:hidden;transition:border-color .16s}
.loc-card.base{background:#fcfbf8;border-style:dashed;border-color:var(--line-hi)}
.loc-card.edited{border-color:var(--warn-line)}

.loc-head{padding:13px 20px;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;background:linear-gradient(180deg,rgba(250,249,245,.65),transparent)}
.loc-title{display:flex;align-items:center;gap:9px;flex-wrap:wrap}
.flag{font-size:19px;line-height:1}
.loc-title h2{font-size:16px;font-weight:750;letter-spacing:-.01em}
.loc-code{font:600 11.5px/1 var(--mono);padding:3px 8px;border-radius:6px;background:var(--chip);color:var(--ink2)}
.badge{display:inline-flex;align-items:center;gap:4px;font-size:11.5px;font-weight:650;padding:4px 10px;border-radius:999px;background:var(--up-bg);color:var(--up);border:1px solid var(--up-line)}
.badge.warn{background:var(--warn-bg);color:var(--warn);border-color:var(--warn-line)}
.badge.muted{background:var(--chip);color:var(--ink2);border-color:var(--line)}

.loc-acts{display:flex;align-items:center;gap:7px;flex-wrap:wrap}
.gain-chip{font-size:12px;font-weight:600;color:var(--up);background:var(--up-bg);padding:4px 10px;border-radius:999px}
.dec-btn{height:30px;padding:0 12px;border-radius:999px;font-size:12px;font-weight:650;border:1px solid var(--line);color:var(--ink2);background:var(--card);transition:all .14s}
.dec-btn:hover{border-color:var(--line-hi);color:var(--ink)}
.dec-btn.ok-on{border-color:var(--up-line);background:var(--up);color:#fff}
.dec-btn.edit-on{border-color:var(--warn-line);background:var(--warn);color:#fff}

.loc-body{display:grid;grid-template-columns:minmax(380px,465px) minmax(0,1fr)}
.copy-col{padding:16px 20px 18px;border-right:1px solid var(--line);display:flex;flex-direction:column;gap:14px;min-width:0}
.shots-col{padding:16px 18px 18px;display:flex;flex-direction:column;gap:10px;min-width:0;background:rgba(250,249,245,.45)}

.field-row{display:flex;flex-direction:column;gap:5px}
.f-hd{display:flex;align-items:center;justify-content:space-between;gap:8px}
.f-lbl{display:flex;align-items:center;gap:7px;font-size:11.5px;font-weight:700;color:var(--ink3);text-transform:uppercase;letter-spacing:.03em}
.f-cnt{font:600 11.5px/1 var(--mono);color:var(--up);font-variant-numeric:tabular-nums}
.f-cnt.warn{color:var(--warn)}
.f-cnt.over{color:var(--err)}
.cp-mini{font-size:11.5px;font-weight:600;color:var(--ink3);padding:2px 8px;border-radius:999px;border:1px solid var(--line);background:var(--card);transition:all .12s}
.cp-mini:hover{color:var(--ink);border-color:var(--line-hi)}
.cp-mini.ok{color:var(--up);border-color:var(--up-line);background:var(--up-bg)}

.f-val{font-size:16px;font-weight:750;line-height:1.35;color:var(--ink);letter-spacing:-.01em;word-break:break-word}
.f-val.sub{font-size:14px;font-weight:650;color:var(--ink2)}
.f-tr{font-size:12px;color:var(--ink3);line-height:1.45;display:flex;align-items:baseline;gap:5px}
.f-tr b{font-size:10px;font-weight:700;padding:1px 4px;border-radius:4px;background:var(--chip);color:var(--ink3);flex:none}
.f-live{font-size:12px;color:var(--err);background:var(--err-bg);border:1px solid var(--err-line);border-radius:9px;padding:6px 9px;line-height:1.45;margin-top:2px}
.f-live s{opacity:.85}
.f-live span{display:block;font-size:11.5px;color:#8a2020;margin-top:2px}

.kw-bar-wrap{margin:4px 0 6px}
.segbar{display:flex;gap:2px;height:7px;align-items:center;width:100%}
.segbar .sb{height:5px;border-radius:3px;background:var(--up);opacity:.82;min-width:4px;cursor:pointer;transition:all .14s}
.segbar .sb.out{background:#cfc9bc}
.segbar .sb.drop{background:#e5e2d9;opacity:.45}
.segbar .sb.sel{opacity:1;height:7px;background:var(--pri)}
.segbar .cut{width:2px;height:13px;background:var(--ink);border-radius:1px;flex:none;margin:0 2px}
.kw-byte-tip{font:500 11px/1.3 var(--mono);color:var(--ink3);margin-top:4px;display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap}

.pills{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:2px}
.pill{display:inline-flex;align-items:center;gap:4px;height:27px;padding:0 6px 0 10px;border-radius:999px;font-size:12px;font-weight:600;border:1px solid var(--up-line);background:var(--up-bg);color:var(--up);transition:all .13s;cursor:pointer}
.pill.out{border-color:var(--line);background:var(--chip);color:var(--ink2)}
.pill.core{border-color:rgba(13,122,83,.45);background:rgba(13,122,83,.14);color:#085c3e}
.pill.skip{border-color:var(--err-line);background:var(--err-bg);color:var(--err);text-decoration:line-through}
.pill:hover{border-color:var(--ink)}
.pill.sel{background:var(--pri);color:#fff;border-color:var(--pri);text-decoration:none}
.pill.dropped{background:transparent;border-style:dashed;border-color:var(--line-hi);color:var(--ink3);text-decoration:line-through;opacity:.7}
.pill .x{display:grid;place-items:center;width:16px;height:16px;border-radius:50%;font-size:12px;line-height:1;opacity:.6}
.pill .x:hover{opacity:1;background:rgba(128,128,128,.2)}
.cut-tag{font:650 10.5px/1 var(--mono);color:var(--ink2);padding:2px 6px;border-left:2px solid var(--ink)}
.skip-row{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:6px;font-size:11.5px;color:var(--ink3)}

.ev-card{margin-top:6px;padding:11px 13px;border-radius:13px;background:#faf9f5;border:1px solid var(--line);font-size:12px;line-height:1.5}
.ev-top{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:6px;flex-wrap:wrap}
.ev-top b{font-size:13.5px;color:var(--ink)}
.ev-slot{font-size:11px;font-weight:650;padding:2px 7px;border-radius:999px;background:var(--up-bg);color:var(--up)}
.ev-slot.skip{background:var(--err-bg);color:var(--err)}
.ev-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;padding:6px 0;border-top:1px solid var(--line);border-bottom:1px solid var(--line);margin-bottom:6px}
.ev-grid small{display:block;font-size:10.5px;color:var(--ink3)}
.ev-grid strong{font-size:12.5px;color:var(--ink);font-variant-numeric:tabular-nums}
.ev-p{color:var(--ink2)}
.ev-p b{color:var(--ink)}

.ns-line{font-size:11.5px;color:var(--ink3);padding-top:8px;border-top:1px dashed var(--line);display:flex;align-items:flex-start;gap:6px;line-height:1.45}
.ns-line i{width:7px;height:7px;border-radius:50%;background:var(--up);margin-top:5px;flex:none}
.ns-line i.warn{background:var(--warn)}

.note-box{margin-top:6px;padding:10px 12px;border-radius:12px;background:var(--warn-bg);border:1px solid var(--warn-line)}
.note-box label{display:block;font-size:11.5px;font-weight:700;color:var(--warn);margin-bottom:5px}
.note-box textarea{width:100%;min-height:56px;padding:8px 10px;border-radius:9px;border:1px solid var(--warn-line);background:#fff;font-size:12.5px;resize:vertical;line-height:1.45}

.shots-hd{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;font-size:12px;color:var(--ink3)}
.shots-hd b{color:var(--ink2);font-weight:650}
.shots-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px}
.shot-item{display:flex;flex-direction:column;gap:6px;cursor:pointer}
.shot-thumb{position:relative;border-radius:12px;overflow:hidden;border:1px solid var(--line);background:#eef5f0;aspect-ratio:1290/2796;transition:transform .18s var(--ease),box-shadow .18s var(--ease),border-color .18s}
.shot-item:hover .shot-thumb{transform:translateY(-3px);box-shadow:0 14px 28px -14px rgba(18,18,17,.36);border-color:var(--ink)}
.shot-thumb img{width:100%;height:100%;object-fit:cover;display:block}
.shot-ph{width:100%;height:100%;display:grid;place-items:center;padding:10px;text-align:center;font-size:11.5px;color:var(--ink3);background:var(--chip)}
.shot-idx{position:absolute;top:6px;left:6px;font:700 10px/1 var(--mono);padding:3px 6px;border-radius:6px;background:rgba(18,18,17,.74);color:#fff}
.shot-zoom{position:absolute;right:6px;bottom:6px;font-size:10.5px;font-weight:650;padding:3px 7px;border-radius:999px;background:rgba(255,255,255,.92);color:var(--ink);opacity:0;transition:opacity .15s;box-shadow:0 2px 8px rgba(0,0,0,.15)}
.shot-item:hover .shot-zoom{opacity:1}
.shot-cap{font-size:11px;color:var(--ink3);line-height:1.35;display:flex;align-items:center;justify-content:space-between;gap:4px}
.shot-cap b{color:var(--up);font-weight:650;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.shot-cap span{font-family:var(--mono);font-size:10.5px;flex:none}

.todo-box{padding:16px 18px;border-radius:14px;background:var(--card);border:1px dashed var(--line-hi);font-size:13px;color:var(--ink2);line-height:1.6}
.todo-box h3{font-size:13px;font-weight:700;color:var(--ink);margin-bottom:8px}
.todo-box ol{padding-left:18px;display:flex;flex-direction:column;gap:4px}

.modal-bg{position:fixed;inset:0;z-index:80;background:rgba(18,18,17,.74);-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);display:flex;align-items:center;justify-content:center;padding:20px}
.modal{width:min(1080px,100%);max-height:92vh;background:var(--card);border-radius:22px;overflow:hidden;display:flex;flex-direction:column;box-shadow:0 30px 70px -20px rgba(0,0,0,.55)}
.modal-hd{padding:14px 20px;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.modal-hd h3{font-size:15px;font-weight:750}
.modal-nav{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.m-btn{height:30px;padding:0 12px;border-radius:999px;font-size:12px;font-weight:650;border:1px solid var(--line);background:var(--bg);color:var(--ink2)}
.m-btn:hover{border-color:var(--ink);color:var(--ink)}
.m-btn.on{background:var(--pri);color:#fff;border-color:var(--pri)}
.modal-body{padding:18px 22px;overflow-y:auto;display:grid;grid-template-columns:1fr 1fr;gap:22px;align-items:start}
.modal-body.single{grid-template-columns:1fr}
.lb-col{display:flex;flex-direction:column;align-items:center;gap:8px}
.lb-lbl{font-size:12px;font-weight:700;color:var(--ink2)}
.lb-col img{width:100%;max-width:340px;border-radius:16px;border:1px solid var(--line);box-shadow:0 16px 36px -18px rgba(0,0,0,.38);display:block}
.modal-foot{padding:14px 22px;border-top:1px solid var(--line);background:#faf9f5;display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap}
.lb-specs{display:flex;gap:7px;flex-wrap:wrap;align-items:center;font-size:12px}
.spec-pill{padding:4px 10px;border-radius:999px;background:var(--card);border:1px solid var(--line);color:var(--ink2);font-weight:600}
.spec-pill.ok{background:var(--up-bg);border-color:var(--up-line);color:var(--up)}
.lb-note{display:flex;gap:8px;align-items:center;flex:1;min-width:250px;justify-content:flex-end}
.lb-note input{flex:1;max-width:360px;height:34px;padding:0 12px;border-radius:999px;border:1px solid var(--line-hi);background:#fff;font-size:12.5px}

.bar{position:fixed;left:50%;bottom:16px;transform:translateX(-50%);z-index:65;width:min(760px,calc(100vw - 28px));border-radius:999px;background:rgba(255,255,255,.96);-webkit-backdrop-filter:blur(18px);backdrop-filter:blur(18px);border:1px solid rgba(18,18,17,.14);box-shadow:0 22px 54px -18px rgba(18,18,17,.4),0 2px 8px rgba(18,18,17,.06);overflow:hidden}
.bar.open{border-radius:20px}
.bar-pre{padding:12px 18px;border-bottom:1px solid var(--line);background:#faf9f5}
.bar-pre pre{font:400 12.5px/1.6 var(--sans);color:var(--ink2);white-space:pre-wrap;max-height:220px;overflow-y:auto}
.bar-main{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:9px 10px 9px 18px;flex-wrap:wrap}
.bar-stat{display:flex;align-items:center;gap:8px;font-size:12.5px;font-weight:650;color:var(--ink);flex-wrap:wrap}
.bar-stat i{width:8px;height:8px;border-radius:50%;background:var(--up);display:inline-block;flex:none}
.bar-acts{display:flex;align-items:center;gap:6px;flex:none}
.btn{height:36px;padding:0 14px;border-radius:999px;font-size:12.5px;font-weight:650;white-space:nowrap;transition:all .14s}
.btn.pri{background:var(--pri);color:#fff}
.btn.pri:hover{background:#2c2b29}
.btn.line{border:1px solid var(--line);color:var(--ink2);background:var(--card)}
.btn.line:hover{border-color:var(--line-hi);color:var(--ink)}

.toast{position:fixed;left:50%;bottom:88px;transform:translate(-50%,8px);opacity:0;pointer-events:none;background:var(--pri);color:#fff;padding:9px 16px;border-radius:999px;font-size:13px;font-weight:550;box-shadow:0 12px 28px -10px rgba(0,0,0,.45);transition:all .2s var(--ease);z-index:95}
.toast.on{opacity:1;transform:translate(-50%,0)}

@media(max-width:1120px){
  .loc-body{grid-template-columns:1fr}
  .copy-col{border-right:0;border-bottom:1px solid var(--line)}
}
@media(max-width:700px){
  .wrap{padding:14px 14px 150px}
  .shots-grid{grid-template-columns:repeat(3,minmax(0,1fr))}
  .modal-body{grid-template-columns:1fr}
}
</style>
</head>
<body>

<header class="top">
  <div class="top-in">
    <div class="brand">__BRAND_SVG__<b>Stringers</b><em>·</em><span id="brandSub"></span></div>
    <div class="app-meta" id="appMeta"></div>
  </div>
</header>

<main class="wrap">
  <div class="toolbar">
    <div class="tb-left" id="jumpBar"></div>
    <div class="tb-right">
      <div class="flt-seg" id="fltSeg" hidden></div>
      <label class="tog" id="lblTr"><input type="checkbox" id="chkTr" checked><span id="txtTr"></span></label>
      <label class="tog" id="lblLive"><input type="checkbox" id="chkLive" checked><span id="txtLive"></span></label>
    </div>
  </div>
  <div class="loc-list" id="locList"></div>
</main>

<div class="modal-bg" id="lightbox" hidden onclick="if(event.target===this)closeLightbox()">
  <div class="modal" role="dialog" aria-modal="true">
    <div class="modal-hd">
      <h3 id="lbTitle"></h3>
      <div class="modal-nav">
        <button type="button" class="m-btn" id="lbCmpBase" onclick="setLbLeft('base')"></button>
        <button type="button" class="m-btn" id="lbCmpRaw" onclick="setLbLeft('raw')"></button>
        <button type="button" class="m-btn" id="lbPrev" onclick="stepLb(-1)"></button>
        <button type="button" class="m-btn" id="lbNext" onclick="stepLb(1)"></button>
        <button type="button" class="m-btn" id="lbClose" onclick="closeLightbox()"></button>
      </div>
    </div>
    <div class="modal-body" id="lbBody">
      <div class="lb-col" id="lbLeftCol">
        <div class="lb-lbl" id="lbLeftLbl"></div>
        <img id="lbLeftImg" src="" alt="">
      </div>
      <div class="lb-col">
        <div class="lb-lbl" id="lbRightLbl"></div>
        <img id="lbRightImg" src="" alt="">
      </div>
    </div>
    <div class="modal-foot">
      <div class="lb-specs" id="lbSpecs"></div>
      <div class="lb-note" id="lbNoteWrap">
        <input type="text" id="lbNoteIn">
        <button type="button" class="btn line" id="lbNoteSave" onclick="saveLbNote()"></button>
      </div>
    </div>
  </div>
</div>

<div class="bar" id="decBar">
  <div class="bar-pre" id="barPre" hidden><pre id="barPreText"></pre></div>
  <div class="bar-main">
    <div class="bar-stat" id="barStat"></div>
    <div class="bar-acts">
      <button type="button" class="btn line" id="btnReset" onclick="resetDecisions()" hidden></button>
      <button type="button" class="btn line" id="btnPreview" onclick="togglePreview()"></button>
      <button type="button" class="btn pri" id="btnSend" onclick="copyDecision()"></button>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
const DATA = __PAYLOAD_JSON__;
const S = DATA.strings;
const BASE_ROW = DATA.rows.find(r => r.is_base) || null;
const TARGET_ROWS = DATA.rows.filter(r => !r.is_base);

const state = {
  showTr: true,
  showLive: true,
  filter: 'all',
  selectedTerm: {},
  dropped: {},
  status: {},
  notes: {},
  slideNotes: {},
  lb: { open: false, locale: '', idx: 1, leftMode: 'base' },
  barOpen: false,
};

DATA.rows.forEach(r => {
  state.dropped[r.locale] = new Set();
  state.status[r.locale] = 'approve';
  state.notes[r.locale] = '';
  const firstTerm = (r.terms || []).find(t => !t.skipped);
  state.selectedTerm[r.locale] = (!r.is_base && firstTerm) ? firstTerm.term : null;
});

function fmt(tpl, vars) {
  return String(tpl || '').replace(/\{(\w+)\}/g, (_, k) => (vars && vars[k] !== undefined) ? vars[k] : '');
}
function esc(s) {
  return String(s || '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function utf8Bytes(str) {
  return new TextEncoder().encode(str || '').length;
}
function splitKeywords(raw) {
  const parts = String(raw || '').split(',').map(s => s.trim()).filter(Boolean);
  let acc = 0;
  return parts.map((term, i) => {
    const b = utf8Bytes(term) + (i > 0 ? 1 : 0);
    acc += b;
    return { term, bytes: utf8Bytes(term), cumBytes: acc, inside: acc <= 100 };
  });
}
function toast(msg) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.classList.add('on');
  clearTimeout(window._tt);
  window._tt = setTimeout(() => el.classList.remove('on'), 2400);
}
function copyText(text, msg) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(() => toast(msg)).catch(() => fallbackCopy(text, msg));
  } else {
    fallbackCopy(text, msg);
  }
}
function fallbackCopy(text, msg) {
  const ta = document.createElement('textarea');
  ta.value = text;
  document.body.appendChild(ta);
  ta.select();
  try { document.execCommand('copy'); toast(msg); } catch (e) { toast(S.toast_fail); }
  ta.remove();
}
function jumpTo(locale) {
  const el = document.getElementById('loc-' + locale);
  if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
}
function slotLabel(slot) {
  if (slot === 'name') return S.slot_name;
  if (slot === 'subtitle') return S.slot_subtitle;
  if (slot === 'skipped') return S.slot_skipped;
  return S.slot_keywords;
}

function renderHeader() {
  document.getElementById('brandSub').textContent = S.brand_sub;
  const app = DATA.app;
  const ic = app.icon
    ? `<img src="${app.icon}" alt="">`
    : `<span class="ic-fb">${esc((app.name || 'A')[0].toUpperCase())}</span>`;
  const metaParts = [app.category, app.date].filter(Boolean).join(' · ');
  document.getElementById('appMeta').innerHTML = `${ic}<span><b>${esc(app.name)}</b>${metaParts ? ' · ' + esc(metaParts) : ''}</span>`;
  document.getElementById('txtTr').textContent = S.tog_tr;
  document.getElementById('txtLive').textContent = S.tog_live;
  document.getElementById('lblTr').hidden = !DATA.rows.some(r => r.name_tr || r.subtitle_tr || r.keywords_tr);
  document.getElementById('lblLive').hidden = !DATA.rows.some(r => r.live && r.live.name);

  document.getElementById('lbCmpBase').textContent = S.lb_cmp_base;
  document.getElementById('lbCmpRaw').textContent = S.lb_cmp_raw;
  document.getElementById('lbPrev').textContent = S.lb_prev;
  document.getElementById('lbNext').textContent = S.lb_next;
  document.getElementById('lbClose').textContent = S.lb_close;
  document.getElementById('lbNoteIn').placeholder = S.lb_note_ph;
  document.getElementById('lbNoteSave').textContent = S.lb_note_save;
  document.getElementById('btnReset').textContent = S.reset;
  document.getElementById('btnPreview').textContent = S.preview;
  document.getElementById('btnSend').textContent = S.send;
}

function renderEvidence(row) {
  const active = state.selectedTerm[row.locale];
  const info = active && (row.terms || []).find(t => t.term === active);
  if (!info) {
    if (row.is_base) return '';
    return `<div class="ev-card"><div class="ev-p" style="color:var(--ink3)">${esc(S.ev_empty)}</div></div>`;
  }
  const slotCls = info.skipped ? 'ev-slot skip' : 'ev-slot';
  return `
    <div class="ev-card">
      <div class="ev-top">
        <b>${esc(fmt(S.ev_title, { term: info.term }))}</b>
        <span class="${slotCls}">${esc(slotLabel(info.slot))}${info.pop_rank ? ' · ' + esc(info.pop_rank) : ''}</span>
      </div>
      <div class="ev-grid">
        <div><small>${esc(S.ev_pop)}</small><strong>${esc(info.pop)}</strong></div>
        <div><small>${esc(S.ev_sug)}</small><strong>${esc(info.suggest)}</strong></div>
        <div><small>${esc(S.ev_th)}</small><strong>${esc(info.title_hits)}</strong></div>
      </div>
      ${info.rivals ? `<div class="ev-p"><b>${esc(S.ev_rivals)}</b>${esc(info.rivals)}</div>` : ''}
      ${info.reason ? `<div class="ev-p" style="margin-top:3px"><b>${esc(S.ev_reason)}</b>${esc(info.reason)}</div>` : ''}
    </div>`;
}

function isRowFlagged(row) {
  if (row.is_base) return false;
  return row.ui_status === 'outer_only' || row.data_scope === 'search_only' || (row.namesake && row.namesake.safe === false) || isLocaleDirty(row.locale);
}
function setFilter(mode) {
  state.filter = mode;
  renderBoard();
}

function renderBoard() {
  const flagCount = TARGET_ROWS.filter(isRowFlagged).length;
  const textOnlyCount = TARGET_ROWS.filter(r => r.ui_status === 'text_only').length;
  const fltEl = document.getElementById('fltSeg');
  if (TARGET_ROWS.length >= 4 || textOnlyCount > 0) {
    fltEl.hidden = false;
    fltEl.innerHTML = [
      `<button type="button" class="${state.filter === 'all' ? 'on' : ''}" onclick="setFilter('all')">${esc(S.flt_all)} (${TARGET_ROWS.length})</button>`,
      `<button type="button" class="${state.filter === 'flag' ? 'on' : ''}" onclick="setFilter('flag')">${esc(S.flt_flag)} (${flagCount})</button>`,
      textOnlyCount ? `<button type="button" class="${state.filter === 'text' ? 'on' : ''}" onclick="setFilter('text')">${esc(S.flt_text)} (${textOnlyCount})</button>` : '',
    ].join('');
  } else {
    fltEl.hidden = true;
  }

  const visibleRows = DATA.rows.filter(r => {
    if (r.is_base) return state.filter === 'all';
    if (state.filter === 'flag') return isRowFlagged(r);
    if (state.filter === 'text') return r.ui_status === 'text_only';
    return true;
  });

  // Jump bar
  document.getElementById('jumpBar').innerHTML = `<span class="tb-lbl">${esc(S.jump_lbl)}</span>` + visibleRows.map(r => {
    const dirty = !r.is_base && isLocaleDirty(r.locale);
    const dot = r.is_base ? '' : `<span class="st-dot ${dirty ? 'edit' : ''}"></span>`;
    return `<button type="button" class="jump" onclick="jumpTo('${esc(r.locale)}')">${dot}${esc(r.flag)} ${esc(r.locale)} ${esc(r.country)}</button>`;
  }).join('');

  document.getElementById('locList').innerHTML = visibleRows.map(row => {
    const isBase = row.is_base;
    const dropped = state.dropped[row.locale];
    const st = state.status[row.locale];
    const dirty = !isBase && isLocaleDirty(row.locale);
    const kwItems = splitKeywords(row.keywords);
    const totalChars = row.keywords.length;
    const totalBytes = utf8Bytes(row.keywords);
    const inCount = kwItems.filter(k => k.inside).length;
    const outCount = kwItems.length - inCount;

    const kwSet = new Set(kwItems.map(k => k.term));
    const coreTerms = (row.terms || []).filter(t => !t.skipped && !kwSet.has(t.term));
    const skipTerms = (row.terms || []).filter(t => t.skipped);

    let cutBar = false;
    const segBars = kwItems.map(k => {
      let cut = '';
      if (!k.inside && !cutBar) { cutBar = true; cut = `<span class="cut" title="${esc(S.byte_line)}"></span>`; }
      const cls = ['sb', k.inside ? '' : 'out', dropped.has(k.term) ? 'drop' : '', state.selectedTerm[row.locale] === k.term ? 'sel' : ''].filter(Boolean).join(' ');
      return `${cut}<span class="${cls}" style="flex:${k.bytes}" title="${esc(k.term)} (${k.bytes}B)" onclick="selectTerm('${esc(row.locale)}','${esc(k.term)}')"></span>`;
    }).join('');

    const corePills = coreTerms.map(t => {
      const sel = state.selectedTerm[row.locale] === t.term ? 'sel' : '';
      return `<button type="button" class="pill core ${sel}" onclick="selectTerm('${esc(row.locale)}','${esc(t.term)}')">★ ${esc(t.term)}</button>`;
    }).join('');

    let cutPill = false;
    const kwPills = kwItems.map(k => {
      let cut = '';
      if (!k.inside && !cutPill) { cutPill = true; cut = `<span class="cut-tag">${esc(S.byte_line)}</span>`; }
      const isDrop = dropped.has(k.term);
      const cls = ['pill', k.inside ? '' : 'out', state.selectedTerm[row.locale] === k.term ? 'sel' : '', isDrop ? 'dropped' : ''].filter(Boolean).join(' ');
      const xBtn = isBase ? '' : `<span class="x" onclick="event.stopPropagation();toggleDrop('${esc(row.locale)}','${esc(k.term)}')">×</span>`;
      return `${cut}<button type="button" class="${cls}" onclick="selectTerm('${esc(row.locale)}','${esc(k.term)}')">${esc(k.term)}${xBtn}</button>`;
    }).join('');

    const skipRow = skipTerms.length ? `<div class="skip-row"><span>${esc(S.skip_prefix)}</span>${skipTerms.map(t => {
      const sel = state.selectedTerm[row.locale] === t.term ? 'sel' : '';
      return `<button type="button" class="pill skip ${sel}" onclick="selectTerm('${esc(row.locale)}','${esc(t.term)}')">${esc(t.term)}</button>`;
    }).join('')}</div>` : '';

    // Badges
    const badges = [];
    if (isBase) {
      badges.push(`<span class="badge muted">${esc(row.ui_note || S.base_tag)}</span>`);
    } else {
      if (row.ui_status === 'outer_only') badges.push(`<span class="badge warn">⚠ ${esc(row.ui_note || S.ui_outer)}</span>`);
      else if (row.ui_status === 'text_only') badges.push(`<span class="badge muted">${esc(row.ui_note || S.ui_text_only)}</span>`);
      else if (row.ui_status === 'no_shots') badges.push(`<span class="badge muted">${esc(row.ui_note || S.ui_noshots)}</span>`);
      else badges.push(`<span class="badge">✓ ${esc(row.ui_note || S.ui_native)}</span>`);
      if (row.data_scope === 'search_only') badges.push(`<span class="badge warn">${esc(S.scope_search)}</span>`);
    }

    const acts = isBase ? '' : `
      <div class="loc-acts">
        ${row.highlight ? `<span class="gain-chip">${esc(row.highlight)}</span>` : ''}
        <button type="button" class="dec-btn ${st === 'approve' ? 'ok-on' : ''}" onclick="setStatus('${esc(row.locale)}','approve')">✓ ${esc(S.approve)}</button>
        <button type="button" class="dec-btn ${st === 'edit' ? 'edit-on' : ''}" onclick="setStatus('${esc(row.locale)}','edit')">✎ ${esc(S.tweak)}</button>
      </div>`;

    const noteDrawer = (!isBase && st === 'edit') ? `
      <div class="note-box">
        <label>${esc(fmt(S.note_lbl, { country: row.country }))}</label>
        <textarea placeholder="${esc(S.note_ph)}" oninput="updateNote('${esc(row.locale)}',this.value)">${esc(state.notes[row.locale] || '')}</textarea>
      </div>` : '';

    const rightPanel = row.slides && row.slides.length ? `
      <div class="shots-hd">
        <span><b>${esc(S.shots_title)}</b>${row.font ? ' · ' + esc(row.font) : ''}</span>
        <span>${esc(S.shots_hint)}</span>
      </div>
      <div class="shots-grid">${row.slides.map(sl => {
        const snote = state.slideNotes[row.locale + ':' + sl.idx];
        const imgHtml = sl.t ? `<img src="${sl.t}" alt="P${sl.idx}" loading="lazy">` : `<div class="shot-ph">${esc(sl.headline || ('P' + sl.idx))}</div>`;
        const chk = snote ? ('✎ ' + S.has_note) : (sl.checks && sl.checks.length ? ('✓ ' + sl.checks[0]) : '');
        return `
          <div class="shot-item" onclick="openLightbox('${esc(row.locale)}',${sl.idx})">
            <div class="shot-thumb">
              ${imgHtml}
              <span class="shot-idx">P${sl.idx}</span>
              <span class="shot-zoom">${esc(S.zoom)}</span>
            </div>
            <div class="shot-cap"><b>${esc(chk)}</b><span>${esc(sl.size)}</span></div>
          </div>`;
      }).join('')}</div>` : row.ui_status === 'text_only' ? `
      <div class="todo-box">
        <h3>${esc(row.ui_note || S.ui_text_only)}</h3>
        <p>${esc(S.text_only_box)}</p>
      </div>` : `
      <div class="todo-box">
        <h3>${esc(S.todo_title)}</h3>
        <ol>${(row.shots_todo && row.shots_todo.length ? row.shots_todo : ['Screen 1', 'Screen 2', 'Screen 3', 'Screen 4', 'Screen 5']).map(x => `<li>${esc(x)}</li>`).join('')}</ol>
      </div>`;

    const nsText = row.namesake && row.namesake.summary
      ? row.namesake.summary
      : (row.namesake && row.namesake.safe === false ? S.namesake_warn : S.namesake_ok);

    return `
      <article class="loc-card ${isBase ? 'base' : ''} ${dirty ? 'edited' : ''}" id="loc-${esc(row.locale)}">
        <div class="loc-head">
          <div class="loc-title">
            ${row.flag ? `<span class="flag">${esc(row.flag)}</span>` : ''}
            <h2>${esc(row.country)}</h2>
            <span class="loc-code">${esc(row.locale)}</span>
            ${badges.join('')}
          </div>
          ${acts}
        </div>
        <div class="loc-body">
          <div class="copy-col">
            <div class="field-row">
              <div class="f-hd">
                <span class="f-lbl">${esc(S.name_lbl)} <span class="f-cnt ${row.name.length > 30 ? 'over' : ''}">${row.name.length}/30</span></span>
                <button type="button" class="cp-mini" onclick="copyText('${esc(row.name)}','${esc(S.toast_copy)}')">${esc(S.copy)}</button>
              </div>
              <div class="f-val">${esc(row.name)}</div>
              ${(state.showTr && row.name_tr) ? `<div class="f-tr"><b>${esc(S.tr_badge)}</b><span>${esc(row.name_tr)}</span></div>` : ''}
              ${(!isBase && state.showLive && row.live && row.live.name) ? `<div class="f-live">${esc(S.live_prefix)}<s>${esc(row.live.name)}</s>${row.live.note ? `<span>${esc(row.live.note)}</span>` : ''}</div>` : ''}
            </div>

            <div class="field-row">
              <div class="f-hd">
                <span class="f-lbl">${esc(S.sub_lbl)} <span class="f-cnt ${row.subtitle.length > 30 ? 'over' : ''}">${row.subtitle.length}/30</span></span>
                <button type="button" class="cp-mini" onclick="copyText('${esc(row.subtitle)}','${esc(S.toast_copy)}')">${esc(S.copy)}</button>
              </div>
              <div class="f-val sub">${esc(row.subtitle)}</div>
              ${(state.showTr && row.subtitle_tr) ? `<div class="f-tr"><b>${esc(S.tr_badge)}</b><span>${esc(row.subtitle_tr)}</span></div>` : ''}
            </div>

            <div class="field-row">
              <div class="f-hd">
                <span class="f-lbl">${esc(S.kw_lbl)} <span class="f-cnt ${totalChars > 100 ? 'over' : (totalBytes > 100 ? 'warn' : '')}">${totalChars}/100 ${esc(S.chars)} · ${totalBytes} ${esc(S.bytes)}</span></span>
                <button type="button" class="cp-mini" onclick="copyText('${esc(row.keywords)}','${esc(S.toast_copy)}')">${esc(S.copy)}</button>
              </div>
              <div class="kw-bar-wrap">
                <div class="segbar">${segBars}</div>
                <div class="kw-byte-tip">
                  <span>${esc(outCount > 0 ? fmt(S.byte_split, { in_n: inCount, out_n: outCount }) : fmt(S.byte_ok, { in_n: inCount }))}</span>
                  <span>${esc(isBase ? S.click_hint_base : S.click_hint)}</span>
                </div>
              </div>
              <div class="pills">${corePills}${kwPills}</div>
              ${skipRow}
              ${(state.showTr && row.keywords_tr) ? `<div class="f-tr" style="margin-top:4px"><b>${esc(S.tr_badge)}</b><span>${esc(row.keywords_tr)}</span></div>` : ''}
              ${renderEvidence(row)}
            </div>

            ${noteDrawer}
            <div class="ns-line"><i class="${row.namesake && row.namesake.safe === false ? 'warn' : ''}"></i><span>${esc(nsText)}</span></div>
          </div>
          <div class="shots-col">${rightPanel}</div>
        </div>
      </article>`;
  }).join('');

  renderBar();
}

function isLocaleDirty(locale) {
  const drops = state.dropped[locale] ? state.dropped[locale].size : 0;
  const note = (state.notes[locale] || '').trim().length > 0;
  const sNotes = Object.entries(state.slideNotes).some(([k, v]) => k.startsWith(locale + ':') && v.trim());
  return state.status[locale] === 'edit' || drops > 0 || note || sNotes;
}

function selectTerm(locale, term) {
  state.selectedTerm[locale] = term;
  renderBoard();
}
function toggleDrop(locale, term) {
  const s = state.dropped[locale];
  if (s.has(term)) s.delete(term); else s.add(term);
  renderBoard();
}
function setStatus(locale, st) {
  state.status[locale] = st;
  renderBoard();
}
function updateNote(locale, val) {
  state.notes[locale] = val;
  renderBar();
}

function buildInstruction() {
  const rows = TARGET_ROWS.length ? TARGET_ROWS : DATA.rows;
  const lines = [fmt(S.cmd_head, { app: DATA.app.name })];
  rows.forEach(r => {
    const drops = Array.from(state.dropped[r.locale] || []);
    const note = (state.notes[r.locale] || '').trim();
    const sNotes = Object.entries(state.slideNotes)
      .filter(([k, v]) => k.startsWith(r.locale + ':') && v.trim())
      .map(([k, v]) => 'P' + k.split(':')[1] + ': ' + v.trim());
    const extras = [];
    if (drops.length) extras.push(fmt(S.cmd_drop, { terms: drops.join(', ') }));
    if (note) extras.push(note);
    if (sNotes.length) extras.push(fmt(S.cmd_slides, { notes: sNotes.join('; ') }));
    if (state.status[r.locale] === 'approve' && !extras.length) {
      lines.push(fmt(S.cmd_ok, { country: r.country, locale: r.locale }));
    } else {
      lines.push(fmt(S.cmd_edit, { country: r.country, locale: r.locale, details: extras.join('; ') || '...' }));
    }
  });
  lines.push(S.cmd_foot);
  return lines.join('\n');
}

function renderBar() {
  const rows = TARGET_ROWS.length ? TARGET_ROWS : DATA.rows;
  const parts = rows.map(r => {
    const drops = state.dropped[r.locale] ? state.dropped[r.locale].size : 0;
    const sCount = Object.entries(state.slideNotes).filter(([k, v]) => k.startsWith(r.locale + ':') && v.trim()).length;
    const nCount = ((state.notes[r.locale] || '').trim() ? 1 : 0) + sCount;
    if (!isLocaleDirty(r.locale)) return `${esc(r.flag)} ${esc(r.country)} ✓`;
    const tags = [];
    if (drops) tags.push(fmt(S.del_n, { n: drops }));
    if (nCount) tags.push(fmt(S.note_n, { n: nCount }));
    return `${esc(r.flag)} ${esc(r.country)} ✎${tags.length ? '(' + esc(tags.join('·')) + ')' : ''}`;
  });
  const anyDirty = rows.some(r => isLocaleDirty(r.locale));
  const summaryHtml = (!anyDirty && rows.length > 5)
    ? esc(fmt(S.qa_ready, { n: rows.length }))
    : parts.join(' &nbsp;·&nbsp; ');
  document.getElementById('barStat').innerHTML = `<i></i><span>${summaryHtml}</span>`;
  document.getElementById('btnReset').hidden = !anyDirty;
  document.getElementById('barPreText').textContent = buildInstruction();
}

function togglePreview() {
  state.barOpen = !state.barOpen;
  document.getElementById('decBar').classList.toggle('open', state.barOpen);
  document.getElementById('barPre').hidden = !state.barOpen;
}
function copyDecision() {
  copyText(buildInstruction(), S.toast_send);
}
function resetDecisions() {
  DATA.rows.forEach(r => {
    state.status[r.locale] = 'approve';
    state.dropped[r.locale].clear();
    state.notes[r.locale] = '';
  });
  state.slideNotes = {};
  renderBoard();
  toast(S.toast_reset);
}

/* Lightbox */
function openLightbox(locale, idx) {
  const row = DATA.rows.find(r => r.locale === locale);
  if (!row || !row.slides.length) return;
  const sl = row.slides.find(s => s.idx === idx) || row.slides[0];
  let mode = 'base';
  if (row.is_base || !BASE_ROW) mode = sl.raw ? 'raw' : 'none';
  state.lb = { open: true, locale, idx: sl.idx, leftMode: mode };
  renderLightbox();
  document.getElementById('lightbox').hidden = false;
}
function closeLightbox() {
  state.lb.open = false;
  document.getElementById('lightbox').hidden = true;
}
function setLbLeft(mode) {
  state.lb.leftMode = mode;
  renderLightbox();
}
function stepLb(delta) {
  const row = DATA.rows.find(r => r.locale === state.lb.locale);
  if (!row || !row.slides.length) return;
  const pos = row.slides.findIndex(s => s.idx === state.lb.idx);
  const next = row.slides[(pos + delta + row.slides.length) % row.slides.length];
  state.lb.idx = next.idx;
  renderLightbox();
}
function renderLightbox() {
  const { locale, idx, leftMode } = state.lb;
  const row = DATA.rows.find(r => r.locale === locale);
  const sl = row.slides.find(s => s.idx === idx) || row.slides[0];
  const baseSl = BASE_ROW && (BASE_ROW.slides.find(s => s.idx === idx) || BASE_ROW.slides[0]);

  document.getElementById('lbTitle').textContent = `${row.flag} ${row.country} (${row.locale}) · ${fmt(S.slide_n, { n: idx })}${sl.headline ? ' — ' + sl.headline : ''}`;
  const hasBase = !row.is_base && baseSl && baseSl.l;
  const hasRaw = Boolean(sl.raw);
  document.getElementById('lbCmpBase').hidden = !hasBase;
  document.getElementById('lbCmpRaw').hidden = !hasRaw;

  let effMode = leftMode;
  if (effMode === 'base' && !hasBase) effMode = hasRaw ? 'raw' : 'none';
  if (effMode === 'raw' && !hasRaw) effMode = hasBase ? 'base' : 'none';
  document.getElementById('lbCmpBase').classList.toggle('on', effMode === 'base');
  document.getElementById('lbCmpRaw').classList.toggle('on', effMode === 'raw');

  const body = document.getElementById('lbBody');
  const leftCol = document.getElementById('lbLeftCol');
  if (effMode === 'none') {
    leftCol.hidden = true;
    body.classList.add('single');
  } else {
    leftCol.hidden = false;
    body.classList.remove('single');
    if (effMode === 'raw') {
      document.getElementById('lbLeftLbl').innerHTML = `<span style="color:var(--err)">● ${esc(S.lb_left_raw)} (${esc(row.locale)} P${idx})</span>`;
      document.getElementById('lbLeftImg').src = sl.raw;
    } else {
      document.getElementById('lbLeftLbl').textContent = `${BASE_ROW.flag} ${S.lb_left_base} · P${idx}${baseSl.size ? ' (' + baseSl.size + ')' : ''}`;
      document.getElementById('lbLeftImg').src = baseSl.l;
    }
  }

  document.getElementById('lbRightLbl').innerHTML = `<span style="color:var(--up)">● ${esc(S.lb_right)} · ${esc(row.flag)} ${esc(row.country)} P${idx}${sl.size ? ' (' + esc(sl.size) + ')' : ''}</span>`;
  document.getElementById('lbRightImg').src = sl.l || sl.t || '';

  const specs = [];
  if (sl.size) specs.push(`<span class="spec-pill">${esc(sl.size)}${sl.delta ? ' (' + esc(sl.delta) + ')' : ''}</span>`);
  (sl.checks || []).forEach(c => specs.push(`<span class="spec-pill ok">✓ ${esc(c)}</span>`));
  if (sl.tr) specs.push(`<span class="spec-pill">${esc(S.tr_badge)}: ${esc(sl.tr)}</span>`);
  if (sl.note) specs.push(`<span class="spec-pill" style="max-width:520px">${esc(sl.note)}</span>`);
  document.getElementById('lbSpecs').innerHTML = specs.join('');

  document.getElementById('lbNoteWrap').hidden = row.is_base;
  document.getElementById('lbNoteIn').value = state.slideNotes[locale + ':' + idx] || '';
}
function saveLbNote() {
  const { locale, idx } = state.lb;
  const val = document.getElementById('lbNoteIn').value.trim();
  state.slideNotes[locale + ':' + idx] = val;
  if (val) state.status[locale] = 'edit';
  renderBoard();
  toast(fmt(S.toast_note, { idx }));
}

document.addEventListener('keydown', e => {
  if (!state.lb.open) return;
  if (e.key === 'Escape') closeLightbox();
  if (e.key === 'ArrowLeft') stepLb(-1);
  if (e.key === 'ArrowRight') stepLb(1);
});

document.getElementById('chkTr').addEventListener('change', e => { state.showTr = e.target.checked; renderBoard(); });
document.getElementById('chkLive').addEventListener('change', e => { state.showLive = e.target.checked; renderBoard(); });

renderHeader();
renderBoard();
</script>
</body>
</html>
'''


def render_html(payload):
    lang = payload['lang']
    t = payload['strings']
    title = t['page_title'].format(app=payload['app']['name'] or 'App')
    safe_json = json.dumps(payload, ensure_ascii=False).replace('</', '<\\/')
    return (HTML_TEMPLATE
            .replace('__LANG_ATTR__', 'en' if lang == 'en' else 'zh-CN')
            .replace('__PAGE_TITLE__', title.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'))
            .replace('__BRAND_SVG__', BRAND_SVG)
            .replace('__PAYLOAD_JSON__', safe_json))


def _open_board(target, no_open):
    if no_open:
        return 'no'
    import importlib.util
    spec = importlib.util.spec_from_file_location('_ebr', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'early-birds-report.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return 'yes' if mod.open_page(target) else 'no'


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('manifest', help='path to board.json')
    p.add_argument('-o', '--out', help='output folder (default: <manifest-dir>/board)')
    p.add_argument('--no-embed', action='store_true', help='skip embedding images (fast offline test mode)')
    p.add_argument('--no-open', action='store_true', help='do not open the board in the default browser')
    args = p.parse_args(argv)

    manifest_path = os.path.abspath(args.manifest)
    with open(manifest_path, encoding='utf-8') as f:
        manifest = json.load(f)
    base_dir = os.path.dirname(manifest_path)
    out_dir = os.path.abspath(args.out) if args.out else os.path.join(base_dir, 'board')
    os.makedirs(out_dir, exist_ok=True)

    payload = prepare_payload(manifest, base_dir, embed=not args.no_embed, asset_dir=os.path.join(out_dir, 'img'))
    out_html = os.path.abspath(os.path.join(out_dir, 'index.html'))
    with open(out_html, 'w', encoding='utf-8') as f:
        f.write(render_html(payload))
    print(out_html)
    print('opened: ' + _open_board(out_html, args.no_open))
    return 0


if __name__ == '__main__':
    sys.exit(main())
