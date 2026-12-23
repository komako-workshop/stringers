#!/usr/bin/env python3
"""Turn the picks of /early-birds into a shareable field guide: report.pdf, and report.html next to it.

    python3 early-birds-report.py DIR        # reads DIR/picks.json (written by the agent) and DIR/facts.json (by early-birds.py --check)

Every page is a 3:4 card, so it reads on a phone and any page can be posted as a picture. Names, figures, icons and
screenshots come from facts.json only; picks.json holds the judgement. Needs Chrome, Chromium or Edge for the PDF; without
one the HTML is still written. Standard library only; writes nothing outside DIR.
"""
import glob
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile

WORDS = {
    'zh': dict(guide='早鸟图鉴', of='共 %d 只', you='你的情况', how='我怎么挑的', overview='一眼看完', launched='上架 %s', days='%d 天', months='%d 个月',
               money='估算月收入', unknown='说不准', ratings='评分数', age='上架多久', grew='它靠什么起来的', why='为什么适合你', yours='换成你来做',
               first='第一版做', skip='先不做', charge='怎么收费', users='第一批用户从哪来', risk='最大的风险', test='动手前先试', avoid='看着赚钱，但别碰',
               deep='先试这几个', more='还有这些也值得看', catch='要当心', next='下一步', copy='复制这句给你的 Agent', note='数据截至 %s。收入是第三方估算，只看数量级；截图与图标来自 App Store，版权归各自开发者。', made='用 Stringers 生成 · stringers.io', range='区间 %s–%s', video='看视频', plays='%s 次播放'),
    'en': dict(guide='Early Bird Field Guide', of='%d birds', you='Your situation', how='How these were picked', overview='At a glance', launched='Launched %s', days='%d days', months='%d months',
               money='Est. revenue / month', unknown='Unclear', ratings='Ratings', age='Age', grew='How it took off', why='Why it fits you', yours='Your version',
               first='Version one', skip='Leave out', charge='How to charge', users='First users', risk='Biggest risk', test='Test before building', avoid='Earning, but not for you',
               deep='Try these first', more='Also worth a look', catch='Watch out', next='Next step', copy='Copy this to your agent', note='Data as of %s. Revenue is a third-party estimate: read the order of magnitude only. Icons and screenshots are from the App Store and belong to their developers.', made='Made with Stringers · stringers.io', range='range %s–%s', video='watch', plays='%s plays'),
}
TEXT = ('id', 'idea', 'what', 'grew', 'why', 'users', 'charge', 'risk', 'test')
LISTS = ('first', 'skip')
SHORT = ('id', 'idea', 'what', 'grew', 'why', 'start', 'catch')      # the entries of "more": one page each
ON_COVER, ON_OVERVIEW = 15, 9
CSS = """
@page{size:810px 1080px;margin:0}*{box-sizing:border-box;margin:0}html{-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{font-family:-apple-system,"PingFang SC","Noto Sans CJK SC","Noto Sans SC","Microsoft YaHei",Helvetica,Arial,sans-serif;color:#141414;background:#ddd}
section{width:810px;height:1080px;padding:64px 60px 76px;position:relative;overflow:hidden;background:#fff;page-break-after:always;break-after:page;margin:0 auto}
section:last-child{page-break-after:auto;break-after:auto}.sun{background:#ffd02e}.dark{background:#141414;color:#fff}
h1{text-wrap:balance;word-break:auto-phrase;line-height:1.05;letter-spacing:-.03em;font-weight:800}h2{font-size:46px;line-height:1.2;letter-spacing:-.01em;font-weight:800}
h3{font-size:19px;font-weight:700;margin-bottom:6px}p,li{font-size:21px;line-height:1.55}ul{list-style:none;padding:0}li{padding-left:22px;position:relative}li:before{content:"";position:absolute;left:2px;top:14px;width:7px;height:7px;border-radius:9px;background:currentColor}
.foot{position:absolute;left:60px;right:60px;bottom:30px;font-size:15px;display:flex;justify-content:space-between;opacity:.6}
.icons{display:grid;grid-template-columns:repeat(5,1fr);gap:20px;position:absolute;left:60px;right:60px;bottom:100px}.icon{border-radius:22.5%;display:block;object-fit:cover;background:#eee}
.icons .icon{width:100%;aspect-ratio:1}.row{display:grid;grid-template-columns:34px 72px 1fr auto;gap:20px;align-items:center;padding:14px 0;border-bottom:1px solid #e4e4e4}.row em{font-style:normal;color:#999;font-size:18px}.row b{font-size:25px;line-height:1.35;display:block}.row span{font-size:17px;color:#666}.row i{font-style:normal;font-weight:700;font-size:26px;white-space:nowrap}
.head{display:flex;gap:24px;align-items:center}.no{font-size:19px;font-weight:700;background:#ffd02e;display:inline-block;padding:4px 14px;border-radius:99px;margin-bottom:20px}
.stats{display:grid;grid-template-columns:1.3fr 1fr 1fr;margin:28px 0;border-top:3px solid #141414}.stats div{padding:14px 12px 0 0}.stats b{display:block;font-size:34px;line-height:1.2;letter-spacing:-.02em}.stats span{font-size:15px;color:#666;display:block}
.shots{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-top:26px;height:400px}.shots img{width:100%;height:400px;object-fit:cover;object-position:top;border-radius:18px;border:1px solid #e4e4e4}
.two{display:grid;grid-template-columns:1fr 1fr;gap:28px}.box{margin-top:26px}.why{background:#ffd02e;border-radius:20px;padding:22px 26px;margin-top:26px}
.fit{transform-origin:top left}a{color:inherit}code{font-family:inherit;font-size:22px;line-height:1.6;display:block;background:#2b2b2b;border-radius:16px;padding:22px 26px;margin-top:12px;overflow-wrap:anywhere}
"""
# a page whose text runs long is scaled down a little rather than cut
FIT = """<script>addEventListener('load',()=>document.querySelectorAll('.fit').forEach(f=>{const room=f.parentElement.clientHeight-64-84;
let z=1;while(f.scrollHeight*z>room&&z>.7){z-=.02;f.style.zoom=z;}if(f.getBoundingClientRect().height>room+2)document.body.dataset.over=(document.body.dataset.over||'')+f.dataset.p+' ';}))</script>"""


