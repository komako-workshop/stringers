#!/usr/bin/env python3
"""Turn the picks of /early-birds into the early bird board: one interactive page, report.html.

    python3 early-birds-report.py DIR        # reads DIR/picks.json (written by the agent) and DIR/facts.json (by early-birds.py --check)

The page is a single file: styles, script and logo are inside it, so it opens with a double click and can be passed on
as it is. Only icons and store screenshots come from Apple's and Google's servers, with a placeholder when they do not
load. The reader picks apps there and copies the next instruction for their agent. Names, figures, icons and
screenshots come from facts.json only; picks.json holds the judgement. The picks come in three "sections": "fit",
"cross" and "early". Boards made earlier still work: sections of the kind "direction", and a flat "picks" list.
Standard library only; writes nothing but DIR/report.html.
"""
import hashlib
import html
import json
import os
import re
import sys

APP_PAGE = 'https://stringers.io/appdb/#app/'
TRIO = ('fit', 'cross', 'early')
FIELDS = ('id', 'hook', 'what', 'fun', 'worth', 'why')
MOST = 40
STORES = {'ios': ('iOS', 'App Store'), 'play': ('Android', 'Google Play')}
WORDS = {
    'zh': dict(
        lang='zh-CN', home='https://stringers.io/', board='早鸟机会看板', asof='数据截至 %s', dirs='%d 个机会方向', fit_t='和你对得上的高分早鸟', cross_t='跨圈但最近势头最猛的', early_t='极早期的锋利苗子', fit_n='%d 款对得上', cross_n='%d 款跨圈', proven='%d 款已验证', early_n='%d 款极早期', apps_n='%d 款',
        overview='一眼总览表', only='只看已选', big='展开全部截图', small='收起全部截图', you='你的情况', first='建议先看', radar='雷达', follow='关注这个方向', followed='已关注',
        pick='选这款', picked='已选', points='%s 分', points_tip='值得关注分，满分 100', paid='同赛道 %d 家月入过 $1K', cross='跨圈高潜力',
        money='估算月入', range='第三方估算，区间 %s 到 %s', off='未上畅销榜', thin='评分太少', rated='人打分', fresh='近 30 天 +%s', days='%d 天', months='%d 个月', launched='%s 上架',
        plays='视频播放', stars='%s 均分', installs='累计安装', none='暂无', hard='为什么真有机会', soft='目前有什么信号', craft='核心巧思', cut='你来做怎么切',
        worth='为什么值得做', fun='这个点子有趣在哪', why='为什么推荐给你', shot='放大看 %s 的第 %d 张截图', broken='图没加载出来', close='关闭', prev='上一张', next='下一张',
        app='App', score='分数', ratings='打分人数', age='上架', empty='还没有选。点卡片上的「选这款」，选中的会留在这里。', all='看全部',
        idle='点卡片上的<b>「选这款」</b>或<b>「关注这个方向」</b>，自动生成发回给 Agent 的下一步指令', idle_trio='点卡片上的<b>「选这款」</b>，自动生成发回给 Agent 的下一步指令', chosen='已选', clear='清空', next_step='下一步', teardown='细拆竞品', validate='验证方向', more='再换一批',
        note='补充一句（可不填），比如：先做中文区', copy='复制给我的 Agent', see='看指令原文',
        foot='数据截至 %s。月收入是第三方估算，只看数量级；「未上畅销榜」指没有可用的估算，不等于没有收入。分数是 Stringers 给的值得关注程度，满分 100。',
        rights='图标和截图来自 App Store 和 Google Play，版权归各自开发者。你的选择只存在这台设备的浏览器里。'),
    'en': dict(
        lang='en', home='https://stringers.io/en/', board='Early Bird Board', asof='Data as of %s', dirs='%d directions', fit_t='Strong early birds that fit you', cross_t='Outside your circle, climbing fastest', early_t='Very early, unusually sharp', fit_n='%d that fit you', cross_n='%d outside your circle', proven='%d proven', early_n='%d very early', apps_n='%d apps',
        overview='At a glance', only='Picked only', big='Enlarge screenshots', small='Shrink screenshots', you='Your situation', first='Where to start', radar='Radar', follow='Follow this direction', followed='Following',
        pick='Pick', picked='Picked', points='%s/100', points_tip='Worth-a-look score out of 100', paid='%d apps in this niche earn over $1K', cross='Outside your circle, high potential',
        money='Est. revenue / month', range='Third-party estimate, %s to %s', off='Not charting', thin='Too few ratings', rated='ratings', fresh='+%s in 30 days', days='%d days', months='%d months', launched='Launched %s',
        plays='video plays', stars='%s average', installs='installs so far', none='None yet', hard='Why the opportunity is real', soft='What there is to go on so far', craft='The clever part', cut='How you would cut it',
        worth='Why it is worth doing', fun='What makes the idea interesting', why='Why it is here for you', shot='Enlarge screenshot %2$d of %1$s', broken='Image did not load', close='Close', prev='Previous', next='Next',
        app='App', score='Score', ratings='Ratings', age='Age', empty='Nothing picked yet. Press “Pick” on a card and it stays here.', all='Show all',
        idle='Press <b>Pick</b> on a card or <b>Follow this direction</b> to get the next instruction for your agent', idle_trio='Press <b>Pick</b> on a card to get the next instruction for your agent', chosen='Picked', clear='Clear', next_step='Next step', teardown='Take apart', validate='Validate', more='Another batch',
        note='Add a line (optional), e.g. US market first', copy='Copy for my agent', see='See the instruction',
        foot='Data as of %s. Revenue is a third-party estimate: read the order of magnitude only. “Not charting” means there is no usable estimate, not that the app earns nothing. The score is how much Stringers thinks an app deserves a look, out of 100.',
        rights='Icons and screenshots are from the App Store and Google Play and belong to their developers. Your picks stay in this browser.'),
}
# what the script in the page says, and the instruction it writes
SCRIPT_WORDS = {
    'zh': dict(
        copied='已复制，粘贴给你的 Agent 就行', failed='没能自动复制，请手动选中上面的指令', remove='去掉 %s', comma='、', gap='',
        head='我看完了早鸟机会看板《%s》（数据截至 %s）。',
        teardown='请用 Stringers 的 /teardown 细拆竞品：它怎么赚钱、第一批用户从哪来、用户在骂什么、我能从哪里切进去。',
        teardown_many='一款一款拆，最后并排比一下，告诉我先做哪个。', teardown_dir='我还没选具体的 App，请先从我关注的方向里挑最值得拆的 1 到 2 款。',
        validate='请用 Stringers 的 /validate 验证方向：现在谁在赚钱、近一年新进来的人赚不赚得到、用户最不满意什么。最后直接告诉我：做、换个切法做，还是别做。',
        more='请用 Stringers 的 /early-birds 再换一批，口味参考我在看板上选的这些。', skip='看板上已经有的不要再出现：',
        apps='我选的 App：', app='%n. %s（%d）：%h', app_flat='%n. %s：%h', cut='   看板建议的切法：', dirs='我关注的方向：', dir='- %t「%s」', has='，看板上有：', id='%s（id %i）', note='我的补充：'),
    'en': dict(
        copied='Copied. Paste it to your agent', failed='Could not copy. Select the instruction above by hand', remove='Remove %s', comma=', ', gap=' ',
        head='I went through the early bird board “%s” (data as of %s).',
        teardown='Use Stringers /teardown to take the competition apart: how it makes money, where its first users came from, what users complain about, and where I can get in.',
        teardown_many='Do them one at a time, then compare them side by side and tell me which to do first.', teardown_dir='I have not picked an app yet: start with the 1 or 2 most worth taking apart in the directions I follow.',
        validate='Use Stringers /validate to check the direction: who earns today, whether newcomers of the last year earn too, and what users dislike most. End with a straight answer: build it, build a different cut, or don’t.',
        more='Use Stringers /early-birds to find another batch, with the ones I picked on the board as a guide to my taste.', skip='Leave out everything already on the board: ',
        apps='Apps I picked:', app='%n. %s (%d): %h', app_flat='%n. %s: %h', cut='   The cut the board suggests: ', dirs='Directions I follow:', dir='- %t “%s”', has=', on the board: ', id='%s (id %i)', note='My note: '),
}
LOGO = ('<svg class="logo" viewBox="0 0 200 200" aria-hidden="true"><rect width="200" height="200" rx="45" fill="#0A0A0B"/><g transform="translate(89.93,146.1) scale(1.12)"><path fill="#fff" d="M1.15 1.44Q-9.19 1.44 -15.85 -1.36Q-22.51 -4.15 -25.91 -9.05Q-29.3 -13.94 -29.78 -20.26L-11.52 -20.9'
        'Q-10.7 -16.3 -7.79 -13.81Q-4.87 -11.33 1.22 -11.33Q6.05 -11.33 8.58 -12.92Q11.11 -14.52 11.11 -17.76Q11.11 -19.78 10.15 -21.1Q9.19 -22.42 6.44 -23.42Q3.7 -24.43 -1.63 -25.34Q-11.74 -27.1 -17.46 -29.54Q-23.18 -31.99 -25.51 -35.77Q-27.84 -39.55 -27.84 -45.17'
        'Q-27.84 -54.41 -20.64 -60.08Q-13.44 -65.76 0.82 -65.76Q10.51 -65.76 16.72 -62.86Q22.92 -59.95 26.11 -54.95Q29.3 -49.94 29.76 -43.63L11.71 -42.91Q11.62 -45.91 10.38 -48.19Q9.14 -50.47 6.74 -51.73Q4.34 -52.99 0.58 -52.99Q-4.18 -52.99 -6.73 -51.04'
        'Q-9.29 -49.08 -9.29 -45.79Q-9.29 -43.46 -8.24 -41.95Q-7.2 -40.44 -4.63 -39.5Q-2.06 -38.57 2.3 -37.9Q12.46 -36.48 18.46 -33.94Q24.46 -31.39 27.06 -27.49Q29.66 -23.59 29.66 -18.05Q29.66 -8.64 22.02 -3.6Q14.38 1.44 1.15 1.44Z"/><circle cx="34.76" cy="-70.76" r="13" fill="#12B76A"/></g></svg>')
