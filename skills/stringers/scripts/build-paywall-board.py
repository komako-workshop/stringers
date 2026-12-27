#!/usr/bin/env python3
"""Build a self-contained offline 5-option paywall picker board.

    python3 build-paywall-board.py /tmp/stringers-paywall/board.json
    python3 build-paywall-board.py /tmp/stringers-paywall/board.json -o /tmp/stringers-paywall/board

Reads a board manifest (`board.json`) describing up to 5 paywall options, each pointing
to a standalone 390x844 HTML screen (`html` path relative to the manifest, or inline
`html_content`). Local image references inside each option HTML are automatically
inlined as data URIs so the generated `<out>/index.html` works offline via `file://`
with zero external server or framework dependencies.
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
PRICE_BOLD_RE = re.compile(r'((?:首月\s*|First month\s*)?[$€£¥][\d.,]+(?:\s*/\s*(?:年|月|周|yr|year|mo|month|wk|week))?)')

STRINGS = {
    'zh': {
        'page_title': '/paywall 方案看板 · Stringers',
        'brand_sub': '/paywall 方案看板',
        'heading': '挑一套付费墙',
        'subtitle_tpl': '{app} · {sub} · {count} 套风格与卖法各不相同的合规方案，点中一套直接复制发回给 Agent 一次性改好',
        'subtitle_no_sub': '{app} · {count} 套风格与卖法各不相同的合规方案，点中一套直接复制发回给 Agent 一次性改好',
        'recommended': '推荐',
        'pricing': '定价',
        'strategy': '策略',
        'reasons': '这样设计的理由',
        'copy_btn': '复制这套方案',
        'copied_btn': '已复制，粘给 Agent 就行',
        'toast_tpl': '已复制方案 {n}，粘给你的 Agent 即可一次性改好',
        'prompt_fallback': '浏览器没让复制，请手动复制这句话：',
        'default_cmd_tpl': '用方案 {n}（{name}，{pricing}）一次性把当前项目的付费墙改好',
        'default_footnote': '所有方案均已默认补齐关闭按钮、恢复购买、真实续订说明与条款链接，无需手动逐条确认。',
    },
    'en': {
        'page_title': '/paywall Options Board · Stringers',
        'brand_sub': '/paywall options',
        'heading': 'Pick a paywall',
        'subtitle_tpl': '{app} · {sub} · {count} distinct, review-ready paywall directions — copy one to implement it in one shot',
        'subtitle_no_sub': '{app} · {count} distinct, review-ready paywall directions — copy one to implement it in one shot',
        'recommended': 'Recommended',
        'pricing': 'Pricing',
        'strategy': 'Strategy',
        'reasons': 'Why this design works',
        'copy_btn': 'Copy this option',
        'copied_btn': 'Copied — paste back to your Agent',
        'toast_tpl': 'Copied Option {n} — paste back to your Agent to build it in one shot',
        'prompt_fallback': 'Clipboard unavailable. Copy this line manually:',
        'default_cmd_tpl': 'Implement Option {n} ({name}, {pricing}) for this project\'s paywall in one shot.',
        'default_footnote': 'Every option includes a close control, Restore Purchases, clear renewal disclosure, and Terms/Privacy links by default.',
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
  --bg:#faf9f5;--ink:#121211;--ink2:#4a4945;--ink3:#74726b;--line:#e7e4dc;
  --up:#0d7a53;
  --sans:-apple-system,BlinkMacSystemFont,"SF Pro Display","SF Pro Text","Inter","Segoe UI","PingFang SC","Hiragino Sans GB","Noto Sans CJK SC","Noto Sans SC",sans-serif;
  --ease:cubic-bezier(.2,.7,.2,1);
}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:var(--bg);color:var(--ink);font-family:var(--sans);-webkit-font-smoothing:antialiased;-webkit-text-size-adjust:100%;overflow-x:clip}
a{color:inherit;text-decoration:none}
button{font:inherit;color:inherit;cursor:pointer;border:0;background:none;text-align:inherit;-webkit-tap-highlight-color:transparent;touch-action:manipulation}
svg{display:block;flex:none;fill:none;stroke:currentColor;stroke-linecap:round;stroke-linejoin:round}
:focus-visible{outline:2px solid var(--up);outline-offset:3px}

.wrap{max-width:1036px;margin:0 auto;padding:20px 28px 80px}
.brand{display:flex;align-items:center;gap:8px;min-height:40px;font-size:13px;color:var(--ink2);white-space:nowrap}
.brand a{display:flex;align-items:center;gap:8px;color:var(--ink)}
.brand b{font-weight:600}.brand em{font-style:normal;color:var(--ink3)}
.hd{padding:44px 0 48px}
.hd h1{font-size:40px;line-height:1.2;font-weight:700;letter-spacing:-.03em}
.hd p{margin-top:12px;font-size:15px;line-height:1.7;color:var(--ink2);text-wrap:pretty}

.set{display:grid;grid-template-columns:320px minmax(0,1fr);gap:64px;align-items:center;padding:56px 0;border-top:1px solid var(--line)}
.inf{min-width:0}
.k{display:flex;align-items:center;gap:12px;height:22px;font-size:13px;line-height:22px;color:var(--ink3);font-variant-numeric:tabular-nums}
.k b{font-weight:600;color:var(--ink)}
.k .rec{padding:0 7px;border-radius:4px;box-shadow:inset 0 0 0 1px rgba(13,122,83,.42);color:var(--up);font-size:12px;line-height:20px;font-weight:550}
.inf h2{margin-top:12px;font-size:26px;line-height:34px;font-weight:700;letter-spacing:-.025em;text-wrap:balance}
.one{margin-top:6px;font-size:16px;line-height:1.6;color:var(--ink2);text-wrap:pretty}
.mt{display:grid;grid-template-columns:1.12fr 1fr;gap:32px;margin-top:24px;padding-bottom:24px;border-bottom:1px solid var(--line)}
.mt dt,.why-h{font-size:13px;line-height:20px;font-weight:400;color:var(--ink3)}
.mt dd{font-size:14px;line-height:24px;color:var(--ink2);font-variant-numeric:tabular-nums}
.mt dt+dd{margin-top:4px}
.mt dd b{font-weight:650;color:var(--ink)}
.why-h{margin-top:24px}
.why{list-style:none;counter-reset:w;margin-top:12px;display:grid;gap:16px}
.why li{counter-increment:w;position:relative;padding-left:26px;font-size:14px;line-height:1.7;color:var(--ink2);text-wrap:pretty}
.why li::before{content:counter(w);position:absolute;left:0;top:0;font-size:14px;line-height:23px;color:var(--ink3);font-variant-numeric:tabular-nums}
.why b{display:block;font-size:15px;line-height:23px;font-weight:650;color:var(--ink);margin-bottom:2px}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;height:44px;padding:0 24px;border-radius:999px;font-size:14px;font-weight:600;white-space:nowrap;transition:background .18s,color .18s,box-shadow .18s,transform .18s}
.btn svg{width:14px;height:14px}
.btn:active{transform:scale(.98)}
.pick{min-width:168px;margin-top:28px;background:var(--ink);color:#fff}
.pick:hover{background:#2c2b29}
.pick.copied,.pick.copied:hover{background:var(--up);color:#fff}
.ft{padding-top:28px;border-top:1px solid var(--line);font-size:13px;line-height:1.7;color:var(--ink3)}

.toast{position:fixed;left:50%;bottom:28px;z-index:200;display:flex;align-items:center;gap:10px;width:max-content;max-width:calc(100vw - 32px);padding:9px 16px 9px 10px;border-radius:999px;background:rgba(18,18,17,.94);color:#fff;font-size:13px;font-weight:600;line-height:1.45;box-shadow:0 24px 60px -16px rgba(0,0,0,.55);transform:translate(-50%,24px) scale(.96);opacity:0;pointer-events:none;transition:transform .3s var(--ease),opacity .2s}
.toast.on{transform:translate(-50%,0);opacity:1}
.toast i{flex:none;display:grid;place-items:center;width:24px;height:24px;border-radius:50%;background:#fff;color:var(--ink)}
.toast svg{width:12px;height:12px}

/* Floating iPhone bezel (390x844 inner screen scaled cleanly) */
.fit{--s:.74;width:calc(404px*var(--s));height:calc(858px*var(--s));justify-self:center}
.dev{width:404px;height:858px;padding:7px;border-radius:57px;background:#161617;box-shadow:0 0 0 1px rgba(71,71,75,.85),0 2px 6px rgba(18,18,17,.08),0 22px 42px -18px rgba(18,18,17,.22),0 50px 80px -38px rgba(18,18,17,.26);transform:scale(var(--s));transform-origin:0 0}
.scr-wrap{position:relative;width:390px;height:844px;border-radius:50px;overflow:hidden;background:#000}
.scr-wrap::before{content:"";position:absolute;left:50%;top:11px;z-index:4;width:114px;height:32px;margin-left:-57px;border-radius:16px;background:#000;pointer-events:none}
.scr-wrap::after{content:"";position:absolute;left:50%;bottom:8px;z-index:4;width:136px;height:5px;margin-left:-68px;border-radius:3px;background:rgba(128,128,128,.45);pointer-events:none}
.scr-frame{display:block;width:390px;height:844px;border:0;background:transparent}

@media(max-width:860px){
  .wrap{padding:12px 18px 64px}
  .hd{padding:24px 0 28px}.hd h1{font-size:28px}.hd p{font-size:14px}
  .set{grid-template-columns:1fr;gap:28px;padding:36px 0}
  .fit{--s:.78}
  .inf h2{font-size:22px;line-height:30px}
  .mt{grid-template-columns:1fr;gap:14px}
  .pick{width:100%}
}
@media(max-width:399px){.fit{--s:.72}}
@media(max-width:359px){.fit{--s:.66}}
"""


