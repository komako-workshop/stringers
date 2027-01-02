#!/usr/bin/env python3
"""Turn a reading of user reviews into its report: one page, report.html, next to the pictures it shows.

    python3 pain-points-report.py DIR [--no-open]         # reads DIR/pain-points.json (written by the agent), and what pain-points.py saved in DIR

PAIN-POINTS.JSON
    title, verdict        needed. The headline, and the judgement in a sentence or two
    sections              needed. [{"heading": "...", "md": "..."}]: the chapters, as many as the case needs, in your order
    call, tone            the decision in a few words, and its colour: go | change | careful | stop
    topic, lang           what was asked, in a few words; zh (default) or en, which sets the fixed words of the page
    facts                 4-6 figures under the verdict: [{"label": "...", "value": "...", "note": "..."}]
    gaps                  what public data cannot show: ["..."]
    Text fields take **bold**, `code` and [links](https://...).

IN "md": Markdown with ### headings, tables, lists, > quotes and links, plus these blocks, each on lines of its own
    [[review: r14984068099 | its translation]]                          a user's own words, by the id pain-points.py printed. Text, stars, date, version and
                                                                        country are filled in from the saved reviews; leave the translation out when none is needed
    ```rivals Who has gone for this already                             those who tried the same pain, side by side. Name, icon, launch, income and what else the
    won | ios_1574776971 | what it did about it, and how it went         publisher earns are filled in from what `app` read, so run `app` on each of them first
    lost | play_com.example | ...                                       won | lost (out for a year or more) | early (out for less than a year). The launch day is
    early | ios_6769601354 | ...                                        checked: a young "lost" is moved to early and named, an old "early" stops the page,
                                                                        and one that earns $10K a month or more within its first year is moved to won and named
    other | [Name](https://...) | a website, a habit, a built-in app     other: what people use outside the stores
    ```
    ```bars caption                                                     a bar chart: label | number | words behind the bar (optional)
    No shared list | 41 | 41 people, v4.1 to v7.2
    ```
    [[stars: ios_1, play_com.example | caption]]                        how the stars of the saved reviews are spread, app by app
    [[fig: ios_1/store-ios-1.jpg, ios_1/store-ios-2.jpg | caption]]     one to three pictures in a row, paths from DIR/evidence/
    [[compare: a.jpg | its title | b.jpg | its title | caption]]        two pictures set against each other
    ```svg caption                                                      a chart of your own: one <svg viewBox="0 0 760 H"> of plain shapes and <text>
    <svg viewBox="0 0 760 90"><text x="150" y="28" font-size="13" text-anchor="end" fill="#181715">A</text><rect x="160" y="16" width="300" height="16" rx="3" fill="#166534"/><text x="468" y="28" font-size="13" fill="#5c5953">$300K</text></svg>
    ```
    Page colours: ink #181715, grey text #5c5953, green #166534, red #b23a2e, blue #1d5c7a, sand #c9c5bb. Scripts, pictures and foreignObject are taken
    out of a drawing. In a table, a link to https://stringers.io/appdb/#app/<key> gets the icon of the app.

A review id or an app nobody looked up stops the page and is named; a picture that is not there is left out and named. To pass the report on, send the
whole folder. Standard library only; writes nothing but DIR/report.html, and opens it in the browser when there is a desktop
(not with --no-open, STRINGERS_NO_OPEN=1 or CI).
"""
import collections
import datetime
import glob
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
    print('pain-points-report.py: ' + message.replace('validate.json', 'pain-points.json'), file=sys.stderr)
    sys.exit(2)


