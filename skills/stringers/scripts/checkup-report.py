#!/usr/bin/env python3
"""Turn an app checkup into its report: one warm-paper editorial page, report.html, next to the pictures it shows.

    python3 checkup-report.py DIR [--no-open]         # reads DIR/checkup.json (and optional DIR/data/self.json); pictures from DIR/evidence/

CHECKUP.JSON
    title, verdict        needed. The headline, and the overall checkup judgement in 1-3 sentences
    sections              needed. [{"heading": "...", "md": "..."}]: chapters in your own order
    score, score_note     optional overall score (0-100) and short basis note (e.g. "基于 5 项可见模块")
    modules               optional module grade scorecard: [{"name": "...", "grade": "A|B|C|D|-", "tag": "...", "note": "...", "section": 1}]
    call, tone            short status label and its quiet colour: go | change | careful | stop
    lang                  zh (default) or en
    app                   optional {"name", "subtitle", "icon", "meta": [...], "links": [{"label", "url"}]}
                          (auto-filled from DIR/data/self.json when omitted)
    facts                 4-6 headline figures under the verdict: [{"label", "value", "note"}]
    next_tools            optional specialist handoff cards: [{"command": "/aso-localize", "title": "...", "why": "..."}] (auto-links to tool modal)
    gaps                  what public data cannot show: ["..."]

IN "md": Markdown with ### headings, tables, lists, > quotes and links, plus:
    [[fig: self/us-1.jpg, self/us-2.jpg | caption]]                     one to three pictures in a row (paths inside DIR/evidence/)
    [[compare: self/us-1.jpg | Your app | storefronts/6759285666/1.jpg | Benchmark | caption]]
                                                                         two pictures set side by side
    ```svg caption                                                       inline SVG chart (viewBox="0 0 760 H")
    ```
    In a table, a link to https://stringers.io/appdb/#app/<key> gets the app's icon automatically when saved.

Standard library only; writes nothing but DIR/report.html, and opens it on desktop (unless --no-open / STRINGERS_NO_OPEN=1 / CI).
"""
import datetime
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def sibling(name):
    """A script next to this one as a module: their names have hyphens."""
    spec = importlib.util.spec_from_file_location(re.sub(r'\W', '_', name[:-3]), os.path.join(HERE, name))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def die(message):
    print('checkup-report.py: ' + message.replace('validate.json', 'checkup.json'), file=sys.stderr)
    sys.exit(2)


view = sibling('validate-report.py')
paper, base, said, e, icon = view.paper, view.base, view.said, view.e, view.icon
view.die = paper.die = base.die = die

TOOLS_PAGE = {
    'zh': 'https://stringers.io/toolbox/',
    'en': 'https://stringers.io/en/toolbox/',
}

WORDS = {
    'zh': dict(
        lang='zh-CN', home='https://stringers.io/', board='App 体检', kicker='App 体检报告', asof='数据截至 %s',
        overview='体检结论', outline='目录', fold='收起目录', unfold='展开目录', open_all='全部展开',
        close_all='只看当前章', toggle='展开或收起这一章', close='关闭', prev='上一张', next='下一张',
        score_label='综合体检分', grade_legend='评级口径：A 优势 · B 过关 · C 有差距 / 需留意 · D 明确硬伤 · — 暂不评价或公开不可见',
        next_tools='后续可接力的专项工具', next_note='这份报告只负责把明显的问题摆出来。想处理哪一块，点开对应工具页即可查看用法、示例并直接调用。',
        open_tool='打开工具',
        gaps='公开数据看不到的',
        foot='数据来自 Stringers、App Store、Google Play 和公开网页，截至 %s。竞品收入是第三方估算，只看量级；带 ≤ 的是上限，不是收入。',
        rights='App 名称、图标和截图归各自的开发者所有，这里只用来做对照分析。',
    ),
    'en': dict(
        lang='en', home='https://stringers.io/en/', board='App Checkup', kicker='App Checkup Report', asof='Data as of %s',
        overview='Checkup verdict', outline='Contents', fold='Hide contents', unfold='Show contents', open_all='Expand all',
        close_all='Only the current chapter', toggle='Expand or collapse this chapter', close='Close', prev='Previous', next='Next',
        score_label='Overall score', grade_legend='Grades: A Strong · B Solid · C Gap / Watch · D Clear flaw · — Not rated / not visible',
        next_tools='Specialist tools for what comes next', next_note='This report surfaces the real gaps. Open any matching Stringers tool to inspect its workflow, examples, and command.',
        open_tool='Open tool',
        gaps='What public data cannot show',
        foot='Data from Stringers, the App Store, Google Play and public pages, as of %s. Peer revenue is a third-party estimate: read the order of magnitude only. A figure with ≤ is a ceiling, not income.',
        rights='App names, icons and screenshots belong to their developers and are shown for comparison only.',
    ),
}

