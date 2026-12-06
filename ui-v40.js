/* ============================================================================
   미르스타푸드 ERP v4.0.2 · 아이튠즈 껍데기 동작 (2026-12-05)
   ----------------------------------------------------------------------------
   itunes.css 가 모양을 맡고, 이 파일은 값과 상태만 채운다.
     · 상단 LCD 전광판 — 원료육 kg · 로트 · 임박
     · 왼쪽 사이드바 — 지금 화면 표시 · 스마트 목록(소비기한 임박/냉장/오늘 입출고) · 건수
     · 서브 컨트롤 바의 분류 세그먼트 — 화면 안 분류 탭을 그대로 비춘다(누르면 그 탭을 누른다)
     · 하단 상태바 — 화면마다 다른 한 줄 요약
   화면이 다시 그려질 때마다(#page 교체 · data-view 변경) 다시 칠한다.
   ========================================================================== */
(function () {
  'use strict';
  var A = window.App;
  if (!A) return;
  var S = A.S;
  var nf = A.nf;

  function $(id) { return document.getElementById(id); }
  function isMobile() { try { return window.matchMedia('(max-width: 900px)').matches; } catch (e) { return window.innerWidth <= 900; } }
  function txt(el, v) { if (el && el.textContent !== v) el.textContent = v; }
  function view() { return document.body.getAttribute('data-view') || (S && S.view) || 'dash'; }
  function arg() { var v = view(); return (S && S.q && S.q[v]) || ''; }

  /* ---------------------------------------------------------------- 숫자 */
  function numbers() {
    var o = { rawKg: 0, frzKg: 0, chlKg: 0, rawLots: 0, chlLots: 0, names: {}, itemN: 0, fpAll: 0,
      logs: 0, todayIn: 0, todayOut: 0, todayThaw: 0, over: 0, d7: 0, d30: 0, alerts: 0, fpN: 0, today: A.today() };
    try {
      (S.ST && S.ST.lots || []).forEach(function (l) {
        var q = Number(l.fq || 0) + Number(l.cq || 0);
        if (q <= 0.004) return;
        o.rawKg += q; o.frzKg += Number(l.fq || 0); o.chlKg += Number(l.cq || 0); o.rawLots++;
        if (Number(l.cq || 0) > 0.004) { o.chlLots++; }
        o.names[l.n || ('#' + l.id)] = 1;
      });
      o.itemN = Object.keys(o.names).length;
      (S.ST && S.ST.logs || []).forEach(function (e) {
        o.logs++;
        if (e.d !== o.today) return;
        if (e.t === 'in') o.todayIn++; else if (e.t === 'thaw' || e.t === 're') o.todayThaw++; else o.todayOut++;
      });
      (S.FP && S.FP.fpLogs || []).forEach(function (g) {
        if (g.undone) { return; }
        o.logs++;
        if (g.d !== o.today) return;
        if (g.t === 'IN') o.todayIn++; else o.todayOut++;
      });
      (S.FP && S.FP.fps || []).forEach(function (p) { if (Number(p.stock || 0) > 0.0005) o.fpN++; });
      o.fpAll = ((S.FP && S.FP.fps) || []).length;
    } catch (e) { }
    try {
      var al = A.expiryAlerts() || [];
      o.alerts = al.length;
      /* 경과 · D-7 · D-30 은 서로 겹치지 않게 센다 (경과 로트가 D-30 에 또 들어가면 화면 숫자가 어긋난다) */
      al.forEach(function (a) {
        if (a.d === null || a.d === undefined) return;
        if (a.d < 0) o.over++;
        else if (a.d <= 7) o.d7++;
        else if (a.d <= 30) o.d30++;
      });
    } catch (e) { }
    return o;
  }

  /* ---------------------------------------------------------------- LCD */
  function paintLcd(n) {
    var led = $('lcdLed');
    if (led) led.classList.toggle('off', !(n.rawLots > 0));
    txt($('lcdKg'), nf(n.rawKg, 2));
    txt($('lcdLot'), nf(n.rawLots));
    txt($('lcdWarn'), nf(n.over + n.d7));
  }

  /* ------------------------------------------------------------ 사이드바 */
  function paintSidebar(n) {
    var sb = $('itSidebar');
    if (!sb) return;
    txt($('sbStock'), nf(n.itemN));
    txt($('sbHist'), nf(n.logs));
    txt($('sbExp'), nf(n.alerts));
    txt($('sbChill'), nf(n.chlLots));
    txt($('sbToday'), nf(n.todayIn + n.todayOut + n.todayThaw));

    var v = view(), q = arg(), key = v;
    if (v === 'expiry') key = 'smart-exp';
    /* 스마트 목록으로 들어온 상태면 그 줄을 켠다 — 같은 화면이라도 필터가 다르다 */
    if (v === 'stock' && S.stk && S.stk.quick === 'C') key = 'smart-chilled';
    if (v === 'history' && S.hist && S.hist.preset === 'today') key = 'smart-today';
    if (v === 'manage') key = q === 'partners' ? 'manage-partners' : (q === 'audit' ? 'manage-audit' : 'manage-items');
    if (v === 'settings') key = 'settings';
    if (v === 'excel') key = 'excel';
    if (v === 'more') key = '';
    sb.querySelectorAll('.row').forEach(function (b) {
      var k = '';
      if (b.getAttribute('data-smart')) k = 'smart-' + b.getAttribute('data-smart');
      else if (b.getAttribute('data-go') === 'dash') k = 'dash';
      else if (b.getAttribute('data-go') === 'stock') k = 'stock';
      else if (b.getAttribute('data-go') === 'history') k = 'history';
      else if (b.getAttribute('data-go') === 'manage') {
        var a = b.getAttribute('data-arg');
        k = a === 'partners' ? 'manage-partners' : (a === 'audit' ? 'manage-audit' : 'manage-items');
      } else if (b.getAttribute('data-go') === 'settings') k = 'settings';
      else if (b.getAttribute('data-go') === 'excel') k = 'excel';
      b.classList.toggle('on', !!k && k === key);
    });
  }

  /* ------------------------------------------------------------- 상태바 */
  function paintStatus(n) {
    var l = '', r = '', v = view();
    var tIn = n.todayIn, tOut = n.todayOut, tTh = n.todayThaw;
    if (v === 'dash') {
      l = '원료육 ' + nf(n.rawKg, 2) + ' kg · ' + nf(n.rawLots) + '로트';
      r = '오늘 입출고 ' + nf(tIn + tOut + tTh) + '건 · 임박 ' + nf(n.over + n.d7) + '로트';
    } else if (v === 'stock') {
      l = nf(n.itemN) + '개 품목 · ' + nf(n.rawLots) + '로트';
      r = '총 ' + nf(n.rawKg, 2) + ' kg · 냉동 ' + nf(n.frzKg, 2) + ' · 냉장 ' + nf(n.chlKg, 2);
    } else if (v === 'history') {
      l = '전체 ' + nf(n.logs) + '건';
      r = '오늘 입고 ' + nf(tIn) + ' · 출고 ' + nf(tOut) + (tTh ? ' · 해동 ' + nf(tTh) : '');
    } else if (v === 'expiry') {
      l = '소비기한 임박 ' + nf(n.alerts) + '로트';
      r = '경과 ' + nf(n.over) + ' · D-7 ' + nf(n.d7) + ' · D-30 ' + nf(n.d30);
    } else if (v === 'manage') {
      var q = arg();
      if (q === 'partners') {
        var pc = 0; try { pc = A.partnerRows ? A.partnerRows().length : (window.MIRS_PARTNERS || []).length; } catch (e) { }
        l = nf(pc) + '곳 거래처'; r = '사용 / 미사용은 줄에서 바꿉니다';
      } else if (q === 'audit') {
        var an = 0; try { an = (S.audit && S.audit.rows || []).length; } catch (e) { }
        l = '변경이력 ' + nf(an) + '건'; r = '누가 · 언제 · 무엇을 바꿨는지';
      } else {
        l = '품목 ' + nf(n.itemN + n.fpAll) + '개'; r = '원료육 ' + nf(n.itemN) + ' · 완제품·부재료·부자재 ' + nf(n.fpAll);
      }
    } else if (v === 'settings') {
      l = '미르스타푸드 ERP v4.0.6'; r = '화면 · 열 · 계정 설정';
    } else if (v === 'excel') {
      l = '엑셀 일괄 입고 · 내보내기'; r = '양식에 맞춰 한 번에';
    } else {
      l = '원료육 ' + nf(n.rawKg, 2) + ' kg · ' + nf(n.rawLots) + '로트'; r = '';
    }
    txt($('stLeft'), l); txt($('stRight'), r);
  }

  /* ------------------------------------------- 서브 바 분류 세그먼트 */
  function segSource() {
    var page = $('page'); if (!page) return null;
    var lists = page.querySelectorAll('.cattabs');
    for (var i = 0; i < lists.length; i++) {
      var el = lists[i];
      if (el.closest && (el.closest('.veil') || el.closest('.sheet') || el.closest('#modalRoot') || el.closest('.hpop'))) continue;
      return el;
    }
    return null;
  }
  function paintSeg() {
    var seg = $('itSeg'); if (!seg) return;
    var src = segSource();
    if (!src || isMobile()) { seg.hidden = true; seg.innerHTML = ''; return; }
    var btns = src.querySelectorAll('.cat');
    if (!btns.length) { seg.hidden = true; seg.innerHTML = ''; return; }
    var sig = [];
    for (var i = 0; i < btns.length; i++) {
      sig.push(btns[i].textContent.replace(/\s+/g, ' ').trim().replace(/\d+$/, '') + (btns[i].classList.contains('on') ? '*' : ''));
    }
    var key = sig.join('|');
    if (seg.dataset.sig !== key) {
      var html = '';
      for (i = 0; i < btns.length; i++) {
        html += '<button type="button" role="tab" data-i="' + i + '"' +
          (btns[i].classList.contains('on') ? ' class="on" aria-selected="true"' : ' aria-selected="false"') + '>' +
          A.esc(sig[i].replace(/\*$/, '')) + '</button>';
      }
      seg.innerHTML = html;
      seg.dataset.sig = key;
      seg.hidden = false;
    }
  }
  function onSegClick(e) {
    var b = e.target.closest ? e.target.closest('#itSeg button') : null;
    if (!b) return;
    var src = segSource(); if (!src) return;
    var btns = src.querySelectorAll('.cat');
    var i = Number(b.getAttribute('data-i'));
    if (btns[i]) btns[i].click();
  }

  /* ------------------------------------- 화면 도구를 서브 바 오른쪽으로 */
  function paintTools() {
    var box = $('itStools'); if (!box) return;
    var ok = !isMobile() && view() === 'history' && !!document.querySelector('#page .iohead');
    box.hidden = !ok;
  }
  function onToolsClick(e) {
    var b = e.target.closest ? e.target.closest('#itStools [data-proxy]') : null;
    if (!b) return;
    var k = b.getAttribute('data-proxy');
    var sel = k === 'excel' ? '#page .iohead .btn.ghost' : '#page .iohead .fbtn';
    var t = document.querySelector(sel);
    if (t) t.click();
    else if (k === 'excel') A.go('excel', 'import');
  }

  /* ------------------------------------------- 재고의 [재고 0 포함] 토글
     폰에서는 목록 아래 띠(.asf) 대신 상태 요약 줄 오른쪽으로 옮겨 단다 — 같은 일을 두 줄이 하지 않게. */
  function paintStockToggle() {
    var box = $('itStatus'); if (!box) return;
    var cur = document.querySelector('#page .ws');
    if (cur && cur === lastWs) return;          /* 같은 목록 — 이미 옮겨 두었다 */
    lastWs = cur;
    var old = box.querySelector('.it-zt');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    if (isMobile() && view() === 'stock' && cur) {
      var zt = cur.querySelector('.asf .zt');
      if (zt) { zt.classList.add('it-zt'); box.appendChild(zt); }
    }
  }

  /* -------------------------------------------------------- 전체 칠하기 */
  function paintAll() {
    if (!S || !S.booted) return;
    var n = numbers();
    paintLcd(n); paintSidebar(n); paintStatus(n); paintSeg(); paintTools(); paintStockToggle();
  }
  var t = null;
  var lastWs = null;
  function soon() { clearTimeout(t); t = setTimeout(paintAll, 40); }

  /* 스마트 목록 */
  function bindSmart() {
    var sb = $('itSidebar'); if (!sb) return;
    sb.addEventListener('click', function (e) {
      var b = e.target.closest ? e.target.closest('[data-smart]') : null;
      if (!b) return;
      var k = b.getAttribute('data-smart');
      try {
        if (k === 'exp') { A.go('expiry', 'all'); }
        else if (k === 'chilled') {
          var f = S.stk = S.stk || { q: '', wh: 'all', zero: false, grp: 'all', exp: '', src: 'all' };
          f.tab = 'raw'; f.quick = 'C'; f.sel = ''; f.mdet = false; f.fl = null;
          A.go('stock', 'raw');
        } else if (k === 'today') {
          var h = S.hist = S.hist || { kind: 'all', cat: 'all', q: '', from: '', to: '' };
          h.kind = 'all';
          if (A.ACTS && A.ACTS.histPreset) A.ACTS.histPreset('today');
          A.go('history', '');
        }
      } catch (err) { console.error(err); }
    });
  }

  var seg = $('itSeg');
  if (seg) seg.addEventListener('click', onSegClick);
  var tools = $('itStools');
  if (tools) tools.addEventListener('click', onToolsClick);

  /* #page 가 갈릴 때마다 · 화면이 바뀔 때마다 다시 칠한다 */
  function watch() {
    var page = $('page');
    if (page) new MutationObserver(soon).observe(page, { childList: true });
    new MutationObserver(soon).observe(document.body, { attributes: true, attributeFilter: ['data-view', 'class'] });
    /* 데이터가 처음 들어오면 그때 한 번 */
    var tries = 0;
    (function tick() {
      if (S.booted) { paintAll(); return; }
      if (++tries > 80) return;
      setTimeout(tick, 250);
    })();
  }

  function init() { bindSmart(); watch(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
