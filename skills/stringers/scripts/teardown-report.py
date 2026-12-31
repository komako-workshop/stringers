#!/usr/bin/env python3
"""Turn a teardown into its board: one page, report.html, next to the pictures it shows.

    python3 teardown-report.py DIR [--no-open]        # reads DIR/teardown.json (written by the agent) and DIR/raw.json (by teardown.py)

Figures, screens, ads, videos, prices, threads and the niche come from raw.json, digs included; teardown.json holds the judgement. Its
texts are Markdown: headings, tables, lists, quotes, links. The chapters are the agent's own: "body", one text whose top headings are the
chapters, or "sections", a list of {"heading", "md"}. A line [[ads]] in a text puts that piece of evidence there (names: BLOCKS); pieces
nobody placed come together in a last chapter. A line [[fig: a.jpg, b.jpg | caption]] shows one to three saved pictures (paths from
DIR/evidence/), [[compare: left.jpg | title | right.jpg | title | caption]] sets two side by side, a code block "svg" is drawn as a chart. Styles, script and logo are inside the page, the pictures stay in DIR/evidence/:
to pass the board on, send the whole folder. The outline on the left is
read off the headings of the finished page: one line per entry, chapters fold. A quote is marked with where it was copied from; one that is in nothing saved is named on
the command line.
Standard library only; writes nothing but DIR/report.html, and opens it in the browser when there is a desktop
(not with --no-open, STRINGERS_NO_OPEN=1 or CI).
"""
import html
import importlib.util
import json
import os
import re
import sys
import urllib.parse
from xml.etree import ElementTree

HERE = os.path.dirname(os.path.abspath(__file__))


def sibling(name):
    """A script next to this one as a module: their names have hyphens."""
    spec = importlib.util.spec_from_file_location(re.sub(r'\W', '_', name[:-3]), os.path.join(HERE, name))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


base = sibling('early-birds-report.py')          # icons, logo and the small helpers of the other boards
kit = sibling('waves.py')                        # how money is written
e, icon = base.e, base.icon

