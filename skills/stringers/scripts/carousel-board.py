#!/usr/bin/env python3
"""Compile a photo carousel deliverable (carousel.json + slide PNGs) into the finalized Stringers board.

    python3 carousel-board.py DIR [--no-open]         # reads DIR/carousel.json, writes DIR/board.html
    python3 carousel-board.py --list-bgm [--lang zh|en]

Matches the unified Stringers warm-paper visual system (#faf9f5 paper, #f3f1ea stage, #0d7a53 accent):
vertical-scroll stack of 5-6 creative sets. Each set pairs a realistic iPhone Photo Mode player on the
left (with 1-row Play + 3-track cached TikTok/Douyin hot-song switcher below) and clean editorial copy
+ floating post draft card + magazine-footnote inspirations + one primary "Copy set for Agent" button
on the right, followed by a full-width horizontal row of all individual slides synced with the phone.
Standard library only.
"""
import argparse
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BGM_FILE = os.path.normpath(os.path.join(HERE, '..', 'references', 'carousel-bgm.json'))


def sibling(name):
    spec = importlib.util.spec_from_file_location(re.sub(r'\W', '_', name[:-3]), os.path.join(HERE, name))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


base = sibling('early-birds-report.py')
e = base.e
LOGO = base.LOGO

WORDS = {
    'zh': dict(
        lang='zh-CN', home='https://stringers.io/', board='爆款图文轮播',
        jump_aria='跳到方案', set_prefix='方案',
        play='播放', pause='暂停', bgm='配乐', prev_song='上一首', next_song='下一首',
        copy_cap='复制文案', copied_cap='已复制',
        copy_agent='复制方案发给 Agent', copied_agent='已复制，粘贴给 Agent',
        comm_tip='企业号请换商用库',
        org_tag='未见投流迹象', bst_tag='疑投流',
        caveat_prefix='发前注意：',
        slides_unit='张', entry_tpl='App 第 {n} 张露面',
        sets_unit='套方案', items_unit='张成品',
        toast_agent='已复制方案 {no}，直接粘贴给你的 Agent',
        toast_cap_fail='复制失败，请手动选中文案',
        toast_audio_err='这首试听暂时连不上，可以换一首',
        dl_slide='下载这张',
        foot='热歌试听来自 Apple 官方 30 秒片段。对标数据为第三方估算与抽样，仅供创意借鉴。',
        iter_prompt='请基于这套方案继续推进（如：调整某几页文案 / 替换成我的真机截图 / 按这个套路再扩写 3 套新选题）：',
    ),
    'en': dict(
        lang='en', home='https://stringers.io/en/', board='Photo Carousels',
        jump_aria='Jump to set', set_prefix='Set',
        play='Play', pause='Pause', bgm='Music', prev_song='Previous track', next_song='Next track',
        copy_cap='Copy caption', copied_cap='Copied',
        copy_agent='Copy set for Agent', copied_agent='Copied — paste to Agent',
        comm_tip='Commercial Library for Business / Spark',
        org_tag='No boost signal', bst_tag='Boosted',
        caveat_prefix='Note: ',
        slides_unit='slides', entry_tpl='App enters Slide {n}',
        sets_unit='sets', items_unit='slides',
        toast_agent='Copied Set {no} — paste back to your Agent',
        toast_cap_fail='Copy failed — please select the caption manually',
        toast_audio_err='Preview temporarily unavailable — try switching tracks',
        dl_slide='Download PNG',
        foot='30s song previews stream from Apple iTunes CDN. Reference views and revenue are third-party estimates.',
        iter_prompt='Iterate on this set (e.g. tweak slide copy / swap in my real screenshots / spin 3 more variants in this style):',
    ),
}


def load_bgm_catalog():
    if not os.path.exists(BGM_FILE):
        return []
    with open(BGM_FILE, encoding='utf-8') as f:
        return json.load(f)


def resolve_tracks(raw_tracks, catalog, lang):
    by_id = {t['id']: t for t in catalog}
    out = []
    seen = set()
    for item in (raw_tracks or []):
        t = None
        if isinstance(item, str):
            t = by_id.get(item.strip())
        elif isinstance(item, dict):
            if item.get('id') and item['id'] in by_id:
                t = dict(by_id[item['id']])
                for k in ('title', 'artist', 'note', 'preview_url', 'artwork'):
                    if item.get(k):
                        t[k] = item[k]
            elif item.get('preview_url') and item.get('title'):
                t = {
                    'id': item.get('id') or re.sub(r'\W+', '-', item['title'].lower()).strip('-'),
                    'title': item['title'],
                    'artist': item.get('artist', ''),
                    'note': item.get('note', ''),
                    'artwork': item.get('artwork', ''),
                    'preview_url': item['preview_url'],
                }
        if t and t.get('preview_url') and t['preview_url'] not in seen:
            seen.add(t['preview_url'])
            out.append(t)
    if not out and catalog:
        pref = [t for t in catalog if t.get('lang') == ('zh' if lang == 'zh' else 'en')] or catalog
        out = pref[:3]
    return out[:3]


def infer_app_slides(raw_set, slides):
    explicit = raw_set.get('app_slides')
    if isinstance(explicit, list) and explicit:
        nums = [int(n) for n in explicit if str(n).isdigit() and 1 <= int(n) <= len(slides)]
        if nums:
            return nums
    hits = [i for i, sl in enumerate(slides, 1)
            if any(k in (sl.get('role') or '').lower() for k in ('app', '真机', '产品', '解法', '露面', 'product', 'ui'))]
    if hits:
        return hits
    entry = str(raw_set.get('app_entry') or '')
    m = [int(x) for x in re.findall(r'\d+', entry) if 1 <= int(x) <= len(slides)]
    return m or [min(4, len(slides))]


def normalize_plan(plan, folder, catalog):
    lang = 'en' if str(plan.get('lang') or 'zh').lower().startswith('en') else 'zh'
    sets = plan.get('sets') or []
    if not sets:
        raise ValueError('carousel.json must contain a non-empty "sets" list')
    icon = (plan.get('icon') or '').strip()
    if icon and not re.match(r'^(https?:|data:)', icon):
        if not os.path.isfile(os.path.join(folder, icon)):
            icon = ''
    norm_sets = []
    for idx, s in enumerate(sets, 1):
        slides = []
        for sidx, sl in enumerate(s.get('slides') or [], 1):
            if isinstance(sl, str):
                sl = {'image': sl}
            img = (sl.get('image') or '').strip()
            if not img:
                raise ValueError(f'set {idx} slide {sidx} is missing "image"')
            if not re.match(r'^(https?:|data:)', img):
                full = os.path.join(folder, img)
                if not os.path.isfile(full):
                    raise ValueError(f'set {idx} slide {sidx} image not found: {full}')
            slides.append({
                'image': img,
                'role': sl.get('role') or f'Slide {sidx}',
                'note': sl.get('note') or '',
            })
        if not slides:
            raise ValueError(f'set {idx} has no slides')
        norm_sets.append({
            'id': s.get('id') or f'set-{idx}',
            'name': s.get('name') or (f'方案 {idx}' if lang == 'zh' else f'Set {idx}'),
            'angle': s.get('angle') or s.get('name') or f'Set {idx}',
            'lede': s.get('lede') or '',
            'thesis': s.get('thesis') or '',
            'app_entry': s.get('app_entry') or '',
            'app_slides': infer_app_slides(s, slides),
            'platform': s.get('platform') or 'TikTok Photo Mode',
            'handle': s.get('handle') or plan.get('handle') or '@app.official',
            'caption': s.get('caption') or '',
            'hashtags': s.get('hashtags') or '',
            'caveat': s.get('caveat') or '',
            'inspirations': s.get('inspirations') or [],
            'bgm': resolve_tracks(s.get('bgm'), catalog, lang),
            'slides': slides,
        })
    return {
        'title': plan.get('title') or ('图文轮播方案' if lang == 'zh' else 'Photo Carousel Board'),
        'app': plan.get('app') or '',
        'icon': icon,
        'subtitle': plan.get('subtitle') or '',
        'asof': plan.get('asof') or '',
        'lang': lang,
        'sets': norm_sets,
    }


