#!/usr/bin/env python3
"""Build a self-contained offline 4x4 UI style picker board.

    python3 build-ui-inspire-board.py /tmp/stringers-ui-inspire/board.json
    python3 build-ui-inspire-board.py /tmp/stringers-ui-inspire/board.json -o /tmp/stringers-ui-inspire/board

Reads a board manifest (`board.json`) describing up to 4 UI style directions, each
with up to 4 standalone 390x844 HTML screens laid out horizontally side-by-side
(matching the 4-screen grammar of stringers.io/styles/). Also accepts a single-screen
`html` / `html_content` per option for backwards compatibility. Local image references
are inlined as data URIs so `<out>/index.html` works offline via `file://`.
"""
import argparse
import base64
import html as html_mod
import json
import mimetypes
import os
import re
import sys

IMG_SRC_RE = re.compile(r'(<img\b[^>]*?\bsrc=["\'])([^"\']+)(["\'])', re.I)
CSS_URL_RE = re.compile(r'(url\(["\']?)([^"\')]+)(["\']?\))', re.I)
HEX_RE = re.compile(r'^#[0-9a-fA-F]{3,8}$')

STRINGS = {
    'zh': {
        'page_title': '/ui-inspire 风格方案看板 · Stringers',
        'brand_sub': '/ui-inspire 风格方案看板',
        'heading': '挑一套 App 风格',
        'subtitle_tpl': '{app} · {sub} · {count} 套风格方向，每套按你的真实界面做出 {screens} 屏完整预览，点中一套直接复制发回给 Agent 一次改好',
        'subtitle_no_sub': '{app} · {count} 套风格方向，每套按你的真实界面做出 {screens} 屏完整预览，点中一套直接复制发回给 Agent 一次改好',
        'recommended': '推荐',
        'before_kicker': '当前界面 · 改造前',
        'before_default_title': '改造前的现有界面',
        'before_default_note': '下面每套均用这个 App 的真实内容、数据与功能重做，原项目代码尚未改动。',
        'mode_light': '浅色',
        'mode_dark': '深色',
        'mode_both': '浅 + 深',
        'palette': '主色板',
        'source': '风格锚点',
        'view_ref': '查看原 4 屏样张 →',
        'reasons': '为什么适合这个 App',
        'copy_btn': '复制这套方案',
        'copied_btn': '已复制，粘给 Agent 就行',
        'toast_tpl': '已复制方案 {n}，粘给你的 Agent 即可落 DESIGN.md 并一次改好',
        'prompt_fallback': '浏览器没让复制，请手动复制这句话：',
        'default_cmd_tpl': '用方案 {n}（{name}，style slug: {slug}）落盘 DESIGN.md 并一次性重构当前项目的全部界面',
        'default_cmd_noslug_tpl': '用方案 {n}（{name}）落盘 DESIGN.md 并一次性重构当前项目的全部界面',
        'more_heading': '这 {count} 套还没戳中？',
        'more_desc_pick': 'AI 还顺手从 452 套里筛了一组匹配候选，或者直接去全库逛逛，看中哪套把 slug 发回来就行。',
        'more_desc_all': '去 Stringers 452 套实拍风格库自己逛逛，看中哪套把 slug 发回来就行。',
        'more_btn_pick': '去看更多匹配风格 →',
        'more_btn_all': '逛全部 452 套风格 →',
        'more_all_link': '或逛全部 452 套',
        'default_footnote': '以上仅为隔离试穿预览，原项目未改动；选定后将先落盘 DESIGN.md，再重构视觉层并完整保留原有功能与数据。',
        'gallery_base': 'https://stringers.io/styles/',
    },
    'en': {
        'page_title': '/ui-inspire Style Board · Stringers',
        'brand_sub': '/ui-inspire style board',
        'heading': 'Pick an app look',
        'subtitle_tpl': '{app} · {sub} · {count} visual directions from the 452-style Stringers library, each shown across {screens} real screens of your app — copy one to rebuild in one shot',
        'subtitle_no_sub': '{app} · {count} visual directions from the 452-style Stringers library, each shown across {screens} real screens of your app — copy one to rebuild in one shot',
        'recommended': 'Recommended',
        'before_kicker': 'Current screens · Before',
        'before_default_title': 'Your current screens',
        'before_default_note': 'Every direction below uses your app\'s real content, figures, and actions. Your project files stay untouched until you pick one.',
        'mode_light': 'Light',
        'mode_dark': 'Dark',
        'mode_both': 'Light + Dark',
        'palette': 'Palette',
        'source': 'Library style',
        'view_ref': 'View 4 reference screens →',
        'reasons': 'Why this fits your app',
        'copy_btn': 'Copy this direction',
        'copied_btn': 'Copied — paste back to your Agent',
        'toast_tpl': 'Copied Option {n} — paste back to your Agent to lock DESIGN.md and rebuild',
        'prompt_fallback': 'Clipboard unavailable. Copy this line manually:',
        'default_cmd_tpl': 'Use Option {n} ({name}, style slug: {slug}) to lock DESIGN.md and rebuild this app\'s UI in one shot.',
        'default_cmd_noslug_tpl': 'Use Option {n} ({name}) to lock DESIGN.md and rebuild this app\'s UI in one shot.',
        'more_heading': 'None of these {count} quite right?',
        'more_desc_pick': 'Open the matching shortlist on stringers.io or browse all 452 iOS styles, then reply with any slug you like.',
        'more_desc_all': 'Browse all 452 iOS Simulator-rendered styles on stringers.io and reply with any slug you like.',
        'more_btn_pick': 'Browse more matching styles →',
        'more_btn_all': 'Browse all 452 styles →',
        'more_all_link': 'or browse all 452',
        'default_footnote': 'These are isolated previews built from your app — project files stay untouched until you pick one.',
        'gallery_base': 'https://stringers.io/en/styles/',
    },
}

