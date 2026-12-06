/* ============================================================================
   미르스타푸드 ERP v3.4 · 백지 설계 (2026-12-04)
   ----------------------------------------------------------------------------
   · 상단 딥네이비 셸 — 주 메뉴 4개 · 빠른 입고/출고 · ⌘K 검색 · 알림 · 사용자
   · 「재고」 2패널 마스터 · 디테일 (품목 인덱스 380px ↔ 선택 품목 워크스페이스)
   · 「오늘 현황」 히어로 · 「품목·거래처」 서브탭
   · 폰 390 — 목록에서 품목을 누르면 상세, 「← 목록」으로 복귀
   기존 core.js 의 Supabase 연결 · 계정 · 실재고 · 전표는 손대지 않는다.
   화면(껍데기)만 새로 짠다. 저장은 전부 기존 입력 팝업을 그대로 쓴다.
   ========================================================================== */
(function () {
  'use strict';
  var A = App, S = A.S;
  var esc = A.esc, nf = A.nf, kgv = A.kg, qty = A.qty, $ = A.$;

  var GRP = { raw: '원료육', fg: '완제품', mat: '부재료', sub: '부자재' };
  var GRP_SHORT = { raw: '원료육', fg: '완제품', mat: '부재료', sub: '부자재' };
  var MEAT_CLS = { '돈육': 'pork', '우육': 'beef', '계육': 'chick', '양육': 'lamb' };
  var MEAT_CH = { '돈육': '돈', '우육': '우', '계육': '계', '양육': '양' };

  function p2(n) { return (n < 10 ? '0' : '') + n; }
  /* ICON 에 없는 것만 여기서 그린다 */
  var EXTRA = {
    refresh: '<path d="M20 12a8 8 0 1 1-2.4-5.7"/><path d="M20 4v5h-5"/>',
    arrow: '<path d="M4 12h15M13 6l6 6-6 6"/>'
  };
  function ic(k) {
    if (EXTRA[k]) return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">' + EXTRA[k] + '</svg>';
    return A.icon(k);
  }
  function dd(e) { return e ? A.daysBetween(e, A.today()) : null; }
  function dShortDot(d) { return d ? String(d).slice(2).replace(/-/g, '.') : '-'; }
  /* 입출고 시각 — 'HH:MM' 이든 ISO 전체든 시:분만 */
  function atTime(a) {
    var s = String(a == null ? '' : a).trim();
    if (!s) return '—';
    var m = s.match(/(\d{2}):(\d{2})/);
    return m ? m[1] + ':' + m[2] : s.slice(0, 5);
  }
  function lotNo(l) {
    if (l.lot) return l.lot;
    return l.dbid ? 'L-' + String(l.dbid) : '—';
  }
  function ddayTag(e) {
    var d = dd(e);
    if (d === null) return '<span class="dd">미등록</span>';
    if (d < 0) return '<span class="dd hot">' + Math.abs(d) + '일 경과</span>';
    if (d <= 7) return '<span class="dd hot">D-' + d + '</span>';
    if (d <= 30) return '<span class="dd warm">D-' + d + '</span>';
    return '<span class="dd">D-' + d + '</span>';
  }

  /* ==========================================================================
     ① 품목 인덱스 — 실재고에서 품목 단위로 모은다 (DB 읽기만)
     ========================================================================== */
  function buildItems() {
    var items = [], byKey = {};
    var i, l, p, k, it;

    /* 원료육 — 로트(lots) 이름으로 묶는다 */
    for (i = 0; i < S.ST.lots.length; i++) {
      l = S.ST.lots[i];
      var q = Number(l.fq || 0) + Number(l.cq || 0);
      if (q <= 0.004) continue;
      k = 'r:' + l.n;
      it = byKey[k];
      if (!it) {
        it = byKey[k] = { key: k, kind: 'raw', grp: 'raw', name: l.n, code: '', meat: l.mt || '',
          lots: [], qty: 0, frozen: 0, chilled: 0, unit: 'kg' };
        items.push(it);
      }
      if (!it.meat && l.mt) it.meat = l.mt;
      it.lots.push({ dbid: l.dbid, id: l.dbid, kind: 'raw', fq: Number(l.fq || 0), cq: Number(l.cq || 0),
        qty: q, brand: l.b || '', origin: l.o || '', vendor: l.v || '', lot: '',
        inD: l.i || '', exp: l.e || '', unit: 'kg' });
      it.qty += q; it.frozen += Number(l.fq || 0); it.chilled += Number(l.cq || 0);
    }

    /* 완제품 · 부재료 · 부자재 — 품목코드로 묶는다 */
    var lotsOf = {};
    for (i = 0; i < S.FP.fpLots.length; i++) {
      l = S.FP.fpLots[i];
      (lotsOf[l.code] = lotsOf[l.code] || []).push(l);
    }
    for (i = 0; i < S.FP.fps.length; i++) {
      p = S.FP.fps[i];
      var ls = lotsOf[p.code] || [];
      var tot = 0, n = 0;
      for (var j = 0; j < ls.length; j++) { tot += Number(ls[j].qty || 0); if (Number(ls[j].qty || 0) > 0.0005) n++; }
      if (!ls.length) { tot = Number(p.stock || 0); n = tot > 0.0005 ? 1 : 0; }
      if (tot <= 0.0005 && p.active === false) continue;
      it = byKey['f:' + p.code] = { key: 'f:' + p.code, kind: 'fp', grp: A.fpGroupOfCode(p.code, p.cat),
        name: p.n, code: p.code, meat: '', lots: [], qty: tot, frozen: 0, chilled: 0,
        unit: p.unit || '개', active: p.active !== false, spec: p.spec || '' };
      if (!ls.length) {
        it.lots.push({ id: null, kind: 'fp', qty: tot, brand: '', origin: '', vendor: p.sup || '',
          lot: '', inD: '', exp: p.e || '', unit: it.unit, spec: p.spec || '' });
      } else {
        for (j = 0; j < ls.length; j++) {
          if (Number(ls[j].qty || 0) <= 0.0005) continue;
          it.lots.push({ id: ls[j].id, kind: 'fp', qty: Number(ls[j].qty || 0), brand: '', origin: '',
            vendor: ls[j].sup || '', lot: ls[j].lot || '', inD: ls[j].inD || '', exp: ls[j].e || '',
            unit: ls[j].unit || it.unit, spec: ls[j].spec || '' });
        }
      }
      items.push(it);
    }
    /* 보조 값 — 최근 입고 · 최단 소비기한 · 보관 위치 */
    items.forEach(function (x) {
      var lastIn = '', minExp = '', whs = {};
      x.lots.forEach(function (L) {
        if (L.inD && L.inD > lastIn) lastIn = L.inD;
        if (L.exp && (!minExp || L.exp < minExp)) minExp = L.exp;
        if (L.kind === 'raw') {
          if (L.fq > 0.004) whs['냉동'] = (whs['냉동'] || 0) + 1;
          if (L.cq > 0.004) whs['냉장'] = (whs['냉장'] || 0) + 1;
        } else if (L.vendor) {
          whs[L.vendor] = (whs[L.vendor] || 0) + 1;
        }
      });
      x.lastIn = lastIn; x.minExp = minExp; x.whs = whs;
      x.places = Object.keys(whs).length;
    });
    return items;
  }

  function itemDoc(x) {
    var o = [], v = [], b = [], mt = [];
    x.lots.forEach(function (L) {
      if (L.origin && o.indexOf(L.origin) < 0) o.push(L.origin);
      if (L.vendor && v.indexOf(L.vendor) < 0) v.push(L.vendor);
      if (L.brand && b.indexOf(L.brand) < 0) b.push(L.brand);
    });
    if (x.meat && mt.indexOf(x.meat) < 0) mt.push(x.meat);
    return { n: x.name, mt: mt, o: o, v: v, b: b, wh: Object.keys(x.whs), code: x.code || '',
      status: x.qty > 0.004 ? '재고 있음' : '재고 없음' };
  }

  /* ==========================================================================
     ② 재고 화면 — 2패널 마스터 · 디테일
     ========================================================================== */
  function F() { return S.stk = S.stk || { q: '', wh: 'all', zero: false, grp: 'all', exp: '', src: 'all' }; }

  A.VIEWS.stock = function (q) {
    var f = F();
    var tab = ['all', 'raw', 'fg', 'mat', 'sub'].indexOf(q) >= 0 ? q : 'raw';
    if (f.tab !== tab) { f.tab = tab; f.sel = ''; f.mdet = false; f.limit = 120; f.quick = ''; }
    /* 폰에서 상세가 열려 있으면 상단 + 는 숨긴다 — 화면 안 액션과 겹치지 않게 */
    try { document.body.classList.toggle('stk-doc', !!(f.mdet && A.isMobile())); } catch (e) { }

    var all = buildItems();
    var inTab = all.filter(function (x) { return tab === 'all' || x.grp === tab; });

    /* 퀵필터 숫자 — 지금 분류 안에서 */
    var cntF = 0, cntC = 0, cntE = 0, cntMade = 0, cntBuy = 0;
    var srcMap = (tab === 'fg') ? A.fpSrcMap() : {};
    inTab.forEach(function (x) {
      if (x.frozen > 0.004) cntF++;
      if (x.chilled > 0.004) cntC++;
      var d = dd(x.minExp);
      if (d !== null && d <= 30) cntE++;
      if (tab === 'fg') { if (srcMap[x.code] === 'made') cntMade++; else if (srcMap[x.code] === 'buy') cntBuy++; }
    });

    var list = inTab.filter(function (x) {
      if (!f.zero && x.kind !== 'raw' && x.qty <= 0.0005) return false;
      if (f.quick === 'F' && x.frozen <= 0.004) return false;
      if (f.quick === 'C' && x.chilled <= 0.004) return false;
      if (f.quick === 'exp') { var d = dd(x.minExp); if (d === null || d > 30) return false; }
      if (f.quick === 'made' && srcMap[x.code] !== 'made') return false;
      if (f.quick === 'buy' && srcMap[x.code] !== 'buy') return false;
      if (f.q) {
        var hay = x.name + ' ' + (x.code || '') + ' ' + x.lots.map(function (L) {
          return (L.brand || '') + ' ' + (L.origin || '') + ' ' + (L.vendor || '') + ' ' + (L.lot || '');
        }).join(' ');
        if (!ERP.textHit(hay, f.q) && hay.toLowerCase().indexOf(String(f.q).toLowerCase()) < 0) return false;
      }
      if (!A.fMatch(f.fl, itemDoc(x))) return false;
      return true;
    });

    var ms = f.msort || 'q';
    var mdir = msDirOf(ms, f.mdir);          /* v3.5.6 — −1 내림 · 1 오름 */
    list.sort(function (a, b) {
      var r = 0;
      if (ms === 'n') r = String(a.name).localeCompare(String(b.name), 'ko');
      else if (ms === 'e') {
        var ae = a.minExp || '9999-99-99', be = b.minExp || '9999-99-99';
        r = ae < be ? -1 : (ae > be ? 1 : 0);
        if (!r) return b.qty - a.qty;        /* 같은 기한이면 무거운 것부터 */
      } else if (ms === 'i') {
        var ai = a.lastIn || '', bi = b.lastIn || '';
        r = ai < bi ? -1 : (ai > bi ? 1 : 0);
      } else r = a.qty - b.qty;
      return r * mdir;
    });

    /* 선택 품목 — 없으면 목록 첫 줄 */
    var selKey = f.sel || (list[0] && list[0].key) || '';
    var sel = null;
    for (var i = 0; i < list.length; i++) if (list[i].key === selKey) { sel = list[i]; break; }
    if (!sel && list.length) { sel = list[0]; selKey = sel.key; }
    f.cur = sel ? sel.key : '';   /* 지금 상세에 열린 품목 — 세 버튼이 이 품목을 쓴다 */

    var totKg = 0, totLot = 0;
    /* v4.0.5 — 검색·필터로 좁혔을 때는 보이는 품목만 합산한다.
       예전에는 목록은 걸러져도 kg은 탭 전체 합계라 "5개 품목 · 15,414kg"처럼 어긋났다. */
    list.forEach(function (x) { if (x.kind === 'raw') totKg += x.qty; totLot += x.lots.length; });


    /* 목록이 아주 길면(전체 탭) 한 번에 다 그리지 않는다 — 120줄씩 */
    var limit = f.limit || 120;
    var selIx = -1;
    for (i = 0; i < list.length; i++) if (list[i].key === selKey) { selIx = i; break; }
    if (selIx >= limit) limit = selIx + 20;
    var shownList = list.slice(0, limit);

    var h = '<div class="ws' + (f.mdet && A.isMobile() ? ' mdet' : '') + '">';

    /* ---------------- 좌 : 품목 인덱스 ---------------- */
    h += '<aside class="idx">';
    h += A.catTabs(tab, function (v) { return 'data-go="stock" data-arg="' + v + '"'; }, null, 'idx-cats');

    var qbtns = '';
    if (tab === 'fg') {
      qbtns = '<button class="qfc' + (f.quick === 'made' ? ' on' : '') + '" type="button" data-act="stkQuick" data-v="made"><span class="d ch"></span>자체생산<b>' + nf(cntMade) + '</b></button>' +
        '<button class="qfc' + (f.quick === 'buy' ? ' on' : '') + '" type="button" data-act="stkQuick" data-v="buy"><span class="d fr"></span>사입<b>' + nf(cntBuy) + '</b></button>';
    } else if (tab === 'raw' || tab === 'all') {
      qbtns = '<button class="qfc' + (f.quick === 'F' ? ' on' : '') + '" type="button" data-act="stkQuick" data-v="F"><span class="d fr"></span>냉동<b>' + nf(cntF) + '</b></button>' +
        '<button class="qfc' + (f.quick === 'C' ? ' on' : '') + '" type="button" data-act="stkQuick" data-v="C"><span class="d ch"></span>냉장<b>' + nf(cntC) + '</b></button>';
    }
    h += '<div class="qf">' + qbtns +
      '<button class="qfc ex' + (f.quick === 'exp' ? ' on' : '') + '" type="button" data-act="stkQuick" data-v="exp"><span class="d ex"></span>만료·임박<b>' + nf(cntE) + '</b></button>' +
      '</div>';

    /* 검색 + [필터] — 입출고 화면과 같은 박스형 버튼 하나 */
    h += '<div class="idxq"><div class="search">' +
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/></svg>' +
      '<input type="text" id="stkQ" value="' + esc(f.q || '') + '" placeholder="품목 · 업체 · 브랜드"></div>' +
      A.fBarBtn('stock') + '</div>';
    var fchips = A.fBarChips('stock');
    if (fchips) h += '<div class="idxfc" style="margin-top:6px">' + fchips + '</div>';

    h += '<div class="idxm"><b>' + nf(list.length) + '</b>개 품목<span class="d"></span>' +
      (tab === 'raw' || tab === 'all' ? nf(totKg, 2) + ' kg' : nf(totLot) + '로트') +
      '<div class="sortwrap"><button class="sortbtn" type="button" data-act="stkMsort" data-v="next" aria-label="정렬 기준 — ' +
      msName(ms) + ' ' + (mdir === 1 ? '오름차순' : '내림차순') + '">' +
      msName(ms) + '<span class="ar">' + msArrow(mdir) + '</span>' +
      ' <svg width="8" height="8" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M2.8 4.6 6 7.8l3.2-3.2"/></svg></button></div></div>';

    h += '<ul class="ilist">';
    var mob = A.isMobile();
    shownList.forEach(function (x) {
      var cls = x.grp === 'raw' ? (MEAT_CLS[x.meat] || '') : (x.grp === 'fg' ? 'fg' : (x.grp === 'mat' ? 'mat' : 'sub'));
      var ch = x.grp === 'raw' ? (MEAT_CH[x.meat] || '육') : (x.grp === 'fg' ? '완' : (x.grp === 'mat' ? '재' : '자'));
      var d = dd(x.minExp);
      var expTxt = d === null ? '' : (d < 0 ? '<span class="expt">만료</span>' : (d <= 7 ? '<span class="expt">D-' + d + '</span>' : ''));
      var on = x.key === (sel ? sel.key : '') && (!A.isMobile() || f.mdet);
      /* 폰 — 둘째 줄에 로트 수 · 냉장 보유 (시안 1번 15.5 / 16 / 13) */
      var meta = (x.code && !mob ? esc(x.code) + ' · ' : '') + x.lots.length + '로트' +
        (mob && x.chilled > 0.004 && x.kind === 'raw' ? ' · 냉장 ' + nf(x.chilled, 2) + 'kg' : '') + expTxt;
      h += '<li><button type="button" class="it' + (on ? ' on' : '') + '" data-act="stkPick" data-v="' + esc(x.key) + '">' +
        '<span class="bd ' + cls + '">' + ch + '</span>' +
        '<span class="nm"><b>' + esc(x.name) + '</b><em>' + meta + '</em></span>' +
        '<span class="kg"><b>' + nf(x.qty, x.unit === 'kg' ? 2 : 0) + '</b><i>' + esc(x.unit) + '</i>' +
        (!mob && x.chilled > 0.004 && x.kind === 'raw' ? '<em><span class="cvd"></span>' + nf(x.chilled, 2) + '</em>' : '') +
        '</span></button></li>';
    });
    if (!list.length) {
      h += '<li style="padding:26px 10px;text-align:center;color:#93A1B5;font-size:12px;line-height:1.6">' +
        '<b style="display:block;color:#2B3A51;font-size:12.5px;margin-bottom:3px">조건에 맞는 품목이 없습니다</b>' +
        '검색어나 필터를 풀어 보세요.</li>';
    } else if (list.length > shownList.length) {
      h += '<li style="list-style:none;padding:4px 0 8px"><button class="more" type="button" data-act="stkMore" style="width:100%">' +
        '<svg width="8" height="8" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M2.8 4.6 6 7.8l3.2-3.2"/></svg> ' +
        nf(list.length - shownList.length) + '개 품목 더 보기</button></li>';
    }
    h += '</ul>';
    h += '<div class="asf"><span class="gd"></span>실시간 동기화 ' +
      (S.loadedAt ? p2(new Date(S.loadedAt).getHours()) + ':' + p2(new Date(S.loadedAt).getMinutes()) : '—') +
      '<button class="zt' + (f.zero ? ' on' : '') + '" type="button" data-act="stkZero">재고 0 포함</button>' +
      '<span class="v">' + nf(all.reduce(function (a, x) { return a + x.lots.length; }, 0)) + '로트</span></div>';
    h += '</aside>';

    /* ---------------- 우 : 선택 품목 상세 ---------------- */
    h += '<main class="doc">' + (sel ? docHTML(sel) : '<div class="dempty"><b>왼쪽에서 품목을 고르세요</b>품목을 누르면 로트 · 입출고 · 선입선출 로트가 여기 열립니다.</div>') + '</main>';
    h += '</div>';
    return h;
  };

  /* ----- 선택 품목 워크스페이스 ----- */
  function docHTML(x) {
    var lots = x.lots.slice();
    lots.sort(function (a, b) {
      var ai = a.inD || '9999-99-99', bi = b.inD || '9999-99-99';
      return ai < bi ? -1 : (ai > bi ? 1 : 0);
    });
    var d = dd(x.minExp);
    var cls = x.grp === 'raw' ? (MEAT_CLS[x.meat] || 'nv') : 'nv';
    var badge = x.grp === 'raw' ? (MEAT_CH[x.meat] ? MEAT_CH[x.meat] + '육' : '원료육') : GRP_SHORT[x.grp];

    var fifo = null;
    lots.forEach(function (L) {
      if (L.qty <= 0.004) return;
      if (!fifo) { fifo = L; return; }
      var ai = L.inD || '9999-99-99', bi = fifo.inD || '9999-99-99';
      if (ai < bi) fifo = L;
    });
    var fifoFrozen = null;
    lots.forEach(function (L) {
      if (L.qty <= 0.004) return;
      if (L.kind !== 'raw' || L.fq <= 0.004) return;
      if (!fifoFrozen) { fifoFrozen = L; return; }
      var ai = L.inD || '9999-99-99', bi = fifoFrozen.inD || '9999-99-99';
      if (ai < bi) fifoFrozen = L;
    });

    var h = '';
    /* 모바일 뒤로 */
    h += '<button class="mback" type="button" data-act="stkBack">' +
      '<svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 3.5 5.5 8l4.5 4.5"/></svg>목록</button>';

    h += '<div class="dh"><div class="tl">';
    h += '<span class="bdlg ' + cls + '">' + esc(badge) + '</span>';
    h += '<h1>' + esc(x.name) + '</h1>';
    if (x.code) h += '<span class="code">' + esc(x.code) + '</span>';
    h += '<span class="cat">' + esc(GRP[x.grp] || '원료육') + (x.active === false ? ' · 미사용' : '') + '</span>';
    h += '<div class="acts">' + A.ioActions([
      ['docIn', '', '입고', 1],
      ['docThaw', '', '해동·이동', 0, x.grp !== 'raw'],
      ['docOut', '', '출고', 0]
    ]) + '</div></div>';

    h += '<div class="kpi2"><div class="big">' + nf(x.qty, x.unit === 'kg' ? 2 : 0) + '<span class="u">' + esc(x.unit) + '</span><span class="of">총 보유</span></div>' +
      '<div class="stats">' +
      '<div class="st"><em>보유 로트</em><b>' + x.lots.length + '개</b></div>' +
      '<div class="st"><em>최근 입고</em><b>' + (x.lastIn ? dShortDot(x.lastIn) : '—') + '</b></div>' +
      '<div class="st"><em>최단 소비기한</em><b>' + (d === null ? '미등록' : (d < 0 ? Math.abs(d) + '일 경과' : 'D-' + d)) + '</b></div>' +
      '<div class="st"><em>보관 위치</em><b>' + x.places + '곳</b></div>' +
      '</div></div>';

    if (x.kind === 'raw' && x.qty > 0.004) {
      var fp = Math.round(x.frozen / x.qty * 1000) / 10;
      var cp = Math.round(1000 - fp * 10) / 10;
      h += '<div class="comp"><div class="cleg"><span class="sw f"></span>냉동 <b>' + nf(x.frozen, 2) + ' kg</b><i>' + fp + '%</i>' +
        '<span class="sp"></span>냉장 해동중 <b>' + nf(x.chilled, 2) + ' kg</b><i>' + cp + '%</i></div>' +
        '<div class="trk"><span class="f" style="width:' + fp + '%"></span><span class="c" style="width:' + cp + '%"></span></div></div>';
    }

    /* 폰 — 먼저 출고할 로트를 맨 위(요약 바로 아래)로 올린다. PC 에서는 숨긴다 */
    h += '<div class="fifo-top">' + fifoHTML(x, fifo) + '</div>';

    /* 보유 로트 표 */
    h += '<section class="lots"><div class="sec"><h2>보유 로트</h2><span class="cnt">' + x.lots.length + '</span>' +
      '<div class="r"><span class="sorth">입고일 순</span></div></div>';
    if (!x.lots.length) {
      h += '<div class="dempty" style="padding:26px 10px"><b>보유 로트가 없습니다</b>[입고]로 첫 로트를 넣어 주세요.</div>';
    } else {
      var whTag = function (L) {
        if (L.kind !== 'raw') return '<span class="wch nv" style="background:#EEF3FA;color:#3F5069;box-shadow:inset 0 0 0 1px #DFE7F1">' + esc(x.unit) + ' 재고</span>';
        var t = '';
        if (L.fq > 0.004) t += '<span class="wch fr"><svg width="9" height="9" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M6 1v10M1.7 3.5l8.6 5M10.3 3.5l-8.6 5"/></svg>냉동고 F<span class="tp">-18℃</span></span>';
        if (L.cq > 0.004) t += '<span class="wch ch"><svg width="9" height="9" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M6 1.6c1.6 2 2.7 3.5 2.7 5a2.7 2.7 0 0 1-5.4 0c0-1.5 1.1-3 2.7-5z"/></svg>냉장고<span class="tp">+4℃</span></span>';
        return t;
      };
      var brandOf = function (L) {
        return L.brand || L.vendor || (x.kind === 'fp' ? (L.vendor || '자체') : '—');
      };
      var subOf = function (L) {
        return [L.origin, (L.vendor && L.brand) ? L.vendor : ''].filter(Boolean).join(' · ') ||
          (x.kind === 'fp' ? (L.spec || x.spec || '') : (L.origin || ''));
      };
      var wgOf = function (L) {
        return '<b>' + nf(L.qty, x.unit === 'kg' ? 2 : 0) + '</b><i>' + esc(L.unit) + '</i>' +
          (L.kind === 'raw' && L.fq > 0.004 && L.cq > 0.004 ? '<em>냉동 ' + nf(L.fq, 2) + ' · 냉장 ' + nf(L.cq, 2) + '</em>' : '');
      };
      var mgOf = function (L) {
        return '<button class="dots" type="button" title="로트 수정" ' +
          (L.kind === 'raw' ? 'data-act="lotSheet" data-v="' + L.dbid + '"' : (L.id ? 'data-act="fpSheet" data-v="' + L.id + '"' : 'disabled')) +
          '>···</button>';
      };
      /* 로트 카드에서 바로 출고 · 해동 — 상세를 오가며 로트를 다시 고르지 않게 */
      var lotActs = function (L) {
        var b = '';
        if (L.kind === 'raw') {
          if (L.qty > 0.004) b += '<button class="btn sm" type="button" data-act="outSheet" data-v="' + L.dbid + '">출고</button>';
          if (L.fq > 0.004) b += '<button class="btn sm ghost" type="button" data-act="thawSheet" data-v="' + L.dbid + '">해동·이동</button>';
        } else if (L.id && L.qty > 0.0005) {
          b += '<button class="btn sm" type="button" data-act="outSheet" data-v="fp:' + L.id + '">출고</button>';
        }
        return b ? '<div class="lc-a">' + b + '</div>' : '';
      };

      /* PC — 표 */
      h += '<div class="lt-pc"><table class="lt"><colgroup><col style="width:104px"><col style="width:auto"><col style="width:76px">' +
        '<col style="width:82px"><col style="width:118px"><col style="width:104px"><col style="width:28px"></colgroup>' +
        '<thead><tr><th>보관</th><th>브랜드 / 원산지 · 업체</th><th>로트</th><th>입고일</th><th>소비기한</th><th class="r">잔여</th><th></th></tr></thead><tbody>';
      lots.forEach(function (L) {
        h += '<tr><td class="whc"><span class="wchs">' + whTag(L) + '</span></td>' +
          '<td class="br"><div class="brw"><span class="bt">' + esc(String(brandOf(L)).slice(0, 1)) + '</span><div class="btx">' +
          '<b title="' + esc(brandOf(L)) + '">' + esc(brandOf(L)) + '</b><em title="' + esc(subOf(L)) + '">' + esc(subOf(L)) + '</em></div></div></td>' +
          '<td class="lot">' + esc(lotNo(L)) + '</td>' +
          '<td class="dt">' + (L.inD ? String(L.inD).replace(/-/g, '.') : '—') + '</td>' +
          '<td class="exp"><span class="yy">' + (L.exp ? String(L.exp).replace(/-/g, '.') : '미등록') + '</span>' + (L.exp ? ddday(L.exp) : '') + '</td>' +
          '<td class="wg">' + wgOf(L) + '</td><td class="mg">' + mgOf(L) + '</td></tr>';
      });
      h += '</tbody></table></div>';

      /* 폰 — 카드 한 장에 로트 하나 */
      h += '<div class="lt-mob">';
      lots.forEach(function (L) {
        h += '<div class="lotc"><div class="lc-h"><span class="lc-w">' + whTag(L) + '</span>' +
          '<span class="lc-kg">' + nf(L.qty, x.unit === 'kg' ? 2 : 0) + '<i>' + esc(L.unit) + '</i></span>' + mgOf(L) + '</div>' +
          '<div class="lc-n"><span class="bt">' + esc(String(brandOf(L)).slice(0, 1)) + '</span><span class="btx">' +
          '<b>' + esc(brandOf(L)) + '</b><em>' + esc(subOf(L)) + '</em></span></div>' +
          '<div class="lc-m"><span class="lt2">' + esc(lotNo(L)) + '</span>' +
          '<span>' + (L.inD ? '입고 ' + String(L.inD).replace(/-/g, '.') : '입고 —') + '</span>' +
          '<span>' + (L.exp ? String(L.exp).replace(/-/g, '.') : '기한 미등록') + (L.exp ? ' ' : '') + (L.exp ? ddday(L.exp) : '') + '</span></div>' +
          (L.kind === 'raw' && L.fq > 0.004 && L.cq > 0.004 ? '<div class="lc-s">냉동 ' + nf(L.fq, 2) + ' · 냉장 ' + nf(L.cq, 2) + '</div>' : '') +
          lotActs(L) +
          '</div>';
      });
      h += '</div>';
    }
    h += '</section>';

    /* 하단 — 타임라인 + FIFO */
    h += '<section class="bot"><div class="evs">' + timelineHTML(x) + '</div><div class="fifo-side">';
    h += fifoHTML(x, fifo);
    h += locsHTML(x);
    h += '</div></section>';

    return h;
  }

  function ddday(e) {
    var d = dd(e);
    if (d === null) return '';
    if (d < 0) return '<span class="dd hot">' + Math.abs(d) + '일 경과</span>';
    if (d <= 7) return '<span class="dd hot">D-' + d + '</span>';
    if (d <= 30) return '<span class="dd warm">D-' + d + '</span>';
    return '<span class="dd">D-' + d + '</span>';
  }

  /* 이 품목의 실제 입출고 이력만 (추측 · 예시 없음) */
  function timelineHTML(x) {
    var evs = [], i;
    if (x.kind === 'raw') {
      for (i = 0; i < S.ST.logs.length; i++) {
        var e = S.ST.logs[i];
        if (e.n !== x.name) continue;
        var t = e.t === 'in' ? '입고' : (e.t === 'out' ? '출고' : (e.t === 're' ? '재냉동' : '해동'));
        evs.push({ d: e.d, at: e.at || '', t: t, k: e.k, unit: 'kg',
          sub: (t === '해동' ? '냉동고 F → 냉장고' : (t === '재냉동' ? '냉장고 → 냉동고 F' : (e.w === 'C' ? '냉장고' : '냉동고 F') +
            (e.t === 'in' ? ' · ' + (e.v || '') : (e.p ? ' · ' + e.p : '')))),
          lot: e.lid ? 'L-' + e.lid : (e.b || '') });
      }
    } else {
      for (i = 0; i < S.FP.fpLogs.length; i++) {
        var g = S.FP.fpLogs[i];
        if (g.code !== x.code || g.undone) continue;
        evs.push({ d: g.d, at: g.at || '', t: g.t === 'IN' ? '입고' : '출고', k: g.q, unit: g.unit || x.unit,
          sub: (g.p || '') + (g.lot ? ' · ' + g.lot : ''), lot: g.lot || '' });
      }
    }
    evs.sort(function (a, b) { return (b.d + (b.at || '')) > (a.d + (a.at || '')) ? 1 : -1; });

    var h = '<div class="sec"><h2>최근 입출고</h2><span class="cnt">' + nf(evs.length) + '</span>' +
      '<div class="r">이 품목 기준</div></div>';
    if (!evs.length) {
      h += '<div class="dempty" style="padding:26px 10px"><b>입출고 기록이 없습니다</b>이 품목으로 입고 · 해동 · 출고를 하면 여기 쌓입니다.</div>';
      return h;
    }
    h += '<div class="tline">';
    evs.slice(0, 5).forEach(function (v, ix) {
      var tg = v.t === '입고' ? 'in' : (v.t === '출고' ? 'out' : 'th');
      var nd = v.t === '입고' ? '' : (v.t === '출고' ? ' out' : ' th');
      h += '<div class="ev"><div class="ed">' + (ix === 0 ? '최근' : A.dShort(v.d)) + '</div>' +
        '<div class="eline"><span class="nd' + nd + '"></span></div>' +
        '<div class="eb"><div class="e1"><span class="tg ' + tg + '">' + esc(v.t) + '</span>' +
        '<b>' + esc(x.name) + '</b><span class="kgm">' + qty(v.k, v.unit === 'kg' ? '' : '') + (v.unit === 'kg' ? ' kg' : ' ' + v.unit) + '</span></div>' +
        '<div class="e2">' + esc(v.sub) + '</div></div>' +
        '<div class="eln">' + esc(v.lot || '') + '</div></div>';
    });
    h += '</div>';
    h += '<div class="evfoot" data-act="histItem">전체 입출고 내역 보기 <svg width="10" height="10" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M2.4 6h7.2M6.6 2.8 9.8 6l-3.2 3.2"/></svg></div>';
    return h;
  }

  function fifoHTML(x, fifo) {
    if (!fifo) {
      return '<div class="sec"><h2>먼저 출고할 로트</h2><div class="r">선입선출</div></div>' +
        '<div class="fifo"><div class="fhd"><b>출고할 로트 없음</b></div>' +
        '<div class="fnote" style="margin-top:8px">재고가 있는 로트가 없습니다. [입고]로 먼저 넣어 주세요.</div></div>';
    }
    var d = dd(fifo.exp);
    var dTxt = d === null ? '기한 미등록' : (d < 0 ? Math.abs(d) + '일 경과' : 'D-' + d);
    return '<div class="sec"><h2>먼저 출고할 로트</h2><div class="r">선입선출</div></div>' +
      '<div class="fifo"><div class="fhd">' +
      '<svg class="fi" width="11" height="11" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 14V2.6M4 3.1h7.4l-1.5 2.6 1.5 2.6H4"/></svg>' +
      '<b>가장 오래 보관 중</b><span class="dday">' + esc(dTxt) + '</span></div>' +
      '<div class="flot">' + esc(lotNo(fifo)) + '</div>' +
      '<div class="fmeta">' + esc([fifo.brand || fifo.vendor || '—', fifo.inD ? '입고 ' + String(fifo.inD).replace(/-/g, '.') : '',
        fifo.kind === 'raw' ? (fifo.cq > 0.004 && fifo.fq <= 0.004 ? '냉장고' : '냉동고 F') : (x.unit + ' 재고')].filter(Boolean).join(' · ')) + '</div>' +
      '<div class="frow2"><em>잔여</em><b>' + nf(fifo.qty, x.unit === 'kg' ? 2 : 0) + '</b><i>' + esc(x.unit) + '</i></div>' +
      '<button class="fgo" type="button" data-act="fifoOut" data-kind="' + (fifo.kind === 'raw' ? 'raw' : 'fp') + '" data-v="' + (fifo.kind === 'raw' ? fifo.dbid : fifo.id) + '">이 로트로 출고</button>' +
      '<div class="fnote">입고일이 가장 빠른 로트입니다. 먼저 출고하면 소비기한 손실을 줄일 수 있습니다.</div></div>';
  }

  function locsHTML(x) {
    var keys = Object.keys(x.whs);
    if (!keys.length) return '';
    var max = 0;
    keys.forEach(function (k) { max = Math.max(max, x.whs[k]); });
    var h = '<div class="locs"><div class="loch">' + (x.kind === 'raw' ? '보관 위치' : '업체별') +
      '<span>' + x.places + '곳 · ' + x.lots.length + '로트</span></div>';
    keys.sort(function (a, b) { return x.whs[b] - x.whs[a]; }).forEach(function (k) {
      var q = 0, n = 0;
      x.lots.forEach(function (L) {
        if (L.kind === 'raw') {
          if (k === '냉동' && L.fq > 0.004) { q += L.fq; n++; }
          if (k === '냉장' && L.cq > 0.004) { q += L.cq; n++; }
        } else if ((L.vendor || '기타') === k) { q += L.qty; n++; }
      });
      var w = max ? Math.max(4, Math.round(x.whs[k] / max * 100)) : 0;
      var cls = k === '냉동' ? 'f' : (k === '냉장' ? 'c' : 'f');
      var tp = k === '냉동' ? '-18℃' : (k === '냉장' ? '+4℃' : '');
      h += '<div class="loc"><span class="nm">' + esc(k) + '</span><span class="tp">' + tp + '</span>' +
        '<span class="tr"><span class="' + cls + '" style="width:' + w + '%"></span></span>' +
        '<b>' + nf(q, x.unit === 'kg' ? 2 : 0) + '</b><span class="lc">' + n + '로트</span></div>';
    });
    return h + '</div>';
  }

  /* ----- 재고 화면 동작 ----- */
  /* 정렬 — v3.5.6: 버튼을 누르면 선택 시트, 같은 항목을 다시 누르면 ↑/↓ 반전 */
  var MSORTS = [['q', '중량순'], ['n', '이름순'], ['e', '소비기한순'], ['i', '최근입고순']];
  var MSORT_DEF = { q: -1, n: 1, e: 1, i: -1 };   /* 그 항목의 기본 방향 — −1 내림 · 1 오름 */
  var MSWORDS = {
    q: { '-1': '많은 순', '1': '적은 순' },
    n: { '1': '가나다순', '-1': '역순' },
    e: { '1': '임박한 순', '-1': '여유 많은 순' },
    i: { '-1': '최신순', '1': '오래된 순' }
  };
  function msDirOf(ms, dir) { return (dir === 1 || dir === -1) ? dir : (MSORT_DEF[ms] || 1); }
  function msName(ms) {
    for (var i = 0; i < MSORTS.length; i++) if (MSORTS[i][0] === ms) return MSORTS[i][1];
    return MSORTS[0][1];
  }
  function msArrow(dir) { return dir === 1 ? '↑' : '↓'; }
  function msSortSheet() {
    var f = F();
    var ms = f.msort || 'q', mdir = msDirOf(ms, f.mdir);
    var chk = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12.5 4.5 4.5L19 7.5"/></svg>';
    var rows = MSORTS.map(function (it) {
      var k = it[0], on = k === ms;
      var d = on ? mdir : MSORT_DEF[k];      /* 안 고른 항목은 그 항목의 기본 방향을 보여준다 */
      return '<button class="msort-row' + (on ? ' on' : '') + '" type="button" data-ms="' + k + '"' +
        ' aria-pressed="' + on + '">' +
        '<span class="msort-nm">' + it[1] + '</span>' +
        '<span class="msort-dir"><i>' + msArrow(d) + '</i>' + MSWORDS[k][String(d)] + '</span>' +
        '<span class="msort-ck">' + (on ? chk : '') + '</span></button>';
    }).join('');
    A.openSheet({
      title: '정렬 기준', sub: msName(ms) + ' ' + msArrow(mdir), size: 'narrow',
      body: '<div class="msort-list">' + rows + '</div>' +
        '<p class="msort-hint">같은 항목을 다시 누르면 ↑ · ↓ 가 바뀝니다.</p>',
      mount: function (box, sh) {
        box.querySelectorAll('[data-ms]').forEach(function (b) {
          b.addEventListener('click', function () {
            var k = b.getAttribute('data-ms');
            var g = F();
            if ((g.msort || 'q') === k) g.mdir = -msDirOf(k, g.mdir);   /* 같은 항목 — 방향 반전 */
            else { g.msort = k; g.mdir = MSORT_DEF[k]; }                /* 다른 항목 — 기본 방향 */
            sh.close();
            A.render();
          });
        });
      }
    });
  }
  A.act('stkPick', function (v) {
    var f = F();
    var el = document.querySelector('.ws .ilist');
    f._sc = el ? el.scrollTop : 0;
    f.sel = v;
    f.mdet = A.isMobile();
    A.render();
  });
  A.act('stkBack', function () {
    F().mdet = false;
    A.render();
    try { window.scrollTo(0, F()._sc || 0); } catch (e) { }
  });
  A.act('stkQuick', function (v) {
    var f = F();
    f.quick = (f.quick === v) ? '' : v;
    f.sel = '';
    A.render();
  });
  A.act('stkMore', function () { var f = F(); f.limit = (f.limit || 120) + 200; A.render(); });
  A.act('stkMsort', function (v) {
    var f = F();
    /* 구버전 화면이 data-v 로 특정 기준을 직접 넘기면 그 기준으로 바로 (충돌 없게) */
    if (v === 'q' || v === 'n' || v === 'e' || v === 'i') {
      f.msort = v; f.mdir = MSORT_DEF[v]; A.render(); return;
    }
    msSortSheet();
  });
  A.act('stkWh', function (v) { var f = F(); f.wh = v; A.render(); });
  A.act('stkZero', function (v) { var f = F(); f.zero = !f.zero; A.render(); });
  A.act('stkSrc', function (v) { var f = F(); f.src = v; A.render(); });

  /* 품목 상세의 세 버튼 — 그 품목이 채워진 채로 기존 입력 팝업을 연다 */
  function currentItem() {
    var list = buildItems(), f = F();
    var key = f.cur || f.sel;
    for (var i = 0; i < list.length; i++) if (list[i].key === key) return list[i];
    return null;
  }
  function fifoOf(x, frozenOnly) {
    var best = null;
    x.lots.forEach(function (L) {
      if (L.qty <= 0.004) return;
      if (frozenOnly && (L.kind !== 'raw' || L.fq <= 0.004)) return;
      if (!best) { best = L; return; }
      var ai = L.inD || '9999-99-99', bi = best.inD || '9999-99-99';
      if (ai < bi) best = L;
    });
    return best;
  }
  A.act('docIn', function () {
    var x = currentItem(); if (!x) return;
    A.openIn({ kind: x.grp === 'raw' ? 'raw' : 'fg', name: x.name, code: x.code || '', meat: x.meat || '' });
  });
  A.act('docOut', function () {
    var x = currentItem(); if (!x) return;
    var L = fifoOf(x, false);
    if (!L) { A.toast('재고가 있는 로트가 없습니다.', 'err'); return; }
    if (x.grp === 'raw') A.openOutSheet('raw', L.dbid);
    else if (L.id) A.openOutSheet('fp', L.id);
    else A.openOutSheet(null, null);
  });
  A.act('docThaw', function () {
    var x = currentItem(); if (!x) return;
    var L = fifoOf(x, true);
    if (!L) { A.toast('냉동고에 있는 로트가 없습니다.', 'err'); return; }
    A.openThaw({ lotId: L.dbid });
  });
  A.act('fifoOut', function (v, el) {
    var kind = el ? el.getAttribute('data-kind') : 'raw';
    if (kind === 'raw') A.openOutSheet('raw', Number(v));
    else A.openOutSheet('fp', Number(v));
  });
  A.act('histItem', function () {
    var x = currentItem(); if (!x) return;
    S.hist = S.hist || { kind: 'all', cat: 'all', q: '', from: '', to: '' };
    S.hist.kind = 'all'; S.hist.q = x.name; S.hist.from = ''; S.hist.to = ''; S.hist.preset = 'all';
    A.go('history', x.grp);
  });

  A.VIEWS['stock:bind'] = function (host) {
    var f = F();
    var q = host.querySelector('#stkQ');
    if (q) {
      q.addEventListener('input', function () {
        f.q = q.value; clearTimeout(q._t);
        q._t = setTimeout(function () {
          A.render();
          var n = document.getElementById('stkQ');
          if (n) { n.focus(); n.setSelectionRange(n.value.length, n.value.length); }
        }, 260);
      });
    }
    var sc = host.querySelector('.ilist');
    if (sc && f._sc) sc.scrollTop = f._sc;
  };

  /* ==========================================================================
     ③ 오늘 현황 — 히어로(전체 창고 요약 · 냉동/냉장 비중) + 기존 대시보드
     ========================================================================== */
  var baseDash = A.VIEWS.dash;   /* v3.3 대시보드 — 더 이상 쓰지 않는다(중복 카드 제거) */
  function heroHTML() {
    var t = A.today();
    var rawQ = 0, rawF = 0, rawC = 0, rawLots = 0, fgItems = 0;
    S.ST.lots.forEach(function (l) {
      var q = Number(l.fq || 0) + Number(l.cq || 0);
      if (q <= 0.004) return;
      rawQ += q; rawF += Number(l.fq || 0); rawC += Number(l.cq || 0); rawLots++;
    });
    S.FP.fps.forEach(function (p) { if (Number(p.stock || 0) > 0.0005) fgItems++; });
    var cin = 0, cout = 0, cth = 0;
    S.ST.logs.forEach(function (e) {
      if (e.d !== t) return;
      if (e.t === 'in') cin++;
      else if (e.t === 'thaw' || e.t === 're') cth++;
      else cout++;
    });
    S.FP.fpLogs.forEach(function (g) { if (g.d !== t || g.undone) return; if (g.t === 'IN') cin++; else cout++; });
    var alerts = [];
    try { alerts = A.expiryAlerts() || []; } catch (e) { }
    var over = alerts.filter(function (a) { return a.d !== null && a.d < 0; }).length;
    var d7 = alerts.filter(function (a) { return a.d !== null && a.d >= 0 && a.d <= 7; }).length;
    var fp = rawQ > 0 ? Math.round(rawF / rawQ * 1000) / 10 : 0;
    var cp = rawQ > 0 ? Math.round(1000 - fp * 10) / 10 : 0;
    var wd = ['일', '월', '화', '수', '목', '금', '토'][new Date().getDay()];

    var h = '<div class="dh34"><div class="hl">';
    h += '<div class="hd"><span class="dot"></span>' + esc(A.dFull(t)) + ' (' + wd + ') 기준</div>';
    h += '<h1>오늘 현황</h1>';
    var liveItems = 0;
    try { liveItems = buildItems().filter(function (x) { return x.qty > 0.0005; }).length; } catch (e) { }
    h += '<div class="hsub">전체 창고 ' + nf(rawLots) + '로트 · 재고 있는 품목 ' + nf(liveItems) + '개를 한 화면에</div>';
    h += '</div><div class="hright">';
    h += '<div class="hstat"><em>원료육 재고</em><b>' + nf(rawQ, 2) + '<small>kg</small></b><i>' + nf(rawLots) + '로트</i></div>';
    h += '<div class="hstat"><em>완제품·부재료·부자재</em><b>' + nf(fgItems) + '<small>개</small></b><i>등록 ' + nf(S.FP.fps.length) + '개</i></div>';
    h += '<div class="hstat"><em>오늘 입출고</em><b>' + nf(cin + cout + cth) + '<small>건</small></b><i>입고 ' + cin + ' · 출고 ' + cout + (cth ? ' · 해동 ' + cth : '') + '</i></div>';
    h += '<div class="hstat"><em>소비기한 경보</em><b>' + nf(over + d7) + '<small>로트</small></b><i>' + (over ? '경과 ' + over + ' · ' : '') + 'D-7 ' + d7 + '</i></div>';
    h += '</div>';
    if (rawQ > 0) {
      h += '<div class="hbar"><div class="lg"><span class="sw f"></span>냉동 <b>' + nf(rawF, 2) + ' kg</b><i>' + fp + '%</i>' +
        '<span class="sp"></span>냉장 <b>' + nf(rawC, 2) + ' kg</b><i>' + cp + '%</i></div>' +
        '<div class="trk"><span class="f" style="width:' + fp + '%"></span><span class="c" style="width:' + cp + '%"></span></div></div>';
    }
    h += '</div>';
    return h;
  }
  A.VIEWS.dash = function () {
    var h = heroHTML();
    var t = A.today();

    /* 오늘 입출고 — 진짜 기록만. 히어로에 이미 숫자가 있으니 여기서는 줄만 짧게 */
    var rows = [];
    S.ST.logs.forEach(function (e) {
      if (e.d !== t) return;
      var kd = e.t === 'in' ? '입고' : (e.t === 'out' ? '출고' : (e.t === 're' ? '재냉동' : '해동'));
      rows.push({ at: e.at || '', kd: kd, n: e.n, q: kgv(e.k), cls: e.t === 'in' ? 'blue' : (e.t === 'out' ? 'green' : 'orange') });
    });
    S.FP.fpLogs.forEach(function (g) {
      if (g.d !== t || g.undone) return;
      rows.push({ at: g.at || '', kd: g.t === 'IN' ? '입고' : '출고', n: g.n, q: qty(g.q, g.unit), cls: g.t === 'IN' ? 'blue' : 'green' });
    });
    rows.sort(function (a, b) { return (b.at || '') > (a.at || '') ? 1 : -1; });
    var feed = '';
    if (!rows.length) feed = '<div class="dempty">오늘 등록된 입고 · 출고가 아직 없습니다.</div>';
    else feed = '<div class="dfeed">' + rows.slice(0, 6).map(function (r) {
      return '<button class="df" type="button" data-go="history">' +
        '<span class="dt">' + esc(atTime(r.at)) + '</span>' +
        '<span class="badge ' + r.cls + '">' + esc(r.kd) + '</span>' +
        '<span class="dn">' + esc(r.n) + '</span><span class="dq">' + esc(r.q) + '</span></button>';
    }).join('') + '</div>';

    /* 소비기한 임박 — 경과 · D-30 상위 5 */
    var al = [];
    try { al = A.expiryAlerts() || []; } catch (e) { }
    al = al.filter(function (a) { return a.d !== null && a.d <= 30; })
      .sort(function (a, b) { return a.d - b.d; });
    var ex = '';
    if (!al.length) ex = '<div class="dempty">30일 안에 소비기한이 닥지는 로트가 없습니다.</div>';
    else ex = '<div class="dfeed">' + al.slice(0, 5).map(function (a) {
      return '<button class="df" type="button" data-act="goExpiry">' +
        '<span class="dt">' + (a.d < 0 ? '<b class="hot">' + Math.abs(a.d) + '일 경과</b>' : 'D-' + a.d) + '</span>' +
        '<span class="dn">' + esc(a.n) + '</span>' +
        '<span class="dq">' + esc(a.unit === 'kg' ? kgv(a.q) : qty(a.q, a.unit)) + '</span></button>';
    }).join('') + '</div>';

    h += '<div class="dact">' + A.ioActions() +
      '<span class="spacer"></span>' +
      '<button class="dlink" type="button" data-go="history">입출고 전체 보기 →</button></div>';

    /* 분류별 재고 — 숫자를 또 나열하지 않고, 같은 탭으로 재고 화면에 바로 들어간다 */
    h += '<div class="dcat"><span class="dct">분류별 재고</span>' +
      A.catTabs('', function (v) { return 'data-go="stock" data-arg="' + v + '"'; }) + '</div>';

    h += '<div class="dgrid">' +
      '<section class="dcard"><header><h2>오늘 입출고</h2><b>' + nf(rows.length) + '건</b>' +
      '<button class="dlink sm" type="button" data-go="history">전체</button></header>' + feed + '</section>' +
      '<section class="dcard"><header><h2>소비기한 임박</h2><b>' + nf(al.length) + '로트</b>' +
      '<button class="dlink sm" type="button" data-act="goExpiry">전체</button></header>' + ex + '</section>' +
      '</div>';
    return h;
  };

  /* ==========================================================================
     ④ 품목·거래처 — 상단 서브탭 없음 (v4.0.3)
     --------------------------------------------------------------------------
     전에는 화면 안에 「품목 / 거래처 / 설정 / 변경이력」 4탭을 한 번 더 그렸다.
     같은 네 곳이 왼쪽 사이드바(PC)와 ≡ 메뉴(폰)에 이미 있어 중복이었다.
     이제 화면은 표 하나만 그린다. 이동은 사이드바·≡ 메뉴·하단 탭이 한다.
     ========================================================================== */
  var baseManage = A.VIEWS.manage, baseSettings = A.VIEWS.settings;
  A.VIEWS.manage = function (q) {
    return (baseManage && baseManage(q)) || '';
  };
  A.VIEWS.settings = function (q) {
    return (baseSettings && baseSettings(q)) || '';
  };

  /* ==========================================================================
     ⑤ 상단 셸 동작 — 빠른 입력 · ⌘K 검색 · 알림 · 사용자
     ========================================================================== */
  function popHost() { return $('popHost'); }
  function popClose() { var p = popHost(); if (p) { p.hidden = true; p.innerHTML = ''; } }
  function popOpen(html, cls) {
    var p = popHost(); if (!p) return;
    p.className = 'hpop' + (cls ? ' ' + cls : '');
    p.innerHTML = html;
    p.hidden = false;
  }
  function popIsOpen() { var p = popHost(); return p && !p.hidden; }

  A.act('popClose', function () { popClose(); });

  function quickMenu() {
    var rows = [
      ['in', '입고', '사는 물건을 창고로', 'in', '누르면 입고 등록'],
      ['thaw', '해동·이동', '냉동 ↔ 냉장', 'thermo', '원료육 로트'],
      ['out', '출고', '판매 · 현장 · 택배', 'out', '재고에서 빼기']
    ];
    return '<div class="hp-h">빠른 입력<button class="x" data-act="popClose" style="margin-left:auto;color:#93A1B5">✕</button></div>' +
      rows.map(function (r) {
        return '<button class="hp-r" type="button" data-act="quickGo" data-v="' + r[0] + '">' +
          '<span class="ic ' + (r[0] === 'thaw' ? 'th' : (r[0] === 'out' ? 'ou' : '')) + '">' + ic(r[3]) + '</span>' +
          '<span class="tx">' + r[1] + '<span>' + r[2] + '</span></span>' +
          '<span class="r">' + r[4] + '</span></button>';
      }).join('');
  }
  A.act('quickGo', function (v) {
    popClose();
    if (v === 'in') A.openIn();
    else if (v === 'thaw') A.openThaw();
    else A.openOutSheet(null, null);
  });

  function alertRows() {
    var list = [];
    try { list = A.expiryAlerts() || []; } catch (e) { }
    if (!list.length) {
      return '<div class="hp-h">알림</div><div class="hp-e"><b>알릴 것이 없습니다</b>소비기한이 30일 안으로 닥치는 로트가 없습니다.</div>';
    }
    list.sort(function (a, b) { return (a.d === null ? 9999 : a.d) - (b.d === null ? 9999 : b.d); });
    return '<div class="hp-h">소비기한 알림 · ' + list.length + '건</div><div class="hp-list">' +
      list.slice(0, 8).map(function (a) {
        var t = a.d === null ? '미등록' : (a.d < 0 ? Math.abs(a.d) + '일 경과' : 'D-' + a.d);
        return '<button class="hp-r" type="button" data-act="goExpiry">' +
          '<span class="ic ' + (a.d !== null && a.d <= 7 ? 'ou' : 'nv') + '">' + ic('clock') + '</span>' +
          '<span class="tx">' + esc(a.n) + '<span>' + esc(a.unit === 'kg' ? kgv(a.q) : qty(a.q, a.unit)) + '</span></span>' +
          '<span class="r">' + esc(t) + '</span></button>';
      }).join('') + '</div>' +
      '<div class="hp-sep"></div><button class="hp-r" type="button" data-act="goExpiry"><span class="ic nv">' + ic('arrow') + '</span>소비기한 임박 전체 보기</button>';
  }
  A.act('goExpiry', function () {
    popClose();
    var f = F();
    f.quick = 'exp'; f.tab = 'all'; f.sel = ''; f.mdet = false; f.limit = 120;
    A.go('stock', 'all');
  });

  function userMenu() {
    return '<div class="hp-h">내 계정</div>' +
      '<div style="padding:2px 9px 9px"><div style="font-size:13px;font-weight:800;color:#16233A">' + esc(S.user.name || '사용자') + '</div>' +
      '<div style="font-size:10.5px;color:#93A1B5;margin-top:2px">' + esc(S.user.email || '') + '</div></div>' +
      '<div class="hp-sep"></div>' +
      '<button class="hp-r" type="button" data-act="goManage"><span class="ic nv">' + ic('tag') + '</span><span class="tx">품목·거래처</span></button>' +
      '<button class="hp-r" type="button" data-act="goSettings"><span class="ic nv">' + ic('gear') + '</span><span class="tx">설정 · 이력</span></button>' +
      '<button class="hp-r" type="button" data-act="goExcel"><span class="ic nv">' + ic('xls') + '</span><span class="tx">엑셀 (일괄 · 내보내기)</span></button>' +
      '<button class="hp-r" type="button" data-act="reload"><span class="ic nv">' + ic('refresh') + '</span><span class="tx">서버에서 다시 불러오기</span></button>' +
      '<div class="hp-sep"></div>' +
      '<button class="hp-r" type="button" data-act="logout"><span class="ic nv">' + ic('out') + '</span><span class="tx">로그아웃</span></button>';
  }
  A.act('goManage', function () { popClose(); A.go('manage', 'items'); });
  A.act('goSettings', function () { popClose(); A.go('settings'); });
  A.act('goExcel', function () { popClose(); A.go('excel', 'import'); });

  /* ⌘K 빠른 검색 — 품목 · 로트 · 거래처 */
  function searchHTML(q) {
    var items = buildItems(), hits = [];
    var needle = String(q || '').trim().toLowerCase();
    items.forEach(function (x) {
      if (hits.length >= 12) return;
      var hay = x.name + ' ' + (x.code || '') + ' ' + x.lots.map(function (L) {
        return (L.brand || '') + ' ' + (L.origin || '') + ' ' + (L.vendor || '') + ' ' + (L.lot || '');
      }).join(' ');
      if (!needle || hay.toLowerCase().indexOf(needle) >= 0) hits.push(x);
    });
    var huts = [];
    try {
      (ERP.partnerList() || []).forEach(function (p) {
        if (huts.length >= 4 || p.off) return;
        if (!needle) return;
        /* v3.5.5 — 미사용 거래처는 빠른 검색에서도 뺀다 */
        if (A.partnerOff && A.partnerOff(p.no || p.noFmt || p.n)) return;
        if (String(p.n || '').toLowerCase().indexOf(needle) < 0 && String(p.a || '').toLowerCase().indexOf(needle) < 0) return;
        huts.push(p);
      });
    } catch (e) { }
    var h = '<div style="padding:4px 4px 2px"><div class="pop-search">' +
      '<svg viewBox="0 0 16 16" fill="none" stroke="#93A1B5" stroke-width="1.7"><circle cx="7" cy="7" r="4.3"/><path d="M10.3 10.3 14 14" stroke-linecap="round"/></svg>' +
      '<input type="text" id="popQ" value="' + esc(q || '') + '" placeholder="품목 · 로트 · 브랜드 · 업체" autocomplete="off">' +
      '<kbd>ESC</kbd></div></div>';
    h += '<div id="popRes"><div class="hp-h" style="border:0;margin:2px 0 0">' + (needle ? '검색 결과 ' + hits.length + '개' : '품목 ' + hits.length + '개') + '</div>';
    if (!hits.length) h += '<div class="hp-e"><b>찾는 품목이 없습니다</b>품명 · 코드 · 브랜드 · 업체로 다시 찾아보세요.</div>';
    else {
      h += '<div class="hp-list">' + hits.map(function (x) {
        var cls = x.grp === 'raw' ? (MEAT_CLS[x.meat] || '') : '';
        var ch = x.grp === 'raw' ? (MEAT_CH[x.meat] || '육') : (x.grp === 'fg' ? '완' : (x.grp === 'mat' ? '재' : '자'));
        return '<button class="hp-it" type="button" data-act="popPick" data-v="' + esc(x.key) + '" data-grp="' + x.grp + '">' +
          '<span class="bd ' + cls + '">' + ch + '</span>' +
          '<span class="nm"><b>' + esc(x.name) + '</b><em>' + esc([x.code, x.lots.length + '로트', GRP_SHORT[x.grp]].filter(Boolean).join(' · ')) + '</em></span>' +
          '<span class="kg">' + nf(x.qty, x.unit === 'kg' ? 2 : 0) + '<span style="font-size:9px;color:#93A1B5;font-weight:600"> ' + esc(x.unit) + '</span></span></button>';
      }).join('') + '</div>';
    }
    if (huts.length) {
      h += '<div class="hp-h" style="margin-top:4px">거래처</div>' + huts.map(function (p) {
        return '<button class="hp-it" type="button" data-act="popPartner"><span class="bd">' + esc(String(p.n || '거').slice(0, 1)) + '</span>' +
          '<span class="nm"><b>' + esc(p.n || p.a) + '</b><em>거래처</em></span></button>';
      }).join('');
    }
    return h + '</div>';
  }
  A.act('popPick', function (v, el) {
    var grp = el ? el.getAttribute('data-grp') : 'raw';
    popClose();
    var f = F();
    f.sel = v; f.q = ''; f.quick = ''; f.fl = []; f.mdet = A.isMobile();
    A.go('stock', grp || 'raw');
  });
  A.act('popPartner', function () { popClose(); A.go('manage', 'partners'); });

  function bindPopSearch(host) {
    var q = host.querySelector('#popQ');
    if (!q) return;
    q.focus();
    var all = q.value;
    q.setSelectionRange(all.length, all.length);
    q.addEventListener('input', function () {
      var box = host.querySelector('#popRes');
      var tmp = document.createElement('div');
      tmp.innerHTML = searchHTML(q.value);
      var fresh = tmp.querySelector('#popRes');
      if (box && fresh) box.replaceWith(fresh);
    });
    q.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { popClose(); }
      if (e.key === 'Enter') {
        var v = q.value.trim();
        if (!v) return;
        popClose();
        var f = F();
        f.q = v; f.sel = ''; f.mdet = false;
        A.go('stock', 'all');
      }
    });
  }

  /* 상단 요소 연결 */
  function fixHeader() {
    var quick = $('btnQuick');
    if (quick && !quick._v34) {
      quick._v34 = 1;
      quick.addEventListener('click', function (e) {
        e.stopPropagation();
        if (popIsOpen() && popHost().getAttribute('data-k') === 'quick') { popClose(); return; }
        popHost().setAttribute('data-k', 'quick');
        popOpen(quickMenu());
      });
    }
    var bell = $('btnBell');
    if (bell && !bell._v34) {
      bell._v34 = 1;
      bell.addEventListener('click', function (e) {
        e.stopPropagation();
        if (popIsOpen() && popHost().getAttribute('data-k') === 'bell') { popClose(); return; }
        popHost().setAttribute('data-k', 'bell');
        popOpen(alertRows(), 'wide');
      });
    }
    var usr = $('btnUser');
    if (usr && !usr._v34) {
      usr._v34 = 1;
      usr.addEventListener('click', function (e) {
        e.stopPropagation();
        if (popIsOpen() && popHost().getAttribute('data-k') === 'user') { popClose(); return; }
        popHost().setAttribute('data-k', 'user');
        popOpen(userMenu());
      });
    }
    /* v4.0.6 — 위 로고 · 「미르스타푸드」를 누르면 홈(오늘 현황)으로.
       열려 있는 상단 검색 팝업이나 시트는 닫고 넘어간다. PC·폰 같은 요소(.ab-brand)다. */
    var brand = document.querySelector('.ab-brand');
    if (brand && !brand._v34) {
      brand._v34 = 1;
      brand.setAttribute('role', 'button');
      brand.setAttribute('tabindex', '0');
      brand.setAttribute('title', '홈(오늘 현황)으로');
      brand.setAttribute('aria-label', '미르스타푸드 — 홈(오늘 현황)으로');
      var goHome = function (e) {
        if (e) { e.preventDefault(); e.stopPropagation(); }
        popClose();
        var sx = document.querySelector('#modalRoot .veil .sheet-x');
        if (sx) sx.click();
        A.go('dash', '');
      };
      brand.addEventListener('click', goHome);
      brand.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' || e.key === ' ' || e.key === 'Spacebar') goHome(e);
      });
    }
    var sbox = document.querySelector('.ab-search');
    if (sbox && !sbox._v34) {
      sbox._v34 = 1;
      sbox.addEventListener('click', function (e) {
        if (A.isMobile()) {
          e.preventDefault();
          popHost().setAttribute('data-k', 'search');
          popOpen(searchHTML(''), 'wide');
          bindPopSearch(popHost());
        }
      });
      var inp = $('abSearch');
      if (inp) {
        inp.addEventListener('focus', function () {
          if (popIsOpen() && popHost().getAttribute('data-k') === 'search') { bindPopSearch(popHost()); return; }
          popHost().setAttribute('data-k', 'search');
          popOpen(searchHTML(inp.value), 'wide');
          bindPopSearch(popHost());
        });
      }
    }
    var mm = $('mMenu');
    if (mm && !mm._v34) {
      mm._v34 = 1;
      mm.addEventListener('click', function (e) {
        e.stopPropagation();
        document.body.classList.remove('drawer');   /* ui.js 의 옛 서랍 상태를 지운다 */
        moreSheet();
      });
    }
    if (!document._v34Out) {
      document._v34Out = 1;
      document.addEventListener('click', function (e) {
        if (!popIsOpen()) return;
        if (e.target.closest && (e.target.closest('#popHost') || e.target.closest('.ab-search') ||
          e.target.closest('#btnQuick') || e.target.closest('#btnBell') || e.target.closest('#btnUser'))) return;
        popClose();
      });
      document.addEventListener('keydown', function (e) {
        if ((e.metaKey || e.ctrlKey) && String(e.key).toLowerCase() === 'k') {
          e.preventDefault();
          var inp = $('abSearch');
          if (A.isMobile() || !inp) {
            popHost().setAttribute('data-k', 'search');
            popOpen(searchHTML(''), 'wide');
            bindPopSearch(popHost());
          } else {
            inp.focus();
          }
        }
        if (e.key === 'Escape') popClose();
      });
    }
  }

  /* ==========================================================================
     메뉴 — v4.0.3. 「≡」 시트와 아래 「더보기」 탭이 **역할을 나눈다**
     · ≡ 시트   = 업무 화면 이동 (오늘 현황 · 재고 · 입출고 · 품목 · 거래처)
     · 더보기 = 계정 · 도구 · 설정 (설정 · 변경이력 · 엑셀 · 새로고침 · 로그아웃)
     전에는 두 곳이 글자·아이콘까지 같은 목록을 두 번 보여 줬다 (전수 점검 중복 1번).
     ========================================================================== */
  var VER = 'v4.0.7';
  /* v4.0.7 — 서명 한 벌. 「Built by LCP」 아래 한 톤 낮게 「AI-assisted development」, 그 아래 버전. */
  function signHTML(verText) {
    return '<div class="lcp-foot"><span class="lcp-by">Built by LCP</span>' +
      '<span class="lcp-sub">AI-assisted development</span>' +
      '<span class="lcp-ver">' + esc(verText) + '</span></div>';
  }
  var NAV = [
    ['dash', '', '오늘 현황', '전체 창고 요약 · 오늘 입출고', 'grid'],
    ['stock', 'raw', '재고', '품목 · 로트 · 선입선출', 'box'],
    ['history', '', '입출고', '입고 · 해동·이동 · 출고 내역', 'io'],
    ['manage', 'items', '품목', '품목 등록 · 수정 · 사용/미사용', 'tag'],
    ['manage', 'partners', '거래처', '거래처 등록 · 수정 · 사용/미사용', 'make']
  ];
  function rowOf(m, cls) {
    return '<button class="' + (cls || 'menurow') + '" type="button" data-act="menuGo" data-v="' + m[0] + '" data-arg="' + (m[1] || '') + '">' +
      '<span class="ic">' + ic(m[4]) + '</span>' +
      '<span class="tx"><b>' + m[2] + '</b><span>' + m[3] + '</span></span>' +
      '<span class="go">›</span></button>';
  }
  function navRows(cls) {
    return NAV.map(function (m) { return rowOf(m, cls); }).join('');
  }
  /* 더보기 탭의 도구 줄 — 화면 이동은 menuGo, 동작은 기존 act 그대로 */
  var TOOLS = [
    ['settings', '', '설정', '화면 · 열 · 계정', 'gear'],
    ['manage', 'audit', '변경이력', '누가 무엇을 바꿨나', 'trace'],
    ['excel', 'import', '엑셀', '일괄 입고 · 내보내기', 'xls']
  ];
  function toolRows(cls) {
    var c = cls || 'menurow';
    return TOOLS.map(function (m) {
      return '<button class="' + c + '" type="button" data-act="menuGo" data-v="' + m[0] + '" data-arg="' + (m[1] || '') + '">' +
        '<span class="ic ' + (m[4] === 'xls' ? 'nv' : '') + '">' + ic(m[4]) + '</span>' +
        '<span class="tx"><b>' + m[2] + '</b><span>' + m[3] + '</span></span>' +
        '<span class="go">›</span></button>';
    }).join('') +
      '<button class="' + c + '" type="button" data-act="reload"><span class="ic nv">' + ic('refresh') + '</span>' +
      '<span class="tx"><b>서버에서 다시 불러오기</b><span>DB에서 최신으로</span></span><span class="go">›</span></button>' +
      '<button class="' + c + '" type="button" data-act="logout"><span class="ic nv">' + ic('out') + '</span>' +
      '<span class="tx"><b>로그아웃</b></span><span class="go">›</span></button>';
  }
  A.act('menuGo', function (v, el) {
    popClose();
    A.go(v, (el && el.getAttribute('data-arg')) || '');
  });
  /* 아래 「더보기」 탭 화면 — 계정 · 도구 · 설정 (≡ 메뉴와 겹치지 않는다) */
  A.VIEWS.more = function () {
    var u = S.user || {}, nm = u.name || '사용자';
    return '<div class="menupage">' +
      '<div class="mp-who"><span class="mp-av">' + esc(String(nm).slice(0, 1)) + '</span>' +
      '<span class="mp-tx"><b>' + esc(nm) + '</b><em>' + esc(u.email || '') + '</em></span></div>' +
      '<div class="menut">도구 · 설정</div><div class="menulist">' + toolRows() + '</div>' +
      signHTML('미르스타푸드 ERP ' + VER) + '</div>';
  };

  /* ≡ 햄버거 — 업무 화면 이동만 (도구·설정은 더보기 탭) */
  function moreSheet() {
    var body = '<div class="menulist">' + navRows() + '</div>' +
      '<p class="menufoot" style="margin:12px 2px 0">도구 · 설정은 아래 「더보기」 탭에 있습니다.</p>' +
      signHTML(VER);
    A.openSheet({
      title: '메뉴', sub: VER + ' · 화면 이동', body: body,
      footer: '<button class="btn ghost" data-x="cancel">닫기</button>',
      mount: function (box, sh) {
        box.querySelector('[data-x="cancel"]').onclick = sh.close;
        box.querySelectorAll('[data-act]').forEach(function (b) {
          b.addEventListener('click', function () { setTimeout(sh.close, 0); });
        });
      }
    });
  }

  /* ==========================================================================
     폰 입출고 — 유형 · 분류 · 기간을 [필터] 시트 하나에 접는다
     ========================================================================== */
  function p2d(n) { return (n < 10 ? '0' : '') + n; }
  function ymd(dt) { return dt.getFullYear() + '-' + p2d(dt.getMonth() + 1) + '-' + p2d(dt.getDate()); }
  function rangeOf(p) {
    var t = new Date(), y = t.getFullYear(), m = t.getMonth(), d = t.getDate();
    if (p === 'today') return [ymd(t), ymd(t)];
    if (p === 'week') { var w = (t.getDay() + 6) % 7; return [ymd(new Date(y, m, d - w)), ymd(new Date(y, m, d - w + 6))]; }
    if (p === 'month') return [ymd(new Date(y, m, 1)), ymd(new Date(y, m + 1, 0))];
    return ['', ''];
  }
  function histFilter() {
    var F = S.hist || (S.hist = { kind: 'all', cat: 'all', q: '', from: '', to: '' });
    var d = { kind: F.kind || 'all', cat: F.cat || 'all', from: F.from || '', to: F.to || '', preset: F.preset || '' };
    var K = [['all', '전체'], ['in', '입고'], ['out', '출고'], ['thaw', '해동·이동']];
    var P = [['today', '오늘'], ['week', '이번주'], ['month', '이번달'], ['all', '전체']];

    function paint(host) {
      var f = host.querySelector('#hfFrom'), t = host.querySelector('#hfTo');
      if (f) d.from = A.parseSmartDate(f.value.trim()) || '';
      if (t) d.to = A.parseSmartDate(t.value.trim()) || '';
      host.innerHTML =
        '<div class="hfs-t">유형</div><div class="chips hfchips">' + K.map(function (k) {
          return '<button class="chip soft' + (d.kind === k[0] ? ' on' : '') + '" type="button" data-hfk="' + k[0] + '">' + k[1] + '</button>';
        }).join('') + '</div>' +
        '<div class="hfs-t">분류</div>' + A.catTabs(d.cat, function (v) { return 'data-hfc="' + v + '"'; }) +
        '<div class="hfs-t">기간</div><div class="chips hfchips">' + P.map(function (p) {
          var on = d.preset ? d.preset === p[0] : (p[0] === 'all' && !d.from && !d.to);
          return '<button class="chip soft' + (on ? ' on' : '') + '" type="button" data-hfp="' + p[0] + '">' + p[1] + '</button>';
        }).join('') + '</div>' +
        '<div class="hfs-d">' + A.dateInput(d.from, 'hfFrom', '시작일') + '<span class="periodsep">~</span>' + A.dateInput(d.to, 'hfTo', '끝일') + '</div>';
      A.bindDates(host);
      host.querySelectorAll('[data-hfk]').forEach(function (b) {
        b.onclick = function () { d.kind = b.getAttribute('data-hfk'); paint(host); };
      });
      host.querySelectorAll('[data-hfc]').forEach(function (b) {
        b.onclick = function () { d.cat = b.getAttribute('data-hfc'); paint(host); };
      });
      host.querySelectorAll('[data-hfp]').forEach(function (b) {
        b.onclick = function () {
          var p = b.getAttribute('data-hfp'), r = rangeOf(p);
          d.from = r[0]; d.to = r[1]; d.preset = (p === 'all' ? '' : p);
          paint(host);
        };
      });
    }

    A.fOpenSheet('history', {
      title: '필터', hint: '유형 · 분류 · 기간을 고르고, 필요하면 아래에 검색 조건을 더하세요.',
      before: '<div class="hfs" id="hfBox"></div>',
      mount: function (box) {
        var host = box.querySelector('#hfBox');
        paint(host);
        var reset = box.querySelector('[data-x="reset"]');
        if (reset) reset.addEventListener('click', function () {
          d.kind = 'all'; d.cat = 'all'; d.from = ''; d.to = ''; d.preset = ''; paint(host);
        });
      },
      apply: function () {
        F.kind = d.kind || 'all'; F.cat = d.cat || 'all';
        F.from = d.from || ''; F.to = d.to || ''; F.preset = d.preset || '';
        if (F.cat !== 'raw' && F.kind === 'thaw') F.kind = 'all';
      }
    });
  }
  var baseFOpen = A.ACTS.fOpen;
  A.act('fOpen', function (v) {
    if (v === 'history' && A.isMobile()) { histFilter(); return; }
    if (baseFOpen) baseFOpen(v);
  });

  /* 위 탭 활성 · 본문 화면 표시 */
  function updateTop() {
    var v = S.view, q = S.q[v] || '';
    document.body.setAttribute('data-view', v);
    /* 재고 상세(폰)일 때만 상단 + 를 숨긴다 — 다른 화면으로 가면 곧바로 해제 */
    try {
      document.body.classList.toggle('stk-doc',
        v === 'stock' && A.isMobile() && !!(S.stk && S.stk.mdet));
    } catch (e) { }
    var on = v === 'dash' ? 'dash' : ((v === 'stock' || v === 'expiry') ? 'stock' :
      (v === 'history' ? 'history' : ((v === 'manage' || v === 'settings' || v === 'excel' || v === 'more' || v === 'input') ? 'manage' : '')));
    var nav = $('topNav');
    if (nav) nav.querySelectorAll('.titem').forEach(function (b) {
      b.classList.toggle('on', b.getAttribute('data-top') === on);
    });
    try {
      var n = A.expiryAlerts ? A.expiryAlerts().length : 0;
      var dot = $('bellDot'); if (dot) dot.hidden = !n;
      var nd = $('navDot'); if (nd) nd.style.display = n ? '' : 'none';
    } catch (e) { }
  }

  /* 옛 해시 경로 — 대시보드 / 재고로 안전하게 */
  var LEGACY = { raw: ['stock', 'raw'], fp: ['stock', 'fg'], fg: ['stock', 'fg'], mat: ['stock', 'mat'],
    sub: ['stock', 'sub'], lot: ['stock', 'raw'], lots: ['stock', 'raw'], stock: ['stock', 'raw'],
    io: ['history', ''], input: ['history', ''], history: ['history', ''], expiry: ['expiry', 'all'],
    items: ['manage', 'items'], partners: ['manage', 'partners'], settings: ['settings', ''],
    excel: ['excel', 'import'], more: ['more', ''], dash: ['dash', ''] };
  A.legacyRoute = function () {
    var h = String(location.hash || '').replace(/^#\/?/, '');
    if (!h) return;
    var seg = h.split('/').slice(0, 2);
    if (h.indexOf('/') === 0) return;   /* 이미 새 형식(#/view/arg) */
    var m = LEGACY[seg[0]];
    if (!m) { A.go('dash', ''); return; }
    var arg = seg[1] && LEGACY[seg[1]] ? LEGACY[seg[1]][1] : m[1];
    A.go(m[0], arg || '');
  };

  /* ⑥ 부팅 — 화면이 그려질 때마다 상단 상태를 맞춘다 */
  var obs = new MutationObserver(function () { updateTop(); });
  function init() {
    fixHeader();
    updateTop();
    var t = $('pageTitle');
    if (t) obs.observe(t, { childList: true, characterData: true, subtree: true });
    /* 로그인 뒤 첫 렌더에도 한 번 더 */
    setTimeout(function () {
      fixHeader(); updateTop();
      if (A.S.booted) { try { A.legacyRoute(); } catch (e) { } }
    }, 600);
    setTimeout(function () { fixHeader(); updateTop(); }, 1800);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
