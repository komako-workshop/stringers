#!/usr/bin/env python3
"""Turn the judgement of an app idea into its report: one page, report.html, next to the pictures it shows.

    python3 validate-report.py DIR [--no-open]        # reads DIR/validate.json (written by the agent); pictures from DIR/evidence/ (by validate.py)

    {"lang": "zh", "idea": "<the idea in the user's words>", "title": "<headline>", "call": "<the decision in a few words, any words>",
     "tone": "go|change|careful|stop", "verdict": "<why, in a sentence or two>",
     "facts": [{"label": "...", "value": "...", "note": "..."}], "sections": [{"heading": "...", "md": "..."}], "gaps": ["..."]}

The chapters are the agent's own, as many as the case needs. Their text is Markdown: headings, tables, lists, quotes, links. A line
[[fig: a.jpg, b.jpg | caption]] shows one to three saved pictures (paths from DIR/evidence/), [[compare: left.jpg | title | right.jpg | title | caption]]
sets two side by side, a code block "svg" is drawn as a chart. In a table, a link to an app (https://stringers.io/appdb/#app/<key>) gets the icon of
the app when validate.py saved one. "tone" only colours the decision. "facts" are the four to six figures under it.

The page is that of teardown-report.py: same paper, type, outline, pictures and charts. To pass it on, send the whole folder.
Standard library only; writes nothing but DIR/report.html, and opens it in the browser when there is a desktop
(not with --no-open, STRINGERS_NO_OPEN=1 or CI).
"""
import datetime
import glob
import importlib.util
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
    print('validate-report.py: ' + message, file=sys.stderr)
    sys.exit(2)


paper = sibling('teardown-report.py')            # the paper, type, outline, Markdown, pictures and charts of /teardown
base, said, e, icon = paper.base, paper.said, paper.e, paper.icon
paper.die = base.die = die

APP_LINK = re.compile(r'stringers\.io/(?:en/)?appdb/#(?:app|wave)/((?:ios|play)_[\w.]+)')
WORDS = {
    'zh': dict(lang='zh-CN', home='https://stringers.io/', board='立项评估', kicker='立项评估报告', idea='想法', asof='数据截至 %s', overview='结论', outline='目录', fold='收起目录', unfold='展开目录', open_all='全部展开',
               close_all='只看当前章', toggle='展开或收起这一章', close='关闭', prev='上一张', next='下一张', gaps='公开数据看不到的',
               foot='数据来自 Stringers、App Store、Google Play 和公开网页，截至 %s。收入是第三方估算，只看量级；带 ≤ 的是上限，不是收入。', rights='App 名称、图标和截图归各自的开发者所有，这里只用来做研究。'),
    'en': dict(lang='en', home='https://stringers.io/en/', board='Idea check', kicker='Should this app be built', idea='The idea', asof='Data as of %s', overview='The call', outline='Contents', fold='Hide contents', unfold='Show contents', open_all='Expand all',
               close_all='Only the current chapter', toggle='Expand or collapse this chapter', close='Close', prev='Previous', next='Next', gaps='What public data cannot show',
               foot='Data from Stringers, the App Store, Google Play and public pages, as of %s. Revenue is a third-party estimate: read the order of magnitude only. A figure with ≤ is a ceiling, not income.', rights='App names, icons and screenshots belong to their developers and are shown for research only.'),
}
TONES = {'go': 'go', 'change': 'change', 'careful': 'careful', 'stop': 'stop'}
CSS = r"""
/* the head of a validation: the decision first, in one quiet colour */
.kicker{font-size:13.5px;font-weight:500;color:var(--go)}.kicker+h1{margin-top:14px}
.idea{margin-top:16px;font-size:15px;line-height:1.8;color:var(--ink2)}.idea b{margin-right:10px;font-weight:500;color:var(--ink3)}
.verdict{--tone:var(--go);background:var(--tint,var(--go-bg))}.verdict .call{display:block;margin-bottom:6px;font-size:20px;line-height:1.5;font-weight:650;color:var(--tone)}
.verdict.change{--tone:#1d5c7a;--tint:#eaf2f6}.verdict.careful{--tone:#8a5a10;--tint:#f8f1e2}.verdict.stop{--tone:#a33a2a;--tint:#f9eeeb}
.facts>div{padding-right:14px}.facts dd{overflow-wrap:anywhere}.facts small{line-height:1.6}
@media(min-width:761px){.facts.n4{display:grid;grid-template-columns:repeat(4,minmax(0,1fr))}.facts.n5{grid-template-columns:repeat(6,minmax(0,1fr))}.facts.n5>div{grid-column:span 2}.facts.n5>div:nth-child(n+4){grid-column:span 3}}
.app-i{display:inline-block;width:24px;height:24px;margin:-3px 8px -3px 0;vertical-align:middle;border-radius:6px;box-shadow:0 0 0 1px rgba(24,23,21,.08)}
.tbl td{overflow-wrap:anywhere}.tbl td:first-child{min-width:150px}
"""


