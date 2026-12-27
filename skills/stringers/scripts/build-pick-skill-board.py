#!/usr/bin/env python3
"""Build a self-contained offline design-Skill shortlist board (Stringers warm-paper editorial style).

    python3 build-pick-skill-board.py /tmp/stringers-pick-skill/board.json
    python3 build-pick-skill-board.py /tmp/stringers-pick-skill/board.json -o /tmp/stringers-pick-skill/board

Reads a board manifest (`board.json`) describing 1-12 shortlisted Skills (plus optional
`rejected` excluded Skills that the user asked about). Every slug is validated against
Stringers' tested library (`skills-cards.tar.gz`), and factual metadata (tier, stars,
license, flags, stack, repo, install command) plus real with/without comparison media
(screenshots, 60fps videos, angle notes) are hydrated automatically from Stringers data.
Zero external Python dependencies; opens directly via `file://` in any browser.
"""
import argparse
import hashlib
import html as html_mod
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = 'https://stringers.io'
SKILLS_BASE = BASE + '/skills/'
CACHE_TTL = 24 * 3600
MAX_OPTIONS = 12

STRINGS = {
    'zh': {
        'html_lang': 'zh-CN',
        'page_title': '/pick-skill 推荐看板 · Stringers',
        'brand_sub': '/pick-skill 推荐看板',
        'heading': '挑一个适合这个项目的设计 Skill',
        'subtitle_tpl': '{project} · 从 {total} 个同题实测开源设计 Skill 中筛出 {count} 个最值得试的方案，看清装前装后差距再决定装哪一个',
        'subtitle_no_proj': '从 {total} 个同题实测开源设计 Skill 中筛出 {count} 个最值得试的方案，看清装前装后差距再决定装哪一个',
        'summary_kicker': '本次选品结论',
        'rejected_kicker': '已排雷 · 实测不建议装',
        'rejected_heading_one': '先说结论：这个热门 Skill 实测后不推荐安装',
        'rejected_heading': '先说结论：这几个热门 Skill 实测后不推荐安装',
        'rejected_sub': '以下 Skill 在同题对比实测中未达到推荐门槛，已移入排除名单；下方为你筛出了真正适合当前项目的替代方案。',
        'recommended': '推荐先装',
        'gpu60': '60fps 实录',
        'stage_label': '同题实测 · 装前 vs 装后',
        'with_skill': '装上 Skill',
        'without_skill': '未用 Skill',
        'joined_label': '同屏对照实测',
        'sync_play': '同步播放对比',
        'sync_pause': '暂停对比',
        'sync_replay': '重新同步播放',
        'zoom_hint': '点击图片放大对比',
        'angle_brief': '实测题目',
        'angle_with': '装上后',
        'angle_without': '未装时',
        'angle_diff': '怎么看差距',
        'angle_note': '测试口径',
        'no_media_note': '该 Skill 暂无装前/装后可视化对比素材，以下结论基于实测评测卡整理。',
        'spec_heading': '规格与触发条件',
        'stack_label': '适用栈',
        'license_label': '协议',
        'flags_label': '使用注意',
        'flags_none': '无特殊门槛（开源免费、无需额外 API）',
        'install_label': '安装参考',
        'pitfall_heading': '结合你项目的避坑提醒',
        'reasons_heading': '为什么适合你的项目',
        'view_card': '查看官网完整评测 →',
        'view_repo': 'GitHub 仓库 →',
        'copy_btn': '复制安装指令',
        'copied_btn': '已复制，粘给 Agent 就行',
        'toast_tpl': '已复制 #{n} {name} 的安装指令，粘给你的 Agent 即可按项目安装并试跑验证',
        'prompt_fallback': '浏览器没让复制，请手动复制这句话：',
        'default_cmd_tpl': '安装 #{n} {name}（slug: {slug}）到当前项目，装完后先拿项目里最核心的一块做一次最小验证看实际效果。',
        'more_heading': '想自己逛逛全部实测 Skill？',
        'more_desc': '这里展示的是结合你当前项目筛出的精选；也可以去 Stringers 官网查看本次候选的线上对比页，或按分类自由检索全部 {total} 个实测 Skill。',
        'more_btn_pick': '在官网打开这 {count} 个候选 →',
        'more_btn_all': '逛全部 {total} 个实测 Skill →',
        'default_footnote': '以上仅为只读选品对比，当前项目尚未安装任何 Skill 或改动代码；你选定后再按项目级安装，并顺手用项目里的真实页面做一次最小验证，不顺手可随时卸载。',
        'gallery_base': 'https://stringers.io/skills/',
        'close': '关闭',
        'prev': '上一张',
        'next': '下一张',
        'img_broken': '对比素材未能加载',
    },
    'en': {
        'html_lang': 'en',
        'page_title': '/pick-skill Shortlist Board · Stringers',
        'brand_sub': '/pick-skill shortlist',
        'heading': 'Pick a tested design Skill',
        'subtitle_tpl': '{project} · {count} strong candidates shortlisted from {total} open-source design Skills tested with and without on the same brief — inspect the real diff before installing',
        'subtitle_no_proj': '{count} strong candidates shortlisted from {total} open-source design Skills tested with and without on the same brief — inspect the real diff before installing',
        'summary_kicker': 'Takeaway',
        'rejected_kicker': 'Tested & Excluded',
        'rejected_heading_one': 'Heads-up: this Skill was tested and is not recommended',
        'rejected_heading': 'Heads-up: these Skills were tested and are not recommended',
        'rejected_sub': 'The following popular Skills fell short in side-by-side testing and sit on the excluded list. Better-fitting alternatives for your project are shortlisted below.',
        'recommended': 'Install first',
        'gpu60': '60fps capture',
        'stage_label': 'Same-brief test · With vs. Without',
        'with_skill': 'With Skill',
        'without_skill': 'Without Skill',
        'joined_label': 'Side-by-side capture',
        'sync_play': 'Play in sync',
        'sync_pause': 'Pause',
        'sync_replay': 'Replay in sync',
        'zoom_hint': 'Click image to inspect closely',
        'angle_brief': 'Test brief',
        'angle_with': 'With Skill',
        'angle_without': 'Without',
        'angle_diff': 'What to compare',
        'angle_note': 'Test notes',
        'no_media_note': 'No visual with/without media capture is published for this Skill yet; the verdict is grounded in its test card.',
        'spec_heading': 'Specs & requirements',
        'stack_label': 'Stack',
        'license_label': 'License',
        'flags_label': 'Heads-up',
        'flags_none': 'No special requirements (open-source, no paid API)',
        'install_label': 'Install line',
        'pitfall_heading': 'Pitfalls for your project',
        'reasons_heading': 'Why this fits your project',
        'view_card': 'Full Stringers review →',
        'view_repo': 'GitHub repo →',
        'copy_btn': 'Copy install command',
        'copied_btn': 'Copied — paste back to your Agent',
        'toast_tpl': 'Copied install instruction for #{n} {name} — paste back to your Agent to install and run a quick check',
        'prompt_fallback': 'Clipboard unavailable. Copy this line manually:',
        'default_cmd_tpl': 'Install #{n} {name} (slug: {slug}) into this project, then run one small real check on our main screen/page to verify it helps.',
        'more_heading': 'Want to browse the full tested library?',
        'more_desc': 'Above are the top matches for your current project. You can also open this shortlist on stringers.io or browse all {total} tested open-source design Skills.',
        'more_btn_pick': 'Open these {count} on stringers.io →',
        'more_btn_all': 'Browse all {total} tested Skills →',
        'default_footnote': 'Read-only shortlist — nothing has been installed and no project file changed yet. Once you pick one, your Agent installs it into this project and verifies it on one real slice.',
        'gallery_base': 'https://stringers.io/en/skills/',
        'close': 'Close',
        'prev': 'Previous',
        'next': 'Next',
        'img_broken': 'Media failed to load',
    },
}

