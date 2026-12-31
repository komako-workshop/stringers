#!/usr/bin/env python3
"""Compile a free-form Markdown growth report (report.md) into a single-file editorial HTML board (report.html).

    python3 growth-map-report.py DIR [--no-open]    # reads DIR/report.md, writes DIR/report.html

Matches the latest Stringers warm-paper visual system: borderless fading breadcrumb header,
borderless left focused-accordion TOC automatically generated from ## and ### headings,
tabular-numeral Markdown tables, callout/verdict blockquotes, and automatic playable <video> /
carousel <img> card grids from standard Markdown image syntax ![tag｜caption](url).
Standard library only.
"""
import html
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def sibling(name):
    spec = importlib.util.spec_from_file_location(re.sub(r'\W', '_', name[:-3]), os.path.join(HERE, name))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


base = sibling('early-birds-report.py')
e = base.e
LOGO = base.LOGO

ICONS = {
    'check': '<path stroke-width="2" d="m3.2 8.4 3.1 3.1 6.5-7"/>',
    'x': '<path stroke-width="1.7" d="m4 4 8 8m0-8-8 8"/>',
    'copy': '<rect stroke-width="1.5" x="5.6" y="5.6" width="8" height="8" rx="2.2"/><path stroke-width="1.5" d="M10.4 5.4V4.6a2.2 2.2 0 0 0-2.2-2.2H4.6a2.2 2.2 0 0 0-2.2 2.2v3.6a2.2 2.2 0 0 0 2.2 2.2h.8"/>',
    'menu': '<path stroke-width="1.5" d="M2.5 4.2h11M2.5 8h11M2.5 11.8h11"/>',
    'chev': '<path stroke-width="1.5" d="m6 4 4 4-4 4"/>',
    'open': '<path stroke-width="1.4" d="M4.8 5.8 8 2.7l3.2 3.1M4.8 10.2 8 13.3l3.2-3.1"/>',
    'close': '<path stroke-width="1.4" d="M4.8 2.7 8 5.8l3.2-3.1M4.8 13.3 8 10.2l3.2 3.1"/>',
}

WORDS = {
    'zh': dict(
        lang='zh-CN', home='https://stringers.io/', board='获量拆解报告', asof='数据截至 %s',
        toc='目录', overview='概览与结论', fold_toc='收起目录', unfold_toc='展开目录',
        expand_all='展开全部章节', collapse_all='仅展开当前章', toggle_ch='展开或收起', close='关闭',
        copy_all='复制给 Agent', copy_sec='复制这章', copied='已复制',
        toast_copied='已复制，直接粘贴给你的 Agent',
        toast_failed='浏览器未允许自动复制，请手动复制下面这段话：',
        foot='收入数字均为第三方估算，只看数量级；原片与图片素材版权归原发布方所有。',
        prompt_all='我看了「%d」的获量拆解报告，结合我现在的 App 和资源条件，帮我挑出最该先测的 1–2 条获量路线，并把第一批可执行的素材脚本或测试方案做出来。',
    ),
    'en': dict(
        lang='en', home='https://stringers.io/en/', board='Acquisition Report', asof='Data as of %s',
        toc='Contents', overview='Overview', fold_toc='Hide outline', unfold_toc='Show outline',
        expand_all='Expand all sections', collapse_all='Focus current section', toggle_ch='Toggle section', close='Close',
        copy_all='Copy for Agent', copy_sec='Copy section', copied='Copied',
        toast_copied='Copied — paste back to your Agent',
        toast_failed='Clipboard unavailable. Please copy manually:',
        foot='Revenue figures are third-party estimates (order of magnitude only); media assets belong to their original publishers.',
        prompt_all='I read the acquisition report for "%d". Based on my current app and constraints, pick the best 1–2 acquisition routes to test first and build the first batch of executable creatives or tests.',
    ),
}

