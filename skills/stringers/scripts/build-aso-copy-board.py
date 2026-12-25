#!/usr/bin/env python3
"""Build a self-contained offline App Store ASO direction-decision board.

    python3 build-aso-copy-board.py /tmp/stringers-aso/board.json
    python3 build-aso-copy-board.py /tmp/stringers-aso/board.json -o /tmp/stringers-aso/board --rank rank.json

Reads a board manifest (`board.json`) describing one thoroughly researched App Store ASO
direction (title, subtitle, keywords, full per-term lookup evidence, skipped traps, and
namesake check). Optionally merges top search neighbors (icons & screenshots) from one or
more `aso-copy.py rank --save` JSON files and embeds images as data URIs so the output
`index.html` works completely offline via `file://` with zero external requests.
Standard library only.
"""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import json
import mimetypes
import os
import re
import sys
import urllib.error
import urllib.request

USER_AGENT = 'stringers-aso-board/1.0'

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
        'page_title': 'App Store ASO · {app} · Stringers',
        'brand_sub': 'App Store ASO',
        'light': '浅色',
        'dark': '深色',
        'cancel': '取消',
        'get': '获取',
        'no_ratings': '暂无评分',
        'preview_note': '置顶仅为搜索结果预览，不代表真实排名',
        'tab_today': 'Today',
        'tab_games': '游戏',
        'tab_apps': 'App',
        'tab_arcade': 'Arcade',
        'tab_search': '搜索',
        'title_lbl': '标题',
        'subtitle_lbl': '副标题',
        'keywords_lbl': '关键词',
        'copy': '复制',
        'copied': '已复制',
        'chars': '字符',
        'bytes': '字节',
        'byte_line': '100 字节安全线',
        'byte_hint': '前 {in_n} 个词在 100 字节内，后 {out_n} 个在线外（苹果文档对字符/字节口径不一，强词放前最稳）',
        'byte_ok': '全部 {in_n} 个词都在 100 字节安全区内',
        'click_hint': '点任意词看实查依据并切换左侧手机搜索页；点 × 标记「建议删掉」',
        'm_angle': '找词视角',
        'm_pop': '官方热度',
        'm_suggest': '搜索框联想',
        'm_u100': '前 10 低评',
        'm_new': '近 1 年新',
        'm_title': '标题命中',
        'm_rivals': '排头竞品',
        'm_reason': '判定理由',
        'surf_name': '在标题',
        'surf_subtitle': '在副标题',
        'surf_keywords': '在关键词',
        'surf_skip': '已淘汰',
        'sec_evidence': '选词实查明细',
        'tab_keep': '全部入选',
        'tab_skip': '实查淘汰',
        'tab_namesake': '撞名检查',
        'all_angles': '全部视角',
        'search_ph': '筛词或竞品…',
        'col_term': '词',
        'col_pos': '位置',
        'col_angle': '视角',
        'col_pop': '官方热度',
        'col_sug': '联想',
        'col_u100': '低评',
        'col_th': '标题含',
        'col_reason': '排头与理由',
        'col_act': '方向建议',
        'btn_drop': '标删',
        'btn_undrop': '已标删',
        'btn_add': '+ 建议换入',
        'btn_added': '已标换入',
        'namesake_safe': '未发现同类撞名',
        'namesake_warn': '发现近似名称，建议核对',
        'note_ph': '补充一句方向意见（可选，如：标题去掉「出海」、副标题偏产品经理…）',
        'bar_default': '直接采用这套 ASO 方向',
        'bar_changed': '采用推荐方向',
        'bar_drop_n': '标删 {n} 词',
        'bar_add_n': '建议换入 {n} 词',
        'bar_note_set': '附 1 条备注',
        'reset': '还原',
        'preview_cmd': '看指令',
        'send_btn': '复制发回给 Agent',
        'toast_copy': '已复制该栏，可直接粘进 App Store Connect',
        'toast_send': '已复制方向决策指令，直接粘贴回聊天给 Agent 即可',
        'toast_fail': '复制失败，请手动选中复制',
        'no_neighbors': '该词未附带竞品快照，点击其他已查词可切换搜索邻居预览',
        'ratings_unit': '评',
    },
    'en': {
        'page_title': 'App Store ASO · {app} · Stringers',
        'brand_sub': 'App Store ASO',
        'light': 'Light',
        'dark': 'Dark',
        'cancel': 'Cancel',
        'get': 'GET',
        'no_ratings': 'No Ratings',
        'preview_note': 'Top placement is a preview only, not a real rank',
        'tab_today': 'Today',
        'tab_games': 'Games',
        'tab_apps': 'Apps',
        'tab_arcade': 'Arcade',
        'tab_search': 'Search',
        'title_lbl': 'Name',
        'subtitle_lbl': 'Subtitle',
        'keywords_lbl': 'Keywords',
        'copy': 'Copy',
        'copied': 'Copied',
        'chars': 'chars',
        'bytes': 'bytes',
        'byte_line': '100-byte line',
        'byte_hint': '{in_n} terms fit in 100 bytes, {out_n} beyond (front-loaded for CJK byte safety)',
        'byte_ok': 'All {in_n} terms fit within 100 bytes',
        'click_hint': 'Click any term to inspect evidence & live search preview; click × to mark for removal',
        'm_angle': 'Angle',
        'm_pop': 'Apple Ads Pop',
        'm_suggest': 'Autocomplete',
        'm_u100': 'Top-10 <100',
        'm_new': 'New (12m)',
        'm_title': 'Title Hits',
        'm_rivals': 'Top Rivals',
        'm_reason': 'Why',
        'surf_name': 'In Name',
        'surf_subtitle': 'In Subtitle',
        'surf_keywords': 'In Keywords',
        'surf_skip': 'Skipped',
        'sec_evidence': 'Keyword Research Evidence',
        'tab_keep': 'Selected',
        'tab_skip': 'Skipped',
        'tab_namesake': 'Namesake Check',
        'all_angles': 'All angles',
        'search_ph': 'Filter terms or rivals…',
        'col_term': 'Term',
        'col_pos': 'Slot',
        'col_angle': 'Angle',
        'col_pop': 'Popularity',
        'col_sug': 'Suggest',
        'col_u100': '<100',
        'col_th': 'Title',
        'col_reason': 'Top Rivals & Verdict',
        'col_act': 'Direction',
        'btn_drop': 'Drop',
        'btn_undrop': 'Marked drop',
        'btn_add': '+ Swap in',
        'btn_added': 'Marked swap-in',
        'namesake_safe': 'No same-space namesake found',
        'namesake_warn': 'Similar app name found — verify',
        'note_ph': 'Optional direction note for your Agent (e.g. drop "indie" from title, lean toward product managers…)',
        'bar_default': 'Approve this ASO direction as-is',
        'bar_changed': 'Approve with tweaks',
        'bar_drop_n': 'drop {n}',
        'bar_add_n': 'swap in {n}',
        'bar_note_set': '1 note',
        'reset': 'Reset',
        'preview_cmd': 'Preview',
        'send_btn': 'Copy decision for Agent',
        'toast_copy': 'Copied field for App Store Connect',
        'toast_send': 'Copied decision — paste back to your Agent',
        'toast_fail': 'Copy failed — please select and copy manually',
        'no_neighbors': 'No cached rival cards for this term — click another researched term to preview rivals',
        'ratings_unit': 'ratings',
    },
}