EXTRA_ICONS = {}

EXTRA_CSS = r"""
/* App identity card at the top of a checkup report */
.app-id{display:flex;align-items:center;gap:14px;margin-top:16px}
.app-id .ico{width:56px;height:56px;border-radius:14px;flex:none}
.app-id .meta-wrap{min-width:0}
.app-id .nm{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 10px}
.app-id .nm b{font-size:16px;font-weight:650;color:var(--ink)}
.app-id .nm span{font-size:13.5px;color:var(--ink3)}
.app-id .sub-meta{display:flex;flex-wrap:wrap;gap:4px 14px;margin-top:4px;font-size:13px;line-height:1.5;color:var(--ink3)}
.app-id .sub-meta a{display:inline-flex;align-items:center;gap:4px;color:var(--ink2);transition:color .15s}
.app-id .sub-meta a:hover{color:var(--go)}
.app-id .sub-meta svg{width:10px;height:10px}

/* Overall score inside verdict box */
.verdict.scored{display:flex;align-items:stretch;gap:22px}
.v-score{flex:none;display:flex;flex-direction:column;justify-content:center;min-width:118px;padding-right:22px;border-right:1px solid rgba(24,23,21,.09)}
.v-score .num{display:flex;align-items:baseline;gap:3px;font-variant-numeric:tabular-nums;line-height:1;white-space:nowrap}
.v-score .num strong{font-size:40px;font-weight:750;letter-spacing:-.03em;color:var(--tone)}
.v-score .num span{font-size:13.5px;font-weight:500;color:var(--ink3)}
.v-score .lbl{margin-top:6px;font-size:12px;font-weight:600;color:var(--ink2)}
.v-score small{margin-top:2px;font-size:11.5px;line-height:1.45;color:var(--ink3)}
.v-body{min-width:0;flex:1}

/* Module grade scorecard */
.scorecard{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1px;margin-top:16px;border:1px solid var(--edge);border-radius:12px;background:var(--edge);overflow:hidden}
.scorecard .mod:last-child:nth-child(odd){grid-column:1/-1}
.mod{display:flex;align-items:flex-start;gap:12px;padding:13px 15px;background:var(--card);transition:background .14s}
a.mod:hover{background:#fcfbf8}
.grade{flex:none;display:grid;place-items:center;width:32px;height:32px;margin-top:1px;border-radius:8px;font-size:14.5px;font-weight:720;font-variant-numeric:tabular-nums;border:1px solid transparent}
.grade.g-a{background:#f0f7f2;color:#166534;border-color:#d3e9da}
.grade.g-b{background:#eaf2f6;color:#1d5c7a;border-color:#cfe1ea}
.grade.g-c{background:#f8f1e2;color:#8a5a10;border-color:#ead9b5}
.grade.g-d{background:#f9eeeb;color:#a33a2a;border-color:#edd0c8}
.grade.g-na{background:#f4f1ea;color:#8c8880;border-color:#e5e0d5}
.mod-t{min-width:0;flex:1}
.mod-h{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 8px}
.mod-h b{font-size:14px;line-height:1.45;font-weight:630;color:var(--ink)}
.mod-h span{font-size:12px;color:var(--ink3)}
.mod-t p{margin-top:3px;font-size:12.5px;line-height:1.6;color:var(--ink2)}
.scorecard-note{margin-top:8px;font-size:12px;line-height:1.6;color:var(--ink3)}

/* Specialist handoff cards */
.tools-note{margin-top:8px;font-size:13.5px;line-height:1.7;color:var(--ink2)}
.tool-list{display:flex;flex-direction:column;gap:12px;margin-top:16px}
.tool-card{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:16px 18px;border:1px solid var(--edge);border-radius:12px;background:var(--card);text-decoration:none;transition:border-color .15s,box-shadow .15s,transform .15s}
.tool-card:hover{border-color:#c9c4b7;box-shadow:0 6px 18px rgba(24,23,21,.06);transform:translateY(-1px)}
.tool-card .tc-main{min-width:0;flex:1}
.tool-card .tc-head{display:flex;flex-wrap:wrap;align-items:center;gap:8px 10px}
.tool-card .cmd{display:inline-block;padding:1px 8px;border-radius:6px;background:var(--go-bg);color:var(--go);font:600 13px/22px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.tool-card h3{font-size:15.5px;line-height:1.5;font-weight:620;color:var(--ink);padding:0;margin:0}
.tool-card p{margin-top:6px;font-size:13.5px;line-height:1.7;color:var(--ink2)}
.tool-cta{display:inline-flex;align-items:center;gap:6px;flex:none;height:32px;padding:0 12px;border:1px solid var(--line);border-radius:8px;background:#fff;font-size:12.5px;font-weight:500;color:var(--ink2);white-space:nowrap;transition:color .15s,border-color .15s,background .15s}
.tool-card:hover .tool-cta{color:var(--go);border-color:#b8d4c0;background:var(--go-bg)}
.tool-cta svg{width:11px;height:11px}
@media(max-width:640px){.verdict.scored{flex-direction:column;gap:14px}.v-score{flex-direction:row;align-items:baseline;gap:10px;padding:0 0 12px;border-right:0;border-bottom:1px solid rgba(24,23,21,.09)}.v-score .lbl,.v-score small{margin-top:0}.scorecard{grid-template-columns:minmax(0,1fr)}.tool-card{flex-direction:column;align-items:flex-start;gap:12px}}
"""