def die(message):
    print('early-birds-report.py: ' + message, file=sys.stderr)
    sys.exit(2)


def load(folder, name):
    try:
        with open(os.path.join(folder, name), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError) as exc:
        die('cannot read %s: %s' % (name, exc))


def check(picks, facts):
    wrong = []
    if not 1 <= len(picks.get('picks') or []) <= 10:
        wrong.append('picks: 1 to 10 entries')
    for key in ('title', 'summary', 'next'):
        if not isinstance(picks.get(key), str) or not picks[key].strip():
            wrong.append('%s: missing text' % key)
    for i, p in enumerate(picks.get('picks') or [], 1):
        wrong += ['pick %d: "%s" is missing' % (i, k) for k in TEXT if not str(p.get(k) or '').strip()]
        wrong += ['pick %d: "%s" must be a list' % (i, k) for k in LISTS if not isinstance(p.get(k), list) or not p[k]]
    for i, p in enumerate(picks.get('more') or [], 1):
        wrong += ['more %d: "%s" is missing' % (i, k) for k in SHORT if not str(p.get(k) or '').strip()]
    seen = set()
    for p in (picks.get('picks') or []) + (picks.get('more') or []):
        if str(p.get('id')) not in facts['apps']:
            wrong.append('id %s is not in facts.json, run early-birds.py --check with it' % p.get('id'))
        if p.get('id') in seen:
            wrong.append('id %s appears twice' % p.get('id'))
        seen.add(p.get('id'))
    if wrong:
        die('picks.json needs fixing:\n- ' + '\n- '.join(wrong))


def e(text):
    return html.escape(str(text), quote=True)


def link(url):
    return e(url) if str(url).startswith('https://') else '#'


def money(v):
    return '$%.1fK' % (v / 1000) if v < 9950 else '$%dK' % round(v / 1000)


