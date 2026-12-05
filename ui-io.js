/* ============================================================================
   미르스타푸드 ERP v2.5 · 재고 화면 + 세 가지 입력
   ----------------------------------------------------------------------------
   실무자가 직접 하는 일은 세 가지뿐이다.
     ① 입고(원료육 · 완제품)   ② 해동 · 이동(재냉동)   ③ 출고(판매 / 현장투입)
   완제품 입고 때 투입 원료육을 고르면(선택·복수·기본 비움) 그 로트의 계보가
   LOT 역추적으로 이어진다. 나머지(매입·매출·미수금·미지급금·제조원가·재고)는
   저장되는 순간 자동으로 계산된다.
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
      /* v3.5.5 — 미사용 거래처는 입고·출고 거래처 검색에서 뺀다(지난 이력은 그대로) */
      if (A.partnerOff && A.partnerOff(p.no || p.noFmt || p.n)) continue;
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
  /* v3.0 — 4대 분류(원료육 · 완제품 · 부재료 · 부자재)만. 단가·금액·역추적 없음. */
  function stockFilters() { return S.stk = S.stk || { q: '', wh: 'all', zero: false, grp: 'all', exp: '', src: 'all' }; }
  /* v3.3 — 검색 조건(필터)이 보는 값. 로트·완제품 로트를 같은 모양으로 만든다 */
  function whArr(l) {
    var a = [];
    if (l.fq > 0.004) a.push('냉동');
    if (l.cq > 0.004) a.push('냉장');
    return a;
  }
  function lotDoc(l) {
    return { n: l.n, mt: l.mt, o: l.o, v: l.v, b: l.b, wh: whArr(l),
      status: (l.fq + l.cq) > 0.004 ? '재고 있음' : '재고 없음', code: '' };
  }
  function fpDoc(l, p) {
    return { n: l.n, mt: '', o: '', v: l.sup || '', b: '', wh: [],
      status: (p && p.active === false) ? '미사용' : (l.qty > 0.0005 ? '재고 있음' : '재고 없음'), code: l.code };
  }
  var STK_TABS = { all: '전체', raw: '원료육', fg: '완제품', mat: '부재료', sub: '부자재·기타' };
  var FP_GROUP_LABEL = { fg: '완제품', mat: '부재료', sub: '부자재·기타' };
  /* 완제품 재고 — 자체생산 / 사입상품 가르기. 품목의 입고 줄에 남은 흔적으로 판단한다 */
  var FP_SRC = [['all', '전체'], ['made', '자체생산'], ['buy', '사입상품']];
  function fpSrcMap() {
    var m = {};
    S.FP.fpLogs.forEach(function (g) {
      if (!g || g.t !== 'IN' || g.undone) return;
      if (ERP.selfMadeLog(g)) m[g.code] = 'made';
      else if (!m[g.code]) m[g.code] = 'buy';
    });
    return m;
  }
  A.fpSrcMap = fpSrcMap;

  A.VIEWS.stock = function (q) {
    var F = stockFilters();
    var tab = STK_TABS[q] ? q : 'all';
    F.tab = tab;
    var h = '<div class="toolbar">' +
      (tab === 'raw' ? '<button class="btn sm primary" type="button" data-act="io" data-v="thaw">＋ 해동 · 이동</button>' : '') +
      '<div class="search"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/></svg>' +
      '<input type="text" id="stkQ" value="' + esc(F.q) + '" placeholder="품명 · 업체 · 브랜드"></div>' +
      A.fBar('stock') +
      (tab === 'fg' ? '<span class="tiny muted">구분</span><div class="chips">' + FP_SRC.map(function (x) {
        return '<button class="chip soft' + (F.src === x[0] ? ' on' : '') + '" data-act="stkSrc" data-v="' + x[0] + '">' + x[1] + '</button>';
      }).join('') + '</div>' : '') +
      (tab === 'raw' ? '<div class="chips">' +
        ['all', 'F', 'C'].map(function (w) {
          return '<button class="chip soft' + (F.wh === w ? ' on' : '') + '" data-act="stkWh" data-v="' + w + '">' + (w === 'all' ? '전체' : (w === 'F' ? '냉동' : '냉장')) + '</button>';
        }).join('') + '</div>' : '') +
      '<div class="spacer"></div>' +
      (A.isMobile() ? '' : A.colBtn(tab === 'raw' ? 'stkRaw' : (tab === 'all' ? 'stkAll' : 'stkFp'))) +
      '<button class="btn sm ghost" data-act="csv" data-v="' + (tab === 'raw' ? 'stockRaw' : (tab === 'all' ? 'stockAll' : 'stockFp')) + '">CSV</button>' +
      '<button class="chip soft' + (F.zero ? ' on' : '') + '" data-act="stkZero" data-v="1">재고 0 포함</button>' +
      '</div>';

    if (tab === 'raw') h += rawStockBody(F);
    else if (tab === 'all') h += allStockBody(F);
    else h += fpGroupBody(F, tab);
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
  function A_kpi(l, v, s) {
    return '<div class="kpi"><div class="k-lbl">' + esc(l) + '</div>' +
      '<div class="k-val">' + v + '</div><div class="k-sub">' + esc(s || '') + '</div></div>';
  }
  function actBtns(l) {
    return '<span class="tacts">' +
      '<button type="button" class="tact" data-act="outSheet" data-v="' + l.dbid + '">출고</button>' +
      '<button type="button" class="tact" data-act="thawSheet" data-v="' + l.dbid + '">이동</button>' +
      '<button type="button" class="tact" data-act="lotSheet" data-v="' + l.dbid + '">수정</button></span>';
  }

  /* ------------------------------ 원료육 ------------------------------ */
  function rawStockBody(F) {
    var items = {}, order = [], totalF = 0, totalC = 0, lots = 0;
    S.ST.lots.forEach(function (l) {
      var q = l.fq + l.cq;
      if (q <= 0.004 && !F.zero) return;
      if (F.wh === 'F' && l.fq <= 0.004 && !F.zero) return;
      if (F.wh === 'C' && l.cq <= 0.004 && !F.zero) return;
      if (F.exp && (!l.e || A.daysBetween(l.e, A.today()) > Number(F.exp))) return;
      if (!matchQ(l.n + ' ' + l.v + ' ' + l.b + ' ' + l.o + ' ' + l.mt, F.q)) return;
      if (!A.fMatch(F.fl, lotDoc(l))) return;
      totalF += l.fq; totalC += l.cq; lots++;
      if (!items[l.n]) { items[l.n] = { n: l.n, lots: [], q: 0 }; order.push(l.n); }
      items[l.n].lots.push(l); items[l.n].q += q;
    });
    order.sort(function (a, b) { return items[b].q - items[a].q; });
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
      var hm = '<div class="kpis k3" style="margin-bottom:12px">' +
        A_kpi('냉동', kgv(totalF), lots + '로트') + A_kpi('냉장', kgv(totalC), '') + A_kpi('품목', order.length + '개', '') + '</div>';
      hm += '<div class="chips" style="margin:0 0 10px">' +
        [['q', '재고 많은 순'], ['e', '소비기한 임박'], ['i', '최근 입고'], ['n', '품명']].map(function (x) {
          return '<button class="chip soft' + ((S.msort || 'q') === x[0] ? ' on' : '') + '" data-act="stkMsort" data-v="' + x[0] + '">' + x[1] + '</button>';
        }).join('') + '</div>';
      if (!order.length) return hm + '<div class="empty"><b>조건에 맞는 재고가 없습니다</b>검색어나 필터를 바꿔 보세요.</div>';
      msList().forEach(function (n) {
        hm += '<div class="mband"><b>' + esc(n) + '</b><span>' + items[n].lots.length + '로트</span><span class="sp">' + kgv(items[n].q) + '</span></div>';
        hm += '<div class="mlist" style="margin:6px 0 12px">';
        items[n].lots.slice().sort(function (a, b) {
          if ((S.msort || 'q') === 'e') { var ae = a.e || '9999', be = b.e || '9999'; if (ae !== be) return ae < be ? -1 : 1; }
          if ((S.msort || 'q') === 'i') { var ai = a.i || '', bi = b.i || ''; if (ai !== bi) return ai > bi ? -1 : 1; }
          return (b.fq + b.cq) - (a.fq + a.cq);
        }).forEach(function (l) {
          hm += '<div class="mcard">' +
            '<div class="mc-h"><span class="mc-n">' + esc(l.v || l.b || '업체 미입력') + '</span>' +
            '<span class="mc-r">' + (l.fq > 0.004 ? kgv(l.fq) : '') + (l.cq > 0.004 ? (l.fq > 0.004 ? ' / ' : '') + kgv(l.cq) : '') + '</span></div>' +
            '<div class="mc-m"><span>' + (l.fq > 0.004 ? '냉동' : '냉장') + '</span><span>입고 ' + A.dShort2(l.i) + '</span>' +
            '<span>기한 ' + A.dShort2(l.e) + ' · ' + dday(l.e) + '</span></div>' +
            '<div class="mc-a"><button class="btn sm" data-act="outSheet" data-v="' + l.dbid + '">출고</button>' +
            '<button class="btn sm" data-act="thawSheet" data-v="' + l.dbid + '">이동</button>' +
            '<button class="btn sm ghost" data-act="lotSheet" data-v="' + l.dbid + '">수정</button></div></div>';
        });
        hm += '</div>';
      });
      return hm;
    }
    var cols = [
      { k: 'mt', t: '육류', w: 62 },
      { k: 'o', t: '원산지', w: 78 },
      { k: 'v', t: '업체', w: 128 },
      { k: 'b', t: '브랜드', w: 160 },
      { k: 'i', t: '입고일', w: 80, html: function (r) { return A.dShort2(r.i); } },
      { k: 'e', t: '소비기한', w: 150, html: function (r) { return '<span style="white-space:nowrap">' + A.dShort2(r.e) + ' ' + dday(r.e) + '</span>'; } },
      { k: '_q', t: '재고', w: 140, r: true, sortVal: function (r) { return r.fq + r.cq; }, html: function (r) {
        return (r.fq > 0.004 ? '<span>' + kgv(r.fq) + '</span>' : '') +
          (r.cq > 0.004 ? '<span class="muted" style="font-size:11.5px"> 냉장 ' + kgv(r.cq) + '</span>' : '');
      } },
      { k: '_act', t: '작업', w: 152, c: true, sort: false, html: function (r) { return actBtns(r); } }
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
        '<span class="b-tot">' + kgv(g.q) + '</span></div>' });
      g.lots.sort(function (a, b) {
        if (so.k) { var av = lotVal(a, so.k), bv = lotVal(b, so.k); if (av !== bv) return (av < bv ? -1 : 1) * so.dir; }
        var ae = a.e || '9999', be = b.e || '9999'; return ae < be ? -1 : 1;
      });
      g.lots.forEach(function (l) {
        rows.push({ mt: l.mt, o: l.o, v: l.v, b: l.b, i: l.i, e: l.e, fq: l.fq, cq: l.cq, dbid: l.dbid, _cls: 'data', _id: l.dbid });
      });
    });
    A.csvJobsCurrent.stockRaw = function () {
      var out = [['품명', '육류', '원산지', '업체', '브랜드', '입고일', '소비기한', '냉동(kg)', '냉장(kg)']];
      order.forEach(function (n) {
        items[n].lots.forEach(function (l) { out.push([l.n, l.mt, l.o, l.v, l.b, l.i, l.e, l.fq, l.cq]); });
      });
      return { rows: out, name: '원료육_재고_' + A.today().replace(/-/g, '') };
    };
    return '<div class="kpis k4" style="margin-bottom:12px">' +
      A_kpi('냉동고 총재고', kgv(totalF), '') + A_kpi('냉장고 총재고', kgv(totalC), '') +
      A_kpi('보관 중 로트', nf(lots) + '개', '') + A_kpi('품목', nf(order.length) + '개', '') + '</div>' +
      '<div class="card"><div class="card-b flush">' +
      A.tableHTML(cols, rows, { key: 'stkRaw', emptyTitle: '조건에 맞는 재고가 없습니다', empty: '검색어나 필터를 바꿔 보세요.',
        onRow: function (r) { if (r.dbid) lotSheet(Number(r.dbid)); } }) +
      '</div></div>' +
      '<p class="hint" style="margin-top:8px">로트 줄의 [출고] · [이동] · [수정]으로 바로 작업합니다. 품명을 누르면 로트 상세가 열립니다.</p>';
  }
  A.act('stkSrc', function (v) { stockFilters().src = v || 'all'; A.render(); });
  A.act('stkMsort', function (v) { S.msort = v; A.render(); });

  /* ------------------------------ 완제품 · 부재료 · 부자재 ------------------------------ */
  function fpGroupBody(F, group) {
    var groups = {}, order = [], totalQ = 0, lots = 0, expSoon = 0;
    var prods = {};
    S.FP.fps.forEach(function (p) { prods[p.code] = p; });
    var SM = group === 'fg' ? fpSrcMap() : null;
    S.FP.fpLots.forEach(function (l) {
      if (l.qty <= 0.0005 && !F.zero) return;
      if (F.exp && (!l.e || A.daysBetween(l.e, A.today()) > Number(F.exp))) return;
      if (A.fpGroupOfLot(l) !== group) return;
      if (SM && F.src && F.src !== 'all' && (SM[l.code] || '') !== F.src) return;
      var p = prods[l.code];
      if (!matchQ(l.n + ' ' + (p ? p.spec : '') + ' ' + (l.sup || '') + ' ' + l.code, F.q)) return;
      if (!A.fMatch(F.fl, fpDoc(l, p))) return;
      totalQ += l.qty; lots++;
      if (l.e && A.daysBetween(l.e, A.today()) <= 30) expSoon++;
      if (!groups[l.code]) {
        groups[l.code] = { code: l.code, n: l.n, unit: l.unit, lots: [], q: 0, p: p, cat: (p && p.cat) || l.cat || '' };
        order.push(l.code);
      }
      var g = groups[l.code];
      g.lots.push(l); g.q += l.qty;
    });
    order.sort(function (a, b) { return groups[b].q - groups[a].q; });
    function actFp(l, code, active, first) {
      return '<span class="tacts">' +
        '<button type="button" class="tact" data-act="outSheet" data-v="fp:' + l.id + '">출고</button>' +
        '<button type="button" class="tact" data-act="fpSheet" data-v="' + l.id + '">수정</button>' +
        (first ? '<button type="button" class="tact' + (active === false ? '' : ' danger') + '" data-act="fpActive" data-v="' + esc(code) + '">' +
          (active === false ? '사용' : '미사용') + '</button>' : '') + '</span>';
    }
    if (A.isMobile()) {
      var hm = '<div class="kpis k3" style="margin-bottom:12px">' +
        A_kpi(FP_GROUP_LABEL[group] + ' 품목', order.length + '개', lots + '로트') +
        A_kpi('재고 수량', nf(totalQ, 2).replace(/\.?0+$/, ''), '단위가 섞여 있으면 합계') +
        A_kpi('소비기한 30일', expSoon + '로트', '') + '</div>';
      if (!order.length) return hm + '<div class="empty"><b>' + FP_GROUP_LABEL[group] + ' 재고가 없습니다</b>입고 화면에서 등록하면 여기에 쌓입니다.</div>';
      hm += '<div class="mlist">';
      order.forEach(function (code) {
        var g = groups[code];
        g.lots.forEach(function (l, ix) {
          hm += '<div class="mcard">' +
            '<div class="mc-h"><span class="mc-n">' + esc(l.n) + (ix === 0 && g.lots.length > 1 ? ' <span class="muted tiny">총 ' + qty(g.q, g.unit) + '</span>' : '') + '</span>' +
            '<span class="mc-r">' + qty(l.qty, l.unit) + '</span></div>' +
            '<div class="mc-m"><span>' + esc(l.lot || '') + '</span><span>제조 ' + A.dShort2(l.inD) + '</span><span>기한 ' + A.dShort2(l.e) + ' ' + dday(l.e) + '</span></div>' +
            '<div class="mc-a"><button class="btn sm" data-act="outSheet" data-v="fp:' + l.id + '">출고</button>' +
            '<button class="btn sm ghost" data-act="fpSheet" data-v="' + l.id + '">수정</button></div></div>';
        });
      });
      return hm + '</div>';
    }
    var cols = [
      { k: 'n', t: '품명', w: 260, html: function (r) { return '<span class="nm">' + esc(r.n) + '</span>' + (r.first && r.gq > 1 ? ' <span class="muted tiny">총 ' + qty(r.gq, r.unit) + '</span>' : '') + (r.active === false ? ' <span class="badge red">미사용</span>' : ''); } },
      { k: 'cat', t: '구분', w: 88, c: true },
      { k: 'lot', t: '로트', w: 140, html: function (r) { return '<span class="mono" style="font-size:11.5px;color:#6C6C70">' + esc(r.lot || '-') + '</span>'; } },
      { k: 'inD', t: '제조일', w: 96, html: function (r) { return A.dShort2(r.inD); } },
      { k: 'e', t: '소비기한', w: 158, html: function (r) { return '<span style="white-space:nowrap">' + A.dShort2(r.e) + ' ' + dday(r.e) + '</span>'; } },
      { k: 'qty', t: '재고', w: 100, r: true, html: function (r) { return qty(r.qty, r.unit); } },
      { k: '_act', t: '작업', w: 156, c: true, sort: false, html: function (r) { return actFp(r, r.code, r.active, r.first); } }
    ];
    var rows = [], mi = 0;
    order.forEach(function (code) {
      var g = groups[code];
      g.lots.sort(function (a, b) { var ae = a.e || '9999', be = b.e || '9999'; return ae < be ? -1 : 1; });
      g.lots.forEach(function (l, idx) {
        var sc = SM ? (SM[code] || '') : '';
        rows.push({ n: l.n, cat: (SM ? (sc === 'made' ? '자체생산' : (sc === 'buy' ? '사입상품' : (g.cat || '-'))) : g.cat), code: l.code, lot: l.lot, inD: l.inD, e: l.e, qty: l.qty, unit: l.unit,
          lid: l.id, first: idx === 0, gq: g.q, active: g.p ? g.p.active : true,
          _cls: 'data' + (mi % 2 ? ' alt' : '') });
      });
      mi++;
    });
    A.csvJobsCurrent.stockFp = function () {
      var out = [['구분', '품명', '로트', '제조일', '소비기한', '재고', '단위']];
      rows.forEach(function (r) { out.push([FP_GROUP_LABEL[group], r.n, r.lot, r.inD, r.e, r.qty, r.unit]); });
      return { rows: out, name: FP_GROUP_LABEL[group] + '_재고_' + A.today().replace(/-/g, '') };
    };
    return '<div class="kpis k3" style="margin-bottom:12px">' +
      A_kpi(FP_GROUP_LABEL[group] + ' 품목', order.length + '개', lots + '로트') +
      A_kpi('재고 수량', nf(totalQ, 2).replace(/\.?0+$/, ''), '단위가 섞여 있으면 합계') +
      A_kpi('소비기한 30일', expSoon + '로트', '') + '</div>' +
      '<div class="card"><div class="card-b flush">' +
      A.tableHTML(cols, rows, { key: 'stkFp', emptyTitle: FP_GROUP_LABEL[group] + ' 재고가 없습니다', empty: '입고 화면에서 등록하면 로트가 여기에 쌓입니다.',
        onRow: function (r) { if (r.lid) fpSheet(Number(r.lid)); } }) +
      '</div></div>';
  }

  /* ------------------------------ 전체 (4대 분류 요약) ------------------------------ */
  function allStockBody(F) {
    var rows = [], lineNo = 0, totRaw = 0;
    var items = {}, order = [];
    var prods = {};
    S.FP.fps.forEach(function (p) { prods[p.code] = p; });
    S.ST.lots.forEach(function (l) {
      var q = l.fq + l.cq; if (q <= 0.004 && !F.zero) return;
      if (!matchQ(l.n + ' ' + l.v, F.q)) return;
      if (!A.fMatch(F.fl, lotDoc(l))) return;
      totRaw += q;
      if (!items[l.n]) { items[l.n] = { n: l.n, q: 0, lots: 0, e: '' }; order.push(l.n); }
      var it = items[l.n];
      it.q += q; it.lots++;
      if (l.e && (!it.e || l.e < it.e)) it.e = l.e;
    });
    if (order.length) {
      rows.push({ _band: '<span class="b-nm">원료육</span> <span class="muted tiny">' + order.length + '품목 · ' + kgv(totRaw) + '</span>' });
      order.sort(function (a, b) { return items[b].q - items[a].q; }).forEach(function (n) {
        var it = items[n];
        rows.push({ grp: '원료육', n: n, lots: it.lots + '로트', q: kgv(it.q), e: it.e, _cls: 'data', _key: 'raw:' + n });
      });
    }
    ['fg', 'mat', 'sub'].forEach(function (grp) {
      var g = {}, go = [], tq = 0;
      S.FP.fpLots.forEach(function (l) {
        if (l.qty <= 0.0005 && !F.zero) return;
        if (A.fpGroupOfLot(l) !== grp) return;
        if (!matchQ(l.n + ' ' + (l.sup || ''), F.q)) return;
        if (!A.fMatch(F.fl, fpDoc(l, prods[l.code]))) return;
        tq += l.qty;
        if (!g[l.code]) { g[l.code] = { n: l.n, unit: l.unit, q: 0, lots: 0, e: '' }; go.push(l.code); }
        var it = g[l.code];
        it.q += l.qty; it.lots++;
        if (l.e && (!it.e || l.e < it.e)) it.e = l.e;
      });
      if (!go.length) return;
      rows.push({ _band: '<span class="b-nm">' + FP_GROUP_LABEL[grp] + '</span> <span class="muted tiny">' + go.length + '품목</span>' });
      go.sort(function (a, b) { return g[b].q - g[a].q; }).forEach(function (code) {
        var it = g[code];
        rows.push({ grp: FP_GROUP_LABEL[grp], n: it.n, lots: it.lots + '로트', q: qty(it.q, it.unit), e: it.e, _cls: 'data', _key: grp + ':' + code });
      });
    });
    if (!rows.length) return '<div class="empty"><b>재고가 없습니다</b>입고 화면에서 등록해 보세요.</div>';
    A.csvJobsCurrent.stockAll = function () {
      var out = [['구분', '품목', '로트', '재고', '가장 빠른 소비기한']];
      rows.forEach(function (r) { if (!r._band) out.push([r.grp, r.n, r.lots, r.q, r.e || '']); });
      return { rows: out, name: '전체재고_' + A.today().replace(/-/g, '') };
    };
    var cols = [
      { k: 'grp', t: '구분', w: 92 },
      { k: 'n', t: '품목', w: 320, html: function (r) { return '<span class="nm">' + esc(r.n) + '</span>'; } },
      { k: 'lots', t: '로트', w: 88, r: true },
      { k: 'q', t: '재고', w: 150, r: true },
      { k: 'e', t: '소비기한', w: 130, r: true, html: function (r) { return r.e ? A.dShort2(r.e) + ' ' + dday(r.e) : '<span class="muted">미등록</span>'; } }
    ];
    return '<div class="card"><div class="card-b flush">' +
      A.tableHTML(cols, rows, { key: 'stkAll', emptyTitle: '재고가 없습니다',
        onRow: function (r) {
          if (!r._key) return;
          var k = r._key.split(':');
          var F2 = stockFilters(); F2.q = r.n; A.go('stock', k[0]);
        } }) + '</div></div>' +
      '<p class="hint" style="margin-top:8px">전체는 4대 분류를 품목 단위로 모아 본 요약입니다. 실제 출고·이동은 원료육·완제품 탭에서 로트를 골라 합니다.</p>';
  }

  /* ------------------------------ 로트 상세 ------------------------------ */
  A.act('stkWh', function (v) { stockFilters().wh = v; A.render(); });
  A.act('stkZero', function () { var F = stockFilters(); F.zero = !F.zero; A.render(); });
  A.act('lotSheet', function (v) { lotSheet(Number(v)); });
  A.act('fpSheet', function (v) { fpSheet(Number(v)); });
  A.act('fpActive', function (code) {
    var p = fpOf(code); if (!p) return;
    var on = p.active === false;
    A.confirmBox((on ? '이 품목을 다시 사용으로 돌릴까요?' : '이 품목을 미사용으로 숨길까요?<br><span class="tiny muted">재고·이력은 그대로 남습니다.</span>'), '적용', function () {
      SB.db.fpProductSave({ code: p.code, cat: p.cat, name: p.n, spec: p.spec, unit: p.unit, inp: p.inp, outp: p.outp, active: !!on })
        .then(function () { A.toast('바꿨습니다.', 'ok'); A.load({ force: true }); },
          function (e) { A.toast((e && e.message) || '바꾸지 못했습니다.', 'err'); });
    });
  });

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
      '<span>소비기한 <b>' + A.dShort(l.e) + '</b> ' + dday(l.e) + '</span></div>' +
      /* 폰 — 목록에서 덜어낸 작업자·최근 입출고일을 여기서 본다 */
      (A.isMobile() && hist.length
        ? '<div class="stat-line"><span>작업자 <b>' + esc(hist[0].worker || '—') + '</b></span>' +
          '<span>최근 <b>' + A.dShort2(hist[0].d) + '</b></span>' +
          '<span>' + (A.dShort(hist[0].d) === A.dShort(l.i) ? '입고 로트' : '') + '</span></div>'
        : '') +
      '<div class="fgrid">' +
      field('품목명', '<input class="inp" id="ltName" value="' + esc(l.n) + '">') +
      field('업체', '<input class="inp" id="ltVendor" value="' + esc(l.v) + '">') +
      field('브랜드', '<input class="inp" id="ltBrand" value="' + esc(l.b) + '">') +
      field('원산지', '<input class="inp" id="ltOrigin" value="' + esc(l.o) + '">') +
      field('입고일', A.dateInput(l.i, 'ltIn')) +
      field('소비기한', A.dateInput(l.e, 'ltExp')) +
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
        '<button class="btn" data-x="thaw">해동 · 이동</button>' +
        '<div class="spacer"></div><button class="btn primary" data-x="save">저장</button>',
      mount: function (box, sh) {
        box.querySelector('[data-x="out"]').onclick = function () { sh.close(); outSheet('raw', l.dbid); };
        box.querySelector('[data-x="thaw"]').onclick = function () { sh.close(); thawSheet(l.dbid); };
        box.querySelector('[data-x="save"]').onclick = function () {
          var name = box.querySelector('#ltName').value.trim(); if (!name) { A.toast('품목명을 입력하세요.', 'err'); return; }
          var price = null;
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
          var changed = (Math.abs(nfz - l.fq) > 0.004 || Math.abs(ncz - l.cq) > 0.004);
          /* 재고를 고치려면 사유가 필수 — 부분 저장이 되지 않도록 DB 쓰기 전에 막는다 */
          if (changed && !why) { A.toast('재고를 고치려면 수정 사유를 적어 주세요.', 'err'); box.querySelector('#ltWhy').focus(); return; }
          var jobs = Promise.resolve();
          jobs = jobs.then(function () {
            return SB.db.lotUpdate({
              lotId: l.dbid, name: name, vendor: nv, brand: nb, origin: no,
              meat: nm, in_date: inD || null, exp_date: exp || null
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
          if (changed) {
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
    var prod = fpOf(l.code);
    var outs = S.FP.fpLogs.filter(function (g) { return g.lotId === id && g.t === 'OUT' && !g.undone; });
    var body = '<div class="stat-line"><span>재고 <b>' + qty(l.qty, l.unit) + '</b></span>' +
      '<span>소비기한 <b>' + A.dShort(l.e) + '</b> ' + dday(l.e) + '</span>' +
      (prod && prod.active === false ? '<span class="badge red">미사용 품목</span>' : '') + '</div>' +
      '<div class="kv"><span>품목코드</span><b class="mono" style="font-size:11.5px">' + esc(l.code || '-') + '</b></div>' +
      '<div class="kv"><span>로트</span><b class="mono" style="font-size:11.5px">' + esc(l.lot || '-') + '</b></div>' +
      '<div class="kv"><span>제조일</span><b>' + A.dShort(l.inD) + '</b></div>' +
      '<div class="sec-t">재고 직접 수정 (실사 차이)</div>' +
      '<div class="fgrid3">' + field('수량(' + (l.unit || '개') + ')', '<input class="inp r" id="fpQty" inputmode="decimal" value="' + l.qty + '">') +
      field('수정 사유', '<input class="inp" id="fpWhy" placeholder="실사 · 파손 · 시식">') + '</div>' +
      '<p class="hint" style="margin:6px 0 0">수량을 고치면 [재고조정] 한 줄이 남고 변경이력에도 기록됩니다.</p>' +
      '<div class="sec-t">출고</div>' +
      (outs.length ? outs.map(function (g) {
        return '<div class="kv"><span>' + A.dShort(g.d) + ' · ' + esc(g.p || '거래처 없음') + '</span><b>' + qty(g.q, g.unit) + '</b></div>';
      }).join('') : '<p class="hint">아직 출고 기록이 없습니다.</p>');
    A.openSheet({
      title: l.n, sub: (l.spec || '') + ' · ' + (l.lot || ''),
      body: body,
      footer: (prod ? '<button class="btn ' + (prod.active === false ? '' : 'danger') + '" data-x="toggle">' + (prod.active === false ? '사용으로' : '미사용으로') + '</button>' : '') +
        '<button class="btn" data-x="out">출고</button>' +
        '<div class="spacer"></div><button class="btn primary" data-x="save">수량 저장</button>',
      mount: function (box, sh) {
        box.querySelector('[data-x="out"]').onclick = function () { sh.close(); outSheet('fp', id); };
        var tb = box.querySelector('[data-x="toggle"]');
        if (tb) tb.onclick = function () {
          sh.close();
          var on = !(prod.active === false);
          A.confirmBox((on ? '이 품목을 사용으로 되돌릴까요?' : '이 품목을 미사용으로 숨길까요?<br><span class="tiny muted">재고·이력은 그대로 남습니다.</span>'), '적용', function () {
            SB.db.fpProductSave({ code: prod.code, cat: prod.cat, name: prod.n, spec: prod.spec, unit: prod.unit, inp: prod.inp, outp: prod.outp, active: !!on })
              .then(function () { A.toast('바꿨습니다.', 'ok'); A.load({ force: true }); },
                function (e) { A.toast((e && e.message) || '바꾸지 못했습니다.', 'err'); });
          });
        };
        box.querySelector('[data-x="save"]').onclick = function () {
          var nq = box.querySelector('#fpQty').value === '' ? 0 : Number(box.querySelector('#fpQty').value);
          if (!isFinite(nq) || nq < 0) { A.toast('재고는 0 이상의 숫자로 입력하세요.', 'err'); return; }
          nq = Math.round(nq * 1000) / 1000;
          var old = Math.round(Number(l.qty) * 1000) / 1000;
          var delta = Math.round((nq - old) * 1000) / 1000;
          var why = box.querySelector('#fpWhy').value.trim();
          if (!delta) { A.toast('바뀐 값이 없습니다.', 'err'); return; }
          if (!why) { A.toast('재고를 고치려면 수정 사유를 적어 주세요.', 'err'); return; }
          var by = S.user.name || '사용자', email = S.user.email || '';
          var btn = box.querySelector('[data-x="save"]'); btn.disabled = true;
          var jobs = Promise.resolve();
          var newLogId = null;
          if (delta) {
            var note = ERP.adjNote({
              wh: '창고', before: old, after: nq, delta: delta, why: why || '직접 수정',
              by: by, email: email, unit: l.unit || '개', changes: []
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
              product_name: l.n, summary: sum,
              before_val: String(old), after_val: String(nq), reason: why || '정보수정',
              actor_email: email, actor_name: by
            });
          }).then(function () {
            sh.close(); A.toast('저장했습니다. 재고 ' + ERP.adjNum(old) + ' → ' + ERP.adjNum(nq), 'ok', 4200);
            A.load({ force: true });
          }, function (e) {
            btn.disabled = false;
            A.toast((e && e.message) || '저장하지 못했습니다.', 'err', 6000);
          });
        };
      }
    });
  }

  /* ============================== 입력 화면 (제거) ==============================
     v4.0.3 — `+ 출고` 를 누르면 열리던 옛 「입출고 입력」 화면(A.VIEWS.input)은 지웠다.
     그 화면은 제목만 `출고` 이고 내용은 입고·해동·출고 3동작 + 최근 입력의 중복이었고,
     하단 4탭이 하나도 켜지지 않는 "유령 페이지"였다. 이제 입고·해동·출고 모두
     **보던 화면 위에 시트만** 열린다(오늘 현황 · PC 헤더 · 입출고 · 상단 `+` 동일).
     최근 입력은 「입출고」 화면이 이미 보여 준다. */
  A.act('go', function (v) { A.go(v); });
  A.act('io', function (v) {
    if (v === 'in') openInSheet();
    else if (v === 'thaw') openThawSheet();
    else if (v === 'out') outSheet(null, null);   /* 화면 이동 없음 — 예전엔 A.go('input','out') 이었다 */
  });
  A.ACTS['io:in'] = function () { openInSheet(); };
  A.ACTS['io:out'] = function () { outSheet(null, null); };

  /* ------------------------------ ① 입고 ------------------------------ */
  var IND = null;
  function newInRow(p) {
    /* 저장 후 계속 — 품목 종류 · 업체 · 보관 · 육류는 남긴다 (업체를 줄마다 다시 적지 않게) */
    return { kind: (p && p.kind) || 'raw', name: (p && p.name) || '', pname: '', code: (p && p.code) || '',
      wh: (p && p.wh) || 'F',
      kg: '', exp: '', vendor: (p && p.vendor) || '', price: '', brand: (p && p.brand) || '',
      origin: (p && p.origin) || '', meat: (p && p.meat) || '', unit: (p && p.unit) || 'kg',
      src: (p && p.src) || 'buy', vid: 0, vlabel: '', thaws: [] };
  }
  /* 완제품 입고 — 투입 원료육(선택 · 복수 가능 · 기본 비움)
     v2.5.2 — 통째로 펼쳐 두던 큰 체크박스 상자를 없애고 **꼬리표 방식**으로 바꿨다.
     완제품 품목을 고른 뒤 최근 2주 해동 내역이 있을 때만 품목 아래 한 줄(꼬리표 + 「+ 원료육 연결」)이 서고,
     그 버튼을 누를 때만 작은 목록이 열린다. 고른 해동 로트는 「11/24 알전각 189.64kg ×」 꼬리표로 붙는다. */
  function thawRecent(days) {
    var back = days || 14, out = [];
    (S.ST.logs || []).forEach(function (e) {
      if (e.t !== 'thaw' || !e.lid) return;
      var gap = A.daysBetween(A.today(), e.d);
      if (gap === null || gap > back) return;
      var l = A.lotById(Number(e.lid));
      out.push({
        id: Number(e.dbid), d: e.d, n: e.n || (l && l.n) || '', k: Number(e.k || 0),
        v: e.v || (l && l.v) || '', i: (l && l.i) || e.i || '', price: (l && l.price) || 0
      });
    });
    out.sort(function (a, b) { return a.d < b.d ? 1 : (a.d > b.d ? -1 : b.id - a.id); });
    return out.slice(0, 10);
  }
  /* 고른 해동 한 건 → 꼬리표에 쓸 값(d · 품명 · kg)을 tx_logs 에서 찾는다 */
  function thawRecOf(id) {
    var list = S.ST.logs || [], e = null;
    for (var i = 0; i < list.length; i++) if (Number(list[i].dbid) === Number(id)) { e = list[i]; break; }
    if (!e) return null;
    var l = A.lotById(Number(e.lid));
    return { id: Number(e.dbid), d: e.d, n: e.n || (l && l.n) || '', k: Number(e.k || 0) };
  }
  /* 완제품 품목이 골라졌는가 — 콤보에서 고르면 code 가 붙고, 이름만 적어도 아는 품목이면 고른 것으로 본다 */
  function productPicked(r) {
    var nm = String((r && r.name) || '').trim();
    if (!nm) return false;
    if (r.code && fpOf(r.code)) return true;
    for (var i = 0; i < S.FP.fps.length; i++) if (S.FP.fps[i].n === nm) return true;
    return false;
  }
  function thawChipsHTML(r) {
    var h = '';
    (r.thaws || []).forEach(function (id) {
      var t = thawRecOf(id); if (!t) return;
      h += '<span class="thaw-chip"><span>' + esc(A.dShort(t.d)) + ' ' + esc(t.n) + ' ' + kgv(t.k) + '</span>' +
        '<button type="button" class="tc-x" data-tx="' + t.id + '" aria-label="' + esc(t.n) + ' 빼기">×</button></span>';
    });
    return h;
  }
  function thawLinkHTML(r, i) {
    if (r.kind !== 'fg' || !productPicked(r)) return '';
    var list = thawRecent(14);
    if (!list.length) return '';
    var picked = r.thaws || [];
    var h = '<div class="thaw-link" data-tl="' + i + '">' +
      '<div class="tl-chips">' + thawChipsHTML(r) + '</div>' +
      '<button type="button" class="thaw-add" data-ta="' + i + '">+ 원료육 연결</button>' +
      '<div class="thaw-pop"><div class="tp-list">';
    list.forEach(function (t) {
      var on = picked.indexOf(t.id) >= 0;
      h += '<label class="tp-row"><input type="checkbox" data-th="' + t.id + '"' + (on ? ' checked' : '') + '>' +
        '<span class="tp-t"><b>' + esc(A.dShort(t.d)) + ' 해동</b> · ' + esc(t.n) + ' ' + kgv(t.k) +
        (t.v ? ' <span class="muted">(' + esc(t.v) + (t.i ? ' · ' + esc(A.dShort(t.i)) + ' 입고' : '') + ')</span>' : '') +
        '</span></label>';
    });
    h += '</div><div class="pop-f"><span class="tiny muted">최근 2주 해동 ' + list.length + '건 · 고르지 않아도 저장됩니다</span>' +
      '<button type="button" class="btn sm" data-td="' + i + '">완료</button></div></div></div>';
    return h;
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
      '<p class="hint" style="margin:10px 0 0">원료육은 중량(kg), 완제품·부재료·부자재는 품목 단위로 적습니다. ' +
      '저장하면 재고와 입출고 이력에 바로 반영됩니다.</p>';
    var sh = A.openSheet({
      title: '입고 등록', sub: '사는 물건 → 창고', size: 'wide', body: body,
      footer: '<span class="tiny muted" id="inSum"></span><div class="spacer"></div>' +
        (A.isMobile() ? '<label class="cont-chk"><input type="checkbox" id="inGo"><span>저장 후 계속</span></label>' : '') +
        '<button class="btn ghost" data-x="cancel">취소</button><button class="btn primary" data-x="save">저장</button>',
      mount: function (box, sh) {
        function renderRows() {
          box.querySelector('#inRows').innerHTML = IND.rows.map(inRowHTML).join('');
          mountRows(box);
          var w = 0;
          IND.rows.forEach(function (r) { w += Number(r.kg || 0); });
          box.querySelector('#inSum').textContent = IND.rows.length + '줄 · ' + kgv(w);
        }
        function refresh() {
          readIn();
          renderRows();
        }
        /* 저장 실패한 줄만 남겨 다시 그릴 때는 DOM 을 다시 읽지 않는다
           (성공해 사라진 줄의 값을 실패 줄에 덮어쓰던 버그) */
        sh.refreshRows = renderRows;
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
            if (pn) productCombo(pn, function (it) {
              var pp = fpOf(it.code);
              IND.rows[i].code = it.code; IND.rows[i].name = it.title;
              IND.rows[i].unit = (pp && pp.unit) || '개';
              refresh();
            });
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
                if (k === 'kind') { IND.rows[i].kind = f; IND.rows[i].name = ''; IND.rows[i].code = ''; IND.rows[i].thaws = []; IND.rows[i].unit = f === 'raw' ? 'kg' : '개'; }
                if (k === 'del') { IND.rows.splice(i, 1); if (!IND.rows.length) IND.rows.push(newInRow()); }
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
              var k = el.getAttribute('data-f');
              IND.rows[i][k] = el.value;
              /* v4.0.5 — 완제품·부재료·부자재 줄은 입력칸 이름이 pname 이다.
                 예전에는 pname 만 담기고 name 이 비어, 콤보 후보를 클릭하지 않고 이름을
                 직접 적으면 저장 줄에서 조용히 빠졌다("품명과 중량을 적은 줄이 없습니다"). */
              if (k === 'pname') IND.rows[i].name = el.value;
            });
          });
          if (show) refresh();
        }
        /* 저장 후 계속 입력 — 품목 종류 · 업체 · 보관은 남기고 줄만 비운다 */
        sh.contin = function () {
          var last = IND.rows[IND.rows.length - 1] || {};
          IND.rows = [newInRow({ kind: last.kind, vendor: last.vendor, wh: last.wh, meat: last.meat, src: last.src })];
          var host = box.querySelector('#inRows'); if (host) host.innerHTML = '';
          refresh();
        };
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
          var cont = !!(box.querySelector('#inGo') && box.querySelector('#inGo').checked);
          saveIn(sh, date, rows, cont);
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
      [['raw', '원료육'], ['fg', '완제품'], ['mat', '부재료'], ['sub', '부자재']].map(function (kk) {
        return '<button type="button" class="' + (r.kind === kk[0] ? 'on' : '') + '" data-k="kind" data-v="' + kk[0] + '">' + kk[1] + '</button>';
      }).join('') + '</div><div class="spacer"></div>' +
      (i > 0 ? '<button class="btn sm ghost" data-k="del" data-v="' + i + '">줄 삭제</button>' : '') + '</div>' +
      (r.err ? '<p class="in-err">' + esc(r.err) + '</p>' : '') +
      '<div class="fgrid">' +
      field(isRaw ? '품명' : '품목', isRaw
        ? '<input class="inp" data-f="name" value="' + esc(r.name) + '" placeholder="예: 알전각" autocomplete="off">'
        : '<input class="inp" data-f="pname" value="' + esc(r.name) + '" placeholder="품목 검색 (없으면 품목관리에서 등록)" autocomplete="off">') +
      field('중량 · 수량', '<input class="inp r" data-f="kg" inputmode="decimal" value="' + esc(r.kg) + '" placeholder="' + (isRaw ? 'kg' : esc(r.unit || '개')) + '">') +
      /* v4.0.5 — 자체생산·사입을 입고 때 고른다. 예전에는 업체 칸에 '자체생산'이라고 적어야만
         완제품 [자체생산] 퀵필터에 잡혔다(모르면 전부 사입으로 보임). */
      (isRaw ? '' : field('구분', '<select class="inp" data-f="src">' +
        [['buy', '사입상품'], ['made', '자체생산']].map(function (x) {
          return '<option value="' + x[0] + '"' + (r.src === x[0] ? ' selected' : '') + '>' + x[1] + '</option>';
        }).join('') + '</select>')) +
      (isRaw ? field('보관', '<div class="seg">' + ['F', 'C'].map(function (w) {
        return '<button type="button" class="' + (r.wh === w ? 'on' : '') + '" data-k="wh" data-v="' + w + '">' + (w === 'F' ? '냉동고' : '냉장고') + '</button>';
      }).join('') + '</div>') : field('단위', '<input class="inp" data-f="unit" value="' + esc(r.unit) + '">')) +
      field('소비기한', '<input class="inp" type="text" data-sd="1" data-f="exp" value="' + esc(r.exp) + '" placeholder="YYMMDD">') +
      field('업체', '<input class="inp" data-f="vendor" value="' + esc(r.vendor) + '" placeholder="거래처 검색" autocomplete="off">') +
      '</div>' +
      /* 브랜드 · 원산지는 원료육 로트에만 있는 값이다(lots.origin · lots.brand) — 원료육일 때만 그린다. */
      /* v4.0.5 — 육류(돈육·우육·계육)를 입고 때 정한다. 예전에는 이 칸이 없어 새 품명으로
         들어온 로트의 meat_type 이 빈 값으로 남고, 재고 표 「육류」 열이 비었다. */
      (isRaw ? '<div class="fgrid3" data-mo="brandorigin" style="margin-top:8px">' +
        field('육류', '<select class="inp" data-f="meat">' +
          [['', '선택'], ['돈육', '돈육'], ['우육', '우육'], ['계육', '계육'], ['양육', '양육']].map(function (m) {
            return '<option value="' + m[0] + '"' + (r.meat === m[0] ? ' selected' : '') + '>' + m[1] + '</option>';
          }).join('') + '</select>') +
        field('브랜드', '<input class="inp" data-f="brand" value="' + esc(r.brand) + '">') +
        field('원산지', '<input class="inp" data-f="origin" value="' + esc(r.origin) + '">') +
        '</div>' : '') +
      '</div>';
  }
  var KIND_CAT = { fg: '완제품', mat: '부재료', sub: '부자재' };
  function saveIn(sh, date, rows, cont) {
    sh.el.querySelector('[data-x="save"]').disabled = true;
    var done = 0, fails = [], good = [], badRows = [], i = 0;
    function bad(r, why) { r.err = why; badRows.push(r); fails.push((r.name || '이름 없는 줄') + ' — ' + why); }
    function next() {
      if (i >= rows.length) return Promise.resolve();
      var r = rows[i++];
      r.err = '';
      var exp = r.exp ? A.parseSmartDate(r.exp) : '';
      if (exp === null) { bad(r, '소비기한 날짜를 확인하세요'); return next(); }
      if (r.kind === 'raw') {
        if (!exp) { bad(r, '소비기한을 적어 주세요'); return next(); }
        return SB.db.apply({
          date: date, type: 'in', wh: r.wh || 'F', name: r.name.trim(), kg: Number(r.kg),
          vendor: r.vendor.trim(), in_date: date, exp_date: exp, meat: r.meat || '', origin: r.origin.trim(),
          brand: r.brand.trim(), price: 0, major: '원료육', note: ''
        }).then(function () { done++; good.push(r); return next(); },
          function (e) { bad(r, (e && e.message) || '저장 실패'); return next(); });
      }
      /* 완제품 · 부재료 · 부자재 */
      var cat = KIND_CAT[r.kind] || '완제품';
      var p = fpOf(r.code) || S.FP.fps.filter(function (x) { return x.n === r.name.trim(); })[0];
      var ensure = p ? Promise.resolve(p) : SB.db.fpProductSave({
        code: ERP.fpNextCode(S.FP.fps), cat: cat, name: r.name.trim(),
        spec: '', unit: r.unit || '개', inp: 0, outp: 0
      }).then(function (res) { return { code: (res && res.code) || ERP.fpNextCode(S.FP.fps), n: r.name.trim(), unit: r.unit || '개', cat: cat }; });
      return ensure.then(function (prod) {
        return SB.db.fpApply({
          code: prod.code, type: 'IN', qty: Number(r.kg), date: date, price: null,
          expiry: exp || null, partner: r.vendor.trim(),
          note: (r.src === 'made' ? '[자체생산]' : ''), source: 'buy', inDate: date
        }).then(function () { done++; good.push(r); return next(); });
      }).then(null, function (e) { bad(r, (e && e.message) || '저장 실패'); return next(); });
    }
    next().then(function () {
      sh.el.querySelector('[data-x="save"]').disabled = false;
      /* 실패한 줄은 시트에 남긴다 — 처음부터 다시 적지 않고 그 줄만 고쳐 저장한다 */
      if (fails.length) {
        /* 줄 객체 그대로 비교한다 — 같은 품명이 두 줄이어도 성공한 줄은 다시 남기지 않는다 */
        var left = IND.rows.filter(function (r) { return badRows.indexOf(r) >= 0; });
        if (left.length) IND.rows = left;
        if (sh.refreshRows) sh.refreshRows();
        if (done) A.load({ force: true });
        A.toast(done + '건 저장 · ' + fails.length + '건은 그대로 두었습니다: ' + fails[0], 'err', 8000);
        return;
      }
      if (!cont || !sh.contin) {
        sh.close(); IND = null;
        A.toast(done + '건 입고 완료', 'ok', 4000);
        A.load({ force: true });
        return;
      }
      sh.contin();
      var sb = sh.el.querySelector('[data-x="save"]'); if (sb) sb.disabled = false;
      A.toast(done + '건 입고 완료 · 이어서 입력하세요', 'ok', 3000);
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
      '<p class="hint" style="margin:8px 0 0">해동 메모는 화면에 그대로 보이고, 완제품 입고 때 투입 원료육을 고르면 추적에 함께 나옵니다.</p>';
    A.openSheet({
      title: '해동 · 이동', sub: l.n, body: body,
      footer: '<button class="btn ghost" data-x="cancel">취소</button><div class="spacer"></div>' +
        (A.isMobile() ? '<label class="cont-chk"><input type="checkbox" id="thGo"><span>저장 후 계속</span></label>' : '') +
        '<button class="btn primary" data-x="save">저장</button>',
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
          var left = Number(d === 'thaw' ? l.fq : l.cq) || 0;
          if (k > left + 0.004) {
            A.toast((d === 'thaw' ? '냉동' : '냉장') + ' 잔량보다 많습니다 — ' + kgv(left) + ' 남았습니다.', 'err', 6000);
            box.querySelector('#thKg').focus();
            return;
          }
          var memo = box.querySelector('#thMemo').value.trim();
          SB.db.apply({ date: date, type: d, lot_id: l.dbid, kg: k, wh: d === 'thaw' ? 'F' : 'C', note: memo })
            .then(function () {
              var cont = !!(box.querySelector('#thGo') && box.querySelector('#thGo').checked);
              if (!cont) sh.close();
              A.toast(d === 'thaw' ? '해동 ' + kgv(k) + ' 저장' : '재냉동 ' + kgv(k) + ' 저장', 'ok');
              if (cont) box.querySelector('#thKg').value = '';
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
    outSheet(null, null);   /* v4.0.3 — 화면 이동 없이 현재 화면 위에 출고 시트만 */
  }
  A.act('outPick', function () { outSheet(null, null); });
  A.act('outSheet', function (v) {
    if (String(v).indexOf('fp:') === 0) outSheet('fp', Number(String(v).slice(3)));
    else outSheet('raw', Number(v));
  });
  function outSheet(kind, lotId) {
    var d = OUTD = { kind: kind || 'raw', lotId: lotId || null, dest: 'vendor', date: A.today(), qty: '', price: '', partner: '', note: '', wh: 'C' };
    if (lotId) {
      if (d.kind === 'raw') { var l = A.lotById(lotId); if (l) { d.wh = l.cq > 0.004 ? 'C' : 'F'; d.partner = ''; } }
    }
    var body = '<div class="field"><span>어디로 나가나요?</span><div class="seg" id="outDest">' +
      [['vendor', '판매 (업체)'], ['site', '현장투입'], ['courier', '택배'], ['other', '기타']].map(function (x) {
        return '<button type="button" class="' + (x[0] === 'vendor' ? 'on' : '') + '" data-v="' + x[0] + '">' + x[1] + '</button>';
      }).join('') + '</div></div>' +
      '<div class="field" style="margin-top:10px"><span>품목 종류</span><div class="seg" id="outKind">' +
      '<button type="button" class="' + (d.kind === 'raw' ? 'on' : '') + '" data-v="raw">원료육</button>' +
      '<button type="button" class="' + (d.kind === 'fp' ? 'on' : '') + '" data-v="fp">완제품 · 부재료 · 부자재</button></div></div>' +
      '<div class="fgrid" style="margin-top:12px">' +
      field('로트 선택', '<button class="selbtn" type="button" id="outLotBtn"><span id="outLotTxt" class="' + (lotId ? '' : 'ph') + '">' + esc(lotText(d)) + '</span><span class="cv">바꾸기</span></button>') +
      field('날짜', A.dateInput(A.today(), 'outDate')) +
      field('수량', '<input class="inp r" id="outQty" inputmode="decimal" placeholder="' + (d.kind === 'raw' ? 'kg' : '개') + '">') +
      /* v4.0.5 — 한 로트에 냉동·냉장이 같이 있으면 출고 창고를 골라야 한다.
         예전에는 냉장이 있으면 무조건 냉장에서 나가 냉동 재고를 출고할 수 없었다. */
      (d.kind === 'raw'
        ? '<label class="field" id="outWhWrap"><span>보관</span><div class="seg" id="outWh">' +
          [['F', '냉동'], ['C', '냉장']].map(function (w) {
            return '<button type="button" class="' + (d.wh === w[0] ? 'on' : '') + '" data-v="' + w[0] + '">' + w[1] + '</button>';
          }).join('') + '</div></label>'
        : '') +
      field('<span id="outDestLbl">거래처</span>', '<input class="inp" id="outPartner" placeholder="거래처 검색" autocomplete="off">') +
      field('메모', '<input class="inp" id="outNote" placeholder="운송장 · 사유 등">') +
      '</div>' +
      '<div id="outInfo" class="hint" style="margin-top:10px"></div>';
    A.openSheet({
      title: '출고 등록', sub: '재고에서 빠지는 수량만 적으면 됩니다', body: body,
      footer: '<span class="tiny muted" id="outSum"></span><div class="spacer"></div>' +
        (A.isMobile() ? '<label class="cont-chk"><input type="checkbox" id="outGo"><span>저장 후 계속</span></label>' : '') +
        '<button class="btn ghost" data-x="cancel">취소</button><button class="btn primary" data-x="save">저장</button>',
      mount: function (box, sh) {
        /* 이 로트에서 지금 나갈 수 있는 잔량 (보관 구분별) */
        function availText() {
          if (!d.lotId) return '';
          if (d.kind === 'raw') {
            var l = A.lotById(d.lotId); if (!l) return '';
            return (d.wh === 'C' ? '냉장 ' : '냉동 ') + kgv(d.wh === 'C' ? l.cq : l.fq);
          }
          var fl = A.fpLotById(d.lotId);
          return fl ? qty(fl.qty, fl.unit) : '';
        }
        function avail() {
          if (!d.lotId) return null;
          if (d.kind === 'raw') {
            var l = A.lotById(d.lotId); if (!l) return null;
            return Number(d.wh === 'C' ? l.cq : l.fq) || 0;
          }
          var fl = A.fpLotById(d.lotId);
          return fl ? Number(fl.qty) || 0 : null;
        }
        function refreshInfo() {
          var q = Number(box.querySelector('#outQty').value || 0);
          var dest = d.dest;
          var lab = box.querySelector('#outDestLbl');
          lab.innerHTML = dest === 'site' ? '현장 · 출고처' : (dest === 'vendor' ? '거래처' : (dest === 'courier' ? '수령처' : '사유'));
          var info = '';
          if (dest === 'site') info = '현장투입은 판매가 아니라 재고에서만 빠집니다. 출고처를 비우면 <b>생산투입</b>으로 남습니다.';
          if (d.lotId) {
            if (d.kind === 'raw') {
              var L = A.lotById(d.lotId);
              if (L) {
                var dd = A.daysBetween(L.e, A.today());
                if (dd !== null && dd < 0) info += '<br><b style="color:var(--red)">소비기한이 ' + Math.abs(dd) + '일 지났습니다.</b>';
                else if (dd !== null && dd <= 7) info += '<br><b style="color:var(--orange)">소비기한 D-' + dd + ' 로트입니다.</b>';
              }
            } else {
              var FL = A.fpLotById(d.lotId);
              if (FL) {
                var d2 = A.daysBetween(FL.e, A.today());
                if (d2 !== null && d2 < 0) info += '<br><b style="color:var(--red)">소비기한이 ' + Math.abs(d2) + '일 지났습니다.</b>';
                else if (d2 !== null && d2 <= 7) info += '<br><b style="color:var(--orange)">소비기한 D-' + d2 + ' 로트입니다.</b>';
              }
            }
            info += '<br><span class="muted">남은 잔량 <b>' + esc(availText()) + '</b></span>';
          }
          box.querySelector('#outInfo').innerHTML = info;
          box.querySelector('#outSum').textContent = q > 0 ? qty(q, d.kind === 'raw' ? 'kg' : '') : '';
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
            var ww = box.querySelector('#outWhWrap');
            if (ww) ww.style.display = (d.kind === 'raw' ? '' : 'none');
            refreshInfo();
          };
        });
        /* 보관(냉동/냉장) — 원료육 로트에 둘 다 있을 때 냉동 재고도 출고할 수 있게 */
        function paintLot() {
          if (!d.lotId) return;
          var t = box.querySelector('#outLotTxt'); if (!t) return;
          if (d.kind === 'raw') {
            var l2 = A.lotById(d.lotId); if (!l2) return;
            t.textContent = l2.n + ' · ' + (d.wh === 'C' ? '냉장 ' : '냉동 ') + kgv(d.wh === 'C' ? l2.cq : l2.fq);
          } else {
            var fl2 = A.fpLotById(d.lotId); if (!fl2) return;
            t.textContent = fl2.n + ' · ' + qty(fl2.qty, fl2.unit);
          }
          t.className = '';
        }
        function paintWh() {
          var seg = box.querySelector('#outWh');
          if (!seg) return;
          seg.querySelectorAll('button').forEach(function (x) {
            x.classList.toggle('on', x.getAttribute('data-v') === d.wh);
          });
        }
        var whSeg = box.querySelector('#outWh');
        if (whSeg) {
          whSeg.querySelectorAll('button').forEach(function (b) {
            b.onclick = function () { d.wh = b.getAttribute('data-v'); paintWh(); paintLot(); refreshInfo(); };
          });
        }
        box.querySelector('#outLotBtn').onclick = function () {
          if (d.kind === 'raw') {
            A.openPicker({
              title: '출고할 원료육 로트', items: S.ST.lots.filter(function (l) { return l.fq + l.cq > 0.004; }).map(function (l) {
                return { id: l.dbid, title: l.n, sub: '냉동 ' + kgv(l.fq) + ' / 냉장 ' + kgv(l.cq) + ' · ' + A.dShort(l.e), lot: l };
              }),
              onPick: function (it) {
                d.lotId = it.id; d.wh = it.lot.cq > 0.004 ? 'C' : 'F';
                paintWh(); paintLot(); refreshInfo();
              }
            });
          } else {
            A.openPicker({
              title: '출고할 로트', items: S.FP.fpLots.filter(function (l) { return l.qty > 0.0005; }).map(function (l) {
                return { id: l.id, title: l.n, sub: qty(l.qty, l.unit) + ' · ' + A.dShort(l.e) + ' · ' + (l.lot || ''), lot: l };
              }),
              onPick: function (it) {
                d.lotId = it.id;
                paintWh(); paintLot(); refreshInfo();
              }
            });
          }
        };
        partnerCombo(box.querySelector('#outPartner'), function (it) { box.querySelector('#outPartner').value = it.value; });
        box.querySelector('#outQty').addEventListener('input', refreshInfo);
        /* 저장 후 계속 입력 — 거래처 · 날짜 · 나가는 곳은 남기고 로트·수량만 비운다 */
        sh.contin = function () {
          d.lotId = null; d.qty = '';
          box.querySelector('#outQty').value = '';
          box.querySelector('#outNote').value = '';
          var t = box.querySelector('#outLotTxt');
          if (t) { t.textContent = '로트를 고르세요'; t.className = 'ph'; }
          refreshInfo();
        };
        box.querySelector('[data-x="cancel"]').onclick = sh.close;
        box.querySelector('[data-x="save"]').onclick = function () {
          if (!d.lotId) { A.toast('로트를 고르세요.', 'err'); return; }
          var dt = box.querySelector('#outDate').value.trim();
          var date = dt ? A.parseSmartDate(dt) : A.today();
          var k = Number(box.querySelector('#outQty').value || 0);
          var partner = box.querySelector('#outPartner').value.trim();
          var note = box.querySelector('#outNote').value.trim();
          if (!date) { A.toast('날짜를 확인해 주세요.', 'err'); return; }
          if (!(k > 0)) { A.toast('수량을 입력하세요.', 'err'); return; }
          if (d.dest !== 'site' && !partner) { A.toast('거래처를 입력하세요.', 'err'); return; }
          var left = avail();
          if (left !== null && k > left + 0.004) {
            A.toast('잔량보다 많습니다 — ' + availText() + ' 남았습니다.', 'err', 6000);
            box.querySelector('#outQty').focus();
            return;
          }
          var site = d.dest === 'site';
          var destName = partner || '생산투입';
          var job;
          if (d.kind === 'raw') {
            job = SB.db.apply({
              date: date, type: 'out', wh: d.wh, lot_id: d.lotId, kg: k, dest_type: d.dest,
              dest: destName, note: note, price: 0, amount: 0
            });
          } else {
            job = SB.db.fpApply({
              code: (A.fpLotById(d.lotId) || {}).code, type: 'OUT', qty: k, date: date, price: 0,
              partner: site ? '현장:' + destName : destName, note: note, lotId: d.lotId,
              source: site ? 'site' : 'manual'
            });
          }
          job.then(function () {
            var cont = !!(box.querySelector('#outGo') && box.querySelector('#outGo').checked) && sh.contin;
            if (!cont) sh.close();
            A.toast((site ? '현장투입 ' : '출고 ') + qty(k, d.kind === 'raw' ? 'kg' : '') + ' 저장' + (cont ? ' · 이어서 입력하세요' : ''), 'ok', 4000);
            if (cont) sh.contin();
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

  /* ============================== 엑셀 가져오기 ============================== */
  var XLS = { rows: [], name: '' };
  A.VIEWS.excel = function () {
    var h = '<div class="card"><div class="card-b">' +
      '<p class="hint" style="margin:0 0 12px">입고 명세 엑셀(.xlsx · .xls · .csv)을 올리면 아래에서 확인한 뒤 한 번에 입고합니다. ' +
      '열 이름은 <b>품명 · 중량 · 입고일 · 소비기한 · 업체 · 브랜드 · 원산지</b>를 알아서 찾습니다. ' +
      '구분(원료육 · 완제품 · 부재료 · 부자재) 열이 있으면 그대로 나눠 저장합니다.</p>' +
      '<div class="row" style="flex-wrap:wrap;gap:8px">' +
      '<label class="btn primary" style="display:inline-flex"><input type="file" id="xlsFile" accept=".xlsx,.xls,.csv,.txt" style="display:none">엑셀 파일 고르기</label>' +
      '<button class="btn" type="button" data-act="xlTemplate">양식 받기 (.xlsx)</button>' +
      '</div>' +
      '<span id="xlsName" class="tiny muted" style="margin-left:10px"></span>' +
      '<div id="xlsPrev" style="margin-top:14px"></div></div></div>' +
      '<div class="card" style="margin-top:12px"><div class="card-h"><h2>양식</h2></div><div class="card-b">' +
      '<div class="tbl-wrap"><table class="tbl tpl"><thead><tr><th>구분</th><th>품명</th><th>중량</th><th>입고일</th><th>소비기한</th><th>업체</th><th>브랜드</th><th>원산지</th></tr></thead>' +
      '<tbody><tr class="data"><td>원료육</td><td>알전각</td><td>963.14</td><td>26/11/24</td><td>2028-09-24</td><td>선우프레시</td><td>에이엠에이치</td><td>호주</td></tr></tbody></table></div>' +
      '<p class="hint" style="margin:10px 0 0">[양식 받기]로 받은 양식(구분·품목코드·세부분류·보관위치 포함)과 ' +
      '사방넷 8열(매입처 · 출고상품코드 · 출고상품명 · 수량 · 제조일자 · 기한 · 로케이션 · 입고메모)을 모두 읽습니다. 단가 열은 읽지 않습니다.</p>' +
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
      var indTxt = String(ERP.toDateStr(r[map.ind]) || (r[map.ind] == null ? '' : r[map.ind])).trim();
      var indParsed = indTxt ? A.parseSmartDate(indTxt) : '';
      out.push({
        name: name, kg: q,
        indRaw: indTxt, indBad: !!(indTxt && indParsed === null),
        kind: /원료/.test(kindTxt) ? 'raw' : (/부자재|포장|박스|라벨|용기/.test(kindTxt) ? 'sub' : (/완제|제품/.test(kindTxt) ? 'fg' : (/부재료|소스|향신료|야채|기타|상품/.test(kindTxt) ? 'mat' : 'raw'))),
        code: String(r[map.code] == null ? '' : r[map.code]).trim(),
        meat: String(r[map.meat] == null ? '' : r[map.meat]).trim(),
        ind: indParsed || A.today(),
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
      kgv(p.rows.reduce(function (a, r) { return a + r.kg; }, 0)) + '</b></span></div>';
    h += '<div class="prev-wrap"><table><thead><tr><th>구분</th><th>품명</th><th>중량</th><th>입고일</th><th>소비기한</th><th>업체</th><th>브랜드</th><th>원산지</th><th>보관</th></tr></thead><tbody>';
    p.rows.forEach(function (r) {
      var bad = !r.exp;
      var kn = r.kind === 'fg' ? '완제품' : (r.kind === 'mat' ? '부재료' : (r.kind === 'sub' ? '부자재' : '원료육'));
      h += '<tr><td>' + kn + '</td>' +
        '<td>' + esc(r.name) + (r.code ? ' <span class="tiny muted">' + esc(r.code) + '</span>' : '') + '</td><td>' + nf(r.kg, 2) + '</td><td' + (r.indBad ? ' class="bad" title="날짜를 읽지 못했습니다"' : '') + '>' + esc(r.indBad ? r.indRaw + ' ?' : r.ind) + '</td>' +
        '<td class="' + (bad ? 'bad' : '') + '">' + esc(r.exp || '없음') + '</td><td>' + esc(r.vendor) + '</td>' +
        '<td>' + esc(r.brand) + '</td><td>' + esc(r.origin) + '</td><td>' +
        (r.kind === 'raw' ? (r.wh === 'F' ? '냉동' : '냉장') : '실온') + '</td></tr>';
    });
    h += '</tbody></table></div>';
    var badInd = p.rows.filter(function (r) { return r.indBad; }).length;
    var noExp = p.rows.filter(function (r) { return r.kind === 'raw' && !r.exp && !r.indBad; }).length;
    var can = p.rows.length - badInd - noExp;
    h += '<div class="row" style="margin-top:12px"><button class="btn primary" data-act="xlsSave"' + (can ? '' : ' disabled') + '>' + can + '줄 입고 저장</button>' +
      '<span class="tiny muted">' + (noExp ? '원료육에 소비기한이 없는 ' + noExp + '줄, ' : '') +
      (badInd ? '입고일을 읽지 못한 ' + badInd + '줄은 ' : '') +
      (noExp || badInd ? '빼고 저장합니다.' : '모든 줄을 저장합니다.') + '</span></div>';
    return h;
  }
  A.act('xlsSave', function () {
    var skipped = XLS.rows.filter(function (r) { return r.indBad; }).length;
    var rows = XLS.rows.filter(function (r) { return (r.kind !== 'raw' || r.exp) && !r.indBad; });
    if (!rows.length) { A.toast(skipped ? '입고일을 읽지 못한 ' + skipped + '줄뿐입니다. 엑셀의 날짜를 확인해 주세요.' : '저장할 줄이 없습니다.', 'err', 7000); return; }
    if (skipped) A.toast('입고일을 읽지 못한 ' + skipped + '줄은 건너뜁니다.', 'err', 6000);
    var rawN = rows.filter(function (r) { return r.kind === 'raw'; }).length;
    A.confirmBox(rows.length + '줄을 입고할까요?<br><span class="tiny muted">원료육 ' + rawN + '줄 · 완제품·부재료·부자재 ' + (rows.length - rawN) + '줄</span>', '입고 저장', function () {
      runXlsSave(rows, 0, 0);
    });
  });
  function runXlsSave(rows, i, done) {
    if (i >= rows.length) {
      A.toast(done + '줄 입고 완료', 'ok');
      XLS.rows = []; A.load({ force: true }); A.go('stock', 'raw');
      return;
    }
    var r = rows[i];
    if (r.kind === 'raw') {
      SB.db.apply({
        date: r.ind || A.today(), type: 'in', wh: r.wh || 'F', name: r.name, kg: r.kg, vendor: r.vendor,
        in_date: r.ind || A.today(), exp_date: r.exp, meat: r.meat || '', origin: r.origin, brand: r.brand,
        price: 0, major: '원료육', note: r.note
      }).then(function () {
        runXlsSave(rows, i + 1, done + 1);
      }, function (e) {
        A.toast(i + 1 + '번째 줄 실패: ' + r.name + ' — ' + ((e && e.message) || ''), 'err', 6000);
        runXlsSave(rows, i + 1, done);
      });
      return;
    }
    var cat = KIND_CAT[r.kind] || '완제품';
    var p = r.code ? fpOf(r.code) : S.FP.fps.filter(function (x) { return x.n === r.name; })[0];
    var ensure = p ? Promise.resolve(p) : SB.db.fpProductSave({
      code: ERP.fpNextCode(S.FP.fps), cat: cat, name: r.name,
      spec: '', unit: r.unit || '개', inp: 0, outp: 0
    }).then(function (res) {
      return { code: (res && res.code) || ERP.fpNextCode(S.FP.fps), n: r.name, unit: r.unit || '개', cat: cat };
    });
    ensure.then(function (prod) {
      return SB.db.fpApply({
        code: prod.code, type: 'IN', qty: r.kg, date: r.ind || A.today(), price: null,
        expiry: r.exp || null, partner: r.vendor, note: r.note, source: 'buy', inDate: r.ind || A.today()
      });
    }).then(function () {
      runXlsSave(rows, i + 1, done + 1);
    }, function (e) {
      A.toast(i + 1 + '번째 줄 실패: ' + r.name + ' — ' + ((e && e.message) || ''), 'err', 6000);
      runXlsSave(rows, i + 1, done);
    });
  }

  /* v3.4 — 재고 상세 · 빠른 입력에서 같은 팝업을 품목·로트가 채워진 채로 연다.
     (여는 함수만 밖으로 내보낸다. 저장 로직·DB 규칙은 그대로다) */
  A.openIn = openInSheet;
  A.openThaw = openThawSheet;
  A.openOut = openOutSheet;
  A.openOutSheet = outSheet;   /* 화면 이동 없이 바로 출고 팝업 (null, null) */
})();