TOOL_OVERRIDES = {
    'de-slop': {
        'zh': {
            'page_title': '/de-slop 原创视觉方案看板 · Stringers',
            'brand_sub': '/de-slop 原创视觉方案看板',
            'heading': '挑一套原创视觉方向',
            'subtitle_tpl': '{app} · {sub} · {count} 套围绕产品原创的视觉方向，每套按你的真实界面做出 {screens} 屏可交互预览，点中一套直接复制发回给 Agent 一次改好',
            'subtitle_no_sub': '{app} · {count} 套围绕产品原创的视觉方向，每套按你的真实界面做出 {screens} 屏可交互预览，点中一套直接复制发回给 Agent 一次改好',
            'source': '核心母题与气质',
            'toast_tpl': '已复制方案 {n}，粘给你的 Agent 即可写进 DESIGN.md 并一次改好',
            'default_cmd_noslug_tpl': '用方案 {n}（{name}）写进 DESIGN.md 并一次性重构当前项目的全部界面',
            'more_heading': '这 {count} 套原创还没戳中？',
            'more_desc_all': '也可以直接逛 Stringers 452 套实拍 iOS 风格库（或切到 /ui-inspire），看中哪套把 slug 发回来就行。',
            'more_btn_all': '逛 452 套实拍风格库 →',
            'default_footnote': '以上仅为隔离试穿预览，原项目未改动；选定后将把这套原创规范写进 DESIGN.md，再重构视觉层并完整保留原有功能与数据。',
        },
        'en': {
            'page_title': '/de-slop Original Look Board · Stringers',
            'brand_sub': '/de-slop original look board',
            'heading': 'Pick an original look',
            'subtitle_tpl': '{app} · {sub} · {count} original visual directions crafted for this app, each shown across {screens} real interactive screens — copy one to rebuild in one shot',
            'subtitle_no_sub': '{app} · {count} original visual directions crafted for this app, each shown across {screens} real interactive screens — copy one to rebuild in one shot',
            'source': 'Signature motif & craft',
            'toast_tpl': 'Copied Option {n} — paste back to your Agent to write DESIGN.md and rebuild',
            'default_cmd_noslug_tpl': 'Use Option {n} ({name}) to write DESIGN.md and rebuild this app\'s UI in one shot.',
            'more_heading': 'None of these {count} original directions quite right?',
            'more_desc_all': 'Prefer a proven ready-made look? Browse all 452 iOS Simulator-rendered styles on stringers.io (or switch to /ui-inspire) and reply with any slug.',
            'more_btn_all': 'Browse 452 iOS styles →',
            'default_footnote': 'These are isolated previews built from your app — project files stay untouched until you pick one.',
        },
    },
}

BRAND_SVG = (
    '<svg width="26" height="26" viewBox="0 0 200 200" stroke="none" aria-hidden="true">'
    '<rect width="200" height="200" rx="45" fill="#0A0A0B"/>'
    '<g transform="translate(89.93,146.1) scale(1.12)">'
    '<path d="M1.15 1.44Q-9.19 1.44 -15.85 -1.36Q-22.51 -4.15 -25.91 -9.05Q-29.3 -13.94 '
    '-29.78 -20.26L-11.52 -20.9Q-10.7 -16.3 -7.79 -13.81Q-4.87 -11.33 1.22 -11.33Q6.05 -11.33 '
    '8.58 -12.92Q11.11 -14.52 11.11 -17.76Q11.11 -19.78 10.15 -21.1Q9.19 -22.42 6.44 -23.42'
    'Q3.7 -24.43 -1.63 -25.34Q-11.74 -27.1 -17.46 -29.54Q-23.18 -31.99 -25.51 -35.77'
    'Q-27.84 -39.55 -27.84 -45.17Q-27.84 -54.41 -20.64 -60.08Q-13.44 -65.76 0.82 -65.76'
    'Q10.51 -65.76 16.72 -62.86Q22.92 -59.95 26.11 -54.95Q29.3 -49.94 29.76 -43.63L11.71 -42.91'
    'Q11.62 -45.91 10.38 -48.19Q9.14 -50.47 6.74 -51.73Q4.34 -52.99 0.58 -52.99Q-4.18 -52.99 '
    '-6.73 -51.04Q-9.29 -49.08 -9.29 -45.79Q-9.29 -43.46 -8.24 -41.95Q-7.2 -40.44 -4.63 -39.5'
    'Q-2.06 -38.57 2.3 -37.9Q12.46 -36.48 18.46 -33.94Q24.46 -31.39 27.06 -27.49Q29.66 -23.59 '
    '29.66 -18.05Q29.66 -8.64 22.02 -3.6Q14.38 1.44 1.15 1.44Z" fill="#fff"/>'
    '<circle cx="34.76" cy="-70.76" r="13" fill="#12B76A"/></g></svg>'
)