def fetch_data_uri(src, base_dir):
    """Turn a local image path or HTTP(S) URL into a base64 data URI, or '' on failure."""
    if not src or not isinstance(src, str):
        return ''
    src = src.strip()
    if src.startswith('data:'):
        return src
    if src.startswith(('http://', 'https://')):
        try:
            req = urllib.request.Request(src, headers={'User-Agent': USER_AGENT})
            with urllib.request.urlopen(req, timeout=12) as resp:
                raw = resp.read()
                ctype = (resp.headers.get('Content-Type') or '').split(';')[0].strip()
            if not ctype or ctype == 'application/octet-stream':
                ctype = mimetypes.guess_type(src.split('?')[0])[0] or 'image/jpeg'
            return 'data:%s;base64,%s' % (ctype, base64.b64encode(raw).decode('ascii'))
        except Exception:
            return ''
    path = src if os.path.isabs(src) else os.path.normpath(os.path.join(base_dir, src))
    if not os.path.isfile(path):
        return ''
    try:
        with open(path, 'rb') as f:
            raw = f.read()
        ctype = mimetypes.guess_type(path)[0] or 'image/png'
        return 'data:%s;base64,%s' % (ctype, base64.b64encode(raw).decode('ascii'))
    except OSError:
        return ''


def normalize_brand(name):
    return re.sub(r'[\W_]+', '', re.split(r'\s*[:|·•(（,，：]\s*|\s+[-–—]\s*|\s*[–—]\s*', (name or '').strip())[0].lower())


def shrink_mzstatic(url, spec):
    """Ask Apple's mzstatic CDN for a compact JPEG thumbnail (keeps offline HTML under ~1-2 MB)."""
    if not url or 'mzstatic.com/' not in url:
        return url
    return re.sub(r'/\d+x\d+bb[^/]*\.(?:png|jpe?g|webp)$', '/' + spec, url, flags=re.I)


def load_rank_neighbors(rank_paths, own_name):
    """Build {term_lower: [neighbor_dicts]} from aso-copy.py rank --save JSON files."""
    own_norm = normalize_brand(own_name)
    out = {}
    for p in rank_paths or ():
        if not os.path.isfile(p):
            continue
        with open(p, encoding='utf-8') as f:
            rows = json.load(f)
        if not isinstance(rows, list):
            continue
        for row in rows:
            term = (row.get('term') or '').strip()
            if not term or 'error' in row:
                continue
            rivals = []
            for a in row.get('apps') or []:
                if own_norm and normalize_brand(a.get('name', '')) == own_norm:
                    continue
                rivals.append({
                    'name': a.get('name', ''),
                    'category': a.get('category', ''),
                    'ratings': int(a.get('ratings') or 0),
                    'released': a.get('released', ''),
                    'icon': shrink_mzstatic(a.get('icon', ''), '120x120bb-80.jpg'),
                    'shots': [shrink_mzstatic(u, '200x430bb-75.jpg') for u in (a.get('shots') or [])[:3]],
                })
                if len(rivals) >= 2:
                    break
            out[term.lower()] = rivals
    return out


def embed_media(payload, base_dir, embed=True):
    """Collect and concurrently inline app & rival images so index.html works offline."""
    if not embed:
        return
    urls = set()
    app = payload.get('app') or {}
    if app.get('icon'):
        urls.add(app['icon'])
    for s in app.get('shots') or []:
        if s:
            urls.add(s)
    for rivals in (payload.get('neighbors') or {}).values():
        for r in rivals:
            if r.get('icon'):
                urls.add(r['icon'])
            for s in r.get('shots') or []:
                if s:
                    urls.add(s)
    if not urls:
        return
    cache = {}
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda u: (u, fetch_data_uri(u, base_dir)), sorted(urls)))
    for u, data_uri in results:
        if data_uri:
            cache[u] = data_uri
    if app.get('icon') in cache:
        app['icon'] = cache[app['icon']]
    elif app.get('icon', '').startswith(('http://', 'https://')):
        app['icon'] = ''
    app['shots'] = [cache.get(s, '' if s.startswith(('http://', 'https://')) else s) for s in (app.get('shots') or [])]
    app['shots'] = [s for s in app['shots'] if s]
    for rivals in (payload.get('neighbors') or {}).values():
        for r in rivals:
            if r.get('icon') in cache:
                r['icon'] = cache[r['icon']]
            elif r.get('icon', '').startswith(('http://', 'https://')):
                r['icon'] = ''
            shots = [cache.get(s, '' if s.startswith(('http://', 'https://')) else s) for s in (r.get('shots') or [])]
            r['shots'] = [s for s in shots if s]


def prepare_payload(manifest, base_dir, rank_paths=(), embed=True):
    lang = 'en' if str(manifest.get('lang', 'zh')).lower().startswith('en') else 'zh'
    t = STRINGS[lang]
    app = dict(manifest.get('app') or {})
    copy = dict(manifest.get('copy') or {})
    copy_name = (copy.get('name') or '').strip()
    copy_sub = (copy.get('subtitle') or '').strip()
    copy_kw = (copy.get('keywords') or '').strip()

    neighbors = dict(manifest.get('neighbors') or {})
    rank_map = load_rank_neighbors(rank_paths, app.get('name') or copy_name)
    for k, v in rank_map.items():
        neighbors.setdefault(k, v)

    # Keep only neighbors referenced by terms (plus default query) to keep HTML compact
    terms = [dict(x) for x in (manifest.get('terms') or [])]
    needed_keys = set()
    for item in terms:
        for key in (item.get('search_term'), item.get('term')):
            if key:
                needed_keys.add(key.strip().lower())
    default_query = (manifest.get('default_query') or '').strip()
    if default_query:
        needed_keys.add(default_query.lower())
    filtered_neighbors = {}
    for k, v in neighbors.items():
        if k.lower() in needed_keys:
            filtered_neighbors[k.lower()] = v[:2]

    payload = {
        'lang': lang,
        'strings': t,
        'country': (manifest.get('country') or ('US' if lang == 'en' else 'CN')).upper(),
        'date': manifest.get('date') or '',
        'research_summary': manifest.get('research_summary') or '',
        'default_query': default_query or (terms[0]['term'] if terms else (app.get('name') or '')),
        'app': {
            'name': app.get('name') or copy_name,
            'developer': app.get('developer') or '',
            'category': app.get('category') or '',
            'ratings_text': app.get('ratings_text') or t['no_ratings'],
            'icon': app.get('icon') or '',
            'shots': list(app.get('shots') or [])[:3],
        },
        'copy': {
            'name': copy_name,
            'subtitle': copy_sub,
            'keywords': copy_kw,
        },
        'terms': terms,
        'namesake': manifest.get('namesake') or {'safe': True, 'summary': ''},
        'neighbors': filtered_neighbors,
    }
    embed_media(payload, base_dir, embed=embed)
    return payload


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
  --err:#c22525;--err-bg:rgba(194,37,37,.09);--err-line:rgba(194,37,37,.25);
  --fill:rgba(18,18,17,.045);--fill-2:rgba(18,18,17,.085);
  --sh:0 1px 2px rgba(18,18,17,.04),0 10px 26px -18px rgba(18,18,17,.22);
  --sans:-apple-system,BlinkMacSystemFont,"SF Pro Display","SF Pro Text","Inter","Segoe UI","PingFang SC","Hiragino Sans GB","Noto Sans CJK SC",sans-serif;
  --mono:ui-monospace,"SF Mono",SFMono-Regular,Menlo,Consolas,monospace;
  --ease:cubic-bezier(.2,.7,.2,1);
}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:var(--bg);color:var(--ink);font-family:var(--sans);-webkit-font-smoothing:antialiased;overflow-x:clip}
button,input{font:inherit;color:inherit}
button{cursor:pointer;border:0;background:none;-webkit-tap-highlight-color:transparent}
[hidden]{display:none!important}
:focus-visible{outline:2px solid var(--up);outline-offset:2px}

