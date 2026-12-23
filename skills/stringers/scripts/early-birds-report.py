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
import re
import shutil
import subprocess
import sys
import tempfile

WORDS = {
    'zh': dict(guide='早鸟图鉴', of='共 %d 只', you='你的情况', how='先看哪几个', overview='一眼看完', days='%d 天', months='%d 个月', launched='上架 %s',
               money='估算月收入', unknown='说不准', ratings='评分数', fun='这个点子有趣在哪', worth='为什么值得做', why='为什么推荐给你',
               note='数据截至 %s。收入是第三方估算，只看数量级；截图与图标来自 App Store，版权归各自开发者。', made='用 Stringers 生成 · stringers.io', video='看视频', plays='%s 次播放'),
    'en': dict(guide='Early Bird Field Guide', of='%d birds', you='Your situation', how='Where to start', overview='At a glance', days='%d days', months='%d months', launched='Launched %s',
               money='Est. revenue / month', unknown='Unclear', ratings='Ratings', fun='What makes the idea interesting', worth='Why it is worth doing', why='Why it is here for you',
               note='Data as of %s. Revenue is a third-party estimate: read the order of magnitude only. Icons and screenshots are from the App Store and belong to their developers.', made='Made with Stringers · stringers.io', video='watch', plays='%s plays'),
}
FIELDS = ('id', 'hook', 'what', 'fun', 'worth', 'why')
ON_COVER, ON_OVERVIEW, MOST = 15, 9, 40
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
    wrong, seen = [], set()
    if not 1 <= len(picks.get('picks') or []) <= MOST:
        wrong.append('picks: 1 to %d entries' % MOST)
    for key in ('title', 'summary'):
        if not isinstance(picks.get(key), str) or not picks[key].strip():
            wrong.append('%s: missing text' % key)
    for i, p in enumerate(picks.get('picks') or [], 1):
        wrong += ['pick %d: "%s" is missing' % (i, k) for k in FIELDS if not str(p.get(k) or '').strip()]
        if str(p.get('id')) not in facts['apps']:
            wrong.append('pick %d: id %s is not in facts.json, run early-birds.py --check with it' % (i, p.get('id')))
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

    def cash(a):
        return money(a['revenue']) if a['revenue'] else e(w['unknown'])

    def short(name):
        return re.split(r' [-–—|] |: ', name)[0]

    pages.append('<section class="sun"><p><b>%s</b></p><h1 style="font-size:%dpx;margin-top:36px">%s</h1><p style="margin-top:28px;font-size:25px">%s</p><div class="icons">%s</div><div class="foot"><span>%s</span><span>%s</span></div></section>' % (
        e(w['guide']), 92 if len(picks['title']) <= 16 else 68, e(picks['title']), e(w['of'] % len(chosen)) + ' · ' + e(facts['asof']),
        ''.join(img(a['icon']) for _, a in chosen[:ON_COVER]), e(w['made']), e(facts['asof'])))
    you = picks.get('you') or []
    page(('<h2>%s</h2><div style="margin-top:24px">%s</div>' % (e(w['you']), bullets(you)) if you else '') + '<div class="why"><h3>%s</h3>%s</div>' % (e(w['how']), para(picks['summary'])))
    for at in range(0, len(chosen), ON_OVERVIEW):
        page('<h2 style="margin-bottom:20px">%s</h2>%s' % (e(w['overview']), ''.join(
            '<div class="row"><em>%02d</em>%s<div><b>%s</b><span>%s</span></div><i>%s</i></div>' % (
                n, img(a['icon'], size='width="72" height="72"'), e(short(a['name'])), e(p['hook']), cash(a)) for n, (p, a) in enumerate(chosen[at:at + ON_OVERVIEW], at + 1))))
    for i, (p, a) in enumerate(chosen, 1):
        video = a.get('video') or {}
        clip = ' <a href="%s">%s · %s</a>' % (link(video['url']), e(w['video']), e(w['plays'] % format(video['plays'], ','))) if video.get('url') and video.get('plays') else ''
        shots = '<div class="shots" style="height:300px">%s</div>' % ''.join('<img src="%s" alt="" style="height:300px">' % link(s) for s in a['shots']) if a['shots'] else ''
        page('<div class="head">%s<div><span class="no" style="margin-bottom:6px">No.%02d</span><h2 style="font-size:38px"><a href="%s" style="text-decoration:none">%s</a></h2></div></div>'
             '<p style="margin-top:16px">%s</p><div class="stats" style="margin:18px 0"><div><b>%s</b><span>%s</span></div><div><b>%s</b><span>%s</span></div><div><b>%s</b><span>%s</span></div></div>'
             '<div class="why" style="margin-top:0"><h3>%s</h3><p style="font-size:23px">%s</p></div>%s%s%s' % (
                 img(a['icon'], size='width="104" height="104"'), i, link(a['url']), e(short(a['name'])), e(p['what']),
                 cash(a), e(w['money']), e(age(a)), e(w['launched'] % a['launched']), format(a['ratings'] or 0, ','), e(w['ratings']),
                 e(w['fun']), e(p['fun']), box('worth', '<p>%s%s</p>' % (e(p['worth']), clip)), box('why', para(p['why'])), shots))
    pages.append('<section class="dark"><p style="margin-top:820px;font-size:17px;opacity:.75">%s</p><p style="font-size:17px;opacity:.75;margin-top:8px">%s</p></section>' % (e(w['note'] % facts['asof']), e(w['made'])))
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