BRAND_SVG = (
    '<svg width="26" height="26" viewBox="0 0 200 200" stroke="none" aria-hidden="true">'
    '<rect width="200" height="200" rx="45" fill="#0A0A0B"/>'
    '<g transform="translate(89.93,146.1) scale(1.12)">'
    '<path d="M1.15 1.44Q-9.19 1.44 -15.85 -1.36Q-22.51 -4.15 -25.91 -9.05Q-29.3 -13.94 '
    '-29.78 -20.26L-11.52 -20.9Q-10.7 -16.3 -7.79 -13.81Q-4.87 -11.33 1.22 -11.33Q6.05 -11.33 '
    '8.58 -12.92Q11.11 -14.52 11.11 -17.76Q11.11 -19.78 10.15 -21.1Q9.19 -22.42 6.44 -23.42'
    'Q3.7 -24.43 -1.63 -25.34Q-11.74 -27.1 -17.46 -29.54Q-23.18 -31.99 -25.51 -35.77'
    'Q-27.84 -39.55 -27.84 -45.17Q-27.84 -54.41 -20.64 -60.08Q-13.44 -65.76 0.82 -65.76'
    'Q10.51 -65.76 16.72 -62.86Q22.92 -59.95 26.11 -54.95Q29.3 -49.94 29.76 -43.63L11.71 -42.91'
    'Q11.62 -45.91 10.38 -48.19Q9.14 -50.47 6.74 -51.73Q4.34 -52.99 0.58 -52.99Q-4.18 -52.99 '
    '-6.73 -51.04Q-9.29 -49.08 -9.29 -45.79Q-9.29 -43.46 -8.24 -41.95Q-7.2 -40.44 -4.63 -39.5'
    'Q-2.06 -38.57 2.3 -37.9Q12.46 -36.48 18.46 -33.94Q24.46 -31.39 27.06 -27.49Q29.66 -23.59 '
    '29.66 -18.05Q29.66 -8.64 22.02 -3.6Q14.38 1.44 1.15 1.44Z" fill="#fff"/>'
    '<circle cx="34.76" cy="-70.76" r="13" fill="#12B76A"/></g></svg>'
)