view = sibling('validate-report.py')
paper, base, e, said = view.paper, view.base, view.e, view.said
view.die = paper.die = base.die = die
view.WORDS['zh'].update(board='差评挖需求', kicker='差评挖需求报告', idea='范围')
view.WORDS['en'].update(board='Pain points', kicker='What users ask for and nobody fixes', idea='The question')
APP = 'https://stringers.io/appdb/#app/'
WORDS = {
    'zh': dict(original='原文', likes='%d 人觉得有用', won='做成的', lost='没做起来的', early='上线未满一年，尚难定论', other='商店之外的替代', since='%s 上架', month='估收 %s/月', none='无估收', ceiling='估收上限 %s/月', ratings='%s 个评分',
               maker='%s：名下其他 App 合计 %s/月', alone='%s：名下没有其他有收入的 App', unknown='%s：名下其他 App 未查到', stars='%s 条', guess='（未上榜，粗估）', near='约 v%s（当时最新版）', twin='另一商店同款估收 %s/月'),
    'en': dict(original='Original', likes='%d found this helpful', won='Made it', lost='Stayed small', early='Out for less than a year, too soon to tell', other='Outside the stores', since='since %s', month='est. %s a month', none='no estimate', ceiling='at most %s a month', ratings='%s ratings',
               maker='%s: its other apps make %s a month', alone='%s: no other app with income', unknown='%s: other apps unknown', stars='%s reviews', guess=' (off the charts, rough)', near='about v%s, the newest then', twin='same app in the other store: %s a month'),
}
EARNS = 10000            # dollars a month: an app that makes this much in its first year has made it already
INKS = {1: '#b23a2e', 2: '#d08a6e', 3: '#c9c5bb', 4: '#8fb39a', 5: '#166534'}
CSS = r"""
/* a user's own words, and who has gone for the same pain */
.says{display:grid;gap:12px}.say{padding:15px 18px 14px;border:1px solid var(--edge);border-radius:12px;background:var(--card)}
.say .by{display:flex;flex-wrap:wrap;align-items:center;gap:3px 10px;font-size:12.5px;line-height:1.6;letter-spacing:0;color:var(--ink3);font-variant-numeric:tabular-nums}.say .by b{font-weight:500;color:var(--ink2)}.say .by img{width:18px;height:18px;border-radius:4.5px}
.st{padding:0 7px;border-radius:5px;font-size:12px;line-height:20px;font-weight:600;color:#7a5410;background:#f8f1e2}.st.s1,.st.s2{color:#a33a2a;background:#f9eeeb}.st.s5{color:var(--go);background:var(--go-bg)}
.say p{margin-top:8px;font-size:14.5px;line-height:1.75;color:var(--ink);overflow-wrap:anywhere}.say p.o{font-size:13px;line-height:1.7;letter-spacing:0;color:var(--ink3);white-space:pre-line}
.say p.own{font-size:14.5px;line-height:1.75;color:var(--ink)}.say p.o b{font-weight:600}
.say details{margin-top:8px;font-size:13px;color:var(--ink3)}.say summary{width:max-content;cursor:pointer;color:var(--ink2)}.say summary:hover{color:var(--go)}.say details p.o{margin-top:6px}
.rv h4{margin:0 0 12px;font-size:15px;font-weight:600}.rv{padding:18px 18px 16px;border:1px solid var(--edge);border-radius:14px;background:#f8f6f0}.rv .sides{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,290px),1fr));gap:16px;align-items:start}
.rv .side-t{display:block;margin-bottom:8px;font-size:12.5px;line-height:1.5;font-weight:600;color:var(--ink2)}.rv .won .side-t{color:var(--go)}.rv .lost .side-t{color:var(--red)}
.rv .card{padding:13px 15px 12px;border:1px solid var(--edge);border-radius:10px;background:var(--card);font-size:13px;line-height:1.65;letter-spacing:0;color:var(--ink2)}.rv .card+.card{margin-top:10px}
.rv .who{display:grid;grid-template-columns:36px minmax(0,1fr);gap:0 11px;align-items:center}.rv .who img,.rv .who i{grid-row:span 2;width:36px;height:36px;border-radius:9px;box-shadow:0 0 0 1px rgba(24,23,21,.08);background:var(--soft)}
.rv .who a,.rv .who b{font-size:14px;line-height:1.45;font-weight:600;color:var(--ink);overflow-wrap:anywhere}.rv .who a:hover{color:var(--go);text-decoration:none}.rv .who span{font-size:12.5px;color:var(--ink3);font-variant-numeric:tabular-nums}
.rv .sum{margin-top:9px;font-size:13px;color:var(--ink);font-variant-numeric:tabular-nums}.rv .sum b{font-weight:600}.rv .mk{font-size:12.5px;color:var(--ink3);overflow-wrap:anywhere}.rv .nt{margin-top:7px;padding-top:7px;border-top:1px solid var(--hair)}.rv .more{display:block;margin-top:16px;white-space:normal;color:var(--ink2)}
.rv .more ul{margin:0;padding-left:18px}.rv .more a{display:inline}
@media(max-width:760px){.say{padding:13px 14px 12px}.rv{padding:14px 12px 12px}}
"""
MARK = 'painpointsblock%dend'
LINE = re.compile(r'\s*(?:[-*•]\s+)?\[\[\s*(review|stars)\s*[:：]\s*(.+?)\s*\]\]\s*', re.I)
FENCE = re.compile(r'\s*```\s*(rivals|bars)\b\s*(.*?)\s*', re.I)
STORE = {'folder': '', 'w': WORDS['zh'], 'zh': True, 'reviews': {}, 'apps': {}, 'wrong': [], 'quoted': [], 'plain': [], 'moved': [], 'made': [], 'sides': collections.Counter()}


