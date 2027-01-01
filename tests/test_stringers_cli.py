"""Tests for skills/stringers/scripts/stringers.py against a local mock of the unified Stringers API. Standard library only."""
import ast
import difflib
import http.server
import importlib.util
import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.parse
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, 'skills', 'stringers', 'scripts', 'stringers.py')
KEY = 'wt_TestKey0123456789abcdefg'
JPG = b'\xff\xd8\xff\xe0fake-jpeg'
WEBP = b'RIFF0000WEBPVP8 '


def app(app_id, title, sub, cat, rev, one='', plays=()):
    return {'id': app_id, 'title': title, 'sub': sub, 'cat': cat, 'rev': rev, 'rat': 4.7, 'ratn': 1200, 'one': one,
            'tone': 'dark', 'plays': list(plays)}


ASO_DATA = {
    'zh': [
        app('111', 'Calm Nights', 'Relax and rest', '健康健美', 900000, 'opens on a sleep score'),
        app('222', 'Sleep Tracker', 'Sleep sounds', '健康健美', 500000, 'one', ['outcome-first-hero']),
        app('333', 'Budget Book', 'Money planner', '财务', 100000),
    ],
    'en': [
        app('111', 'Calm Nights', 'Relax and rest', 'Health & Fitness', 900000, 'opens on a sleep score'),
        app('222', 'Sleep Tracker', 'Sleep sounds', 'Health & Fitness', 500000, 'one', ['outcome-first-hero']),
        app('333', 'Budget Book', 'Money planner', 'Finance', 100000),
    ],
}
ASO_SLIDES = ['https://is1-ssl.mzstatic.com/s%d.jpg/600x1300bb.jpg' % n for n in (1, 2, 3)]

FLOWS = [
    {'slug': 'bigfit', 'name': 'Big Fit', 'category_en': 'Fitness', 'mrr_usd': '800000', 'ads': '1', 'screens': '9',
     'main_paywall': '7', 'backlash_pct': '61.0', 'flags': 'free_trial', 'pricing': '$9.99/wk'},
    {'slug': 'kindfit', 'name': 'Kind Fit', 'category_en': 'Fitness', 'mrr_usd': '200000', 'ads': '0', 'screens': '6',
     'main_paywall': '5', 'backlash_pct': '12.5', 'flags': 'exit_offer', 'pricing': '$29.99/yr'},
    {'slug': 'nowall', 'name': 'No Wall Fit', 'category_en': 'Fitness', 'mrr_usd': '100000', 'ads': '0', 'screens': '4',
     'main_paywall': '', 'backlash_pct': '', 'flags': '', 'pricing': ''},
    {'slug': 'scanly', 'name': 'Scanly', 'category_en': 'Business & Scanner', 'mrr_usd': '90000', 'ads': '0', 'screens': '4',
     'main_paywall': '3', 'backlash_pct': '20.0', 'flags': '', 'pricing': ''},
]

PRICING = [
    {'key': 'ios:1', 'store': 'ios', 'app_id': '1', 'name': 'Big Fit', 'genre': 'Health & Fitness', 'category': '健身',
     'rev_usd': '800000', 'confidence': 'verified_flows', 'week': '9.99', 'month': '14.99', 'year': '59.99', 'lifetime': '',
     'iap_min': '9.99', 'iap_max': '59.99', 'backlash_pct': '61.0', 'flows_flags': 'free_trial', 'flows_slug': 'bigfit', 'raw_top3': ''},
    {'key': 'ios:2', 'store': 'ios', 'app_id': '2', 'name': 'Kind Fit', 'genre': 'Health & Fitness', 'category': '健身',
     'rev_usd': '200000', 'confidence': 'verified_appres', 'week': '', 'month': '9.99', 'year': '39.99', 'lifetime': '79.99',
     'iap_min': '', 'iap_max': '', 'backlash_pct': '', 'flows_flags': '', 'flows_slug': '', 'raw_top3': ''},
    {'key': 'ios:3', 'store': 'ios', 'app_id': '3', 'name': 'Steady Fit', 'genre': 'Health & Fitness', 'category': '健身',
     'rev_usd': '150000', 'confidence': 'explicit_iap_title', 'week': '4.99', 'month': '11.99', 'year': '49.99', 'lifetime': '',
     'iap_min': '4.99', 'iap_max': '49.99', 'backlash_pct': '', 'flows_flags': '', 'flows_slug': '', 'raw_top3': ''},
    {'key': 'ios:4', 'store': 'ios', 'app_id': '4', 'name': 'Coin Fit', 'genre': 'Health & Fitness', 'category': '健身',
     'rev_usd': '50000', 'confidence': 'raw_iap_only', 'week': '', 'month': '', 'year': '', 'lifetime': '',
     'iap_min': '0.99', 'iap_max': '9.99', 'backlash_pct': '', 'flows_flags': '', 'flows_slug': '', 'raw_top3': '100 Coins=$0.99'},
]

STYLES = [
    {'slug': 'spine-still', 'tier': 'S', 'mode': 'light', 'variants': 'light+dark', 'accent': '#1C1C1C',
     'skeleton': 'editorial-list,timeline-tracker', 'mood': 'editorial,bold', 'material': 'paper', 'typeface': 'condensed',
     'reskin_fits': 'poster still + condensed title + dated schedule list'},
    {'slug': 'cinder-wall', 'tier': 'S', 'mode': 'dark', 'variants': 'light+dark', 'accent': '#0B0C0E',
     'skeleton': 'atmosphere-media', 'mood': 'bold,warm', 'material': 'photo-poster', 'typeface': 'condensed',
     'reskin_fits': 'dimmed cover-wall backdrop + shouted headline'},
    {'slug': 'honeyglass-rings', 'tier': 'A', 'mode': 'dark', 'variants': 'dark', 'accent': '#FDB751',
     'skeleton': 'data-console,hero-metric', 'mood': 'warm,technical', 'material': 'glass', 'typeface': 'mono',
     'reskin_fits': 'spatial zone blobs with levels + preset switcher'},
]

BRANDS = [
    {'slug': 'linear', 'name': 'Linear', 'zh': '开发 & AI', 'en': 'Dev & AI'},
    {'slug': 'fly-io', 'name': 'Fly.io', 'zh': '开发 & AI', 'en': 'Dev & AI'},
    {'slug': 'aesop', 'name': 'Aesop', 'zh': '生活', 'en': 'Living'},
]

PLAYBOOK_MD = ('---\ntitle: "T"\n---\n# Hard or soft paywall\n\nIntro.\n\n## Key takeaways\n\nAsk at step 5.\n\n'
               '## Steps\n\nDo this.\n\n### Pick the wall\n\nMeasure first.\n\n## Sources\n\nretention tables\n')