BLOCKS = ('niche', 'portfolio', 'youtube', 'tiktok', 'ads', 'scripts', 'paywall', 'prices', 'store', 'pains', 'loves', 'threads')
PLACE = re.compile(r'(?m)^\s*\[\[(?!\s*(?:fig|compare)\s*[:：])([^\[\]]+)\]\]\s*$')            # a line with the name of a piece of evidence
BOUGHT = .3              # likes per 100 plays: a month below this with ten times the plays of the quietest one is marked as bought
OS = {'ios': 'iOS', 'play': 'Android'}
WORDS = {
    'zh': dict(
        lang='zh-CN', home='https://stringers.io/', board='App 拆解', asof='数据截至 %s', verdict='一句话判断', close='关闭', prev='上一张', next='下一张',
        overview='概览与结论', rest='更多证据', outline='目录', fold='收起目录', unfold='展开目录', open_all='全部展开', close_all='只看当前章', toggle='展开或收起这一章',
        revenue='%s 月估收', range='区间 %s–%s', ceiling='收入上限，不是收入', stars='评分', ratings='%s 个评分', age='上架', days='%s 天', since='%s 首发', grow='近 30 天增速', grow_of=dict(ios='近 30 天评分数增速', play='近 30 天安装量增速'), grow_by='iOS 按评分数，Android 按安装量', week='近 7 天新增%s %s', installs='安装', rated='评分', running='Meta 在投广告', page_of='主页「%s」', score='赛道跟进分', score_of='满分 100', chart='美国畅销总榜', charted='%s 国在榜',
        niche='所在赛道', niche_line='%d 家在做，%d 家赚到钱，近 3 个月新进 %d 家、其中 %d 家赚钱', entered='入场', month='月估收', this='本 App', both='双端', total='双端合计 %s', whole='%s 双端合计约 %s（%s）。', sides='「双端」指 iOS 和 Android 都有。每个金额只算它前面写的（或徽标上的）那个商店；没写「双端合计」的，另一端的收入没有算进来。', more='看整条赛道', portfolio='同一开发者的其他 App', alone='App Store 上这个开发者账号只有这一款 App。', n_ratings='%s 个评分',
        ads='正在投的 Meta 广告', ads_line='全球在投 %s 条，抽读 %d 条：%s', ads_more='去广告库看全部', ran='已投 %d 天', stopped='投了 %d 天，已停', versions='%d 个版本', leads='去往 %s', image='图片', video='视频', no_words='（素材里没有文案）',
        tiktok='TikTok：官方素材与达人视频', tt_own='官方号素材', tt_line='@%s，%s 粉丝', tt_creators='达人视频', tt_creators_line='%d 个账号，%d 个标了付费合作', tt_sum='共 %s 播放，整体点赞率 %s%%，%d / %d 条带投流标记', tt_note='投流标记来自 TikTok 自己。没有投放的视频，点赞率一般在 3%–10%。', us='其中美国 %s 条', ever='历史累计 %s 条', new30='抽读的 %d 条里 %d 条是近 30 天新上的', titles='出现最多的标题',
        youtube='YouTube Shorts 按月验真', yt_line='%s%s。最近 %d 条 Shorts，按发布月份汇总', yt_subs='，%s 订阅', yt_month='发布月份', yt_n='条数', yt_median='播放中位数', yt_rate='点赞率', yt_best='当月最高', bought='像买量', yt_note='「像买量」：点赞率低于 0.3%，播放中位数却是最冷清月份的 10 倍以上。这是推断，平台不公开自然与付费的拆分。', yt_cut='最早一个月只读到一部分。',
        scripts='逐字稿', scripts_line='点开看全文', hook='开头', threads='读过的社区讨论与评论区', threads_line='点开看高赞原话', ups='%s 赞', heat='%s 赞 · %s 评论', read_n='读了 %d 条', pains='痛点，按轻重排', loves='用户真正喜欢什么', found='%d 人觉得有用', open='打开原帖', plays='%s 播放', likes='点赞率 %s%%', comments='%s 评论', official='官方号', partner='付费合作', promoted='投流',
        flow='真机引导与付费墙', flow_line='%s 实拍，共 %d 屏，点开看大图', wall='付费墙', prices='App Store 内购价目', price_seen='付费墙上看到的：%s', shots='商店首图',
        pain_line='最近 %s 条 App Store 评论里，1–2 星有 %s 条（%s 起）', pain_play='另读了 Google Play 上最有用的 %d 条 1–2 星评论', gaps='公开数据看不到的', web='网页',
        foot='数据截至 %s。收入与下载是第三方估算，只看数量级；「≤」是没上畅销榜的 App 的收入上限，不算收入。广告、视频和讨论是当天读到的样本。', rights='截图、图标、广告和视频封面版权归各自的所有者。'),
    'en': dict(
        lang='en', home='https://stringers.io/en/', board='App Teardown', asof='Data as of %s', verdict='Bottom line', close='Close', prev='Previous', next='Next',
        overview='Overview and verdict', rest='More evidence', outline='Outline', fold='Hide the outline', unfold='Show the outline', open_all='Expand all', close_all='Only the current chapter', toggle='Expand or collapse this chapter',
        revenue='%s, est. a month', range='range %s–%s', ceiling='a ceiling, not income', stars='Rating', ratings='%s ratings', age='On sale for', days='%s days', since='since %s', grow='Growth, 30 days', grow_of=dict(ios='Rating count growth, 30 days', play='Install growth, 30 days'), grow_by='iOS by ratings, Android by installs', week='%s new %s in 7 days', installs='installs', rated='ratings', running='Meta ads running', page_of='page “%s”', score='Niche score', score_of='out of 100', chart='US top grossing', charted='charting in %s countries',
        niche='Its niche', niche_line='%d apps, %d of them earning; %d new in 3 months, %d of those earning', entered='Entered', month='Est. a month', this='this app', both='Both', total='both stores %s', whole='%s takes about %s on both stores (%s). ', sides='“Both” means the app is on iOS and Android. A figure covers only the store named in front of it (or on its badge); where no total for both stores is given, what the other store brings in is not included.', more='See the whole niche', portfolio='Other apps by this developer', alone='This is the only app on its App Store account.', n_ratings='%s ratings',
        ads='Meta ads running now', ads_line='%s running worldwide, %d of them read: %s', ads_more='Open the ad library', ran='%d days', stopped='%d days, stopped', versions='%d versions', leads='leads to %s', image='image', video='video', no_words='(no text in the ad)',
        tiktok='TikTok: its own clips and those of creators', tt_own='Its own account', tt_line='@%s, %s followers', tt_creators='Creators', tt_creators_line='%d accounts, %d marked as paid partnership', tt_sum='%s plays in all, %s%% likes, %d of %d run as ads', tt_note='The ad mark is TikTok’s own. A video without money behind it usually gets 3–10% likes.', us='%s of them in the US', ever='%s ever run', new30='of %d read, %d started in the last 30 days', titles='Most frequent titles',
        youtube='YouTube Shorts, month by month', yt_line='%s%s. Its newest %d Shorts by the month they were posted', yt_subs=', %s subscribers', yt_month='Posted', yt_n='Shorts', yt_median='Median plays', yt_rate='Likes per play', yt_best='Most played', bought='looks bought', yt_note='“Looks bought”: under 0.3% likes with a median ten times that of the quietest month. An inference: YouTube does not split paid from organic plays.', yt_cut='The first month is cut off.',
        scripts='Transcripts', scripts_line='Open for the full text', hook='Opens with', threads='Threads and comments read', threads_line='Open for the top comments', ups='%s likes', heat='%s likes · %s comments', read_n='%d read', pains='Pain points, heaviest first', loves='What they really like', found='%d found this helpful', open='Open', plays='%s plays', likes='%s%% likes', comments='%s comments', official='official', partner='paid partnership', promoted='run as ad',
        flow='Onboarding and paywall on a real phone', flow_line='%s, %d screens, click to enlarge', wall='Paywall', prices='App Store in-app purchases', price_seen='Seen on the paywall: %s', shots='Store screenshots',
        pain_line='Of the last %s App Store reviews, %s have 1–2 stars (since %s)', pain_play='plus the %d most helpful 1–2 star reviews on Google Play', gaps='What public data cannot show', web='web',
        foot='Data as of %s. Revenue and downloads are third-party estimates: read the order of magnitude only. “≤” is the ceiling for an app that is not on the grossing charts, not income. Ads and videos are a sample read that day.', rights='Screenshots, icons, ads and video covers belong to their owners.'),
}
OWN_ICONS = {
    'list': '<path stroke-width="1.4" d="M2.500 4h11M5.500 8h8M5.500 12h8"/>',
    'chev': '<path stroke-width="1.4" d="M6.200 4.500 9.800 8l-3.600 3.500"/>',
    'open': '<path stroke-width="1.4" d="M4.800 5.800 8 2.700l3.200 3.100M4.800 10.200 8 13.300l3.200-3.100"/>',
    'close': '<path stroke-width="1.4" d="M4.800 2.700 8 5.800l3.200-3.100M4.800 13.300 8 10.200l3.200 3.100"/>',
}
CSS = """
/* Stringers paper: the family colours, page frame and top bar shared by the three versions */
:root{color-scheme:light;--bg:#fbfaf7;--card:#fff;--soft:#f4f1ea;--ink:#181715;--ink2:#5c5953;--ink3:#8c8880;--nav-ink:#747067;--hair:#eeeae1;--edge:#e9e5db;--line:#dedacf;--go:#166534;--go-bg:#f0f7f2;--red:#b23a2e;--red-bg:#fbefeb;
--lift:0 6px 20px rgba(24,23,21,.06);--sans:-apple-system,BlinkMacSystemFont,"PingFang SC","Helvetica Neue","Noto Sans SC","Noto Sans CJK SC",Inter,"Segoe UI","Microsoft YaHei",sans-serif;--ease:cubic-bezier(.3,.7,.2,1);
--top:48px;--w:820px;--nav:224px;--gut:28px}
*{box-sizing:border-box;margin:0;padding:0}
html{background:var(--bg);scroll-behavior:smooth;scroll-padding-top:var(--top);-webkit-text-size-adjust:100%}html.lock{overflow:hidden}
body{padding-top:var(--top);background:var(--bg);color:var(--ink);font:15px/1.8 var(--sans);letter-spacing:.01em;-webkit-font-smoothing:antialiased;overflow-x:clip;text-autospace:normal}
a{color:inherit;text-decoration:none}button{font:inherit;letter-spacing:inherit;color:inherit;cursor:pointer;border:0;background:none;-webkit-tap-highlight-color:transparent}
svg{width:14px;height:14px;flex:none;display:block;fill:none;stroke:currentColor;stroke-linecap:round;stroke-linejoin:round}
img{display:block;max-width:100%}[hidden]{display:none!important}:focus-visible{outline:2px solid var(--go);outline-offset:2px}
main{width:min(var(--w),100% - 56px);margin:0 auto;padding:44px 0 88px}main [id]{scroll-margin-top:24px}main #overview{scroll-margin-top:200px}

/* no bar, no line: the paper itself thickens under the breadcrumb and thins out */
.top{position:fixed;left:0;right:0;top:0;z-index:20;height:var(--top);display:flex;align-items:center;gap:6px;padding:0 20px;pointer-events:none}.top>*{pointer-events:auto}
.top::before{content:"";position:absolute;z-index:-1;inset:0 0 -10px;pointer-events:none;background:linear-gradient(rgba(251,250,247,.96) 76%,rgba(251,250,247,0));-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);-webkit-mask:linear-gradient(#000 80%,transparent);mask:linear-gradient(#000 80%,transparent)}
.tool{display:grid;place-items:center;flex:none;width:30px;height:30px;border-radius:8px;color:var(--ink3);transition:color .15s,background .15s}.tool:hover{color:var(--ink);background:rgba(24,23,21,.045)}.tool svg{width:16px;height:16px}
.crumbs{display:flex;align-items:center;min-width:0;margin-right:auto;font-size:13px;line-height:20px;color:var(--ink3);white-space:nowrap}.crumbs>*+*::before{content:"/";margin:0 9px;color:#d3cec2}.crumbs a{display:flex;align-items:center;gap:7px;border-radius:4px;transition:color .15s}.crumbs a:hover{color:var(--ink)}.crumbs b{min-width:0;overflow:hidden;text-overflow:ellipsis;font-weight:500;color:var(--ink2)}.logo{width:18px;height:18px;stroke:none}
.id{display:flex;align-items:center;gap:14px}.ico{position:relative;flex:none;overflow:hidden;width:60px;height:60px;border-radius:16px;background:var(--soft);box-shadow:0 0 0 1px rgba(24,23,21,.05),0 4px 12px rgba(24,23,21,.09)}.ico img{width:100%;height:100%;object-fit:cover}
.bad img{visibility:hidden}.ico.bad::after,.ico.none::after{content:attr(data-t);position:absolute;inset:0;display:grid;place-items:center;font-size:.9em;font-weight:600;color:var(--ink3)}
.id b{font-size:15px;line-height:1.5;font-weight:500;color:var(--ink2)}
h1{margin-top:22px;font-size:29px;line-height:1.35;font-weight:650;letter-spacing:-.005em;text-wrap:balance}
.os{display:flex;flex-wrap:wrap;gap:4px 18px;margin-top:12px;font-size:13px;line-height:1.6;color:var(--ink3)}.os a,.more{display:inline-flex;align-items:center;gap:4px;color:var(--ink2);transition:color .15s}.os a:hover,.more:hover{color:var(--go)}.os svg,.more svg{width:10px;height:10px}
.verdict{margin-top:24px;padding:18px 22px;border-radius:12px;background:var(--go-bg)}.verdict b{font-weight:600}.verdict>b:first-child{display:block;margin-bottom:2px;font-size:13px;color:var(--go)}
.facts{display:flex;flex-wrap:wrap;gap:1px;margin-top:16px;border:1px solid var(--edge);border-radius:10px;background:var(--edge);overflow:hidden}
.facts>div{flex:1 1 22%;min-width:0;padding:14px 16px 13px;background:var(--card);line-height:1.5}.facts dt,.facts small{font-size:12px;letter-spacing:0;color:var(--ink3)}.facts dt{color:var(--ink2)}.facts small{display:block}.facts dd{margin:3px 0 2px;font-size:20px;line-height:30px;font-weight:600;letter-spacing:-.01em;font-variant-numeric:tabular-nums}.facts dd i{margin-right:4px;font-size:12px;font-weight:400;font-style:normal;letter-spacing:0;color:var(--ink3)}.facts em{font-style:normal;white-space:nowrap}.facts dd.two{display:flex;flex-wrap:wrap;column-gap:10px;font-size:16px}.facts dd.two em{display:flex;align-items:baseline;height:30px}
section{margin-top:64px}h2{font-size:23px;line-height:1.45;font-weight:650}
.body{margin-top:14px}.body>:first-child{margin-top:0}.body>*+.prose{margin-top:32px}
.prose{margin-top:14px}.prose>*+*{margin-top:12px}.prose>:first-child{margin-top:0}.prose b{font-weight:600}.prose a{color:var(--go)}.prose a:hover{text-decoration:underline;text-underline-offset:3px}
.prose h3,.sub h3{font-size:17px;line-height:1.6;font-weight:600}.prose h3{padding-top:20px}.prose h3+*{margin-top:8px}.prose h3:first-child{padding-top:0}.prose h4{padding-top:6px;font-size:15px;font-weight:600}
.prose ul,.prose ol{padding-left:22px}.prose li{padding-left:2px}.prose li+li{margin-top:6px}.prose li::marker{color:var(--go);font-variant-numeric:tabular-nums}.prose li ul,.prose li ol{margin-top:6px}.prose hr{border:0;border-top:1px solid var(--hair)}
.prose code{padding:1px 5px;border-radius:4px;background:var(--soft);font:.88em/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;overflow-wrap:anywhere}.prose pre{padding:12px 16px;border-radius:8px;background:var(--soft);font:13px/1.7 ui-monospace,SFMono-Regular,Menlo,Consolas,"PingFang SC","Noto Sans CJK SC",monospace;white-space:pre-wrap;overflow-wrap:anywhere}
.tbl{margin-top:14px;overflow-x:auto;border:1px solid var(--edge);border-radius:8px;background:var(--card);scrollbar-width:thin;scrollbar-color:var(--line) transparent}.tbl table{width:100%;border-collapse:collapse;font-size:13.5px;line-height:1.65;letter-spacing:0;font-variant-numeric:tabular-nums}.tbl th,.tbl td{padding:11px 14px;text-align:left;vertical-align:top;overflow-wrap:break-word}.tbl th{padding-top:9px;padding-bottom:9px;background:#f8f6f0;font-size:12.5px;font-weight:500;color:var(--ink2);white-space:nowrap}.tbl td{border-top:1px solid var(--hair);transition:background .12s}.tbl tbody tr:hover td{background:#fbf9f4}.tbl .r{text-align:right;white-space:nowrap}
.sub{display:flex;flex-wrap:wrap;align-items:baseline;gap:0 12px;margin-top:36px}.sub p{flex:1 1 300px;min-width:0;font-size:13px;line-height:1.6;color:var(--ink3)}.more{font-size:13px;white-space:nowrap}
.sheet,.fold-list,.price,.col,.card{border:1px solid var(--edge);border-radius:10px;background:var(--card);overflow:hidden}.sheet,.fold-list{margin-top:14px}
.row{display:grid;grid-template-columns:32px minmax(0,1.3fr) 72px minmax(0,1fr) 76px;align-items:center;gap:14px;padding:10px 16px;font-size:13.5px;line-height:1.5;letter-spacing:0;font-variant-numeric:tabular-nums;transition:background .12s}.row+.row{border-top:1px solid var(--hair)}a.row:hover,a.clip:hover,.fold-list summary:hover{background:#fbf9f4}
.row .ico{width:32px;height:32px;border-radius:8px;box-shadow:0 0 0 1px rgba(24,23,21,.06)}.row b{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:500}.row time{color:var(--ink3);font-size:13px}.row .v{text-align:right;font-weight:600}.row .cap{font-weight:400;color:var(--ink3)}.row.own,a.row.own:hover{background:var(--go-bg)}.row.own small{margin-left:7px;font-size:12px;font-weight:500;color:var(--go)}
.bar{height:6px;border-radius:3px;background:linear-gradient(#d5d0c4,#d5d0c4) 0/var(--w) 100% no-repeat}.own .bar{background-image:linear-gradient(#86b094,#86b094)}.row.who{grid-template-columns:32px minmax(0,1.5fr) 64px minmax(0,1fr) 128px}.nm{display:flex;align-items:center;gap:8px;min-width:0}.nm>*{flex:none}.nm>b{flex:0 1 auto;min-width:0}.row.who .nm small{margin-left:0}.os-tag{font-size:11.5px;line-height:18px;padding:0 6px}.own .os-tag{background:#dfeee4;color:var(--go)}.who .v i{font-size:12px;font-weight:400;font-style:normal;color:var(--ink3)}.row.who .v small{display:block;margin:0;font-size:12px;line-height:1.5;font-weight:500;color:var(--ink2)}.who .bar{background:linear-gradient(#d5d0c4,#d5d0c4) 0/var(--w) 100% no-repeat,linear-gradient(#e9e5db,#e9e5db) 0/var(--all) 100% no-repeat}.own.who .bar{background:linear-gradient(#86b094,#86b094) 0/var(--w) 100% no-repeat,linear-gradient(#c3dac9,#c3dac9) 0/var(--all) 100% no-repeat}.row.head{padding:9px 16px;background:#f8f6f0;font-size:12.5px;color:var(--ink2)}.head span:last-child{text-align:right}
.tbl .n,.nw{white-space:nowrap}.tbl .bar{display:inline-block;width:72px;margin-right:10px;vertical-align:1px}.tbl .low{color:var(--red);font-weight:500}.tbl .best{min-width:240px;font-size:13px;color:var(--ink2)}.tbl .best a{color:var(--ink);transition:color .15s}.tbl .best a:hover{color:var(--go)}.tbl .tag{margin-left:4px;white-space:nowrap}
.duo{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin-top:14px;align-items:start}.col{min-width:0}.col header{padding:13px 16px 12px;background:#f8f6f0;font-size:12.5px;line-height:1.65;letter-spacing:0;color:var(--ink2)}.col header b{display:block;font-size:14px;font-weight:600;color:var(--ink)}
.clip{display:grid;grid-template-columns:60px minmax(0,1fr);gap:14px;padding:13px 16px;border-top:1px solid var(--hair);font-size:13px;line-height:1.6;letter-spacing:0;transition:background .12s}.clip .th{position:relative;width:60px;height:80px;border-radius:8px;overflow:hidden;background:var(--soft)}.clip .th img{width:100%;height:100%;object-fit:cover}.clip strong{font-size:15px;font-weight:600;font-variant-numeric:tabular-nums}.clip strong+span{margin-left:8px;font-size:12px;color:var(--ink3)}.clip p{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;color:var(--ink2);overflow-wrap:anywhere}.clip .low{color:var(--red)}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:12px;font-size:12.5px;line-height:24px;letter-spacing:0;color:var(--ink2)}.chips span{padding:0 9px;border-radius:6px;background:var(--soft);overflow-wrap:anywhere}.chips i{margin-left:6px;font-style:normal;font-weight:500;color:var(--ink)}.chips em{font-style:normal;color:var(--ink3)}
.fold-list details+details{border-top:1px solid var(--hair)}.fold-list summary{display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:baseline;gap:4px 14px;padding:12px 16px;font-size:14px;line-height:1.6;cursor:pointer;list-style:none;transition:background .12s}.fold-list summary::-webkit-details-marker{display:none}.fold-list summary>:first-child{color:var(--ink2);font-size:13px;white-space:nowrap}.fold-list summary b{font-weight:500;overflow-wrap:anywhere}.fold-list summary>:last-child{font-size:12.5px;color:var(--ink3);white-space:nowrap}.fold-list .in{padding:2px 16px 16px;font-size:14px;line-height:1.75;color:var(--ink2)}.fold-list .in li{margin-left:18px;overflow-wrap:anywhere}.fold-list .in li::marker{color:var(--ink3)}.fold-list .in li+li{margin-top:5px}.fold-list .in li i{margin-left:8px;font-style:normal;font-size:12px;color:var(--ink3);white-space:nowrap}.fold-list .in p{overflow-wrap:anywhere}.fold-list time{margin-right:8px;font-size:12px;color:var(--ink3);font-variant-numeric:tabular-nums}
.three{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;margin-top:14px}
.card{display:flex;flex-direction:column;min-width:0;transition:box-shadow .2s,transform .2s}.card:hover{box-shadow:var(--lift);transform:translateY(-2px)}
.pic{position:relative;aspect-ratio:4/5;background:var(--soft);overflow:hidden}.pic img{width:100%;height:100%;object-fit:cover}.pic.bad{aspect-ratio:auto;height:44px}
.pin{position:absolute;left:8px;top:8px;padding:0 8px;border-radius:6px;background:rgba(24,23,21,.66);-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px);color:#fff;font-size:12px;line-height:22px;letter-spacing:0;font-variant-numeric:tabular-nums}
.txt{flex:1;display:flex;flex-direction:column;padding:12px 14px 13px;font-size:13px;line-height:1.65;letter-spacing:0}.txt b{font-size:14px;line-height:1.5;font-weight:600;overflow-wrap:anywhere}.txt p{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden;margin-top:3px;color:var(--ink2);overflow-wrap:anywhere}.meta{margin-top:auto;padding-top:9px;font-size:12px;color:var(--ink3);font-variant-numeric:tabular-nums}
.tags{display:flex;flex-wrap:wrap;gap:5px;margin-top:5px}.tag{display:inline-block;padding:0 7px;border-radius:4px;background:var(--soft);font-size:12px;line-height:20px;letter-spacing:0;color:var(--ink2)}.tag.hot{background:var(--red-bg);color:var(--red)}
.strip{display:flex;gap:14px;margin:14px -24px 0;padding:2px 24px 10px;overflow-x:auto;align-items:flex-start;scroll-snap-type:x proximity;scroll-padding:0 24px;scrollbar-width:thin;scrollbar-color:var(--line) transparent}
.shot{flex:none;width:204px;text-align:left;scroll-snap-align:start;font-size:12.5px;line-height:1.55;letter-spacing:0;color:var(--ink2)}.shot .f{display:block;aspect-ratio:1242/2688;border-radius:10px;overflow:hidden;background:var(--soft);box-shadow:0 0 0 1px var(--edge);transition:box-shadow .2s,transform .2s}.shot:hover .f{box-shadow:0 0 0 1px var(--edge),0 6px 18px rgba(24,23,21,.12);transform:translateY(-2px)}.shot img{width:100%;height:100%;object-fit:cover}
.shot .c{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;margin-top:9px}.shot i{margin-right:6px;font-style:normal;color:var(--ink3);font-variant-numeric:tabular-nums}.shot.wall em{display:inline-block;margin-right:6px;padding:0 6px;border-radius:4px;background:var(--red-bg);font-size:12px;line-height:18px;font-style:normal;color:var(--red)}.small .shot{width:142px}
@media(min-width:761px){.facts.n5,.facts.n6{display:grid;grid-template-columns:repeat(5,minmax(0,1fr))}.facts.n6{grid-template-columns:repeat(3,minmax(0,1fr))}.strip.whole{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:20px 16px;margin:14px 0 0;padding:0;overflow:visible}.whole .shot{width:auto}.strip.small{margin-left:0;margin-right:0;padding-left:1px;padding-right:1px}}
.price{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:44px;margin-top:14px;padding:6px 16px;font-size:13.5px;letter-spacing:0;font-variant-numeric:tabular-nums}.price div{display:flex;justify-content:space-between;gap:14px;padding:8px 0;border-bottom:1px solid var(--hair)}.price div:nth-last-child(-n+2):nth-child(odd),.price div:last-child{border-bottom:0}.price dd{font-weight:600}
.note{margin-top:10px;font-size:12.5px;line-height:1.7;color:var(--ink3);overflow-wrap:anywhere}
.pain{margin-top:24px;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.1fr);gap:10px 32px}.pain+.pain{padding-top:24px;border-top:1px solid var(--hair)}.pain h4{font-size:15.5px;line-height:1.6;font-weight:600}.pain .prose{margin-top:4px;font-size:14px}
blockquote{padding:1px 0 1px 14px;border-left:3px solid var(--line);font-size:14px;line-height:1.75;color:var(--ink2);overflow-wrap:anywhere}blockquote+blockquote{margin-top:14px}blockquote footer{margin-top:2px;font-size:12px;color:var(--ink3)}blockquote footer b{font-weight:400;color:#b07d22;letter-spacing:.06em}blockquote footer a{transition:color .15s}blockquote footer a:hover{color:var(--go)}
.go .body{padding:26px 30px 30px;border-radius:14px;background:var(--go-bg)}.go .prose li::marker{color:var(--go)}.go .prose code,.go .prose pre{background:#e3efe6}
.gaps{font-size:14px;color:var(--ink2)}.gaps h2{color:var(--ink)}.gaps ul{margin:10px 0 0 20px}.gaps li::marker{color:var(--ink3)}.gaps li+li{margin-top:4px}
.ft{margin-top:56px;padding-top:18px;border-top:1px solid var(--hair);font-size:12px;line-height:1.8;color:var(--ink3)}
.box{margin:auto;border:0;background:none;max-width:none;max-height:none;width:100vw;height:100dvh;color:#fff}.box::backdrop{background:rgba(24,23,21,.86)}.box[open]{display:grid;grid-template-rows:minmax(0,1fr) auto;place-items:center;gap:12px;padding:22px 64px 18px;animation:in .18s ease}@keyframes in{from{opacity:0}}.box img{max-height:100%;height:100%;object-fit:contain;border-radius:10px;min-height:0}.box p{font-size:14px;text-align:center;min-height:26px}
.box button{position:absolute;display:grid;place-items:center;width:40px;height:40px;border-radius:50%;background:rgba(255,255,255,.14);transition:background .15s}.box button:hover{background:rgba(255,255,255,.26)}.box .x{top:14px;right:14px}.box .p{left:12px;top:calc(50% - 20px)}.box .n{right:12px;top:calc(50% - 20px)}
@media(max-width:760px){main{padding:26px 16px 48px}h1{margin-top:18px;font-size:24px}h2{font-size:21px}section{margin-top:48px}.verdict{padding:14px 16px}.duo{grid-template-columns:minmax(0,1fr)}.tbl th,.tbl td{padding-left:12px;padding-right:12px}.tbl td{min-width:104px}.tbl td:first-child{min-width:84px}.tbl td.n,.tbl td.r{min-width:0}.fold-list summary{grid-template-columns:minmax(0,1fr);padding:12px 14px}.fold-list .in{padding:2px 14px 14px}
.facts>div{flex-basis:44%;padding:12px 14px}.facts dd{font-size:18px}.facts dd.two{font-size:15px;column-gap:8px}
.three{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.txt{padding:10px 11px 11px;font-size:12.5px}.txt b{font-size:13.5px}
.row{grid-template-columns:30px minmax(0,1fr) 56px 62px;gap:10px;padding:10px 13px}.row .ico{width:30px;height:30px}.row .bar,.row .bh{display:none}.row.who{grid-template-columns:30px minmax(0,1fr) 54px 108px}.who .nm{flex-wrap:wrap;gap:2px 6px}.who .nm>b{flex:1 0 100%}.row.head{padding:9px 13px}
.strip{margin-left:-16px;margin-right:-16px;padding-left:16px;padding-right:16px;scroll-padding:0 16px;gap:11px}.shot{width:168px}.small .shot{width:124px}.price{grid-template-columns:minmax(0,1fr)}.price div:nth-last-child(2):nth-child(odd){border-bottom:1px solid var(--hair)}
.pain{grid-template-columns:minmax(0,1fr)}.go .body{padding:18px 14px 20px}.box[open]{padding:58px 12px 16px}.box .p{left:12px;top:auto;bottom:10px}.box .n{right:12px;top:auto;bottom:10px}.box p{padding:0 50px}.box img{width:100%}}
@media(prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}html{scroll-behavior:auto}}
/* the outline all three share: one line per entry, no box, green words and a 2px green stroke where the reader is */
.side a{position:relative;display:block;min-width:0;border-radius:6px;transition:color .15s}.side a>span{display:block;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.side a:focus-visible,.side .tw:focus-visible{outline-offset:-2px}
.side .h2{flex:1;font-size:13px;font-weight:500;color:var(--ink2)}.side .h3{font-size:12.5px;color:var(--nav-ink)}.side a:hover{color:var(--ink)}
.side .h2.on{font-weight:600;color:var(--ink)}.side a[aria-current],.side .h2.on[aria-current]{color:var(--go)}.side .h3[aria-current]{font-weight:500}
.side a::before{content:"";position:absolute;top:50%;width:2px;height:14px;margin-top:-7px;border-radius:2px;background:var(--go);opacity:0;transform:scaleY(.2);transition:transform .28s var(--ease),opacity .2s}.side a[aria-current]::before{opacity:1;transform:none}
.hr{display:flex;align-items:center}.side-h{display:flex;align-items:center;gap:2px;font-size:12px;color:var(--ink3)}.side-h>span{flex:1}.side-h .tool{width:26px;height:26px}.side-h .tool svg{width:14px;height:14px}.side-h .shut,.all .open,.all.closed .close{display:none}.all.closed .open{display:block}
.tw{display:grid;place-items:center;flex:none;border-radius:6px;color:var(--ink3)}.tw svg{transition:transform .24s var(--ease)}
.kids{display:grid;grid-template-rows:1fr;transition:grid-template-rows .32s var(--ease),opacity .28s,visibility .32s}.kids>div{position:relative;min-height:0;overflow:hidden}.off .kids{grid-template-rows:0fr;opacity:0;visibility:hidden}
.tree{overflow-y:auto;overscroll-behavior:contain;scrollbar-width:none}.tree::-webkit-scrollbar{display:none}
.tip{position:fixed;z-index:60;max-width:360px;padding:5px 11px;border-radius:8px;background:var(--card);box-shadow:0 0 0 1px rgba(24,23,21,.05),0 6px 20px rgba(24,23,21,.09);font-size:12.5px;line-height:1.6;color:var(--ink);pointer-events:none;opacity:0;transform:translate(-4px,-50%);transition:opacity .14s,transform .14s}.tip.up{opacity:1;transform:translate(0,-50%)}
.veil{display:none}

@media(min-width:1040px){
/* the column sits in the middle of the window; it only gives way when the outline would touch it */
main{margin-left:max((100% - var(--w))/2,var(--keep));width:min(var(--w),100% - var(--keep) - 40px);transition:margin .3s var(--ease)}
.side{position:fixed;z-index:10;left:max(var(--gut),50vw - 780px);top:var(--top);bottom:0;width:var(--nav);display:flex;flex-direction:column;transition:opacity .22s,transform .3s var(--ease),visibility .3s}
.side .shut{display:none}
.tree{flex:1;min-height:0;-webkit-mask:linear-gradient(transparent,#000 14px,#000 calc(100% - 56px),transparent);mask:linear-gradient(transparent,#000 14px,#000 calc(100% - 56px),transparent)}
:root{--keep:calc(var(--gut) + var(--nav) + 44px)}
.fold{--keep:40px}.fold .side{opacity:0;visibility:hidden;transform:translateX(-14px)}
}
@media(max-width:1039px){
.side{position:fixed;z-index:40;left:8px;top:8px;bottom:8px;width:min(312px,84vw);display:flex;flex-direction:column;padding:6px 10px 0 14px;border-radius:16px;background:var(--bg);box-shadow:0 12px 48px rgba(24,23,21,.16);transform:translateX(calc(-100% - 60px));visibility:hidden;transition:transform .3s var(--ease),visibility .3s}.open .side{transform:none;visibility:visible}
.side-h{flex:none;height:48px;padding-left:8px;font-size:13px}.side-h .tool{width:36px;height:36px}.side-h .tool svg{width:15px;height:15px}.side-h .shut{display:grid}
.tree{flex:1;min-height:0;padding-bottom:28px}
.veil{display:block;position:fixed;z-index:30;inset:0;background:rgba(24,23,21,.26);opacity:0;visibility:hidden;transition:opacity .24s,visibility .24s}.open .veil{opacity:1;visibility:visible}
.tool#menu{width:36px;height:36px}
}
@media(max-width:760px){main{width:auto;margin:0 16px}.top{padding:0 12px 0 8px}.crumbs a span,.crumbs>span{display:none}.crumbs a+span+b::before{content:none}.crumbs b{margin-left:8px}}
/* version 2: only the chapter being read is open; the page breathes like a printed report */
:root{--w:780px;--nav:216px;--gut:40px}
body{font-size:16px;line-height:1.9}
main{padding-top:72px;padding-bottom:120px}h1{margin-top:28px;font-size:34px;line-height:1.36;letter-spacing:-.01em}.verdict{margin-top:32px;padding:22px 26px}.facts{margin-top:20px}.facts dd.two{font-size:15px;column-gap:8px}.facts>div{padding-left:14px;padding-right:10px}
section{margin-top:104px}h2{font-size:27px;letter-spacing:-.005em}.body{margin-top:22px}.prose>*+*{margin-top:15px}.prose h3,.sub h3{font-size:18.5px}.prose h3{padding-top:30px}.sub{margin-top:52px}.body>*+.prose{margin-top:42px}.go .body{padding:32px 36px 38px}.pain{margin-top:32px;gap:12px 40px}.pain+.pain{padding-top:32px}.pain .prose{font-size:15px}.gaps{font-size:15px}
.side-h{height:76px;padding:42px 0 0 14px}.side-h .all{opacity:.55;transition:opacity .2s,color .15s,background .15s}.side:hover .all,.side .all:focus-visible{opacity:1}
.tree{padding:14px 0 72px}
.side .h2{padding:6px 4px 6px 14px;font-size:13.5px;line-height:22px;color:var(--nav-ink);transition:color .25s}.side .h2:hover{color:var(--ink)}.side .h2.on{color:var(--ink)}.side .h2[aria-current]{color:var(--go)}.side a::before{left:0}
.tw{order:2;width:24px;height:30px}.tw svg{width:12px;height:12px;opacity:0;transition:transform .3s var(--ease),opacity .15s}.hr:hover .tw svg,.tw:focus-visible svg{opacity:.8}.ch:not(.off) .tw svg{transform:rotate(90deg)}
.kids{transition-duration:.42s,.36s,.42s}.kids>div>*:first-child{margin-top:2px}.kids>div>*:last-child{margin-bottom:12px}
.side .h3{padding:3.5px 6px 3.5px 14px;margin-left:12px;line-height:22px;color:var(--ink2)}.side .h3:hover{color:var(--ink)}.side .h3[aria-current]{color:var(--go)}
@media(max-width:1039px){.side-h{height:48px;padding:0 0 0 14px}.side-h .all{opacity:1}.tree{padding-top:2px}.side .h2{padding-top:9px;padding-bottom:9px;font-size:15px}.tw{width:36px;height:40px}.tw svg{opacity:.6}.side .h3{padding-top:7px;padding-bottom:7px;font-size:14px}}
@media(max-width:760px){body{font-size:15.5px;line-height:1.85}main{padding-top:36px;padding-bottom:64px}h1{margin-top:22px;font-size:26px}h2{font-size:23px}section{margin-top:72px}.verdict{padding:16px 18px}.go .body{padding:20px 18px 24px}}
.fold-list .in{max-height:460px;overflow-y:auto;overscroll-behavior:auto;scrollbar-width:thin;scrollbar-color:var(--line) transparent}
/* pictures and charts inside a text: never cropped, one height to a row, a click enlarges */
.prose>.fig{margin:30px 0}.prose>.fig:first-child{margin-top:0}.prose>.fig:last-child{margin-bottom:0}.prose>.fig+.fig{margin-top:0}
.figs{display:flex;gap:14px;margin:0 auto}.zoom{display:block;min-width:0;border-radius:12px;overflow:hidden;background:var(--soft);box-shadow:0 0 0 1px var(--edge);cursor:zoom-in;transition:box-shadow .2s,transform .2s}.zoom:hover{box-shadow:0 0 0 1px var(--edge),0 6px 18px rgba(24,23,21,.12);transform:translateY(-2px)}.zoom img{width:100%;height:auto}
figcaption{max-width:620px;margin:12px auto 0;font-size:13px;line-height:1.7;letter-spacing:0;text-align:center;text-wrap:pretty;color:var(--ink3)}
.vs,.draw{border:1px solid var(--edge);border-radius:14px;background:var(--card)}.vs{padding:18px 18px 16px}.halves{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}.half{display:flex;flex-direction:column;min-width:0}.half>b{padding:0 2px 10px;font-size:13.5px;line-height:1.55;font-weight:600;color:var(--ink)}.half+.half>b{color:var(--go)}
.stage{flex:1;display:grid;place-items:center;padding:16px;border-radius:10px;background:var(--soft)}.stage .zoom{max-width:100%;border-radius:10px}.stage img{width:auto;max-width:100%;max-height:420px}
.draw{padding:20px 22px;overflow-x:auto;scrollbar-width:thin;scrollbar-color:var(--line) transparent}.draw svg{display:block;width:100%;height:auto;max-height:none;margin:0 auto;fill:#181715;stroke:none;stroke-linecap:butt;stroke-linejoin:miter;font-family:var(--sans);letter-spacing:0}
@media(max-width:760px){.prose>.fig{margin:24px 0}.figs{gap:8px}.zoom{border-radius:9px}.vs{padding:12px 12px 14px}.halves{gap:10px}.stage{padding:8px}.half>b{font-size:12.5px;padding-bottom:8px}.draw{padding:14px;background:linear-gradient(90deg,#fff 30%,rgba(255,255,255,0)) left/36px 100% no-repeat local,linear-gradient(270deg,#fff 30%,rgba(255,255,255,0)) right/36px 100% no-repeat local,linear-gradient(90deg,rgba(24,23,21,.13),rgba(24,23,21,0)) left/12px 100% no-repeat scroll,linear-gradient(270deg,rgba(24,23,21,.13),rgba(24,23,21,0)) right/12px 100% no-repeat scroll,var(--card)}figcaption{font-size:12.5px}}
"""
JS = r"""
(function () {
  'use strict';
  var doc = document, root = doc.documentElement, box = doc.getElementById('box'), now = [], at = 0;
  var side = doc.getElementById('side'), tree = side.querySelector('.tree'), menu = doc.getElementById('menu'), all = doc.getElementById('all'), tip = doc.getElementById('tip');
  var narrow = window.matchMedia('(max-width:1039px)'), calm = window.matchMedia('(prefers-reduced-motion:reduce)'), hovers = window.matchMedia('(hover:hover)');
  var list = function (nodes) { return Array.prototype.slice.call(nodes); };
  var chapters = list(side.querySelectorAll('.ch')), foldable = chapters.filter(function (c) { return c.querySelector('.tw'); });
  var links = list(side.querySelectorAll('a')), heads = links.map(function (a) { return doc.getElementById(a.hash.slice(1)); });
  var held = null, rested = false, stood = 0, timer, due = false, here = null, spot = -1, tipT;
  var ui = {};                                                      // how the chapters open and close: see the end

  /* ---- where the reader is */
  function line() { return parseFloat(getComputedStyle(root).scrollPaddingTop) + 48; }
  function reading() {
    var y = line(), i = 0;
    heads.forEach(function (h, k) { if (h.getBoundingClientRect().top <= y) i = k; });
    return window.scrollY > 0 && window.innerHeight + window.scrollY >= root.scrollHeight - 2 ? heads.length - 1 : i;
  }
  function follow(quick) {                                          // keep the current entry in sight
    var a = side.querySelector('a[aria-current]'), s = tree.getBoundingClientRect(); if (!a) return; a = a.getBoundingClientRect();
    if (a.top < s.top + 60 || a.bottom > s.bottom - 90) tree.scrollTo({ top: tree.scrollTop + a.top - s.top - s.height * .4, behavior: quick || calm.matches ? 'instant' : 'smooth' });
  }
  function mark() {
    due = false;
    var i = held === null ? reading() : held, up = i; while (up && !links[up].classList.contains('h2')) up--;
    var c = links[i].closest('.ch');
    if (c !== here) { here = c; if (ui.enter) ui.enter(c); }
    var cur = links[c.classList.contains('off') ? up : i];
    if (cur.getAttribute('aria-current') && spot === i) return;
    spot = i;
    links.forEach(function (a, k) { a.classList.toggle('on', a === cur || k === up); if (a === cur) a.setAttribute('aria-current', 'location'); else a.removeAttribute('aria-current'); });
    if (ui.paint) ui.paint(i, up);
    follow();
  }
  function soon() { if (!due) { due = true; requestAnimationFrame(mark); } }
  function place() { return heads[held].getBoundingClientRect().top; }
  function rest() { clearTimeout(timer); timer = setTimeout(function () { rested = true; if (held !== null) stood = place(); }, 600); }
  function free() { held = null; }
  window.addEventListener('scroll', function () { if (held !== null) { if (!rested) rest(); else if (Math.abs(place() - stood) > 40) free(); } soon(); }, { passive: true });
  ['wheel', 'touchmove'].forEach(function (n) { window.addEventListener(n, function (ev) { if (!side.contains(ev.target)) free(); }, { passive: true }); });
  window.addEventListener('resize', soon); window.addEventListener('load', soon);
  side.addEventListener('click', function (ev) {
    var a = ev.target.closest('a'); if (!a) return;
    if (narrow.matches) drawer(false);
    held = links.indexOf(a); rested = false; rest(); mark();        // the one clicked stays marked while the page travels, also when it is too near the end to reach the top
  });

  /* ---- chapters that fold */
  function fold(c, off) { c.classList.toggle('off', off); c.querySelector('.tw').setAttribute('aria-expanded', !off); }
  function every() {                                                // what the button over the outline would do now
    if (!all) return;
    var open = ui.whole ? ui.whole() : foldable.some(function (c) { return !c.classList.contains('off'); });
    all.classList.toggle('closed', !open); all.title = open ? all.dataset.close : all.dataset.open; all.setAttribute('aria-label', all.title); return open;
  }

  /* ---- shown, hidden, drawer */
  function label() {
    var open = narrow.matches ? root.classList.contains('open') : ui.shown ? ui.shown() : !root.classList.contains('fold');
    menu.setAttribute('aria-expanded', open); menu.title = open ? menu.dataset.fold : menu.dataset.unfold; menu.setAttribute('aria-label', menu.title);
  }
  function drawer(open) { root.classList.toggle('open', open); root.classList.toggle('lock', open); label(); if (open) follow(true); }
  doc.getElementById('veil').addEventListener('click', function () { drawer(false); });
  narrow.addEventListener('change', function () { drawer(false); soon(); });

  /* ---- the whole title of an entry that is cut */
  function untip() { clearTimeout(tipT); tip.classList.remove('up'); }
  function tell(ev) {
    var a = ev.target.closest('a'), s = a && a.firstElementChild; untip();
    if (!s || narrow.matches || !hovers.matches || s.scrollWidth <= s.clientWidth) return;
    tipT = setTimeout(function () { var r = a.getBoundingClientRect(); tip.textContent = s.textContent; tip.style.left = r.right + 10 + 'px'; tip.style.top = r.top + r.height / 2 + 'px'; tip.classList.add('up'); }, 180);
  }
  tree.addEventListener('mouseover', tell); tree.addEventListener('focusin', tell);
  tree.addEventListener('mouseleave', untip); tree.addEventListener('focusout', untip); tree.addEventListener('scroll', untip, { passive: true });

  /* ---- pictures */
  function show(i) {
    at = (i + now.length) % now.length; var b = now[at], img = box.querySelector('img');
    img.src = b.querySelector('img').src; img.alt = b.querySelector('img').alt; box.querySelector('p').textContent = b.dataset.say;
  }
  doc.addEventListener('click', function (ev) {
    var t = ev.target.closest('button'); if (ev.target === box) return box.close(); if (!t) return;
    if (t === menu) { if (narrow.matches) drawer(true); else if (ui.menu) ui.menu(); else { root.classList.toggle('fold'); label(); } }
    else if (t === all) { var shut = every(); if (ui.all) ui.all(!shut); else foldable.forEach(function (c) { fold(c, shut); }); every(); mark(); }
    else if (t.classList.contains('tw')) { var c = t.closest('.ch'); fold(c, !c.classList.contains('off')); every(); mark(); }
    else if (t.classList.contains('shut')) { drawer(false); menu.focus(); }
    else if (t.matches('.shot,.zoom')) { now = list(t.closest('.strip,figure').querySelectorAll('.shot,.zoom')); show(now.indexOf(t)); box.showModal(); root.classList.add('lock'); }
    else if (t.dataset.step) show(at + +t.dataset.step); else if (t.classList.contains('x')) box.close();
  });
  doc.addEventListener('keydown', function (ev) { if (ev.key === 'Escape' && root.classList.contains('open')) { drawer(false); menu.focus(); } if (box.open && (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight')) show(at + (ev.key === 'ArrowLeft' ? -1 : 1)); });
  box.addEventListener('close', function () { root.classList.remove('lock'); });

  /* the chapter being read opens, the one left behind closes; "expand all" suspends that until it is pressed again */
  var whole = false, wait;
  function focus(c) { foldable.forEach(function (x) { fold(x, x !== c); }); every(); spot = -1; mark(); setTimeout(follow, 440); }
  ui.whole = function () { return whole; };
  ui.all = function (open) { whole = open; if (open) foldable.forEach(function (c) { fold(c, false); }); else focus(here); };
  ui.enter = function (c) {
    clearTimeout(wait); if (whole) return;
    if (held !== null) return foldable.forEach(function (x) { fold(x, x !== c); });       // a click: open it at once
    wait = setTimeout(function () { if (here === c && !whole) focus(c); }, 110);           // scrolling: let a fast flick pass over chapters without opening each
  };
  foldable.forEach(function (c) { fold(c, true); });
  here = links[reading()].closest('.ch'); focus(here); label();
})();
"""


