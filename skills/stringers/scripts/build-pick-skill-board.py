#!/usr/bin/env python3
"""Build a clean, self-contained /pick-skill shortlist board matching waves-report.py's calm warm-paper aesthetic.

    python3 build-pick-skill-board.py /tmp/stringers-pick-skill/board.json [--no-open]
    python3 build-pick-skill-board.py /tmp/stringers-pick-skill/board.json -o /tmp/stringers-pick-skill/board

Validates every slug against Stringers' tested library (`skills-cards.tar.gz`), hydrates real
metadata (tier, stars, license, stack, flags, repo, install line) and with/without comparisons
(screenshots, 60fps videos, angle captions), writes a single HTML file, and opens it on desktop
(off with --no-open, STRINGERS_NO_OPEN=1, or CI).
"""
import argparse
import hashlib
import html as html_mod
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import time
import urllib.parse
import urllib.request

BASE = 'https://stringers.io'
SKILLS_BASE = BASE + '/skills/'
CACHE_TTL = 24 * 3600
MAX_PICKS = 12

STRINGS = {
    'zh': {
        'html_lang': 'zh-CN',
        'brand_sub': '设计 Skill 选品',
        'browse_all': '逛全部 {total} 个',
        'heading': '设计 Skill 精选',
        'meta_count': '从 {total} 个同题实测 Skill 中精选 {count} 个',
        'meta_matched': '从 {total} 个实测 Skill 中命中 {matched} 个 · 精选 {count} 个',
        'summary_title': '怎么选',
        'first_pick': '建议先装',
        'gpu60': '60fps 实录',
        'with_skill': '装上 Skill',
        'without_skill': '未用 Skill',
        'joined_label': '同屏对照实测',
        'sync_play': '同步播放',
        'sync_pause': '暂停',
        'why_title': '为什么值得试',
        'review_btn': '评测页',
        'copy_btn': '复制给 Agent',
        'copied_btn': '已复制',
        'toast_tpl': '已复制，直接粘贴给你的 Agent 安装并试跑 {name}',
        'prompt_fallback': '浏览器没让复制，请手动复制这句话：',
        'default_cmd_tpl': '把 #{n} {name}（slug: {slug}）装到当前项目里，装完后先拿项目里一小块真实页面试跑一下看效果。',
        'no_media': '暂无装前/装后截图，结论来自 Stringers 同题实测评测卡。',
        'foot': '以上为只读选品，当前项目尚未安装任何 Skill 或改动代码。选定后只按项目级安装，试完不顺手随时可删。',
        'gallery_base': 'https://stringers.io/skills/',
        'close': '关闭',
        'prev': '上一张',
        'next': '下一张',
        'img_broken': '图片未加载',
    },
    'en': {
        'html_lang': 'en',
        'brand_sub': 'Design Skill Shortlist',
        'browse_all': 'All {total} Skills',
        'heading': 'Design Skills worth trying',
        'meta_count': '{count} shortlisted from {total} tested on the same brief',
        'meta_matched': '{matched} matched out of {total} tested · {count} shortlisted',
        'summary_title': 'How to pick',
        'first_pick': 'Start here',
        'gpu60': '60fps',
        'with_skill': 'With Skill',
        'without_skill': 'Without Skill',
        'joined_label': 'Side-by-side capture',
        'sync_play': 'Play in sync',
        'sync_pause': 'Pause',
        'why_title': 'Why it is worth a look',
        'review_btn': 'Review',
        'copy_btn': 'Copy for Agent',
        'copied_btn': 'Copied',
        'toast_tpl': 'Copied — paste back to your Agent to install and try {name}',
        'prompt_fallback': 'Clipboard unavailable. Copy this line manually:',
        'default_cmd_tpl': 'Install #{n} {name} (slug: {slug}) into this project, then try it on one small real slice to see how it holds up.',
        'no_media': 'No visual diff capture published yet; grounded in the Stringers test card.',
        'foot': 'Read-only shortlist — nothing is installed and no project file changed yet. Only the one you pick gets installed into this project.',
        'gallery_base': 'https://stringers.io/en/skills/',
        'close': 'Close',
        'prev': 'Prev',
        'next': 'Next',
        'img_broken': 'Image unavailable',
    },
}

BRAND_SVG = (
    '<svg class="logo" viewBox="0 0 200 200" aria-hidden="true">'
    '<rect width="200" height="200" rx="45" fill="#0A0A0B"/>'
    '<g transform="translate(89.93,146.1) scale(1.12)">'
    '<path fill="#fff" d="M1.15 1.44Q-9.19 1.44 -15.85 -1.36Q-22.51 -4.15 -25.91 -9.05Q-29.3 -13.94 '
    '-29.78 -20.26L-11.52 -20.9Q-10.7 -16.3 -7.79 -13.81Q-4.87 -11.33 1.22 -11.33Q6.05 -11.33 '
    '8.58 -12.92Q11.11 -14.52 11.11 -17.76Q11.11 -19.78 10.15 -21.1Q9.19 -22.42 6.44 -23.42'
    'Q3.7 -24.43 -1.63 -25.34Q-11.74 -27.1 -17.46 -29.54Q-23.18 -31.99 -25.51 -35.77'
    'Q-27.84 -39.55 -27.84 -45.17Q-27.84 -54.41 -20.64 -60.08Q-13.44 -65.76 0.82 -65.76'
    'Q10.51 -65.76 16.72 -62.86Q22.92 -59.95 26.11 -54.95Q29.3 -49.94 29.76 -43.63L11.71 -42.91'
    'Q11.62 -45.91 10.38 -48.19Q9.14 -50.47 6.74 -51.73Q4.34 -52.99 0.58 -52.99Q-4.18 -52.99 '
    '-6.73 -51.04Q-9.29 -49.08 -9.29 -45.79Q-9.29 -43.46 -8.24 -41.95Q-7.2 -40.44 -4.63 -39.5'
    'Q-2.06 -38.57 2.3 -37.9Q12.46 -36.48 18.46 -33.94Q24.46 -31.39 27.06 -27.49Q29.66 -23.59 '
    '29.66 -18.05Q29.66 -8.64 22.02 -3.6Q14.38 1.44 1.15 1.44Z"/>'
    '<circle cx="34.76" cy="-70.76" r="13" fill="#12B76A"/></g></svg>'
)