def load(folder):
    """The saved reviews by id, and what is known of each app."""
    STORE.update(folder=folder, reviews={}, apps={}, files={}, wrong=[], quoted=[], plain=[], moved=[], made=[], sides=collections.Counter())
    try:
        with open(os.path.join(folder, 'data', 'apps.json'), encoding='utf-8') as f:
            STORE['apps'] = json.load(f)
    except (OSError, ValueError):
        pass
    for path in sorted(glob.glob(os.path.join(glob.escape(folder), 'data', 'reviews-*.json'))):
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
        name = (STORE['apps'].get(data['key']) or {}).get('name') or data.get('name') or data['key']
        STORE['files'][data['key']] = dict(data, name=name)
        STORE['reviews'].update({r['id']: dict(r, app=data['key'], name=name) for r in data['rows']})


def face(key):
    found = sorted(glob.glob(os.path.join(glob.escape(STORE['folder']), 'evidence', 'icons', key + '.[jpw]*')))
    return '<img src="evidence/icons/%s" alt="" loading="lazy">' % e(os.path.basename(found[0])) if found else ''


def wrong(text):
    if text not in STORE['wrong']:
        STORE['wrong'].append(text)
    return ''


def review(text):
    """One user in their own words. They are taken from the saved review, never from the agent."""
    key, _, told = (x.strip() for x in text.partition('|'))
    r, w = STORE['reviews'].get(key.strip('`[]')), STORE['w']
    if not r:
        return wrong('no saved review has the id "%s": take the ids pain-points.py prints' % key)
    STORE['quoted'].append(r['id'])
    original = (r['title'] + '\n' if r['title'] else '') + r['text']
    foreign = STORE['zh'] and len(re.findall(r'[\u4e00-\u9fff]', original)) < len(original) / 5 or re.search(r'[\u3040-\u30ff\uac00-\ud7af]', original)
    if not told and foreign and STORE['zh']:
        STORE['plain'].append(r['id'])
    bits = ['<span class="st s%d">%s</span>' % (r['stars'], '★' * r['stars']), face(r['app']), '<b>%s</b>' % e(r['name']), '<span>%s</span>' % e(r['date'])]
    bits += ['<span>v%s</span>' % e(r['version'])] if r['version'] else ['<span>%s</span>' % e(w['near'] % r['near'])] if r.get('near') else []
    bits += ['<span>%s</span>' % e(r['country'].upper())] if r['country'] else []
    bits += ['<span>%s</span>' % e(w['likes'] % r['likes'])] if r['likes'] else []
    words = '<p class="o">%s%s</p>' % ('<b>%s</b>\n' % e(r['title']) if r['title'] else '', e(r['text']))
    if told:
        words = '<p>%s</p>' % paper.inline(told) + ('<details><summary>%s</summary>%s</details>' % (e(w['original']), words) if len(original) > 220 else words)
    else:
        words = words.replace('class="o"', 'class="o own"', 1)
    return '<div class="say" data-id="%s"><div class="by">%s</div>%s</div>' % (e(r['id']), ''.join(bits), words)


def young(launched):
    """Less than 12 months between the launch and today, the day of the report? None when the day, or a bare month that could be either, does not say."""
    day, today = str(launched or '')[:10], datetime.date.today()
    year_ago = '%04d-%02d-%02d' % (today.year - 1, today.month, today.day)
    if not re.fullmatch(r'\d{4}-\d\d(?:-\d\d)?', day) or day == year_ago[:len(day)] and len(day) < 10:
        return None
    return day > year_ago[:len(day)]