def check(board):
    wrong = ['"%s" is missing' % k for k in ('title', 'verdict') if not said(board.get(k))]
    parts = paper.chapters(board)
    if not any(h for h, _ in parts):
        wrong.append('the text: "sections", a list of {"heading": "...", "md": "..."}, or "body", one Markdown text with a heading over each chapter')
    wrong += ['chapter %d: "heading" or "md" is missing' % i for i, (h, t) in enumerate(parts, 1) if h == '' and isinstance(board.get('sections'), list) or not t]
    facts = board.get('facts') or []
    if not isinstance(facts, list) or any(not isinstance(f, dict) or not said(f.get('label')) or not said(f.get('value')) for f in facts):
        wrong.append('facts: a list of {"label": "...", "value": "...", "note": "..."}')
    for heading, text in parts:
        for i, drawing in enumerate(paper.drawings(text), 1):
            try:
                paper.tame(drawing, 'x')
            except ValueError as exc:
                wrong.append('chapter "%s", svg %d: %s' % (heading, i, exc))
    if wrong:
        die('validate.json needs fixing:\n- ' + '\n- '.join(wrong))
    return parts


def with_icons(folder):
    """In a table, the saved icon of an app stands before the link to it."""
    plain_table, linked = paper.table, re.compile(r'<a href="https://stringers\.io/(?:en/)?appdb/#(?:app|wave)/((?:ios|play)_[\w.]+)"')

    def face(m):
        found = sorted(glob.glob(os.path.join(glob.escape(folder), 'evidence', 'icons', m.group(1) + '.[jpw]*')))
        return ('<img class="app-i" src="evidence/icons/%s" alt="" width="24" height="24" loading="lazy">' % e(os.path.basename(found[0])) if found else '') + m.group(0)
    paper.table = lambda *a: linked.sub(face, plain_table(*a))


