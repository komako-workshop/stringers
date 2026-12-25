/* Stringers 商店截图看板
   数据从 <meta name="board-src"> 指的 JSON 读,路径里的 {bid} 换成地址栏 # 后面的看板号。
   JSON 里的图片路径相对那份 JSON 解析,所以整个看板目录可以原样搬。 */
(function () {
  'use strict';
  var doc = document, $ = function (id) { return doc.getElementById(id); };
  var BID = (location.hash.match(/^#([\w-]{4,64})$/) || [])[1] || '', HASH = BID ? '#' + BID : '';
  var SRC = doc.querySelector('meta[name="board-src"]').content;
  addEventListener('hashchange', function () { location.reload(); });

  function fail(gone) {
    $('main').classList.remove('loading'); $('main').classList.add('failed');
    $('sets').innerHTML = '<div class="empty"><h2>' + (gone ? '这个看板打不开了' : '没加载出来') + '</h2><p>' + (gone ? '链接可能已经过期，或者没复制完整。请发链接的人重新发一个。' : '可能是网络不稳，再试一次。') + '</p>' + (gone ? '<a class="btn line" href="https://stringers.io/aso/">去 Stringers 看看</a>' : '<button type="button" class="btn pri" id="retry">再试一次</button>') + '</div>';
    if (!gone) $('retry').onclick = function () { location.reload(); };
  }
  if (window.__BOARD_DATA__) { start(window.__BOARD_DATA__, location.href); return; }
  if (SRC.indexOf('{bid}') >= 0 && !BID) { fail(true); return; }
  fetch(SRC.replace('{bid}', BID), { cache: 'no-cache' }).then(function (r) {
    if (r.status === 404 || r.status === 410) { fail(true); return; }
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return r.json().then(function (d) { start(d, r.url); });
  }).catch(function (e) { if (!$('sets').querySelector('.set')) fail(false); setTimeout(function () { throw e; }); });

function start(DATA, base) {
  var APP = DATA.app, OPTS = DATA.sets, NOW = DATA.current || null, DONE = DATA.done || [], ROOT = DATA.root || 'app-store-listing';
  function abs(u) { try { var x = new URL(u, base); return /^(https?|file):$/.test(x.protocol) ? x.href : ''; } catch (e) { return ''; } }
  if (NOW) NOW.n = 0;
  OPTS.forEach(function (o, i) { o.n = i + 1; });
  OPTS.concat(NOW ? [NOW] : []).forEach(function (o) { o.slides.forEach(function (x) { x.t = abs(x.t); x.l = abs(x.l); }); });
  var ICON = abs(APP.icon), STORE = APP.store || (DATA.copy && DATA.copy[0]) || { name: APP.name };
  var MAX = OPTS.concat(NOW ? [NOW] : []).reduce(function (m, o) { return Math.max(m, o.slides.length); }, 0);
  var TAGS = ['字再大点', '换张截屏', '微调文案'];
  var KEY = 'stringers.board.' + (BID || DATA.key);

  var S = { sel: ((DATA.picked || {}).sets || []).slice(0, 1), notes: {} };
  try {
    var saved = JSON.parse(localStorage.getItem(KEY) || 'null');
    if (saved && Array.isArray(saved.sel)) {
      S.sel = saved.sel.filter(function (n) { return n >= 1 && n <= OPTS.length; }).slice(0, 1);
      S.notes = saved.notes || {};
    }
  } catch (e) {}
  var preOpen = false;
  var L = { open: false, n: 1, i: 1, from: null };
  var P = { open: false, n: 1, from: null };

  function save() { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) {} }
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function ic(n) { return '<svg aria-hidden="true"><use href="#i-' + n + '"/></svg>'; }
  function opt(n) { return n ? OPTS[n - 1] : NOW; }
  function slidesIn(n) { return opt(n).slides.length; }
  function src(n, i, big) { return opt(n).slides[i - 1][big ? 'l' : 't']; }
  function img(n, i, big, eager) { return '<img src="' + esc(src(n, i, big)) + '" width="' + (big ? 900 : 480) + '" height="' + (big ? 1951 : 1040) + '" alt="' + esc((n ? '方案 ' + n + ' ' : '') + opt(n).name + '，第 ' + i + ' 张') + '" draggable="false"' + (eager ? '' : ' loading="lazy"') + '>'; }
  function full(o) { return (o.tag ? o.tag + ' · ' : '') + o.name; }
  function tag(n) { return n ? '#' + n : '线上'; }
  function notesOf(n, i) { return S.notes[n + '-' + i] || []; }
  function noteCount(n) { var c = 0; for (var i = 1; i <= slidesIn(n); i++) c += notesOf(n, i).length; return c; }
  function sets() { return OPTS.concat(NOW && P.open ? [NOW] : []); }

  var toastTm;
  function toast(t) { $('toastTx').textContent = t; $('toast').classList.add('on'); clearTimeout(toastTm); toastTm = setTimeout(function () { $('toast').classList.remove('on'); }, 2400); }
  function copy(text) {
    function old() {
      return new Promise(function (ok, no) {
        var ta = doc.createElement('textarea'); ta.value = text; ta.style.cssText = 'position:fixed;opacity:0;top:0'; doc.body.appendChild(ta); ta.select();
        var r = false; try { r = doc.execCommand('copy'); } catch (e) {} ta.remove(); r ? ok() : no();
      });
    }
    return navigator.clipboard && window.isSecureContext ? navigator.clipboard.writeText(text).catch(old) : old();
  }

  /* ---------- 按钮 ---------- */
  function pickBtn(n) {
    var on = S.sel[0] === n;
    return '<button type="button" class="btn ' + (on ? 'sel' : 'pri') + '" data-pick="' + n + '" aria-pressed="' + on + '">' + (on ? ic('check') + '已选' : '选这套') + '</button>';
  }
  function acts(n) { return n ? pickBtn(n) : ''; }
  function why(o) { return o.why ? '<p class="why"><b>推荐理由</b>' + esc(o.why) + '</p>' : ''; }
  function shot(n, i, cap, eager) {
    return '<button type="button" class="shot" data-shot="' + n + '-' + i + '" aria-label="放大' + (n ? '方案 ' + n : '线上版') + '第 ' + i + ' 张"><span class="im">' + img(n, i, false, eager) + '</span>' + (cap ? '<span class="cap" data-cap="' + n + '-' + i + '"></span>' : '') + '</button>';
  }

  /* ---------- 主视图(只建一次,之后只更新状态,图片不重载) ---------- */
  function build() {
    $('sets').innerHTML = OPTS.map(function (o) {
      var h = ''; for (var i = 1; i <= slidesIn(o.n); i++) h += shot(o.n, i, true, o.n === 1);
      return '<article class="set" data-set="' + o.n + '"><div class="set-h"><span class="no">#' + o.n + '</span><div class="set-t"><h2>' + esc(full(o)) + (DONE.indexOf(o.n) >= 0 ? '<span class="fin">已定稿</span>' : '') + '</h2><p>' + esc(o.desc) + '</p>' + why(o) + '</div><div class="acts"><button type="button" class="btn line pvb" data-pv="' + o.n + '" aria-haspopup="dialog" aria-label="商店页预览，方案 ' + o.n + '">' + ic('phone') + '商店页预览</button><span class="acts-s" data-acts="' + o.n + '"></span></div></div><div class="shots" style="--k:' + slidesIn(o.n) + '">' + h + '</div></article>';
    }).join('');
  }
  function sync() {
    doc.querySelectorAll('[data-set]').forEach(function (c) { c.classList.toggle('on', S.sel.indexOf(+c.dataset.set) >= 0); });
    doc.querySelectorAll('[data-acts]').forEach(function (a) { a.innerHTML = acts(+a.dataset.acts); });
    doc.querySelectorAll('[data-cap]').forEach(function (c) {
      var p = c.dataset.cap.split('-'), ns = notesOf(p[0], p[1]);
      c.innerHTML = '0' + p[1] + (ns.length ? '<em>' + esc(ns.join('、')) + '</em>' : '');
    });
    bar(); if (P.open) pvSync(); if (L.open) lbSync();
  }

  /* ---------- App Store 商店页预览:文字是线上真实资料,没有的不显示 ---------- */
  /* 列表图宽 480,2 倍屏够用;3 倍屏先出列表图,再换大图 */
  var gal = null, pvRun = 0, warm = {}, SHARP = devicePixelRatio > 2.2;
  function load(u) {
    if (!warm[u]) warm[u] = { ok: false, p: new Promise(function (ok) {
      var m = new Image();
      m.onload = function () { var f = function () { warm[u].ok = true; ok(true); }; m.decode ? m.decode().then(f, f) : f(); };
      m.onerror = function () { delete warm[u]; ok(false); }; m.src = u;
    }) };
    return warm[u].p;
  }
  function facts() {
    var li = [];
    if (APP.age) li.push('<span>年龄分级</span><b>' + esc(APP.age) + '</b><em>岁</em>');
    if (APP.category) li.push('<span>类别</span>' + ic(/商务|business/i.test(APP.category) ? 'case' : 'apps') + '<em>' + esc(APP.category) + '</em>');
    if (APP.developer) li.push('<span>开发者</span>' + ic('dev') + '<em>' + esc(APP.developer_short || APP.developer) + '</em>');
    if (APP.language) li.push('<span>语言</span><b>' + esc(APP.language_code || '1') + '</b><em>' + esc(APP.language) + '</em>');
    return li.length ? '<ul class="ph-inf"><li>' + li.join('</li><li>') + '</li></ul>' : '';
  }
  function pvText() {
    if (!gal) return;
    $('phName').textContent = STORE.name || APP.name; $('phSub').textContent = STORE.subtitle || '';
    $('phText').textContent = [STORE.promotional_text, STORE.description].filter(Boolean).join('\n\n');
  }
  function pvBuild() {
    var g = ''; for (var i = 1; i <= MAX; i++) g += '<button type="button" class="ps" data-ps="' + i + '"><img alt="" width="480" height="1040" draggable="false"></button>';
    $('ph').innerHTML =
      '<div class="ph-st" aria-hidden="true"><b>9:41</b><i class="isl"></i><span><svg class="s1" viewBox="0 0 19 12"><rect x="0" y="7.500" width="3.200" height="4.500" rx="1"/><rect x="5" y="5" width="3.200" height="7" rx="1"/><rect x="10" y="2.500" width="3.200" height="9.500" rx="1"/><rect x="15" y="0" width="3.200" height="12" rx="1"/></svg><svg class="s2" viewBox="0 0 17 12"><path d="M8.500 2.400c2.400 0 4.600.9 6.300 2.500.1.100.3.100.4 0l1.200-1.200a.3.300 0 0 0 0-.5 11.400 11.400 0 0 0-15.800 0 .3.300 0 0 0 0 .5l1.200 1.200c.1.100.3.100.4 0A9.100 9.100 0 0 1 8.500 2.400Zm0 4c1.300 0 2.600.5 3.500 1.400.1.100.3.100.5 0l1.200-1.300a.3.300 0 0 0 0-.4 7.500 7.500 0 0 0-10.400 0 .3.300 0 0 0 0 .4l1.200 1.300c.2.100.4.100.5 0A5.200 5.200 0 0 1 8.500 6.400Zm2.400 2.800a.3.300 0 0 1 0 .5l-2.100 2.100a.4.400 0 0 1-.6 0L6.100 9.700a.3.300 0 0 1 0-.5 3.700 3.700 0 0 1 4.800 0Z"/></svg><svg class="s3" viewBox="0 0 27 13"><rect x=".5" y=".5" width="23" height="12" rx="3.800" fill="none" stroke="#000" stroke-opacity=".35"/><rect x="2" y="2" width="20" height="9" rx="2.500"/><path d="M25 4.500v4c.8-.3 1.400-1.100 1.400-2s-.6-1.700-1.400-2Z" fill-opacity=".4"/></svg></span></div>' +
      '<div class="ph-nav" aria-hidden="true"><span class="bk"><svg viewBox="0 0 12 20"><path stroke-width="2.600" d="M10 2 2 10l8 8"/></svg>搜索</span><img src="' + esc(ICON) + '" width="30" height="30" alt=""><span class="get">获取</span></div>' +
      '<div class="ph-sc" id="phSc" tabindex="-1">' +
        '<div class="ph-app"><img src="' + esc(ICON) + '" width="112" height="112" alt=""><div><h3 id="phName"></h3><p id="phSub"></p><div class="ph-g"><span class="get">获取</span>' + ic('share') + '</div></div></div>' +
        facts() +
        '<h4>预览</h4><div class="ph-gal"><div class="ph-row" id="phRow">' + g + '</div><button type="button" class="ga p" data-ga="-1" aria-label="往前看截图">' + ic('prev') + '</button><button type="button" class="ga n" data-ga="1" aria-label="往后看截图">' + ic('next') + '</button></div>' +
        '<div class="ph-dv">' + ic('phone') + 'iPhone</div>' +
        '<div class="ph-ab" id="phAb"><p id="phText"></p><button type="button" data-more>更多</button></div>' +
        (APP.developer ? '<div class="ph-by"><div><b>' + esc(APP.developer) + '</b><span>开发者</span></div>' + ic('next') + '</div>' : '') +
      '</div><i class="ph-home" aria-hidden="true"></i>';
    gal = $('phRow'); galInit(); pvText();
    $('phSc').addEventListener('scroll', function () { $('ph').classList.toggle('sc', this.scrollTop > 6); $('ph').classList.toggle('up', this.scrollTop > 104); }, { passive: true });
  }
  function pvOpen(n, from) {
    if (!gal) pvBuild();
    P.open = true; P.n = n; P.from = from;
    var root = doc.documentElement, sb = innerWidth - root.clientWidth;
    root.classList.add('lock', 'pv-on'); root.style.paddingRight = sb ? sb + 'px' : '';
    $('main').inert = $('bar').inert = true; $('pv').hidden = false;
    $('phSc').scrollTop = 0; gal.scrollLeft = 0; $('ph').classList.remove('sc', 'up'); $('phAb').classList.remove('all');
    gal.querySelectorAll('img').forEach(function (m) { m.removeAttribute('src'); });
    pvSync(); gaSync(); $('pvClose').focus({ preventScroll: true });
    /* 先把其余方案的列表图取回来,切换时不用等 */
    setTimeout(function () { if (P.open) OPTS.concat(NOW ? [NOW] : []).forEach(function (o) { o.slides.forEach(function (x) { load(x.t); }); }); }, 350);
  }
  function pvClose() {
    var root = doc.documentElement;
    P.open = false; pvRun++; $('pv').hidden = true; root.classList.remove('lock', 'pv-on'); root.style.paddingRight = '';
    $('main').inert = $('bar').inert = false;
    if (P.from && P.from.isConnected) P.from.focus({ preventScroll: true });
  }
  function pvSync() {
    var tabs = $('pvTabs'), n = P.n, run;
    if (!tabs.firstChild) tabs.innerHTML = OPTS.concat(NOW ? [NOW] : []).map(function (o) { return '<button type="button" data-pvn="' + o.n + '" title="' + esc(o.name) + '"' + (o.n ? ' aria-label="方案 ' + o.n + ' ' + esc(o.name) + '"' : '') + '>' + (o.n ? '#' + o.n : esc(o.name)) + '</button>'; }).join('');
    tabs.querySelectorAll('button').forEach(function (b) { var k = +b.dataset.pvn; b.setAttribute('aria-pressed', k === n); b.classList.toggle('has', k > 0 && S.sel.indexOf(k) >= 0); });
    $('pvName').innerHTML = (n ? '<b>#' + n + '</b>' : '') + esc(opt(n).name);
    $('pvName').classList.toggle('now', !n);
    $('pvPick').innerHTML = !n ? '<span class="pv-now">正在使用</span>' : pickBtn(n, true);
    if (gal.dataset.n === String(n) && gal.querySelector('img').hasAttribute('src')) return;
    gal.dataset.n = n; run = ++pvRun;
    gal.querySelectorAll('.ps').forEach(function (b, k) {
      var i = k + 1, m = b.firstChild; b.hidden = i > slidesIn(n); if (b.hidden) return;
      var t = src(n, i), l = src(n, i, true);
      function live() { return run === pvRun; }
      function put(u) { if (live()) { m.src = u; m.classList.remove('wait'); } }
      b.setAttribute('aria-label', '放大' + (n ? '方案 ' + n : '线上版') + '第 ' + i + ' 张');
      m.alt = (n ? '方案 ' + n + ' ' : '') + opt(n).name + '，第 ' + i + ' 张';
      if (SHARP && warm[l] && warm[l].ok) { put(l); return; }
      if (!m.hasAttribute('src') || (warm[t] && warm[t].ok)) { put(t); load(t); }
      else { setTimeout(function () { if (live() && !(warm[t] && warm[t].ok)) m.classList.add('wait'); }, 90); load(t).then(function () { put(t); }); }
      if (SHARP) load(t).then(function () { if (live()) load(l).then(function (ok) { if (ok) put(l); }); });
    });
  }
  /* 截图横滑:触屏和触控板走原生滚动,鼠标可以拖,也可以点箭头 */
  var gx = null, gDrag = false;
  function gaStep() { return gal.children[0].offsetWidth + 10; }
  function gaMax() { return gal.scrollWidth - gal.clientWidth; }
  function gaSync() { var b = $('ph').querySelectorAll('.ga'); b[0].disabled = gal.scrollLeft < 8; b[1].disabled = gal.scrollLeft > gaMax() - 8; }
  function gaTo(k, now) { gal.scrollTo({ left: Math.min(gaMax(), Math.max(0, k * gaStep())), behavior: now ? 'instant' : 'smooth' }); }
  function gaGo(d) { gaTo((d > 0 ? Math.floor : Math.ceil)(gal.scrollLeft / gaStep() + d * .05) + d); }
  function galInit() {
    gal.addEventListener('scroll', gaSync, { passive: true });
    gal.addEventListener('pointerdown', function (e) { gDrag = false; if (e.pointerType === 'mouse' && e.button === 0) gx = { x: e.clientX, l: gal.scrollLeft }; });
    addEventListener('pointermove', function (e) {
      if (!gx) return; var dx = e.clientX - gx.x; if (!gDrag && Math.abs(dx) < 6) return;
      gDrag = true; gal.classList.add('drag'); gal.scrollLeft = gx.l - dx;
    });
    function end(e) {
      if (!gx) return; var dx = e.clientX - gx.x, l = gx.l; gx = null; if (!gDrag) return;
      var s = gaStep(), k = Math.round(gal.scrollLeft / s); if (Math.abs(dx) > 40 && k === Math.round(l / s)) k += dx < 0 ? 1 : -1;
      gaTo(k); setTimeout(function () { gal.classList.remove('drag'); }, 420);
    }
    addEventListener('pointerup', end); addEventListener('pointercancel', end);
  }

  /* ---------- 给 Agent 的指令 ---------- */
  function prompt() {
    var a = opt(S.sel[0]), out = [], k = 1, ns = [];
    out.push('用 Stringers Skill 继续做「' + APP.name + '」的 App Store 商店截图。' + OPTS.length + ' 套里我选了方案 ' + a.n + '「' + a.name + '」。', '');
    out.push('选定目录：' + a.dir);
    for (var i = 1; i <= slidesIn(a.n); i++) if (notesOf(a.n, i).length) ns.push('- ' + a.dir + '/' + a.slides[i - 1].file + '（第 ' + i + ' 张）：' + notesOf(a.n, i).join('；'));
    if (ns.length) out.push('', '单张修改意见：', ns.join('\n'));
    out.push('', '请这样做：');
    out.push(k++ + '. ' + (ns.length ? '只改上面点到的图，其他图保持原样。' : '这 ' + slidesIn(a.n) + ' 张直接定稿，画面不用再改。'));
    out.push(k++ + '. 导出 1290×2796 的 PNG，24 位 RGB，不带透明通道，放进 ' + ROOT + '/final/1290x2796/。');
    out.push(k++ + '. 逐张打开成品检查有没有裁字、重叠和糊图，再告诉我文件在哪。');
    out.push('', '这次只定截图，标题、副标题和关键词不要动。其他方案的目录先留着，不要删。');
    return out.join('\n');
  }

  /* ---------- 底部条 ---------- */
  function bar() {
    var el = $('bar'), total = 0; OPTS.forEach(function (o) { total += noteCount(o.n); });
    if (!S.sel.length) {
      preOpen = false; el.className = 'bar idle';
      el.innerHTML = '<div class="b-idle"><span>' + (total ? '<b>已记 ' + total + ' 条修改意见</b>，选一套就能一起发给 Agent' : '选一套，生成给 Agent 的指令') + '</span></div>';
      return;
    }
    var n = S.sel[0], c = noteCount(n);
    var pre = el.querySelector('pre'), st = pre ? pre.scrollTop : 0;
    el.className = 'bar';
    el.innerHTML = (preOpen ? '<div class="b-pre" id="barPre"><pre tabindex="0">' + esc(prompt()) + '</pre></div>' : '') +
      '<div class="b-main"><div class="b-sel"><span class="b-lb">已选</span><span class="chip">#' + n + ' ' + esc(opt(n).name) + '<button type="button" data-drop="' + n + '" aria-label="取消方案 ' + n + '">' + ic('x') + '</button></span>' + (c ? '<span class="b-nt">含 ' + c + ' 条单张修改意见</span>' : '') + '</div>' +
      '<div class="b-go"><button type="button" class="eye" data-eye aria-expanded="' + preOpen + '" aria-label="' + (preOpen ? '收起指令原文' : '看指令原文') + '" title="' + (preOpen ? '收起指令原文' : '看指令原文') + '">' + ic('eye') + '</button><button type="button" class="btn pri" data-copy>' + ic('copy') + '复制指令给 Claude Code / Cursor</button></div></div>';
    if (preOpen && st) el.querySelector('pre').scrollTop = st;
  }

  /* ---------- 灯箱 ---------- */
  var stage = $('lbStage'), builtKey = '';
  function lbOpen(n, i, from) {
    L.open = true; L.n = n; L.i = L.i0 = i; L.from = from || doc.activeElement; builtKey = '';
    $('lb').hidden = false; doc.documentElement.classList.add('lock'); $('main').inert = $('bar').inert = $('pv').inert = true; $('bar').style.visibility = 'hidden';
    lbSync(); $('lbClose').focus({ preventScroll: true });
  }
  function lbClose() {
    L.open = false; $('lb').hidden = true; $('pv').inert = false; $('bar').style.visibility = '';
    if (P.open) { P.n = L.n; pvSync(); if (L.i !== L.i0) gaTo(L.i - 1, true); }
    else { doc.documentElement.classList.remove('lock'); $('main').inert = $('bar').inert = false; }
    if (L.from && L.from.isConnected) L.from.focus({ preventScroll: true });
  }
  function lbPlace(dx) {
    var t = stage.querySelector('.lb-track'), it = t && t.querySelector('.lb-it'); if (!it) return;
    var w = it.offsetWidth, g = parseFloat(getComputedStyle(t).columnGap) || 0;
    stage.style.setProperty('--hw', w / 2 + 'px');
    t.style.transform = 'translateX(' + (-(w / 2) - (L.i - 1) * (w + g) + (dx || 0)) + 'px)';
  }
  function lbSync() {
    var o = opt(L.n), i;
    if (L.i > slidesIn(L.n)) L.i = slidesIn(L.n);
    $('lbOpts').innerHTML = sets().map(function (x) { return '<button type="button" data-lbopt="' + x.n + '" aria-pressed="' + (x.n === L.n) + '" aria-label="' + (x.n ? '方案 ' + x.n + ' ' : '') + esc(x.name) + '"><b>' + tag(x.n) + '</b>' + (x.n ? '<span>' + esc(x.name) + '</span>' : '') + '</button>'; }).join('');
    $('lbPick').innerHTML = L.n ? pickBtn(L.n, true) : '';
    var key = 'one' + L.n, fresh = key !== builtKey; builtKey = key;
    if (fresh) {
      var h = ''; for (i = 1; i <= slidesIn(L.n); i++) h += '<div class="lb-it" data-lbi="' + i + '" style="background-image:url(' + esc('"' + src(L.n, i) + '"') + ')">' + img(L.n, i, true, true) + '</div>';
      stage.innerHTML = '<button type="button" class="nav p" data-step="-1" aria-label="上一张">' + ic('prev') + '</button><div class="lb-track drag">' + h + '</div><button type="button" class="nav n" data-step="1" aria-label="下一张">' + ic('next') + '</button>';
    }
    stage.querySelectorAll('.lb-it').forEach(function (d) { d.classList.toggle('cur', +d.dataset.lbi === L.i); });
    stage.querySelector('.p').disabled = L.i === 1; stage.querySelector('.n').disabled = L.i === slidesIn(L.n);
    lbPlace(); if (fresh) { stage.offsetWidth; stage.querySelector('.lb-track').classList.remove('drag'); }
    foot(o);
  }
  function foot(o) {
    var f = $('lbFoot'), cnt = '<div class="lb-cnt">0' + L.i + ' / 0' + slidesIn(L.n);
    if (!L.n) { f.innerHTML = cnt + '</div>'; return; }
    var k = L.n + '-' + L.i, old = $('noteIn'), keep = old && old.dataset.k === k ? old.value : '', foc = old && doc.activeElement === old, ns = notesOf(L.n, L.i);
    cnt += (ns.length ? '<em>' + (S.sel.indexOf(L.n) >= 0 ? '会写进给 Agent 的指令' : '选这套后，会写进给 Agent 的指令') + '</em>' : '') + '</div>';
    f.innerHTML = cnt + (ns.length ? '<div class="nts">' + ns.map(function (t, j) { return '<span class="chip">' + esc(t) + '<button type="button" data-nd="' + j + '" aria-label="删掉这条意见">' + ic('x') + '</button></span>'; }).join('') + '</div>' : '') +
      '<form class="nf" id="noteForm"><input id="noteIn" data-k="' + k + '" maxlength="120" autocomplete="off" enterkeyhint="done" placeholder="给这张记一条修改意见" aria-label="给这张记一条修改意见"><div class="qt">' + TAGS.map(function (t) { return '<button type="button" data-qt="' + t + '">' + t + '</button>'; }).join('') + '</div><button class="btn pri">记下</button></form>';
    $('noteIn').value = keep; if (foc) $('noteIn').focus({ preventScroll: true });
    lbPlace();
  }
  function addNote(t) {
    t = t.trim(); if (!t) { $('noteIn').focus(); return; }
    var k = L.n + '-' + L.i, a = notesOf(L.n, L.i).slice();
    if (a.indexOf(t) >= 0) { toast('这条已经记过了'); return; }
    a.push(t); S.notes[k] = a; save(); sync();
  }
  function step(d) { var i = Math.min(slidesIn(L.n), Math.max(1, L.i + d)); if (i !== L.i) { L.i = i; lbSync(); } }

  /* ---------- 弹层 ---------- */
  function pop(on) {
    $('sharePop').classList.toggle('on', !!on);
    $('shareBtn').setAttribute('aria-expanded', !!on);
  }

  doc.addEventListener('click', function (e) {
    var t = e.target.closest('button,a,[data-lbi]'), d = t ? t.dataset : {}, n;
    if (!e.target.closest('.pop-w')) pop(false);
    if (preOpen && !e.target.closest('.bar')) { preOpen = false; bar(); }
    if (e.target.id === 'pv' && P.open) { pvClose(); return; }
    if (!t) return;
    if (d.pick) { n = +d.pick; S.sel = S.sel[0] === n ? [] : [n]; save(); sync(); }
    else if (d.drop) { S.sel = []; save(); sync(); }
    else if (d.shot) { var p = d.shot.split('-'); lbOpen(+p[0], +p[1], t); }
    else if (d.pv) pvOpen(+d.pv, t);
    else if (d.pvn) { P.n = +d.pvn; pvSync(); }
    else if (d.ps) { if (!gDrag) lbOpen(P.n, +d.ps, t); }
    else if (d.ga) gaGo(+d.ga);
    else if ('more' in d) $('phAb').classList.add('all');
    else if (t.id === 'pvClose') pvClose();
    else if ('eye' in d) { preOpen = !preOpen; bar(); $('bar').querySelector('[data-eye]').focus({ preventScroll: true }); }
    else if ('copy' in d) copy(prompt()).then(function () { toast('指令已复制，粘贴给你的 Agent 就行'); }, function () { preOpen = true; bar(); toast('没能自动复制，请手动选中上面的指令'); });
    else if (t.id === 'shareBtn') {
      var u = location.origin + location.pathname + HASH; $('shareUrl').textContent = u; pop(true);
      copy(u).then(function () { $('shareHead').textContent = '链接已复制'; toast('分享链接已复制'); }, function () { $('shareHead').textContent = '没能自动复制，请手动选中'; });
    }
    else if ('closePop' in d) pop(false);
    else if (t.id === 'lbClose') lbClose();
    else if (d.lbopt) { L.n = +d.lbopt; lbSync(); }
    else if (d.lbi) { if (+d.lbi !== L.i && !dragged) { L.i = +d.lbi; lbSync(); } }
    else if (d.step) step(+d.step);
    else if (d.qt) addNote(d.qt);
    else if (d.nd) { var k = L.n + '-' + L.i, a = notesOf(L.n, L.i).slice(); a.splice(+d.nd, 1); if (a.length) S.notes[k] = a; else delete S.notes[k]; save(); sync(); }
  });
  doc.addEventListener('submit', function (e) { if (e.target.id === 'noteForm') { e.preventDefault(); var v = $('noteIn').value; $('noteIn').value = ''; addNote(v); } });
  doc.addEventListener('keydown', function (e) {
    if (e.isComposing) return;
    var typing = e.target.id === 'noteIn';
    if (L.open) {
      if (e.key === 'Escape') { e.preventDefault(); lbClose(); }
      else if (typing) return;
      else if (e.key === 'ArrowLeft') { e.preventDefault(); step(-1); }
      else if (e.key === 'ArrowRight') { e.preventDefault(); step(1); }
      else if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { e.preventDefault(); var s = sets(), k = s.indexOf(opt(L.n)); L.n = s[(k + (e.key === 'ArrowDown' ? 1 : s.length - 1)) % s.length].n; lbSync(); }
    } else if (P.open) {
      if (e.key === 'Escape') { e.preventDefault(); pvClose(); }
      else if (e.key === 'ArrowLeft') { e.preventDefault(); gaGo(-1); }
      else if (e.key === 'ArrowRight') { e.preventDefault(); gaGo(1); }
    } else if (e.key === 'Escape') { pop(false); if (preOpen) { preOpen = false; bar(); } }
  });

  /* 左右滑动换张 */
  var sx = null, dragged = false;
  stage.addEventListener('pointerdown', function (e) { dragged = false; if (!e.target.closest('.nav')) sx = e.clientX; });
  stage.addEventListener('pointermove', function (e) {
    if (sx === null) return; var dx = e.clientX - sx, t = stage.querySelector('.lb-track');
    if (!dragged && Math.abs(dx) < 6) return;
    dragged = true; t.classList.add('drag'); lbPlace((L.i === 1 && dx > 0) || (L.i === slidesIn(L.n) && dx < 0) ? dx / 3 : dx);
  });
  function up(e) {
    if (sx === null) return; var dx = e.clientX - sx, t = stage.querySelector('.lb-track'); sx = null; if (!dragged || !t) return;
    t.classList.remove('drag'); if (e.type === 'pointerup' && Math.abs(dx) > 44) step(dx < 0 ? 1 : -1); lbPlace();
  }
  addEventListener('pointerup', up); addEventListener('pointercancel', up);
  addEventListener('resize', function () { if (L.open) lbPlace(); });

  /* ---------- 页头、页脚 ---------- */
  function head() {
    var local = location.protocol === 'file:';
    var n = OPTS.length, total = OPTS.reduce(function (c, o) { return c + o.slides.length; }, 0), meta = [], life = '';
    if (!local) {
      if (DATA.expires_at) { var t = new Date(DATA.expires_at); life = (t.getMonth() + 1) + ' 月 ' + t.getDate() + ' 日前有效'; }
      else if (DATA.ttl_days) life = DATA.ttl_days + ' 天有效';
    }
    meta.push(total + ' 张' + (DATA.spec ? ' ' + DATA.spec : ''));
    if (local) meta.push('本地离线看板'); else { if (life) meta.push(life); meta.push('仅持链接可见'); }
    if ($('shareW')) $('shareW').hidden = local;
    $('ico').src = ICON; $('ico').alt = APP.name + ' App 图标';
    $('h1').innerHTML = '<span>' + esc(APP.name) + '</span><i> · </i><span>' + n + ' 套商店截图方案</span>';
    $('meta').innerHTML = meta.map(function (x) { return '<span>' + esc(x) + '</span>'; }).join('');
    doc.title = APP.name + ' · ' + n + ' 套商店截图方案 · Stringers';
    $('shareTip').textContent = '拿到链接的人打开就能看图和商店页预览，不用登录。';
    $('note').textContent = '商店页预览按 App Store 的样式还原，不是苹果的页面截图。' + (DATA.beta ? 'Beta 页，选择和意见只存在这台浏览器里，链接不会过期。' : '');
    $('main').classList.remove('loading');
  }

  save(); head(); build(); sync();
}
})();