EXTRA_JS = ""


def merge_self_meta(board, folder):
    """Auto-fill app header from DIR/data/self.json when checkup.json leaves fields out."""
    self_path = os.path.join(folder, 'data', 'self.json')
    stored = {}
    if os.path.exists(self_path):
        try:
            with open(self_path, encoding='utf-8') as f:
                stored = json.load(f)
        except (OSError, ValueError):
            stored = {}
    app = dict(stored)
    if isinstance(board.get('app'), dict):
        app.update({k: v for k, v in board['app'].items() if v not in (None, '', [])})
    return app


def render_app_header(app, folder, asof, w):
    """Render compact app identity strip (icon + name + metadata + store links)."""
    if not app or not said(app.get('name')):
        return '<div class="os"><span>%s</span></div>' % e(w['asof'] % asof)
    icon_rel = said(app.get('icon'))
    icon_html = ''
    if icon_rel:
        clean_rel = icon_rel[9:] if icon_rel.startswith('evidence/') else icon_rel
        if os.path.isfile(os.path.join(folder, 'evidence', clean_rel)):
            icon_html = '<span class="ico" data-t="%s"><img src="evidence/%s" alt="" width="56" height="56"></span>' % (
                e(said(app['name'])[:1]), e(clean_rel))
    if not icon_html:
        icon_html = '<span class="ico none" data-t="%s"></span>' % e(said(app['name'])[:1])
    sub = '<span>%s</span>' % e(said(app['subtitle'])) if said(app.get('subtitle')) else ''
    bits = ['<span>%s</span>' % e(said(x)) for x in (app.get('meta') or []) if said(x)]
    bits.append('<span>%s</span>' % e(w['asof'] % asof))
    for lnk in app.get('links') or []:
        if isinstance(lnk, dict) and said(lnk.get('label')) and said(lnk.get('url')):
            bits.append('<a href="%s" target="_blank" rel="noopener">%s%s</a>' % (
                base.safe(said(lnk['url'])), e(said(lnk['label'])), icon('out')))
    return '<div class="app-id">%s<div class="meta-wrap"><div class="nm"><b>%s</b>%s</div><div class="sub-meta">%s</div></div></div>' % (
        icon_html, e(said(app['name'])), sub, ''.join(bits))