BOARD_CSS = r"""
:root{
  color-scheme:light;
  --bg:#faf9f5;--ink:#121211;--ink2:#4a4945;--ink3:#74726b;--line:#e7e4dc;--soft:#f2f0e8;
  --up:#0d7a53;
  --sans:-apple-system,BlinkMacSystemFont,"SF Pro Display","SF Pro Text","Inter","Segoe UI","PingFang SC","Hiragino Sans GB","Noto Sans CJK SC","Noto Sans SC",sans-serif;
  --mono:ui-monospace,"SF Mono",Menlo,Consolas,monospace;
  --ease:cubic-bezier(.2,.7,.2,1);
}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:var(--bg);color:var(--ink);font-family:var(--sans);-webkit-font-smoothing:antialiased;-webkit-text-size-adjust:100%;overflow-x:clip}
a{color:inherit;text-decoration:none}
button{font:inherit;color:inherit;cursor:pointer;border:0;background:none;text-align:inherit;-webkit-tap-highlight-color:transparent;touch-action:manipulation}
svg{display:block;flex:none;fill:none;stroke:currentColor;stroke-linecap:round;stroke-linejoin:round}
:focus-visible{outline:2px solid var(--up);outline-offset:3px}

.wrap{width:min(100% - 56px,1200px);max-width:1200px;margin:0 auto;padding:20px 0 80px}
.brand{display:flex;align-items:center;gap:8px;min-height:40px;font-size:13px;color:var(--ink2);white-space:nowrap}
.brand a{display:flex;align-items:center;gap:8px;color:var(--ink)}
.brand b{font-weight:600}.brand em{font-style:normal;color:var(--ink3)}
.hd{padding:40px 0 40px}
.hd h1{font-size:40px;line-height:1.2;font-weight:700;letter-spacing:-.03em}
.hd p{margin-top:12px;font-size:15px;line-height:1.7;color:var(--ink2);text-wrap:pretty}

/* Optional Before showcase (1 to 4 current app screenshots) */
.before{margin-bottom:44px;padding:24px 28px;border-radius:20px;background:var(--soft);border:1px solid var(--line)}
.before-hd{display:flex;align-items:baseline;justify-content:space-between;gap:16px;flex-wrap:wrap}
.before-k{display:inline-block;padding:2px 8px;border-radius:4px;background:#fff;box-shadow:inset 0 0 0 1px var(--line);font-size:12px;font-weight:600;color:var(--ink2)}
.before-hd h2{margin-top:10px;font-size:20px;line-height:1.35;font-weight:700;letter-spacing:-.02em}
.before-hd p{margin-top:6px;font-size:14px;line-height:1.65;color:var(--ink2);max-width:840px;text-wrap:pretty}
.before-shots{margin-top:20px;display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,228px));gap:20px}
.bshot{min-width:0}
.bshot-lbl{font-size:12px;color:var(--ink3);margin-bottom:8px;white-space:nowrap}
.bshot-frame{border-radius:26px;overflow:hidden;background:#111;border:4px solid #161617;box-shadow:0 12px 26px -12px rgba(18,18,17,.26)}
.bshot-frame img{display:block;width:100%;height:auto}

/* Multi-screen horizontal gallery option */
.set{display:grid;grid-template-columns:minmax(0,1fr) auto;grid-template-areas:"top pick" "strip strip" "notes notes";column-gap:40px;align-items:end;padding:52px 0 60px;border-top:1px solid var(--line)}
.top{grid-area:top;min-width:0}
.k{display:flex;align-items:center;flex-wrap:wrap;gap:10px;min-height:22px;font-size:13px;line-height:22px;color:var(--ink3);font-variant-numeric:tabular-nums}
.k b{font-weight:600;color:var(--ink)}
.k .rec{padding:0 7px;border-radius:4px;box-shadow:inset 0 0 0 1px rgba(13,122,83,.42);color:var(--up);font-size:12px;line-height:20px;font-weight:550}
.k .pill{padding:0 7px;border-radius:4px;background:var(--soft);color:var(--ink2);font-size:12px;line-height:20px;font-weight:500}
.top h2{margin-top:10px;font-size:26px;line-height:34px;font-weight:700;letter-spacing:-.025em;text-wrap:balance}
.one{margin-top:6px;font-size:15.5px;line-height:1.6;color:var(--ink2);text-wrap:pretty}

.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;height:44px;padding:0 24px;border-radius:999px;font-size:14px;font-weight:600;white-space:nowrap;transition:background .18s,color .18s,box-shadow .18s,transform .18s}
.btn svg{width:14px;height:14px}
.btn:active{transform:scale(.98)}
.pick{grid-area:pick;min-width:168px;background:var(--ink);color:#fff}
.pick:hover{background:#2c2b29}
.pick.copied,.pick.copied:hover{background:var(--up);color:#fff}

/* 4 phones side by side cleanly fitting 1200px container */
.strip{grid-area:strip;display:flex;gap:var(--gap);margin-top:28px;padding:4px 0 46px;margin-bottom:-12px;overflow-x:auto;overflow-y:hidden;scrollbar-width:none;-webkit-overflow-scrolling:touch;--s:.65;--gap:28px}
.strip::-webkit-scrollbar{display:none}
.strip.n4{--s:.68;--gap:26px}
.strip.n3{--s:.72;--gap:34px}
.strip.n2,.strip.n1{--s:.74;--gap:36px}
.step{flex:none}
.sl{height:20px;margin-bottom:12px;padding-left:2px;font-size:13px;line-height:20px;color:var(--ink2);white-space:nowrap;font-variant-numeric:tabular-nums}
.sl i{font-style:normal;color:var(--ink3);margin-right:7px}

.notes{grid-area:notes;display:grid;grid-template-columns:38fr 62fr;column-gap:56px;align-items:start}
.nh{font-size:13px;line-height:20px;font-weight:400;color:var(--ink3)}
.mt-block{display:grid;gap:18px}
.swatches{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}
.sw{display:inline-flex;align-items:center;gap:6px;padding:3px 9px 3px 6px;border-radius:999px;background:#fff;box-shadow:inset 0 0 0 1px var(--line);font-size:12px;line-height:18px;color:var(--ink2)}
.sw i{width:12px;height:12px;border-radius:50%;box-shadow:inset 0 0 0 1px rgba(18,18,17,.16);flex:none}
.sw code{font-family:var(--mono);font-size:11.5px;color:var(--ink)}
.src-box{padding-top:16px;border-top:1px solid var(--line)}
.src-slug{margin-top:6px;font-family:var(--mono);font-size:13.5px;font-weight:600;color:var(--ink)}
.src-motif{margin-top:6px;font-size:14.5px;line-height:1.45;font-weight:650;color:var(--ink)}
.src-traits{font-size:13px;color:var(--ink2);margin-top:3px;line-height:1.5}
.src-link{display:inline-block;margin-top:6px;font-size:13px;font-weight:550;color:var(--up)}
.src-link:hover{text-decoration:underline}

.why{list-style:none;counter-reset:w;margin-top:10px;display:grid;gap:14px}
.why li{counter-increment:w;position:relative;padding-left:26px;font-size:14px;line-height:1.7;color:var(--ink2);text-wrap:pretty}
.why li::before{content:counter(w);position:absolute;left:0;top:0;font-size:14px;line-height:23px;color:var(--ink3);font-variant-numeric:tabular-nums}
.why b{display:block;font-size:15px;line-height:23px;font-weight:650;color:var(--ink);margin-bottom:2px}

.more{margin-top:16px;padding:28px 32px;border-radius:20px;background:var(--soft);border:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;gap:24px;flex-wrap:wrap}
.more-t{min-width:0;max-width:580px}
.more-t h3{font-size:17px;line-height:1.4;font-weight:650;color:var(--ink)}
.more-t p{margin-top:4px;font-size:14px;line-height:1.6;color:var(--ink2)}
.more-act{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.more-btn{height:40px;padding:0 18px;background:#fff;color:var(--ink);box-shadow:inset 0 0 0 1px rgba(18,18,17,.14)}
.more-btn:hover{background:var(--ink);color:#fff;box-shadow:none}
.more-all{font-size:13.5px;font-weight:550;color:var(--ink2)}
.more-all:hover{color:var(--ink);text-decoration:underline}

.ft{margin-top:28px;padding-top:20px;border-top:1px solid var(--line);font-size:13px;line-height:1.7;color:var(--ink3)}

.toast{position:fixed;left:50%;bottom:28px;z-index:200;display:flex;align-items:center;gap:10px;width:max-content;max-width:calc(100vw - 32px);padding:9px 16px 9px 10px;border-radius:999px;background:rgba(18,18,17,.94);color:#fff;font-size:13px;font-weight:600;line-height:1.45;box-shadow:0 24px 60px -16px rgba(0,0,0,.55);transform:translate(-50%,24px) scale(.96);opacity:0;pointer-events:none;transition:transform .3s var(--ease),opacity .2s}
.toast.on{transform:translate(-50%,0);opacity:1}
.toast i{flex:none;display:grid;place-items:center;width:24px;height:24px;border-radius:50%;background:#fff;color:var(--ink)}
.toast svg{width:12px;height:12px}

/* Floating iPhone bezel (390x844 inner screen scaled cleanly) */
.fit{width:calc(404px*var(--s));height:calc(858px*var(--s))}
.dev{width:404px;height:858px;padding:7px;border-radius:57px;background:#161617;box-shadow:0 0 0 1px rgba(71,71,75,.85),0 2px 6px rgba(18,18,17,.08),0 20px 38px -16px rgba(18,18,17,.22),0 46px 72px -34px rgba(18,18,17,.26);transform:scale(var(--s));transform-origin:0 0}
.scr-wrap{position:relative;width:390px;height:844px;border-radius:50px;overflow:hidden;background:#000}
.scr-wrap::before{content:"";position:absolute;left:50%;top:11px;z-index:4;width:114px;height:32px;margin-left:-57px;border-radius:16px;background:#000;box-shadow:0 0 0 1px rgba(255,255,255,.08);pointer-events:none}
.scr-wrap::after{content:"";position:absolute;left:50%;bottom:8px;z-index:4;width:136px;height:5px;margin-left:-68px;border-radius:3px;background:rgba(128,128,128,.45);pointer-events:none}
.scr-frame{display:block;width:390px;height:844px;border:0;background:transparent}

@media(max-width:1180px){
  .strip.n4{--s:.60;--gap:20px}
}
@media(max-width:900px){
  .wrap{width:100%;padding:12px 18px 64px}
  .hd{padding:24px 0 24px}.hd h1{font-size:28px}.hd p{font-size:14px}
  .before{padding:18px}
  .before-shots{grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
  .set{grid-template-columns:1fr;grid-template-areas:"top" "strip" "notes" "pick";padding:36px 0 44px}
  .top h2{font-size:22px;line-height:30px}
  .strip,.strip.n4,.strip.n3,.strip.n2,.strip.n1{--s:.62;--gap:18px;margin:22px -18px -12px;padding:4px 18px 42px}
  .notes{grid-template-columns:1fr;row-gap:26px}
  .pick{width:100%;margin-top:24px}
  .more{padding:22px 20px}
}
"""