CSS = r"""
:root{
  color-scheme:light;
  --bg:#fbfaf7;--card:#ffffff;--soft:#f4f1ea;--chip:#efece4;
  --ink:#181715;--ink2:#5c5953;--ink3:#8c8880;--nav-ink:#747067;
  --hair:#eeeae1;--edge:#e9e5db;--line:#dedacf;--line-hi:#c9c4b7;
  --go:#166534;--go-bg:#f0f7f2;--go-line:#d3e9da;
  --warn:#9a3412;--warn-bg:#fff4ec;--warn-line:#f6d4be;
  --sans:-apple-system,BlinkMacSystemFont,"PingFang SC","Helvetica Neue","Noto Sans SC","Noto Sans CJK SC","SF Pro Text",Inter,"Segoe UI","Microsoft YaHei",sans-serif;
  --mono:ui-monospace,"SF Mono",SFMono-Regular,Menlo,Consolas,monospace;
  --ease:cubic-bezier(.3,.7,.2,1);
  --top:48px;--w:820px;--nav:220px;--gut:36px;--keep:calc(var(--gut) + var(--nav) + 40px);
}
*{box-sizing:border-box;margin:0;padding:0}
html{background:var(--bg);scroll-behavior:smooth;scroll-padding-top:var(--top);-webkit-text-size-adjust:100%}
html.lock{overflow:hidden}
body{padding-top:var(--top);background:var(--bg);color:var(--ink);font:15.5px/1.88 var(--sans);letter-spacing:.01em;-webkit-font-smoothing:antialiased;overflow-x:clip;text-autospace:normal}
a{color:inherit;text-decoration:none}
button{font:inherit;letter-spacing:inherit;color:inherit;cursor:pointer;border:0;background:none;-webkit-tap-highlight-color:transparent}
svg{width:14px;height:14px;flex:none;display:block;fill:none;stroke:currentColor;stroke-linecap:round;stroke-linejoin:round}
img,video{display:block;max-width:100%}
[hidden]{display:none!important}
:focus-visible{outline:2px solid var(--go);outline-offset:2px}

/* Borderless fading warm-paper top bar */
.top{position:fixed;left:0;right:0;top:0;z-index:20;height:var(--top);display:flex;align-items:center;gap:6px;padding:0 20px;pointer-events:none}
.top>*{pointer-events:auto}
.top::before{content:"";position:absolute;z-index:-1;inset:0 0 -10px;pointer-events:none;background:linear-gradient(rgba(251,250,247,.96) 76%,rgba(251,250,247,0));-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);-webkit-mask:linear-gradient(#000 80%,transparent);mask:linear-gradient(#000 80%,transparent)}
.tool{display:grid;place-items:center;flex:none;width:30px;height:30px;border-radius:8px;color:var(--ink3);transition:color .15s,background .15s}
.tool:hover{color:var(--ink);background:rgba(24,23,21,.045)}
.tool svg{width:16px;height:16px}
.crumbs{display:flex;align-items:center;min-width:0;margin-right:auto;font-size:13px;line-height:20px;color:var(--ink3);white-space:nowrap}
.crumbs>*+*::before{content:"/";margin:0 9px;color:#d3cec2}
.crumbs a{display:flex;align-items:center;gap:7px;border-radius:4px;transition:color .15s}
.crumbs a:hover{color:var(--ink)}
.crumbs b{min-width:0;overflow:hidden;text-overflow:ellipsis;font-weight:500;color:var(--ink2)}
.logo{width:18px;height:18px;stroke:none}

.btn{display:inline-grid;flex:none;height:30px;padding:0 12px;border:1px solid var(--line);border-radius:8px;background:rgba(255,255,255,.72);font-size:13px;font-weight:500;color:var(--ink2);white-space:nowrap;transition:color .15s,border-color .15s,background .15s,transform .12s}
.btn:hover{color:var(--ink);border-color:var(--line-hi);background:var(--card)}
.btn:active{transform:scale(.97)}
.btn>span{grid-area:1/1;display:inline-flex;align-items:center;justify-content:center;gap:6px}
.btn .b,.btn.done .a{visibility:hidden}.btn.done .b{visibility:visible;color:var(--go)}

/* Borderless focused-accordion left TOC */
.side a{position:relative;display:block;min-width:0;border-radius:6px;transition:color .15s}
.side a>span{display:block;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.side a:focus-visible,.side .tw:focus-visible{outline-offset:-2px}
.side .h2{flex:1;padding:6px 4px 6px 14px;font-size:13.5px;line-height:22px;font-weight:500;color:var(--nav-ink);transition:color .25s}
.side .h2:hover,.side .h2.on{color:var(--ink)}
.side .h2.on{font-weight:600}
.side .h3{padding:3.5px 6px 3.5px 14px;margin-left:12px;font-size:12.5px;line-height:22px;color:var(--ink2)}
.side .h3:hover{color:var(--ink)}
.side a[aria-current],.side .h2.on[aria-current]{color:var(--go)}
.side .h3[aria-current]{font-weight:500}
.side a::before{content:"";position:absolute;left:0;top:50%;width:2px;height:14px;margin-top:-7px;border-radius:2px;background:var(--go);opacity:0;transform:scaleY(.2);transition:transform .28s var(--ease),opacity .2s}
.side a[aria-current]::before{opacity:1;transform:none}

.hr{display:flex;align-items:center}
.side-h{display:flex;align-items:center;gap:2px;height:74px;padding:40px 0 0 14px;font-size:12px;color:var(--ink3)}
.side-h>span{flex:1}
.side-h .tool{width:26px;height:26px}.side-h .tool svg{width:14px;height:14px}
.side-h .all{opacity:.55;transition:opacity .2s,color .15s,background .15s}
.side:hover .all,.side .all:focus-visible{opacity:1}
.side-h .shut,.all .open,.all.closed .close{display:none}
.all.closed .open{display:block}

.tw{order:2;display:grid;place-items:center;flex:none;width:24px;height:30px;border-radius:6px;color:var(--ink3)}
.tw:hover{color:var(--ink)}
.tw svg{width:12px;height:12px;opacity:0;transition:transform .3s var(--ease),opacity .15s}
.hr:hover .tw svg,.tw:focus-visible svg{opacity:.8}
.ch:not(.off) .tw svg{transform:rotate(90deg)}

.kids{display:grid;grid-template-rows:1fr;transition:grid-template-rows .42s var(--ease),opacity .36s,visibility .42s}
.kids>div{position:relative;min-height:0;overflow:hidden}
.kids>div>*:first-child{margin-top:2px}
.kids>div>*:last-child{margin-bottom:10px}
.off .kids{grid-template-rows:0fr;opacity:0;visibility:hidden}

.tree{overflow-y:auto;overscroll-behavior:contain;scrollbar-width:none;padding:14px 0 72px}
.tree::-webkit-scrollbar{display:none}
.tip{position:fixed;z-index:60;max-width:360px;padding:5px 11px;border-radius:8px;background:var(--card);box-shadow:0 0 0 1px rgba(24,23,21,.05),0 6px 20px rgba(24,23,21,.09);font-size:12.5px;line-height:1.6;color:var(--ink);pointer-events:none;opacity:0;transform:translate(-4px,-50%);transition:opacity .14s,transform .14s}
.tip.up{opacity:1;transform:translate(0,-50%)}
.veil{display:none}

/* Editorial prose column */
main{width:min(var(--w),100% - 56px);margin:0 auto;padding:56px 0 104px}
main [id]{scroll-margin-top:calc(var(--top) + 22px)}
main #overview{scroll-margin-top:200px}

@media(min-width:1040px){
  main{margin-left:max((100% - var(--w))/2,var(--keep));width:min(var(--w),100% - var(--keep) - 40px);transition:margin .3s var(--ease),width .3s var(--ease)}
  .side{position:fixed;z-index:10;left:max(var(--gut),50vw - 780px);top:var(--top);bottom:0;width:var(--nav);display:flex;flex-direction:column;transition:opacity .22s,transform .3s var(--ease),visibility .3s}
  .side .shut{display:none}
  .tree{flex:1;min-height:0;-webkit-mask:linear-gradient(transparent,#000 14px,#000 calc(100% - 56px),transparent);mask:linear-gradient(transparent,#000 14px,#000 calc(100% - 56px),transparent)}
  .fold{--keep:40px}
  .fold .side{opacity:0;visibility:hidden;transform:translateX(-14px)}
}
@media(max-width:1039px){
  .side{position:fixed;z-index:40;left:8px;top:8px;bottom:8px;width:min(312px,84vw);display:flex;flex-direction:column;padding:6px 10px 0 14px;border-radius:16px;background:var(--bg);box-shadow:0 12px 48px rgba(24,23,21,.16);transform:translateX(calc(-100% - 60px));visibility:hidden;transition:transform .3s var(--ease),visibility .3s}
  .open .side{transform:none;visibility:visible}
  .side-h{flex:none;height:48px;padding:0 0 0 14px;font-size:13px}
  .side-h .tool{width:36px;height:36px}.side-h .tool svg{width:15px;height:15px}
  .side-h .all{opacity:1}.side-h .shut{display:grid}
  .tree{flex:1;min-height:0;padding:2px 0 28px}
  .side .h2{padding-top:9px;padding-bottom:9px;font-size:15px}
  .tw{width:36px;height:40px}.tw svg{opacity:.6}
  .side .h3{padding-top:7px;padding-bottom:7px;font-size:14px}
  .veil{display:block;position:fixed;z-index:30;inset:0;background:rgba(24,23,21,.26);opacity:0;visibility:hidden;transition:opacity .24s,visibility .24s}
  .open .veil{opacity:1;visibility:visible}
  .tool#menu{width:36px;height:36px}
}

/* Header & Typography */
.eyebrow{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;font-size:13px;color:var(--ink3)}
.eyebrow .tag{padding:2px 10px;border-radius:999px;background:var(--go-bg);color:var(--go);box-shadow:inset 0 0 0 1px var(--go-line);font-size:12.5px;font-weight:600}
h1{margin-top:16px;font-size:33px;line-height:1.34;font-weight:740;letter-spacing:-.015em}

.article{margin-top:20px}
.article>*+*{margin-top:15px}
.article h2{margin-top:68px;font-size:25px;line-height:1.38;font-weight:730;letter-spacing:-.01em;padding-bottom:8px;border-bottom:1px solid var(--hair)}
.article h3{margin-top:34px;font-size:18.5px;line-height:1.45;font-weight:680;color:var(--ink)}
.article h4{margin-top:22px;font-size:15.5px;line-height:1.5;font-weight:660;color:var(--ink)}
.article p{color:var(--ink2);text-wrap:pretty}
.article b,.article strong{color:var(--ink);font-weight:660}
.article a{color:var(--go);text-decoration:underline;text-decoration-color:var(--go-line);text-underline-offset:3px}
.article a:hover{text-decoration-color:var(--go)}
.article ul,.article ol{padding-left:22px;color:var(--ink2)}
.article li{padding-left:2px}.article li+li{margin-top:7px}
.article li::marker{color:var(--go);font-variant-numeric:tabular-nums}
.article hr{margin:40px 0;border:0;border-top:1px solid var(--hair)}
.article code{padding:1px 5px;border-radius:5px;background:var(--soft);font:.87em/1.5 var(--mono);color:var(--ink);overflow-wrap:anywhere}
.article pre{padding:14px 16px;border-radius:10px;background:var(--soft);border:1px solid var(--edge);font:13px/1.7 var(--mono);overflow-x:auto}
.article pre code{padding:0;background:none}

/* Blockquotes & Lead Verdict */
.article blockquote{padding:16px 20px;border-radius:12px;background:var(--soft);border-left:3px solid var(--line-hi);color:var(--ink2)}
.article blockquote.verdict{background:var(--go-bg);border:1px solid var(--go-line);border-left:3px solid var(--go);color:#1f3828}
.article blockquote.verdict b,.article blockquote.verdict strong{color:#11291b}
.article blockquote>*+*{margin-top:9px}

/* Tables */
.tbl-wrap{margin-top:18px;border:1px solid var(--edge);border-radius:12px;background:var(--card);overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:13.5px;line-height:1.65;font-variant-numeric:tabular-nums}
thead th{text-align:left;padding:10px 15px;font-size:12.5px;font-weight:600;color:var(--ink2);background:var(--soft);border-bottom:1px solid var(--edge);white-space:nowrap}
tbody td{padding:11px 15px;border-top:1px solid var(--hair);color:var(--ink2);vertical-align:top}
tbody tr:hover td{background:#fcfbf8}
tbody td:first-child{font-weight:620;color:var(--ink)}
th.r,td.r{text-align:right;white-space:nowrap}
th.nw,td.nw{white-space:nowrap}
@media(max-width:640px){thead th,tbody td{padding:9px 11px}}

/* Playable video & image media grid */
.mgrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin-top:18px}
.mgrid.one{grid-template-columns:minmax(0,440px)}
.mgrid.two{grid-template-columns:repeat(2,minmax(0,1fr))}
.m-card{display:flex;flex-direction:column;border:1px solid var(--edge);border-radius:12px;background:var(--card);overflow:hidden}
.m-stage{position:relative;background:#151412;aspect-ratio:9/14;max-height:360px;overflow:hidden;display:flex;align-items:center;justify-content:center}
.m-stage video,.m-stage img{width:100%;height:100%;object-fit:contain;background:#151412}
.pin{position:absolute;left:9px;top:9px;z-index:2;padding:3px 9px;border-radius:999px;background:rgba(24,23,21,.78);color:#fff;font-size:11.5px;font-weight:600;backdrop-filter:blur(6px);font-variant-numeric:tabular-nums}
.pin.warn{background:rgba(154,52,18,.9)}
.pin.go{background:rgba(22,101,52,.9)}
.m-body{padding:11px 13px 12px;display:flex;flex-direction:column;gap:4px;flex:1}
.m-body b{font-size:13.5px;line-height:1.45;color:var(--ink)}
.m-body p{font-size:12.5px;line-height:1.6;color:var(--ink2);margin:0}

.ft{margin-top:64px;padding-top:18px;border-top:1px solid var(--hair);font-size:12.5px;line-height:1.75;color:var(--ink3)}
.toast{position:fixed;left:0;right:0;top:12px;margin:0 auto;z-index:200;display:flex;align-items:center;gap:9px;width:max-content;max-width:calc(100vw - 32px);padding:8px 16px 8px 10px;border-radius:999px;background:var(--ink);color:#fff;font-size:13px;font-weight:600;box-shadow:0 12px 28px -12px rgba(24,23,21,.45);transform:translateY(-14px) scale(.96);opacity:0;pointer-events:none;transition:transform .25s ease,opacity .2s ease}
.toast.on{transform:none;opacity:1}
.toast i{display:grid;place-items:center;width:22px;height:22px;border-radius:50%;background:#fff;color:var(--ink)}
.toast svg{width:12px;height:12px}

@media(max-width:760px){
  .top{padding:0 12px 0 8px}
  .crumbs a span,.crumbs>span{display:none}
  .crumbs a+span+b::before{content:none}
  .crumbs b{margin-left:6px}
  main{width:auto;margin:0 16px;padding:28px 0 64px}
  h1{font-size:25px}.article h2{margin-top:48px;font-size:21px}.article h3{font-size:17px}
  .mgrid,.mgrid.two,.mgrid.one{grid-template-columns:minmax(0,1fr)}
}
@media(prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}html{scroll-behavior:auto}}
"""

