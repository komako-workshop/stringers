#!/usr/bin/env python3
"""Build a self-contained offline /motion proposal & comparison board.

    python3 build-motion-board.py /tmp/stringers-motion/board.json [--no-open]
    python3 build-motion-board.py /tmp/stringers-motion/board.json -o /tmp/stringers-motion/board

Reads a board manifest (`board.json`) describing 1–4 motion improvements for a real app.
Each item supports either:
  - Interactive offline HTML prototypes (`before_html` + `after_html`, or a single toggleable
    `demo_html` / `demo_html_content`) rendered in isolated sandboxes with the same springs
    that will go into the real app; or
  - Synchronized before/after recordings (`before_video` + `after_video`) with play/pause,
    replay, 1x / 0.5x / 0.25x speed pills, and a shared frame-accurate scrubber.

Every card has its own "Copy for Agent" button, paired with a global "Do all" button in
the hero, sticky header (on scroll), and closing band. Opens automatically on desktop via
early-birds-report.py's open_page (disabled by --no-open, STRINGERS_NO_OPEN=1, or CI).
Standard library only.
"""
import argparse
import html as html_mod
import importlib.util
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _load_open_page():
    path = os.path.join(HERE, 'early-birds-report.py')
    spec = importlib.util.spec_from_file_location('early_birds_report_helper', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.open_page


BRAND_SVG = (
    '<svg class="logo" viewBox="0 0 200 200" aria-hidden="true">'
    '<rect width="200" height="200" rx="45" fill="#0A0A0B"/>'
    '<g transform="translate(89.93,146.1) scale(1.12)">'
    '<path fill="#fff" d="M1.15 1.44Q-9.19 1.44 -15.85 -1.36Q-22.51 -4.15 -25.91 -9.05Q-29.3 -13.94 '
    '-29.78 -20.26L-11.52 -20.9Q-10.7 -16.3 -7.79 -13.81Q-4.87 -11.33 1.22 -11.33Q6.05 -11.33 '
    '8.58 -12.92Q11.11 -14.52 11.11 -17.76Q11.11 -19.78 10.15 -21.1Q9.19 -22.42 6.44 -23.42'
    'Q3.7 -24.43 -1.63 -25.34Q-11.74 -27.1 -17.46 -29.54Q-23.18 -31.99 -25.51 -35.77'
    'Q-27.84 -39.55 -27.84 -45.17Q-27.84 -54.41 -20.64 -60.08Q-13.44 -65.76 0.82 -65.76'
    'Q10.51 -65.76 16.72 -62.86Q22.92 -59.95 26.11 -54.95Q29.3 -49.94 29.76 -43.63L11.71 -42.91'
    'Q11.62 -45.91 10.38 -48.19Q9.14 -50.47 6.74 -51.73Q4.34 -52.99 0.58 -52.99Q-4.18 -52.99 '
    '-6.73 -51.04Q-9.29 -49.08 -9.29 -45.79Q-9.29 -43.46 -8.24 -41.95Q-7.2 -40.44 -4.63 -39.5'
    'Q-2.06 -38.57 2.3 -37.9Q12.46 -36.48 18.46 -33.94Q24.46 -31.39 27.06 -27.49Q29.66 -23.59 '
    '29.66 -18.05Q29.66 -8.64 22.02 -3.6Q14.38 1.44 1.15 1.44Z"/>'
    '<circle cx="34.76" cy="-70.76" r="13" fill="#12B76A"/></g></svg>'
)

FAVICON_DATA = (
    'data:image/svg+xml;base64,'
    'PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyMDAgMjAwIj4'
    '8cmVjdCB3aWR0aD0iMjAwIiBoZWlnaHQ9IjIwMCIgcng9IjQ1IiBmaWxsPSIjMEEwQTBCIi8+PGcgdHJh'
    'bnNmb3JtPSJ0cmFuc2xhdGUoODkuOTMsMTQ2LjEpIHNjYWxlKDEuMTIpIj48cGF0aCBkPSJNMS4xNSAxL'
    'jQ0US05LjE5IDEuNDQgLTE1Ljg1IC0xLjM2US0yMi41MSAtNC4xNSAtMjUuOTEgLTkuMDVRLTI5LjMgLT'
    'EzLjk0IC0yOS43OCAtMjAuMjZMLTExLjUyIC0yMC45US0xMC43IC0xNi4zIC03Ljc5IC0xMy44MVEtNC4'
    '4NyAtMTEuMzMgMS4yMiAtMTEuMzNRNi4wNSAtMTEuMzMgOC41OCAtMTIuOTJRMTEuMTEgLTE0LjUyIDEx'
    'LjExIC0xNy43NlExMS4xMSAtMTkuNzggMTAuMTUgLTIxLjFROTEuMTkgLTIyLjQyIDYuNDQgLTIzLjQyU'
    'TMuNyAtMjQuNDMgLTEuNjMgLTI1LjM0US0xMS43NCAtMjcuMSAtMTcuNDYgLTI5LjU0US0yMy4xOCAtMz'
    'EuOTkgLTI1LjUxIC0zNS43N1EtMjcuODQgLTM5LjU1IC0yNy44NCAtNDUuMTdRLTI3Ljg0IC01NC40MSA'
    'tMjAuNjQgLTYwLjA4US0xMy40NCAtNjUuNzYgMC44MiAtNjUuNzZRMTAuNTEgLTY1Ljc2IDE2LjcyIC02'
    'Mi44NlEyMi45MiAtNTkuOTUgMjYuMTEgLTU0Ljk1UTI5LjMgLTQ5Ljk0IDI5Ljc2IC00My42M0wxMS43M'
    'SAtNDIuOTFRMTEuNjIgLTQ1LjkxIDEwLjM4IC00OC4xOVE5LjE0IC01MC40NyA2Ljc0IC01MS43M1E0Lj'
    'M0IC01Mi45OSAwLjU4IC01Mi45OVEtNC4xOCAtNTIuOTkgLTYuNzMgLTUxLjA0US05LjI5IC00OS4wOCA'
    'tOS4yOSAtNDUuNzlRLTkuMjkgLTQzLjQ2IC04LjI0IC00MS45NVEtNy4yIC00MC40NCAtNC42MyAtMzku'
    'NVEtMi4wNiAtMzguNTcgMi4zIC0zNy45UTEyLjQ2IC0zNi40OCAxOC40NiAtMzMuOTRRMjQuNDYgLTMxL'
    'jM5IDI3LjA2IC0yNy40OVEyOS42NiAtMjMuNTkgMjkuNjYgLTE4LjA1UTI5LjY2IC04LjY0IDIyLjAyIC'
    '0zLjZRMTEuMzggMS40NCAxLjE1IDEuNDRaIiBmaWxsPSIjZmZmIi8+PGNpcmNsZSBjeD0iMzQuNzYiIGN'
    '5PSItNzAuNzYiIHI9IjEzIiBmaWxsPSIjMTJCNzZBIi8+PC9nPjwvc3ZnPg=='
)

STRINGS = {
    'zh': {
        'html_lang': 'zh-CN',
        'page_title': '/motion 动效方案看板 · {app} · Stringers',
        'brand_sub': '动效方案看板',
        'browse_all': '逛全部 100 条动效',
        'gallery_base': 'https://stringers.io/motion/',
        'heading_tpl': '给「{app}」加 {count} 处动效',
        'all_top_tpl': '{count} 处全部都做',
        'all_hero_tpl': '{count} 处全部都做 · 复制给 Agent',
        'all_band_title': '{count} 处都满意？一次性全部加上',
        'all_band_desc': '一键复制完整指令给你的 Agent，按这 {count} 处的弹簧参数、触发节拍与无障碍降级一次性接入，保持其余高频区域干净不动。',
        'all_band_btn': '全部都做 · 复制给 Agent',
        'intro_title': '挑了哪 {count} 处，为什么克制',
        'intro_badge_video': '点视频可暂停，拖进度条可逐帧同步对照',
        'intro_badge_play': '直接点页面反复试手感，参数与最终代码一致',
        'jump_notes': '建议不动与说明',
        'recommended': '最推荐',
        'copy_one': '复制给 Agent',
        'copied_one': '已复制',
        'copied_all': '已复制，粘给 Agent 就行',
        'toast_one': '已复制「{num} {name}」指令，粘给你的 Agent 就会去做',
        'toast_all': '已复制「{count} 处全部都做」指令，粘给你的 Agent 就会一次性改好',
        'prompt_fallback': '浏览器未允许自动复制，请手动复制这段指令：',
        'media_video_lbl': '前后实录对照',
        'media_play_lbl': '可点击手感试玩',
        'pause': '暂停',
        'play': '播放',
        'replay': '重播',
        'before': '加之前',
        'after': '加之后',
        'scrub': '同步进度',
        'refs_lbl': '手感原件：',
        'leave_title': '这些地方建议不动',
        'leave_sub': '高频区域宁可干净，不要抢戏',
        'notes_title': '说明与验证边界',
        'notes_sub': '网页试不出真机震动，最终手感以真机为准',
        'foot_default': '原项目尚未改动；选定单处或全部都做后，再把对应动效与「减弱动态效果」降级接入真实代码。',
        'foot_link': '查看 Stringers 动效库 →',
        'default_one_cmd': '给当前项目接入「{num} {name}」动效（参考 Stringers 动效库：{slugs}），使用看板里的弹簧与节奏参数，并补齐系统「减弱动态效果」降级。',
        'default_all_cmd': '给当前项目一次性接入看板里的全部 {count} 处动效：{list}。按各处对应的 Stringers 动效原件弹簧与节奏参数实现，补齐「减弱动态效果」降级，其余区域保持原样不动。',
    },
    'en': {
        'html_lang': 'en',
        'page_title': '/motion Proposal Board · {app} · Stringers',
        'brand_sub': 'Motion Proposal Board',
        'browse_all': 'All 100 Motions',
        'gallery_base': 'https://stringers.io/en/motion/',
        'heading_tpl': '{count} motion upgrades for {app}',
        'all_top_tpl': 'Implement all {count}',
        'all_hero_tpl': 'Implement all {count} · Copy for Agent',
        'all_band_title': 'Happy with all {count}? Wire them in together',
        'all_band_desc': 'Copy one prompt to wire all {count} moments with their spring constants, pacing, and Reduce Motion fallbacks while leaving quiet surfaces untouched.',
        'all_band_btn': 'Implement all · Copy for Agent',
        'intro_title': 'Where motion earns its place',
        'intro_badge_video': 'Click video to pause · drag scrubber for frame-synced compare',
        'intro_badge_play': 'Click inside each preview to test the exact spring timing',
        'jump_notes': 'Leave alone & notes',
        'recommended': 'Top pick',
        'copy_one': 'Copy for Agent',
        'copied_one': 'Copied',
        'copied_all': 'Copied — paste to Agent',
        'toast_one': 'Copied "{num} {name}" — paste back to your Agent to implement',
        'toast_all': 'Copied "Implement all {count}" — paste back to your Agent',
        'prompt_fallback': 'Clipboard unavailable. Copy this prompt manually:',
        'media_video_lbl': 'Side-by-side capture',
        'media_play_lbl': 'Interactive feel preview',
        'pause': 'Pause',
        'play': 'Play',
        'replay': 'Replay',
        'before': 'Before',
        'after': 'After',
        'scrub': 'Sync',
        'refs_lbl': 'Source motion:',
        'leave_title': 'Leave these alone',
        'leave_sub': 'High-frequency surfaces stay calm and instant',
        'notes_title': 'Notes & verification',
        'notes_sub': 'Web previews cannot reproduce haptics — confirm final feel on a real phone',
        'foot_default': 'Project files stay untouched until you pick one or all moments; every wired motion includes Reduce Motion fallback.',
        'foot_link': 'Browse Stringers Motion Library →',
        'default_one_cmd': 'Implement "{num} {name}" in this project using the Stringers motion source ({slugs}), matching the board spring constants and adding a Reduce Motion fallback.',
        'default_all_cmd': 'Implement all {count} motion upgrades from the board ({list}) using their Stringers motion spring constants and Reduce Motion fallbacks, leaving the other surfaces untouched.',
    },
}

CSS = r"""
:root{
  color-scheme:light;
  --bg:#faf9f5;--card:#ffffff;--panel:#f5f3ec;
  --ink:#121211;--ink2:#4a4945;--ink3:#84827b;--body:#353430;
  --line:#e5e2d9;--line-hi:#c2bdb0;--hair:#efede6;
  --pri:#121211;--pri-hi:#2f2e2a;
  --up:#0d7a53;--up-hi:#0a6544;--up-bg:rgba(13,122,83,.09);--up-bd:rgba(13,122,83,.26);--mint:#f0f6f1;
  --warn:#9a4c0b;--warn-bg:#fbf5ec;--warn-bd:#f0dcc2;
  --sh:0 1px 2px rgba(18,18,17,.04),0 10px 26px -18px rgba(18,18,17,.18);
  --sans:-apple-system,BlinkMacSystemFont,"SF Pro Display","SF Pro Text","Inter","PingFang SC","Hiragino Sans GB","Noto Sans CJK SC","Noto Sans SC",sans-serif;
  --mono:ui-monospace,"SF Mono",SFMono-Regular,Menlo,Consolas,monospace;
  --ease:cubic-bezier(.2,.7,.2,1);
  --top:56px;--w:940px;--pad:32px;
}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:var(--bg);color:var(--ink);font-family:var(--sans);-webkit-font-smoothing:antialiased;overflow-x:clip;-webkit-text-size-adjust:100%}
html{scroll-behavior:smooth;scroll-padding-top:76px}
a{color:inherit;text-decoration:none}
button{font:inherit;color:inherit;cursor:pointer;border:0;background:none;-webkit-tap-highlight-color:transparent;touch-action:manipulation}
svg{width:14px;height:14px;flex:none;display:block;fill:none;stroke:currentColor;stroke-linecap:round;stroke-linejoin:round}
[hidden]{display:none!important}
:focus-visible{outline:2px solid var(--up);outline-offset:2px}

.top{position:sticky;top:0;z-index:80;background:rgba(250,249,245,.92);-webkit-backdrop-filter:blur(16px) saturate(140%);backdrop-filter:blur(16px) saturate(140%);border-bottom:1px solid var(--line)}
.top>div,.wrap{max-width:calc(var(--w) + 64px);margin:0 auto;padding-left:32px;padding-right:32px}
.top>div{height:calc(var(--top) - 1px);display:flex;align-items:center;justify-content:space-between;gap:12px}
.brand{min-width:0;display:flex;align-items:center;gap:8px;font-size:13px;font-weight:600;white-space:nowrap}
.logo{width:26px;height:26px;stroke:none;flex:none}
.brand em{font-style:normal;color:var(--ink3);font-weight:400}
.brand span{font-weight:500;color:var(--ink2);overflow:hidden;text-overflow:ellipsis}
.top-acts{display:flex;align-items:center;gap:8px;flex:none}
.hbtn{display:inline-flex;align-items:center;gap:6px;height:34px;padding:0 13px;border-radius:999px;background:rgba(255,255,255,.88);box-shadow:inset 0 0 0 1px var(--line);font-size:12.5px;font-weight:600;color:var(--ink2);white-space:nowrap;transition:box-shadow .18s,color .18s,background .18s}
.hbtn:hover{box-shadow:inset 0 0 0 1px var(--line-hi);color:var(--ink);background:#fff}
.hbtn svg{width:12px;height:12px;color:var(--ink3)}
.hbtn.all{background:var(--up);color:#fff;box-shadow:none;opacity:0;transform:translateY(-4px) scale(.96);pointer-events:none;transition:opacity .22s var(--ease),transform .22s var(--ease),background .18s}
.hbtn.all.show{opacity:1;transform:none;pointer-events:auto}
.hbtn.all:hover{background:var(--up-hi);color:#fff}
.hbtn.all svg{color:#fff}
.hbtn.all.done,.hbtn.all.done:hover{background:var(--pri);color:#fff}

.wrap{padding-top:40px;padding-bottom:76px}

.hd{display:flex;align-items:flex-end;justify-content:space-between;gap:24px;flex-wrap:wrap}
.hd-l{min-width:0;flex:1}
.hd h1{font-size:34px;line-height:1.24;font-weight:750;letter-spacing:-.025em;text-wrap:balance}
.hd-meta{display:flex;flex-wrap:wrap;margin-top:8px;font-size:13.5px;line-height:1.65;color:var(--ink3);font-variant-numeric:tabular-nums}
.hd-meta span:not(:last-child)::after{content:"·";margin:0 9px;color:var(--line-hi)}

.btn{display:inline-flex;align-items:center;justify-content:center;gap:7px;height:38px;padding:0 17px;border-radius:999px;font-size:13.5px;font-weight:600;white-space:nowrap;transition:background .18s,color .18s,box-shadow .18s,transform .14s}
.btn:active{transform:scale(.97)}
.btn svg{width:14px;height:14px}
.btn.copy{background:var(--pri);color:#fff}
.btn.copy:hover{background:var(--pri-hi)}
.btn.copy.done,.btn.copy.done:hover{background:var(--up);color:#fff}
.btn.all-lg{height:44px;padding:0 22px;background:var(--up);color:#fff;font-size:14px;box-shadow:0 8px 20px -12px rgba(13,122,83,.55)}
.btn.all-lg:hover{background:var(--up-hi)}
.btn.all-lg.done,.btn.all-lg.done:hover{background:var(--pri);box-shadow:none}

.intro{margin-top:24px;padding:22px 26px 24px;border-radius:18px;background:var(--card);border:1px solid var(--line);box-shadow:var(--sh)}
.intro-hd{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:8px;flex-wrap:wrap}
.intro h2{font-size:15px;line-height:1.45;font-weight:700}
.intro-badge{display:inline-flex;align-items:center;gap:6px;padding:3px 10px;border-radius:999px;background:var(--up-bg);color:var(--up);font-size:12px;font-weight:600}
.intro-badge i{width:6px;height:6px;border-radius:50%;background:var(--up)}
.intro p{font-size:14.5px;line-height:1.8;color:var(--body);text-wrap:pretty}
.jump{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}
.jump a{display:inline-flex;align-items:center;gap:7px;min-height:32px;padding:4px 13px;border-radius:999px;background:var(--panel);box-shadow:inset 0 0 0 1px var(--line);font-size:12.5px;font-weight:600;color:var(--ink2);transition:box-shadow .16s,color .16s,background .16s}
.jump a:hover{box-shadow:inset 0 0 0 1px var(--line-hi);color:var(--ink);background:#fff}
.jump b{font-family:var(--mono);font-size:11.5px;font-weight:700;color:var(--ink3);font-variant-numeric:tabular-nums}
.jump .dot{width:6px;height:6px;border-radius:50%;background:var(--up)}

.cards{display:flex;flex-direction:column;gap:26px;margin-top:28px}
.card{padding:var(--pad);border-radius:20px;background:var(--card);border:1px solid var(--line);box-shadow:var(--sh);scroll-margin-top:76px}

.card-h{display:flex;align-items:flex-start;justify-content:space-between;gap:18px}
.card-t{flex:1;min-width:0}
.nm{display:flex;align-items:center;flex-wrap:wrap;gap:7px 10px}
.nm .idx{font:650 13px/1 var(--mono);color:var(--ink3);font-variant-numeric:tabular-nums}
.nm h2{font-size:21px;line-height:1.35;font-weight:720;letter-spacing:-.018em}
.nm .rec{padding:0 8px;border-radius:6px;background:var(--up-bg);box-shadow:inset 0 0 0 1px var(--up-bd);color:var(--up);font-size:12px;line-height:22px;font-weight:650}
.nm .freq{padding:0 8px;border-radius:6px;background:var(--panel);color:var(--ink2);font-size:12px;line-height:22px;font-weight:550}
.hook{margin-top:6px;font-size:14.5px;line-height:1.68;color:var(--ink2);text-wrap:pretty}

.ms{display:flex;flex-wrap:wrap;gap:2px 18px;margin-top:10px;font-size:12.5px;line-height:1.65;color:var(--ink3);font-variant-numeric:tabular-nums}
.ms span{position:relative;white-space:nowrap}
.ms span+span::before{content:"·";position:absolute;left:-18px;width:18px;text-align:center;color:var(--line-hi)}
.ms b{font-weight:600;color:var(--ink2)}
.ms code{font-family:var(--mono);font-size:11.5px;color:var(--ink2)}
.acts{flex:none;display:flex;align-items:center;gap:8px}

.media{margin-top:22px}
.media-top{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:10px}
.media-meta{display:flex;align-items:center;gap:10px;font-size:12.5px;color:var(--ink3);font-variant-numeric:tabular-nums}
.media-meta b{font-weight:600;color:var(--ink2)}
.timecode{font-family:var(--mono);font-size:12px;padding:2px 8px;border-radius:6px;background:var(--panel);color:var(--ink2)}
.ctl-row{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.sbtn{display:inline-flex;align-items:center;gap:5px;height:30px;padding:0 12px;border-radius:999px;background:var(--panel);box-shadow:inset 0 0 0 1px var(--line);font-size:12px;font-weight:600;color:var(--ink2);transition:box-shadow .15s,color .15s,background .15s}
.sbtn:hover{box-shadow:inset 0 0 0 1px var(--line-hi);color:var(--ink);background:#fff}
.sbtn svg{width:12px;height:12px}

.seg{display:inline-flex;padding:2px;border-radius:999px;background:var(--panel);box-shadow:inset 0 0 0 1px var(--line)}
.seg button{height:26px;padding:0 10px;border-radius:999px;font:600 12px/1 var(--mono);color:var(--ink3);transition:background .16s,color .16s,box-shadow .16s}
.seg button:hover{color:var(--ink)}
.seg button.on{background:var(--card);color:var(--ink);box-shadow:0 1px 2px rgba(18,18,17,.08),inset 0 0 0 1px rgba(18,18,17,.06)}

.pair{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.pair.single{grid-template-columns:1fr}
.pane{display:flex;flex-direction:column;gap:8px;min-width:0}
.pane-hd{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:0 2px;font-size:12.5px;font-weight:600;color:var(--ink3)}
.pane-lbl{display:inline-flex;align-items:center;gap:6px}
.pane-lbl i{width:7px;height:7px;border-radius:50%;background:#c2bdb0;flex:none}
.pane.after .pane-hd{color:var(--up)}
.pane.after .pane-lbl i{background:var(--up);box-shadow:0 0 0 3px rgba(13,122,83,.14)}
.shot{position:relative;border-radius:16px;overflow:hidden;background:#f5f4f0;border:1px solid var(--line);box-shadow:0 2px 6px rgba(18,18,17,.04);transition:border-color .2s,box-shadow .2s}
.pane.after .shot{border-color:var(--up-bd);box-shadow:0 10px 26px -18px rgba(13,122,83,.28),0 1px 2px rgba(18,18,17,.04)}
.shot video{display:block;width:100%;height:auto;cursor:pointer}
.shot iframe.demo-frame{display:block;width:100%;height:420px;border:0;background:transparent}

.scrub-wrap{display:flex;align-items:center;gap:10px;margin-top:11px;padding:0 2px}
.scrub-hint{font-size:11.5px;color:var(--ink3);white-space:nowrap}
.scrub{flex:1;-webkit-appearance:none;appearance:none;height:4px;border-radius:999px;background:var(--line);outline:none;cursor:pointer}
.scrub::-webkit-slider-thumb{-webkit-appearance:none;appearance:none;width:14px;height:14px;border-radius:50%;background:var(--ink);border:2px solid #fff;box-shadow:0 1px 4px rgba(18,18,17,.28);cursor:grab;transition:transform .12s}
.scrub::-webkit-slider-thumb:hover{transform:scale(1.15)}
.scrub::-moz-range-thumb{width:14px;height:14px;border-radius:50%;background:var(--ink);border:2px solid #fff;box-shadow:0 1px 4px rgba(18,18,17,.28);cursor:grab}

.me{margin-top:20px;padding:18px 22px 20px;border-radius:14px;background:var(--mint);border:1px solid rgba(13,122,83,.12)}
.me h3{font-size:13.5px;line-height:1.5;font-weight:700;color:var(--up)}
.me p{margin-top:7px;font-size:14.5px;line-height:1.8;color:var(--body);text-wrap:pretty}

.card-ft{margin-top:16px;padding-top:14px;border-top:1px solid var(--hair);display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;font-size:12.5px;color:var(--ink3)}
.refs{display:flex;align-items:center;flex-wrap:wrap;gap:7px}
.refs-lbl{color:var(--ink3)}
.ref-pill{display:inline-flex;align-items:center;gap:5px;padding:3px 10px;border-radius:999px;background:var(--panel);box-shadow:inset 0 0 0 1px var(--line);font-size:12px;font-weight:550;color:var(--ink2);transition:box-shadow .15s,color .15s,background .15s}
.ref-pill:hover{box-shadow:inset 0 0 0 1px var(--line-hi);color:var(--ink);background:#fff}
.ref-pill svg{width:11px;height:11px;color:var(--ink3)}
.files{font-family:var(--mono);font-size:11.5px;color:var(--ink3)}

.all-band{margin-top:28px;padding:24px 28px;border-radius:20px;background:var(--card);border:1px solid var(--up-bd);box-shadow:var(--sh);display:flex;align-items:center;justify-content:space-between;gap:20px;flex-wrap:wrap}
.all-band-t{min-width:0;max-width:560px}
.all-band-t h3{font-size:17px;line-height:1.4;font-weight:700;color:var(--ink)}
.all-band-t p{margin-top:4px;font-size:14px;line-height:1.65;color:var(--ink2);text-wrap:pretty}

.duo{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-top:28px;scroll-margin-top:76px}
.duo.single{grid-template-columns:1fr}
.note-card{padding:24px 26px;border-radius:18px;background:var(--card);border:1px solid var(--line);box-shadow:var(--sh)}
.note-card h3{font-size:15.5px;line-height:1.4;font-weight:700;color:var(--ink)}
.note-card .sub{margin-top:4px;font-size:13px;color:var(--ink3)}
.note-list{list-style:none;margin-top:14px;display:grid;gap:11px}
.note-list li{position:relative;padding-left:16px;font-size:14px;line-height:1.68;color:var(--body);text-wrap:pretty}
.note-list li::before{content:"";position:absolute;left:0;top:10px;width:5px;height:5px;border-radius:50%;background:var(--line-hi)}
.note-list b{font-weight:650;color:var(--ink)}
.callout{margin-top:14px;padding:11px 14px;border-radius:11px;background:var(--warn-bg);border:1px solid var(--warn-bd);font-size:13px;line-height:1.62;color:var(--warn)}

.ft{margin-top:40px;padding-top:18px;border-top:1px solid var(--line);display:flex;align-items:baseline;justify-content:space-between;gap:16px;flex-wrap:wrap;font-size:12.5px;line-height:1.7;color:var(--ink3)}
.ft a{color:var(--up);font-weight:600;white-space:nowrap}
.ft a:hover{text-decoration:underline}

.toast{position:fixed;left:50%;top:12px;z-index:200;display:flex;align-items:center;gap:10px;width:max-content;max-width:calc(100vw - 32px);min-height:40px;padding:8px 16px 8px 10px;border-radius:999px;background:rgba(18,18,17,.94);color:#fff;font-size:13px;font-weight:600;box-shadow:0 12px 28px -12px rgba(18,18,17,.45);transform:translate(-50%,-16px) scale(.96);opacity:0;pointer-events:none;transition:transform .28s var(--ease),opacity .2s}
.toast.on{transform:translate(-50%,0);opacity:1}
.toast i{flex:none;display:grid;place-items:center;width:22px;height:22px;border-radius:50%;background:#fff;color:var(--ink)}
.toast svg{width:12px;height:12px}

@media(max-width:860px){
  .top>div,.wrap{padding-left:18px;padding-right:18px}
  .wrap{padding-top:26px;padding-bottom:56px}
  .duo{grid-template-columns:1fr}
}
@media(max-width:640px){
  :root{--top:52px;--pad:20px}
  .hbtn.lib{display:none}
  .hd{gap:16px}
  .hd h1{font-size:26px}
  .hd .btn.all-lg{width:100%}
  .card-h{flex-wrap:wrap;gap:12px}
  .acts{width:100%}
  .acts .btn{width:100%}
  .pair{grid-template-columns:1fr}
  .me{padding:15px 16px}
  .all-band{padding:20px}
  .all-band .btn{width:100%}
}
@media(prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}html{scroll-behavior:auto}}
"""


def _read_html_source(spec, manifest_dir, key_file, key_inline):
    if spec.get(key_inline):
        return str(spec[key_inline])
    raw = str(spec.get(key_file) or '').strip()
    if not raw:
        return ''
    path = raw if os.path.isabs(raw) else os.path.normpath(os.path.join(manifest_dir, raw))
    if not os.path.isfile(path):
        raise FileNotFoundError(f'HTML preview not found: {path}')
    with open(path, encoding='utf-8') as f:
        return f.read()


def _resolve_video_ref(raw, manifest_dir, out_dir):
    raw = str(raw or '').strip()
    if not raw:
        return ''
    if raw.startswith(('http://', 'https://', 'data:')):
        return raw
    src = raw if os.path.isabs(raw) else os.path.normpath(os.path.join(manifest_dir, raw))
    if os.path.isfile(src):
        dest_name = os.path.basename(src)
        dest = os.path.join(out_dir, dest_name)
        if os.path.abspath(src) != os.path.abspath(dest):
            shutil.copy2(src, dest)
        return dest_name
    return raw


def _safe_id(raw, idx):
    slug = re.sub(r'[^a-zA-Z0-9_-]+', '-', str(raw or '')).strip('-').lower()
    return slug or f'item-{idx}'


def _render_note_items(items):
    out = []
    for it in (items or []):
        if isinstance(it, dict):
            title = html_mod.escape(str(it.get('title') or '').strip())
            detail = html_mod.escape(str(it.get('detail') or '').strip())
            if title and detail:
                out.append(f'<li><b>{title}</b>：{detail}</li>')
            elif title or detail:
                out.append(f'<li>{title or detail}</li>')
        elif isinstance(it, (list, tuple)) and len(it) >= 2:
            out.append(f'<li><b>{html_mod.escape(str(it[0]).strip())}</b>：{html_mod.escape(str(it[1]).strip())}</li>')
        elif isinstance(it, str) and it.strip():
            out.append(f'<li>{html_mod.escape(it.strip())}</li>')
    return '\n'.join(out)


def build_board(manifest_path, out_dir=None):
    manifest_abs = os.path.abspath(manifest_path)
    manifest_dir = os.path.dirname(manifest_abs)
    with open(manifest_abs, encoding='utf-8') as f:
        data = json.load(f)

    lang = 'en' if str(data.get('lang', 'zh')).lower().startswith('en') else 'zh'
    S = STRINGS[lang]

    app = data.get('app') or {}
    if isinstance(app, str):
        app = {'name': app}
    app_name = str(app.get('name') or 'App').strip()
    meta_tags = [str(x).strip() for x in (data.get('meta') or []) if str(x).strip()]
    if not meta_tags:
        for key in ('stack', 'subtitle'):
            val = str(app.get(key) or '').strip()
            if val:
                meta_tags.append(val)

    items_raw = data.get('items') or data.get('motions') or []
    if not items_raw:
        raise ValueError('board.json must contain a non-empty "items" array')

    if not out_dir:
        out_dir = os.path.join(manifest_dir, 'board')
    os.makedirs(out_dir, exist_ok=True)

    count = len(items_raw)
    heading = str(data.get('heading') or S['heading_tpl'].format(app=app_name, count=count)).strip()
    intro_title = str(data.get('intro_title') or S['intro_title'].format(count=count)).strip()
    intro_body = str(data.get('summary') or data.get('intro') or '').strip()
    footnote = str(data.get('footnote') or S['foot_default']).strip()

    has_any_video = False
    has_any_html = False
    prepared_items = []
    prompt_map = {}

    for idx, raw in enumerate(items_raw, 1):
        item_id = _safe_id(raw.get('id'), idx)
        num = f'{idx:02d}'
        name = str(raw.get('name') or f'Motion {idx}').strip()
        short_name = str(raw.get('short_name') or name).strip()
        freq = str(raw.get('freq') or raw.get('cadence') or '').strip()
        hook = str(raw.get('hook') or raw.get('summary') or '').strip()
        recommended = bool(raw.get('recommended'))
        why_title = str(raw.get('why_title') or (S['recommended'] if recommended else '')).strip()
        why = str(raw.get('why') or '').strip()
        files = str(raw.get('files') or '').strip()

        specs = []
        for sp in (raw.get('specs') or []):
            if isinstance(sp, (list, tuple)) and len(sp) >= 2:
                specs.append((str(sp[0]).strip(), str(sp[1]).strip()))
            elif isinstance(sp, dict):
                specs.append((str(sp.get('label') or sp.get('k') or '').strip(),
                              str(sp.get('value') or sp.get('v') or '').strip()))

        refs = []
        for r in (raw.get('refs') or raw.get('sources') or []):
            if isinstance(r, dict) and r.get('slug'):
                slug = str(r['slug']).strip()
                refs.append({
                    'slug': slug,
                    'label': str(r.get('label') or slug).strip(),
                    'url': str(r.get('url') or f'{S["gallery_base"]}?m={slug}').strip(),
                })
            elif isinstance(r, str) and r.strip():
                slug = r.strip()
                refs.append({'slug': slug, 'label': slug, 'url': f'{S["gallery_base"]}?m={slug}'})

        before_video = _resolve_video_ref(raw.get('before_video'), manifest_dir, out_dir)
        after_video = _resolve_video_ref(raw.get('after_video'), manifest_dir, out_dir)
        before_html = _read_html_source(raw, manifest_dir, 'before_html', 'before_html_content')
        after_html = _read_html_source(raw, manifest_dir, 'after_html', 'after_html_content')
        demo_html = _read_html_source(raw, manifest_dir, 'demo_html', 'demo_html_content')
        demo_height = int(raw.get('demo_height') or 420)

        kind = 'none'
        if before_video and after_video:
            kind = 'video'
            has_any_video = True
        elif before_html and after_html:
            kind = 'html_pair'
            has_any_html = True
        elif demo_html:
            kind = 'html_single'
            has_any_html = True

        slug_list = ', '.join(r['slug'] for r in refs) or name
        one_prompt = str(raw.get('copy_prompt') or raw.get('prompt') or '').strip()
        if not one_prompt:
            one_prompt = S['default_one_cmd'].format(num=num, name=name, slugs=slug_list)
        prompt_map[item_id] = one_prompt

        prepared_items.append({
            'id': item_id,
            'num': num,
            'name': name,
            'short_name': short_name,
            'freq': freq,
            'hook': hook,
            'recommended': recommended,
            'specs': specs,
            'why_title': why_title,
            'why': why,
            'files': files,
            'refs': refs,
            'kind': kind,
            'before_video': before_video,
            'after_video': after_video,
            'before_html': before_html,
            'after_html': after_html,
            'demo_html': demo_html,
            'demo_height': demo_height,
        })

    all_prompt = str(data.get('all_prompt') or '').strip()
    if not all_prompt:
        names_joined = ' / '.join(f'{it["num"]} {it["short_name"]}' for it in prepared_items)
        all_prompt = S['default_all_cmd'].format(count=count, list=names_joined)

    copy_svg = '<svg viewBox="0 0 16 16" aria-hidden="true"><rect stroke-width="1.5" x="5.5" y="5.5" width="8" height="8" rx="2"/><path stroke-width="1.5" d="M10.5 5.3V4.5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v4a2 2 0 0 0 2 2h.8"/></svg>'
    ext_svg = '<svg viewBox="0 0 12 12" aria-hidden="true"><path stroke-width="1.5" d="M3 9 9 3M4.5 3H9v4.5"/></svg>'
    pause_svg = '<svg viewBox="0 0 16 16" aria-hidden="true"><rect fill="currentColor" stroke="none" x="4" y="3.5" width="2.8" height="9" rx="1"/><rect fill="currentColor" stroke="none" x="9.2" y="3.5" width="2.8" height="9" rx="1"/></svg>'
    replay_svg = '<svg viewBox="0 0 16 16" aria-hidden="true"><path stroke-width="1.6" d="M3.2 8a4.8 4.8 0 1 0 1.4-3.4L3 6.2"/><path stroke-width="1.6" d="M3 3v3.2h3.2"/></svg>'

    jump_links = []
    for it in prepared_items:
        dot = '<span class="dot" aria-hidden="true"></span>' if it['recommended'] else ''
        jump_links.append(
            f'<a href="#m-{html_mod.escape(it["id"])}"><b>{it["num"]}</b> '
            f'{html_mod.escape(it["short_name"])} {dot}</a>'
        )

    leave_items = data.get('leave_alone') or []
    notes_items = data.get('notes') or []
    callout = str(data.get('callout') or '').strip()
    has_duo = bool(leave_items or notes_items or callout)
    if has_duo:
        jump_links.append(f'<a href="#notes">{html_mod.escape(S["jump_notes"])}</a>')

    cards_html = []
    for it in prepared_items:
        rec_tag = f'<span class="rec">{html_mod.escape(S["recommended"])}</span>' if it['recommended'] else ''
        freq_tag = f'<span class="freq">{html_mod.escape(it["freq"])}</span>' if it['freq'] else ''
        specs_html = ''
        if it['specs']:
            spans = ''.join(
                f'<span><b>{html_mod.escape(k)}</b> <code>{html_mod.escape(v)}</code></span>'
                for k, v in it['specs'] if k or v
            )
            specs_html = f'<div class="ms">{spans}</div>'

        media_html = ''
        if it['kind'] == 'video':
            media_html = (
                f'<div class="media" data-video-card>'
                f'<div class="media-top">'
                f'<div class="media-meta"><b>{html_mod.escape(S["media_video_lbl"])}</b>'
                f'<span class="timecode" data-tc>0.0s / --</span></div>'
                f'<div class="ctl-row">'
                f'<button class="sbtn" type="button" data-toggle>{pause_svg}<span>{html_mod.escape(S["pause"])}</span></button>'
                f'<button class="sbtn" type="button" data-replay>{replay_svg}<span>{html_mod.escape(S["replay"])}</span></button>'
                f'<div class="seg" role="group" aria-label="Playback speed">'
                f'<button type="button" data-rate="1" class="on">1×</button>'
                f'<button type="button" data-rate="0.5">0.5×</button>'
                f'<button type="button" data-rate="0.25">0.25×</button>'
                f'</div></div></div>'
                f'<div class="pair">'
                f'<div class="pane before"><div class="pane-hd"><span class="pane-lbl"><i></i>{html_mod.escape(S["before"])}</span></div>'
                f'<div class="shot"><video muted playsinline preload="auto" src="{html_mod.escape(it["before_video"], quote=True)}"></video></div></div>'
                f'<div class="pane after"><div class="pane-hd"><span class="pane-lbl"><i></i>{html_mod.escape(S["after"])}</span></div>'
                f'<div class="shot"><video muted playsinline preload="auto" src="{html_mod.escape(it["after_video"], quote=True)}"></video></div></div>'
                f'</div>'
                f'<div class="scrub-wrap"><span class="scrub-hint">{html_mod.escape(S["scrub"])}</span>'
                f'<input class="scrub" type="range" min="0" max="1000" value="0" step="1" aria-label="{html_mod.escape(it["name"], quote=True)} sync"></div>'
                f'</div>'
            )
        elif it['kind'] == 'html_pair':
            bh = html_mod.escape(it['before_html'], quote=True)
            ah = html_mod.escape(it['after_html'], quote=True)
            h_px = it['demo_height']
            media_html = (
                f'<div class="media">'
                f'<div class="media-top"><div class="media-meta"><b>{html_mod.escape(S["media_play_lbl"])}</b></div></div>'
                f'<div class="pair">'
                f'<div class="pane before"><div class="pane-hd"><span class="pane-lbl"><i></i>{html_mod.escape(S["before"])}</span></div>'
                f'<div class="shot"><iframe class="demo-frame" style="height:{h_px}px" sandbox="allow-scripts" title="{html_mod.escape(it["name"], quote=True)} before" srcdoc="{bh}"></iframe></div></div>'
                f'<div class="pane after"><div class="pane-hd"><span class="pane-lbl"><i></i>{html_mod.escape(S["after"])}</span></div>'
                f'<div class="shot"><iframe class="demo-frame" style="height:{h_px}px" sandbox="allow-scripts" title="{html_mod.escape(it["name"], quote=True)} after" srcdoc="{ah}"></iframe></div></div>'
                f'</div></div>'
            )
        elif it['kind'] == 'html_single':
            dh = html_mod.escape(it['demo_html'], quote=True)
            h_px = it['demo_height']
            media_html = (
                f'<div class="media">'
                f'<div class="media-top"><div class="media-meta"><b>{html_mod.escape(S["media_play_lbl"])}</b></div></div>'
                f'<div class="pair single">'
                f'<div class="pane after"><div class="shot"><iframe class="demo-frame" style="height:{h_px}px" sandbox="allow-scripts" title="{html_mod.escape(it["name"], quote=True)} demo" srcdoc="{dh}"></iframe></div></div>'
                f'</div></div>'
            )

        why_html = ''
        if it['why']:
            wt = f'<h3>{html_mod.escape(it["why_title"])}</h3>' if it['why_title'] else ''
            why_html = f'<div class="me">{wt}<p>{html_mod.escape(it["why"])}</p></div>'

        refs_pills = ''.join(
            f'<a class="ref-pill" href="{html_mod.escape(r["url"], quote=True)}" target="_blank" rel="noopener">'
            f'{html_mod.escape(r["label"])}{ext_svg}</a>'
            for r in it['refs']
        )
        files_span = f'<span class="files">{html_mod.escape(it["files"])}</span>' if it['files'] else ''
        card_ft = ''
        if refs_pills or files_span:
            refs_box = f'<div class="refs"><span class="refs-lbl">{html_mod.escape(S["refs_lbl"])}</span>{refs_pills}</div>' if refs_pills else '<div></div>'
            card_ft = f'<div class="card-ft">{refs_box}{files_span}</div>'

        hook_p = f'<p class="hook">{html_mod.escape(it["hook"])}</p>' if it['hook'] else ''
        cards_html.append(
            f'<article class="card" id="m-{html_mod.escape(it["id"])}">'
            f'<div class="card-h">'
            f'<div class="card-t">'
            f'<div class="nm"><span class="idx">{it["num"]}</span><h2>{html_mod.escape(it["name"])}</h2>{rec_tag}{freq_tag}</div>'
            f'{hook_p}'
            f'{specs_html}'
            f'</div>'
            f'<div class="acts">'
            f'<button class="btn copy" type="button" data-copy-one="{html_mod.escape(it["id"], quote=True)}" '
            f'data-num="{it["num"]}" data-short="{html_mod.escape(it["short_name"], quote=True)}">'
            f'{copy_svg}<span>{html_mod.escape(S["copy_one"])}</span></button>'
            f'</div></div>'
            f'{media_html}{why_html}{card_ft}'
            f'</article>'
        )

    duo_html = ''
    if has_duo:
        duo_cards = []
        if leave_items:
            duo_cards.append(
                f'<div class="note-card"><h3>{html_mod.escape(S["leave_title"])}</h3>'
                f'<p class="sub">{html_mod.escape(S["leave_sub"])}</p>'
                f'<ul class="note-list">{_render_note_items(leave_items)}</ul></div>'
            )
        if notes_items or callout:
            callout_html = f'<div class="callout">{html_mod.escape(callout)}</div>' if callout else ''
            notes_ul = f'<ul class="note-list">{_render_note_items(notes_items)}</ul>' if notes_items else ''
            duo_cards.append(
                f'<div class="note-card"><h3>{html_mod.escape(S["notes_title"])}</h3>'
                f'<p class="sub">{html_mod.escape(S["notes_sub"])}</p>'
                f'{notes_ul}'
                f'{callout_html}</div>'
            )
        duo_cls = ' single' if len(duo_cards) == 1 else ''
        duo_html = f'<section class="duo{duo_cls}" id="notes">{"".join(duo_cards)}</section>'

    intro_badge = S['intro_badge_video'] if has_any_video and not has_any_html else S['intro_badge_play']
    meta_html = ''.join(f'<span>{html_mod.escape(t)}</span>' for t in meta_tags)
    intro_section = ''
    if intro_body or jump_links:
        intro_p = f'<p>{html_mod.escape(intro_body)}</p>' if intro_body else ''
        intro_section = (
            f'<section class="intro">'
            f'<div class="intro-hd"><h2>{html_mod.escape(intro_title)}</h2>'
            f'<span class="intro-badge"><i></i>{html_mod.escape(intro_badge)}</span></div>'
            f'{intro_p}'
            f'<nav class="jump">{"".join(jump_links)}</nav>'
            f'</section>'
        )

    all_band_html = ''
    if count > 1:
        all_band_html = (
            f'<section class="all-band">'
            f'<div class="all-band-t"><h3>{html_mod.escape(S["all_band_title"].format(count=count))}</h3>'
            f'<p>{html_mod.escape(S["all_band_desc"].format(count=count))}</p></div>'
            f'<button class="btn all-lg" type="button" data-copy-all>{copy_svg}'
            f'<span>{html_mod.escape(S["all_band_btn"])}</span></button></section>'
        )

    hero_all_btn = ''
    top_all_btn = ''
    if count > 1:
        hero_all_btn = (
            f'<button class="btn all-lg" type="button" data-copy-all>{copy_svg}'
            f'<span>{html_mod.escape(S["all_hero_tpl"].format(count=count))}</span></button>'
        )
        top_all_btn = (
            f'<button class="hbtn all" type="button" data-copy-all>{copy_svg}'
            f'<span>{html_mod.escape(S["all_top_tpl"].format(count=count))}</span></button>'
        )

    payload = {
        'prompts': prompt_map,
        'all_prompt': all_prompt,
        'count': count,
        'str': {
            'copied_one': S['copied_one'],
            'copied_all': S['copied_all'],
            'toast_one': S['toast_one'],
            'toast_all': S['toast_all'].format(count=count),
            'prompt_fallback': S['prompt_fallback'],
            'pause': S['pause'],
            'play': S['play'],
        },
    }
    payload_json = json.dumps(payload, ensure_ascii=False).replace('</', '<\\/')

    page_title = str(data.get('page_title') or S['page_title'].format(app=app_name)).strip()

    doc = f"""<!doctype html>
<html lang="{S['html_lang']}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="color-scheme" content="light only">
<title>{html_mod.escape(page_title)}</title>
<link rel="icon" href="{FAVICON_DATA}">
<style>{CSS}</style>
</head>
<body>
<header class="top">
  <div>
    <div class="brand">
      {BRAND_SVG}
      <span><b>Stringers</b> <em>/</em> {html_mod.escape(S['brand_sub'])}</span>
    </div>
    <div class="top-acts">
      <a class="hbtn lib" href="{html_mod.escape(S['gallery_base'], quote=True)}" target="_blank" rel="noopener">
        {html_mod.escape(S['browse_all'])}{ext_svg}
      </a>
      {top_all_btn}
    </div>
  </div>
</header>

<main class="wrap">
  <section class="hd">
    <div class="hd-l">
      <h1>{html_mod.escape(heading)}</h1>
      {f'<div class="hd-meta">{meta_html}</div>' if meta_html else ''}
    </div>
    {hero_all_btn}
  </section>

  {intro_section}
  <div class="cards">{''.join(cards_html)}</div>
  {all_band_html}
  {duo_html}

  <footer class="ft">
    <span>{html_mod.escape(footnote)}</span>
    <a href="{html_mod.escape(S['gallery_base'], quote=True)}" target="_blank" rel="noopener">{html_mod.escape(S['foot_link'])}</a>
  </footer>
</main>

<div class="toast" id="toast" role="status" aria-live="polite">
  <i><svg viewBox="0 0 16 16" aria-hidden="true"><path stroke-width="2.1" d="m3.5 8.4 3 3 6-6.6"/></svg></i>
  <span id="toast-msg"></span>
</div>

<script id="board-data" type="application/json">{payload_json}</script>
<script>
(function(){{
  'use strict';
  var D = JSON.parse(document.getElementById('board-data').textContent || '{{}}');
  var S = D.str || {{}};
  var ICONS = {{
    check: '<svg viewBox="0 0 16 16" aria-hidden="true"><path stroke-width="2" d="m3.5 8.3 3 3 6-6.6"/></svg>',
    play: '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" stroke="none" d="M5 3.6v8.8a.6.6 0 0 0 .9.52l7.2-4.4a.6.6 0 0 0 0-1.04L5.9 3.08A.6.6 0 0 0 5 3.6Z"/></svg>',
    pause: '<svg viewBox="0 0 16 16" aria-hidden="true"><rect fill="currentColor" stroke="none" x="4" y="3.5" width="2.8" height="9" rx="1"/><rect fill="currentColor" stroke="none" x="9.2" y="3.5" width="2.8" height="9" rx="1"/></svg>'
  }};
  var toastEl = document.getElementById('toast'), toastMsg = document.getElementById('toast-msg'), toastTimer = null;
  function showToast(text){{
    toastMsg.textContent = text;
    toastEl.classList.add('on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function(){{ toastEl.classList.remove('on'); }}, 2600);
  }}
  function copyText(text, btn, doneLabel, toastText){{
    var origHtml = btn.dataset.origHtml || btn.innerHTML;
    btn.dataset.origHtml = origHtml;
    function markDone(){{
      btn.classList.add('done');
      btn.innerHTML = ICONS.check + '<span>' + doneLabel + '</span>';
      showToast(toastText);
      clearTimeout(btn._t);
      btn._t = setTimeout(function(){{ btn.classList.remove('done'); btn.innerHTML = origHtml; }}, 2200);
    }}
    if (navigator.clipboard && navigator.clipboard.writeText){{
      navigator.clipboard.writeText(text).then(markDone).catch(function(){{ window.prompt(S.prompt_fallback, text); }});
    }} else {{
      window.prompt(S.prompt_fallback, text);
    }}
  }}
  document.querySelectorAll('[data-copy-all]').forEach(function(btn){{
    btn.addEventListener('click', function(){{
      copyText(D.all_prompt || '', btn, S.copied_all || 'Copied', S.toast_all || 'Copied');
    }});
  }});
  document.querySelectorAll('[data-copy-one]').forEach(function(btn){{
    btn.addEventListener('click', function(){{
      var id = btn.getAttribute('data-copy-one');
      var txt = (D.prompts && D.prompts[id]) || '';
      var msg = (S.toast_one || 'Copied').replace('{{num}}', btn.getAttribute('data-num') || '').replace('{{name}}', btn.getAttribute('data-short') || '');
      copyText(txt, btn, S.copied_one || 'Copied', msg);
    }});
  }});
  var topAllBtn = document.querySelector('.top .hbtn.all'), heroEl = document.querySelector('.hd');
  if (topAllBtn && heroEl && window.IntersectionObserver){{
    new IntersectionObserver(function(e){{ topAllBtn.classList.toggle('show', !e[0].isIntersecting); }}, {{ threshold: 0.1 }}).observe(heroEl);
  }}
  function fmt(sec){{ return (!Number.isFinite(sec) || sec < 0) ? '0.0s' : sec.toFixed(1) + 's'; }}
  document.querySelectorAll('[data-video-card]').forEach(function(box){{
    var videos = Array.prototype.slice.call(box.querySelectorAll('video'));
    if (videos.length < 2) return;
    var vBefore = videos[0], vAfter = videos[1];
    var tcEl = box.querySelector('[data-tc]'), toggleBtn = box.querySelector('[data-toggle]');
    var replayBtn = box.querySelector('[data-replay]'), rateBtns = Array.prototype.slice.call(box.querySelectorAll('[data-rate]'));
    var scrub = box.querySelector('.scrub');
    var rate = 1, loopTimer = null, userPaused = false, inView = false, scrubbing = false;
    function dur(){{ return Math.max(vAfter.duration || 0, vBefore.duration || 0); }}
    function syncUI(){{
      var d = dur(), cur = vAfter.currentTime || 0;
      if (tcEl) tcEl.textContent = fmt(cur) + ' / ' + (d ? fmt(d) : '--');
      if (scrub && !scrubbing && d > 0) scrub.value = String(Math.round((cur / d) * 1000));
    }}
    function setToggleUI(playing){{
      if (toggleBtn) toggleBtn.innerHTML = (playing ? ICONS.pause + '<span>' + (S.pause || 'Pause') : ICONS.play + '<span>' + (S.play || 'Play')) + '</span>';
    }}
    function playPair(fromZero){{
      clearTimeout(loopTimer); userPaused = false;
      videos.forEach(function(v){{ if (fromZero) v.currentTime = 0; v.playbackRate = rate; v.play().catch(function(){{}}); }});
      setToggleUI(true);
    }}
    function pausePair(byUser){{
      clearTimeout(loopTimer); if (byUser) userPaused = true;
      videos.forEach(function(v){{ v.pause(); }}); setToggleUI(false);
    }}
    vAfter.addEventListener('loadedmetadata', syncUI);
    vAfter.addEventListener('timeupdate', syncUI);
    vAfter.addEventListener('ended', function(){{
      if (inView && !userPaused && !scrubbing) loopTimer = setTimeout(function(){{ if (inView && !userPaused && !scrubbing) playPair(true); }}, 1100);
      else setToggleUI(false);
    }});
    if (toggleBtn) toggleBtn.addEventListener('click', function(){{ (vAfter.paused || vAfter.ended) ? playPair(vAfter.ended) : pausePair(true); }});
    videos.forEach(function(v){{ v.addEventListener('click', function(){{ if (toggleBtn) toggleBtn.click(); }}); }});
    if (replayBtn) replayBtn.addEventListener('click', function(){{ playPair(true); }});
    rateBtns.forEach(function(btn){{
      btn.addEventListener('click', function(){{
        rate = Number(btn.getAttribute('data-rate')) || 1;
        rateBtns.forEach(function(b){{ b.classList.toggle('on', b === btn); }});
        videos.forEach(function(v){{ v.playbackRate = rate; }});
        if (vAfter.paused || vAfter.ended) playPair(true);
      }});
    }});
    if (scrub){{
      scrub.addEventListener('input', function(){{
        scrubbing = true; clearTimeout(loopTimer);
        var d = dur(); if (!d) return;
        var t = (Number(scrub.value) / 1000) * d;
        videos.forEach(function(v){{ v.pause(); v.currentTime = Math.min(t, v.duration || t); }});
        if (tcEl) tcEl.textContent = fmt(t) + ' / ' + fmt(d);
        setToggleUI(false);
      }});
      scrub.addEventListener('change', function(){{ scrubbing = false; if (!userPaused) playPair(false); }});
    }}
    if (window.IntersectionObserver){{
      new IntersectionObserver(function(entries){{
        inView = entries[0].isIntersecting;
        if (inView){{ if (!userPaused) playPair(vAfter.currentTime === 0 || vAfter.ended); }}
        else {{ clearTimeout(loopTimer); videos.forEach(function(v){{ v.pause(); }}); setToggleUI(false); }}
      }}, {{ threshold: 0.28 }}).observe(box.querySelector('.pair'));
    }}
  }});
}})();
</script>
</body>
</html>
"""
    target = os.path.join(out_dir, 'index.html')
    with open(target, 'w', encoding='utf-8') as f:
        f.write(doc)
    return target


def main(argv=None):
    ap = argparse.ArgumentParser(description='Build an offline /motion proposal & comparison board')
    ap.add_argument('manifest', help='Path to board.json')
    ap.add_argument('-o', '--output', help='Output directory (default: <manifest-dir>/board)')
    ap.add_argument('--no-open', action='store_true', help='Do not auto-open the board in a desktop browser')
    args = ap.parse_args(argv)

    try:
        target = os.path.abspath(build_board(args.manifest, args.output))
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print('error: %s' % exc, file=sys.stderr)
        return 1
    opened = False
    if not args.no_open:
        try:
            opened = bool(_load_open_page()(target))
        except Exception:
            opened = False
    print('board: ' + target)
    print('opened: ' + ('yes' if opened else 'no'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