def die(message):
    print('teardown-report.py: ' + message, file=sys.stderr)
    sys.exit(2)


base.die = die


def said(value):
    """A text of teardown.json; a list of lines will do as well."""
    return '\n'.join(str(x) for x in value).strip() if isinstance(value, list) else str(value or '').strip()


def leveled(text):
    """(line, level of its heading or 0) for each line; what stands in a code block is no heading."""
    rows, code = [], False
    for line in said(text).split('\n'):
        code ^= line.strip().startswith('```')
        m = None if code else re.match(r'\s{0,3}(#{1,6})\s+\S', line)
        rows.append((line, len(m.group(1)) if m else 0))
    return rows


def chapters(board):
    """[(heading, text)] as the agent wrote them; the text before the first heading of a body has the heading ''."""
    words = lambda line: re.sub(r'^\s*#+\s+|\s*#*\s*$', '', line)
    if isinstance(board.get('sections'), list):
        rows = [(said(x.get('heading')), said(x.get('md'))) for x in board['sections'] if isinstance(x, dict)]
        return [(h, re.sub(r'\A\s*#{1,6}\s+%s\s*\n' % re.escape(h), '', t + '\n').strip()) for h, t in rows]           # the heading once more on top of its text
    rows = leveled(board.get('body'))
    levels = [n for _, n in rows if n]
    if levels and levels[0] == min(levels) and levels.count(levels[0]) == 1 and len(levels) > 1:                      # one heading over all of them is the title
        at = next(i for i, (_, n) in enumerate(rows) if n)
        rows, levels = rows[:at] + rows[at + 1:], levels[1:]
    out = [('', [])]
    for line, n in rows:
        if n and n == min(levels):
            out.append((words(line), []))
        else:
            out[-1][1].append(line)
    return [(h, '\n'.join(t).strip()) for h, t in out if h or '\n'.join(t).strip()]


