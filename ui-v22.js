/* ============================================================================
   미르스타푸드 ERP v2.2 · 엑셀 양식·내보내기 · 매입 전표 직접 입력 · 금융↔실물 연결
   ----------------------------------------------------------------------------
   · core.js 의 ERP.sabangnetRows · ERP.salesRows · ERP.xlsxBytes 를 그대로 쓴다.
   · 새 DB 표를 만들지 않는다. 전표 연결은 입고 줄(tx_logs · fp_logs)의 비고에
     [[VL:{"vid":123,"a":1050000}]] 한 토막만 남기고, 화면에서는 지우고 보여 준다.
   · 입고 저장 뒤 매입 전표를 새로 만들지 않고 이미 있는 매입 전표에 붙일 수 있고,
     전표 상세에서 [연결 해제]로 다시 뗄 수 있다.
   ========================================================================== */
(function () {
  'use strict';
  var A = App, S = A.S;
  var esc = A.esc, nf = A.nf, won = A.won, kgv = A.kg, qty = A.qty;

  function field(label, inner, cls) {
    return '<label class="field ' + (cls || '') + '"><span>' + esc(label) + '</span>' + inner + '</label>';
  }
  function badge(t, k) { return '<span class="badge ' + (k || '') + '">' + esc(t) + '</span>'; }
  function tag() { return A.today().replace(/-/g, ''); }

  /* ------------------------------ 파일 내려받기 ------------------------------ */
  function saveBlob(blob, filename) {
    try {
      var a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = String(filename).replace(/[\\/:*?"<>|]/g, '_');
      document.body.appendChild(a); a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); if (a.parentNode) a.parentNode.removeChild(a); }, 900);
      return a.download;
    } catch (e) { A.toast('파일을 만들지 못했습니다: ' + (e.message || ''), 'err'); return null; }
  }
  /* sheets: [{name, rows, widths}] → .xlsx (엑셀에서 바로 열린다) */
  function xlsxDownload(sheets, filename) {
    if (!sheets || !sheets.length) return false;
    for (var i = 0; i < sheets.length; i++) {
      if (!sheets[i].rows || sheets[i].rows.length < 1) { A.toast('내보낼 줄이 없습니다.', 'err'); return false; }
    }
    var bytes;
    try { bytes = ERP.xlsxBytes(sheets); }
    catch (e) { A.toast('엑셀을 만들지 못했습니다: ' + (e.message || ''), 'err'); return false; }
    var name = saveBlob(new Blob([new Uint8Array(bytes)], {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    }), filename + '.xlsx');
    if (name) A.toast('엑셀로 내려받았습니다 — ' + name, 'ok', 4200);
    return !!name;
  }

  /* ------------------------------ 금융 ↔ 실물 연결 ------------------------------ */
  var VL_RE = /\[\[VL:([\s\S]*?)\]\]/;
  function parseVL(note) {
    var m = VL_RE.exec(String(note === null || note === undefined ? '' : note));
    if (!m) return null;
    try {
      var o = JSON.parse(m[1]);
      return o && Number(o.vid) > 0 ? o : null;
    } catch (e) { return null; }
  }
  function stripVL(note) {
    return String(note === null || note === undefined ? '' : note)
      .replace(/\s*\[\[VL:[\s\S]*?\]\]/g, '').replace(/\s{2,}/g, ' ').trim();
  }
  function vlNote(vid, amt) {
    return '[[VL:' + JSON.stringify({ vid: Number(vid), a: Math.round(Number(amt) || 0) }) + ']]';
  }
  /* 이 전표에 붙은 입고 줄 (원료육 · 완제품) */
  function linksOf(vid) {
    var out = [];
    if (!vid) return out;
    (S.ST.logs || []).forEach(function (e) {
      var vl = parseVL(e.note);
      if (vl && Number(vl.vid) === Number(vid)) {
        out.push({ kind: 'meat', id: e.dbid, d: e.d, n: e.n, q: e.k, unit: 'kg', amt: Number(vl.a) || 0, note: e.note });
      }
    });
    (S.FP.fpLogs || []).forEach(function (g) {
      if (g.undone) return;
      var vl = parseVL(g.note);
      if (vl && Number(vl.vid) === Number(vid)) {
        out.push({ kind: 'fp', id: g.id, d: g.d, n: g.n, q: g.q, unit: g.unit, amt: Number(vl.a) || 0, note: g.note });
      }
    });
    out.sort(function (a, b) { return a.d < b.d ? -1 : (a.d > b.d ? 1 : a.id - b.id); });
    return out;
  }
  function linkedSum(vid) {
    return linksOf(vid).reduce(function (a, x) { return a + x.amt; }, 0);
  }
  /* 입출고에서 자동으로 생긴 전표 — 이미 실물과 1:1로 붙어 있다 */
  function autoLinked(v) { return !!(v && v.src && v.srcId); }
  /* 아직 입고가 붙지 않은(남은 금액이 있는) 매입 전표 — 오래된 것부터 */
  function purchaseOpen() {
    var out = [];
    (S.ACC.vouchers || []).forEach(function (v) {
      if (v.t !== 'purchase') return;
      if (autoLinked(v)) return;              /* 입고·해동에서 자동 생성된 전표는 이미 붙어 있다 */
      var left = Math.round(v.total - linkedSum(v.id));
      if (left < 1) return;
      out.push({ v: v, left: left });
    });
    out.sort(function (a, b) { return a.v.d < b.v.d ? -1 : (a.v.d > b.v.d ? 1 : a.v.id - b.v.id); });
    return out;
  }
  /* 입고 시트에서 쓰는 전표 고르기 — 업체가 같으면 위로 올린다 */
  function pickVoucher(vendor, cb) {
    var list = purchaseOpen();
    if (!list.length) {
      A.toast('연결할 매입 전표가 없습니다. [정산 → 매입·매출]에서 매입 전표를 먼저 등록하세요.', 'err', 6000);
      return;
    }
    var vn = String(vendor || '').trim();
    list.sort(function (a, b) {
      var am = vn && a.v.partner === vn ? 0 : 1, bm = vn && b.v.partner === vn ? 0 : 1;
      if (am !== bm) return am - bm;
      return a.v.d < b.v.d ? -1 : (a.v.d > b.v.d ? 1 : a.v.id - b.v.id);
    });
    A.openPicker({
      title: '기존 매입 전표에 연결',
      hint: '이미 등록한 매입 전표에 이 입고를 붙입니다. 저장해도 매입 전표가 새로 생기지 않습니다.',
      ph: '거래처 · 적요 · 날짜',
      items: list.map(function (x) {
        return {
          id: x.v.id,
          title: x.v.partner || '(거래처 없음)',
          sub: A.dShort(x.v.d) + ' · ' + won(x.v.total) + ' · 남은 ' + won(x.left) +
            (x.v.note ? ' · ' + A.cleanNote(x.v.note) : ''),
          key: x.v.note || '', x: x
        };
      }),
      onPick: function (it) { cb(it.x); }
    });
  }
  function linkBlock(v) {
    if (v.t !== 'purchase') return '';      /* 지금은 매입 전표 ↔ 입고 연결만 다룬다 */
    var ls = linksOf(v.id), sum = 0;
    ls.forEach(function (x) { sum += x.amt; });
    var left = Math.round(v.total - sum);
    var h = '<div class="sec-t">연결된 입고 — 금융 ↔ 실물</div>';
    if (autoLinked(v)) {
      h += '<p class="hint" style="margin:2px 0 6px">이 전표는 ' + (v.src === 'fp' ? '완제품' : '원료육') +
        ' 입출고 #' + v.srcId + ' 에서 <b>자동으로</b> 생긴 전표입니다 — 실물과 1:1로 붙어 있습니다.</p>' +
        '<div class="kv"><span>연결 금액</span><b>' + won(v.total) + '</b></div>' +
        '<div class="kv"><span>실물 처리</span><b style="color:var(--green)">입고 완료</b></div>';
      return h;
    }
    if (!ls.length) {
      h += '<p class="hint" style="margin:2px 0 8px">아직 붙은 입고가 없습니다. 입고 화면의 [매입 전표 연결]에서 이 전표를 고르면 여기에 붙습니다.</p>';
    } else {
      ls.forEach(function (x) {
        h += '<div class="kv"><span>' + A.dShort(x.d) + ' · ' + esc(x.n) + ' ' +
          qty(x.q, x.unit) + (x.amt ? ' · ' + won(x.amt) : '') + badge(x.kind === 'fp' ? '완제품' : '원료육', 'blue') + '</span>' +
          '<span><button class="btn sm ghost" data-act="vlUnlink" data-v="' + x.kind + ':' + x.id + ':' + v.id + '">연결 해제</button></span></div>';
      });
    }
    h += '<div class="kv"><span>연결 금액</span><b>' + won(sum) + '</b></div>' +
      '<div class="kv"><span>' + (left > 0 ? '아직 입고 안 된 금액' : '실물 처리') + '</span><b style="' +
      (left > 0 ? 'color:var(--orange)' : 'color:var(--green)') + '">' + (left > 0 ? won(left) : '입고 완료') + '</b></div>';
    return h;
  }
  A.act('vlUnlink', function (v) {
    var p = String(v || '').split(':'), kind = p[0], id = Number(p[1]), vid = Number(p[2]);
    if (!id) return;
    var row = kind === 'fp'
      ? (S.FP.fpLogs || []).filter(function (g) { return g.id === id; })[0]
      : (S.ST.logs || []).filter(function (e) { return e.dbid === id; })[0];
    if (!row) { A.toast('연결된 줄을 찾지 못했습니다. 새로고침해 주세요.', 'err'); return; }
    A.confirmBox('이 입고를 매입 전표에서 뗄까요?<br><span class="tiny muted">재고·전표 금액은 그대로 두고 연결만 끊습니다.</span>', '연결 해제', function () {
      var table = kind === 'fp' ? 'fp_logs' : 'tx_logs';
      SB.db.rest(table + '?id=eq.' + id, {
        method: 'PATCH', body: { note: stripVL(row.note) }, headers: { Prefer: 'return=minimal' }
      }).then(function () {
        A.act('_vlDone');
        A.toast('연결을 해제했습니다.', 'ok');
        A.load({ force: true }).then(function () { A.render(); });
      }, function (e) {
        A.toast('해제하지 못했습니다: ' + ((e && e.message) || '권한 또는 연결을 확인해 주세요.'), 'err', 6000);
      });
    }, { title: '연결 해제' });
  });
  A.act('_vlDone', function () { });

  /* ------------------------------ 매입·매출 전표 직접 입력 ------------------------------ */
  A.act('vAdd', function (v) { voucherSheetNew(v === 'purchase' ? 'purchase' : 'sale'); });
  function voucherSheetNew(type) {
    var body = '<div class="field"><span>구분</span><div class="seg" id="nvType">' +
      [['purchase', '매입 전표'], ['sale', '매출 전표']].map(function (x) {
        return '<button type="button" class="' + (type === x[0] ? 'on' : '') + '" data-v="' + x[0] + '">' + x[1] + '</button>';
      }).join('') + '</div></div>' +
      '<div class="fgrid" style="margin-top:10px">' +
      field('전표일자', A.dateInput(A.today(), 'nvDate')) +
      field('거래처', '<input class="inp" id="nvPartner" placeholder="거래처 이름 (검색)" autocomplete="off">') +
      field('과세', '<div class="seg" id="nvTax"><button type="button" class="on" data-v="tax">과세</button><button type="button" data-v="free">면세</button></div>') +
      field('금액', '<input class="inp r" id="nvAmt" inputmode="numeric" placeholder="합계 금액">') +
      field('부가세', '<div class="seg" id="nvVat"><button type="button" class="on" data-v="in">포함</button><button type="button" data-v="ex">별도</button></div>') +
      field('세금계산서', '<select class="inp" id="nvDoc"><option value="none">미발행</option><option value="issued">발행</option><option value="received">수령</option></select>') +
      '</div>' +
      field('적요', '<input class="inp" id="nvNote" placeholder="예: 11월분 선우프레시 매입">') +
      '<p class="hint" style="margin:10px 0 0">전표를 먼저 등록해 두고, 물건이 들어오면 [입고] 화면에서 <b>매입 전표 연결</b>로 붙이면 매입이 두 번 잡히지 않습니다.</p>';
    A.openSheet({
      title: '전표 입력', sub: '매입 · 매출 전표를 직접 등록', body: body,
      footer: '<button class="btn ghost" data-x="c">닫기</button><div class="spacer"></div><button class="btn primary" data-x="s">전표 저장</button>',
      mount: function (box, sh) {
        var T = type, TX = 'tax', VAT = 'in';
        function seg(id, cb) {
          box.querySelectorAll('#' + id + ' button').forEach(function (b) {
            b.onclick = function () {
              box.querySelectorAll('#' + id + ' button').forEach(function (x) { x.classList.toggle('on', x === b); });
              cb(b.getAttribute('data-v'));
            };
          });
        }
        seg('nvType', function (x) { T = x; });
        seg('nvTax', function (x) { TX = x; });
        seg('nvVat', function (x) { VAT = x; });
        var pEl = box.querySelector('#nvPartner');
        A.bindCombo(pEl, function (q) {
          return ERP.partnerSuggest(q).map(function (p) {
            return { title: p.n || p.a, sub: p.a && p.a !== p.n ? p.a : (p.biz || ''), value: p.n || p.a };
          });
        }, function (it) { pEl.value = it.value || it.title; });
        box.querySelector('[data-x="c"]').onclick = sh.close;
        box.querySelector('[data-x="s"]').onclick = function () {
          var dv = box.querySelector('#nvDate').value.trim();
          var d = dv ? A.parseSmartDate(dv) : A.today();
          var partner = box.querySelector('#nvPartner').value.trim();
          var amt = Number(box.querySelector('#nvAmt').value || 0);
          if (!d) { A.toast('전표일자를 확인해 주세요.', 'err'); return; }
          if (!partner) { A.toast('거래처를 적어 주세요.', 'err'); return; }
          if (!(amt > 0)) { A.toast('금액을 입력하세요.', 'err'); return; }
          var btn = box.querySelector('[data-x="s"]'); btn.disabled = true;
          SB.db.accVoucherSave({
            date: d, type: T, partner: partner, tax: TX, amount: amt,
            vatIncluded: VAT === 'in', doc: box.querySelector('#nvDoc').value,
            note: box.querySelector('#nvNote').value.trim()
          }).then(function () {
            sh.close();
            A.toast('전표를 저장했습니다 — ' + won(amt) + ' · ' + (T === 'purchase' ? '매입' : '매출'), 'ok', 4200);
            A.load({ force: true });
          }, function (e) {
            btn.disabled = false;
            A.toast((e && e.message) || '전표를 저장하지 못했습니다.', 'err', 6000);
          });
        };
      }
    });
  }

  /* ------------------------------ 실무 양식 내려받기 ------------------------------ */
  var XLF = { mode: 'month', from: '', to: '' };
  function firstDay() { var d = A.today().split('-'); return d[0] + '-' + d[1] + '-01'; }
  function lastMonthRange() {
    var y = Number(A.today().slice(0, 4)), m = Number(A.today().slice(5, 7)) - 1;
    if (m < 1) { m = 12; y -= 1; }
    var mm = (m < 10 ? '0' : '') + m;
    var last = new Date(y, m, 0).getDate();
    return { from: y + '-' + mm + '-01', to: y + '-' + mm + '-' + (last < 10 ? '0' : '0') + last };
  }
  /* 경리나라 매출 양식 — 원료육 판매출고 + 완제품·부자재 판매출고를 함께 담는다.
     (실제 매출은 대부분 완제품 출고라, 원료육 로그만 보면 빈 양식이 나온다) */
  function salesRowsPlus(o) {
    var head = ERP.SALES_HEAD.slice();
    var rows = [head];
    var base = ERP.salesRows(S.ST, { range: o.range, from: o.from, to: o.to, today: o.today, vat: '면세' });
    for (var i = 1; i < base.length; i++) rows.push(base[i]);
    function mmdd(d) { var m = /^(\d{4})-(\d{1,2})-(\d{1,2})/.exec(String(d || '')); return m ? m[2] + m[3] : ''; }
    (S.FP.fpLogs || []).forEach(function (g) {
      if (g.undone || g.t !== 'OUT') return;
      if (!g.p || /^현장:/.test(g.p) || g.p === '자체생산') return;
      if (o.range !== 'all') {
        if (o.from && g.d < o.from) return;
        if (o.to && g.d > o.to) return;
      }
      var qn = Math.abs(Number(g.q) || 0);
      if (!(qn > 0)) return;
      var price = Number(g.outp || 0);
      var supply = Math.round(qn * price);
      var tax = Math.round(supply * 0.1);
      var p = ERP.partnerByName(g.p);
      rows.push([
        g.d, '사업자', g.p, p ? (p.noFmt || '') : '', '별도', '', '창고',
        mmdd(g.d), g.code || '', g.n, g.spec || '', qn, g.unit || '개', price, supply, tax,
        A.cleanNote(g.note) || '', '', '', ''
      ]);
    });
    var body = rows.slice(1).sort(function (a, b) {
      return String(a[0]) < String(b[0]) ? -1 : (String(a[0]) > String(b[0]) ? 1 : 0);
    });
    return [head].concat(body);
  }
  function rangeOpt() {
    if (XLF.mode === 'all') return { range: 'all', from: '', to: '', today: A.today() };
    var from = XLF.from, to = XLF.to;
    if (XLF.mode === 'month') { from = firstDay(); to = A.today(); }
    else if (XLF.mode === 'prev') { var r = lastMonthRange(); from = r.from; to = r.to; }
    return { range: 'range', from: from || '', to: to || '', today: A.today() };
  }
  function rangeLabel() {
    var o = rangeOpt();
    if (o.range === 'all') return '전체 기간';
    return (o.from || '처음') + ' ~ ' + (o.to || '오늘');
  }
  function rangeTagText() {
    var o = rangeOpt();
    if (o.range === 'all') return '전체';
    return (o.from || 'first') + '_' + (o.to || 'last');
  }
  function xlCard() {
    var o = rangeOpt();
    var sab = ERP.sabangnetRows(S.ST, o).length - 1;
    var sal = salesRowsPlus(o).length - 1;
    return '<div class="card" style="margin-top:12px"><div class="card-h"><h2>실무 양식 내려받기</h2>' +
      '<span class="tiny muted" style="margin-left:auto">' + esc(rangeLabel()) + '</span></div><div class="card-b">' +
      '<div class="chips">' +
      [['month', '이번 달'], ['prev', '지난 달'], ['all', '전체'], ['custom', '직접']].map(function (x) {
        return '<button class="chip soft' + (XLF.mode === x[0] ? ' on' : '') + '" data-act="xlRange" data-v="' + x[0] + '">' + x[1] + '</button>';
      }).join('') + '</div>' +
      (XLF.mode === 'custom' ? '<div class="fgrid" style="margin-top:10px">' +
        field('시작일', A.dateInput(XLF.from || firstDay(), 'xlFrom')) +
        field('끝일', A.dateInput(XLF.to || A.today(), 'xlTo')) + '</div>' : '') +
      '<div class="row" style="margin-top:12px;flex-wrap:wrap;gap:8px">' +
      '<button class="btn sm" data-act="xlSabang">사방넷 입고 8열 (.xlsx)</button>' +
      '<button class="btn sm" data-act="xlSales">경리나라 매출 20열 (.xlsx)</button>' +
      '<button class="btn sm" data-act="xlTax">세금계산서 발행대상 (.xlsx)</button>' +
      '</div>' +
      '<p class="hint" style="margin:10px 0 0">이 기간에 <b>사방넷 입고 ' + nf(sab) + '건</b> · <b>경리나라 매출 ' + nf(sal) + '건</b>이 있습니다. ' +
      '사방넷은 입고(해동 포함)를, 경리나라 양식은 업체 판매출고를 담습니다. 세금계산서 목록은 매출 전표 중 <b>발행 전</b>만 모읍니다.</p>' +
      '</div></div>';
  }
  A.act('xlRange', function (v) { XLF.mode = v; A.render(); });
  A.VIEWS['excel:bind'] = (function (base) {
    return function (host) {
      try { if (base) base(host); } catch (e) { }
      var f = host.querySelector('#xlFrom'), t = host.querySelector('#xlTo');
      if (f) f.addEventListener('change', function () { XLF.from = A.parseSmartDate(f.value) || ''; A.render(); });
      if (t) t.addEventListener('change', function () { XLF.to = A.parseSmartDate(t.value) || ''; A.render(); });
    };
  })(A.VIEWS['excel:bind']);
  /* v2.3 — 엑셀 · 설정 묶음의 두 탭: 일괄입고(기본)와 내보내기 */
  A.VIEWS.excel = (function (base) {
    return function (q) { return q === 'export' ? xlCard() : base(q); };
  })(A.VIEWS.excel);

  A.act('xlSabang', function () {
    var o = rangeOpt();
    var rows = ERP.sabangnetRows(S.ST, { range: o.range, from: o.from, to: o.to, today: o.today, thaw: true });
    if (rows.length < 2) { A.toast('이 기간에 입고가 없습니다. 기간을 [전체]로 바꿔 보세요.', 'err', 5000); return; }
    xlsxDownload([{ name: '엑셀입고', rows: rows, widths: [16, 14, 26, 10, 11, 11, 10, 34] }],
      '사방넷_엑셀입고_' + rangeTagText().replace(/-/g, ''));
  });
  A.act('xlSales', function () {
    var o = rangeOpt();
    var rows = salesRowsPlus({ range: o.range, from: o.from, to: o.to, today: o.today });
    if (rows.length < 2) { A.toast('이 기간에 업체 판매출고가 없습니다.', 'err', 5000); return; }
    xlsxDownload([{ name: '일괄등록', rows: rows, widths: [12, 8, 20, 14, 10, 12, 9, 9, 10, 24, 16, 9, 7, 9, 11, 9, 26, 10, 10, 20] }],
      '매출거래명세표_일괄등록_' + rangeTagText().replace(/-/g, ''));
  });
  A.act('xlTax', function () {
    var o = rangeOpt();
    var head = ['전표일자', '거래처', '사업자번호', '대표자', '공급가액', '세액', '합계', '발행상태', '적요'];
    var rows = [head], n = 0;
    (S.ACC.vouchers || []).slice().sort(function (a, b) { return a.d < b.d ? -1 : (a.d > b.d ? 1 : a.id - b.id); })
      .forEach(function (v) {
        if (v.t !== 'sale') return;
        if (o.range !== 'all') {
          if (o.from && v.d < o.from) return;
          if (o.to && v.d > o.to) return;
        }
        if (v.doc !== 'none') return;   /* 이미 발행·수령한 것은 뺀다 */
        var p = ERP.partnerByName(v.partner);
        rows.push([v.d, v.partner, p ? (p.noFmt || '') : '', p ? (p.own || '') : '',
          v.supply, v.vat, v.total, '미발행', A.cleanNote(v.note)]);
        n++;
      });
    if (!n) { A.toast('이 기간에 발행 전 매출 전표가 없습니다.', 'err', 5000); return; }
    xlsxDownload([{ name: '세금계산서', rows: rows, widths: [12, 24, 14, 12, 13, 11, 13, 10, 30] }],
      '세금계산서_발행대상_' + rangeTagText().replace(/-/g, ''));
  });

  /* 입고 일괄등록 양식 — v53 양식(구분·품목코드·세부분류·보관위치 포함)을 그대로 살린다 */
  A.act('xlTemplate', function () {
    var head = ['구분', '품목코드', '품목명', '세부분류', '보관위치', '원산지', '브랜드', '거래처', '입고일', '소비기한', '수량(중량)', '단가', '비고'];
    var rows = [head,
      ['원료육', '', '등갈비', '돈육', '냉동고', '국내', 'TEYS', '선우프레시', '2026-11-25', '2027-09-09', 10, 9500, '(예시) 이 줄은 지우고 쓰세요'],
      ['완제품', '0000000896', '일식커리소스-Y 1kg', '', '실온', '', '', '', '2026-11-25', '2027-10-14', 8, 5630, '(예시) 코드가 있으면 코드로 찾습니다']
    ];
    var guide = [
      ['열', '쓰는 법'],
      ['구분', '원료육 · 완제품 · 부자재 · 소스 · 향신료 · 야채. 비우면 원료육으로 봅니다.'],
      ['품목코드', '완제품·부자재는 코드가 있으면 코드로 찾습니다(비워도 됨). 원료육은 쓰지 않습니다.'],
      ['품목명', '반드시 있어야 합니다. 완제품은 품목 등록된 이름과 같아야 합니다.'],
      ['세부분류', '원료육의 육류(돈육·우육 …). 비워도 됩니다.'],
      ['보관위치', '냉동고 · 냉장고 · 실온. 비우면 원료육은 냉동고, 나머지는 실온입니다.'],
      ['원산지 / 브랜드', '원료육 줄만 저장됩니다(lots.origin · lots.brand).'],
      ['거래처', '입고 업체명.'],
      ['입고일', '2026-11-25 · 2026.11.25 · 26.11.25 · 261125 모두 됩니다. 비우면 오늘.'],
      ['소비기한', '같은 날짜 형식. 원료육은 비우면 그 줄을 저장하지 않습니다.'],
      ['수량(중량)', '원료육은 kg, 그 외는 품목 단위. 숫자만 적습니다(쉼표·kg 붙여도 됨).'],
      ['단가', '입고단가(원). 비우면 재고만 늘고 매입 전표는 생기지 않습니다.'],
      ['비고', '그대로 저장됩니다.'],
      ['', ''],
      ['읽는 법', '첫 시트를 읽습니다. 첫 12줄 안에서 머리글 줄을 찾고, 빈 줄·예시 줄은 건너뜁니다.'],
      ['저장', '[엑셀 파일 고르기]로 올려 확인한 뒤 [입고 저장] 한 번으로 전체가 들어갑니다.']
    ];
    xlsxDownload([
      { name: '입고일괄', rows: rows, widths: [10, 14, 30, 12, 10, 10, 12, 18, 12, 12, 12, 10, 30] },
      { name: '설명', rows: guide, widths: [16, 96] }
    ], '입고_일괄등록_양식_' + tag());
  });

  A.v22 = {
    parseVL: parseVL, stripVL: stripVL, vlNote: vlNote, linksOf: linksOf, linkedSum: linkedSum,
    purchaseOpen: purchaseOpen, pickVoucher: pickVoucher, linkBlock: linkBlock,
    xlsxDownload: xlsxDownload, voucherNew: voucherSheetNew, salesRowsPlus: salesRowsPlus
  };
})();