def render_verdict(board, tone, w):
    """Render overall verdict box, with optional 0-100 score column on the left."""
    call_html = '<span class="call">%s</span>' % paper.inline(said(board['call'])) if said(board.get('call')) else ''
    body_html = paper.inline(said(board['verdict']))
    raw_score = board.get('score')
    has_score = isinstance(raw_score, (int, float)) and not isinstance(raw_score, bool)
    if not has_score and isinstance(raw_score, str) and re.fullmatch(r'\s*\d{1,3}\s*', raw_score):
        raw_score, has_score = int(raw_score.strip()), True
    if not has_score:
        return '<div class="verdict %s">%s%s</div>' % (tone, call_html, body_html)
    val = max(0, min(100, int(round(float(raw_score)))))
    note = '<small>%s</small>' % e(said(board['score_note'])) if said(board.get('score_note')) else ''
    return (
        '<div class="verdict %s scored">'
        '<div class="v-score"><div class="num"><strong>%d</strong><span>/ 100</span></div><div class="lbl">%s</div>%s</div>'
        '<div class="v-body">%s%s</div></div>'
    ) % (tone, val, e(w['score_label']), note, call_html, body_html)


def grade_class(raw):
    g = said(raw).upper()
    if g.startswith('S') or g.startswith('A'):
        return 'g-a', g[:2]
    if g.startswith('B'):
        return 'g-b', g[:2]
    if g.startswith('C'):
        return 'g-c', g[:2]
    if g.startswith('D') or g.startswith('F'):
        return 'g-d', g[:2]
    return 'g-na', '—'


def render_scorecard(modules, w):
    """Render per-module A/B/C/D/— grade scorecard directly below the verdict."""
    if not isinstance(modules, list) or not modules:
        return ''
    cells = []
    for m in modules:
        if not isinstance(m, dict) or not said(m.get('name')):
            continue
        css, letter = grade_class(m.get('grade'))
        tag = '<span>%s</span>' % e(said(m['tag'])) if said(m.get('tag')) else ''
        note = '<p>%s</p>' % paper.inline(said(m['note'])) if said(m.get('note')) else ''
        sec = m.get('section')
        href = ''
        if isinstance(sec, int) and sec > 0:
            href = '#s%d' % sec
        elif isinstance(sec, str) and sec.strip():
            href = sec.strip() if sec.strip().startswith('#') else '#' + sec.strip()
        inner = '<span class="grade %s">%s</span><div class="mod-t"><div class="mod-h"><b>%s</b>%s</div>%s</div>' % (
            css, e(letter), e(said(m['name'])), tag, note)
        cells.append('<a class="mod" href="%s">%s</a>' % (e(href), inner) if href else '<div class="mod">%s</div>' % inner)
    if not cells:
        return ''
    return '<div class="scorecard">%s</div><p class="scorecard-note">%s</p>' % (''.join(cells), e(w['grade_legend']))


def tool_modal_url(cmd, lang, custom_url=''):
    """Build deep link to the Stringers tool floating detail modal (#<slug>)."""
    if custom_url:
        return custom_url
    slug = re.sub(r'^/(?:stringers?:)?', '', cmd.strip().lstrip('/')).strip().lower()
    slug = re.sub(r'[^a-z0-9-]+', '', slug)
    base_url = TOOLS_PAGE['zh' if str(lang).startswith('zh') else 'en']
    return base_url + ('#' + slug if slug else '')