def under(text):
    """The text of a chapter with its own headings one step below it, whatever level they were written on."""
    rows = leveled(text)
    top = min((n for _, n in rows if n), default=0)
    return '\n'.join('#' * min(3 + n - top, 6) + ' ' + line.lstrip().lstrip('#').strip() if n else line for line, n in rows)


def apart(text):
    """Pieces of evidence named side by side on one line, each on a line of its own."""
    return re.sub(r'(?m)^\s*(?:\[\[[^\[\]]+\]\][ \t,、]*){2,}$', lambda m: '\n'.join(re.findall(r'\[\[[^\[\]]+\]\]', m.group(0))), alone(text))


def check(board):
    wrong = ['%s: missing text' % k for k in ('title', 'verdict') if not said(board.get(k))]
    parts = chapters(board)
    if not any(h for h, _ in parts):
        wrong.append('the text: "sections", a list of {"heading": "...", "md": "..."}, or "body", one Markdown text with a heading over each chapter')
    for i, (heading, text) in enumerate(parts, 1):
        if isinstance(board.get('sections'), list) and not (heading and text):
            wrong.append('section %d: "heading" or "md" is missing' % i)
    for field in ('pain_points', 'loves'):
        points = board.setdefault(field, [])
        if not isinstance(points, list):
            wrong.append('%s: a list of {"theme", "take", "quotes"}' % field)
        for i, p in enumerate(points if isinstance(points, list) else [], 1):
            wrong += ['%s %d: "%s" is missing' % (field, i, k) for k in ('theme', 'take') if not isinstance(p, dict) or not said(p.get(k))]
    named = [n.strip() for _, text in parts for n in PLACE.findall(apart(text))]
    wrong += ['there is no evidence block [[%s]], only %s' % (n, ', '.join(BLOCKS)) for n in named if n not in BLOCKS]
    wrong += ['[[%s]] is placed, but %s is empty' % (n, k) for n, k in (('pains', 'pain_points'), ('loves', 'loves')) if n in named and not board.get(k)]
    everything = [('section "%s"' % h if h else 'the text', t) for h, t in parts] + [('%s "%s"' % (k, said(p.get('theme'))), said(p.get('take'))) for k in ('pain_points', 'loves') for p in board[k] if isinstance(p, dict)]
    for where, text in everything:
        for i, drawing in enumerate(drawings(text), 1):
            try:
                tame(drawing, 'x')
            except ValueError as exc:
                wrong.append('%s, svg %d: %s' % (where, i, exc))
    if wrong:
        die('teardown.json needs fixing:\n- ' + '\n- '.join(wrong))


# ---------------------------------------------------------------- pictures and charts inside a text

PICTURES = re.compile(r'(?i)^\s*\[\[\s*(fig|compare)\s*[:：]\s*(.*?)\s*\]\]\s*$')
INSIDE = re.compile(r'(?i)\[\[\s*(?:fig|compare)\s*[:：].*?\]\](?!\])')
DRAWING = re.compile(r'(?is)\s*(?:<\?xml[^>]*\?>\s*)?(?:<!--.*?-->\s*)*<svg[\s>]')
SHOP = {'folder': '', 'missing': [], 'charts': 0, 'figures': 0, 'notes': []}          # of the page being made
TALL, WIDE_MOST = 460, 3                         # px: the height a row of pictures never passes; how many stand in a row


