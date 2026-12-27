#!/usr/bin/env python3
"""Turn the picks of /waves into the niche board: one interactive page, report.html.

    python3 waves-report.py DIR        # reads DIR/picks.json (written by the agent), DIR/data/catalog.json (by waves.py --all --out DIR/data)
                                       # and DIR/facts.json (by waves.py --deep ... --out DIR)

The page is a single file in the look of the early bird board: styles, script and logo are inside it, only icons come from
Apple's and Google's servers. Every card shows who entered when and what each earns now, and has two buttons: the niche on
Stringers, and the request to research it, to be pasted to an agent. Names and figures come from catalog.json only;
picks.json holds the judgement: "top", the niches recommended with reasons, and "rest", all the others in order, each with
a "note" or without. A niche of the catalog that is in neither is added at the end by score, so none is ever missing.
Standard library only; writes nothing but DIR/report.html.
"""
import collections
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


base = sibling('early-birds-report.py')          # one look for both boards: styles, icons, logo and the small helpers
kit = sibling('waves.py')                        # who tells the story of a niche, and what counts as earning
e, icon = base.e, base.icon

WAVE_PAGE = 'https://stringers.io/appdb/#wave/'
FIELDS = ('id', 'hook', 'what', 'worth', 'why')
MOST = 40
HIGH, GOOD = 60, 50      # the tiers of the site: 60+ high, 50-59 selected, 40-49 worth a look
TOP_PLAYERS, MINI_PLAYERS = 12, 4
CJK = re.compile(r'[\u3400-\u9fff]')
WORDS = {
    'zh': dict(
        lang='zh-CN', home='https://stringers.io/', board='跟进赚钱赛道', asof='数据截至 %s', overview='一眼总览表', you='你的情况', first='建议先看', close='关闭',
        copy='复制给 Agent', done='已复制', page='Stringers 详情', points='%s 分', points_tip='值得跟进分，满分 100',
        what='是什么', worth='为什么值得跟', why='为什么推荐给你', review='Stringers 评估',
        earn='确认赚钱 / 总家数', capped='另 %d 家仅知上限', entered='近 3 个月新进', lately='%d 家确认赚钱', none_lately='还没有人确认赚钱', best='最高确认月入', best_cap='最高月入，仅知上限', months='%d 个月', since='首发至今，%s 起',
        m_earn='%s / %s 家确认赚钱', m_entered='近 3 月新进 %d 家', m_lately='%d 家赚钱', m_best='最高 %s / 月', m_since='%s 首发，%s',
        story='玩家进场与当前收入', key='按进场先后，金额是月收入：绿色为确认估收，≤ 为仅知上限', everyone='全部 %d 家', no_month='月份不详', no_money='收入未知', gone='已下架',
        leader='领头', strongest='最强跟进', new='近 3 月新人', newest='最新赚钱', co='同月起步',
        niche='赛道', score='分数', earning='赚钱 / 总数', recent='近 3 月赚钱 / 新进', top='最高月入', age='首发', app='App', platform='平台', month='进场', money='当前月入',
        top_t='为你精读的重点推荐', top_p='先看赛道本身好不好、后来的人赚没赚到，再看和你合不合。按顺序看就行。', rest_t='其余全部 %s 赛道', rest_p='赛道质量为主、和你的匹配度为辅排的序，一条不藏。', n='%d 条',
        all_n='共收录 %d 条 %s 赛道', read_n='精读推荐 %d 条', rest_n='其余 %d 条全部排在下方',
        search='搜赛道、玩家、简介、评估', any_score='全部', high='60+ 高分', good='50+ 精选', hot='近 3 月有新人赚钱', any_dir='全部方向', other='其他方向', none_left='没有符合筛选的赛道。', reset='清除筛选',
        foot='数据截至 %s。收入全部是第三方估算，只看数量级。「确认赚钱」指估算月入 $1K 以上；「≤」是没上畅销榜的 App 的收入上限，不等于真有这么多。「近 3 个月」含当月。分数是 Stringers 给的值得跟进程度，满分 100：60 以上高分，50–59 精选，40–49 可看。',
        rights='图标是各赛道领头 App 的图标，来自 App Store 和 Google Play，版权归各自开发者。'),
    'en': dict(
        lang='en', home='https://stringers.io/en/', board='Proven Niche Board', asof='Data as of %s', overview='At a glance', you='Your situation', first='Where to start', close='Close',
        copy='Copy for Agent', done='Copied', page='Stringers', points='%s/100', points_tip='Worth-following score out of 100',
        what='What it is', worth='Why it is worth following', why='Why for you', review='Stringers review',
        earn='confirmed earning / apps in all', capped='%d more known by a ceiling only', entered='entered in the last 3 months', lately='%d confirmed earning', none_lately='none confirmed earning yet', best='best confirmed revenue a month', best_cap='best a month, a ceiling only', months='%d months', since='since the first one, %s',
        m_earn='%s of %s confirmed earning', m_entered='%d entered in the last 3 months', m_lately='%d of them earning', m_best='Best %s a month', m_since='First in %s, %s ago',
        story='Who entered when, and what they earn now', key='In order of entry, revenue a month: green is a confirmed estimate, ≤ is a ceiling', everyone='All %d', no_month='Unknown', no_money='Unknown', gone='Removed',
        leader='Leader', strongest='Top follower', new='New', newest='Newest earning', co='Same month',
        niche='Niche', score='Score', earning='Earning / all', recent='New earning / new', top='Best', age='First', app='App', platform='Platform', month='Entered', money='Revenue a month',
        top_t='Read closely for you', top_p='First whether the niche is good and latecomers earn, then whether it suits you. Start at the top.', rest_t='Every other %s niche', rest_p='Ordered by the quality of the niche first and the fit with you second. None is left out.', n='%d niches',
        all_n='%d niches scored %s', read_n='%d read closely for you', rest_n='the other %d below',
        search='Search niches, players, reviews', any_score='All', high='60+ high', good='50+ selected', hot='Newcomers earning lately', any_dir='All directions', other='Other', none_left='No niche matches.', reset='Clear filters',
        foot='Data as of %s. All revenue is a third-party estimate: read the order of magnitude only. “Confirmed earning” means an estimate of $1K a month or more; “≤” is the ceiling for an app that is not on the grossing charts, not what it makes. “The last 3 months” includes this one. The score is how much Stringers thinks a niche is worth following, out of 100: 60 and up is high, 50–59 selected, 40–49 worth a look.',
        rights='The icon of a niche is that of its leading app, from the App Store or Google Play, and belongs to its developer.'),
}
PLATFORMS = {'zh': {'Web': '网页', 'Other': '其他'}, 'en': {}}
# what the script in the page says, and the request it writes
SCRIPT_WORDS = {
    'zh': dict(
        copied='已复制，直接粘贴给你的 Agent', failed='没能自动复制，请手动复制这段话', shown='显示 %n / %a 条', all='共 %n 家，按进场先后', omitted='另有 %n 家没有逐条列出。', omitted_low='另有 %n 家没有逐条列出，都没有月入 $1K 以上的迹象。',
        wave='我从跟进赚钱赛道看板看到 %s，帮我深入研究一下这条赛道（领头和赚钱跟进者怎么起量、怎么收钱、还有什么切口和风险，结合我的情况看值不值得跟）。'),
    'en': dict(
        copied='Copied — paste it to your agent', failed='Could not copy. Please copy this by hand', shown='%n of %a shown', all='%n apps, in order of entry', omitted='%n more are not listed one by one.', omitted_low='%n more are not listed one by one; none shows signs of earning $1K a month.',
        wave='I spotted %s on the proven niche board. Please research this niche deeply — how the leader and the followers that earn grew, how they charge, which openings and risks are left, and whether it is worth following for me.'),
}
CSS = base.CSS + """
.app{grid-template-columns:minmax(0,1fr)}
.tag.t50{background:rgba(160,104,8,.1);color:#8a5a06;font-weight:700}.tag.t40{background:rgba(71,96,122,.1);color:#47607a;font-weight:700}
.tl{margin-top:14px;padding:12px 14px 14px;border-radius:12px;background:var(--bg);box-shadow:inset 0 0 0 1px var(--line)}
.tl-h{display:flex;align-items:center;flex-wrap:wrap;gap:2px 12px;margin-bottom:12px}.tl-h h4{font-size:13px;line-height:1.6;font-weight:700}.tl-h span{flex:1;min-width:0;font-size:12px;line-height:1.6;color:var(--ink3)}
.every{flex:none;display:inline-flex;align-items:center;gap:3px;height:28px;padding:0 9px 0 12px;border-radius:999px;background:var(--card);box-shadow:inset 0 0 0 1px var(--line);font-size:12px;font-weight:600;white-space:nowrap}.every:hover{box-shadow:inset 0 0 0 1px var(--line-hi)}.every svg{width:11px;height:11px;color:var(--ink3)}
.tl ol{list-style:none;display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:14px 0}
.tl li{position:relative;min-width:0;padding:11px 14px 0 0}.tl li::before{content:"";position:absolute;left:0;right:0;top:3px;height:1px;background:var(--line-hi)}.tl li:last-child::before{right:auto;width:26px}
.tl li::after{content:"";position:absolute;left:0;top:0;width:7px;height:7px;border-radius:50%;background:var(--bg);box-shadow:inset 0 0 0 1.5px var(--line-hi)}.tl li.on::after{background:var(--up);box-shadow:none}
.tl .m{display:flex;align-items:center;gap:6px;font:500 11.5px/18px var(--mono);color:var(--ink3);white-space:nowrap}.tl .m em,.tr em{padding:0 5px;border-radius:4px;background:var(--chip);font:600 11px/16px var(--sans);color:var(--ink2)}.tl .m em.go,.tr em.go{background:var(--up-bg);color:var(--up)}
.tl .n{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:13px;line-height:1.55;font-weight:600}a.n:hover{text-decoration:underline;text-underline-offset:3px}
.sum{font-size:14px;line-height:1.5;font-weight:600;color:var(--ink3);font-variant-numeric:tabular-nums;white-space:nowrap}.on .sum{font-weight:700;color:var(--up)}.cap .sum{color:var(--ink2)}
.tr{display:flex;align-items:center;gap:8px 12px;margin-top:9px}.tr ol{flex:1;min-width:0;list-style:none;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:0 18px}
.tr li{min-width:0;display:flex;align-items:center;gap:7px;font-size:12.5px;line-height:24px}.tr .m{flex:none;font:500 11.5px/1 var(--mono);color:var(--ink3)}.tr .n{flex:0 1 auto;min-width:24px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:500}.tr .sum,.tr em{flex:none;font-size:12.5px;font-style:normal;white-space:nowrap}.tr em{font-size:11px}
.hot{height:36px;padding:0 13px;font-size:12.5px}.pickd{position:relative;flex:none;display:inline-flex;align-items:center}.pickd select{-webkit-appearance:none;appearance:none;max-width:190px;height:36px;padding:0 30px 0 13px;border:0;border-radius:999px;background:var(--field);box-shadow:inset 0 0 0 1px var(--line);font:600 12.5px/1 var(--sans);color:var(--ink);text-overflow:ellipsis;cursor:pointer}.pickd svg{position:absolute;right:12px;width:11px;height:11px;color:var(--ink3);transform:rotate(90deg);pointer-events:none}
.pv-h>div{min-width:0}.pv-h p{font-size:12.5px;line-height:1.5;color:var(--ink3)}#every{width:min(760px,calc(100vw - 32px))}#every td{padding-top:8px;padding-bottom:8px}#every td:first-child,#every th:first-child{width:auto;max-width:none;font:500 12px/1.5 var(--mono);white-space:nowrap}#every td:nth-child(2),#every th:nth-child(2){width:99%;max-width:0;text-align:left;white-space:normal;overflow-wrap:anywhere}#every thead th:not(:first-child){padding-left:16px}#table thead th{padding-left:14px}#table thead th:first-child{padding-left:0}#every td em{margin-left:7px;padding:1px 6px;border-radius:5px;background:var(--chip);font-style:normal;font-size:11px;font-weight:600;color:var(--ink2);white-space:nowrap}#every td a:hover{text-decoration:underline;text-underline-offset:3px}#every-more{padding:12px 0 2px;font-size:12.5px;color:var(--ink3)}
@media(max-width:1100px){.tl ol{grid-template-columns:repeat(4,minmax(0,1fr))}.tr ol{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:620px){
  .tl{padding:12px}.tl-h span{order:1;flex-basis:100%}.tl-h h4{flex:1}
  .tl ol{display:block}.tl li,.tl li:last-child{display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:center;gap:0 9px;padding:4px 0 4px 16px}.tl li::before,.tl li:last-child::before{left:3px;right:auto;top:0;bottom:0;width:1px;height:auto}.tl li:first-child::before{top:50%}.tl li:last-child::before{bottom:50%}.tl li::after{top:calc(50% - 3px)}
  .tl .m em{order:0}.tl .sum{font-size:13.5px}
  .tr{display:block}.tr ol{grid-template-columns:minmax(0,1fr)}.tr .sum{margin-left:auto}.tr .every{margin-top:6px}
  .flt .hot{flex:1 1 auto}.pickd{flex:1 1 130px}.pickd select{width:100%;max-width:none;font-size:16px;font-weight:500}#every{width:100vw}#every td.x,#every th.x{display:none}
}
"""
JS = r"""
(function () {
  'use strict';
  var doc = document, root = doc.documentElement, D = JSON.parse(doc.getElementById('board-data').textContent), T = D.words;
  var F = doc.querySelector('.flt'), Q = { sc: 0, hot: false, dir: '*' }, tm;
  function $(id) { return doc.getElementById(id); }
  function all(q, el) { return Array.prototype.slice.call((el || doc).querySelectorAll(q)); }
  function fill(text, map) { return text.replace(/%([a-z])/g, function (m, k) { return k in map ? map[k] : m; }); }

  /* ---- the request of a button */
  function waveText(key) { return fill(T.wave, { s: D.waves[key].name + ' (' + key + ')' }); }

  /* ---- the filters over the full list */
  function plain(text) { return text.normalize('NFKC').toLowerCase(); }
  var minis = all('.mini-app').map(function (c) {
    var w = D.waves[c.dataset.id];
    return { el: c, sc: +c.dataset.sc, hot: 'hot' in c.dataset, dir: c.dataset.dir, text: plain([w.name, c.dataset.dir].concat(all('[data-q]', c).map(function (x) { return x.textContent; }), w.players.map(function (p) { return p[1]; })).join(' ')) };
  });
  function filter() {
    if (!F) return;
    var words = plain(F.querySelector('input').value).split(/\s+/).filter(Boolean), n = 0;
    minis.forEach(function (m) {
      var ok = m.sc >= Q.sc && (!Q.hot || m.hot) && (Q.dir === '*' || m.dir === Q.dir) && words.every(function (w) { return m.text.indexOf(w) >= 0; });
      m.el.classList.toggle('hide', !ok); if (ok) n++;
    });
    all('[data-fsc]', F).forEach(function (b) { b.setAttribute('aria-pressed', +b.dataset.fsc === Q.sc); });
    F.querySelector('[data-hot]').setAttribute('aria-pressed', Q.hot);
    F.querySelector('.cnt').textContent = fill(T.shown, { n: n, a: minis.length }); F.parentNode.classList.toggle('zero', !n);
  }
  function unfilter() { if (F) { F.querySelector('input').value = ''; Q = { sc: 0, hot: false, dir: '*' }; if (F.querySelector('select')) F.querySelector('select').value = '*'; filter(); } }

  /* ---- copying */
  function front() { return doc.querySelector('dialog[open]') || doc.body; }       // an open dialog covers everything outside it
  function toast(text) {
    var box = $('toast'); if (box.parentNode !== front()) { front().appendChild(box); void box.offsetWidth; }
    $('toast-t').textContent = text; box.classList.add('on');
    clearTimeout(tm); tm = setTimeout(function () { box.classList.remove('on'); }, 2600);
  }
  function give(button, text) {
    copy(text).then(function () {
      button.classList.add('done'); clearTimeout(button.tm); button.tm = setTimeout(function () { button.classList.remove('done'); }, 1800); toast(T.copied);
    }, function () { window.prompt(T.failed, text); });
  }
  function copy(text) {
    function byHand() {
      var ta = doc.createElement('textarea'), had = doc.activeElement, ok = false;
      ta.value = text; ta.setAttribute('readonly', ''); ta.style.cssText = 'position:fixed;top:0;left:0;opacity:0'; front().appendChild(ta); ta.select();
      try { ok = doc.execCommand('copy'); } catch (e) {}
      ta.remove(); if (had) had.focus({ preventScroll: true }); return ok ? Promise.resolve() : Promise.reject(new Error('copy'));
    }
    return navigator.clipboard && window.isSecureContext ? navigator.clipboard.writeText(text).catch(byHand) : byHand();
  }

  /* ---- dialogs */
  function open(d) { d.showModal(); root.classList.add('lock'); }
  all('dialog').forEach(function (d) {
    d.addEventListener('close', function () { if (!doc.querySelector('dialog[open]')) root.classList.remove('lock'); });
    d.addEventListener('click', function (e) { if (e.target === d) d.close(); });
  });
  function el(tag, text, css) { var x = doc.createElement(tag); if (text) x.textContent = text; if (css) x.className = css; return x; }
  function everyone(key) {
    var w = D.waves[key];
    $('every-t').textContent = w.name; $('every-n').textContent = fill(T.all, { n: w.all });
    $('every-b').replaceChildren.apply($('every-b'), w.players.map(function (p) {
      var row = el('tr'), name = el('td'), sum = el('td', '', p[4]), link = el(p[0] ? 'a' : 'span', p[1]);
      if (p[0]) { link.href = D.page + p[0]; link.target = '_blank'; link.rel = 'noopener'; }
      name.append(link); if (p[5]) name.append(el('em', p[5]));
      sum.append(el('span', p[3], 'sum')); row.append(el('td', p[2]), name, el('td', p[6], 'x'), sum); return row;
    }));
    $('every-more').textContent = w.more ? fill(w.low ? T.omitted_low : T.omitted, { n: w.more }) : ''; open($('every')); $('every').querySelector('.pv-b').scrollTop = 0;
  }

  /* ---- events */
  doc.addEventListener('click', function (e) {
    var t = e.target.closest('button,a'), d = t && t.dataset;
    if (!t) return;
    if (d.wave) give(t, waveText(d.wave));
    else if (d.every) everyone(d.every);
    else if ('close' in d) t.closest('dialog').close();
    else if (t.id === 'overview') open($('table'));
    else if ('fsc' in d) { Q.sc = +d.fsc; filter(); }
    else if ('hot' in d) { Q.hot = !Q.hot; filter(); }
    else if ('all' in d) unfilter();
    else if (d.jump) { if (t.closest('dialog')) t.closest('dialog').close(); unfilter(); $(d.jump).scrollIntoView({ block: 'start' }); e.preventDefault(); }
  });
  if (F) {
    F.querySelector('input').addEventListener('input', filter);
    if (F.querySelector('select')) F.querySelector('select').addEventListener('change', function (e) { Q.dir = e.target.value; filter(); });
  }
  filter();
})();
"""


