/* ============================================================================
   미르스타푸드 ERP v2 · 공통 바탕
   ----------------------------------------------------------------------------
   · core.js 의 ERP(계산) · SB(Supabase 로그인/저장) 를 그대로 쓰고, 화면만 새로 짠다.
   · 이 파일: 상태·데이터 불러오기 · 메뉴/라우터 · 공통 조각(시트·토스트·표·선택창)
               · 대표 대시보드 · 마진 분석 · LOT 계보(역추적) 계산
   · ui-io.js : 재고 · 세 가지 입력(입고/해동·이동/출고)
   · ui-more.js: 정산 · 추적 화면 · 품목·거래처 · 변경이력 · 설정
   ========================================================================== */
window.App = (function () {
  'use strict';

  var S = {
    view: 'dash', q: {},
    raw: { lots: [], logs: [], fp: {}, acc: {}, audit: { ok: null, rows: [] } },
    ST: { lots: [], logs: [] }, FP: { fps: [], fpLogs: [], fpLots: [] },
    ACC: { vouchers: [], payments: [], expenses: [] },
    audit: { ok: null, rows: [] },
    partners: [],
    user: { email: '', name: '' },
    loadedAt: 0, loading: false, booted: false,
    sort: {}, month: '', drawer: false
  };
  var VIEWS = {};
  var TITLES = {
    dash: ['오늘 현황', '오늘 입출고와 소비기한'],
    margin: ['마진 분석', '품목별 · 거래처별 매출원가와 남는 돈'],
    stock: ['재고', '원료육 · 완제품 · 부재료 · 부자재'],
    history: ['입출고', '입고 · 해동·이동 · 출고를 한 표에'],
    expiry: ['소비기한 임박', '경과 · D-7 · D-30 · 기한 미등록'],
    price: ['단가추이', '품목별 최근가 · 평균 · 변동률과 거래처별 비교'],
    qc: ['품질관리', '입고검수 · 온도·CCP · 위생 · 부적합 · 기준서'],
    input: ['입력', '입고 · 해동·이동 · 출고 세 가지'],
    settle: ['정산', '미수금 · 미지급금 · 매입매출 전표'],
    track: ['LOT 역추적', '완제품 → 원료육 · 해동 · 납품 계보'],
    more: ['더보기', '관리 메뉴'],
    manage: ['품목 · 거래처', '마스터와 변경이력'],
    settings: ['설정 · 이력', '메뉴 · 화면 · 열 · 계정'],
    excel: ['엑셀', '일괄 입고와 내보내기']
  };

  /* ------------------------------ 도우미 ------------------------------ */
  function $(id) { return document.getElementById(id); }
  function esc(v) {
    return String(v === null || v === undefined ? '' : v).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function nf(v, d) {
    var n = Number(v || 0); if (!isFinite(n)) n = 0;
    var s = Math.abs(n).toFixed(d == null ? 0 : d).split('.');
    s[0] = s[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    return (n < 0 ? '-' : '') + s.join('.');
  }
  function won(v) { return nf(v, 0) + '원'; }
  /* 단위 표기 통일 — DB 에 'KG' 로 들어간 품목도 화면에는 'kg' 로 */
  function unitTxt(u) { var s = String(u == null ? '' : u); return s === 'KG' || s === 'Kg' ? 'kg' : s; }
  function kg(v) { return nf(v, 2).replace(/\.00$/, '') + 'kg'; }
  function qty(v, unit) { return nf(v, 3).replace(/\.?0+$/, '') + (unit ? unitTxt(unit) : ''); }
  function short(v) {
    var n = Number(v || 0), a = Math.abs(n), sign = n < 0 ? '-' : '';
    if (a >= 100000000) return sign + (a / 100000000).toFixed(a >= 1000000000 ? 0 : 1).replace(/\.0$/, '') + '억';
    if (a >= 10000) return sign + Math.round(a / 10000).toLocaleString('ko-KR') + '만';
    return sign + nf(a, 0);
  }
  function pad2(n) { return (n < 10 ? '0' : '') + n; }
  function today() { var d = new Date(); return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate()); }
  function ymNow() { return today().slice(0, 7); }
  function ymAdd(ym, n) {
    var y = Number(ym.slice(0, 4)), m = Number(ym.slice(5, 7)) - 1 + n;
    y += Math.floor(m / 12); m = ((m % 12) + 12) % 12;
    return y + '-' + pad2(m + 1);
  }
  function ymLabel(ym) { return ym.slice(0, 4) + '년 ' + Number(ym.slice(5, 7)) + '월'; }
  function monthRange(ym) { return [ym + '-01', ym + '-31']; }
  function daysBetween(a, b) {
    if (!a || !b) return null;
    var A = Date.parse(a + 'T00:00:00'), B = Date.parse(b + 'T00:00:00');
    if (isNaN(A) || isNaN(B)) return null;
    return Math.round((A - B) / 86400000);
  }
  function dShort(d) { return d ? String(d).slice(5).replace('-', '/') : '-'; }
  function dShort2(d) {
    if (!d) return '-';
    var t = String(d);
    if (t.length < 10) return t;
    return t.slice(2, 4) + '.' + t.slice(5, 7) + '.' + t.slice(8, 10);
  }
  function dKor(d) {
    if (!d) return '-';
    var x = new Date(d + 'T00:00:00');
    if (isNaN(x.getTime())) return String(d);
    return (x.getMonth() + 1) + '월 ' + x.getDate() + '일';
  }
  function dFull(d) {
    if (!d) return '-';
    var x = new Date(d + 'T00:00:00');
    if (isNaN(x.getTime())) return String(d);
    return x.getFullYear() + '.' + pad2(x.getMonth() + 1) + '.' + pad2(x.getDate());
  }
  function isMobile() { try { return window.matchMedia('(max-width: 900px)').matches; } catch (e) { return window.innerWidth <= 900; } }
  function inRange(d, from, to) { d = String(d || ''); if (from && d < from) return false; if (to && d > to) return false; return true; }
  function cleanNote(n) { return String(n || '').replace(/\[\[[\s\S]*?\]\].?/g, '').replace(/\s+/g, ' ').trim(); }
  function firstChar(name) { return String(name || '사').slice(0, 1); }

  /* 날짜 칸 — 1112 · 261125 · 26/11/25 · 26-11-25 · 2026-11-25 모두 읽는다 */
  function sdRefYear() { return (new Date()).getFullYear(); }
  function sdBuild(y, m, d) {
    if (!(m >= 1 && m <= 12) || !(d >= 1 && d <= 31)) return null;
    var dt = new Date(y, m - 1, d);
    if (dt.getFullYear() !== y || dt.getMonth() !== m - 1 || dt.getDate() !== d) return null;
    return y + '-' + pad2(m) + '-' + pad2(d);
  }
  function parseSmartDate(raw, refYear) {
    var s = String(raw == null ? '' : raw);
    if (!s.replace(/\s+/g, '')) return '';
    s = s.replace(/[\uff10-\uff19]/g, function (c) { return String.fromCharCode(c.charCodeAt(0) - 0xfee0); })
      .replace(/[\uff0f\uff0e\uff0d\u2010\u2011\u2012\u2013\u2014\u2015\u2212]/g, '-')
      .replace(/[./\\]/g, '-').replace(/\s+/g, '').replace(/^-+|-+$/g, '');
    if (!s) return '';
    var m, y0 = refYear || sdRefYear();
    if ((m = s.match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/))) return sdBuild(+m[1], +m[2], +m[3]);
    if ((m = s.match(/^(\d{2})-(\d{1,2})-(\d{1,2})$/))) return sdBuild(2000 + (+m[1]), +m[2], +m[3]);
    if ((m = s.match(/^(\d{1,2})-(\d{1,2})$/))) return sdBuild(y0, +m[1], +m[2]);
    if (/^\d{8}$/.test(s)) return sdBuild(+s.slice(0, 4), +s.slice(4, 6), +s.slice(6, 8));
    if (/^\d{6}$/.test(s)) return sdBuild(2000 + (+s.slice(0, 2)), +s.slice(2, 4), +s.slice(4, 6));
    if (/^\d{4}$/.test(s)) return sdBuild(y0, +s.slice(0, 2), +s.slice(2, 4));
    return null;
  }
  /* 화면을 그린 뒤 [data-sd] 칸에 날짜 변환을 붙인다 */
  function bindDates(root) {
    var host = root || document, list = host.querySelectorAll('input[data-sd="1"]'), i;
    for (i = 0; i < list.length; i++) (function (el) {
      if (el.getAttribute('data-sd-bind') === '1') return;
      el.setAttribute('data-sd-bind', '1');
      el.setAttribute('inputmode', isMobile() ? 'text' : 'numeric');
      el.setAttribute('autocomplete', 'off');
      el.addEventListener('focus', function () { try { el.select(); } catch (e) { } });
      el.addEventListener('blur', function () {
        var v = el.value.trim(); if (!v) { el.classList.remove('sd-bad'); return; }
        var n = parseSmartDate(v);
        if (n === null) { el.classList.add('sd-bad'); toast('날짜를 알 수 없습니다 — 예: 1112 · 261125 · 2026-11-25', 'err'); return; }
        el.classList.remove('sd-bad'); el.value = n;
      });
      el.addEventListener('keydown', function (e) { if (e.key === 'Enter') { el.blur(); } });
    })(list[i]);
  }
  function dateInput(value, id, ph) {
    return '<input class="inp" type="text" data-sd="1"' + (id ? ' id="' + id + '"' : '') +
      ' value="' + esc(value || '') + '" placeholder="' + esc(ph || 'YYMMDD') + '">';
  }

  /* ------------------------------ 토스트 · 시트 ------------------------------ */
  /* v4.0.1 — 폰에서 시트가 떠 있으면 토스트를 **시트 안**(아래 바 바로 위)에 띄운다.
     예전에는 화면 바닥(#toast, bottom:24px)에 떠서 키보드·브라우저 하단 바에 가려
     「＋ 를 눌러도 아무 반응이 없다」처럼 보였다. */
  var toastTimer = null, sheetToastTimer = null;
  function toastInSheet(msg, kind, ms) {
    var h = sheetStack[sheetStack.length - 1];
    var box = h && h.el && document.body.contains(h.el) ? h.el : null;
    if (!box) return false;
    var el = box.querySelector('.sheet-toast');
    if (!el) {
      el = document.createElement('div');
      el.className = 'sheet-toast';
      box.appendChild(el);
    }
    el.setAttribute('role', 'status');
    el.className = 'sheet-toast show ' + (kind || '');
    el.innerHTML = '<div class="t-in">' + esc(msg) + '</div>';
    clearTimeout(sheetToastTimer);
    sheetToastTimer = setTimeout(function () {
      if (el.parentNode) el.className = 'sheet-toast ' + (kind || '');
    }, ms);
    return true;
  }
  function toast(msg, kind, ms) {
    ms = ms || 3200;
    var t = $('toast');
    if (t) { clearTimeout(toastTimer); t.className = 'toast ' + (kind || ''); t.innerHTML = ''; }
    if (isMobile() && toastInSheet(msg, kind, ms)) return;
    if (!t) return;
    /* 키보드가 올라와 있으면 그 위로 띄운다 (안드로이드 폰은 화면 바닥이 키보드에 가린다) */
    t.style.bottom = '';
    if (isMobile()) {
      var b = sheetBox();
      var lift = Math.max(0, (window.innerHeight || 0) - ((b.height || 0) + (b.top || 0)));
      if (lift > 40) t.style.bottom = (lift + 16) + 'px';
    }
    t.className = 'toast show ' + (kind || '');
    t.innerHTML = '<div class="t-in">' + esc(msg) + '</div>';
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.className = 'toast ' + (kind || ''); }, ms);
  }
  var sheetStack = [];

  /* ---------------------- 폰 시트 — 키보드 밀착 · 손잡이로 닫기 ----------------------
     visualViewport 는 안드로이드·iOS 모두 소프트 키보드가 올라오면 height 가 줄어든다.
     시트를 그 높이 안에 맞추면 아래 고정 바가 늘 키보드 바로 위에 붙는다.
     (PC 는 isMobile() 이 false 라 아무것도 바뀌지 않는다) */
  function vvBox() {
    var vv = window.visualViewport, ih = window.innerHeight || 0;
    if (!vv || !vv.height) return { top: 0, height: ih, kb: 0 };
    var top = Math.round(vv.offsetTop || 0), h = Math.round(vv.height);
    return { top: top, height: h, kb: Math.max(0, ih - h - top) };
  }
  /* 폰 시트가 화면(또는 키보드 위)에 딱 맞는 높이를 읽는다 — 시험에서 갈아끼울 수 있게 App.vvBox */
  function sheetBox() {
    try { if (window.App && typeof window.App.vvBox === 'function') return window.App.vvBox(); } catch (e) { }
    return vvBox();
  }
  var SHEET_EXPAND = 0.94;            /* 확장 상태 = 화면(키보드 위) 높이의 94% */
  function fitSheet(wrap, box) {
    if (!isMobile()) return;
    var b = sheetBox();
    var h = Math.max(240, Math.min(b.height || window.innerHeight, window.innerHeight));
    wrap.style.top = (b.top || 0) + 'px';
    wrap.style.bottom = 'auto';
    wrap.style.height = h + 'px';
    box.style.maxHeight = '100%';
    wrap.classList.toggle('kb', (b.kb || 0) > 80);
    /* 확장 상태 — 키보드·회전으로 보이는 높이가 줄어도 다시 94% 로 맞춘다(위로 넘치지 않게) */
    if (box.classList.contains('sheet-exp')) box.style.height = Math.round(h * SHEET_EXPAND) + 'px';
  }
  /* 손잡이(시트 헤더) 양방향 드래그 (v4.0.2)
     · 위로 끌면 시트 높이가 손가락을 따라 커지고, 놓으면 확장 상태(화면의 94%)에 고정된다.
     · 아래로 끌면 확장 상태에서는 먼저 기본 높이로 접히고, 기본 높이에서 더 내리면
       (70px 또는 빠른 스와이프) 닫힌다.
     · 터치(touchstart/move/end)와 포인터(pointerdown/move/up)를 **둘 다** 받는다.
       한쪽이 pointercancel 로 끊겨도 다른 쪽이 이어받는다.
     · 끌기 시작하는 순간 sheetUp 애니메이션과 transition 을 끈다 — 둘 다 height/transform 을
       덮어써서 "손가락을 따라오지 않는" 일을 막는다.
     · 터치 이동마다 preventDefault 로 페이지 스크롤·당겨서 새로고침에 뺏기지 않는다.
     · 시트 높이는 화면(visualViewport, 키보드 위) 안에서만 움직인다 — 상단이 화면 밖으로
       나가지 않는다. */
  function bindSheetDrag(box, close) {
    var hd = box.querySelector('.sheet-h');
    if (!hd) return;
    var st = null;
    hd.style.touchAction = 'none';

    function inControl(t) {
      return !!(t && t.closest && t.closest('button, a, input, select, textarea, label, [data-act]'));
    }
    function avail() {
      var b = sheetBox();
      return Math.max(240, Math.min(b.height || window.innerHeight || 0, window.innerHeight || 0));
    }
    function expandH() { return Math.round(avail() * SHEET_EXPAND); }
    function clearSnap() { if (box._snapT) { clearTimeout(box._snapT); box._snapT = 0; } }

    function begin(y, m) {
      clearSnap();
      var r = box.getBoundingClientRect();
      var exp = box.classList.contains('sheet-exp');
      var base = exp ? (Number(box.getAttribute('data-baseh')) || r.height) : r.height;
      var mx = expandH();
      st = { y0: y, m: m, samples: [[Date.now(), y]], h0: r.height, base: base,
             exp: exp, max: mx, can: !exp && (mx - r.height) > 24, h: r.height, ty: 0 };
      box.classList.add('dragging');
      box.style.animation = 'none';        /* sheetUp 이 height/transform 을 덮어쓰지 못하게 */
      box.style.transition = 'none';
      box.style.willChange = 'height, transform';
      box.style.height = Math.round(r.height) + 'px';   /* auto → px 로 잡아야 높이를 끌 수 있다 */
      box.style.transform = 'translate3d(0,0,0)';
    }
    function move(y) {
      if (!st) return 0;
      var d = y - st.y0;                   /* 아래로 + */
      var now = Date.now();
      st.samples.push([now, y]);
      if (st.samples.length > 8) st.samples.shift();
      var h = st.h0, ty = 0;
      if (!st.exp) {
        if (d < 0) {                       /* 위로 — 시트 높이가 커진다 */
          h = st.h0 - d;
          if (h > st.max) h = st.max + Math.min(18, (h - st.max) * 0.12);
        } else {                           /* 기본 높이 — 아래로는 시트째 내려간다 */
          ty = d;
        }
      } else {
        var room = Math.max(0, st.h0 - st.base);
        if (d > 0 && d <= room) h = st.h0 - d;                  /* 확장 → 기본 높이로 접힘 */
        else if (d > room) { h = st.base; ty = d - room; }      /* 기본 높이를 넘으면 닫기 */
        else ty = Math.max(-16, d * 0.18);                      /* 더 위로는 살짝 저항 */
      }
      st.h = h; st.ty = ty;
      box.style.height = Math.round(h) + 'px';
      box.style.transform = 'translate3d(0,' + Math.round(ty) + 'px,0)';
      return d;
    }
    function finish() {
      if (!st) return;
      var s = st; st = null;
      box.classList.remove('dragging');
      var a = s.samples[0], z = s.samples[s.samples.length - 1];
      var dt = z[0] - a[0], px = z[1] - a[1];
      var v = dt > 8 ? Math.max(-3, Math.min(3, px / dt)) : 0;   /* px/ms, 아래로 + */
      var gap = Math.max(0, s.max - s.base);
      /* 확장 상태에서 시작한 끌기는 이번에 접기만 — 닫기는 기본 높이에서 다음 끌기로 */
      var out = !s.exp && (s.ty > 70 || (s.ty > 26 && v > 0.5));
      var wantExp;
      if (s.exp) wantExp = !((s.h0 - s.h) > Math.max(24, (s.h0 - s.base) * 0.4) || v > 0.45);
      else wantExp = s.can && ((s.h0 - s.h) > Math.max(40, gap * 0.3) || v < -0.45);

      box.style.transition = 'height .24s cubic-bezier(.2,.75,.25,1), transform .24s cubic-bezier(.2,.75,.25,1)';
      if (out) {
        box.style.height = Math.round(s.h) + 'px';
        box.style.transform = 'translate3d(0,' + (Math.round(s.h) + 60) + 'px,0)';
        setTimeout(function () { try { close(); } catch (e) { } }, 200);
        return;
      }
      box.style.transform = 'translate3d(0,0,0)';
      if (wantExp) {
        box.classList.add('sheet-exp');
        box.setAttribute('data-baseh', String(Math.round(s.exp ? s.base : s.h0)));
        box.style.height = expandH() + 'px';
      } else {
        box.classList.remove('sheet-exp');
        box.style.height = Math.round(s.exp ? s.base : s.h0) + 'px';
      }
      box._snapT = setTimeout(function () {
        box._snapT = 0;
        if (!box.isConnected || box.classList.contains('dragging')) return;
        box.style.transition = ''; box.style.willChange = ''; box.style.transform = '';
        /* 접힌 시트는 다시 내용 높이대로 — 확장 시트는 94% 높이를 그대로 지킨다 */
        if (!box.classList.contains('sheet-exp')) box.style.height = '';
      }, 270);
    }

    /* ① 터치 — 폰에서 가장 확실한 길 */
    hd.addEventListener('touchstart', function (e) {
      if (inControl(e.target) || e.touches.length !== 1) return;
      st = null;
      begin(e.touches[0].clientY, 't');
    }, { passive: true });
    hd.addEventListener('touchmove', function (e) {
      if (!st || st.m !== 't' || e.touches.length !== 1) return;
      if (move(e.touches[0].clientY) !== 0 && e.cancelable) e.preventDefault();
    }, { passive: false });
    hd.addEventListener('touchend', function () { if (st && st.m === 't') finish(); }, { passive: true });
    hd.addEventListener('touchcancel', function () { if (st && st.m === 't') finish(); }, { passive: true });

    /* ② 포인터 — 터치 이벤트가 없는 브라우저 · 마우스 · 펜 */
    if (window.PointerEvent) {
      hd.addEventListener('pointerdown', function (e) {
        if (inControl(e.target)) { st = null; return; }
        if (st) return;
        begin(e.clientY, 'p');
        try { hd.setPointerCapture(e.pointerId); } catch (x) { }
      });
      hd.addEventListener('pointermove', function (e) {
        if (!st || st.m !== 'p') return;
        if (move(e.clientY) !== 0 && e.cancelable) e.preventDefault();
      });
      hd.addEventListener('pointerup', function () { if (st && st.m === 'p') finish(); });
      hd.addEventListener('pointercancel', function () { if (st && st.m === 'p') finish(); });
    }
  }
  /* 시트 안 버튼을 폰에서 확실히 누르게 한다 (v4.0.1)
     예전에는 click 하나에만 기대어 두 가지가 깨졌다.
       ① 입력칸에 초점이 있고 키보드가 올라온 상태에서 누르면 blur → visualViewport 변화 →
          시트가 움직이며 click 이 씹혔다.
       ② 칩이 담기는 순간 목록이 다시 그려져 손가락 밑 판이 바뀌면, 브라우저가 뒤따라 보내는
          click 이 **다른 줄(추천 후보)** 에 떨어져 엉뚱한 조건이 담겼다.
     그래서 pointerdown 에서 초점 이동을 막고, touchend 에서 바로 누른 뒤 그 touchend 의
     기본 동작(= 뒤따르는 click)을 막는다. 앱에 한 번만 붙는다. */
  var tapGuardAt = 0, tapBound = false;
  function bindSheetTap() {
    if (tapBound || !isMobile()) return;
    tapBound = true;
    var SEL = 'button, a, [role="button"], [data-act], [data-x], .frec, .msort-row, .pick-row, .menurow, .chip';
    var el = null, x0 = 0, y0 = 0, pid = null, moved = false, isTouch = false;
    function hit(t) {
      if (!t || !t.closest) return null;
      if (t.closest('input, select, textarea, label')) return null;
      var b = t.closest(SEL);
      if (!b || b.disabled) return null;
      return (b.closest && b.closest('.veil')) ? b : null;
    }
    function fire(b) { tapGuardAt = Date.now(); try { b.click(); } catch (e) { } }
    function reset() { el = null; pid = null; moved = false; isTouch = false; }

    document.addEventListener('pointerdown', function (e) {
      if (e.pointerType === 'mouse') { reset(); return; }
      var b = hit(e.target);
      if (!b) { reset(); return; }
      el = b; x0 = e.clientX; y0 = e.clientY; pid = e.pointerId; moved = false; isTouch = (e.pointerType !== 'pen');
      if (e.cancelable) { try { e.preventDefault(); } catch (x) { } }   /* 초점·키보드 유지 — 시트가 흔들리지 않는다 */
    }, true);
    document.addEventListener('pointermove', function (e) {
      if (!el || e.pointerId !== pid) return;
      if (Math.abs(e.clientX - x0) > 12 || Math.abs(e.clientY - y0) > 12) moved = true;
    }, true);
    document.addEventListener('touchend', function (e) {
      if (!el || !isTouch) { reset(); return; }
      var b = el, mv = moved;
      reset();
      if (e.cancelable) { try { e.preventDefault(); } catch (x) { } }   /* 뒤따르는 click 차단 — 판이 바뀌어도 엉뚱한 곳을 누르지 않는다 */
      if (!mv) fire(b);
    }, { capture: true, passive: false });
    document.addEventListener('pointerup', function (e) {
      if (!el || e.pointerId !== pid) return;
      if (isTouch) {
        /* 터치 이벤트(touchend)가 없는 브라우저를 위한 안전망 — 100ms 뒤에도 남아 있으면 여기서 누른다 */
        var b0 = el, mv0 = moved;
        setTimeout(function () {
          if (el !== b0) return;        /* 그 사이 touchend 가 처리했다 */
          reset();
          if (!mv0) fire(b0);
        }, 100);
        return;
      }
      var b = el, mv = moved;
      reset();
      if (!mv) fire(b);
    }, true);
    document.addEventListener('pointercancel', function () { if (!isTouch) reset(); }, true);
    document.addEventListener('touchcancel', reset, true);
    /* 손으로 누른 뒤 브라우저가 뒤늦게 보내는 click 은 버린다 (두 번 실행 · 판이 바뀌어
       엉뚱한 곳을 누르는 일 방지). 0.25초가 지났으면 시트 안에서만 버린다 —
       시트가 닫힌 뒤 페이지에서 곧바로 누르는 진짜 클릭은 살린다. */
    window.addEventListener('click', function (e) {
      if (!e.isTrusted) return;
      var dt = Date.now() - tapGuardAt;
      if (dt > 700) return;
      var t = e.target;
      var inVeil = !!(t && t.closest && t.closest('.veil'));
      if (inVeil || dt < 250) { try { e.stopPropagation(); e.preventDefault(); } catch (x) { } }
    }, true);
  }
  /* 폰 시트 공통 — 키보드·화면 크기 변화에 맞추고, 뜨면 시트를 그 위에 붙인다 */
  function mobileSheet(wrap, box, close) {
    if (!isMobile()) return null;
    fitSheet(wrap, box);
    bindSheetTap();
    var vv = window.visualViewport;
    function onVp() { fitSheet(wrap, box); }
    if (vv) { vv.addEventListener('resize', onVp); vv.addEventListener('scroll', onVp); }
    window.addEventListener('resize', onVp);
    function onFocus(e) {
      var t = e.target;
      if (!t || !box.contains(t)) return;
      setTimeout(function () {
        onVp();
        try { t.scrollIntoView({ block: 'nearest' }); } catch (x) { }
      }, 140);
    }
    wrap.addEventListener('focusin', onFocus);
    bindSheetDrag(box, close);
    return function () {
      if (vv) { vv.removeEventListener('resize', onVp); vv.removeEventListener('scroll', onVp); }
      window.removeEventListener('resize', onVp);
      wrap.removeEventListener('focusin', onFocus);
    };
  }

  function openSheet(opt) {
    opt = opt || {};
    var root = $('modalRoot');
    var wrap = document.createElement('div');
    wrap.className = 'veil';
    wrap.innerHTML =
      '<div class="sheet ' + (opt.size || '') + '" role="dialog" aria-modal="true" aria-label="' + esc(opt.title || '') + '">' +
      '<div class="sheet-h"><h3>' + esc(opt.title || '') + '</h3>' +
      (opt.sub ? '<span class="s-sub">' + esc(opt.sub) + '</span>' : '') +
      '<button class="sheet-x" type="button" aria-label="닫기">×</button></div>' +
      '<div class="sheet-b">' + (opt.body || '') + '</div>' +
      (opt.footer ? '<div class="sheet-f">' + opt.footer + '</div>' : '') +
      '</div>';
    root.appendChild(wrap);
    var box = wrap.querySelector('.sheet');
    /* PC — 제목 줄을 잡고 창을 옮길 수 있다 (폰은 바텀 시트 그대로) */
    if (!isMobile()) {
      var hd = box.querySelector('.sheet-h');
      if (hd) {
        hd.style.cursor = 'grab';
        hd.addEventListener('mousedown', function (e) {
          if (e.button !== 0 || (e.target.closest && e.target.closest('button'))) return;
          var r = box.getBoundingClientRect();
          box.style.position = 'fixed';
          box.style.margin = '0';
          box.style.left = r.left + 'px'; box.style.top = r.top + 'px';
          box.style.width = r.width + 'px'; box.style.height = r.height + 'px';
          box.style.maxHeight = r.height + 'px';
          var sx = e.clientX, sy = e.clientY, ox = r.left, oy = r.top, moved = false;
          hd.style.cursor = 'grabbing';
          document.body.style.userSelect = 'none';
          function mv(ev) {
            var nx = Math.max(8, Math.min(window.innerWidth - 120, ox + ev.clientX - sx));
            var ny = Math.max(0, Math.min(window.innerHeight - 48, oy + ev.clientY - sy));
            box.style.left = nx + 'px'; box.style.top = ny + 'px'; moved = true;
          }
          function up() {
            document.removeEventListener('mousemove', mv); document.removeEventListener('mouseup', up);
            document.body.style.userSelect = ''; hd.style.cursor = 'grab';
          }
          document.addEventListener('mousemove', mv);
          document.addEventListener('mouseup', up);
          if (!moved) e.preventDefault();
        });
      }
    }
    function close() {
      var i = sheetStack.indexOf(h); if (i >= 0) sheetStack.splice(i, 1);
      if (h._clean) try { h._clean(); } catch (e) { }
      if (wrap.parentNode) wrap.parentNode.removeChild(wrap);
      if (opt.onClose) try { opt.onClose(); } catch (e) { }
    }
    wrap.addEventListener('mousedown', function (e) { if (e.target === wrap) close(); });
    wrap.querySelector('.sheet-x').addEventListener('click', close);
    wrap.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { e.stopPropagation(); close(); }
    });
    var h = { el: box, wrap: wrap, close: close };
    sheetStack.push(h);
    if (opt.mount) try { opt.mount(box, h); } catch (e) { console.error(e); }
    h._clean = mobileSheet(wrap, box, close);
    if (!opt.noFocus) {
      var f = box.querySelector('[autofocus]') || box.querySelector('.sheet-b input, .sheet-b textarea');
      if (f) setTimeout(function () { try { f.focus({ preventScroll: true }); } catch (e) { } }, 40);
    }
    return h;
  }
  function confirmBox(msg, okText, onOk, opt) {
    opt = opt || {};
    var h = openSheet({
      title: opt.title || '확인', size: 'narrow',
      body: '<p style="margin:2px 0 6px;font-size:13.5px;line-height:1.6">' + msg + '</p>',
      footer: '<button class="btn ghost" data-x="no">취소</button><div class="spacer"></div>' +
        '<button class="btn ' + (opt.danger ? 'danger' : 'primary') + '" data-x="ok">' + esc(okText || '확인') + '</button>',
      mount: function (box, sh) {
        box.querySelector('[data-x="no"]').onclick = sh.close;
        box.querySelector('[data-x="ok"]').onclick = function () { sh.close(); if (onOk) onOk(); };
      }
    });
    return h;
  }
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && sheetStack.length) { sheetStack[sheetStack.length - 1].close(); }
  });

  /* 선택창 — 검색해서 고른다 (품목 · 로트 · 거래처) */
  function openPicker(opt) {
    opt = opt || {};
    var items = opt.items || [];
    function rowHTML(it, idx) {
      return '<button class="pick-row" type="button" data-i="' + idx + '">' +
        '<span class="pr-n">' + (it.html || esc(it.title)) + '</span>' +
        (it.sub ? '<span class="pr-s">' + esc(it.sub) + '</span>' : '') + '</button>';
    }
    var h = openSheet({
      title: opt.title || '선택', size: 'narrow',
      body: (opt.hint ? '<p class="hint" style="margin:0 0 8px">' + esc(opt.hint) + '</p>' : '') +
        (items.length > 8 ? '<div class="search" style="margin-bottom:8px"><input type="text" id="pkQ" placeholder="' + esc(opt.ph || '검색') + '" autofocus></div>' : '') +
        '<div class="pick-list" id="pkList">' + items.slice(0, 300).map(rowHTML).join('') + '</div>' +
        (opt.footerNote ? '<p class="hint" style="margin:8px 0 0">' + opt.footerNote + '</p>' : ''),
      mount: function (box) {
        var list = box.querySelector('#pkList'), q = box.querySelector('#pkQ');
        function draw() {
          var needle = (q && q.value || '').trim().toLowerCase(), shown = [], i, it;
          for (i = 0; i < items.length && shown.length < 300; i++) {
            it = items[i];
            if (needle && !ERP.textHit(it.title + ' ' + (it.sub || '') + ' ' + (it.key || ''), needle)) continue;
            shown.push([i, it]);
          }
          list.innerHTML = shown.length ? shown.map(function (p) { return rowHTML(p[1], p[0]); }).join('')
            : '<div class="empty"><b>찾는 항목이 없습니다</b>검색어를 줄여 보세요.</div>';
        }
        if (q) q.addEventListener('input', draw);
        list.addEventListener('click', function (e) {
          var b = e.target.closest ? e.target.closest('.pick-row') : null; if (!b) return;
          var it = items[Number(b.getAttribute('data-i'))]; if (!it) return;
          h.close(); if (opt.onPick) opt.onPick(it);
        });
      }
    });
    return h;
  }

  /* 글자 입력 + 밑에 후보 목록 (거래처 · 품명) */
  function bindCombo(input, getItems, onPick, opt) {
    if (!input) return;
    opt = opt || {};
    var box = input.parentNode;
    if (box && !box.classList.contains('combo')) {
      var w = document.createElement('div'); w.className = 'combo';
      box.insertBefore(w, input); w.appendChild(input); box = w;
    }
    if (box && !box.querySelector('.combo-pop')) {
      var pop = document.createElement('div'); pop.className = 'combo-pop'; box.appendChild(pop);
    }
    var pop2 = box.querySelector('.combo-pop');
    var cur = [], act = -1;
    function closePop() { pop2.classList.remove('open'); pop2.innerHTML = ''; cur = []; act = -1; }
    function paintAct() {
      var rows = pop2.querySelectorAll('.combo-row');
      for (var i = 0; i < rows.length; i++) rows[i].classList.toggle('on', i === act);
      if (act >= 0 && rows[act] && rows[act].scrollIntoView) { try { rows[act].scrollIntoView({ block: 'nearest' }); } catch (e) { } }
    }
    function pick(i) {
      var it = cur[i]; if (!it) return;
      input.value = it.value || it.title;
      closePop();
      if (onPick) onPick(it);
    }
    function draw() {
      var q = input.value.trim().toLowerCase();
      var items = getItems(q) || [];
      if (!items.length) { closePop(); return; }
      /* 검색어로 시작하는 이름을 먼저 — '미트'에 '미트박스'가 먼저 나오게 */
      if (q) {
        items = items.slice().sort(function (a, b) {
          var as = String(a.title || '').toLowerCase().indexOf(q) === 0 ? 0 : 1;
          var bs = String(b.title || '').toLowerCase().indexOf(q) === 0 ? 0 : 1;
          return as - bs;
        });
      }
      cur = items.slice(0, 9);
      act = -1;
      pop2.innerHTML = cur.map(function (it, i) {
        return '<button type="button" class="combo-row" data-i="' + i + '"><b>' + esc(it.title) + '</b>' +
          (it.sub ? '<span>' + esc(it.sub) + '</span>' : '') + '</button>';
      }).join('');
      pop2.classList.add('open');
      pop2.onclick = function (e) {
        var b = e.target.closest ? e.target.closest('.combo-row') : null; if (!b) return;
        pick(Number(b.getAttribute('data-i')));
      };
    }
    input.addEventListener('input', draw);
    input.addEventListener('focus', function () { if (input.value.trim()) draw(); });
    input.addEventListener('blur', function () { setTimeout(closePop, 140); });
    /* 키보드 — ↓↑ 로 고르고 Enter 로 넣는다 (예전에는 마우스만 됐다) */
    input.addEventListener('keydown', function (e) {
      var open = pop2.classList.contains('open') && cur.length;
      if (e.key === 'ArrowDown') {
        if (!open) draw();
        if (cur.length) { act = Math.min(act + 1, cur.length - 1); paintAct(); e.preventDefault(); }
      } else if (e.key === 'ArrowUp') {
        if (open) { act = Math.max(act - 1, 0); paintAct(); e.preventDefault(); }
      } else if (e.key === 'Enter') {
        if (open) {
          /* v4.0.5 — 적은 이름과 꼭 같은 후보가 있으면 그것부터 고른다.
             예전에는 Enter가 무조건 첫 후보를 골라, 비슷한 기존 품목(‘정통바베큐폭립 500g’)이
             잡히는 일이 있었다. */
          var typed = input.value.trim().toLowerCase(), exact = -1;
          for (var ix = 0; ix < cur.length; ix++) {
            if (String(cur[ix].title || '').toLowerCase() === typed) { exact = ix; break; }
          }
          pick(exact >= 0 ? exact : (act >= 0 ? act : 0)); e.preventDefault();
        }
      } else if (e.key === 'Escape') {
        if (open) { closePop(); e.preventDefault(); e.stopPropagation(); }
      }
    });
  }

  /* ------------------------------ 표 ------------------------------ */
  /* cols: [{k,t,w,r,num}]  rows: [{...}]  opt:{key,sort,onRow,empty,foot}
     v2.2 — 머리글 우클릭으로 그 열의 값만 골라 보는 필터(엑셀 값 필터)를 붙였다.
     품목 띠(_band)가 있는 표는 띠가 끊기므로 필터를 쓰지 않는다. */
  var TABLES = [];
  var TFILTER = {};
  function filterableRows(rows) {
    for (var i = 0; i < rows.length; i++) if (rows[i] && rows[i]._band) return false;
    return true;
  }
  function rowPass(r, fil) {
    for (var k in fil) {
      if (!fil.hasOwnProperty(k) || !fil[k] || !fil[k].length) continue;
      var v = r[k]; if (v === null || v === undefined) v = '';
      if (fil[k].indexOf(String(v)) < 0) return false;
    }
    return true;
  }
  /* 열 설정 — 표마다 숨긴 컬럼을 계정·기기 localStorage 에 둔다 */
  function colHidden(key) {
    var p = prefGet('cols') || {};
    var v = p[key];
    return (v && v.length) ? v : [];
  }
  function applyColPrefs(cols, key) {
    var hid = key ? colHidden(key) : [];
    if (!hid.length) return cols;
    var out = cols.filter(function (c) { return c && hid.indexOf(c.k) < 0; });
    return out.length ? out : cols;   /* 전부 숨기면 표가 사라지므로 마지막 한 개는 살린다 */
  }
  function colBtn(key) {
    return '<button class="btn sm ghost" type="button" data-act="colSet" data-v="' + esc(key) + '">열 설정</button>';
  }
  function tableHTML(cols, rows, opt) {
    opt = opt || {};
    if (opt.key && cols && cols.length) {
      var spec = cols.filter(function (c) { return !!c; });
      COLSPEC[opt.key] = spec;
      cols = applyColPrefs(spec, opt.key);
    }
    var so = S.sort[opt.key] || { k: opt.sort || '', dir: opt.dir || 1 };
    var body = '', i;
    if (!rows.length) {
      return '<div class="empty"><b>' + esc(opt.emptyTitle || '표시할 자료가 없습니다') + '</b>' +
        esc(opt.empty || '') + '</div>';
    }
    var fil = TFILTER[opt.key], allowed = filterableRows(rows);
    var shown = (fil && allowed) ? rows.filter(function (r) { return rowPass(r, fil); }) : rows;
    var tidx = TABLES.length;
    TABLES.push({ cols: cols, rows: shown, all: rows, opt: opt, filterable: allowed });
    var head = '<thead><tr>';
    for (i = 0; i < cols.length; i++) {
      var c = cols[i];
      if (!c) continue;
      var on = !!(fil && fil[c.k] && fil[c.k].length);
      head += '<th class="' + (c.r ? 'r' : (c.c ? 'c' : '')) + (c.sort === false ? ' no-sort' : '') + (so.k === c.k ? ' on' : '') + (on ? ' filtered' : '') + '"' +
        (c.sort === false ? '' : ' data-sort="' + esc(c.k) + '"') + (allowed ? ' data-fil="' + esc(c.k) + '"' : '') +
        (c.w ? ' style="width:' + c.w + 'px"' : '') + '>' + esc(c.t) +
        (on ? '<span class="fmark" title="값 필터">⏷</span>' : '') +
        (so.k === c.k ? '<span class="arw">' + (so.dir === 1 ? '▲' : '▼') + '</span>' : '') + '</th>';
    }
    head += '</tr></thead>';
    if (!shown.length) {
      body = '<tr><td colspan="' + cols.length + '"><div class="empty" style="border:0"><b>이 필터에 맞는 줄이 없습니다</b>머리글을 우클릭해 필터를 풀어 보세요.</div></td></tr>';
    }
    for (i = 0; i < shown.length; i++) {
      var r = shown[i];
      if (r._band) {
        body += '<tr class="band"><td colspan="' + cols.length + '">' + r._band + '</td></tr>';
        continue;
      }
      body += '<tr class="' + (r._cls || 'data') + '"' + (r._id ? ' data-id="' + esc(r._id) + '"' : '') +
        (opt.onRow ? ' data-row="' + i + '"' : '') + '>';
      for (var j = 0; j < cols.length; j++) {
        var cc = cols[j]; if (!cc) continue;
        body += '<td class="' + (cc.r ? 'r' : (cc.c ? 'c' : '')) + (cc.wrap ? ' wrap' : '') + '">' + (cc.html ? cc.html(r) : esc(r[cc.k] == null ? '' : r[cc.k])) + '</td>';
      }
      body += '</tr>';
    }
    return '<div class="tbl-wrap"><table class="tbl" data-t="' + tidx + '">' + head + '<tbody>' + body + '</tbody></table></div>' +
      (opt.foot ? '<div class="tbl-foot">' + opt.foot + '</div>' : '');
  }
  function bindTable(tableEl, cols, rows, opt) {
    tableEl.querySelectorAll('th[data-sort]').forEach(function (th) {
      th.addEventListener('click', function () {
        var k = th.getAttribute('data-sort');
        var cur = S.sort[opt.key] || { k: '', dir: 1 };
        var next = cur.k !== k ? { k: k, dir: 1 } : (cur.dir === 1 ? { k: k, dir: -1 } : { k: '', dir: 1 });
        S.sort[opt.key] = next;
        render();
      });
    });
    /* 값 필터 — 머리글 우클릭(PC). 폰은 길게 누르기가 브라우저 메뉴와 겹쳐 두지 않는다 */
    if (!isMobile()) {
      tableEl.querySelectorAll('th[data-fil]').forEach(function (th) {
        th.addEventListener('contextmenu', function (e) {
          e.preventDefault();
          openValueFilter(th, tableEl, opt);
        });
      });
    }
    if (opt.onRow) {
      tableEl.querySelectorAll('tr[data-row]').forEach(function (tr) {
        tr.classList.add('click');
        tr.addEventListener('click', function (e) {
          if (e.target.closest && e.target.closest('[data-act]')) return;
          opt.onRow(rows[Number(tr.getAttribute('data-row'))]);
        });
      });
    }
  }
  /* 머리글 우클릭 → 그 열의 값 목록에서 고른 값만 보기 */
  function openValueFilter(th, tableEl, opt) {
    var key = opt.key, col = th.getAttribute('data-fil');
    var meta = null;
    for (var t = 0; t < TABLES.length; t++) if (TABLES[t].opt === opt) meta = TABLES[t];
    var rows = (meta && meta.all) || [];
    var box = [], seen = {};
    for (var i = 0; i < rows.length; i++) {
      if (!rows[i] || rows[i]._band) continue;
      var v = rows[i][col]; if (v === null || v === undefined) v = '';
      v = String(v);
      if (seen[v]) continue;
      seen[v] = 1; box.push(v);
    }
    box.sort(function (a, b) {
      var an = Number(a), bn = Number(b);
      if (isFinite(an) && isFinite(bn) && a !== '' && b !== '') return an - bn;
      return a.localeCompare(b, 'ko');
    });
    var colDef = null;
    for (var c2 = 0; meta && c2 < meta.cols.length; c2++) if (meta.cols[c2] && meta.cols[c2].k === col) colDef = meta.cols[c2];
    function lab(v) { return (colDef && colDef.fl) ? colDef.fl(v) : (v === '' ? '(빈 값)' : v); }
    var cur = (TFILTER[key] && TFILTER[key][col]) || null;
    var pop = document.createElement('div');
    pop.className = 'filt-pop';
    var h = '<div class="fp-h">' + esc(th.textContent.replace('⏷', '').replace('▲', '').replace('▼', '')) + ' · 값 고르기</div>';
    h += '<label class="fp-row"><input type="checkbox" data-all="1"' + (!cur ? ' checked' : '') + '> 전체</label>';
    h += '<div class="fp-list">';
    box.slice(0, 60).forEach(function (v, i) {
      h += '<label class="fp-row"><input type="checkbox" data-v="' + i + '"' + ((!cur || cur.indexOf(v) >= 0) ? ' checked' : '') + '>' +
        esc(lab(v)) + '</label>';
    });
    h += '</div>';
    if (box.length > 60) h += '<div class="fp-more tiny muted">값이 많아 60개만 보여 줍니다 — 검색 칸을 쓰는 편이 빠릅니다.</div>';
    h += '<div class="fp-f"><button class="btn sm ghost" data-x="clear">필터 풀기</button><div class="spacer"></div><button class="btn sm primary" data-x="ok">적용</button></div>';
    pop.innerHTML = h;
    document.body.appendChild(pop);
    var r = th.getBoundingClientRect();
    pop.style.left = Math.max(8, Math.min(window.innerWidth - 260, r.left)) + 'px';
    pop.style.top = (r.bottom + 6) + 'px';
    var allCb = pop.querySelector('[data-all]');
    allCb.onchange = function () {
      var on = allCb.checked;
      pop.querySelectorAll('.fp-list input[data-v]').forEach(function (cb) { cb.checked = on; });
    };
    function closePop() { if (pop.parentNode) pop.parentNode.removeChild(pop); document.removeEventListener('mousedown', out); }
    function out(e) { if (!pop.contains(e.target)) closePop(); }
    setTimeout(function () { document.addEventListener('mousedown', out); }, 10);
    pop.querySelector('[data-x="clear"]').onclick = function () {
      if (TFILTER[key]) delete TFILTER[key][col];
      closePop(); render();
    };
    pop.querySelector('[data-x="ok"]').onclick = function () {
      var pick = [];
      pop.querySelectorAll('.fp-list input[data-v]').forEach(function (cb) {
        if (cb.checked) pick.push(box[Number(cb.getAttribute('data-v'))]);
      });
      TFILTER[key] = TFILTER[key] || {};
      if (!pick.length || pick.length === box.length) delete TFILTER[key][col];
      else TFILTER[key][col] = pick;
      closePop(); render();
    };
  }
  function bindTables(host) {
    host.querySelectorAll('table.tbl[data-t]').forEach(function (t) {
      var meta = TABLES[Number(t.getAttribute('data-t'))];
      if (meta) bindTable(t, meta.cols, meta.rows, meta.opt);
    });
  }
  function sortRows(rows, key, cols) {
    var so = S.sort[key]; if (!so || !so.k) return rows;
    var col = null, i;
    for (i = 0; i < cols.length; i++) if (cols[i] && cols[i].k === so.k) col = cols[i];
    var arr = rows.slice();
    arr.sort(function (a, b) {
      var av = col && col.sortVal ? col.sortVal(a) : a[so.k], bv = col && col.sortVal ? col.sortVal(b) : b[so.k];
      var an = Number(String(av).replace(/[,\s원kg]/g, '')), bn = Number(String(bv).replace(/[,\s원kg]/g, ''));
      var c;
      if (av !== '' && bv !== '' && isFinite(an) && isFinite(bn)) c = an - bn;
      else c = String(av == null ? '' : av).localeCompare(String(bv == null ? '' : bv), 'ko');
      return c * so.dir;
    });
    return arr;
  }

  /* ------------------------------ 메뉴 ------------------------------ */
  /* v2.5 — 4묶음 · 14줄(생산완료 제거). 묶음 안의 화면은 위 탭(GROUPS)으로 가른다.
     사용자는 [메뉴 편집]으로 순서·숨김·이름·시작 화면을 자기 계정·기기(localStorage)에만 저장한다. */
  /* v3.0 — 대분류 없이 5줄. 설정·이력만 사이드바 맨 아래 작은 줄로 둔다. */
  /* v3.2 — 4대 모듈 박스(원료육 · 완제품 · 부재료 · 부자재/기타) + 맨 위 대시보드 + 맨 아래 기초·관리.
     모듈마다 정확히 두 줄: 입출고 / 재고. (사용자 승인 5안 「모듈 박스형」) */
  function histCat() { try { return (S.hist && S.hist.cat) || 'all'; } catch (e) { return 'all'; } }
  function isHist(cat) { return S.view === 'history' && histCat() === cat; }
  function isStock(cat) { return S.view === 'stock' && (S.q.stock || '') === cat; }
  var NAV = [
    { g: '', items: [
      { id: 'dash', go: 'dash', t: '대시보드', ic: 'grid' }
    ] },
    { g: '원료육', mod: 1, ic: 'cube', cnt: 'raw', items: [
      { id: 'raw_io', go: 'history', arg: 'raw', t: '입출고', ic: 'in', on: function () { return isHist('raw'); } },
      { id: 'raw_stock', go: 'stock', arg: 'raw', t: '재고', ic: 'box',
        badge: function () { return expBadge(); }, on: function () { return isStock('raw'); } }
    ] },
    { g: '완제품', mod: 1, ic: 'box', cnt: 'fg', items: [
      { id: 'fg_io', go: 'history', arg: 'fg', t: '입출고', ic: 'in', on: function () { return isHist('fg'); } },
      { id: 'fg_stock', go: 'stock', arg: 'fg', t: '재고', ic: 'box', on: function () { return isStock('fg'); } }
    ] },
    { g: '부재료', mod: 1, ic: 'layers', cnt: 'mat', items: [
      { id: 'mat_io', go: 'history', arg: 'mat', t: '입출고', ic: 'in', on: function () { return isHist('mat'); } },
      { id: 'mat_stock', go: 'stock', arg: 'mat', t: '재고', ic: 'box', on: function () { return isStock('mat'); } }
    ] },
    { g: '부자재·기타', mod: 1, ic: 'layers', cnt: 'sub', items: [
      { id: 'sub_io', go: 'history', arg: 'sub', t: '입출고', ic: 'in', on: function () { return isHist('sub'); } },
      { id: 'sub_stock', go: 'stock', arg: 'sub', t: '재고', ic: 'box', on: function () { return isStock('sub'); } }
    ] },
    { g: '기초·관리', mod: 1, ic: 'tag', foot: 1, items: [
      { id: 'items', go: 'manage', arg: 'items', t: '품목', ic: 'tag',
        on: function () { return S.view === 'manage' && ['partners', 'audit'].indexOf(S.q.manage || 'items') < 0; } },
      { id: 'partners', go: 'manage', arg: 'partners', t: '거래처', ic: 'tag',
        on: function () { return S.view === 'manage' && S.q.manage === 'partners'; } },
      { id: 'settings', go: 'settings', t: '설정 · 이력', ic: 'gear',
        on: function () { return S.view === 'settings' || S.view === 'excel' || (S.view === 'manage' && S.q.manage === 'audit'); } }
    ] }
  ];
  /* 위 탭 — 재고의 네 분류 + 소비기한, 설정·이력의 두 화면 */
  var GROUPS = {
    stock: { title: '재고', tabs: [
      { t: '전체', go: 'stock', arg: 'all' },
      { t: '원료육', go: 'stock', arg: 'raw' },
      { t: '완제품', go: 'stock', arg: 'fg' },
      { t: '부재료', go: 'stock', arg: 'mat' },
      { t: '부자재·기타', go: 'stock', arg: 'sub' },
      { t: '소비기한 임박', go: 'expiry', arg: 'all', badge: function () { return expBadge(); }, bk: 'alert' }
    ] },
    tools: { title: '설정 · 이력', tabs: [
      { t: '설정', go: 'settings', base: true, sub: '메뉴 · 화면 · 열 · 계정' },
      { t: '변경이력', go: 'manage', arg: 'audit', sub: '재고 수정 · 정보 수정 기록' }
    ] }
  };
  var LAST = {};   /* 묶음별 마지막 탭 — 사이드바에서 다시 눌러도 보던 화면으로 */

  /* ------------------------- 개인 설정 (계정 이메일 × 기기 localStorage) ------------------------- */
  /* DB 스키마를 바꾸지 않는다. 남의 화면·계정에는 아무 영향이 없다. */
  var PREF_NS = 'mirs.v32.';   /* v3.2 — 모듈 박스 내비로 바뀌어 v3.0 저장분은 버리고 새로 시작한다 */
  var COLSPEC = {};   /* 표 키 → 컬럼 정의(마지막으로 그린 표). [열 설정] 창이 읽는다 */
  function devKind() { return isMobile() ? 'mobile' : 'pc'; }
  function prefBase() {
    var em = (S.user && S.user.email) ? String(S.user.email).toLowerCase() : 'guest';
    return PREF_NS + em + '.' + devKind() + '.';
  }
  function prefGet(part) {
    try {
      var raw = localStorage.getItem(prefBase() + part);
      if (!raw) return null;
      var o = JSON.parse(raw);
      return (o && typeof o === 'object') ? o : null;
    } catch (e) { return null; }
  }
  function prefSet(part, obj) {
    try { localStorage.setItem(prefBase() + part, JSON.stringify(obj)); return true; }
    catch (e) { toast('이 브라우저에 저장하지 못했습니다.', 'err'); return false; }
  }
  function prefDel(part) { try { localStorage.removeItem(prefBase() + part); } catch (e) { } }
  var NAVDEF = {};
  var MODMETA = {};
  (function () {
    for (var i = 0; i < NAV.length; i++) {
      if (NAV[i].mod) MODMETA[NAV[i].g] = NAV[i];
      for (var j = 0; j < NAV[i].items.length; j++) {
        var it = NAV[i].items[j]; it.group = NAV[i].g; NAVDEF[it.id] = it;
      }
    }
  })();
  function menuDefault() {
    var out = [], i, j;
    for (i = 0; i < NAV.length; i++) {
      var ids = [];
      for (j = 0; j < NAV[i].items.length; j++) ids.push(NAV[i].items[j].id);
      out.push({ g: NAV[i].g, items: ids });
    }
    return { v: 1, layout: out, hidden: [], labels: {}, home: 'dash' };
  }
  /* 저장된 편집 내용 + 기본값을 합친다 — 새 버전에서 늘어난 메뉴가 사라지지 않게 */
  /* v2.5 — 없어진 메뉴(생산완료 prod 등)가 저장본에 남아 있으면 오류 없이 걸러 내고,
     걸러 낸 게 있으면 정리된 내용을 그대로 다시 저장한다(옛 메뉴 설정 청소). */
  function menuPrefs() {
    var p = prefGet('menu'), d = menuDefault();
    if (!p) return d;
    var out = { v: 1, layout: [], hidden: [], labels: {}, home: p.home || 'dash' }, seen = {}, dropped = 0, i, k;
    (p.layout || []).forEach(function (gr) {
      if (!gr || !gr.items) return;
      var items = [];
      gr.items.forEach(function (id) {
        if (NAVDEF[id] && !seen[id]) { seen[id] = 1; items.push(id); }
        else if (!NAVDEF[id]) dropped++;
      });
      if (items.length) out.layout.push({ g: typeof gr.g === 'string' ? gr.g : '', items: items });
      else dropped++;
    });
    for (i = 0; i < NAV.length; i++) {
      var add = NAV[i].items.filter(function (x) { return !seen[x.id]; }).map(function (x) { return x.id; });
      if (!add.length) continue;
      var slot = null;
      for (k = 0; k < out.layout.length; k++) if (out.layout[k].g === NAV[i].g) { slot = out.layout[k]; break; }
      if (slot) slot.items = slot.items.concat(add);
      else out.layout.push({ g: NAV[i].g, items: add });
    }
    (p.hidden || []).forEach(function (x) { if (NAVDEF[x]) out.hidden.push(x); else dropped++; });
    Object.keys(p.labels || {}).forEach(function (k2) {
      if (NAVDEF[k2]) out.labels[k2] = String(p.labels[k2] || '');
      else dropped++;
    });
    if (!NAVDEF[out.home]) { out.home = 'dash'; dropped++; }
    if (dropped) { try { prefSet('menu', out); } catch (e) { } }
    return out;
  }
  function navLabel(it, P) {
    var c = P && P.labels ? P.labels[it.id] : '';
    return (c && String(c).trim()) ? String(c).trim() : it.t;
  }
  /* 대시보드 블록 — 화면 편집 */
  var DASH_BLOCKS = [
    { id: 'kpi', t: '오늘 입출고 · 보관 현황' },
    { id: 'cats', t: '4대 분류 재고 요약' },
    { id: 'warn', t: '경고등 (소비기한 · 안전재고)' },
    { id: 'feed', t: '최근 입력' }
  ];
  function dashBlockDef(id) {
    for (var i = 0; i < DASH_BLOCKS.length; i++) if (DASH_BLOCKS[i].id === id) return DASH_BLOCKS[i];
    return null;
  }
  function dashPrefs() {
    var def = { v: 1, order: DASH_BLOCKS.map(function (b) { return b.id; }), hidden: [] };
    var p = prefGet('dash');
    if (!p) return def;
    var order = [], seen = {};
    (p.order || []).forEach(function (id) { if (dashBlockDef(id) && !seen[id]) { seen[id] = 1; order.push(id); } });
    def.order.forEach(function (id) { if (!seen[id]) order.push(id); });
    return { v: 1, order: order, hidden: (p.hidden || []).filter(function (x) { return !!dashBlockDef(x); }) };
  }
  function moneyBadge(kind) {
    try {
      var b = ERP.accBalance(S.ACC);
      if (kind === 'pay') return b.payable ? short(b.payable) : '';
      return b.receivable ? short(b.receivable) : '';
    } catch (e) { return ''; }
  }
  var ICON = {
    grid: '<rect x="3.5" y="3.5" width="7" height="7" rx="2"/><rect x="13.5" y="3.5" width="7" height="7" rx="2"/><rect x="3.5" y="13.5" width="7" height="7" rx="2"/><rect x="13.5" y="13.5" width="7" height="7" rx="2"/>',
    chart: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    box: '<path d="M3.5 8.5 12 3.5l8.5 5v7L12 20.5l-8.5-5z"/><path d="M3.5 8.5 12 13.5l8.5-5M12 13.5v7"/>',
    cube: '<path d="M12 3.2 20 7.6v8.8L12 20.8 4 16.4V7.6z"/><path d="M4 7.6 12 12l8-4.4M12 12v8.8"/>',
    layers: '<path d="m12 3.5 8.5 4.6L12 12.7 3.5 8.1z"/><path d="m3.5 12.6 8.5 4.6 8.5-4.6"/><path d="m3.5 16.8 8.5 4.6 8.5-4.6"/>',
    'in': '<path d="M12 3.5v11M7.5 10 12 14.5 16.5 10"/><path d="M4.5 20.5h15"/>',
    out: '<path d="M12 20.5v-11M7.5 14 12 9.5 16.5 14"/><path d="M4.5 3.5h15"/>',
    /* 입출고 — 들어옴과 나감을 한 아이콘에. 메뉴 시트와 아래 탭 바가 같은 것을 쓴다 (v3.5.4) */
    io: '<path d="M8.2 20.2V3.8M4.6 7.4 8.2 3.8l3.6 3.6"/><path d="M15.8 3.8v16.4M12.2 16.6l3.6 3.6 3.6-3.6"/>',
    thermo: '<path d="M10 13.5V5.5a2 2 0 1 1 4 0v8a4 4 0 1 1-4 0z"/><path d="M12 9v6.5"/>',
    make: '<path d="M4 19.5V9l5 3.5V9l5 3.5V6h6v13.5z"/>',
    doc: '<path d="M6 3.5h8l4 4v13H6z"/><path d="M14 3.5v4h4M9 12h6M9 16h6"/>',
    trace: '<circle cx="12" cy="5" r="2.2"/><circle cx="5.5" cy="18.5" r="2.2"/><circle cx="18.5" cy="18.5" r="2.2"/><path d="M12 7.2v4.3M12 11.5 6.8 16.5M12 11.5l5.2 5"/>',
    tag: '<path d="M11 3.5H4.5v6.5L13 19l6.5-6.5z"/><circle cx="7.5" cy="7.5" r="1.2"/>',
    clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    xls: '<path d="M6 3.5h8l4 4v13H6z"/><path d="M14 3.5v4h4"/><path d="m9.5 12 5 5M14.5 12l-5 5"/>',
    gear: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.9.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.9l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.9.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.9-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.9V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
    trend: '<path d="M3.5 17.5 9 11l4 3.5 7.5-8.5"/><path d="M16.5 6h4v4"/>',
    shield: '<path d="M12 3.5 19.5 6v6.2c0 4.3-3.1 7.5-7.5 8.8-4.4-1.3-7.5-4.5-7.5-8.8V6z"/><path d="m9 12 2.2 2.2L15.5 10"/>'
  };
  function icon(k) { return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">' + (ICON[k] || '') + '</svg>'; }
  /* 사이드바 배지 — 미검수(최근 30일)·경과/임박 소비기한 */
  function qcBadge() {
    try {
      if (!window.App || !App.QC || !App.QC.ready) return '';
      var sm = App.QC.summary();
      if (sm.uninspectedRecent > 0) return '미검수 ' + sm.uninspectedRecent;
      if (sm.ncOpen > 0) return '부적합 ' + sm.ncOpen;
      return sm.uninspected ? String(sm.uninspected) : '';
    } catch (e) { return ''; }
  }
  function expBadge() {
    try {
      var n = 0;
      S.ST.lots.forEach(function (l) {
        if (l.fq + l.cq <= 0.004 || !l.e) return;
        var d = daysBetween(l.e, today());
        if (d !== null && d <= 7) n++;
      });
      S.FP.fpLots.forEach(function (l) {
        if (l.qty <= 0.0005 || !l.e) return;
        var d = daysBetween(l.e, today());
        if (d !== null && d <= 7) n++;
      });
      return n ? String(n) : '';
    } catch (e) { return ''; }
  }
  function navRowHTML(it, P, cls) {
    var on = it.on ? !!it.on() : (S.view === it.go && (!it.arg || (S.q[it.go] || '') === it.arg));
    var bd = '';
    try { bd = it.badge ? it.badge() : ''; } catch (e) { }
    return '<button type="button" class="' + (cls || 'mi') + (on ? ' on' : '') + '" data-go="' + it.go + '"' +
      (it.arg ? ' data-arg="' + esc(it.arg) + '"' : '') + '>' + icon(it.ic) + '<span>' + esc(navLabel(it, P)) + '</span>' +
      (bd ? '<b>' + esc(bd) + '</b>' : '') + '</button>';
  }
  function modCount(k) {
    try { var C = stockCats(), c = C[k]; return c && c.lots ? String(c.lots) : ''; } catch (e) { return ''; }
  }
  function navRender() {
    var host = $('navHost'); if (!host) return;
    var P = menuPrefs(), h = '', i, j;
    for (i = 0; i < P.layout.length; i++) {
      var gr = P.layout[i], ids = [];
      for (j = 0; j < gr.items.length; j++) {
        var id = gr.items[j];
        if (P.hidden.indexOf(id) >= 0 || !NAVDEF[id]) continue;
        ids.push(id);
      }
      var meta = MODMETA[gr.g];
      if (!meta) {
        if (!ids.length) continue;
        h += '<div class="nlabel">' + esc(gr.g || '모듈') + '</div>';
        for (j = 0; j < ids.length; j++) h += navRowHTML(NAVDEF[ids[j]], P, 'modrow');
        continue;
      }
      var inner = '';
      for (j = 0; j < ids.length; j++) inner += navRowHTML(NAVDEF[ids[j]], P, 'mi');
      if (!inner) continue;
      var cnt = meta.cnt ? modCount(meta.cnt) : '';
      h += '<div class="mod' + (meta.foot ? ' foot' : '') + '">' +
        '<div class="mh">' + icon(meta.ic) + '<span>' + esc(gr.g) + '</span>' +
        (cnt ? '<span class="mc">' + esc(cnt) + '로트</span>' : '') + '</div>' + inner + '</div>';
    }
    host.innerHTML = h;
  }
  /* 위 탭 — 지금 화면이 속한 묶음의 탭 줄 */
  function groupKeyOf(view, q) {
    if (view === 'stock' || view === 'expiry') return 'stock';
    if (view === 'manage') return q === 'audit' ? 'tools' : '';
    if (view === 'settings') return 'tools';
    return '';
  }
  function viewTabsHTML() {
    var q = S.q[S.view] || '';
    var gk = groupKeyOf(S.view, q);
    var G = GROUPS[gk];
    if (!G) return '';
    var h = '<div class="vtabs" role="tablist">';
    G.tabs.forEach(function (tb) {
      var on = S.view === tb.go && (tb.base || (tb.arg ? q === tb.arg : !q));
      var bd = '';
      try { bd = tb.badge ? (tb.badge() || '') : ''; } catch (e) { }
      h += '<button type="button" class="vtab' + (on ? ' on' : '') + '" data-go="' + tb.go + '"' +
        (tb.arg ? ' data-arg="' + esc(tb.arg) + '"' : '') + '>' + esc(tb.t) +
        (bd ? '<span class="vbadge' + (tb.bk === 'alert' ? ' alert' : '') + '">' + esc(bd) + '</span>' : '') + '</button>';
    });
    return h + '</div>';
  }
  function tabRender() {
    var tabs = $('tabbar'); if (!tabs) return;
    var v = S.view, q = S.q[v] || '';
    tabs.querySelectorAll('button').forEach(function (b) {
      var g = b.getAttribute('data-go');
      var on;
      if (g === 'dash') on = v === 'dash';
      else if (g === 'stock') on = (v === 'stock' || v === 'expiry');
      else if (g === 'history') on = v === 'history';
      else if (g === 'manage') on = v === 'manage' && q !== 'partners';
      else on = ['more', 'settings'].indexOf(v) >= 0 || (v === 'manage' && q === 'partners') || v === 'excel';
      b.classList.toggle('on', on);
    });
    var st = $('sideTools');
    if (st) st.classList.toggle('on', v === 'settings' || v === 'excel' || (v === 'manage' && q === 'audit'));
  }

  /* ------------------------------ 개인 설정 창 (메뉴 · 화면 · 열) ------------------------------ */
  var COLKEYS = [
    ['stkRaw', '재고 · 원료육'], ['stkFp', '재고 · 완제품/부재료/부자재'], ['stkAll', '재고 · 전체'],
    ['history', '입출고'], ['items', '품목']
  ];
  function colKeyLabel(k) {
    for (var i = 0; i < COLKEYS.length; i++) if (COLKEYS[i][0] === k) return COLKEYS[i][1];
    return k;
  }
  function prefWho() {
    return '이 계정(<b>' + esc(S.user.email || '') + '</b>) · 이 기기(' + (devKind() === 'pc' ? 'PC' : '폰') + ')에만 저장됩니다.';
  }
  function moveIn(arr, i, d) {
    var j = i + d;
    if (i < 0 || j < 0 || i >= arr.length || j >= arr.length) return false;
    var t = arr[i]; arr[i] = arr[j]; arr[j] = t; return true;
  }

  /* 메뉴 편집 — 묶음·메뉴 순서, 보이기/숨기기, 표시 이름, 시작 화면 */
  function menuSheet() {
    var h = openSheet({
      title: '메뉴 편집', sub: '순서 · 숨김 · 이름 · 시작 화면', size: 'wide',
      body: '<p class="hint" style="margin:0 0 10px">' + prefWho() + ' 다른 사람 화면은 바뀌지 않습니다.</p>' +
        '<label class="field" style="margin-bottom:12px"><span>시작 화면 — 로그인하면 처음 열리는 화면</span><select class="inp" id="meHome"></select></label>' +
        '<div id="meList"></div>',
      footer: '<button class="btn ghost" data-x="reset">기본값으로 되돌리기</button><div class="spacer"></div>' +
        '<button class="btn primary" data-x="ok">완료</button>',
      mount: function (box, sh) {
        function draw() {
          var P = menuPrefs(), hh = '';
          P.layout.forEach(function (gr, gi) {
            hh += '<div class="me-g"><div class="me-gh"><b>' + esc(gr.g || '맨 위') + '</b><span class="spacer"></span>' +
              '<button class="btn sm ghost" type="button" data-me="gup" data-g="' + gi + '"' + (gi === 0 ? ' disabled' : '') + ' aria-label="묶음 위로">↑</button>' +
              '<button class="btn sm ghost" type="button" data-me="gdn" data-g="' + gi + '"' + (gi === P.layout.length - 1 ? ' disabled' : '') + ' aria-label="묶음 아래로">↓</button></div>';
            if (!gr.items.length) hh += '<p class="hint" style="margin:2px 4px 8px">메뉴가 없습니다.</p>';
            gr.items.forEach(function (id, ii) {
              var it = NAVDEF[id]; if (!it) return;
              var hid = P.hidden.indexOf(id) >= 0;
              hh += '<div class="me-r' + (hid ? ' me-off' : '') + '">' +
                '<button class="btn sm ghost me-mv" type="button" data-me="up" data-g="' + gi + '" data-i="' + ii + '"' + (ii === 0 ? ' disabled' : '') + ' aria-label="위로">↑</button>' +
                '<button class="btn sm ghost me-mv" type="button" data-me="dn" data-g="' + gi + '" data-i="' + ii + '"' + (ii === gr.items.length - 1 ? ' disabled' : '') + ' aria-label="아래로">↓</button>' +
                '<input class="inp me-nm" data-me="name" data-id="' + id + '" value="' + esc(P.labels[id] || '') + '" placeholder="' + esc(it.t) + '" aria-label="표시 이름">' +
                '<label class="me-tg"><input type="checkbox" data-me="show" data-id="' + id + '"' + (hid ? '' : ' checked') + '> 보이기</label></div>';
            });
            hh += '</div>';
          });
          box.querySelector('#meList').innerHTML = hh;
          box.querySelector('#meHome').innerHTML = homeOptions(menuPrefs());
        }
        function save(p) { prefSet('menu', p); navRender(); }
        box.addEventListener('click', function (e) {
          var b = e.target.closest ? e.target.closest('[data-me]') : null;
          if (!b || b.tagName !== 'BUTTON') return;
          var what = b.getAttribute('data-me'), P = menuPrefs();
          if (what === 'gup' || what === 'gdn') moveIn(P.layout, Number(b.getAttribute('data-g')), what === 'gup' ? -1 : 1);
          else if (what === 'up' || what === 'dn') {
            var gr = P.layout[Number(b.getAttribute('data-g'))];
            if (gr) moveIn(gr.items, Number(b.getAttribute('data-i')), what === 'up' ? -1 : 1);
          } else return;
          save(P); draw();
        });
        box.addEventListener('change', function (e) {
          var el = e.target;
          if (!el || !el.getAttribute) return;
          var what = el.getAttribute('data-me');
          if (what === 'show') {
            var P = menuPrefs(), id = el.getAttribute('data-id'), k = P.hidden.indexOf(id);
            if (el.checked && k >= 0) P.hidden.splice(k, 1);
            else if (!el.checked && k < 0) P.hidden.push(id);
            /* 시작 화면이 숨겨지면 대시보드로 */
            if (P.hidden.indexOf(P.home) >= 0) P.home = 'dash';
            save(P); draw();
          } else if (el.id === 'meHome') {
            var P2 = menuPrefs(); P2.home = el.value || 'dash'; save(P2);
          }
        });
        box.addEventListener('input', function (e) {
          var el = e.target;
          if (!el || el.getAttribute('data-me') !== 'name') return;
          var P = menuPrefs(), id = el.getAttribute('data-id'), v = String(el.value || '').trim();
          if (v) P.labels[id] = v; else delete P.labels[id];
          prefSet('menu', P); navRender();
        });
        box.querySelector('[data-x="reset"]').onclick = function () {
          prefDel('menu'); navRender(); draw(); toast('기본 메뉴로 돌아갔습니다.', 'ok');
        };
        box.querySelector('[data-x="ok"]').onclick = sh.close;
        draw();
      }
    });
    return h;
  }
  function homeOptions(P) {
    var h = '';
    P.layout.forEach(function (gr) {
      gr.items.forEach(function (id) {
        if (P.hidden.indexOf(id) >= 0) return;
        var it = NAVDEF[id]; if (!it) return;
        h += '<option value="' + id + '"' + (P.home === id ? ' selected' : '') + '>' +
          esc((gr.g ? gr.g + ' · ' : '') + navLabel(it, P)) + '</option>';
      });
    });
    if (!h) h = '<option value="dash">대시보드</option>';
    return h;
  }

  /* 대시보드 화면 편집 — 블록 보이기/숨기기 + 순서 */
  function dashSheet() {
    var h = openSheet({
      title: '화면 편집', sub: '대시보드 블록', size: 'narrow',
      body: '<p class="hint" style="margin:0 0 10px">' + prefWho() + '</p><div id="dashList"></div>',
      footer: '<button class="btn ghost" data-x="reset">기본값으로 되돌리기</button><div class="spacer"></div>' +
        '<button class="btn primary" data-x="ok">완료</button>',
      mount: function (box, sh) {
        function draw() {
          var D = dashPrefs(), hh = '';
          D.order.forEach(function (id, i) {
            var b = dashBlockDef(id); if (!b) return;
            var hid = D.hidden.indexOf(id) >= 0;
            hh += '<div class="me-r' + (hid ? ' me-off' : '') + '">' +
              '<button class="btn sm ghost me-mv" type="button" data-de="up" data-i="' + i + '"' + (i === 0 ? ' disabled' : '') + ' aria-label="위로">↑</button>' +
              '<button class="btn sm ghost me-mv" type="button" data-de="dn" data-i="' + i + '"' + (i === D.order.length - 1 ? ' disabled' : '') + ' aria-label="아래로">↓</button>' +
              '<span class="me-nm" style="padding:7px 9px">' + esc(b.t) + '</span>' +
              '<label class="me-tg"><input type="checkbox" data-de="show" data-id="' + id + '"' + (hid ? '' : ' checked') + '> 보이기</label></div>';
          });
          box.querySelector('#dashList').innerHTML = hh;
        }
        function save(D) { prefSet('dash', D); render(); }
        box.addEventListener('click', function (e) {
          var b = e.target.closest ? e.target.closest('[data-de]') : null;
          if (!b || b.tagName !== 'BUTTON') return;
          var what = b.getAttribute('data-de'), D = dashPrefs();
          if (what !== 'up' && what !== 'dn') return;
          if (moveIn(D.order, Number(b.getAttribute('data-i')), what === 'up' ? -1 : 1)) { save(D); draw(); }
        });
        box.addEventListener('change', function (e) {
          var el = e.target;
          if (!el || el.getAttribute('data-de') !== 'show') return;
          var D = dashPrefs(), id = el.getAttribute('data-id'), k = D.hidden.indexOf(id);
          if (el.checked && k >= 0) D.hidden.splice(k, 1);
          else if (!el.checked && k < 0) D.hidden.push(id);
          save(D); draw();
        });
        box.querySelector('[data-x="reset"]').onclick = function () {
          prefDel('dash'); render(); draw(); toast('기본 화면으로 돌아갔습니다.', 'ok');
        };
        box.querySelector('[data-x="ok"]').onclick = sh.close;
        draw();
      }
    });
    return h;
  }

  /* 열 설정 — 표 컬럼 보이기/숨기기 */
  function colSheet(key) {
    var spec = COLSPEC[key] || [];
    if (!spec.length) {
      openSheet({
        title: '열 설정', sub: colKeyLabel(key), size: 'narrow',
        body: '<p class="hint">이 화면은 폰에서 카드로 보여 줍니다. 열 설정은 PC 화면의 표에 적용됩니다 — PC에서 그 표를 연 뒤 다시 열어 주세요.</p>'
      });
      return;
    }
    var h = openSheet({
      title: '열 설정', sub: colKeyLabel(key) + ' · 표 컬럼', size: 'narrow',
      body: '<p class="hint" style="margin:0 0 10px">' + prefWho() + ' 머리글 우클릭 값 필터와 함께 쓸 수 있습니다.</p><div id="colList"></div>',
      footer: '<button class="btn ghost" data-x="reset">기본값으로 되돌리기</button><div class="spacer"></div>' +
        '<button class="btn primary" data-x="ok">완료</button>',
      mount: function (box, sh) {
        function draw() {
          var hid = colHidden(key), hh = '';
          spec.forEach(function (c) {
            if (!c.t) return;
            var off = hid.indexOf(c.k) >= 0;
            hh += '<label class="me-r me-tg" style="justify-content:flex-start;gap:10px">' +
              '<input type="checkbox" data-cx="' + esc(c.k) + '"' + (off ? '' : ' checked') + '> ' + esc(c.t) + '</label>';
          });
          box.querySelector('#colList').innerHTML = hh || '<p class="hint">숨길 수 있는 컬럼이 없습니다.</p>';
        }
        box.addEventListener('change', function (e) {
          var el = e.target;
          if (!el || !el.getAttribute('data-cx')) return;
          var p = prefGet('cols') || {}, hid = (p[key] || []).slice(), kk = el.getAttribute('data-cx');
          var idx = hid.indexOf(kk);
          if (el.checked && idx >= 0) hid.splice(idx, 1);
          else if (!el.checked && idx < 0) {
            if (hid.length + 1 >= spec.filter(function (c) { return !!c.t; }).length) { toast('컬럼을 하나는 남겨야 합니다.', 'err'); el.checked = true; return; }
            hid.push(kk);
          }
          if (hid.length) p[key] = hid; else delete p[key];
          prefSet('cols', p); render();
        });
        box.querySelector('[data-x="reset"]').onclick = function () {
          var p = prefGet('cols') || {}; delete p[key]; prefSet('cols', p); render(); draw(); toast('기본 컬럼으로 돌아갔습니다.', 'ok');
        };
        box.querySelector('[data-x="ok"]').onclick = sh.close;
        draw();
      }
    });
    return h;
  }
  /* 폰 [더보기]에서 여는 열 설정 — 표를 고른다 */
  function colPickSheet() {
    var keys = COLKEYS.map(function (x) { return x; });    var h = openSheet({
      title: '열 설정', sub: '표 고르기', size: 'narrow',
      body: '<p class="hint" style="margin:0 0 10px">' + prefWho() + '</p><div class="pick-list">' +
        keys.map(function (x) {
          var hid = colHidden(x[0]).length;
          return '<button class="pick-row" type="button" data-ck="' + esc(x[0]) + '"><span class="pr-n">' + esc(x[1]) + '</span>' +
            '<span class="pr-s">' + (hid ? '숨긴 열 ' + hid + '개' : '기본') + '</span></button>';
        }).join('') + '</div>',
      mount: function (box, sh) {
        box.addEventListener('click', function (e) {
          var b = e.target.closest ? e.target.closest('[data-ck]') : null;
          if (!b) return;
          sh.close(); colSheet(b.getAttribute('data-ck'));
        });
      }
    });
    return h;
  }
  /* ------------------------------ 라우터 ------------------------------ */
  var INPUT_T = {
    'in': ['입고', '사는 물건이 들어옵니다 — 매입·미지급 자동'],
    thaw: ['해동 · 이동', '냉동 ↔ 냉장 · 보관 위치 옮기기'],
    out: ['출고', '판매 · 현장투입 · 택배를 나눠서'],
  };
  /* 묶음 화면은 탭 이름을 인자로 가지므로 빈 인자를 기본 탭으로 채운다 */
  function defArg(view, q) {
    q = q || '';
    if (view === 'input') return (q === 'thaw' || q === 'out') ? q : 'in';
    if (view === 'stock') return ['all', 'fg', 'mat', 'sub'].indexOf(q) >= 0 ? q : 'raw';
    if (view === 'settle') return (q === 'pay' || q === 'voucher') ? q : 'recv';
    if (view === 'manage') return (q === 'partners' || q === 'audit') ? q : 'items';
    if (view === 'qc') return q || 'status';
    if (view === 'expiry') return q || 'all';
    if (view === 'excel') return q === 'export' ? 'export' : 'import';
    if (view === 'margin') return q || 'item';
    return q;
  }
  /* 줄마다 제목이 다른 화면 — 위 탭 없이 사이드바가 나누는 곳 */
  var PAGE_TITLES = {
    'manage/items': ['품목', '품목 등록 · 수정 · 사용/미사용'],
    'manage/partners': ['거래처', '거래처 등록 · 수정 · 사용/미사용']
  };
  function titleOf(view, q) {
    if (view === 'input') return INPUT_T[q || 'in'] || TITLES.input;
    /* v4.0.3 — 소비기한 임박은 「재고」 묶음 탭이지만 제목은 자기 이름을 쓴다
       (전에는 groupKeyOf('expiry') → GROUPS.stock.title = '재고' 로 떨어졌다) */
    if (view === 'expiry') return TITLES.expiry;
    if (view === 'settle') return PAGE_TITLES['settle/' + (q === 'pay' ? 'pay' : (q === 'voucher' ? 'voucher' : 'recv'))];
    if (view === 'manage' && q === 'audit') return ['변경이력', '누가 무엇을 바꿨나'];
    if (view === 'manage' && q !== 'audit') return PAGE_TITLES['manage/' + (q === 'partners' ? 'partners' : 'items')];
    /* v3.2 — 사이드바 모듈에서 열면 그 분류 이름이 부제에 붙는다 */
    if (view === 'history') {
      var hn = { raw: '원료육', fg: '완제품', mat: '부재료', sub: '부자재·기타' }[q];
      return ['입출고', hn ? (hn + ' 입출고 — 입고 · 해동·이동 · 출고') : '전체 창고 입출고 — 입고 · 해동·이동 · 출고'];
    }
    if (view === 'stock') {
      var sn = { all: '전체', raw: '원료육', fg: '완제품', mat: '부재료', sub: '부자재·기타' }[q];
      return ['재고', (sn || '원료육') + ' — 품목 · 로트 · 소비기한'];
    }
    var gk = groupKeyOf(view, q);
    if (gk && GROUPS[gk]) {
      var G = GROUPS[gk], sub = (TITLES[view] || ['', ''])[1] || '', title = G.title;
      for (var i = 0; i < G.tabs.length; i++) {
        var tb = G.tabs[i];
        if (tb.go !== view) continue;
        if (!(tb.base || (tb.arg ? q === tb.arg : !q))) continue;
        if (tb.pt) title = tb.pt;
        if (tb.sub) sub = tb.sub;
        break;
      }
      return [title, sub];
    }
    return TITLES[view] || [view, ''];
  }
  /* v3.0 — 화면은 5줄 + 설정·이력 + 입력/엑셀만. 옛 주소(#/settle · #/qc · #/track · #/margin)는 대시보드로 */
  var VIEW_OK = { dash: 1, history: 1, stock: 1, expiry: 1, manage: 1, settings: 1, excel: 1, more: 1, input: 1 };
  function go(view, q, opt) {
    if (!VIEWS[view] || !VIEW_OK[view]) view = 'dash';
    q = defArg(view, q);
    S.view = view; S.q[view] = q || '';
    var gk = groupKeyOf(view, q); if (gk) LAST[gk] = { v: view, q: q || '' };
    document.body.classList.remove('drawer');
    try { history.replaceState(null, '', '#/' + view + (q ? '/' + q : '')); } catch (e) { }
    var t = titleOf(view, q);
    $('pageTitle').textContent = t[0];
    $('pageSub').textContent = t[1];
    navRender(); tabRender(); render();
    try { $('page').scrollTop = 0; window.scrollTo(0, 0); } catch (e) { }
    if (opt && opt.keepScroll) { }
  }
  function render() {
    if (!S.booted) return;
    var host = $('page'); if (!host) return;
    var fn = VIEWS[S.view] || VIEWS.dash;
    var html = '';
    TABLES = [];
    try {
      html = viewTabsHTML();
      html += fn(S.q[S.view]) || '';
    } catch (e) { console.error(e); html = '<div class="empty"><b>화면을 그리지 못했습니다</b>' + esc(e.message || '') + '</div>'; }
    host.innerHTML = html;
    bindDates(host);
    try { bindTables(host); } catch (e) { console.error(e); }
    try { if (VIEWS[S.view + ':bind']) VIEWS[S.view + ':bind'](host); } catch (e) { console.error(e); }
    navRender(); tabRender();
  }
  function bindGlobal(host) {
    host.addEventListener('click', function (e) {
      var nav = e.target.closest ? e.target.closest('[data-go]') : null;
      if (nav) { go(nav.getAttribute('data-go'), nav.getAttribute('data-arg') || ''); return; }
      var act = e.target.closest ? e.target.closest('[data-act]') : null;
      if (act) { var f = ACTS[act.getAttribute('data-act')]; if (f) { e.preventDefault(); f(act.getAttribute('data-v'), act); } }
    });
  }
  var ACTS = {};
  function act(name, fn) { ACTS[name] = fn; }

  /* ------------------------------ 데이터 ------------------------------ */
  function applyData(m, v4, aud) {
    S.raw.lots = m.lots || []; S.raw.logs = m.logs || [];
    S.ST = ERP.stateFrom(S.raw.lots, S.raw.logs);
    S.FP = ERP.fpStateFrom((v4 && v4.fps) || [], (v4 && v4.fpLogs) || [], (v4 && v4.fpLots) || []);
    S.ACC = ERP.accStateFrom((v4 && v4.vouchers) || [], (v4 && v4.payments) || [], (v4 && v4.expenses) || []);
    S.audit = aud || { ok: false, rows: [] };
    S.loadedAt = Date.now();
    var b = ERP.accBalance(S.ACC);
    S.bal = b;
  }
  var loadingPromise = null;
  function load(opt) {
    opt = opt || {};
    if (loadingPromise && !opt.force) return loadingPromise;
    S.loading = true;
    setLive('불러오는 중', false);
    loadingPromise = Promise.all([
      SB.db.loadAll(),
      SB.db.loadAllV4(),
      SB.db.auditLoad(opt.auditLimit || 800)
    ]).then(function (r) {
      applyData(r[0], r[1], r[2]);
      S.booted = true; S.loading = false;
      setLive('실시간', true);
      render();
      if (!S.started) { S.started = true; openStart(); }
      /* QC 기록은 따로 읽는다 — 표가 없으면 이 브라우저 저장으로 떨어진다 */
      try {
        if (window.App && App.QC && App.QC.load) {
          App.QC.load().then(function () {
            navRender();
            if (['qc', 'stock', 'expiry', 'dash'].indexOf(S.view) >= 0) render();
          });
        }
      } catch (e) { }
      return true;
    }, function (e) {
      S.loading = false; setLive('연결 끊김', false);
      toast('자료를 불러오지 못했습니다. ' + (e && e.message ? e.message : ''), 'err', 6000);
      return false;
    }).then(function (x) { loadingPromise = null; return x; });
    return loadingPromise;
  }
  function setLive(txt, ok) {
    var d = $('liveDot'); if (!d) return;
    d.textContent = txt; d.className = 'live' + (ok ? '' : ' off');
    var n = new Date(), p = function (v) { return ('0' + v).slice(-2); };
    if ($('sideSync')) $('sideSync').textContent = ok ? ('동기화 ' + p(n.getHours()) + ':' + p(n.getMinutes())) : '연결 끊김';
    var m = $('tsMeta');
    if (m && ok) {
      m.innerHTML = '최종 동기화 <b>' + p(n.getHours()) + ':' + p(n.getMinutes()) + '</b>' +
        (S.user && S.user.name ? ' · 작업자 <b>' + esc(S.user.name) + '</b>' : '');
    }
  }

  /* 처음 열 때 — 내가 정한 시작 화면(홈). 주소에 해시가 남아 있어도 홈을 먼저 연다
     (새로고침해도 늘 같은 자리에서 시작하게) */
  function openStart() {
    var P = menuPrefs(), home = P.home, it = NAVDEF[home];
    if (!it || P.hidden.indexOf(home) >= 0) {
      var first = null;
      P.layout.some(function (gr) {
        gr.items.some(function (id) { if (P.hidden.indexOf(id) < 0) { first = NAVDEF[id]; return true; } return false; });
        return !!first;
      });
      it = first || NAVDEF.dash;
    }
    if (it) go(it.go, it.arg || '');
  }

  /* ------------------------------ 로그인 ------------------------------ */
  function showApp() {
    $('loginView').classList.add('hidden');
    $('appView').classList.remove('hidden');
    var ses = SB.auth.session() || {};
    var email = ses.email || '';
    var name = ses.name || (email ? email.split('@')[0] : '사용자');
    S.user = { email: email, name: name };
    $('who') && ($('who').textContent = name);
    if ($('sideName')) $('sideName').textContent = name;
    if ($('sideMail')) $('sideMail').textContent = email;
    if ($('sideAvatar')) $('sideAvatar').textContent = firstChar(name);
    load({ force: true });
  }
  function loginInit() {
    var tab = 'in';
    document.querySelectorAll('.ltab').forEach(function (b) {
      b.addEventListener('click', function () {
        tab = b.getAttribute('data-ltab');
        document.querySelectorAll('.ltab').forEach(function (x) { x.classList.toggle('active', x === b); });
        $('liNameWrap').classList.toggle('hidden', tab !== 'up');
        $('btnLogin').textContent = tab === 'up' ? '계정 만들기' : '로그인';
        $('liPw').setAttribute('autocomplete', tab === 'up' ? 'new-password' : 'current-password');
      });
    });
    $('liEye').addEventListener('click', function () {
      var p = $('liPw'); p.type = p.type === 'password' ? 'text' : 'password';
      $('liEye').textContent = p.type === 'password' ? '보기' : '숨김';
    });
    $('loginForm').addEventListener('submit', function (e) {
      e.preventDefault();
      var email = $('liEmail').value.trim(), pw = $('liPw').value, msg = $('loginMsg');
      msg.className = 'lmsg';
      if (!email || email.indexOf('@') < 0) { msg.textContent = '이메일 주소를 정확히 입력해 주세요.'; return; }
      if (!pw) { msg.textContent = '비밀번호를 입력해 주세요.'; return; }
      $('btnLogin').disabled = true;
      var job = tab === 'up'
        ? SB.auth.signUp(email, pw, $('liName').value.trim())
        : SB.auth.signIn(email, pw);
      job.then(function (r) {
        $('btnLogin').disabled = false;
        if (tab === 'up' && r && r.confirm) {
          msg.className = 'lmsg ok';
          msg.textContent = '가입 요청을 보냈습니다. 메일 확인 후 로그인해 주세요.';
          return;
        }
        showApp();
      }, function (err) {
        $('btnLogin').disabled = false;
        msg.textContent = (err && err.message) ? err.message : '로그인하지 못했습니다.';
      });
    });
  }
  function logout() {
    confirmBox('로그아웃할까요?', '로그아웃', function () {
      SB.auth.signOut().then(function () { location.reload(); }, function () { location.reload(); });
    });
  }

  /* ------------------------------ 돈 계산 ------------------------------ */
  function voucherRows() { return S.ACC.vouchers || []; }
  function sum(arr, f) { var t = 0, i; for (i = 0; i < arr.length; i++) t += Number(f(arr[i]) || 0); return t; }
  function vouchersIn(from, to, type) {
    return voucherRows().filter(function (v) { return (!type || v.t === type) && inRange(v.d, from, to); });
  }
  /* 전표의 원가 — 연결된 입출고 줄의 로트 단가로 계산 (없으면 0) */
  function costOfVoucher(v) {
    if (!v || !v.src || !v.srcId) return null;
    var i;
    if (v.src === 'meat') {
      for (i = 0; i < S.ST.logs.length; i++) {
        var e = S.ST.logs[i];
        if (e.dbid === Number(v.srcId)) {
          var lot = lotOf(e);
          var price = (lot && lot.price) || e.price || 0;
          return Math.round(e.k * price);
        }
      }
      return null;
    }
    if (v.src === 'fp') {
      for (i = 0; i < S.FP.fpLogs.length; i++) {
        var g = S.FP.fpLogs[i];
        if (g.id === Number(v.srcId)) {
          var fl = null, j;
          for (j = 0; j < S.FP.fpLots.length; j++) if (S.FP.fpLots[j].id === g.lotId) fl = S.FP.fpLots[j];
          var ip = (fl && fl.inp) || g.inp || 0;
          return Math.round(g.q * ip);
        }
      }
      return null;
    }
    return null;
  }
  function lotOf(e) {
    if (!e || !e.lid) return null;
    for (var i = 0; i < S.ST.lots.length; i++) if (String(S.ST.lots[i].dbid) === String(e.lid)) return S.ST.lots[i];
    return null;
  }
  function lotById(id) {
    for (var i = 0; i < S.ST.lots.length; i++) if (Number(S.ST.lots[i].dbid) === Number(id)) return S.ST.lots[i];
    return null;
  }
  function fpLotById(id) {
    for (var i = 0; i < S.FP.fpLots.length; i++) if (Number(S.FP.fpLots[i].id) === Number(id)) return S.FP.fpLots[i];
    return null;
  }

  function monthMoney(ym) {
    var r = monthRange(ym);
    var buy = vouchersIn(r[0], r[1], 'purchase');
    var sale = vouchersIn(r[0], r[1], 'sale');
    var buyAmt = sum(buy, function (v) { return v.supply; });
    var saleAmt = sum(sale, function (v) { return v.supply; });
    var cogs = 0, linked = 0, noCost = 0;
    for (var i = 0; i < sale.length; i++) {
      var c = costOfVoucher(sale[i]);
      if (c !== null) { cogs += c; linked++; if (c === 0 && Number(sale[i].supply) > 0) noCost++; }
    }
    /* 현장 투입(생산투입) — 매출 0원, 원가로만 */
    var ps = ERP.prodSummary({ logs: S.ST.logs, fpLogs: S.FP.fpLogs }, r[0], r[1]);
    /* 재고자산 */
    var rawVal = 0, fpVal = 0;
    S.ST.lots.forEach(function (l) { rawVal += (l.fq + l.cq) * (l.price || 0); });
    S.FP.fpLots.forEach(function (l) { fpVal += l.qty * (l.inp || 0); });
    return {
      ym: ym, from: r[0], to: r[1],
      buy: Math.round(buyAmt), buyCnt: buy.length,
      sale: Math.round(saleAmt), saleCnt: sale.length,
      cogs: Math.round(cogs), linkedCnt: linked, noCost: noCost,
      margin: Math.round(saleAmt - cogs),
      marginPct: saleAmt > 0 ? Math.round((saleAmt - cogs) / saleAmt * 1000) / 10 : 0,
      prod: ps.total, prodMeat: ps.meat, prodFp: ps.fp, prodCnt: ps.cnt,
      stock: Math.round(rawVal + fpVal), rawStock: Math.round(rawVal), fpStock: Math.round(fpVal),
      vatBuy: Math.round(sum(buy, function (v) { return (v.total || 0) - (v.supply || 0); })),
      vatSale: Math.round(sum(sale, function (v) { return (v.total || 0) - (v.supply || 0); }))
    };
  }
  function monthsBack(n) {
    var out = [], ym = ymNow();
    for (var i = n - 1; i >= 0; i--) out.push(monthMoney(ymAdd(ym, -i)));
    return out;
  }

  /* 소비기한 경고 — 원료육 · 완제품 로트 */
  function expiryAlerts() {
    var t = today(), out = [];
    S.ST.lots.forEach(function (l) {
      var q = l.fq + l.cq;
      if (q <= 0.004 || !l.e) return;
      var d = daysBetween(l.e, t);
      if (d === null || d > 30) return;
      out.push({ kind: 'raw', id: l.dbid, n: l.n, q: q, unit: 'kg', e: l.e, d: d, v: l.v, wr: l.fq > 0 ? '냉동' : '냉장', price: l.price });
    });
    S.FP.fpLots.forEach(function (l) {
      if (l.qty <= 0.0005 || !l.e) return;
      var d = daysBetween(l.e, t);
      if (d === null || d > 30) return;
      out.push({ kind: 'fp', id: l.id, n: l.n, q: l.qty, unit: l.unit, e: l.e, d: d, v: l.sup, wr: '', price: l.inp });
    });
    out.sort(function (a, b) { return a.d - b.d; });
    return out;
  }

  /* 장기 미수금 · 미지급금 — 전표별 배분(수동 [[AL]] + FIFO)을 반영해 남은 금액을 센다 */
  var AL_RE = /\[\[AL:([\s\S]*?)\]\]/;
  function parseAlloc(note) {
    var m = AL_RE.exec(String(note || ''));
    if (!m) return null;
    try { return JSON.parse(m[1]); } catch (e) { return null; }
  }
  function cleanPayNote(note) { return String(note || '').replace(AL_RE, '').replace(/\s+/g, ' ').trim(); }
  /* 전표 id → 배분된 금액 / 거래처별 선수금(미배분 입금) */
  function allocMap(type) {
    var want = type === 'sale' ? 'sale' : 'purchase';
    var payType = type === 'sale' ? 'in' : 'out';
    var inv = {}, byPartner = {}, i, v, p;
    voucherRows().forEach(function (x) {
      if (x.t !== want) return;
      inv[x.id] = { v: x, alloc: 0 };
      if (!byPartner[x.partner]) byPartner[x.partner] = [];
      byPartner[x.partner].push(x);
    });
    Object.keys(byPartner).forEach(function (k) {
      byPartner[k].sort(function (a, b) { return a.d < b.d ? -1 : (a.d > b.d ? 1 : (a.id - b.id)); });
    });
    var pays = (S.ACC.payments || []).filter(function (x) { return x.t === payType; });
    pays.sort(function (a, b) { return a.d < b.d ? -1 : (a.d > b.d ? 1 : (a.id - b.id)); });
    var advances = {};
    pays.forEach(function (pay) {
      var left = Number(pay.amount || 0);
      var al = parseAlloc(pay.note);
      var keepAdv = false;
      if (al && al.v && al.v.length) {
        al.v.forEach(function (x) {
          var rec = inv[x.id];
          if (!rec || rec.v.partner !== pay.partner) return;
          var room = Number(rec.v.total || 0) - rec.alloc;
          var want2 = Math.max(0, Number(x.a) || 0);
          var a = Math.min(left, want2, room);
          if (a > 0.5) { rec.alloc += a; left -= a; }
        });
      }
      if (al && al.adv) keepAdv = true;   /* 남은 금액을 선수금으로 두기로 한 정산 */
      if (left > 0.5 && !keepAdv && byPartner[pay.partner]) {
        byPartner[pay.partner].forEach(function (x) {
          if (left <= 0.5) return;
          var rec = inv[x.id];
          var room = Number(rec.v.total || 0) - rec.alloc;
          if (room <= 0.5) return;
          var a = Math.min(left, room);
          rec.alloc += a; left -= a;
        });
      }
      advances[pay.partner] = (advances[pay.partner] || 0) + Math.max(0, left);
    });
    return { inv: inv, advances: advances, payType: payType };
  }
  function aging(type) {
    var m = allocMap(type);
    var byPartner = {}, order = [], t = today();
    Object.keys(m.inv).forEach(function (id) {
      var rec = m.inv[id], v = rec.v;
      var rest = Math.round((Number(v.total || 0) - rec.alloc) * 100) / 100;
      if (rest <= 0.5) return;
      if (!byPartner[v.partner]) { byPartner[v.partner] = { partner: v.partner, invoices: [], paid: 0 }; order.push(v.partner); }
      byPartner[v.partner].invoices.push({ id: v.id, d: v.d, total: rest, vtotal: Number(v.total || 0), alloc: rec.alloc, note: v.note, age: daysBetween(t, v.d) });
    });
    var out = [];
    order.forEach(function (k) {
      var L = byPartner[k];
      L.invoices.sort(function (a, b) { return a.d < b.d ? -1 : (a.d > b.d ? 1 : a.id - b.id); });
      var tot = 0, old = 0, rows = L.invoices;
      rows.forEach(function (r) { tot += r.total; if (r.age > 30) old += r.total; });
      if (tot > 0.5) out.push({ partner: k, total: Math.round(tot), old: Math.round(old), rows: rows, advance: Math.round(m.advances[k] || 0) });
    });
    out.sort(function (a, b) { return b.total - a.total; });
    return out;
  }

  /* 마진 분석 — 출고 줄 하나하나(원료육·완제품)에서 매출 - 로트원가 */
  function saleLines(from, to, opt) {
    opt = opt || {};
    var out = [], i, any = opt.includeStock;
    for (i = 0; i < S.ST.logs.length; i++) {
      var e = S.ST.logs[i];
      if (e.t !== 'out' || ERP.destKey(e.dt) === 'site') continue;
      if (!inRange(e.d, from, to)) continue;
      var lot = lotOf(e), cost = e.k * ((lot && lot.price) || e.price || 0);
      if (!(e.amt > 0) && !any) continue;
      out.push({
        d: e.d, kind: 'meat', name: e.n, partner: e.p || '(거래처 없음)', unit: 'kg',
        qty: e.k, rev: e.amt || 0, cost: Math.round(cost), margin: Math.round((e.amt || 0) - cost),
        id: e.dbid, lotId: e.lid, cat: '원료육', wx: e.note
      });
    }
    for (i = 0; i < S.FP.fpLogs.length; i++) {
      var g = S.FP.fpLogs[i];
      if (g.t !== 'OUT' || g.undone) continue;
      if (g.src === 'site' || (g.p || '').indexOf('현장') === 0) continue;
      if (!inRange(g.d, from, to)) continue;
      var fl = fpLotById(g.lotId), ip = (fl && fl.inp) || g.inp || 0;
      var c2 = g.q * ip;
      if (!(g.amt > 0) && !any) continue;
      out.push({
        d: g.d, kind: 'fp', name: g.n, partner: g.p || '(거래처 없음)', unit: g.unit,
        qty: g.q, rev: g.amt || 0, cost: Math.round(c2), margin: Math.round((g.amt || 0) - c2),
        id: g.id, lotId: g.lotId, cat: g.cat || '완제품', wx: g.note
      });
    }
    out.sort(function (a, b) { return a.d < b.d ? 1 : (a.d > b.d ? -1 : 0); });
    return out;
  }
  function groupMargin(lines, key) {
    var map = {}, order = [];
    lines.forEach(function (l) {
      var k = l[key] || '(없음)';
      if (!map[k]) { map[k] = { k: k, rev: 0, cost: 0, qty: 0, cnt: 0, last: '' }; order.push(k); }
      var m = map[k];
      m.rev += l.rev; m.cost += l.cost; m.qty += l.qty; m.cnt++;
      if (l.d > m.last) m.last = l.d;
    });
    return order.map(function (k) {
      var m = map[k];
      m.margin = Math.round(m.rev - m.cost);
      m.pct = m.rev > 0 ? Math.round(m.margin / m.rev * 1000) / 10 : 0;
      return m;
    }).sort(function (a, b) { return b.rev - a.rev; });
  }

  /* ------------------------------ LOT 계보 ------------------------------ */
  /* 생산완료 때 fp_logs.note 에 남기는 연결 블록 — 화면에는 보이지 않는다 */
  var PR_RE = /\[\[PR:([\s\S]*?)\]\]/;
  function parsePr(note) {
    var m = PR_RE.exec(String(note || ''));
    if (!m) return null;
    try { return JSON.parse(m[1]); } catch (e) { return null; }
  }
  function prNote(block, memo) {
    return '[[PR:' + JSON.stringify(block) + ']]' + (memo ? ' ' + memo : '');
  }
  function traceId(prefix, id, date) {
    var d = String(date || today()).replace(/-/g, '').slice(2);
    return prefix + '-' + d + '-' + String(id).padStart(3, '0');
  }
  /* 완제품 로트 하나의 계보 */
  function traceFp(lotId) {
    var lot = fpLotById(lotId);
    if (!lot) return null;
    var ins = S.FP.fpLogs.filter(function (g) { return g.lotId === Number(lotId) && g.t === 'IN' && !g.undone; });
    var pr = null, block = null, i;
    for (i = 0; i < ins.length; i++) { var b = parsePr(ins[i].note); if (b) { pr = ins[i]; block = b; break; } }
    var outs = S.FP.fpLogs.filter(function (g) { return g.lotId === Number(lotId) && g.t === 'OUT' && !g.undone; });
    var inputs = [];
    if (block && block.b) {
      block.b.forEach(function (x) {
        if (x.t === 'm') {
          var L = lotById(x.l);
          var inLogs = S.ST.logs.filter(function (e) { return e.t === 'in' && String(e.lid) === String(x.l) && e.d <= (pr ? pr.d : today()); });
          inLogs.sort(function (a, b2) { return a.d < b2.d ? -1 : 1; });
          var thaws = S.ST.logs.filter(function (e) { return e.t === 'thaw' && String(e.lid) === String(x.l) && e.d <= (pr ? pr.d : today()); });
          thaws.sort(function (a, b2) { return a.d < b2.d ? 1 : -1; });
          inputs.push({
            kind: 'meat', id: x.l, logId: x.lg, name: L ? L.n : x.n, kg: x.k, price: x.p,
            cost: Math.round((x.k || 0) * (x.p || 0)), unit: 'kg',
            lot: L, inLogs: inLogs, thaws: thaws
          });
        } else if (x.t === 'f') {
          var fl = null;
          for (var j = 0; j < S.FP.fpLots.length; j++) if (S.FP.fpLots[j].id === Number(x.l)) fl = S.FP.fpLots[j];
          inputs.push({
            kind: 'fp', id: x.l, logId: x.lg, name: x.n || (fl && fl.n) || x.c, qty: x.q,
            price: x.p, cost: Math.round((x.q || 0) * (x.p || 0)), unit: (fl && fl.unit) || '개',
            lot: fl, code: x.c, ins: S.FP.fpLogs.filter(function (g) { return g.lotId === Number(x.l) && g.t === 'IN' && !g.undone; })
          });
        }
      });
    }
    return { lot: lot, pr: pr, block: block, inputs: inputs, outs: outs, prId: pr ? traceId('PR', pr.id, pr.d) : '' };
  }
  /* 원료육 로트 하나의 계보 — 입고 → 해동 → 생산 사용 → 납품 */
  function traceRaw(lotId) {
    var lot = lotById(lotId);
    if (!lot) return null;
    var ins = S.ST.logs.filter(function (e) { return e.t === 'in' && e.lid === String(lot.dbid); });
    var thaws = S.ST.logs.filter(function (e) { return e.t === 'thaw' && e.lid === String(lot.dbid); });
    var outs = S.ST.logs.filter(function (e) { return e.t === 'out' && e.lid === String(lot.dbid); });
    var uses = [];
    S.FP.fpLogs.forEach(function (g) {
      var b = parsePr(g.note); if (!b || !b.b) return;
      b.b.forEach(function (x) {
        if (x.t === 'm' && String(x.l) === String(lot.dbid)) {
          uses.push({ log: g, kg: x.k, price: x.p, name: g.n, d: g.d, lotId: g.lotId });
        }
      });
    });
    ins.sort(function (a, b) { return a.d < b.d ? -1 : 1; });
    return { lot: lot, ins: ins, thaws: thaws, outs: outs, uses: uses };
  }

  /* ------------------------------ 화면: 대시보드 ------------------------------ */
  /* ========================= v3.0 대시보드 — 물류만 ========================= */
  /* 완제품 로트가 어느 분류(완제품 · 부재료 · 부자재)인지 — 품목의 세부분류를 core 의 규칙으로 옮긴다 */
  function fpGroupOfCode(code, cat) {
    var p = null, i;
    for (i = 0; i < S.FP.fps.length; i++) if (S.FP.fps[i].code === code) { p = S.FP.fps[i]; break; }
    var c = String((p && p.cat) || cat || '');
    /* core 의 규칙보다 먼저 — 「부재료」가 「부재」로 잡혀 부자재가 되지 않게 */
    if (/부재료/.test(c)) return 'mat';
    if (/부자재|포장|박스|라벨|용기|봉투|테이프|소모품|트레이|완충/.test(c)) return 'sub';
    var g = ERP.uniCatGroupOfName(c);
    if (g === 'sub' || g === 'etc') return 'sub';
    if (g === 'fg' || g === 'meat') return 'fg';
    return 'mat';      /* 소스 · 향신료 · 야채 · 부재료 */
  }
  function fpGroupOfLot(l) { return fpGroupOfCode(l.code, l.cat); }
  /* 안전재고 — 품목별로 직접 정한다(이 계정·이 기기에만 저장). 정하지 않은 품목은 경고하지 않는다. */
  function safetyStore() { var p = prefGet('safety'); return (p && p.q) ? p : { v: 1, q: {} }; }
  function safetyOf(key) { var v = safetyStore().q[key]; return v == null ? 0 : (Number(v) || 0); }
  function safetySet(key, val) {
    var st = safetyStore();
    if (val == null || val === '' || !(Number(val) > 0)) delete st.q[key]; else st.q[key] = Number(val);
    prefSet('safety', st);
  }
  function stockKeys() {
    var o = {};
    S.ST.lots.forEach(function (l) {
      var q = l.fq + l.cq; if (q <= 0.004) return;
      var k = 'm:' + l.n;
      if (!o[k]) o[k] = { key: k, kind: 'raw', n: l.n, q: 0, unit: 'kg', code: '' };
      o[k].q += q;
    });
    S.FP.fpLots.forEach(function (l) {
      if (l.qty <= 0.0005) return;
      var k = 'f:' + l.code;
      if (!o[k]) o[k] = { key: k, kind: 'fp', n: l.n, q: 0, unit: l.unit || '개', code: l.code };
      o[k].q += l.qty;
    });
    return o;
  }
  function safetyLowList() {
    var m = safetyStore().q, keys = stockKeys(), out = [];
    Object.keys(m).forEach(function (k) {
      var min = Number(m[k]) || 0; if (!(min > 0)) return;
      var it = keys[k] || { key: k, n: k.slice(2), q: 0, unit: k.charAt(0) === 'm' ? 'kg' : '개', kind: k.charAt(0) === 'm' ? 'raw' : 'fp' };
      if (it.q < min) out.push({ key: k, n: it.n, q: it.q, min: min, unit: it.unit, kind: it.kind });
    });
    return out.sort(function (a, b) { return (a.q / a.min) - (b.q / b.min); });
  }
  function stockCats() {
    var c = {
      raw: { q: 0, items: {}, lots: 0 }, fg: { q: 0, items: {}, lots: 0, units: {} },
      mat: { q: 0, items: {}, lots: 0, units: {} }, sub: { q: 0, items: {}, lots: 0, units: {} }
    };
    S.ST.lots.forEach(function (l) {
      var q = l.fq + l.cq; if (q <= 0.004) return;
      c.raw.q += q; c.raw.items[l.n] = 1; c.raw.lots++;
    });
    S.FP.fpLots.forEach(function (l) {
      if (l.qty <= 0.0005) return;
      var g = fpGroupOfLot(l);
      if (!c[g]) return;
      c[g].q += l.qty; c[g].items[l.code] = 1; c[g].lots++;
      c[g].units[l.unit || '개'] = (c[g].units[l.unit || '개'] || 0) + l.qty;
    });
    return c;
  }
  function unitMix(units) {
    return Object.keys(units || {}).sort(function (a, b) { return units[b] - units[a]; }).slice(0, 2)
      .map(function (u) { return nf(units[u], 2).replace(/\.?0+$/, '') + u; }).join(' · ');
  }
  function catSub(c) {
    var n = Object.keys(c.items).length;
    if (!n) return '재고 없음';
    var mix = unitMix(c.units);
    return '품목 · ' + (mix ? mix + ' · ' : '') + c.lots + '로트';
  }
  function catKpi(label, v, sub, act, arg) {
    return '<div class="kpi cat-kpi"' + (act ? ' data-act="' + act + '"' + (arg ? ' data-v="' + esc(arg) + '"' : '') : '') + '>' +
      '<div class="k-lbl">' + esc(label) + '</div>' +
      '<div class="k-val">' + v + '</div><div class="k-sub">' + esc(sub || '') + '</div></div>';
  }
  VIEWS.dash = function () {
    var t = today();
    var cnt = { in: 0, out: 0, thaw: 0 };
    S.ST.logs.forEach(function (e) {
      if (e.d !== t) return;
      if (e.t === 'in') cnt.in++;
      else if (e.t === 'thaw' || e.t === 're') cnt.thaw++;
      else cnt.out++;
    });
    S.FP.fpLogs.forEach(function (g) {
      if (g.d !== t || g.undone) return;
      if (g.t === 'IN') cnt.in++; else cnt.out++;
    });
    var C = stockCats();
    var alerts = expiryAlerts();
    var over = alerts.filter(function (a) { return a.d !== null && a.d < 0; });
    var d7 = alerts.filter(function (a) { return a.d !== null && a.d >= 0 && a.d <= 7; });
    var d30 = alerts.filter(function (a) { return a.d !== null && a.d > 7 && a.d <= 30; });
    var low = safetyLowList();
    var lotTotal = C.raw.lots + C.fg.lots + C.mat.lots + C.sub.lots;

    var head = '<div class="row" style="margin-bottom:12px">' +
      '<span class="tiny muted">' + esc(dFull(t)) + ' 기준</span>' +
      '<div class="spacer"></div>' +
      '<button class="btn sm" type="button" data-act="io" data-v="in">＋ 입고</button>' +
      '<button class="btn sm" type="button" data-act="io" data-v="thaw">＋ 해동·이동</button>' +
      '<button class="btn sm" type="button" data-act="io" data-v="out">＋ 출고</button>' +
      (isMobile() ? '' : '<button class="btn sm ghost" type="button" data-act="dashEdit">화면 편집</button>') +
      '</div>';

    var KPI = '<div class="kpis k4">' +
      catKpi('오늘 입고', nf(cnt.in) + '<small>건</small>', '오늘 날짜로 저장된 입고') +
      catKpi('오늘 출고', nf(cnt.out) + '<small>건</small>', '판매 · 현장 · 택배 포함') +
      catKpi('오늘 해동 · 이동', nf(cnt.thaw) + '<small>건</small>', '냉동 ↔ 냉장') +
      catKpi('보관 중 로트', nf(lotTotal) + '<small>개</small>', '재고가 있는 로트') +
      '</div>';

    var CATS = '<div class="kpis k4 cats-strip">' +
      catKpi('원료육', kg(C.raw.q), Object.keys(C.raw.items).length + '품목 · ' + C.raw.lots + '로트', 'goStock', 'raw') +
      catKpi('완제품', nf(Object.keys(C.fg.items).length), catSub(C.fg), 'goStock', 'fg') +
      catKpi('부재료', nf(Object.keys(C.mat.items).length), catSub(C.mat), 'goStock', 'mat') +
      catKpi('부자재·기타', nf(Object.keys(C.sub.items).length), catSub(C.sub), 'goStock', 'sub') +
      '</div>';

    var warn = '';
    warn += wItem(over.length || d7.length ? 'red' : 'green', 'clock', '소비기한',
      alerts.length ? ('만료 ' + over.length + ' · D-7 ' + d7.length + ' · D-30 ' + d30.length + '로트') : '30일 안에 닥치는 로트가 없습니다',
      alerts[0] ? esc(alerts[0].n) + ' ' + (alerts[0].unit === 'kg' ? kg(alerts[0].q) : qty(alerts[0].q, alerts[0].unit)) +
        ' (' + (alerts[0].d < 0 ? Math.abs(alerts[0].d) + '일 경과' : 'D-' + alerts[0].d) + ')' : '기한 관리가 잘 되고 있습니다',
      alerts.length ? '<button class="btn sm ghost" data-act="goExp">보기</button>' : '');
    warn += wItem(low.length ? 'orange' : 'green', 'box', '안전재고',
      low.length ? (low.length + '품목이 안전재고 아래입니다') : '안전재고 아래인 품목이 없습니다',
      low[0] ? esc(low[0].n) + ' ' + (low[0].unit === 'kg' ? kg(low[0].q) : qty(low[0].q, low[0].unit)) + ' / 기준 ' + nf(low[0].min) + low[0].unit
        : '품목 화면에서 품목별 안전재고를 정해 두면 여기서 알려 드립니다',
      '<button class="btn sm ghost" data-act="goLow">품목</button>');

    var feed = [];
    S.ST.logs.forEach(function (e) {
      feed.push({ d: e.d, at: e.at || '', t: e.t === 'in' ? '입고' : (e.t === 'thaw' ? '해동' : (e.t === 're' ? '재냉동' : '출고')), n: e.n, q: e.k, unit: 'kg' });
    });
    S.FP.fpLogs.forEach(function (g) {
      if (g.undone) return;
      feed.push({ d: g.d, at: g.at || '', t: g.t === 'IN' ? '입고' : '출고', n: g.n, q: g.q, unit: g.unit });
    });
    feed.sort(function (a, b) { return (b.d + (b.at || '')) > (a.d + (a.at || '')) ? 1 : -1; });
    var fh = '';
    feed.slice(0, 8).forEach(function (f) {
      fh += '<div class="lf"><span class="lf-d">' + dShort2(f.d) + '</span>' +
        '<span class="badge ' + (f.t === '입고' ? 'blue' : f.t === '해동' ? 'orange' : (f.t === '재냉동' ? 'purple' : 'green')) + '">' + esc(f.t) + '</span>' +
        '<span class="lf-t">' + esc(f.n) + '</span>' +
        '<span class="lf-a muted">' + qty(f.q, f.unit) + '</span></div>';
    });

    var BL = {
      kpi: KPI,
      cats: '<div class="cat-head"><h2>4대 분류 재고</h2><span class="h-sub">눌러서 그 분류만 보기</span></div>' + CATS,
      warn: '<div class="card warn-card"><div class="card-h"><h2>경고등</h2><span class="h-sub">소비기한 · 안전재고</span></div><div class="card-b" style="padding-top:4px">' + warn + '</div></div>',
      feed: '<div class="card"><div class="card-h"><h2>최근 입력</h2><span class="h-sub">전체 창고 입고 · 해동 · 출고</span>' +
        '<button class="btn sm ghost" style="margin-left:auto" data-go="history" data-arg="all">전체 보기</button></div><div class="card-b flush" style="padding:4px 16px 8px">' +
        (fh ? '<div class="live-feed">' + fh + '</div>' : '<div class="empty"><b>아직 입력이 없습니다</b>입고부터 시작해 보세요.</div>') + '</div></div>'
    };
    var D = dashPrefs(), out = head, buf = [];
    function flushGrid() {
      if (!buf.length) return;
      var L = '', R = '';
      buf.forEach(function (id, i) { if (i % 2) R += BL[id]; else L += BL[id]; });
      out += '<div class="dash-grid"><div class="grid vstack">' + L + '</div><div class="grid vstack">' + R + '</div></div>';
      buf = [];
    }
    D.order.forEach(function (id) {
      if (D.hidden.indexOf(id) >= 0 || !BL[id]) return;
      if (id === 'kpi' || id === 'cats') { flushGrid(); out += BL[id]; return; }
      buf.push(id);
    });
    flushGrid();
    if (!D.order.some(function (id) { return D.hidden.indexOf(id) < 0; })) {
      out += '<div class="empty"><b>보이는 블록이 없습니다</b>[화면 편집]에서 블록을 다시 켜 보세요.</div>';
    }
    return out;
  };
  act('goStock', function (v) { go('stock', v || 'all'); });
  act('goExp', function () { go('expiry', 'all'); });
  act('goLow', function () { go('manage', 'items'); });
  function wItem(kind, ic, title, num, sub, right) {
    return '<div class="w-item"><span class="w-ic ' + kind + '">' + icon(ic) + '</span>' +
      '<span class="w-txt"><b>' + esc(title) + '</b><span>' + num + '</span>' +
      '<span class="muted" style="font-size:11px">' + sub + '</span></span>' + (right || '') + '</div>';
  }
  function miniMargin(title, list, kind) {
    var rows = list.slice(0, 5), h = '';
    if (!rows.length) h = '<div class="empty" style="padding:18px"><b>판매 기록이 없습니다</b></div>';
    rows.forEach(function (r) {
      var neg = r.margin < 0;
      h += '<div class="kv"><span style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(r.k) +
        ' <span class="badge ' + (r.cost <= 0 ? 'orange' : (neg ? 'red' : (r.pct < 5 ? 'orange' : 'green'))) + '">' +
        (r.cost <= 0 ? '원가 없음' : r.pct + '%') + '</span></span>' +
        '<b style="' + (neg ? 'color:var(--red)' : '') + '">' + (neg ? '' : '+') + nf(r.margin) + '</b></div>';
    });
    return '<div class="card"><div class="card-h"><h2>' + esc(title) + '</h2>' +
      '<button class="btn sm ghost" style="margin-left:auto" data-act="gomargin">전체</button></div>' +
      '<div class="card-b" style="padding-top:6px">' + h + '</div></div>';
  }

  /* ------------------------------ 화면: 마진 분석 ------------------------------ */
  VIEWS.margin = function (q) {
    var tab = q || 'item';
    var ym = S.month || ymNow();
    var r = monthRange(ym);
    var lines = saleLines(r[0], r[1]);
    var byItem = groupMargin(lines, 'name');
    var byPartner = groupMargin(lines, 'partner');
    var list = tab === 'partner' ? byPartner : byItem;
    var rev = 0, cost = 0;
    list.forEach(function (x) { rev += x.rev; cost += x.cost; });
    var h = '<div class="toolbar"><div class="seg">' +
      '<button type="button" class="' + (tab === 'item' ? 'on' : '') + '" data-act="mtab" data-v="item">품목별</button>' +
      '<button type="button" class="' + (tab === 'partner' ? 'on' : '') + '" data-act="mtab" data-v="partner">거래처별</button></div>' +
      '<div class="seg"><button type="button" data-act="month" data-v="' + ymAdd(ym, -1) + '">‹</button>' +
      '<button type="button" class="on" style="pointer-events:none">' + esc(ymLabel(ym)) + '</button>' +
      '<button type="button" data-act="month" data-v="' + ymAdd(ym, 1) + '">›</button></div>' +
      '<div class="spacer"></div><span class="tiny muted">매출 ' + won(rev) + ' · 원가 ' + won(cost) + '</span>' +
      '<button class="btn sm ghost" data-act="csv" data-v="margin">CSV</button></div>';

    h += '<div class="kpis k4">' +
      kpi('매출', won(rev), '이번 달 판매(공급가액)') +
      kpi('매출원가', won(cost), '출고 로트 단가 기준') +
      kpi('매출총이익', won(rev - cost), rev > 0 ? '마진율 ' + Math.round((rev - cost) / rev * 1000) / 10 + '%' : '') +
      kpi('적자 품목', list.filter(function (x) { return x.margin < 0; }).length + '개', '원가보다 싸게 판 것') +
      '</div>';

    var cols = [
      { k: 'k', t: tab === 'partner' ? '거래처' : '품목', html: function (x) { return '<span class="nm">' + esc(x.k) + '</span>'; } },
      { k: 'cnt', t: '판매 건', r: true },
      { k: 'qty', t: '수량', r: true, html: function (x) { return nf(x.qty, 1); } },
      { k: 'rev', t: '매출', r: true, html: function (x) { return nf(x.rev); } },
      { k: 'cost', t: '원가', r: true, html: function (x) { return nf(x.cost); } },
      { k: 'margin', t: '마진', r: true, html: function (x) { return '<b style="' + (x.margin < 0 ? 'color:var(--red)' : '') + '">' + nf(x.margin) + '</b>'; } },
      { k: 'pct', t: '마진율', r: true, html: function (x) { return '<span class="badge ' + (x.cost <= 0 ? 'orange' : (x.margin < 0 ? 'red' : (x.pct < 5 ? 'orange' : 'green'))) + '">' + (x.cost <= 0 ? '원가 없음' : x.pct + '%') + '</span>'; } },
      { k: 'last', t: '최근', r: true }
    ];
    var rows = sortRows(list, 'margin:' + tab, cols);
    try {
      App.csvJobsCurrent.margin = function () {
        var out = [[tab === 'partner' ? '거래처' : '품목', '판매 건', '수량', '매출', '원가', '마진', '마진율(%)', '최근']];
        list.forEach(function (x) { out.push([x.k, x.cnt, x.qty, x.rev, x.cost, x.margin, x.pct, x.last]); });
        return { rows: out, name: '마진_' + (tab === 'partner' ? '거래처' : '품목') + '_' + ym.replace('-', '') };
      };
    } catch (e) { }
    h += '<div class="card"><div class="card-b flush">' + tableHTML(cols, rows, {
      key: 'margin:' + tab, sort: 'rev', dir: -1,
      emptyTitle: '이번 달 판매 기록이 없습니다',
      empty: '출고(판매)를 등록하면 품목·거래처별 마진이 자동으로 쌓입니다.'
    }) + '</div></div>';
    if (cost <= 0 && rev > 0) {
      h += '<div class="warnline" style="margin-top:12px"><b>원가가 0원입니다.</b> 이번 달 판매한 로트에 매입단가(또는 제조원가)가 비어 있어 마진이 100%로 보입니다. ' +
        '재고 → 로트 [작업]에서 단가를 채우면 다음 계산부터 정확해집니다.<span></span></div>';
    }
    h += '<p class="hint" style="margin-top:10px">원가 = 출고한 로트의 매입단가(원/kg) × 수량. 단가가 0원인 로트는 원가가 0으로 잡혀 마진이 크게 보일 수 있습니다. ' +
      '완제품은 입고단가(과거 생산완료 로트는 제조원가)를 씁니다.</p>';
    return h;
  };
  function kpi(lbl, val, sub) {
    return '<div class="kpi"><div class="k-lbl">' + esc(lbl) + '</div>' +
      '<div class="k-val">' + val + '</div><div class="k-sub">' + esc(sub || '') + '</div></div>';
  }

  /* ------------------------------ 화면: 더보기(폰 5번째 탭) ------------------------------ */
  VIEWS.more = function () {
    var items = [
      ['manage', 'partners', '거래처', '등록 · 수정 · 조회', 'tag'],
      ['settings', '', '설정 · 이력', '변경이력 · 메뉴/화면/열 · 로그아웃', 'gear'],
      ['excel', 'import', '엑셀', '일괄 입고 · 양식 · 내보내기', 'xls']
    ];
    var h = '<div class="mlist">';
    items.forEach(function (it) {
      h += '<button class="mcard" type="button" data-go="' + it[0] + '"' + (it[1] ? ' data-arg="' + it[1] + '"' : '') + ' style="flex-direction:row;align-items:center;gap:12px">' +
        '<span class="ic" style="width:34px;height:34px;border-radius:10px;background:var(--blue-soft);color:var(--blue);display:grid;place-items:center">' + icon(it[4]) + '</span>' +
        '<span style="display:flex;flex-direction:column;align-items:flex-start;gap:2px"><b style="font-size:14px">' + esc(it[2]) + '</b>' +
        '<span class="tiny muted">' + esc(it[3]) + '</span></span>' +
        '<span class="muted" style="margin-left:auto;font-size:18px">›</span></button>';
    });
    h += '</div>';
    h += '<div class="sec-t" style="margin-top:16px">바로 가기</div><div class="chips">' +
      '<button class="chip soft" type="button" data-act="io" data-v="in">＋ 입고</button>' +
      '<button class="chip soft" type="button" data-act="io" data-v="thaw">＋ 해동·이동</button>' +
      '<button class="chip soft" type="button" data-act="io" data-v="out">＋ 출고</button></div>';
    h += '<p class="hint" style="margin-top:16px">미르스타푸드 ERP v3.3.1 · ' + esc(S.user.name || '') + ' · ' + esc(S.user.email || '') + '</p>';
    return h;
  };

  /* ------------------------------ 동작 연결 ------------------------------ */
  act('month', function (v) { S.month = v; render(); });
  act('menuEdit', function () { menuSheet(); });
  act('dashEdit', function () { dashSheet(); });
  act('colSet', function (v) { colSheet(v); });
  act('colEdit', function () { colPickSheet(); });
  act('mtab', function (v) { go('margin', v); });
  act('gomargin', function () { go('margin', 'item'); });
  act('gosettle', function (v) { go('settle', v); });
  act('gostock', function (v) { if (v === 'exp') go('expiry', 'all'); else go('stock', v || 'raw'); });
  act('newin', function () { if (ACTS['io:in']) ACTS['io:in'](); });
  act('newout', function () { ACTS['io:out'] && ACTS['io:out'](); });

  /* ------------------------------ 부팅 ------------------------------ */
  function boot() {
    try { ERP.partnerLoad(window.MIRS_PARTNER_HEAD || null, window.MIRS_PARTNERS || []); } catch (e) { }
    loginInit();
    var ses = SB.auth.restore();
    if (ses) {
      SB.auth.ensure().then(function () { showApp(); }, function () { showApp(); });
    }
    $('btnReload').addEventListener('click', function () {
      var b = this; b.disabled = true;
      load({ force: true }).then(function () { b.disabled = false; toast('서버에서 다시 불러왔습니다.', 'ok'); });
    });
    $('btnLogout').addEventListener('click', logout);
    /* 앱 바 전체 검색 — 품명·로트·거래처를 재고 화면 검색어로 넘긴다 */
    var gs = $('abSearch');
    if (gs) {
      gs.addEventListener('keydown', function (e) {
        if (e.key !== 'Enter') return;
        var v = gs.value.trim(); if (!v) return;
        S.stk = S.stk || { q: '', wh: 'all', zero: false, grp: 'all', exp: '' };
        S.stk.q = v;
        go('stock', 'all');
        toast('재고에서 「' + v + '」를 찾습니다.', 'ok');
      });
    }
    $('mMenu').addEventListener('click', function () { document.body.classList.toggle('drawer'); });
    $('drawerVeil').addEventListener('click', function () { document.body.classList.remove('drawer'); });
    bindGlobal(document);
    var lastMobile = isMobile();
    window.addEventListener('resize', function () {
      var now = isMobile(); if (now !== lastMobile) { lastMobile = now; render(); }
    });
    setInterval(function () {
      if (!S.booted || document.hidden) return;
      if (sheetStack.length) return;      /* 입력 중에는 다시 그리지 않는다 */
      load({ force: true });
    }, 120000);
  }

  return {
    S: S, $: $, esc: esc, nf: nf, won: won, kg: kg, qty: qty, short: short, unitTxt: unitTxt,
    today: today, ymNow: ymNow, ymAdd: ymAdd, ymLabel: ymLabel, monthRange: monthRange,
    daysBetween: daysBetween, dShort: dShort, dShort2: dShort2, dKor: dKor, dFull: dFull,
    isMobile: isMobile, parseSmartDate: parseSmartDate, bindDates: bindDates, dateInput: dateInput, vvBox: vvBox,
    toast: toast, openSheet: openSheet, openPicker: openPicker, confirmBox: confirmBox, bindCombo: bindCombo,
    tableHTML: tableHTML, bindTable: bindTable, bindTables: bindTables, sortRows: sortRows, icon: icon,
    colBtn: colBtn, colSheet: colSheet, colPickSheet: colPickSheet, COLSPEC: COLSPEC,
    menuSheet: menuSheet, dashSheet: dashSheet, menuPrefs: menuPrefs, dashPrefs: dashPrefs,
    prefGet: prefGet, prefSet: prefSet, prefDel: prefDel, devKind: devKind, navRender: navRender,
    DASH_BLOCKS: DASH_BLOCKS, NAVDEF: NAVDEF,
    go: go, render: render, load: load, act: act, ACTS: ACTS, VIEWS: VIEWS, TITLES: TITLES,
    lotOf: lotOf, lotById: lotById, fpLotById: fpLotById,
    fpGroupOfLot: fpGroupOfLot, fpGroupOfCode: fpGroupOfCode, stockCats: stockCats, stockKeys: stockKeys,
    safetyStore: safetyStore, safetyOf: safetyOf, safetySet: safetySet, safetyLowList: safetyLowList,
    monthMoney: monthMoney, monthsBack: monthsBack, expiryAlerts: expiryAlerts, aging: aging,
    saleLines: saleLines, groupMargin: groupMargin, costOfVoucher: costOfVoucher,
    traceFp: traceFp, traceRaw: traceRaw, traceId: traceId, parsePr: parsePr, prNote: prNote, cleanNote: cleanNote,
    allocMap: allocMap, parseAlloc: parseAlloc, cleanPayNote: cleanPayNote,
    sum: sum, inRange: inRange, boot: boot, logout: logout, showApp: showApp, setLive: setLive
  };
})();

document.addEventListener('DOMContentLoaded', function () { App.boot(); });