def render_next_tools(tools, w):
    """Render specialist handoff cards linking straight to each Stringers tool's floating modal page."""
    if not isinstance(tools, list) or not tools:
        return ''
    cards = []
    for item in tools:
        if not isinstance(item, dict) or not said(item.get('command')):
            continue
        cmd = said(item['command'])
        title = said(item.get('title'))
        why = said(item.get('why'))
        url = tool_modal_url(cmd, w['lang'], said(item.get('url')))
        cards.append(
            '<a class="tool-card" href="%s" target="_blank" rel="noopener">'
            '<div class="tc-main"><div class="tc-head"><span class="cmd">%s</span>%s</div>%s</div>'
            '<span class="tool-cta">%s%s</span></a>' % (
                base.safe(url),
                e(cmd),
                '<h3>%s</h3>' % paper.inline(title) if title else '',
                '<p>%s</p>' % paper.inline(why) if why else '',
                e(w['open_tool']), icon('out'),
            )
        )
    if not cards:
        return ''
    return '<section class="next-tools"><h2 id="next-tools">%s</h2><p class="tools-note">%s</p><div class="tool-list">%s</div></section>' % (
        e(w['next_tools']), e(w['next_note']), ''.join(cards))


def build(board, parts, folder, asof):
    """Render the complete single-file warm-paper checkup report HTML."""
    paper.SHOP.update(folder=folder, missing=[], charts=0, figures=0, notes=[])
    w = WORDS['zh' if str(board.get('lang', 'zh')).startswith('zh') else 'en']
    app = merge_self_meta(board, folder)
    facts = (board.get('facts') or [])[:8]
    tone = view.TONES.get(said(board.get('tone')).lower(), 'careful')
    cells = ''.join('<div><dt>%s</dt><dd>%s</dd><small>%s</small></div>' % tuple(
        paper.inline(said(f.get(k))) for k in ('label', 'value', 'note')) for f in facts)
    cells = '<dl class="facts n%d">%s</dl>' % (len(facts), cells) if facts else ''
    body = lambda text: paper.rich(paper.under(text))
    intro = ''.join(body(t) for h, t in parts if not h)
    written = [(paper.inline(h), body(t)) for h, t in parts if h]
    sections = ''.join('<section><h2 id="s%d">%s</h2><div class="body">%s</div></section>' % (i, h, t)
                       for i, (h, t) in enumerate(written, 1))
    next_html = render_next_tools(board.get('next_tools'), w)
    gaps = board.get('gaps') or []
    gaps = [said(x) for x in (gaps if isinstance(gaps, list) else [gaps]) if said(x)]
    crumb_name = said(app.get('name')) or said(board['title'])

    page, toc = paper.outline(''.join([
        '<main><header id="overview"><div class="kicker">%s</div><h1>%s</h1>' % (e(w['kicker']), e(said(board['title']))),
        render_app_header(app, folder, asof, w),
        render_verdict(board, tone, w),
        render_scorecard(board.get('modules'), w),
        cells, intro, '</header>',
        sections,
        next_html,
        '<section class="gaps"><h2 id="gaps">%s</h2><ul>%s</ul></section>' % (
            e(w['gaps']), ''.join('<li>%s</li>' % paper.inline(x) for x in gaps)) if gaps else '',
        '<footer class="ft"><p>%s</p><p>%s</p></footer></main>' % (e(w['foot'] % asof), e(w['rights'])),
    ]), ('overview', e(w['overview'])), w['toggle'])

    used = {k: v for k, v in base.ICONS.items() if k in ('out', 'x', 'prev', 'next')}
    used.update(paper.OWN_ICONS)
    used.update(EXTRA_ICONS)
    return ''.join([
        '<!doctype html>\n<html lang="%s"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>%s · %s</title>' % (
            w['lang'], e(said(board['title'])), e(w['board'])),
        '<meta name="robots" content="noindex,nofollow"><meta name="color-scheme" content="light"><meta name="theme-color" content="#fbfaf7"><link rel="icon" href="data:image/svg+xml,%s">' % e(
            base.LOGO.replace('<svg class="logo"', '<svg xmlns="http://www.w3.org/2000/svg"').replace('#', '%23').replace('"', "'")),
        '<style>%s%s%s</style><script>%s</script></head><body>' % (paper.CSS, view.CSS, EXTRA_CSS, base.GUARD),
        '<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>%s</defs></svg>' % ''.join(
            '<symbol id="i-%s" viewBox="0 0 16 16">%s</symbol>' % i for i in used.items()),
        '<header class="top"><button type="button" class="tool" id="menu" aria-controls="side" aria-expanded="true" data-fold="%s" data-unfold="%s">%s</button>'
        '<div class="crumbs"><a href="%s" target="_blank" rel="noopener">%s<span>Stringers</span></a><span>%s</span><b title="%s">%s</b></div></header>' % (
            e(w['fold']), e(w['unfold']), icon('list'), w['home'], base.LOGO, e(w['board']), e(crumb_name), e(crumb_name)),
        '<nav class="side" id="side" aria-label="%s"><div class="side-h"><span>%s</span>'
        '<button type="button" class="tool all" id="all" data-open="%s" data-close="%s"><span class="open">%s</span><span class="close">%s</span></button>'
        '<button type="button" class="tool shut" aria-label="%s">%s</button></div><div class="tree">%s</div></nav>'
        '<div class="veil" id="veil"></div><div class="tip" id="tip" aria-hidden="true"></div>' % (
            e(w['outline']), e(w['outline']), e(w['open_all']), e(w['close_all']), icon('open'), icon('close'), e(w['close']), icon('x'), toc),
        page,
        '<dialog class="box" id="box"><img alt=""><p></p><button type="button" class="x" aria-label="%s">%s</button>'
        '<button type="button" class="p" data-step="-1" aria-label="%s">%s</button>'
        '<button type="button" class="n" data-step="1" aria-label="%s">%s</button></dialog>' % (
            e(w['close']), icon('x'), e(w['prev']), icon('prev'), e(w['next']), icon('next')),
        '<script>%s</script></body></html>\n' % paper.JS,
    ])