def inline_local_assets(doc_html, base_dir):
    """Inline local relative image files inside an option HTML so the board stays portable."""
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


def normalize_list(val):
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    if isinstance(val, str):
        parts = [p.strip() for p in re.split(r'\s*[·+]\s*', val) if p.strip()]
        return parts or ([val.strip()] if val.strip() else [])
    return []


def format_price_line(text):
    escaped = html_mod.escape(text)
    return PRICE_BOLD_RE.sub(r'<b>\1</b>', escaped)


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
    if app_sub:
        subtitle = S['subtitle_tpl'].format(app=app_name, sub=app_sub, count=total)
    else:
        subtitle = S['subtitle_no_sub'].format(app=app_name, count=total)

    footnote = str(data.get('footnote') or S['default_footnote']).strip()

    articles = []
    copy_map = {}

    for idx, opt in enumerate(options, 1):
        n = int(opt.get('n') or idx)
        name = str(opt.get('name') or f'Option {n}').strip()
        one_liner = str(opt.get('one_liner') or opt.get('desc') or '').strip()
        recommended = bool(opt.get('recommended'))
        pricing_lines = normalize_list(opt.get('pricing') or opt.get('price') or '')
        strategy_lines = normalize_list(opt.get('strategy') or opt.get('meta') or '')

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

        if opt.get('html_content'):
            screen_html = str(opt['html_content'])
            screen_dir = manifest_dir
        elif opt.get('html'):
            screen_path = os.path.normpath(os.path.join(manifest_dir, str(opt['html'])))
            if not os.path.isfile(screen_path):
                raise FileNotFoundError(f'Option {n} HTML not found: {screen_path}')
            with open(screen_path, encoding='utf-8') as sf:
                screen_html = sf.read()
            screen_dir = os.path.dirname(screen_path)
        else:
            raise ValueError(f'Option {n} must specify "html" (file path) or "html_content"')

        screen_html = inline_local_assets(screen_html, screen_dir)
        srcdoc_attr = html_mod.escape(screen_html, quote=True)

        pricing_summary = ' + '.join(pricing_lines) if pricing_lines else ''
        copy_prompt = str(opt.get('copy_prompt') or '').strip()
        if not copy_prompt:
            copy_prompt = S['default_cmd_tpl'].format(n=n, name=name, pricing=pricing_summary)
        copy_map[str(n)] = copy_prompt

        price_dd = ''.join(f'<dd>{format_price_line(x)}</dd>' for x in pricing_lines)
        strat_dd = ''.join(f'<dd>{html_mod.escape(x)}</dd>' for x in strategy_lines)
        rec_badge = f'<span class="rec">{html_mod.escape(S["recommended"])}</span>' if recommended else ''
        num_label = f'<b>{n:02d}</b> / {total:02d}'

        articles.append(
            f'<article class="set" data-n="{n}" aria-labelledby="h{n}">'
            f'<div class="fit"><div class="dev"><div class="scr-wrap">'
            f'<iframe class="scr-frame" title="{html_mod.escape(name)}" sandbox="allow-scripts" '
            f'scrolling="no" srcdoc="{srcdoc_attr}"></iframe>'
            f'</div></div></div>'
            f'<div class="inf">'
            f'<div class="k"><span>{num_label}</span>{rec_badge}</div>'
            f'<h2 id="h{n}">{html_mod.escape(name)}</h2>'
            f'<p class="one">{html_mod.escape(one_liner)}</p>'
            f'<dl class="mt"><div><dt>{html_mod.escape(S["pricing"])}</dt>{price_dd}</div>'
            f'<div><dt>{html_mod.escape(S["strategy"])}</dt>{strat_dd}</div></dl>'
            f'<h3 class="why-h">{html_mod.escape(S["reasons"])}</h3>'
            f'<ol class="why">{"".join(reasons_html)}</ol>'
            f'<button type="button" class="btn pick" data-copy="{n}">'
            f'<svg aria-hidden="true"><use href="#i-copy"/></svg>{html_mod.escape(S["copy_btn"])}</button>'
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
    ap = argparse.ArgumentParser(description='Build an offline 5-option paywall picker board.')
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