JS = r"""
(function(){
  'use strict';
  var doc = document, root = doc.documentElement;
  var data = JSON.parse(doc.getElementById('board-data').textContent || '{}');
  var side = doc.getElementById('side'), tree = side.querySelector('.tree'), menu = doc.getElementById('menu'), all = doc.getElementById('all'), tip = doc.getElementById('tip');
  var narrow = window.matchMedia('(max-width:1039px)'), calm = window.matchMedia('(prefers-reduced-motion:reduce)'), hovers = window.matchMedia('(hover:hover)');
  var list = function(n){ return Array.prototype.slice.call(n); };
  var chapters = list(side.querySelectorAll('.ch')), foldable = chapters.filter(function(c){ return c.querySelector('.tw'); });
  var links = list(side.querySelectorAll('a')), heads = links.map(function(a){ return doc.getElementById(a.hash.slice(1)); });
  var held = null, rested = false, timer, due = false, here = null, spot = -1, tipT, whole = false, wait;

  function line(){ return parseFloat(getComputedStyle(root).scrollPaddingTop) + 52; }
  function reading(){
    var y = line(), i = 0;
    heads.forEach(function(h, k){ if (h && h.getBoundingClientRect().top <= y) i = k; });
    return window.scrollY > 0 && window.innerHeight + window.scrollY >= root.scrollHeight - 2 ? heads.length - 1 : i;
  }
  function follow(quick){
    var a = side.querySelector('a[aria-current]'), s = tree.getBoundingClientRect(); if (!a) return;
    a = a.getBoundingClientRect();
    if (a.top < s.top + 60 || a.bottom > s.bottom - 90){
      tree.scrollTo({ top: tree.scrollTop + a.top - s.top - s.height * .4, behavior: quick || calm.matches ? 'instant' : 'smooth' });
    }
  }
  function fold(c, off){ c.classList.toggle('off', off); var tw = c.querySelector('.tw'); if (tw) tw.setAttribute('aria-expanded', !off); }
  function every(){
    if (!all) return false;
    var open = whole;
    all.classList.toggle('closed', !open);
    all.title = open ? all.dataset.close : all.dataset.open;
    all.setAttribute('aria-label', all.title);
    return open;
  }
  function focus(c){
    foldable.forEach(function(x){ fold(x, x !== c); });
    every(); spot = -1; mark(); setTimeout(follow, 420);
  }
  function mark(){
    due = false;
    if (!links.length) return;
    var i = held === null ? reading() : held, up = i;
    while (up && !links[up].classList.contains('h2')) up--;
    var c = links[i].closest('.ch');
    if (c !== here){
      here = c; clearTimeout(wait);
      if (!whole){
        if (held !== null) foldable.forEach(function(x){ fold(x, x !== c); });
        else wait = setTimeout(function(){ if (here === c && !whole) focus(c); }, 110);
      }
    }
    var cur = links[c.classList.contains('off') ? up : i];
    if (cur.getAttribute('aria-current') && spot === i) return;
    spot = i;
    links.forEach(function(a, k){
      a.classList.toggle('on', a === cur || k === up);
      if (a === cur) a.setAttribute('aria-current', 'location'); else a.removeAttribute('aria-current');
    });
    follow();
  }
  function soon(){ if (!due){ due = true; requestAnimationFrame(mark); } }
  function rest(){ clearTimeout(timer); timer = setTimeout(function(){ rested = true; }, 220); }
  function free(){ held = null; }
  function label(){
    var open = narrow.matches ? root.classList.contains('open') : !root.classList.contains('fold');
    menu.setAttribute('aria-expanded', open);
    menu.title = open ? menu.dataset.fold : menu.dataset.unfold;
    menu.setAttribute('aria-label', menu.title);
  }
  function drawer(open){ root.classList.toggle('open', open); root.classList.toggle('lock', open); label(); if (open) follow(true); }

  window.addEventListener('scroll', function(){ if (held !== null){ if (rested) free(); else rest(); } soon(); }, { passive: true });
  ['wheel', 'touchmove'].forEach(function(n){ window.addEventListener(n, function(ev){ if (!side.contains(ev.target)) free(); }, { passive: true }); });
  window.addEventListener('resize', soon); window.addEventListener('load', soon);
  side.addEventListener('click', function(ev){
    var a = ev.target.closest('a'); if (!a) return;
    if (narrow.matches) drawer(false);
    held = links.indexOf(a); rested = false; rest(); mark();
  });
  doc.getElementById('veil').addEventListener('click', function(){ drawer(false); });
  narrow.addEventListener('change', function(){ drawer(false); soon(); });

  function untip(){ clearTimeout(tipT); tip.classList.remove('up'); }
  function tell(ev){
    var a = ev.target.closest('a'), s = a && a.firstElementChild; untip();
    if (!s || narrow.matches || !hovers.matches || s.scrollWidth <= s.clientWidth) return;
    tipT = setTimeout(function(){
      var r = a.getBoundingClientRect();
      tip.textContent = s.textContent;
      tip.style.left = (r.right + 10) + 'px';
      tip.style.top = (r.top + r.height / 2) + 'px';
      tip.classList.add('up');
    }, 180);
  }
  tree.addEventListener('mouseover', tell); tree.addEventListener('focusin', tell);
  tree.addEventListener('mouseleave', untip); tree.addEventListener('focusout', untip); tree.addEventListener('scroll', untip, { passive: true });

  var toast = doc.getElementById('toast'), tt = doc.getElementById('toast-t'), toastT;
  function showToast(msg){
    tt.textContent = msg; toast.classList.add('on');
    clearTimeout(toastT); toastT = setTimeout(function(){ toast.classList.remove('on'); }, 2500);
  }
  function copyText(text, btn){
    function ok(){
      if (btn){ btn.classList.add('done'); setTimeout(function(){ btn.classList.remove('done'); }, 1800); }
      showToast(data.toast_copied || 'Copied');
    }
    if (navigator.clipboard && window.isSecureContext){
      navigator.clipboard.writeText(text).then(ok, function(){ window.prompt(data.toast_failed || 'Copy:', text); });
    } else {
      var ta = doc.createElement('textarea'), done = false;
      ta.value = text; ta.style.cssText = 'position:fixed;top:0;left:0;opacity:0'; doc.body.appendChild(ta); ta.select();
      try { done = doc.execCommand('copy'); } catch (e){}
      ta.remove();
      if (done) ok(); else window.prompt(data.toast_failed || 'Copy:', text);
    }
  }

  doc.addEventListener('click', function(ev){
    var t = ev.target.closest('button'); if (!t) return;
    if (t === menu){ if (narrow.matches) drawer(true); else { root.classList.toggle('fold'); label(); } }
    else if (t === all){ whole = !whole; if (whole) foldable.forEach(function(c){ fold(c, false); }); else focus(here); every(); mark(); }
    else if (t.classList.contains('tw')){ var c = t.closest('.ch'); fold(c, !c.classList.contains('off')); mark(); }
    else if (t.classList.contains('shut')){ drawer(false); menu.focus(); }
    else if (t.hasAttribute('data-copy')){ copyText(data.prompt || '', t); }
  });
  doc.addEventListener('keydown', function(ev){ if (ev.key === 'Escape' && root.classList.contains('open')){ drawer(false); menu.focus(); } });

  foldable.forEach(function(c){ fold(c, true); });
  if (links.length){ here = links[reading()].closest('.ch'); focus(here); }
  label();
})();
"""