def render_html(data):
    w = WORDS[data['lang']]
    payload = json.dumps(data, ensure_ascii=False).replace('</', '<\\/')
    words_json = json.dumps(w, ensure_ascii=False).replace('</', '<\\/')
    favicon = f'<link rel="icon" href="{e(data["icon"])}">' if data.get('icon') else ''

    return f'''<!doctype html>
<html lang="{e(w['lang'])}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="color-scheme" content="light">
<meta name="theme-color" content="#faf9f5">
<title>{e(data['title'])} · Stringers</title>
{favicon}
<style>
:root{{
  color-scheme:light;
  --bg:#faf9f5; --stage:#f3f1ea; --card:#fff;
  --ink:#121211; --ink2:#4a4945; --ink3:#84827b; --line:#e5e2d9;
  --up:#0d7a53; --up-bg:rgba(13,122,83,.09);
  --sans:-apple-system,BlinkMacSystemFont,"SF Pro Text","Inter","Segoe UI","PingFang SC","Hiragino Sans GB","Noto Sans CJK SC","Source Han Sans SC","Microsoft YaHei",sans-serif;
  --mono:ui-monospace,"SF Mono",SFMono-Regular,Menlo,Consolas,"PingFang SC","Noto Sans CJK SC",monospace;
  --ease:cubic-bezier(.22,.8,.24,1);
  --pw:276px; --bez:8px;
  --sw:calc(var(--pw) - 2*var(--bez));
  --ph:calc(var(--sw)*19.5/9 + 2*var(--bez));
}}
*{{box-sizing:border-box;margin:0;padding:0}}
html{{scroll-behavior:smooth;-webkit-text-size-adjust:100%}}
body{{background:var(--bg);color:var(--ink);font-family:var(--sans);-webkit-font-smoothing:antialiased;overflow-x:clip}}
a{{color:inherit;text-decoration:none}}
button{{font:inherit;color:inherit;border:0;background:none;cursor:pointer;-webkit-tap-highlight-color:transparent}}
img{{display:block}}
svg{{display:block;flex:none}}
:focus-visible{{outline:2px solid var(--up);outline-offset:3px;border-radius:8px}}

.wrap{{max-width:1120px;margin:0 auto;padding:12px 28px 60px}}

/* Top bar & header */
.top{{display:flex;align-items:center;justify-content:space-between;height:40px}}
.brand{{display:flex;align-items:center;gap:9px;font-size:13.5px}}
.brand svg{{width:20px;height:20px}}
.brand a{{display:flex;align-items:center;gap:8px;font-weight:650}}
.brand i{{font-style:normal;color:#bfbaad}}
.brand span{{color:var(--ink2);white-space:nowrap}}
.jump{{display:flex;gap:2px;margin-right:-10px}}
.jump a{{font:500 12.5px/1 var(--mono);color:var(--ink3);padding:10px;transition:color .2s}}
.jump a:hover,.jump a.on{{color:var(--ink)}}
.hd{{display:flex;align-items:center;gap:14px;padding:10px 0 20px}}
.hd img{{width:48px;height:48px;border-radius:12px;box-shadow:0 0 0 1px rgba(18,18,17,.06);object-fit:cover}}
.hd h1{{font-size:23px;line-height:1.25;font-weight:700;letter-spacing:-.02em}}
.hd p{{margin-top:3px;font-size:12.5px;line-height:1.5;color:var(--ink3)}}

/* Sets */
.sets{{display:grid;gap:24px}}
.set{{background:var(--card);border-radius:22px;overflow:hidden;box-shadow:0 0 0 1px var(--line),0 18px 36px -32px rgba(18,18,17,.24);scroll-margin-top:14px;transition:box-shadow .3s}}
.set.copied-hi{{box-shadow:0 0 0 1.5px var(--up),0 18px 36px -32px rgba(18,18,17,.24)}}
.hero{{display:grid;grid-template-columns:calc(var(--pw) + 84px) minmax(0,1fr);column-gap:36px;padding:24px 36px 18px 24px}}

/* Left: realistic iPhone Photo Mode player */
.deck{{position:relative;display:flex;flex-direction:column;align-items:center}}
.phone{{position:relative;width:var(--pw);height:var(--ph);padding:var(--bez);border-radius:46px;
  background:linear-gradient(115deg,#6d6b67 0%,#2b2a29 9%,#3b3a38 32%,#1d1c1c 52%,#454441 78%,#2a2928 91%,#777570 100%);
  box-shadow:0 26px 46px -28px rgba(18,18,17,.52),0 8px 18px -12px rgba(18,18,17,.28)}}
.phone::before{{content:"";position:absolute;inset:2px;border-radius:44px;background:#060606;box-shadow:inset 0 0 0 1px rgba(255,255,255,.07)}}
.key{{position:absolute;width:2.5px;border-radius:2px;background:linear-gradient(90deg,#1f1e1e,#5b5955)}}
.key.l{{left:-2px}}.key.r{{right:-2px;transform:scaleX(-1)}}
.screen{{position:relative;width:var(--sw);height:100%;border-radius:38px;overflow:hidden;background:#000;color:#fff;cursor:pointer;touch-action:pan-y;user-select:none;-webkit-user-select:none;isolation:isolate}}
.screen:focus-visible{{outline-offset:-4px;border-radius:38px}}
.sb{{position:absolute;inset:0 0 auto;height:40px;display:flex;align-items:center;justify-content:space-between;padding:3px 20px 0 26px;font-size:12.5px;font-weight:650;letter-spacing:-.01em}}
.isl{{position:absolute;top:9px;left:50%;width:76px;height:21px;margin-left:-38px;border-radius:11px;background:#050505;box-shadow:0 0 0 1px rgba(255,255,255,.1)}}
.isl::after{{content:"";position:absolute;right:6px;top:6.5px;width:8px;height:8px;border-radius:50%;background:radial-gradient(circle at 40% 38%,#2c3a5c 0 18%,#10131d 45%,#07080b 100%)}}
.segs{{position:absolute;top:43px;left:10px;right:10px;display:flex;gap:3px}}
.segs span{{flex:1;height:2px;border-radius:2px;background:rgba(255,255,255,.26);overflow:hidden}}
.segs i{{display:block;height:100%;background:#fff;border-radius:2px;transform:scaleX(0);transform-origin:left}}
.segs .done i,.segs .cur i{{transform:scaleX(1)}}
.playing .segs .cur i{{animation:fill 3.2s linear both}}
@keyframes fill{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}
.view{{position:absolute;top:51px;left:0;width:100%;aspect-ratio:4/5;overflow:hidden;background:#111}}
.track{{display:flex;height:100%;transition:transform .46s var(--ease);will-change:transform}}
.track.drag,.track.cut{{transition:none}}
.track img{{width:100%;height:100%;flex:none;object-fit:contain;-webkit-user-drag:none;pointer-events:none}}
.track.cut{{animation:cut .4s ease}}
@keyframes cut{{from{{opacity:.25}}to{{opacity:1}}}}
.go{{position:absolute;left:50%;top:48%;width:42px;height:42px;margin:-21px 0 0 -21px;border-radius:50%;display:grid;place-items:center;
  background:rgba(38,38,36,.5);-webkit-backdrop-filter:blur(14px) saturate(1.3);backdrop-filter:blur(14px) saturate(1.3);
  box-shadow:inset 0 0 0 1px rgba(255,255,255,.26),0 8px 24px -8px rgba(0,0,0,.4);transition:opacity .28s,transform .28s var(--ease)}}
.go svg{{margin-left:2px}}
.go:focus-visible{{border-radius:50%;outline-color:#fff}}
.screen:hover .go{{transform:scale(1.05)}}
.playing .go,.browse .go{{opacity:0;transform:scale(.86);pointer-events:none}}
.post{{position:absolute;left:13px;right:13px;top:calc(51px + var(--sw)*1.25 + 12px);font-size:11.5px;line-height:1.42}}
.post b{{display:block;font-size:12px;font-weight:650;letter-spacing:-.005em}}
.post p{{margin-top:4px;color:rgba(255,255,255,.82);display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;overflow:hidden}}
.song{{position:absolute;left:13px;right:12px;bottom:56px;display:flex;align-items:center;justify-content:space-between;gap:14px;font-size:11px;color:rgba(255,255,255,.82)}}
.song>span{{display:flex;align-items:center;gap:6px;min-width:0}}
.song em{{font-style:normal;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.disc{{width:28px;height:28px;flex:none;border-radius:50%;padding:5px;background:radial-gradient(circle,#3a3a3a 0 45%,#1a1a1a 47% 60%,#2b2b2b 62% 74%,#151515 76%);animation:spin 7s linear infinite paused}}
.disc img{{width:100%;height:100%;border-radius:50%;object-fit:cover}}
.playing .disc{{animation-play-state:running}}
@keyframes spin{{to{{transform:rotate(1turn)}}}}
.reply{{position:absolute;left:13px;right:13px;bottom:19px;height:28px;display:flex;align-items:center;gap:11px;color:rgba(255,255,255,.88)}}
.reply span{{flex:1;height:28px;border-radius:14px;background:rgba(255,255,255,.1);color:rgba(255,255,255,.5);font-size:11px;line-height:28px;padding:0 11px}}
.reply svg{{width:17px;height:17px}}
.home{{position:absolute;left:50%;bottom:6px;width:92px;height:4px;margin-left:-46px;border-radius:3px;background:#fff}}

.arr{{position:absolute;top:calc(var(--ph)/2 - 19px);width:38px;height:38px;border-radius:50%;display:grid;place-items:center;color:#a9a59a;transition:color .2s,background .2s}}
.arr:hover{{color:var(--ink);background:var(--stage)}}
.arr:focus-visible{{border-radius:50%}}
.arr.p{{left:0}}.arr.n{{right:0}}

/* Track bar: flush with iPhone width */
.bar{{position:relative;display:flex;align-items:center;width:var(--pw);height:44px;margin-top:16px;padding:0 5px 0 3px;border-radius:14px;
  background:linear-gradient(#f7f5ef,#f2f0e8);
  box-shadow:inset 0 0 0 1px rgba(74,66,40,.085),inset 0 1.5px 0 rgba(255,255,255,.85),0 1px 2px rgba(74,66,40,.07)}}
.bar button{{display:grid;place-items:center;flex:none;height:44px;color:var(--ink3);transition:color .18s}}
@media (hover:hover){{.bar button:hover{{color:var(--ink)}}.dot:hover i{{background:#6d6a61}}}}
.bar button:focus-visible{{outline-offset:-6px;border-radius:12px}}
.bar .pp{{width:var(--ppw,30px);color:var(--ink)}}
.bar .pp svg{{grid-area:1/1;transition:opacity .18s,transform .18s var(--ease)}}
.bar .pp .b,.playing .bar .pp .a{{opacity:0;transform:scale(.7)}}
.playing .bar .pp .b{{opacity:1;transform:none}}
.bar .pp:active svg,.bar .st:active svg{{transform:scale(.86)}}
.cov{{position:relative;flex:none;width:24px;height:24px;border-radius:6px;overflow:hidden;background:#e4e0d4}}
.cov img{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:0;transition:opacity .18s}}
.cov img.on{{opacity:1}}
.cov::after{{content:"";position:absolute;inset:0;border-radius:6px;box-shadow:inset 0 0 0 1px rgba(18,18,17,.1)}}
.nm{{position:relative;flex:1;min-width:0;margin:0 5px 0 8px;height:20px;overflow:hidden;font-size:12.5px;line-height:20px;font-weight:600;letter-spacing:-.008em;color:var(--ink)}}
.nm span{{position:absolute;left:0;top:0;white-space:nowrap}}
.nm.long{{-webkit-mask:linear-gradient(90deg,#000 calc(100% - 14px),transparent);mask:linear-gradient(90deg,#000 calc(100% - 14px),transparent)}}
.playing .nm.long i,.nm.long:hover i{{animation:pan 7s ease-in-out .6s infinite alternate}}
.nm i{{display:inline-block;font-style:normal}}
@keyframes pan{{0%,18%{{transform:none}}82%,100%{{transform:translateX(var(--ov,0))}}}}
.bar .st{{width:var(--stw,20px)}}
.dots{{display:flex;flex:none}}
.bar .dot{{padding:0 var(--dp,3.5px)}}
.dot i{{display:block;width:5px;height:5px;border-radius:3px;background:#b8b3a4;transition:width .22s var(--ease),background .18s}}
.bar .dot.on i{{width:14px;background:var(--ink)}}
.prog{{position:absolute;left:14px;right:14px;bottom:0;height:1.5px;border-radius:1px;overflow:hidden;opacity:0;transition:opacity .25s;pointer-events:none}}
.prog i{{display:block;height:100%;border-radius:1px;background:var(--up);transform:scaleX(0);transform-origin:left}}
.playing .prog{{opacity:1}}
.held .prog{{opacity:.4}}
.tip{{position:absolute;z-index:3;right:0;top:calc(100% + 6px);max-width:100%;padding:0 9px;height:25px;border-radius:8px;background:#fff;box-shadow:0 0 0 1px rgba(74,66,40,.1),0 8px 18px -10px rgba(74,66,40,.4);font-size:11.5px;line-height:25px;color:var(--ink2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;opacity:0;transform:translateY(-3px);transition:opacity .15s,transform .15s var(--ease);pointer-events:none}}
.tip.on{{opacity:1;transform:none}}

/* Right: editorial copy + floating draft card + magazine refs + single primary action */
.info{{height:var(--ph);min-height:max-content;display:flex;flex-direction:column;justify-content:space-between;gap:16px;padding-top:2px}}
.lead h2{{display:flex;gap:11px;font-size:25px;line-height:1.25;font-weight:700;letter-spacing:-.022em}}
.lead h2 span{{font-weight:300;color:#aaa69b;letter-spacing:-.03em;font-variant-numeric:tabular-nums}}
.lead p{{margin-top:9px;font-size:15px;line-height:1.65;color:var(--ink2);text-wrap:pretty}}
.lead small{{display:block;margin-top:7px;font-size:12px;line-height:1.5;color:var(--ink3)}}

.draft{{border-radius:16px;padding:16px 20px 0;background:linear-gradient(#fff,#fefdfb);box-shadow:0 0 0 1px rgba(18,18,17,.065),0 16px 34px -26px rgba(74,66,40,.35),0 2px 6px -4px rgba(74,66,40,.12)}}
.who{{display:flex;align-items:center;gap:8px;font-size:13px;font-weight:600}}
.who img{{width:24px;height:24px;border-radius:50%;object-fit:cover}}
.who .mono-av{{width:24px;height:24px;border-radius:50%;background:var(--ink);color:#fff;font-size:11px;font-weight:700;display:grid;place-items:center}}
.cp{{margin:-4px -6px -4px auto;display:flex;align-items:center;gap:5px;height:32px;padding:0 11px;border-radius:16px;font-size:12.5px;font-weight:600;color:var(--ink2);transition:background .2s,color .2s}}
.cp:hover{{background:var(--stage);color:var(--ink)}}
.cp.ok{{color:var(--up);background:var(--up-bg)}}
.draft blockquote{{margin-top:11px;font-size:17px;line-height:1.48;font-weight:500;letter-spacing:-.01em;text-wrap:pretty;white-space:pre-line}}
.tags{{margin-top:9px;font-size:13px;line-height:1.55;color:var(--ink3);display:flex;flex-wrap:wrap;column-gap:8px}}
.bgm{{display:flex;margin-top:12px;padding-bottom:16px;font-size:12px;line-height:1.5;color:var(--ink3);white-space:nowrap}}
.bgm span{{min-width:0;overflow:hidden;text-overflow:ellipsis}}
.bgm em{{flex:none;font-style:normal;white-space:pre}}

.src-area{{display:grid;gap:12px}}
.refs{{display:grid;gap:10px;list-style:none;counter-reset:r}}
.refs li{{position:relative;padding-left:18px;counter-increment:r}}
.refs li::before{{content:counter(r);position:absolute;left:0;top:2px;font:500 11px/1.4 var(--mono);color:var(--ink3)}}
.src{{display:flex;flex-wrap:wrap;align-items:baseline;column-gap:10px;font-size:13px;line-height:1.5}}
.src a{{font-weight:650;white-space:nowrap}}
.src a u{{text-decoration:underline;text-decoration-color:#cfcabd;text-decoration-thickness:1px;text-underline-offset:3px;transition:text-decoration-color .2s}}
.src a:hover u{{text-decoration-color:var(--ink)}}
.src a i{{font-style:normal;font-weight:400;color:var(--ink3);margin-left:3px}}
.src code{{font:11.5px/1.4 var(--mono);color:var(--ink3);letter-spacing:-.01em;white-space:nowrap}}
.src em{{font-style:normal;font-size:11.5px;color:var(--ink3);white-space:nowrap}}
.src em::before{{content:"";display:inline-block;width:6px;height:6px;margin-right:4px;border-radius:50%;box-shadow:inset 0 0 0 1.2px #a9a59a;vertical-align:1px}}
.src em.org{{color:var(--up)}}
.src em.org::before{{background:var(--up);box-shadow:none}}
.refs li:only-child{{padding-left:0}}
.refs li:only-child::before{{content:none}}
.refs p{{margin-top:2px;font-size:12.5px;line-height:1.55;color:var(--ink2);text-wrap:pretty}}
.note{{border-left:1.5px solid #cfcabd;padding-left:12px;font-size:12px;line-height:1.55;color:var(--ink3);text-wrap:pretty}}

.acts{{display:flex;align-items:center}}
.btn{{height:42px;padding:0 22px;border-radius:21px;display:inline-flex;align-items:center;justify-content:center;gap:7px;font-size:14px;font-weight:600;white-space:nowrap;transition:background .2s,color .2s,transform .15s}}
.btn:active{{transform:scale(.98)}}
.btn:focus-visible{{border-radius:21px}}
.btn.pri{{background:var(--ink);color:#fff}}
.btn.pri:hover{{background:#2c2b29}}
.btn.pri.ok{{background:var(--up);color:#fff}}

/* Bottom: compact full-width slide strip */
.strip{{background:var(--stage);padding:20px 36px 18px;display:grid;grid-template-columns:repeat(var(--k,5),minmax(0,1fr));gap:16px}}
.cell{{min-width:0}}
.th{{display:block;width:100%;aspect-ratio:4/5;border-radius:11px;position:relative;background:#e9e6dc;transition:transform .3s var(--ease)}}
.th img{{width:100%;height:100%;object-fit:cover;border-radius:11px;box-shadow:0 0 0 1px rgba(18,18,17,.05),0 10px 20px -14px rgba(18,18,17,.38)}}
.th::after{{content:"";position:absolute;inset:-4px;border-radius:15px;border:2px solid var(--up);opacity:0;transition:opacity .25s}}
.th:hover{{transform:translateY(-2px)}}
.th:focus-visible{{border-radius:11px;outline-offset:5px}}
.cell.cur .th::after{{opacity:.38}}
.playing .cell.cur .th::after{{opacity:1}}
.lb{{display:flex;align-items:center;gap:4px;margin-top:10px;min-height:20px;line-height:1.3;font-size:12.5px;font-weight:600}}
.lb.app{{color:var(--up)}}
.lb img{{width:14px;height:14px;flex:none;border-radius:3.5px;margin-left:2px;object-fit:cover}}
.lb a{{flex:none;margin:0 -8px 0 auto;width:30px;height:30px;border-radius:50%;display:grid;place-items:center;color:var(--ink3);transition:color .2s,background .2s}}
.lb a:hover{{color:var(--ink);background:rgba(18,18,17,.06)}}
.cell p{{margin-top:3px;font-size:11.5px;line-height:1.5;color:var(--ink2);text-wrap:pretty}}

.ft{{margin-top:28px;text-align:center;font-size:12px;line-height:1.7;color:var(--ink3)}}

.toast{{position:fixed;z-index:30;left:50%;bottom:calc(26px + env(safe-area-inset-bottom));transform:translate(-50%,8px);width:max-content;max-width:calc(100vw - 40px);padding:10px 18px;border-radius:20px;background:var(--ink);color:#fff;font-size:13px;font-weight:500;opacity:0;pointer-events:none;transition:opacity .22s,transform .22s var(--ease)}}
.toast.on{{opacity:1;transform:translate(-50%,0)}}

@media (max-width:1180px) and (min-width:1001px){{
  .hero{{column-gap:28px;padding-right:32px}}
  .strip{{padding-inline:32px;gap:18px}}
}}
@media (max-width:1000px){{
  :root{{--pw:min(340px,calc(100vw - 32px))}}
  .wrap{{padding:8px 0 48px}}
  .top,.hd{{margin-inline:20px}}
  .jump a{{padding:9px 6px}}
  .hd{{gap:13px;padding:8px 0 20px}}
  .hd img{{width:46px;height:46px;border-radius:11px}}
  .hd h1{{font-size:21px}}
  .hd p{{font-size:12.5px;margin-top:2px}}
  .sets{{gap:20px}}
  .set{{border-radius:0;scroll-margin-top:0;display:flex;flex-direction:column}}
  .hero{{display:contents}}
  .deck{{order:1;padding:14px 0 20px}}
  .strip{{order:2}}
  .info{{order:3}}
  .arr{{display:none}}
  .bar{{height:48px;--ppw:38px;--stw:30px;--dp:6px}}
  .bar button{{height:48px}}
  .strip{{display:flex;gap:16px;overflow-x:auto;padding:24px 20px 22px;scroll-snap-type:x proximity;scroll-padding-left:20px;scrollbar-width:none;overscroll-behavior-x:contain}}
  .strip::-webkit-scrollbar{{display:none}}
  .cell{{flex:0 0 164px;scroll-snap-align:start}}
  .cell:last-child{{box-sizing:content-box;padding-right:20px}}
  .info{{height:auto;gap:26px;padding:28px 20px 30px;max-width:640px;width:100%;margin-inline:auto}}
  .lead h2{{font-size:25px;gap:10px}}
  .lead p{{font-size:16px;margin-top:10px}}
  .draft{{padding:18px 18px 0}}
  .draft blockquote{{font-size:18.5px;margin-top:14px}}
  .src code{{order:3;flex-basis:100%}}
  .acts .btn{{width:100%}}
  .ft{{margin-inline:20px}}
}}
@media (prefers-reduced-motion:reduce){{
  html{{scroll-behavior:auto}}
  .track,.go,.th,.toast,.btn,.bar *{{transition:none}}
  .disc,.track.cut,.nm i{{animation:none!important}}
}}
</style>
</head>
<body>
<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
  <symbol id="i-play" viewBox="0 0 12 12"><path fill="currentColor" d="M2.2 1.3c0-.6.7-1 1.2-.7l7 4.7c.5.3.5 1 0 1.4l-7 4.7c-.5.3-1.2 0-1.2-.7z"/></symbol>
  <symbol id="i-pause" viewBox="0 0 12 12"><path fill="currentColor" d="M2 1.6c0-.4.3-.6.6-.6h1.6c.4 0 .6.2.6.6v8.8c0 .4-.2.6-.6.6H2.6c-.3 0-.6-.2-.6-.6zM7.2 1.6c0-.4.3-.6.6-.6h1.6c.3 0 .6.2.6.6v8.8c0 .4-.3.6-.6.6H7.8c-.3 0-.6-.2-.6-.6z"/></symbol>
  <symbol id="i-note" viewBox="0 0 12 12"><path fill="currentColor" d="M10.3.9 4.6 2.1a.8.8 0 0 0-.6.8v4.9a2 2 0 1 0 1 1.7V4.4l4.7-1v3.3a2 2 0 1 0 1 1.7V1.3a.4.4 0 0 0-.4-.4z"/></symbol>
  <symbol id="i-l" viewBox="0 0 20 20"><path fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" d="m12 4.5-5.5 5.5 5.5 5.5"/></symbol>
  <symbol id="i-r" viewBox="0 0 20 20"><path fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" d="m8 4.5 5.5 5.5L8 15.5"/></symbol>
  <symbol id="i-copy" viewBox="0 0 16 16"><g fill="none" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"><rect x="5.5" y="5.5" width="8" height="8" rx="2"/><path stroke-linecap="round" d="M10.5 3.2A1.7 1.7 0 0 0 9 2.5H4.5a2 2 0 0 0-2 2V9c0 .6.3 1.2.7 1.5"/></g></symbol>
  <symbol id="i-ok" viewBox="0 0 16 16"><path fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" d="m3.5 8.5 3 3 6-7"/></symbol>
  <symbol id="i-dl" viewBox="0 0 16 16"><path fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round" d="M8 2.5v7.5m-3-3 3 3 3-3M3 13.3h10"/></symbol>
  <symbol id="i-like" viewBox="0 0 22 22"><path fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" d="M11 18.5S3 14 3 8.3C3 5.7 5 4 7.1 4 8.8 4 10.2 4.9 11 6.3 11.8 4.9 13.2 4 14.9 4 17 4 19 5.7 19 8.3 19 14 11 18.5 11 18.5z"/></symbol>
  <symbol id="i-save" viewBox="0 0 22 22"><path fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" d="M5.5 3.5h11v15L11 14.6l-5.5 3.9z"/></symbol>
  <symbol id="i-share" viewBox="0 0 22 22"><path fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" d="M12.5 4 20 10.5 12.5 17v-3.7C7.5 13.3 4.5 15 2.5 18c.3-5.5 3.5-9.7 10-10.3z"/></symbol>
  <symbol id="i-stat" viewBox="0 0 66 13"><g fill="currentColor"><rect x="0" y="8" width="3" height="4" rx=".8"/><rect x="4.7" y="5.7" width="3" height="6.3" rx=".8"/><rect x="9.4" y="3.3" width="3" height="8.7" rx=".8"/><rect x="14.1" y="1" width="3" height="11" rx=".8"/><path d="M29.5 3.3c2.2 0 4.2.8 5.7 2.3.1.1.3.1.4 0l1.1-1.1c.1-.1.1-.3 0-.4a10.3 10.3 0 0 0-14.4 0c-.1.1-.1.3 0 .4l1.1 1.1c.1.1.3.1.4 0a8.2 8.2 0 0 1 5.7-2.3zm0 3.7c1.2 0 2.3.4 3.2 1.2.1.1.3.1.4 0l1.1-1.1c.1-.1.1-.3 0-.4a6.9 6.9 0 0 0-9.4 0c-.1.1-.1.3 0 .4l1.1 1.1c.1.1.3.1.4 0 .9-.8 2-1.2 3.2-1.2zm2.2 2.7c.1-.1.1-.3 0-.4a3.5 3.5 0 0 0-4.4 0c-.1.1-.1.3 0 .4l2 2c.1.1.3.1.4 0z"/><rect x="43.7" y="3" width="17.6" height="7.6" rx="1.9"/><path opacity=".45" d="M64 5v3.8c.8-.3 1.3-1 1.3-1.9S64.8 5.3 64 5z"/></g><rect x="42" y="1.3" width="21" height="11" rx="3.4" fill="none" stroke="currentColor" stroke-opacity=".4"/></symbol>
</defs></svg>

<main class="wrap">
  <div class="top">
    <div class="brand"><a href="{e(w['home'])}" target="_blank" rel="noopener">{LOGO}Stringers</a><i>·</i><span>{e(w['board'])}</span></div>
    <nav class="jump" id="jump" aria-label="{e(w['jump_aria'])}"></nav>
  </div>
  <header class="hd" id="hd"></header>
  <section class="sets" id="sets"></section>
  <footer class="ft">{e(w['foot'])}</footer>
</main>

<div class="toast" id="toast" role="status" aria-live="polite"></div>

<script>
const DATA = {payload};
const W = {words_json};

const $ = (q, el = document) => el.querySelector(q);
const $$ = (q, el = document) => [...el.querySelectorAll(q)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));
const nb = s => esc(s).replace(/(\\d) (?=[\\u4e00-\\u9fff]|[AP]M)|第 (?=\\d)/g, m => m.trimEnd() + '\\u00a0');
const ico = (id, w, h = w) => `<svg width="${{w}}" height="${{h}}" aria-hidden="true"><use href="#i-${{id}}"/></svg>`;
const no = i => String(i + 1).padStart(2, '0');
const sets = DATA.sets;
const st = sets.map(() => ({{ i: 0, song: 0 }}));
const songOf = si => {{
  const list = sets[si].bgm || [];
  return list.length ? list[st[si].song % list.length] : null;
}};
const shortTitle = t => t.title.replace(/\\s*[(\\[]f(?:ea)?t\\.?[^)\\]]*[)\\]]/gi, '').replace(/\\s*\\[[^\\]]*\\]$/, '');
const songName = t => shortTitle(t) + (t.artist ? ` — ${{t.artist}}` : '');
let playing = -1, held = -1;
const audio = new Audio();
audio.loop = true; audio.preload = 'none';

/* Render header */
$('#jump').innerHTML = sets.map((s, i) => `<a href="#${{esc(s.id)}}" aria-label="${{esc(W.set_prefix)}} ${{no(i)}}：${{esc(s.angle)}}" title="${{esc(s.angle)}}">${{no(i)}}</a>`).join('');
const totalSlides = sets.reduce((n, s) => n + s.slides.length, 0);
const metaParts = [
  `${{sets.length}} ${{W.sets_unit}}`,
  `${{totalSlides}} ${{W.items_unit}}`,
  DATA.subtitle,
  DATA.asof,
].filter(Boolean).join(' · ');
const iconImg = DATA.icon ? `<img src="${{esc(DATA.icon)}}" width="54" height="54" alt="">` : '';
$('#hd').innerHTML = `${{iconImg}}<div><h1>${{esc(DATA.title)}}</h1><p>${{esc(metaParts)}}</p></div>`;

/* Render sets */
$('#sets').innerHTML = sets.map((s, si) => {{
  const av = DATA.icon
    ? `<img src="${{esc(DATA.icon)}}" width="28" height="28" alt="">`
    : `<span class="mono-av">${{esc((DATA.app || s.handle || 'A').replace(/^@/,'')[0].toUpperCase())}}</span>`;
  const appBadge = DATA.icon ? `<img src="${{esc(DATA.icon)}}" alt="App" title="App">` : '';
  const hasBgm = (s.bgm || []).length > 0;
  const entryText = W.entry_tpl.replace('{{n}}', s.app_slides[0] || 1);
  const tagsHtml = (s.hashtags || '').trim()
    ? `<div class="tags">${{s.hashtags.trim().split(/\\s+/).map(t => `<span>${{esc(t)}}</span>`).join('')}}</div>`
    : '';
  const refsHtml = (s.inspirations || []).length ? `<ol class="refs">${{s.inspirations.map(r => `
    <li><div class="src">${{r.url ? `<a href="${{esc(r.url)}}" target="_blank" rel="noopener"><u>${{esc(r.app || r.id)}}</u><i>↗</i></a>` : `<b>${{esc(r.app || r.id)}}</b>`}}${{r.stats ? `<code>${{esc(r.stats)}}</code>` : ''}}${{r.boost ? `<em>${{esc(W.bst_tag)}}</em>` : `<em class="org">${{esc(W.org_tag)}}</em>`}}</div>${{r.borrowed ? `<p>${{nb(r.borrowed)}}</p>` : ''}}</li>`).join('')}}</ol>` : '';
  const noteHtml = s.caveat ? `<p class="note">${{esc(W.caveat_prefix)}}${{nb(s.caveat)}}</p>` : '';
  const srcArea = (refsHtml || noteHtml) ? `<div class="src-area">${{refsHtml}}${{noteHtml}}</div>` : '';
  const cols = Math.min(Math.max(s.slides.length, 3), 8);

  return `
<article class="set" id="${{esc(s.id)}}" data-si="${{si}}" aria-label="${{esc(W.set_prefix)}} ${{no(si)}}：${{esc(s.angle)}}">
  <div class="hero">
    <div class="deck">
      <div class="phone">
        <i class="key l" style="top:118px;height:24px"></i><i class="key l" style="top:164px;height:46px"></i><i class="key l" style="top:222px;height:46px"></i><i class="key r" style="top:186px;height:74px"></i>
        <div class="screen" tabindex="0" role="group" aria-roledescription="carousel" aria-label="${{esc(s.angle)}}">
          <div class="view"><div class="track">${{s.slides.map((x, j) => `<img src="${{esc(x.image)}}" width="1080" height="1350" alt="${{no(j)}} ${{esc(x.role)}}" draggable="false" loading="lazy">`).join('')}}</div></div>
          <div class="sb" aria-hidden="true"><span>9:41</span>${{ico('stat', 66, 13)}}</div><div class="isl"></div>
          <div class="segs" aria-hidden="true">${{s.slides.map(() => '<span><i></i></span>').join('')}}</div>
          <div class="post"><b>${{esc(s.handle)}}</b><p>${{esc(s.caption)}}</p></div>
          <div class="song"><span>${{ico('note', 12)}}<em data-song="full"></em></span><div class="disc"><img data-song="art" alt=""></div></div>
          <div class="reply" aria-hidden="true"><span>Add comment…</span>${{ico('like', 22)}}${{ico('save', 22)}}${{ico('share', 22)}}</div>
          <div class="home"></div>
          <button type="button" class="go" aria-label="${{esc(W.play)}}">${{ico('play', 17)}}</button>
        </div>
      </div>
      <button type="button" class="arr p" aria-label="Prev">${{ico('l', 20)}}</button>
      <button type="button" class="arr n" aria-label="Next">${{ico('r', 20)}}</button>
      <div class="bar" role="group" aria-label="${{esc(W.bgm)}}">
        <button type="button" class="pp" aria-label="${{esc(W.play)}}"><svg class="a" width="12" height="12" aria-hidden="true"><use href="#i-play"/></svg><svg class="b" width="12" height="12" aria-hidden="true"><use href="#i-pause"/></svg></button>
        ${{hasBgm ? `<div class="cov" aria-hidden="true">${{s.bgm.map(t => t.artwork ? `<img src="${{esc(t.artwork)}}" width="24" height="24" alt="">` : '<img alt="" hidden>').join('')}}</div>
        <div class="nm" aria-live="polite"></div>
        ${{s.bgm.length > 1 ? `<button type="button" class="st pv" aria-label="${{esc(W.prev_song)}}">${{ico('l', 12)}}</button>
        <div class="dots">${{s.bgm.map((t, k) => `<button type="button" class="dot" data-k="${{k}}" aria-label="${{k + 1}}/${{s.bgm.length}} ${{esc(songName(t))}}"><i></i></button>`).join('')}}</div>
        <button type="button" class="st nx" aria-label="${{esc(W.next_song)}}">${{ico('r', 12)}}</button>` : ''}}
        <div class="prog"><i></i></div><div class="tip" aria-hidden="true"></div>` : ''}}
      </div>
    </div>

    <div class="info">
      <div class="lead">
        <h2><span>${{no(si)}}</span>${{esc(s.angle)}}</h2>
        <p>${{nb(s.lede || s.thesis)}}</p>
        <small>${{s.slides.length}} ${{esc(W.slides_unit)}} · ${{esc(entryText)}} · ${{esc(s.platform)}}</small>
      </div>
      <div class="draft">
        <div class="who">${{av}}${{esc(s.handle)}}<button type="button" class="cp">${{ico('copy', 15)}}<span>${{esc(W.copy_cap)}}</span></button></div>
        <blockquote>${{nb(s.caption)}}</blockquote>
        ${{tagsHtml}}
        ${{hasBgm ? `<div class="bgm"><span>${{esc(W.bgm)}}：<b data-song="full" style="font-weight:inherit"></b></span><em> · ${{esc(W.comm_tip)}}</em></div>` : ''}}
      </div>
      ${{srcArea}}
      <div class="acts">
        <button type="button" class="btn pri copy-agent">${{ico('copy', 16)}}<span>${{esc(W.copy_agent)}}</span></button>
      </div>
    </div>
  </div>
  <div class="strip" style="--k:${{cols}}">${{s.slides.map((x, j) => `
    <div class="cell"><button type="button" class="th" data-j="${{j}}" aria-label="${{no(j)}} ${{esc(x.role)}}"><img src="${{esc(x.image)}}" width="1080" height="1350" alt="" loading="lazy"></button>
      <div class="lb${{s.app_slides.includes(j + 1) ? ' app' : ''}}">${{no(j)}} · ${{esc(x.role)}}${{s.app_slides.includes(j + 1) ? appBadge : ''}}<a href="${{esc(x.image)}}" download="${{esc(s.id)}}-slide-${{j + 1}}.png" aria-label="${{esc(W.dl_slide)}}" title="${{esc(W.dl_slide)}}">${{ico('dl', 16)}}</a></div>
      <p>${{esc(x.note)}}</p></div>`).join('')}}
  </div>
</article>`;
}}).join('');

const el = $$('.set');

/* Slide switching */
function show(si, i) {{
  const n = sets[si].slides.length, from = st[si].i, to = (i + n) % n, tr = $('.track', el[si]);
  st[si].i = to;
  if (Math.abs(to - from) === n - 1 && n > 2) {{
    tr.classList.remove('cut'); void tr.offsetWidth; tr.classList.add('cut');
  }} else tr.classList.remove('cut');
  tr.style.transform = `translateX(${{-100 * to}}%)`;
  $$('.segs span', el[si]).forEach((x, k) => {{ x.className = k < to ? 'done' : k === to ? 'cur' : ''; }});
  const strip = $('.strip', el[si]);
  $$('.cell', el[si]).forEach((c, k) => {{
    c.classList.toggle('cur', k === to);
    if (k === to) {{
      c.firstElementChild.setAttribute('aria-current', 'true');
      if (strip.scrollWidth > strip.clientWidth && from !== to) strip.scrollTo({{ left: c.offsetLeft - strip.offsetLeft - 20, behavior: 'smooth' }});
    }} else c.firstElementChild.removeAttribute('aria-current');
  }});
  el[si].classList.toggle('browse', to > 0);
}}

/* Single shared audio instance -> natural mutual exclusion */
function sync() {{
  el.forEach((e, i) => {{
    e.classList.toggle('playing', i === playing);
    e.classList.toggle('held', i === held && playing < 0);
    $('.pp', e).setAttribute('aria-label', i === playing ? W.pause : W.play);
    $('.go', e).tabIndex = i === playing || st[i].i > 0 ? -1 : 0;
  }});
}}
const setProg = (si, v) => {{ const p = $('.prog i', el[si]); if (p) p.style.transform = `scaleX(${{v}})`; }};
let raf = 0;
function tick() {{
  if (playing < 0) {{ raf = 0; return; }}
  setProg(playing, audio.duration ? Math.min(1, audio.currentTime / audio.duration) : 0);
  raf = requestAnimationFrame(tick);
}}
function play(si) {{
  const t = songOf(si), prev = playing >= 0 ? playing : held;
  if (prev >= 0 && prev !== si) {{ setProg(prev, 0); if (audio.src) audio.currentTime = 0; }}
  playing = held = si; sync();
  if (!t) return;
  if (audio.src !== t.preview_url) {{ setProg(si, 0); audio.src = t.preview_url; }}
  audio.play().catch(err => {{ if (err.name !== 'AbortError' && playing === si) toast(W.toast_audio_err); }});
  if (!raf) raf = requestAnimationFrame(tick);
}}
function stop() {{ playing = -1; audio.pause(); sync(); }}
const toggle = si => playing === si ? stop() : play(si);
const calm = matchMedia('(prefers-reduced-motion:reduce)');
function fitName(box) {{
  const s = box.lastElementChild; if (!s) return;
  const over = s.offsetWidth - box.clientWidth;
  box.classList.toggle('long', over > 0);
  box.style.setProperty('--ov', over > 0 ? `${{-(over + 14)}}px` : '0px');
}}
function paintSong(si, dir = 0) {{
  const t = songOf(si), e = el[si], k = st[si].song;
  if (!t) return;
  $$('[data-song=full]', e).forEach(x => {{ x.textContent = songName(t); }});
  $$('[data-song=art]', e).forEach(x => {{
    if (t.artwork) {{ x.src = t.artwork; x.style.display = ''; }} else x.style.display = 'none';
  }});
  $$('.cov img', e).forEach((x, j) => x.classList.toggle('on', j === k));
  $$('.dot', e).forEach((x, j) => {{ x.classList.toggle('on', j === k); if (j === k) x.setAttribute('aria-current', 'true'); else x.removeAttribute('aria-current'); }});
  const box = $('.nm', e);
  if (!box) return;
  const old = box.lastElementChild, now = document.createElement('span');
  now.innerHTML = `<i>${{esc(shortTitle(t))}}</i>`; box.title = songName(t);
  while (box.children.length > 1) box.firstElementChild.remove();
  box.append(now); fitName(box);
  if (old && dir) {{
    const dx = calm.matches ? 0 : 8 * dir, o = {{ duration: 180, easing: 'cubic-bezier(.22,.8,.24,1)', fill: 'both' }};
    now.animate([{{ opacity: 0, transform: `translateX(${{dx}}px)` }}, {{ opacity: 1, transform: 'none' }}], o);
    old.animate([{{ opacity: 1, transform: 'none' }}, {{ opacity: 0, transform: `translateX(${{-dx}}px)` }}], o).onfinish = () => old.remove();
  }} else if (old) old.remove();
}}
function pickSong(si, k, dir) {{
  const n = sets[si].bgm.length, from = st[si].song, to = (k + n) % n;
  if (to !== from) {{ st[si].song = to; paintSong(si, dir || Math.sign(to - from)); }}
  if (to !== from || playing !== si) play(si);
}}

/* Copy helpers */
let toastT;
function toast(m) {{ const t = $('#toast'); t.textContent = m; t.classList.add('on'); clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove('on'), 2200); }}
async function copy(text) {{
  try {{ await navigator.clipboard.writeText(text); return true; }} catch {{
    const a = document.createElement('textarea'); a.value = text; a.style.cssText = 'position:fixed;top:0;opacity:0';
    document.body.append(a); a.select(); let ok = false; try {{ ok = document.execCommand('copy'); }} catch {{}} a.remove(); return ok;
  }}
}}
const capOf = s => [s.caption, s.hashtags].filter(Boolean).join('\\n\\n');
function setBrief(si) {{
  const s = sets[si], t = songOf(si);
  const out = [
    `[Stringers /carousel] ${{DATA.title}}`,
    DATA.app ? `App：${{DATA.app}}` : '',
    `选定方案：${{no(si)}} ${{s.angle}}`,
    s.thesis ? `思路：${{s.thesis}}` : '',
    s.app_entry ? `App 露面：${{s.app_entry}}` : '',
    `账号：${{s.handle}}（${{s.platform}}）`,
    s.caption ? `文案：${{s.caption}}` : '',
    s.hashtags ? `标签：${{s.hashtags}}` : '',
    t ? `${{W.bgm}}：${{t.title}}${{t.artist ? ' — ' + t.artist : ''}}（${{st[si].song + 1}}/${{s.bgm.length}}；${{W.comm_tip}}）` : '',
    '分镜：',
  ].filter(Boolean);
  const imgRef = p => /^https?:/.test(location.protocol) ? new URL(p, location.href).href : p;
  s.slides.forEach((x, j) => out.push(`${{j + 1}}. [${{x.role}}] ${{x.note}} (${{imgRef(x.image)}})`));
  if ((s.inspirations || []).length) {{
    out.push('参考：');
    s.inspirations.forEach(r => out.push(`- ${{r.app || r.id}}${{r.stats ? '（' + r.stats + '）' : ''}} ${{r.borrowed || ''}} ${{r.url || ''}}`.trim()));
  }}
  if (s.caveat) out.push(`${{W.caveat_prefix}}${{s.caveat}}`);
  out.push('', W.iter_prompt);
  return out.join('\\n');
}}

/* Events */
el.forEach((e, si) => {{
  const scr = $('.screen', e), tr = $('.track', e), n = sets[si].slides.length;
  $('.arr.p', e).onclick = () => show(si, st[si].i - 1);
  $('.arr.n', e).onclick = () => show(si, st[si].i + 1);
  $('.pp', e).onclick = () => toggle(si);
  const tip = $('.tip', e);
  if ($('.dots', e)) {{
    $('.pv', e).onclick = () => pickSong(si, st[si].song - 1, -1);
    $('.nx', e).onclick = () => pickSong(si, st[si].song + 1, 1);
    $$('.dot', e).forEach((b, k) => {{
      const on = () => {{ tip.textContent = songName(sets[si].bgm[k]); tip.classList.add('on'); }}, off = () => tip.classList.remove('on');
      b.onclick = () => pickSong(si, k);
      b.onpointerenter = ev => {{ if (ev.pointerType === 'mouse') on(); }}; b.onpointerleave = off;
      b.onfocus = () => {{ if (b.matches(':focus-visible')) on(); }}; b.onblur = off;
    }});
  }}
  $('.segs', e).addEventListener('animationend', () => {{ if (playing === si) show(si, st[si].i + 1); }});
  $$('.th', e).forEach(b => {{
    b.onclick = () => {{
      show(si, +b.dataset.j);
      const r = $('.view', e).getBoundingClientRect();
      if (Math.min(r.bottom, innerHeight) - Math.max(r.top, 0) < r.height * .5) $('.phone', e).scrollIntoView({{ block: 'start' }});
    }};
  }});
  $('.cp', e).onclick = async ev => {{
    const b = ev.currentTarget;
    if (!await copy(capOf(sets[si]))) return toast(W.toast_cap_fail);
    b.classList.add('ok'); b.innerHTML = ico('ok', 15) + `<span>${{esc(W.copied_cap)}}</span>`;
    clearTimeout(b._t); b._t = setTimeout(() => {{ b.classList.remove('ok'); b.innerHTML = ico('copy', 15) + `<span>${{esc(W.copy_cap)}}</span>`; }}, 1800);
  }};
  $('.copy-agent', e).onclick = async ev => {{
    const b = ev.currentTarget;
    if (!await copy(setBrief(si))) return toast(W.toast_cap_fail);
    el.forEach(x => x.classList.remove('copied-hi'));
    e.classList.add('copied-hi');
    b.classList.add('ok'); b.innerHTML = ico('ok', 16) + `<span>${{esc(W.copied_agent)}}</span>`;
    toast(W.toast_agent.replace('{{no}}', no(si)));
    clearTimeout(b._t); b._t = setTimeout(() => {{ b.classList.remove('ok'); b.innerHTML = ico('copy', 16) + `<span>${{esc(W.copy_agent)}}</span>`; }}, 2200);
  }};

  let x0 = null, y0, dx = 0, moved = false;
  scr.addEventListener('pointerdown', ev => {{ if (ev.button) return; x0 = ev.clientX; y0 = ev.clientY; dx = 0; moved = false; }});
  scr.addEventListener('pointermove', ev => {{
    if (x0 === null) return;
    dx = ev.clientX - x0;
    if (!moved) {{ if (Math.abs(dx) < 7 || Math.abs(dx) < Math.abs(ev.clientY - y0)) return; moved = true; scr.setPointerCapture(ev.pointerId); tr.classList.remove('cut'); tr.classList.add('drag'); }}
    const i = st[si].i, edge = (i === 0 && dx > 0) || (i === n - 1 && dx < 0);
    tr.style.transform = `translateX(calc(${{-100 * i}}% + ${{edge ? dx * .3 : dx}}px))`;
  }});
  const end = ev => {{
    if (x0 === null) return; x0 = null;
    if (!moved) return;
    tr.classList.remove('drag');
    const i = st[si].i, step = ev.type === 'pointerup' && Math.abs(dx) > 42 ? -Math.sign(dx) : 0;
    show(si, Math.max(0, Math.min(n - 1, i + step)));
  }};
  scr.addEventListener('pointerup', end); scr.addEventListener('pointercancel', end);
  scr.addEventListener('click', () => {{ if (moved) {{ moved = false; return; }} toggle(si); }});
  scr.addEventListener('keydown', ev => {{
    if (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight') {{ ev.preventDefault(); show(si, st[si].i + (ev.key === 'ArrowRight' ? 1 : -1)); }}
    else if (ev.target === scr && (ev.key === ' ' || ev.key === 'Enter')) {{ ev.preventDefault(); toggle(si); }}
  }});
  show(si, 0); paintSong(si);
}});

/* Pause audio when scrolled out of view or tab hidden */
const io = new IntersectionObserver(es => es.forEach(x => {{ if (!x.isIntersecting && +x.target.closest('.set').dataset.si === playing) stop(); }}));
$$('.deck').forEach(p => io.observe(p));
document.addEventListener('visibilitychange', () => {{ if (document.hidden && playing >= 0) stop(); }});
const pre = new IntersectionObserver(es => es.forEach(x => {{ if (x.isIntersecting) {{ $$('.track img', x.target).forEach(i => {{ i.loading = 'eager'; }}); pre.unobserve(x.target); }} }}), {{ rootMargin: '800px 0px' }});
el.forEach(e => pre.observe(e));
const ro = new ResizeObserver(es => es.forEach(x => fitName(x.target)));
$$('.nm').forEach(x => ro.observe(x));
const nav = $$('#jump a');
const io2 = new IntersectionObserver(es => es.forEach(x => {{ if (x.isIntersecting) nav.forEach((a, i) => a.classList.toggle('on', i === +x.target.dataset.si)); }}), {{ rootMargin: '-45% 0px -54% 0px' }});
el.forEach(e => io2.observe(e));
sync();
</script>
</body>
</html>
'''


