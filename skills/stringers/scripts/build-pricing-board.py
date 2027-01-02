#!/usr/bin/env python3
"""Build a self-contained offline pricing options board (Version A warm-paper editorial gallery).

    python3 build-pricing-board.py /tmp/stringers-pricing/board.json
    python3 build-pricing-board.py /tmp/stringers-pricing/board.json -o /tmp/stringers-pricing/board

Reads a board manifest (`board.json`) describing 3 (or up to 5) distinct pricing options,
each rendered as a clean one-per-row editorial pair: left pricing ladder card (plans,
category benchmark quartile ruler, unit economics from pricing-calc.py, global PPP preview),
right strategy specs, 3 evidence-backed reasons, and one direct Copy button.
Zero external runtime dependencies; works completely offline via `file://`.
"""
import argparse
import html as html_mod
import json
import os
import re
import sys

PRICE_BOLD_RE = re.compile(r'((?:[$€£¥₩₹]|CA\$|A\$|NT\$|R\$)[\d.,]+(?:\s*/\s*(?:年|月|周|季|yr|year|mo|month|wk|week|qtr))?)')

STRINGS = {
    'zh': {
        'page_title': '/pricing 定价方案看板 · Stringers',
        'brand_sub': '/pricing 定价方案看板',
        'heading': '挑一套定价方案',
        'subtitle_tpl': '{app} · {sub} · {count} 套基于真实同行定价与毛利测算的方案，挑中一套直接复制发回给 Agent 生成上架配置',
        'subtitle_no_sub': '{app} · {count} 套基于真实同行定价与毛利测算的方案，挑中一套直接复制发回给 Agent 生成上架配置',
        'recommended': '推荐',
        'preselected': '默认选中',
        'wall_label': '墙型与试用',
        'fit_label': '适用与取舍',
        'reasons': '这样定价的理由',
        'copy_btn': '复制这套方案',
        'copied_btn': '已复制，粘给 Agent 就行',
        'toast_tpl': '已复制方案 {n}，粘给你的 Agent 即可输出完整上架配置 / 更新代码',
        'prompt_fallback': '浏览器没让复制，请手动复制这句话：',
        'default_cmd_tpl': '用定价方案 {n}（{name}：{summary}），请帮我生成完整的 App Store Connect 商品配置表与分区定价，并按需更新项目内购配置。',
        'default_footnote': '美区价格为基准锚点；实际净到手按苹果 15% 小微计划 / 30% 标准抽成与预估单用户成本由脚本精确测算。转化率与 LTV 需上线后以实测为准。',
        'ppp_label': '全球主要市场参考价',
        'ppp_more': '展开 11 国分区价',
        'peers_heading': '同赛道真实同行定价参考',
        'peers_sub': '以下为本次测算直接参考的真实上架 App 定价（收入为第三方估算；收费差评占比指 1–2★ 评价中吐槽付费墙、试用或扣费的比例）',
        'col_app': 'App',
        'col_rev': '估月流水',
        'col_price': '真实定价',
        'col_backlash': '收费差评',
        'col_source': '来源',
        'p25': 'P25',
        'median': '中位',
        'p75': 'P75',
        'this_plan': '本方案',
    },
    'en': {
        'page_title': '/pricing Options Board · Stringers',
        'brand_sub': '/pricing options',
        'heading': 'Pick a pricing ladder',
        'subtitle_tpl': '{app} · {sub} · {count} pricing ladders grounded in real peer prices and deterministic margin math — copy one to generate your App Store Connect sheet',
        'subtitle_no_sub': '{app} · {count} pricing ladders grounded in real peer prices and deterministic margin math — copy one to generate your App Store Connect sheet',
        'recommended': 'Recommended',
        'preselected': 'Preselected',
        'wall_label': 'Wall & trial',
        'fit_label': 'Best fit & tradeoff',
        'reasons': 'Why this pricing works',
        'copy_btn': 'Copy this option',
        'copied_btn': 'Copied — paste back to your Agent',
        'toast_tpl': 'Copied Option {n} — paste back to your Agent for App Store Connect setup',
        'prompt_fallback': 'Clipboard unavailable. Copy this line manually:',
        'default_cmd_tpl': 'Use Pricing Option {n} ({name}: {summary}). Generate the full App Store Connect product sheet and localized PPP tiers, and update project IAP config if applicable.',
        'default_footnote': 'US USD is the anchor tier; net proceeds and margins are computed deterministically after 15%/30% store cut and variable API cost. Real conversion and LTV depend on live post-launch data.',
        'ppp_label': 'Major market PPP tiers',
        'ppp_more': 'All 11 markets',
        'peers_heading': 'Comparable earning apps referenced',
        'peers_sub': 'Real listed prices from Stringers pricing & real-device flows libraries (revenue is a third-party estimate; backlash is the share of 1–2★ reviews citing paywall, trial, or charges)',
        'col_app': 'App',
        'col_rev': 'Est. Rev/mo',
        'col_price': 'Real pricing',
        'col_backlash': 'Backlash',
        'col_source': 'Source',
        'p25': 'P25',
        'median': 'Median',
        'p75': 'P75',
        'this_plan': 'This plan',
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
  --bg:#faf9f5;--card:#ffffff;--ink:#121211;--ink2:#4a4945;--ink3:#74726b;--line:#e7e4dc;--line2:#efede6;
  --up:#0d7a53;--up-soft:rgba(13,122,83,.09);--warn:#b45309;--warn-soft:rgba(180,83,9,.09);
  --sans:-apple-system,BlinkMacSystemFont,"SF Pro Display","SF Pro Text","Inter","Segoe UI","PingFang SC","Hiragino Sans GB","Noto Sans CJK SC","Noto Sans SC",sans-serif;
  --ease:cubic-bezier(.2,.7,.2,1);
}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:var(--bg);color:var(--ink);font-family:var(--sans);-webkit-font-smoothing:antialiased;-webkit-text-size-adjust:100%;overflow-x:clip}
a{color:inherit;text-decoration:none}
button{font:inherit;color:inherit;cursor:pointer;border:0;background:none;text-align:inherit;-webkit-tap-highlight-color:transparent;touch-action:manipulation}
svg{display:block;flex:none;fill:none;stroke:currentColor;stroke-linecap:round;stroke-linejoin:round}
:focus-visible{outline:2px solid var(--up);outline-offset:3px}