def alone(text):
    """Every [[fig: …]] and [[compare: …]] on a line of its own, wherever it was written; code and tables stay as they are."""
    out, code = [], False
    for line in said(text).split('\n'):
        code ^= line.strip().startswith('```')
        if code or line.strip().startswith(('```', '|')) or not INSIDE.search(line):
            out.append(line)
        else:
            rest = [x.strip() for x in INSIDE.sub('\0', line).split('\0')]
            marks = INSIDE.findall(line)
            bullet = re.fullmatch(r'(?:[-*•+]|\d+[.、)])', rest[0])           # a bullet with nothing but a picture in it
            out.append('' if bullet else line[:len(line) - len(line.lstrip())] + rest[0] if rest[0] else '')
            for mark, after in zip(marks, rest[1:]):
                out += ['', mark, '', after]
    return '\n'.join(out)


def measure(path):
    """(width, height) out of the head of a JPEG, PNG, WebP or GIF; a phone screen when it cannot be read."""
    with open(path, 'rb') as f:
        b = f.read(1 << 18)
    number = lambda i, n, order='big': int.from_bytes(b[i:i + n], order)
    size = None
    if b[:4] == b'\x89PNG':
        size = number(16, 4), number(20, 4)
    elif b[:3] == b'GIF':
        size = number(6, 2, 'little'), number(8, 2, 'little')
    elif b[:4] == b'RIFF':
        if b[12:16] == b'VP8X':
            size = number(24, 3, 'little') + 1, number(27, 3, 'little') + 1
        elif b[12:16] == b'VP8L':
            bits = number(21, 4, 'little')
            size = (bits & 0x3fff) + 1, (bits >> 14 & 0x3fff) + 1
        else:
            size = number(26, 2, 'little') & 0x3fff, number(28, 2, 'little') & 0x3fff
    elif b[:2] == b'\xff\xd8':
        i = 2
        while i + 9 < len(b):
            if b[i] != 0xff:
                i += 1
            elif 0xc0 <= b[i + 1] <= 0xcf and b[i + 1] not in (0xc4, 0xc8, 0xcc):
                size = number(i + 7, 2), number(i + 5, 2)
                break
            else:
                i += 2 + number(i + 2, 2) if b[i + 1] not in (0xff, 0x01) and not 0xd0 <= b[i + 1] <= 0xd9 else 1 if b[i + 1] == 0xff else 2
    return size if size and min(size) > 0 else (1170, 2532)