def die(message):
    print('waves-report.py: ' + message, file=sys.stderr)
    sys.exit(2)


base.die = kit.die = die


def arrange(picks, catalog):
    """Everything that is not in "top": what "rest" names, in its order, then whatever it forgot, by score. [(entry, niche)] and how many were forgotten."""
    waves = {w['key']: w for w in catalog['items']}
    done, rest = {p.get('id') for p in picks['top']}, []
    for r in picks.get('rest') or []:
        r = r if isinstance(r, dict) else {'id': r}                 # a bare key is an entry without a note
        if r.get('id') not in done:                                 # named twice: the first place counts
            done.add(r.get('id'))
            rest.append((r, waves[r['id']]))
    forgotten = sorted((k for k in waves if k not in done), key=lambda k: -waves[k]['score'])
    return rest + [({'id': k}, waves[k]) for k in forgotten], len(forgotten)


def said(entry, key):
    return str(entry.get(key) or '').strip()


def check(picks, facts, catalog):
    wrong, seen = [], set()
    known = {w['key'] for w in catalog['items']}
    for key in ('title', 'summary'):
        if not said(picks, key):
            wrong.append('%s: missing text' % key)
    top = picks.get('top') if isinstance(picks.get('top'), list) else []
    if not 1 <= len(top) <= MOST:
        wrong.append('top: 1 to %d entries' % MOST)
    needed = FIELDS if language(picks) == 'zh' else FIELDS + ('name',)          # the service names niches in Chinese
    for i, p in enumerate(top, 1):
        wrong += ['top %d: "%s" is missing' % (i, k) for k in needed if not said(p, k)]
        if p.get('id') not in known:
            wrong.append('top %d: id %s is not in catalog.json, copy it from waves-*.txt' % (i, p.get('id')))
        elif p['id'] not in facts['waves']:
            wrong.append('top %d: id %s is not in facts.json, run waves.py --deep with it' % (i, p['id']))
        if p.get('id') in seen:
            wrong.append('id %s appears twice in top' % p.get('id'))
        seen.add(p.get('id'))
    for i, r in enumerate(picks.get('rest') or [], 1):
        key = r.get('id') if isinstance(r, dict) else r
        if key not in known:
            wrong.append('rest %d: id %s is not in catalog.json, copy it from waves-*.txt' % (i, key))
    if wrong:
        die('picks.json needs fixing:\n- ' + '\n- '.join(wrong))


