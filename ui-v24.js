/* ============================================================================
   미르스타푸드 ERP v3.0 · 입출고 화면
   ----------------------------------------------------------------------------
   왼쪽 [입출고]. 원료육(tx_logs)과 완제품·부재료·부자재(fp_logs)를 한 표에 모은다.
   위에 [+ 입고] [+ 해동·이동] [+ 출고] [엑셀] — 누르면 그 자리에서 입력 팝업.
   표: 기간 · 유형 · 4대 분류 필터, 검색, 3단 정렬, 우클릭 값 필터, 수정/삭제.
   ========================================================================== */
(function () {
  'use strict';
  var A = App, S = A.S;
  var esc = A.esc, nf = A.nf, kgv = A.kg, qty = A.qty;

  function filt() { return S.hist = S.hist || { kind: 'all', cat: 'all', q: '', from: '', to: '' }; }
  function badge(t, k) { return '<span class="badge ' + (k || '') + '">' + esc(t) + '</span>'; }

  var KINDS = [
    ['all', '전체'], ['in', '입고'], ['out', '출고'], ['thaw', '해동 · 이동']
  ];
  var KINDNAME = { all: '전체', in: '입고', out: '출고', thaw: '해동·이동' };
  var CATNAME = { all: '전체', raw: '원료육', fg: '완제품', mat: '부재료', sub: '부자재' };

  /* ---------------------- 공통 부품 — 전 화면이 같은 규격으로 쓴다 ----------------------
     작업 흐름 순서는 언제나 [입고] → [해동·이동] → [출고]이고, 아이콘은 + 하나로 통일한다. */
  var PLUS = '<svg class="i-ic" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2.1" ' +
    'stroke-linecap="round" aria-hidden="true"><path d="M8 3.3v9.4M3.3 8h9.4"/></svg>';
  A.ioBtn = function (act, v, label, primary, dis) {
    return '<button class="io-btn' + (primary ? ' primary' : '') + '" type="button" data-act="' + act + '"' +
      (v != null && v !== '' ? ' data-v="' + v + '"' : '') + (dis ? ' disabled aria-disabled="true" title="원료육에서만 쓰는 작업입니다"' : '') +
      '>' + PLUS + '<span>' + label + '</span></button>';
  };
  A.ioActions = function (acts) {
    acts = acts || [['io', 'in', '입고', 1], ['io', 'thaw', '해동·이동', 0], ['io', 'out', '출고', 0]];
    return '<div class="iogroup" role="group" aria-label="입출고 작업">' +
      acts.map(function (a) { return A.ioBtn(a[0], a[1], a[2], a[3], a[4]); }).join('') + '</div>';
  };
  /* 4대 분류 탭 — 재고 · 입출고 · 품목 · 오늘 현황이 모두 이 부품 하나를 쓴다 */
  var CATS5 = [['all', '전체'], ['raw', '원료육'], ['fg', '완제품'], ['mat', '부재료'], ['sub', '부자재']];
  A.CATS5 = CATS5;
  A.catTabs = function (cur, attrFn, counts, cls) {
    cur = cur || 'all';
    return '<div class="cattabs' + (cls ? ' ' + cls : '') + '" role="tablist" aria-label="분류">' +
      CATS5.map(function (c) {
        var on = cur === c[0], n = counts ? counts[c[0]] : null;
        return '<button class="cat' + (on ? ' on' : '') + '" type="button" role="tab" aria-selected="' + on + '" ' +
          (attrFn ? attrFn(c[0]) : '') + '>' + c[1] + (n != null && n !== '' ? '<b>' + n + '</b>' : '') + '</button>';
      }).join('') + '</div>';
  };
  function periodLabel(F) {
    if (F.preset) return { today: '오늘', week: '이번주', month: '이번달' }[F.preset] || '기간';
    var f = F.from ? A.dShort2(F.from) : '', t = F.to ? A.dShort2(F.to) : '';
    if (f && t) return f + '~' + t;
    if (f) return f + '~';
    if (t) return '~' + t;
    return '';
  }
  /* 기간 프리셋 — 시작일·끝일과 같은 값만 본다 */
  var PRESETS = [['today', '오늘'], ['week', '이번주'], ['month', '이번달'], ['all', '전체']];
  function p2(n) { return (n < 10 ? '0' : '') + n; }
  function pd(dt) { return dt.getFullYear() + '-' + p2(dt.getMonth() + 1) + '-' + p2(dt.getDate()); }
  function presetRange(p) {
    var t = new Date(), y = t.getFullYear(), m = t.getMonth(), d = t.getDate();
    if (p === 'today') return [pd(t), pd(t)];
    if (p === 'week') { var w = (t.getDay() + 6) % 7; return [pd(new Date(y, m, d - w)), pd(new Date(y, m, d - w + 6))]; }
    if (p === 'month') return [pd(new Date(y, m, 1)), pd(new Date(y, m + 1, 0))];
    return ['', ''];
  }
  function presetOn(F, p) {
    if (F.preset) return F.preset === p;
    return p === 'all' && !F.from && !F.to;
  }
  function kdOf(e) {
    if (e.t === 'in') return { k: 'in', t: '입고', b: 'blue' };
    if (e.t === 'thaw' || e.t === 're') return { k: 'thaw', t: e.t === 're' ? '재냉동' : '해동', b: 'orange' };
    return { k: 'out', t: '출고', b: 'green' };
  }

  A.VIEWS.history = function (q) {
    var F = filt();
    /* 사이드바 모듈(원료육 · 완제품 · 부재료 · 부자재·기타)에서 열면 그 분류로 바로 걸러진다 */
    if (q === 'all' || CATNAME[q]) { F.cat = q; }
    if (F.cat !== 'raw' && F.kind === 'thaw') F.kind = 'all';   /* 해동은 원료육에만 */
    var rows = [], i;
    for (i = 0; i < S.ST.logs.length; i++) {
      var e = S.ST.logs[i], kd = kdOf(e);
      rows.push({
        id: 'r' + e.dbid, src: 'raw', rid: e.dbid, kind: kd.k, kd: kd.t, kc: kd.b, cat: 'raw', catn: '원료육',
        d: e.d, at: e.at || '', n: e.n,
        lot: ERP.moveName(e) + (e.i ? ' · 입고 ' + A.dShort2(e.i) : ''),
        partner: e.t === 'in' ? e.v : (e.p || ''),
        q: kgv(e.k), qk: Number(e.k) || 0, unit: 'kg', whName: e.w === 'C' ? '냉장' : '냉동',
        note: A.cleanNote(e.note) || (e.t === 'in' ? (e.b || '') : ''),
        who: e.worker || '', lid: e.lid ? Number(e.lid) : null, fid: null, _cls: 'data'
      });
    }
    for (i = 0; i < S.FP.fpLogs.length; i++) {
      var g = S.FP.fpLogs[i];
      if (g.undone) continue;
      var grp = A.fpGroupOfCode ? A.fpGroupOfCode(g.code, g.cat) : 'fg';
      rows.push({
        id: 'f' + g.id, src: 'fp', rid: g.id, kind: g.t === 'IN' ? 'in' : 'out',
        kd: g.t === 'IN' ? '입고' : '출고', kc: g.t === 'IN' ? 'blue' : 'green',
        cat: grp, catn: (grp === 'fg' ? '완제품' : (grp === 'mat' ? '부재료' : '부자재')),
        d: g.d, at: g.at || '', n: g.n,
        lot: (g.lot || (g.cat || '')),
        partner: g.p || (g.t === 'OUT' && /현장/.test(g.p || '') ? g.p : ''),
        q: qty(g.q, g.unit), qk: Number(g.q) || 0, unit: g.unit, whName: '',
        note: A.cleanNote(g.note), who: g.worker || '',
        lid: null, fid: g.lotId ? Number(g.lotId) : null, _cls: 'data'
      });
    }
    rows.sort(function (a, b) { return (b.d + (b.at || '')) > (a.d + (a.at || '')) ? 1 : -1; });

    var all = rows.length;
    /* 유형(kind) 빼고 나머지 조건으로 먼저 거른다 — 폰 유형 칩의 숫자가 이 목록에서 나온다 */
    var pre = rows.filter(function (r) {
      if (F.cat !== 'all' && r.cat !== F.cat) return false;
      if (F.from && r.d < F.from) return false;
      if (F.to && r.d > F.to) return false;
      if (F.q && !ERP.textHit(r.n + ' ' + r.partner + ' ' + r.note + ' ' + r.who + ' ' + r.lot, F.q)) return false;
      if (!A.fMatch(F.fl, { n: r.n, cat: r.catn, kind: r.kd, wh: r.whName, partner: r.partner, who: r.who, note: r.note, lot: r.lot })) return false;
      return true;
    });
    var list = pre.filter(function (r) { return F.kind === 'all' || r.kind === F.kind; });

    var applied = '';
    if (F.kind !== 'all') applied += '<button class="fchip" type="button" data-act="histKind" data-v="all">유형: <b>' + esc(KINDNAME[F.kind] || F.kind) + '</b><span class="fx">×</span></button>';
    if (F.cat !== 'all') applied += '<button class="fchip" type="button" data-act="histCat" data-v="all">분류: <b>' + esc(CATNAME[F.cat] || F.cat) + '</b><span class="fx">×</span></button>';
    var pl = periodLabel(F);
    if (pl) applied += '<button class="fchip" type="button" data-act="histPreset" data-v="all">기간: <b>' + esc(pl) + '</b><span class="fx">×</span></button>';
    var fchips = A.fBarChips('history');
    var countTxt = nf(list.length) + ' / ' + nf(all) + '건';
    var searchBox = '<div class="search"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/></svg>' +
      '<input type="text" id="histQ" value="' + esc(F.q) + '" placeholder="품목 · 거래처 · 로트 · 작업자">';
    if (F.q) searchBox += '<button class="x" type="button" data-act="histClearQ" aria-label="검색어 지우기">×</button>';
    searchBox += '</div>';

    /* 머리 — 액션(입고 → 해동·이동 → 출고) · 엑셀 · 필터. 모든 화면이 같은 규격 */
    var h = '';

    if (A.isMobile()) {
      /* 폰 (v3.5 시안 1번) — 제목 + [필터] / 38px 액션 3개 / 검색 / 유형 칩 / 중량 합계 띠 */
      var per0 = periodLabel(F);
      var msub = nf(list.length) + '건' + (per0 ? ' · ' + per0 : (F.from || F.to ? '' : ' · 전체 기간'));

      /* 유형 칩 숫자 — 유형만 빼고 같은 조건의 목록에서 센다 */
      var kc = { all: pre.length, in: 0, thaw: 0, out: 0 };
      pre.forEach(function (r) { if (kc[r.kind] !== undefined) kc[r.kind]++; });
      var kindsHTML = '';
      [['all', '전체'], ['in', '입고'], ['thaw', '해동'], ['out', '출고']].forEach(function (x) {
        if (x[0] === 'thaw' && F.cat !== 'raw' && F.cat !== 'all') return;
        if (x[0] === 'thaw' && !kc.thaw && F.kind !== 'thaw') return;
        kindsHTML += '<button class="kc' + (F.kind === x[0] ? ' on' : '') + '" type="button" data-act="histKind" data-v="' + x[0] + '">' +
          x[1] + ' <b>' + nf(kc[x[0]] || 0) + '</b></button>';
      });

      /* 중량 합계 띠 — 지금 보이는 줄의 kg만 */
      var bd = { in: 0, out: 0, thaw: 0 };
      list.forEach(function (r) {
        if (r.unit !== 'kg') return;
        if (r.kind === 'in') bd.in += r.qk || 0;
        else if (r.kind === 'thaw') bd.thaw += r.qk || 0;
        else bd.out += r.qk || 0;
      });
      var bandHTML = '';
      if (list.some(function (r) { return r.unit === 'kg'; })) {
        bandHTML = '<div class="mband">' +
          '<span class="bi"><em>입고</em><b>' + nf(bd.in, 2) + '</b><i>kg</i></span>' +
          '<span class="bi"><em>출고</em><b>' + nf(bd.out, 2) + '</b><i>kg</i></span>' +
          (bd.thaw || F.cat === 'raw' || F.cat === 'all'
            ? '<span class="bi"><em>해동</em><b>' + nf(bd.thaw, 2) + '</b><i>kg</i></span>' : '') +
          '</div>';
      }

      h = '<div class="mhist">' +
        '<div class="mhead"><div class="mh-l"><h1>입출고</h1><p>' + esc(msub) + '</p></div>' +
        A.fBarBtn('history') + '</div>' +
        '<div class="qa">' + A.ioActions() + '</div>' +
        '<div class="srow">' + searchBox + '</div>' +
        '<div class="kinds">' + kindsHTML + '</div>' +
        bandHTML;
      if (applied || fchips) h += '<div class="mchiprow"><span class="fchips">' + applied + '</span>' + fchips + '</div>';
    } else {
      h = '<div class="toolbar iohead">' + A.ioActions() +
        '<button class="btn sm ghost" type="button" data-go="excel">엑셀</button>' +
        '<div class="spacer"></div>' + A.fBarBtn('history') +
        '<span class="tiny muted hcount">' + countTxt + '</span></div>';
      h += '<div class="toolbar filterbar">' + searchBox +
        '<span class="tiny muted">유형</span><div class="chips">' + KINDS.map(function (x) {
          if (x[0] === 'thaw' && F.cat !== 'raw' && F.cat !== 'all') return '';
          return '<button class="chip soft' + (F.kind === x[0] ? ' on' : '') + '" data-act="histKind" data-v="' + x[0] + '">' + x[1] + '</button>';
        }).join('') + '</div>' +
        '<span class="tiny muted">분류</span>' +
        A.catTabs(F.cat, function (v) { return 'data-act="histCat" data-v="' + v + '"'; }) +
        '<div class="spacer"></div>' +
        A.colBtn('history') +
        '</div>' +
        '<div class="toolbar periodbar">' +
        '<span class="tiny muted">기간</span><div class="chips">' + PRESETS.map(function (x) {
          return '<button class="chip period' + (presetOn(F, x[0]) ? ' on' : '') + '" data-act="histPreset" data-v="' + x[0] + '">' + x[1] + '</button>';
        }).join('') + '</div>' +
        A.dateInput(F.from, 'histFrom', '시작일') +
        '<span class="periodsep">~</span>' +
        A.dateInput(F.to, 'histTo', '끝일') +
        (F.from || F.to ? '<button class="btn sm ghost" data-act="histClear" type="button">기간 해제</button>' : '') +
        '<div class="spacer"></div>' +
        '<span class="tiny muted">' + countTxt + '</span>' +
        '</div>';
    }

    /* 폰 — 시안 1번 그대로 2줄 헤어라인 (1줄: 품목명 + 수량 / 2줄: 날짜 · 구분 · 거래처) */
    if (A.isMobile()) {
      var sm = '<div class="mlist hlist">';
      if (!list.length) sm += '<div class="empty"><b>입출고 기록이 없습니다</b>입고를 등록하면 여기부터 쌓입니다.</div>';
      list.slice(0, 200).forEach(function (r) {
        sm += '<button class="mrow" type="button" data-act="histOpen" data-v="' + r.src + ':' + r.rid + '">' +
          '<span class="l1"><b class="nm">' + esc(r.n) + '</b><span class="qty">' +
          (r.unit === 'kg' ? '<b>' + nf(r.qk || 0, 2) + '</b><i>kg</i>' : '<b>' + esc(r.q) + '</b>') +
          '</span></span>' +
          '<span class="l2"><span class="dt">' + A.dShort2(r.d) + '</span>' +
          '<span class="bd ' + esc(r.kind) + '">' + esc(r.kd) + '</span>' +
          (r.partner ? '<span class="pt">' + esc(r.partner) + '</span>' : '') + '</span></button>';
      });
      if (list.length > 200) sm += '<p class="hint" style="margin:8px 2px">최근 200건만 보입니다 — 검색이나 기간으로 좁혀 보세요.</p>';
      return h + sm + '</div></div>';
    }

    var cols = [
      { k: 'd', t: '일자', w: 86, html: function (r) { return A.dShort2(r.d); } },
      { k: 'kd', t: '구분', w: 64, html: function (r) { return badge(r.kd, r.kc); } },
      { k: 'catn', t: '분류', w: 68, c: true },
      { k: 'n', t: '품명', w: 200, html: function (r) { return '<span class="nm" title="' + esc(r.n) + '">' + esc(r.n) + '</span>'; } },
      /* 한 줄로 고정 — 비고가 길어 줄 높이가 들쭉날쭉해지던 것. 전체 글은 hover(title)와 수정 창에서 */
      { k: 'lot', t: '로트 · 창고', w: 168, html: function (r) { return '<span class="mono" style="font-size:11.5px;color:#4A5A73" title="' + esc(r.lot) + '">' + esc(r.lot) + '</span>'; } },
      { k: 'partner', t: '거래처 · 출고처', w: 150, html: function (r) { return '<span title="' + esc(r.partner || '-') + '">' + esc(r.partner || '-') + '</span>'; } },
      { k: 'q', t: '수량', w: 82, r: true },
      { k: 'note', t: '비고', w: 200, html: function (r) { return '<span class="muted" title="' + esc(r.note || '') + '">' + esc(r.note || '') + '</span>'; } },
      { k: 'who', t: '작업자', w: 64, c: true },
      { k: '_act', t: '작업', w: 104, c: true, sort: false, html: function (r) {
        return '<span class="tacts">' +
          (r.src === 'raw' ? '<button type="button" class="tact" data-act="histEdit" data-v="' + r.rid + '">수정</button>'
                           : '<button type="button" class="tact" data-act="histEditFp" data-v="' + r.rid + '">수정</button>') +
          '<button type="button" class="tact danger" data-act="histDel" data-v="' + r.src + ':' + r.rid + '">삭제</button></span>';
      } }
    ];

    var CAP = 500;
    var sorted = A.sortRows(list, 'history', cols);
    var cap = sorted.length > CAP;
    h += '<div class="card" style="margin-top:10px"><div class="card-b flush">' + A.tableHTML(cols, cap ? sorted.slice(0, CAP) : sorted, {
      key: 'history', sort: 'd', dir: -1,
      emptyTitle: '입출고 기록이 없습니다', empty: '입고를 등록하면 여기부터 쌓입니다.',
      foot: nf(list.length) + '건' + (cap ? ' 중 최근 ' + CAP + '줄만 표시 — 검색이나 기간으로 좁혀 보세요' : ''),
      onRow: function (r) { histOpen(r); }
    }) + '</div></div>';
    return h;
  };

  /* 한 줄을 누르면 그 로트/품목이 열린다 */
  function histOpen(r) {
    if (r.src === 'raw' && r.lid) { A.ACTS.lotSheet && A.ACTS.lotSheet(r.lid); return; }
    if (r.src === 'fp' && r.fid) { A.ACTS.fpSheet && A.ACTS.fpSheet(r.fid); return; }
    if (r.src === 'fp') { A.toast('로트 연결이 없는 예전 기록입니다.', 'err'); }
  }
  A.act('histOpen', function (v) {
    var p = String(v).split(':'), id = Number(p[1]), i;
    /* 폰 목록은 그 줄(log id)을 넘긴다 — 로그를 찾아 그 줄 상세·수줕 시트를 연다.
       (예전에는 log id를 lot id로 착각해 아무것도 열리지 않았다) */
    if (p[0] === 'raw') {
      for (i = 0; i < S.ST.logs.length; i++) {
        if (Number(S.ST.logs[i].dbid) === id) { A.ACTS.histEdit(id); return; }
      }
      return;
    }
    if (p[0] === 'fp') {
      for (i = 0; i < S.FP.fpLogs.length; i++) {
        if (Number(S.FP.fpLogs[i].id) === id) {
          var g = S.FP.fpLogs[i];
          if (g.lotId && A.fpLotById(Number(g.lotId))) { A.ACTS.fpSheet(Number(g.lotId)); return; }
          A.toast('로트 연결이 없는 예전 기록입니다.', 'err');
          return;
        }
      }
    }
  });

  /* 원료육 입출고 줄 수정 — 날짜 · 중량 · 창고 · 출고처 · 비고 */
  A.act('histEdit', function (v) {
    var id = Number(v), e = null, i;
    for (i = 0; i < S.ST.logs.length; i++) if (Number(S.ST.logs[i].dbid) === id) { e = S.ST.logs[i]; break; }
    if (!e) { A.toast('그 줄을 찾지 못했습니다.', 'err'); return; }
    var isIn = e.t === 'in';
    var body = '<div class="stat-line"><span>' + esc(e.n) + '</span><span>' + badge(isIn ? '입고' : (e.t === 'thaw' || e.t === 're' ? (e.t === 're' ? '재냉동' : '해동') : '출고'),
        isIn ? 'blue' : 'green') + '</span>' +
      (A.isMobile() && e.worker ? '<span>작업자 <b>' + esc(e.worker) + '</b></span>' : '') + '</div>' +
      '<div class="fgrid">' +
      '<label class="field"><span>날짜</span>' + A.dateInput(e.d, 'heDate') + '</label>' +
      '<label class="field"><span>중량(kg)</span><input class="inp r" id="heKg" inputmode="decimal" value="' + e.k + '"></label>' +
      (isIn
        ? '<label class="field"><span>보관</span><select class="inp" id="heWh"><option value="F"' + (e.wh === 'F' ? ' selected' : '') + '>냉동고</option><option value="C"' + (e.wh === 'C' ? ' selected' : '') + '>냉장고</option></select></label>'
        : '<label class="field"><span>출고처</span><input class="inp" id="heDest" value="' + esc(e.p || '') + '"></label>') +
      '</div>' +
      '<label class="field" style="margin-top:10px"><span>비고</span><input class="inp" id="heNote" value="' + esc(A.cleanNote(e.note) || '') + '"></label>' +
      '<p class="hint" style="margin:8px 0 0">중량을 바꾸면 그 로트 재고도 같이 조정됩니다. 바꾼 내용은 변경이력에 남습니다.</p>';
    A.openSheet({
      title: '입출고 수정', sub: e.n, body: body,
      footer: '<button class="btn ghost" data-x="cancel">취소</button><div class="spacer"></div><button class="btn primary" data-x="save">저장</button>',
      mount: function (box, sh) {
        box.querySelector('[data-x="cancel"]').onclick = sh.close;
        box.querySelector('[data-x="save"]').onclick = function () {
          var dt = box.querySelector('#heDate').value.trim();
          var date = dt ? A.parseSmartDate(dt) : e.d;
          var kgv2 = Number(box.querySelector('#heKg').value || 0);
          if (!date) { A.toast('날짜를 확인해 주세요.', 'err'); return; }
          if (!(kgv2 > 0)) { A.toast('중량을 입력하세요.', 'err'); return; }
          var wh = isIn ? box.querySelector('#heWh').value : e.wh;
          var dest = isIn ? (e.p || '') : box.querySelector('#heDest').value.trim();
          var note = box.querySelector('#heNote').value.trim();
          var btn = box.querySelector('[data-x="save"]'); btn.disabled = true;
          SB.db.update({ logId: id, date: date, kg: kgv2, price: e.price || 0, wh: wh,
            dest_type: e.dt || (isIn ? '' : 'vendor'), dest: dest, note: note }).then(function () {
            return SB.db.auditAdd({
              action_type: '정보수정', target_type: '입출고', target_id: 'tx:' + id, product_name: e.n,
              summary: '입출고 줄 수정 (' + A.dShort2(e.d) + ' ' + e.k + 'kg → ' + A.dShort2(date) + ' ' + kgv2 + 'kg)',
              before_val: e.d + ' ' + e.k, after_val: date + ' ' + kgv2, reason: '입출고 수정',
              actor_email: S.user.email || '', actor_name: S.user.name || ''
            }).then(null, function () { return null; });
          }).then(function () {
            sh.close(); A.toast('수정했습니다.', 'ok'); A.load({ force: true });
          }, function (err) { btn.disabled = false; A.toast((err && err.message) || '수정하지 못했습니다.', 'err', 6000); });
        };
      }
    });
  });

  /* v4.0.5 — 완제품·부재료·부자재 입출고 줄 수정 (날짜 · 거래처 · 비고)
     수량은 재고가 같이 움직이므로 여기서 고치지 않고 [삭제] 후 다시 넣게 한다. */
  A.act('histEditFp', function (v) {
    var id = Number(v), g = null, i;
    for (i = 0; i < S.FP.fpLogs.length; i++) if (Number(S.FP.fpLogs[i].id) === id) { g = S.FP.fpLogs[i]; break; }
    if (!g) { A.toast('그 줄을 찾지 못했습니다.', 'err'); return; }
    var isIn = g.t === 'IN';
    var sitePrefix = /^현장:/.test(g.p || '');
    var partnerVal = sitePrefix ? String(g.p).replace(/^현장:/, '') : (g.p || '');
    var body = '<div class="stat-line"><span>' + esc(g.n) + '</span><span>' +
      badge(isIn ? '입고' : '출고', isIn ? 'blue' : 'green') + '</span>' +
      (g.unit ? '<span>' + qty(g.q, g.unit) + '</span>' : '') + '</div>' +
      '<label class="field"><span>날짜</span>' + A.dateInput(g.d, 'feDate') + '</label>' +
      '<label class="field" style="margin-top:10px"><span>' + (isIn ? '거래처 · 매입처' : (sitePrefix ? '현장 · 출고처' : '거래처 · 출고처')) + '</span>' +
      '<input class="inp" id="fePartner" value="' + esc(partnerVal) + '" placeholder="거래처 검색" autocomplete="off"></label>' +
      '<label class="field" style="margin-top:10px"><span>비고</span><input class="inp" id="feNote" value="' + esc(A.cleanNote(g.note) || '') + '"></label>' +
      '<p class="hint" style="margin:9px 0 0">날짜·거래처·비고만 고칩니다. 수량이 틀렸으면 이 줄을 [삭제]한 뒤 다시 넣어 주세요(재고가 같이 돌아갑니다).</p>';
    A.openSheet({
      title: '입출고 수정', sub: g.n, body: body,
      footer: '<button class="btn ghost" data-x="cancel">취소</button><div class="spacer"></div><button class="btn primary" data-x="save">저장</button>',
      mount: function (box, sh) {
        A.bindCombo(box.querySelector('#fePartner'), function (q) {
          return (ERP.partnerList() || []).filter(function (p) {
            if (p.off) return false;
            if (A.partnerOff && A.partnerOff(p.no || p.noFmt || p.n)) return false;
            return !q || ERP.smartHit(p.hay, q);
          }).slice(0, 24).map(function (p) {
            return { title: p.n || p.a, sub: p.a && p.a !== p.n ? p.a : (p.biz || ''), value: p.n || p.a };
          });
        }, null);
        box.querySelector('[data-x="cancel"]').onclick = sh.close;
        box.querySelector('[data-x="save"]').onclick = function () {
          var dt = box.querySelector('#feDate').value.trim();
          var date = dt ? A.parseSmartDate(dt) : g.d;
          if (!date) { A.toast('날짜를 확인해 주세요.', 'err'); return; }
          var pn = box.querySelector('#fePartner').value.trim();
          var note = box.querySelector('#feNote').value.trim();
          var partner = (sitePrefix && pn) ? '현장:' + pn : pn;
          var btn = box.querySelector('[data-x="save"]'); btn.disabled = true;
          SB.db.fpLogUpdate({ id: id, date: date, partner: partner, note: note }).then(function () {
            var chg = [];
            if (date !== g.d) chg.push('날짜 ' + g.d + '→' + date);
            if (partner !== (g.p || '')) chg.push('거래처 ' + (g.p || '없음') + '→' + (partner || '없음'));
            if (note !== (A.cleanNote(g.note) || '')) chg.push('비고 수정');
            return SB.db.auditAdd({
              action_type: '정보수정', target_type: '완제품', target_id: 'fplog:' + id, product_name: g.n,
              summary: chg.join(' · ') || '입출고 줄 수정', before_val: g.d + ' ' + (g.p || ''), after_val: date + ' ' + (partner || ''),
              reason: '입출고 수정', actor_email: S.user.email || '', actor_name: S.user.name || ''
            }).then(null, function () { return null; });
          }).then(function () {
            sh.close(); A.toast('수정했습니다.', 'ok'); A.load({ force: true });
          }, function (err) { btn.disabled = false; A.toast((err && err.message) || '수정하지 못했습니다.', 'err', 6000); });
        };
      }
    });
  });

  /* 삭제 — 원료육은 tx_undo, 완제품은 fp_tx_undo (재고가 같이 되돌아간다) */  A.act('histDel', function (v) {
    var p = String(v).split(':'), src = p[0], id = Number(p[1]);
    var row = null, i;
    if (src === 'raw') { for (i = 0; i < S.ST.logs.length; i++) if (Number(S.ST.logs[i].dbid) === id) row = S.ST.logs[i]; }
    else { for (i = 0; i < S.FP.fpLogs.length; i++) if (Number(S.FP.fpLogs[i].id) === id) row = S.FP.fpLogs[i]; }
    if (!row) { A.toast('그 줄을 찾지 못했습니다.', 'err'); return; }
    var what = src === 'raw' ? row.n + ' ' + kgv(row.k) : row.n + ' ' + qty(row.q, row.unit);
    A.confirmBox('이 입출고 줄을 지울까요?<br><span class="tiny muted">' + esc(what) + ' · 재고가 그만큼 되돌아갑니다. 되돌린 뒤에는 다시 입력해야 합니다.</span>', '삭제', function () {
      var job = src === 'raw' ? SB.db.undo(id) : SB.db.fpUndo(id);
      job.then(function () {
        return SB.db.auditAdd({
          action_type: '삭제', target_type: src === 'raw' ? '원료육' : '완제품', target_id: (src === 'raw' ? 'tx:' : 'fplog:') + id,
          product_name: row.n, summary: '입출고 줄 삭제 (' + A.dShort2(row.d) + ' ' + what + ')',
          before_val: what, after_val: '', reason: '입출고 삭제',
          actor_email: S.user.email || '', actor_name: S.user.name || ''
        }).then(null, function () { return null; });
      }).then(function () {
        A.toast('지웠습니다. 재고를 되돌렸습니다.', 'ok'); A.load({ force: true });
      }, function (err) { A.toast((err && err.message) || '지우지 못했습니다.', 'err', 6000); });
    });
  });

  A.VIEWS['history:bind'] = function (host) {
    var q = host.querySelector('#histQ');
    if (q) {
      q.addEventListener('input', function () {
        filt().q = q.value; clearTimeout(q._t);
        q._t = setTimeout(function () {
          A.render();
          var n = A.$('histQ');
          if (n) { n.focus(); n.setSelectionRange(n.value.length, n.value.length); }
        }, 260);
      });
    }
    var f = host.querySelector('#histFrom'), t = host.querySelector('#histTo');
    if (f) f.addEventListener('change', function () { filt().from = A.parseSmartDate(f.value) || ''; filt().preset = ''; A.render(); });
    if (t) t.addEventListener('change', function () { filt().to = A.parseSmartDate(t.value) || ''; filt().preset = ''; A.render(); });
  };
  A.act('histKind', function (v) { filt().kind = v || 'all'; A.render(); });
  A.act('histClearQ', function () { filt().q = ''; A.render(); });
  /* 분류·기간은 주소에도 남겨 사이드바 모듈 표시와 맞춘다 */
  A.act('histCat', function (v) {
    var F = filt(); F.cat = v || 'all';
    A.go('history', F.cat);
  });
  A.act('histPreset', function (v) {
    var F = filt(), r = presetRange(v);
    F.from = r[0]; F.to = r[1]; F.preset = (v === 'all' ? '' : v);
    A.render();
  });
  A.act('histClear', function () { var F = filt(); F.from = ''; F.to = ''; F.preset = ''; A.render(); });
})();
