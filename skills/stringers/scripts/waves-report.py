#!/usr/bin/env python3
"""Turn the picks of /waves into the niche board: one interactive page, report.html.

    python3 waves-report.py DIR        # reads DIR/picks.json (written by the agent) and DIR/data/raw.json (by waves.py --all --out DIR/data)

The page is a single file: styles, script and logo are inside it, only icons come from Apple's and Google's servers, and an
icon that is missing is a letter. Names, figures and analyses come from raw.json, word for word; picks.json holds the
judgement: "top", the niches recommended, each with a "hook" and a "why" for this person, and "rest", the keys of all the
others in order. A niche that is in neither is added at the end by score, so none is ever missing. All of them are on the
page from the start: nothing to unfold, and the browser's own search finds everything.
Standard library only; writes nothing but DIR/report.html.
"""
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


base = sibling('early-birds-report.py')          # icons, logo and the small helpers of the early bird board
kit = sibling('waves.py')                        # what a niche is, who is shown for it, and what counts as earning
e, icon = base.e, base.icon

WAVE_PAGE = 'https://stringers.io/appdb/#wave/'
FIELDS = ('id', 'hook', 'why')
HIGH, GOOD = 60, 50      # the tiers of the site: 60+ high, 50-59 selected, 40-49 worth a look
CJK = re.compile(r'[\u3400-\u9fff]')
FIRST = {'zh': re.compile(r'.+?[。？！?!][”」』）)]*(?![，、,；：”」』）)])'), 'en': re.compile(r'.+?(?<!\b[A-Z])(?<!\bvs)[.?!]["”’)]*(?=\s+["“$A-Z\d]|$)')}      # a first sentence
WORDS = {
    'zh': dict(
        lang='zh-CN', home='https://stringers.io/', board='跟进赚钱赛道', asof='数据截至 %s', overview='一眼总览表', you='你的情况', first='建议先看', close='关闭',
        copy='复制给 Agent', copy_short='复制', done='已复制', page='Stringers 详情', page_short='详情', points='%s 分', points_tip='值得跟进分，满分 100',
        read='赛道深度速读', why='为什么推荐给你', earn='确认赚钱 <b>%d/%d</b> 家', entered='近 3 月新进 %d', lately='（<em>%d 家赚</em>）', best='最高 <b>%s</b>', months='%d 个月', faces='代表赚钱玩家', face_tip='%s，估算月入 %s，%s 上架',
        niche='赛道', score='分数', earning='赚钱/总数', top='最高月入',
        top_t='为你精选的重点推荐', top_p='先看赛道本身好不好、后来的人赚没赚到，再看和你合不合。按顺序看就行。', rest_t='其余全部 %s 赛道', rest_p='先看分数和进场时间线，再看和你合不合。每条都有完整速读，一条不藏。', n='%d 条',
        all_n='共收录 %d 条 %s 赛道', read_n='精选推荐 %d 条', rest_n='其余 %d 条全在下方',
        search='搜赛道、评估、短文、玩家', search_table='搜赛道、领头 App', tiers='分档', any_score='全部', high='60+ 高分', good='50–59 精选', low='40–49 可看', none_left='没有符合筛选的赛道。', reset='清除筛选',
        foot='数据截至 %s。收入全部是第三方估算，只看数量级。「确认赚钱」指估算月入 $1K 以上；「≤」是没上畅销榜的 App 的收入上限，不算赚钱。「近 3 月」含当月。短文里的数字以写稿当天为准，可能和指标行略有出入。分数是值得跟进程度，满分 100。',
        rights='图标来自 App Store 和 Google Play，版权归各自开发者。'),
    'en': dict(
        lang='en', home='https://stringers.io/en/', board='Proven Niche Board', asof='Data as of %s', overview='At a glance', you='Your situation', first='Where to start', close='Close',
        copy='Copy for Agent', copy_short='Copy', done='Copied', page='Stringers', page_short='Open', points='%s/100', points_tip='Worth-following score out of 100',
        read='The niche in short', why='Why for you', earn='<b>%d of %d</b> confirmed earning', entered='%d new in 3 months', lately=' (<em>%d earning</em>)', best='best <b>%s</b>', months='%d months', faces='Players that earn', face_tip='%s, an estimated %s a month, launched %s',
        niche='Niche', score='Score', earning='Earning / all', top='Best a month',
        top_t='Picked for you', top_p='First whether the niche is good and latecomers earn, then whether it suits you. Start at the top.', rest_t='Every other %s niche', rest_p='Ordered by score and timeline first, by the fit with you second. Each has its full analysis, and none is left out.', n='%d niches',
        all_n='%d niches scored %s', read_n='%d picked for you', rest_n='the other %d all below',
        search='Search niches, analyses, players', search_table='Search niches, leading apps', tiers='Score', any_score='All', high='60+ high', good='50–59 selected', low='40–49 worth a look', none_left='No niche matches.', reset='Clear filters',
        foot='Data as of %s. All revenue is a third-party estimate: read the order of magnitude only. “Confirmed earning” means an estimate of $1K a month or more; “≤” is the ceiling for an app that is not on the grossing charts and does not count as earning. “3 months” includes this one. Figures in an analysis are those of the day it was written and can differ a little from the line above it. The score is how much a niche is worth following, out of 100.',
        rights='Icons come from the App Store and Google Play and belong to their developers.'),
}
# what the script in the page says, and the request it writes
SCRIPT_WORDS = {
    'zh': dict(
        copied='已复制，直接粘贴给你的 Agent', failed='没能自动复制，请手动复制这段话', shown='共 %n 条',
        wave='我从跟进赚钱赛道看板看到「%s」(%k)，帮我深入研究一下这条赛道（领头和赚钱跟进者怎么起量、怎么收钱、还有什么切口和风险，结合我的情况看值不值得跟）。'),
    'en': dict(
        copied='Copied — paste it to your agent', failed='Could not copy. Please copy this by hand', shown='%n shown',
        wave='I spotted “%s” (%k) on the proven niche board. Please research this niche deeply — how the leader and the followers that earn grew, how they charge, which openings and risks are left, and whether it is worth following for me.'),
}
CSS = """
:root{color-scheme:light;--bg:#faf9f5;--card:#ffffff;--chip:#f1f0ec;--stage:#f3f1ea;--ink:#121211;--ink2:#4a4945;--ink3:#84827b;--line:#e5e2d9;--line-hi:#bfbaad;--body:#353430;
--pri:#121211;--pri-hi:#33322e;--pri-ink:#ffffff;--up:#0d7a53;--up-bg:rgba(13,122,83,.09);--glass-line:rgba(18,18,17,.09);--fill:rgba(18,18,17,.045);--fill-2:rgba(18,18,17,.085);--field:rgba(255,255,255,.86);
--sh:0 1px 2px rgba(18,18,17,.04),0 10px 26px -18px rgba(18,18,17,.22);
--sans:-apple-system,BlinkMacSystemFont,"SF Pro Display","SF Pro Text","Inter","Segoe UI","PingFang SC","Hiragino Sans GB","Noto Sans CJK SC","Source Han Sans SC",sans-serif;
--mono:ui-monospace,"SF Mono",SFMono-Regular,Menlo,Consolas,monospace;--ease:cubic-bezier(.2,.7,.2,1);--top:56px}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:var(--bg);color:var(--ink);font-family:var(--sans);-webkit-font-smoothing:antialiased;overflow-x:clip;-webkit-text-size-adjust:100%}
html{scroll-behavior:smooth;scroll-padding-top:var(--top)}html.lock{overflow:hidden}
a{color:inherit;text-decoration:none}button,input{font:inherit;color:inherit}
button{cursor:pointer;border:0;background:none;-webkit-tap-highlight-color:transparent}
svg{width:14px;height:14px;flex:none;display:block;fill:none;stroke:currentColor;stroke-linecap:round;stroke-linejoin:round}
[hidden]{display:none!important}:focus-visible{outline:2px solid var(--up);outline-offset:2px}
.seg{flex:none;display:inline-flex;padding:3px;border-radius:999px;background:var(--fill-2)}
.seg button{height:32px;padding:0 13px;border-radius:999px;font-size:13px;font-weight:500;color:var(--ink2);white-space:nowrap;transition:background .15s}
.seg button[aria-pressed="true"]{background:var(--card);color:var(--ink);font-weight:600;box-shadow:0 1px 4px rgba(18,18,17,.14)}
dialog{border:0;color:inherit;max-width:none;max-height:none}
.ib{flex:none;display:grid;place-items:center;width:36px;height:36px;border-radius:50%;background:var(--fill);color:var(--ink)}.ib:hover{background:var(--fill-2)}.ib svg{width:15px;height:15px}
.pv{margin:auto;width:min(980px,calc(100vw - 32px));max-height:min(860px,calc(100dvh - 32px));border-radius:26px;background:var(--card);box-shadow:0 0 0 1px var(--glass-line),0 40px 90px -30px rgba(18,18,17,.42),0 4px 14px -4px rgba(18,18,17,.08);overflow:hidden}
.pv[open]{display:flex;flex-direction:column;animation:pvi .32s var(--ease)}.pv::backdrop{background:rgba(238,235,226,.62);-webkit-backdrop-filter:blur(16px) saturate(130%);backdrop-filter:blur(16px) saturate(130%)}
@keyframes pvi{from{opacity:0;transform:translateY(14px) scale(.985)}}
.pv-h{flex:none;display:flex;align-items:center;justify-content:space-between;padding:10px 10px 10px 20px;border-bottom:1px solid var(--line)}.pv-h h2{font-size:17px;font-weight:700;letter-spacing:-.01em}
.pv-b{overflow:auto;overscroll-behavior:contain;padding:0 20px 16px}
table{width:100%;border-collapse:collapse;font-size:13px;font-variant-numeric:tabular-nums}
thead th{position:sticky;top:0;z-index:1;background:var(--card);padding:9px 0 8px;font-size:12px;font-weight:500;color:var(--ink3);text-align:right;white-space:nowrap}thead th:first-child{text-align:left}
tbody th{padding:16px 0 7px;font-size:13.5px;font-weight:700;text-align:left;border-bottom:1px solid var(--line)}tbody th b{margin-right:8px;font:700 12px/1 var(--mono);color:var(--ink3)}
td{padding:7px 0 7px 16px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap;color:var(--ink2)}td:first-child{padding-left:0;width:99%;max-width:0;text-align:left;white-space:normal}
td b{font-weight:700;color:var(--ink)}td small{font-size:12px;color:var(--ink3)}
.who{display:flex;align-items:center;gap:11px;width:100%;min-width:0;text-align:left}.who .ico{width:34px;height:34px}.who .ico.bad::after{font-size:14px}
.who>span:last-child{min-width:0}.who b,.who small{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.who:hover b{text-decoration:underline;text-underline-offset:3px}
td .btn{height:30px;padding:0 12px;font-size:12.5px}
.toast{position:fixed;left:0;right:0;top:calc((var(--top) - 43px)/2);margin:0 auto;z-index:200;display:flex;align-items:center;gap:10px;width:max-content;max-width:calc(100vw - 32px);min-height:42px;padding:9px 16px 9px 10px;border-radius:999px;background:var(--pri);color:var(--pri-ink);font-size:13px;font-weight:600;line-height:1.45;box-shadow:0 12px 28px -12px rgba(18,18,17,.45);transform:translateY(-10px) scale(.96);opacity:0;pointer-events:none;transition:transform .3s var(--ease),opacity .2s}
.toast.on{transform:none;opacity:1}.toast i{flex:none;display:grid;place-items:center;width:24px;height:24px;border-radius:50%;background:#fff;color:#121211}.toast svg{width:12px;height:12px}
#table{width:min(1040px,calc(100vw - 32px))}#table .flt{position:static;flex:none;border-top:0}.two{display:inline-flex;gap:6px}.sm svg{width:10px;height:10px;color:var(--ink3)}td .tag{display:inline-block}
:root{--w:1160px;--pad:28px;--panel:#f7f5ef;--mint:#f0f6f1;--mint-line:rgba(13,122,83,.16)}
body{text-autospace:normal}
.top>div,.wrap{max-width:calc(var(--w) + 64px);margin:0 auto;padding-left:32px;padding-right:32px}
.top{position:sticky;top:0;z-index:80;background:rgba(250,249,245,.96);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);border-bottom:1px solid var(--line)}
.top>div{height:calc(var(--top) - 1px);display:flex;align-items:center;justify-content:space-between;gap:16px}
.brand{min-width:0;overflow:hidden;display:flex;align-items:center;gap:8px;font-size:13px;font-weight:600;white-space:nowrap}
.logo{width:26px;height:26px;stroke:none}.brand em{font-style:normal;color:var(--ink3);font-weight:400}.brand span{font-weight:500;color:var(--ink2)}.brand:hover span{color:var(--ink)}
.act{flex:none;display:flex;align-items:center;gap:8px}
.hbtn{display:inline-flex;align-items:center;justify-content:center;gap:7px;height:36px;padding:0 14px 0 12px;border-radius:999px;background:var(--field);box-shadow:inset 0 0 0 1px var(--line);font-size:13px;font-weight:600;white-space:nowrap;transition:box-shadow .18s,background .18s}
.hbtn:hover{box-shadow:inset 0 0 0 1px var(--line-hi)}
.wrap{padding-top:36px;padding-bottom:56px}
.hd h1{font-size:32px;line-height:1.3;font-weight:750;letter-spacing:-.02em;text-wrap:balance}
.hd p{display:flex;flex-wrap:wrap;margin-top:6px;font-size:13.5px;line-height:1.6;color:var(--ink3);font-variant-numeric:tabular-nums}
.hd p span{white-space:nowrap}.hd p span:not(:last-child)::after{content:"·";margin:0 8px}
.cp{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.3fr);gap:16px;margin-top:24px}
.cp>div{padding:22px 26px 24px;border-radius:18px;background:var(--card);border:1px solid var(--line);box-shadow:var(--sh)}
.cp h2{margin-bottom:10px;font-size:16px;line-height:1.5;font-weight:700}
.cp li,.cp p{font-size:14px;line-height:1.75;color:var(--body);text-wrap:pretty}
.cp ul{list-style:none}.cp li{position:relative;padding-left:16px}.cp li{text-wrap:balance}.cp li+li{margin-top:9px}.cp li::before{content:"";position:absolute;left:1px;top:10px;width:5px;height:5px;border-radius:50%;background:var(--line-hi)}
.jump{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}
.jump a{display:inline-flex;align-items:center;gap:7px;min-height:32px;padding:4px 13px;border-radius:999px;background:var(--panel);box-shadow:inset 0 0 0 1px var(--line);font-size:12.5px;font-weight:600}
.jump a:hover{box-shadow:inset 0 0 0 1px var(--line-hi)}.jump b{font-weight:700;color:var(--ink3);white-space:nowrap}
.set{margin-top:52px;scroll-margin-top:24px}
.set-h h2{display:flex;align-items:center;gap:10px;font-size:22px;line-height:1.4;font-weight:720;letter-spacing:-.015em}
.set-h p{margin-top:4px;font-size:14px;line-height:1.65;color:var(--ink2);text-wrap:pretty}
.no{padding:0 9px;border-radius:7px;background:rgba(18,18,17,.06);font-size:12.5px;line-height:24px;font-weight:650;letter-spacing:0;color:var(--ink2);white-space:nowrap}
.apps{display:flex;flex-direction:column;gap:20px;margin-top:20px}
.app{min-width:0;padding:var(--pad);border-radius:18px;background:var(--card);border:1px solid var(--line);box-shadow:var(--sh);scroll-margin-top:20px}
.app.mini-app{scroll-margin-top:84px}.app.hide,tr.hide{display:none}
.app-h{display:flex;align-items:center;gap:16px}
.ico{position:relative;flex:none;display:block;width:56px;height:56px;border-radius:22.5%;overflow:hidden;background:var(--chip);box-shadow:0 0 0 1px var(--line)}
.ico img{display:block;width:100%;height:100%;object-fit:cover}
.bad img{visibility:hidden}.bad::after{content:attr(data-t);position:absolute;inset:0;display:grid;place-items:center;font-size:20px;font-weight:700;color:var(--ink3)}
.app-t{flex:1;min-width:0}
.nm{display:flex;align-items:center;flex-wrap:wrap;gap:4px 9px}.nm i{font:600 12.5px/1 var(--mono);color:var(--ink3)}
.nm h3{font-size:18px;line-height:1.45;font-weight:700;letter-spacing:-.01em;overflow-wrap:anywhere}.nm h3 a:hover{text-decoration:underline;text-underline-offset:3px}
.app-t p{margin-top:3px;font-size:14px;line-height:1.6;color:var(--ink2);text-wrap:balance}
#top .app-t p{color:var(--ink);font-weight:600}
.tag{padding:0 8px;border-radius:6px;background:var(--chip);font-size:12px;line-height:22px;font-weight:600;color:var(--ink2);white-space:nowrap;font-variant-numeric:tabular-nums}
.tag.os{background:none;box-shadow:inset 0 0 0 1px var(--line);font-weight:500;color:var(--ink3)}
.tag.pt{background:var(--up-bg);color:var(--up);font-weight:700}.tag.t50{background:rgba(160,104,8,.1);color:#8a5a06;font-weight:700}.tag.t40{background:rgba(71,96,122,.1);color:#47607a;font-weight:700}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;height:36px;padding:0 15px;border-radius:999px;font-size:13px;font-weight:600;white-space:nowrap;transition:background .18s,color .18s,box-shadow .18s,transform .18s}
.btn:active{transform:scale(.97)}
.btn.line{flex:none;background:var(--card);color:var(--ink);box-shadow:inset 0 0 0 1px var(--line)}.btn.line:hover{box-shadow:inset 0 0 0 1px var(--line-hi)}
.btn.copy{display:inline-grid}.copy>span{grid-area:1/1;display:inline-flex;align-items:center;justify-content:center;gap:6px}.copy .b,.copy.done .a{visibility:hidden}.copy.done .b{visibility:visible}
.acts{flex:none;display:flex;gap:8px;align-self:flex-start;margin-top:2px}.acts .page svg{width:11px;height:11px;color:var(--ink3)}
.acts .btn.copy{background:var(--pri);color:var(--pri-ink);box-shadow:none}.acts .btn.copy:hover{background:var(--pri-hi)}
.btn.copy.done,.acts .btn.copy.done,.btn.copy.done:hover{background:var(--up);color:#fff;box-shadow:none}
.ms{display:flex;flex-wrap:wrap;gap:0 24px;overflow:hidden;font-size:13px;line-height:1.7;color:var(--ink2);font-variant-numeric:tabular-nums}
.ms>span{position:relative;white-space:nowrap}.ms>span::before{content:"·";position:absolute;left:-24px;width:24px;text-align:center;color:var(--ink3)}
.ms b{font-weight:700;color:var(--ink)}.ms em,dd em{font-style:normal;font-weight:600;color:var(--up)}
.pills{display:flex;gap:8px;min-width:0}
.pill{flex:0 1 auto;min-width:0;display:flex;align-items:center;gap:7px;height:34px;padding:0 13px 0 6px;border-radius:999px;background:var(--bg);box-shadow:inset 0 0 0 1px var(--line);font-size:12.5px;white-space:nowrap;font-variant-numeric:tabular-nums}.pill:hover{box-shadow:inset 0 0 0 1px var(--line-hi)}
.pill .ico{width:22px;height:22px}.pill .ico.bad::after{font-size:11px}
.pill b{min-width:24px;overflow:hidden;text-overflow:ellipsis;font-weight:600}.pill span:not(.ico){flex:none;font-weight:700;color:var(--up)}.pill small{flex:none;font-size:12px;color:var(--ink3)}
.rd h4,.me h4{font-size:13px;line-height:1.6;font-weight:650;color:var(--ink3)}.me h4{color:var(--up);font-size:14px;font-weight:700}.rd h4{margin-bottom:10px}
.br p{font-size:15px;line-height:1.85;color:var(--body);text-align:justify;text-wrap:pretty;overflow-wrap:break-word;hanging-punctuation:allow-end}
.br p+p{margin-top:14px}.br .ld{font-weight:600;color:var(--ink)}.br .ti b{font-size:1.07em;font-weight:700;color:var(--ink)}.br .ti+p .ld{font-weight:inherit;color:inherit}
.me{border-radius:14px;background:var(--mint)}
.flt{display:flex;flex-wrap:wrap;align-items:center;gap:10px}
.rest>.flt{position:sticky;top:calc(var(--top) - 1px);z-index:5;margin:12px -3px -8px;padding:17px 17px 17px 11px;background:var(--bg)}
.rest>.flt::before{content:"";position:absolute;z-index:-1;inset:8px 3px;border-radius:999px;background:var(--card);border:1px solid var(--line);box-shadow:var(--sh)}
.rest>.flt::after{content:"";position:absolute;left:0;right:0;top:100%;height:12px;background:linear-gradient(var(--bg),rgba(250,249,245,0));pointer-events:none}
.find{flex:1 1 200px;display:flex;align-items:center;gap:8px;min-width:0;height:36px;padding:0 13px;border-radius:999px;background:var(--fill);color:var(--ink3);transition:box-shadow .15s,background .15s}.find:focus-within{background:var(--card);box-shadow:inset 0 0 0 1.5px var(--up)}
.find input{flex:1;min-width:0;height:100%;border:0;background:none;outline:none;font-size:13.5px;color:var(--ink);-webkit-appearance:none;appearance:none}.find input::placeholder{color:var(--ink3)}
.flt .seg button{height:30px;font-size:12.5px}.cnt{min-width:62px;font-size:12.5px;color:var(--ink3);text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
#table .flt{padding:10px 20px;border-bottom:1px solid var(--line)}
.none-left{display:none;flex-direction:column;align-items:center;gap:14px;margin-top:20px;padding:56px 20px;border:1px dashed var(--line-hi);border-radius:18px;font-size:14px;color:var(--ink2)}.rest.zero .none-left{display:flex}.rest.zero .apps{display:none}
.ft{margin-top:56px;padding-top:18px;border-top:1px solid var(--line);font-size:12.5px;line-height:1.75;color:var(--ink3)}.ft p{text-wrap:pretty}
.app-t p,.cp li{word-break:keep-all;overflow-wrap:anywhere}
@media(min-width:861px){.cp>div:first-child{display:flex;flex-direction:column}.cp ul{flex:1;display:grid;grid-auto-rows:1fr;margin-bottom:-8px}.cp li{display:flex;align-items:center;padding:6px 0 6px 16px}.cp li+li{margin:0;border-top:1px solid var(--line)}.cp li::before{top:calc(50% - 2px)}}
@media(max-width:860px){
  .top>div,.wrap{padding-left:16px;padding-right:16px}.wrap{padding-top:22px}
  .cp{grid-template-columns:minmax(0,1fr)}
  .rest>.flt{position:relative;top:auto;z-index:0;background:none;margin:16px 0 0;padding:10px}.rest>.flt::before{inset:0;border-radius:18px}.rest>.flt::after{content:none}.app.mini-app{scroll-margin-top:16px}
  .pills{overflow-x:auto;scrollbar-width:none;margin-right:calc(var(--pad)*-1);padding-right:var(--pad)}.pills::-webkit-scrollbar{display:none}.pill{flex:none}.pill b{max-width:150px}
}
@media(max-width:620px){
  :root{--top:52px;--pad:18px}.top>div{gap:10px}.brand em,.brand span{display:none}#overview{width:36px;padding:0}#overview span{display:none}
  .hd h1{font-size:25px}.hd p{font-size:12.5px}.cp{gap:12px;margin-top:18px}.cp>div{padding:18px}
  .set{margin-top:40px}.set-h h2{font-size:20px}.set-h p{font-size:13.5px}.apps{gap:14px;margin-top:16px}
  .app{border-radius:16px}.app-h{flex-wrap:wrap;gap:12px}.app-t{display:contents}.app-t .nm{flex:1;min-width:0}.app-t p{order:1;flex-basis:100%;margin:0;text-wrap:pretty}
  .ico{width:46px;height:46px}.nm h3{font-size:16.5px;flex-basis:100%;order:-1}.nm{gap:4px 7px}
  .acts{order:2;flex-basis:100%;margin:0}.acts .btn{flex:1 1 0;padding:0 10px}
  .ms{gap:0 16px;font-size:12.5px}.ms>span::before{left:-16px;width:16px}
  .br p{text-align:start;text-wrap:pretty}
  .find{flex-basis:100%;height:40px}.find input{font-size:16px}.flt .seg{flex:1 1 100%;overflow-x:auto;scrollbar-width:none}.flt .seg button{flex:1 0 auto;padding:0 8px;font-size:12px}.cnt{flex:1;text-align:left;padding-left:6px}
  .pv{width:100vw;max-height:none;height:calc(100dvh - 28px);margin:28px 0 0;border-radius:24px 24px 0 0}.pv-h{padding-left:16px}.pv-b{padding:0 14px 16px}#table{width:100vw}#table .flt{padding:10px 14px}
  .x{display:none}td{padding-left:10px}td .btn{width:30px;padding:0;font-size:0}td .copy>span{gap:0}td .sm{width:30px;padding:0;font-size:0;gap:0}td .sm svg{width:12px;height:12px}
}
@media(max-width:360px){.brand b{display:none}}
@media(prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}html{scroll-behavior:auto}}
:root{--w:900px;--pad:36px}
@media(min-width:861px){.cp{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}.cp>div{padding:22px 24px 24px}.cp li,.cp p{font-size:13.5px}}
.band{margin-top:22px;padding:13px 16px 15px;border-radius:14px;background:var(--panel)}
.band .pills{margin-top:10px}.band .pill{background:var(--card)}
.rd{margin-top:24px}.br p{font-size:15.5px;line-height:1.9}.br p+p{margin-top:15px}
.cells .pills{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr)}
.cells .pill{display:grid;grid-template-columns:30px auto minmax(0,1fr);gap:0 9px;height:auto;padding:8px 10px 8px 9px;border-radius:12px;line-height:1.45}
.cells .pill .ico{grid-row:1/3;width:30px;height:30px;align-self:center}.cells .pill b{grid-column:2/4;font-size:13px}.cells .pill small{font-size:11.5px;align-self:center}.cells .pill span:not(.ico){font-size:12.5px}
.me{margin-top:26px;padding:18px 24px 22px}
.mini-app .ico{width:48px;height:48px}.mini-app .nm h3{font-size:17px}.mini-app .br p{font-size:15px}
@media(max-width:860px){.cells .pills{display:flex}.cells .pill{flex:none}
  .band .pills{margin-right:-16px;padding-right:16px}}
@media(max-width:620px){:root{--pad:18px}.band{margin-top:16px;padding:12px 14px 14px}.band .pills{margin-right:-14px;padding-right:14px}.rd{margin-top:18px}.br p,.mini-app .br p{font-size:15px;line-height:1.85}.me{margin-top:20px;padding:16px}.mini-app .ico{width:46px;height:46px}}
.me p{margin-top:8px;font-size:15px;line-height:1.85;color:var(--body);text-wrap:pretty;overflow-wrap:break-word}.me p+p{margin-top:12px}
html[lang="en"] .br p{text-align:start}html[lang="en"] .app-t p,html[lang="en"] .cp li{word-break:normal}
@media(min-width:861px){.cp.alone{grid-template-columns:minmax(0,1fr)}}
"""
JS = r"""
(function () {
  'use strict';
  var doc = document, root = doc.documentElement, D = JSON.parse(doc.getElementById('board-data').textContent), T = D.words, tm;
  function $(id) { return doc.getElementById(id); }
  function all(q, el) { return Array.prototype.slice.call((el || doc).querySelectorAll(q)); }
  function fill(text, map) { return text.replace(/%([a-z])/g, function (m, k) { return k in map ? map[k] : m; }); }
  function plain(text) { return text.normalize('NFKC').toLowerCase(); }

  /* ---- a filtered list: the cards, or the rows of the table. Its bar has a search field, the tiers and a count */
  function list(items, bar, done) {
    if (!bar) return null;
    var input = bar.querySelector('input'), S = { tier: 0 };
    items = items.map(function (x) { return { el: x, tier: +x.dataset.tier, text: plain(x.textContent + ' ' + x.dataset.more) }; });
    S.run = function () {
      var words = plain(input.value).split(/\s+/).filter(Boolean), n = 0;
      items.forEach(function (m) {
        var ok = (!S.tier || m.tier === S.tier) && words.every(function (w) { return m.text.indexOf(w) >= 0; });
        m.el.classList.toggle('hide', !ok); if (ok) n++;
      });
      all('[data-tier]', bar).forEach(function (b) { b.setAttribute('aria-pressed', +b.dataset.tier === S.tier); });
      bar.querySelector('.cnt').textContent = fill(T.shown, { n: n }); if (done) done(n);
    };
    S.reset = function () { S.tier = 0; input.value = ''; S.run(); };
    input.addEventListener('input', S.run);
    bar.addEventListener('click', function (e) { var b = e.target.closest('[data-tier]'); if (b) { S.tier = +b.dataset.tier; S.run(); } });
    S.run(); return S;
  }
  var cards = list(all('.mini-app'), doc.querySelector('#rest .flt'), function (n) { $('rest').classList.toggle('zero', !n); });
  list(all('#table tbody tr'), doc.querySelector('#table .flt'));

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

  /* ---- the table, and the ways into the list */
  var table = $('table');
  table.addEventListener('close', function () { root.classList.remove('lock'); });
  table.addEventListener('click', function (e) { if (e.target === table) table.close(); });
  function jump(id) {
    var el = $(id); if (!el) return;
    if (cards && (id === 'rest' || el.classList.contains('hide'))) cards.reset();
    el.scrollIntoView({ block: 'start', behavior: 'instant' });
  }
  doc.addEventListener('click', function (e) {
    var t = e.target.closest('button,a'), d = t && t.dataset;
    if (!t) return;
    if (d.wave) give(t, fill(T.wave, { s: D.names[d.wave], k: d.wave }));
    else if ('close' in d) table.close();
    else if (t.id === 'overview') { table.showModal(); root.classList.add('lock'); }
    else if ('all' in d) cards.reset();
    else if (d.jump) { e.preventDefault(); if (table.open) table.close(); jump(d.jump); }
  });
})();
"""