.top{position:sticky;top:0;z-index:40;background:rgba(250,249,245,.92);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);border-bottom:1px solid var(--line)}
.top-in{max-width:1360px;margin:0 auto;padding:10px 28px;display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:9px;font-size:13.5px;color:var(--ink2);white-space:nowrap}
.brand svg{width:24px;height:24px;border-radius:6px;display:block;flex:none}
.brand b{font-weight:700;color:var(--ink)}
.brand em{font-style:normal;color:var(--ink3)}
.app-meta{display:flex;align-items:center;gap:8px;font-size:12.5px;color:var(--ink2);font-variant-numeric:tabular-nums}
.app-meta img,.app-meta .ic-fb{width:22px;height:22px;border-radius:5px;object-fit:cover;box-shadow:0 0 0 1px var(--line);flex:none}
.app-meta .ic-fb{display:grid;place-items:center;background:var(--pri);color:#fff;font-size:11px;font-weight:700}

.wrap{max-width:1360px;margin:0 auto;padding:22px 28px 132px;display:grid;grid-template-columns:344px minmax(0,1fr);gap:28px;align-items:start}

/* 左侧：严格 393:852（2.168）修长真机，黑边与钛金属框画在屏幕外侧 */
.left{position:sticky;top:66px;display:flex;flex-direction:column;align-items:center;gap:10px}
.ph-tools{width:324px;display:flex;align-items:center;justify-content:space-between;gap:8px}
.ph-q-pill{font-size:12px;color:var(--ink2);background:var(--card);border:1px solid var(--line);padding:4px 10px;border-radius:999px;max-width:210px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ph-q-pill b{color:var(--ink);font-weight:650}
.seg{display:inline-flex;background:var(--chip);padding:2px;border-radius:999px;border:1px solid var(--line)}
.seg button{padding:4px 10px;border-radius:999px;font-size:11.5px;font-weight:600;color:var(--ink2);transition:all .15s}
.seg button.on{background:var(--card);color:var(--ink);box-shadow:0 1px 2px rgba(0,0,0,.08)}

.phone-shell{padding:9px;border-radius:52px;background:#1a1a1c;box-shadow:0 0 0 1.5px #5c5b57,0 24px 48px -22px rgba(18,18,17,.52)}
.phone-screen{position:relative;width:306px;height:663px;aspect-ratio:393/852;border-radius:43px;overflow:hidden;background:#fff;color:#000;display:flex;flex-direction:column;font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC","Noto Sans CJK SC",sans-serif}
.phone-screen.dark{background:#000;color:#fff}

.ph-st{flex:none;position:relative;display:flex;align-items:center;justify-content:space-between;height:42px;padding:6px 22px 0 26px;font-size:13px;font-weight:650}
.ph-st .isl{position:absolute;left:50%;top:9px;width:90px;height:25px;margin-left:-45px;border-radius:13px;background:#000}
.phone-screen.dark .ph-st .isl{box-shadow:0 0 0 1px rgba(255,255,255,.14)}
.ph-st .st-r{display:flex;align-items:center;gap:5px}
.ph-st svg{display:block;fill:currentColor}

.ph-search{flex:none;display:flex;align-items:center;gap:8px;padding:4px 14px 9px}
.ph-sbox{flex:1;min-width:0;display:flex;align-items:center;gap:6px;height:32px;padding:0 10px;border-radius:10px;background:#efeff4;font-size:13px;color:#000}
.phone-screen.dark .ph-sbox{background:#1c1c1e;color:#fff}
.ph-sbox span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ph-cancel{font-size:13.5px;color:#007aff;white-space:nowrap}

.ph-scroll{flex:1;min-height:0;overflow-y:auto;padding:4px 14px 12px;scrollbar-width:none}
.ph-scroll::-webkit-scrollbar{display:none}

.res-item{padding-bottom:13px;margin-bottom:13px;border-bottom:.5px solid rgba(60,60,67,.18)}
.phone-screen.dark .res-item{border-bottom-color:rgba(255,255,255,.14)}
.res-item:last-child{border-bottom:0;margin-bottom:0}
.res-hd{display:flex;align-items:center;gap:9px}
.res-ico{width:50px;height:50px;border-radius:11px;object-fit:cover;flex:none;box-shadow:0 0 0 .5px rgba(0,0,0,.14);background:#e8e8ed;display:grid;place-items:center;font-weight:700;font-size:17px;color:#555}
.phone-screen.dark .res-ico{background:#2c2c2e;color:#d1d1d6;box-shadow:0 0 0 .5px rgba(255,255,255,.16)}
.res-mid{flex:1;min-width:0}
.res-t{font-size:13.5px;font-weight:600;line-height:1.22;display:-webkit-box;-webkit-line-clamp:1;-webkit-box-orient:vertical;overflow:hidden}
.res-s{font-size:11.5px;color:#8e8e93;line-height:1.25;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.res-m{font-size:10.5px;color:#8e8e93;margin-top:2px;display:flex;align-items:center;gap:5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.res-get{flex:none;background:#eeeeef;color:#007aff;font-size:12.5px;font-weight:700;height:26px;padding:0 14px;border-radius:999px;display:grid;place-items:center}
.phone-screen.dark .res-get{background:#2c2c2e;color:#0a84ff}
.res-shots{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;margin-top:9px}
.res-shots img,.res-shot-ph{width:100%;aspect-ratio:1290/2796;border-radius:9px;object-fit:cover;display:block;box-shadow:0 0 0 .5px rgba(0,0,0,.12);background:#f2f2f7}
.phone-screen.dark .res-shots img,.phone-screen.dark .res-shot-ph{box-shadow:0 0 0 .5px rgba(255,255,255,.14);background:#1c1c1e}
.res-empty{font-size:11.5px;color:#8e8e93;text-align:center;padding:18px 8px;line-height:1.5}

.ph-tabs{flex:none;height:52px;padding:5px 8px 14px;border-top:.5px solid rgba(60,60,67,.18);background:rgba(249,249,249,.94);display:grid;grid-template-columns:repeat(5,1fr);align-items:center;text-align:center;font-size:9.5px;color:#8e8e93;position:relative}
.phone-screen.dark .ph-tabs{border-top-color:rgba(255,255,255,.14);background:rgba(22,22,24,.94)}
.ph-tabs .on{color:#007aff;font-weight:600}
.ph-tabs svg{width:17px;height:17px;margin:0 auto 2px;display:block;fill:none;stroke:currentColor;stroke-width:1.6}
.ph-home{position:absolute;left:50%;bottom:5px;width:110px;height:4px;margin-left:-55px;border-radius:2px;background:#000}
.phone-screen.dark .ph-home{background:#fff}
.ph-foot{font-size:11.5px;color:var(--ink3);text-align:center}

/* 右侧：轻决策工作区 */
.right{display:flex;flex-direction:column;gap:18px;min-width:0}
.card{background:var(--card);border:1px solid var(--line);border-radius:18px;box-shadow:var(--sh);overflow:hidden}

/* 黄金三栏展示 */
.pair{display:grid;grid-template-columns:1fr 1fr;border-bottom:1px solid var(--line)}
.slot{padding:16px 18px;min-width:0}
.slot+.slot{border-left:1px solid var(--line)}
.slot-h{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px}
.slot-l{display:flex;align-items:baseline;gap:8px}
.slot-l h2{font-size:13px;font-weight:700;color:var(--ink2)}
.slot-cnt{font:600 12px/1 var(--mono);color:var(--up);font-variant-numeric:tabular-nums}
.slot-cnt.over{color:var(--err)}
.cp{display:inline-flex;align-items:center;gap:4px;height:26px;padding:0 10px;border-radius:999px;font-size:12px;font-weight:600;color:var(--ink2);border:1px solid var(--line);transition:all .15s}
.cp:hover{border-color:var(--line-hi);color:var(--ink);background:var(--fill)}
.cp.ok{border-color:var(--up-line);background:var(--up-bg);color:var(--up)}
.slot-val{font-size:17px;font-weight:700;line-height:1.38;letter-spacing:-.01em;word-break:break-word}
.slot-tags{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.stag{display:inline-flex;align-items:center;gap:4px;padding:3px 9px;border-radius:999px;font-size:12px;font-weight:600;background:var(--chip);color:var(--ink2);border:1px solid transparent;transition:all .15s}
.stag:hover{border-color:var(--line-hi);color:var(--ink)}
.stag.sel{background:var(--pri);color:var(--pri-ink)}

/* 关键词与 100 字节线 */
.kw-sec{padding:16px 18px 18px}
.kw-head{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:10px}
.kw-meta{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.kw-meta h2{font-size:13px;font-weight:700;color:var(--ink2)}
.b-badge{font:600 11.5px/1 var(--mono);padding:3px 8px;border-radius:999px;background:var(--chip);color:var(--ink2);font-variant-numeric:tabular-nums}
.b-badge.warn{background:var(--warn-bg);color:var(--warn)}

.bar-wrap{margin:6px 0 12px}
.bar-labels{display:flex;justify-content:space-between;font:500 11px/1.2 var(--mono);color:var(--ink3);margin-bottom:5px;position:relative}
.segbar{display:flex;gap:2px;height:8px;width:100%;align-items:center}
.segbar .sb{height:6px;border-radius:3px;background:var(--up);opacity:.85;transition:opacity .15s,transform .15s;cursor:pointer;min-width:4px}
.segbar .sb.out{background:#cfc9bc;opacity:.9}
.segbar .sb.drop{background:#e5e2d9;opacity:.5}
.segbar .sb.sel{opacity:1;height:8px;background:var(--pri)}
.segbar .cut{width:2px;height:14px;background:var(--ink);border-radius:1px;flex:none;margin:0 2px}

.pills{display:flex;flex-wrap:wrap;align-items:center;gap:7px}
.pill{display:inline-flex;align-items:center;gap:4px;height:30px;padding:0 7px 0 11px;border-radius:999px;font-size:12.5px;font-weight:600;border:1px solid var(--up-line);background:var(--up-bg);color:var(--up);transition:all .14s;cursor:pointer}
.pill.out{border-color:var(--line);background:var(--chip);color:var(--ink2)}
.pill:hover{border-color:var(--ink3)}
.pill.sel{background:var(--pri);color:var(--pri-ink);border-color:var(--pri)}
.pill.dropped{background:transparent;border-style:dashed;border-color:var(--line-hi);color:var(--ink3);text-decoration:line-through;opacity:.72}
.pill .x{display:grid;place-items:center;width:18px;height:18px;border-radius:50%;font-size:13px;line-height:1;color:inherit;opacity:.65}
.pill .x:hover{opacity:1;background:rgba(128,128,128,.2)}
.cut-tag{font:650 11px/1 var(--mono);color:var(--ink2);padding:3px 7px;border-left:2px solid var(--ink);margin:0 2px}
.kw-sub{margin-top:9px;font-size:12px;color:var(--ink3);display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px}

/* 实查身份证卡片 */
.id-card{margin-top:14px;padding:13px 15px;border-radius:14px;background:#faf9f5;border:1px solid var(--line)}
.id-top{display:flex;align-items:baseline;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:9px}
.id-top h3{font-size:15px;font-weight:750;display:flex;align-items:center;gap:8px}
.id-pos{font-size:11.5px;font-weight:600;padding:2px 8px;border-radius:999px;background:var(--up-bg);color:var(--up)}
.id-pos.skip{background:var(--err-bg);color:var(--err)}
.id-grid{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:10px;padding:8px 0;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.id-grid div small{display:block;font-size:11px;color:var(--ink3);margin-bottom:2px}
.id-grid div b{font-size:13px;font-weight:650;color:var(--ink);font-variant-numeric:tabular-nums}
.id-foot{margin-top:9px;display:flex;flex-direction:column;gap:4px;font-size:12.5px;line-height:1.55;color:var(--ink2)}
.id-foot b{color:var(--ink);font-weight:600}

/* 实查明细表 */
.ev-head{padding:14px 18px;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
.ev-head h2{font-size:14.5px;font-weight:750}
.ev-tabs{display:flex;gap:4px;flex-wrap:wrap}
.etab{height:30px;padding:0 12px;border-radius:999px;font-size:12.5px;font-weight:600;color:var(--ink2);background:var(--chip);transition:all .14s}
.etab.on{background:var(--pri);color:var(--pri-ink)}
.ev-bar{padding:10px 18px;border-bottom:1px solid var(--line);background:#fcfbf8;display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
.angles{display:flex;gap:5px;flex-wrap:wrap}
.ang{height:26px;padding:0 10px;border-radius:999px;font-size:12px;font-weight:550;color:var(--ink2);border:1px solid var(--line);background:var(--card)}
.ang.on{border-color:var(--ink);background:var(--ink);color:#fff}
.f-in{height:28px;padding:0 10px;border-radius:999px;border:1px solid var(--line);background:var(--card);font-size:12px;width:170px}
.f-in:focus{outline:none;border-color:var(--ink)}

.tbl-wrap{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:12.5px}
th{text-align:left;padding:9px 12px;font-size:11.5px;font-weight:600;color:var(--ink3);border-bottom:1px solid var(--line);white-space:nowrap}
td{padding:10px 12px;border-bottom:1px solid var(--line);vertical-align:top;line-height:1.5;color:var(--ink2)}
tr:last-child td{border-bottom:0}
tbody tr{transition:background .12s;cursor:pointer}
tbody tr:hover{background:#faf9f5}
tbody tr.sel{background:rgba(13,122,83,.06)}
.t-name{font-weight:700;color:var(--ink);white-space:nowrap}
.t-name.dropped{text-decoration:line-through;color:var(--ink3)}
.t-mini{font-size:11.5px;color:var(--ink3);margin-top:2px}
.act-btn{height:26px;padding:0 10px;border-radius:999px;font-size:11.5px;font-weight:600;white-space:nowrap;border:1px solid var(--line);color:var(--ink2);background:var(--card)}
.act-btn:hover{border-color:var(--line-hi);color:var(--ink)}
.act-btn.on-drop{border-color:var(--err-line);background:var(--err-bg);color:var(--err)}
.act-btn.on-add{border-color:var(--up-line);background:var(--up-bg);color:var(--up)}

.ns-box{padding:18px;display:flex;align-items:flex-start;gap:12px}
.ns-dot{width:10px;height:10px;border-radius:50%;background:var(--up);margin-top:6px;flex:none}
.ns-dot.warn{background:var(--warn)}
.ns-box h3{font-size:14px;font-weight:700;margin-bottom:4px}
.ns-box p{font-size:13px;line-height:1.65;color:var(--ink2)}

/* 底部悬浮轻决策条 */
.bar{position:fixed;left:50%;bottom:16px;transform:translateX(-50%);z-index:60;width:min(960px,calc(100vw - 28px));border-radius:20px;background:rgba(255,255,255,.95);-webkit-backdrop-filter:blur(18px);backdrop-filter:blur(18px);border:1px solid rgba(18,18,17,.12);box-shadow:0 22px 54px -18px rgba(18,18,17,.38),0 2px 8px rgba(18,18,17,.06);overflow:hidden}
.bar-pre{padding:12px 16px;border-bottom:1px solid var(--line);background:#faf9f5}
.bar-pre pre{font:400 12.5px/1.6 var(--sans);color:var(--ink2);white-space:pre-wrap;max-height:220px;overflow-y:auto}
.bar-main{display:flex;align-items:center;gap:10px;padding:10px 12px 10px 16px;flex-wrap:wrap}
.bar-stat{display:flex;align-items:center;gap:8px;font-size:13px;font-weight:650;color:var(--ink);white-space:nowrap}
.bar-stat i{width:8px;height:8px;border-radius:50%;background:var(--up);display:inline-block}
.bar-note{flex:1;min-width:200px;height:36px;padding:0 12px;border-radius:999px;border:1px solid var(--line);background:#fcfbf8;font-size:13px}
.bar-note:focus{outline:none;border-color:var(--ink);background:#fff}
.bar-acts{display:flex;align-items:center;gap:6px;flex:none}
.btn{height:36px;padding:0 14px;border-radius:999px;font-size:12.5px;font-weight:650;white-space:nowrap;transition:all .14s}
.btn.pri{background:var(--pri);color:var(--pri-ink)}
.btn.pri:hover{background:#2c2b29}
.btn.line{border:1px solid var(--line);color:var(--ink2);background:var(--card)}
.btn.line:hover{border-color:var(--line-hi);color:var(--ink)}

.toast{position:fixed;left:50%;bottom:88px;transform:translate(-50%,8px);opacity:0;pointer-events:none;background:var(--pri);color:#fff;padding:9px 16px;border-radius:999px;font-size:13px;font-weight:550;box-shadow:0 12px 28px -10px rgba(0,0,0,.45);transition:all .2s var(--ease);z-index:90}
.toast.on{opacity:1;transform:translate(-50%,0)}

@media(max-width:1024px){
  .wrap{grid-template-columns:1fr;padding:16px 16px 140px}
  .left{position:static}
  .pair{grid-template-columns:1fr}
  .slot+.slot{border-left:0;border-top:1px solid var(--line)}
  .id-grid{grid-template-columns:repeat(3,minmax(0,1fr))}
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
  <aside class="left" aria-label="iPhone App Store Search Preview">
    <div class="ph-tools">
      <div class="ph-q-pill" id="phQueryPill"></div>
      <div class="seg" id="themeSeg">
        <button type="button" data-theme="light" class="on" id="btnLight"></button>
        <button type="button" data-theme="dark" id="btnDark"></button>
      </div>
    </div>
    <div class="phone-shell">
      <div class="phone-screen" id="phoneScreen">
        <div class="ph-st">
          <span>9:41</span>
          <div class="isl"></div>
          <div class="st-r">
            <svg width="16" height="11" viewBox="0 0 16 11"><rect x="0" y="7" width="3" height="4" rx=".8"/><rect x="4.3" y="5" width="3" height="6" rx=".8"/><rect x="8.6" y="2.5" width="3" height="8.5" rx=".8"/><rect x="13" y="0" width="3" height="11" rx=".8"/></svg>
            <svg width="22" height="11" viewBox="0 0 22 11"><rect x=".6" y=".8" width="18" height="9.4" rx="2.4" fill="none" stroke="currentColor" stroke-width="1.2"/><rect x="2.3" y="2.4" width="14.6" height="6.2" rx="1.2"/><path d="M19.8 3.6v3.8a1.4 1.4 0 0 0 0-3.8z"/></svg>
          </div>
        </div>
        <div class="ph-search">
          <div class="ph-sbox">
            <svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="#8e8e93" stroke-width="1.7"><circle cx="7" cy="7" r="4.8"/><path d="m10.8 10.8 3.4 3.4" stroke-linecap="round"/></svg>
            <span id="phSearchText"></span>
          </div>
          <span class="ph-cancel" id="phCancel"></span>
        </div>
        <div class="ph-scroll" id="phScroll"></div>
        <div class="ph-tabs">
          <div><svg viewBox="0 0 20 20"><rect x="3" y="3" width="14" height="14" rx="3"/></svg><span id="tToday"></span></div>
          <div><svg viewBox="0 0 20 20"><path d="M10 3 16 15H4z"/></svg><span id="tGames"></span></div>
          <div><svg viewBox="0 0 20 20"><rect x="3" y="3" width="6" height="6" rx="1.5"/><rect x="11" y="3" width="6" height="6" rx="1.5"/><rect x="3" y="11" width="6" height="6" rx="1.5"/><rect x="11" y="11" width="6" height="6" rx="1.5"/></svg><span id="tApps"></span></div>
          <div><svg viewBox="0 0 20 20"><circle cx="10" cy="10" r="6.5"/></svg><span id="tArcade"></span></div>
          <div class="on"><svg viewBox="0 0 20 20"><circle cx="9" cy="9" r="5.5"/><path d="m13.3 13.3 3.7 3.7" stroke-linecap="round"/></svg><span id="tSearch"></span></div>
          <div class="ph-home"></div>
        </div>
      </div>
    </div>
    <p class="ph-foot" id="phFoot"></p>
  </aside>

  <section class="right">
    <div class="card">
      <div class="pair">
        <div class="slot">
          <div class="slot-h">
            <div class="slot-l"><h2 id="lblName"></h2><span class="slot-cnt" id="cntName"></span></div>
            <button type="button" class="cp" data-copy="name"></button>
          </div>
          <div class="slot-val" id="valName"></div>
          <div class="slot-tags" id="tagsName"></div>
        </div>
        <div class="slot">
          <div class="slot-h">
            <div class="slot-l"><h2 id="lblSub"></h2><span class="slot-cnt" id="cntSub"></span></div>
            <button type="button" class="cp" data-copy="subtitle"></button>
          </div>
          <div class="slot-val" id="valSub"></div>
          <div class="slot-tags" id="tagsSub"></div>
        </div>
      </div>

      <div class="kw-sec">
        <div class="kw-head">
          <div class="kw-meta">
            <h2 id="lblKw"></h2>
            <span class="slot-cnt" id="cntKw"></span>
            <span class="b-badge" id="cntBytes"></span>
          </div>
          <button type="button" class="cp" data-copy="keywords"></button>
        </div>
        <div class="bar-wrap">
          <div class="bar-labels"><span id="lblByteLine"></span><span id="lblByteTotal"></span></div>
          <div class="segbar" id="segBar"></div>
        </div>
        <div class="pills" id="kwPills"></div>
        <div class="kw-sub"><span id="kwByteHint"></span><span id="kwClickHint"></span></div>
        <div class="id-card" id="idCard" hidden></div>
      </div>
    </div>

    <div class="card">
      <div class="ev-head">
        <h2 id="evTitle"></h2>
        <div class="ev-tabs" id="evTabs"></div>
      </div>
      <div class="ev-bar" id="evBar">
        <div class="angles" id="angleBtns"></div>
        <input class="f-in" id="filterIn" type="search" autocomplete="off">
      </div>
      <div id="evBody"></div>
    </div>
  </section>
</main>

<div class="bar" role="region" aria-label="Decision bar">
  <div class="bar-pre" id="barPre" hidden><pre id="barPreText"></pre></div>
  <div class="bar-main">
    <div class="bar-stat"><i></i><span id="barStat"></span></div>
    <input class="bar-note" id="noteInput" type="text" autocomplete="off">
    <div class="bar-acts">
      <button type="button" class="btn line" id="resetBtn" hidden></button>
      <button type="button" class="btn line" id="previewBtn"></button>
      <button type="button" class="btn pri" id="sendBtn"></button>
    </div>
  </div>
</div>

<div class="toast" id="toast" role="status" aria-live="polite"></div>

<script>
const DATA = __PAYLOAD_JSON__;
const S = DATA.strings;
const enc = new TextEncoder();

const kwList = (DATA.copy.keywords || '').split(',').map(s => s.trim()).filter(Boolean);
const termByKey = {};
(DATA.terms || []).forEach(t => {
  termByKey[(t.term || '').trim().toLowerCase()] = t;
  if (t.search_term) termByKey[t.search_term.trim().toLowerCase()] = t;
});

let activeTerm = DATA.default_query || (kwList[0] || DATA.app.name);
let phoneTheme = 'light';
let evTab = 'keep';
let evAngle = 'all';
let evQuery = '';
let previewOpen = false;
const dropped = new Set();
const added = new Set();
let note = '';

function esc(v){ return String(v == null ? '' : v).replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m])); }
function bLen(s){ return enc.encode(s).length; }
function fmt(tpl, map){ return String(tpl).replace(/\{(\w+)\}/g, (_, k) => map[k] != null ? map[k] : ''); }

function toast(msg){
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.classList.add('on');
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.remove('on'), 1900);
}

function copyText(text, btn, msg){
  const done = () => {
    if (btn) {
      const old = btn.textContent;
      btn.textContent = S.copied;
      btn.classList.add('ok');
      setTimeout(() => { btn.textContent = old; btn.classList.remove('ok'); }, 1400);
    }
    toast(msg);
  };
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(done).catch(() => toast(S.toast_fail));
  } else {
    try {
      const ta = document.createElement('textarea');
      ta.value = text; document.body.appendChild(ta); ta.select();
      document.execCommand('copy'); document.body.removeChild(ta); done();
    } catch (_) { toast(S.toast_fail); }
  }
}

function computeKwMeta(){
  let acc = '';
  return kwList.map(w => {
    const next = acc ? acc + ',' + w : w;
    const endB = bLen(next);
    const in100 = endB <= 100;
    const wBytes = bLen(w);
    acc = next;
    return { word: w, bytes: wBytes, endB, in100 };
  });
}

function findTermInfo(key){
  if (!key) return null;
  return termByKey[key.trim().toLowerCase()] || null;
}

function getNeighborsFor(key){
  const info = findTermInfo(key);
  const candidates = [];
  if (info && info.search_term) candidates.push(info.search_term.toLowerCase());
  if (info && info.term) candidates.push(info.term.toLowerCase());
  if (key) candidates.push(key.trim().toLowerCase());
  candidates.push((DATA.default_query || '').toLowerCase());
  for (const c of candidates) {
    if (c && DATA.neighbors && DATA.neighbors[c] && DATA.neighbors[c].length) {
      return { query: c, list: DATA.neighbors[c] };
    }
  }
  return { query: (key || DATA.default_query || '').trim(), list: [] };
}

function renderHeader(){
  document.getElementById('brandSub').textContent = S.brand_sub;
  const a = DATA.app;
  const icoHtml = a.icon ? `<img src="${esc(a.icon)}" alt="">` : `<span class="ic-fb">${esc((a.name || 'A')[0])}</span>`;
  const parts = [a.name, DATA.country, a.category, DATA.research_summary, DATA.date].filter(Boolean);
  document.getElementById('appMeta').innerHTML = icoHtml + `<span>${esc(parts.join(' · '))}</span>`;
  document.getElementById('btnLight').textContent = S.light;
  document.getElementById('btnDark').textContent = S.dark;
  document.getElementById('phCancel').textContent = S.cancel;
  document.getElementById('phFoot').textContent = S.preview_note;
  document.getElementById('tToday').textContent = S.tab_today;
  document.getElementById('tGames').textContent = S.tab_games;
  document.getElementById('tApps').textContent = S.tab_apps;
  document.getElementById('tArcade').textContent = S.tab_arcade;
  document.getElementById('tSearch').textContent = S.tab_search;
  document.getElementById('lblName').textContent = S.title_lbl;
  document.getElementById('lblSub').textContent = S.subtitle_lbl;
  document.getElementById('lblKw').textContent = S.keywords_lbl;
  document.getElementById('evTitle').textContent = S.sec_evidence;
  document.getElementById('filterIn').placeholder = S.search_ph;
  document.getElementById('noteInput').placeholder = S.note_ph;
  document.getElementById('resetBtn').textContent = S.reset;
  document.getElementById('previewBtn').textContent = S.preview_cmd;
  document.getElementById('sendBtn').textContent = S.send_btn;
  document.querySelectorAll('.cp').forEach(b => { b.textContent = S.copy; });
}

function renderPhone(){
  const scr = document.getElementById('phoneScreen');
  scr.classList.toggle('dark', phoneTheme === 'dark');
  const info = findTermInfo(activeTerm);
  const displayQ = (info && info.search_term) || activeTerm || DATA.default_query;
  document.getElementById('phSearchText').textContent = displayQ;
  document.getElementById('phQueryPill').innerHTML = `🔍 <b>${esc(displayQ)}</b>`;

  const a = DATA.app;
  const c = DATA.copy;
  const icoHtml = a.icon ? `<img class="res-ico" src="${esc(a.icon)}" alt="">` : `<div class="res-ico">${esc((a.name||'A')[0])}</div>`;
  const shotsHtml = (a.shots && a.shots.length)
    ? `<div class="res-shots">${a.shots.slice(0,3).map(u => `<img src="${esc(u)}" alt="">`).join('')}</div>` : '';

  const nb = getNeighborsFor(activeTerm);
  const nbHtml = nb.list.length ? nb.list.map(r => {
    const rico = r.icon ? `<img class="res-ico" src="${esc(r.icon)}" alt="">` : `<div class="res-ico">${esc((r.name||'A')[0])}</div>`;
    const rshots = (r.shots && r.shots.length)
      ? `<div class="res-shots">${r.shots.slice(0,3).map(u => `<img src="${esc(u)}" alt="">`).join('')}</div>` : '';
    const rrat = `${Number(r.ratings || 0).toLocaleString()} ${S.ratings_unit}${r.category ? ' · ' + r.category : ''}`;
    return `<div class="res-item">
      <div class="res-hd">${rico}
        <div class="res-mid">
          <div class="res-t">${esc(r.name)}</div>
          <div class="res-m">${esc(rrat)}</div>
        </div>
        <div class="res-get">${esc(S.get)}</div>
      </div>${rshots}</div>`;
  }).join('') : `<div class="res-empty">${esc(S.no_neighbors)}</div>`;

  document.getElementById('phScroll').innerHTML = `
    <div class="res-item">
      <div class="res-hd">${icoHtml}
        <div class="res-mid">
          <div class="res-t">${esc(c.name)}</div>
          <div class="res-s">${esc(c.subtitle)}</div>
          <div class="res-m">${esc(a.ratings_text)}${a.category ? ' · ' + esc(a.category) : ''}</div>
        </div>
        <div class="res-get">${esc(S.get)}</div>
      </div>${shotsHtml}
    </div>${nbHtml}`;
}

function renderTopCopy(){
  const c = DATA.copy;
  document.getElementById('valName').textContent = c.name;
  document.getElementById('valSub').textContent = c.subtitle;
  const nLen = c.name.length, sLen = c.subtitle.length, kLen = c.keywords.length, kBytes = bLen(c.keywords);
  const cntN = document.getElementById('cntName');
  cntN.textContent = `${nLen}/30`; cntN.className = 'slot-cnt' + (nLen > 30 ? ' over' : '');
  const cntS = document.getElementById('cntSub');
  cntS.textContent = `${sLen}/30`; cntS.className = 'slot-cnt' + (sLen > 30 ? ' over' : '');
  const cntK = document.getElementById('cntKw');
  cntK.textContent = `${kLen}/100 ${S.chars}`; cntK.className = 'slot-cnt' + (kLen > 100 ? ' over' : '');
  const cntB = document.getElementById('cntBytes');
  cntB.textContent = `${kBytes} ${S.bytes}`; cntB.className = 'b-badge' + (kBytes > 100 ? ' warn' : '');

  const nameTerms = (DATA.terms || []).filter(t => t.status === 'keep' && t.surface === 'name');
  const subTerms = (DATA.terms || []).filter(t => t.status === 'keep' && t.surface === 'subtitle');
  const renderStags = (list, elId) => {
    document.getElementById(elId).innerHTML = list.map(t =>
      `<button type="button" class="stag ${activeTerm.toLowerCase()===t.term.toLowerCase()?'sel':''}" data-term="${esc(t.term)}">${esc(t.term)}</button>`
    ).join('');
    document.getElementById(elId).querySelectorAll('button').forEach(b => b.onclick = () => selectTerm(b.dataset.term));
  };
  renderStags(nameTerms, 'tagsName');
  renderStags(subTerms, 'tagsSub');

  const meta = computeKwMeta();
  const inN = meta.filter(m => m.in100).length;
  const outN = meta.length - inN;
  document.getElementById('lblByteLine').textContent = S.byte_line;
  document.getElementById('lblByteTotal').textContent = `${kBytes} ${S.bytes}`;
  document.getElementById('kwByteHint').textContent = outN ? fmt(S.byte_hint, { in_n: inN, out_n: outN }) : fmt(S.byte_ok, { in_n: inN });
  document.getElementById('kwClickHint').textContent = S.click_hint;

  // Segmented byte bar
  let cutBar = false;
  document.getElementById('segBar').innerHTML = meta.map(m => {
    let sep = '';
    if (!m.in100 && !cutBar && inN > 0) { cutBar = true; sep = '<span class="cut" title="100 bytes"></span>'; }
    const cls = ['sb', m.in100 ? '' : 'out', dropped.has(m.word) ? 'drop' : '', activeTerm.toLowerCase() === m.word.toLowerCase() ? 'sel' : ''].filter(Boolean).join(' ');
    return `${sep}<span class="${cls}" style="flex:${Math.max(m.bytes,2)} 0 0" data-term="${esc(m.word)}" title="${esc(m.word)} (${m.bytes}B)"></span>`;
  }).join('');
  document.getElementById('segBar').querySelectorAll('.sb').forEach(el => el.onclick = () => selectTerm(el.dataset.term));

  // Keyword pills
  let cutPill = false;
  document.getElementById('kwPills').innerHTML = meta.map(m => {
    let sep = '';
    if (!m.in100 && !cutPill && inN > 0) { cutPill = true; sep = `<span class="cut-tag">100B</span>`; }
    const cls = ['pill', m.in100 ? '' : 'out', dropped.has(m.word) ? 'dropped' : '', activeTerm.toLowerCase() === m.word.toLowerCase() ? 'sel' : ''].filter(Boolean).join(' ');
    return `${sep}<span class="${cls}" data-term="${esc(m.word)}"><span>${esc(m.word)}</span><button type="button" class="x" data-drop="${esc(m.word)}" aria-label="${esc(S.btn_drop)} ${esc(m.word)}">${dropped.has(m.word)?'↺':'×'}</button></span>`;
  }).join('');
  document.getElementById('kwPills').querySelectorAll('.pill').forEach(el => {
    el.onclick = e => {
      if (e.target.closest('button[data-drop]')) return;
      selectTerm(el.dataset.term);
    };
  });
  document.getElementById('kwPills').querySelectorAll('button[data-drop]').forEach(btn => {
    btn.onclick = e => {
      e.stopPropagation();
      const w = btn.dataset.drop;
      if (dropped.has(w)) dropped.delete(w); else dropped.add(w);
      renderAll();
    };
  });

  renderIdCard();
}

function surfLabel(t){
  if (t.status === 'skip') return S.surf_skip;
  return S['surf_' + t.surface] || S.surf_keywords;
}

function renderIdCard(){
  const card = document.getElementById('idCard');
  const t = findTermInfo(activeTerm);
  if (!t) { card.hidden = true; return; }
  card.hidden = false;
  card.innerHTML = `
    <div class="id-top">
      <h3>${esc(t.term)} <span class="id-pos ${t.status==='skip'?'skip':''}">${esc(surfLabel(t))}</span></h3>
      ${t.search_term && t.search_term !== t.term ? `<span style="font-size:12px;color:var(--ink3)">🔍 ${esc(t.search_term)}</span>` : ''}
    </div>
    <div class="id-grid">
      <div><small>${esc(S.m_angle)}</small><b>${esc(t.angle || '—')}</b></div>
      <div><small>${esc(S.m_pop)}</small><b>${esc(t.official_pop || '—')}</b></div>
      <div><small>${esc(S.m_suggest)}</small><b>${esc(t.suggest || '—')}</b></div>
      <div><small>${esc(S.m_u100)}</small><b>${esc(t.under_100 || '—')}</b></div>
      <div><small>${esc(S.m_new)}</small><b>${t.recent_12m != null ? esc(t.recent_12m) : '—'}</b></div>
      <div><small>${esc(S.m_title)}</small><b>${esc(t.title_hits || '—')}</b></div>
    </div>
    <div class="id-foot">
      ${t.top_rivals ? `<div><b>${esc(S.m_rivals)}：</b>${esc(t.top_rivals)}</div>` : ''}
      ${t.reason ? `<div><b>${esc(S.m_reason)}：</b>${esc(t.reason)}</div>` : ''}
    </div>`;
}

function renderEvidence(){
  const all = DATA.terms || [];
  const keepN = all.filter(x => x.status === 'keep').length;
  const skipN = all.filter(x => x.status === 'skip').length;
  document.getElementById('evTabs').innerHTML = [
    ['keep', `${S.tab_keep} (${keepN})`],
    ['skip', `${S.tab_skip} (${skipN})`],
    ['namesake', S.tab_namesake],
  ].map(([k, lbl]) => `<button type="button" class="etab ${evTab===k?'on':''}" data-etab="${k}">${esc(lbl)}</button>`).join('');
  document.getElementById('evTabs').querySelectorAll('button').forEach(b => b.onclick = () => {
    evTab = b.dataset.etab; evAngle = 'all'; renderEvidence();
  });

  const bar = document.getElementById('evBar');
  const body = document.getElementById('evBody');
  if (evTab === 'namesake') {
    bar.hidden = true;
    const ns = DATA.namesake || {};
    body.innerHTML = `<div class="ns-box"><span class="ns-dot ${ns.safe===false?'warn':''}"></span><div>
      <h3>${esc(ns.safe===false ? S.namesake_warn : S.namesake_safe)}</h3>
      <p>${esc(ns.summary || '')}</p>
    </div></div>`;
    return;
  }

  bar.hidden = false;
  const subset = all.filter(x => x.status === evTab);
  const angles = Array.from(new Set(subset.map(x => x.angle).filter(Boolean)));
  document.getElementById('angleBtns').innerHTML = [['all', S.all_angles], ...angles.map(a => [a, a])].map(
    ([val, lbl]) => `<button type="button" class="ang ${evAngle===val?'on':''}" data-ang="${esc(val)}">${esc(lbl)}</button>`
  ).join('');
  document.getElementById('angleBtns').querySelectorAll('button').forEach(b => b.onclick = () => {
    evAngle = b.dataset.ang; renderEvidence();
  });

  const q = evQuery.trim().toLowerCase();
  const rows = subset.filter(x => (evAngle === 'all' || x.angle === evAngle) && (!q || [x.term, x.search_term, x.top_rivals, x.reason, x.angle].join(' ').toLowerCase().includes(q)));

  body.innerHTML = `<div class="tbl-wrap"><table>
    <thead><tr>
      <th>${esc(S.col_term)}</th><th>${esc(S.col_angle)}</th><th>${esc(S.col_pop)}</th>
      <th>${esc(S.col_sug)}</th><th>${esc(S.col_u100)}</th><th>${esc(S.col_th)}</th>
      <th>${esc(S.col_reason)}</th><th>${esc(S.col_act)}</th>
    </tr></thead>
    <tbody>${rows.map(x => {
      const isSel = activeTerm.toLowerCase() === (x.term || '').toLowerCase();
      const isKw = x.status === 'keep' && x.surface === 'keywords';
      const isDrop = dropped.has(x.term);
      const isAdd = added.has(x.term);
      let actHtml = '<span style="color:var(--ink3)">—</span>';
      if (isKw) {
        actHtml = `<button type="button" class="act-btn ${isDrop?'on-drop':''}" data-act-drop="${esc(x.term)}">${esc(isDrop ? S.btn_undrop : S.btn_drop)}</button>`;
      } else if (x.status === 'skip') {
        actHtml = `<button type="button" class="act-btn ${isAdd?'on-add':''}" data-act-add="${esc(x.term)}">${esc(isAdd ? S.btn_added : S.btn_add)}</button>`;
      }
      return `<tr class="${isSel?'sel':''}" data-row-term="${esc(x.term)}">
        <td><div class="t-name ${isDrop?'dropped':''}">${esc(x.term)}</div><div class="t-mini">${esc(surfLabel(x))}</div></td>
        <td style="white-space:nowrap">${esc(x.angle || '—')}</td>
        <td style="white-space:nowrap">${esc(x.official_pop || '—')}</td>
        <td style="white-space:nowrap">${esc(x.suggest || '—')}</td>
        <td style="white-space:nowrap">${esc(x.under_100 || '—')}</td>
        <td style="white-space:nowrap">${esc(x.title_hits || '—')}</td>
        <td><div>${esc(x.reason || '')}</div>${x.top_rivals?`<div class="t-mini">${esc(x.top_rivals)}</div>`:''}</td>
        <td>${actHtml}</td>
      </tr>`;
    }).join('')}</tbody>
  </table></div>`;

  body.querySelectorAll('tbody tr').forEach(tr => {
    tr.onclick = e => {
      if (e.target.closest('button')) return;
      selectTerm(tr.dataset.rowTerm);
    };
  });
  body.querySelectorAll('button[data-act-drop]').forEach(b => b.onclick = e => {
    e.stopPropagation();
    const w = b.dataset.actDrop;
    if (dropped.has(w)) dropped.delete(w); else dropped.add(w);
    renderAll();
  });
  body.querySelectorAll('button[data-act-add]').forEach(b => b.onclick = e => {
    e.stopPropagation();
    const w = b.dataset.actAdd;
    if (added.has(w)) added.delete(w); else added.add(w);
    renderAll();
  });
}

function buildDecisionPrompt(){
  const c = DATA.copy;
  const drops = Array.from(dropped);
  const adds = Array.from(added);
  const noteClean = note.trim();
  if (DATA.lang === 'en') {
    const lines = [
      `Approve this App Store ASO direction for ${DATA.app.name} (${DATA.country}):`,
      `- Name (${c.name.length}/30): ${c.name}`,
      `- Subtitle (${c.subtitle.length}/30): ${c.subtitle}`,
      `- Keywords (${c.keywords.length}/100): ${c.keywords}`,
    ];
    if (drops.length) lines.push(`- Please drop from keywords: ${drops.join(', ')}`);
    if (adds.length) lines.push(`- Please consider swapping in: ${adds.join(', ')}`);
    if (noteClean) lines.push(`- Direction note: ${noteClean}`);
    lines.push('Please adjust as needed, re-check limits, draft promotional text & full description, and write the metadata files.');
    return lines.join('\n');
  }
  const lines = [
    `确认采用《${DATA.app.name}》（${DATA.country} 区）的这套 App Store ASO 方向：`,
    `- 标题（${c.name.length}/30）：${c.name}`,
    `- 副标题（${c.subtitle.length}/30）：${c.subtitle}`,
    `- 关键词（${c.keywords.length}/100）：${c.keywords}`,
  ];
  if (drops.length) lines.push(`- 建议从关键词里删掉：${drops.join('、')}`);
  if (adds.length) lines.push(`- 建议换入试试：${adds.join('、')}`);
  if (noteClean) lines.push(`- 方向补充意见：${noteClean}`);
  lines.push('请按以上方向微调并重新校验字数，顺手补齐宣传语和完整简介，写入项目元数据文件。');
  return lines.join('\n');
}

function renderBar(){
  const parts = [];
  if (dropped.size) parts.push(fmt(S.bar_drop_n, { n: dropped.size }));
  if (added.size) parts.push(fmt(S.bar_add_n, { n: added.size }));
  if (note.trim()) parts.push(S.bar_note_set);
  document.getElementById('barStat').textContent = parts.length ? `${S.bar_changed} · ${parts.join(' · ')}` : S.bar_default;
  document.getElementById('resetBtn').hidden = parts.length === 0;
  document.getElementById('barPre').hidden = !previewOpen;
  if (previewOpen) document.getElementById('barPreText').textContent = buildDecisionPrompt();
}

function selectTerm(term){
  activeTerm = term;
  renderTopCopy();
  renderPhone();
  renderEvidence();
}

function renderAll(){
  renderTopCopy();
  renderPhone();
  renderEvidence();
  renderBar();
}

renderHeader();
document.querySelectorAll('#themeSeg button').forEach(b => b.onclick = () => {
  phoneTheme = b.dataset.theme;
  document.querySelectorAll('#themeSeg button').forEach(x => x.classList.toggle('on', x === b));
  renderPhone();
});
document.querySelectorAll('.cp').forEach(b => b.onclick = () => copyText(DATA.copy[b.dataset.copy] || '', b, S.toast_copy));
document.getElementById('filterIn').addEventListener('input', e => { evQuery = e.target.value; renderEvidence(); });
document.getElementById('noteInput').addEventListener('input', e => { note = e.target.value; renderBar(); });
document.getElementById('resetBtn').onclick = () => {
  dropped.clear(); added.clear(); note = '';
  document.getElementById('noteInput').value = '';
  renderAll();
};
document.getElementById('previewBtn').onclick = () => { previewOpen = !previewOpen; renderBar(); };
document.getElementById('sendBtn').onclick = () => copyText(buildDecisionPrompt(), null, S.toast_send);
renderAll();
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


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('manifest', help='path to board.json')
    p.add_argument('-o', '--out', help='output folder (default: <manifest-dir>/board)')
    p.add_argument('--rank', nargs='*', default=[], help='optional rank.json files saved by aso-copy.py rank --save')
    p.add_argument('--no-embed', action='store_true', help='skip downloading/embedding external image URLs (for fast offline tests)')
    args = p.parse_args(argv)

    manifest_path = os.path.abspath(args.manifest)
    with open(manifest_path, encoding='utf-8') as f:
        manifest = json.load(f)
    base_dir = os.path.dirname(manifest_path)
    out_dir = os.path.abspath(args.out) if args.out else os.path.join(base_dir, 'board')
    os.makedirs(out_dir, exist_ok=True)

    payload = prepare_payload(manifest, base_dir, rank_paths=args.rank, embed=not args.no_embed)
    out_html = os.path.join(out_dir, 'index.html')
    with open(out_html, 'w', encoding='utf-8') as f:
        f.write(render_html(payload))
    print(out_html)
    return 0


if __name__ == '__main__':
    sys.exit(main())