def language(picks):
    return 'zh' if str(picks.get('lang', 'zh')).startswith('zh') else 'en'


def build(picks, facts, catalog):
    """The whole page as text."""
    lang = language(picks)
    w, zh = WORDS[lang], lang == 'zh'
    low, since = '%d+' % catalog['min_score'], catalog['recent_since']
    data = {'waves': {}, 'words': SCRIPT_WORDS[lang], 'page': base.APP_PAGE}

    def title(entry, a):
        return said(entry, 'name') or (a['name'] if zh else base.short(a['leader']))

    def native(text):
        """A text of the service, where it is in the language of the page."""
        return text if zh or not CJK.search(text) else ''

    def face(a):
        url, letter = base.safe(base.thumb(a.get('icon') or (facts['waves'].get(a['key']) or {}).get('icon'))), a['leader'].strip()[:1].upper()
        return '<span class="ico%s" data-t="%s">%s</span>' % ('' if url else ' bad', e(letter), '<img src="%s" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer">' % url if url else '')

    def copier(key, name):
        """The button that copies the request to research this niche."""
        return '<button type="button" class="btn line copy" data-wave="%s" aria-label="%s: %s"><span class="a">%s%s</span><span class="b" aria-hidden="true">%s%s</span></button>' % (
            e(key), e(w['copy']), e(name), icon('copy'), e(w['copy']), icon('check'), e(w['done']))

    def acts(key, name):
        return '<div class="acts"><a class="btn line page" href="%s" target="_blank" rel="noopener" aria-label="%s: %s">%s%s</a>%s</div>' % (e(WAVE_PAGE + key), e(w['page']), e(name), e(w['page']), icon('out'), copier(key, name))

    def badge(a):
        return '<span class="tag %s" title="%s">%s</span>' % ('pt' if a['score'] >= HIGH else 't50' if a['score'] >= GOOD else 't40', e(w['points_tip']), e(w['points'] % a['score']))

    def best(a):
        return kit.money(a['top']) if a['top'] else '≤' + kit.money(a['top_cap']) if a['top_cap'] else ''

    # ---- the players
    def sum_of(p):
        """(what it earns now, how sure that is)."""
        if p['revenue']:
            return kit.money(p['revenue']), 'on' if p['revenue'] >= kit.EARNS else 'low'
        return ('≤' + kit.money(p['cap']), 'cap') if p['cap'] else (w['no_money'], 'low')

    def link_of(p):
        return p['key'] if re.fullmatch(r'(ios|play)_[\w.]+', p['key']) else ''               # the few found on the web have no page

    def part(p, strongest, newest=None):
        """What an app is to its niche, in a word, and whether that is a good sign for followers."""
        if p['role'] == 'leader':
            return w['leader'], False
        if p is strongest:
            return w['strongest'], True
        if p is newest:
            return w['newest'], True
        if p['since'] >= since:
            return w['new'], False
        return (w['co'], False) if p['role'] == 'co' else ('', False)

    def players(a, room, newest=False):
        """The players that tell the story, in the order they entered."""
        earn = [p for p in a['players'] if p['role'] != 'leader' and (p['revenue'] or 0) >= kit.EARNS]
        strongest = max(earn, key=lambda p: p['revenue'], default=None)
        last = max((p for p in earn if p['since']), key=lambda p: p['since'], default=None) if newest else None
        out = []
        for p in kit.core_players(a['players'], room, since):
            figure, css = sum_of(p)
            word, good = part(p, strongest, last)
            word = '<em%s>%s</em>' % (' class="go"' if good else '', e(word)) if word else ''
            name, link = e(base.short(p['name']) or p['name']), link_of(p)
            name = '<a class="n" href="%s" target="_blank" rel="noopener" title="%s"><bdi>%s</bdi></a>' % (e(base.APP_PAGE + link), e(p['name']), name) if link else '<span class="n"><bdi>%s</bdi></span>' % name
            month = e(p['since'] or w['no_month'])
            out.append('<li class="%s"><span class="m">%s</span>%s<b class="sum">%s</b>%s</li>' % (css, month, name, e(figure), word) if newest else
                       '<li class="%s"><span class="m">%s%s</span>%s<b class="sum">%s</b></li>' % (css, month, word, name, e(figure)))
        return '<ol>%s</ol>' % ''.join(out)

    def every(a):
        return '<button type="button" class="every" data-every="%s" aria-haspopup="dialog">%s%s</button>' % (e(a['key']), e(w['everyone'] % a['all']), icon('next'))

    def keep(a, name):
        """What the page's script needs of a niche: its name, and everyone in it."""
        roles = {'leader': w['leader'], 'co': w['co']}
        data['waves'][a['key']] = {'name': name, 'all': a['all'], 'more': a['omitted'], 'low': kit.everyone_earning_is_listed(a), 'players': [
            [link_of(p), p['name'], p['since'] or w['no_month'], sum_of(p)[0], sum_of(p)[1], ' · '.join(x for x in (roles.get(p['role']), w['gone'] if p['removed'] else '') if x),
             re.sub(r'\w+', lambda m: PLATFORMS[lang].get(m.group(), m.group()), p['platform'])] for p in a['players']]}

    # ---- the cards
    def top_card(n, p, a):
        name = title(p, a)
        keep(a, name)

        def cell(value, text, more='', good=True, words=False):
            return '<div><b%s>%s</b><span>%s%s</span></div>' % (' class="w"' if words else '', value, e(text), (' <em>%s</em>' if good else '<br>%s') % e(more) if more else '')
        strip = [cell('%d / %d' % (a['earning'], a['all']), w['earn'], w['capped'] % a['capped'] if a['capped'] else '', good=False),
                 cell('+%d' % a['recent'] if a['recent'] else '0', w['entered'], w['lately'] % a['recent_earning'] if a['recent_earning'] else w['none_lately'] if a['recent'] else '', good=bool(a['recent_earning'])),
                 cell(e(best(a) or w['no_money']), w['best'] if a['top'] or not a['top_cap'] else w['best_cap'], words=not best(a)), cell(e(w['months'] % a['months']), w['since'] % a['since'])]
        columns = ((w['what'], said(p, 'what'), ''), (w['worth'], said(p, 'worth'), ''), (w['why'], said(p, 'why'), ' class="me"'))
        return ('<article class="app" id="wave-%s" data-id="%s"><div class="app-h">%s<div class="app-t"><div class="nm"><i>%02d</i><h3><a href="%s" target="_blank" rel="noopener"><bdi>%s</bdi></a></h3>%s%s</div><p><b>%s</b></p></div>%s</div>'
                '<div class="app-b"><div class="st">%s</div><div class="tl"><div class="tl-h"><h4>%s</h4><span>%s</span>%s</div>%s</div><div class="tx">%s</div></div></article>') % (
            e(a['key']), e(a['key']), face(a), n, e(WAVE_PAGE + a['key']), e(name), direction(a), badge(a), e(p['hook']), acts(a['key'], name),
            ''.join(strip), e(w['story']), e(w['key']), every(a), players(a, TOP_PLAYERS), ''.join('<div%s><h4>%s</h4><p>%s</p></div>' % (css, e(h), e(t)) for h, t, css in columns))

    def direction(a):
        return '<span class="tag os">%s</span>' % e(a['direction']) if native(a['direction']) else ''

    def mini(n, r, a):
        """A card of the full list: as one read closely, with fewer players and without the reasons for this reader."""
        name, note = title(r, a), said(r, 'note')
        keep(a, name)
        figures = ['<b>%s</b>' % e(w['m_earn'] % (a['earning'], a['all'])), e(w['capped'] % a['capped']) if a['capped'] else '',
                   e(w['m_entered'] % a['recent']) + (zh and '，' or ', ') * bool(a['recent_earning']) + ('<em>%s</em>' % e(w['m_lately'] % a['recent_earning']) if a['recent_earning'] else ''),
                   e(w['m_best'] % best(a)) if best(a) else '', e(w['m_since'] % (a['since'], w['months'] % a['months']))]
        columns = ((w['what'], said(r, 'what') or base.sentences(native(a['what']) or native(a['twist'])), ''), (w['worth'], a['review'] if zh else a['review_en'] or native(a['review']), ' title="%s"' % e(w['review'])))
        return ('<article class="app mini-app" id="wave-%s" data-id="%s" data-sc="%d" data-dir="%s"%s><div class="app-h">%s<div class="app-t"><div class="nm"><i>#%d</i><h3><a href="%s" target="_blank" rel="noopener"><bdi>%s</bdi></a></h3>%s%s</div>%s</div>%s</div>'
                '<div class="ms">%s</div><div class="tr">%s%s</div><div class="tx">%s</div></article>') % (
            e(a['key']), e(a['key']), a['score'], e(native(a['direction'])), ' data-hot' if a['recent_earning'] else '', face(a), n, e(WAVE_PAGE + a['key']), e(name), direction(a), badge(a),
            '<p data-q>%s</p>' % e(note) if note else '', acts(a['key'], name), ''.join('<span>%s</span>' % x for x in figures if x), players(a, MINI_PLAYERS, True), every(a),
            ''.join('<div%s><h4>%s</h4><p data-q>%s</p></div>' % (tip, e(h), e(t)) for h, t, tip in columns if t))

    def line(entry, a, text):
        return ('<tr><td><button type="button" class="who" data-jump="wave-%s">%s<span><b><bdi>%s</bdi></b><small>%s</small></span></button></td><td><b>%d</b></td><td>%d / %d</td><td class="x">%s</td><td>%s</td><td class="x">%s</td><td>%s</td></tr>' % (
            e(a['key']), face(a), e(title(entry, a)), e(text), a['score'], a['earning'], a['all'], '%d / %d' % (a['recent_earning'], a['recent']) if a['recent'] else '0',
            '<b>%s</b>' % e(best(a)) if a['top'] else '<small>%s</small>' % e(best(a) or '–'), e(a['since']), copier(a['key'], title(entry, a))))

    def bar(rest):
        """Search and filters over the full list."""
        tiers = ''.join('<button type="button" data-fsc="%d" aria-pressed="false">%s</button>' % (t, e(v)) for t, v in [(0, w['any_score'])] + [(t, w[k]) for t, k in ((HIGH, 'high'), (GOOD, 'good')) if t > catalog['min_score']])
        counts = collections.Counter(a['direction'] for _, a in rest)
        options = [(d, d or w['other'], n) for d, n in sorted(counts.items(), key=lambda c: (not c[0], -c[1], c[0]))] if any(native(d) for d in counts if d) else []
        select = '<label class="pickd"><select aria-label="%s"><option value="*">%s</option>%s</select>%s</label>' % (
            e(w['any_dir']), e(w['any_dir']), ''.join('<option value="%s">%s (%d)</option>' % (e(d), e(v), n) for d, v, n in options), icon('next')) if options else ''
        return ('<div class="flt"><label class="find">%s<input type="search" autocomplete="off" placeholder="%s" aria-label="%s"></label><div class="seg" role="group" aria-label="%s">%s</div>'
                '<button type="button" class="hbtn hot" data-hot aria-pressed="false">%s</button>%s<span class="cnt" aria-live="polite"></span></div>') % (icon('search'), e(w['search']), e(w['search']), e(w['score']), tiers, e(w['hot']), select)

    def section(key, tag, heading, why, body, css=''):
        return '<section class="set%s" id="%s"><div class="set-h"><span class="no">%s</span><div class="set-t"><h2>%s</h2><p>%s</p></div></div>%s</section>' % (css, key, e(tag), e(heading), e(why), body)

    waves = {a['key']: a for a in catalog['items']}
    top, (rest, _) = [(p, waves[p['id']]) for p in picks['top']], arrange(picks, catalog)
    tag, tail, rest_t = 'Top %d' % len(top), base.single(w['n'] % len(rest)), w['rest_t'] % low
    sets = [section('top', tag, w['top_t'], w['top_p'], '<div class="apps">%s</div>' % ''.join(top_card(i, p, a) for i, (p, a) in enumerate(top, 1)))]
    rows = ['<tr><th colspan="7"><b>%s</b>%s</th></tr>' % (e(tag), e(w['top_t']))] + [line(p, a, said(p, 'hook')) for p, a in top]
    jumps = ['<a href="#top" data-jump="top"><b>%s</b>%s</a>' % (e(tag), e(w['top_t']))]
    facts_line = [w['all_n'] % (len(waves), low), w['read_n'] % len(top)] + ([w['rest_n'] % len(rest)] if rest else []) + [w['asof'] % catalog['asof']]
    if rest:
        sets.append(section('rest', tail, rest_t, w['rest_p'], bar(rest) + '<div class="apps">%s</div><div class="none-left"><span>%s</span><button type="button" class="btn line" data-all>%s</button></div>' % (
            ''.join(mini(i, r, a) for i, (r, a) in enumerate(rest, len(top) + 1)), e(w['none_left']), e(w['reset'])), ' rest'))
        rows += ['<tr><th colspan="7"><b>%s</b>%s</th></tr>' % (e(tail), e(rest_t))] + [line(r, a, said(r, 'note') or native(a['what'])) for r, a in rest]
        jumps.append('<a href="#rest" data-jump="rest"><b>%s</b>%s</a>' % (e(tail), e(rest_t)))
    you = [x for x in picks.get('you') or [] if str(x).strip()]
    close = '<button type="button" class="ib" data-close aria-label="%s">%s</button>' % (e(w['close']), icon('x'))
    used = {k: v for k, v in base.ICONS.items() if k not in ('grid', 'prev')}
    return ''.join([
        '<!doctype html>\n<html lang="%s"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>%s · Stringers %s</title>' % (w['lang'], e(picks['title']), e(w['board'])),
        '<meta name="robots" content="noindex,nofollow"><meta name="color-scheme" content="light"><meta name="theme-color" content="#faf9f5"><link rel="icon" href="data:image/svg+xml,%s">' % e(
            base.LOGO.replace('<svg class="logo"', '<svg xmlns="http://www.w3.org/2000/svg"').replace('#', '%23').replace('"', "'")),
        '<style>%s</style><script>%s</script></head><body>' % (CSS, base.GUARD),
        '<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>%s</defs></svg>' % ''.join('<symbol id="i-%s" viewBox="0 0 16 16">%s</symbol>' % i for i in used.items()),
        '<div class="top"><div><a class="brand" href="%s" target="_blank" rel="noopener">%s<b>Stringers</b><em>·</em><span>%s</span></a><div class="act">' % (w['home'], base.LOGO, e(w['board'])),
        '<button type="button" class="hbtn" id="overview" aria-haspopup="dialog" aria-label="%s" title="%s">%s<span>%s</span></button></div></div></div>' % (e(w['overview']), e(w['overview']), icon('list'), e(w['overview'])),
        '<main class="wrap"><header class="hd"><div class="hd-t"><h1>%s</h1><p>%s</p></div></header>' % (e(picks['title']), ''.join('<span>%s</span>' % e(base.single(x)) for x in facts_line)),
        '<section class="cp%s">%s<div><h2>%s</h2><p>%s</p><div class="jump">%s</div></div></section>' % (
            '' if you else ' one', '<div><h2>%s</h2><ul>%s</ul></div>' % (e(w['you']), ''.join('<li>%s</li>' % e(x) for x in you)) if you else '', e(w['first']), e(picks['summary']), ''.join(jumps)),
        '<div class="sets" id="sets">%s</div>' % ''.join(sets),
        '<footer class="ft"><p>%s</p><p>%s</p></footer></main>' % (e(w['foot'] % catalog['asof']), e(w['rights'])),
        '<dialog class="pv" id="table" aria-label="%s"><div class="pv-h"><h2>%s</h2>%s</div><div class="pv-b"><table><thead><tr><th>%s</th><th>%s</th><th>%s</th><th class="x">%s</th><th>%s</th><th class="x">%s</th><th></th></tr></thead><tbody>%s</tbody></table></div></dialog>' % (
            (e(w['overview']), e(w['overview']), close) + tuple(e(w[k]) for k in ('niche', 'score', 'earning', 'recent', 'top', 'age')) + (''.join(rows),)),
        '<dialog class="pv" id="every" aria-labelledby="every-t"><div class="pv-h"><div><h2 id="every-t"></h2><p id="every-n"></p></div>%s</div><div class="pv-b"><table><thead><tr><th>%s</th><th>%s</th><th class="x">%s</th><th>%s</th></tr></thead><tbody id="every-b"></tbody></table><p id="every-more"></p></div></dialog>' % (
            (close,) + tuple(e(w[k]) for k in ('month', 'app', 'platform', 'money'))),
        '<div class="toast" id="toast" role="status" aria-live="polite"><i>%s</i><span id="toast-t"></span></div>' % icon('check'),
        '<script type="application/json" id="board-data">%s</script><script>%s</script></body></html>\n' % (json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c'), JS),
    ])


def main():
    if len(sys.argv) != 2 or sys.argv[1].startswith('-'):
        die('usage: waves-report.py DIR')
    folder = os.path.abspath(sys.argv[1])
    catalog = kit.load_catalog(folder)
    picks, facts = base.load(folder, 'picks.json'), base.load(folder, 'facts.json')
    check(picks, facts, catalog)
    target = os.path.join(folder, 'report.html')
    with open(target, 'w', encoding='utf-8') as f:
        f.write(build(picks, facts, catalog))
    rest, forgotten = arrange(picks, catalog)
    print('%d niches, %d recommended and %d below them: %s' % (len(catalog['items']), len(picks['top']), len(rest), target))
    if forgotten:
        print('%d of them were not in picks.json and are at the end, by score' % forgotten)
    print('open it in a browser: ' + ('open' if sys.platform == 'darwin' else 'start ""' if os.name == 'nt' else 'xdg-open') + ' "%s"' % target)


if __name__ == '__main__':
    main()