def die(message):
    print('waves-report.py: ' + message, file=sys.stderr)
    sys.exit(2)


base.die = kit.die = die


def arrange(picks, raw):
    """Every key that is not in "top": those of "rest", in its order, then whatever it forgot, by score. (keys, how many were forgotten)"""
    top = [p['id'] for p in picks['top']]
    rest = [k for k in dict.fromkeys(picks.get('rest') or []) if k not in top]                 # named twice: the first place counts
    forgotten = [w['k'] for w in sorted(raw['items'], key=lambda w: -w['wsc']) if w['k'] not in top and w['k'] not in rest]
    return rest + forgotten, len(forgotten)


def said(entry, key):
    return str(entry.get(key) or '').strip()


def check(picks, raw):
    wrong, seen = [], set()
    known = {w['k'] for w in raw['items']}
    for key in ('title', 'summary'):
        if not said(picks, key):
            wrong.append('%s: missing text' % key)
    top = picks.get('top') if isinstance(picks.get('top'), list) else []
    if not 1 <= len(top) <= kit.MAX_DEEP:
        wrong.append('top: 1 to %d entries' % kit.MAX_DEEP)
    for i, p in enumerate(top, 1):
        wrong += ['top %d: "%s" is missing' % (i, k) for k in FIELDS if not said(p, k)]
        if p.get('id') not in known:
            wrong.append('top %d: id %s is not in raw.json, copy it from waves-*.txt' % (i, p.get('id')))
        if p.get('id') in seen:
            wrong.append('id %s appears twice in top' % p.get('id'))
        seen.add(p.get('id'))
    for i, key in enumerate(picks.get('rest') or [], 1):
        if not isinstance(key, str) or key not in known:
            wrong.append('rest %d: %s is not a key of raw.json, copy it from waves-*.txt' % (i, key))
    if language(picks) != raw['lang']:
        wrong.append('lang: raw.json is in "%s", run waves.py --all --lang %s for this board' % (raw['lang'], language(picks)))
    if wrong:
        die('picks.json needs fixing:\n- ' + '\n- '.join(wrong))