MEDIA_LINE_RE = re.compile(r'^\s*!\[([^\]]*)\]\((https?://[^)\s]+)\)\s*$')
TABLE_SEP_RE = re.compile(r'^\s*\|?(\s*:?-{3,}:?\s*\|)+\s*:?-{3,}:?\s*\|?\s*$')


def icon(name):
    return '<svg aria-hidden="true"><use href="#i-%s"/></svg>' % name


def parse_frontmatter(raw):
    meta = {}
    m = re.match(r'\A---\r?\n(.*?)\r?\n---\r?\n', raw, re.S)
    if not m:
        return meta, raw
    for line in m.group(1).splitlines():
        if ':' in line:
            k, v = line.split(':', 1)
            meta[k.strip().lower()] = v.strip().strip('"\'')
    return meta, raw[m.end():]


def inline_md(text):
    s = e(str(text or ''))
    codes = []
    def hold_code(m):
        codes.append('<code>%s</code>' % m.group(1))
        return '\x00C%d\x00' % (len(codes) - 1)
    s = re.sub(r'`([^`]+)`', hold_code, s)
    s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s)
    s = re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)', r'<em>\1</em>', s)
    def repl_link(m):
        label, href = m.group(1), html.unescape(m.group(2))
        if not href.startswith(('https://', 'http://')):
            return label
        return '<a href="%s" target="_blank" rel="noopener">%s</a>' % (e(href), label)
    s = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', repl_link, s)
    for idx, code in enumerate(codes):
        s = s.replace('\x00C%d\x00' % idx, code)
    return s