def build(picks, facts):
    w = WORDS['zh' if str(picks.get('lang', 'zh')).startswith('zh') else 'en']
    chosen = [(p, facts['apps'][str(p['id'])]) for p in picks['picks']]
    more = [(p, facts['apps'][str(p['id'])]) for p in picks.get('more') or []]
    pages = []

    def page(body, kind='', foot=True):
        n = len(pages) + 1
        pages.append('<section class="%s"><div class="fit" data-p="%d">%s</div>%s</section>' % (
            kind, n, body, '<div class="foot"><span>%s</span><span>%d</span></div>' % (e(w['guide']), n) if foot else ''))

    def age(a):
        return w['days'] % a['days'] if a['days'] < 60 else w['months'] % (a['days'] // 30)

    def img(url, css='icon', size=''):
        return '<img class="%s" src="%s" alt="" %s>' % (css, link(url), size)

    def bullets(items):
        return '<ul>%s</ul>' % ''.join('<li>%s</li>' % e(x) for x in items)

    def box(name, body):
        return '<div class="box"><h3>%s</h3>%s</div>' % (e(w[name]), body)

    def para(text):
        return '<p>%s</p>' % e(text)

    pages.append('<section class="sun"><p><b>%s</b></p><h1 style="font-size:%dpx;margin-top:36px">%s</h1><p style="margin-top:28px;font-size:25px">%s</p><div class="icons">%s</div><div class="foot"><span>%s</span><span>%s</span></div></section>' % (
        e(w['guide']), 92 if len(picks['title']) <= 16 else 68, e(picks['title']), e(w['of'] % len(chosen + more)) + ' · ' + e(facts['asof']),
        ''.join(img(a['icon']) for _, a in (chosen + more)[:ON_COVER]), e(w['made']), e(facts['asof'])))
    you = picks.get('you') or []
    page('<h2>%s</h2><div style="margin-top:24px">%s</div><div class="why"><h3>%s</h3>%s</div>' % (e(w['you']), bullets(you), e(w['how']), para(picks['summary']))
         if you else '<h2>%s</h2><div class="why">%s</div>' % (e(w['how']), para(picks['summary'])))
    def rows(group, start):
        return ''.join('<div class="row"><em>%02d</em>%s<div><b>%s</b><span>%s · %s</span></div><i>%s</i></div>' % (
            n, img(a['icon'], size='width="72" height="72"'), e(p['idea']), e(a['name'].split(' - ')[0].split(':')[0]), e(age(a)), money(a['revenue']) if a['revenue'] else e(w['unknown'])) for n, (p, a) in enumerate(group, start))

    page('<h2 style="margin-bottom:20px">%s</h2>%s' % (e(w['deep']), rows(chosen, 1)))
    for at in range(0, len(more), ON_OVERVIEW):
        page('<h2 style="margin-bottom:20px">%s</h2>%s' % (e(w['more']), rows(more[at:at + ON_OVERVIEW], len(chosen) + 1 + at)))
    for i, (p, a) in enumerate(chosen, 1):
        cash = '<b>%s</b>' % (money(a['revenue']) if a['revenue'] else e(w['unknown']))
        spread = e(w['range'] % (money(a['lo']), money(a['hi']))) if a['revenue'] and a.get('lo') and a.get('hi') else ''
        video = a.get('video') or {}
        clip = ' <a href="%s">%s · %s</a>' % (link(video['url']), e(w['video']), e(w['plays'] % format(video['plays'], ','))) if video.get('url') and video.get('plays') else ''
        shots = '<div class="shots">%s</div>' % ''.join(img(s, '') for s in a['shots']) if a['shots'] else ''
        page('<span class="no">No.%02d</span><div class="head">%s<div><h2><a href="%s" style="text-decoration:none">%s</a></h2><p style="color:#666;font-size:17px">%s · %s</p></div></div>'
             '<div class="stats"><div>%s<span>%s</span><span>%s</span></div><div><b>%s</b><span>%s</span></div><div><b>%s</b><span>%s</span></div></div><p>%s</p>%s%s' % (
                 i, img(a['icon'], size='width="112" height="112"'), link(a['url']), e(a['name']), e(a['genre']), e(a['developer']),
                 cash, e(w['money']), spread, e(age(a)), e(w['launched'] % a['launched']), format(a['ratings'] or 0, ','), e(w['ratings']),
                 e(p['what']), box('grew', '<p>%s%s</p>' % (e(p['grew']), clip)), shots))
        page('<span class="no">No.%02d · %s</span><h2>%s</h2><div class="why" style="margin-top:20px"><h3>%s</h3>%s</div><div class="two">%s%s</div>%s%s%s%s' % (
            i, e(w['yours']), e(p['idea']), e(w['why']), para(p['why']), box('first', bullets(p['first'])), box('skip', bullets(p['skip'])),
            box('users', para(p['users'])), box('charge', para(p['charge'])), box('risk', para(p['risk'])), box('test', para(p['test']))))
    for i, (p, a) in enumerate(more, len(chosen) + 1):
        shot = '<img src="%s" alt="" style="width:210px;height:440px;object-fit:cover;object-position:top;border-radius:18px;border:1px solid #e4e4e4">' % link(a['shots'][0]) if a['shots'] else ''
        page('<span class="no">No.%02d</span><h2>%s</h2><div class="why" style="margin-top:20px"><h3>%s</h3>%s</div>'
             '<div style="display:grid;grid-template-columns:1fr %s;gap:30px;margin-top:28px"><div><div class="head" style="gap:16px">%s<div><h3 style="margin:0"><a href="%s">%s</a></h3>'
             '<p style="color:#666;font-size:17px">%s · %s</p></div></div>%s%s</div>%s</div>%s%s' % (
                 i, e(p['idea']), e(w['why']), para(p['why']), '210px' if shot else '0', img(a['icon'], size='width="72" height="72"'), link(a['url']), e(a['name']),
                 (money(a['revenue']) + ' / ' + e(w['money'])) if a['revenue'] else e(w['money']) + ' ' + e(w['unknown']), e(age(a)),
                 '<div class="box">%s</div>' % para(p['what']), box('grew', para(p['grew'])), shot, box('first', para(p['start'])), box('catch', para(p['catch']))))
    if picks.get('avoid'):
        page('<h2>%s</h2>%s' % (e(w['avoid']), ''.join('<div class="box"><h3 style="font-size:24px">%s</h3>%s</div>' % (e(x['name']), para(x['why'])) for x in picks['avoid'])))
    page('<h2>%s</h2><div style="margin-top:24px">%s</div><div class="box"><h3>%s</h3><code>%s</code></div><p style="margin-top:60px;font-size:16px;opacity:.65">%s</p><p style="font-size:16px;opacity:.65">%s</p>' % (
        e(w['next']), para(picks['next']), e(w['copy']), e(picks.get('copy') or '/validate ' + picks['picks'][0]['idea']), e(w['note'] % facts['asof']), e(w['made'])), 'dark')
    return '<!doctype html><html lang="%s"><meta charset="utf-8"><meta name="viewport" content="width=810"><title>%s</title><style>%s</style><body>%s%s</body></html>' % (
        'zh-CN' if w is WORDS['zh'] else 'en', e(picks['title']), CSS, ''.join(pages), FIT), len(pages)


def browser():
    names = ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'microsoft-edge', 'chrome', 'msedge')
    places = ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
              '/Applications/Chromium.app/Contents/MacOS/Chromium', r'C:\Program Files\Google\Chrome\Application\chrome.exe',
              r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe']
    for cache in ('~/.cache/ms-playwright/chromium-*/chrome-linux*/chrome', '~/Library/Caches/ms-playwright/chromium-*/chrome-mac*/*.app/Contents/MacOS/*'):
        places += sorted(glob.glob(os.path.expanduser(cache)), reverse=True)
    return os.environ.get('CHROME') or next((shutil.which(n) for n in names if shutil.which(n)), None) or next((p for p in places if os.path.exists(p)), None)


