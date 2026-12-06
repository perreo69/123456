/* ============================================================================
   미르스타푸드 ERP v2 · 정산 · LOT 역추적 · 품목/거래처 · 설정
   ========================================================================== */
(function () {
  'use strict';
  var A = App, S = A.S;
  var $ = A.$, esc = A.esc, nf = A.nf, won = A.won, kgv = A.kg, qty = A.qty;
  function field(label, inner, cls) {
    return '<label class="field ' + (cls || '') + '"><span>' + esc(label) + '</span>' + inner + '</label>';
  }
  function kpi(l, v, s) {
    return '<div class="kpi"><div class="k-lbl">' + esc(l) + '</div>' +
      '<div class="k-val">' + v + '</div><div class="k-sub">' + esc(s || '') + '</div></div>';
  }
  function badge(t, k) { return '<span class="badge ' + (k || '') + '">' + esc(t) + '</span>'; }
  function fpOf(code) {
    for (var i = 0; i < S.FP.fps.length; i++) if (S.FP.fps[i].code === code) return S.FP.fps[i];
    return null;
  }

  /* ============================== 정산 ============================== */
  A.VIEWS.settle = function (q) {
    var tab = q === 'pay' ? 'pay' : (q === 'voucher' ? 'voucher' : 'recv');
    var recv = A.aging('sale'), pay = A.aging('purchase');
    var bal = ERP.accBalance(S.ACC);
    var recvOld = recv.reduce(function (a, r) { return a + r.old; }, 0);
    var payOld = pay.reduce(function (a, r) { return a + r.old; }, 0);
    var h = '<div class="toolbar">' +
      '<button class="btn sm primary" data-act="vAdd" data-v="purchase">＋ 매입 전표</button>' +
      '<button class="btn sm" data-act="vAdd" data-v="sale">＋ 매출 전표</button>' +
      '<button class="btn sm" data-act="payCancelList">↩ 정산 취소</button>' +
      (tab === 'voucher' ? '<button class="btn sm ghost" data-go="excel" data-arg="export">경리나라 · 세금계산서</button>' : '') +
      '<button class="btn sm ghost" data-act="csv" data-v="vouchers">CSV</button>' +
      '<button class="btn sm" data-act="unreflected">⚡ 미반영 가져오기</button>' +
      '<div class="spacer"></div>' +
      (A.isMobile() ? '' : A.colBtn(tab === 'voucher' ? 'voucher' : 'settle:' + tab)) + '</div>';
    h += '<div class="kpis k4">' +
      kpi('미수금', won(bal.receivable), recv.length + '개 거래처') +
      kpi('미지급금', won(bal.payable), pay.length + '개 거래처') +
      kpi('30일 초과 미수금', won(recvOld), recvOld ? '먼저 받아야 합니다' : '없음') +
      kpi('30일 초과 미지급금', won(payOld), payOld ? '먼저 갚아야 합니다' : '없음') + '</div>';

    if (tab === 'voucher') return h + voucherBody();

    var list = tab === 'recv' ? recv : pay;
    var total = list.reduce(function (a, r) { return a + r.total; }, 0);
    if (A.isMobile()) {
      h += '<div class="mlist" style="margin-top:14px">';
      if (!list.length) h += '<div class="empty"><b>남은 돈이 없습니다</b>모두 정산됐습니다.</div>';
      list.forEach(function (r) {
        h += '<div class="mcard" data-act="partnerSettle" data-v="' + esc(r.partner) + '">' +
          '<div class="mc-h"><span class="mc-n">' + esc(r.partner) + '</span><span class="mc-r">' + won(r.total) + '</span></div>' +
          '<div class="mc-m"><span>' + r.rows.length + '건</span>' + (r.old ? '<span>' + badge('30일 초과 ' + A.short(r.old), 'red') + '</span>' : '') + '</div>' +
          '<div class="mc-a"><button class="btn sm" data-act="partnerSettle" data-v="' + esc(r.partner) + '">' + (tab === 'recv' ? '수금' : '지급') + '</button></div></div>';
      });
      return h + '</div>';
    }
    var cols = [
      { k: 'partner', t: '거래처', w: 260, html: function (r) { return '<span class="nm">' + esc(r.partner) + '</span>'; } },
      { k: 'cnt', t: '미정산 건', w: 100, r: true, sortVal: function (r) { return r.rows.length; }, html: function (r) { return r.rows.length; } },
      { k: 'old', t: '30일 초과', w: 140, r: true, html: function (r) { return r.old ? '<span style="color:var(--red);font-weight:600">' + nf(r.old) + '</span>' : '-'; } },
      { k: 'total', t: tab === 'recv' ? '남은 미수금' : '남은 미지급금', w: 160, r: true, html: function (r) { return '<b>' + nf(r.total) + '</b>'; } },
      { k: 'first', t: '가장 오래된 전표', w: 130, r: true, sortVal: function (r) { return r.rows[0] ? r.rows[0].d : ''; }, html: function (r) { return r.rows[0] ? A.dShort(r.rows[0].d) : '-'; } },
      { k: '_act', t: '정산', w: 90, c: true, sort: false, html: function (r) {
        return '<button class="btn sm primary" data-act="partnerSettle" data-v="' + esc(r.partner) + '">' + (tab === 'recv' ? '수금' : '지급') + '</button>';
      } }
    ];
    h += '<div class="card"><div class="card-b flush">' + A.tableHTML(cols, A.sortRows(list, 'settle:' + tab, cols), {
      key: 'settle:' + tab, sort: 'total', dir: -1,
      emptyTitle: '남은 돈이 없습니다', empty: '모든 전표가 정산됐습니다.',
      foot: '합계 <b>' + won(total) + '</b>'
    }) + '</div></div>';
    return h;
  };
  A.act('settleTab', function (v) { A.go('settle', v); });

  function voucherBody() {
    var F = S.vf = S.vf || { q: '', type: 'all', from: '', to: '' };
    var list = S.ACC.vouchers.filter(function (v) {
      if (F.type !== 'all' && v.t !== F.type) return false;
      if (!A.inRange(v.d, F.from, F.to)) return false;
      if (F.q && !ERP.textHit(v.partner + ' ' + v.note + ' ' + v.d, F.q)) return false;
      return true;
    }).sort(function (a, b) { return a.d < b.d ? 1 : (a.d > b.d ? -1 : 0); });
    var supply = 0, vat = 0, total = 0;
    list.forEach(function (v) { supply += v.supply; vat += v.vat; total += v.total; });
    var h = '<div class="toolbar" style="margin-top:14px">' +
      '<div class="chips">' + [['all', '전체'], ['purchase', '매입'], ['sale', '매출']].map(function (x) {
        return '<button class="chip soft' + (F.type === x[0] ? ' on' : '') + '" data-act="vfType" data-v="' + x[0] + '">' + x[1] + '</button>';
      }).join('') + '</div>' +
      '<div class="search"><input type="text" id="vfQ" value="' + esc(F.q) + '" placeholder="거래처 · 적요"></div>' +
      '<div class="spacer"></div><span class="tiny muted">' + list.length + '건 · 공급가 ' + won(supply) + ' · 부가세 ' + won(vat) + '</span></div>';
    if (A.isMobile()) {
      h += '<div class="mlist">';
      list.slice(0, 200).forEach(function (v) {
        h += '<div class="mcard" data-act="voucherSheet" data-v="' + v.id + '">' +
          '<div class="mc-h"><span class="mc-n">' + esc(v.partner) + '</span><span class="mc-r">' + won(v.total) + '</span></div>' +
          '<div class="mc-m"><span>' + A.dShort(v.d) + '</span>' + badge(v.t === 'purchase' ? '매입' : '매출', v.t === 'purchase' ? 'blue' : 'green') +
          (v.tax === 'free' ? '<span>면세</span>' : '<span>과세</span>') + '<span>' + esc(v.note || '') + '</span></div></div>';
      });
      if (!list.length) h += '<div class="empty"><b>전표가 없습니다</b>입고·판매출고를 저장하면 자동으로 생깁니다.</div>';
      return h + '</div>';
    }
    var cols = [
      { k: 'd', t: '전표일자', w: 100 },
      { k: 't', t: '구분', w: 72, fl: function (v) { return v === 'purchase' ? '매입' : '매출'; }, html: function (r) { return badge(r.t === 'purchase' ? '매입' : '매출', r.t === 'purchase' ? 'blue' : 'green'); } },
      { k: 'partner', t: '거래처', w: 240, html: function (r) { return '<span class="nm">' + esc(r.partner) + '</span>'; } },
      { k: 'supply', t: '공급가액', w: 120, r: true, html: function (r) { return nf(r.supply); } },
      { k: 'vat', t: '부가세', w: 100, r: true, html: function (r) { return r.vat ? nf(r.vat) : '-'; } },
      { k: 'total', t: '합계', w: 130, r: true, html: function (r) { return '<b>' + nf(r.total) + '</b>'; } },
      { k: 'tax', t: '과세', w: 64, c: true, fl: function (v) { return v === 'free' ? '면세' : '과세'; }, html: function (r) { return r.tax === 'free' ? '면세' : '과세'; } },
      { k: 'src', t: '출처', w: 80, c: true, fl: function (v) { return v ? (v === 'meat' ? '원료육' : '완제품') : '직접'; }, html: function (r) { return r.src ? (r.src === 'meat' ? '원료육' : '완제품') : '직접'; } },
      { k: '_lock', t: '잠금', w: 84, c: true, sort: false, html: function (r) {
        var lk = A.guard ? A.guard.voucherLock(r) : null;
        return lk && lk.locked ? A.guard.lockBadge(lk) : '<span class="muted">-</span>';
      } },
      { k: 'note', t: '적요', w: 200, html: function (r) { return '<span class="muted">' + esc(r.note || '') + '</span>'; } },
      { k: '_stmt', t: '', w: 100, c: true, sort: false, html: function (r) {
        return '<button class="btn sm" data-act="stmtVoucher" data-v="' + r.id + '">거래명세표</button>';
      } }
    ];
    A.csvJobsCurrent.vouchers = function () {
      var out = [['전표일자', '구분', '거래처', '공급가액', '부가세', '합계', '과세', '출처', '적요']];
      list.forEach(function (v) {
        out.push([v.d, v.t === 'purchase' ? '매입' : '매출', v.partner, v.supply, v.vat, v.total,
          v.tax === 'free' ? '면세' : '과세', v.src ? (v.src === 'meat' ? '원료육' : '완제품') : '직접', v.note || '']);
      });
      return { rows: out, name: '전표_' + (F.type === 'all' ? '전체' : F.type) + '_' + A.today().replace(/-/g, '') };
    };
    h += '<div class="card"><div class="card-b flush">' + A.tableHTML(cols, A.sortRows(list, 'voucher', cols), {
      key: 'voucher', sort: 'd', dir: -1, emptyTitle: '전표가 없습니다', empty: '입고·판매출고를 저장하면 자동으로 생깁니다.',
      onRow: function (r) { voucherSheet(r.id); }
    }) + '</div></div>';
    return h;
  }
  A.VIEWS['settle:bind'] = function (host) {
    var q = host.querySelector('#vfQ');
    if (q) q.addEventListener('input', function () {
      S.vf.q = q.value; clearTimeout(q._t);
      q._t = setTimeout(function () { A.render(); var n = $('#vfQ'); if (n) { n.focus(); n.setSelectionRange(n.value.length, n.value.length); } }, 250);
    });
    var tbl = host.querySelector('.tbl');
    if (tbl) { /* 행 클릭 정리는 전역 표 바인딩이 한다 */ }
  };
  A.act('vfType', function (v) { S.vf.type = v; A.render(); });
  A.act('partnerSettle', function (v) { partnerSettle(v); });
  A.act('voucherSheet', function (v) { voucherSheet(Number(v)); });

  function partnerSettle(partner) {
    var isRecv = (S.q.settle || 'recv') !== 'pay';
    var led = ERP.accLedger(S.ACC, '', '', partner)[0] || { sale: 0, received: 0, receivable: 0, purchase: 0, paid: 0, payable: 0 };
    var rows = isRecv ? A.aging('sale') : A.aging('purchase');
    var one = rows.filter(function (r) { return r.partner === partner; })[0];
    var amt = one ? one.total : 0;
    var invs = one ? one.rows : [];
    var payType = isRecv ? 'in' : 'out';
    var pays = (S.ACC.payments || []).filter(function (p) { return p.partner === partner && p.t === payType; })
      .sort(function (a, b) { return a.d < b.d ? 1 : (a.d > b.d ? -1 : b.id - a.id); });
    var body = '<div class="stat-line"><span>매출 <b>' + won(led.sale) + '</b></span><span>수금 <b>' + won(led.received) + '</b></span>' +
      '<span>남은 미수금 <b>' + won(led.receivable) + '</b></span>' +
      (led.purchase || led.payable ? '<span>매입 <b>' + won(led.purchase) + '</b></span><span>남은 미지급 <b>' + won(led.payable) + '</b></span>' : '') +
      (one && one.advance ? '<span>선' + (isRecv ? '수' : '지') + '금 <b>' + won(one.advance) + '</b></span>' : '') + '</div>';
    body += '<div class="sec-t">미정산 전표 — 전표별로 나눠 배분</div>';
    if (invs.length) {
      body += '<div class="al-list" id="alList">';
      invs.forEach(function (r) {
        body += '<label class="al-row"><input type="checkbox" data-v="' + r.id + '" checked>' +
          '<span class="al-d">' + A.dShort(r.d) + '</span>' +
          '<span class="al-t">' + esc(A.cleanNote(r.note) || '전표 ' + r.id) + (r.age > 30 ? ' ' + badge(r.age + '일', 'red') : '') + '</span>' +
          '<span class="al-r">' + won(r.total) + '</span>' +
          '<input class="inp r al-a" data-a="' + r.id + '" inputmode="numeric" value="' + Math.round(r.total) + '">' +
          '</label>';
      });
      body += '</div>' +
        '<div class="row" style="margin-top:8px"><button class="btn sm" type="button" data-x="fifo">FIFO 자동 배분</button>' +
        '<button class="btn sm" type="button" data-x="all">전액</button>' +
        '<button class="btn sm ghost" type="button" data-x="none">0으로</button>' +
        '<span class="tiny muted" id="alSum"></span></div>';
    } else body += '<p class="hint">미정산 전표가 없습니다.</p>';
    body += '<div class="sec-t">' + (isRecv ? '수금' : '지급') + ' 등록</div>' +
      '<div class="fgrid">' + field('날짜', A.dateInput(A.today(), 'stDate')) +
      field('금액', '<input class="inp r" id="stAmt" inputmode="numeric" value="' + (amt || '') + '">') +
      field('수단', '<select class="inp" id="stMethod">' + ['계좌이체', '카드', '현금', '어음', '기타'].map(function (m) { return '<option>' + m + '</option>'; }).join('') + '</select>') +
      field('메모', '<input class="inp" id="stNote" placeholder="예: 11월분 일부">') + '</div>' +
      '<label class="row" style="margin-top:10px;gap:8px;font-size:12.5px"><input type="checkbox" id="stAdvance"> 배분하고 남은 금액은 선' + (isRecv ? '수' : '지') + '금으로 두기</label>' +
      '<p class="hint" style="margin:6px 0 0">전표를 체크하고 금액을 나눠 적으면 그 전표만 정산됩니다. 금액이 남으면 오래된 전표부터 자동 배분합니다.</p>';
    if (pays.length) {
      body += '<div class="sec-t">지난 ' + (isRecv ? '수금' : '지급') + ' — 잘못 넣었으면 취소</div>';
      pays.slice(0, 10).forEach(function (p) {
        var al = A.parseAlloc(p.note);
        body += '<div class="kv"><span>' + A.dShort(p.d) + ' · ' + esc(p.method || '') + ' ' + esc(A.cleanPayNote(p.note) || '') +
          (al && al.v && al.v.length ? ' <span class="badge blue">전표 ' + al.v.length + '건 배분</span>' :
            (al && al.adv ? ' <span class="badge">선' + (isRecv ? '수' : '지') + '금</span>' : '')) + '</span>' +
          '<span><b>' + won(p.amount) + '</b> <button class="btn sm ghost" data-x="cancelPay" data-p="' + p.id + '">취소</button></span></div>';
      });
    }
    A.openSheet({
      title: partner, sub: (isRecv ? '수금 · 전표별 배분' : '지급 · 전표별 배분'), size: 'wide', body: body,
      footer: '<button class="btn ghost" data-x="cancel">닫기</button><div class="spacer"></div>' +
        '<button class="btn primary" data-x="save">' + (isRecv ? '수금 저장' : '지급 저장') + '</button>',
      mount: function (box, sh) {
        function sumSel() {
          var s = 0;
          box.querySelectorAll('#alList input[data-a]').forEach(function (el) {
            var cb = box.querySelector('#alList input[data-v="' + el.getAttribute('data-a') + '"]');
            if (cb && cb.checked) s += Number(el.value || 0);
          });
          var el = box.querySelector('#alSum');
          if (el) el.textContent = '배분 합계 ' + won(s);
          return s;
        }
        function applyFifo() {
          var left = Number(box.querySelector('#stAmt').value || 0);
          box.querySelectorAll('#alList .al-row').forEach(function (row) {
            var cb = row.querySelector('input[data-v]');
            var amtEl = row.querySelector('input[data-a]');
            var rest = Number(row.querySelector('.al-r').textContent.replace(/[^0-9.-]/g, '')) || 0;
            var a = Math.min(left, rest);
            cb.checked = a > 0.5;
            amtEl.value = a > 0.5 ? Math.round(a) : 0;
            left -= a;
          });
          sumSel();
        }
        var fifo = box.querySelector('[data-x="fifo"]');
        if (fifo) fifo.onclick = applyFifo;
        var all = box.querySelector('[data-x="all"]');
        if (all) all.onclick = function () {
          box.querySelectorAll('#alList .al-row').forEach(function (row) {
            var cb = row.querySelector('input[data-v]');
            cb.checked = true;
            row.querySelector('input[data-a]').value = Math.round(Number(row.querySelector('.al-r').textContent.replace(/[^0-9.-]/g, '')) || 0);
          });
          box.querySelector('#stAmt').value = sumSel();
        };
        var none = box.querySelector('[data-x="none"]');
        if (none) none.onclick = function () {
          box.querySelectorAll('#alList .al-row').forEach(function (row) {
            row.querySelector('input[data-v]').checked = false;
            row.querySelector('input[data-a]').value = 0;
          });
          sumSel();
        };
        box.addEventListener('input', function (e) {
          if (e.target && e.target.getAttribute && e.target.getAttribute('data-a')) sumSel();
        });
        box.querySelectorAll('[data-x="cancelPay"]').forEach(function (b) {
          b.onclick = function () {
            var id = Number(b.getAttribute('data-p'));
            var pay = pays.filter(function (p) { return p.id === id; })[0];
            A.confirmBox('이 ' + (isRecv ? '수금' : '지급') + ' ' + won(pay ? pay.amount : 0) + '을 취소할까요?<br>' +
              '<span class="tiny muted">전표 잔액이 원래대로 돌아갑니다.</span>', '정산 취소', function () {
              SB.db.accPaymentDelete(id).then(function () {
                sh.close(); A.toast('정산을 취소했습니다 — 잔액이 되돌아갔습니다.', 'ok', 4000); A.load({ force: true });
              }, function (e) { A.toast((e && e.message) || '취소하지 못했습니다.', 'err', 5000); });
            }, { danger: true, title: '정산 취소' });
          };
        });
        box.querySelector('[data-x="cancel"]').onclick = sh.close;
        box.querySelector('[data-x="save"]').onclick = function () {
          var dt = box.querySelector('#stDate').value.trim();
          var date = dt ? A.parseSmartDate(dt) : A.today();
          var amount = Number(box.querySelector('#stAmt').value || 0);
          if (!date) { A.toast('날짜를 확인해 주세요.', 'err'); return; }
          if (!(amount > 0)) { A.toast('금액을 입력하세요.', 'err'); return; }
          var allocs = [];
          if (box.querySelector('#alList')) {
            box.querySelectorAll('#alList input[data-v]').forEach(function (cb) {
              if (!cb.checked) return;
              var id = Number(cb.getAttribute('data-v'));
              var a = Number(box.querySelector('#alList input[data-a="' + id + '"]').value || 0);
              if (a > 0.5) allocs.push({ id: id, a: Math.round(a) });
            });
          }
          var sum = allocs.reduce(function (t, x) { return t + x.a; }, 0);
          if (sum > amount + 0.5) { A.toast('배분 합계(' + won(sum) + ')가 입금액보다 큽니다.', 'err', 5000); return; }
          var note = box.querySelector('#stNote').value.trim();
          var keepAdvance = box.querySelector('#stAdvance').checked;
          if (allocs.length || keepAdvance) {
            note = (note ? note + ' ' : '') + '[[AL:' + JSON.stringify({ v: allocs, adv: keepAdvance ? 1 : 0 }) + ']]';
          }
          SB.db.accPaymentSave({
            date: date, partner: partner, type: payType, amount: amount,
            method: box.querySelector('#stMethod').value, note: note
          }).then(function () {
            sh.close();
            A.toast((isRecv ? '수금' : '지급') + ' ' + won(amount) + ' 저장' +
              (allocs.length ? ' · 전표 ' + allocs.length + '건 배분' : ' · 오래된 전표부터 자동 배분'), 'ok', 4200);
            A.load({ force: true });
          }, function (e) { A.toast((e && e.message) || '저장하지 못했습니다.', 'err', 5000); });
        };
        sumSel();
        if (box.querySelector('#alList')) applyFifo();
      }
    });
  }
  /* ============================== 정산 취소 (전체) ============================== */
  A.act('payCancelList', function () {
    var pays = (S.ACC.payments || []).slice().sort(function (a, b) {
      return a.d < b.d ? 1 : (a.d > b.d ? -1 : b.id - a.id);
    }).slice(0, 60);
    var body = '<p class="hint" style="margin:0 0 10px">잘못 넣은 수금·지급을 골라 취소합니다. 취소하면 전표 잔액이 원래대로 돌아가고 그 정산 줄은 목록에서 사라집니다.</p>';
    if (!pays.length) body += '<div class="empty"><b>정산 기록이 없습니다</b></div>';
    pays.forEach(function (p) {
      var al = A.parseAlloc(p.note);
      body += '<div class="kv"><span>' + A.dShort(p.d) + ' ' + badge(p.t === 'in' ? '수금' : '지급', p.t === 'in' ? 'green' : 'blue') + ' ' +
        esc(p.partner) + (A.cleanPayNote(p.note) ? ' · ' + esc(A.cleanPayNote(p.note)) : '') +
        (al && al.v ? ' <span class="badge">전표 ' + al.v.length + '건</span>' : '') + '</span>' +
        '<span><b>' + won(p.amount) + '</b> <button class="btn sm ghost" data-x="cp" data-p="' + p.id + '">취소</button></span></div>';
    });
    A.openSheet({
      title: '정산 취소', sub: '수금 · 지급 되돌리기', body: body,
      footer: '<button class="btn ghost" data-x="c">닫기</button>',
      mount: function (box, sh) {
        box.querySelector('[data-x="c"]').onclick = sh.close;
        box.querySelectorAll('[data-x="cp"]').forEach(function (b) {
          b.onclick = function () {
            var id = Number(b.getAttribute('data-p'));
            var pay = pays.filter(function (p) { return p.id === id; })[0];
            A.confirmBox('이 ' + (pay && pay.t === 'in' ? '수금' : '지급') + ' ' + won(pay ? pay.amount : 0) + '을 취소할까요?<br>' +
              '<span class="tiny muted">' + esc(pay ? pay.partner : '') + ' · 전표 잔액이 되돌아갑니다.</span>', '정산 취소', function () {
              SB.db.accPaymentDelete(id).then(function () {
                sh.close(); A.toast('정산을 취소했습니다.', 'ok'); A.load({ force: true });
              }, function (e) { A.toast((e && e.message) || '취소하지 못했습니다.', 'err', 5000); });
            }, { danger: true, title: '정산 취소' });
          };
        });
      }
    });
  });

  function voucherSheet(id) {
    var v = S.ACC.vouchers.filter(function (x) { return x.id === id; })[0]; if (!v) return;
    var cost = A.costOfVoucher(v);
    var LK = A.guard ? A.guard.voucherLock(v) : { locked: false, why: '' };
    var body = '<div class="stat-line"><span>' + badge(v.t === 'purchase' ? '매입' : '매출', v.t === 'purchase' ? 'blue' : 'green') +
      '</span><span>' + esc(v.d) + '</span><span>출처 <b>' + (v.src ? (v.src === 'meat' ? '원료육 입출고' : '완제품 입출고') : '직접 입력') + '</b></span></div>' +
      '<div class="kv"><span>공급가액</span><b>' + won(v.supply) + '</b></div>' +
      '<div class="kv"><span>부가세</span><b>' + won(v.vat) + '</b></div>' +
      '<div class="kv"><span>합계</span><b>' + won(v.total) + '</b></div>' +
      '<div class="kv"><span>세금계산서</span><b>' + esc(ERP.ACC_DOC[v.doc] || '-') + '</b></div>' +
      '<div class="kv"><span>적요</span><b>' + esc(A.cleanNote(v.note) || '-') + '</b></div>' +
      (v.t === 'sale' && cost !== null ? '<div class="kv"><span>연결 원가</span><b>' + won(cost) + '</b></div>' +
        '<div class="kv"><span>마진</span><b style="' + (v.supply - cost < 0 ? 'color:var(--red)' : '') + '">' + won(v.supply - cost) + '</b></div>' : '') +
      (A.v22 && A.v22.linkBlock ? A.v22.linkBlock(v) : '') +
      /* v2.3 안전장치 — 정산·연결된 전표는 여기서 수정·삭제를 막는다 */
      (LK.locked ? '<div class="warnline" style="margin-top:12px"><div><b>' +
        (LK.code === 'paid' ? '정산이 반영된 전표입니다' : '입고가 연결된 전표입니다') + '</b> — ' +
        esc(LK.why) + ' <span class="tiny muted">이 전표는 잠겨 있어 수정·삭제 버튼이 막힙니다.</span></div></div>' : '');
    A.openSheet({
      title: v.partner, sub: v.t === 'purchase' ? '매입 전표' : '매출 전표', body: body,
      footer: '<button class="btn ghost" data-x="cancel">닫기</button><div class="spacer"></div>' +
        '<button class="btn primary" data-x="stmt">거래명세표</button>' +
        (LK.locked
          ? '<button class="btn" disabled title="' + esc(LK.why) + '">전표 삭제 잠김</button>'
          : '<button class="btn danger" data-x="del">전표 삭제</button>'),
      mount: function (box, sh) {
        box.querySelector('[data-x="cancel"]').onclick = sh.close;
        box.querySelector('[data-x="stmt"]').onclick = function () {
          if (A.openStatement) A.openStatement(v);
          else A.toast('명세표를 열 수 없습니다. 새로고침해 주세요.', 'err');
        };
        var delBtn = box.querySelector('[data-x="del"]');
        if (!delBtn) return;
        delBtn.onclick = function () {
          var now = A.guard ? A.guard.voucherLock(v) : { locked: false };
          if (now.locked) { A.toast('지금은 지울 수 없습니다 — ' + now.why, 'err', 7000); A.render(); return; }
          A.confirmBox('이 전표를 지울까요?<br><span class="tiny muted">입출고 재고는 그대로 두고 회계 전표만 지웁니다.</span>', '전표 삭제', function () {
            var again = A.guard ? A.guard.voucherLock(v) : { locked: false };
            if (again.locked) { A.toast('정산·연결이 걸려 있어 지우지 않았습니다. ' + again.why, 'err', 7000); return; }
            SB.db.accVoucherDelete(v.id).then(function () {
              sh.close(); A.toast('전표를 지웠습니다.', 'ok'); A.load({ force: true });
            }, function (e) { A.toast((e && e.message) || '지우지 못했습니다.', 'err'); });
          }, { danger: true });
        };
      }
    });
  }
  /* 입출고에 단가가 있는데 전표가 없는 줄을 한 번에 전표로 만든다 */
  A.act('unreflected', function () {
    var have = {};
    S.ACC.vouchers.forEach(function (v) { if (v.src && v.srcId) have[v.src + ':' + v.srcId] = 1; });
    var free = [], tax = [];
    S.ST.logs.forEach(function (e) {
      if (!(e.amt > 0)) return;
      if (e.t === 'in') { if (!have['meat:' + e.dbid]) free.push({ kind: 'meat', id: e.dbid }); }
      else if (e.t === 'out' && ERP.destKey(e.dt) !== 'site') { if (!have['meat:' + e.dbid]) free.push({ kind: 'meat', id: e.dbid }); }
    });
    S.FP.fpLogs.forEach(function (g) {
      if (g.undone || !(g.amt > 0)) return;
      if (A.parsePr(g.note)) return;
      if (g.src === 'site' || (g.p || '').indexOf('현장') === 0) return;
      if (!have['fp:' + g.id]) tax.push({ kind: 'fp', id: g.id });
    });
    var n = free.length + tax.length;
    if (!n) { A.toast('미반영 전표가 없습니다. 모두 연결돼 있습니다.', 'ok'); return; }
    A.confirmBox('미반영 ' + n + '건을 매입·매출 전표로 만들까요?', '가져오기', function () {
      var jobs = [];
      if (free.length) jobs.push(SB.db.accReflect(free, 'free'));
      if (tax.length) jobs.push(SB.db.accReflect(tax, 'tax'));
      Promise.all(jobs).then(function (rs) {
        var made = 0; rs.forEach(function (x) { made += Number(x && x.ok) || 0; });
        A.toast(made + '건 전표 반영', 'ok'); A.load({ force: true });
      }, function (e) { A.toast((e && e.message) || '실패했습니다.', 'err'); });
    });
  });

  /* ============================== LOT 역추적 ============================== */
  A.VIEWS.track = function (q) {
    var h = '';
    if (q && /^(fp|raw):\d+$/.test(q) && S._openTrace !== q) {
      S._openTrace = q;
      var tg = q.split(':');
      setTimeout(function () { traceModal(tg[0], Number(tg[1])); }, 120);
    }
    if (!q) S._openTrace = '';
    /* v2.5 — 계보가 붙은 로트뿐 아니라 재고가 있는 완제품 로트까지 보여 준다.
       (투입 원료육을 안 고르고 입고한 로트도 여기서 눌러 「3일 해동 후보」를 볼 수 있게) */
    var produced = S.FP.fpLots.filter(function (l) { return l.qty > -0.0005; }).map(function (l) {
      var tr = A.traceFp(l.id);
      if (!tr) return null;
      return (tr.pr || l.qty > 0.0005) ? { lot: l, tr: tr, d: tr.pr ? tr.pr.d : (l.inD || '') } : null;
    }).filter(Boolean).sort(function (a, b) { return (b.d > a.d) ? 1 : -1; });

    h += '<div class="toolbar"><div class="search"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/></svg>' +
      '<input type="text" id="trQ" placeholder="완제품 · 원료육 이름"></div><div class="spacer"></div>' +
      '<span class="tiny muted">' + produced.length + '개 로트</span></div>';

    h += '<div class="grid split">';
    h += '<div class="card"><div class="card-h"><h2>완제품 로트</h2><span class="h-sub">누르면 계보가 펼쳐집니다</span></div><div class="card-b flush">';
    if (A.isMobile()) {
      h += '<div class="mlist" style="padding:10px">';
      if (!produced.length) h += '<div class="empty"><b>완제품 로트가 없습니다</b>입고 화면에서 완제품을 입고하면 여기에 쌓이고, [투입 원료육]을 고르면 계보까지 이어집니다.</div>';
      produced.forEach(function (x) {
        h += '<div class="mcard" data-act="traceOpen" data-v="fp:' + x.lot.id + '">' +
          '<div class="mc-h"><span class="mc-n">' + esc(x.lot.n) + '</span><span class="mc-r">' + qty(x.lot.qty, x.lot.unit) + '</span></div>' +
          '<div class="mc-m"><span>' + A.dShort(x.d) + '</span><span>' + (x.tr.inputs.length ? '원료 ' + x.tr.inputs.length + '종' : '연결 없음') + '</span>' +
          '<span>원가 ' + (x.lot.inp ? won(x.lot.inp) : '-') + '</span></div>' +
          '<div class="mc-a"><button class="btn sm" data-act="traceOpen" data-v="fp:' + x.lot.id + '">계보 보기</button></div></div>';
      });
      h += '</div>';
    } else {
      var cols = [
        { k: 'n', t: '완제품', w: 260, html: function (r) { return '<span class="nm">' + esc(r.n) + '</span><div class="sub">' + esc(r.lotNo || '') + '</div>'; } },
        { k: 'd', t: '입고 · 생산일', w: 110 },
        { k: 'q', t: '수량', w: 100, r: true },
        { k: 'ins', t: '투입 원료', w: 150, html: function (r) { return r.insNames; } },
        { k: 'cost', t: '제조원가', w: 120, r: true },
        { k: 'x', t: '', w: 100, c: true, sort: false, html: function (r) { return '<button class="btn sm" data-act="traceOpen" data-v="fp:' + r.id + '">계보</button>'; } }
      ];
      var rows = produced.map(function (x) {
        var names = x.tr.inputs.map(function (i) { return i.name; });
        return { n: x.lot.n, lotNo: x.lot.lot, d: x.d, q: qty(x.lot.qty, x.lot.unit),
          insNames: names.length ? (names.slice(0, 2).join(', ') + (names.length > 2 ? ' 외' : '')) : '<span class="muted">연결 없음</span>',
          cost: x.lot.inp > 0 ? won(x.lot.inp) : '-', id: x.lot.id };
      });
      h += A.tableHTML(cols, A.sortRows(rows, 'track', cols), { key: 'track', sort: 'd', dir: -1,
        emptyTitle: '완제품 로트가 없습니다', empty: '입고 화면에서 완제품을 입고하면 여기에 쌓이고, [투입 원료육]을 고르면 계보까지 이어집니다.',
        onRow: function (r) { if (r.id) A.ACTS.traceOpen('fp:' + r.id); } });
    }
    h += '</div></div>';

    /* 원료육에서 찾기 */
    h += '<div class="card"><div class="card-h"><h2>원료육에서 찾기</h2></div><div class="card-b">' +
      '<p class="hint" style="margin:0 0 10px">원료육 로트를 고르면 <b>입고 → 해동 → 어떤 제품 → 어디로 납품</b>이 한 줄로 나옵니다.</p>' +
      '<div id="trRawList" style="max-height:380px;overflow:auto">';
    var rawAll = S.ST.lots.filter(function (l) { return l.fq + l.cq > 0.004 || A.traceRaw(l.dbid).ins.length; })
      .map(function (l) { return { l: l, tr: A.traceRaw(l.dbid) }; })
      .sort(function (a, b) { return (b.tr.ins.length + b.tr.thaws.length) - (a.tr.ins.length + a.tr.thaws.length); })
      .slice(0, 80);
    var rawList = rawAll;
    rawList.forEach(function (x) {
      var l = x.l, tr = x.tr;
      h += '<button class="pick-row" data-act="traceOpen" data-v="raw:' + l.dbid + '"><span class="pr-n">' + esc(l.n) + '</span>' +
        '<span class="pr-s">' + kgv(l.fq + l.cq) + (tr.ins.length ? ' · 입고 ' + tr.ins.length : ' · 이력 없음') +
        (tr.uses.length ? ' · 생산 ' + tr.uses.length + '회' : '') + '</span></button>';
    });
    if (!rawList.length) h += '<div class="empty">원료육이 없습니다.</div>';
    h += '</div></div></div></div>';
    h += '<p class="hint" style="margin-top:10px">추적 번호(IN · TH · PR)는 표에 보이지 않고 이 계보 화면 안에서만 작게 표시됩니다.</p>';
    return h;
  };
  A.VIEWS['track:bind'] = function (host) {
    var q = host.querySelector('#trQ');
    if (q) q.addEventListener('input', function () {
      var v = q.value;
      host.querySelectorAll('.mlist .mcard, .tbl tbody tr.data').forEach(function (el) {
        el.style.display = ERP.textHit(el.textContent || '', v) ? '' : 'none';
      });
    });
  };
  A.act('traceOpen', function (v) {
    var p = String(v).split(':');
    traceModal(p[0], Number(p[1]));
  });

  function traceModal(kind, id) {
    if (kind === 'fp') return traceFpModal(id);
    return traceRawModal(id);
  }
  function traceIdChip(t) { return '<span class="trace-ref">' + esc(t) + '</span>'; }

  /* v2.5 — 완제품 입고에 투입 원료육을 안 적었을 때: 입고일 직전 3일 내 해동 내역(참고) */
  function minusDays(date, n) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(date || '').slice(0, 10));
    if (!m) return '';
    var dt = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
    dt.setDate(dt.getDate() - n);
    var mm = dt.getMonth() + 1, dd = dt.getDate();
    return dt.getFullYear() + '-' + (mm < 10 ? '0' : '') + mm + '-' + (dd < 10 ? '0' : '') + dd;
  }
  function thawNear(base, days) {
    var b = String(base || '').slice(0, 10);
    if (!b) return [];
    var from = minusDays(b, days || 3), out = [];
    (S.ST.logs || []).forEach(function (e) {
      if (e.t !== 'thaw' || !e.lid) return;
      if (String(e.d) < from || String(e.d) > b) return;
      var l = A.lotById(Number(e.lid));
      out.push({ id: e.dbid, d: e.d, n: e.n || (l && l.n) || '', k: Number(e.k || 0),
        v: e.v || (l && l.v) || '', i: (l && l.i) || e.i || '' });
    });
    out.sort(function (a, b2) { return a.d < b2.d ? -1 : (a.d > b2.d ? 1 : 0); });
    return out;
  }
  function thawNearHTML(base) {
    var list = thawNear(base, 3);
    var h = '<div class="sec-t" style="margin:16px 0 6px">직접 연결된 원료육 없음 — 입고일 직전 3일 내 해동 내역(참고)</div>';
    if (!list.length) return h + '<p class="hint" style="margin:0">입고일 직전 3일 내 해동 내역이 없습니다.</p>';
    h += '<div class="tp-list">';
    list.forEach(function (t) {
      h += '<div class="tp-row"><span class="tp-t"><b>' + esc(A.dShort(t.d)) + ' 해동</b> · ' + esc(t.n) + ' ' + kgv(t.k) +
        (t.v ? ' <span class="muted">(' + esc(t.v) + (t.i ? ' · ' + esc(A.dShort(t.i)) + ' 입고' : '') + ')</span>' : '') +
        '</span></div>';
    });
    h += '</div>';
    return h + '<p class="hint" style="margin:6px 0 0">입고할 때 [투입 원료육]을 고르면 다음부터 여기에 바로 이어집니다.</p>';
  }

  function traceFpModal(lotId) {
    var tr = A.traceFp(lotId);
    if (!tr) { A.toast('로트를 찾을 수 없습니다. 새로고침해 주세요.', 'err'); return; }
    var l = tr.lot;
    var srcIn = !!(tr.block && tr.block.src === 'in');
    var meatIns = tr.inputs.filter(function (x) { return x.kind === 'meat'; });
    var ins0 = S.FP.fpLogs.filter(function (g) { return g.lotId === l.id && g.t === 'IN' && !g.undone; });
    ins0.sort(function (a, b) { return a.d < b.d ? -1 : 1; });
    var baseDate = tr.pr ? tr.pr.d : ((ins0[0] && ins0[0].d) || l.inD || '');
    var prDate = baseDate;
    var totalIn = 0; tr.inputs.forEach(function (x) { totalIn += x.cost; });
    function closeBtn(sh) { return function () { sh.close(); }; }

    /* 계보가 없거나(직접 입고 재고) 투입 원료육이 비어 있으면 — 참고 후보를 함께 보여 준다 */
    if (!tr.pr) {
      var h0 = '<div class="trace-head"><div><div class="th-n">' + esc(l.n) + '</div>' +
        '<div class="th-s">' + esc(l.lot || '') + ' · ' + qty(l.qty, l.unit) + ' · 소비기한 ' + A.dShort2(l.e) + '</div>' +
        '<div class="th-s">입고 ' + A.dFull(prDate) + (l.inp > 0 ? ' · 단가 ' + won(l.inp) : '') + '</div></div>' +
        '<div class="th-r"><b>' + qty(l.qty, l.unit) + '</b>현재고</div></div>';
      h0 += '<p class="hint" style="margin:10px 0 0">이 로트에는 <b>투입 원료육 계보가 연결되어 있지 않습니다.</b>' +
        (ins0.length ? '<br>입고 기록: ' + ins0.map(function (g) {
          return A.dShort(g.d) + ' ' + esc(g.p || '거래처 없음');
        }).join(' · ') : '') + '</p>';
      h0 += thawNearHTML(prDate);
      A.openSheet({
        title: 'LOT 계보', sub: l.n, body: h0,
        footer: '<div class="spacer"></div><button class="btn" data-x="close">닫기</button>',
        mount: function (box, sh) { box.querySelector('[data-x="close"]').onclick = closeBtn(sh); }
      });
      return;
    }
    var h = '<div class="trace-head"><div><div class="th-n">' + esc(l.n) + '</div>' +
      '<div class="th-s">' + esc(l.lot || '') + ' · ' + qty(l.qty, l.unit) + ' · 소비기한 ' + A.dShort2(l.e) + '</div>' +
      '<div class="th-s">' + (srcIn ? '입고 ' : '생산 ') + A.dFull(prDate) +
      (srcIn ? (l.inp > 0 ? ' · 입고단가 ' + won(l.inp) : '') : (' · 투입원가 ' + won(totalIn) + ' · 개당 ' + won(l.inp))) + '</div></div>' +
      '<div class="th-r"><b>' + won(srcIn ? (l.inp * l.qty || 0) : totalIn) + '</b>' +
      (srcIn ? '입고 금액' : '총 제조원가') + '<br>' + traceIdChip(tr.prId) + '</div></div>';

    h += '<div class="chain">';
    /* 1. 원료육 입고 */
    tr.inputs.forEach(function (x, idx) {
      if (x.kind !== 'meat') return;
      var L = x.lot;
      var inLog = x.inLogs[0];
      h += '<div class="step in"><span class="dot"></span><div class="st-h"><b>원료육 입고</b>' +
        '<span class="st-d">' + A.dFull(inLog ? inLog.d : (L ? L.i : '')) + '</span>' +
        (inLog ? traceIdChip(A.traceId('IN', inLog.dbid, inLog.d)) : '') + '</div>' +
        '<div class="st-b">' + esc(x.name) + (x.kg > 0 ? ' <b>' + kgv(x.kg) + '</b> · ' + won(x.price) + '/kg' +
          (x.cost ? ' (투입원가 ' + won(x.cost) + ')' : '') : ' <span class="muted">투입량 미기록</span>') + '</div>' +
        '<div class="st-t">' +
        '<span>매입처 <b>' + esc((L && L.v) || (inLog ? inLog.v : '') || '-') + '</b></span>' +
        '<span>브랜드 <b>' + esc((L && L.b) || '-') + '</b></span>' +
        '<span>원산지 <b>' + esc((L && L.o) || '-') + '</b></span>' +
        '<span>소비기한 <b>' + A.dShort2(L ? L.e : '') + '</b></span>' +
        '</div></div>';
      /* 2. 해동 — 입고에 붙인 해동 줄(x.th)이 있으면 그 줄을 그대로 짚는다 */
      var th = null;
      if (x.th) {
        for (var q = 0; q < S.ST.logs.length; q++) if (Number(S.ST.logs[q].dbid) === Number(x.th)) { th = S.ST.logs[q]; break; }
      }
      if (!th) th = x.thaws.filter(function (t) { return t.d <= prDate; })[0] || x.thaws[0];
      if (th) {
        h += '<div class="step th"><span class="dot"></span><div class="st-h"><b>해동</b>' +
          '<span class="st-d">' + A.dFull(th.d) + '</span>' + traceIdChip(A.traceId('TH', th.dbid, th.d)) + '</div>' +
          '<div class="st-b">' + kgv(th.k) + ' 냉동 → 냉장' + (A.cleanNote(th.note) ? ' · 메모 “' + esc(A.cleanNote(th.note)) + '”' : '') + '</div></div>';
      }
    });
    /* 3. 부자재 */
    tr.inputs.forEach(function (x) {
      if (x.kind !== 'fp') return;
      h += '<div class="step in"><span class="dot"></span><div class="st-h"><b>부자재 · 소스 투입</b><span class="st-d">—</span></div>' +
        '<div class="st-b">' + esc(x.name) + ' <b>' + qty(x.qty, x.unit) + '</b> · ' + won(x.cost) + '</div></div>';
    });
    /* 4. 완제품 입고 / (과거) 생산완료 */
    h += '<div class="step pr"><span class="dot"></span><div class="st-h"><b>' + (srcIn ? '완제품 입고' : '생산완료') + '</b>' +
      '<span class="st-d">' + A.dFull(prDate) + '</span>' + traceIdChip(tr.prId) + '</div>' +
      '<div class="st-b">' + esc(l.n) + ' <b>' + qty(l.qty, l.unit) + '</b> ' + (srcIn ? '입고' : '생산') +
      (srcIn ? (l.inp > 0 ? ' · 입고단가 <b>' + won(l.inp) + '</b>' : '') : ' · 개당 제조원가 <b>' + won(l.inp) + '</b>') + '</div>' +
      '<div class="st-t"><span>담당 <b>' + esc(tr.pr.worker || '-') + '</b></span>' +
      (tr.pr.p ? '<span>거래처 <b>' + esc(tr.pr.p) + '</b></span>' : '') +
      (tr.block && tr.block.n ? '<span>메모 <b>' + esc(tr.block.n) + '</b></span>' : '') + '</div></div>';
    /* 5. 납품 */
    if (tr.outs.length) {
      tr.outs.forEach(function (g) {
        h += '<div class="step out"><span class="dot"></span><div class="st-h"><b>납품 · 출고</b>' +
          '<span class="st-d">' + A.dFull(g.d) + '</span></div>' +
          '<div class="st-b">' + esc(g.p || '거래처 없음') + ' · ' + qty(g.q, g.unit) + (g.amt ? ' · ' + won(g.amt) : '') + '</div></div>';
      });
    } else {
      h += '<div class="step out"><span class="dot"></span><div class="st-h"><b>납품</b><span class="st-d">아직 없음</span></div>' +
        '<div class="st-b muted">창고에 있습니다. 출고하면 이 자리에 납품처가 붙습니다.</div></div>';
    }
    h += '</div>';
    if (!meatIns.length) h += thawNearHTML(prDate);
    A.openSheet({ title: 'LOT 계보', sub: l.n, body: h, footer: '<div class="spacer"></div><button class="btn" data-x="close">닫기</button>', mount: function (box, sh) {
      box.querySelector('[data-x="close"]').onclick = closeBtn(sh);
      var o = box.querySelector('[data-x="out"]');
      if (o) o.onclick = function () { sh.close(); };
    } });
  }

  function traceRawModal(lotId) {
    var tr = A.traceRaw(lotId);
    if (!tr) { A.toast('로트를 찾을 수 없습니다.', 'err'); return; }
    var l = tr.lot;
    var h = '<div class="trace-head"><div><div class="th-n">' + esc(l.n) + '</div>' +
      '<div class="th-s">' + esc(l.v || '') + (l.b ? ' · ' + esc(l.b) : '') + ' · 재고 ' + kgv(l.fq + l.cq) + '</div>' +
      '<div class="th-s">입고 ' + A.dFull(l.i) + ' · 소비기한 ' + A.dShort2(l.e) + (l.price ? ' · ' + won(l.price) + '/kg' : '') + '</div></div>' +
      '<div class="th-r"><b>' + (tr.uses.length ? tr.uses.length + '회' : '—') + '</b>생산에 투입</div></div>';
    h += '<div class="chain">';
    tr.ins.forEach(function (e) {
      h += '<div class="step in"><span class="dot"></span><div class="st-h"><b>입고</b><span class="st-d">' + A.dFull(e.d) + '</span>' +
        traceIdChip(A.traceId('IN', e.dbid, e.d)) + '</div><div class="st-b">' + kgv(e.k) + (e.amt ? ' · ' + won(e.amt) : '') +
        (A.cleanNote(e.note) ? ' · ' + esc(A.cleanNote(e.note)) : '') + '</div></div>';
    });
    tr.thaws.forEach(function (e) {
      h += '<div class="step th"><span class="dot"></span><div class="st-h"><b>해동</b><span class="st-d">' + A.dFull(e.d) + '</span>' +
        traceIdChip(A.traceId('TH', e.dbid, e.d)) + '</div><div class="st-b">' + kgv(e.k) +
        (A.cleanNote(e.note) ? ' · 메모 “' + esc(A.cleanNote(e.note)) + '”' : '') + '</div></div>';
    });
    tr.uses.forEach(function (u) {
      h += '<div class="step pr"><span class="dot"></span><div class="st-h"><b>생산투입</b><span class="st-d">' + A.dFull(u.d) + '</span>' +
        traceIdChip(A.traceId('PR', u.log.id, u.d)) + '</div>' +
        '<div class="st-b">' + esc(u.name) + ' · ' + kgv(u.kg) + '</div></div>';
    });
    tr.outs.forEach(function (e) {
      h += '<div class="step out"><span class="dot"></span><div class="st-h"><b>출고</b><span class="st-d">' + A.dFull(e.d) + '</span></div>' +
        '<div class="st-b">' + esc(e.p || '-') + ' · ' + kgv(e.k) + (e.amt ? ' · ' + won(e.amt) : '') + '</div></div>';
    });
    if (!tr.ins.length) h += '<div class="warnline">이 로트는 입출고 이력 없이 재고만 등록돼 있습니다(초기 이관). 입고 기록이 없어 매입처·입고일을 보여 줄 수 없습니다.</div>';
    if (!tr.ins.length && !tr.thaws.length && !tr.uses.length) h += '<div class="empty">이 로트에는 아직 이력이 없습니다.</div>';
    h += '</div>';
    A.openSheet({ title: 'LOT 계보', sub: l.n, body: h, footer: '<div class="spacer"></div><button class="btn" data-x="close">닫기</button>', mount: function (box, sh) {
      box.querySelector('[data-x="close"]').onclick = sh.close;
    } });
  }

  /* ============================== 품목 · 거래처 · 이력 ============================== */
  A.VIEWS.manage = function (q) {
    var tab = (q || 'items');
    if (tab === 'partners') return partnersBody();
    if (tab === 'audit') return auditBody();
    return itemsBody();
  };
  A.act('manageTab', function (v) { A.go('manage', v); });
  A.act('productEdit', function (v) { productSheet(v); });
  A.act('productToggle', function (v) { var p = fpOf(v); if (p) toggleProduct(v, p.active === false); });
  A.act('productNew', function () { productSheet(''); });

  var ITEM_CATS = [['all', '전체'], ['fg', '완제품'], ['mat', '부재료'], ['sub', '부자재']];
  var ITEM_GRP_NAME = { raw: '원료육', fg: '완제품', mat: '부재료', sub: '부자재' };
  function itemRows() {
    var out = [];
    S.FP.fps.forEach(function (p) {
      out.push({ key: 'f:' + p.code, kind: 'fp', code: p.code, n: p.n, cat: p.cat, grp: A.fpGroupOfCode(p.code, p.cat),
        spec: p.spec, unit: p.unit, stock: p.stock, active: p.active !== false, inp: p.inp, outp: p.outp });
    });
    var raw = {};
    S.ST.lots.forEach(function (l) {
      var q = l.fq + l.cq; if (q <= 0.004) return;
      if (!raw[l.n]) raw[l.n] = { key: 'm:' + l.n, kind: 'raw', code: '', n: l.n, cat: '원료육', grp: 'raw',
        spec: '', unit: 'kg', stock: 0, active: true, lots: 0, o: [], b: [], store: [] };
      var it = raw[l.n];
      it.stock += q; it.lots++;
      if (l.o) it.o.push(l.o);
      if (l.b) it.b.push(l.b);
      if (l.fq > 0.004) it.store.push('냉동');
      if (l.cq > 0.004) it.store.push('냉장');
    });
    Object.keys(raw).forEach(function (k) { out.push(raw[k]); });
    return out;
  }
  function itemsBody() {
    var F = S.if_ = S.if_ || { q: '', cat: 'all', zero: false };
    var all = itemRows();
    var cnt = { all: all.length, raw: 0, fg: 0, mat: 0, sub: 0 };
    all.forEach(function (x) { if (cnt[x.grp] !== undefined) cnt[x.grp]++; });
    var list = all.filter(function (p) {
      if (F.cat !== 'all' && p.grp !== F.cat) return false;
      if (!F.zero && p.kind === 'fp' && p.active === false) return false;
      if (F.q && !ERP.textHit(p.n + ' ' + p.code + ' ' + (p.spec || '') + ' ' + (p.cat || ''), F.q)) return false;
      if (!A.fMatch(F.fl, { code: p.code, grp: ITEM_GRP_NAME[p.grp] || p.grp, cat: p.cat, n: p.n, spec: p.spec,
        unit: p.unit, o: p.o || '', b: p.b || '', store: p.store || '' })) return false;
      return true;
    }).sort(function (a, b) { return String(a.n).localeCompare(String(b.n), 'ko'); });
    var zeroBtn = '<button class="chip soft' + (F.zero ? ' on' : '') + '" data-act="itZero" data-v="1">미사용 포함</button>';
    var addBtn = '<button class="btn sm" data-act="productNew">＋ 새 품목</button>';
    var h = '<div class="toolbar"><div class="search"><input type="text" id="itQ" value="' + esc(F.q) + '" placeholder="' + (A.isMobile() ? '품명 검색' : '품명 · 코드') + '"></div>' +
      A.fBarBtn('items') +
      (A.catTabs ? A.catTabs(F.cat, function (v) { return 'data-act="itCat" data-v="' + v + '"'; }) : '') +
      '<div class="spacer"></div>' +
      (A.isMobile() ? '' : zeroBtn + addBtn) + '</div>' +
      (A.isMobile() ? '<div class="chips puchips">' + zeroBtn + '<span class="spacer"></span>' + addBtn + '</div>' : '');
    if (A.isMobile()) {
      h += '<div class="mlist">';
      list.slice(0, 150).forEach(function (p) {
        h += '<div class="mcard" data-act="productEdit" data-v="' + (p.kind === 'fp' ? esc(p.code) : 'raw:' + esc(p.n)) + '">' +
          '<div class="mc-h"><span class="mc-n">' + esc(p.n) + '</span><span class="mc-r">' + qty(p.stock, p.unit) + '</span></div>' +
          '<div class="mc-m"><span>' + esc(p.cat) + '</span>' + (p.code ? '<span class="mono" style="font-size:10.5px">' + esc(p.code) + '</span>' : '') +
          (A.safetyOf(p.key) ? '<span>안전재고 ' + nf(A.safetyOf(p.key)) + '</span>' : '') +
          (p.active === false ? badge('미사용', 'red') : '') + '</div></div>';
      });
      if (!list.length) h += '<div class="empty"><b>품목이 없습니다</b>새 품목을 등록하세요.</div>';
      return h + '</div>';
    }
    var cols = [
      { k: 'code', t: '품목코드', w: 108, html: function (r) { return r.code ? '<span class="mono" style="font-size:11.5px">' + esc(r.code) + '</span>' : '<span class="muted">-</span>'; } },
      { k: 'n', t: '품명', w: 290, html: function (r) { return '<span class="nm">' + esc(r.n) + '</span>' + (r.active === false ? ' ' + badge('미사용', 'red') : ''); } },
      { k: 'cat', t: '구분', w: 90 },
      { k: 'spec', t: '규격', w: 120 },
      { k: 'unit', t: '단위', w: 58, c: true, html: function (r) { return esc(A.unitTxt ? A.unitTxt(r.unit) : r.unit); } },
      { k: 'stock', t: '재고', w: 90, r: true, html: function (r) { return qty(r.stock, ''); } },
      { k: 'safety', t: '안전재고', w: 92, r: true, html: function (r) { var v = A.safetyOf(r.key); return v ? nf(v) : '<span class="muted">-</span>'; } },
      { k: '_act', t: '', w: 132, c: true, sort: false, html: function (r) {
        return '<span class="tacts"><button class="tact" data-act="productEdit" data-v="' + (r.kind === 'fp' ? esc(r.code) : 'raw:' + esc(r.n)) + '">수정</button>' +
          (r.kind === 'fp' ? '<button class="tact' + (r.active === false ? '' : ' danger') + '" data-act="productToggle" data-v="' + esc(r.code) + '">' + (r.active === false ? '사용' : '미사용') + '</button>' : '') +
          '</span>';
      } }
    ];
    h += '<div class="card"><div class="card-b flush">' + A.tableHTML(cols, A.sortRows(list, 'items', cols), {
      key: 'items', sort: 'n', dir: 1, emptyTitle: '품목이 없습니다', empty: '새 품목을 등록하세요.',
      onRow: function (r) { productSheet(r.kind === 'fp' ? r.code : 'raw:' + r.n); }
    }) + '</div></div>' +
      '<p class="hint" style="margin-top:8px">원료육 품목은 로트에서 이름을 모아 보여 줍니다. 안전재고를 적어 두면 대시보드 경고등에 뜸니다(이 계정·이 기기에만 저장).</p>';
    return h;
  }
  A.VIEWS['manage:bind'] = function (host) {
    var q = host.querySelector('#itQ');
    if (q) q.addEventListener('input', function () {
      S.if_.q = q.value; clearTimeout(q._t);
      q._t = setTimeout(function () { A.render(); var n = $('#itQ'); if (n) { n.focus(); n.setSelectionRange(n.value.length, n.value.length); } }, 250);
    });
    var pq = host.querySelector('#ptQ');
    if (pq) pq.addEventListener('input', function () {
      S.pf_ = S.pf_ || {}; S.pf_.q = pq.value; clearTimeout(pq._t);
      pq._t = setTimeout(function () { A.render(); var n = $('#ptQ'); if (n) { n.focus(); n.setSelectionRange(n.value.length, n.value.length); } }, 250);
    });
    var aq = host.querySelector('#auQ');
    if (aq) aq.addEventListener('input', function () {
      var v = aq.value.toLowerCase();
      host.querySelectorAll('#auList .lf, #auList .kv').forEach(function (el) {
        el.style.display = (el.textContent || '').toLowerCase().indexOf(v) >= 0 ? '' : 'none';
      });
    });
  };
  A.act('itCat', function (v) { S.if_.cat = v; A.render(); });
  A.act('itZero', function () { var F = S.if_; F.zero = !F.zero; A.render(); });

  function productSheet(code) {
    var isRaw = String(code).indexOf('raw:') === 0;
    if (isRaw) return rawItemSheet(String(code).slice(4));
    var p = code ? fpOf(code) : null;
    var key = 'f:' + (p ? p.code : '');
    var body = '<div class="fgrid">' +
      field('품명', '<input class="inp" id="pfName" value="' + esc(p ? p.n : '') + '">') +
      field('구분', '<select class="inp" id="pfCat">' + ['완제품', '부재료', '부자재', '소스', '향신료', '야채류', '기타'].map(function (c) {
        return '<option' + (p && p.cat === c ? ' selected' : '') + '>' + c + '</option>';
      }).join('') + '</select>') +
      field('규격', '<input class="inp" id="pfSpec" value="' + esc(p ? p.spec : '') + '">') +
      field('단위', '<input class="inp" id="pfUnit" value="' + esc(p ? p.unit : '개') + '">') +
      field('안전재고', '<input class="inp r" id="pfSafe" inputmode="numeric" value="' + (p && A.safetyOf(key) ? A.safetyOf(key) : '') + '" placeholder="비우면 경고 없음">') +
      '</div>' +
      (p ? '<p class="hint" style="margin:8px 0 0">코드 ' + esc(p.code) + ' · 현재고 ' + qty(p.stock, p.unit) + '</p>' : '<p class="hint" style="margin:8px 0 0">코드는 자동으로 붙습니다.</p>');
    A.openSheet({
      title: p ? '품목 수정' : '새 품목', body: body,
      footer: (p ? '<button class="btn ' + (p.active === false ? '' : 'danger') + '" data-x="toggle">' + (p.active === false ? '사용으로' : '미사용으로') + '</button>' : '') +
        '<div class="spacer"></div><button class="btn ghost" data-x="cancel">취소</button><button class="btn primary" data-x="save">저장</button>',
      mount: function (box, sh) {
        box.querySelector('[data-x="cancel"]').onclick = sh.close;
        var tg = box.querySelector('[data-x="toggle"]');
        if (tg) tg.onclick = function () { sh.close(); toggleProduct(p.code, p.active === false); };
        box.querySelector('[data-x="save"]').onclick = function () {
          var name = box.querySelector('#pfName').value.trim();
          if (!name) { A.toast('품명을 입력하세요.', 'err'); return; }
          var nc = box.querySelector('#pfCat').value;
          SB.db.fpProductSave({
            code: p ? p.code : ERP.fpNextCode(S.FP.fps), cat: nc, name: name,
            spec: box.querySelector('#pfSpec').value.trim(), unit: box.querySelector('#pfUnit').value.trim() || '개',
            inp: p ? p.inp : 0, outp: p ? p.outp : 0,
            active: p ? p.active !== false : true
          }).then(function (res) {
            var code2 = p ? p.code : ((res && res.code) || '');
            if (code2) A.safetySet('f:' + code2, box.querySelector('#pfSafe').value);
            sh.close(); A.toast('저장했습니다.', 'ok'); A.load({ force: true });
          }, function (e) { A.toast((e && e.message) || '저장하지 못했습니다.', 'err', 5000); });
        };
      }
    });
  }
  function rawItemSheet(name) {
    var key = 'm:' + name, q = 0, lots = 0;
    S.ST.lots.forEach(function (l) { if (l.n !== name) return; q += l.fq + l.cq; lots++; });
    var body = '<div class="stat-line"><span>재고 <b>' + kgv(q) + '</b></span><span>로트 <b>' + lots + '개</b></span></div>' +
      '<label class="field"><span>안전재고(kg)</span><input class="inp r" id="rfSafe" inputmode="decimal" value="' + (A.safetyOf(key) || '') + '" placeholder="비우면 경고 없음"></label>' +
      '<p class="hint" style="margin:8px 0 0">원료육 품목 이름·원산지·업체는 로트 [수정]에서 바꿉니다. 여기서는 안전재고만 정합니다.</p>';
    A.openSheet({
      title: name, sub: '원료육 품목', body: body,
      footer: '<div class="spacer"></div><button class="btn primary" data-x="save">저장</button>',
      mount: function (box, sh) {
        box.querySelector('[data-x="save"]').onclick = function () {
          A.safetySet(key, box.querySelector('#rfSafe').value);
          sh.close(); A.toast('안전재고를 저장했습니다.', 'ok'); A.render();
        };
      }
    });
  }
  function toggleProduct(code, on) {
    /* on = 바꿀 상태(true 사용 / false 미사용). 지금 상태의 반대를 넘겨받는다. */
    var p = fpOf(code); if (!p) return;
    var next = !!on;
    A.confirmBox((next ? '이 품목을 사용으로 되돌릴까요?' : '이 품목을 미사용으로 숨길까요?<br><span class="tiny muted">재고·이력은 그대로 남습니다.</span>'), '적용', function () {
      SB.db.fpProductSave({ code: p.code, cat: p.cat, name: p.n, spec: p.spec, unit: p.unit, inp: p.inp, outp: p.outp, active: next })
        .then(function () { A.toast('바꿨습니다.', 'ok'); A.load({ force: true }); },
          function (e) { A.toast((e && e.message) || '바꾸지 못했습니다.', 'err'); });
    });
  }

  /* ------------------------------ 거래처 ------------------------------ */
  /* 거래처는 partners_data.js(사업자 파일)를 그대로 읽고, 새로 등록·수정한 내용만 이 기기에 더한다.
     DB 스키마를 바꾸지 않는다. */
  function pStore() {
    var p = A.prefGet('partners');
    if (!(p && p.v)) p = { v: 1, add: [], edit: {}, act: {} };
    if (!p.act) p.act = {};
    return p;
  }
  function pSaveStore(p) { A.prefSet('partners', p); }
  /* v3.5.5 — 거래처 사용/미사용. 사업자 파일(partners_data.js)은 한 바이트도 건드리지 않고,
     key(사업자번호 || 이름) → false(미사용)만 이 계정·이 기기(localStorage)에 적는다.
     미사용은 입고·출고 거래처 검색과 검색 조건 추천에서만 빠지고, 지난 입출고 이력·재고는 그대로 남는다. */
  function pKeyOf(p) { return p.no || p.noFmt || p.n || ''; }
  function partnerOff(key) {
    if (!key) return false;
    return pStore().act[key] === false;
  }
  A.partnerOff = partnerOff;
  function setPartnerOff(key, off) {
    if (!key) return;
    var st = pStore();
    if (off) st.act[key] = false; else delete st.act[key];
    pSaveStore(st);
  }
  function localPartnerList() {
    var st = pStore();
    return st.add.map(function (x) { return { no: '', noFmt: '', a: x.n, n: x.n, tel: x.tel || '', own: x.own || '', biz: '', item: x.memo || '', addr: '', _local: true }; });
  }
  (function patchPartnerList() {
    try {
      if (!ERP.partnerList || ERP.partnerList._v3) return;
      var base = ERP.partnerList;
      var wrap = function () { return (base() || []).concat(localPartnerList()); };
      wrap._v3 = true;
      ERP.partnerList = wrap;
    } catch (e) { }
  })();
  function partnerRows() {
    var list = ERP.partnerList() || [], out = [], st = pStore();
    list.forEach(function (p) {
      if (p.off) return;
      var k = p.no || p.noFmt || p.n;
      var ov = st.edit[k] || {};
      out.push({ key: k, a: p.noFmt || p.no || '', n: ov.n || p.n || p.a, tel: ov.tel !== undefined ? ov.tel : (p.tel || ''),
        own: ov.own !== undefined ? ov.own : (p.own || ''), item: p.item || '', addr: p.addr || '',
        local: !!p._local, use: st.act[k] !== false });
    });
    return out;
  }
  A.partnerRows = partnerRows;
  var PARTNER_USE = [['all', '전체'], ['on', '사용 중'], ['off', '미사용']];
  function partnersBody() {
    var F = S.pf_ = S.pf_ || { q: '' };
    if (F.use !== 'on' && F.use !== 'off') F.use = 'all';
    var all = partnerRows();
    var cnt = { all: all.length, on: 0, off: 0 };
    all.forEach(function (p) { if (p.use) cnt.on++; else cnt.off++; });
    var list = all.filter(function (p) {
      if (F.use === 'on' && !p.use) return false;
      if (F.use === 'off' && p.use) return false;
      if (!F.q) return true;
      return ERP.textHit(p.n + ' ' + p.a + ' ' + p.own + ' ' + p.tel + ' ' + p.item, F.q);
    });
    var flist = list.filter(function (p) {
      return A.fMatch(F.fl, { n: p.n, a: p.a, own: p.own, tel: p.tel, item: p.item });
    });
    var shown = flist.slice(0, 200);
    var newBtn = '<button class="btn sm" data-act="partnerNew">＋ 새 거래처</button>';
    var h = '<div class="toolbar"><div class="search"><input type="text" id="ptQ" value="' + esc(F.q) + '" placeholder="' +
      (A.isMobile() ? '거래처 검색' : '거래처 · 사업자번호 · 대표 · 연락처') + '"></div>' +
      A.fBar('partners') +
      '<div class="spacer"></div><span class="tiny muted">' + nf(flist.length) + ' / ' + nf(all.length) + '곳</span>' +
      newBtn + '</div>';
    /* 사용/미사용 필터 칩 — 품목의 [미사용 포함] 자리를 거래처는 세 칸과 건수로 나눈다 */
    h += '<div class="chips puchips">' + PARTNER_USE.map(function (c) {
      return '<button type="button" class="chip soft' + (F.use === c[0] ? ' on' : '') + '" data-act="partnerUse" data-v="' + c[0] + '">' +
        c[1] + '<b>' + nf(cnt[c[0]]) + '</b></button>';
    }).join('') + '</div>';
    h += '<div class="card"><div class="card-b flush"><div id="ptList" style="max-height:none">';
    shown.forEach(function (p) {
      h += '<div class="pick-row pt-row' + (p.use ? '' : ' is-off') + '" data-act="partnerOpen" data-v="' + esc(p.key) + '">' +
        '<span class="pr-n"><span class="pn-t">' + esc(p.n || p.a) + '</span>' +
        (p.use ? ' <span class="badge">사용 중</span>' : ' <span class="badge red">미사용</span>') +
        (p.local ? ' <span class="badge blue">직접 등록</span>' : '') + '</span>' +
        '<span class="pr-s">' + esc(p.a && p.a !== p.n ? p.a : '') + (p.tel ? ' · ' + esc(p.tel) : '') + (p.item ? ' · ' + esc(String(p.item).slice(0, 24)) : '') + '</span>' +
        '<button type="button" class="tact pt-tg' + (p.use ? ' danger' : '') + '" data-act="partnerToggle" data-v="' + esc(p.key) + '">' +
        (p.use ? '미사용' : '사용') + '</button></div>';
    });
    if (!flist.length) h += '<div class="empty">' + (F.q || A.fActive('partners') || F.use !== 'all' ? '조건에 맞는 거래처가 없습니다.' : '거래처 자료를 불러오지 못했습니다.') + '</div>';
    h += '</div></div></div><p class="hint" style="margin-top:8px">' + nf(flist.length) + '곳 중 앞 200곳만 보여 줍니다. 검색으로 찾거나 [＋ 새 거래처]로 등록하세요. ' +
      '「미사용」으로 바꾼 거래처는 입고·출고 거래처 검색과 검색 조건 추천에서 빠지고, 지난 입출고 이력·재고는 그대로 남습니다. ' +
      '새로 등록·수정한 거래처와 사용/미사용 상태는 이 계정·이 기기에만 저장됩니다.</p>';
    return h;
  }
  A.act('partnerUse', function (v) { S.pf_ = S.pf_ || {}; S.pf_.use = (v === 'on' || v === 'off') ? v : 'all'; A.render(); });
  A.act('partnerToggle', function (v) {
    var p = partnerRows().filter(function (x) { return x.key === v; })[0];
    if (p) togglePartner(p.key, p.use, p.n || p.a);
  });
  function togglePartner(key, curUse, name) {
    /* curUse = 지금 상태. 사용 중이면 미사용으로, 미사용이면 사용으로 바꾼다 */
    A.confirmBox((curUse
      ? '이 거래처를 미사용으로 바꿀까요?<br><span class="tiny muted">지난 이력은 그대로 남고, 입고·출고 거래처 검색에서만 빠집니다.</span>'
      : '이 거래처를 다시 사용으로 바꿀까요?<br><span class="tiny muted">입고·출고 거래처 검색에 다시 나옵니다.</span>'), '적용', function () {
      setPartnerOff(key, curUse);
      A.toast((name ? name + ' — ' : '') + (curUse ? '미사용으로 바꿨습니다.' : '사용으로 바꿨습니다.'), 'ok');
      A.render();
    });
  }
  A.act('partnerOpen', function (v) {
    var p = partnerRows().filter(function (x) { return x.key === v; })[0];
    if (!p) return;
    var recent = [];
    S.ST.logs.forEach(function (e) {
      var nm = e.t === 'in' ? e.v : e.p;
      if (nm && nm === p.n) recent.push({ d: e.d, t: e.t === 'in' ? '입고' : (e.t === 'thaw' ? '해동' : '출고'), n: e.n, q: kgv(e.k) });
    });
    S.FP.fpLogs.forEach(function (g) {
      if (g.undone || !g.p) return;
      var nm = String(g.p).replace(/^현장:/, '');
      if (nm === p.n) recent.push({ d: g.d, t: g.t === 'IN' ? '입고' : '출고', n: g.n, q: qty(g.q, g.unit) });
    });
    recent.sort(function (a, b) { return a.d < b.d ? 1 : -1; });
    var body = '<div class="kv"><span>상태</span><b>' + (p.use ? '<span class="badge">사용 중</span>' : '<span class="badge red">미사용</span>') + '</b></div>' +
      '<div class="kv"><span>사업자번호</span><b class="mono" style="font-size:11.5px">' + esc(p.a || '-') + '</b></div>' +
      '<div class="kv"><span>대표</span><b>' + esc(p.own || '-') + '</b></div>' +
      '<div class="kv"><span>연락처</span><b>' + esc(p.tel || '-') + '</b></div>' +
      (p.addr ? '<div class="kv"><span>주소</span><b style="font-weight:500;text-align:right">' + esc(p.addr) + '</b></div>' : '') +
      '<div class="sec-t">최근 입출고</div>' +
      (recent.length ? recent.slice(0, 10).map(function (r) {
        return '<div class="lf"><span class="lf-d">' + A.dShort2(r.d) + '</span>' +
          '<span class="badge ' + (r.t === '입고' ? 'blue' : (r.t === '해동' ? 'orange' : 'green')) + '">' + r.t + '</span>' +
          '<span class="lf-t">' + esc(r.n) + '</span><span class="lf-a muted">' + esc(r.q) + '</span></div>';
      }).join('') : '<p class="hint">이 거래처로 남긴 입출고가 없습니다.</p>');
    A.openSheet({
      title: p.n || p.a, sub: p.item ? String(p.item).slice(0, 30) : '거래처', body: body,
      footer: '<button class="btn ' + (p.use ? 'danger' : '') + '" data-x="use">' + (p.use ? '미사용으로' : '사용으로') + '</button>' +
        '<button class="btn" data-x="edit">정보 수정</button><div class="spacer"></div><button class="btn ghost" data-x="c">닫기</button>',
      mount: function (box, sh) {
        box.querySelector('[data-x="c"]').onclick = sh.close;
        box.querySelector('[data-x="use"]').onclick = function () { sh.close(); togglePartner(p.key, p.use, p.n || p.a); };
        box.querySelector('[data-x="edit"]').onclick = function () { sh.close(); partnerEdit(p); };
      }
    });
  });
  A.act('partnerNew', function () { partnerEdit(null); });
  function partnerEdit(p) {
    var body = '<div class="fgrid">' +
      field('거래처명', '<input class="inp" id="pnName" value="' + esc(p ? p.n : '') + '"' + (p ? ' readonly' : '') + '>') +
      field('연락처', '<input class="inp" id="pnTel" value="' + esc(p ? p.tel : '') + '">') +
      field('대표', '<input class="inp" id="pnOwn" value="' + esc(p ? p.own : '') + '">') +
      field('메모 · 취급품목', '<input class="inp" id="pnMemo" value="' + esc(p ? p.item : '') + '">') +
      '</div><p class="hint" style="margin:8px 0 0">' + (p ? '이름은 바꾸지 않습니다(이력과 연결). 연락처·대표·메모만 이 기기에 저장합니다.' : '새 거래처는 이 계정·이 기기에만 저장됩니다. 사업자 파일은 건드리지 않습니다.') + '</p>';
    A.openSheet({
      title: p ? '거래처 수정' : '새 거래처', body: body,
      footer: '<div class="spacer"></div><button class="btn ghost" data-x="c">취소</button><button class="btn primary" data-x="s">저장</button>',
      mount: function (box, sh) {
        box.querySelector('[data-x="c"]').onclick = sh.close;
        box.querySelector('[data-x="s"]').onclick = function () {
          var nm = box.querySelector('#pnName').value.trim();
          if (!nm) { A.toast('거래처명을 입력하세요.', 'err'); return; }
          var st = pStore();
          if (p) {
            st.edit[p.key] = { n: nm, tel: box.querySelector('#pnTel').value.trim(), own: box.querySelector('#pnOwn').value.trim() };
          } else {
            st.add.push({ n: nm, tel: box.querySelector('#pnTel').value.trim(), own: box.querySelector('#pnOwn').value.trim(), memo: box.querySelector('#pnMemo').value.trim() });
          }
          pSaveStore(st); sh.close(); A.toast('저장했습니다.', 'ok'); A.render();
        };
      }
    });
  }

  function auditBody() {
    var rows = (S.audit && S.audit.rows) || [];
    var h = '<div class="toolbar"><div class="search"><input type="text" id="auQ" placeholder="품목 · 사유 · 사람"></div><div class="spacer"></div>' +
      '<span class="tiny muted">' + rows.length + '건</span></div>';
    if (!S.audit || S.audit.ok === false) h += '<div class="warnline">변경이력 표(audit_logs)를 읽지 못했습니다. 앱은 그대로 동작합니다.</div>';
    h += '<div class="card"><div class="card-b" id="auList" style="padding-top:4px">';
    if (!rows.length) h += '<div class="empty"><b>기록이 없습니다</b>재고 수정·삭제를 하면 여기에 쌓입니다.</div>';
    rows.slice(0, 300).forEach(function (r) {
      h += '<div class="lf"><span class="lf-d">' + A.dShort(String(r.created_at || '').slice(0, 10)) + '</span>' +
        badge(r.action_type || '-', r.action_type === '삭제' ? 'red' : (r.action_type === '재고조정' ? 'orange' : 'blue')) +
        '<span class="lf-t">' + esc(r.product_name || r.target_id || '') +
        (r.summary ? ' <span class="muted" style="font-size:11px">' + esc(String(r.summary).slice(0, 60)) + '</span>' : '') + '</span>' +
        '<span class="lf-a muted">' + esc(r.actor_name || '') + '</span></div>';
    });
    h += '</div></div>';
    return h;
  }

  /* ============================== 설정 ============================== */
  A.VIEWS.settings = function () {
    var lots = S.ST.lots.length, logs = S.ST.logs.length, fp = S.FP.fps.length, fl = S.FP.fpLots.length;
    var h = '<div class="grid grid2">';
    h += '<div class="card"><div class="card-h"><h2>내 계정</h2></div><div class="card-b">' +
      '<div class="kv"><span>이름</span><b>' + esc(S.user.name) + '</b></div>' +
      '<div class="kv"><span>이메일</span><b>' + esc(S.user.email || '-') + '</b></div>' +
      '<div class="kv"><span>마지막 불러옴</span><b>' + (S.loadedAt ? new Date(S.loadedAt).toLocaleTimeString('ko-KR') : '-') + '</b></div>' +
      '<div class="row" style="margin-top:12px"><button class="btn" data-act="reload">↻ 서버에서 다시 불러오기</button>' +
      '<button class="btn danger" data-act="logout">로그아웃</button></div></div></div>';
    h += '<div class="card"><div class="card-h"><h2>화면 편집</h2><span class="h-sub">이 계정 · 이 기기에만</span></div><div class="card-b">' +
      '<div class="kv"><span>메뉴</span><b>순서 · 이름 · 시작 화면</b></div>' +
      '<div class="kv"><span>대시보드</span><b>블록 순서 · 숨김</b></div>' +
      '<div class="kv"><span>표 열</span><b>재고 · 입출고 열 숨김</b></div>' +
      '<div class="row" style="margin-top:12px;flex-wrap:wrap;gap:8px">' +
      '<button class="btn" data-act="menuEdit">메뉴 편집</button>' +
      '<button class="btn" data-act="dashEdit">대시보드 편집</button>' +
      '<button class="btn" data-act="colEdit">열 설정</button></div></div></div>';
    h += '</div>';
    h += '<div class="card" style="margin-top:14px"><div class="card-h"><h2>자료 현황</h2></div><div class="card-b">' +
      '<div class="kv"><span>원료육 로트 (전체)</span><b>' + nf(lots) + '</b></div>' +
      '<div class="kv"><span>원료육 입출고 이력</span><b>' + nf(logs) + '</b></div>' +
      '<div class="kv"><span>품목 / 완제품 로트</span><b>' + nf(fp) + ' / ' + nf(fl) + '</b></div>' +
      '<div class="kv"><span>변경이력</span><b>' + ((S.audit && S.audit.rows || []).length) + '건</b></div>' +
      '<div class="row" style="margin-top:12px"><button class="btn ghost" data-act="goAudit">변경이력 보기</button>' +
      '<button class="btn ghost" data-act="goExcel">엑셀 (일괄 입고 · 내보내기)</button></div></div></div>';
    h += '<div class="card" style="margin-top:14px"><div class="card-h"><h2>이 ERP가 일하는 방식</h2><span class="h-sub">v4.0.7 · 2026-12-06</span></div><div class="card-b">' +
      '<div class="kv"><span>품목 틀</span><b>원료육 · 완제품 · 부재료 · 부자재</b></div>' +
      '<div class="kv"><span>입력</span><b>입고 · 해동·이동 · 출고 3가지</b></div>' +
      '<div class="kv"><span>저장</span><b>재고와 입출고 이력에 바로 반영</b></div>' +
      '<div class="kv"><span>안전재고</span><b>품목 화면에서 품목별로 설정</b></div>' +
      '<p class="hint" style="margin:10px 0 0">기존 Supabase 표(lots · tx_logs · fp_products · fp_lots · fp_logs · audit_logs)를 그대로 씁니다. ' +
      '화면에서 뺀 회계·품질 기록도 DB에는 그대로 남아 있습니다.</p></div></div>';
    h += '<p class="hint" style="margin-top:12px">문제가 생기면 <b>서버에서 다시 불러오기</b>를 먼저 눌러 주세요. 그래도 안 되면 주소 뒤의 ?v= 숫자를 바꿔 열면 캐시를 건너뜁니다.</p>';
    return h;
  };
  A.act('goAudit', function () { A.go('manage', 'audit'); });
  A.act('goExcel', function () { A.go('excel', 'import'); });

  A.act('reload', function () { A.load({ force: true }).then(function () { A.toast('다시 불러왔습니다.', 'ok'); }); });
  A.act('logout', function () { A.logout(); });
})();