def split_row(line):
    row = line.strip()
    if row.startswith('|'):
        row = row[1:]
    if row.endswith('|'):
        row = row[:-1]
    return [c.strip() for c in row.split('|')]


def render_media_group(items):
    cards = []
    for alt, url in items:
        is_video = bool(re.search(r'\.(mp4|webm|mov)(\?.*)?(#.*)?$', url, re.I))
        parts = re.split(r'[｜|]', alt, maxsplit=1)
        pin, rest = (parts[0].strip(), parts[1].strip()) if len(parts) == 2 else ('', alt.strip())
        tone = ' warn' if any(k in pin for k in ('疑投流', '投流', '警告', 'boost', 'warn')) else (' go' if pin else '')
        pin_html = '<span class="pin%s">%s</span>' % (tone, e(pin)) if pin else ''
        if is_video:
            vsrc = url if '#' in url else url + '#t=0.5'
            media_el = '<video controls preload="metadata" playsinline src="%s"></video>' % e(vsrc)
        else:
            media_el = '<img src="%s" alt="%s" loading="lazy">' % (e(url), e(rest or pin))
        title_s, note_s = (rest.split('：', 1) if '：' in rest else (rest.split(': ', 1) if ': ' in rest else (rest, '')))
        body_html = ''
        if title_s or note_s:
            body_html = '<div class="m-body">%s%s</div>' % (
                '<b>%s</b>' % inline_md(title_s.strip()) if title_s.strip() else '',
                '<p>%s</p>' % inline_md(note_s.strip()) if note_s.strip() else '',
            )
        cards.append('<article class="m-card"><div class="m-stage">%s%s</div>%s</article>' % (pin_html, media_el, body_html))
    cls = 'mgrid one' if len(cards) == 1 else ('mgrid two' if len(cards) == 2 else 'mgrid')
    return '<div class="%s">%s</div>' % (cls, ''.join(cards))