def language(picks):
    return 'zh' if str(picks.get('lang', 'zh')).startswith('zh') else 'en'


def paragraphs(text):
    return [x.strip() for x in re.split(r'\n\s*\n', text) if x.strip()]


def prose(text, lang):
    """An analysis as it was written: its opening and its verdict (the first sentence of the last paragraph) stand out, a line all in bold is a heading."""
    out, parts = [], paragraphs(text)
    heading = [bool(re.fullmatch(r'\*\*[^*]+\*\*', x)) for x in parts]
    leads = {heading.index(False) if False in heading else -1, len(parts) - 1}
    for i, x in enumerate(parts):
        x = re.sub(r'(\*+)(\S[^*]*)\1', r'\2', x)                 # emphasis: the words, without its marks
        first = FIRST[lang].match(x) if i in leads else None
        if heading[i]:
            out.append('<p class="ti"><b>%s</b></p>' % e(x))
        elif first:
            out.append('<p><span class="ld">%s</span>%s</p>' % (e(first.group()), e(x[first.end():])))
        else:
            out.append('<p>%s</p>' % e(x))
    return ''.join(out)


def tier(score):
    return HIGH if score >= HIGH else GOOD if score >= GOOD else 40


def build(picks, raw):
    """The whole page as text."""
    lang = language(picks)
    w, zh = WORDS[lang], lang == 'zh'
    low, icons = '%d+' % raw['min_score'], raw.get('icons') or {}
    waves = {x['k']: kit.niche(x, icons) for x in raw['items']}

    def title(a):
        return a['name'] if zh else a['name_en'] or base.short(a['leader'])

    def native(text):
        """A text of the service, where it is in the language of the page."""
        return text if zh or not CJK.search(text) else ''

    def picture(url, name, css=''):
        url = base.safe(base.thumb(url))
        return '<span class="ico%s%s" data-t="%s">%s</span>' % (css, '' if url else ' bad', e(name.strip()[:1].upper()), '<img src="%s" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer">' % url if url else '')

    def copier(a, text):
        """The button that copies the request to research this niche."""
        return '<button type="button" class="btn line copy" data-wave="%s" aria-label="%s: %s"><span class="a">%s%s</span><span class="b" aria-hidden="true">%s%s</span></button>' % (
            e(a['key']), e(w['copy']), e(title(a)), icon('copy'), e(text), icon('check'), e(w['done']))

    def opener(a, text, css=''):
        return '<a class="btn line page%s" href="%s" target="_blank" rel="noopener" aria-label="%s: %s">%s%s</a>' % (css, e(WAVE_PAGE + a['key']), e(w['page']), e(title(a)), e(text), icon('out'))

    def badge(a, text):
        return '<span class="tag %s" title="%s">%s</span>' % ({HIGH: 'pt', GOOD: 't50'}.get(tier(a['score']), 't40'), e(w['points_tip']), e(text))

    def best(a):
        return kit.money(a['top']) if a['top'] else '≤' + kit.money(a['top_cap']) if a['top_cap'] else ''

    def tagline(a):
        """What sets a niche apart, in one sentence."""
        if not zh:
            first = FIRST['en'].match(a['review_en'])
            return first.group() if first else a['review_en']
        first = re.split(r'(?<=[。！？])', a['what'].strip())[0].rstrip('。')
        return re.sub(r'^不是[^。]*?[，,]\s*而是', '', first)

    def face(p):
        name = base.short(p['name']) or p['name']
        inside = '%s<b><bdi>%s</bdi></b><span>%s</span><small>%s</small>' % (picture(icons.get(p['key']), p['name'], ' pi'), e(name), e(kit.money(p['revenue'])), e(p['since']))
        tip = e(w['face_tip'] % (p['name'], kit.money(p['revenue']), p['since'] or '?'))
        if not re.fullmatch(r'(ios|play)_[\w.]+', p['key']):                                     # the few found on the web have no page
            return '<span class="pill" title="%s">%s</span>' % (tip, inside)
        return '<a class="pill" href="%s" target="_blank" rel="noopener" title="%s">%s</a>' % (e(base.APP_PAGE + p['key']), tip, inside)

    def band(a, room):
        """The figures of a niche in one line, and the players that earn, in the order they entered."""
        figures = [w['earn'] % (a['earning'], a['all']), w['entered'] % a['recent'] + (w['lately'] % a['recent_earning'] if a['recent_earning'] else ''), w['best'] % e(best(a)) if best(a) else '', w['months'] % a['months']]
        shown = kit.faces(a['players'], room)
        return '<div class="band cells"><div class="ms">%s</div>%s</div>' % (
            ''.join('<span>%s</span>' % x for x in figures if x), '<div class="pills" aria-label="%s">%s</div>' % (e(w['faces']), ''.join(map(face, shown))) if shown else '')

    def card(n, a, pick=None):
        """One niche. A recommended one has its hook, a player more and the reason for this person."""
        name, direction = title(a), native(a['direction'])
        text = prose(a['brief'], lang) if a['brief'] else '<p>%s</p>' % e(a['review'] if zh else a['review_en'] or native(a['review']))
        more = '' if pick else ' data-tier="%d" data-more="%s"' % (tier(a['score']), e(' '.join([a['review'] if zh else a['review_en']] + [p['name'] for p in a['players']])))
        return ('<article class="app%s" id="wave-%s"%s><div class="app-h">%s<div class="app-t"><div class="nm"><i>%s</i><h3><a href="%s" target="_blank" rel="noopener"><bdi>%s</bdi></a></h3>%s%s</div><p>%s</p></div><div class="acts">%s%s</div></div>'
                '%s<div class="rd">%s<div class="br">%s</div></div>%s</article>') % (
            '' if pick else ' mini-app', e(a['key']), more, picture(a['icon'], a['leader']), '%02d' % n if pick else '#%d' % n, e(WAVE_PAGE + a['key']), e(name), '<span class="tag os">%s</span>' % e(direction) if direction else '',
            badge(a, w['points'] % a['score']), e(said(pick, 'hook') if pick else tagline(a)), opener(a, w['page']), copier(a, w['copy']),
            band(a, kit.TOP_FACES if pick else kit.FACES), '<h4>%s</h4>' % e(w['read']) if pick else '', text,
            '<div class="me"><h4>%s</h4>%s</div>' % (e(w['why']), ''.join('<p>%s</p>' % e(x) for x in paragraphs(said(pick, 'why')))) if pick else '')

    def row(a, text):
        return ('<tr data-tier="%d" data-more="%s"><td><button type="button" class="who" data-jump="wave-%s">%s<span><b><bdi>%s</bdi></b><small>%s</small></span></button></td><td>%s</td><td class="x">%d/%d</td><td class="x">%s</td><td><span class="two">%s%s</span></td></tr>') % (
            tier(a['score']), e(a['leader'] + ' ' + native(a['direction'])), e(a['key']), picture(a['icon'], a['leader']), e(title(a)), e(text), badge(a, a['score']), a['earning'], a['all'],
            '<b>%s</b>' % e(best(a)) if a['top'] else '<small>%s</small>' % e(best(a) or '–'), opener(a, w['page_short'], ' sm'), copier(a, w['copy_short']))

    def bar(shown, hint):
        """Search and the tiers, each with its count."""
        counts = [(0, w['any_score'], len(shown))] + [(t, w[k], sum(tier(a['score']) == t for a in shown)) for t, k in ((HIGH, 'high'), (GOOD, 'good'), (40, 'low'))]
        return '<div class="flt"><label class="find">%s<input type="search" autocomplete="off" placeholder="%s" aria-label="%s"></label><div class="seg" role="group" aria-label="%s">%s</div><span class="cnt" aria-live="polite"></span></div>' % (
            icon('search'), e(hint), e(hint), e(w['tiers']), ''.join('<button type="button" data-tier="%d" aria-pressed="false">%s %d</button>' % (t, e(v), n) for t, v, n in counts if n or not t))

    def section(key, tag, heading, why, body, css=''):
        return '<section class="set%s" id="%s"><div class="set-h"><h2>%s<span class="no">%s</span></h2><p>%s</p></div>%s</section>' % (css, key, e(heading), e(tag), e(why), body)

    top, rest = [(p, waves[p['id']]) for p in picks['top']], [waves[k] for k in arrange(picks, raw)[0]]
    tag, tail, rest_t = 'Top %d' % len(top), base.single(w['n'] % len(rest)), w['rest_t'] % low
    sets = [section('top', tag, w['top_t'], w['top_p'], '<div class="apps">%s</div>' % ''.join(card(i, a, p) for i, (p, a) in enumerate(top, 1)))]
    jumps = '<a href="#top" data-jump="top"><b>%s</b>%s</a>' % (e(tag), e(w['top_t']))
    line = [w['all_n'] % (len(waves), low), w['read_n'] % len(top)] + ([w['rest_n'] % len(rest)] if rest else []) + [w['asof'] % raw['asof']]
    if rest:
        sets.append(section('rest', tail, rest_t, w['rest_p'], bar(rest, w['search']) + '<div class="apps">%s</div><div class="none-left"><span>%s</span><button type="button" class="btn line" data-all>%s</button></div>' % (
            ''.join(card(i, a) for i, a in enumerate(rest, len(top) + 1)), e(w['none_left']), e(w['reset'])), ' rest'))
        jumps += '<a href="#rest" data-jump="rest"><b>%s</b>%s</a>' % (e(tail), e(rest_t))
    rows = [row(a, said(p, 'hook')) for p, a in top] + [row(a, tagline(a)) for a in rest]
    you = [x for x in picks.get('you') or [] if str(x).strip()]
    data = {'names': {k: title(a) for k, a in waves.items()}, 'words': SCRIPT_WORDS[lang]}
    used = {k: v for k, v in base.ICONS.items() if k not in ('grid', 'prev', 'next')}
    return ''.join([
        '<!doctype html>\n<html lang="%s"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>%s · Stringers %s</title>' % (w['lang'], e(picks['title']), e(w['board'])),
        '<meta name="robots" content="noindex,nofollow"><meta name="color-scheme" content="light"><meta name="theme-color" content="#faf9f5"><link rel="icon" href="data:image/svg+xml,%s">' % e(
            base.LOGO.replace('<svg class="logo"', '<svg xmlns="http://www.w3.org/2000/svg"').replace('#', '%23').replace('"', "'")),
        '<style>%s</style><script>%s</script></head><body>' % (CSS, base.GUARD),
        '<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>%s</defs></svg>' % ''.join('<symbol id="i-%s" viewBox="0 0 16 16">%s</symbol>' % i for i in used.items()),
        '<div class="top"><div><a class="brand" href="%s" target="_blank" rel="noopener">%s<b>Stringers</b><em>·</em><span>%s</span></a><div class="act">' % (w['home'], base.LOGO, e(w['board'])),
        '<button type="button" class="hbtn" id="overview" aria-haspopup="dialog" aria-label="%s">%s<span>%s</span></button></div></div></div>' % (e(w['overview']), icon('list'), e(w['overview'])),
        '<main class="wrap"><header class="hd"><h1>%s</h1><p>%s</p></header>' % (e(picks['title']), ''.join('<span>%s</span>' % e(base.single(x)) for x in line)),
        '<section class="cp%s">%s<div><h2>%s</h2><p>%s</p><div class="jump">%s</div></div></section>' % (
            '' if you else ' alone', '<div><h2>%s</h2><ul>%s</ul></div>' % (e(w['you']), ''.join('<li>%s</li>' % e(x) for x in you)) if you else '', e(w['first']), e(picks['summary']), jumps),
        ''.join(sets),
        '<footer class="ft"><p>%s</p><p>%s</p></footer></main>' % (e(w['foot'] % raw['asof']), e(w['rights'])),
        '<dialog class="pv" id="table" aria-label="%s"><div class="pv-h"><h2>%s</h2><button type="button" class="ib" data-close aria-label="%s">%s</button></div>%s<div class="pv-b"><table><thead><tr><th>%s</th><th>%s</th><th class="x">%s</th><th class="x">%s</th><th></th></tr></thead><tbody>%s</tbody></table></div></dialog>' % (
            (e(w['overview']), e(w['overview']), e(w['close']), icon('x'), bar(list(waves.values()), w['search_table'])) + tuple(e(w[k]) for k in ('niche', 'score', 'earning', 'top')) + (''.join(rows),)),
        '<div class="toast" id="toast" role="status" aria-live="polite"><i>%s</i><span id="toast-t"></span></div>' % icon('check'),
        '<script type="application/json" id="board-data">%s</script><script>%s</script></body></html>\n' % (json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c'), JS),
    ])


def main():
    if len(sys.argv) != 2 or sys.argv[1].startswith('-'):
        die('usage: waves-report.py DIR')
    folder = os.path.abspath(sys.argv[1])
    raw, _ = kit.load_raw(folder)
    picks = base.load(folder, 'picks.json')
    check(picks, raw)
    target = os.path.join(folder, 'report.html')
    with open(target, 'w', encoding='utf-8') as f:
        f.write(build(picks, raw))
    rest, forgotten = arrange(picks, raw)
    print('%d niches, %d recommended and %d below them: %s' % (len(raw['items']), len(picks['top']), len(rest), target))
    if forgotten:
        print('%d of them were not in picks.json and are at the end, by score' % forgotten)
    print('open it in a browser: ' + ('open' if sys.platform == 'darwin' else 'start ""' if os.name == 'nt' else 'xdg-open') + ' "%s"' % target)


if __name__ == '__main__':
    main()