def earning(x):
    """Does it clearly make EARNS a month, both stores together? A ceiling or a guess off the charts proves nothing."""
    known = [x] + list(x.get('twin') or [])
    return sum(paper.amount(y.get('revenue')) for y in known if not y.get('ceiling') and not y.get('guess')) >= EARNS


def rivals(title, lines):
    """Those who made it and those who did not, with what is on record about them."""
    w, sides = STORE['w'], collections.OrderedDict((k, []) for k in ('won', 'lost', 'early', 'other'))
    for line in (x for x in lines if x.strip()):
        side, key, note = ([x.strip() for x in line.split('|', 2)] + ['', ''])[:3]
        side = side.lower()
        if side not in sides:
            wrong('rivals: a line starts with won, lost, early or other, not "%s"' % side)
            continue
        if side == 'other':
            STORE['sides'][side] += 1
            sides[side].append('<li>%s%s</li>' % (paper.inline(key), '：' + paper.inline(note) if note and STORE['zh'] else ': ' + paper.inline(note) if note else ''))
            continue
        x = STORE['apps'].get(key)
        if not x or not x.get('read'):
            wrong('rivals: %s has not been read yet, run `pain-points.py app %s --dir DIR`' % (key or '(no key)', key))
            continue
        fresh = young(x.get('launched'))
        if side in ('lost', 'early') and fresh and earning(x):    # young, and the money is there already
            side = 'won'
            STORE['made'].append('%s [%s], launched %s' % (x['name'], key, x['launched']))
        elif side == 'lost' and fresh:                     # nobody has failed yet in less than a year
            side = 'early'
            STORE['moved'].append('%s [%s], launched %s' % (x['name'], key, x['launched']))
        elif side == 'early' and fresh is False:           # which of the two it is, only the one who read about it can say
            wrong('rivals: %s [%s] launched %s, more than a year ago, so it is not "early": say won or lost by what it earns, or leave it out' % (x['name'], key, x['launched']))
            continue
        STORE['sides'][side] += 1
        income = w['none'] if not x.get('revenue') else w['ceiling'] % x['revenue'] if x.get('ceiling') else w['month'] % x['revenue'] + (w['guess'] if x.get('guess') else '')
        income += ''.join('；' + w['twin'] % (('≤' if y['ceiling'] else '') + y['revenue']) if STORE['zh'] else '; ' + w['twin'] % (('≤' if y['ceiling'] else '') + y['revenue']) for y in x.get('twin') or [] if y.get('revenue'))
        maker = x.get('developer') or '?'
        earns = x.get('others_income')
        stands = w['unknown'] % maker if earns is None else w['maker'] % (maker, paper.kit.money(earns)) if earns else w['alone'] % maker
        small = ' · '.join(y for y in (w['since'] % x['launched'] if x.get('launched') else '', w['ratings'] % format(x['ratings'], ',') if x.get('ratings') else '', '%.1f★' % x['stars'] if x.get('stars') else '') if y)
        sides[side].append('<div class="card"><div class="who">%s<a href="%s" target="_blank" rel="noopener">%s</a><span>%s</span></div><div class="sum"><b>%s</b></div><div class="mk">%s</div>%s</div>' % (
            face(key) or '<i></i>', e(APP + key), e(x['name']), e(small), e(income), e(stands), '<div class="nt">%s</div>' % paper.inline(note) if note else ''))
    columns = ''.join('<div class="%s"><span class="side-t">%s</span>%s</div>' % (k, e(w[k]), ''.join(v)) for k, v in sides.items() if v and k != 'other')
    rest = '<div class="more"><span class="side-t">%s</span><ul>%s</ul></div>' % (e(w['other']), ''.join(sides['other'])) if sides['other'] else ''
    return '<div class="rv">%s%s%s</div>' % ('<h4>%s</h4>' % paper.inline(title) if title else '', '<div class="sides">%s</div>' % columns if columns else '', rest)


def wide(text):
    return sum(2 if ord(c) > 0x2e7f else 1 for c in text)