def render_markdown(md_text):
    """Convert Markdown to clean HTML and return (h1_title, html_body, chapters)."""
    lines = md_text.splitlines()
    out = []
    chapters = []  # [(h2_id, h2_text, [(h3_id, h3_text), ...])]
    h1_title = ''
    sec_i = 0
    sub_i = 0
    first_bq_seen = False
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue

        # Fenced code block
        if stripped.startswith('```'):
            code_lines = []
            i += 1
            while i < n and not lines[i].strip().startswith('```'):
                code_lines.append(lines[i])
                i += 1
            i += 1
            out.append('<pre><code>%s</code></pre>' % e('\n'.join(code_lines)))
            continue

        # Headings
        hm = re.match(r'^(#{1,4})\s+(.+?)\s*$', line)
        if hm:
            lvl, text = len(hm.group(1)), hm.group(2).strip()
            if lvl == 1 and not h1_title:
                h1_title = text
            elif lvl == 2:
                sec_i += 1
                sub_i = 0
                hid = 's-%d' % sec_i
                chapters.append((hid, text, []))
                out.append('<h2 id="%s">%s</h2>' % (hid, inline_md(text)))
            elif lvl == 3:
                sub_i += 1
                hid = 's-%d-%d' % (sec_i, sub_i)
                if chapters:
                    chapters[-1][2].append((hid, text))
                out.append('<h3 id="%s">%s</h3>' % (hid, inline_md(text)))
            else:
                out.append('<h4>%s</h4>' % inline_md(text))
            i += 1
            continue

        # Horizontal rule
        if re.fullmatch(r'[-*_]{3,}', stripped):
            out.append('<hr>')
            i += 1
            continue

        # Consecutive media lines -> responsive video/image grid
        if MEDIA_LINE_RE.match(line):
            items = []
            while i < n:
                mm = MEDIA_LINE_RE.match(lines[i])
                if not mm:
                    break
                items.append((mm.group(1), mm.group(2)))
                i += 1
            out.append(render_media_group(items))
            continue

        # Table
        if '|' in line and i + 1 < n and TABLE_SEP_RE.match(lines[i + 1]):
            headers = split_row(line)
            aligns = split_row(lines[i + 1])
            i += 2
            rows = []
            while i < n and '|' in lines[i] and lines[i].strip():
                rows.append(split_row(lines[i]))
                i += 1
            cls_map = []
            for c, a in enumerate(aligns):
                is_r = a.endswith(':') and not a.startswith(':')
                col_vals = [re.sub(r'\[([^\]]+)\]\([^)]+\)|[*`]', '', r[c]).strip() for r in rows if c < len(r)]
                is_nw = (not is_r) and col_vals and max(len(v) for v in col_vals) <= 8
                cls_map.append(' class="r"' if is_r else (' class="nw"' if is_nw else ''))
            th = ''.join('<th%s>%s</th>' % (cls_map[c] if c < len(cls_map) else '', inline_md(h)) for c, h in enumerate(headers))
            tb = ''.join(
                '<tr>%s</tr>' % ''.join(
                    '<td%s>%s</td>' % (cls_map[c] if c < len(cls_map) else '', inline_md(cell))
                    for c, cell in enumerate(r)
                )
                for r in rows
            )
            out.append('<div class="tbl-wrap"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (th, tb))
            continue

        # Blockquote (first blockquote before any ## gets green verdict styling)
        if stripped.startswith('>'):
            bq_lines = []
            while i < n and lines[i].strip().startswith('>'):
                bq_lines.append(re.sub(r'^\s*>\s?', '', lines[i]))
                i += 1
            _, inner_html, _ = render_markdown('\n'.join(bq_lines))
            is_verdict = (not first_bq_seen) and (sec_i == 0)
            first_bq_seen = True
            out.append('<blockquote%s>%s</blockquote>' % (' class="verdict"' if is_verdict else '', inner_html))
            continue

        # Unordered / Ordered list
        if re.match(r'^\s*[-*+]\s+', line):
            items = []
            while i < n and re.match(r'^\s*[-*+]\s+', lines[i]):
                items.append(re.sub(r'^\s*[-*+]\s+', '', lines[i]).strip())
                i += 1
            out.append('<ul>%s</ul>' % ''.join('<li>%s</li>' % inline_md(x) for x in items))
            continue
        if re.match(r'^\s*\d+\.\s+', line):
            items = []
            while i < n and re.match(r'^\s*\d+\.\s+', lines[i]):
                items.append(re.sub(r'^\s*\d+\.\s+', '', lines[i]).strip())
                i += 1
            out.append('<ol>%s</ol>' % ''.join('<li>%s</li>' % inline_md(x) for x in items))
            continue

        # Paragraph
        para = [stripped]
        i += 1
        while i < n:
            nxt = lines[i]
            ns = nxt.strip()
            if not ns or ns.startswith(('#', '>', '```')) or MEDIA_LINE_RE.match(nxt) or re.match(r'^\s*([-*+]|\d+\.)\s+', nxt) or re.fullmatch(r'[-*_]{3,}', ns):
                break
            if '|' in nxt and i + 1 < n and TABLE_SEP_RE.match(lines[i + 1]):
                break
            para.append(ns)
            i += 1
        out.append('<p>%s</p>' % inline_md(' '.join(para)))

    return h1_title, '\n'.join(out), chapters


def toc_chapter(href, label, kids=None, toggle_label=''):
    if kids:
        khtml = ''.join('<a class="h3" href="#%s"><span>%s</span></a>' % (kh, e(kl)) for kh, kl in kids)
        return (
            '<div class="ch"><div class="hr">'
            '<button type="button" class="tw" aria-expanded="false" aria-label="%s">%s</button>'
            '<a class="h2" href="#%s"><span>%s</span></a></div>'
            '<div class="kids"><div>%s</div></div></div>'
        ) % (e(toggle_label), icon('chev'), href, e(label), khtml)
    return '<div class="ch"><div class="hr"><a class="h2" href="#%s"><span>%s</span></a></div></div>' % (href, e(label))


def strip_tags(fragment):
    text = re.sub(r'</p>\s*<p[^>]*>', '\n', fragment)
    text = re.sub(r'<li[^>]*>', '\n- ', text)
    text = re.sub(r'<[^>]+>', '', text)
    return html.unescape(text)


def build_agent_prompt(title, direction, asof, body_html, chapters, lang, fallback):
    parts = []
    head = ('【获量拆解摘要】%s' if lang == 'zh' else '[Acquisition Brief] %s') % title
    if direction and direction != title:
        head += ' · %s' % direction
    if asof:
        head += ' (%s)' % asof
    parts.append(head)
    vm = re.search(r'<blockquote class="verdict">(.*?)</blockquote>', body_html, re.S)
    if vm:
        lines = [re.sub(r'\s+', ' ', ln).strip() for ln in strip_tags(vm.group(1)).splitlines() if ln.strip()]
        if lines:
            parts.append(('核心结论：\n' if lang == 'zh' else 'Key findings:\n') + '\n'.join(
                ln if ln.startswith('- ') else '- ' + ln for ln in lines[:8]
            ))
    if chapters:
        toc_line = ' / '.join(htxt for _, htxt, _ in chapters[:12])
        parts.append(('报告章节：' if lang == 'zh' else 'Sections: ') + toc_line)
    parts.append(fallback)
    return '\n\n'.join(parts)


def build(md_raw):
    meta, body_md = parse_frontmatter(md_raw)
    lang = 'en' if meta.get('lang') == 'en' else 'zh'
    w = WORDS[lang]
    h1_title, body_html, chapters = render_markdown(body_md)
    title = meta.get('title') or h1_title or w['board']
    direction = meta.get('direction') or title
    short_dir = re.sub(r'[（(].*?[）)]', '', direction).strip() or direction
    asof = meta.get('asof') or ''
    prompt = meta.get('copy_prompt') or build_agent_prompt(
        title, direction, asof, body_html, chapters, lang, w['prompt_all'].replace('%d', direction)
    )

    toc = [toc_chapter('overview', w['overview'])]
    for hid, htxt, kids in chapters:
        toc.append(toc_chapter(hid, htxt, kids or None, w['toggle_ch']))

    has_foldable = any('class="tw"' in c for c in toc)
    all_btn = (
        '<button type="button" class="tool all closed" id="all" data-open="%s" data-close="%s" aria-label="%s" title="%s">'
        '<span class="open">%s</span><span class="close">%s</span></button>'
        % (e(w['expand_all']), e(w['collapse_all']), e(w['expand_all']), e(w['expand_all']), icon('open'), icon('close'))
    ) if has_foldable else ''

    eyebrow = '<span class="tag">%s</span>' % e(direction)
    if asof:
        eyebrow += '<span>%s</span>' % e(w['asof'] % asof)

    payload = {'prompt': prompt, 'toast_copied': w['toast_copied'], 'toast_failed': w['toast_failed']}
    favicon = e(LOGO.replace('<svg class="logo"', '<svg xmlns="http://www.w3.org/2000/svg"').replace('#', '%23').replace('"', "'"))
    symbols = ''.join('<symbol id="i-%s" viewBox="0 0 16 16">%s</symbol>' % kv for kv in ICONS.items())

    return (
        '<!doctype html>\n<html lang="%s"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
        '<title>%s · Stringers %s</title>'
        '<meta name="robots" content="noindex,nofollow"><meta name="color-scheme" content="light">'
        '<meta name="theme-color" content="#fbfaf7"><link rel="icon" href="data:image/svg+xml,%s">'
        '<style>%s</style></head><body>'
        '<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>%s</defs></svg>'
        '<header class="top">'
        '<button type="button" class="tool" id="menu" aria-controls="side" aria-expanded="true" data-fold="%s" data-unfold="%s">%s</button>'
        '<div class="crumbs"><a href="%s" target="_blank" rel="noopener">%s<span>Stringers</span></a>'
        '<span>%s</span><b>%s</b></div>'
        '<button type="button" class="btn" data-copy><span class="a">%s%s</span><span class="b">%s%s</span></button>'
        '</header>'
        '<div class="veil" id="veil" aria-hidden="true"></div>'
        '<aside class="side" id="side" aria-label="%s">'
        '<div class="side-h"><span>%s</span>%s<button type="button" class="tool shut" aria-label="%s">%s</button></div>'
        '<nav class="tree">%s</nav></aside>'
        '<div class="tip" id="tip" role="tooltip" aria-hidden="true"></div>'
        '<main><header id="overview"><div class="eyebrow">%s</div><h1>%s</h1></header>'
        '<article class="article">%s</article>'
        '<footer class="ft"><p>%s</p></footer></main>'
        '<div class="toast" id="toast" role="status" aria-live="polite"><i>%s</i><span id="toast-t"></span></div>'
        '<script type="application/json" id="board-data">%s</script><script>%s</script></body></html>\n'
        % (
            w['lang'], e(title), e(w['board']), favicon, CSS, symbols,
            e(w['fold_toc']), e(w['unfold_toc']), icon('menu'),
            w['home'], LOGO, e(w['board']), e(short_dir),
            icon('copy'), e(w['copy_all']), icon('check'), e(w['copied']),
            e(w['toc']), e(w['toc']), all_btn, e(w['close']), icon('x'), ''.join(toc),
            eyebrow, e(title), body_html, e(w['foot']), icon('check'),
            json.dumps(payload, ensure_ascii=False).replace('<', '\\u003c'), JS,
        )
    )


def die(msg):
    sys.stderr.write('error: %s\n' % msg)
    sys.exit(2)


def main():
    folder, may_open = base.arguments(sys.argv[1:], 'usage: growth-map-report.py DIR [--no-open]', die)
    src = os.path.join(folder, 'report.md')
    if not os.path.isfile(src):
        die('missing %s' % src)
    with open(src, encoding='utf-8') as f:
        raw = f.read()
    if not raw.strip():
        die('report.md is empty')
    target = os.path.join(folder, 'report.html')
    with open(target, 'w', encoding='utf-8') as f:
        f.write(build(raw))
    print('report.md -> report.html (%d bytes)' % os.path.getsize(target))
    base.hand_over(target, may_open)


if __name__ == '__main__':
    main()
