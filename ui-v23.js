/* ============================================================================
   미르스타푸드 ERP v2.3 · 실무 안전장치
   ----------------------------------------------------------------------------
   (1) 판매단가 0원 매출 차단        — ui-io.js 출고 시트 (무상/샘플 + 사유만 통과)
   (2) 정산·연결된 전표 수정·삭제 차단 — 이 파일(App.guard) + 전표 화면(ui-more.js)

   v2.5 — 생산완료 입력이 없어져 (3) 생산완료 투입 가드는 함께 걷어냈다.
   (1)(2)는 그대로 살아 있다.

   정산 반영액은 acc_payments 의 [[AL:...]] 배분(없으면 오래된 전표부터 자동 배분)을
   화면이 이미 계산하는 allocMap 그대로 읽는다 — 새 DB 표도, SQL 실행도 없다.
   ========================================================================== */
(function () {
  'use strict';
  var A = App, S = A.S;
  var esc = A.esc, won = A.won;

  function vlParse(note) { return (A.v22 && A.v22.parseVL) ? A.v22.parseVL(note) : null; }

  /* 이 전표에 실제로 배분된 정산 금액(원) */
  function paidOf(v) {
    try {
      var m = A.allocMap(v.t === 'sale' ? 'sale' : 'purchase');
      var rec = m.inv[v.id];
      return rec ? Math.round(Number(rec.alloc) || 0) : 0;
    } catch (e) { return 0; }
  }
  function linksOf(v) {
    try { return (A.v22 && A.v22.linksOf) ? A.v22.linksOf(v.id) : []; } catch (e) { return []; }
  }

  /* 전표 잠금 — 정산이 1원이라도 반영됐거나, 입고가 [[VL:]]로 연결돼 있으면 잠근다 */
  function voucherLock(v) {
    if (!v) return { locked: false, code: '', why: '' };
    var paid = paidOf(v);
    if (paid > 0) {
      return {
        locked: true, code: 'paid', paid: paid,
        why: '이 전표에 정산 ' + won(paid) + '이 이미 반영되어 있습니다. ' +
          (v.t === 'sale' ? '[미수금 → 거래처 → 지난 수금 취소]' : '[미지급금 → 거래처 → 지난 지급 취소]') +
          '로 정산을 먼저 취소해야 수정·삭제할 수 있습니다.'
      };
    }
    var ls = linksOf(v);
    if (ls.length) {
      return {
        locked: true, code: 'linked', links: ls.length,
        why: '입고 ' + ls.length + '건이 이 전표에 연결되어 있습니다. 이 전표 상세에서 [연결 해제]를 먼저 하세요.'
      };
    }
    return { locked: false, code: '', why: '' };
  }

  /* 입출고 원본 잠금 — 연결된 전표가 있거나 그 전표에 정산이 반영됐으면 잠근다 */
  function entryLock(entry) {
    if (!entry) return { locked: false, code: '', why: '' };
    var vl = vlParse(entry.note);
    if (vl) {
      return {
        locked: true, code: 'linked', vid: vl.vid,
        why: '이 입출고는 매입 전표 #' + vl.vid + '에 연결되어 있습니다. 전표에서 [연결 해제]를 먼저 하세요.'
      };
    }
    var vid = Number(entry.vid || entry.srcId || 0);
    if (vid) {
      var v = (S.ACC.vouchers || []).filter(function (x) { return x.id === vid; })[0];
      if (v) {
        var lk = voucherLock(v);
        if (lk.locked && lk.code === 'paid') {
          return { locked: true, code: 'paid', why: '이 입출고로 만들어진 전표 #' + vid + '에 정산이 반영되어 있습니다. ' + lk.why };
        }
      }
    }
    return { locked: false, code: '', why: '' };
  }

  function lockBadge(lk) {
    if (!lk || !lk.locked) return '';
    return '<span class="badge ' + (lk.code === 'paid' ? 'blue' : 'orange') + '" title="' + esc(lk.why) + '">' +
      (lk.code === 'paid' ? '정산됨' : '연결됨') + '</span>';
  }

  A.guard = { paidOf: paidOf, linksOf: linksOf, voucherLock: voucherLock, entryLock: entryLock, lockBadge: lockBadge };
})();