BOARD_CSS = r"""
:root{
  color-scheme:light;
  --bg:#faf9f5;--card:#ffffff;--ink:#121211;--ink2:#4a4945;--ink3:#74726b;--line:#e7e4dc;--line2:#efede6;--soft:#f2f0e8;
  --up:#0d7a53;--up-soft:rgba(13,122,83,.09);--warn:#b45309;--warn-soft:rgba(180,83,9,.09);--warn-line:rgba(180,83,9,.28);
  --sans:-apple-system,BlinkMacSystemFont,"SF Pro Display","SF Pro Text","Inter","Segoe UI","PingFang SC","Hiragino Sans GB","Noto Sans CJK SC","Noto Sans SC",sans-serif;
  --mono:ui-monospace,"SF Mono",SFMono-Regular,Menlo,Consolas,monospace;
  --ease:cubic-bezier(.2,.7,.2,1);
}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:var(--bg);color:var(--ink);font-family:var(--sans);-webkit-font-smoothing:antialiased;-webkit-text-size-adjust:100%;overflow-x:clip}
a{color:inherit;text-decoration:none}
button{font:inherit;color:inherit;cursor:pointer;border:0;background:none;text-align:inherit;-webkit-tap-highlight-color:transparent;touch-action:manipulation}
svg{display:block;flex:none;fill:none;stroke:currentColor;stroke-linecap:round;stroke-linejoin:round}
:focus-visible{outline:2px solid var(--up);outline-offset:3px}

.wrap{width:min(100% - 56px,1160px);max-width:1160px;margin:0 auto;padding:20px 0 88px}
.brand{display:flex;align-items:center;gap:8px;min-height:40px;font-size:13px;color:var(--ink2);white-space:nowrap}
.brand a{display:flex;align-items:center;gap:8px;color:var(--ink)}
.brand b{font-weight:600}.brand em{font-style:normal;color:var(--ink3)}

.hd{padding:40px 0 32px}
.hd h1{font-size:40px;line-height:1.18;font-weight:700;letter-spacing:-.03em;text-wrap:balance}
.hd .sub{margin-top:12px;font-size:15px;line-height:1.7;color:var(--ink2);max-width:820px;text-wrap:pretty}
.hd-tags{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}
.hd-tag{padding:3px 10px;border-radius:999px;background:#fff;box-shadow:inset 0 0 0 1px var(--line);font-size:12.5px;font-weight:500;color:var(--ink2)}
.sum-card{margin-top:22px;padding:18px 22px;border-radius:16px;background:var(--card);border:1px solid var(--line);box-shadow:0 1px 2px rgba(18,18,17,.03),0 10px 28px -20px rgba(18,18,17,.14)}
.sum-k{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:650;color:var(--up);letter-spacing:.01em}
.sum-k i{width:6px;height:6px;border-radius:50%;background:var(--up)}
.sum-card p{margin-top:6px;font-size:15px;line-height:1.7;color:var(--ink);text-wrap:pretty}

/* Optional excluded / rejected warning strip */
.rej{margin-bottom:36px;padding:22px 26px;border-radius:18px;background:#fffaf3;border:1px solid var(--warn-line)}
.rej-k{display:inline-block;padding:2px 8px;border-radius:4px;background:var(--warn-soft);color:var(--warn);font-size:12px;font-weight:650}
.rej h2{margin-top:10px;font-size:19px;line-height:1.35;font-weight:700;letter-spacing:-.015em;color:var(--ink)}
.rej .rej-sub{margin-top:4px;font-size:13.5px;line-height:1.6;color:var(--ink2)}
.rej-list{display:grid;gap:12px;margin-top:16px}
.rej-item{padding:14px 16px;border-radius:12px;background:#fff;border:1px solid var(--warn-line)}
.rej-head{display:flex;align-items:center;flex-wrap:wrap;gap:8px;font-size:14px;font-weight:700;color:var(--ink)}
.rej-head code{font-family:var(--mono);font-size:12px;font-weight:500;color:var(--ink3);background:var(--soft);padding:1px 6px;border-radius:4px}
.rej-head .rej-badge{padding:1px 7px;border-radius:4px;background:var(--warn-soft);color:var(--warn);font-size:11.5px;font-weight:600}
.rej-item p{margin-top:6px;font-size:13.5px;line-height:1.65;color:var(--ink2);text-wrap:pretty}

/* One-per-row editorial shortlist option */
.set{display:grid;grid-template-columns:minmax(0,1fr) auto;grid-template-areas:"top pick" "stage stage" "notes notes";column-gap:40px;align-items:end;padding:52px 0 58px;border-top:1px solid var(--line)}
.top{grid-area:top;min-width:0}
.k{display:flex;align-items:center;flex-wrap:wrap;gap:8px 10px;min-height:22px;font-size:13px;line-height:22px;color:var(--ink3);font-variant-numeric:tabular-nums}
.k b{font-weight:650;color:var(--ink)}
.k .rec{padding:0 7px;border-radius:4px;box-shadow:inset 0 0 0 1px rgba(13,122,83,.42);background:var(--up-soft);color:var(--up);font-size:12px;line-height:20px;font-weight:600}
.k .pill{padding:0 7px;border-radius:4px;background:var(--soft);color:var(--ink2);font-size:12px;line-height:20px;font-weight:550}
.k .pill.tier-S{background:#121211;color:#fff}
.k .pill.tier-A{background:rgba(13,122,83,.12);color:var(--up)}
.k .pill.gpu{background:rgba(13,122,83,.08);color:var(--up);box-shadow:inset 0 0 0 1px rgba(13,122,83,.25)}
.top h2{margin-top:10px;font-size:27px;line-height:35px;font-weight:700;letter-spacing:-.025em;text-wrap:balance}
.top h2 code{margin-left:10px;font-family:var(--mono);font-size:13px;font-weight:500;color:var(--ink3);vertical-align:middle}
.one{margin-top:6px;font-size:15.5px;line-height:1.65;color:var(--ink2);text-wrap:pretty;max-width:780px}

.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;height:44px;padding:0 24px;border-radius:999px;font-size:14px;font-weight:600;white-space:nowrap;transition:background .18s,color .18s,box-shadow .18s,transform .18s}
.btn svg{width:14px;height:14px}
.btn:active{transform:scale(.98)}
.pick{grid-area:pick;min-width:176px;background:var(--ink);color:#fff}
.pick:hover{background:#2c2b29}
.pick.copied,.pick.copied:hover{background:var(--up);color:#fff}

/* Same-brief visual comparison stage */
.stage{grid-area:stage;margin-top:26px;background:var(--card);border:1px solid var(--line);border-radius:20px;overflow:hidden;box-shadow:0 1px 2px rgba(18,18,17,.03),0 16px 38px -24px rgba(18,18,17,.16)}
.stage-bar{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;padding:12px 18px;border-bottom:1px solid var(--line2);background:#fcfbf8}
.stage-title{display:flex;align-items:center;gap:8px;font-size:12.5px;font-weight:600;color:var(--ink2)}
.stage-title b{color:var(--ink)}
.stage-act{display:flex;align-items:center;gap:8px}
.sbtn{display:inline-flex;align-items:center;gap:6px;height:30px;padding:0 12px;border-radius:999px;background:#fff;box-shadow:inset 0 0 0 1px var(--line);font-size:12px;font-weight:600;color:var(--ink);transition:background .15s,box-shadow .15s}
.sbtn:hover{background:var(--soft);box-shadow:inset 0 0 0 1px rgba(18,18,17,.22)}
.sbtn svg{width:12px;height:12px}
.zoom-note{font-size:12px;color:var(--ink3)}

.pair{display:grid;grid-template-columns:1fr 1fr;gap:14px;padding:16px;background:var(--soft)}
.pair.single{grid-template-columns:1fr}
.pane{min-width:0;display:flex;flex-direction:column;background:var(--card);border:1px solid var(--line);border-radius:14px;overflow:hidden}
.pane-hd{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:9px 13px;border-bottom:1px solid var(--line2);font-size:12px;font-weight:650;color:var(--ink2)}
.pane-hd .dot{display:inline-flex;align-items:center;gap:6px}
.pane-hd .dot i{width:7px;height:7px;border-radius:50%;background:var(--ink3)}
.pane.on .pane-hd{color:var(--up)}
.pane.on .pane-hd .dot i{background:var(--up)}
.pane-media{position:relative;background:#141413;aspect-ratio:16/10;overflow:hidden}
.pane-media.portrait{aspect-ratio:9/14;max-height:460px;margin:0 auto;width:100%}
.pane-media.img-btn{display:block;width:100%;cursor:zoom-in;padding:0}
.pane-media img,.pane-media video{display:block;width:100%;height:100%;object-fit:cover;object-position:top center;background:#141413}
.pane-media.joined-media{aspect-ratio:16/9}
.pane-media.joined-media img,.pane-media.joined-media video{object-fit:contain;background:#141413}
.pane-media.bad img{visibility:hidden}
.pane-media.bad::after{content:attr(data-err);position:absolute;inset:0;display:grid;place-items:center;padding:16px;text-align:center;font-size:12.5px;color:#b8b5ad;background:#1c1b19}
.pane-text{padding:16px 18px;font-size:13.5px;line-height:1.75;color:var(--ink);background:#fcfbf8;flex:1;text-wrap:pretty}
.stage-empty{padding:22px 24px;font-size:13.5px;line-height:1.65;color:var(--ink3);background:#fcfbf8}

.angle{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px 22px;padding:14px 18px 16px;border-top:1px solid var(--line2);background:#fff}
.angle-cell dt{font-size:11.5px;font-weight:600;color:var(--ink3);margin-bottom:2px}
.angle-cell dd{font-size:13px;line-height:1.55;color:var(--ink2);text-wrap:pretty}
.angle-cell.on dt{color:var(--up)}
.angle-cell.full{grid-column:1/-1;padding-top:8px;border-top:1px dashed var(--line2);font-size:12px;color:var(--ink3)}

/* Editorial rationale & specs (38fr 62fr matching /ui-inspire) */
.notes{grid-area:notes;display:grid;grid-template-columns:38fr 62fr;column-gap:52px;align-items:start;margin-top:28px}
.nh{font-size:13px;line-height:20px;font-weight:500;color:var(--ink3)}
.spec-col{display:grid;gap:18px}
.spec-dl{display:grid;gap:10px;margin-top:10px}
.spec-row{display:grid;grid-template-columns:68px minmax(0,1fr);gap:10px;font-size:13.5px;line-height:1.55;align-items:baseline}
.spec-row dt{font-size:12.5px;color:var(--ink3)}
.spec-row dd{color:var(--ink2);word-break:break-word}
.spec-row dd .flag-pill{display:inline-block;margin:0 6px 4px 0;padding:1px 7px;border-radius:4px;background:var(--warn-soft);color:var(--warn);font-size:12px;font-weight:600}
.spec-row dd .ok-pill{color:var(--up);font-weight:550}
.install-code{margin-top:4px;padding:8px 10px;border-radius:8px;background:var(--soft);border:1px solid var(--line);font-family:var(--mono);font-size:11.5px;line-height:1.5;color:var(--ink);overflow-x:auto;white-space:pre-wrap;word-break:break-all}

.pitfall-box{padding:14px 16px;border-radius:12px;background:#fffaf3;border:1px solid var(--warn-line)}
.pitfall-box .nh{color:var(--warn);font-weight:650}
.pitfall-box p{margin-top:6px;font-size:13.5px;line-height:1.65;color:var(--ink2);text-wrap:pretty}

.links-row{display:flex;flex-wrap:wrap;gap:14px;padding-top:12px;border-top:1px solid var(--line);font-size:13px;font-weight:550}
.links-row a{color:var(--up)}
.links-row a:hover{text-decoration:underline}
.links-row a.muted{color:var(--ink2)}

.why{list-style:none;counter-reset:w;margin-top:12px;display:grid;gap:16px}
.why li{counter-increment:w;position:relative;padding-left:28px;font-size:14.5px;line-height:1.72;color:var(--ink2);text-wrap:pretty}
.why li::before{content:counter(w);position:absolute;left:0;top:1px;font-size:14px;line-height:23px;font-weight:600;color:var(--ink3);font-variant-numeric:tabular-nums}
.why b{display:block;font-size:15.5px;line-height:24px;font-weight:650;color:var(--ink);margin-bottom:3px}

/* Bottom browse-more card (matching /ui-inspire) */
.more{margin-top:12px;padding:28px 32px;border-radius:20px;background:var(--soft);border:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;gap:24px;flex-wrap:wrap}
.more-t{min-width:0;max-width:580px}
.more-t h3{font-size:17px;line-height:1.4;font-weight:650;color:var(--ink)}
.more-t p{margin-top:4px;font-size:14px;line-height:1.6;color:var(--ink2)}
.more-act{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.more-btn{height:40px;padding:0 18px;background:#fff;color:var(--ink);box-shadow:inset 0 0 0 1px rgba(18,18,17,.14)}
.more-btn:hover{background:var(--ink);color:#fff;box-shadow:none}
.more-all{font-size:13.5px;font-weight:550;color:var(--ink2)}
.more-all:hover{color:var(--ink);text-decoration:underline}

.ft{margin-top:28px;padding-top:20px;border-top:1px solid var(--line);font-size:13px;line-height:1.7;color:var(--ink3)}

/* Lightbox dialog for inspecting screenshots */
dialog.lb{margin:auto;padding:0;border:0;width:min(1180px,calc(100vw - 32px));max-height:calc(100dvh - 32px);border-radius:20px;background:var(--card);color:var(--ink);box-shadow:0 32px 80px -24px rgba(0,0,0,.45);overflow:hidden}
dialog.lb::backdrop{background:rgba(18,18,17,.68);-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px)}
dialog.lb[open]{display:flex;flex-direction:column}
.lb-hd{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px 18px;border-bottom:1px solid var(--line);background:#fcfbf8}
.lb-cap{font-size:13.5px;font-weight:650;color:var(--ink)}
.lb-ctl{display:flex;align-items:center;gap:8px}
.lb-body{padding:16px;overflow:auto;background:#141413;display:grid;place-items:center}
.lb-body img{max-width:100%;max-height:calc(100dvh - 130px);object-fit:contain;border-radius:8px}

.toast{position:fixed;left:50%;bottom:28px;z-index:200;display:flex;align-items:center;gap:10px;width:max-content;max-width:calc(100vw - 32px);padding:9px 16px 9px 10px;border-radius:999px;background:rgba(18,18,17,.94);color:#fff;font-size:13px;font-weight:600;line-height:1.45;box-shadow:0 24px 60px -16px rgba(0,0,0,.55);transform:translate(-50%,24px) scale(.96);opacity:0;pointer-events:none;transition:transform .3s var(--ease),opacity .2s}
.toast.on{transform:translate(-50%,0);opacity:1}
.toast i{flex:none;display:grid;place-items:center;width:24px;height:24px;border-radius:50%;background:#fff;color:var(--ink)}
.toast svg{width:12px;height:12px}

@media(max-width:900px){
  .wrap{width:100%;padding:12px 18px 64px}
  .hd{padding:24px 0 24px}.hd h1{font-size:28px}.hd .sub{font-size:14px}
  .rej{padding:18px}
  .set{grid-template-columns:1fr;grid-template-areas:"top" "stage" "notes" "pick";padding:36px 0 44px}
  .top h2{font-size:22px;line-height:30px}
  .pair{grid-template-columns:1fr;padding:12px;gap:12px}
  .notes{grid-template-columns:1fr;row-gap:26px}
  .pick{width:100%;margin-top:24px}
  .more{padding:22px 20px}
}
@media(prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
"""