CSS = r"""
:root{
  color-scheme:light;
  --bg:#faf9f5;--card:#ffffff;--panel:#f7f5ef;--ink:#121211;--ink2:#4a4945;--ink3:#84827b;--body:#353430;
  --line:#e5e2d9;--line-hi:#bfbaad;--pri:#121211;--pri-hi:#33322e;
  --up:#0d7a53;--up-bg:rgba(13,122,83,.09);--mint:#f0f6f1;
  --warn:#9a4c0b;--warn-bg:#fbf5ec;
  --sh:0 1px 2px rgba(18,18,17,.04),0 10px 26px -18px rgba(18,18,17,.2);
  --sans:-apple-system,BlinkMacSystemFont,"SF Pro Display","SF Pro Text","Inter","Segoe UI","PingFang SC","Hiragino Sans GB","Noto Sans CJK SC","Source Han Sans SC",sans-serif;
  --mono:ui-monospace,"SF Mono",SFMono-Regular,Menlo,Consolas,monospace;
  --ease:cubic-bezier(.2,.7,.2,1);--top:56px;--w:900px;--pad:32px;
}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:var(--bg);color:var(--ink);font-family:var(--sans);-webkit-font-smoothing:antialiased;overflow-x:clip;-webkit-text-size-adjust:100%}
html{scroll-behavior:smooth;scroll-padding-top:72px}
a{color:inherit;text-decoration:none}
button{font:inherit;color:inherit;cursor:pointer;border:0;background:none;-webkit-tap-highlight-color:transparent}
svg{width:14px;height:14px;flex:none;display:block;fill:none;stroke:currentColor;stroke-linecap:round;stroke-linejoin:round}
[hidden]{display:none!important}:focus-visible{outline:2px solid var(--up);outline-offset:2px}

/* Sticky top bar matching waves-report.py & early-birds-report.py */
.top{position:sticky;top:0;z-index:80;background:rgba(250,249,245,.96);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);border-bottom:1px solid var(--line)}
.top>div,.wrap{max-width:calc(var(--w) + 64px);margin:0 auto;padding-left:32px;padding-right:32px}
.top>div{height:calc(var(--top) - 1px);display:flex;align-items:center;justify-content:space-between;gap:16px}
.brand{min-width:0;display:flex;align-items:center;gap:8px;font-size:13px;font-weight:600;white-space:nowrap}
.logo{width:26px;height:26px;stroke:none}
.brand em{font-style:normal;color:var(--ink3);font-weight:400}
.brand span{font-weight:500;color:var(--ink2)}
.hbtn{display:inline-flex;align-items:center;gap:6px;height:34px;padding:0 13px;border-radius:999px;background:rgba(255,255,255,.86);box-shadow:inset 0 0 0 1px var(--line);font-size:12.5px;font-weight:600;color:var(--ink2);white-space:nowrap;transition:box-shadow .18s,color .18s}
.hbtn:hover{box-shadow:inset 0 0 0 1px var(--line-hi);color:var(--ink)}
.hbtn svg{width:11px;height:11px;color:var(--ink3)}

.wrap{padding-top:36px;padding-bottom:64px}
.hd h1{font-size:32px;line-height:1.28;font-weight:750;letter-spacing:-.02em;text-wrap:balance}
.hd-meta{display:flex;flex-wrap:wrap;margin-top:6px;font-size:13.5px;line-height:1.6;color:var(--ink3);font-variant-numeric:tabular-nums}
.hd-meta span:not(:last-child)::after{content:"·";margin:0 8px}

/* Single clean guide card (summary + quick jump pills) */
.intro{margin-top:22px;padding:20px 24px 22px;border-radius:18px;background:var(--card);border:1px solid var(--line);box-shadow:var(--sh)}
.intro h2{margin-bottom:8px;font-size:15px;line-height:1.45;font-weight:700}
.intro p{font-size:14.5px;line-height:1.78;color:var(--body);text-wrap:pretty}
.jump{display:flex;flex-wrap:wrap;gap:7px;margin-top:14px}
.jump a{display:inline-flex;align-items:center;gap:6px;min-height:30px;padding:3px 12px;border-radius:999px;background:var(--panel);box-shadow:inset 0 0 0 1px var(--line);font-size:12.5px;font-weight:600;transition:box-shadow .15s}
.jump a:hover{box-shadow:inset 0 0 0 1px var(--line-hi)}
.jump b{font-weight:700;color:var(--ink3);font-variant-numeric:tabular-nums}

/* Cards list */
.cards{display:flex;flex-direction:column;gap:22px;margin-top:28px}
.card{padding:var(--pad);border-radius:18px;background:var(--card);border:1px solid var(--line);box-shadow:var(--sh);scroll-margin-top:72px}

.card-h{display:flex;align-items:flex-start;justify-content:space-between;gap:16px}
.card-t{flex:1;min-width:0}
.nm{display:flex;align-items:center;flex-wrap:wrap;gap:6px 10px}
.nm .idx{font:650 13px/1 var(--mono);color:var(--ink3)}
.nm h2{font-size:20px;line-height:1.35;font-weight:720;letter-spacing:-.015em}
.nm .rec{padding:0 8px;border-radius:6px;background:var(--up-bg);color:var(--up);font-size:12px;line-height:22px;font-weight:650}
.nm .warn-flag{padding:0 7px;border-radius:6px;background:var(--warn-bg);color:var(--warn);font-size:11.5px;line-height:22px;font-weight:600}
.hook{margin-top:4px;font-size:14.5px;line-height:1.6;color:var(--ink2);text-wrap:pretty}
.ms{display:flex;flex-wrap:wrap;gap:0 18px;margin-top:8px;font-size:12.5px;line-height:1.6;color:var(--ink3);font-variant-numeric:tabular-nums}
.ms span{position:relative;white-space:nowrap}
.ms span+span::before{content:"·";position:absolute;left:-18px;width:18px;text-align:center;color:var(--line-hi)}
.ms b{font-weight:600;color:var(--ink2)}

.acts{flex:none;display:flex;gap:8px;align-items:center}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;height:36px;padding:0 15px;border-radius:999px;font-size:13px;font-weight:600;white-space:nowrap;transition:background .18s,color .18s,box-shadow .18s,transform .15s}
.btn:active{transform:scale(.97)}
.btn.line{background:var(--card);color:var(--ink2);box-shadow:inset 0 0 0 1px var(--line)}
.btn.line:hover{box-shadow:inset 0 0 0 1px var(--line-hi);color:var(--ink)}
.btn.line svg{width:11px;height:11px;color:var(--ink3)}
.btn.copy{background:var(--pri);color:#fff}
.btn.copy:hover{background:var(--pri-hi)}
.btn.copy.done,.btn.copy.done:hover{background:var(--up);color:#fff}

/* Clean frameless comparison media (zero nested box-in-box) */
.media{margin-top:20px}
.media-top{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:8px;font-size:12.5px;color:var(--ink3)}
.media-top b{font-weight:600;color:var(--ink2)}
.sbtn{display:inline-flex;align-items:center;gap:5px;height:28px;padding:0 11px;border-radius:999px;background:var(--panel);box-shadow:inset 0 0 0 1px var(--line);font-size:12px;font-weight:600;color:var(--ink);transition:box-shadow .15s}
.sbtn:hover{box-shadow:inset 0 0 0 1px var(--line-hi)}
.sbtn svg{width:11px;height:11px}

.pair{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.pair.single{grid-template-columns:1fr}
.shot{position:relative;border-radius:12px;overflow:hidden;background:#161615;border:1px solid var(--line);aspect-ratio:16/10}
.shot.portrait{aspect-ratio:9/14;max-height:420px;width:100%}
.shot.joined{aspect-ratio:16/9}
.shot.img-btn{display:block;width:100%;padding:0;cursor:zoom-in}
.shot img,.shot video{display:block;width:100%;height:100%;object-fit:cover;object-position:top center}
.shot.portrait video,.shot.portrait img,.shot.joined img,.shot.joined video{object-fit:contain;object-position:center}
.shot.bad img{visibility:hidden}
.shot.bad::after{content:attr(data-err);position:absolute;inset:0;display:grid;place-items:center;font-size:12px;color:#b8b5ad;background:#1c1b19}
.chip{position:absolute;left:10px;top:10px;z-index:2;display:inline-flex;align-items:center;gap:5px;padding:3px 9px;border-radius:999px;background:rgba(18,18,17,.74);-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px);color:#fff;font-size:11.5px;font-weight:600;pointer-events:none}
.chip i{width:6px;height:6px;border-radius:50%;background:#a8a59d}
.chip.on{background:rgba(13,122,83,.88)}
.chip.on i{background:#86efac}

.text-pair{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.text-pane{padding:14px 16px;border-radius:12px;background:var(--panel);border:1px solid var(--line);font-size:13.5px;line-height:1.7;color:var(--body)}
.text-pane b{display:block;margin-bottom:6px;font-size:12px;color:var(--ink3)}
.text-pane.on b{color:var(--up)}

.cap{margin-top:9px;font-size:13px;line-height:1.6;color:var(--ink3);text-wrap:pretty}
.cap b{font-weight:600;color:var(--ink2)}
.no-media{margin-top:16px;padding:12px 16px;border-radius:10px;background:var(--panel);font-size:13px;color:var(--ink3)}

/* Natural flowing recommendation block (matches waves-report.py .me) */
.me{margin-top:20px;padding:18px 22px 20px;border-radius:14px;background:var(--mint)}
.me h3{font-size:13.5px;line-height:1.5;font-weight:700;color:var(--up)}
.me p{margin-top:8px;font-size:15px;line-height:1.85;color:var(--body);text-wrap:pretty}
.me p+p{margin-top:10px}

.card-ft{margin-top:14px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;font-size:12px;color:var(--ink3)}
.card-ft code{font-family:var(--mono);font-size:11.5px;color:var(--ink2);background:var(--panel);padding:2px 7px;border-radius:5px;word-break:break-all}
.card-ft a{color:var(--ink3);white-space:nowrap}
.card-ft a:hover{color:var(--ink);text-decoration:underline}

.ft{margin-top:44px;padding-top:18px;border-top:1px solid var(--line);display:flex;align-items:baseline;justify-content:space-between;gap:16px;flex-wrap:wrap;font-size:12.5px;line-height:1.7;color:var(--ink3)}
.ft a{color:var(--up);font-weight:550;white-space:nowrap}
.ft a:hover{text-decoration:underline}

/* Lightbox */
dialog.lb{margin:auto;padding:0;border:0;width:min(1160px,calc(100vw - 32px));max-height:calc(100dvh - 32px);border-radius:20px;background:var(--card);color:var(--ink);box-shadow:0 32px 80px -24px rgba(0,0,0,.45);overflow:hidden}
dialog.lb::backdrop{background:rgba(18,18,17,.68);-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px)}
dialog.lb[open]{display:flex;flex-direction:column}
.lb-hd{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 16px;border-bottom:1px solid var(--line);background:var(--bg)}
.lb-cap{font-size:13.5px;font-weight:650}
.lb-ctl{display:flex;gap:8px}
.lb-body{padding:14px;overflow:auto;background:#141413;display:grid;place-items:center}
.lb-body img{max-width:100%;max-height:calc(100dvh - 120px);object-fit:contain;border-radius:8px}

.toast{position:fixed;left:0;right:0;top:calc((var(--top) - 42px)/2);margin:0 auto;z-index:200;display:flex;align-items:center;gap:10px;width:max-content;max-width:calc(100vw - 32px);min-height:40px;padding:8px 16px 8px 10px;border-radius:999px;background:var(--pri);color:#fff;font-size:13px;font-weight:600;box-shadow:0 12px 28px -12px rgba(18,18,17,.45);transform:translateY(-10px) scale(.96);opacity:0;pointer-events:none;transition:transform .28s var(--ease),opacity .2s}
.toast.on{transform:none;opacity:1}
.toast i{flex:none;display:grid;place-items:center;width:22px;height:22px;border-radius:50%;background:#fff;color:var(--ink)}
.toast svg{width:12px;height:12px}

@media(max-width:860px){
  .top>div,.wrap{padding-left:16px;padding-right:16px}
  .wrap{padding-top:24px}
}
@media(max-width:640px){
  :root{--top:52px;--pad:18px}
  .hd h1{font-size:25px}
  .card-h{flex-wrap:wrap;gap:12px}
  .acts{width:100%}
  .acts .btn{flex:1}
  .pair,.text-pair{grid-template-columns:1fr}
  .me{padding:15px 16px}
  .me p{font-size:14.5px}
}
@media(prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
"""