def saved(name):
    """The path from DIR of a picture named in a text, or None. Only what is in evidence/ counts; a wrong ending is forgiven."""
    name = name.strip().strip('`"\'“”').replace('\\', '/')
    root = os.path.realpath(os.path.join(SHOP['folder'], 'evidence'))
    name = name.split('evidence/', 1)[1] if 'evidence/' in name else name.lstrip('/')
    whole = os.path.realpath(os.path.join(root, name))
    tries = [whole] + [os.path.splitext(whole)[0] + x for x in ('.jpg', '.png', '.webp', '.gif', '.jpeg')]
    found = next((x for x in tries if x.startswith(root + os.sep) and x.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.gif')) and os.path.isfile(x)), None) if name else None
    if not found and name:
        SHOP['missing'].append(name)
    return found and 'evidence/' + os.path.relpath(found, root).replace(os.sep, '/')


def plain_words(text):
    """A caption without its markup, for alt texts and the enlarged picture."""
    return html.unescape(re.sub(r'<[^>]+>', '', inline(text)))


def zoom(path, say, style=''):
    w, h = measure(os.path.join(SHOP['folder'], path))
    SHOP['figures'] += 1
    return '<button type="button" class="zoom" data-say="%s"%s><img src="%s" alt="%s" width="%d" height="%d" loading="lazy"></button>' % (e(say), ' style="%s"' % style if style else '', e(urllib.parse.quote(path)), e(say), w, h), w / h


def figure(paths, caption):
    """One to three pictures in a row of one height, none of them cropped."""
    made, ratios = [], []
    for path in paths:
        button, ratio = zoom(path, plain_words(caption))
        made.append(button.replace('class="zoom"', 'class="zoom" style="flex:%.1f 1 0"' % (ratio * 100), 1))
        ratios.append(ratio)
    room = round(sum(ratios) * TALL + 14 * (len(paths) - 1))
    return '<figure class="fig"><div class="figs" style="max-width:%dpx">%s</div>%s</figure>' % (room, ''.join(made), '<figcaption>%s</figcaption>' % inline(caption) if caption else '')


def pictures(kind, text):
    """[[fig: …]] or [[compare: …]] as HTML; pictures that are not there are left out, and with them the empty frame."""
    bits = [x.strip() for x in text.split('|')]
    if kind.lower() == 'fig':
        paths = list(dict.fromkeys(x for x in (saved(n) for n in re.split(r'[,，、;；]\s*', bits[0]) if n.strip()) if x))[:WIDE_MOST]
        return figure(paths, ' | '.join(x for x in bits[1:] if x)) if paths else ''
    left, left_title, right, right_title = (bits + [''] * 4)[:4]
    caption = ' | '.join(x for x in bits[4:] if x)
    sides = [(p, t) for p, t in ((saved(left), left_title), (saved(right), right_title)) if p]
    if len(sides) < 2:                           # nothing to set it against: a picture with its own title
        return figure([sides[0][0]], sides[0][1]) if sides else ''
    cells = ''.join('<div class="half"><b>%s</b><div class="stage">%s</div></div>' % (inline(t), zoom(p, plain_words(t))[0]) for p, t in sides)
    return '<figure class="fig vs"><div class="halves">%s</div>%s</figure>' % (cells, '<figcaption>%s</figcaption>' % inline(caption) if caption else '')


SVG, XLINK = '{http://www.w3.org/2000/svg}', '{http://www.w3.org/1999/xlink}'
DRAWN = {x.lower(): x for x in 'svg g defs path line polyline polygon rect circle ellipse text tspan title desc linearGradient radialGradient stop clipPath mask pattern marker symbol use'.split()}
LOOKS = set('''id class x y x1 y1 x2 y2 cx cy r rx ry fx fy dx dy d points width height viewBox preserveAspectRatio transform fill fill-opacity fill-rule stroke stroke-width stroke-opacity stroke-linecap stroke-linejoin
stroke-dasharray stroke-dashoffset stroke-miterlimit opacity font-size font-weight font-style font-variant-numeric text-anchor dominant-baseline alignment-baseline baseline-shift letter-spacing word-spacing textLength lengthAdjust
offset stop-color stop-opacity gradientUnits gradientTransform spreadMethod clip-path clip-rule clipPathUnits mask maskUnits maskContentUnits patternUnits patternContentUnits patternTransform marker-start marker-mid marker-end
markerWidth markerHeight markerUnits refX refY orient paint-order shape-rendering vector-effect visibility display color role'''.split())
FAMILY = {x.lower(): x for x in LOOKS}


def styles_of(text):
    """{property: value} of a style attribute, without anything that is not about looks or reaches outside."""
    pairs = (x.split(':', 1) for x in text.split(';') if ':' in x)
    return {k.strip().lower(): v.replace('!important', '').strip() for k, v in pairs if k.strip().lower() in LOOKS and harmless(v)}


def harmless(value):
    """No address but one inside the drawing, no script, no escape of either."""
    v = re.sub(r'\s|/\*.*?\*/', '', str(value)).lower()
    return not re.search(r'javascript:|data:|expression\(|@import|https?:|\\', v) and all(x.startswith('#') for x in re.findall(r'url\([\'"]?([^)]*)', v))


def numbers(text):
    return [float(x) for x in re.findall(r'-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?', text or '')]


def ink(text, size):
    """About how wide a line of text is."""
    return sum(1 if ord(c) > 0x2e80 else .3 if c in " .,:;'|!il·" else .62 if not c.isupper() else .7 for c in text) * size


def words_in(root):
    """[(text, left, top, right, bottom)] of the lines of text that stand straight, in the units of the drawing."""
    rows = []

    def walk(node, dx, dy, size, anchor):
        if node.tag in ('defs', 'marker', 'symbol', 'pattern', 'clipPath', 'mask'):
            return
        turn = node.get('transform') or ''
        if turn and not re.fullmatch(r'\s*translate\([^)]*\)\s*', turn):
            return
        move = (numbers(turn) + [0, 0])[:2]
        dx, dy = dx + move[0], dy + move[1]
        size, anchor = (numbers(node.get('font-size')) or [size])[0], node.get('text-anchor') or anchor
        if node.tag == 'text':
            lines, x, y = [], (numbers(node.get('x')) or [0])[0], (numbers(node.get('y')) or [0])[0]
            lines.append([(node.text or '').strip(), x, y, size, anchor])
            for t in node:
                if t.tag != 'tspan':
                    continue
                own = (numbers(t.get('font-size')) or [size])[0]
                step = t.get('dy') or '0'
                down = (numbers(step) or [0])[0] * (own if 'em' in step else 1)
                y = (numbers(t.get('y')) or [y])[0] + down
                words = ''.join(t.itertext()).strip()
                if t.get('x') is not None or down:
                    lines.append([words, (numbers(t.get('x')) or [x])[0], y, own, t.get('text-anchor') or anchor])
                else:
                    lines[-1][0] += words
                lines[-1][0] += (t.tail or '').strip()
            middle = (node.get('dominant-baseline') or '') in ('middle', 'central')
            for words, x, y, size, anchor in lines:
                if words:
                    wide = ink(words, size)
                    left = x - (wide / 2 if anchor == 'middle' else wide if anchor == 'end' else 0)
                    top = y - size * (.5 if middle else .85)
                    rows.append((words, dx + left, dy + top, dx + left + wide, dy + top + size * 1.05))
            return
        for child in node:
            walk(child, dx, dy, size, anchor)
    walk(root, 0, 0, 16, 'start')
    return rows


def tame(text, mark):
    """An SVG an agent wrote, safe to stand inside the page: (root element, its viewBox as four numbers). Only shapes and text with
    attributes about looks are kept; scripts, handlers, foreignObject, pictures and outside addresses go. A <style> of plain rules is
    written into the elements, ids get `mark` so two drawings never share one. ValueError says what the writer has to mend."""
    text = re.sub(r'(?is)^\s*(<\?xml.*?\?>)?\s*(<!--.*?-->\s*)*', '', said(text))
    if re.search(r'(?i)<!(doctype|entity)', text):
        raise ValueError('leave the DOCTYPE out')
    text = text[:text.lower().rfind('</svg>') + 6] if '</svg>' in text.lower() else text
    for name, sign in (('nbsp', ' '), ('middot', '·'), ('times', '×'), ('ndash', '–'), ('mdash', '—'), ('rarr', '→'), ('larr', '←'), ('le', '≤'), ('ge', '≥'), ('hellip', '…'), ('approx', '≈')):
        text = text.replace('&%s;' % name, sign)
    text = re.sub(r'&(?!#?\w+;)', '&amp;', text)
    text = re.sub(r'<(?=[\s\d=<$])', '&lt;', text)
    if 'xlink:' in text and 'xmlns:xlink' not in text:
        text = re.sub(r'(?i)<svg', '<svg xmlns:xlink="http://www.w3.org/1999/xlink"', text, count=1)
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as exc:
        raise ValueError('not well-formed (%s)' % exc)
    rules = []
    for node in root.iter():
        if str(node.tag).lower().endswith('style'):
            for names, body in re.findall(r'([^{}@]+)\{([^{}]*)\}', re.sub(r'(?s)/\*.*?\*/', '', ''.join(node.itertext()))):
                rules += [(x.strip(), styles_of(body)) for x in names.split(',') if re.fullmatch(r'\s*[.#]?[\w-]+\s*', x)]

    def clean(node, top=False):
        tag = str(node.tag).rsplit('}', 1)[-1].lower() if isinstance(node.tag, str) else ''
        if tag not in DRAWN or (tag == 'svg') != top:
            return None
        looks = {}
        for name, style in rules:                # tag, then class, then id: the order a browser weighs them in
            looks.update(style if name.lower() == tag else {})
        for kind, own in (('.', (node.get('class') or '').split()), ('#', [node.get('id') or ''])):
            for name, style in rules:
                looks.update(style if name[0] == kind and name[1:] in own else {})
        kept = ElementTree.Element(DRAWN[tag])
        for k, v in node.attrib.items():
            name = FAMILY.get(k.lower())
            if name and name not in ('class', 'role') and harmless(v):
                kept.set(name, mark + '-' + v if name == 'id' else v)
            elif k in ('href', XLINK + 'href') and v.startswith('#'):
                kept.set('href', '#%s-%s' % (mark, v[1:]))
        for k, v in dict(looks, **styles_of(node.get('style') or '')).items():
            kept.set(FAMILY[k], v)
        for k, v in list(kept.attrib.items()):
            if 'url(' in v:
                kept.set(k, re.sub(r'url\(\s*[\'"]?#([^)\'"]+)[\'"]?\s*\)', r'url(#%s-\1)' % mark, v))
        kept.text, kept.tail = node.text, node.tail
        for child in node:
            made = clean(child)
            if made is not None:
                kept.append(made)
            elif child.tail and child.tail.strip():
                if len(kept):
                    kept[-1].tail = (kept[-1].tail or '') + child.tail
                else:
                    kept.text = (kept.text or '') + child.tail
        return kept
    made = clean(root, True)
    if made is None:
        raise ValueError('it has to be one <svg> element')
    if not any(n.tag in ('path', 'line', 'polyline', 'polygon', 'rect', 'circle', 'ellipse', 'text', 'use') for n in made.iter()):
        raise ValueError('nothing is drawn in it')
    box = numbers(made.get('viewBox'))
    size = [(numbers(made.get(k)) or [0])[0] if '%' not in (made.get(k) or '') else 0 for k in ('width', 'height')]
    if len(box) != 4 or min(box[2:]) <= 0:
        reach = [max([sum(numbers(n.get(a))[:1] + numbers(n.get(b))[:1]) for n in made.iter() for a, b in pairs if n.get(a)] + [0]) for pairs in ((('x', 'width'), ('x2', ''), ('cx', 'r')), (('y', 'height'), ('y2', ''), ('cy', 'r')))]
        box = [0, 0, size[0] or reach[0] + 16 or 720, size[1] or reach[1] + 16 or 360]
    lines = words_in(made)                       # words that would be cut at the edge widen the drawing
    left, top = min([box[0]] + [x[1] - 6 for x in lines]), min([box[1]] + [x[2] - 4 for x in lines])
    right, bottom = max([box[0] + box[2]] + [x[3] + 6 for x in lines]), max([box[1] + box[3]] + [x[4] + 4 for x in lines])
    return made, [left, top, right - left, bottom - top], lines


def drawings(text):
    """The SVG sources in a text, in the order of the page."""
    text = said(text)
    fenced = [x for x in re.findall(r'(?ms)^\s*```[^\n]*\n(.*?)^\s*```', text) if DRAWING.match(x)]
    return fenced + re.findall(r'(?ims)^\s*<svg[\s>].*?</svg>', re.sub(r'(?ms)^\s*```.*?^\s*```', '', text))


def chart(text, caption):
    """A drawing of the agent in a quiet frame with its caption. What a reader would stumble over is named on the command line."""
    SHOP['charts'] += 1
    n = SHOP['charts']
    made, box, lines = tame(text, 'c%d' % n)
    title = next((x for x in made if x.tag == 'title'), None)
    name = ''.join(title.itertext()).strip() if title is not None else ''
    for x in [x for x in made if x.tag in ('title', 'desc')]:
        made.remove(x)
    caption = caption or name
    for k in ('width', 'height', 'id', 'x', 'y'):
        made.attrib.pop(k, None)
    made.set('viewBox', ' '.join(('%.1f' % x).replace('.0', '') for x in box))
    made.set('role', 'img')
    made.set('aria-label', plain_words(name or caption or 'chart'))
    made.set('style', 'min-width:%dpx;max-width:%dpx' % (min(box[2], 560), box[2] * 1.3))
    for i, a in enumerate(lines):
        for b in lines[i + 1:]:
            wide, high = min(a[3], b[3]) - max(a[1], b[1]), min(a[4], b[4]) - max(a[2], b[2])
            if wide > 3 and high > 3:
                SHOP['notes'].append('chart %d ("%s"): the words "%s" and "%s" run into each other' % (n, one_name(caption), a[0][:30], b[0][:30]))
    return '<figure class="fig chart"><div class="draw" tabindex="0">%s</div>%s</figure>' % (ElementTree.tostring(made, encoding='unicode', short_empty_elements=True), '<figcaption>%s</figcaption>' % inline(caption) if caption else '')


def one_name(text):
    text = plain_words(text)
    return text if len(text) < 40 else text[:39] + '…'


# ---------------------------------------------------------------- Markdown

ITEM = re.compile(r'(\s*)([-*•+]|\d+[.、)])\s+(.*)')


def inline(text):
    """Bold, italic, code, links and line breaks; everything else is shown as it is."""
    kept = []

    def keep(markup):
        kept.append(markup)
        return '\0%d\0' % (len(kept) - 1)

    def anchor(label, url):
        return keep('<a href="%s" target="_blank" rel="noopener">' % base.safe(url)) + label + keep('</a>') if base.safe(url) else label
    text = re.sub(r'`([^`]+)`', lambda m: keep('<code>%s</code>' % e(m.group(1))), str(text).replace('\0', ''))
    text = re.sub(r'\[([^\]]+)\]\((https?://[^\s)]+)\)', lambda m: anchor(m.group(1), m.group(2)), text)
    text = re.sub(r'(?<![\w"/])https?://[^\s<>()（）|，。；、]+[^\s<>()（）|，。；、.,;:!?]', lambda m: anchor(re.sub(r'^https?://(www\.)?', '', m.group(0))[:48], m.group(0)), text)
    text = re.sub(r'(?i)&lt;br\s*/?&gt;', '<br>', e(text))
    text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
    text = re.sub(r'(?<![\w*])\*(?=\S)([^*\n]+?)(?<=\S)\*(?![\w*])', r'<em>\1</em>', text)
    return re.sub(r'\0(\d+)\0', lambda m: kept[int(m.group(1))], text)


def cells(line):
    return [c.strip().replace('\\|', '|') for c in re.split(r'(?<!\\)\|', re.sub(r'^\||(?<!\\)\|$', '', line.strip()))]


def table(head, rule, rows):
    number = re.compile(r'[≤≥~约+\-]*[$¥€]?[\d,.]+\s*(%|[KMB万亿点条次个天]|美元)?')
    right = [r.endswith(':') or bool(rows) and all(number.fullmatch(re.sub(r'\*', '', r2[i]) if i < len(r2) else '') for r2 in rows) for i, r in enumerate(rule)]
    row = lambda tag, xs: '<tr>%s</tr>' % ''.join('<%s%s>%s</%s>' % (tag, ' class="r"' if i < len(right) and right[i] else '', inline(x), tag) for i, x in enumerate(xs))
    return '<div class="tbl"><table><thead>%s</thead><tbody>%s</tbody></table></div>' % (row('th', head), ''.join(row('td', (r + [''] * len(head))[:len(head)]) for r in rows))


def items(lines):
    """A list, with the lists inside its items."""
    first = ITEM.match(lines[0])
    deep, out, rest = len(first.group(1)), [], []
    for line in lines + [None]:
        m = ITEM.match(line) if line is not None else None
        if line is None or m and len(m.group(1)) <= deep:
            if out and rest:
                nested = [x for x in rest if x.strip()]
                split = next((i for i, x in enumerate(nested) if ITEM.match(x)), len(nested))
                out[-1] += ''.join('<br>' + inline(x.strip()) for x in nested[:split]) + (items(nested[split:]) if nested[split:] else '')
            rest = []
            if m:
                out.append(inline(m.group(3)))
        else:
            rest.append(line)
    start = re.match(r'\d+', first.group(2))
    tag = 'ol' if start else 'ul'
    return '<%s%s>%s</%s>' % (tag, ' start="%s"' % start.group(0) if start and start.group(0) != '1' else '', ''.join('<li>%s</li>' % x for x in out), tag)


def markdown(text, source=None):
    """The agent's text as HTML. `source` marks a block quote found in the evidence."""
    lines, out, i = said(text).replace('\t', '    ').split('\n'), [], 0
    special = re.compile(r'\s*(#{1,6}\s|>|```|\||([-*_])(\s*\2){2,}\s*$)')
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        heading = re.match(r'\s*(#{1,6})\s+(.*?)\s*#*\s*$', line)
        if heading:
            title, tag = inline(heading.group(2)), 'h3' if len(heading.group(1)) <= 3 else 'h4'
            out.append('<%s>%s</%s>' % (tag, title, tag))
            i += 1
        elif line.strip().startswith('```'):
            j = next((k for k in range(i + 1, len(lines)) if lines[k].strip().startswith('```')), len(lines))
            info, inside, i = line.strip().strip('`').strip(), '\n'.join(lines[i + 1:j]), j + 1
            if DRAWING.match(inside):
                under_it = next((k for k in range(i, min(i + 2, len(lines))) if lines[k].strip()), None)         # a line in italics right after it is its caption
                said_under = re.fullmatch(r'\s*([*_])(?![*_\s])(.+?)\1\s*', lines[under_it]) if under_it is not None else None
                i = under_it + 1 if said_under else i
                out.append(chart(inside, re.sub(r'(?i)^(svg|xml|html)\b\s*', '', info) or (said_under.group(2) if said_under else '')))
            else:
                out.append('<pre>%s</pre>' % e(inside))
        elif DRAWING.match(line):
            j = next((k for k in range(i, len(lines)) if '</svg>' in lines[k].lower()), len(lines) - 1)
            out.append(chart('\n'.join(lines[i:j + 1]), ''))
            i = j + 1
        elif PICTURES.match(line):
            out.append(pictures(*PICTURES.match(line).groups()))
            i += 1
        elif re.fullmatch(r'\s*([-*_])(\s*\1){2,}\s*', line):
            out.append('<hr>')
            i += 1
        elif line.strip().startswith('>'):
            j = i
            while j < len(lines) and lines[j].strip().startswith('>'):
                j += 1
            inside = '\n'.join(re.sub(r'^\s*>\s?', '', x) for x in lines[i:j])
            out.append('<blockquote>%s%s</blockquote>' % (markdown(inside), source(inside) if source else ''))
            i = j
        elif '|' in line and i + 1 < len(lines) and re.fullmatch(r'\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*', lines[i + 1]):
            j = i + 2
            while j < len(lines) and '|' in lines[j] and lines[j].strip():
                j += 1
            out.append(table(cells(line), cells(lines[i + 1]), [cells(x) for x in lines[i + 2:j]]))
            i = j
        elif ITEM.match(line):
            j = i + 1
            while j < len(lines) and (ITEM.match(lines[j]) or lines[j].startswith('  ') and lines[j].strip() or not lines[j].strip() and j + 1 < len(lines) and (ITEM.match(lines[j + 1]) or lines[j + 1].startswith('   '))):
                a, b = ITEM.match(lines[i]), ITEM.match(lines[j])
                if b and len(b.group(1)) <= len(a.group(1)) and a.group(2)[0].isdigit() != b.group(2)[0].isdigit():
                    break                                            # bullets right after numbers are a list of their own
                j += 1
            out.append(items(lines[i:j]))
            i = j
        else:
            j = i + 1
            while j < len(lines) and lines[j].strip() and not special.match(lines[j]) and not ITEM.match(lines[j]):
                j += 1
            out.append('<p>%s</p>' % '<br>'.join(inline(x.strip()) for x in lines[i:j]))
            i = j
    return ''.join(out)


def rich(text, source=None):
    made = markdown(alone(text), source)
    return '<div class="prose">%s</div>' % made if made else ''


def outline(page, first, toggle):
    """The page with an id on every heading, and the outline: a chapter for each h2, the h3s under it inside, whoever
    wrote them. `first` is (id, title) of the top, `toggle` names the button that folds a chapter."""
    rows, taken = [('h2',) + first], set(re.findall(r' id="([^"]+)"', page))

    def name(m):
        tag, attrs, inner = m.groups()
        mark = re.search(r' id="([^"]+)"', attrs)
        if mark:
            key = mark.group(1)
        else:
            top = next(r[1] for r in reversed(rows) if r[0] == 'h2')
            key = next(k for k in ('%s-%d' % (top, n) for n in range(1, len(taken) + 2)) if k not in taken)
            taken.add(key)
            attrs += ' id="%s"' % key
        rows.append((tag, key, re.sub(r'<[^>]+>', '', inner).strip()))
        return '<%s%s>%s</%s>' % (tag, attrs, inner, tag)
    page = re.sub(r'(?s)<(h[23])((?: [^>]*)?)>(.*?)</\1>', name, page)
    entry = lambda tag, key, title: '<a class="%s" href="#%s"><span>%s</span></a>' % (tag, key, title)
    chapters = []
    for row in (r for r in rows if r[2]):
        if row[0] == 'h2':
            chapters.append((entry(*row), []))
        else:
            chapters[-1][1].append(entry(*row))
    fold = '<button type="button" class="tw" aria-expanded="true" aria-label="%s">%s</button>' % (e(toggle), icon('chev'))
    return page, ''.join('<div class="ch"><div class="hr">%s%s</div>%s</div>' % (fold if kids else '', head, '<div class="kids"><div>%s</div></div>' % ''.join(kids) if kids else '') for head, kids in chapters)


def bare(text):
    return re.sub(r'[^\w]', '', str(text)).lower()


def opening(text, most=110):
    """The first sentences of a script, up to about this long."""
    out = ''
    for part in re.findall(r'[^.!?。！？]+[.!?。！？]*\s*', text):
        if out and len(out) + len(part) > most:
            break
        out += part
    return out.strip() if len(out) <= most * 1.5 else out[:most].rsplit(' ', 1)[0] + '…'


def dug(raw, *actions):
    return [d for d in raw.get('digs') or [] if d['action'] in actions]


def voices(raw):
    """Everything somebody said in the evidence: {text, where, link, likes, stars, date}."""
    rows = [dict(r, text=r['title'] + ' ' + r['text'], where='App Store' if r['store'] == 'ios' else 'Google Play') for r in raw['store']['reviews']['items'] + raw['store']['reviews'].get('glad', [])]
    for d in dug(raw, 'tiktok-comments', 'youtube-comments', 'reddit-post'):
        x = d['data']
        where = '%s %s' % (x['site'], x['name']) if x['site'] != x['name'] else x['site']
        if x.get('post'):
            rows.append({'text': x['post']['title'] + ' ' + x['post']['text'], 'where': where, 'link': x['link'], 'likes': x['post']['ups'], 'date': x['post']['date']})
        rows += [dict(c, where=where, link=x['link']) for c in x['comments']]
    posts = (raw.get('reddit') or {}).get('posts', []) + [p for d in dug(raw, 'reddit-search') for p in d['data']['posts']]
    return rows + [{'text': p['title'] + ' ' + p['text'], 'where': 'Reddit r/' + p['sub'], 'link': p['url'], 'likes': p['ups'], 'date': p['date']} for p in posts]


def source_of(quote, said_by):
    """Who said this. An ellipsis may stand for words left out."""
    pieces = [bare(x) for x in re.split(r'\.\.\.|…|\[…\]', str(quote)) if len(bare(x)) >= 4]
    return next((r for r in said_by if pieces and all(p in r['bare'] for p in pieces)), None)


def strangers(board, raw, said_by):
    """Quotes that stand in no saved text at all, word for word."""
    everything = bare(json.dumps({k: raw.get(k) for k in ('store', 'apps', 'tiktok', 'youtube', 'reddit', 'flow', 'digs')}, ensure_ascii=False).replace('\\n', ' ').replace('\\"', '"'))
    return [q for field in ('pain_points', 'loves') for p in board[field] for q in p.get('quotes') or [] if not source_of(q, said_by) and not all(bare(x) in everything for x in re.split(r'\.\.\.|…', str(q)))]


def big(n, zh):
    """A count the way it is said: 690 万, 1.06 亿, 6.9M."""
    if n is None:
        return '?'
    if zh:
        return '%.2f 亿' % (n / 1e8) if n >= 1e8 else format(round(n / 1e4), ',') + ' 万' if n >= 1e6 else ('%.1f 万' % (n / 1e4)).replace('.0 ', ' ') if n >= 1e4 else format(n, ',')
    return re.sub(r'\.0(?=[MK])', '', '%.1fM' % (n / 1e6) if n >= 1e6 else '%.1fK' % (n / 1e3)) if n >= 1e4 else format(n, ',')


def amount(value):
    """328000.0 for 328000, "$328K" or "$0.3M"; 0 for nothing."""
    m = re.fullmatch(r'\$?([\d.,]+)([KMB]?)', str(value or ''))
    return float(m.group(1).replace(',', '')) * {'': 1, 'K': 1e3, 'M': 1e6, 'B': 1e9}[m.group(2)] if m else 0


def both_stores(figures):
    """(what the two stores bring in together as it is said, its upper end) from [(figure, whether it is only a ceiling)]. A ceiling is no
    income: with one of them the sum is a range, with two it is a ceiling itself. ('', 0) unless both figures are known."""
    known = [(amount(v), capped) for v, capped in figures if amount(v)]
    if len(known) != 2:
        return '', 0
    most, sure = sum(v for v, _ in known), sum(v for v, capped in known if not capped)
    if not sure:
        return '≤' + kit.money(most), most
    return '–'.join(dict.fromkeys((kit.money(sure), kit.money(most)))), most


def figures_of(p, apps, shown=()):
    """Both figures of an app of the niche, for both_stores(). The niche lists one store of it: the other one is among our apps, or was looked
    up by teardown.py. Nothing when both of them stand in the list on their own."""
    if p.get('own'):
        return [(a['revenue'], a['ceiling']) for a in apps] if sum(bool(x.get('own')) for x in shown) < 2 else []
    return [(x['revenue'] or x['cap'], not x['revenue']) for x in (p, p['twin'])] if p.get('twin') else []


def build(board, raw, folder):
    """The whole page as text."""
    SHOP.update(folder=folder, missing=[], charts=0, figures=0, notes=[])
    zh = str(board.get('lang', 'zh')).startswith('zh')
    w = WORDS['zh' if zh else 'en']
    apps, store, flow, wave, meta, tt = raw['apps'], raw['store'], raw['flow'], raw['wave'], raw['meta'], raw['tiktok']
    tube, said_by = raw.get('youtube') or {}, [dict(r, bare=bare(r['text'])) for r in voices(raw)]
    apple = store.get('apple') or {}

    def there(path):
        return e(path) if path and os.path.exists(os.path.join(folder, path)) else ''

    def face(path, name):
        src = there(path)
        return '<span class="ico%s" data-t="%s">%s</span>' % ('' if src else ' none', e(name.strip()[:1].upper()), '<img src="%s" alt="">' % src if src else '')

    def pic(path, alt, pin):
        src = there(path)
        return '<span class="pic%s">%s<span class="pin">%s</span></span>' % ('' if src else ' bad', '<img src="%s" alt="%s" loading="lazy">' % (src, e(alt)) if src else '', e(pin))

    def link(url, text, css='more'):
        return '<a class="%s" href="%s" target="_blank" rel="noopener">%s%s</a>' % (css, base.safe(url), e(text), icon('out')) if base.safe(url) else ''

    def sub(title, line='', more=''):
        return '<div class="sub"><h3>%s</h3>%s%s</div>' % (e(title), '<p>%s</p>' % e(line) if line else '', more)

    def shot(path, say, inside, css=''):
        return '<button type="button" class="shot%s" data-say="%s"><span class="f"><img src="%s" alt="%s" loading="lazy"></span>%s</button>' % (css, e(say), there(path), e(say), inside)

    # ---- the figures
    def pair(value):
        """The value of each version, named when there are two."""
        rows = [(OS[a['store']], value(a)) for a in apps if value(a)]
        return ' '.join('<em><i>%s</i>%s</em>' % (o, e(v)) if len(apps) > 1 else '<em>%s</em>' % e(v) for o, v in rows), len(apps) > 1
    cells = []
    for a in apps:
        if a['revenue']:
            cells.append((w['revenue'] % OS[a['store']], '<em>%s%s</em>' % ('≤' if a['ceiling'] else '', e(a['revenue'])), False, w['ceiling'] if a['ceiling'] else w['range'] % tuple(a['revenue_range']) if a['revenue_range'] else ''))
    chart = pair(lambda a: (a['grossing'] or '').replace('美国总榜 ', ''))
    if chart[0]:
        cells.append((w['chart'],) + chart + (w['charted'] % ' / '.join(str(a['charted']) for a in apps if a['charted']),))
    if any(a['stars'] for a in apps):
        cells.append((w['stars'],) + pair(lambda a: a['stars'] and '%.2f' % a['stars']) + (w['ratings'] % ' / '.join(big(a['ratings'], zh) for a in apps if a['ratings']),))
    oldest = max((a for a in apps if a['days']), key=lambda a: a['days'], default=None)
    if oldest:
        cells.append((w['age'], '<em>%s</em>' % e(w['days'] % oldest['days']), False, w['since'] % oldest['launched']))
    grown = [a['store'] for a in apps if a['growth30']]             # Stringers counts ratings on the App Store and installs on Google Play, never revenue
    if grown:
        week = next((a for a in apps if a['last7'] is not None and a['daily_kind'] == 'installs'), next((a for a in apps if a['last7'] is not None), None))
        recent = w['week'] % ((w['installs'] if week['daily_kind'] == 'installs' else w['rated'], big(week['last7'], zh)) if zh else (big(week['last7'], zh), w['installs'] if week['daily_kind'] == 'installs' else w['rated'])) if week else ''
        cells.append((w['grow_of'][grown[0]] if len(grown) == 1 else w['grow'],) + pair(lambda a: a['growth30']) + (' · '.join(x for x in (w['grow_by'] if len(grown) > 1 else '', recent) if x),))
    if meta and meta['running']:
        cells.append((w['running'], '<em>%s</em>' % format(meta['running'], ','), False, w['us'] % format(meta['us'], ',') if meta.get('us') else w['page_of'] % meta['page']))
    if wave:
        cells.append((w['score'], '<em>%d</em>' % wave['score'], False, w['score_of']))
    facts = '<dl class="facts%s">%s</dl>' % (' n%d' % len(cells) if len(cells) in (5, 6) else '', ''.join('<div><dt>%s</dt><dd%s>%s</dd><small>%s</small></div>' % (e(t), ' class="two"' if two else '', v, e(s)) for t, v, two, s in cells))

    # ---- the product and its niche
    niche = ''
    if wave:
        totals = [both_stores(figures_of(p, apps, wave['shown'])) for p in wave['shown']]
        most = max([max(p['revenue'] or p['cap'] or 0, full) for p, (_, full) in zip(wave['shown'], totals)] + [1])

        def row(p, total, full):
            """One app of the niche: where it is sold, and which store its figure is from."""
            linked, own, one = bool(re.fullmatch(r'(ios|play)_[\w.]+', p['key'])), p['revenue'] or p['cap'] or 0, OS.get(p['key'].split('_')[0], '')
            two = '+' in (p.get('platform') or '') or bool(p.get('twin')) or bool(p.get('own')) and len(apps) > 1
            badge = w['both'] if two else p.get('platform') or one
            tag = 'a' if linked else 'div'
            return '<%s class="row who%s"%s>%s<span class="nm"><b>%s</b>%s%s</span><time>%s</time><span class="bar" style="--w:%.1f%%;--all:%.1f%%"></span><span class="v%s">%s%s%s</span></%s>' % (
                tag, ' own' if p.get('own') else '', ' href="%s" target="_blank" rel="noopener"' % e(base.APP_PAGE + p['key']) if linked else '', face(p.get('file') or (store['icon'] if p.get('own') else None), p['name']), e(base.short(p['name']) or p['name']),
                '<span class="tag os-tag">%s</span>' % e(badge) if badge else '', '<small>%s</small>' % e(w['this']) if p.get('own') else '', e(p['since'] or '?'), max(1.5, own / most * 100), full / most * 100, '' if p['revenue'] else ' cap',
                '<i>%s</i> ' % e(one) if two and one and own else '', e(kit.figure(p)), '<small>%s</small>' % e(w['total'] % total) if total else '', tag)
        rows = ''.join(row(p, *t) for p, t in zip(wave['shown'], totals))
        full = both_stores([(a['revenue'], a['ceiling']) for a in apps])[0]
        told = w['whole'] % (raw['name'], full, ' + '.join('%s %s%s' % (OS[a['store']], '≤' if a['ceiling'] else '', a['revenue']) for a in apps)) if full else ''
        niche = sub(w['niche'] + ('：' if zh else ': ') + (wave['name'] if zh else wave['name_en'] or wave['name']), w['niche_line'] % (wave['all'], wave['earning'], wave['recent'], wave['recent_earning']), link(wave['url'], w['more']))
        niche += '<div class="sheet"><div class="row who head"><span></span><span></span><span>%s</span><span class="bh"></span><span>%s</span></div>%s</div>' % (e(w['entered']), e(w['month']), rows)
        niche += '<p class="note">%s%s</p>' % (e(told), e(w['sides']))
    others = ''
    if apple.get('portfolio'):
        others = sub(w['portfolio']) + '<div class="sheet">%s</div>' % ''.join('<a class="row" href="%s" target="_blank" rel="noopener"><span class="ico" data-t="%s"><img src="%s" alt="" loading="lazy" referrerpolicy="no-referrer"></span><b>%s</b><time>%s</time><span class="bar" style="--w:0"></span><span class="v cap">%s</span></a>' % (
            base.safe(p['url']), e(p['name'][:1]), base.safe(p['icon']), e(p['name']), e(p['since']), e(big(p['ratings'], zh))) for p in sorted(apple['portfolio'], key=lambda p: -p['ratings'])[:8])
    elif apple:
        others = '<p class="note">%s</p>' % e(w['alone'])

    # ---- growth
    number = lambda n: format(n or 0, ',')
    place = lambda k: {'web': w['web'], 'link': w['web']}.get(k, k)
    ads = ''
    if meta and meta['creatives']:
        ever = next((d['data']['total'] for d in dug(raw, 'meta-ads') if d['data']['status'] == 'ALL' and not d['data']['country']), None)
        mix = ('，' if zh else ', ').join('%s %d' % (place(k), v) for k, v in sorted(meta['landings'].items(), key=lambda x: -x[1]))
        shown = meta['creatives'][:meta['shown']] + [c for d in dug(raw, 'meta-ads') for c in d['data']['creatives'] if there(c.get('file'))]
        shown = list({c['id']: c for c in shown}.values())[:9]
        cards = ''.join('<a class="card" href="%s" target="_blank" rel="noopener">%s<span class="txt"><b>%s</b>%s<span class="meta">%s</span></span></a>' % (
            base.safe(c['url']), pic(c.get('file'), c['title'], w['ran' if c.get('live', True) else 'stopped'] % (c['days'] or 0)), e(c['title'] or w['no_words']), '<p>%s</p>' % e(c['body']) if c['body'] else '',
            e(' · '.join(x for x in (w[c['format']], w['versions'] % c['versions'] if c['versions'] > 1 else '', w['leads'] % ' / '.join(dict.fromkeys(place(x) for x in c['landings'])) if c['landings'] else '', c['cta']) if x))) for c in shown[:len(shown) // 3 * 3 or 3])
        chips = [e(x) for x in (w['us'] % number(meta['us']) if meta.get('us') else '', w['ever'] % number(ever) if ever else '', (w['new30'] % (meta['read'], meta['new30'])) if meta.get('new30') else '') if x]
        chips += ['<em>%s</em> %s<i>×%d</i>' % (e(w['titles']) if not i else '', e(k), v) for i, (k, v) in enumerate(list((meta.get('titles') or {}).items())[:5]) if v > 1]
        ads = sub(w['ads'], w['ads_line'] % (number(meta['running']), meta['read'], mix), link(meta['url'], w['ads_more'])) + '<div class="chips">%s</div><div class="three">%s</div>' % (''.join('<span>%s</span>' % x for x in chips), cards)
    months = ''
    if tube.get('months'):
        rows, quiet = tube['months'], min(m['median'] for m in tube['months'])
        top = max(m['median'] for m in rows) or 1
        bought = lambda m: m['like_rate'] is not None and m['like_rate'] < BOUGHT and m['median'] > 10 * quiet
        body = ''.join('<tr><td class="n">%s</td><td class="r">%d</td><td class="n"><span class="bar" style="--w:%.1f%%"></span>%s</td><td class="r%s">%s</td><td class="best"><a href="%s" target="_blank" rel="noopener">%s</a><span class="nw">%s</span>%s</td></tr>' % (
            m['month'], m['videos'], max(1.5, m['median'] / top * 100), big(m['median'], zh), ' low' if bought(m) else '', '?' if m['like_rate'] is None else '%.2f%%' % m['like_rate'], base.safe(m['best_url']), e(m['best'][:64]), e('（%s）' % (w['plays'] % big(m['best_plays'], zh)) if zh else ' (%s)' % (w['plays'] % big(m['best_plays'], zh))), '<span class="tag hot">%s</span>' % e(w['bought']) if bought(m) else '') for m in rows)
        channel = tube['channel']
        months = sub(w['youtube'], w['yt_line'] % (channel['name'], w['yt_subs'] % big(channel['subscribers'], zh) if channel['subscribers'] else '', len(tube['shorts'])), link(channel['url'], 'YouTube'))
        months += '<div class="tbl"><table><thead><tr><th>%s</th><th class="r">%s</th><th>%s</th><th class="r">%s</th><th>%s</th></tr></thead><tbody>%s</tbody></table></div><p class="note">%s%s</p>' % (tuple(e(w[k]) for k in ('yt_month', 'yt_n', 'yt_median', 'yt_rate', 'yt_best')) + (body, e(w['yt_cut']) if tube.get('more') else '', e(w['yt_note'])))
    clips = ''
    if tt and tt['videos']:
        every = sorted({v['id']: v for v in [v for d in dug(raw, 'tiktok-search') for v in d['data']['videos']] + tt['videos']}.values(), key=lambda v: -v['plays'])

        def column(title, line, videos, room):
            plays = sum(v['plays'] for v in videos)
            head = '<header><b>%s</b>%s<br>%s</header>' % (e(title), e(line), e(w['tt_sum'] % (big(plays, zh), '%.2f' % (sum(v['likes'] for v in videos) / (plays or 1) * 100), sum(v['promoted'] for v in videos), len(videos))))
            return '<div class="col">%s%s</div>' % (head, ''.join('<a class="clip" href="%s" target="_blank" rel="noopener"><span class="th%s">%s</span><span><strong>%s</strong><span>%s</span><p>@%s：%s</p><span class="tags">%s</span></span></a>' % (
                base.safe(v['url']), '' if there(v.get('file')) else ' bad', '<img src="%s" alt="" loading="lazy">' % there(v['file']) if there(v.get('file')) else '', e(big(v['plays'], zh)), ('<span class="low">%s</span>' if (v['like_rate'] or 0) < BOUGHT else '%s') % e(w['likes'] % v['like_rate']) + e(' · %s · ' % (w['comments'] % big(v['comments'], zh))) + '<span class="nw">%s</span>' % e(v['date']), e(v['author']), e(v['caption']),
                ''.join('<span class="tag%s">%s</span>' % (css, e(w[k])) for k, on, css in (('partner', v['partner'], ''), ('promoted', v['promoted'], '')) if on)) for v in videos[:room]))
        own, others_ = [v for v in every if v['official']], [v for v in every if not v['official']]
        columns = (column(w['tt_own'], w['tt_line'] % (tt['handle'], big(tt['followers'], zh)), own, 4) if own else '') + (column(w['tt_creators'], w['tt_creators_line'] % (len({v['author'] for v in others_}), len({v['author'] for v in others_ if v['partner']})), others_, 6) if others_ else '')
        clips = sub(w['tiktok']) + '<div class="%s">%s</div><p class="note">%s</p>' % ('duo' if own and others_ else 'one', columns, e(w['tt_note']))
    scripts = ''
    spoken = dug(raw, 'transcript')
    if spoken:
        def script(d):
            x = d['data']
            first = next((l['text'] for l in x['lines'] if len(l['text']) > 8 and not l['text'].startswith('[')), x['lines'][0]['text'])
            heat = w['plays'] % big(x['known']['plays'], zh) if x['known'].get('plays') else w['ran' if x['known'].get('live', True) else 'stopped'] % x['known']['days'] if x['known'].get('days') else ''
            whole = ''.join('<p>%s%s</p>' % ('<time>%d:%02d</time>' % divmod(l['at'], 60) if l['at'] is not None else '', e(l['text'])) for l in x['lines'])
            return '<details%s><summary><span>%s</span><b>“%s”</b><span>%s</span></summary><div class="in">%s<p>%s</p></div></details>' % (' open' if d is spoken[0] else '', e(x['name']), e(opening(first)), e(heat), whole, link(x['link'], w['open']))
        scripts = sub(w['scripts'], w['scripts_line']) + '<div class="fold-list">%s</div>' % ''.join(map(script, spoken))

    # ---- money
    gallery = prices = shots = ''
    screens = [s for s in (flow or {}).get('screens', []) if there(s.get('file'))]
    if screens:
        gallery = sub(w['flow'], w['flow_line'] % (flow['captured'].strip() or 'iPhone', flow['total']), link(flow['url'], 'Stringers')) + '<div class="strip whole">%s</div>' % ''.join(
            shot(s['file'], '%02d  %s' % (s['n'], s['copy']), '<span class="c">%s<i>%02d</i>%s</span>' % ('<em>%s</em>' % e(w['wall']) if s['paywall'] else '', s['n'], e(s['copy'])), ' wall' if s['paywall'] else '') for s in screens)
    if apple.get('prices') or (flow or {}).get('pricing'):
        prices = sub(w['prices']) if apple.get('prices') else ''
        prices += '<dl class="price">%s</dl>' % ''.join('<div><dt>%s</dt><dd>%s</dd></div>' % (e(p['name']), e(p['price'])) for p in sorted(apple['prices'], key=lambda p: float(re.sub(r'[^\d.]', '', p['price']) or 0))) if apple.get('prices') else ''
        prices += '<p class="note">%s</p>' % e(w['price_seen'] % flow['pricing']) if (flow or {}).get('pricing') else ''
    if any(map(there, store['shots'])):
        shots = sub(w['shots']) + '<div class="strip small">%s</div>' % ''.join(shot(p, '%s %d' % (w['shots'], i), '') for i, p in enumerate(store['shots'], 1) if there(p))

    # ---- voices
    def origin(r):
        """The line under a quote that says where it is from."""
        if not r:
            return ''
        name = link(r['link'], r['where'], '').replace(icon('out'), '') if r.get('link') else e(r['where'])
        rest = [e(w['found'] % r['likes'] if r.get('stars') else w['ups'] % number(r['likes']))] if r.get('likes') else []
        return '<footer>%s%s%s</footer>' % ('<b>%s</b> ' % ('★' * r['stars']) if r.get('stars') else '', name, ''.join(' · ' + x for x in rest + ([e(r['date'])] if r.get('date') else [])))
    seen = lambda text: origin(source_of(re.sub(r'(?m)^\s*(—|--).*$|[*“”"]', '', text), said_by))

    def points(rows, css=''):
        return ''.join('<div class="pain%s"><div><h4>%s</h4>%s</div><div>%s</div></div>' % (css, inline(said(p['theme'])), rich(p['take']), ''.join('<blockquote>%s%s</blockquote>' % (e(q), origin(source_of(q, said_by))) for q in p.get('quotes') or [])) for p in rows)
    r = store['reviews']
    counted = [x for x in (w['pain_line'] % (r['read'], r['low'], r['since']) if r['read'] and r.get('source', 'feed') == 'feed' else '', w['pain_play'] % r['play_low'] if r.get('play_low') else '') if x]
    pains = sub(w['pains'], ('；' if zh else '; ').join(counted)) + points(board['pain_points']) if board['pain_points'] else ''
    loves = sub(w['loves']) + points(board['loves'], ' love') if board['loves'] else ''
    threads = ''
    read = dug(raw, 'reddit-post', 'tiktok-comments', 'youtube-comments')
    if read:
        def talk(d):
            x, post = d['data'], d['data'].get('post') or {}
            heat = w['heat'] % (number(post['ups']), number(post['comments'])) if post else (w['plays'] % big(x['plays'], zh) if x.get('plays') else '')
            best = sorted((c for c in x['comments'] if len(c['text']) > 12), key=lambda c: -c['likes'])[:8]
            whole = ('<p>%s</p>' % e(post['text'][:900]) if post.get('text') else '') + '<ul>%s</ul>' % ''.join('<li>%s<i>%s</i></li>' % (e(c['text'][:420]), e(w['ups'] % number(c['likes']))) for c in best)
            return '<details%s><summary><span>%s</span><b>%s</b><span>%s</span></summary><div class="in">%s<p>%s</p></div></details>' % (' open' if d is read[0] else '', e(x['site']), e(x.get('title') or x['name']), e(' · '.join(y for y in (heat, w['read_n'] % len(x['comments'])) if y)), whole, link(x['link'], w['open']))
        threads = sub(w['threads'], w['threads_line']) + '<div class="fold-list">%s</div>' % ''.join(map(talk, read))

    gaps = [said(x) for x in board.get('gaps') or [] if said(x)] if isinstance(board.get('gaps'), list) else [said(board['gaps'])] if said(board.get('gaps')) else []
    used = {k: v for k, v in base.ICONS.items() if k in ('out', 'x', 'prev', 'next')}
    used.update(OWN_ICONS)

    blocks = {'niche': niche, 'portfolio': others, 'youtube': months, 'tiktok': clips, 'ads': ads, 'scripts': scripts, 'paywall': gallery, 'prices': prices, 'store': shots, 'pains': pains, 'loves': loves, 'threads': threads}
    if '<h3' not in others:                                             # one line of text is no piece of evidence of its own
        blocks.update(niche=niche and niche + others, portfolio='')
    parts, placed = [(h, apart(t)) for h, t in chapters(board)], set()

    def body(text):
        """The text of a chapter with the evidence where the agent put it, each piece once."""
        out = ''
        for i, piece in enumerate(PLACE.split(under(text))):
            if not i % 2:
                out += rich(piece, seen)
            elif piece.strip() not in placed:
                placed.add(piece.strip())
                out += blocks[piece.strip()]
        return out
    intro = ''.join(body(t) for h, t in parts if not h)
    written = [(inline(h), body(t)) for h, t in parts if h]
    plain_end = not PLACE.search(parts[-1][1])                            # a closing chapter of words only gets the frame
    rest = ''.join(blocks[n] for n in BLOCKS if n not in placed)
    last = len(written)
    written += [(e(w['rest']), rest)] if rest else []
    sections = ''.join('<section%s><h2 id="s%d">%s</h2><div class="body">%s</div></section>' % (' class="go"' if i == last and plain_end else '', i, h, t) for i, (h, t) in enumerate(written, 1))
    page, toc = outline(''.join([
        '<main><header id="overview"><div class="id">%s<b>%s</b></div>' % (face(store['icon'], raw['name']), e(raw['name'])),
        '<h1>%s</h1><div class="os">%s<span>%s</span></div><div class="verdict"><b>%s</b>%s</div>%s%s</header>' % (e(said(board['title'])), ''.join(link(a['url'], OS[a['store']], '') for a in apps), e(w['asof'] % raw['asof']), e(w['verdict']), inline(said(board['verdict'])), facts, intro),
        sections,
        '<section class="gaps"><h2 id="gaps">%s</h2><ul>%s</ul></section>' % (e(w['gaps']), ''.join('<li>%s</li>' % e(x) for x in gaps)) if gaps else '',
        '<footer class="ft"><p>%s</p><p>%s</p></footer></main>' % (e(w['foot'] % raw['asof']), e(w['rights'])),
    ]), ('overview', e(w['overview'])), w['toggle'])
    return ''.join([
        '<!doctype html>\n<html lang="%s"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>%s · %s</title>' % (w['lang'], e(raw['name']), e(w['board'])),
        '<meta name="robots" content="noindex,nofollow"><meta name="color-scheme" content="light"><meta name="theme-color" content="#fbfaf7"><link rel="icon" href="data:image/svg+xml,%s">' % e(
            base.LOGO.replace('<svg class="logo"', '<svg xmlns="http://www.w3.org/2000/svg"').replace('#', '%23').replace('"', "'")),
        '<style>%s</style><script>%s</script></head><body>' % (CSS, base.GUARD),
        '<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>%s</defs></svg>' % ''.join('<symbol id="i-%s" viewBox="0 0 16 16">%s</symbol>' % i for i in used.items()),
        '<header class="top"><button type="button" class="tool" id="menu" aria-controls="side" aria-expanded="true" data-fold="%s" data-unfold="%s">%s</button><div class="crumbs"><a href="%s" target="_blank" rel="noopener">%s<span>Stringers</span></a><span>%s</span><b title="%s">%s</b></div></header>' % (
            e(w['fold']), e(w['unfold']), icon('list'), w['home'], base.LOGO, e(w['board']), e(raw['name']), e(raw['name'])),
        '<nav class="side" id="side" aria-label="%s"><div class="side-h"><span>%s</span><button type="button" class="tool all" id="all" data-open="%s" data-close="%s"><span class="open">%s</span><span class="close">%s</span></button><button type="button" class="tool shut" aria-label="%s">%s</button></div><div class="tree">%s</div></nav><div class="veil" id="veil"></div><div class="tip" id="tip" aria-hidden="true"></div>' % (
            e(w['outline']), e(w['outline']), e(w['open_all']), e(w['close_all']), icon('open'), icon('close'), e(w['close']), icon('x'), toc),
        page,
        '<dialog class="box" id="box"><img alt=""><p></p><button type="button" class="x" aria-label="%s">%s</button><button type="button" class="p" data-step="-1" aria-label="%s">%s</button><button type="button" class="n" data-step="1" aria-label="%s">%s</button></dialog>' % (
            e(w['close']), icon('x'), e(w['prev']), icon('prev'), e(w['next']), icon('next')),
        '<script>%s</script></body></html>\n' % JS,
    ])


def main():
    folder, may_open = base.arguments(sys.argv[1:], 'usage: teardown-report.py DIR [--no-open]', die)
    raw, board = base.load(folder, 'raw.json'), base.load(folder, 'teardown.json')
    if not isinstance(board, dict):
        die('teardown.json must be one object')
    check(board)
    target = os.path.join(folder, 'report.html')
    with open(target, 'w', encoding='utf-8') as f:
        f.write(build(board, raw, folder))
    odd = strangers(board, raw, [dict(r, bare=bare(r['text'])) for r in voices(raw)])
    if odd:
        print('not word for word in the evidence, fine only if you read them elsewhere:\n- ' + '\n- '.join(map(str, odd)))
    if SHOP['missing']:
        print('no such picture in evidence/, left out: ' + ', '.join(dict.fromkeys(SHOP['missing'])) + '. Section 13 of dossier.txt lists every path')
    if SHOP['notes']:
        print('charts to look at again:\n- ' + '\n- '.join(SHOP['notes']))
    print('in the text: %d pictures in place, %d charts' % (SHOP['figures'], SHOP['charts']))
    print('pictures are in %s: keep them next to the page' % os.path.join(folder, 'evidence'))
    base.hand_over(target, may_open)


if __name__ == '__main__':
    main()