def cut(text, most):
    """At most so many half-widths of a text."""
    if wide(text) <= most:
        return text
    while wide(text) > most - 1:
        text = text[:-1]
    return text.rstrip() + '…'


def bars(caption, lines):
    rows = []
    for line in (x for x in lines if x.strip()):
        label, value, note = ([x.strip() for x in line.split('|', 2)] + ['', ''])[:3]
        number = re.fullmatch(r'[^\d]{0,3}([\d,]+(?:\.\d+)?)\s*([%KMB]?)[^\d]{0,4}', value)
        if not number:
            return wrong('bars: "%s" is no number, a line is label | number | words' % line.strip()[:60])
        rows.append((label, float(number.group(1).replace(',', '')) * {'K': 1e3, 'M': 1e6, 'B': 1e9}.get(number.group(2), 1), value, note))
    if not rows:
        return ''
    most, side = max(r[1] for r in rows) or 1, min(230, 24 + max(wide(r[0]) for r in rows) * 7)
    tail = min(250, 30 + max(wide(r[3] or r[2]) for r in rows) * 6.6)
    room, out = 760 - side - tail, []
    for i, (label, number, value, note) in enumerate(rows):
        y = 8 + i * 32
        out.append('<text x="%d" y="%d" font-size="13" text-anchor="end" fill="#181715">%s</text><rect x="%d" y="%d" width="%.1f" height="16" rx="3" fill="#166534"/><text x="%.1f" y="%d" font-size="13" fill="#5c5953">%s</text>' % (
            side - 12, y + 16, e(cut(label, int((side - 20) / 6.6))), side, y + 3, max(2, room * number / most), side + max(2, room * number / most) + 9, y + 16, e(cut(note or value, int((tail - 12) / 6.4)))))
    return paper.chart('<svg viewBox="0 0 760 %d">%s</svg>' % (len(rows) * 32 + 12, ''.join(out)), caption)


def stars(text):
    """How many of each star the newest reviews have. The most helpful ones are picked by others, so they stay out of it."""
    names, _, caption = text.partition('|')
    out, n = [], 0
    for key in (x.strip() for x in re.split(r'[,，\s]+', names) if x.strip()):
        data = STORE['files'].get(key)
        if not data:
            wrong('stars: no reviews of %s are saved here' % key)
            continue
        rows = [r for r in data['rows'] if r.get('by') == 'recent']
        if not rows:                                       # Google Play is asked star by star, and the most helpful ones are chosen by others
            wrong('stars: the saved reviews of %s are not its newest ones in a row, so their stars say nothing: leave it out' % key)
            continue
        many, x, y = collections.Counter(r['stars'] for r in rows), 190.0, 30 + n * 34
        out.append('<text x="178" y="%d" font-size="13" text-anchor="end" fill="#181715">%s</text>' % (y + 14, e(cut(data['name'], 25))))
        for s in range(1, 6):
            w = 470 * many[s] / len(rows)
            out.append('<rect x="%.1f" y="%d" width="%.1f" height="18" fill="%s"/>' % (x, y, max(0, w - 1), INKS[s]) + ('<text x="%.1f" y="%d" font-size="12" text-anchor="middle" fill="%s">%d%%</text>' % (x + w / 2, y + 13, '#181715' if s == 3 else '#fff', round(100 * many[s] / len(rows))) if w > 34 else '') if w else '')
            x += w
        out.append('<text x="670" y="%d" font-size="12" fill="#5c5953">%s</text>' % (y + 14, e(STORE['w']['stars'] % format(len(rows), ','))))
        n += 1
    key = ''.join('<rect x="%d" y="8" width="10" height="10" rx="2" fill="%s"/><text x="%d" y="17" font-size="12" fill="#5c5953">%d★</text>' % (190 + i * 52, INKS[s], 205 + i * 52, s) for i, s in enumerate(range(1, 6)))
    return paper.chart('<svg viewBox="0 0 760 %d">%s%s</svg>' % (34 + n * 34, key, ''.join(out)), caption.strip()) if n else ''