def cache_dir():
    return os.environ.get('STRINGERS_CACHE_DIR', '/tmp/stringers-cache')


def fetch_cached(url, refresh=False, timeout=20):
    os.makedirs(cache_dir(), exist_ok=True)
    key = hashlib.sha256(url.encode('utf-8')).hexdigest()[:16]
    ext = '.gz' if url.endswith('.gz') else '.cache'
    path = os.path.join(cache_dir(), f'pick-skill-{key}{ext}')
    if not refresh and os.path.isfile(path) and (time.time() - os.path.getmtime(path)) < CACHE_TTL:
        with open(path, 'rb') as f:
            return f.read()
    req = urllib.request.Request(url, headers={'User-Agent': 'stringers-pick-skill-board/2'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    tmp = path + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(data)
    os.replace(tmp, path)
    return data


def read_tsv(text):
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        return []
    head = lines[0].split('\t')
    rows = []
    for ln in lines[1:]:
        parts = ln.split('\t')
        parts += [''] * max(0, len(head) - len(parts))
        rows.append(dict(zip(head, parts)))
    return rows


def card_line(card, label):
    m = re.search(r'^- %s:\s*(.+)$' % re.escape(label), card, re.M)
    return m.group(1).strip() if m else ''


def card_title(card, slug):
    first = card.splitlines()[0].strip() if card else ''
    m = re.match(r'^#\s+(.+?)\s*\(`[^`]+`\)\s*$', first)
    return m.group(1).strip() if m else (first.lstrip('# ').strip() or slug)


def card_license(card, row):
    lic = str(row.get('license') or '').strip()
    if lic:
        return lic
    m = re.search(r'License:\s*([^|\n]+)', card)
    return m.group(1).strip() if m else ''


def card_flags(card, row):
    fl = str(row.get('flags') or '').strip()
    return fl or card_line(card, 'Flags')


def parse_excluded(text):
    entries = {}
    for block in re.split(r'(?=^#{2,3} )', text, flags=re.M):
        if not re.match(r'^#{2,3} ', block):
            continue
        first = block.splitlines()[0]
        m = re.search(r'`([a-z0-9][a-z0-9-]*)`', first)
        if not m:
            continue
        slug = m.group(1)
        name = re.sub(r'^#{2,3}\s+', '', first)
        name = re.sub(r'\s*\(`[^`]+`\).*$', '', name).strip() or slug
        stars, reason, verdict = '', '', ''
        for ln in block.splitlines()[1:]:
            s = ln.strip()
            ms = re.search(r'Stars:\s*([^|]+)', s)
            if ms and not stars:
                stars = ms.group(1).strip()
            if s.startswith('- '):
                if any(k in s for k in ('为什么被排除', '排除原因', '原因', 'Reason')):
                    reason = re.sub(r'^-\s*(?:为什么被排除|排除原因|原因|Reason)[:：]\s*', '', s)
                elif '实测定论' in s or 'Verdict' in s:
                    verdict = re.sub(r'^-\s*(?:实测定论|Verdict)[:：]\s*', '', s)
                elif not reason:
                    reason = s[2:].strip()
        entries[slug] = {'slug': slug, 'name': name, 'stars': stars, 'reason': reason or verdict}
    return entries


def load_skills_library(tar_path=None, refresh=False):
    if tar_path:
        with open(tar_path, 'rb') as f:
            raw = f.read()
    else:
        shared = os.path.join(cache_dir(), 'skills_data_skills-cards.tar.gz')
        if not refresh and os.path.isfile(shared) and (time.time() - os.path.getmtime(shared)) < CACHE_TTL:
            with open(shared, 'rb') as f:
                raw = f.read()
        else:
            raw = fetch_cached(BASE + '/skills/data/skills-cards.tar.gz', refresh=refresh)
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as tar:
        files = {re.sub(r'^\./', '', m.name): tar.extractfile(m).read().decode('utf-8', 'replace')
                 for m in tar if m.isfile()}
    by_slug = {}
    for row in read_tsv(files.get('index.tsv', '')):
        slug = row.get('slug', '').strip()
        if not slug:
            continue
        card = files.get(f'cards/{slug}.md', '')
        row['card'] = card
        row['name'] = card_title(card, slug)
        row['license'] = card_license(card, row)
        row['flags'] = card_flags(card, row)
        row['repo'] = card_line(card, 'Repo')
        row['install'] = card_line(card, 'Install')
        by_slug[slug] = row
    return by_slug, parse_excluded(files.get('excluded.md', ''))


def load_pairs_catalog(lang='zh', pairs_path=None, refresh=False, no_media=False):
    if no_media:
        return {}
    if pairs_path:
        with open(pairs_path, encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    try:
        page_url = BASE + ('/en/skills/' if lang == 'en' else '/skills/')
        page_html = fetch_cached(page_url, refresh=refresh, timeout=15).decode('utf-8', 'replace')
        tag = 'en' if lang == 'en' else 'zh'
        m = re.search(rf'catalog-{tag}\.[0-9a-f]+\.js', page_html) or re.search(r'catalog-zh\.[0-9a-f]+\.js', page_html)
        if not m:
            return {}
        js = fetch_cached(f'{BASE}/skills/data/{m.group(0)}', refresh=refresh, timeout=20).decode('utf-8', 'replace')
        idx = js.find('const PAIRS=')
        if idx < 0:
            return {}
        pairs, _ = json.JSONDecoder().raw_decode(js, idx + len('const PAIRS='))
        return pairs if isinstance(pairs, dict) else {}
    except Exception:
        return {}


def resolve_media_url(val):
    if not isinstance(val, str):
        return ''
    s = val.strip()
    if s.startswith(('http://', 'https://', 'data:')):
        return s
    if s.startswith(('/', './')):
        return urllib.parse.urljoin(SKILLS_BASE, s)
    return ''


def resolve_image_url(*vals):
    for v in vals:
        u = resolve_media_url(v)
        if u and not u.split('?', 1)[0].split('#', 1)[0].lower().endswith(('.mp4', '.webm', '.mov')):
            return u
    return ''


def fmt_stars(val):
    s = str(val or '').strip().replace('★', '').strip()
    if not s or s.lower().endswith('k'):
        return s
    try:
        n = int(s)
        return f'{n / 1000:.1f}k' if n >= 1000 else str(n)
    except ValueError:
        return s


def why_paragraphs(opt, row):
    """Turn natural `why` prose (or legacy `reasons`/`pitfall` fields) into clean paragraphs."""
    why = opt.get('why')
    if isinstance(why, str) and why.strip():
        paras = [p.strip() for p in re.split(r'\n\s*\n', why.strip()) if p.strip()]
    elif isinstance(why, list):
        paras = []
        for item in why:
            if isinstance(item, dict):
                t, b = str(item.get('title') or '').strip(), str(item.get('body') or item.get('text') or '').strip()
                paras.append(f'{t}：{b}' if (t and b) else (t or b))
            elif isinstance(item, str) and item.strip():
                paras.append(item.strip())
    else:
        paras = []
        raw = opt.get('reasons')
        if isinstance(raw, list):
            for item in raw:
                if isinstance(item, dict):
                    t, b = str(item.get('title') or '').strip(), str(item.get('body') or item.get('text') or '').strip()
                    paras.append(f'{t}：{b}' if (t and b) else (t or b))
                elif isinstance(item, str) and item.strip():
                    paras.append(item.strip())
        elif isinstance(opt.get('reason'), str) and opt['reason'].strip():
            paras.append(opt['reason'].strip())
    pitfall = str(opt.get('pitfall') or opt.get('avoid') or '').strip()
    if pitfall and not any(pitfall in p for p in paras):
        paras.append(pitfall)
    if not paras and row.get('summary'):
        paras.append(str(row['summary']).strip())
    return paras


def render_media(idx, name, pair, S):
    esc = html_mod.escape
    if not isinstance(pair, dict) or not pair:
        return f'<div class="no-media">{esc(S["no_media"])}</div>'

    variant = str(pair.get('variant') or '').upper()
    fmt = str(pair.get('format') or '').lower()
    shape = str(pair.get('shape') or '').lower()
    labels = pair.get('labels') if isinstance(pair.get('labels'), list) else []
    lbl_on = str(labels[0]).strip() if len(labels) >= 1 and str(labels[0]).strip() else S['with_skill']
    lbl_off = str(labels[1]).strip() if len(labels) >= 2 and str(labels[1]).strip() else S['without_skill']
    angle = pair.get('angle') if isinstance(pair.get('angle'), list) else []

    on_clip = resolve_media_url(pair.get('onClip'))
    off_clip = resolve_media_url(pair.get('offClip'))
    on_img = resolve_image_url(pair.get('on'), pair.get('onOrig'))
    off_img = resolve_image_url(pair.get('off'), pair.get('offOrig'))
    joined = resolve_media_url(pair.get('joined'))
    portrait_cls = ' portrait' if shape == 'portrait' else ''

    top_right = ''
    grid_html = ''

    if variant == 'JOIN' and joined:
        if fmt == 'vid' or joined.lower().endswith(('.mp4', '.webm')):
            vsrc = joined + ('#t=0.5' if '#' not in joined else '')
            grid_html = (
                f'<div class="pair single" data-sync-group="sync-{idx}"><div class="shot joined">'
                f'<span class="chip on"><i></i>{esc(S["joined_label"])}</span>'
                f'<video src="{esc(vsrc)}" controls playsinline muted loop preload="metadata"></video>'
                '</div></div>'
            )
        else:
            grid_html = (
                '<div class="pair single">'
                f'<button type="button" class="shot joined img-btn" data-lb-group="g-{idx}" data-lb-idx="0" data-lb-src="{esc(joined)}" data-lb-cap="{esc(name + " · " + S["joined_label"])}" data-err="{esc(S["img_broken"])}">'
                f'<span class="chip on"><i></i>{esc(S["joined_label"])}</span>'
                f'<img src="{esc(joined)}" alt="{esc(name)}" loading="lazy" decoding="async">'
                '</button></div>'
            )
    elif fmt == 'text' and isinstance(pair.get('on'), str) and isinstance(pair.get('off'), str):
        grid_html = (
            '<div class="text-pair">'
            f'<div class="text-pane on"><b>{esc(lbl_on)}</b>{esc(pair["on"])}</div>'
            f'<div class="text-pane"><b>{esc(lbl_off)}</b>{esc(pair["off"])}</div>'
            '</div>'
        )
    elif on_clip and off_clip:
        top_right = (
            f'<button type="button" class="sbtn sync-btn" data-sync="sync-{idx}" data-state="paused">'
            '<svg viewBox="0 0 16 16" aria-hidden="true"><polygon points="4,2.5 13,8 4,13.5" fill="currentColor" stroke="none"/></svg>'
            f'<span>{esc(S["sync_play"])}</span></button>'
        )
        p_on = f' poster="{esc(on_img)}"' if on_img else ''
        p_off = f' poster="{esc(off_img)}"' if off_img else ''
        src_on = on_clip if (on_img or '#' in on_clip) else (on_clip + '#t=0.5')
        src_off = off_clip if (off_img or '#' in off_clip) else (off_clip + '#t=0.5')
        grid_html = (
            f'<div class="pair" data-sync-group="sync-{idx}">'
            f'<div class="shot{portrait_cls}"><span class="chip on"><i></i>{esc(lbl_on)}</span>'
            f'<video src="{esc(src_on)}"{p_on} controls playsinline muted loop preload="metadata"></video></div>'
            f'<div class="shot{portrait_cls}"><span class="chip"><i></i>{esc(lbl_off)}</span>'
            f'<video src="{esc(src_off)}"{p_off} controls playsinline muted loop preload="metadata"></video></div>'
            '</div>'
        )
    elif on_img and off_img:
        grid_html = (
            '<div class="pair">'
            f'<button type="button" class="shot{portrait_cls} img-btn" data-lb-group="g-{idx}" data-lb-idx="0" data-lb-src="{esc(on_img)}" data-lb-cap="{esc(name + " · " + lbl_on)}" data-err="{esc(S["img_broken"])}">'
            f'<span class="chip on"><i></i>{esc(lbl_on)}</span>'
            f'<img src="{esc(on_img)}" alt="{esc(name + " - " + lbl_on)}" loading="lazy" decoding="async"></button>'
            f'<button type="button" class="shot{portrait_cls} img-btn" data-lb-group="g-{idx}" data-lb-idx="1" data-lb-src="{esc(off_img)}" data-lb-cap="{esc(name + " · " + lbl_off)}" data-err="{esc(S["img_broken"])}">'
            f'<span class="chip"><i></i>{esc(lbl_off)}</span>'
            f'<img src="{esc(off_img)}" alt="{esc(name + " - " + lbl_off)}" loading="lazy" decoding="async"></button>'
            '</div>'
        )
    else:
        return f'<div class="no-media">{esc(S["no_media"])}</div>'

    brief = str(angle[0]).strip() if len(angle) >= 1 and angle[0] else ''
    diff_bits = []
    if variant == 'JOIN':
        if len(angle) >= 2 and angle[1]:
            diff_bits.append(str(angle[1]).strip())
    else:
        if len(angle) >= 4 and angle[3]:
            diff_bits.append(str(angle[3]).strip())
        elif len(angle) >= 2 and angle[1]:
            diff_bits.append(str(angle[1]).strip())
    if len(angle) >= 5 and angle[4] and variant != 'JOIN':
        diff_bits.append(str(angle[4]).strip())

    top_bar = ''
    if brief or top_right:
        top_bar = f'<div class="media-top"><span>{("<b>" + esc(brief) + "</b>") if brief else ""}</span>{top_right}</div>'
    cap_html = f'<p class="cap">{esc(" · ".join(diff_bits))}</p>' if diff_bits else ''
    return f'<div class="media">{top_bar}{grid_html}{cap_html}</div>'


def render_board(manifest, library, excluded, pairs):
    esc = html_mod.escape
    lang = 'en' if str(manifest.get('lang', 'zh')).lower().startswith('en') else 'zh'
    S = STRINGS[lang]

    raw_picks = manifest.get('picks') if manifest.get('picks') is not None else manifest.get('options')
    if not isinstance(raw_picks, list) or not raw_picks:
        raise ValueError('board.json must contain a non-empty "picks" (or "options") list')
    if len(raw_picks) > MAX_PICKS:
        raise ValueError(f'At most {MAX_PICKS} picks are supported (got {len(raw_picks)})')

    seen = set()
    validated = []
    for i, opt in enumerate(raw_picks, 1):
        if not isinstance(opt, dict):
            raise ValueError(f'Pick #{i} must be a JSON object')
        slug = str(opt.get('slug') or '').strip().lower()
        if not slug:
            raise ValueError(f'Pick #{i} is missing "slug"')
        if slug in seen:
            raise ValueError(f'Duplicate slug in picks: {slug}')
        if slug in excluded:
            raise ValueError(f'Skill "{slug}" is on the excluded list — do not include it in picks')
        if slug not in library:
            raise ValueError(f'Unknown skill slug "{slug}" (not found in tested Stringers library)')
        seen.add(slug)
        validated.append((opt, library[slug]))

    total_tested = len(library) + len(excluded)
    query = str(manifest.get('query') or manifest.get('topic') or manifest.get('project') or manifest.get('app') or '').strip()
    title = str(manifest.get('title') or S['heading']).strip()
    summary = str(manifest.get('summary') or '').strip()
    filters = [str(x).strip() for x in (manifest.get('filters') or manifest.get('tags') or []) if str(x).strip()]
    matched = manifest.get('matched')
    footnote = str(manifest.get('footnote') or S['foot']).strip()

    meta_parts = []
    if query:
        meta_parts.append(query)
    if isinstance(matched, int) and matched > 0:
        meta_parts.append(S['meta_matched'].format(total=total_tested, matched=matched, count=len(validated)))
    else:
        meta_parts.append(S['meta_count'].format(total=total_tested, count=len(validated)))
    meta_parts.extend(filters[:4])

    jump_links = ''.join(
        f'<a href="#pick-{i}"><b>{i:02d}</b>{esc(str(o.get("name") or r["name"]))}</a>'
        for i, (o, r) in enumerate(validated, 1)
    )
    intro_html = ''
    if summary or jump_links:
        intro_html = (
            '<section class="intro">'
            + (f'<h2>{esc(S["summary_title"])}</h2><p>{esc(summary)}</p>' if summary else '')
            + (f'<div class="jump">{jump_links}</div>' if jump_links else '')
            + '</section>'
        )

    out_svg = '<svg viewBox="0 0 16 16" aria-hidden="true"><path stroke-width="1.8" d="M4 12 12 4M5.5 4H12v6.5"/></svg>'
    copy_svg = (
        '<svg viewBox="0 0 16 16" aria-hidden="true">'
        '<rect x="5" y="5" width="8.5" height="8.5" rx="1.8" stroke-width="1.5"/>'
        '<path d="M10.5 5V3.7A1.7 1.7 0 0 0 8.8 2H3.7A1.7 1.7 0 0 0 2 3.7v5.1a1.7 1.7 0 0 0 1.7 1.7H5" stroke-width="1.5"/>'
        '</svg>'
    )

    cards = []
    pick_slugs = []
    for idx, (opt, row) in enumerate(validated, 1):
        slug = row['slug']
        pick_slugs.append(slug)
        name = str(opt.get('name') or row.get('name') or slug).strip()
        tier = str(row.get('tier') or '').strip().upper()
        stars = fmt_stars(row.get('stars', ''))
        lic = str(row.get('license') or '').strip().split('(', 1)[0].strip()
        stack = str(row.get('stack') or '').strip()
        compare = str(row.get('compare') or '').strip().lower()
        flags_raw = str(row.get('flags') or '').strip()
        flags = [f.strip() for f in re.split(r'[,，、;；]+', flags_raw) if f.strip() and f.strip().lower() != 'none']
        repo = str(row.get('repo') or '').strip()
        install = str(row.get('install') or '').strip()

        is_rec = bool(opt.get('recommended')) or (idx == 1 and not any(bool(o.get('recommended')) for o, _ in validated))
        badge = str(opt.get('badge') or '').strip()
        rec_tag = f'<span class="rec">{esc(badge or S["first_pick"])}</span>' if is_rec else ''
        flag_tags = ''.join(f'<span class="warn-flag">{esc(fl)}</span>' for fl in flags)

        ms = []
        if tier:
            ms.append(f'<b>Tier {esc(tier)}</b>')
        if stars:
            ms.append(f'★ {esc(stars)}')
        if lic:
            ms.append(esc(lic))
        if stack:
            ms.append(esc(stack))
        if compare == 'gpu60':
            ms.append(esc(S['gpu60']))

        hook = str(opt.get('hook') or opt.get('headline') or opt.get('one_liner') or '').strip()
        paras = why_paragraphs(opt, row)
        why_html = ''.join(f'<p>{esc(p)}</p>' for p in paras)

        card_url = f'{S["gallery_base"]}?pick={urllib.parse.quote(slug)}'
        cmd = str(opt.get('install_cmd') or opt.get('copy_command') or '').strip() or S['default_cmd_tpl'].format(n=idx, name=name, slug=slug)

        media_html = render_media(idx, name, pairs.get(slug), S)

        ft_bits = []
        if install:
            ft_bits.append(f'<code>{esc(install)}</code>')
        if repo.startswith(('http://', 'https://')):
            ft_bits.append(f'<a href="{esc(repo)}" target="_blank" rel="noopener">GitHub ↗</a>')
        ft_row = f'<div class="card-ft">{"".join(ft_bits)}</div>' if ft_bits else ''

        cards.append(
            f'<article class="card" id="pick-{idx}" data-slug="{esc(slug)}">'
            '<div class="card-h">'
            '<div class="card-t">'
            f'<div class="nm"><span class="idx">{idx:02d}</span><h2>{esc(name)}</h2>{rec_tag}{flag_tags}</div>'
            + (f'<p class="hook">{esc(hook)}</p>' if hook else '')
            + (f'<div class="ms">{"".join(f"<span>{m}</span>" for m in ms)}</div>' if ms else '')
            + '</div>'
            '<div class="acts">'
            f'<a class="btn line" href="{esc(card_url)}" target="_blank" rel="noopener">{esc(S["review_btn"])}{out_svg}</a>'
            f'<button type="button" class="btn copy" data-name="{esc(name)}" data-cmd="{esc(cmd)}">{copy_svg}<span>{esc(S["copy_btn"])}</span></button>'
            '</div></div>'
            f'{media_html}'
            f'<div class="me"><h3>{esc(S["why_title"])}</h3>{why_html}</div>'
            f'{ft_row}'
            '</article>'
        )

    short_pick_url = f'{S["gallery_base"]}?pick={",".join(urllib.parse.quote(s) for s in pick_slugs)}'
    js_strings = json.dumps({
        'copy_btn': S['copy_btn'],
        'copied_btn': S['copied_btn'],
        'toast_tpl': S['toast_tpl'],
        'prompt_fallback': S['prompt_fallback'],
        'sync_play': S['sync_play'],
        'sync_pause': S['sync_pause'],
    }, ensure_ascii=False)

    board_js = f"""
(function(){{
  var T = {js_strings}, toast = document.getElementById('toast'), toastMsg = document.getElementById('toast-msg'), tm = null;
  document.addEventListener('error', function(e){{
    var el = e.target;
    if (el && el.tagName === 'IMG' && el.parentElement) el.parentElement.classList.add('bad');
  }}, true);

  function showToast(msg){{
    toastMsg.textContent = msg;
    toast.classList.add('on');
    clearTimeout(tm);
    tm = setTimeout(function(){{ toast.classList.remove('on'); }}, 3000);
  }}
  function copyText(text){{
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      return navigator.clipboard.writeText(text).then(function(){{ return true; }}).catch(function(){{ return fallback(text); }});
    }}
    return Promise.resolve(fallback(text));
  }}
  function fallback(text){{
    try {{
      var ta = document.createElement('textarea');
      ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      var ok = document.execCommand('copy'); document.body.removeChild(ta); return !!ok;
    }} catch (e) {{ return false; }}
  }}

  document.querySelectorAll('.btn.copy').forEach(function(btn){{
    btn.addEventListener('click', function(){{
      var cmd = btn.getAttribute('data-cmd') || '', name = btn.getAttribute('data-name') || '';
      copyText(cmd).then(function(ok){{
        if (!ok) {{ window.prompt(T.prompt_fallback, cmd); return; }}
        document.querySelectorAll('.btn.copy.done').forEach(function(b){{
          b.classList.remove('done'); var s = b.querySelector('span'); if (s) s.textContent = T.copy_btn;
        }});
        btn.classList.add('done');
        var sp = btn.querySelector('span'); if (sp) sp.textContent = T.copied_btn;
        showToast(T.toast_tpl.replace('{{name}}', name));
      }});
    }});
  }});

  function setGroupPlaying(wrap, play, restart){{
    var gid = wrap.getAttribute('data-sync-group');
    var btn = document.querySelector('.sync-btn[data-sync="' + gid + '"]');
    var vids = Array.prototype.slice.call(wrap.querySelectorAll('video'));
    if (play) {{
      vids.forEach(function(v){{ if (restart) {{ try {{ v.currentTime = 0; }} catch(e){{}} }} v.play().catch(function(){{}}); }});
      if (btn) {{ btn.setAttribute('data-state', 'playing'); btn.querySelector('span').textContent = T.sync_pause; }}
    }} else {{
      vids.forEach(function(v){{ v.pause(); }});
      if (btn) {{ btn.setAttribute('data-state', 'paused'); btn.querySelector('span').textContent = T.sync_play; }}
    }}
  }}

  document.querySelectorAll('.sync-btn').forEach(function(btn){{
    btn.addEventListener('click', function(){{
      var wrap = document.querySelector('[data-sync-group="' + btn.getAttribute('data-sync') + '"]');
      if (!wrap) return;
      var playing = btn.getAttribute('data-state') === 'playing';
      wrap.setAttribute('data-user-paused', playing ? '1' : '0');
      setGroupPlaying(wrap, !playing, !playing);
    }});
  }});

  // Auto-play visible comparison videos in sync (avoids black frames on videos without poster)
  if ('IntersectionObserver' in window) {{
    var io = new IntersectionObserver(function(entries){{
      entries.forEach(function(en){{
        var wrap = en.target;
        if (en.isIntersecting) {{
          if (wrap.getAttribute('data-user-paused') !== '1') setGroupPlaying(wrap, true, false);
        }} else {{
          setGroupPlaying(wrap, false, false);
        }}
      }});
    }}, {{ threshold: 0.2 }});
    document.querySelectorAll('[data-sync-group]').forEach(function(w){{ io.observe(w); }});
  }}

  var lb = document.getElementById('lb'), lbImg = document.getElementById('lb-img'), lbCap = document.getElementById('lb-cap');
  var lbPrev = document.getElementById('lb-prev'), lbNext = document.getElementById('lb-next'), lbClose = document.getElementById('lb-close');
  var curGroup = [], curIdx = 0;
  function showLb(i){{
    if (!curGroup.length) return;
    curIdx = (i + curGroup.length) % curGroup.length;
    lbImg.src = curGroup[curIdx].src; lbImg.alt = curGroup[curIdx].cap; lbCap.textContent = curGroup[curIdx].cap;
    lbPrev.hidden = lbNext.hidden = curGroup.length <= 1;
  }}
  document.querySelectorAll('.img-btn').forEach(function(btn){{
    btn.addEventListener('click', function(){{
      var g = btn.getAttribute('data-lb-group');
      curGroup = Array.prototype.slice.call(document.querySelectorAll('.img-btn[data-lb-group="' + g + '"]')).map(function(n){{
        return {{ src: n.getAttribute('data-lb-src') || '', cap: n.getAttribute('data-lb-cap') || '' }};
      }});
      showLb(parseInt(btn.getAttribute('data-lb-idx') || '0', 10) || 0);
      if (lb && lb.showModal) lb.showModal();
    }});
  }});
  if (lbPrev) lbPrev.addEventListener('click', function(){{ showLb(curIdx - 1); }});
  if (lbNext) lbNext.addEventListener('click', function(){{ showLb(curIdx + 1); }});
  if (lbClose) lbClose.addEventListener('click', function(){{ lb.close(); }});
  if (lb) {{
    lb.addEventListener('click', function(e){{ if (e.target === lb) lb.close(); }});
    lb.addEventListener('keydown', function(e){{
      if (e.key === 'ArrowLeft') showLb(curIdx - 1);
      else if (e.key === 'ArrowRight') showLb(curIdx + 1);
    }});
  }}
}})();
"""

    return f"""<!DOCTYPE html>
<html lang="{esc(S['html_lang'])}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} · Stringers</title>
<style>{CSS}</style>
</head>
<body>
<nav class="top"><div>
  <a class="brand" href="{esc(S['gallery_base'])}" target="_blank" rel="noopener">{BRAND_SVG}<b>Stringers</b><em>/</em><span>{esc(S['brand_sub'])}</span></a>
  <a class="hbtn" href="{esc(S['gallery_base'])}" target="_blank" rel="noopener">{esc(S['browse_all'].format(total=total_tested))}{out_svg}</a>
</div></nav>
<main class="wrap">
  <header class="hd">
    <h1>{esc(title)}</h1>
    <p class="hd-meta">{"".join(f"<span>{esc(m)}</span>" for m in meta_parts)}</p>
  </header>
  {intro_html}
  <section class="cards">{"".join(cards)}</section>
  <footer class="ft">
    <span>{esc(footnote)}</span>
    <a href="{esc(short_pick_url)}" target="_blank" rel="noopener">stringers.io/skills/?pick=… ↗</a>
  </footer>
</main>

<dialog class="lb" id="lb" aria-label="Preview">
  <div class="lb-hd">
    <span class="lb-cap" id="lb-cap"></span>
    <div class="lb-ctl">
      <button type="button" class="sbtn" id="lb-prev">{esc(S['prev'])}</button>
      <button type="button" class="sbtn" id="lb-next">{esc(S['next'])}</button>
      <button type="button" class="sbtn" id="lb-close">{esc(S['close'])}</button>
    </div>
  </div>
  <div class="lb-body"><img id="lb-img" src="" alt=""></div>
</dialog>

<div class="toast" id="toast" role="status" aria-live="polite">
  <i><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8.5 6.5 12 13 4.5" stroke-width="2"/></svg></i>
  <span id="toast-msg"></span>
</div>
<script>{board_js}</script>
</body>
</html>
"""


def open_page(path):
    """Reuse early-birds-report.py's open_page when present; never raises and skips headless/CI/no-open."""
    sibling = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'early-birds-report.py')
    if os.path.isfile(sibling):
        try:
            spec = importlib.util.spec_from_file_location('_stringers_early_birds_report', sibling)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return bool(mod.open_page(path))
        except Exception:
            pass
    if os.environ.get('STRINGERS_NO_OPEN') or os.environ.get('CI'):
        return False
    try:
        if os.name == 'nt':
            os.startfile(path)
            return True
        if sys.platform != 'darwin' and not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
            return False
        quiet = subprocess.DEVNULL
        opener = subprocess.Popen(
            ['open' if sys.platform == 'darwin' else 'xdg-open', path],
            stdin=quiet, stdout=quiet, stderr=quiet, start_new_session=True,
        )
        try:
            return opener.wait(timeout=3) == 0
        except subprocess.TimeoutExpired:
            return True
    except Exception:
        return False


def main(argv=None):
    ap = argparse.ArgumentParser(description='Build an offline Stringers /pick-skill shortlist board.')
    ap.add_argument('manifest', help='Path to board.json')
    ap.add_argument('-o', '--out', default='', help='Output directory (default: <manifest-dir>/board)')
    ap.add_argument('--library-tar', default='', help='Optional local skills-cards.tar.gz path (for offline tests)')
    ap.add_argument('--pairs-json', default='', help='Optional local PAIRS JSON path (for offline tests)')
    ap.add_argument('--no-media', action='store_true', help='Skip fetching online comparison media catalog')
    ap.add_argument('--no-open', action='store_true', help='Do not open the generated board in the default browser')
    ap.add_argument('--refresh', action='store_true', help='Force refresh cached Stringers data')
    args = ap.parse_args(argv)

    with open(args.manifest, encoding='utf-8') as f:
        manifest = json.load(f)

    lang = 'en' if str(manifest.get('lang', 'zh')).lower().startswith('en') else 'zh'
    library, excluded = load_skills_library(tar_path=args.library_tar or None, refresh=args.refresh)
    pairs = load_pairs_catalog(lang=lang, pairs_path=args.pairs_json or None, refresh=args.refresh, no_media=args.no_media)
    page = render_board(manifest, library, excluded, pairs)

    out_dir = os.path.abspath(args.out or os.path.join(os.path.dirname(os.path.abspath(args.manifest)), 'board'))
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, 'index.html')
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(page)
    opened = (not args.no_open) and open_page(out_path)
    print(out_path)
    print('opened: ' + ('yes' if opened else 'no'))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print(f'error: {exc}', file=sys.stderr)
        sys.exit(2)