ICONS = {
    'check': '<path stroke-width="2" d="m3.2 8.4 3.1 3.1 6.5-7"/>', 'x': '<path stroke-width="1.7" d="m4 4 8 8m0-8-8 8"/>',
    'copy': '<rect stroke-width="1.5" x="5.600" y="5.600" width="8" height="8" rx="2.200"/><path stroke-width="1.5" d="M10.400 5.400V4.600a2.200 2.200 0 0 0-2.200-2.200H4.600a2.200 2.200 0 0 0-2.200 2.200v3.600a2.200 2.200 0 0 0 2.200 2.200h.8"/>',
    'eye': '<path stroke-width="1.4" d="M1.600 8S4 3.700 8 3.700 14.400 8 14.400 8 12 12.300 8 12.300 1.600 8 1.600 8Z"/><circle stroke-width="1.4" cx="8" cy="8" r="1.900"/>',
    'next': '<path stroke-width="1.6" d="m6 3.500 4.500 4.500L6 12.500"/>', 'prev': '<path stroke-width="1.6" d="M10 3.500 5.500 8l4.500 4.500"/>',
    'grid': '<rect stroke-width="1.4" x="1.800" y="2.800" width="3.200" height="10.400" rx="1"/><rect stroke-width="1.4" x="6.400" y="2.800" width="3.200" height="10.400" rx="1"/><rect stroke-width="1.4" x="11" y="2.800" width="3.200" height="10.400" rx="1"/>',
    'list': '<path stroke-width="1.5" d="M2.500 4h11M2.500 8h11M2.500 12h11"/>', 'plus': '<path stroke-width="1.6" d="M8 3.500v9M3.500 8h9"/>',
}
CSS = """
:root{color-scheme:light;--bg:#faf9f5;--card:#ffffff;--chip:#f1f0ec;--stage:#f3f1ea;--ink:#121211;--ink2:#4a4945;--ink3:#84827b;--line:#e5e2d9;--line-hi:#bfbaad;--body:#353430;
--pri:#121211;--pri-ink:#ffffff;--up:#0d7a53;--up-bg:rgba(13,122,83,.09);--glass-line:rgba(18,18,17,.09);--fill:rgba(18,18,17,.045);--fill-2:rgba(18,18,17,.085);--field:rgba(255,255,255,.86);
--sh:0 1px 2px rgba(18,18,17,.04),0 10px 26px -18px rgba(18,18,17,.22);
--sans:-apple-system,BlinkMacSystemFont,"SF Pro Display","SF Pro Text","Inter","Segoe UI","PingFang SC","Hiragino Sans GB","Noto Sans CJK SC","Source Han Sans SC",sans-serif;
--mono:ui-monospace,"SF Mono",SFMono-Regular,Menlo,Consolas,monospace;--ease:cubic-bezier(.2,.7,.2,1)}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:var(--bg);color:var(--ink);font-family:var(--sans);-webkit-font-smoothing:antialiased;overflow-x:clip;-webkit-text-size-adjust:100%}
html{scroll-behavior:smooth}html.lock{overflow:hidden}
a{color:inherit;text-decoration:none}button,input{font:inherit;color:inherit}
button{cursor:pointer;border:0;background:none;-webkit-tap-highlight-color:transparent}
svg{width:14px;height:14px;flex:none;display:block;fill:none;stroke:currentColor;stroke-linecap:round;stroke-linejoin:round}
[hidden]{display:none!important}:focus-visible{outline:2px solid var(--up);outline-offset:2px}

.wrap{max-width:1320px;margin:0 auto;padding:16px 32px 190px}
.top{display:flex;align-items:center;justify-content:space-between;gap:16px;height:40px}
.brand{display:flex;align-items:center;gap:8px;font-size:13px;font-weight:600;white-space:nowrap}
.logo{width:26px;height:26px;stroke:none}.brand em{font-style:normal;color:var(--ink3);font-weight:400}.brand span{font-weight:500;color:var(--ink2)}.brand:hover span{color:var(--ink)}
.asof{font-size:12.5px;color:var(--ink3);white-space:nowrap;font-variant-numeric:tabular-nums}

.hd{display:flex;align-items:center;gap:16px;padding:12px 0 20px}.hd-t{flex:1;min-width:0}
.hd h1{font-size:28px;line-height:1.25;font-weight:750;letter-spacing:-.02em;overflow-wrap:anywhere}
.hd p{margin-top:3px;font-size:13px;line-height:1.55;color:var(--ink3);font-variant-numeric:tabular-nums}
.hd p span{white-space:nowrap}.hd p span:not(:last-child)::after{content:"·";margin:0 7px}
.hd-r{display:flex;gap:8px;flex:none}
.hbtn{display:inline-flex;align-items:center;justify-content:center;gap:7px;height:36px;padding:0 14px 0 12px;border-radius:999px;background:var(--field);box-shadow:inset 0 0 0 1px var(--line);font-size:13px;font-weight:600;white-space:nowrap;font-variant-numeric:tabular-nums;transition:box-shadow .18s,background .18s,color .18s}
.hbtn:hover{box-shadow:inset 0 0 0 1px var(--line-hi)}.hbtn[aria-pressed="true"]{background:var(--up-bg);color:var(--up);box-shadow:inset 0 0 0 1px var(--up)}

.cp{margin-bottom:18px;background:var(--card);border:1px solid var(--line);border-radius:18px;box-shadow:var(--sh);display:grid;grid-template-columns:minmax(0,1.12fr) minmax(0,1fr);gap:0 36px;padding:14px 18px 16px}
.cp.one{grid-template-columns:minmax(0,1fr)}
.cp h2{font-size:17px;line-height:1.4;font-weight:700;letter-spacing:-.01em;margin-bottom:6px}
.cp li,.cp p{font-size:13.5px;line-height:1.65;color:var(--body);text-wrap:pretty}
.cp ul{list-style:none}.cp li{position:relative;padding:3px 0 3px 16px}.cp li::before{content:"";position:absolute;left:2px;top:12px;width:5px;height:5px;border-radius:50%;background:var(--line-hi)}
.jump{display:flex;flex-wrap:wrap;gap:6px;margin-top:12px}
.jump a{display:inline-flex;align-items:center;gap:7px;min-height:30px;padding:4px 12px 4px 10px;border-radius:999px;background:var(--fill);box-shadow:inset 0 0 0 1px var(--line);font-size:12.5px;line-height:1.4;font-weight:600}
.jump a:hover{box-shadow:inset 0 0 0 1px var(--line-hi)}.jump b{font:700 12px/1 var(--mono);color:var(--ink3);white-space:nowrap}

.sets{display:flex;flex-direction:column;gap:18px}
.set{background:var(--card);border:1px solid var(--line);border-radius:18px;overflow:hidden;box-shadow:var(--sh);transition:border-color .18s,box-shadow .18s;scroll-margin-top:16px}
.set.on{border-color:var(--up);box-shadow:0 0 0 2px var(--up)}
.set-h{display:flex;align-items:flex-start;gap:14px;padding:13px 16px 13px 18px}
.no{flex:none;min-width:34px;margin-top:3px;padding:0 7px;border-radius:8px;background:var(--chip);color:var(--ink);font:700 13px/26px var(--mono);text-align:center;white-space:nowrap;transition:background .18s,color .18s}
.on>.set-h .no{background:var(--up);color:#fff}
.set-t{flex:1;min-width:0}.set-t h2{font-size:17px;line-height:32px;font-weight:700;letter-spacing:-.01em}
.set-t p{max-width:900px;font-size:13px;line-height:1.6;color:var(--ink2);text-wrap:pretty}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;height:36px;padding:0 16px;border-radius:999px;font-size:13px;font-weight:600;white-space:nowrap;transition:background .18s,color .18s,box-shadow .18s,transform .18s}
.btn:active{transform:scale(.97)}.btn.pri{background:var(--pri);color:var(--pri-ink)}.btn.pri:hover{background:#2c2b29}
.btn.line{flex:none;background:var(--card);color:var(--ink);box-shadow:inset 0 0 0 1px var(--line)}.btn.line:hover{box-shadow:inset 0 0 0 1px var(--line-hi)}
.btn.line[aria-pressed="true"]{background:var(--up);color:#fff;box-shadow:none}
.btn .a,.btn[aria-pressed="true"] .b{display:contents}.btn .b,.btn[aria-pressed="true"] .a{display:none}

.apps{display:flex;flex-direction:column;gap:12px;padding:14px;background:var(--stage)}
.sets>.apps{border:1px solid var(--line);border-radius:18px}
.app{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:14px 28px;padding:16px 18px 18px;border-radius:14px;background:var(--card);box-shadow:0 0 0 1px rgba(18,18,17,.07);scroll-margin-top:16px;transition:box-shadow .18s}
.app.on{box-shadow:0 0 0 2px var(--up)}
.app-h{grid-column:1/-1;display:flex;align-items:center;gap:14px}
.ico{position:relative;flex:none;display:block;width:56px;height:56px;border-radius:22.5%;overflow:hidden;background:var(--chip);box-shadow:0 0 0 1px var(--line)}
.ico img,.im img{display:block;width:100%;height:100%;object-fit:cover}
.bad img{visibility:hidden}.bad::after{content:attr(data-t);position:absolute;inset:0;display:grid;place-items:center;padding:6px;text-align:center;font-size:11px;line-height:1.4;color:var(--ink3)}
.ico.bad::after{font-size:20px;font-weight:700}
.app-t{flex:1;min-width:0}
.nm{display:flex;align-items:center;flex-wrap:wrap;gap:3px 9px}.nm i{font:600 12px/1 var(--mono);color:var(--ink3)}
.nm h3{font-size:16px;line-height:1.4;font-weight:700;letter-spacing:-.01em;overflow-wrap:anywhere}.nm h3 a:hover,.ext:hover{text-decoration:underline;text-underline-offset:3px}
.ext{font-size:12.5px;color:var(--ink3);white-space:nowrap}.ext:hover{color:var(--ink)}
.tag{padding:0 8px;border-radius:6px;background:var(--chip);font-size:12px;line-height:22px;font-weight:600;color:var(--ink2);font-variant-numeric:tabular-nums}
.tag.os{background:none;box-shadow:inset 0 0 0 1px var(--line);font-weight:500;color:var(--ink3)}.tag.pt{background:var(--up-bg);color:var(--up);font-weight:700}
.app-t p{margin-top:2px;font-size:13px;line-height:1.55;color:var(--ink2);text-wrap:pretty}.app-t p b{color:var(--ink);font-weight:600;margin-right:8px}
.app-b{min-width:0}.app-b:last-child{grid-column:1/-1}
.st{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.st>*{min-width:0;padding:9px 12px 9px 0}.st>*+*{padding-left:14px;border-left:1px solid var(--line)}
.st b{display:block;font-size:17px;line-height:1.4;font-weight:700;letter-spacing:-.01em;font-variant-numeric:tabular-nums}.st b.w{font-size:13.5px;line-height:24px;font-weight:600;letter-spacing:0;color:var(--ink2)}
.st span{display:block;font-size:12px;line-height:1.5;color:var(--ink3);font-variant-numeric:tabular-nums}.st em{font-style:normal;font-weight:600;color:var(--up);white-space:nowrap}.st em::before{content:"· ";font-weight:400;color:var(--ink3)}
.st a b{color:var(--up)}.st a:hover b{text-decoration:underline;text-underline-offset:3px}
.tx{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px 28px;margin-top:14px}
.tx h4{margin-bottom:3px;font-size:12.5px;line-height:1.6;font-weight:600;color:var(--ink3)}.tx .me h4{color:var(--up)}
.tx p{font-size:13.5px;line-height:1.7;color:var(--body);text-wrap:pretty;overflow-wrap:anywhere}
.shots{display:grid;grid-template-columns:repeat(3,98px);gap:9px;align-content:start}
.shot{display:block;cursor:zoom-in;border-radius:10px}
.im{position:relative;display:block;aspect-ratio:1290/2796;border-radius:10px;overflow:hidden;background:#e9e6dd;box-shadow:0 0 0 1px rgba(18,18,17,.08),0 4px 14px rgba(18,18,17,.07);transition:transform .2s var(--ease),box-shadow .2s}
.im img{object-position:top}.shot:hover .im{transform:translateY(-2px);box-shadow:0 0 0 1px rgba(18,18,17,.12),0 14px 28px -12px rgba(18,18,17,.3)}
.big .app{grid-template-columns:minmax(0,1fr)}.big .shots{grid-template-columns:repeat(3,minmax(0,250px));gap:14px}.big .im{border-radius:14px}
.only .app:not(.on),.only .set:not(.has),.only .set:not(.some) .apps,.only .sets>.apps:not(.some){display:none}
.empty{display:none;flex-direction:column;align-items:center;gap:14px;padding:56px 20px;border:1px dashed var(--line-hi);border-radius:18px;font-size:13.5px;line-height:1.6;color:var(--ink2);text-align:center}
.only.nothing .empty{display:flex}
.ft{margin-top:36px;padding-top:16px;border-top:1px solid var(--line);font-size:12.5px;line-height:1.7;color:var(--ink3)}.ft p{text-wrap:pretty}

.bar{position:fixed;left:50%;bottom:calc(16px + env(safe-area-inset-bottom));z-index:80;width:min(800px,calc(100vw - 32px));transform:translateX(-50%);border-radius:24px;background:rgba(255,255,255,.97);-webkit-backdrop-filter:blur(22px) saturate(160%);backdrop-filter:blur(22px) saturate(160%);border:1px solid var(--glass-line);box-shadow:0 26px 64px -20px rgba(18,18,17,.42),0 2px 10px -2px rgba(18,18,17,.1);transition:width .3s var(--ease)}
.bar.idle{width:min(640px,calc(100vw - 32px))}
.fold{display:grid;grid-template-rows:0fr;visibility:hidden;transition:grid-template-rows .3s var(--ease),visibility 0s .3s}.fold>*{min-height:0;overflow:hidden}
.bar.idle .f-idle,.bar:not(.idle) .f-main,.bar.pre:not(.idle) .f-pre{grid-template-rows:1fr;visibility:visible;transition:grid-template-rows .3s var(--ease)}
.b-idle{padding:15px 20px;font-size:13px;line-height:1.55;color:var(--ink2);text-align:center;text-wrap:balance}.b-idle b{font-weight:600;color:var(--ink);white-space:nowrap}
.b-main{display:grid;grid-template-columns:minmax(0,1fr);gap:9px;padding:11px 11px 11px 18px}
.b-sel{display:flex;align-items:center;gap:8px;min-width:0;font-size:13px}.b-lb{flex:none;font-size:13px;color:var(--ink3);white-space:nowrap}
.chips{flex:1;min-width:0;display:flex;flex-wrap:wrap;gap:6px;max-height:66px;overflow:auto;scrollbar-width:none}.chips::-webkit-scrollbar{display:none}
.chip{display:inline-flex;align-items:center;gap:6px;height:30px;max-width:260px;padding:0 5px 0 11px;border-radius:999px;background:var(--fill);box-shadow:inset 0 0 0 1px var(--line);font-size:13px;font-weight:600;white-space:nowrap}
.chip.d{background:var(--up-bg);color:var(--up);box-shadow:none}.chip span{overflow:hidden;text-overflow:ellipsis}
.chip button{flex:none;display:grid;place-items:center;width:20px;height:20px;border-radius:50%;color:var(--ink3)}.chip button:hover{background:var(--fill-2);color:var(--ink)}.chip button svg{width:11px;height:11px}
.mini{flex:none;height:28px;padding:0 9px;border-radius:8px;font-size:12px;font-weight:600;color:var(--ink2);white-space:nowrap}.mini:hover{background:var(--fill-2);color:var(--ink)}
.acts{display:flex;align-items:center;gap:8px}
.seg{flex:none;display:inline-flex;padding:3px;border-radius:999px;background:var(--fill-2)}
.seg button{height:32px;padding:0 13px;border-radius:999px;font-size:13px;font-weight:500;color:var(--ink2);white-space:nowrap;transition:background .15s}.seg button code{margin-left:5px;font:500 11.5px/1 var(--mono);color:var(--ink3)}
.seg button[aria-pressed="true"]{background:var(--card);color:var(--ink);font-weight:600;box-shadow:0 1px 4px rgba(18,18,17,.14)}
.go{display:flex;align-items:center;gap:8px}
.go input{flex:1;min-width:0;height:40px;padding:0 14px;border:0;border-radius:999px;background:var(--fill);box-shadow:inset 0 0 0 1px transparent;outline:none;font-size:13.5px;transition:box-shadow .15s,background .15s}
.go input::placeholder{color:var(--ink3)}.go input:focus{background:var(--card);box-shadow:inset 0 0 0 1.5px var(--up)}.go .btn{height:40px;padding:0 18px}
.eye{flex:none;display:grid;place-items:center;width:40px;height:40px;border-radius:50%;color:var(--ink2);box-shadow:inset 0 0 0 1px var(--line);transition:.18s}.eye:hover,.eye[aria-expanded="true"]{color:var(--ink);background:var(--fill);box-shadow:inset 0 0 0 1px var(--line-hi)}.eye svg{width:17px;height:17px}
.f-pre pre{max-height:min(40vh,340px);overflow:auto;padding:16px 18px 14px;border-bottom:1px solid var(--line);font:400 13px/1.7 var(--sans);color:var(--body);white-space:pre-wrap;overflow-wrap:anywhere}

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

.lb{inset:0;width:100vw;height:100dvh;background:var(--stage)}.lb[open]{display:flex;flex-direction:column}
.lb-top{flex:none;display:flex;align-items:center;gap:10px;padding:12px 20px}.lb-top .ico{width:36px;height:36px}
.lb-n{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:14px;font-weight:650}
.lb-stage{position:relative;flex:1;min-height:0;overflow:hidden;touch-action:pan-y}
.lb-track{--g:26px;position:absolute;top:6px;bottom:6px;left:50%;display:flex;align-items:center;gap:var(--g);transition:transform .34s var(--ease)}
.lb-it{position:relative;flex:none;height:min(100%,calc(78vw*2796/1290));aspect-ratio:1290/2796;border-radius:22px;overflow:hidden;background:#e9e6dd;box-shadow:0 0 0 1px rgba(18,18,17,.1),0 24px 50px -28px rgba(18,18,17,.45);opacity:.34;transition:opacity .25s}
.lb-it.cur{opacity:1;cursor:default}.lb-it img{display:block;width:100%;height:100%;object-fit:contain;-webkit-user-drag:none;user-select:none}.lb-it.bad::after{font-size:14px}
.nav{position:absolute;top:50%;z-index:2;display:grid;place-items:center;width:44px;height:44px;margin-top:-22px;border-radius:50%;background:var(--card);box-shadow:0 0 0 1px var(--line),0 8px 22px -8px rgba(18,18,17,.35)}
.nav svg{width:17px;height:17px}.nav:disabled{opacity:0;pointer-events:none}.nav.p{left:calc(50% - var(--hw,190px) - 70px)}.nav.n{right:calc(50% - var(--hw,190px) - 70px)}
.lb-cnt{flex:none;padding:8px 20px calc(16px + env(safe-area-inset-bottom));text-align:center;font:500 12px/1.4 var(--mono);color:var(--ink3)}
.toast{position:fixed;left:50%;bottom:var(--tb,142px);z-index:200;display:flex;align-items:center;gap:10px;width:max-content;max-width:calc(100vw - 32px);padding:9px 16px 9px 10px;border-radius:999px;background:rgba(18,18,17,.94);color:#fff;font-size:13px;font-weight:600;line-height:1.45;box-shadow:0 24px 60px -16px rgba(0,0,0,.55);transform:translate(-50%,24px) scale(.96);opacity:0;pointer-events:none;transition:transform .3s var(--ease),opacity .2s}
.toast.on{transform:translate(-50%,0);opacity:1}.toast i{flex:none;display:grid;place-items:center;width:24px;height:24px;border-radius:50%;background:#fff;color:#121211}.toast svg{width:12px;height:12px}

@media(max-width:1100px){.tx{grid-template-columns:minmax(0,1fr)}}
@media(max-width:860px){
  .wrap{padding:10px 16px 230px}.hd{flex-wrap:wrap;gap:12px;padding:8px 0 16px}.hd-t{flex-basis:100%}.hd-r{width:100%;flex-wrap:wrap}.hbtn{flex:1 1 auto;padding:0 10px}
  .cp{grid-template-columns:minmax(0,1fr);gap:16px}
  .app{grid-template-columns:minmax(0,1fr)}.shots{grid-template-columns:repeat(3,minmax(0,98px))}
  .big .shots{display:flex;gap:10px;margin:0 -14px;padding:2px 14px 10px;overflow-x:auto;scroll-snap-type:x proximity;scroll-padding-left:14px;scrollbar-width:none}.big .shot{flex:none;width:210px;scroll-snap-align:start}
}
@media(max-width:620px){
  .hd h1{font-size:23px}.hd p{font-size:12.5px}.hbtn{gap:5px;font-size:12.5px}.cp{padding:14px}
  .set-h{flex-wrap:wrap;gap:8px 12px;padding:14px}.set-t{display:contents}.set-t h2{flex:1;min-width:0;line-height:1.45;margin-top:3px}.set-t p{flex-basis:100%}.set-h .btn{width:100%}
  .apps{padding:8px;gap:8px}.app{padding:14px;gap:12px}
  .app-h{flex-wrap:wrap;gap:10px 12px}.ico{width:48px;height:48px}.app-t{display:contents}.nm{flex:1;min-width:0}.app-t p{flex-basis:100%;margin:0}.app-t p b{display:block}.app-h .btn{order:3;width:100%}
  .st{grid-template-columns:repeat(2,minmax(0,1fr))}.st>:nth-child(3){padding-left:0;border-left:0}.st>:nth-child(n+3){border-top:1px solid var(--line)}.st em{display:block}.st em::before{content:none}
  .bar,.bar.idle{width:calc(100vw - 20px);bottom:calc(10px + env(safe-area-inset-bottom));border-radius:22px}
  .b-idle{padding:12px 16px}.b-main{gap:8px;padding:10px 12px 12px}.chips{flex-wrap:nowrap}.chip{flex:none;height:28px;max-width:200px;font-size:12.5px;padding-left:9px}
  .b-lb.s,.seg code{display:none}.acts .seg{flex:1}.seg button{flex:1;padding:0 4px;height:30px}
  .go input{font-size:16px;height:44px}.go .btn{height:44px;padding:0 14px}.eye{width:36px;height:36px}
  .pv{width:100vw;max-height:none;height:calc(100dvh - 28px);margin:28px 0 0;border-radius:24px 24px 0 0}.pv-h{padding-left:16px}.pv-b{padding:0 14px 16px}
  .x{display:none}td{padding-left:10px}td .btn{width:30px;padding:0;font-size:0;gap:0}
  .lb-top{padding:10px 12px 6px}.lb-track{--g:12px}.lb-it{border-radius:18px}.nav{display:none}
}
@media(prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}html{scroll-behavior:auto}}
"""
# an image that does not load shows the text of its box instead; this has to run before the first image
GUARD = "addEventListener('error',function(e){var t=e.target;if(t&&t.tagName==='IMG')t.parentNode.classList.add('bad')},true)"
JS = r"""
(function () {
  'use strict';
  var doc = document, root = doc.documentElement, D = JSON.parse(doc.getElementById('board-data').textContent), T = D.words;
  var KEY = 'stringers-early-birds:' + D.key, S = { apps: [], dirs: [], next: 'teardown', note: '' }, only = false, L = null, tm;
  function $(id) { return doc.getElementById(id); }
  function all(q, el) { return Array.prototype.slice.call((el || doc).querySelectorAll(q)); }
  function fill(text, map) { return text.replace(/%([a-z])/g, function (m, k) { return k in map ? map[k] : m; }); }
  function list(v, known) { return Array.isArray(v) ? v.filter(function (x, i) { return typeof x === 'string' && Object.prototype.hasOwnProperty.call(known, x) && v.indexOf(x) === i; }) : []; }
  try {
    var old = JSON.parse(localStorage.getItem(KEY) || '{}');
    S.apps = list(old.apps, D.apps); S.dirs = list(old.dirs, D.dirs);
    if (['teardown', 'validate', 'more'].indexOf(old.next) >= 0) S.next = old.next;
    if (typeof old.note === 'string') S.note = old.note;
  } catch (e) {}
  function save() { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) {} }

  /* ---- the instruction */
  function prompt() {
    var out = [T.head.replace('%s', function () { return D.title; }).replace('%s', function () { return D.asof; })], ask = T[S.next];
    if (S.next === 'teardown') ask += T.gap + (S.apps.length > 1 ? T.teardown_many : S.apps.length ? '' : T.teardown_dir);
    out.push(ask.trim());
    if (S.apps.length) out.push(T.apps + '\n' + S.apps.map(function (id, i) {
      var a = D.apps[id], d = D.dirs[a.dir];
      return fill(d ? T.app : T.app_flat, { n: i + 1, s: a.name, d: d ? (d.tag + ' ' + d.title).trim() : '', h: a.hook }) + (S.next === 'more' ? '' : '\n' + T.cut + a.cut) + '\n   ' + a.page;
    }).join('\n'));
    if (S.dirs.length) out.push(T.dirs + '\n' + S.dirs.map(function (k) {
      var d = D.dirs[k];
      return fill(T.dir, { t: d.tag, s: d.title }) + (S.next === 'more' ? '' : T.has + d.ids.map(function (id) { return fill(T.id, { s: D.apps[id].name, i: id }); }).join(T.comma));
    }).join('\n'));
    if (S.next === 'more') out.push(T.skip + Object.keys(D.apps).join(','));
    if (S.note.trim()) out.push(T.note + S.note.trim());
    return out.join('\n\n');
  }

  /* ---- show the state */
  function chip(kind, key, text) {
    var c = doc.createElement('span'), t = doc.createElement('span'), b = doc.createElement('button');
    c.className = 'chip' + (kind === 'dir' ? ' d' : ''); t.textContent = text; t.dir = 'auto'; b.type = 'button'; b.setAttribute('data-' + kind, key); b.setAttribute('data-off', '');
    b.setAttribute('aria-label', T.remove.replace('%s', function () { return text; })); b.innerHTML = '<svg><use href="#i-x"/></svg>'; c.append(t, b); return c;
  }
  function sync() {
    var n = S.apps.length + S.dirs.length;
    all('[data-app]:not([data-off])').forEach(function (b) { b.setAttribute('aria-pressed', S.apps.indexOf(b.dataset.app) >= 0); });
    all('[data-dir]:not([data-off])').forEach(function (b) { b.setAttribute('aria-pressed', S.dirs.indexOf(b.dataset.dir) >= 0); });
    all('.app').forEach(function (c) { c.classList.toggle('on', S.apps.indexOf(c.dataset.id) >= 0); });
    all('.set,.sets>.apps').forEach(function (s) {
      var some = !!s.querySelector('.app.on'), on = S.dirs.indexOf(s.dataset.key) >= 0;
      s.classList.toggle('on', on); s.classList.toggle('some', some); s.classList.toggle('has', some || on);
    });
    root.classList.toggle('only', only); root.classList.toggle('nothing', !n);
    $('only').setAttribute('aria-pressed', only); $('count').textContent = n ? ' ' + n : '';
    all('[data-next]').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.next === S.next); });
    if (n) $('chips').replaceChildren.apply($('chips'), S.dirs.map(function (k) { return chip('dir', k, D.dirs[k].tag + ' ' + D.dirs[k].title); }).concat(S.apps.map(function (id) { return chip('app', id, D.apps[id].name); })));
    if (!n) see(false);
    $('bar').classList.toggle('idle', !n);
    $('pre').textContent = n ? prompt() : '';
  }
  function see(on) { $('bar').classList.toggle('pre', on); $('eye').setAttribute('aria-expanded', on); }
  function flip(arr, x) { var i = arr.indexOf(x); if (i < 0) arr.push(x); else arr.splice(i, 1); save(); sync(); }
  function showAll() { only = false; sync(); }
  function toast(text) {
    root.style.setProperty('--tb', $('bar').offsetHeight + 28 + 'px'); $('toast-t').textContent = text; $('toast').classList.add('on');
    clearTimeout(tm); tm = setTimeout(function () { $('toast').classList.remove('on'); }, 2600);
  }
  function copy(text) {
    function byHand() {
      var ta = doc.createElement('textarea'), ok = false;
      ta.value = text; ta.setAttribute('readonly', ''); ta.style.cssText = 'position:fixed;top:0;left:0;opacity:0'; doc.body.appendChild(ta); ta.select();
      try { ok = doc.execCommand('copy'); } catch (e) {}
      ta.remove(); return ok ? Promise.resolve() : Promise.reject(new Error('copy'));
    }
    return navigator.clipboard && window.isSecureContext ? navigator.clipboard.writeText(text).catch(byHand) : byHand();
  }

  /* ---- dialogs */
  function open(d) { d.showModal(); root.classList.add('lock'); }
  all('dialog').forEach(function (d) {
    d.addEventListener('close', function () { if (d.open) return; root.classList.remove('lock'); if (d.id === 'lb') { L = null; $('track').replaceChildren(); } });
    d.addEventListener('click', function (e) { if (e.target === d) d.close(); });
  });
  function lightbox(card, at) {
    var pick = $('lb-pick'), ico = card.querySelector('.ico').cloneNode(true);
    L = { at: at, n: 0 }; pick.dataset.app = card.dataset.id; $('lb-n').textContent = D.apps[card.dataset.id].name;
    $('lb-ico').replaceChildren(ico);
    $('track').replaceChildren.apply($('track'), all('.shot img', card).map(function (img, i) {
      var it = doc.createElement('div'), im = doc.createElement('img');
      it.className = 'lb-it'; it.dataset.go = i; it.dataset.t = img.parentNode.dataset.t; im.alt = ''; im.referrerPolicy = 'no-referrer'; it.append(im); im.src = img.src; return it;
    }));
    L.n = $('track').children.length; sync(); $('track').style.transition = 'none'; open($('lb')); go(at); void $('track').offsetWidth; $('track').style.transition = '';
  }
  function go(i) {
    if (!L) return;
    L.at = Math.max(0, Math.min(L.n - 1, i));
    var items = all('.lb-it', $('track')), w = items[0].offsetWidth, gap = parseFloat(getComputedStyle($('track')).columnGap) || 0;
    items.forEach(function (it, k) { it.classList.toggle('cur', k === L.at); });
    $('track').style.transform = 'translateX(' + -(L.at * (w + gap) + w / 2) + 'px)'; $('stage').style.setProperty('--hw', w / 2 + 'px');
    $('prev').disabled = L.at === 0; $('next').disabled = L.at === L.n - 1; $('lb-cnt').textContent = (L.at + 1) + ' / ' + L.n;
  }
  addEventListener('resize', function () { if (L) { $('track').style.transition = 'none'; go(L.at); void $('track').offsetWidth; $('track').style.transition = ''; } });
  var x0 = null, swiped = false;
  $('stage').addEventListener('touchstart', function (e) { x0 = e.touches.length === 1 ? e.touches[0].clientX : null; swiped = false; }, { passive: true });
  $('stage').addEventListener('touchend', function (e) { if (x0 === null || !L) return; var dx = e.changedTouches[0].clientX - x0; x0 = null; if (Math.abs(dx) > 40) { swiped = true; go(L.at + (dx < 0 ? 1 : -1)); } });

  /* ---- events */
  doc.addEventListener('click', function (e) {
    var t = e.target.closest('button,a,[data-go],.lb-stage'), d = t && t.dataset;
    if (!t) return;
    if (d.app) flip(S.apps, d.app);
    else if (d.dir) flip(S.dirs, d.dir);
    else if (d.next) { S.next = d.next; save(); sync(); }
    else if (d.shot) lightbox(t.closest('.app'), +d.shot);
    else if (d.go) { if (!swiped) go(+d.go); }
    else if (t.id === 'stage') { if (!swiped) $('lb').close(); }
    else if (t.id === 'prev') go(L.at - 1);
    else if (t.id === 'next') go(L.at + 1);
    else if ('close' in d) t.closest('dialog').close();
    else if (t.id === 'overview') open($('table'));
    else if (t.id === 'only') { only = !only; sync(); if (only) $('sets').scrollIntoView({ block: 'start' }); }
    else if ('all' in d) showAll();
    else if (t.id === 'size') { var big = root.classList.toggle('big'); t.setAttribute('aria-pressed', big); $('size-t').textContent = big ? D.small : D.big; }
    else if (d.jump) { if (t.closest('dialog')) t.closest('dialog').close(); showAll(); $(d.jump).scrollIntoView({ block: 'start' }); e.preventDefault(); }
    else if (t.id === 'clear') { S.apps = []; S.dirs = []; save(); sync(); }
    else if (t.id === 'eye') see(!$('bar').classList.contains('pre'));
    else if (t.id === 'copy') copy(prompt()).then(function () { toast(T.copied); }, function () { see(true); toast(T.failed); });
  });
  doc.addEventListener('keydown', function (e) {
    if (!L) return;
    if (e.key === 'ArrowRight') { e.preventDefault(); go(L.at + 1); } else if (e.key === 'ArrowLeft') { e.preventDefault(); go(L.at - 1); }
  });
  $('note').value = S.note;
  $('note').addEventListener('input', function () { S.note = this.value; save(); $('pre').textContent = prompt(); });
  $('bar').hidden = false; sync();
})();
"""