def checkup_strangers(board, folder):
    """Apps linked in checkup.json that do not appear in any saved answer. Returns (odd_list, ran_bool)."""
    import glob
    kept = ''
    for path in glob.glob(os.path.join(glob.escape(folder), 'data', '*.txt')):
        with open(path, encoding='utf-8') as f:
            kept += f.read()
    if not kept:
        return [], False
    known = set(re.findall(r'(?:ios|play)_[\w.]+', kept))
    known |= {'ios_' + x for x in re.findall(r'\bid (\d{8,11})\b', kept)}
    known |= {'ios_' + x for x in re.findall(r'\bios:(\d{8,11})\b', kept)}
    known |= {'play_' + x for x in re.findall(r'\bplay:([\w.]+)\b', kept)}
    known |= {'ios_' + x for x in re.findall(r'(?m)^\d+\.\s+(\d{8,11})\b', kept)}
    return sorted(set(view.APP_LINK.findall(str(board))) - known), True


def main():
    if {'-h', '--help'} & set(sys.argv[1:]):
        print(__doc__)
        return
    folder, may_open = base.arguments(sys.argv[1:], 'usage: checkup-report.py DIR [--no-open]', die)
    board = base.load(folder, 'checkup.json')
    if not isinstance(board, dict):
        die('checkup.json must be one object')
    parts = view.check(board)
    view.with_icons(folder)
    page = build(board, parts, folder, datetime.date.today().isoformat())
    target = os.path.join(folder, 'report.html')
    with open(target, 'w', encoding='utf-8') as f:
        f.write(page)
    if paper.SHOP['missing']:
        print('no such picture in evidence/, left out: ' + ', '.join(dict.fromkeys(paper.SHOP['missing'])))
    if paper.SHOP['notes']:
        print('charts to look at again:\n- ' + '\n- '.join(paper.SHOP['notes']))
    odd, checked = checkup_strangers(board, folder)
    if not checked:
        print('link check skipped: no saved answers in data/*.txt')
    elif odd:
        print('linked, but in none of the saved answers, check the key: ' + ', '.join(odd))
    print('in the text: %d pictures in place, %d charts' % (paper.SHOP['figures'], paper.SHOP['charts']))
    print('pictures are in %s: keep them next to the page' % os.path.join(folder, 'evidence'))
    base.hand_over(target, may_open)


if __name__ == '__main__':
    main()