PLAYBOOKS = [
    {'slug': 'hard-vs-soft', 'published_date': '2026-12-01', 'category': '变现与付费墙', 'alt_category': 'Monetization',
     'title': '硬墙还是软墙', 'alt_title': 'Hard or soft paywall', 'description': '付费墙放第几步', 'alt_description': 'Where it goes',
     'url': 'https://stringers.io/playbooks/hard-vs-soft/'},
    {'slug': 'first-users', 'published_date': '2026-12-01', 'category': '获客与增长', 'alt_category': 'Growth',
     'title': '冷启动', 'alt_title': 'First users', 'description': '零预算 downloads 获客', 'alt_description': 'No budget',
     'url': 'https://stringers.io/playbooks/first-users/'},
]

MOTIONS = [
    {'slug': 'drum-roll', 'tier': 'essential', 'category': 'numbers_pricing', 'interactive': '1', 'gesture': 'drag',
     'title': '滚筒数字', 'en': 'Drum Roll', 'stacks': 'swiftui,expo'},
    {'slug': 'orb', 'tier': 'signature', 'category': 'ai_orb_living', 'interactive': '0', 'gesture': 'ambient',
     'title': '光球', 'en': 'Living Orb', 'stacks': 'swiftui'},
]

SKILLS = {
    'paper-shaders': {
        'slug': 'paper-shaders', 'name': 'Paper Shaders', 'tier': 'S', 'cat': 'motion', 'stars': '2k',
        'compare': 'gpu60', 'license': 'MIT', 'flags': '', 'stack': 'react', 'summary': 'Shader kit', 'caveat': 'heavy',
        'keywords': '液态玻璃, liquid glass',
        'card': '# Paper Shaders (`paper-shaders`)\n- Tier: S\n- Category: motion\n- Stars: 2k | Compare: gpu60 | License: MIT\n- Keywords: 液态玻璃, liquid glass\n\n## Avoid\n- plain pages\n',
    },
    'slide-maker': {
        'slug': 'slide-maker', 'name': 'Slide Maker', 'tier': 'A', 'cat': 'print', 'stars': '1k',
        'compare': 'image', 'license': '', 'flags': '需自备 API', 'stack': 'web-any', 'summary': 'Makes slides', 'caveat': 'none',
        'keywords': 'slides, PPT',
        'card': '# Slide Maker (`slide-maker`)\n- Flags: 需自备 API\n- Keywords: slides, PPT\n',
    },
}
EXCLUDED = {
    'old-kit': {'slug': 'old-kit', 'name': 'Old Kit', 'stars': '5k', 'reason': 'archived',
                'raw': '## Old Kit (`old-kit`)\n- 为什么被排除: archived'},
    'other': {'slug': 'other', 'name': 'Other', 'stars': '1k', 'reason': 'x',
              'raw': '## Other (`other`)\n- x'},
}

BINARY_MEDIA = {
    '/flows/img/kindfit/05.jpg': JPG,
    '/flows/img/kindfit/06.jpg': b'<html>not an image</html>',
    '/styles/refs/spine-still.jpg': JPG + b'spine',
    '/styles/assets/cinder-wall-cover.webp': WEBP + b'cover',
    '/styles/assets/cinder-wall-feed.webp': WEBP + b'feed',
    '/styles/assets/cinder-wall-stats.webp': WEBP + b'stats',
    '/styles/assets/cinder-wall-detail.webp': WEBP + b'detail',
    '/brands/refs-zh/linear.jpg': JPG + b'zh',
    '/brands/refs/linear.jpg': JPG + b'en',
    '/motion/posters/drum-roll.webp': WEBP,
}


def _q(vals, pct):
    s = sorted(vals)
    pos = (len(s) - 1) * pct
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(s) - 1)
    return round(s[lo] + (s[hi] - s[lo]) * (pos - lo), 2)