def die(message):
    print('early-birds-report.py: ' + message, file=sys.stderr)
    sys.exit(2)


def load(folder, name):
    try:
        with open(os.path.join(folder, name), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError) as exc:
        die('cannot read %s: %s' % (name, exc))


def store_id(value):
    """The id facts.json files an app under: a bare number for an iPhone app, the whole play_ key for an Android app."""
    return re.sub(r'^ios_(?=\d+$)', '', str(value))


def groups(picks):
    """The sections, or the older flat list as one section without a name."""
    return picks.get('sections') or [{'picks': picks.get('picks') or []}]


def check(picks, facts):
    wrong, seen = [], set()
    chosen = [p for g in groups(picks) for p in g.get('picks') or []]
    if not 1 <= len(chosen) <= MOST:
        wrong.append('picks: 1 to %d entries' % MOST)
    for i, g in enumerate(picks.get('sections') or [], 1):
        needed = ('why', 'picks') if g.get('kind') in TRIO else ('title', 'why', 'picks')          # the three groups have a name of their own
        wrong += ['section %d: "%s" is missing' % (i, k) for k in needed if not (g.get(k) if k == 'picks' else str(g.get(k) or '').strip())]
        if g.get('kind', 'direction') not in TRIO + ('direction',):
            wrong.append('section %d: kind is "fit", "cross" or "early"' % i)
    for key in ('title', 'summary'):
        if not isinstance(picks.get(key), str) or not picks[key].strip():
            wrong.append('%s: missing text' % key)
    for i, p in enumerate(chosen, 1):
        wrong += ['pick %d: "%s" is missing' % (i, k) for k in FIELDS if not str(p.get(k) or '').strip()]
        app_id = store_id(p.get('id'))
        if app_id not in facts['apps']:
            wrong.append('pick %d: id %s is not in facts.json, run early-birds.py --check with it' % (i, p.get('id')))
        if app_id in seen:
            wrong.append('id %s appears twice' % p.get('id'))
        seen.add(app_id)
    if wrong:
        die('picks.json needs fixing:\n- ' + '\n- '.join(wrong))