def main():
    if len(sys.argv) != 2 or sys.argv[1].startswith('-'):
        die('usage: early-birds-report.py DIR')
    folder = os.path.abspath(sys.argv[1])
    picks, facts = load(folder, 'picks.json'), load(folder, 'facts.json')
    check(picks, facts)
    page, count = build(picks, facts)
    source, target = os.path.join(folder, 'report.html'), os.path.join(folder, 'report.pdf')
    with open(source, 'w', encoding='utf-8') as f:
        f.write(page)
    chrome = browser()
    if not chrome:
        print('no Chrome, Chromium or Edge found, so no PDF. The report: %s (open it and print to PDF)' % source)
        return
    with tempfile.TemporaryDirectory() as profile:
        base = [chrome, '--headless=new', '--disable-gpu', '--user-data-dir=' + profile, '--virtual-time-budget=20000']
        if sys.platform.startswith('linux'):
            base.append('--no-sandbox')
        url = 'file://' + source
        try:
            subprocess.run(base + ['--no-pdf-header-footer', '--print-to-pdf=' + target, url], capture_output=True, timeout=120)
            dom = subprocess.run(base + ['--dump-dom', url], capture_output=True, timeout=120).stdout.decode('utf-8', 'replace')
        except (OSError, subprocess.TimeoutExpired) as exc:
            die('the browser failed (%s); the HTML is at %s' % (exc, source))
    if not os.path.exists(target):
        die('the browser wrote no PDF; the HTML is at ' + source)
    print('%d pages: %s' % (count, target))
    over = dom.split('data-over="', 1)[1].split('"', 1)[0].split() if 'data-over="' in dom else []
    if over:
        print('too much text on page %s: shorten those entries in picks.json and run again' % ', '.join(over))


if __name__ == '__main__':
    main()