def mock_library_api(tool, args, base):
    if tool == 'search_aso_apps':
        lang = args.get('lang') or 'zh'
        apps = ASO_DATA[lang]
        if args.get('categories_only'):
            buckets = {}
            for a in apps:
                buckets.setdefault(a['cat'], []).append(a['rev'])
            cats = [{'category': k, 'count': len(v), 'median_rev': sorted(v)[len(v) // 2]}
                    for k, v in sorted(buckets.items(), key=lambda kv: -len(kv[1]))]
            return {'total': len(apps), 'categories': cats}
        rows = list(apps)
        cat = (args.get('cat') or '').lower()
        if cat:
            other = {a['id']: a['cat'] for a in ASO_DATA['en' if lang == 'zh' else 'zh']}
            rows = [a for a in rows if cat in a['cat'].lower() or cat in other[a['id']].lower()]
            if not rows:
                return {'error': 'No category matches "%s". Categories: %s' % (args.get('cat'), '; '.join({a['cat'] for a in apps}))}
        q = (args.get('q') or '').lower()
        if q:
            rows = [a for a in rows if q in (a['title'] + ' ' + a['sub'] + ' ' + a['one']).lower()]
            rows.sort(key=lambda a: (0 if q in a['title'].lower() else 1, -a['rev']))
        lim = int(args.get('limit') or 10)
        return {'total': len(apps), 'matched': len(rows), 'items': rows[:lim]}

    if tool == 'get_aso_app':
        aid, lang = str(args.get('app_id') or ''), args.get('lang') or 'zh'
        if aid == '222':
            return {'id': '222', 'report': '# Sleep Tracker teardown\n', 'slide_urls': ASO_SLIDES,
                    'page_url': 'https://stringers.io%s/aso/?app=222' % ('/en' if lang == 'en' else '')}
        if aid == '333':
            return {'id': '333', 'report': '# no slides here\n', 'slide_urls': [],
                    'page_url': 'https://stringers.io%s/aso/?app=333' % ('/en' if lang == 'en' else '')}
        return {'error': 'ASO report not found: %s' % aid}

    if tool == 'query_flows':
        rows = list(FLOWS)
        cat = (args.get('category') or '').lower()
        if cat:
            rows = [r for r in rows if cat in r['category_en'].lower()]
        if args.get('max_backlash'):
            rows = [r for r in rows if r['backlash_pct'] and float(r['backlash_pct']) <= float(args['max_backlash'])]
        if args.get('min_backlash'):
            rows = [r for r in rows if r['backlash_pct'] and float(r['backlash_pct']) >= float(args['min_backlash'])]
        if args.get('has_paywall'):
            rows = [r for r in rows if r['main_paywall']]
        if args.get('has_pricing'):
            rows = [r for r in rows if r['pricing']]
        q = (args.get('q') or '').lower()
        if q:
            rows = [r for r in rows if q in (r['name'] + ' ' + r['category_en'] + ' ' + r['slug']).lower()]
        return {'total': len(FLOWS), 'matched': len(rows), 'items': rows[:int(args.get('limit') or 10)]}

    if tool == 'get_flow_card':
        slug = args.get('slug') or ''
        if slug == 'kindfit':
            return {'slug': 'kindfit', 'card': '# Kind Fit FLOW\n| 01 | Hook |\n',
                    'images': [{'screen': '05', 'url': base + '/flows/img/kindfit/05.jpg'},
                               {'screen': '06', 'url': base + '/flows/img/kindfit/06.jpg'}]}
        return {'error': 'flow not found', 'suggestions': difflib.get_close_matches(slug, [r['slug'] for r in FLOWS], n=3, cutoff=0.5)}

    if tool == 'query_styles':
        known_sk = sorted({s for r in STYLES for s in r['skeleton'].split(',')})
        rows = list(STYLES)
        if args.get('skeleton'):
            bad = [s for s in args['skeleton'].split(',') if s not in known_sk]
            if bad:
                return {'error': 'Unknown skeleton "%s". Skeletons: %s' % (', '.join(bad), ', '.join(known_sk))}
            rows = [r for r in rows if any(w in r['skeleton'].split(',') for w in args['skeleton'].split(','))]
        if args.get('mode'):
            rows = [r for r in rows if r['mode'] == args['mode']]
        if args.get('tier'):
            rows = [r for r in rows if r['tier'] in {t.upper() for t in args['tier'].split(',')}]
        if args.get('material'):
            rows = [r for r in rows if args['material'].lower() in r['material'].lower()]
        q = (args.get('q') or '').lower()
        if q:
            rows = [r for r in rows if q in (' '.join(r.values())).lower()]
        return {'total': len(STYLES), 'matched': len(rows), 'items': rows[:int(args.get('limit') or 20)]}

    if tool == 'get_styles':
        slugs = [s.strip() for s in str(args.get('slugs') or '').split(',') if s.strip()]
        by_s = {r['slug']: r for r in STYLES}
        items, missing, sugg = [], [], {}
        for s in slugs:
            if s not in by_s:
                missing.append(s)
                sugg[s] = difflib.get_close_matches(s, list(by_s), n=3, cutoff=0.5)
                continue
            it = {'slug': s, 'meta': by_s[s], 'card': '# Spine Still DESIGN.md\nCanvas `#FAF9F5`\n' if s == 'spine-still' else '# ' + s}
            if args.get('include_refs', True):
                if s == 'spine-still':
                    it['ref_url'] = base + '/styles/refs/spine-still.jpg'
                elif s == 'cinder-wall':
                    it['ref_url'] = ''
                    it['screen_urls'] = [base + '/styles/assets/cinder-wall-%s.webp' % p for p in ('cover', 'feed', 'stats', 'detail')]
            items.append(it)
        return {'items': items, 'missing': missing, 'suggestions': sugg}

    if tool == 'search_pricing':
        if args.get('categories_only'):
            return {'total': len(PRICING), 'categories': [
                {'category': '健身', 'count': 4, 'explicit': 3, 'monthly_median': 11.99, 'yearly_median': 49.99}]}
        rows = list(PRICING)
        if args.get('explicit_only'):
            rows = [r for r in rows if r['confidence'] != 'raw_iap_only']
        exp = [r for r in rows if r['confidence'] != 'raw_iap_only']
        mos = [float(r['month']) for r in exp if r['month']]
        yrs = [float(r['year']) for r in exp if r['year']]
        wks = [float(r['week']) for r in exp if r['week']]
        mult = [float(r['year']) / float(r['month']) for r in exp if r['month'] and r['year']]
        stats = {
            'weekly': {'n': len(wks), 'p25': _q(wks, 0.25), 'median': _q(wks, 0.5), 'p75': _q(wks, 0.75), 'values': sorted(wks)},
            'monthly': {'n': len(mos), 'p25': _q(mos, 0.25), 'median': _q(mos, 0.5), 'p75': _q(mos, 0.75)},
            'yearly': {'n': len(yrs), 'p25': _q(yrs, 0.25), 'median': _q(yrs, 0.5), 'p75': _q(yrs, 0.75)},
            'lifetime': {'n': 1, 'median': 79.99, 'values': [79.99]},
            'annual_monthly_multiple': {'n': len(mult), 'p25': _q(mult, 0.25), 'median': _q(mult, 0.5), 'p75': _q(mult, 0.75)},
        }
        return {'total': len(PRICING), 'matched': len(rows), 'explicit_count': len(exp), 'stats': stats, 'items': rows}

    if tool == 'search_brands':
        q = (args.get('q') or '').lower()
        rows = [b for b in BRANDS if not q or q in (b['slug'] + ' ' + b['name'] + ' ' + b['zh'] + ' ' + b['en']).lower()]
        return {'total': len(BRANDS), 'matched': len(rows), 'items': rows}

    if tool == 'get_brand':
        slug, lang = args.get('slug') or '', args.get('lang') or 'zh'
        if slug == 'linear':
            return {'slug': 'linear', 'lang': lang, 'design_md': 'en spec' if lang == 'en' else 'zh spec',
                    'ref_url': base + '/brands/%s/linear.jpg' % ('refs' if lang == 'en' else 'refs-zh')}
        if slug == 'aesop':
            return {'slug': 'aesop', 'lang': lang, 'design_md': 'only spec', 'ref_url': ''}
        return {'error': 'brand not found', 'suggestions': difflib.get_close_matches(slug, [b['slug'] for b in BRANDS], n=3, cutoff=0.5)}

    if tool == 'search_playbooks':
        q = (args.get('q') or '').lower()
        if args.get('list_all') or not q:
            rows = PLAYBOOKS
        elif q == 'loads':
            rows = []
        else:
            rows = [r for r in PLAYBOOKS if any(w in (r['title'] + ' ' + r['alt_title'] + ' ' + r['description']).lower()
                                                for w in (q, '硬墙', 'paywall')) and ('硬墙' in q or 'paywall' in q)]
        return {'total': len(PLAYBOOKS), 'matched': len(rows), 'items': rows}

    if tool == 'read_playbook':
        slug, lang = args.get('slug') or '', args.get('lang') or 'zh'
        if slug == 'hard-vs-soft':
            md = PLAYBOOK_MD.replace('Intro', 'English intro') if lang == 'en' else PLAYBOOK_MD
            return {'slug': slug, 'lang': lang, 'url': 'https://stringers.io%s/playbooks/hard-vs-soft/' % ('/en' if lang == 'en' else ''), 'content': md}
        return {'error': 'playbook not found', 'suggestions': ['hard-vs-soft']}

    if tool == 'query_motions':
        q = (args.get('q') or '').lower()
        rows = [dict(m, preview_url='https://stringers.io/motion/?m=' + m['slug'],
                     preview_url_en='https://stringers.io/en/motion/?m=' + m['slug'])
                for m in MOTIONS if not q or q in (m['slug'] + ' ' + m['title'] + ' ' + m['en']).lower()]
        if args.get('no_gpu'):
            rows = [r for r in rows if not r.get('uses_gpu')]
        return {'total': len(MOTIONS), 'matched': len(rows), 'items': rows}

    if tool == 'get_motion':
        slug, lang = args.get('slug') or '', args.get('lang') or 'zh'
        m = next((x for x in MOTIONS if x['slug'] == slug), None)
        if not m:
            return {'error': 'motion not found', 'suggestions': [x['slug'] for x in MOTIONS]}
        code = {'swiftui': 'struct %s {}\n' % slug}
        if slug == 'drum-roll':
            code['expo'] = 'export {}\n'
        return {'slug': slug, 'meta': m, 'code': code,
                'poster_url': base + '/motion/posters/%s.webp' % slug if slug == 'drum-roll' else '',
                'preview_url': 'https://stringers.io%s/motion/?m=%s' % ('/en' if lang == 'en' else '', slug)}

    if tool == 'search_skills':
        q = (args.get('q') or '').lower()
        sq = re.sub(r'[^a-z0-9]', '', q)
        named = [EXCLUDED['old-kit']] if 'oldkit' in sq else []
        rows = list(SKILLS.values())
        if args.get('cat'):
            rows = [r for r in rows if r['cat'] == args['cat']]
        if args.get('stack'):
            st = args['stack'].lower()
            if 'vue' in st:
                rows = [r for r in rows if r['stack'] == 'web-any']
            elif 'swiftui' in st:
                rows = []
            elif 'nextjs' in st or 'react' in st:
                rows = [r for r in rows if r['stack'] in ('react', 'web-any')]
        if args.get('commercial'):
            rows = [r for r in rows if r['license'] == 'MIT']
        if args.get('free'):
            rows = [r for r in rows if 'API' not in r['flags']]
        if args.get('gpu60'):
            rows = [r for r in rows if r['compare'] == 'gpu60']
        if args.get('tier'):
            rows = [r for r in rows if r['tier'] in {t.upper() for t in args['tier'].split(',')}]
        if args.get('without'):
            rows = [r for r in rows if args['without'].lower() not in r['stack'].lower()]
        if q and not named:
            rows = [r for r in rows if q in (r['slug'] + ' ' + r['keywords'] + ' ' + r['summary']).lower()]
        elif named:
            rows = []
        return {'total': len(SKILLS), 'matched': len(rows), 'named_excluded': named, 'items': rows}

    if tool == 'get_skills':
        slugs = [s.strip() for s in str(args.get('slugs') or '').split(',') if s.strip()]
        items, rej, missing, sugg = [], [], [], {}
        all_known = list(SKILLS) + list(EXCLUDED)
        for s in slugs:
            if s in SKILLS:
                items.append(SKILLS[s])
            elif s in EXCLUDED:
                rej.append(EXCLUDED[s])
            else:
                missing.append(s)
                sugg[s] = difflib.get_close_matches(s, all_known, n=3, cutoff=0.5)
        return {'total': len(SKILLS), 'items': items, 'excluded': rej, 'missing': missing, 'suggestions': sugg}

    if tool == 'list_excluded_skills':
        q = (args.get('q') or '').lower()
        sq = re.sub(r'[^a-z0-9]', '', q)
        if not q:
            items = list(EXCLUDED.values())
        elif 'oldkit' in sq:
            items = [EXCLUDED['old-kit']]
        else:
            items = [e for e in EXCLUDED.values() if q in (e['slug'] + ' ' + e['raw']).lower()]
        return {'total': len(EXCLUDED), 'matched': len(items), 'items': items}

    return None


class Handler(http.server.BaseHTTPRequestHandler):
    def reply(self, status, body):
        body = body if isinstance(body, bytes) else body.encode('utf-8')
        self.send_response(status)
        if status == 302:
            self.send_header('Location', self.server.redirect)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def record(self, body=None):
        self.server.log.append({'method': self.command, 'path': self.path, 'body': body,
                                'agent': self.headers.get('User-Agent'), 'auth': self.headers.get('Authorization')})

    def do_GET(self):
        self.record()
        self.reply(*((200, BINARY_MEDIA[self.path]) if self.path in BINARY_MEDIA else (404, 'nope')))

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.record(body)
        if self.server.status != 200:
            return self.reply(self.server.status, self.server.answer)
        if body.get('args', {}).get('format') == 'json':
            ans = mock_library_api(body.get('tool'), body.get('args') or {}, self.server.base_url)
            if ans is not None:
                return self.reply(200, json.dumps(ans, ensure_ascii=False))
        self.reply(self.server.status, self.server.answer)

    def log_message(self, *args):
        pass


class CliCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        cls.base = 'http://127.0.0.1:%d' % cls.server.server_address[1]
        cls.server.base_url = cls.base
        threading.Thread(target=cls.server.serve_forever, kwargs={'poll_interval': 0.02}, daemon=True).start()
        spec = importlib.util.spec_from_file_location('stringers_cli', SCRIPT)
        cls.cli = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.cli)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.server.log, self.server.status, self.server.answer, self.server.redirect = [], 200, 'live answer', ''
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        env = {k: v for k, v in os.environ.items() if k not in ('STRINGERS_API_KEY', 'STRINGER_KEY')}
        env.update(HOME=tmp.name)
        for patch in (mock.patch.dict(os.environ, env, clear=True), mock.patch.object(self.cli, 'BASE', self.base)):
            patch.start()
            self.addCleanup(patch.stop)

    def run_cli(self, *argv, code=0):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch('sys.stdout', out), mock.patch('sys.stderr', err):
            got = self.cli.main(list(argv))
        self.assertEqual(got, code, out.getvalue() + err.getvalue())
        return out.getvalue() + err.getvalue()

    def save_key(self, text=KEY, mode=0o600):
        path = os.path.join(self.dir, '.config', 'stringers', 'key')
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)
        os.chmod(path, mode)

    def posts(self):
        return [r for r in self.server.log if r['method'] == 'POST']

    def gets(self):
        return [r['path'] for r in self.server.log if r['method'] == 'GET']