def inline_local_assets(doc_html, base_dir):
    """Inline local relative image files inside a screen HTML so the board stays portable."""
    def to_data_uri(raw_path):
        raw_path = raw_path.strip()
        if not raw_path or raw_path.startswith(('data:', 'http://', 'https://', '#', '/')):
            return None
        cand = os.path.normpath(os.path.join(base_dir, raw_path))
        if not os.path.isfile(cand):
            return None
        mime, _ = mimetypes.guess_type(cand)
        if not mime or not mime.startswith('image/'):
            return None
        with open(cand, 'rb') as f:
            b64 = base64.b64encode(f.read()).decode('ascii')
        return f'data:{mime};base64,{b64}'

    doc_html = IMG_SRC_RE.sub(lambda m: f'{m.group(1)}{to_data_uri(m.group(2)) or m.group(2)}{m.group(3)}', doc_html)
    doc_html = CSS_URL_RE.sub(lambda m: f'{m.group(1)}{to_data_uri(m.group(2)) or m.group(2)}{m.group(3)}', doc_html)
    return doc_html


def img_to_uri(raw_path, manifest_dir):
    raw_path = str(raw_path or '').strip()
    if not raw_path:
        return ''
    if raw_path.startswith(('data:', 'http://', 'https://')):
        return raw_path
    cand = raw_path if os.path.isabs(raw_path) else os.path.normpath(os.path.join(manifest_dir, raw_path))
    if not os.path.isfile(cand):
        return ''
    mime, _ = mimetypes.guess_type(cand)
    with open(cand, 'rb') as f:
        return f'data:{mime or "image/png"};base64,{base64.b64encode(f.read()).decode("ascii")}'