.wrap{max-width:1060px;margin:0 auto;padding:20px 28px 88px}
.brand{display:flex;align-items:center;gap:8px;min-height:40px;font-size:13px;color:var(--ink2);white-space:nowrap}
.brand a{display:flex;align-items:center;gap:8px;color:var(--ink)}
.brand b{font-weight:600}.brand em{font-style:normal;color:var(--ink3)}
.hd{padding:44px 0 48px}
.hd h1{font-size:40px;line-height:1.2;font-weight:700;letter-spacing:-.03em}
.hd p{margin-top:12px;font-size:15px;line-height:1.7;color:var(--ink2);text-wrap:pretty;max-width:740px}

/* One-per-row editorial pair */
.set{display:grid;grid-template-columns:408px minmax(0,1fr);gap:56px;align-items:center;padding:52px 0;border-top:1px solid var(--line)}

/* Left: Swiss pricing card */
.pcard{background:var(--card);border:1px solid var(--line);border-radius:20px;padding:24px;box-shadow:0 1px 2px rgba(18,18,17,.03),0 14px 36px -22px rgba(18,18,17,.14)}
.pcard-top{display:flex;align-items:center;justify-content:space-between;gap:10px;padding-bottom:16px;border-bottom:1px solid var(--line2)}
.pcard-tag{font-size:12px;font-weight:600;color:var(--ink);letter-spacing:.01em}
.pcard-wall{font-size:12px;color:var(--ink3);white-space:nowrap}