def cache_dir():
    return os.environ.get('STRINGERS_CACHE_DIR', '/tmp/stringers-cache')


def fetch_cached(url, refresh=False, timeout=20):
    os.makedirs(cache_dir(), exist_ok=True)
    key = hashlib.sha256(url.encode('utf-8')).hexdigest()[:16]
    ext = '.gz' if url.endswith('.gz') else '.cache'
    path = os.path.join(cache_dir(), f'pick-skill-{key}{ext}')
    if not refresh and os.path.isfile(path) and (time.time() - os.path.getmtime(path)) < CACHE_TTL:
        with open(path, 'rb') as f:
            return f.read()
    req = urllib.request.Request(url, headers={'User-Agent': 'stringers-pick-skill-board/1'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    tmp = path + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(data)
    os.replace(tmp, path)
    return data


def read_tsv(text):
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        return []
    head = lines[0].split('\t')
    rows = []
    for ln in lines[1:]:
        parts = ln.split('\t')
        parts += [''] * max(0, len(head) - len(parts))
        rows.append(dict(zip(head, parts)))
    return rows


def card_line(card, label):
    m = re.search(r'^- %s:\s*(.+)$' % re.escape(label), card, re.M)
    return m.group(1).strip() if m else ''


def card_title(card, slug):
    first = card.splitlines()[0].strip() if card else ''
    m = re.match(r'^#\s+(.+?)\s*\(`[^`]+`\)\s*$', first)
    return m.group(1).strip() if m else (first.lstrip('# ').strip() or slug)


def card_section(card, heading):
    m = re.search(r'^## %s\n(.*?)(?=^## |\Z)' % re.escape(heading), card, re.M | re.S)
    if not m:
        return []
    out = []
    for ln in m.group(1).splitlines():
        s = ln.strip()
        if s.startswith('- '):
            out.append(s[2:].strip())
        elif s:
            out.append(s)
    return out


def parse_excluded(text):
    entries = {}
    for block in re.split(r'(?=^#{2,3} )', text, flags=re.M):
        if not re.match(r'^#{2,3} ', block):
            continue
        first = block.splitlines()[0]
        m = re.search(r'`([a-z0-9][a-z0-9-]*)`', first)
        if not m:
            continue
        slug = m.group(1)
        name = re.sub(r'^#{2,3}\s+', '', first)
        name = re.sub(r'\s*\(`[^`]+`\).*$', '', name).strip() or slug
        stars = ''
        reason = ''
        verdict = ''
        for ln in block.splitlines()[1:]:
            s = ln.strip()
            ms = re.search(r'Stars:\s*([^|]+)', s)
            if ms and not stars:
                stars = ms.group(1).strip()
            if s.startswith('- '):
                if any(k in s for k in ('为什么被排除', '排除原因', '原因', 'Reason')):
                    reason = re.sub(r'^-\s*(?:为什么被排除|排除原因|原因|Reason)[:：]\s*', '', s)
                elif '实测定论' in s or 'Verdict' in s:
                    verdict = re.sub(r'^-\s*(?:实测定论|Verdict)[:：]\s*', '', s)
                elif not reason:
                    reason = s[2:].strip()
        entries[slug] = {
            'slug': slug,
            'name': name,
            'stars': stars,
            'reason': reason or verdict,
            'verdict': verdict,
            'raw': block.strip(),
        }
    return entries


def card_license(card, row):
    lic = str(row.get('license') or '').strip()
    if lic:
        return lic
    m = re.search(r'License:\s*([^|\n]+)', card)
    return m.group(1).strip() if m else ''


def card_flags(card, row):
    fl = str(row.get('flags') or '').strip()
    if fl:
        return fl
    return card_line(card, 'Flags')


def load_skills_library(tar_path=None, refresh=False):
    if tar_path:
        with open(tar_path, 'rb') as f:
            raw = f.read()
    else:
        # Share cache with stringers.py when available
        shared = os.path.join(cache_dir(), 'skills_data_skills-cards.tar.gz')
        if not refresh and os.path.isfile(shared) and (time.time() - os.path.getmtime(shared)) < CACHE_TTL:
            with open(shared, 'rb') as f:
                raw = f.read()
        else:
            raw = fetch_cached(BASE + '/skills/data/skills-cards.tar.gz', refresh=refresh)
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as tar:
        files = {re.sub(r'^\./', '', m.name): tar.extractfile(m).read().decode('utf-8', 'replace')
                 for m in tar if m.isfile()}
    by_slug = {}
    for row in read_tsv(files.get('index.tsv', '')):
        slug = row.get('slug', '').strip()
        if not slug:
            continue
        card = files.get(f'cards/{slug}.md', '')
        row['card'] = card
        row['name'] = card_title(card, slug)
        row['license'] = card_license(card, row)
        row['flags'] = card_flags(card, row)
        row['repo'] = card_line(card, 'Repo')
        row['install'] = card_line(card, 'Install')
        row['best_for'] = card_section(card, 'Best for')
        row['avoid'] = card_section(card, 'Avoid')
        by_slug[slug] = row
    excluded = parse_excluded(files.get('excluded.md', ''))
    return by_slug, excluded


def load_pairs_catalog(lang='zh', pairs_path=None, refresh=False, no_media=False):
    if no_media:
        return {}
    if pairs_path:
        with open(pairs_path, encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    try:
        page_url = BASE + ('/en/skills/' if lang == 'en' else '/skills/')
        page_html = fetch_cached(page_url, refresh=refresh, timeout=15).decode('utf-8', 'replace')
        tag = 'en' if lang == 'en' else 'zh'
        m = re.search(rf'catalog-{tag}\.[0-9a-f]+\.js', page_html)
        if not m:
            m = re.search(r'catalog-zh\.[0-9a-f]+\.js', page_html)
        if not m:
            return {}
        js_url = f'{BASE}/skills/data/{m.group(0)}'
        js = fetch_cached(js_url, refresh=refresh, timeout=20).decode('utf-8', 'replace')
        idx = js.find('const PAIRS=')
        if idx < 0:
            return {}
        pairs, _ = json.JSONDecoder().raw_decode(js, idx + len('const PAIRS='))
        return pairs if isinstance(pairs, dict) else {}
    except Exception:
        return {}


def resolve_media_url(val):
    if not isinstance(val, str):
        return ''
    s = val.strip()
    if not s:
        return ''
    if s.startswith(('http://', 'https://', 'data:')):
        return s
    if s.startswith(('/', './')):
        return urllib.parse.urljoin(SKILLS_BASE, s)
    return ''


def fmt_stars(val):
    s = str(val or '').strip()
    if not s:
        return ''
    if s.endswith('k') or s.endswith('K') or '★' in s:
        return s.replace('★', '').strip()
    try:
        n = int(s)
        if n >= 1000:
            return f'{n / 1000:.1f}k'
        return str(n)
    except ValueError:
        return s


def normalize_reasons(raw):
    out = []
    if isinstance(raw, str) and raw.strip():
        out.append({'title': '', 'body': raw.strip()})
        return out
    if not isinstance(raw, list):
        return out
    for item in raw:
        if isinstance(item, dict):
            title = str(item.get('title') or item.get('heading') or '').strip()
            body = str(item.get('body') or item.get('detail') or item.get('text') or '').strip()
            if title or body:
                out.append({'title': title, 'body': body})
        elif isinstance(item, str) and item.strip():
            s = item.strip()
            m = re.match(r'^([^：:]{2,36})[：:]\s*(.+)$', s)
            if m:
                out.append({'title': m.group(1).strip(), 'body': m.group(2).strip()})
            else:
                out.append({'title': '', 'body': s})
    return out


def render_stage(idx, slug, name, pair, S):
    esc = html_mod.escape
    if not isinstance(pair, dict) or not pair:
        return f'<div class="stage"><div class="stage-empty">{esc(S["no_media_note"])}</div></div>'

    variant = str(pair.get('variant') or '').upper()
    fmt = str(pair.get('format') or '').lower()
    shape = str(pair.get('shape') or '').lower()
    labels = pair.get('labels') if isinstance(pair.get('labels'), list) else []
    lbl_on = str(labels[0]).strip() if len(labels) >= 1 and str(labels[0]).strip() else S['with_skill']
    lbl_off = str(labels[1]).strip() if len(labels) >= 2 and str(labels[1]).strip() else S['without_skill']
    angle = pair.get('angle') if isinstance(pair.get('angle'), list) else []

    on_clip = resolve_media_url(pair.get('onClip'))
    off_clip = resolve_media_url(pair.get('offClip'))
    on_img = resolve_media_url(pair.get('on')) or resolve_media_url(pair.get('onOrig'))
    off_img = resolve_media_url(pair.get('off')) or resolve_media_url(pair.get('offOrig'))
    joined = resolve_media_url(pair.get('joined'))

    portrait_cls = ' portrait' if shape == 'portrait' else ''
    header_act = ''
    body_html = ''

    if variant == 'JOIN' and joined:
        if fmt == 'vid' or joined.lower().endswith(('.mp4', '.webm')):
            body_html = (
                '<div class="pair single">'
                '<div class="pane on">'
                f'<div class="pane-hd"><span class="dot"><i></i>{esc(S["joined_label"])}</span></div>'
                f'<div class="pane-media joined-media"><video src="{esc(joined)}" controls playsinline muted loop preload="metadata"></video></div>'
                '</div></div>'
            )
        else:
            header_act = f'<span class="zoom-note">{esc(S["zoom_hint"])}</span>'
            body_html = (
                '<div class="pair single">'
                '<div class="pane on">'
                f'<div class="pane-hd"><span class="dot"><i></i>{esc(S["joined_label"])}</span></div>'
                f'<button type="button" class="pane-media joined-media img-btn" data-lb-group="g-{idx}" data-lb-idx="0" data-lb-src="{esc(joined)}" data-lb-cap="{esc(name + " · " + S["joined_label"])}" data-err="{esc(S["img_broken"])}">'
                f'<img src="{esc(joined)}" alt="{esc(name)}" loading="lazy" decoding="async">'
                '</button></div></div>'
            )
    elif fmt == 'text' and isinstance(pair.get('on'), str) and isinstance(pair.get('off'), str):
        body_html = (
            '<div class="pair">'
            '<div class="pane on">'
            f'<div class="pane-hd"><span class="dot"><i></i>{esc(lbl_on)}</span></div>'
            f'<div class="pane-text">{esc(pair["on"])}</div>'
            '</div>'
            '<div class="pane off">'
            f'<div class="pane-hd"><span class="dot"><i></i>{esc(lbl_off)}</span></div>'
            f'<div class="pane-text">{esc(pair["off"])}</div>'
            '</div></div>'
        )
    elif on_clip and off_clip:
        header_act = (
            f'<button type="button" class="sbtn sync-btn" data-sync="sync-{idx}" data-state="paused">'
            '<svg viewBox="0 0 16 16" aria-hidden="true"><polygon points="4,2.5 13,8 4,13.5" fill="currentColor" stroke="none"/></svg>'
            f'<span>{esc(S["sync_play"])}</span></button>'
        )
        p_on = f' poster="{esc(on_img)}"' if on_img else ''
        p_off = f' poster="{esc(off_img)}"' if off_img else ''
        body_html = (
            f'<div class="pair" data-sync-group="sync-{idx}">'
            '<div class="pane on">'
            f'<div class="pane-hd"><span class="dot"><i></i>{esc(lbl_on)}</span></div>'
            f'<div class="pane-media{portrait_cls}"><video src="{esc(on_clip)}"{p_on} controls playsinline muted loop preload="metadata"></video></div>'
            '</div>'
            '<div class="pane off">'
            f'<div class="pane-hd"><span class="dot"><i></i>{esc(lbl_off)}</span></div>'
            f'<div class="pane-media{portrait_cls}"><video src="{esc(off_clip)}"{p_off} controls playsinline muted loop preload="metadata"></video></div>'
            '</div></div>'
        )
    elif on_img and off_img:
        header_act = f'<span class="zoom-note">{esc(S["zoom_hint"])}</span>'
        body_html = (
            '<div class="pair">'
            '<div class="pane on">'
            f'<div class="pane-hd"><span class="dot"><i></i>{esc(lbl_on)}</span></div>'
            f'<button type="button" class="pane-media{portrait_cls} img-btn" data-lb-group="g-{idx}" data-lb-idx="0" data-lb-src="{esc(on_img)}" data-lb-cap="{esc(name + " · " + lbl_on)}" data-err="{esc(S["img_broken"])}">'
            f'<img src="{esc(on_img)}" alt="{esc(name + " - " + lbl_on)}" loading="lazy" decoding="async">'
            '</button></div>'
            '<div class="pane off">'
            f'<div class="pane-hd"><span class="dot"><i></i>{esc(lbl_off)}</span></div>'
            f'<button type="button" class="pane-media{portrait_cls} img-btn" data-lb-group="g-{idx}" data-lb-idx="1" data-lb-src="{esc(off_img)}" data-lb-cap="{esc(name + " · " + lbl_off)}" data-err="{esc(S["img_broken"])}">'
            f'<img src="{esc(off_img)}" alt="{esc(name + " - " + lbl_off)}" loading="lazy" decoding="async">'
            '</button></div></div>'
        )
    else:
        return f'<div class="stage"><div class="stage-empty">{esc(S["no_media_note"])}</div></div>'

    angle_cells = []
    if variant == 'JOIN':
        if len(angle) >= 1 and angle[0]:
            angle_cells.append(f'<div class="angle-cell"><dt>{esc(S["angle_brief"])}</dt><dd>{esc(str(angle[0]))}</dd></div>')
        if len(angle) >= 2 and angle[1]:
            angle_cells.append(f'<div class="angle-cell on"><dt>{esc(S["angle_diff"])}</dt><dd>{esc(str(angle[1]))}</dd></div>')
        if len(angle) >= 3 and angle[2]:
            angle_cells.append(f'<div class="angle-cell full">{esc(S["angle_note"])}: {esc(str(angle[2]))}</div>')
    else:
        if len(angle) >= 2 and angle[1]:
            angle_cells.append(f'<div class="angle-cell on"><dt>{esc(S["angle_with"])}</dt><dd>{esc(str(angle[1]))}</dd></div>')
        if len(angle) >= 3 and angle[2]:
            angle_cells.append(f'<div class="angle-cell"><dt>{esc(S["angle_without"])}</dt><dd>{esc(str(angle[2]))}</dd></div>')
        if len(angle) >= 4 and angle[3]:
            angle_cells.append(f'<div class="angle-cell"><dt>{esc(S["angle_diff"])}</dt><dd>{esc(str(angle[3]))}</dd></div>')
        if len(angle) >= 5 and angle[4]:
            angle_cells.append(f'<div class="angle-cell full">{esc(S["angle_note"])}: {esc(str(angle[4]))}</div>')

    brief_txt = str(angle[0]).strip() if len(angle) >= 1 and angle[0] else ''
    bar_title = f'{esc(S["stage_label"])}' + (f' · <b>{esc(brief_txt)}</b>' if brief_txt else '')
    angle_html = f'<dl class="angle">{"".join(angle_cells)}</dl>' if angle_cells else ''

    return (
        '<div class="stage">'
        f'<div class="stage-bar"><div class="stage-title">{bar_title}</div><div class="stage-act">{header_act}</div></div>'
        f'{body_html}'
        f'{angle_html}'
        '</div>'
    )


def render_board(manifest, library, excluded, pairs):
    esc = html_mod.escape
    lang = 'en' if str(manifest.get('lang', 'zh')).lower().startswith('en') else 'zh'
    S = STRINGS[lang]

    options = manifest.get('options') or []
    if not isinstance(options, list) or not options:
        raise ValueError('board.json must contain a non-empty "options" list')
    if len(options) > MAX_OPTIONS:
        raise ValueError(f'At most {MAX_OPTIONS} options are supported (got {len(options)})')

    # Validate every picked slug against the tested library before generating HTML
    seen_slugs = set()
    validated = []
    for i, opt in enumerate(options, 1):
        if not isinstance(opt, dict):
            raise ValueError(f'Option #{i} must be a JSON object')
        slug = str(opt.get('slug') or '').strip().lower()
        if not slug:
            raise ValueError(f'Option #{i} is missing "slug"')
        if slug in seen_slugs:
            raise ValueError(f'Duplicate slug in options: {slug}')
        if slug in excluded:
            raise ValueError(f'Skill "{slug}" is on the excluded list — move it to "rejected" instead of "options"')
        if slug not in library:
            raise ValueError(f'Unknown skill slug "{slug}" (not found in tested Stringers library)')
        seen_slugs.add(slug)
        validated.append((opt, library[slug]))

    total_tested = len(library) + len(excluded)
    project = str(manifest.get('project') or manifest.get('app') or '').strip()
    title = str(manifest.get('title') or S['heading']).strip()
    summary = str(manifest.get('summary') or '').strip()
    tags = [str(t).strip() for t in (manifest.get('tags') or []) if str(t).strip()]
    footnote = str(manifest.get('footnote') or S['default_footnote']).strip()

    if manifest.get('subtitle'):
        subtitle = str(manifest['subtitle']).strip()
    elif project:
        subtitle = S['subtitle_tpl'].format(project=project, total=total_tested, count=len(validated))
    else:
        subtitle = S['subtitle_no_proj'].format(total=total_tested, count=len(validated))

    tags_html = ''
    if tags:
        tags_html = '<div class="hd-tags">' + ''.join(f'<span class="hd-tag">{esc(t)}</span>' for t in tags) + '</div>'

    summary_html = ''
    if summary:
        summary_html = (
            '<div class="sum-card">'
            f'<div class="sum-k"><i></i>{esc(S["summary_kicker"])}</div>'
            f'<p>{esc(summary)}</p>'
            '</div>'
        )

    # Optional rejected (excluded) section
    rejected_html = ''
    rej_items = manifest.get('rejected') or []
    if isinstance(rej_items, list) and rej_items:
        cards = []
        for item in rej_items:
            if isinstance(item, str):
                rslug, rnote = item.strip().lower(), ''
            elif isinstance(item, dict):
                rslug = str(item.get('slug') or '').strip().lower()
                rnote = str(item.get('note') or item.get('reason') or '').strip()
            else:
                continue
            if not rslug:
                continue
            info = excluded.get(rslug, {})
            rname = str(item.get('name') if isinstance(item, dict) and item.get('name') else info.get('name') or rslug)
            rstars = fmt_stars(info.get('stars', ''))
            reason_txt = rnote or info.get('reason') or ''
            code_part = f'<code>{esc(rslug)}</code>' if rname.lower() != rslug.lower() else ''
            stars_part = f'<code>★ {esc(rstars)}</code>' if rstars else ''
            cards.append(
                '<div class="rej-item">'
                f'<div class="rej-head"><span>{esc(rname)}</span>{code_part}{stars_part}<span class="rej-badge">{esc(S["rejected_kicker"])}</span></div>'
                + (f'<p>{esc(reason_txt)}</p>' if reason_txt else '')
                + '</div>'
            )
        if cards:
            rej_heading = S['rejected_heading_one'] if len(cards) == 1 else S['rejected_heading']
            rejected_html = (
                '<section class="rej" aria-label="Excluded skills">'
                f'<span class="rej-k">{esc(S["rejected_kicker"])}</span>'
                f'<h2>{esc(rej_heading)}</h2>'
                f'<p class="rej-sub">{esc(S["rejected_sub"])}</p>'
                f'<div class="rej-list">{"".join(cards)}</div>'
                '</section>'
            )

    copy_svg = (
        '<svg viewBox="0 0 16 16" aria-hidden="true">'
        '<rect x="5" y="5" width="8.5" height="8.5" rx="1.8" stroke-width="1.5"/>'
        '<path d="M10.5 5V3.7A1.7 1.7 0 0 0 8.8 2H3.7A1.7 1.7 0 0 0 2 3.7v5.1a1.7 1.7 0 0 0 1.7 1.7H5" stroke-width="1.5"/>'
        '</svg>'
    )

    sections = []
    pick_slugs = []
    for idx, (opt, row) in enumerate(validated, 1):
        slug = row['slug']
        pick_slugs.append(slug)
        name = str(opt.get('name') or row.get('name') or slug).strip()
        tier = str(row.get('tier') or '').strip().upper()
        stars = fmt_stars(row.get('stars', ''))
        lic = str(row.get('license') or '').strip()
        # Keep license concise in top pill, full text in spec table
        lic_short = lic.split('(', 1)[0].strip() if lic else ''
        flags_raw = str(row.get('flags') or '').strip()
        flags = [f.strip() for f in re.split(r'[,，、;；]+', flags_raw) if f.strip() and f.strip().lower() != 'none']
        stack = str(row.get('stack') or '').strip()
        compare = str(row.get('compare') or '').strip().lower()
        repo = str(row.get('repo') or '').strip()
        install = str(row.get('install') or '').strip()

        badge = str(opt.get('badge') or '').strip()
        is_rec = bool(opt.get('recommended')) or (idx == 1 and not any(bool(o.get('recommended')) for o, _ in validated))
        k_pills = [f'<b>{idx:02d}</b>']
        if is_rec:
            k_pills.append(f'<span class="rec">{esc(badge or S["recommended"])}</span>')
        elif badge:
            k_pills.append(f'<span class="pill">{esc(badge)}</span>')
        if tier:
            k_pills.append(f'<span class="pill tier-{esc(tier)}">Tier {esc(tier)}</span>')
        if stars:
            k_pills.append(f'<span class="pill">★ {esc(stars)}</span>')
        if lic_short:
            k_pills.append(f'<span class="pill">{esc(lic_short)}</span>')
        if compare == 'gpu60':
            k_pills.append(f'<span class="pill gpu">{esc(S["gpu60"])}</span>')

        headline = str(opt.get('headline') or opt.get('one_liner') or row.get('summary') or '').strip()

        # Rich reasons list
        reasons = normalize_reasons(opt.get('reasons') or opt.get('why'))
        if not reasons:
            fallback = str(opt.get('reason') or row.get('summary') or '').strip()
            if fallback:
                reasons = [{'title': '', 'body': fallback}]
        why_items = []
        for r in reasons:
            if r['title'] and r['body']:
                why_items.append(f'<li><b>{esc(r["title"])}</b>{esc(r["body"])}</li>')
            elif r['title']:
                why_items.append(f'<li><b>{esc(r["title"])}</b></li>')
            elif r['body']:
                why_items.append(f'<li>{esc(r["body"])}</li>')

        pitfall = str(opt.get('pitfall') or opt.get('avoid') or '').strip()
        if not pitfall and row.get('avoid'):
            pitfall = '；'.join(row['avoid'][:2]) if lang == 'zh' else '; '.join(row['avoid'][:2])

        pitfall_html = ''
        if pitfall:
            pitfall_html = (
                '<div class="pitfall-box">'
                f'<div class="nh">{esc(S["pitfall_heading"])}</div>'
                f'<p>{esc(pitfall)}</p>'
                '</div>'
            )

        flags_html = (
            ''.join(f'<span class="flag-pill">{esc(fl)}</span>' for fl in flags)
            if flags else f'<span class="ok-pill">{esc(S["flags_none"])}</span>'
        )
        install_html = ''
        if install:
            install_html = (
                f'<div class="spec-row"><dt>{esc(S["install_label"])}</dt>'
                f'<dd><div class="install-code">{esc(install)}</div></dd></div>'
            )

        card_url = f'{S["gallery_base"]}?pick={urllib.parse.quote(slug)}'
        links = [f'<a href="{esc(card_url)}" target="_blank" rel="noopener">{esc(S["view_card"])}</a>']
        if repo.startswith(('http://', 'https://')):
            links.append(f'<a class="muted" href="{esc(repo)}" target="_blank" rel="noopener">{esc(S["view_repo"])}</a>')

        cmd = str(opt.get('install_cmd') or opt.get('copy_command') or '').strip()
        if not cmd:
            cmd = S['default_cmd_tpl'].format(n=idx, name=name, slug=slug)

        stage_html = render_stage(idx, slug, name, pairs.get(slug), S)

        sections.append(
            f'<section class="set" id="pick-{idx}" data-slug="{esc(slug)}">'
            '<div class="top">'
            f'<div class="k">{"".join(k_pills)}</div>'
            f'<h2>{esc(name)}<code>{esc(slug)}</code></h2>'
            + (f'<p class="one">{esc(headline)}</p>' if headline else '')
            + '</div>'
            f'<button type="button" class="btn pick" data-n="{idx}" data-name="{esc(name)}" data-cmd="{esc(cmd)}">'
            f'{copy_svg}<span>{esc(S["copy_btn"])}</span></button>'
            f'{stage_html}'
            '<div class="notes">'
            '<div class="spec-col">'
            '<div>'
            f'<div class="nh">{esc(S["spec_heading"])}</div>'
            '<dl class="spec-dl">'
            + (f'<div class="spec-row"><dt>{esc(S["stack_label"])}</dt><dd>{esc(stack)}</dd></div>' if stack else '')
            + (f'<div class="spec-row"><dt>{esc(S["license_label"])}</dt><dd>{esc(lic)}</dd></div>' if lic else '')
            + f'<div class="spec-row"><dt>{esc(S["flags_label"])}</dt><dd>{flags_html}</dd></div>'
            + install_html
            + '</dl></div>'
            f'{pitfall_html}'
            f'<div class="links-row">{"".join(links)}</div>'
            '</div>'
            '<div class="why-col">'
            f'<div class="nh">{esc(S["reasons_heading"])}</div>'
            f'<ol class="why">{"".join(why_items)}</ol>'
            '</div>'
            '</div>'
            '</section>'
        )

    short_pick_url = f'{S["gallery_base"]}?pick={",".join(urllib.parse.quote(s) for s in pick_slugs)}'
    more_html = (
        '<aside class="more">'
        '<div class="more-t">'
        f'<h3>{esc(S["more_heading"])}</h3>'
        f'<p>{esc(S["more_desc"].format(total=total_tested))}</p>'
        '</div>'
        '<div class="more-act">'
        f'<a class="btn more-btn" href="{esc(short_pick_url)}" target="_blank" rel="noopener">{esc(S["more_btn_pick"].format(count=len(pick_slugs)))}</a>'
        f'<a class="more-all" href="{esc(S["gallery_base"])}" target="_blank" rel="noopener">{esc(S["more_btn_all"].format(total=total_tested))}</a>'
        '</div>'
        '</aside>'
    )

    js_strings = json.dumps({
        'copy_btn': S['copy_btn'],
        'copied_btn': S['copied_btn'],
        'toast_tpl': S['toast_tpl'],
        'prompt_fallback': S['prompt_fallback'],
        'sync_play': S['sync_play'],
        'sync_pause': S['sync_pause'],
    }, ensure_ascii=False)

    board_js = f"""
(function(){{
  var T = {js_strings};
  var toast = document.getElementById('toast');
  var toastMsg = document.getElementById('toast-msg');
  var toastTimer = null;

  document.addEventListener('error', function(e){{
    var el = e.target;
    if (el && el.tagName === 'IMG' && el.parentElement) {{
      el.parentElement.classList.add('bad');
    }}
  }}, true);

  function showToast(msg){{
    toastMsg.textContent = msg;
    toast.classList.add('on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function(){{ toast.classList.remove('on'); }}, 3400);
  }}

  function copyText(text){{
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      return navigator.clipboard.writeText(text).then(function(){{ return true; }}).catch(function(){{ return fallbackCopy(text); }});
    }}
    return Promise.resolve(fallbackCopy(text));
  }}

  function fallbackCopy(text){{
    try {{
      var ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      var ok = document.execCommand('copy');
      document.body.removeChild(ta);
      return !!ok;
    }} catch (err) {{ return false; }}
  }}

  document.querySelectorAll('.pick').forEach(function(btn){{
    btn.addEventListener('click', function(){{
      var cmd = btn.getAttribute('data-cmd') || '';
      var n = btn.getAttribute('data-n') || '';
      var name = btn.getAttribute('data-name') || '';
      copyText(cmd).then(function(ok){{
        if (!ok) {{ window.prompt(T.prompt_fallback, cmd); return; }}
        document.querySelectorAll('.pick.copied').forEach(function(b){{
          b.classList.remove('copied');
          var sp = b.querySelector('span');
          if (sp) sp.textContent = T.copy_btn;
        }});
        btn.classList.add('copied');
        var sp = btn.querySelector('span');
        if (sp) sp.textContent = T.copied_btn;
        showToast(T.toast_tpl.replace('{{n}}', n).replace('{{name}}', name));
      }});
    }});
  }});

  document.querySelectorAll('.sync-btn').forEach(function(btn){{
    btn.addEventListener('click', function(){{
      var gid = btn.getAttribute('data-sync');
      var wrap = document.querySelector('[data-sync-group="' + gid + '"]');
      if (!wrap) return;
      var vids = Array.prototype.slice.call(wrap.querySelectorAll('video'));
      var playing = btn.getAttribute('data-state') === 'playing';
      if (playing) {{
        vids.forEach(function(v){{ v.pause(); }});
        btn.setAttribute('data-state', 'paused');
        btn.querySelector('span').textContent = T.sync_play;
      }} else {{
        vids.forEach(function(v){{ try {{ v.currentTime = 0; }} catch(e){{}} v.play().catch(function(){{}}); }});
        btn.setAttribute('data-state', 'playing');
        btn.querySelector('span').textContent = T.sync_pause;
      }}
    }});
  }});

  // Lightbox for high-res screenshot comparison
  var lb = document.getElementById('lb');
  var lbImg = document.getElementById('lb-img');
  var lbCap = document.getElementById('lb-cap');
  var lbPrev = document.getElementById('lb-prev');
  var lbNext = document.getElementById('lb-next');
  var lbClose = document.getElementById('lb-close');
  var curGroup = [];
  var curIdx = 0;

  function showLb(i){{
    if (!curGroup.length) return;
    curIdx = (i + curGroup.length) % curGroup.length;
    var item = curGroup[curIdx];
    lbImg.src = item.src;
    lbImg.alt = item.cap;
    lbCap.textContent = item.cap;
    var multi = curGroup.length > 1;
    lbPrev.hidden = !multi;
    lbNext.hidden = !multi;
  }}

  document.querySelectorAll('.img-btn').forEach(function(btn){{
    btn.addEventListener('click', function(){{
      var g = btn.getAttribute('data-lb-group');
      var nodes = Array.prototype.slice.call(document.querySelectorAll('.img-btn[data-lb-group="' + g + '"]'));
      curGroup = nodes.map(function(n){{
        return {{ src: n.getAttribute('data-lb-src') || '', cap: n.getAttribute('data-lb-cap') || '' }};
      }});
      var idx = parseInt(btn.getAttribute('data-lb-idx') || '0', 10) || 0;
      showLb(idx);
      if (lb && lb.showModal) lb.showModal();
    }});
  }});

  if (lbPrev) lbPrev.addEventListener('click', function(){{ showLb(curIdx - 1); }});
  if (lbNext) lbNext.addEventListener('click', function(){{ showLb(curIdx + 1); }});
  if (lbClose) lbClose.addEventListener('click', function(){{ lb.close(); }});
  if (lb) {{
    lb.addEventListener('click', function(e){{ if (e.target === lb) lb.close(); }});
    lb.addEventListener('keydown', function(e){{
      if (e.key === 'ArrowLeft') showLb(curIdx - 1);
      else if (e.key === 'ArrowRight') showLb(curIdx + 1);
    }});
  }}
}})();
"""

    return f"""<!DOCTYPE html>
<html lang="{esc(S['html_lang'])}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} · Stringers</title>
<style>{BOARD_CSS}</style>
</head>
<body>
<main class="wrap">
  <div class="brand">
    <a href="{esc(S['gallery_base'])}" target="_blank" rel="noopener">{BRAND_SVG}<b>Stringers</b></a>
    <em>/</em>
    <span>{esc(S['brand_sub'])}</span>
  </div>
  <header class="hd">
    <h1>{esc(title)}</h1>
    <p class="sub">{esc(subtitle)}</p>
    {tags_html}
    {summary_html}
  </header>
  {rejected_html}
  {''.join(sections)}
  {more_html}
  <footer class="ft">{esc(footnote)}</footer>
</main>

<dialog class="lb" id="lb" aria-label="Image preview">
  <div class="lb-hd">
    <span class="lb-cap" id="lb-cap"></span>
    <div class="lb-ctl">
      <button type="button" class="sbtn" id="lb-prev">{esc(S['prev'])}</button>
      <button type="button" class="sbtn" id="lb-next">{esc(S['next'])}</button>
      <button type="button" class="sbtn" id="lb-close">{esc(S['close'])}</button>
    </div>
  </div>
  <div class="lb-body"><img id="lb-img" src="" alt=""></div>
</dialog>

<div class="toast" id="toast" role="status" aria-live="polite">
  <i><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8.5 6.5 12 13 4.5" stroke-width="2"/></svg></i>
  <span id="toast-msg"></span>
</div>
<script>{board_js}</script>
</body>
</html>
"""


def open_page(path):
    """Reuse early-birds-report.py's open_page when present; never raises and skips headless/CI/no-open."""
    sibling = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'early-birds-report.py')
    if os.path.isfile(sibling):
        try:
            spec = importlib.util.spec_from_file_location('_stringers_early_birds_report', sibling)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return bool(mod.open_page(path))
        except Exception:
            pass
    if os.environ.get('STRINGERS_NO_OPEN') or os.environ.get('CI'):
        return False
    try:
        if os.name == 'nt':
            os.startfile(path)
            return True
        if sys.platform != 'darwin' and not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
            return False
        quiet = subprocess.DEVNULL
        opener = subprocess.Popen(
            ['open' if sys.platform == 'darwin' else 'xdg-open', path],
            stdin=quiet, stdout=quiet, stderr=quiet, start_new_session=True,
        )
        try:
            return opener.wait(timeout=3) == 0
        except subprocess.TimeoutExpired:
            return True
    except Exception:
        return False


def main(argv=None):
    ap = argparse.ArgumentParser(description='Build an offline Stringers /pick-skill shortlist board.')
    ap.add_argument('manifest', help='Path to board.json')
    ap.add_argument('-o', '--out', default='', help='Output directory (default: <manifest-dir>/board)')
    ap.add_argument('--library-tar', default='', help='Optional local skills-cards.tar.gz path (for offline tests)')
    ap.add_argument('--pairs-json', default='', help='Optional local PAIRS JSON path (for offline tests)')
    ap.add_argument('--no-media', action='store_true', help='Skip fetching online comparison media catalog')
    ap.add_argument('--no-open', action='store_true', help='Do not open the generated board in the default browser')
    ap.add_argument('--refresh', action='store_true', help='Force refresh cached Stringers data')
    args = ap.parse_args(argv)

    with open(args.manifest, encoding='utf-8') as f:
        manifest = json.load(f)

    lang = 'en' if str(manifest.get('lang', 'zh')).lower().startswith('en') else 'zh'
    library, excluded = load_skills_library(tar_path=args.library_tar or None, refresh=args.refresh)
    pairs = load_pairs_catalog(lang=lang, pairs_path=args.pairs_json or None, refresh=args.refresh, no_media=args.no_media)
    page = render_board(manifest, library, excluded, pairs)

    out_dir = os.path.abspath(args.out or os.path.join(os.path.dirname(os.path.abspath(args.manifest)), 'board'))
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, 'index.html')
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(page)
    opened = (not args.no_open) and open_page(out_path)
    print(out_path)
    print('opened: ' + ('yes' if opened else 'no'))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print(f'error: {exc}', file=sys.stderr)
        sys.exit(2)
