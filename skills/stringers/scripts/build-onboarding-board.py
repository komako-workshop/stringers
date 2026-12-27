#!/usr/bin/env python3
"""Build a self-contained offline 5-option onboarding flow picker board.

    python3 build-onboarding-board.py /tmp/stringers-onboarding/board.json
    python3 build-onboarding-board.py /tmp/stringers-onboarding/board.json -o /tmp/stringers-onboarding/board

Reads a board manifest (`board.json`) describing up to 5 onboarding flow options,
each containing 2-5+ standalone 390x844 HTML screens laid out horizontally from cold
start to right before the paywall. Local image references inside each screen HTML are
inlined as data URIs so `<out>/index.html` works offline via `file://` with zero
external server or framework dependencies.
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

STRINGS = {
    'zh': {
        'page_title': '/onboarding 方案看板 · Stringers',
        'brand_sub': '/onboarding 方案看板',
        'heading': '挑一套引导流',
        'subtitle_tpl': '{app} · {sub} · {count} 套冷启动到付费墙前的引导方案，点中一套直接复制发回给 Agent 一次性改好',
        'subtitle_no_sub': '{app} · {count} 套冷启动到付费墙前的引导方案，点中一套直接复制发回给 Agent 一次性改好',
        'recommended': '推荐',
        'specs': '规格',
        'spec_steps': '总步数',
        'spec_value': '首次出结果',
        'spec_perm': '权限与账号',
        'reasons': '这样设计的理由',
        'gate_default': '进入付费墙',
        'copy_btn': '复制这套方案',
        'copied_btn': '已复制，粘给 Agent 就行',
        'toast_tpl': '已复制方案 {n}，粘给你的 Agent 即可一次性改好',
        'prompt_fallback': '浏览器没让复制，请手动复制这句话：',
        'default_cmd_tpl': '用方案 {n}（{name} · {steps}）一次性把当前项目的引导流改好',
        'default_footnote': '所有引导方案均止步于付费墙前一屏，不改动付费墙的定价、方案与购买逻辑。',
    },
    'en': {
        'page_title': '/onboarding Flow Board · Stringers',
        'brand_sub': '/onboarding options',
        'heading': 'Pick an onboarding flow',
        'subtitle_tpl': '{app} · {sub} · {count} distinct cold-start flows before the paywall — copy one to implement it in one shot',
        'subtitle_no_sub': '{app} · {count} distinct cold-start flows before the paywall — copy one to implement it in one shot',
        'recommended': 'Recommended',
        'specs': 'Flow specs',
        'spec_steps': 'Steps',
        'spec_value': 'First value',
        'spec_perm': 'Permissions',
        'reasons': 'Why this flow works',
        'gate_default': 'Paywall',
        'copy_btn': 'Copy this flow',
        'copied_btn': 'Copied — paste back to your Agent',
        'toast_tpl': 'Copied Option {n} — paste back to your Agent to build it in one shot',
        'prompt_fallback': 'Clipboard unavailable. Copy this line manually:',
        'default_cmd_tpl': 'Implement Option {n} ({name}, {steps}) for this project\'s onboarding flow in one shot.',
        'default_footnote': 'Every flow ends right before the paywall and leaves paywall pricing, tiers, and purchase calls untouched.',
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
  --bg:#faf9f5;--ink:#121211;--ink2:#4a4945;--ink3:#74726b;--line:#e7e4dc;--up:#0d7a53;
  --sans:-apple-system,BlinkMacSystemFont,"SF Pro Display","SF Pro Text","Inter","Segoe UI","PingFang SC","Hiragino Sans GB","Noto Sans CJK SC","Noto Sans SC",sans-serif;
  --ease:cubic-bezier(.2,.7,.2,1);
}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:var(--bg);color:var(--ink);font-family:var(--sans);-webkit-font-smoothing:antialiased;-webkit-text-size-adjust:100%;overflow-x:clip}
a{color:inherit;text-decoration:none}
button{font:inherit;color:inherit;letter-spacing:inherit;cursor:pointer;border:0;background:none;text-align:inherit;-webkit-tap-highlight-color:transparent;touch-action:manipulation}
svg{display:block;flex:none;fill:none;stroke:currentColor;stroke-linecap:round;stroke-linejoin:round}
:focus-visible{outline:2px solid var(--up);outline-offset:3px}

.wrap{width:min(100% - 56px,1220px);max-width:1220px;margin:0 auto;padding:20px 0 72px}
.brand{display:flex;align-items:center;gap:8px;min-height:40px;font-size:13px;color:var(--ink2);white-space:nowrap}
.brand a{display:flex;align-items:center;gap:8px;color:var(--ink)}
.brand b{font-weight:600}.brand em{font-style:normal;color:var(--ink3)}
.hd{padding:44px 0 48px}
.hd h1{font-size:40px;line-height:1.2;font-weight:700;letter-spacing:-.03em}
.hd p{margin-top:12px;font-size:15px;line-height:1.7;color:var(--ink2);text-wrap:pretty}

.set{display:grid;grid-template-columns:minmax(0,1fr) auto;grid-template-areas:"top pick" "strip strip" "notes notes";column-gap:40px;align-items:end;padding:56px 0 64px;border-top:1px solid var(--line)}
.top{grid-area:top;min-width:0}
.k{display:flex;align-items:center;gap:12px;height:22px;font-size:13px;line-height:22px;color:var(--ink3);font-variant-numeric:tabular-nums}
.k b{font-weight:600;color:var(--ink)}
.k .rec{padding:0 7px;border-radius:4px;box-shadow:inset 0 0 0 1px rgba(13,122,83,.42);color:var(--up);font-size:12px;line-height:20px;font-weight:550}
.top h2{margin-top:10px;font-size:24px;line-height:32px;font-weight:700;letter-spacing:-.025em}
.one{margin-top:4px;font-size:15px;line-height:1.6;color:var(--ink2);text-wrap:pretty}
.pick{grid-area:pick;display:inline-flex;align-items:center;justify-content:center;gap:8px;height:44px;padding:0 24px;border-radius:999px;background:var(--ink);color:#fff;font-size:14px;font-weight:600;white-space:nowrap;transition:background .18s,transform .18s}
.pick svg{width:14px;height:14px}
.pick:hover{background:#2c2b29}.pick:active{transform:scale(.98)}
.pick.copied,.pick.copied:hover{background:var(--up)}

.strip{grid-area:strip;display:flex;margin-top:28px;padding:4px 0 68px;margin-bottom:-20px;overflow-x:auto;overflow-y:hidden;overscroll-behavior-x:contain;scrollbar-width:none;-webkit-overflow-scrolling:touch;--gap:36px;--s:.58}
.strip::-webkit-scrollbar{display:none}
.strip.tight{--gap:22px;--s:.53}
.step{flex:none}
.sl{height:20px;margin-bottom:14px;padding-left:2px;font-size:13px;line-height:20px;color:var(--ink2);white-space:nowrap;font-variant-numeric:tabular-nums}
.sl i{font-style:normal;color:var(--ink3);margin-right:7px}
.cx{flex:none;width:var(--gap);padding-top:34px;display:grid;place-items:center;color:#aaa69b}
.cx svg{width:14px;height:10px;stroke-width:1.2}
.end{flex:1 0 var(--gap);min-width:var(--gap);padding-top:34px;position:relative;display:flex;align-items:center;color:#aaa69b}
.end .ln2{flex:1;height:0;margin-left:14px;border-top:1px dashed #c9c5b9}
.end svg{width:14px;height:10px;stroke-width:1.2;margin:0 8px 0 2px}
.end span{position:absolute;left:14px;right:24px;top:calc(50% - 9px);text-align:center;font-size:12px;line-height:18px;color:var(--ink3);white-space:nowrap}
.strip.tight .end{padding-left:0;justify-content:center}
.strip.tight .end .ln2,.strip.tight .end span{display:none}
.strip.tight .end svg{margin:0}
.gate{flex:none;align-self:center;margin-top:34px;width:36px;padding:14px 8px;border:1px dashed #b9b5a8;border-radius:18px;text-align:center;font-size:13px;line-height:18px;color:var(--ink2);writing-mode:vertical-rl;letter-spacing:.06em}
html[lang="en"] .gate{width:auto;writing-mode:horizontal-tb;padding:10px 14px;white-space:nowrap;letter-spacing:0}

.notes{grid-area:notes;display:grid;grid-template-columns:34fr 66fr;column-gap:56px;align-items:start}
.nh{font-size:13px;line-height:20px;font-weight:400;color:var(--ink3)}
.spec{margin-top:6px}
.spec div{display:grid;grid-template-columns:92px 1fr;gap:12px;padding:11px 0;font-size:14px;line-height:22px}
.spec div+div{border-top:1px solid var(--line)}
.spec dt{color:var(--ink3)}
.spec dd{color:var(--ink2);text-wrap:pretty}.spec dd b{font-weight:650;color:var(--ink)}
.why{list-style:none;counter-reset:w;margin-top:14px;display:grid;gap:16px}
.why li{counter-increment:w;position:relative;padding-left:26px;font-size:14px;line-height:1.7;color:var(--ink2);text-wrap:pretty}
.why li::before{content:counter(w);position:absolute;left:0;top:0;line-height:23px;color:var(--ink3);font-variant-numeric:tabular-nums}
.why b{display:block;font-size:15px;line-height:23px;font-weight:650;color:var(--ink);margin-bottom:2px}
.ft{padding-top:24px;border-top:1px solid var(--line);font-size:13px;line-height:1.7;color:var(--ink3)}

.toast{position:fixed;left:50%;bottom:28px;z-index:200;display:flex;align-items:center;gap:10px;width:max-content;max-width:calc(100vw - 32px);padding:9px 16px 9px 10px;border-radius:999px;background:rgba(18,18,17,.94);color:#fff;font-size:13px;font-weight:600;line-height:1.45;box-shadow:0 24px 60px -16px rgba(0,0,0,.55);transform:translate(-50%,24px) scale(.96);opacity:0;pointer-events:none;transition:transform .3s var(--ease),opacity .2s}
.toast.on{transform:translate(-50%,0);opacity:1}
.toast i{flex:none;display:grid;place-items:center;width:24px;height:24px;border-radius:50%;background:#fff;color:var(--ink)}
.toast svg{width:12px;height:12px}

.fit{width:calc(404px*var(--s));height:calc(858px*var(--s))}
.dev{width:404px;height:858px;padding:7px;border-radius:57px;background:#161617;box-shadow:0 0 0 1px rgba(71,71,75,.85),0 3px 6px rgba(46,38,24,.14),0 18px 30px -10px rgba(46,38,24,.2),0 52px 68px -28px rgba(46,38,24,.28);transform:scale(var(--s));transform-origin:0 0}
.scr-wrap{position:relative;width:390px;height:844px;border-radius:50px;overflow:hidden;background:#000}
.scr-wrap::before{content:"";position:absolute;left:50%;top:11px;z-index:4;width:114px;height:32px;margin-left:-57px;border-radius:16px;background:#000;box-shadow:inset 0 0 0 1px rgba(255,255,255,.12);pointer-events:none}
.scr-wrap::after{content:"";position:absolute;left:50%;bottom:8px;z-index:4;width:136px;height:5px;margin-left:-68px;border-radius:3px;background:rgba(128,128,128,.45);pointer-events:none}
.scr-frame{display:block;width:390px;height:844px;border:0;background:transparent}

@media(max-width:900px){
  .wrap{width:100%;padding:12px 18px 64px}
  .hd{padding:24px 0 28px}.hd h1{font-size:28px}.hd p{font-size:14px}
  .set{grid-template-columns:1fr;grid-template-areas:"top" "strip" "notes" "pick";padding:36px 0 44px}
  .strip,.strip.tight{--s:.62;--gap:22px;margin:22px -18px -18px;padding:4px 18px 52px}
  .strip .end .ln2,.strip .end span{display:none}
  .strip .end{flex:none;justify-content:center}
  .notes{grid-template-columns:1fr;row-gap:26px}
  .pick{width:100%;margin-top:26px}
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

    def repl_img(m):
        uri = to_data_uri(m.group(2))
        return f'{m.group(1)}{uri}{m.group(3)}' if uri else m.group(0)

    def repl_css(m):
        uri = to_data_uri(m.group(2))
        return f'{m.group(1)}{uri}{m.group(3)}' if uri else m.group(0)

    doc_html = IMG_SRC_RE.sub(repl_img, doc_html)
    doc_html = CSS_URL_RE.sub(repl_css, doc_html)
    return doc_html


def load_screen_html(screen, manifest_dir, opt_n, step_i):
    if screen.get('html_content'):
        return inline_local_assets(str(screen['html_content']), manifest_dir)
    if screen.get('html'):
        path = os.path.normpath(os.path.join(manifest_dir, str(screen['html'])))
        if not os.path.isfile(path):
            raise FileNotFoundError(f'Option {opt_n} screen {step_i} HTML not found: {path}')
        with open(path, encoding='utf-8') as f:
            return inline_local_assets(f.read(), os.path.dirname(path))
    raise ValueError(f'Option {opt_n} screen {step_i} must specify "html" or "html_content"')


def build_board(manifest_path, out_dir=None):
    manifest_abs = os.path.abspath(manifest_path)
    manifest_dir = os.path.dirname(manifest_abs)
    with open(manifest_abs, encoding='utf-8') as f:
        data = json.load(f)

    lang = 'en' if str(data.get('lang', 'zh')).lower().startswith('en') else 'zh'
    S = STRINGS[lang]
    html_lang = 'en' if lang == 'en' else 'zh-CN'

    app = data.get('app') or {}
    app_name = str(app.get('name') or 'App').strip()
    app_sub = str(app.get('subtitle') or '').strip()
    options = data.get('options') or []
    if not options:
        raise ValueError('board.json must contain a non-empty "options" array')

    total = len(options)
    if data.get('subtitle'):
        subtitle = str(data['subtitle']).strip()
    elif app_sub:
        subtitle = S['subtitle_tpl'].format(app=app_name, sub=app_sub, count=total)
    else:
        subtitle = S['subtitle_no_sub'].format(app=app_name, count=total)

    footnote = str(data.get('footnote') or S['default_footnote']).strip()
    arrow_svg = '<svg viewBox="0 0 14 10" aria-hidden="true"><path d="M1 5h11M8.5 1.5L12 5l-3.5 3.5"/></svg>'

    articles = []
    copy_map = {}

    for idx, opt in enumerate(options, 1):
        n = int(opt.get('n') or idx)
        name = str(opt.get('name') or f'Option {n}').strip()
        one_liner = str(opt.get('one_liner') or opt.get('desc') or '').strip()
        recommended = bool(opt.get('recommended'))
        screens = opt.get('screens') or []
        if not screens:
            raise ValueError(f'Option {n} must contain a non-empty "screens" array')

        specs = opt.get('specs') or {}
        default_steps = f'{len(screens)} 屏' if lang == 'zh' else f'{len(screens)} screens'
        spec_steps = str(specs.get('steps') or default_steps).strip()
        spec_value = str(specs.get('first_value') or '').strip()
        spec_perm = str(specs.get('perm_account') or specs.get('permissions') or '').strip()

        wall_bridge = str(opt.get('wall_bridge') or '').strip()
        gate_label = str(opt.get('gate_label') or S['gate_default']).strip()

        strip_parts = []
        for si, sc in enumerate(screens, 1):
            label = str(sc.get('label') or f'Step {si}').strip()
            sc_html = load_screen_html(sc, manifest_dir, n, si)
            srcdoc = html_mod.escape(sc_html, quote=True)
            if si > 1:
                strip_parts.append(f'<div class="cx" aria-hidden="true">{arrow_svg}</div>')
            strip_parts.append(
                f'<div class="step">'
                f'<div class="sl"><i>{si:02d}</i>{html_mod.escape(label)}</div>'
                f'<div class="fit"><div class="dev"><div class="scr-wrap">'
                f'<iframe class="scr-frame" title="{html_mod.escape(name)} - {html_mod.escape(label)}" '
                f'sandbox="allow-scripts" scrolling="no" srcdoc="{srcdoc}"></iframe>'
                f'</div></div></div></div>'
            )

        bridge_span = f'<span>{html_mod.escape(wall_bridge)}</span>' if wall_bridge else ''
        strip_parts.append(
            f'<div class="end" aria-hidden="true"><i class="ln2"></i>{bridge_span}{arrow_svg}</div>'
            f'<div class="gate">{html_mod.escape(gate_label)}</div>'
        )
        tight_cls = ' tight' if len(screens) >= 5 else ''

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

        spec_rows = [f'<div><dt>{html_mod.escape(S["spec_steps"])}</dt><dd>{html_mod.escape(spec_steps)}</dd></div>']
        if spec_value:
            spec_rows.append(f'<div><dt>{html_mod.escape(S["spec_value"])}</dt><dd>{html_mod.escape(spec_value)}</dd></div>')
        if spec_perm:
            spec_rows.append(f'<div><dt>{html_mod.escape(S["spec_perm"])}</dt><dd>{html_mod.escape(spec_perm)}</dd></div>')

        copy_prompt = str(opt.get('copy_prompt') or '').strip()
        if not copy_prompt:
            copy_prompt = S['default_cmd_tpl'].format(n=n, name=name, steps=spec_steps)
        copy_map[str(n)] = copy_prompt

        rec_badge = f'<span class="rec">{html_mod.escape(S["recommended"])}</span>' if recommended else ''
        num_label = f'<b>{n:02d}</b> / {total:02d}'

        articles.append(
            f'<article class="set" data-n="{n}" aria-labelledby="h{n}">'
            f'<div class="top">'
            f'<div class="k"><span>{num_label}</span>{rec_badge}</div>'
            f'<h2 id="h{n}">{html_mod.escape(name)}</h2>'
            f'<p class="one">{html_mod.escape(one_liner)}</p>'
            f'</div>'
            f'<button type="button" class="pick" data-copy="{n}">'
            f'<svg aria-hidden="true"><use href="#i-copy"/></svg>{html_mod.escape(S["copy_btn"])}</button>'
            f'<div class="strip{tight_cls}">{"".join(strip_parts)}</div>'
            f'<div class="notes">'
            f'<div><h3 class="nh">{html_mod.escape(S["specs"])}</h3><dl class="spec">{"".join(spec_rows)}</dl></div>'
            f'<div><h3 class="nh">{html_mod.escape(S["reasons"])}</h3><ol class="why">{"".join(reasons_html)}</ol></div>'
            f'</div></article>'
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
    <h1>{html_mod.escape(S['heading'])}</h1>
    <p>{html_mod.escape(subtitle)}</p>
  </header>
  <section class="sets" aria-label="{html_mod.escape(S['heading'])}">
    {"".join(articles)}
  </section>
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
    ap = argparse.ArgumentParser(description='Build an offline 5-option onboarding flow picker board.')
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