class TestScript(unittest.TestCase):
    def test_is_executable_and_uses_only_the_standard_library(self):
        self.assertTrue(os.access(SCRIPT, os.X_OK))
        with open(SCRIPT, encoding='utf-8') as f:
            tree = ast.parse(f.read())
        names = {a.name.split('.')[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        names |= {n.module.split('.')[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        self.assertLessEqual(names, set(getattr(sys, 'stdlib_module_names', names)))

    def test_help_lists_every_library(self):
        out = subprocess.run([sys.executable, SCRIPT, '--help'], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        for name in ('auth', 'aso', 'flows', 'styles', 'brands', 'playbooks', 'motion', 'ads', 'skills', 'market'):
            self.assertRegex(out.stdout, r'(?m)^    %s\s' % name)

    def test_every_command_in_the_docs_parses(self):
        spec = importlib.util.spec_from_file_location('stringers_docs', SCRIPT)
        cli = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cli)
        with open(os.path.join(ROOT, 'skills', 'stringers', 'references', 'data-layer.md'), encoding='utf-8') as f:
            rows = [line for line in f if line.startswith('| ') and '`' in line]
        import shlex
        checked = 0
        for command in re.findall(r'`([a-z]+ [^`]+)`', '\n'.join(rows)):
            command = re.sub(r'\[(.*?)\]', r'\1', command).replace('…', 'x')
            cli.build_parser().parse_args(shlex.split(re.sub(r'<[^>]+>', '7', command)))
            checked += 1
        self.assertGreater(checked, 20)


class TestAccess(CliCase):
    def test_no_key_uses_the_trial_and_a_key_switches_to_the_full_door(self):
        self.run_cli('market', 'waves', '--limit', '3')
        self.save_key()
        self.run_cli('market', 'waves')
        trial, formal = self.posts()
        self.assertEqual((trial['path'], trial['auth']), ('/mcp/trial/call', None))
        self.assertEqual(trial['body'], {'tool': 'list_waves', 'args': {'limit': 3}})
        self.assertEqual((formal['path'], formal['auth']), ('/mcp/call', 'Bearer ' + KEY))

    def test_key_sources_and_whole_mcp_addresses(self):
        self.save_key('https://stringers.io/mcp/%s/\n' % KEY)
        self.assertEqual(self.cli.find_key(), (KEY, '~/.config/stringers/key'))
        os.environ['STRINGER_KEY'] = 'wt_second_name_0000'
        self.assertEqual(self.cli.find_key(), ('wt_second_name_0000', 'env STRINGER_KEY'))
        os.environ['STRINGERS_API_KEY'] = '"wt_first_name_00000"'
        self.assertEqual(self.cli.find_key(), ('wt_first_name_00000', 'env STRINGERS_API_KEY'))

    def test_status_never_prints_the_key_and_makes_no_call_unless_asked(self):
        status = self.run_cli('auth', 'status')
        self.assertIn('trial', status)
        self.assertIn('50 read-only calls a day', status)
        self.save_key(mode=0o644)
        out = self.run_cli('auth', 'status')
        self.assertIn('formal', out)
        self.assertIn('chmod 600', out)
        self.assertNotIn(KEY, out)
        self.assertEqual(self.server.log, [])
        self.assertIn('Connection: ok', self.run_cli('auth', 'status', '--check'))
        self.assertEqual(len(self.posts()), 1)

    def test_a_key_echoed_by_the_server_is_hidden_everywhere(self):
        for key in (KEY, 'legacy-secret-value'):
            self.save_key(key)
            for status, code in ((200, 0), (401, 3), (403, 3), (429, 3), (500, 2)):
                self.server.status, self.server.answer = status, 'you sent %s' % key
                self.assertNotIn(key, self.run_cli('market', 'feed', code=code))

    def test_a_malformed_key_is_reported_without_showing_it(self):
        self.save_key('abc def\nghi')
        out = self.run_cli('market', 'feed', code=3)
        self.assertIn('malformed', out)
        self.assertNotIn('abc', out)
        self.assertEqual(self.posts(), [])

    def test_a_redirect_does_not_carry_the_key_along(self):
        self.save_key()
        self.server.status, self.server.redirect = 302, self.base + '/flows/img/kindfit/05.jpg'
        self.run_cli('market', 'feed')
        self.assertEqual([r['auth'] for r in self.server.log], ['Bearer ' + KEY, None])

    def test_walls_explain_how_to_get_a_key_in_both_languages(self):
        for status in (401, 403, 429):
            self.server.status = status
            out = self.run_cli('market', 'sql', 'select 1', code=3)
            for needle in ('https://stringers.io/start.html#key', 'https://stringers.io/en/start.html#key',
                           '~/.config/stringers/key', 'chmod 600', '不要把 key 贴进聊天', 'never paste it into the chat'):
                self.assertIn(needle, out)

    def test_per_minute_limit_is_not_mistaken_for_the_daily_one(self):
        self.server.status, self.server.answer = 429, 'Too many calls, slow down'
        out = self.run_cli('market', 'feed', code=3)
        self.assertIn('wait a minute', out)
        self.assertNotIn('chmod', out)

    def test_every_request_names_the_skill_as_user_agent(self):
        self.run_cli('market', 'feed')
        self.run_cli('flows', 'search')
        self.run_cli('brands', 'ref', 'linear', '-o', os.path.join(self.dir, 'x.jpg'))
        self.assertEqual({r['agent'] for r in self.server.log}, {'stringers-skill/1.0'})

    def test_no_static_index_or_frontend_js_downloads(self):
        self.run_cli('aso', 'search', 'sleep')
        self.run_cli('flows', 'search', 'fit')
        self.run_cli('styles', 'search', 'schedule')
        self.run_cli('pricing', 'search', 'fitness')
        self.run_cli('brands', 'search', 'linear')
        self.run_cli('playbooks', 'grep', 'paywall')
        self.run_cli('motion', 'search', 'orb')
        self.run_cli('skills', 'search', '液态玻璃')
        self.assertEqual(self.gets(), [])
        self.assertEqual(len(self.posts()), 8)


class TestLibraries(CliCase):
    def test_aso_search_ranks_titles_first_and_stays_compact(self):
        out = self.run_cli('aso', 'search', 'sleep', '--limit', '1')
        self.assertIn('2 of 3 apps match "sleep", showing 1', out)
        self.assertIn('222  $500,000/mo est.  [健康健美]', out)
        self.assertNotIn('Calm Nights', out)

    def test_aso_category_works_in_either_language(self):
        self.assertIn('Budget Book', self.run_cli('aso', 'search', '--cat', 'finance'))
        self.assertIn('Budget Book', self.run_cli('aso', 'search', '--cat', '财务', '--lang', 'en'))
        self.assertIn('Categories:', self.run_cli('aso', 'search', '--cat', 'boats', code=2))
        self.assertRegex(self.run_cli('aso', 'categories', '--lang', 'en'), r'2  Health & Fitness')

    def test_aso_get_opens_with_the_direct_link(self):
        self.assertTrue(self.run_cli('aso', 'get', '222').startswith(
            'Store page with all screenshots: https://stringers.io/aso/?app=222\n'))
        self.assertIn('https://stringers.io/en/aso/?app=222', self.run_cli('aso', 'get', 'ios_222', '--lang', 'en'))
        self.assertIn('market app ios_999', self.run_cli('aso', 'get', '999', code=2))
        self.run_cli('aso', 'get', '../x', code=2)

    def test_aso_images_saves_three_slides(self):
        asked, real = [], self.cli.http

        def fake(url, *args, **kwargs):
            if 'mzstatic' in url:
                asked.append(url)
                return JPG
            return real(url, *args, **kwargs)
        folder = os.path.join(self.dir, 'refs')
        with mock.patch.object(self.cli, 'http', fake):
            self.run_cli('aso', 'images', '222', '-o', folder)
        self.assertEqual(sorted(os.listdir(folder)), ['slide_1.jpg', 'slide_2.jpg', 'slide_3.jpg'])
        self.assertEqual(len(asked), 3)
        self.assertIn('no slide images', self.run_cli('aso', 'images', '333', code=2))

    def test_aso_keywords_sends_one_live_call(self):
        self.run_cli('aso', 'keywords', 'sleep tracker, snore', '--country', 'GB')
        self.assertEqual(self.posts()[0]['body'], {'tool': 'check_aso_keywords', 'args': {
            'terms': 'sleep tracker,snore', 'country': 'gb', 'lang': 'zh'}})
        self.run_cli('aso', 'keywords', 'a,b,c,d,e,f', code=2)
        self.assertEqual(len(self.posts()), 1)

    def test_flows_filters(self):
        clean = self.run_cli('flows', 'search', 'fit', '--max-backlash', '25')
        self.assertIn('kindfit', clean)
        for other in ('bigfit', 'nowall'):
            self.assertNotIn(other, clean)
        self.assertIn('bigfit', self.run_cli('flows', 'search', '--min-backlash', '45'))
        self.assertNotIn('nowall', self.run_cli('flows', 'search', '--has-paywall'))
        self.assertNotIn('scanly', self.run_cli('flows', 'search', '--has-pricing'))
        self.assertIn('scanly', self.run_cli('flows', 'search', '--cat', 'scanner'))
        out = self.run_cli('flows', 'search', 'fitness')
        self.assertLess(out.index('bigfit'), out.index('kindfit'))
        self.assertIn('No flow matches', self.run_cli('flows', 'search', 'zebra', code=1))

    def test_flows_get_and_img(self):
        self.assertIn('Kind Fit FLOW', self.run_cli('flows', 'get', 'https://stringers.io/flows/kindfit/'))
        self.assertIn('Did you mean: kindfit', self.run_cli('flows', 'get', 'kindfitt', code=2))
        path = os.path.join(self.dir, 'shot.jpg')
        self.run_cli('flows', 'img', 'kindfit', '5', '-o', path)
        with open(path, 'rb') as f:
            self.assertEqual(f.read(), JPG)
        self.assertIn('did not return an image', self.run_cli('flows', 'img', 'kindfit', '06', '-o', path, code=2))
        self.assertIn('No screenshot 07', self.run_cli('flows', 'img', 'kindfit', '07', '-o', path, code=2))
        with open(path, 'rb') as f:
            self.assertEqual(f.read(), JPG)

    def test_styles(self):
        out = self.run_cli('styles', 'search', 'schedule')
        self.assertIn('1 of 3 styles match "schedule"', out)
        self.assertIn('spine-still  [S · light (light+dark) · #1C1C1C]', out)
        self.assertIn('honeyglass-rings', self.run_cli('styles', 'search', '--skeleton', 'data-console', '--mode', 'dark', '--tier', 'A', '--material', 'glass'))
        self.assertIn('Unknown skeleton', self.run_cli('styles', 'search', '--skeleton', 'bogus', code=2))
        self.assertIn('# Spine Still DESIGN.md', self.run_cli('styles', 'get', 'spine-still'))
        design = os.path.join(self.dir, 'DESIGN.md')
        self.run_cli('styles', 'get', 'spine-still', '-o', design)
        self.assertIn('Did you mean: spine-still', self.run_cli('styles', 'get', 'spine-stil', '-o', design, code=2))
        with open(design, encoding='utf-8') as f:
            self.assertIn('# Spine Still', f.read())
        ref = os.path.join(self.dir, 'spine.jpg')
        self.assertIn('https://stringers.io/en/styles/?s=spine-still', self.run_cli('styles', 'ref', 'spine-still', '--lang', 'en', '-o', ref))
        with open(ref, 'rb') as f:
            self.assertEqual(f.read(), JPG + b'spine')
        quad_dir = os.path.join(self.dir, 'cinder-quad')
        self.assertIn('cinder-wall-cover.webp', self.run_cli('styles', 'ref', 'cinder-wall', '-o', quad_dir))
        self.assertTrue(os.path.isfile(os.path.join(quad_dir, 'cinder-wall-detail.webp')))
        sheet_dir = os.path.join(self.dir, 'sheet')
        sheet_out = self.run_cli('styles', 'sheet', 'spine-still,cinder-wall', '--no-png', '--lang', 'en', '-o', sheet_dir)
        self.assertIn('https://stringers.io/en/styles/?pick=spine-still,cinder-wall', sheet_out)
        self.assertTrue(os.path.isfile(os.path.join(sheet_dir, 'sheet.html')))
        self.assertTrue(os.path.isfile(os.path.join(sheet_dir, 'refs', 'spine-still.jpg')))
        self.assertTrue(os.path.isfile(os.path.join(sheet_dir, 'refs', 'cinder-wall-feed.webp')))
        with open(os.path.join(sheet_dir, 'sheet.html'), encoding='utf-8') as f:
            sheet_html = f.read()
        self.assertIn('cinder-wall', sheet_html)
        self.assertIn('data:image/webp;base64,', sheet_html)
        self.assertIn('Did you mean: cinder-wall', self.run_cli('styles', 'sheet', 'cinder-wal', code=2))

    def test_brands(self):
        self.assertIn('1. linear  Linear  [开发 & AI / Dev & AI]', self.run_cli('brands', 'search', 'linear'))
        self.assertIn('fly-io', self.run_cli('brands', 'search', 'fly'))
        self.assertIn('zh spec', self.run_cli('brands', 'get', 'linear'))
        self.assertIn('en spec', self.run_cli('brands', 'get', 'linear', '--lang', 'en'))
        self.assertIn('only spec', self.run_cli('brands', 'get', 'aesop', '--lang', 'en'))
        design = os.path.join(self.dir, 'DESIGN.md')
        self.run_cli('brands', 'get', 'linear', '-o', design)
        self.assertIn('Did you mean: linear', self.run_cli('brands', 'get', 'linearr', '-o', design, code=2))
        with open(design, encoding='utf-8') as f:
            self.assertEqual(f.read(), 'zh spec')
        for lang in ('zh', 'en'):
            path = os.path.join(self.dir, lang + '.jpg')
            self.run_cli('brands', 'ref', 'linear', '--lang', lang, '-o', path)
            with open(path, 'rb') as f:
                self.assertEqual(f.read(), JPG + lang.encode())

    def test_playbooks(self):
        self.assertIn('变现与付费墙 (1)', self.run_cli('playbooks', 'list'))
        for words in ('paywall', '硬墙软墙怎么选'):
            self.assertIn('1. hard-vs-soft', self.run_cli('playbooks', 'grep', words))
        self.run_cli('playbooks', 'grep', 'loads', code=1)
        digest = self.run_cli('playbooks', 'read', 'hard-vs-soft')
        self.assertIn('Ask at step 5.', digest)
        self.assertNotIn('Measure first.', digest)
        self.assertIn('  Pick the wall', digest)
        self.assertIn('https://stringers.io/playbooks/hard-vs-soft/', digest)
        self.assertIn('Measure first.', self.run_cli('playbooks', 'read', 'hard-vs-soft', '--section', 'steps'))
        self.assertIn('mentions it most', self.run_cli('playbooks', 'read', 'hard-vs-soft', '--section', 'retention'))
        self.run_cli('playbooks', 'read', 'hard-vs-soft', '--section', 'zebra', code=1)
        english = self.run_cli('playbooks', 'read', 'hard-vs-soft', '--full', '--lang', 'en')
        self.assertIn('English intro', english)
        self.assertIn('https://stringers.io/en/playbooks/hard-vs-soft/', english)

    def test_motion(self):
        out = self.run_cli('motion', 'search', 'orb', '--lang', 'en')
        self.assertIn('Living Orb', out)
        self.assertIn('https://stringers.io/en/motion/?m=orb', out)
        self.run_cli('motion', 'get', 'drum-roll', '--stack', 'swiftui,expo', '--max-line-len', '200', '-o', self.dir)
        for name in ('drum-roll.swift', 'drum-roll.tsx', 'drum-roll.webp'):
            self.assertTrue(os.path.isfile(os.path.join(self.dir, name)), name)
        self.assertNotIn('Expo source', self.run_cli('motion', 'get', 'orb', '-o', self.dir))

    def test_motion_no_gpu_uses_server_flag(self):
        self.assertEqual(self.cli.motion_profile({'slug': 'fireworks', 'category': 'feedback', 'tier': 'essential', 'uses_gpu': True}),
                         ('gpu/shader', 'widget'))
        self.assertEqual(self.cli.motion_profile({'slug': 'orb-metal-enum', 'category': 'shader', 'tier': 'editorial', 'uses_gpu': False}),
                         ('spring/geometry', 'showcase'))
        self.server.log.clear()
        self.run_cli('motion', 'search', '--no-gpu')
        self.assertTrue(any(p['body'].get('tool') == 'query_motions' and p['body']['args'].get('no_gpu') is True for p in self.posts()))

    def test_skills_search_reads_card_keywords_and_names_rejected_ones(self):
        out = self.run_cli('skills', 'search', '液态玻璃')
        self.assertIn('paper-shaders  [motion · Tier S · 2k★ · MIT]', out)
        self.assertNotIn('slide-maker', out)
        self.assertIn('slide-maker', self.run_cli('skills', 'search', '--cat', 'print'))
        self.assertIn('## Avoid', self.run_cli('skills', 'get', 'paper-shaders'))
        rejected = self.run_cli('skills', 'get', 'old-kit')
        self.assertIn('NOT recommended', rejected)
        self.assertNotIn('Other', rejected)
        self.run_cli('skills', 'get', 'made-up-skill', code=2)

    def test_skills_search_names_an_excluded_skill_however_it_is_spaced(self):
        for query in ('old-kit', 'is Old Kit any good', 'oldkit'):
            self.assertIn('! old-kit: ', self.run_cli('skills', 'search', query), query)
        self.assertNotIn('!', self.run_cli('skills', 'search', 'slides'))
        self.run_cli('skills', 'search', 'kitten', code=1)

    def test_skills_hard_limits(self):
        self.assertNotIn('paper-shaders', self.run_cli('skills', 'search', '--stack', 'vue'))
        self.assertIn('slide-maker', self.run_cli('skills', 'search', '--stack', 'vue'))
        self.assertIn('paper-shaders', self.run_cli('skills', 'search', '--stack', 'NextJS,tailwind'))
        self.run_cli('skills', 'search', '--stack', 'swiftui', code=1)
        self.assertNotIn('slide-maker', self.run_cli('skills', 'search', '--commercial'))
        self.assertNotIn('slide-maker', self.run_cli('skills', 'search', '--free'))
        self.assertNotIn('slide-maker', self.run_cli('skills', 'search', '--gpu60'))
        self.assertNotIn('paper-shaders', self.run_cli('skills', 'search', '--tier', 'a'))
        self.assertNotIn('paper-shaders', self.run_cli('skills', 'search', '--without', 'react'))
        self.run_cli('skills', 'search', '--tier', 'Z', code=2)

    def test_skills_get_takes_several_and_reports_the_unknown_one(self):
        out = self.run_cli('skills', 'get', 'paper-shaders,slide-maker', 'old-kit')
        for part in ('# Paper Shaders', '# Slide Maker', 'NOT recommended', 'archived'):
            self.assertIn(part, out)
        out = self.run_cli('skills', 'get', 'paper-shaders,slide-makr', code=2)
        self.assertIn('# Paper Shaders', out)
        self.assertIn('Did you mean: slide-maker?', out)

    def test_skills_excluded_lists_and_looks_up(self):
        out = self.run_cli('skills', 'excluded')
        self.assertIn('2 of 2 excluded', out)
        self.assertIn('- old-kit: archived', out)
        self.assertIn('为什么被排除: archived', self.run_cli('skills', 'excluded', 'old kit'))
        self.run_cli('skills', 'excluded', 'paper-shaders', code=1)

    def board(self, *argv, code=0):
        return self.run_cli('skills', 'board', '--title', '给 SaaS 做落地页', '--summary', '先装 #1，再叠 #2。', *argv, code=code)

    def test_skills_board_link_round_trips_every_field(self):
        reasons = ('理由 A：「引号」& 100% #1 a=b', 'reason B / with spaces?')
        out = self.board('--pick', 'slide-maker=' + reasons[0], '--pick', 'paper-shaders=' + reasons[1], '--tags', 'Next.js 15,React 19')
        url = out.splitlines()[0]
        self.assertTrue(url.startswith(self.cli.BASE + '/skills/?pick=slide-maker,paper-shaders&q='), url)
        self.assertRegex(url.split('?', 1)[1], r'^[A-Za-z0-9%&=,._~-]+$')
        fields = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query, strict_parsing=True)
        self.assertEqual(fields['w'][0].split('|'), list(reasons))
        self.assertEqual((fields['q'], fields['s'], fields['tags']), (['给 SaaS 做落地页'], ['先装 #1，再叠 #2。'], ['Next.js 15,React 19']))
        self.assertIn('#2 paper-shaders · Tier S · 2k★ · MIT', out)
        english = self.board('--pick', 'slide-maker=x', '--lang', 'en').splitlines()[0]
        self.assertTrue(english.startswith(self.cli.BASE + '/en/skills/?pick=slide-maker&q='), english)
        self.assertNotIn('tags=', english)
        facts = self.board('--pick', 'slide-maker=x', '--lang', 'en').split('\n\n', 1)[1]
        self.assertIn('bring your own API key', facts)
        self.assertEqual(self.cli.in_english('未检出(仓库根目录无标准 LICENSE,商用前须自查)'), 'no license file found')
        self.assertEqual(self.cli.in_english('AGPL-3.0(copyleft,商用须开源衍生作)'), 'AGPL-3.0')

    def test_skills_board_refuses_what_the_page_would_drop_or_cut(self):
        for picks, why in ((['old-kit=x'], 'was tested and excluded (archived)'), (['made-up=x'], 'No Skill "made-up"'),
                           (['slide-maker'], 'needs a reason'), (['slide-maker=a|b'], 'needs a reason'),
                           (['slide-maker=a', 'slide-maker=b'], 'picked twice'), (['slide-maker=' + 'x' * 141], '141 characters'),
                           (['slide-maker=x'] * 13, 'at most 12')):
            out = self.board(*[a for p in picks for a in ('--pick', p)], code=2)
            self.assertIn(why, out)
            self.assertNotIn('?pick=', out)
        self.assertIn('at most 6', self.board('--pick', 'slide-maker=x', '--tags', 'a,b,c,d,e,f,g', code=2))

    def test_pricing_search_benchmarks_and_categories(self):
        out = self.run_cli('pricing', 'search', 'fitness')
        self.assertIn('4 of 4 apps', out)
        self.assertIn('3 with explicit billing period', out)
        self.assertIn('Monthly  (n=  3): P25 $10.99 · Median $11.99 · P75 $13.49', out)
        self.assertIn('Annual   (n=  3): P25 $44.99 · Median $49.99 · P75 $54.99', out)
        self.assertIn('Annual/Monthly multiple (n=3): Median 4.0x', out)
        self.assertIn('Big Fit', out)
        self.assertIn('raw IAPs ($0.99–$9.99)', out)
        exp_only = self.run_cli('pricing', 'search', 'fitness', '--explicit-only')
        self.assertNotIn('Coin Fit', exp_only)
        cats = self.run_cli('pricing', 'categories')
        self.assertIn('健身', cats)
        self.assertIn('$11.99/mo · $49.99/yr', cats)


class TestLiveTools(CliCase):
    def sent(self, *argv):
        self.server.log.clear()
        self.assertIn('live answer', self.run_cli(*argv))
        return self.posts()[0]['body']['tool'], self.posts()[0]['body']['args']

    def test_ads(self):
        self.assertEqual(self.sent('ads', 'search', 'sleep', '--platform', 'tiktok', '--track', 'ads', '--boost-only', '--limit', '2'),
                         ('search_ad_plays', {'q': 'sleep', 'platform': 'tiktok', 'track': 'ads', 'boost_only': True,
                                              'limit': 2, 'lang': 'zh'}))
        self.assertEqual(self.sent('ads', 'get', 'o_9', '--lang', 'en'), ('get_ad_teardown', {'ad_id': 'o_9', 'lang': 'en'}))
        self.run_cli('ads', 'get', '../../x', code=2)

    def test_ad_teardown_reports_quota_cleanly_without_static_fallback(self):
        self.server.status = 429
        out = self.run_cli('ads', 'get', 'o_9', code=3)
        self.assertIn('start.html#key', out)
        self.assertEqual(self.gets(), [])

    def test_market_aliases_send_the_documented_tools_and_arguments(self):
        for argv, expected in (
            (('search', 'sleep sounds', '--rev-min', '1000', '--age-max', '365', '--small-team'),
             ('search_apps', {'query': 'sleep sounds', 'rev_min': 1000.0, 'age_max_days': 365, 'small_team': True})),
            (('list', '--category', 'x', '--sort', 'rev', '--limit', '4'), ('list_apps', {'category': 'x', 'sort': 'rev', 'limit': 4})),
            (('app', 'ios_1', '--sections', 'ads'), ('get_app', {'key': 'ios_1', 'sections': 'ads'})),
            (('waves', 'recipe'), ('list_waves', {'q': 'recipe'})),
            (('wave', 'ios_1'), ('get_wave', {'key': 'ios_1'})),
            (('early',), ('list_early_apps', {})),
            (('feed', '--day', '2026-12-24', '--offset', '40'), ('feed', {'day': '2026-12-24', 'offset': 40})),
            (('plays', '--case-q', 'reddit'), ('plays', {'case_q': 'reddit'})),
            (('reviews', 'ios_1,ios_2', 'ios_3', '--max-rating', '2'), ('get_reviews', {'keys': ['ios_1', 'ios_2', 'ios_3'], 'max_rating': 2})),
            (('compare', 'ios_1', 'ios_2'), ('compare_apps', {'keys': ['ios_1', 'ios_2']})),
            (('sql', 'select 1'), ('query_sql', {'sql': 'select 1'})),
            (('call', 'any_tool', '{"a": [1]}'), ('any_tool', {'a': [1]})),
        ):
            with self.subTest(argv=argv):
                self.assertEqual(self.sent('market', *argv), expected)

    def test_bad_json_is_caught_before_any_call(self):
        self.assertIn('not valid JSON', self.run_cli('market', 'call', 'feed', '{bad', code=2))
        self.run_cli('market', 'call', 'feed', '[1]', code=2)
        self.assertEqual(self.posts(), [])

    def test_an_argument_error_shows_the_servers_own_hint(self):
        self.server.status, self.server.answer = 400, '没有参数 zzz。能用的:day、q'
        self.assertIn('能用的:day、q', self.run_cli('market', 'call', 'feed', '{"zzz":1}', code=2))


if __name__ == '__main__':
    unittest.main()