.tiers{display:grid;gap:10px;margin-top:16px}
.tier{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:13px 14px;border-radius:12px;border:1px solid var(--line2);background:#fcfbf8;font-variant-numeric:tabular-nums}
.tier.pre{border-color:rgba(13,122,83,.42);background:var(--up-soft)}
.tier-l{min-width:0}
.tier-name{display:flex;align-items:center;gap:7px;font-size:14px;font-weight:650;color:var(--ink);line-height:1.35}
.tier-pill{display:inline-block;padding:1px 6px;border-radius:4px;background:var(--up);color:#fff;font-size:11px;font-weight:600;line-height:17px}
.tier-pill.soft{background:rgba(18,18,17,.07);color:var(--ink2)}
.tier-sub{margin-top:3px;font-size:12px;color:var(--ink3);line-height:1.4}
.tier-r{text-align:right;flex:none}
.tier-price{font-size:18px;font-weight:700;letter-spacing:-.02em;color:var(--ink);line-height:1.2}
.tier-equiv{margin-top:2px;font-size:11.5px;color:var(--ink3)}

/* Category benchmark quartile bar */
.bm{margin-top:18px;padding-top:16px;border-top:1px solid var(--line2)}
.bm-h{display:flex;align-items:baseline;justify-content:space-between;gap:8px;font-size:12px;color:var(--ink3)}
.bm-h b{color:var(--ink);font-weight:600;font-variant-numeric:tabular-nums}
.bm-track{position:relative;height:6px;margin:12px 0 8px;border-radius:999px;background:#ece9e0}
.bm-iqr{position:absolute;top:0;height:6px;border-radius:999px;background:rgba(18,18,17,.16)}
.bm-med{position:absolute;top:-3px;width:2px;height:12px;border-radius:2px;background:var(--ink3);transform:translateX(-50%)}
.bm-pin{position:absolute;top:50%;width:12px;height:12px;border-radius:50%;background:var(--up);border:2px solid #fff;box-shadow:0 0 0 1px var(--up),0 2px 6px rgba(13,122,83,.35);transform:translate(-50%,-50%)}
.bm-scale{display:flex;justify-content:space-between;font-size:11px;color:var(--ink3);font-variant-numeric:tabular-nums}

/* Deterministic unit economics strip */
.econ{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:16px;padding-top:16px;border-top:1px solid var(--line2);font-variant-numeric:tabular-nums}
.econ-k{font-size:11px;color:var(--ink3);line-height:1.35}
.econ-v{margin-top:3px;font-size:14px;font-weight:650;color:var(--ink);line-height:1.3}
.econ-s{margin-top:2px;font-size:11px;color:var(--ink3);line-height:1.3}
.econ-warn{margin-top:10px;padding:8px 10px;border-radius:8px;background:var(--warn-soft);color:var(--warn);font-size:12px;line-height:1.45}

/* Compact PPP strip */
.ppp{margin-top:14px;padding-top:12px;border-top:1px solid var(--line2);font-size:11.5px;line-height:1.55;color:var(--ink3);font-variant-numeric:tabular-nums}
.ppp b{color:var(--ink2);font-weight:600}
.ppp details{margin-top:6px}
.ppp summary{cursor:pointer;color:var(--ink2);font-weight:550;list-style:none;display:inline-flex;align-items:center;gap:4px}
.ppp summary::-webkit-details-marker{display:none}
.ppp-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:4px 10px;margin-top:8px;padding-top:8px;border-top:1px dashed var(--line)}
.ppp-cell{display:flex;justify-content:space-between;gap:4px}
.ppp-cell span{color:var(--ink3)}
.ppp-cell b{color:var(--ink);font-weight:600}

/* Right: editorial rationale (matches /paywall & /onboarding Version A) */
.inf{min-width:0}
.k{display:flex;align-items:center;gap:12px;height:22px;font-size:13px;line-height:22px;color:var(--ink3);font-variant-numeric:tabular-nums}
.k b{font-weight:600;color:var(--ink)}
.k .rec{padding:0 7px;border-radius:4px;box-shadow:inset 0 0 0 1px rgba(13,122,83,.42);color:var(--up);font-size:12px;line-height:20px;font-weight:550}
.inf h2{margin-top:12px;font-size:26px;line-height:34px;font-weight:700;letter-spacing:-.025em;text-wrap:balance}
.one{margin-top:6px;font-size:16px;line-height:1.6;color:var(--ink2);text-wrap:pretty}
.mt{display:grid;grid-template-columns:1fr 1fr;gap:28px;margin-top:24px;padding-bottom:24px;border-bottom:1px solid var(--line)}
.mt dt,.why-h{font-size:13px;line-height:20px;font-weight:400;color:var(--ink3)}
.mt dd{font-size:14px;line-height:24px;color:var(--ink2);font-variant-numeric:tabular-nums}
.mt dt+dd{margin-top:4px}
.mt dd b{font-weight:650;color:var(--ink)}
.why-h{margin-top:24px}
.why{list-style:none;counter-reset:w;margin-top:12px;display:grid;gap:16px}
.why li{counter-increment:w;position:relative;padding-left:26px;font-size:14px;line-height:1.7;color:var(--ink2);text-wrap:pretty}
.why li::before{content:counter(w);position:absolute;left:0;top:0;font-size:14px;line-height:23px;color:var(--ink3);font-variant-numeric:tabular-nums}
.why b{display:block;font-size:15px;line-height:23px;font-weight:650;color:var(--ink);margin-bottom:2px}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;height:44px;padding:0 24px;border-radius:999px;font-size:14px;font-weight:600;white-space:nowrap;transition:background .18s,color .18s,transform .18s}
.btn svg{width:14px;height:14px}
.btn:active{transform:scale(.98)}
.pick{min-width:168px;margin-top:28px;background:var(--ink);color:#fff}
.pick:hover{background:#2c2b29}
.pick.copied,.pick.copied:hover{background:var(--up);color:#fff}

/* Comparable peers reference table (clean typography, zero screenshots) */
.peers{padding:44px 0 36px;border-top:1px solid var(--line)}
.peers h3{font-size:18px;font-weight:650;letter-spacing:-.015em}
.peers .psub{margin-top:6px;font-size:13px;line-height:1.65;color:var(--ink3);max-width:740px}
.ptbl-wrap{margin-top:18px;overflow-x:auto}
.ptbl{width:100%;border-collapse:collapse;font-size:13px;font-variant-numeric:tabular-nums}
.ptbl th{text-align:left;font-weight:500;color:var(--ink3);padding:8px 12px 10px 0;border-bottom:1px solid var(--line);white-space:nowrap}
.ptbl td{padding:11px 12px 11px 0;border-bottom:1px solid var(--line2);color:var(--ink2);vertical-align:top}
.ptbl td:first-child{font-weight:600;color:var(--ink)}
.ptbl .bl-hi{color:var(--warn);font-weight:600}

.ft{padding-top:28px;border-top:1px solid var(--line);font-size:13px;line-height:1.7;color:var(--ink3)}

.toast{position:fixed;left:50%;bottom:28px;z-index:200;display:flex;align-items:center;gap:10px;width:max-content;max-width:calc(100vw - 32px);padding:9px 16px 9px 10px;border-radius:999px;background:rgba(18,18,17,.94);color:#fff;font-size:13px;font-weight:600;line-height:1.45;box-shadow:0 24px 60px -16px rgba(0,0,0,.55);transform:translate(-50%,24px) scale(.96);opacity:0;pointer-events:none;transition:transform .3s var(--ease),opacity .2s}
.toast.on{transform:translate(-50%,0);opacity:1}
.toast i{flex:none;display:grid;place-items:center;width:24px;height:24px;border-radius:50%;background:#fff;color:var(--ink)}
.toast svg{width:12px;height:12px}

@media(max-width:920px){
  .wrap{padding:12px 18px 64px}
  .hd{padding:24px 0 28px}.hd h1{font-size:28px}.hd p{font-size:14px}
  .set{grid-template-columns:1fr;gap:28px;padding:36px 0}
  .inf h2{font-size:22px;line-height:30px}
  .mt{grid-template-columns:1fr;gap:14px}
  .pick{width:100%}
}
"""


def normalize_list(val):
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    if isinstance(val, str):
        parts = [p.strip() for p in re.split(r'\s*[·]\s*', val) if p.strip()]
        return parts or ([val.strip()] if val.strip() else [])
    return []


def format_price_inline(text):
    return PRICE_BOLD_RE.sub(r'<b>\1</b>', html_mod.escape(text))


def render_benchmark(bm, S):
    if not isinstance(bm, dict):
        return ''
    try:
        p25 = float(bm['p25'])
        med = float(bm['median'])
        p75 = float(bm['p75'])
        cur = float(bm['current'])
    except (KeyError, TypeError, ValueError):
        return ''
    lo = min(p25, cur) * 0.72
    hi = max(p75, cur) * 1.18
    span = max(hi - lo, 0.01)

    def pct(v):
        return max(3.0, min(97.0, (v - lo) / span * 100.0))

    p25_p, med_p, p75_p, cur_p = pct(p25), pct(med), pct(p75), pct(cur)
    label = html_mod.escape(str(bm.get('label') or ''))
    note = html_mod.escape(str(bm.get('note') or f'{S["this_plan"]} ${cur:.2f}'))
    return (
        f'<div class="bm">'
        f'<div class="bm-h"><span>{label}</span><b>{note}</b></div>'
        f'<div class="bm-track">'
        f'<div class="bm-iqr" style="left:{p25_p:.1f}%;width:{max(2.0, p75_p - p25_p):.1f}%"></div>'
        f'<div class="bm-med" style="left:{med_p:.1f}%" title="{S["median"]} ${med:.2f}"></div>'
        f'<div class="bm-pin" style="left:{cur_p:.1f}%" title="{S["this_plan"]} ${cur:.2f}"></div>'
        f'</div>'
        f'<div class="bm-scale"><span>{S["p25"]} ${p25:.2f}</span><span>{S["median"]} ${med:.2f}</span><span>{S["p75"]} ${p75:.2f}</span></div>'
        f'</div>'
    )


def render_econ(econ):
    if not isinstance(econ, dict):
        return ''
    metrics = econ.get('metrics') or []
    cells = []
    for m in metrics[:3]:
        k = html_mod.escape(str(m.get('label', '')))
        v = html_mod.escape(str(m.get('value', '')))
        s = html_mod.escape(str(m.get('sub', '')))
        cells.append(f'<div><div class="econ-k">{k}</div><div class="econ-v">{v}</div>' + (f'<div class="econ-s">{s}</div>' if s else '') + '</div>')
    warn = str(econ.get('warning') or '').strip()
    warn_html = f'<div class="econ-warn">{html_mod.escape(warn)}</div>' if warn else ''
    return (f'<div class="econ">{"".join(cells)}</div>' if cells else '') + warn_html


def render_ppp(ppp, S):
    if not ppp:
        return ''
    if isinstance(ppp, str):
        return f'<div class="ppp"><b>{html_mod.escape(S["ppp_label"])}：</b>{html_mod.escape(ppp)}</div>'
    if isinstance(ppp, list):
        top = ppp[:5]
        summary_line = ' · '.join(f'{html_mod.escape(str(x.get("code", "")))} {html_mod.escape(str(x.get("formatted", "")))}' for x in top)
        more_html = ''
        if len(ppp) > 5:
            cells = ''.join(
                f'<div class="ppp-cell"><span>{html_mod.escape(str(x.get("code", "")))}</span><b>{html_mod.escape(str(x.get("formatted", "")))}</b></div>'
                for x in ppp
            )
            more_html = f'<details><summary>{html_mod.escape(S["ppp_more"])} ▾</summary><div class="ppp-grid">{cells}</div></details>'
        return f'<div class="ppp"><b>{html_mod.escape(S["ppp_label"])}：</b>{summary_line}{more_html}</div>'
    return ''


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
    if app.get('board_subtitle'):
        subtitle = str(app['board_subtitle']).strip()
    elif app_sub:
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
        card_tag = str(opt.get('card_tag') or opt.get('position') or name).strip()
        wall_short = str(opt.get('wall_short') or '').strip()

        tiers = opt.get('tiers') or []
        tier_rows = []
        tier_summary_parts = []
        for t in tiers:
            t_name = html_mod.escape(str(t.get('name') or '').strip())
            t_price = html_mod.escape(str(t.get('price') or '').strip())
            t_equiv = html_mod.escape(str(t.get('equiv') or '').strip())
            t_sub = html_mod.escape(str(t.get('trial') or t.get('note') or '').strip())
            t_badge = str(t.get('badge') or '').strip()
            is_pre = bool(t.get('preselected'))
            badge_html = ''
            if is_pre and not t_badge:
                badge_html = f'<span class="tier-pill">{html_mod.escape(S["preselected"])}</span>'
            elif t_badge:
                pill_cls = 'tier-pill' if is_pre else 'tier-pill soft'
                badge_html = f'<span class="{pill_cls}">{html_mod.escape(t_badge)}</span>'
            tier_rows.append(
                f'<div class="tier{" pre" if is_pre else ""}">'
                f'<div class="tier-l"><div class="tier-name">{t_name}{badge_html}</div>'
                + (f'<div class="tier-sub">{t_sub}</div>' if t_sub else '')
                + f'</div><div class="tier-r"><div class="tier-price">{t_price}</div>'
                + (f'<div class="tier-equiv">{t_equiv}</div>' if t_equiv else '')
                + '</div></div>'
            )
            tier_summary_parts.append(f'{t.get("name", "")} {t.get("price", "")}'.strip())

        bm_html = render_benchmark(opt.get('benchmark'), S)
        econ_html = render_econ(opt.get('economics'))
        ppp_html = render_ppp(opt.get('ppp'), S)

        wall_lines = normalize_list(opt.get('wall') or opt.get('strategy') or '')
        fit_lines = normalize_list(opt.get('fit') or opt.get('tradeoff') or '')
        wall_dd = ''.join(f'<dd>{format_price_inline(x)}</dd>' for x in wall_lines)
        fit_dd = ''.join(f'<dd>{format_price_inline(x)}</dd>' for x in fit_lines)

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

        summary = ' + '.join(tier_summary_parts)
        copy_prompt = str(opt.get('copy_prompt') or '').strip()
        if not copy_prompt:
            copy_prompt = S['default_cmd_tpl'].format(n=n, name=name, summary=summary)
        copy_map[str(n)] = copy_prompt

        rec_badge = f'<span class="rec">{html_mod.escape(S["recommended"])}</span>' if recommended else ''
        num_label = f'<b>{n:02d}</b> / {total:02d}'

        articles.append(
            f'<article class="set" data-n="{n}" aria-labelledby="h{n}">'
            f'<div class="pcard">'
            f'<div class="pcard-top"><span class="pcard-tag">{html_mod.escape(card_tag)}</span>'
            f'<span class="pcard-wall">{html_mod.escape(wall_short)}</span></div>'
            f'<div class="tiers">{"".join(tier_rows)}</div>'
            f'{bm_html}{econ_html}{ppp_html}'
            f'</div>'
            f'<div class="inf">'
            f'<div class="k"><span>{num_label}</span>{rec_badge}</div>'
            f'<h2 id="h{n}">{html_mod.escape(name)}</h2>'
            f'<p class="one">{html_mod.escape(one_liner)}</p>'
            f'<dl class="mt"><div><dt>{html_mod.escape(S["wall_label"])}</dt>{wall_dd}</div>'
            f'<div><dt>{html_mod.escape(S["fit_label"])}</dt>{fit_dd}</div></dl>'
            f'<h3 class="why-h">{html_mod.escape(S["reasons"])}</h3>'
            f'<ol class="why">{"".join(reasons_html)}</ol>'
            f'<button type="button" class="btn pick" data-copy="{n}">'
            f'<svg aria-hidden="true"><use href="#i-copy"/></svg>{html_mod.escape(S["copy_btn"])}</button>'
            f'</div></article>'
        )

    peers = data.get('peers') or []
    peers_html = ''
    if peers:
        rows = []
        for p in peers:
            bl = str(p.get('backlash') or '—').strip()
            bl_hi = False
            m_bl = re.search(r'(\d+(?:\.\d+)?)', bl)
            if m_bl and float(m_bl.group(1)) >= 40:
                bl_hi = True
            rows.append(
                f'<tr><td>{html_mod.escape(str(p.get("name", "")))}</td>'
                f'<td>{html_mod.escape(str(p.get("rev", "—")))}</td>'
                f'<td>{html_mod.escape(str(p.get("pricing", "—")))}</td>'
                f'<td class="{"bl-hi" if bl_hi else ""}">{html_mod.escape(bl)}</td>'
                f'<td>{html_mod.escape(str(p.get("source", "")))}</td></tr>'
            )
        peers_html = (
            f'<section class="peers" aria-labelledby="peers-h">'
            f'<h3 id="peers-h">{html_mod.escape(S["peers_heading"])}</h3>'
            f'<p class="psub">{html_mod.escape(S["peers_sub"])}</p>'
            f'<div class="ptbl-wrap"><table class="ptbl"><thead><tr>'
            f'<th>{html_mod.escape(S["col_app"])}</th><th>{html_mod.escape(S["col_rev"])}</th>'
            f'<th>{html_mod.escape(S["col_price"])}</th><th>{html_mod.escape(S["col_backlash"])}</th>'
            f'<th>{html_mod.escape(S["col_source"])}</th>'
            f'</tr></thead><tbody>{"".join(rows)}</tbody></table></div></section>'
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
  {"".join(articles)}
  {peers_html}
  <footer class="ft">{html_mod.escape(footnote)}</footer>
</main>

<div class="toast" id="toast" role="status" aria-live="polite"><i><svg><use href="#i-ok"/></svg></i><span id="tMsg"></span></div>

<svg width="0" height="0" style="position:absolute" aria-hidden="true">
  <symbol id="i-copy" viewBox="0 0 16 16" stroke-width="1.6"><rect x="5" y="5" width="8.5" height="8.5" rx="1.6"/><path d="M11 5V3.5A1.5 1.5 0 0 0 9.5 2H3.5A1.5 1.5 0 0 0 2 3.5v6A1.5 1.5 0 0 0 3.5 11H5"/></symbol>
  <symbol id="i-ok" viewBox="0 0 16 16" stroke-width="2.2"><path d="m3 8.5 3.3 3.3L13 4.8"/></symbol>
</svg>

<script>
(() => {{
  const CFG = {js_cfg};
  const toast = document.getElementById('toast');
  const tMsg = document.getElementById('tMsg');
  let toastTimer = 0;

  function showToast(msg) {{
    tMsg.textContent = msg;
    toast.classList.add('on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove('on'), 2600);
  }}

  async function copyText(text) {{
    try {{
      if (navigator.clipboard && window.isSecureContext) {{
        await navigator.clipboard.writeText(text);
        return true;
      }}
    }} catch (_) {{}}
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.cssText = 'position:fixed;top:-9999px;left:-9999px';
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try {{ ok = document.execCommand('copy'); }} catch (_) {{}}
    document.body.removeChild(ta);
    return ok;
  }}

  document.querySelectorAll('[data-copy]').forEach(btn => {{
    btn.addEventListener('click', async () => {{
      const n = btn.dataset.copy;
      const text = CFG.cmds[n] || '';
      const ok = await copyText(text);
      if (ok) {{
        document.querySelectorAll('[data-copy]').forEach(b => {{
          b.classList.remove('copied');
          b.innerHTML = '<svg aria-hidden="true"><use href="#i-copy"/></svg>' + CFG.copyBtn;
        }});
        btn.classList.add('copied');
        btn.innerHTML = '<svg aria-hidden="true"><use href="#i-ok"/></svg>' + CFG.copiedBtn;
        showToast(CFG.toastTpl.replace('{{n}}', n));
      }} else {{
        window.prompt(CFG.fallback, text);
      }}
    }});
  }});
}})();
</script>
</body>
</html>
"""

    target_dir = os.path.abspath(out_dir) if out_dir else os.path.join(manifest_dir, 'board')
    os.makedirs(target_dir, exist_ok=True)
    out_path = os.path.join(target_dir, 'index.html')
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
    ap = argparse.ArgumentParser(description='Build an offline pricing options picker board from board.json.')
    ap.add_argument('manifest', help='Path to board.json')
    ap.add_argument('-o', '--output', help='Output directory (default: <manifest-dir>/board)')
    ap.add_argument('--no-open', action='store_true', help='Do not open the board in the default browser')
    args = ap.parse_args(argv)
    try:
        out_path = os.path.abspath(build_board(args.manifest, args.output))
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print('error: %s' % exc, file=sys.stderr)
        return 1
    print(out_path)
    print('opened: ' + _open_board(out_path, args.no_open))
    return 0


if __name__ == '__main__':
    sys.exit(main())
