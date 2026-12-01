/* ============================================================================
   미르스타푸드 ERP v2.4 · 입출고내역 화면
   ----------------------------------------------------------------------------
   왼쪽 [재고관리 → 입출고내역]. 원료육(tx_logs)과 완제품·부재료(fp_logs)를
   한 표에 시간순으로 모은다. 로트 줄을 누르면 그 자리에서 LOT 역추적이 열린다.
   표 컬럼은 [열 설정]으로 계정·기기별로 숨길 수 있다(v2.4 개인 설정).
   ========================================================================== */
(function () {
  'use strict';
  var A = App, S = A.S;
  var esc = A.esc, nf = A.nf, won = A.won, kgv = A.kg, qty = A.qty;

  function filt() { return S.hist = S.hist || { kind: 'all', q: '' }; }
  function badge(t, k) { return '<span class="badge ' + (k || '') + '">' + esc(t) + '</span>'; }

  /* 구분 — 원료육은 입고 · 해동 · 출고(현장/업체/택배/기타), 완제품은 입고 · 출고 · 생산(과거 기록) */
  var KINDS = [
    ['all', '전체'], ['in', '입고'], ['out', '출고'], ['thaw', '해동 · 이동'], ['prod', '생산']
  ];
  function kdOf(e) {
    if (e.t === 'in') return { k: 'in', t: '입고', b: 'blue' };
    if (e.t === 'thaw' || e.t === 're') return { k: 'thaw', t: e.t === 're' ? '재냉동' : '해동', b: 'orange' };
    return { k: 'out', t: ERP.kindName(e) === '출고' ? '출고' : ERP.kindName(e), b: 'green' };
  }

  A.VIEWS.history = function () {
    var F = filt();
    var rows = [], i;
    for (i = 0; i < S.ST.logs.length; i++) {
      var e = S.ST.logs[i], kd = kdOf(e);
      rows.push({
        id: 'r' + e.dbid, src: 'raw', kind: kd.k, kd: kd.t, kc: kd.b,
        d: e.d, at: e.at || '', n: e.n,
        lot: ERP.moveName(e) + (e.i ? ' · 입고 ' + A.dShort2(e.i) : ''),
        partner: e.t === 'in' ? e.v : (e.p || ''),
        q: kgv(e.k), unit: 'kg',
        price: e.price > 0 ? nf(e.price) : '-',
        amt: e.amt > 0 ? nf(e.amt) : '-',
        note: A.cleanNote(e.note) || (e.t === 'in' ? (e.b || '') : ''),
        who: e.worker || '', lid: e.lid ? Number(e.lid) : null, fid: null, _cls: 'data'
      });
    }
    for (i = 0; i < S.FP.fpLogs.length; i++) {
      var g = S.FP.fpLogs[i];
      if (g.undone) continue;
      /* v2.5 — 완제품 입고에 투입 원료육 계보를 붙였어도 구분은 「입고」다.
         계보 블록에 src:'in' 이 있으면 입고, 없으면 예전 생산완료 기록(생산)으로 건다. */
      var prb = A.parsePr(g.note);
      var isProd = !!prb && prb.src !== 'in';
      rows.push({
        id: 'f' + g.id, src: 'fp', kind: isProd ? 'prod' : (g.t === 'IN' ? 'in' : 'out'),
        kd: isProd ? '생산' : (g.t === 'IN' ? '입고' : '출고'), kc: isProd ? 'purple' : (g.t === 'IN' ? 'blue' : 'green'),
        d: g.d, at: g.at || '', n: g.n,
        lot: (g.lot || (g.cat || '')),
        partner: g.p || '',
        q: qty(g.q, g.unit), unit: g.unit,
        price: (g.outp || g.inp) > 0 ? nf(g.outp || g.inp) : '-',
        amt: g.amt > 0 ? nf(g.amt) : '-',
        note: A.cleanNote(g.note), who: g.worker || '',
        lid: null, fid: g.lotId ? Number(g.lotId) : null, _cls: 'data'
      });
    }
    rows.sort(function (a, b) { return (b.d + (b.at || '')) > (a.d + (a.at || '')) ? 1 : -1; });

    var all = rows.length;
    var list = rows.filter(function (r) {
      if (F.kind !== 'all' && r.kind !== F.kind) return false;
      if (F.q && !ERP.textHit(r.n + ' ' + r.partner + ' ' + r.note + ' ' + r.who + ' ' + r.lot, F.q)) return false;
      return true;
    });

    var h = '<div class="toolbar">' +
      '<div class="search"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/></svg>' +
      '<input type="text" id="histQ" value="' + esc(F.q) + '" placeholder="품명 · 거래처 · 로트 · 작업자"></div>' +
      '<div class="chips">' + KINDS.map(function (x) {
        return '<button class="chip soft' + (F.kind === x[0] ? ' on' : '') + '" data-act="histKind" data-v="' + x[0] + '">' + x[1] + '</button>';
      }).join('') + '</div>' +
      '<div class="spacer"></div>' +
      '<span class="tiny muted">' + nf(list.length) + ' / ' + nf(all) + '건</span>' +
      (A.isMobile() ? '' : A.colBtn('history')) + '</div>';

    /* 폰 — 표 대신 카드 목록(다른 화면과 같은 결) */
    if (A.isMobile()) {
      var sm = '<div class="mlist" style="margin-top:4px">';
      if (!list.length) sm += '<div class="empty"><b>입출고 기록이 없습니다</b>입고를 등록하면 여기부터 쌓입니다.</div>';
      list.slice(0, 200).forEach(function (r) {
        var tg = r.lid ? 'raw:' + r.lid : (r.fid ? 'fp:' + r.fid : '');
        sm += '<div class="mcard"' + (tg ? ' data-act="traceRow" data-v="' + tg + '"' : '') + '>' +
          '<div class="mc-h"><span class="mc-n">' + esc(r.n) + '</span><span class="mc-r">' + esc(r.q) + '</span></div>' +
          '<div class="mc-m"><span>' + A.dShort2(r.d) + '</span>' + badge(r.kd, r.kc) +
          (r.partner ? '<span>' + esc(r.partner) + '</span>' : '') +
          (r.amt !== '-' ? '<span>' + esc(r.amt) + '원</span>' : '') + '</div>' +
          '<div class="mc-m"><span>' + esc(r.lot || '') + '</span>' + (r.who ? '<span>' + esc(r.who) + '</span>' : '') + '</div></div>';
      });
      if (list.length > 200) sm += '<p class="hint" style="margin:8px 2px">최근 200건만 보입니다 — 검색으로 좁혀 보세요.</p>';
      return h + sm + '</div>';
    }

    var cols = [
      { k: 'd', t: '일자', w: 92, html: function (r) { return A.dShort2(r.d); } },
      { k: 'kd', t: '구분', w: 74, html: function (r) { return badge(r.kd, r.kc); } },
      { k: 'n', t: '품명', w: 240, html: function (r) { return '<span class="nm">' + esc(r.n) + '</span>'; } },
      { k: 'lot', t: '로트 · 창고', w: 150, html: function (r) { return '<span class="mono" style="font-size:11.5px;color:#6C6C70">' + esc(r.lot) + '</span>'; } },
      { k: 'partner', t: '거래처 · 출고처', w: 170, html: function (r) { return esc(r.partner || '-'); } },
      { k: 'q', t: '수량', w: 96, r: true },
      { k: 'price', t: '단가', w: 88, r: true },
      { k: 'amt', t: '금액', w: 106, r: true },
      { k: 'note', t: '비고', w: 200, html: function (r) { return '<span class="muted">' + esc(r.note || '') + '</span>'; } },
      { k: 'who', t: '작업자', w: 82, c: true },
      { k: '_act', t: '추적', w: 66, c: true, sort: false, html: function (r) {
        if (!r.lid && !r.fid) return '<span class="muted">-</span>';
        return '<button class="btn sm ghost" data-act="traceRow" data-v="' + (r.lid ? 'raw:' + r.lid : 'fp:' + r.fid) + '">역추적</button>';
      } }
    ];

    var CAP = 400;
    var sorted = A.sortRows(list, 'history', cols);
    var cap = sorted.length > CAP;
    h += '<div class="card"><div class="card-b flush">' + A.tableHTML(cols, cap ? sorted.slice(0, CAP) : sorted, {
      key: 'history', sort: 'd', dir: -1,
      emptyTitle: '입출고 기록이 없습니다', empty: '입고를 등록하면 여기부터 쌓입니다.',
      foot: nf(list.length) + '건' + (cap ? ' 중 최근 ' + CAP + '줄만 표시 — 검색으로 좁혀 보세요' : '') +
        ' · 로트 줄을 누르면 LOT 역추적이 열립니다',
      onRow: function (r) { if (r.lid) A.ACTS.traceOpen('raw:' + r.lid); else if (r.fid) A.ACTS.traceOpen('fp:' + r.fid); }
    }) + '</div></div>';
    return h;
  };
  A.VIEWS['history:bind'] = function (host) {
    var q = host.querySelector('#histQ');
    if (!q) return;
    q.addEventListener('input', function () {
      filt().q = q.value; clearTimeout(q._t);
      q._t = setTimeout(function () {
        A.render();
        var n = A.$('histQ');
        if (n) { n.focus(); n.setSelectionRange(n.value.length, n.value.length); }
      }, 260);
    });
  };
  A.act('histKind', function (v) { filt().kind = v || 'all'; A.render(); });
  A.act('traceRow', function (v) { if (A.ACTS.traceOpen) A.ACTS.traceOpen(v); });
})();