def build(board, parts, folder, asof):
    """The whole page as text."""
    paper.SHOP.update(folder=folder, missing=[], charts=0, figures=0, notes=[])
    w = WORDS['zh' if str(board.get('lang', 'zh')).startswith('zh') else 'en']
    facts = (board.get('facts') or [])[:8]
    tone = TONES.get(said(board.get('tone')).lower(), 'change')
    cells = ''.join('<div><dt>%s</dt><dd><em>%s</em></dd><small>%s</small></div>' % tuple(paper.inline(said(f.get(k))) for k in ('label', 'value', 'note')) for f in facts)
    cells = '<dl class="facts n%d">%s</dl>' % (len(facts), cells.replace('<dd><em>', '<dd>').replace('</em></dd>', '</dd>')) if facts else ''
    body = lambda text: paper.rich(paper.under(text))
    intro = ''.join(body(t) for h, t in parts if not h)
    written = [(paper.inline(h), body(t)) for h, t in parts if h]
    sections = ''.join('<section%s><h2 id="s%d">%s</h2><div class="body">%s</div></section>' % (' class="go"' if i == len(written) and '<figure' not in t and '<table' not in t else '', i, h, t) for i, (h, t) in enumerate(written, 1))
    gaps = board.get('gaps') or []
    gaps = [said(x) for x in (gaps if isinstance(gaps, list) else [gaps]) if said(x)]
    name = said(board.get('idea')) or said(board['title'])
    page, toc = paper.outline(''.join([
        '<main><header id="overview"><div class="kicker">%s</div><h1>%s</h1>' % (e(w['kicker']), e(said(board['title']))),
        '<p class="idea"><b>%s</b>%s</p>' % (e(w['idea']), e(said(board['idea']))) if said(board.get('idea')) else '',
        '<div class="os"><span>%s</span></div>' % e(w['asof'] % asof),
        '<div class="verdict %s">%s%s</div>%s%s</header>' % (tone, '<span class="call">%s</span>' % paper.inline(said(board['call'])) if said(board.get('call')) else '', paper.inline(said(board['verdict'])), cells, intro),
        sections,
        '<section class="gaps"><h2 id="gaps">%s</h2><ul>%s</ul></section>' % (e(w['gaps']), ''.join('<li>%s</li>' % paper.inline(x) for x in gaps)) if gaps else '',
        '<footer class="ft"><p>%s</p><p>%s</p></footer></main>' % (e(w['foot'] % asof), e(w['rights'])),
    ]), ('overview', e(w['overview'])), w['toggle'])
    used = {k: v for k, v in base.ICONS.items() if k in ('out', 'x', 'prev', 'next')}
    used.update(paper.OWN_ICONS)
    return ''.join([
        '<!doctype html>\n<html lang="%s"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>%s · %s</title>' % (w['lang'], e(said(board['title'])), e(w['board'])),
        '<meta name="robots" content="noindex,nofollow"><meta name="color-scheme" content="light"><meta name="theme-color" content="#fbfaf7"><link rel="icon" href="data:image/svg+xml,%s">' % e(
            base.LOGO.replace('<svg class="logo"', '<svg xmlns="http://www.w3.org/2000/svg"').replace('#', '%23').replace('"', "'")),
        '<style>%s%s</style><script>%s</script></head><body>' % (paper.CSS, CSS, base.GUARD),
        '<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>%s</defs></svg>' % ''.join('<symbol id="i-%s" viewBox="0 0 16 16">%s</symbol>' % i for i in used.items()),
        '<header class="top"><button type="button" class="tool" id="menu" aria-controls="side" aria-expanded="true" data-fold="%s" data-unfold="%s">%s</button><div class="crumbs"><a href="%s" target="_blank" rel="noopener">%s<span>Stringers</span></a><span>%s</span><b title="%s">%s</b></div></header>' % (
            e(w['fold']), e(w['unfold']), icon('list'), w['home'], base.LOGO, e(w['board']), e(name), e(name)),
        '<nav class="side" id="side" aria-label="%s"><div class="side-h"><span>%s</span><button type="button" class="tool all" id="all" data-open="%s" data-close="%s"><span class="open">%s</span><span class="close">%s</span></button><button type="button" class="tool shut" aria-label="%s">%s</button></div><div class="tree">%s</div></nav><div class="veil" id="veil"></div><div class="tip" id="tip" aria-hidden="true"></div>' % (
            e(w['outline']), e(w['outline']), e(w['open_all']), e(w['close_all']), icon('open'), icon('close'), e(w['close']), icon('x'), toc),
        page,
        '<dialog class="box" id="box"><img alt=""><p></p><button type="button" class="x" aria-label="%s">%s</button><button type="button" class="p" data-step="-1" aria-label="%s">%s</button><button type="button" class="n" data-step="1" aria-label="%s">%s</button></dialog>' % (
            e(w['close']), icon('x'), e(w['prev']), icon('prev'), e(w['next']), icon('next')),
        '<script>%s</script></body></html>\n' % paper.JS,
    ])


def strangers(board, folder):
    """Apps the report links to that no saved answer has: a mistyped key opens an empty page."""
    kept = ''
    for path in glob.glob(os.path.join(glob.escape(folder), 'data', '*.txt')):
        with open(path, encoding='utf-8') as f:
            kept += f.read()
    known = set(re.findall(r'(?:ios|play)_[\w.]+', kept)) | {'ios_' + x for x in re.findall(r'\bid (\d{8,11})\b', kept)}
    return sorted(set(APP_LINK.findall(str(board))) - known) if kept else []


def main():
    folder, may_open = base.arguments(sys.argv[1:], 'usage: validate-report.py DIR [--no-open]', die)
    board = base.load(folder, 'validate.json')
    if not isinstance(board, dict):
        die('validate.json must be one object')
    parts = check(board)
    with_icons(folder)
    target = os.path.join(folder, 'report.html')
    page = build(board, parts, folder, datetime.date.today().isoformat())
    with open(target, 'w', encoding='utf-8') as f:
        f.write(page)
    if paper.SHOP['missing']:
        print('no such picture in evidence/, left out: ' + ', '.join(dict.fromkeys(paper.SHOP['missing'])))
    if paper.SHOP['notes']:
        print('charts to look at again:\n- ' + '\n- '.join(paper.SHOP['notes']))
    odd = strangers(board, folder)
    if odd:
        print('linked, but in none of the saved answers, check the key: ' + ', '.join(odd))
    print('in the text: %d pictures in place, %d charts' % (paper.SHOP['figures'], paper.SHOP['charts']))
    print('pictures are in %s: keep them next to the page' % os.path.join(folder, 'evidence'))
    base.hand_over(target, may_open)


if __name__ == '__main__':
    main()