def e(text):
    return html.escape(str(text), quote=True)


def safe(url):
    return e(url) if str(url).startswith('https://') else ''


def money(v):
    return '$%d' % v if v < 1000 else '$%.1fK' % (v / 1000) if v < 9950 else '$%dK' % round(v / 1000)


def short(name):
    return re.split(r' [-–—|] |: ', name)[0].strip()


def single(text):
    return re.sub(r'^1 (\w+)s$', r'1 \1', text)


def icon(name):
    return '<svg aria-hidden="true"><use href="#i-%s"/></svg>' % name


def build(picks, facts):
    """The whole page as text."""
    lang = 'zh' if str(picks.get('lang', 'zh')).startswith('zh') else 'en'
    w = WORDS[lang]
    grouped = bool(picks.get('sections'))
    follow = any(g.get('kind', 'direction') == 'direction' for g in picks.get('sections') or [])        # only a direction can be followed
    asof = facts['asof']
    data = {'apps': {}, 'dirs': {}}
    count = dict.fromkeys(('direction',) + TRIO, 0)

    def image(url, css, text, lazy=True):
        """A box with the picture in it; without one, or when it fails, the box shows its text."""
        url = safe(url or '')
        return '<span class="%s%s" data-t="%s">%s</span>' % (css, '' if url else ' bad', e(text), '<img src="%s" alt=""%s decoding="async" referrerpolicy="no-referrer">' % (url, ' loading="lazy"' if lazy else '') if url else '')

    def face(a):
        return image(a.get('icon'), 'ico', short(a['name'])[:1])

    def toggle(kind, key, off, on):
        return '<button type="button" class="btn line" data-%s="%s" aria-pressed="false"><span class="a">%s%s</span><span class="b">%s%s</span></button>' % (kind, e(key), icon('plus'), e(off), icon('check'), e(on))

    def cash(a):
        """(text, is it a figure). No figure: off the grossing charts, or (thin) an estimate that hardly any rating backs."""
        return (money(a['revenue']), True) if a.get('revenue') else (w['thin'] if a.get('thin') else w['off'], False)

    def age(a):
        return w['days'] % a['days'] if a['days'] <= 180 else w['months'] % round(a['days'] / 30.4)

    def store(key, a):
        """(platform, store) of an app; boards made before Android could be checked have iPhone apps only."""
        return STORES['play' if a.get('store') == 'play' or key.startswith('play_') else 'ios']

    def cell(value, name, words=False, url='', tip=''):
        inner = '<b%s>%s</b><span>%s</span>' % (' class="w"' if words else '', e(value), name)
        return '<a href="%s" target="_blank" rel="noopener">%s</a>' % (url, inner) if url else '<div%s>%s</div>' % (' title="%s"' % e(tip) if tip else '', inner)

    def signals(key, p, a):
        figure, known = cash(a)
        tip = w['range'] % (money(a['lo']), money(a['hi'])) if known and a.get('lo') and a.get('hi') else ''
        fresh = ' <em>%s</em>' % e(w['fresh'] % format(a['rn'], ',')) if a.get('rn') else ''
        video = a.get('video') or {} if p.get('video', True) else {}         # "video": false when it does not show the app
        if safe(video.get('url') or '') and video.get('plays'):
            last = cell(format(video['plays'], ','), e(w['plays']) + ' ↗', url=safe(video['url']))
        elif a.get('stars'):
            last = cell('%.1f' % a['stars'], e(w['stars'] % store(key, a)[1]))
        else:
            last = cell(format(a['installs'], ','), e(w['installs'])) if a.get('installs') else cell(w['none'], e(w['stars'] % store(key, a)[1]), True)
        return '<div class="st">%s%s%s%s</div>' % (
            cell(figure, e(w['money']), not known, tip=tip), cell(format(a['ratings'], ',') if a.get('ratings') else w['none'], e(w['rated']) + fresh, not a.get('ratings')), cell(age(a), e(w['launched'] % a['launched'])), last)

    def page(key):
        return APP_PAGE + (key if key.startswith('play_') else 'ios_' + key)

    def badge(a):
        """A niche member has no score of its own: how many apps earn there stands in for it."""
        if a.get('score') is not None:
            return '<span class="tag pt" title="%s">%s</span>' % (e(w['points_tip']), e(w['points'] % a['score']))
        earning = (a.get('niche') or {}).get('earning')
        return '<span class="tag">%s</span>' % e(w['paid'] % earning) if earning else ''

    def card(n, p, a, early):
        name, key = short(a['name']), store_id(p['id'])
        parts = ((w['soft' if early else 'hard'], p['worth']), (w['craft'], p['fun']), (w['cut'], p['why'])) if grouped else ((w['worth'], p['worth']), (w['fun'], p['fun']), (w['why'], p['why']))
        shots = ''.join('<button type="button" class="shot" data-shot="%d" aria-label="%s">%s</button>' % (
            i, e(w['shot'].replace('%2$d', str(i + 1)).replace('%1$s', name) if '%1$s' in w['shot'] else w['shot'] % (name, i + 1)), image(url, 'im', w['broken']))
            for i, url in enumerate(u for u in (a.get('shots') or [])[:3] if safe(u)))
        link, (platform, shop) = safe(a.get('url') or ''), store(key, a)
        return ('<article class="app" id="app-%s" data-id="%s"><div class="app-h">%s<div class="app-t"><div class="nm"><i>%02d</i><h3><a href="%s" target="_blank" rel="noopener" title="%s"><bdi>%s</bdi></a></h3><span class="tag os">%s</span>%s%s%s</div>'
                '<p><b>%s</b>%s</p></div>%s</div><div class="app-b">%s<div class="tx">%s</div></div>%s</article>') % (
            e(key), e(key), face(a), n, e(page(key)), e(a['name']), e(name), platform, badge(a), '<span class="tag">%s</span>' % e(w['cross']) if p.get('cross') else '',
            '<a class="ext" href="%s" target="_blank" rel="noopener">%s ↗</a>' % (link, shop) if link else '', e(p['hook']), e(p['what']), toggle('app', key, w['pick'], w['picked']),
            signals(key, p, a), ''.join('<div%s><h4>%s</h4><p>%s</p></div>' % (' class="me"' if i == 2 else '', e(h), e(t)) for i, (h, t) in enumerate(parts)), '<div class="shots">%s</div>' % shots if shots else '')

    def line(key, p, a):
        figure, known = cash(a)
        return ('<tr><td><button type="button" class="who" data-jump="app-%s">%s<span><b><bdi>%s</bdi></b><small>%s</small></span></button></td><td><b>%s</b></td><td>%s</td><td class="x">%s%s</td><td class="x">%s</td><td>%s</td></tr>' % (
            e(key), face(a), e(short(a['name'])), e(p['hook']), '–' if a.get('score') is None else e(a['score']), '<b>%s</b>' % e(figure) if known else '<small>%s</small>' % e(figure),
            format(a.get('ratings') or 0, ','), ' <small>+%s</small>' % format(a['rn'], ',') if a.get('rn') else '', e(age(a)), toggle('app', key, w['pick'], w['picked'])))

    sets, rows, jumps, n = [], [], [], 0
    for at, g in enumerate(groups(picks), 1):
        kind, key, cards = g.get('kind', 'direction'), 'd%d' % at, []
        early, title = kind == 'early', str(g.get('title') or '').strip() or w.get(kind + '_t', '')
        count[kind] += 1
        if not follow:
            tag = single(w['apps_n'] % len(g['picks']))              # the three groups: how many are in it
        else:
            tag = '#%d' % count[kind] if kind != 'early' else w['radar'] + (' %d' % count[kind] if count[kind] > 1 else '')
        if grouped:
            data['dirs'][key] = {'tag': tag if follow else '', 'title': title, 'ids': [store_id(p['id']) for p in g['picks']]}
            jumps.append('<a href="#%s" data-jump="%s"><b>%s</b>%s</a>' % (key, key, e(tag), e(title)))
            rows.append('<tr><th colspan="6"><b>%s</b>%s</th></tr>' % (e(tag), e(title)))
        for p in g['picks']:
            n += 1
            app_id = store_id(p['id'])
            a = facts['apps'][app_id]
            data['apps'][app_id] = {'name': short(a['name']), 'hook': p['hook'], 'cut': p['why'], 'dir': key if grouped else '', 'page': page(app_id)}
            cards.append(card(n, p, a, early))
            rows.append(line(app_id, p, a))
        body = '<div class="apps">%s</div>' % ''.join(cards)
        sets.append('<section class="set" id="%s" data-key="%s"><div class="set-h"><span class="no">%s</span><div class="set-t"><h2>%s</h2><p>%s</p></div>%s</div>%s</section>' % (
            key, key, e(tag), e(title), e(g['why']), toggle('dir', key, w['follow'], w['followed']) if kind == 'direction' else '', body) if grouped else body)

    size = {k: sum(len(g['picks']) for g in groups(picks) if g.get('kind') == k) for k in TRIO}
    young, proven = size['early'], n - sum(size.values())
    facts_line = [w['dirs'] % count['direction']] if grouped and count['direction'] else []
    facts_line += [' + '.join(w[k] % v for k, v in (('fit_n', size['fit']), ('cross_n', size['cross']), ('proven', proven), ('early_n', young)) if v) if grouped else w['apps_n'] % n, asof]
    you = [x for x in picks.get('you') or [] if str(x).strip()]
    data.update(title=picks['title'], asof=asof, lang=lang, words=SCRIPT_WORDS[lang], big=w['big'], small=w['small'],
                key=hashlib.sha256('|'.join([asof, picks['title']] + list(data['apps'])).encode('utf-8')).hexdigest()[:12])
    steps = ''.join('<button type="button" data-next="%s" aria-pressed="false">%s%s</button>' % (k, e(w[k]), '<code>/%s</code>' % k if k != 'more' else '') for k in ('teardown', 'validate', 'more'))
    close = '<button type="button" class="ib" data-close aria-label="%s">%s</button>' % (e(w['close']), icon('x'))
    out = [
        '<!doctype html>\n<html lang="%s"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>%s · Stringers %s</title>' % (w['lang'], e(picks['title']), e(w['board'])),
        '<meta name="robots" content="noindex,nofollow"><meta name="color-scheme" content="light"><meta name="theme-color" content="#faf9f5"><link rel="icon" href="data:image/svg+xml,%s">' % e(
            LOGO.replace('<svg class="logo"', '<svg xmlns="http://www.w3.org/2000/svg"').replace('#', '%23').replace('"', "'")),
        '<style>%s</style><script>%s</script></head><body>' % (CSS, GUARD),
        '<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>%s</defs></svg>' % ''.join('<symbol id="i-%s" viewBox="0 0 16 16">%s</symbol>' % i for i in ICONS.items()),
        '<main class="wrap"><div class="top"><a class="brand" href="%s" target="_blank" rel="noopener">%s<b>Stringers</b><em>·</em><span>%s</span></a><span class="asof">%s</span></div>' % (w['home'], LOGO, e(w['board']), e(w['asof'] % asof)),
        '<header class="hd"><div class="hd-t"><h1>%s</h1><p>%s</p></div><div class="hd-r"><button type="button" class="hbtn" id="overview" aria-haspopup="dialog">%s%s</button>' % (
            e(picks['title']), ''.join('<span>%s</span>' % e(single(x)) for x in facts_line), icon('list'), e(w['overview'])),
        '<button type="button" class="hbtn" id="only" aria-pressed="false">%s<span>%s<span id="count"></span></span></button><button type="button" class="hbtn" id="size" aria-pressed="false">%s<span id="size-t">%s</span></button></div></header>' % (
            icon('check'), e(w['only']), icon('grid'), e(w['big'])),
        '<section class="cp%s">%s<div><h2>%s</h2><p>%s</p>%s</div></section>' % (
            '' if you else ' one', '<div><h2>%s</h2><ul>%s</ul></div>' % (e(w['you']), ''.join('<li>%s</li>' % e(x) for x in you)) if you else '', e(w['first']), e(picks['summary']), '<div class="jump">%s</div>' % ''.join(jumps) if jumps else ''),
        '<div class="sets" id="sets">%s<div class="empty"><span>%s</span><button type="button" class="btn line" data-all>%s</button></div></div>' % (''.join(sets), e(w['empty']), e(w['all'])),
        '<footer class="ft"><p>%s</p><p>%s</p></footer></main>' % (e(w['foot'] % asof), e(w['rights'])),
        '<div class="bar idle" id="bar" role="region" aria-label="%s" hidden><div class="fold f-idle"><div><p class="b-idle">%s</p></div></div><div class="fold f-pre"><div><pre id="pre" tabindex="0"></pre></div></div>' % (e(w['copy']), w['idle' if follow else 'idle_trio']),
        '<div class="fold f-main"><div><div class="b-main"><div class="b-sel"><span class="b-lb s">%s</span><div class="chips" id="chips"></div><button type="button" class="mini" id="clear">%s</button></div>' % (e(w['chosen']), e(w['clear'])),
        '<div class="acts"><span class="b-lb s">%s</span><div class="seg" role="group" aria-label="%s">%s</div></div>' % (e(w['next_step']), e(w['next_step']), steps),
        '<div class="go"><input id="note" type="text" maxlength="300" autocomplete="off" placeholder="%s" aria-label="%s"><button type="button" class="eye" id="eye" aria-expanded="false" aria-label="%s" title="%s">%s</button><button type="button" class="btn pri" id="copy">%s%s</button></div></div></div></div></div>' % (
            e(w['note']), e(w['note']), e(w['see']), e(w['see']), icon('eye'), icon('copy'), e(w['copy'])),
        '<dialog class="pv" id="table" aria-label="%s"><div class="pv-h"><h2>%s</h2>%s</div><div class="pv-b"><table><thead><tr><th>%s</th><th>%s</th><th>%s</th><th class="x">%s</th><th class="x">%s</th><th></th></tr></thead><tbody>%s</tbody></table></div></dialog>' % (
            e(w['overview']), e(w['overview']), close, e(w['app']), e(w['score']), e(w['money']), e(w['ratings']), e(w['age']), ''.join(rows)),
        '<dialog class="lb" id="lb" aria-labelledby="lb-n"><div class="lb-top"><span id="lb-ico"></span><div class="lb-n" id="lb-n" dir="auto"></div>%s%s</div>' % (toggle('app', '', w['pick'], w['picked']).replace('<button ', '<button id="lb-pick" ', 1), close),
        '<div class="lb-stage" id="stage"><div class="lb-track" id="track"></div><button type="button" class="nav p" id="prev" aria-label="%s">%s</button><button type="button" class="nav n" id="next" aria-label="%s">%s</button></div><div class="lb-cnt" id="lb-cnt" aria-live="polite"></div></dialog>' % (
            e(w['prev']), icon('prev'), e(w['next']), icon('next')),
        '<div class="toast" id="toast" role="status" aria-live="polite"><i>%s</i><span id="toast-t"></span></div>' % icon('check'),
        '<script type="application/json" id="board-data">%s</script><script>%s</script></body></html>\n' % (json.dumps(data, ensure_ascii=False).replace('<', '\\u003c'), JS),
    ]
    return ''.join(out)


def main():
    if len(sys.argv) != 2 or sys.argv[1].startswith('-'):
        die('usage: early-birds-report.py DIR')
    folder = os.path.abspath(sys.argv[1])
    picks, facts = load(folder, 'picks.json'), load(folder, 'facts.json')
    check(picks, facts)
    target = os.path.join(folder, 'report.html')
    with open(target, 'w', encoding='utf-8') as f:
        f.write(build(picks, facts))
    print('%d apps: %s' % (sum(len(g['picks']) for g in groups(picks)), target))
    print('open it in a browser: ' + ('open' if sys.platform == 'darwin' else 'start ""' if os.name == 'nt' else 'xdg-open') + ' "%s"' % target)


if __name__ == '__main__':
    main()