def blocks(text):
    """(the text with a mark where each block of this report was, the blocks as HTML)."""
    lines, out, made, i, code = said(text).split('\n'), [], [], 0, False

    def put(page):
        out.extend(['', MARK % len(made), ''])
        made.append(page)
    while i < len(lines):
        fence, line = None if code else FENCE.fullmatch(lines[i]), None if code else LINE.fullmatch(lines[i])
        if fence:
            end = next((k for k in range(i + 1, len(lines)) if lines[k].strip().startswith('```')), len(lines))
            put((rivals if fence.group(1).lower() == 'rivals' else bars)(fence.group(2), lines[i + 1:end]))
            i = end + 1
        elif line and line.group(1).lower() == 'stars':
            put(stars(line.group(2)))
            i += 1
        elif line:                                         # reviews that follow each other stand together
            group = []
            while i < len(lines) and (not lines[i].strip() or LINE.fullmatch(lines[i]) and LINE.fullmatch(lines[i]).group(1).lower() == 'review'):
                if lines[i].strip():
                    group.append(review(LINE.fullmatch(lines[i]).group(2)))
                i += 1
            put('<div class="says">%s</div>' % ''.join(group))
        else:
            code ^= lines[i].strip().startswith('```')
            stray = None if code else re.search(r'\[\[\s*(review|stars)\b[^\]]*\]?\]?', lines[i], re.I)
            if stray:
                wrong('a [[%s: …]] stands on a line of its own, not in the middle of "%s"' % (stray.group(1).lower(), lines[i].strip()[:50]))
            out.append(lines[i])
            i += 1
    return '\n'.join(out), made


plain_rich = paper.rich


def rich(text, source=None):
    text, made = blocks(text)
    page = plain_rich(text, source)
    for i, block in enumerate(made):
        page = page.replace('<p>%s</p>' % (MARK % i), block)
    return page


paper.rich = rich
view.CSS += CSS


def main():
    if {'-h', '--help'} & set(sys.argv[1:]):
        print(__doc__)
        return
    folder, may_open = base.arguments(sys.argv[1:], 'usage: pain-points-report.py DIR [--no-open]', die)
    board = base.load(folder, 'pain-points.json')
    if not isinstance(board, dict):
        die('pain-points.json must be one object')
    board['idea'] = board.get('topic') or board.get('idea')
    load(folder)
    STORE['zh'] = str(board.get('lang', 'zh')).startswith('zh')
    STORE['w'] = WORDS['zh' if STORE['zh'] else 'en']
    parts = view.check(board)
    view.with_icons(folder)
    page = view.build(board, parts, folder, datetime.date.today().isoformat())
    if STORE['wrong']:
        die('pain-points.json needs fixing:\n- ' + '\n- '.join(STORE['wrong']))
    target = os.path.join(folder, 'report.html')
    with open(target, 'w', encoding='utf-8') as f:
        f.write(page)
    if paper.SHOP['missing']:
        print('no such picture in evidence/, left out: ' + ', '.join(dict.fromkeys(paper.SHOP['missing'])))
    if paper.SHOP['notes']:
        print('charts to look at again:\n- ' + '\n- '.join(paper.SHOP['notes']))
    odd = [k for k in view.strangers(board, folder) if k not in STORE['apps']]
    if odd:
        print('linked, but in none of the saved answers, check the key: ' + ', '.join(odd))
    if STORE['plain']:
        print('quoted without a translation: ' + ', '.join(STORE['plain']))
    if STORE['moved']:
        print('out for less than a year, so moved from lost to early; see that your own words do not call them failures either:\n- ' + '\n- '.join(dict.fromkeys(STORE['moved'])))
    if STORE['made']:
        print('out for less than a year and at $10K a month or more already, so moved to won; see that your own words say so too:\n- ' + '\n- '.join(dict.fromkeys(STORE['made'])))
    many = collections.Counter(STORE['reviews'][x]['stars'] for x in dict.fromkeys(STORE['quoted']))
    print('in the text: %d pictures in place, %d charts, %d reviews quoted (%s), rivals: %d won, %d lost, %d too new, %d outside the stores' % (
        paper.SHOP['figures'], paper.SHOP['charts'], sum(many.values()), ', '.join('%d★ %d' % x for x in sorted(many.items())) or 'none', *(STORE['sides'][k] for k in ('won', 'lost', 'early', 'other'))))
    print('pictures are in %s: keep them next to the page' % os.path.join(folder, 'evidence'))
    base.hand_over(target, may_open)


if __name__ == '__main__':
    main()