def load_screen_html(screen, manifest_dir, opt_n, idx):
    if screen.get('html_content'):
        return inline_local_assets(str(screen['html_content']), manifest_dir)
    if screen.get('html'):
        path = os.path.normpath(os.path.join(manifest_dir, str(screen['html'])))
        if not os.path.isfile(path):
            raise FileNotFoundError(f'Option {opt_n} screen {idx} HTML not found: {path}')
        with open(path, encoding='utf-8') as f:
            return inline_local_assets(f.read(), os.path.dirname(path))
    raise ValueError(f'Option {opt_n} screen {idx} must specify "html" or "html_content"')


def render_swatches(raw_palette):
    chips = []
    for item in (raw_palette or []):
        label, color = '', ''
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            a, b = str(item[0]).strip(), str(item[1]).strip()
            color, label = (a, b) if HEX_RE.match(a) else (b, a)
        elif isinstance(item, dict):
            color = str(item.get('hex') or item.get('color') or '').strip()
            label = str(item.get('label') or item.get('role') or '').strip()
        elif isinstance(item, str) and item.strip():
            s = item.strip()
            if HEX_RE.match(s):
                color = s
            else:
                m = re.search(r'(#[0-9a-fA-F]{3,8})', s)
                if m:
                    color = m.group(1)
                    label = s.replace(color, '').strip(' ·-:')
        if not color or not HEX_RE.match(color):
            continue
        lbl = f'<span>{html_mod.escape(label)}</span>' if label else ''
        chips.append(f'<span class="sw"><i style="background:{html_mod.escape(color)}"></i>{lbl}<code>{html_mod.escape(color.upper())}</code></span>')
    return '<div class="swatches">' + ''.join(chips) + '</div>' if chips else ''


def mode_label(raw_mode, S):
    m = str(raw_mode or '').strip().lower()
    if not m:
        return ''
    if '+' in m or 'both' in m or ('light' in m and 'dark' in m):
        return S['mode_both']
    if 'dark' in m or '深' in m:
        return S['mode_dark']
    if 'light' in m or '浅' in m:
        return S['mode_light']
    return str(raw_mode).strip()