def build(folder, open_browser=True):
    plan_path = os.path.join(folder, 'carousel.json')
    if not os.path.isfile(plan_path):
        raise FileNotFoundError(f'Missing {plan_path}')
    with open(plan_path, encoding='utf-8') as f:
        plan = json.load(f)
    catalog = load_bgm_catalog()
    data = normalize_plan(plan, folder, catalog)
    html_out = render_html(data)
    out_path = os.path.join(folder, 'board.html')
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(html_out)
    opened = False
    if open_browser and os.environ.get('STRINGERS_NO_OPEN') != '1':
        try:
            opened = bool(base.open_in_browser(out_path))
        except Exception:
            opened = False
    print(f'carousel.json -> board.html ({len(html_out.encode("utf-8"))} bytes, {len(data["sets"])} sets)')
    print(f'board.html: {os.path.abspath(out_path)}')
    print(f'opened: {"yes" if opened else "no"}')
    return out_path


def main(argv=None):
    ap = argparse.ArgumentParser(description='Compile Stringers /carousel preview board')
    ap.add_argument('folder', nargs='?', help='folder containing carousel.json and slide PNGs')
    ap.add_argument('--no-open', action='store_true', help='do not open board.html in a browser')
    ap.add_argument('--list-bgm', action='store_true', help='print cached TikTok/Douyin hot tracks')
    ap.add_argument('--lang', choices=('zh', 'en'), help='filter --list-bgm by language')
    args = ap.parse_args(argv)
    if args.list_bgm:
        for t in load_bgm_catalog():
            if args.lang and t.get('lang') != args.lang:
                continue
            moods = ','.join(t.get('moods') or [])
            print(f"{t['id']:18s} | {t['lang']} | {t['title']} — {t['artist']} | [{moods}] | {t.get('note', '')}")
        return 0
    if not args.folder:
        ap.error('pass a folder with carousel.json, or use --list-bgm')
    try:
        build(args.folder, open_browser=not args.no_open)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print('error: %s' % exc, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
