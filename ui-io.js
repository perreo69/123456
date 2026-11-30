/* ============================================================================
   미르스타푸드 ERP v2 · 재고 화면 + 네 가지 입력
   ----------------------------------------------------------------------------
   실무자가 직접 하는 일은 네 가지뿐이다.
     ① 입고          ② 해동 · 이동(재냉동)     ③ 출고(판매 / 현장투입)     ④ 생산완료
   나머지(매입·매출·미수금·미지급금·제조원가·재고)는 저장되는 순간 자동으로 계산된다.
   ========================================================================== */
(function () {
  'use strict';
  var A = App, S = A.S;
  var $ = A.$, esc = A.esc, nf = A.nf, won = A.won, kgv = A.kg, qty = A.qty;

  /* ------------------------------ 작은 조각 ------------------------------ */
  function field(label, inner, cls) {
    return '<label class="field ' + (cls || '') + '"><span>' + label + '</span>' + inner + '</label>';
  }
  function badge(txt, kind) { return '<span class="badge ' + (kind || '') + '">' + esc(txt) + '</span>'; }
  function dday(e) {
    var d = A.daysBetween(e, A.today());
    if (d === null) return '';
    if (d < 0) return badge('만료 ' + Math.abs(d) + '일', 'red');
    if (d <= 7) return badge('D-' + d, 'red');
    if (d <= 30) return badge('D-' + d, 'orange');
    return '<span class="muted">' + (d > 999 ? '' : 'D-' + d) + '</span>';
  }
  function fpOf(code) {
    for (var i = 0; i < S.FP.fps.length; i++) if (S.FP.fps[i].code === code) return S.FP.fps[i];
    return null;
  }
  function rawNames() {
    var seen = {}, out = [];
    S.ST.lots.forEach(function (l) { if (l.n && !seen[l.n]) { seen[l.n] = 1; out.push(l.n); } });
    return out.sort(function (a, b) { return a.localeCompare(b, 'ko'); });
  }
  function partnerSuggest(q) {
    var list = ERP.partnerList() || [], out = [], i, p;
    for (i = 0; i < list.length && out.length < 24; i++) {
      p = list[i];
      if (p.off) continue;
      if (q && !ERP.smartHit(p.hay, q)) continue;
      out.push(p);
    }
    return out;
  }
  function partnerCombo(input, onPick) {
    A.bindCombo(input, function (q) {
      return partnerSuggest(q).map(function (p) {
        return { title: p.n || p.a, sub: p.a && p.a !== p.n ? p.a : (p.biz || ''), value: p.n || p.a };
      });
    }, onPick);
  }
  function rawCombo(input, onPick) {
    A.bindCombo(input, function (q) {
      var names = rawNames(), out = [], i;
      for (i = 0; i < names.length && out.length < 12; i++) {
        if (q && names[i].toLowerCase().indexOf(q) < 0) continue;
        out.push({ title: names[i], value: names[i] });
      }
      return out;
    }, onPick);
  }
  function productCombo(input, onPick) {
    A.bindCombo(input, function (q) {
      var out = [], i, p;
      for (i = 0; i < S.FP.fps.length && out.length < 14; i++) {
        p = S.FP.fps[i];
        if (p.active === false) continue;
        if (q && (p.n + ' ' + p.code).toLowerCase().indexOf(q) < 0) continue;
        out.push({ title: p.n, sub: p.code + (p.spec ? ' · ' + p.spec : ''), value: p.n, code: p.code });
      }
      return out;
    }, onPick);
  }
  var seq = 0;

  /* ============================== 재고 화면 ============================== */
  function stockFilters() { return S.stk = S.stk || { q: '', wh: 'all', zero: false, grp: 'all', exp: '' }; }

  A.VIEWS.stock = function (q) {
    var F = stockFilters();
    if (q === 'exp') { F.exp = '30'; }
    var tab = (q === 'fp' ? 'fp' : (q === 'all' ? 'all' : (q === 'exp' ? 'all' : 'raw')));
    var h = '';
    /* 원료육 · 완제품 · 전체 · 소비기한 탭은 화면 위 탭(v2.3)이 맡는다 */
    h += '<div class="toolbar">' +
      '<div class="search"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/></svg>' +
      '<input type="text" id="stkQ" value="' + esc(F.q) + '" placeholder="품명 · 업체 · 브랜드"></div>' +
      (tab !== 'fp' ? '<div class="chips">' +
        ['all', 'F', 'C'].map(function (w) {
          return '<button class="chip soft' + (F.wh === w ? ' on' : '') + '" data-act="stkWh" data-v="' + w + '">' + (w === 'all' ? '전체' : (w === 'F' ? '냉동' : '냉장')) + '</button>';
        }).join('') + '</div>' : '') +
      (tab === 'all' ? '<div class="chips">' +
        [['all', '전체'], ['meat', '원료육'], ['fg', '완제품'], ['mat', '부재료'], ['etc', '기타']].map(function (g) {
          return '<button class="chip soft' + (F.grp === g[0] ? ' on' : '') + '" data-act="stkGrp" data-v="' + g[0] + '">' + g[1] + '</button>';
        }).join('') + '</div>' : '') +
      '<div class="spacer"></div>' +
      (A.isMobile() ? '' : A.colBtn(tab === 'fp' ? 'stkFp' : (tab === 'all' ? 'stkAll' : 'stkRaw'))) +
      '<button class="btn sm ghost" data-act="csv" data-v="' + (tab === 'fp' ? 'stockFp' : (tab === 'all' ? 'stockAll' : 'stockRaw')) + '">CSV</button>' +
      '<button class="chip soft' + (F.zero ? ' on' : '') + '" data-act="stkZero" data-v="1">재고 0 포함</button>' +
      '</div>';

    if (tab === 'fp') h += fpStockBody(F);
    else if (tab === 'all') h += allStockBody(F);
    else h += rawStockBody(F);
    return h;
  };
  A.VIEWS['stock:bind'] = function (host) {
    var q = host.querySelector('#stkQ');
    if (q) {
      q.addEventListener('input', function () {
        stockFilters().q = q.value; clearTimeout(q._t);
        q._t = setTimeout(function () { A.render(); var n = $('stkQ'); if (n) { n.focus(); n.setSelectionRange(n.value.length, n.value.length); } }, 260);
      });
    }
  };

  function matchQ(txt, q) {
    if (!q) return true;
    if (ERP.textHit(txt, q)) return true;
    return String(txt || '').toLowerCase().indexOf(String(q).toLowerCase()) >= 0;
  }
  function qcBadge(lotId, fp) {
    try { return (window.App && App.QC && App.QC.ready && App.QC.lotBadge) ? App.QC.lotBadge(lotId, fp) : ''; }
    catch (e) { return ''; }
  }
  function rawStockBody(F) {
    var items = {}, order = [], totalF = 0, totalC = 0, totalV = 0, lots = 0;
    S.ST.lots.forEach(function (l) {
      var q = l.fq + l.cq;
      if (q <= 0.004 && !F.zero) return;
      if (F.wh === 'F' && l.fq <= 0.004 && !F.zero) return;
      if (F.wh === 'C' && l.cq <= 0.004 && !F.zero) return;
      if (F.exp && (!l.e || A.daysBetween(l.e, A.today()) > Number(F.exp))) return;
      if (!matchQ(l.n + ' ' + l.v + ' ' + l.b + ' ' + l.o + ' ' + l.mt, F.q)) return;
      totalF += l.fq; totalC += l.cq; totalV += q * l.price; lots++;
      if (!items[l.n]) { items[l.n] = { n: l.n, lots: [], q: 0, v: 0 }; order.push(l.n); }
      items[l.n].lots.push(l); items[l.n].q += q; items[l.n].v += q * l.price;
    });
    order.sort(function (a, b) { return items[b].q - items[a].q; });
    /* 폰 — 표 머리글 대신 정렬 칩 */
    function msList() {
      var ms = S.msort || 'q', arr = order.slice();
      function ex(n) { var e = '9999-99-99'; items[n].lots.forEach(function (l) { if (l.e && l.e < e) e = l.e; }); return e; }
      function inn(n) { var b = ''; items[n].lots.forEach(function (l) { if (l.i && l.i > b) b = l.i; }); return b; }
      if (ms === 'n') arr.sort(function (a, b) { return a.localeCompare(b, 'ko'); });
      else if (ms === 'e') arr.sort(function (a, b) { var x = ex(a), y = ex(b); return x < y ? -1 : (x > y ? 1 : items[b].q - items[a].q); });
      else if (ms === 'i') arr.sort(function (a, b) { var x = inn(a), y = inn(b); return x > y ? -1 : (x < y ? 1 : items[b].q - items[a].q); });
      else arr.sort(function (a, b) { return items[b].q - items[a].q; });
      return arr;
    }
    if (A.isMobile()) {
      var h = '<div class="kpis k3" style="margin-bottom:12px">' +
        A_kpi('냉동', kgv(totalF), lots + '로트') + A_kpi('냉장', kgv(totalC), '') + A_kpi('재고금액', won(totalV), '단가 있는 로트 기준') + '</div>';
      h += '<div class="chips" style="margin:0 0 10px">' +
        [['q', '재고 많은 순'], ['e', '소비기한 임박'], ['i', '최근 입고'], ['n', '품명']].map(function (x) {
          return '<button class="chip soft' + ((S.msort || 'q') === x[0] ? ' on' : '') + '" data-act="stkMsort" data-v="' + x[0] + '">' + x[1] + '</button>';
        }).join('') + '</div>';
      if (!order.length) return h + '<div class="empty"><b>조건에 맞는 재고가 없습니다</b>검색어나 필터를 바꿔 보세요.</div>';
      msList().forEach(function (n) {
        h += '<div class="mband"><b>' + esc(n) + '</b><span>' + items[n].lots.length + '로트</span><span class="sp">' + kgv(items[n].q) + '</span></div>';
        h += '<div class="mlist" style="margin:6px 0 12px">';
        items[n].lots.slice().sort(function (a, b) {
          if ((S.msort || 'q') === 'e') { var ae = a.e || '9999', be = b.e || '9999'; if (ae !== be) return ae < be ? -1 : 1; }
          if ((S.msort || 'q') === 'i') { var ai = a.i || '', bi = b.i || ''; if (ai !== bi) return ai > bi ? -1 : 1; }
          return (b.fq + b.cq) - (a.fq + a.cq);
        }).forEach(function (l) {
          h += '<div class="mcard" data-act="lotSheet" data-v="' + l.dbid + '">' +
            '<div class="mc-h"><span class="mc-n">' + esc(l.v || l.b || '업체 미입력') + '</span>' +
            '<span class="mc-r">' + (l.fq > 0.004 ? kgv(l.fq) : '') + (l.cq > 0.004 ? (l.fq > 0.004 ? ' / ' : '') + kgv(l.cq) : '') + '</span></div>' +
            '<div class="mc-m"><span>' + (l.fq > 0.004 ? '냉동' : '냉장') + '</span><span>입고 ' + A.dShort2(l.i) + '</span>' +
            '<span>기한 ' + A.dShort2(l.e) + ' ' + dday(l.e) + '</span>' + qcBadge(l.dbid, false) + '</div>' +
            '<div class="mc-a"><button class="btn sm" data-act="outSheet" data-v="' + l.dbid + '">출고</button>' +
            '<button class="btn sm" data-act="thawSheet" data-v="' + l.dbid + '">해동</button>' +
            '<button class="btn sm ghost" data-act="lotSheet" data-v="' + l.dbid + '">수정·이력</button></div></div>';
        });
        h += '</div>';
      });
      return h;
    }
    var cols = [
      { k: 'mt', t: '육류', w: 62 },
      { k: 'o', t: '원산지', w: 78 },
      { k: 'v', t: '업체', w: 150, html: function (r) { return esc(r.v) + (r.dbid ? ' ' + qcBadge(r.dbid, false) : ''); } },
      { k: 'b', t: '브랜드', w: 130 },
      { k: 'i', t: '입고일', w: 92, html: function (r) { return A.dShort2(r.i); } },
      { k: 'e', t: '소비기한', w: 128, html: function (r) { return A.dShort2(r.e) + ' ' + dday(r.e); } },
      { k: '_q', t: '재고', w: 140, r: true, sortVal: function (r) { return r.fq + r.cq; }, html: function (r) {
        return (r.fq > 0.004 ? '<span>' + kgv(r.fq) + '</span>' : '') +
          (r.cq > 0.004 ? '<span class="muted" style="font-size:11.5px"> 냉장 ' + kgv(r.cq) + '</span>' : '');
      } },
      { k: '_act', t: '작업', w: 66, c: true, sort: false, html: function (r) {
        return '<button class="btn sm" data-act="outSheet" data-v="' + r.dbid + '">작업</button>';
      } }
    ];
    var rows = [];
    var so = S.sort['stkRaw'] || { k: '', dir: 1 };
    function lotVal(l, k) {
      if (k === '_q') return l.fq + l.cq;
      if (k === 'i' || k === 'e') return l[k] || '9999';
      return String(l[k] == null ? '' : l[k]);
    }
    order.sort(function (a, b) {
      if (so.k) {
        var ag = items[a], bg = items[b];
        var av2 = so.k === '_q' ? ag.q : String(ag.lots[0] && ag.lots[0][so.k] || '');
        var bv2 = so.k === '_q' ? bg.q : String(bg.lots[0] && bg.lots[0][so.k] || '');
        if (av2 !== bv2) return (av2 < bv2 ? -1 : 1) * so.dir;
      }
      return items[b].q - items[a].q;
    });
    order.forEach(function (n) {
      var g = items[n];
      rows.push({ _band: '<div class="band-in"><span class="b-nm">' + esc(n) + '</span> <span class="muted tiny">' + g.lots.length + '로트</span>' +
        '<span class="b-tot">' + kgv(g.q) + (g.v > 0 ? ' · ' + won(g.v) : '') + '</span></div>' });
      g.lots.sort(function (a, b) {
        if (so.k) { var av = lotVal(a, so.k), bv = lotVal(b, so.k); if (av !== bv) return (av < bv ? -1 : 1) * so.dir; }
        var ae = a.e || '9999', be = b.e || '9999'; return ae < be ? -1 : 1;
      });
      g.lots.forEach(function (l) {
        rows.push({ mt: l.mt, o: l.o, v: l.v, b: l.b, i: l.i, e: l.e, fq: l.fq, cq: l.cq, dbid: l.dbid, _cls: 'data', _id: l.dbid });
      });
    });
    var sorted = rows;   /* 띠 구조를 지키려고 정렬은 생략(품목별 합계 큰 순) */
    A.csvJobsCurrent.stockRaw = function () {
      var out = [['품명', '육류', '원산지', '업체', '브랜드', '입고일', '소비기한', '냉동(kg)', '냉장(kg)', '단가(원/kg)', '재고금액', '검수']];
      order.forEach(function (n) {
        items[n].lots.forEach(function (l) {
          out.push([l.n, l.mt, l.o, l.v, l.b, l.i, l.e, l.fq, l.cq, l.price, Math.round((l.fq + l.cq) * (l.price || 0)),
            (qcBadge(l.dbid, false) ? '미검수' : '')]);
        });
      });
      return { rows: out, name: '원료육_재고_' + A.today().replace(/-/g, '') };
    };
    return '<div class="kpis k4" style="margin-bottom:12px">' +
      A_kpi('냉동고 총재고', kgv(totalF), '') + A_kpi('냉장고 총재고', kgv(totalC), '') +
      A_kpi('재고금액', won(totalV), '단가 있는 로트 기준') + A_kpi('보관 중 로트', nf(lots) + '개', '표시 ' + order.length + '품목') + '</div>' +
      '<div class="card"><div class="card-b flush">' +
      A.tableHTML(cols, sorted, { key: 'stkRaw', emptyTitle: '조건에 맞는 재고가 없습니다', empty: '검색어나 필터를 바꿔 보세요.',
        onRow: function (r) { if (r.dbid) A.ACTS.traceOpen('raw:' + r.dbid); } }) +
      '</div></div>' +
      '<p class="hint" style="margin-top:8px">품목 이름을 눌러 로트를 펼치고, 로트 줄의 [작업]에서 출고 · 해동 · 수정 · 추적을 합니다.</p>';
  }
  A.act('stkMsort', function (v) { S.msort = v; A.render(); });
  function A_kpi(l, v, s) {
    return '<div class="kpi"><div class="k-lbl"><i class="dot"></i>' + esc(l) + '</div>' +
      '<div class="k-val">' + v + '</div><div class="k-sub">' + esc(s || '') + '</div></div>';
  }

  function fpStockBody(F) {
    var groups = {}, order = [], totalQ = 0, totalV = 0, lots = 0;
    S.FP.fpLots.forEach(function (l) {
      if (l.qty <= 0.0005 && !F.zero) return;
      if (F.exp && (!l.e || A.daysBetween(l.e, A.today()) > Number(F.exp))) return;
      var p = fpOf(l.code);
      if (!matchQ(l.n + ' ' + (p ? p.spec : '') + ' ' + (l.sup || '') + ' ' + l.code, F.q)) return;
      totalQ += l.qty; totalV += l.qty * (l.inp || 0); lots++;
      if (!groups[l.code]) { groups[l.code] = { code: l.code, n: l.n, unit: l.unit, lots: [], q: 0, v: 0, p: p }; order.push(l.code); }
      var g = groups[l.code];
      g.lots.push(l); g.q += l.qty; g.v += l.qty * (l.inp || 0);
    });
    order.sort(function (a, b) { return groups[b].q - groups[a].q; });
    if (A.isMobile()) {
      var h = '<div class="kpis k2" style="margin-bottom:12px">' +
        A_kpi('완제품 재고', nf(totalQ, 0) + '개', lots + '로트') + A_kpi('재고금액', won(totalV), '제조원가 기준') + '</div>';
      if (!order.length) return h + '<div class="empty"><b>완제품 재고가 없습니다</b>생산완료를 등록하면 여기에 쌓입니다.</div>';
      h += '<div class="mlist">';
      order.forEach(function (code) {
        var g = groups[code];
        g.lots.forEach(function (l) {
          h += '<div class="mcard" data-act="fpSheet" data-v="' + l.id + '">' +
            '<div class="mc-h"><span class="mc-n">' + esc(l.n) + '</span><span class="mc-r">' + qty(l.qty, l.unit) + '</span></div>' +
            '<div class="mc-m"><span>' + esc(l.lot || '') + '</span><span>제조 ' + A.dShort2(l.inD) + '</span><span>기한 ' + A.dShort2(l.e) + ' ' + dday(l.e) + '</span></div>' +
            '<div class="mc-a">' + (l.inp > 0 ? '<span class="badge">원가 ' + nf(l.inp) + '원</span>' : '') +
            '<button class="btn sm" data-act="outSheet" data-v="fp:' + l.id + '">출고</button>' +
            '<button class="btn sm ghost" data-act="fpSheet" data-v="' + l.id + '">보기</button></div></div>';
        });
      });
      return h + '</div>';
    }
    var cols = [
      { k: 'n', t: '품명', w: 250, html: function (r) { return '<span class="nm">' + esc(r.n) + '</span>' + (r.first ? ' <span class="muted tiny">총 ' + qty(r.gq, r.unit) + '</span>' : ''); } },
      { k: 'lot', t: '로트', w: 140, html: function (r) { return '<span class="mono" style="font-size:11.5px;color:#6C6C70">' + esc(r.lot || '-') + '</span>'; } },
      { k: 'inD', t: '제조일', w: 96, html: function (r) { return A.dShort2(r.inD); } },
      { k: 'e', t: '소비기한', w: 128, html: function (r) { return A.dShort2(r.e) + ' ' + dday(r.e); } },
      { k: 'qty', t: '재고', w: 100, r: true, html: function (r) { return qty(r.qty, r.unit); } },
      { k: 'inp', t: '제조원가', w: 102, r: true, html: function (r) { return r.inp > 0 ? nf(r.inp) : '-'; } },
      { k: 'outp', t: '판매단가', w: 102, r: true, html: function (r) { return r.outp > 0 ? nf(r.outp) : '-'; } },
      { k: '_act', t: '작업', w: 66, c: true, sort: false, html: function (r) {
        return '<button class="btn sm" data-act="fpSheet" data-v="' + r.lid + '">작업</button>';
      } }
    ];
    var rows = [], mi = 0;
    order.forEach(function (code) {
      var g = groups[code];
      g.lots.sort(function (a, b) { var ae = a.e || '9999', be = b.e || '9999'; return ae < be ? -1 : 1; });
      g.lots.forEach(function (l, idx) {
        rows.push({ n: l.n, lot: l.lot, inD: l.inD, e: l.e, qty: l.qty, unit: l.unit, inp: l.inp, outp: (g.p && g.p.outp) || l.outp,
          lid: l.id, first: idx === 0, gq: g.q, _cls: 'data' + (mi % 2 ? ' alt' : '') });
      });
      mi++;
    });
    A.csvJobsCurrent.stockFp = function () {
      var out = [['품명', '로트', '제조일', '소비기한', '재고', '단위', '제조원가', '판매단가']];
      rows.forEach(function (r) { out.push([r.n, r.lot, r.inD, r.e, r.qty, r.unit, r.inp, r.outp]); });
      return { rows: out, name: '완제품_재고_' + A.today().replace(/-/g, '') };
    };
    return '<div class="kpis k3" style="margin-bottom:12px">' +
      A_kpi('완제품 재고', nf(totalQ, 0), lots + '로트') + A_kpi('재고금액', won(totalV), '제조원가 기준') +
      A_kpi('품목', order.length + '개', '판매 가능한 로트') + '</div>' +
      '<div class="card"><div class="card-b flush">' +
      A.tableHTML(cols, rows, { key: 'stkFp', emptyTitle: '완제품 재고가 없습니다', empty: '생산완료를 등록하면 로트와 제조원가가 함께 생깁니다.',
        onRow: function (r) { if (r.lid) A.ACTS.traceOpen('fp:' + r.lid); } }) +
      '</div></div>';
  }

  function allStockBody(F) {
    var rows = [];
    var g = F.grp;
    if (g === 'all' || g === 'meat') {
      var items = {}, order = [];
      S.ST.lots.forEach(function (l) {
        var q = l.fq + l.cq; if (q <= 0.004 && !F.zero) return;
        if (!matchQ(l.n + ' ' + l.v, F.q)) return;
        if (!items[l.n]) { items[l.n] = { q: 0, v: 0, lots: 0, unit: 'kg' }; order.push(l.n); }
        items[l.n].q += q; items[l.n].v += q * l.price; items[l.n].lots++;
      });
      if (order.length) {
        rows.push({ _band: '<span class="b-nm">원료육</span> <span class="muted tiny">' + order.length + '품목</span>' });
        order.forEach(function (n) {
          var it = items[n];
          rows.push({ grp: '원료육', n: n, lots: it.lots + '로트', q: kgv(it.q), v: it.v > 0 ? won(it.v) : '-', _cls: 'data' });
        });
      }
    }
    if (g === 'all' || g === 'fg' || g === 'mat' || g === 'etc') {
      var grps = { fg: {}, sauce: {}, spice: {}, veg: {}, etc: {} }, gorder = [];
      S.FP.fpLots.forEach(function (l) {
        if (l.qty <= 0.0005 && !F.zero) return;
        if (!matchQ(l.n + ' ' + (l.sup || ''), F.q)) return;
        var gp = (l.cat === '완제품' || l.cat === '치킨' || l.cat === '피자' || l.cat === '소시지') ? 'fg'
          : (l.cat === '소스' ? 'sauce' : (l.cat === '향신료' ? 'spice' : (l.cat === '야채류' || l.cat === '야채' ? 'veg' : 'etc')));
        if (g !== 'all' && ((g === 'fg' && gp !== 'fg') || (g === 'mat' && ['sauce', 'spice', 'veg'].indexOf(gp) < 0) ||
          (g === 'etc' && ['fg', 'sauce', 'spice', 'veg'].indexOf(gp) >= 0))) return;
        var key = l.cat || '기타';
        if (!grps[gp][key]) { grps[gp][key] = { q: 0, v: 0, cnt: 0, unit: l.unit }; gorder.push([gp, key]); }
        grps[gp][key].q += l.qty; grps[gp][key].v += l.qty * (l.inp || 0); grps[gp][key].cnt++;
      });
      var label = { fg: '완제품', sauce: '소스', spice: '향신료', veg: '야채', etc: '부자재·기타' };
      var curGp = '';
      gorder.forEach(function (p) {
        if (p[0] !== curGp) { curGp = p[0]; rows.push({ _band: '<span class="b-nm">' + label[curGp] + '</span>' }); }
        var it = grps[p[0]][p[1]];
        rows.push({ grp: label[p[0]], n: p[1], lots: it.cnt + '로트', q: qty(it.q, it.unit), v: it.v > 0 ? won(it.v) : '-', _cls: 'data' });
      });
    }
    if (!rows.length) return '<div class="empty"><b>조건에 맞는 재고가 없습니다</b>검색어나 필터를 바꿔 보세요.</div>';
    A.csvJobsCurrent.stockAll = function () {
      var out = [['구분', '품목·분류', '로트', '재고', '재고금액']];
      rows.forEach(function (r) { if (!r._band) out.push([r.grp, r.n, r.lots, r.q, r.v]); });
      return { rows: out, name: '전체재고_' + A.today().replace(/-/g, '') };
    };
    var cols = [
      { k: 'grp', t: '구분', w: 96 },
      { k: 'n', t: '품목 · 분류', w: 320, html: function (r) { return '<span class="nm">' + esc(r.n) + '</span>'; } },
      { k: 'lots', t: '로트', w: 90, r: true },
      { k: 'q', t: '재고', w: 140, r: true },
      { k: 'v', t: '재고금액', w: 140, r: true }
    ];
    return '<div class="card"><div class="card-b flush">' +
      A.tableHTML(cols, rows, { key: 'stkAll', emptyTitle: '재고가 없습니다' }) + '</div></div>' +
      '<p class="hint" style="margin-top:8px">전체 재고는 눈으로 보는 요약입니다. 실제 작업(출고·해동)은 원료육·완제품 화면에서 로트를 골라 합니다.</p>';
  }

  /* ------------------------------ 로트 상세 ------------------------------ */
  A.act('stkTab', function (v) { A.go('stock', v === 'raw' ? 'raw' : v); });
  A.act('stkWh', function (v) { stockFilters().wh = v; A.render(); });
  A.act('stkGrp', function (v) { stockFilters().grp = v; A.render(); });
  A.act('stkZero', function () { var F = stockFilters(); F.zero = !F.zero; A.render(); });
  A.act('lotSheet', function (v) { lotSheet(Number(v)); });
  A.act('fpSheet', function (v) { fpSheet(Number(v)); });

  function lotSheet(id) {
    var l = A.lotById(id); if (!l) return;
    var hist = S.ST.logs.filter(function (e) { return e.lid === String(l.dbid); })
      .sort(function (a, b) { return (b.d + b.at) > (a.d + a.at) ? 1 : -1; });
    var hh = '';
    hist.slice(0, 10).forEach(function (e) {
      hh += '<div class="kv"><span>' + A.dShort(e.d) + ' · ' + badge(e.t === 'in' ? '입고' : (e.t === 'thaw' ? '해동' : (e.t === 're' ? '재냉동' : '출고')), e.t === 'in' ? 'blue' : e.t === 'thaw' ? 'orange' : 'green') +
        '</span><b>' + (e.t === 'in' ? '+' : (e.t === 'thaw' ? '' : '-')) + kgv(e.k) + '</b></div>';
    });
    var body =
      '<div class="stat-line"><span>냉동 <b>' + kgv(l.fq) + '</b></span><span>냉장 <b>' + kgv(l.cq) + '</b></span>' +
      '<span>단가 <b>' + (l.price > 0 ? won(l.price) + '/kg' : '없음') + '</b></span>' +
      '<span>재고금액 <b>' + won((l.fq + l.cq) * l.price) + '</b></span></div>' +
      '<div class="fgrid">' +
      field('품목명', '<input class="inp" id="ltName" value="' + esc(l.n) + '">') +
      field('업체', '<input class="inp" id="ltVendor" value="' + esc(l.v) + '">') +
      field('브랜드', '<input class="inp" id="ltBrand" value="' + esc(l.b) + '">') +
      field('원산지', '<input class="inp" id="ltOrigin" value="' + esc(l.o) + '">') +
      field('입고일', A.dateInput(l.i, 'ltIn')) +
      field('소비기한', A.dateInput(l.e, 'ltExp')) +
      field('단가(원/kg)', '<input class="inp r" id="ltPrice" inputmode="numeric" value="' + (l.price || '') + '">') +
      field('육류', '<select class="inp" id="ltMeat">' + ['', '돈육', '우육', '계육', '양육'].map(function (m) {
        return '<option value="' + m + '"' + (l.mt === m ? ' selected' : '') + '>' + (m || '선택') + '</option>';
      }).join('') + '</select>') +
      '</div>' +
      '<div class="sec-t">재고 직접 수정 (실사 차이)</div>' +
      '<div class="fgrid3">' + field('냉동고(kg)', '<input class="inp r" id="ltF" inputmode="decimal" value="' + l.fq + '">') +
      field('냉장고(kg)', '<input class="inp r" id="ltC" inputmode="decimal" value="' + l.cq + '">') +
      field('수정 사유', '<input class="inp" id="ltWhy" placeholder="실사 · 파손 · 시식">') + '</div>' +
      '<p class="hint" style="margin:6px 0 0">재고를 고치면 [재고조정] 이력이 남고 변경이력에 기록됩니다.</p>' +
      '<div class="sec-t">이 로트의 입출고</div>' +
      (hh || '<p class="hint">아직 이력이 없습니다.</p>');
    A.openSheet({
      title: l.n, sub: (l.v || '') + ' · ' + (l.e ? '기한 ' + A.dShort(l.e) : ''),
      body: body,
      footer: '<button class="btn" data-x="out">출고</button>' +
        '<button class="btn" data-x="thaw">해동</button>' +
        '<button class="btn ghost" data-x="trace">추적</button>' +
        '<div class="spacer"></div><button class="btn primary" data-x="save">저장</button>',
      mount: function (box, sh) {
        box.querySelector('[data-x="out"]').onclick = function () { sh.close(); outSheet('raw', l.dbid); };
        box.querySelector('[data-x="thaw"]').onclick = function () { sh.close(); thawSheet(l.dbid); };
        box.querySelector('[data-x="trace"]').onclick = function () { sh.close(); A.go('track', 'raw:' + l.dbid); };
        box.querySelector('[data-x="save"]').onclick = function () {
          var name = box.querySelector('#ltName').value.trim(); if (!name) { A.toast('품목명을 입력하세요.', 'err'); return; }
          var price = box.querySelector('#ltPrice').value === '' ? null : Number(box.querySelector('#ltPrice').value);
          var exp = box.querySelector('#ltExp').value.trim();
          var inD = box.querySelector('#ltIn').value.trim();
          exp = exp ? A.parseSmartDate(exp) : '';
          inD = inD ? A.parseSmartDate(inD) : '';
          if (exp === null || inD === null) { A.toast('날짜 형식을 확인해 주세요.', 'err'); return; }
          var nfz = Number(box.querySelector('#ltF').value || 0), ncz = Number(box.querySelector('#ltC').value || 0);
          if (!(nfz >= 0) || !(ncz >= 0)) { A.toast('재고는 0 이상으로 입력하세요.', 'err'); return; }
          var why = box.querySelector('#ltWhy').value.trim();
          var nv = box.querySelector('#ltVendor').value.trim(), nb = box.querySelector('#ltBrand').value.trim();
          var no = box.querySelector('#ltOrigin').value.trim(), nm = box.querySelector('#ltMeat').value;
          var chg = [];
          if (name !== l.n) chg.push('품명 ' + l.n + '→' + name);
          if (nv !== l.v) chg.push('업체 ' + (l.v || '없음') + '→' + (nv || '없음'));
          if (nb !== l.b) chg.push('브랜드 ' + (l.b || '없음') + '→' + (nb || '없음'));
          if (no !== l.o) chg.push('원산지 ' + (l.o || '없음') + '→' + (no || '없음'));
          if (nm !== l.mt) chg.push('육류 ' + (l.mt || '없음') + '→' + (nm || '없음'));
          if (exp !== l.e) chg.push('소비기한 ' + (l.e || '없음') + '→' + (exp || '없음'));
          if (inD !== l.i) chg.push('입고일 ' + (l.i || '없음') + '→' + (inD || '없음'));
          if (price !== null && Number(price) !== Number(l.price)) chg.push('단가 ' + (l.price || 0) + '→' + Number(price));
          var jobs = Promise.resolve();
          jobs = jobs.then(function () {
            return SB.db.lotUpdate({
              lotId: l.dbid, name: name, vendor: nv, brand: nb, origin: no,
              meat: nm, price: price, in_date: inD || null, exp_date: exp || null
            });
          });
          if (chg.length) {
            jobs = jobs.then(function () {
              return SB.db.auditAdd({
                action_type: '정보수정', target_type: '원료육', target_id: 'lot:' + l.dbid, product_name: name,
                summary: chg.join(' · '), before_val: l.n, after_val: name, reason: why || '정보수정',
                actor_email: S.user.email || '', actor_name: S.user.name || ''
              });
            });
          }
          var changed = (Math.abs(nfz - l.fq) > 0.004 || Math.abs(ncz - l.cq) > 0.004);
          if (changed) {
            if (!why) { A.toast('재고를 고치려면 수정 사유를 적어 주세요.', 'err'); return; }
            jobs = jobs.then(function () { return adjustStock(l, nfz, ncz, why); });
          }
          jobs.then(function () {
            sh.close(); A.toast('저장했습니다.', 'ok'); A.load({ force: true });
          }, function (e) { A.toast((e && e.message) || '저장하지 못했습니다.', 'err', 5000); });
        };
      }
    });
  }
  function adjustStock(l, nfz, ncz, why) {
    var rows = [], email = (S.user.email || ''), by = S.user.name || '';
    function push(wh, from, to) {
      var delta = Math.round((to - from) * 100) / 100;
      if (Math.abs(delta) < 0.004) return;
      rows.push({ wh: wh, from: from, to: to, delta: delta });
    }
    push('F', l.fq, nfz); push('C', l.cq, ncz);
    var ids = [], i = 0;
    function one() {
      if (i >= rows.length) return Promise.resolve();
      var j = rows[i++];
      var note = ERP.adjNote({ wh: j.wh === 'F' ? '냉동고' : '냉장고', before: j.from, after: j.to, delta: j.delta, why: why, by: by, email: email, unit: 'kg' });
      var row = {
        tx_date: A.today(), tx_type: j.delta > 0 ? 'in' : 'out', warehouse: j.wh, lot_id: Number(l.dbid),
        product_name: l.n, major_category: '원료육', meat_type: l.mt || '', vendor: l.v || '',
        in_date: l.i || null, exp_date: l.e || null, qty: Math.abs(j.delta), dest_type: '', dest_detail: '',
        note: note, unit_price: 0, total_amount: 0, trade_type: '', settle_status: 'na', tax_invoice_status: 'na',
        worker_email: email, worker_name: by, is_manual: true
      };
      return SB.db.txLogAdd(row).then(function (res) {
        var id = res && res[0] ? res[0].id : null; if (id) ids.push(id);
        var patch = j.wh === 'F' ? SB.db.lotSetQty(l.dbid, j.to, null) : SB.db.lotSetQty(l.dbid, null, j.to);
        return patch.then(null, function (e) {
          return (id ? SB.db.txLogRemove(id) : Promise.resolve()).then(function () { throw e; });
        });
      }).then(one);
    }
    return one().then(function () {
      return SB.db.auditAdd({
        action_type: '재고조정', target_type: '원료육', target_id: 'lot:' + l.dbid, product_name: l.n,
        summary: '냉동 ' + l.fq + '→' + nfz + ' · 냉장 ' + l.cq + '→' + ncz, before_val: l.fq + '/' + l.cq,
        after_val: nfz + '/' + ncz, reason: why, actor_email: email, actor_name: by
      });
    });
  }

  function fpSheet(id) {
    var l = A.fpLotById(id); if (!l) return;
    var tr = A.traceFp(id);
    var outs = S.FP.fpLogs.filter(function (g) { return g.lotId === id && g.t === 'OUT' && !g.undone; });
    var body = '<div class="stat-line"><span>재고 <b>' + qty(l.qty, l.unit) + '</b></span>' +
      '<span>제조원가 <b>' + (l.inp > 0 ? won(l.inp) : '없음') + '</b></span>' +
      '<span>소비기한 <b>' + A.dShort(l.e) + '</b> ' + dday(l.e) + '</span></div>' +
      '<div class="kv"><span>로트</span><b class="mono" style="font-size:11.5px">' + esc(l.lot || '-') + '</b></div>' +
      '<div class="kv"><span>제조일</span><b>' + A.dShort(l.inD) + '</b></div>' +
      '<div class="kv"><span>판매단가</span><b>' + (l.outp > 0 ? won(l.outp) : '-') + '</b></div>' +
      (tr && tr.pr ? '<div class="kv"><span>생산 계보</span><b>원료 ' + tr.inputs.length + '종 연결</b></div>' : '') +
      '<div class="sec-t">재고 직접 수정 (실사 차이)</div>' +
      '<div class="fgrid3">' + field('수량(' + (l.unit || '개') + ')', '<input class="inp r" id="fpQty" inputmode="decimal" value="' + l.qty + '">') +
      field('수정 사유', '<input class="inp" id="fpWhy" placeholder="실사 · 파손 · 시식">') +
      field('단가(원)', '<input class="inp r" id="fpPrice" inputmode="numeric" value="' + (l.inp || '') + '">') + '</div>' +
      '<p class="hint" style="margin:6px 0 0">수량을 고치면 [재고조정] 한 줄이 남고 변경이력에도 기록됩니다. 단가는 제조원가(개당)입니다.</p>' +
      '<div class="sec-t">납품</div>' +
      (outs.length ? outs.map(function (g) {
        return '<div class="kv"><span>' + A.dShort(g.d) + ' · ' + esc(g.p || '거래처 없음') + '</span><b>' + qty(g.q, g.unit) + ' · ' + won(g.amt) + '</b></div>';
      }).join('') : '<p class="hint">아직 출고(납품) 기록이 없습니다.</p>');
    A.openSheet({
      title: l.n, sub: (l.spec || '') + ' · ' + (l.lot || ''),
      body: body,
      footer: '<button class="btn" data-x="out">출고</button>' +
        '<button class="btn primary" data-x="save">수량 · 단가 저장</button>' +
        '<div class="spacer"></div>' +
        (tr && tr.pr ? '<button class="btn" data-x="trace">1클릭 역추적</button>' : '<button class="btn ghost" disabled>생산 계보 없음</button>'),
      mount: function (box, sh) {
        box.querySelector('[data-x="out"]').onclick = function () { sh.close(); outSheet('fp', id); };
        var tb = box.querySelector('[data-x="trace"]');
        if (tb) tb.onclick = function () { sh.close(); traceModal('fp', id); };
        box.querySelector('[data-x="save"]').onclick = function () {
          var nq = box.querySelector('#fpQty').value === '' ? 0 : Number(box.querySelector('#fpQty').value);
          if (!isFinite(nq) || nq < 0) { A.toast('재고는 0 이상의 숫자로 입력하세요.', 'err'); return; }
          nq = Math.round(nq * 1000) / 1000;
          var old = Math.round(Number(l.qty) * 1000) / 1000;
          var delta = Math.round((nq - old) * 1000) / 1000;
          var why = box.querySelector('#fpWhy').value.trim();
          var priceV = box.querySelector('#fpPrice').value;
          var newPrice = priceV === '' ? null : Number(priceV);
          var priceChg = newPrice !== null && Math.abs(newPrice - Number(l.inp || 0)) > 0.004;
          if (!delta && !priceChg) { A.toast('바뀐 값이 없습니다.', 'err'); return; }
          if (delta && !why) { A.toast('재고를 고치려면 수정 사유를 적어 주세요.', 'err'); return; }
          var by = S.user.name || '사용자', email = S.user.email || '';
          var btn = box.querySelector('[data-x="save"]'); btn.disabled = true;
          var jobs = Promise.resolve();
          var newLogId = null;
          if (delta) {
            var note = ERP.adjNote({
              wh: '창고', before: old, after: nq, delta: delta, why: why || '직접 수정',
              by: by, email: email, unit: l.unit || '개', changes: priceChg ? ['단가 ' + (l.inp || 0) + ' → ' + newPrice] : []
            });
            var row = {
              tx_date: A.today(), tx_type: delta > 0 ? 'IN' : 'OUT', code: l.code, name: l.n, category: l.cat || '',
              spec: l.spec || '', unit: l.unit || '개', qty: Math.abs(delta), in_price: 0, out_price: 0, amount: 0,
              expiry: l.e || null, partner: '', note: note, source: 'manual', worker_email: email,
              worker_name: by, undone: false, lot_id: Number(l.id), lot_no: l.lot || '', in_date: l.inD || null
            };
            var prod = null, i2;
            for (i2 = 0; i2 < S.FP.fps.length; i2++) if (S.FP.fps[i2].code === l.code) prod = S.FP.fps[i2];
            jobs = SB.db.fpLotSetQty(l.id, nq).then(function () {
              return SB.db.fpLogAdd(row);
            }).then(function (res) {
              newLogId = res && res[0] ? res[0].id : null;
              if (!prod || prod.stock === undefined) return true;
              var next = Math.round((Number(prod.stock) + delta) * 1000) / 1000;
              return SB.db.fpProductStock(l.code, next).then(null, function (e) {
                return (newLogId ? SB.db.fpLogRemove(newLogId) : Promise.resolve())
                  .then(function () { return SB.db.fpLotSetQty(l.id, old); })
                  .then(function () { throw e; });
              });
            });
          }
          jobs.then(function () {
            var sum = '창고 ' + ERP.adjNum(old) + ' → ' + ERP.adjNum(nq) + ' ' + (l.unit || '개') +
              (delta ? ' (' + ERP.adjSigned(delta) + ')' : '');
            return SB.db.auditAdd({
              action_type: delta ? '재고조정' : '정보수정', target_type: '완제품', target_id: 'fplot:' + l.id + (newLogId ? '|fplog:' + newLogId : ''),
              product_name: l.n, summary: sum + (priceChg ? ' · 단가 ' + (l.inp || 0) + '→' + newPrice : ''),
              before_val: String(old), after_val: String(nq), reason: why || '정보수정',
              actor_email: email, actor_name: by
            });
          }).then(function () {
            if (!priceChg || newPrice === null) return null;
            return SB.db.rest('fp_lots?id=eq.' + Number(l.id), { method: 'PATCH', body: { in_price: newPrice }, headers: { Prefer: 'return=minimal' } })
              .then(function () { return SB.db.rest('fp_products?code=eq.' + encodeURIComponent(l.code), { method: 'PATCH', body: { in_price: newPrice }, headers: { Prefer: 'return=minimal' } }); })
              .then(null, function () { return null; });
          }).then(function () {
            sh.close(); A.toast('저장했습니다. ' + (delta ? '재고 ' + ERP.adjNum(old) + ' → ' + ERP.adjNum(nq) : '단가를 바꿨습니다.'), 'ok', 4200);
            A.load({ force: true });
          }, function (e) {
            btn.disabled = false;
            A.toast((e && e.message) || '저장하지 못했습니다.', 'err', 6000);
          });
        };
      }
    });
  }

  /* ============================== 입력 화면 ============================== */
  A.VIEWS.input = function (q) {
    var k = q || 'in';
    var cards = [
      ['in', '입고', '사는 물건이 들어옵니다. 매입·미지급금 자동', 'in', 'blue'],
      ['thaw', '해동 · 이동', '냉동 → 냉장, 다시 냉동. 메모로 쓸 제품 표시', 'thermo', 'purple'],
      ['out', '출고', '판매(업체)와 현장투입을 나눠서', 'out', 'green'],
      ['prod', '생산완료', '실제 투입 kg로 원가와 완제품 로트 생성', 'make', 'orange']
    ];
    /* 사이드바 한 줄이 바로 그 입력으로 온다 — 그 화면에서 바로 쓰는 버튼을 위에 둔다 */
    var QUICK = {
      'in': [['io:in', '＋ 입고 등록', 'primary'], ['excel:import', '엑셀 일괄입고', '']],
      thaw: [['io:thaw', '＋ 해동 · 이동 등록', 'primary']],
      'out': [['io:out', '＋ 출고 등록', 'primary'], ['excel:export', '거래명세표 · 사방넷 내보내기', '']],
      prod: [['io:prod', '＋ 생산완료 등록', 'primary']]
    };
    var qk = QUICK[k] || QUICK['in'];
    var h = '<div class="toolbar">' + qk.map(function (b) {
      var a = b[0].split(':');
      if (a[0] === 'io') return '<button class="btn sm ' + b[2] + '" type="button" data-act="io" data-v="' + a[1] + '">' + b[1] + '</button>';
      return '<button class="btn sm ghost" type="button" data-go="excel" data-arg="' + a[1] + '">' + b[1] + '</button>';
    }).join('') + '</div>';
    h += '<div class="io-cards">';
    cards.forEach(function (c) {
      h += '<button class="io-card" type="button" data-act="io" data-v="' + c[0] + '">' +
        '<span class="ic" style="background:' + (c[4] === 'blue' ? 'var(--blue-soft)' : c[4] === 'purple' ? 'var(--purple-soft)' : c[4] === 'green' ? 'var(--green-soft)' : 'var(--orange-soft)') + ';color:' +
        (c[4] === 'blue' ? 'var(--blue)' : c[4] === 'purple' ? 'var(--purple)' : c[4] === 'green' ? 'var(--green)' : 'var(--orange)') + '">' + A.icon(c[3]) + '</span>' +
        '<b>' + c[1] + '</b><span>' + c[2] + '</span>' +
        '<span class="go">등록하기 ›</span></button>';
    });
    h += '</div>';
    h += '<div class="grid" style="margin-top:14px">';
    h += '<div class="card"><div class="card-h"><h2>최근 입력</h2><button class="btn sm ghost" style="margin-left:auto" data-act="go" data-v="settle">정산 보기</button></div>' +
      '<div class="card-b flush" style="padding:4px 16px 8px">' + A.VIEWS._feed(12) + '</div></div>';
    h += '</div>';
    h += '<p class="hint" style="margin-top:12px">입고·판매출고는 저장과 동시에 매입·매출 전표와 미지급금·미수금에 들어갑니다. ' +
      '현장투입 출고는 매출 0원으로 생산투입 원가에만 잡힙니다.</p>';
    return h;
  };
  A.VIEWS._feed = function (n) {
    var feed = [];
    S.ST.logs.forEach(function (e) {
      feed.push({ d: e.d, at: e.at || '', t: e.t === 'in' ? '입고' : (e.t === 'thaw' ? '해동' : (e.t === 're' ? '재냉동' : '출고')),
        n: e.n, q: e.k, unit: 'kg', who: e.worker, note: A.cleanNote(e.note) });
    });
    S.FP.fpLogs.forEach(function (g) {
      if (g.undone) return;
      feed.push({ d: g.d, at: g.at || '', t: A.parsePr(g.note) ? '생산' : (g.t === 'IN' ? '입고' : '출고'), n: g.n, q: g.q, unit: g.unit, who: g.worker, note: A.cleanNote(g.note) });
    });
    feed.sort(function (a, b) { return (b.d + b.at) > (a.d + a.at) ? 1 : -1; });
    if (!feed.length) return '<div class="empty"><b>아직 입력이 없습니다</b>입고부터 시작해 보세요.</div>';
    var h = '';
    feed.slice(0, n).forEach(function (f) {
      h += '<div class="lf"><span class="lf-d">' + A.dShort(f.d) + '</span>' +
        '<span class="badge ' + (f.t === '입고' ? 'blue' : f.t === '생산' ? 'purple' : f.t === '해동' ? 'orange' : 'green') + '">' + f.t + '</span>' +
        '<span class="lf-t">' + esc(f.n) + (f.note ? ' <span class="muted" style="font-size:11px">' + esc(f.note.slice(0, 22)) + '</span>' : '') + '</span>' +
        '<span class="lf-a">' + qty(f.q, f.unit) + '</span></div>';
    });
    return '<div class="live-feed">' + h + '</div>';
  };
  A.act('go', function (v) { A.go(v); });
  A.act('io', function (v) {
    if (v === 'in') openInSheet();
    else if (v === 'thaw') openThawSheet();
    else if (v === 'out') openOutSheet();
    else if (v === 'prod') openProdSheet();
  });
  A.ACTS['io:in'] = function () { openInSheet(); };
  A.ACTS['io:out'] = function () { openOutSheet(); };
  A.ACTS['io:prod'] = function () { openProdSheet(); };

  /* ------------------------------ ① 입고 ------------------------------ */
  var IND = null;
  function newInRow(p) {
    return { kind: (p && p.kind) || 'raw', name: (p && p.name) || '', code: (p && p.code) || '', wh: 'F',
      kg: '', exp: '', vendor: '', price: '', brand: '', origin: '', meat: (p && p.meat) || '', unit: 'kg',
      vid: 0, vlabel: '' };
  }
  function openInSheet(pre) {
    IND = IND || { date: A.today(), rows: [newInRow(pre)] };
    if (pre) IND.rows = [newInRow(pre)];
    if (!IND.rows.length) IND.rows.push(newInRow());
    var body =
      '<div class="fgrid">' + field('입고 날짜', A.dateInput(IND.date, 'inDate')) +
      '<div class="field"><span>빠른 채우기</span><div class="row"><button class="btn sm" data-x="today">오늘</button>' +
      '<button class="btn sm" data-x="excel">엑셀 일괄</button><button class="btn sm" data-x="add">＋ 줄 추가</button></div></div></div>' +
      '<div id="inRows">' + IND.rows.map(inRowHTML).join('') + '</div>' +
      '<p class="hint" style="margin:10px 0 0">단가는 원/kg입니다. 비워 두면 재고만 늘고 매입 전표는 생기지 않습니다. ' +
      '나중에 [작업]에서 단가를 채워도 됩니다.</p>';
    var sh = A.openSheet({
      title: '입고 등록', sub: '사는 물건 → 창고', size: 'wide', body: body,
      footer: '<span class="tiny muted" id="inSum"></span><div class="spacer"></div>' +
        '<button class="btn ghost" data-x="cancel">취소</button><button class="btn primary" data-x="save">저장</button>',
      mount: function (box, sh) {
        function refresh() {
          readIn();
          box.querySelector('#inRows').innerHTML = IND.rows.map(inRowHTML).join('');
          mountRows(box);
          var tot = 0, w = 0;
          IND.rows.forEach(function (r) { tot += Number(r.kg || 0) * Number(r.price || 0); w += Number(r.kg || 0); });
          box.querySelector('#inSum').textContent = IND.rows.length + '줄 · ' + kgv(w) + ' · ' + won(tot);
        }
        function mountRows(bx) {
          bx.querySelectorAll('.in-row').forEach(function (rowEl) {
            var i = Number(rowEl.getAttribute('data-i'));
            var nm = rowEl.querySelector('[data-f="name"]');
            rawCombo(nm, function (it) {
              var l = S.ST.lots.filter(function (x) { return x.n === it.title; })[0];
              IND.rows[i].name = it.title; if (l) { IND.rows[i].meat = l.mt; }
              refresh();
            });
            var pn = rowEl.querySelector('[data-f="pname"]');
            if (pn) productCombo(pn, function (it) { IND.rows[i].code = it.code; IND.rows[i].name = it.title; refresh(); });
            var vd = rowEl.querySelector('[data-f="vendor"]');
            partnerCombo(vd, function (it) { IND.rows[i].vendor = it.value; });
            rowEl.querySelectorAll('[data-f]').forEach(function (el) {
              el.addEventListener('input', function () { readIn(false); });
              el.addEventListener('change', function () { readIn(false); });
            });
            rowEl.querySelectorAll('[data-k]').forEach(function (b) {
              b.addEventListener('click', function () {
                var k = b.getAttribute('data-k'), f = b.getAttribute('data-v');
                if (k === 'wh') { IND.rows[i].wh = f; }
                if (k === 'kind') { IND.rows[i].kind = f; IND.rows[i].name = ''; IND.rows[i].code = ''; }
                if (k === 'del') { IND.rows.splice(i, 1); if (!IND.rows.length) IND.rows.push(newInRow()); }
                if (k === 'vl') {
                  readIn(false);
                  if (!A.v22 || !A.v22.pickVoucher) { A.toast('새로고침한 뒤 다시 해 주세요.', 'err'); return; }
                  A.v22.pickVoucher(IND.rows[i].vendor, function (x) {
                    IND.rows[i].vid = x.v.id;
                    IND.rows[i].vlabel = A.dShort(x.v.d) + ' · ' + (x.v.partner || '') + ' · 남은 ' + won(x.left);
                    refresh();
                  });
                  return;
                }
                if (k === 'vclear') { IND.rows[i].vid = 0; IND.rows[i].vlabel = ''; refresh(); return; }
                refresh();
              });
            });
          });
          A.bindDates(bx);
        }
        function readIn(show) {
          box.querySelectorAll('.in-row').forEach(function (rowEl) {
            var i = Number(rowEl.getAttribute('data-i')); if (!IND.rows[i]) return;
            rowEl.querySelectorAll('[data-f]').forEach(function (el) {
              IND.rows[i][el.getAttribute('data-f')] = el.value;
            });
          });
          if (show) refresh();
        }
        box.querySelector('[data-x="today"]').onclick = function () { box.querySelector('#inDate').value = A.today(); box.querySelector('#inDate').blur(); };
        box.querySelector('[data-x="add"]').onclick = function () { readIn(); IND.rows.push(newInRow()); refresh(); };
        box.querySelector('[data-x="excel"]').onclick = function () { IND = null; sh.close(); A.go('excel'); };
        box.querySelector('[data-x="cancel"]').onclick = sh.close;
        box.querySelector('[data-x="save"]').onclick = function () {
          readIn();
          var dt = box.querySelector('#inDate').value.trim();
          var date = dt ? A.parseSmartDate(dt) : A.today();
          if (!date) { A.toast('입고 날짜를 확인해 주세요.', 'err'); return; }
          var rows = IND.rows.filter(function (r) { return r.name && Number(r.kg) > 0; });
          if (!rows.length) { A.toast('품명과 중량을 적은 줄이 없습니다.', 'err'); return; }
          saveIn(sh, date, rows);
        };
        refresh();
        setTimeout(function () { var n = box.querySelector('[data-f="name"]'); if (n && A.isMobile()) n.focus(); }, 120);
      }
    });
    IND.date = A.today();
  }  function inRowHTML(r, i) {
    i = typeof i === 'number' ? i : 0;
    var isRaw = r.kind === 'raw';
    return '<div class="in-row" data-i="' + i + '" style="border:1px solid var(--line);border-radius:12px;padding:12px;margin-top:10px;background:#FCFCFE">' +
      '<div class="row" style="margin-bottom:8px"><div class="seg">' +
      ['raw', 'fg', 'mat'].map(function (k) {
        return '<button type="button" class="' + (r.kind === k ? 'on' : '') + '" data-k="kind" data-v="' + k + '">' + (k === 'raw' ? '원료육' : (k === 'fg' ? '완제품' : '부자재')) + '</button>';
      }).join('') + '</div><div class="spacer"></div>' +
      (i > 0 ? '<button class="btn sm ghost" data-k="del" data-v="' + i + '">줄 삭제</button>' : '') + '</div>' +
      '<div class="fgrid">' +
      field(isRaw ? '품명' : '품목', isRaw
        ? '<input class="inp" data-f="name" value="' + esc(r.name) + '" placeholder="예: 알전각" autocomplete="off">'
        : '<input class="inp" data-f="pname" value="' + esc(r.name) + '" placeholder="품목 검색 (없으면 품목관리에서 등록)" autocomplete="off">') +
      field('중량 · 수량', '<input class="inp r" data-f="kg" inputmode="decimal" value="' + esc(r.kg) + '" placeholder="kg">') +
      (isRaw ? field('보관', '<div class="seg">' + ['F', 'C'].map(function (w) {
        return '<button type="button" class="' + (r.wh === w ? 'on' : '') + '" data-k="wh" data-v="' + w + '">' + (w === 'F' ? '냉동고' : '냉장고') + '</button>';
      }).join('') + '</div>') : field('단위', '<input class="inp" data-f="unit" value="' + esc(r.unit) + '">')) +
      field('소비기한', '<input class="inp" type="text" data-sd="1" data-f="exp" value="' + esc(r.exp) + '" placeholder="YYMMDD">') +
      field('업체', '<input class="inp" data-f="vendor" value="' + esc(r.vendor) + '" placeholder="거래처 검색" autocomplete="off">') +
      field('단가(원' + (isRaw ? '/kg' : '/개') + ')', '<input class="inp r" data-f="price" inputmode="numeric" value="' + esc(r.price) + '" placeholder="모르면 비움">') +
      '</div>' +
      '<div class="fgrid3" style="margin-top:8px">' +
      field('브랜드', '<input class="inp" data-f="brand" value="' + esc(r.brand) + '">') +
      field('원산지', '<input class="inp" data-f="origin" value="' + esc(r.origin) + '">') +
      (isRaw ? field('매입 전표', '<button class="selbtn" type="button" data-k="vl"><span class="' + (r.vid ? '' : 'ph') + '" style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' +
        esc(r.vid ? (r.vlabel || '매입 전표 #' + r.vid) : '연결 안 함 · 새 전표 자동') + '</span><span class="cv">고르기</span></button>') : '') +
      '</div>' +
      (isRaw && r.vid ? '<div class="row" style="margin-top:6px;gap:8px"><span class="tiny muted">이미 있는 매입 전표에 붙습니다 — 매입이 두 번 잡히지 않습니다.</span>' +
        '<button class="btn sm ghost" type="button" data-k="vclear">해제</button></div>' : '') +
      '</div>';
  }
  function saveIn(sh, date, rows) {
    sh.el.querySelector('[data-x="save"]').disabled = true;
    var links = { free: [], tax: [] }, done = 0, fails = [], linked = 0;
    var i = 0;
    function next() {
      if (i >= rows.length) return Promise.resolve();
      var r = rows[i++];
      var exp = r.exp ? A.parseSmartDate(r.exp) : '';
      if (exp === null) { fails.push(r.name + ' — 소비기한'); return next(); }
      var price = Number(r.price || 0);
      if (r.kind === 'raw') {
        if (!exp) { fails.push(r.name + ' — 소비기한 없음'); return next(); }
        var vlink = r.vid && A.v22 && A.v22.vlNote ? { vid: Number(r.vid), amt: Math.round(Number(r.kg) * price) } : null;
        return SB.db.apply({
          date: date, type: 'in', wh: r.wh || 'F', name: r.name.trim(), kg: Number(r.kg),
          vendor: r.vendor.trim(), in_date: date, exp_date: exp, meat: r.meat || '', origin: r.origin.trim(),
          brand: r.brand.trim(), price: price, major: '원료육',
          note: vlink ? A.v22.vlNote(vlink.vid, vlink.amt) : ''
        }).then(function (log) {
          done++;
          if (vlink) linked++;
          else if (price > 0 && log && log.id) links.free.push({ kind: 'meat', id: log.id });
          return next();
        }, function (e) { fails.push(r.name + ' — ' + ((e && e.message) || '저장 실패')); return next(); });
      }
      /* 완제품 · 부자재 */
      var p = fpOf(r.code) || S.FP.fps.filter(function (x) { return x.n === r.name.trim(); })[0];
      var ensure = p ? Promise.resolve(p) : SB.db.fpProductSave({
        code: ERP.fpNextCode(S.FP.fps), cat: (r.kind === 'fg' ? '완제품' : '부자재'), name: r.name.trim(),
        spec: '', unit: r.unit || '개', inp: price, outp: 0
      }).then(function (res) { return { code: (res && res.code) || ERP.fpNextCode(S.FP.fps), n: r.name.trim(), unit: r.unit || '개', cat: r.kind === 'fg' ? '완제품' : '부자재' }; });
      return ensure.then(function (prod) {
        return SB.db.fpApply({
          code: prod.code, type: 'IN', qty: Number(r.kg), date: date, price: price || null,
          expiry: exp || null, partner: r.vendor.trim(), note: '', source: 'buy', inDate: date
        }).then(function (log) {
          done++;
          if (price > 0 && log && log.id) links.tax.push({ kind: 'fp', id: log.id });
          return next();
        });
      }).then(null, function (e) { fails.push(r.name + ' — ' + ((e && e.message) || '저장 실패')); return next(); });
    }
    next().then(function () {
      var jobs = [];
      if (links.free.length) jobs.push(SB.db.accReflect(links.free, 'free'));
      if (links.tax.length) jobs.push(SB.db.accReflect(links.tax, 'tax'));
      return Promise.all(jobs).then(function (rs) {
        var made = 0; rs.forEach(function (x) { made += Number(x && x.ok) || 0; });
        return made;
      }, function () { return -1; });
    }).then(function (made) {
      sh.close(); IND = null;
      if (fails.length) A.toast(done + '건 저장 · ' + fails.length + '건 실패: ' + fails[0], 'err', 7000);
      else A.toast(done + '건 입고 완료' + (made > 0 ? ' · 매입 전표 ' + made + '건 자동 반영' : '') +
        (linked ? ' · 기존 매입 전표 ' + linked + '건에 연결' : ''), 'ok', 4500);
      A.load({ force: true });
    });
  }

  /* ------------------------------ ② 해동 · 이동 ------------------------------ */
  A.act('thawSheet', function (v) { thawSheet(Number(v)); });
  function openThawSheet(pre) {
    if (pre && pre.lotId) return thawSheet(pre.lotId);
    var items = S.ST.lots.filter(function (l) { return l.fq > 0.004; }).map(function (l) {
      return { id: l.dbid, title: l.n + ' · ' + kgv(l.fq), sub: (l.v || '') + ' / ' + A.dShort(l.e), lot: l };
    });
    A.openPicker({
      title: '해동할 로트 고르기', hint: '냉동고에 있는 로트만 보입니다.', items: items,
      ph: '품명 · 업체', onPick: function (it) { thawSheet(it.id); }
    });
  }
  function thawSheet(lotId) {
    var l = A.lotById(lotId); if (!l) return;
    var dir = l.fq > 0.004 ? 'thaw' : 're';
    var body = '<div class="stat-line"><span>' + esc(l.n) + '</span><span>냉동 <b>' + kgv(l.fq) + '</b></span><span>냉장 <b>' + kgv(l.cq) + '</b></span></div>' +
      '<div class="field"><span>방향</span><div class="seg" id="thawDir">' +
      '<button type="button" class="' + (dir === 'thaw' ? 'on' : '') + '" data-v="thaw">해동 (냉동 → 냉장)</button>' +
      '<button type="button" class="' + (dir === 're' ? 'on' : '') + '" data-v="re">재냉동 (냉장 → 냉동)</button></div></div>' +
      '<div class="fgrid" style="margin-top:12px">' +
      field('날짜', A.dateInput(A.today(), 'thDate')) +
      field('중량(kg)', '<input class="inp r" id="thKg" inputmode="decimal" placeholder="예: 20">') +
      '</div>' +
      field('생산예정 메모', '<input class="inp" id="thMemo" placeholder="예: 양념목전지용">') +
      '<p class="hint" style="margin:8px 0 0">해동 메모는 화면에 그대로 보이고, 생산완료 때 어떤 제품에 들어갔는지 추적에 함께 나옵니다.</p>';
    A.openSheet({
      title: '해동 · 이동', sub: l.n, body: body,
      footer: '<button class="btn ghost" data-x="cancel">취소</button><div class="spacer"></div><button class="btn primary" data-x="save">저장</button>',
      mount: function (box, sh) {
        var d = dir;
        box.querySelectorAll('#thawDir button').forEach(function (b) {
          b.onclick = function () {
            d = b.getAttribute('data-v');
            box.querySelectorAll('#thawDir button').forEach(function (x) { x.classList.toggle('on', x === b); });
          };
        });
        box.querySelector('[data-x="cancel"]').onclick = sh.close;
        box.querySelector('[data-x="save"]').onclick = function () {
          var dt = box.querySelector('#thDate').value.trim();
          var date = dt ? A.parseSmartDate(dt) : A.today();
          var k = Number(box.querySelector('#thKg').value || 0);
          if (!date) { A.toast('날짜를 확인해 주세요.', 'err'); return; }
          if (!(k > 0)) { A.toast('중량을 입력하세요.', 'err'); return; }
          var memo = box.querySelector('#thMemo').value.trim();
          SB.db.apply({ date: date, type: d, lot_id: l.dbid, kg: k, wh: d === 'thaw' ? 'F' : 'C', note: memo })
            .then(function () {
              sh.close(); A.toast(d === 'thaw' ? '해동 ' + kgv(k) + ' 저장' : '재냉동 ' + kgv(k) + ' 저장', 'ok');
              A.load({ force: true });
            }, function (e) { A.toast((e && e.message) || '저장하지 못했습니다.', 'err', 5000); });
        };
      }
    });
  }

  /* ------------------------------ ③ 출고 ------------------------------ */
  var OUTD = null;
  function openOutSheet(pre) {
    if (pre && pre.lotId) return outSheet('raw', pre.lotId);
    A.go('input', 'out');
    outSheet(null, null);
  }
  A.act('outPick', function () { outSheet(null, null); });
  A.act('outSheet', function (v) {
    if (String(v).indexOf('fp:') === 0) outSheet('fp', Number(String(v).slice(3)));
    else outSheet('raw', Number(v));
  });
  function outSheet(kind, lotId) {
    var d = OUTD = { kind: kind || 'raw', lotId: lotId || null, dest: 'vendor', date: A.today(), qty: '', price: '', partner: '', note: '', wh: 'C' };
    if (lotId) {
      if (d.kind === 'raw') { var l = A.lotById(lotId); if (l) { d.wh = l.cq > 0.004 ? 'C' : 'F'; d.price = l.price || ''; d.partner = ''; } }
      else { var fl = A.fpLotById(lotId); if (fl) d.price = fl.outp || ''; }
    }
    var body = '<div class="field"><span>어디로 나가나요?</span><div class="seg" id="outDest">' +
      [['vendor', '판매 (업체)'], ['site', '현장투입'], ['courier', '택배'], ['other', '기타']].map(function (x) {
        return '<button type="button" class="' + (x[0] === 'vendor' ? 'on' : '') + '" data-v="' + x[0] + '">' + x[1] + '</button>';
      }).join('') + '</div></div>' +
      '<div class="field" style="margin-top:10px"><span>품목 종류</span><div class="seg" id="outKind">' +
      '<button type="button" class="' + (d.kind === 'raw' ? 'on' : '') + '" data-v="raw">원료육</button>' +
      '<button type="button" class="' + (d.kind === 'fp' ? 'on' : '') + '" data-v="fp">완제품 · 부자재</button></div></div>' +
      '<div class="fgrid" style="margin-top:12px">' +
      field('로트 선택', '<button class="selbtn" type="button" id="outLotBtn"><span id="outLotTxt" class="' + (lotId ? '' : 'ph') + '">' + esc(lotText(d)) + '</span><span class="cv">바꾸기</span></button>') +
      field('날짜', A.dateInput(A.today(), 'outDate')) +
      field('수량', '<input class="inp r" id="outQty" inputmode="decimal" placeholder="' + (d.kind === 'raw' ? 'kg' : '개') + '">') +
      field('단가 (원)', '<input class="inp r" id="outPrice" inputmode="numeric" value="' + esc(d.price) + '">') +
      field('<span id="outDestLbl">거래처</span>', '<input class="inp" id="outPartner" placeholder="거래처 검색" autocomplete="off">') +
      field('메모', '<input class="inp" id="outNote" placeholder="운송장 · 사유 등">') +
      '</div>' +
      /* v2.3 안전장치 — 판매단가 0원은 저장을 막고, 무상·샘플만 사유를 남겨 통과시킨다 */
      '<div id="outFreeWrap" style="margin-top:10px;padding:10px 12px;border:1px solid var(--line);border-radius:12px;background:#FCFCFE;display:none">' +
      '<label class="row" style="gap:8px;font-size:12.5px;font-weight:600"><input type="checkbox" id="outFree"> 무상 / 샘플 출고 <span class="tiny muted" style="font-weight:400">— 매출 전표를 만들지 않습니다</span></label>' +
      '<input class="inp" id="outFreeWhy" style="margin-top:8px;display:none" placeholder="사유 (필수) — 예: 거래처 샘플, 파손 대체">' +
      '</div>' +
      '<div id="outInfo" class="hint" style="margin-top:10px"></div>';
    A.openSheet({
      title: '출고 등록', sub: '판매와 현장투입은 따로 계산됩니다', body: body,
      footer: '<span class="tiny muted" id="outSum"></span><div class="spacer"></div>' +
        '<button class="btn ghost" data-x="cancel">취소</button><button class="btn primary" data-x="save">저장</button>',
      mount: function (box, sh) {
        function refreshInfo() {
          var q = Number(box.querySelector('#outQty').value || 0);
          var pr = Number(box.querySelector('#outPrice').value || 0);
          var lab = box.querySelector('#outDestLbl');
          var dest = d.dest;
          lab.innerHTML = dest === 'site' ? '현장 · 생산품목' : (dest === 'vendor' ? '거래처' : (dest === 'courier' ? '수령처' : '사유'));
          var info = '';
          var freeEl = box.querySelector('#outFree');
          var freeOn = !!(freeEl && freeEl.checked) && dest !== 'site';
          var wrap = box.querySelector('#outFreeWrap');
          if (wrap) wrap.style.display = (dest === 'site' ? 'none' : 'block');
          var whyEl = box.querySelector('#outFreeWhy');
          if (whyEl) whyEl.style.display = freeOn ? 'block' : 'none';
          if (dest === 'site') info = '현장투입은 <b>매출 0원</b>이고 생산투입 원가로만 잡힙니다.';
          else if (freeOn) info = '<b style="color:var(--purple)">무상 / 샘플 출고</b> — 매출 전표를 만들지 않고 재고만 빠집니다. 사유는 비고에 [무상/샘플: 사유]로 남습니다.';
          else if (q > 0 && pr > 0) info = '매출 ' + won(q * pr) + ' · 부가세 별도 → 저장하면 매출 전표와 미수금에 자동으로 들어갑니다.';
          else if (q > 0 && !(pr > 0) && dest !== 'site') info = '<b style="color:var(--red)">판매단가가 0원이라 저장이 막힙니다.</b> 무상·샘플이면 [무상 / 샘플 출고]를 켜고 사유를 적어 주세요. 판매라면 단가를 입력하세요.';
          /* 로트를 고르면 기한·검수 상태를 같이 알린다 (막지 않는다) */
          if (d.lotId) {
            if (d.kind === 'raw') {
              var L = A.lotById(d.lotId);
              if (L) {
                var dd = A.daysBetween(L.e, A.today());
                if (dd !== null && dd < 0) info += '<br><b style="color:var(--red)">소비기한이 ' + Math.abs(dd) + '일 지났습니다.</b>';
                else if (dd !== null && dd <= 7) info += '<br><b style="color:var(--orange)">소비기한 D-' + dd + ' 로트입니다.</b>';
                var qb = qcBadge(L.dbid, false);
                if (qb) info += '<br>' + qb + ' <span class="muted">검수 기록이 없는 로트입니다 — 출고 전 입고검수를 권장합니다.</span>';
              }
            } else {
              var FL = A.fpLotById(d.lotId);
              if (FL) {
                var d2 = A.daysBetween(FL.e, A.today());
                if (d2 !== null && d2 < 0) info += '<br><b style="color:var(--red)">소비기한이 ' + Math.abs(d2) + '일 지났습니다.</b>';
                else if (d2 !== null && d2 <= 7) info += '<br><b style="color:var(--orange)">소비기한 D-' + d2 + ' 로트입니다.</b>';
              }
            }
          }
          box.querySelector('#outInfo').innerHTML = info;
          box.querySelector('#outSum').textContent = (q > 0 && pr > 0 && dest !== 'site') ? won(q * pr) : '';
        }
        box.querySelectorAll('#outDest button').forEach(function (b) {
          b.onclick = function () {
            d.dest = b.getAttribute('data-v');
            box.querySelectorAll('#outDest button').forEach(function (x) { x.classList.toggle('on', x === b); });
            refreshInfo();
          };
        });
        box.querySelectorAll('#outKind button').forEach(function (b) {
          b.onclick = function () {
            d.kind = b.getAttribute('data-v'); d.lotId = null;
            box.querySelectorAll('#outKind button').forEach(function (x) { x.classList.toggle('on', x === b); });
            box.querySelector('#outLotTxt').textContent = '로트를 고르세요';
            box.querySelector('#outLotTxt').className = 'ph';
            refreshInfo();
          };
        });
        box.querySelector('#outLotBtn').onclick = function () {
          if (d.kind === 'raw') {
            A.openPicker({
              title: '출고할 원료육 로트', items: S.ST.lots.filter(function (l) { return l.fq + l.cq > 0.004; }).map(function (l) {
                return { id: l.dbid, title: l.n, sub: '냉동 ' + kgv(l.fq) + ' / 냉장 ' + kgv(l.cq) + ' · ' + A.dShort(l.e), lot: l };
              }),
              onPick: function (it) { d.lotId = it.id; d.wh = it.lot.cq > 0.004 ? 'C' : 'F'; d.price = it.lot.price || '';
                box.querySelector('#outLotTxt').textContent = it.lot.n + ' · ' + (d.wh === 'C' ? '냉장 ' : '냉동 ') + kgv(d.wh === 'C' ? it.lot.cq : it.lot.fq);
                box.querySelector('#outLotTxt').className = ''; box.querySelector('#outPrice').value = d.price || ''; refreshInfo(); }
            });
          } else {
            A.openPicker({
              title: '출고할 완제품 로트', items: S.FP.fpLots.filter(function (l) { return l.qty > 0.0005; }).map(function (l) {
                return { id: l.id, title: l.n, sub: qty(l.qty, l.unit) + ' · ' + A.dShort(l.e) + ' · ' + (l.lot || ''), lot: l };
              }),
              onPick: function (it) { d.lotId = it.id; d.price = it.lot.outp || (fpOf(it.lot.code) || {}).outp || '';
                box.querySelector('#outLotTxt').textContent = it.lot.n + ' · ' + qty(it.lot.qty, it.lot.unit);
                box.querySelector('#outLotTxt').className = ''; box.querySelector('#outPrice').value = d.price || ''; refreshInfo(); }
            });
          }
        };
        partnerCombo(box.querySelector('#outPartner'), function (it) { box.querySelector('#outPartner').value = it.value; });
        ['#outQty', '#outPrice'].forEach(function (sel) { box.querySelector(sel).addEventListener('input', refreshInfo); });
        var fcb = box.querySelector('#outFree');
        if (fcb) fcb.addEventListener('change', refreshInfo);
        var fwhy = box.querySelector('#outFreeWhy');
        if (fwhy) fwhy.addEventListener('input', refreshInfo);
        box.querySelector('[data-x="cancel"]').onclick = sh.close;
        box.querySelector('[data-x="save"]').onclick = function () {
          if (!d.lotId) { A.toast('로트를 고르세요.', 'err'); return; }
          var dt = box.querySelector('#outDate').value.trim();
          var date = dt ? A.parseSmartDate(dt) : A.today();
          var k = Number(box.querySelector('#outQty').value || 0);
          var price = Number(box.querySelector('#outPrice').value || 0);
          var partner = box.querySelector('#outPartner').value.trim();
          var note = box.querySelector('#outNote').value.trim();
          if (!date) { A.toast('날짜를 확인해 주세요.', 'err'); return; }
          if (!(k > 0)) { A.toast('수량을 입력하세요.', 'err'); return; }
          if (d.dest !== 'site' && !partner) { A.toast('거래처를 입력하세요.', 'err'); return; }
          var site = d.dest === 'site';
          /* v2.3 안전장치 — 0원 판매는 저장을 막고, 무상/샘플 체크 + 사유가 있을 때만 통과 */
          var freeEl = box.querySelector('#outFree');
          var free = !site && !!(freeEl && freeEl.checked);
          var why = ((box.querySelector('#outFreeWhy') || {}).value || '').trim();
          if (!site && !free && !(price > 0)) {
            A.toast('판매단가가 0원이라 저장을 막았습니다. 무상·샘플이면 [무상 / 샘플 출고]를 켜고 사유를 적어 주세요.', 'err', 6500);
            return;
          }
          if (free && !why) { A.toast('무상 / 샘플 사유를 적어 주세요. (비고에 함께 남습니다)', 'err', 5000); return; }
          var salePrice = free ? 0 : price;
          var fullNote = (free ? '[무상/샘플: ' + why + ']' : '') + (note ? (free ? ' ' : '') + note : '');
          var destName = partner || '생산투입';
          var job;
          if (d.kind === 'raw') {
            job = SB.db.apply({
              date: date, type: 'out', wh: d.wh, lot_id: d.lotId, kg: k, dest_type: d.dest,
              dest: destName, note: fullNote, price: site ? 0 : salePrice, amount: site ? 0 : Math.round(k * salePrice)
            }).then(function (log) {
              if (!site && !free && salePrice > 0 && log && log.id) return SB.db.accReflect([{ kind: 'meat', id: log.id }], 'free');
              return null;
            });
          } else {
            job = SB.db.fpApply({
              code: (A.fpLotById(d.lotId) || {}).code, type: 'OUT', qty: k, date: date, price: site ? 0 : salePrice,
              partner: site ? '현장:' + destName : destName, note: fullNote, lotId: d.lotId,
              source: site ? 'site' : 'manual'
            }).then(function (log) {
              if (!site && !free && salePrice > 0 && log && log.id) return SB.db.accReflect([{ kind: 'fp', id: log.id }], 'tax');
              return null;
            });
          }
          job.then(function (r) {
            sh.close();
            var made = r && Number(r.ok) > 0 ? ' · 매출 전표 자동 반영' : '';
            A.toast((site ? '현장투입 ' : (free ? '무상/샘플 출고 ' : '출고 ')) + qty(k, d.kind === 'raw' ? 'kg' : '') + ' 저장' + made, 'ok', 4000);
            A.load({ force: true });
          }, function (e) { A.toast((e && e.message) || '출고하지 못했습니다.', 'err', 6000); });
        };
        refreshInfo();
      }
    });
  }
  function lotText(d) {
    if (!d.lotId) return '로트를 고르세요';
    if (d.kind === 'raw') {
      var l = A.lotById(d.lotId); if (!l) return '로트를 다시 고르세요';
      return l.n + ' · ' + (d.wh === 'C' ? '냉장 ' : '냉동 ') + kgv(d.wh === 'C' ? l.cq : l.fq);
    }
    var fl = A.fpLotById(d.lotId);
    return fl ? fl.n + ' · ' + qty(fl.qty, fl.unit) : '로트를 다시 고르세요';
  }

  /* ------------------------------ ④ 생산완료 ------------------------------ */
  var PROD = null;
  function openProdSheet() {
    PROD = { date: A.today(), code: '', name: '', qty: '', unit: '개', exp: '', memo: '', ins: [], mats: [] };
    /* v2.2 — 오늘 해동한 로트를 투입 후보로 미리 채운다 (kg만 적으면 된다) */
    PROD.ins = todayThawLots();
    if (PROD.ins.length) A.toast('오늘 해동한 로트 ' + PROD.ins.length + '건을 투입 칸에 채웠습니다.', 'ok', 3500);
    prodSheet();
  }
  function todayThawLots() {
    var td = A.today(), seen = {}, out = [];
    (S.ST.logs || []).forEach(function (e) {
      if (e.t !== 'thaw' || e.d !== td || !e.lid) return;
      var l = A.lotById(Number(e.lid));
      if (!l || l.cq <= 0.004 || seen[l.dbid]) return;
      seen[l.dbid] = 1;
      out.push({ lotId: l.dbid, name: l.n, kg: '', price: l.price || 0 });
    });
    return out;
  }
  function prodSheet() {
    var P = PROD;
    var body = '<div class="fgrid">' +
      field('완제품', '<button class="selbtn" type="button" id="pdProdBtn"><span id="pdProdTxt" class="' + (P.code ? '' : 'ph') + '">' + esc(P.name || '품목 검색') + '</span><span class="cv">고르기</span></button>') +
      field('생산일', A.dateInput(P.date, 'pdDate')) +
      field('생산수량', '<input class="inp r" id="pdQty" inputmode="decimal" value="' + esc(P.qty) + '" placeholder="예: 50">') +
      field('단위', '<input class="inp" id="pdUnit" value="' + esc(P.unit) + '">') +
      field('소비기한', A.dateInput(P.exp, 'pdExp')) +
      field('메모', '<input class="inp" id="pdMemo" value="' + esc(P.memo) + '" placeholder="예: 양념목전지">') +
      '</div>' +
      '<div class="sec-t">실제 투입한 원료육' + (P.ins.length ? ' <span class="tiny muted">— 오늘 해동한 로트를 채워 두었습니다. kg만 적으세요.</span>' : '') + '</div><div id="pdIns">' + P.ins.map(prodInHTML).join('') + '</div>' +
      '<button class="btn sm" type="button" id="pdAddIn" style="margin-top:8px">＋ 원료육 추가</button>' +
      /* v2.3 안전장치 — 원료육을 안 쓴 생산은 체크로만 통과된다 */
      '<div style="margin-top:10px;padding:10px 12px;border:1px solid var(--line);border-radius:12px;background:#FCFCFE">' +
      '<label class="row" style="gap:8px;font-size:12.5px;font-weight:600"><input type="checkbox" id="pdNoRaw"> 원료육 미사용 <span class="tiny muted" style="font-weight:400">— 단순 포장 · 재작업 등</span></label>' +
      '<input class="inp" id="pdNoRawWhy" style="margin-top:8px;display:none" placeholder="사유 — 예: 완제품 단순 재포장">' +
      '</div>' +
      '<div class="sec-t">부자재 · 소스 (선택)</div><div id="pdMats">' + P.mats.map(prodMatHTML).join('') + '</div>' +
      '<button class="btn sm" type="button" id="pdAddMat" style="margin-top:8px">＋ 부자재 추가</button>' +
      '<div class="card" style="margin-top:14px;background:#F7F8FC"><div class="card-b">' +
      '<div class="kv"><span>원료육 투입원가</span><b id="pdCostM">0원</b></div>' +
      '<div class="kv"><span>부자재 투입원가</span><b id="pdCostF">0원</b></div>' +
      '<div class="kv"><span>총 투입원가</span><b id="pdCostT">0원</b></div>' +
      '<div class="kv"><span>개당 제조원가</span><b id="pdCostU">-</b></div>' +
      '</div><div id="pdWarn" class="warnline" style="display:none;margin:8px 0 0"></div></div>' +
      '<p class="hint" style="margin:8px 0 0">BOM 없이, 이번에 실제로 넣은 로트와 kg만 적으면 됩니다. ' +
      '저장하면 원료가 차감되고 완제품 로트가 만들어지며, 이 연결이 1클릭 역추적의 근거가 됩니다.</p>';
    A.openSheet({
      title: '생산완료', sub: '실투입 확정 → 완제품 로트 + 제조원가', size: 'wide', body: body,
      footer: '<span class="tiny muted" id="pdSum"></span><div class="spacer"></div>' +
        '<button class="btn ghost" data-x="cancel">취소</button><button class="btn primary" data-x="save">생산완료 저장</button>',
      mount: function (box, sh) {
        function read() {
          P.date = box.querySelector('#pdDate').value;
          P.qty = box.querySelector('#pdQty').value;
          P.unit = box.querySelector('#pdUnit').value;
          P.exp = box.querySelector('#pdExp').value;
          P.memo = box.querySelector('#pdMemo').value;
          box.querySelectorAll('.pd-in').forEach(function (el) {
            var i = Number(el.getAttribute('data-i'));
            if (!P.ins[i]) return;
            el.querySelectorAll('[data-f]').forEach(function (x) { P.ins[i][x.getAttribute('data-f')] = x.value; });
          });
          box.querySelectorAll('.pd-mat').forEach(function (el) {
            var i = Number(el.getAttribute('data-i'));
            if (!P.mats[i]) return;
            el.querySelectorAll('[data-f]').forEach(function (x) { P.mats[i][x.getAttribute('data-f')] = x.value; });
          });
        }
        function calc() {
          read();
          var cm = 0, cf = 0;
          P.ins.forEach(function (x) {
            var l = x.lotId ? A.lotById(x.lotId) : null;
            cm += Number(x.kg || 0) * Number(x.price || (l ? l.price : 0) || 0);
          });
          P.mats.forEach(function (x) {
            var fl = x.lotId ? A.fpLotById(x.lotId) : null;
            cf += Number(x.qty || 0) * Number(x.price || (fl ? fl.inp : 0) || 0);
          });
          var q = Number(P.qty || 0), tot = cm + cf;
          box.querySelector('#pdCostM').textContent = won(cm);
          box.querySelector('#pdCostF').textContent = won(cf);
          box.querySelector('#pdCostT').textContent = won(tot);
          box.querySelector('#pdCostU').textContent = q > 0 && tot > 0 ? won(Math.round(tot / q)) : '-';
          box.querySelector('#pdSum').textContent = q > 0 ? qty(q, P.unit) + ' · ' + won(tot) : '';
          var wr = box.querySelector('#pdWarn');
          if (wr) {
            var noP = [];
            P.ins.forEach(function (x) { var L = x.lotId ? A.lotById(x.lotId) : null; if (L && !(Number(x.price || L.price) > 0)) noP.push(L.n); });
            P.mats.forEach(function (x) { var F = x.lotId ? A.fpLotById(x.lotId) : null; if (F && !(Number(x.price || F.inp) > 0)) noP.push(F.n); });
            if (noP.length) { wr.style.display = 'flex'; wr.innerHTML = '<b>단가 0원</b> ' + esc(noP.slice(0, 2).join(', ')) + ' — 이대로 저장하면 제조원가가 0원이 됩니다. 재고 → 로트 [작업]에서 매입단가를 먼저 넣어 주세요.'; }
            else if (box.querySelector('#pdNoRaw') && box.querySelector('#pdNoRaw').checked) {
              wr.style.display = 'flex';
              wr.innerHTML = '<b>원료육 미사용</b> — 투입 원료육 없이 완제품 재고만 만들어집니다. 단순 포장·재작업이 맞는지 확인하세요.';
            } else wr.style.display = 'none';
          }
          return { cm: cm, cf: cf, tot: tot, q: q };
        }
        function redraw() {
          box.querySelector('#pdIns').innerHTML = P.ins.map(prodInHTML).join('');
          box.querySelector('#pdMats').innerHTML = P.mats.map(prodMatHTML).join('');
          mountRows(); calc();
        }
        function mountRows() {
          box.querySelectorAll('.pd-in').forEach(function (el) {
            var i = Number(el.getAttribute('data-i'));
            el.querySelector('[data-k="pick"]').onclick = function () {
              read();
              A.openPicker({
                title: '투입한 원료육 로트',
                hint: '냉장(해동) 로트를 먼저 보여 줍니다.', items: S.ST.lots.filter(function (l) { return l.fq + l.cq > 0.004; })
                  .sort(function (a, b) { return (b.cq > 0.004 ? 1 : 0) - (a.cq > 0.004 ? 1 : 0); })
                  .map(function (l) {
                    return { id: l.dbid, title: l.n, sub: (l.cq > 0.004 ? '냉장 ' + kgv(l.cq) : '냉동 ' + kgv(l.fq)) + ' · ' + (l.v || '') + ' · ' + A.dShort(l.e), lot: l };
                  }),
                onPick: function (it) {
                  P.ins[i] = { lotId: it.id, name: it.lot.n, kg: P.ins[i].kg || '', price: it.lot.price || 0 };
                  redraw();
                }
              });
            };
            el.querySelector('[data-k="del"]').onclick = function () { read(); P.ins.splice(i, 1); redraw(); };
            el.querySelectorAll('[data-f]').forEach(function (x) { x.addEventListener('input', calc); });
          });
          box.querySelectorAll('.pd-mat').forEach(function (el) {
            var i = Number(el.getAttribute('data-i'));
            el.querySelector('[data-k="pick"]').onclick = function () {
              read();
              A.openPicker({
                title: '투입한 부자재 · 소스', items: S.FP.fpLots.filter(function (l) { return l.qty > 0.0005; }).map(function (l) {
                  return { id: l.id, title: l.n, sub: qty(l.qty, l.unit) + ' · ' + (l.sup || ''), lot: l };
                }),
                onPick: function (it) { P.mats[i] = { lotId: it.id, name: it.lot.n, unit: it.lot.unit, qty: P.mats[i].qty || '', price: it.lot.inp || 0 }; redraw(); }
              });
            };
            el.querySelector('[data-k="del"]').onclick = function () { read(); P.mats.splice(i, 1); redraw(); };
            el.querySelectorAll('[data-f]').forEach(function (x) { x.addEventListener('input', calc); });
          });
          A.bindDates(box);
        }
        box.querySelector('#pdProdBtn').onclick = function () {
          read();
          A.openPicker({
            title: '생산할 완제품', items: S.FP.fps.filter(function (p) { return p.active !== false; }).map(function (p) {
              return { id: p.code, title: p.n, sub: p.code + (p.spec ? ' · ' + p.spec : ''), p: p };
            }),
            ph: '품명 · 코드', onPick: function (it) {
              P.code = it.p.code; P.name = it.p.n; P.unit = it.p.unit || '개';
              if (!P.exp) P.exp = '';
              box.querySelector('#pdProdTxt').textContent = it.p.n;
              box.querySelector('#pdProdTxt').className = '';
              box.querySelector('#pdUnit').value = P.unit;
            }
          });
        };
        box.querySelector('#pdAddIn').onclick = function () { read(); P.ins.push({ lotId: null, name: '', kg: '', price: 0 }); redraw(); };
        var noRawCb = box.querySelector('#pdNoRaw'), noRawWhyEl = box.querySelector('#pdNoRawWhy');
        if (noRawCb) noRawCb.addEventListener('change', function () {
          if (noRawWhyEl) noRawWhyEl.style.display = noRawCb.checked ? 'block' : 'none';
          var wr = box.querySelector('#pdWarn');
          if (noRawCb.checked && wr) {
            wr.style.display = 'flex';
            wr.innerHTML = '<b>원료육 미사용</b> — 투입 원료육 없이 완제품 재고만 만들어집니다. 단순 포장·재작업이 맞는지 확인하세요.';
          } else { calc(); }
        });
        box.querySelector('#pdAddMat').onclick = function () { read(); P.mats.push({ lotId: null, name: '', qty: '', price: 0 }); redraw(); };
        ['#pdQty'].forEach(function (s) { box.querySelector(s).addEventListener('input', calc); });
        box.querySelector('[data-x="cancel"]').onclick = sh.close;
        box.querySelector('[data-x="save"]').onclick = function () {
          read();
          var date = P.date ? A.parseSmartDate(P.date) : A.today();
          var exp = P.exp ? A.parseSmartDate(P.exp) : '';
          var q = Number(P.qty || 0);
          if (!P.code) { A.toast('생산할 완제품을 고르세요.', 'err'); return; }
          if (!date) { A.toast('생산일을 확인해 주세요.', 'err'); return; }
          if (exp === null) { A.toast('소비기한을 확인해 주세요.', 'err'); return; }
          if (!(q > 0)) { A.toast('생산수량을 입력하세요.', 'err'); return; }
          var noRaw = !!(box.querySelector('#pdNoRaw') && box.querySelector('#pdNoRaw').checked);
          var noRawWhy = ((box.querySelector('#pdNoRawWhy') || {}).value || '').trim();
          var ins = P.ins.filter(function (x) { return x.lotId && Number(x.kg) > 0; });
          if (!noRaw && !ins.length) {
            A.toast('투입한 원료육 로트와 kg를 최소 한 줄 적어 주세요. 원료육을 쓰지 않은 생산이면 [원료육 미사용]을 켜세요.', 'err', 6500);
            return;
          }
          var mats = P.mats.filter(function (x) { return x.lotId && Number(x.qty) > 0; });
          var c = calc();
          saveProd(sh, {
            code: P.code, name: P.name, date: date, exp: exp || null, qty: q, unit: P.unit || '개',
            memo: P.memo, noRaw: noRaw, noRawWhy: noRawWhy, ins: ins, mats: mats, cost: c.tot, unitCost: Math.round(c.tot / q)
          }, box);
        };
        mountRows(); calc();
      }
    });
  }
  function prodInHTML(x, i) {
    i = typeof i === 'number' ? i : 0;
    var l = x.lotId ? A.lotById(x.lotId) : null;
    return '<div class="pd-in" data-i="' + i + '" style="display:flex;gap:8px;align-items:flex-end;margin-top:8px">' +
      '<div class="field" style="flex:1;min-width:0"><span>로트</span>' +
      '<button class="selbtn" type="button" data-k="pick"><span class="' + (l ? '' : 'ph') + '" style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' +
      esc(l ? l.n + ' · ' + (l.cq > 0.004 ? '냉장' : '냉동') + ' ' + kgv(l.cq > 0.004 ? l.cq : l.fq) : '로트 고르기') + '</span><span class="cv">바꾸기</span></button></div>' +
      '<div class="field" style="width:96px"><span>kg</span><input class="inp r" data-f="kg" inputmode="decimal" value="' + esc(x.kg || '') + '"></div>' +
      '<div class="field" style="width:106px"><span>단가/kg</span><input class="inp r" data-f="price" inputmode="numeric" value="' + esc(x.price || '') + '"></div>' +
      '<button class="btn sm ghost" type="button" data-k="del" style="height:40px">×</button></div>';
  }
  function prodMatHTML(x, i) {
    i = typeof i === 'number' ? i : 0;
    var l = x.lotId ? A.fpLotById(x.lotId) : null;
    return '<div class="pd-mat" data-i="' + i + '" style="display:flex;gap:8px;align-items:flex-end;margin-top:8px">' +
      '<div class="field" style="flex:1;min-width:0"><span>품목</span>' +
      '<button class="selbtn" type="button" data-k="pick"><span class="' + (l ? '' : 'ph') + '" style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' +
      esc(l ? l.n + ' · ' + qty(l.qty, l.unit) : '부자재 고르기') + '</span><span class="cv">바꾸기</span></button></div>' +
      '<div class="field" style="width:100px"><span>수량</span><input class="inp r" data-f="qty" inputmode="decimal" value="' + esc(x.qty || '') + '"></div>' +
      '<button class="btn sm ghost" type="button" data-k="del" style="height:40px">×</button></div>';
  }
  function saveProd(sh, P, box) {
    var btn = box.querySelector('[data-x="save"]'); btn.disabled = true;
    var block = { b: [], d: P.date, n: P.memo || '' };
    var noRawTag = P.noRaw ? ('[원료육 미사용' + (P.noRawWhy ? ': ' + P.noRawWhy : '') + ']') : '';
    P.ins.forEach(function (x) { block.b.push({ t: 'm', l: x.lotId, k: Number(x.kg), p: Number(x.price || (A.lotById(x.lotId) || {}).price || 0), n: x.name }); });
    P.mats.forEach(function (x) { block.b.push({ t: 'f', l: x.lotId, q: Number(x.qty), p: Number(x.price || 0), n: x.name }); });
    var memoFull = [P.memo || '', noRawTag].filter(Boolean).join(' ');
    var prLog = null, made = [];
    function undoAll() {
      var jobs = [];
      made.slice().reverse().forEach(function (m) {
        if (m.kind === 'fp') jobs.push(SB.db.fpUndo(m.id));
        else jobs.push(SB.db.undo(m.id));
      });
      if (prLog && prLog.id) jobs.push(SB.db.fpUndo(prLog.id));
      return Promise.all(jobs.map(function (p) { return p.then(null, function () { }); }));
    }
    SB.db.fpApply({
      code: P.code, type: 'IN', qty: P.qty, date: P.date, price: P.unitCost,
      expiry: P.exp, partner: '자체생산', note: A.prNote(block, memoFull), source: 'prod', inDate: P.date
    }).then(function (log) {
      prLog = log;
      var i = 0;
      function next() {
        if (i >= P.ins.length) return Promise.resolve();
        var x = P.ins[i++], l = A.lotById(x.lotId);
        var wh = (l.cq > 0.004 && l.cq >= Number(x.kg) - 0.001) ? 'C' : (l.fq >= Number(x.kg) - 0.001 ? 'F' : (l.cq > 0.004 ? 'C' : 'F'));
        return SB.db.apply({
          date: P.date, type: 'out', wh: wh, lot_id: x.lotId, kg: Number(x.kg),
          dest_type: 'site', dest: P.name + ' 생산투입', note: '생산투입',
          price: 0, amount: 0
        }).then(function (r) { if (r && r.id) made.push({ kind: 'meat', id: r.id }); return next(); });
      }
      return next();
    }).then(function () {
      var i = 0;
      function nextM() {
        if (i >= P.mats.length) return Promise.resolve();
        var x = P.mats[i++], fl = A.fpLotById(x.lotId);
        return SB.db.fpApply({
          code: fl ? fl.code : '', type: 'OUT', qty: Number(x.qty), date: P.date, price: 0,
          partner: '현장:' + P.name, note: '생산투입', lotId: x.lotId, source: 'site'
        }).then(function (r) { if (r && r.id) made.push({ kind: 'fp', id: r.id }); return nextM(); });
      }
      return nextM();
    }).then(function () {
      sh.close();
      A.toast('생산완료 — ' + qty(P.qty, P.unit) + ' · 제조원가 ' + won(P.unitCost) + '/' + P.unit, 'ok', 4500);
      A.load({ force: true }).then(function () { setTimeout(function () { A.go('track', 'fp:' + (prLog && prLog.lot_id ? prLog.lot_id : '')); }, 400); });
    }, function (e) {
      btn.disabled = false;
      undoAll().then(function () {
        A.toast('생산완료를 저장하지 못해 되돌렸습니다. ' + ((e && e.message) || ''), 'err', 7000);
        A.load({ force: true });
      });
    });
  }

  /* ============================== 엑셀 가져오기 ============================== */
  var XLS = { rows: [], name: '' };
  A.VIEWS.excel = function () {
    var h = '<div class="card"><div class="card-b">' +
      '<p class="hint" style="margin:0 0 12px">입고 명세 엑셀(.xlsx · .xls · .csv)을 올리면 아래에서 확인한 뒤 한 번에 입고합니다. ' +
      '열 이름은 <b>품명 · 중량 · 입고일 · 소비기한 · 업체 · 단가 · 브랜드 · 원산지</b>를 알아서 찾습니다. ' +
      '구분(원료육·완제품·부자재) 열이 있으면 그대로 나눠 저장합니다.</p>' +
      '<div class="row" style="flex-wrap:wrap;gap:8px">' +
      '<label class="btn primary" style="display:inline-flex"><input type="file" id="xlsFile" accept=".xlsx,.xls,.csv,.txt" style="display:none">엑셀 파일 고르기</label>' +
      '<button class="btn" type="button" data-act="xlTemplate">양식 받기 (.xlsx)</button>' +
      '</div>' +
      '<span id="xlsName" class="tiny muted" style="margin-left:10px"></span>' +
      '<div id="xlsPrev" style="margin-top:14px"></div></div></div>' +
      '<div class="card" style="margin-top:12px"><div class="card-h"><h2>양식</h2></div><div class="card-b">' +
      '<div class="tbl-wrap"><table class="tbl"><thead><tr><th>구분</th><th>품명</th><th>중량</th><th>입고일</th><th>소비기한</th><th>업체</th><th>단가</th><th>브랜드</th><th>원산지</th></tr></thead>' +
      '<tbody><tr class="data"><td>원료육</td><td>알전각</td><td>963.14</td><td>26/11/24</td><td>2028-09-24</td><td>선우프레시</td><td>10500</td><td>에이엠에이치</td><td>호주</td></tr></tbody></table></div>' +
      '<p class="hint" style="margin:10px 0 0">[양식 받기]로 받은 13열(구분·품목코드·세부분류·보관위치 포함)과 ' +
      '사방넷 8열(매입처·출고상품코드·출고상품명·수량·제조일자·기한·로케이션·입고메모)을 모두 읽습니다.</p>' +
      '</div></div>';
    return h;
  };
  A.VIEWS['excel:bind'] = function (host) {
    var f = host.querySelector('#xlsFile'); if (!f) return;
    f.addEventListener('change', function () {
      var file = f.files && f.files[0]; if (!file) return;
      host.querySelector('#xlsName').textContent = file.name + ' · ' + Math.round(file.size / 1024) + 'KB';
      var rd = new FileReader();
      rd.onload = function () {
        var got = readAnyRows(new Uint8Array(rd.result), file.name);
        if (got.error) { A.toast(got.error, 'err', 8000); return; }
        var rows = got.rows;
        var parsed = parseInbound(rows);
        XLS.rows = parsed.rows;
        host.querySelector('#xlsPrev').innerHTML = previewHTML(parsed);
      };
      rd.readAsArrayBuffer(file);
    });
  };
  var IN_HEAD = {
    name: ['품명', '품목명', '제품명', '상품명', '출고상품명', 'name'],
    qty: ['중량', '수량', 'kg', '입고중량', '수량중량', '중량수량', 'qty'],
    ind: ['입고일', '입고일자', '날짜', '일자', '제조일자', '출고일'],
    expiry: ['소비기한', '유통기한', '기한', '소비기한일', 'expiry'],
    vendor: ['업체', '거래처', '매입처', '업체명', 'vendor'],
    price: ['단가', '매입단가', '원가', '입고단가', 'price'],
    brand: ['브랜드', 'brand'],
    origin: ['원산지', 'origin'],
    wh: ['보관', '창고', '보관방법', '보관위치', '로케이션', '창고명'],
    unit: ['단위', 'unit'],
    note: ['비고', '메모', '입고메모', 'note'],
    kind: ['구분', '품목구분', '종류', '입고구분'],
    code: ['품목코드', '상품코드', '출고상품코드', 'code'],
    meat: ['세부분류', '육류', '소분류', '품목분류']
  };
  /* 파일 그대로 받아 줄로 만든다 — xlsx · csv · 탭 · .xls(HTML/텍스트로 저장된 것) */
  function readAnyRows(bytes, name) {
    if (!bytes || !bytes.length) return { rows: [], error: '빈 파일입니다.' };
    var isZip = bytes[0] === 0x50 && bytes[1] === 0x4B;
    var isOle = bytes[0] === 0xD0 && bytes[1] === 0xCF && bytes[2] === 0x11 && bytes[3] === 0xE0;
    if (isZip) {
      try { return { rows: ERP.xlsxRows(bytes), error: '' }; }
      catch (e) { return { rows: [], error: '엑셀(.xlsx)을 읽지 못했습니다: ' + (e.message || '') }; }
    }
    if (isOle) {
      return { rows: [], error: '예전 .xls(97~2003) 형식은 읽지 못합니다. 엑셀에서 [다른 이름으로 저장 → Excel 통합 문서(.xlsx)]로 저장한 뒤 올려 주세요.' };
    }
    var text = '';
    try { text = new TextDecoder('utf-8').decode(bytes); }
    catch (e) { text = ''; }
    if (!text || /\uFFFD\uFFFD/.test(text.slice(0, 40))) {
      try { text = new TextDecoder('euc-kr').decode(bytes); } catch (e2) { }
    }
    if (/<\s*table/i.test(text)) return { rows: htmlRows(text), error: '' };
    if (/<\s*html/i.test(text)) {
      return { rows: [], error: '이 파일은 표가 없는 웹 문서입니다. 엑셀에서 .xlsx로 저장해 주세요.' };
    }
    return { rows: ERP.csvRows(text), error: '' };
  }
  /* 예전 시스템이 .xls로 내보낸 HTML 표 */
  function htmlRows(text) {
    var out = [], rows = String(text).split(/<\s*\/\s*tr\s*>/i);
    function txt(s) {
      return String(s).replace(/<[^>]*>/g, '').replace(/&nbsp;/gi, ' ').replace(/&amp;/gi, '&')
        .replace(/&lt;/gi, '<').replace(/&gt;/gi, '>').replace(/&quot;/gi, '"').replace(/&#39;/g, "'")
        .replace(/\s+/g, ' ').replace(/^\s+|\s+$/g, '');
    }
    for (var i = 0; i < rows.length; i++) {
      var cells = [], re = /<\s*(td|th)[^>]*>([\s\S]*?)<\s*\/\s*\1\s*>/gi, m;
      while ((m = re.exec(rows[i]))) cells.push(txt(m[2]));
      if (cells.length) out.push(cells);
    }
    return out;
  }
  function normH(v) { return String(v == null ? '' : v).replace(/[\s()\[\]/*\-_]/g, '').toLowerCase(); }
  function parseInbound(rows) {
    if (!rows || !rows.length) return { rows: [], error: '읽을 줄이 없습니다.' };
    var head = -1, map = {}, i, j, k;
    for (i = 0; i < Math.min(12, rows.length); i++) {
      var m = {}, hit = 0;
      for (j = 0; j < (rows[i] || []).length; j++) {
        var h = normH(rows[i][j]);
        for (k in IN_HEAD) {
          if (m[k] !== undefined) continue;
          if (IN_HEAD[k].some(function (x) { return normH(x) === h; })) { m[k] = j; hit++; break; }
        }
      }
      if (m.name !== undefined && m.qty !== undefined && hit >= 2) { head = i; map = m; break; }
    }
    if (head < 0) return { rows: [], error: '머리글(품명 · 중량)을 찾지 못했습니다. [양식 받기]로 받은 양식을 그대로 쓰시면 됩니다.' };
    var out = [];
    for (i = head + 1; i < rows.length; i++) {
      var r = rows[i] || [];
      var name = String(r[map.name] == null ? '' : r[map.name]).trim();
      var q = ERP.toNum(r[map.qty]);
      if (!name || !(q > 0)) continue;
      if (/^\(?예시\)?/.test(name)) continue;   /* 양식의 예시 줄 */
      if (/^\(예시\)/.test(String(r[map.note] == null ? '' : r[map.note]).trim())) continue;
      var kindTxt = String(r[map.kind] == null ? '' : r[map.kind]).trim();
      out.push({
        name: name, kg: q,
        kind: /완제|제품/.test(kindTxt) && !/원료/.test(kindTxt) ? 'fg' : (/부자재|부재료|소스|향신료|야채|기타|상품/.test(kindTxt) ? 'mat' : 'raw'),
        code: String(r[map.code] == null ? '' : r[map.code]).trim(),
        meat: String(r[map.meat] == null ? '' : r[map.meat]).trim(),
        ind: A.parseSmartDate(ERP.toDateStr(r[map.ind]) || r[map.ind]) || A.today(),
        exp: A.parseSmartDate(ERP.toDateStr(r[map.expiry]) || r[map.expiry]) || '',
        vendor: String(r[map.vendor] == null ? '' : r[map.vendor]).trim(),
        price: ERP.toNum(r[map.price]),
        brand: String(r[map.brand] == null ? '' : r[map.brand]).trim(),
        origin: String(r[map.origin] == null ? '' : r[map.origin]).trim(),
        wh: /냉장|C/i.test(String(r[map.wh] || '')) ? 'C' : (/실온|상온|R$/i.test(String(r[map.wh] || '')) ? 'R' : 'F'),
        unit: String(r[map.unit] == null ? '' : r[map.unit]).trim() || 'kg',
        note: String(r[map.note] == null ? '' : r[map.note]).trim()
      });
    }
    return { rows: out, error: out.length ? '' : '올릴 줄이 없습니다.' };
  }
  function previewHTML(p) {
    if (p.error) return '<div class="warnline red">' + esc(p.error) + '</div>';
    var h = '<div class="stat-line"><span>읽은 줄 <b>' + p.rows.length + '</b></span><span>총 중량 <b>' +
      kgv(p.rows.reduce(function (a, r) { return a + r.kg; }, 0)) + '</b></span><span>금액 <b>' +
      won(p.rows.reduce(function (a, r) { return a + r.kg * r.price; }, 0)) + '</b></span></div>';
    h += '<div class="prev-wrap"><table><thead><tr><th>구분</th><th>품명</th><th>중량</th><th>입고일</th><th>소비기한</th><th>업체</th><th>단가</th><th>브랜드</th><th>원산지</th><th>보관</th></tr></thead><tbody>';
    p.rows.forEach(function (r) {
      var bad = !r.exp;
      h += '<tr><td>' + (r.kind === 'fg' ? '완제품' : (r.kind === 'mat' ? '부자재' : '원료육')) + '</td>' +
        '<td>' + esc(r.name) + (r.code ? ' <span class="tiny muted">' + esc(r.code) + '</span>' : '') + '</td><td>' + nf(r.kg, 2) + '</td><td>' + esc(r.ind) + '</td>' +
        '<td class="' + (bad ? 'bad' : '') + '">' + esc(r.exp || '없음') + '</td><td>' + esc(r.vendor) + '</td>' +
        '<td>' + nf(r.price) + '</td><td>' + esc(r.brand) + '</td><td>' + esc(r.origin) + '</td><td>' +
        (r.kind === 'raw' ? (r.wh === 'F' ? '냉동' : '냉장') : '실온') + '</td></tr>';
    });
    h += '</tbody></table></div>';
    h += '<div class="row" style="margin-top:12px"><button class="btn primary" data-act="xlsSave">' + p.rows.length + '줄 입고 저장</button>' +
      '<span class="tiny muted">원료육에 소비기한이 없는 줄은 저장하지 않습니다.</span></div>';
    return h;
  }
  A.act('xlsSave', function () {
    var rows = XLS.rows.filter(function (r) { return r.kind !== 'raw' || r.exp; });
    if (!rows.length) { A.toast('저장할 줄이 없습니다.', 'err'); return; }
    var rawN = rows.filter(function (r) { return r.kind === 'raw'; }).length;
    A.confirmBox(rows.length + '줄을 입고할까요?<br><span class="tiny muted">원료육 ' + rawN + '줄 · 완제품·부자재 ' + (rows.length - rawN) + '줄 · 매입 전표는 단가가 있는 줄만 자동으로 생깁니다.</span>', '입고 저장', function () {
      runXlsSave(rows, 0, { free: [], tax: [] }, 0);
    });
  });
  function runXlsSave(rows, i, links, done) {
    if (i >= rows.length) {
      var jobs = [];
      if (links.free.length) jobs.push(SB.db.accReflect(links.free, 'free'));
      if (links.tax.length) jobs.push(SB.db.accReflect(links.tax, 'tax'));
      Promise.all(jobs).then(function () { }, function () { }).then(function () {
        A.toast(done + '줄 입고 완료', 'ok');
        XLS.rows = []; A.load({ force: true }); A.go('stock', 'raw');
      });
      return;
    }
    var r = rows[i];
    if (r.kind === 'raw') {
      SB.db.apply({
        date: r.ind || A.today(), type: 'in', wh: r.wh || 'F', name: r.name, kg: r.kg, vendor: r.vendor,
        in_date: r.ind || A.today(), exp_date: r.exp, meat: r.meat || '', origin: r.origin, brand: r.brand,
        price: r.price, major: '원료육', note: r.note
      }).then(function (log) {
        if (r.price > 0 && log && log.id) links.free.push({ kind: 'meat', id: log.id });
        runXlsSave(rows, i + 1, links, done + 1);
      }, function (e) {
        A.toast(i + 1 + '번째 줄 실패: ' + r.name + ' — ' + ((e && e.message) || ''), 'err', 6000);
        runXlsSave(rows, i + 1, links, done);
      });
      return;
    }
    /* 완제품 · 부자재 */
    var p = r.code ? fpOf(r.code) : S.FP.fps.filter(function (x) { return x.n === r.name; })[0];
    var ensure = p ? Promise.resolve(p) : SB.db.fpProductSave({
      code: ERP.fpNextCode(S.FP.fps), cat: (r.kind === 'fg' ? '완제품' : '부자재'), name: r.name,
      spec: '', unit: r.unit || '개', inp: r.price, outp: 0
    }).then(function (res) {
      return { code: (res && res.code) || ERP.fpNextCode(S.FP.fps), n: r.name, unit: r.unit || '개', cat: r.kind === 'fg' ? '완제품' : '부자재' };
    });
    ensure.then(function (prod) {
      return SB.db.fpApply({
        code: prod.code, type: 'IN', qty: r.kg, date: r.ind || A.today(), price: r.price || null,
        expiry: r.exp || null, partner: r.vendor, note: r.note, source: 'buy', inDate: r.ind || A.today()
      });
    }).then(function (log) {
      if (r.price > 0 && log && log.id) links.tax.push({ kind: 'fp', id: log.id });
      runXlsSave(rows, i + 1, links, done + 1);
    }, function (e) {
      A.toast(i + 1 + '번째 줄 실패: ' + r.name + ' — ' + ((e && e.message) || ''), 'err', 6000);
      runXlsSave(rows, i + 1, links, done);
    });
  }
})();