def build_board(manifest_path, out_dir=None):
    manifest_abs = os.path.abspath(manifest_path)
    manifest_dir = os.path.dirname(manifest_abs)
    with open(manifest_abs, encoding='utf-8') as f:
        data = json.load(f)

    lang = 'en' if str(data.get('lang', 'zh')).lower().startswith('en') else 'zh'
    tool = str(data.get('tool') or 'ui-inspire').strip().lower()
    S = dict(STRINGS[lang])
    if tool in TOOL_OVERRIDES and lang in TOOL_OVERRIDES[tool]:
        S.update(TOOL_OVERRIDES[tool][lang])
    html_lang = 'en' if lang == 'en' else 'zh-CN'

    app = data.get('app') or {}
    app_name = str(app.get('name') or 'App').strip()
    app_sub = str(app.get('subtitle') or '').strip()
    heading = str(data.get('heading') or S['heading']).strip()
    options = data.get('options') or []
    if not options:
        raise ValueError('board.json must contain a non-empty "options" array')

    total = len(options)
    max_screens = max(len(opt.get('screens') or [1]) for opt in options)
    if data.get('subtitle'):
        subtitle = str(data['subtitle']).strip()
    elif app_sub:
        subtitle = S['subtitle_tpl'].format(app=app_name, sub=app_sub, count=total, screens=max_screens)
    else:
        subtitle = S['subtitle_no_sub'].format(app=app_name, count=total, screens=max_screens)

    footnote = str(data.get('footnote') or S['default_footnote']).strip()
    gallery_base = S['gallery_base']

    # Optional Before section: supports {"image": "...", ...} OR {"screens": [{"label": "...", "image": "..."}, ...]}
    before_html = ''
    before = data.get('before')
    if isinstance(before, dict):
        b_items = []
        if isinstance(before.get('screens'), list):
            for idx, item in enumerate(before['screens'], 1):
                uri = img_to_uri(item.get('image'), manifest_dir)
                if uri:
                    b_items.append((str(item.get('label') or f'{idx:02d}').strip(), uri))
        elif before.get('image'):
            uri = img_to_uri(before.get('image'), manifest_dir)
            if uri:
                b_items.append((str(before.get('label') or '').strip(), uri))
        if b_items:
            b_title = str(before.get('title') or S['before_default_title']).strip()
            b_note = str(before.get('note') or S['before_default_note']).strip()
            shots_html = ''.join(
                f'<div class="bshot">'
                f'{f"<div class=bshot-lbl>{html_mod.escape(lbl)}</div>" if lbl else ""}'
                f'<div class="bshot-frame"><img src="{uri}" alt="{html_mod.escape(lbl or b_title)}"></div></div>'
                for lbl, uri in b_items
            )
            before_html = (
                f'<section class="before" aria-label="{html_mod.escape(S["before_kicker"])}">'
                f'<div class="before-hd"><div>'
                f'<span class="before-k">{html_mod.escape(S["before_kicker"])}</span>'
                f'<h2>{html_mod.escape(b_title)}</h2>'
                f'<p>{html_mod.escape(b_note)}</p>'
                f'</div></div>'
                f'<div class="before-shots">{shots_html}</div>'
                f'</section>'
            )

    articles = []
    copy_map = {}
    opt_slugs = []

    for idx, opt in enumerate(options, 1):
        n = int(opt.get('n') or idx)
        name = str(opt.get('name') or f'Option {n}').strip()
        slug = str(opt.get('slug') or opt.get('style_slug') or '').strip().lower()
        if slug:
            opt_slugs.append(slug)
        one_liner = str(opt.get('one_liner') or opt.get('desc') or '').strip()
        recommended = bool(opt.get('recommended'))
        m_label = mode_label(opt.get('mode') or opt.get('variants') or '', S)
        traits = opt.get('traits') or opt.get('material') or ''
        if isinstance(traits, list):
            traits = ' · '.join(str(x).strip() for x in traits if str(x).strip())
        else:
            traits = str(traits).strip()

        raw_screens = opt.get('screens')
        if not raw_screens:
            # Backwards compatible single-screen option
            raw_screens = [{'label': '', 'html': opt.get('html'), 'html_content': opt.get('html_content')}]

        strip_parts = []
        for si, sc in enumerate(raw_screens, 1):
            label = str(sc.get('label') or '').strip()
            sc_html = load_screen_html(sc, manifest_dir, n, si)
            srcdoc = html_mod.escape(sc_html, quote=True)
            lbl_html = f'<div class="sl"><i>{si:02d}</i>{html_mod.escape(label)}</div>' if label else ''
            strip_parts.append(
                f'<div class="step">{lbl_html}'
                f'<div class="fit"><div class="dev"><div class="scr-wrap">'
                f'<iframe class="scr-frame" title="{html_mod.escape(name)}{" - " + html_mod.escape(label) if label else ""}" '
                f'sandbox="allow-scripts" scrolling="no" srcdoc="{srcdoc}"></iframe>'
                f'</div></div></div></div>'
            )

        sc_count = min(4, max(1, len(raw_screens)))
        raw_reasons = opt.get('reasons') or opt.get('why') or []
        reasons_html = []
        for r in raw_reasons:
            if isinstance(r, (list, tuple)) and len(r) >= 2:
                reasons_html.append(
                    f'<li><b>{html_mod.escape(str(r[0]).strip())}</b>'
                    f'{html_mod.escape(str(r[1]).strip())}</li>'
                )
            elif isinstance(r, dict):
                reasons_html.append(
                    f'<li><b>{html_mod.escape(str(r.get("title", "")).strip())}</b>'
                    f'{html_mod.escape(str(r.get("detail", "")).strip())}</li>'
                )
            elif isinstance(r, str) and r.strip():
                reasons_html.append(f'<li>{html_mod.escape(r.strip())}</li>')

        copy_prompt = str(opt.get('copy_prompt') or '').strip()
        if not copy_prompt:
            if slug:
                copy_prompt = S['default_cmd_tpl'].format(n=n, name=name, slug=slug)
            else:
                copy_prompt = S['default_cmd_noslug_tpl'].format(n=n, name=name)
        copy_map[str(n)] = copy_prompt

        rec_badge = f'<span class="rec">{html_mod.escape(S["recommended"])}</span>' if recommended else ''
        mode_pill = f'<span class="pill">{html_mod.escape(m_label)}</span>' if m_label else ''
        num_label = f'<b>{n:02d}</b> / {total:02d}'

        palette_html = render_swatches(opt.get('palette') or opt.get('colors') or [])
        motif = str(opt.get('motif') or opt.get('concept') or '').strip()
        source_bits = []
        if slug:
            source_bits.append(f'<div class="src-slug">{html_mod.escape(slug)}</div>')
        elif motif:
            source_bits.append(f'<div class="src-motif">{html_mod.escape(motif)}</div>')
        if traits:
            source_bits.append(f'<div class="src-traits">{html_mod.escape(traits)}</div>')
        if slug:
            ref_url = f'{gallery_base}?s={html_mod.escape(slug)}'
            source_bits.append(f'<a class="src-link" href="{ref_url}" target="_blank" rel="noopener">{html_mod.escape(S["view_ref"])}</a>')

        src_box_html = (
            f'<div class="src-box"><div class="nh">{html_mod.escape(S["source"])}</div>{"".join(source_bits)}</div>'
            if source_bits else ''
        )

        articles.append(
            f'<article class="set" data-n="{n}" aria-labelledby="h{n}">'
            f'<div class="top">'
            f'<div class="k"><span>{num_label}</span>{rec_badge}{mode_pill}</div>'
            f'<h2 id="h{n}">{html_mod.escape(name)}</h2>'
            f'<p class="one">{html_mod.escape(one_liner)}</p>'
            f'</div>'
            f'<button type="button" class="btn pick" data-copy="{n}">'
            f'<svg aria-hidden="true"><use href="#i-copy"/></svg>{html_mod.escape(S["copy_btn"])}</button>'
            f'<div class="strip n{sc_count}">{"".join(strip_parts)}</div>'
            f'<div class="notes">'
            f'<div class="mt-block">'
            f'<div><div class="nh">{html_mod.escape(S["palette"])}</div>{palette_html}</div>'
            f'{src_box_html}'
            f'</div>'
            f'<div><h3 class="nh">{html_mod.escape(S["reasons"])}</h3><ol class="why">{"".join(reasons_html)}</ol></div>'
            f'</div>'
            f'</article>'
        )

    pick_slugs = [str(s).strip().lower() for s in (data.get('pick_slugs') or []) if str(s).strip()]
    gallery_url = str(data.get('gallery_url') or '').strip()
    has_pick = False
    if gallery_url:
        has_pick = '?pick=' in gallery_url
    elif pick_slugs:
        gallery_url = f'{gallery_base}?pick=' + ','.join(dict.fromkeys(pick_slugs))
        has_pick = True
    elif opt_slugs:
        gallery_url = f'{gallery_base}?pick=' + ','.join(dict.fromkeys(opt_slugs))
        has_pick = True
    else:
        gallery_url = gallery_base

    more_desc = S['more_desc_pick'] if has_pick else S['more_desc_all']
    more_btn = S['more_btn_pick'] if has_pick else S['more_btn_all']
    all_link_html = (
        f'<a class="more-all" href="{html_mod.escape(gallery_base)}" target="_blank" rel="noopener">'
        f'{html_mod.escape(S["more_all_link"])}</a>'
        if has_pick else ''
    )

    js_cfg = json.dumps({
        'cmds': copy_map,
        'copyBtn': S['copy_btn'],
        'copiedBtn': S['copied_btn'],
        'toastTpl': S['toast_tpl'],
        'fallback': S['prompt_fallback'],
    }, ensure_ascii=False).replace('</', '<\\/')

    out_html = f"""<!doctype html>
<html lang="{html_lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{html_mod.escape(S['page_title'])}</title>
<meta name="robots" content="noindex,nofollow">
<meta name="color-scheme" content="light">
<meta name="theme-color" content="#faf9f5">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20'%3E%3Crect width='20' height='20' rx='4.5' fill='%230A0A0B'/%3E%3Ccircle cx='13' cy='7' r='2.4' fill='%2312B76A'/%3E%3C/svg%3E">
<style>{BOARD_CSS}</style>
</head>
<body>
<main class="wrap">
  <div class="brand"><a href="https://stringers.io/" target="_blank" rel="noopener">{BRAND_SVG}<b>Stringers</b></a><em>·</em><span>{html_mod.escape(S['brand_sub'])}</span></div>
  <header class="hd">
    <h1>{html_mod.escape(heading)}</h1>
    <p>{html_mod.escape(subtitle)}</p>
  </header>
  {before_html}
  <section class="sets" aria-label="{html_mod.escape(heading)}">
    {"".join(articles)}
  </section>
  <aside class="more" aria-label="{html_mod.escape(S['more_heading'].format(count=total))}">
    <div class="more-t">
      <h3>{html_mod.escape(S['more_heading'].format(count=total))}</h3>
      <p>{html_mod.escape(more_desc)}</p>
    </div>
    <div class="more-act">
      <a class="btn more-btn" href="{html_mod.escape(gallery_url)}" target="_blank" rel="noopener">{html_mod.escape(more_btn)}</a>
      {all_link_html}
    </div>
  </aside>
  <footer class="ft">{html_mod.escape(footnote)}</footer>
</main>
<div class="toast" id="toast" role="status" aria-live="polite"><i><svg><use href="#i-ck"/></svg></i><span id="tT"></span></div>
<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
  <symbol id="i-ck" viewBox="0 0 16 16"><path stroke-width="2" d="m3.2 8.4 3.1 3.1 6.5-7"/></symbol>
  <symbol id="i-copy" viewBox="0 0 16 16"><rect stroke-width="1.5" x="5.6" y="5.6" width="8" height="8" rx="2.2"/><path stroke-width="1.5" d="M10.4 5.4v-.8a2.2 2.2 0 0 0-2.2-2.2H4.6a2.2 2.2 0 0 0-2.2 2.2v3.6a2.2 2.2 0 0 0 2.2 2.2h.8"/></symbol>
</defs></svg>
<script>
(function(){{
'use strict';
var CFG={js_cfg};
var tm,tEl=document.getElementById('toast'),tTx=document.getElementById('tT');
function toast(t){{tTx.textContent=t;tEl.classList.add('on');clearTimeout(tm);tm=setTimeout(function(){{tEl.classList.remove('on')}},2600)}}
function resetBtns(){{document.querySelectorAll('[data-copy]').forEach(function(b){{b.classList.remove('copied');b.innerHTML='<svg aria-hidden="true"><use href="#i-copy"/></svg>'+CFG.copyBtn}})}}
function markCopied(btn){{
  resetBtns();
  btn.classList.add('copied');
  btn.innerHTML='<svg aria-hidden="true"><use href="#i-ck"/></svg>'+CFG.copiedBtn;
  clearTimeout(btn._t);
  btn._t=setTimeout(function(){{btn.classList.remove('copied');btn.innerHTML='<svg aria-hidden="true"><use href="#i-copy"/></svg>'+CFG.copyBtn}},2600);
}}
function copyOpt(n,btn){{
  var text=CFG.cmds[String(n)]||'';
  if(!text)return;
  var ok=function(){{markCopied(btn);toast(CFG.toastTpl.replace('{{n}}',n))}};
  var old=function(){{var a=document.createElement('textarea');a.value=text;a.style.cssText='position:fixed;opacity:0';document.body.appendChild(a);a.select();var r=false;try{{r=document.execCommand('copy')}}catch(e){{}}a.remove();if(r)ok();else prompt(CFG.fallback,text)}};
  if(navigator.clipboard&&isSecureContext)navigator.clipboard.writeText(text).then(ok,old);else old();
}}
document.addEventListener('click',function(e){{
  var b=e.target.closest('button[data-copy]');
  if(b)copyOpt(b.dataset.copy,b);
}});
}})();
</script>
</body>
</html>
"""

    if out_dir is None:
        out_dir = os.path.join(manifest_dir, 'board')
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, 'index.html')
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(out_html)
    return out_path


def _open_board(target, no_open):
    if no_open:
        return 'no'
    import importlib.util
    spec = importlib.util.spec_from_file_location('_ebr', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'early-birds-report.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return 'yes' if mod.open_page(target) else 'no'


def main(argv=None):
    ap = argparse.ArgumentParser(description='Build an offline 4x4 UI style picker board.')
    ap.add_argument('manifest', help='Path to board.json')
    ap.add_argument('-o', '--out', help='Output directory (default: <manifest_dir>/board)')
    ap.add_argument('--no-open', action='store_true', help='Do not open the board in the default browser')
    args = ap.parse_args(argv)
    try:
        out_path = os.path.abspath(build_board(args.manifest, args.out))
    except Exception as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 1
    print(out_path)
    print('opened: ' + _open_board(out_path, args.no_open))
    return 0


if __name__ == '__main__':
    sys.exit(main())
