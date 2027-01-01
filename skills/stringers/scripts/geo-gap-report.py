#!/usr/bin/env python3
"""Turn the study of apps worth taking to another market into its report: one page, report.html, next to the pictures it shows.

    python3 geo-gap-report.py DIR [--no-open]         # reads DIR/geo-gap.json (written by the agent); pictures from DIR/evidence/ (by geo-gap.py)

GEO-GAP.JSON
    title, verdict        needed. The headline, and the judgement in a sentence or two
    sections              needed. [{"heading": "...", "md": "..."}]: the chapters, as many as the case needs, in your order
    call, tone            the decision in a few words, and its colour: go | change | careful | stop
    topic, lang           what was asked, in a few words; zh (default) or en, which sets the fixed words of the page
    facts                 figures under the verdict: [{"label": "...", "value": "...", "note": "..."}]
    gaps                  what public data cannot show: ["..."]
    Text fields take **bold**, `code` and [links](https://...).

IN "md": Markdown with ### headings, tables, lists, > quotes and links, plus three blocks, each on lines of its own
    [[fig: ios_1/store-ios-1.jpg, ios_1/ad-1.jpg | caption]]             one to three pictures in a row, paths from DIR/evidence/
    [[compare: a.jpg | its title | b.jpg | its title | caption]]         two pictures set against each other
    ```svg caption                                                      a chart: one <svg viewBox="0 0 760 H"> of plain shapes and <text>
    <svg viewBox="0 0 760 90"><text x="150" y="28" font-size="13" text-anchor="end" fill="#181715">A</text><rect x="160" y="16" width="300" height="16" rx="3" fill="#166534"/><text x="468" y="28" font-size="13" fill="#5c5953">$300K</text></svg>
    ```
    A chart may hold g, path, line, polyline, polygon, rect, circle, ellipse, text, tspan, defs, gradients, markers and a <style> of plain rules. Scripts,
    pictures and foreignObject are taken out. Page colours: ink #181715, grey text #5c5953, green #166534, red #b23a2e, blue #1d5c7a, sand #c9c5bb.
    760 units are the full width of the text: type of 12-14 reads well, and overlapping words are reported when the page is built.
    In a table, a link to https://stringers.io/appdb/#app/<key> gets the icon of the app.

A picture that is not there is left out and named. To pass the report on, send the whole folder.
Standard library only; writes nothing but DIR/report.html, and opens it in the browser when there is a desktop
(not with --no-open, STRINGERS_NO_OPEN=1 or CI).
"""
import datetime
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
    print('geo-gap-report.py: ' + message.replace('validate.json', 'geo-gap.json'), file=sys.stderr)
    sys.exit(2)


view = sibling('validate-report.py')
paper, base = view.paper, view.base
view.die = paper.die = base.die = die
view.WORDS['zh'].update(board='跨语区机会', kicker='跨语区机会报告', idea='问题')
view.WORDS['en'].update(board='Market gaps', kicker='Worth taking to another market', idea='The question')


def main():
    if {'-h', '--help'} & set(sys.argv[1:]):
        print(__doc__)
        return
    folder, may_open = base.arguments(sys.argv[1:], 'usage: geo-gap-report.py DIR [--no-open]', die)
    board = base.load(folder, 'geo-gap.json')
    if not isinstance(board, dict):
        die('geo-gap.json must be one object')
    board['idea'] = board.get('topic') or board.get('idea')
    parts = view.check(board)
    view.with_icons(folder)
    page = view.build(board, parts, folder, datetime.date.today().isoformat())
    target = os.path.join(folder, 'report.html')
    with open(target, 'w', encoding='utf-8') as f:
        f.write(page)
    if paper.SHOP['missing']:
        print('no such picture in evidence/, left out: ' + ', '.join(dict.fromkeys(paper.SHOP['missing'])))
    if paper.SHOP['notes']:
        print('charts to look at again:\n- ' + '\n- '.join(paper.SHOP['notes']))
    odd = view.strangers(board, folder)
    if odd:
        print('linked, but in none of the saved answers, check the key: ' + ', '.join(odd))
    print('in the text: %d pictures in place, %d charts' % (paper.SHOP['figures'], paper.SHOP['charts']))
    print('pictures are in %s: keep them next to the page' % os.path.join(folder, 'evidence'))
    base.hand_over(target, may_open)


if __name__ == '__main__':
    main()
