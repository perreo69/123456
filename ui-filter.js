/* ============================================================================
   미르스타푸드 ERP v3.3 · 검색 조건 (필터 빌더)
   ----------------------------------------------------------------------------
   재고 · 입출고 · 품목 · 거래처 네 목록 화면에 같은 모양의 [필터] 버튼과
   「검색 조건」 팝업을 붙인다.
   - 다른 항목끼리는 AND, 같은 항목을 여러 줄 쓰면 OR (부분 일치 · 대소문자 무시)
   - 항목별 추천값은 실제 데이터에서 뽑아 <datalist>로 붙인다 (타이핑도 가능)
   - 적용된 조건은 검색줄에 칩으로 남고, ×로 하나씩 · 초기화로 한 번에 뺀다
   ========================================================================== */
(function () {
  'use strict';
  var A = App, S = A.S;
  var esc = A.esc;

  /* ------------------------------ 항목 정의 ------------------------------ */
  var DEFS = {
    stock: [
      { k: 'n', t: '품명' },
      { k: 'mt', t: '육류' },
      { k: 'o', t: '원산지' },
      { k: 'v', t: '업체' },
      { k: 'b', t: '브랜드' },
      { k: 'wh', t: '보관창고' },
      { k: 'status', t: '상태' },
      { k: 'code', t: '품목코드' }
    ],
    history: [
      { k: 'n', t: '품명' },
      { k: 'cat', t: '분류' },
      { k: 'kind', t: '구분' },
      { k: 'wh', t: '창고' },
      { k: 'partner', t: '거래처·출고처' },
      { k: 'who', t: '작업자' },
      { k: 'note', t: '비고' },
      { k: 'lot', t: '로트' }
    ],
    items: [
      { k: 'code', t: '품목코드' },
      { k: 'grp', t: '분류' },
      { k: 'cat', t: '하위분류' },
      { k: 'n', t: '품명' },
      { k: 'spec', t: '규격' },
      { k: 'unit', t: '단위' },
      { k: 'o', t: '원산지' },
      { k: 'b', t: '브랜드' },
      { k: 'store', t: '보관방법' }
    ],
    partners: [
      { k: 'n', t: '거래처명' },
      { k: 'a', t: '사업자번호' },
      { k: 'own', t: '담당자' },
      { k: 'tel', t: '연락처' },
      { k: 'item', t: '비고' }
    ],
    expiry: [
      { k: 'n', t: '품명' },
      { k: 'cat', t: '분류' },
      { k: 'wh', t: '보관창고' },
      { k: 'v', t: '업체' },
      { k: 'status', t: '상태' }
    ]
  };
  A.FILTER_DEFS = DEFS;

  function fDef(scope, key) {
    var d = DEFS[scope] || [], i;
    for (i = 0; i < d.length; i++) if (d[i].k === key) return d[i];
    return null;
  }
  A.fDef = fDef;

  /* ------------------------------ 상태 ------------------------------ */
  function fHost(scope) {
    if (scope === 'stock') return (S.stk = S.stk || {});
    if (scope === 'history') return (S.hist = S.hist || {});
    if (scope === 'items') return (S.if_ = S.if_ || {});
    if (scope === 'expiry') return (S.exf = S.exf || {});
    return (S.pf_ = S.pf_ || {});
  }
  A.fList = function (scope) {
    var host = fHost(scope);
    if (!Array.isArray(host.fl)) host.fl = [];
    return host.fl;
  };
  A.fSet = function (scope, rows) { fHost(scope).fl = rows || []; };
  A.fActive = function (scope) {
    var n = 0;
    A.fList(scope).forEach(function (r) { if (r && r.f && String(r.v == null ? '' : r.v).trim()) n++; });
    return n;
  };

  /* -------------------- 기본 검색 조건 (계정·화면별 localStorage) --------------------
     키: mirs.v33.fdef.<계정이메일|guest>.<scope>
     값: [{f:'원산지', v:'호주'}, {f:'육류', v:''}]  — 0줄([])도 정상 저장값이다.
     저장값이 아예 없으면 null, 0줄을 저장했으면 [] 이다 (둘을 구분한다). */
  function fdefKey(scope) {
    var em = (S.user && S.user.email) ? String(S.user.email).trim().toLowerCase() : 'guest';
    return 'mirs.v33.fdef.' + (em || 'guest') + '.' + scope;
  }
  function fdefGet(scope) {
    var raw;
    try { raw = localStorage.getItem(fdefKey(scope)); } catch (e) { return null; }
    if (raw == null) return null;
    var arr;
    try { arr = JSON.parse(raw); } catch (e) { return null; }
    if (!Array.isArray(arr)) return null;
    var out = [], i, r;
    for (i = 0; i < arr.length; i++) {
      r = arr[i];
      if (!r || typeof r.f !== 'string' || !r.f) continue;
      out.push({ f: r.f, v: String(r.v == null ? '' : r.v) });
    }
    return out;
  }
  function fdefSet(scope, rows) {
    try { localStorage.setItem(fdefKey(scope), JSON.stringify(rows || [])); return true; }
    catch (e) { return false; }
  }
  A.fDefRows = fdefGet;
  A.fDefKey = fdefKey;

  /* ------------------------------ 매칭 ------------------------------ */
  function lc(v) { return String(v == null ? '' : v).toLowerCase(); }
  function oneHit(val, needle) {
    if (Array.isArray(val)) {
      for (var i = 0; i < val.length; i++) if (lc(val[i]).indexOf(needle) >= 0) return true;
      return false;
    }
    return lc(val).indexOf(needle) >= 0;
  }
  /* rows: [{f, v}] / doc: {필드키: 값 또는 값 배열} */
  A.fMatch = function (rows, doc) {
    if (!rows || !rows.length || !doc) return true;
    var groups = {}, order = [], i, j;
    for (i = 0; i < rows.length; i++) {
      var r = rows[i];
      var v = String(r && r.v != null ? r.v : '').trim();
      if (!r || !r.f || !v) continue;
      if (!groups[r.f]) { groups[r.f] = []; order.push(r.f); }
      groups[r.f].push(lc(v));
    }
    for (i = 0; i < order.length; i++) {
      var g = groups[order[i]], ok = false;
      for (j = 0; j < g.length; j++) if (oneHit(doc[order[i]], g[j])) { ok = true; break; }
      if (!ok) return false;
    }
    return true;
  };

  /* ------------------------------ 추천값 (실제 데이터) ------------------------------ */
  function uniq(arr, cap) {
    var seen = {}, out = [], i;
    for (i = 0; i < (arr || []).length; i++) {
      var v = String(arr[i] == null ? '' : arr[i]).trim();
      if (!v) continue;
      var k = v.toLowerCase();
      if (seen[k]) continue;
      seen[k] = 1; out.push(v);
      if (cap && out.length >= cap) break;
    }
    return out.sort(function (a, b) { return a.localeCompare(b, 'ko'); });
  }
  function each(arr, fn) { for (var i = 0; i < (arr || []).length; i++) fn(arr[i]); }

  function vals(scope, key) {
    var ST = S.ST || {}, FP = S.FP || {}, out = [];
    if (scope === 'stock') {
      if (key === 'n') { each(ST.lots, function (l) { out.push(l.n); }); each(FP.fps, function (p) { out.push(p.n); }); }
      else if (key === 'mt') each(ST.lots, function (l) { out.push(l.mt); });
      else if (key === 'o') each(ST.lots, function (l) { out.push(l.o); });
      else if (key === 'v') { each(ST.lots, function (l) { out.push(l.v); }); each(FP.fpLots, function (l) { out.push(l.sup); }); }
      else if (key === 'b') each(ST.lots, function (l) { out.push(l.b); });
      else if (key === 'wh') return ['냉동', '냉장'];
      else if (key === 'status') return ['재고 있음', '재고 없음', '미사용'];
      else if (key === 'code') { each(FP.fps, function (p) { out.push(p.code); }); each(FP.fpLots, function (l) { out.push(l.code); }); }
    } else if (scope === 'history') {
      if (key === 'n') { each(ST.logs, function (e) { out.push(e.n); }); each(FP.fpLogs, function (g) { out.push(g.n); }); }
      else if (key === 'cat') return ['원료육', '완제품', '부재료', '부자재·기타'];
      else if (key === 'kind') return ['입고', '출고', '해동', '재냉동'];
      else if (key === 'wh') return ['냉동', '냉장'];
      else if (key === 'partner') {
        each(ST.logs, function (e) { out.push(e.t === 'in' ? e.v : e.p); });
        each(FP.fpLogs, function (g) { out.push(g.p); });
      }
      else if (key === 'who') { each(ST.logs, function (e) { out.push(e.worker); }); each(FP.fpLogs, function (g) { out.push(g.worker); }); }
      else if (key === 'note') { each(ST.logs, function (e) { out.push(A.cleanNote(e.note)); }); each(FP.fpLogs, function (g) { out.push(A.cleanNote(g.note)); }); }
      else if (key === 'lot') { each(ST.logs, function (e) { out.push(ERP.moveName(e)); }); each(FP.fpLogs, function (g) { out.push(g.lot); }); }
    } else if (scope === 'items') {
      if (key === 'code') each(FP.fps, function (p) { out.push(p.code); });
      else if (key === 'grp') return ['원료육', '완제품', '부재료', '부자재'];
      else if (key === 'cat') each(FP.fps, function (p) { out.push(p.cat); });
      else if (key === 'n') { each(FP.fps, function (p) { out.push(p.n); }); each(ST.lots, function (l) { out.push(l.n); }); }
      else if (key === 'spec') each(FP.fps, function (p) { out.push(p.spec); });
      else if (key === 'unit') each(FP.fps, function (p) { out.push(p.unit); });
      else if (key === 'o') each(ST.lots, function (l) { out.push(l.o); });
      else if (key === 'b') each(ST.lots, function (l) { out.push(l.b); });
      else if (key === 'store') return ['냉동', '냉장'];
    } else if (scope === 'partners') {
      var rows = A.partnerRows ? A.partnerRows() : [];
      /* v3.5.5 — 미사용 거래처는 추천 후보에서 빼되, 거래처 화면을 「미사용」으로 보고 있을 때는 넣는다 */
      if (A.partnerOff && !(S.pf_ && S.pf_.use === 'off')) {
        rows = rows.filter(function (p) { return !A.partnerOff(p.key); });
      }
      if (key === 'n') each(rows, function (p) { out.push(p.n); });
      else if (key === 'a') each(rows, function (p) { out.push(p.a); });
      else if (key === 'own') each(rows, function (p) { out.push(p.own); });
      else if (key === 'tel') each(rows, function (p) { out.push(p.tel); });
      else if (key === 'item') each(rows, function (p) { out.push(p.item); });
    } else if (scope === 'expiry') {
      if (key === 'n') { each(ST.lots, function (l) { out.push(l.n); }); each(FP.fpLots, function (l) { out.push(l.n); }); }
      else if (key === 'cat') return ['원료육', '완제품', '부재료', '부자재'];
      else if (key === 'wh') return ['냉동', '냉장'];
      else if (key === 'v') { each(ST.lots, function (l) { out.push(l.v); }); each(FP.fpLots, function (l) { out.push(l.sup); }); }
      else if (key === 'status') return ['경과', 'D-7 이내', 'D-30 이내', '정상', '미등록'];
    }
    return uniq(out, 400);
  }
  A.fValues = vals;

  /* ------------------------------ 검색줄 [필터] + 칩 ------------------------------ */
  var ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true">' +
    '<path d="M4 7h8"/><circle cx="15" cy="7" r="2.2"/><path d="M18 7h2"/>' +
    '<path d="M4 17h3"/><circle cx="10" cy="17" r="2.2"/><path d="M13 17h7"/></svg>';

  /* [필터] 버튼 — 재고 · 입출고 · 품목 · 거래처 어디서나 같은 규격 */
  A.fBarBtn = function (scope) {
    var n = A.fActive(scope);
    return '<button type="button" class="btn sm fbtn' + (n ? ' on' : '') + '" data-act="fOpen" data-v="' + scope + '" aria-haspopup="dialog" title="검색 조건">' +
      ICON + '<span>필터</span>' + (n ? '<b class="fnum">' + n + '</b>' : '') + '</button>';
  };
  /* 적용된 조건 칩 + 초기화 */
  A.fBarChips = function (scope) {
    var rows = A.fList(scope), n = A.fActive(scope), i;
    if (!n) return '';
    var h = '<span class="fchips">';
    for (i = 0; i < rows.length; i++) {
      var r = rows[i];
      var v = String(r && r.v != null ? r.v : '').trim();
      if (!r || !r.f || !v) continue;
      var def = fDef(scope, r.f);
      h += '<span class="fchip">' + esc(def ? def.t : r.f) + ': <b>' + esc(v) + '</b>' +
        '<button type="button" class="fx" data-act="fDrop" data-v="' + scope + ':' + i + '" aria-label="' + esc((def ? def.t : r.f) + ' 조건 빼기') + '">×</button></span>';
    }
    h += '</span><button type="button" class="btn sm ghost fclear" data-act="fClear" data-v="' + scope + '">초기화</button>';
    return h;
  };
  A.fBar = function (scope) { return A.fBarBtn(scope) + A.fBarChips(scope); };

  /* ------------------------------ 「검색 조건」 팝업 ------------------------------ */
  function dlHTML(scope, key) {
    var list = vals(scope, key);
    if (!list.length) return '';
    return '<datalist id="fdl_' + scope + '_' + key + '">' + list.map(function (v) {
      return '<option value="' + esc(v) + '"></option>';
    }).join('') + '</datalist>';
  }

  function rowHTML(scope, defs, f, v) {
    var opts = '<option value="">항목 선택</option>' + defs.map(function (x) {
      return '<option value="' + x.k + '"' + (x.k === f ? ' selected' : '') + '>' + esc(x.t) + '</option>';
    }).join('');
    return '<select class="inp fsel" aria-label="검색 항목">' + opts + '</select>' +
      '<input class="inp fval" type="text" autocomplete="off" placeholder="검색값 입력" value="' + esc(v || '') + '"' +
      (f ? ' list="fdl_' + scope + '_' + f + '"' : '') + '>' +
      '<button type="button" class="fdel" aria-label="조건 삭제">×</button>';
  }

  /* extra — 화면 고유의 빠른 필터(유형·분류·기간)를 같은 창 위쪽에 얹는다 */
  function openFilterA(scope, extra) {
    extra = extra || {};
    var defs = DEFS[scope] || [];
    var cur = A.fList(scope).map(function (r) { return { f: r.f, v: r.v }; });
    var body = '<p class="fhint">' + (extra.hint || '필요한 조건만 추가해서 사용하세요.') + '</p>' +
      (extra.before || '') +
      (extra.before ? '<div class="fsec">검색 조건 더하기</div>' : '') +
      '<div class="frows" id="fRows"></div>' +
      '<p class="fempty" id="fEmpty" hidden>조건이 없습니다. 아래 <b>＋ 조건 추가</b>나 <b>추가할 검색 조건</b>에서 담으세요.</p>' +
      '<button type="button" class="fadd" id="fAdd">＋ 조건 추가</button>' +
      '<div class="fsec">추가할 검색 조건</div>' +
      '<div class="fquick" id="fQuick">' + defs.map(function (x) {
        return '<button type="button" class="chip soft fq" data-f="' + x.k + '">' + esc(x.t) + '</button>';
      }).join('') + '</div>' +
      defs.map(function (x) { return dlHTML(scope, x.k); }).join('');

    A.openSheet({
      title: extra.title || '검색 조건', size: extra.size || 'narrow', body: body,
      footer: '<button class="btn ghost" data-x="reset" type="button">초기화</button>' +
        '<button class="btn ghost fdef" data-x="saveDef" type="button" title="지금 이 구성으로 다음에도 열리게 저장">기본값으로 저장</button>' +
        '<div class="spacer"></div>' +
        '<button class="btn primary" data-x="apply" type="button">검색</button>',
      mount: function (box, sh) {
        var rowsEl = box.querySelector('#fRows');
        var quickEl = box.querySelector('#fQuick');
        var emptyEl = box.querySelector('#fEmpty');

        function syncEmpty() {
          if (emptyEl) emptyEl.hidden = rowsEl.querySelectorAll('.frow').length > 0;
        }
        function readRows(withValueOnly) {
          var out = [];
          Array.prototype.forEach.call(rowsEl.querySelectorAll('.frow'), function (r) {
            var f = r.querySelector('.fsel').value;
            var v = r.querySelector('.fval').value.trim();
            if (!f) return;
            if (withValueOnly && !v) return;
            out.push({ f: f, v: v });
          });
          return out;
        }
        function syncQuick() {
          if (!quickEl) return;
          var used = {};
          Array.prototype.forEach.call(rowsEl.querySelectorAll('.frow'), function (r) {
            var f = r.querySelector('.fsel').value;
            if (f) used[f] = 1;
          });
          Array.prototype.forEach.call(quickEl.querySelectorAll('.fq'), function (b) {
            if (used[b.getAttribute('data-f')]) b.classList.add('on'); else b.classList.remove('on');
          });
        }
        function addRow(f, v, focus) {
          var d = document.createElement('div');
          d.className = 'frow';
          d.innerHTML = rowHTML(scope, defs, f || '', v || '');
          var sel = d.querySelector('.fsel'), inp = d.querySelector('.fval'), del = d.querySelector('.fdel');
          sel.addEventListener('change', function () {
            var k = sel.value;
            if (k) inp.setAttribute('list', 'fdl_' + scope + '_' + k);
            else inp.removeAttribute('list');
            syncQuick();
            if (!inp.value) inp.focus();
          });
          del.addEventListener('click', function () { d.parentNode.removeChild(d); syncQuick(); syncEmpty(); });
          rowsEl.appendChild(d);
          if (focus) { try { (sel.value ? inp : sel).focus(); } catch (e) { } }
          syncQuick();
          syncEmpty();
          return d;
        }
        function fillRows(list) {
          rowsEl.innerHTML = '';
          (list || []).forEach(function (r) { addRow(r.f, r.v, false); });
          syncQuick();
          syncEmpty();
        }
        function addQuick(f) {
          /* 항목을 아직 안 고른 빈 줄이 있으면 그 줄을 채운다. 없으면 새 줄을 더한다 */
          var empty = null;
          Array.prototype.forEach.call(rowsEl.querySelectorAll('.frow'), function (r) {
            if (!empty && !r.querySelector('.fsel').value) empty = r;
          });
          if (empty) {
            var sel = empty.querySelector('.fsel'), inp = empty.querySelector('.fval');
            sel.value = f;
            inp.setAttribute('list', 'fdl_' + scope + '_' + f);
            syncQuick();
            inp.focus();
            return;
          }
          addRow(f, '', true);
        }

        /* 적용 중인 조건이 있으면 그것부터 · 없으면 저장한 기본값 · 그것도 없으면 빈 1줄 */
        var saved = fdefGet(scope);
        fillRows(cur.length ? cur : (saved === null ? [{ f: '', v: '' }] : saved));

        box.querySelector('#fAdd').onclick = function () {
          var d = addRow('', '', true);
          d.scrollIntoView({ block: 'nearest' });
        };
        if (quickEl) quickEl.addEventListener('click', function (e) {
          var b = e.target.closest ? e.target.closest('.fq') : null;
          if (!b) return;
          addQuick(b.getAttribute('data-f'));
        });
        /* 초기화 — 저장한 기본값이 있으면 그 구성으로, 없으면 빈 1줄로 */
        box.querySelector('[data-x="reset"]').onclick = function () {
          var d = fdefGet(scope);
          fillRows(d === null ? [{ f: '', v: '' }] : d);
          if (d && d.length) A.toast('저장한 기본값으로 되돌렸습니다. (' + d.length + '개)', 'ok');
        };
        /* 기본값으로 저장 — 지금 줄 구성을 그대로 저장한다 (0줄도 저장 · 닫지 않는다) */
        box.querySelector('[data-x="saveDef"]').onclick = function () {
          var out = readRows(false);
          if (!fdefSet(scope, out)) { A.toast('이 브라우저에서는 기본값을 저장할 수 없습니다.', 'err'); return; }
          A.toast('기본 검색 조건을 저장했습니다. (' + out.length + '개)', 'ok');
        };
        box.querySelector('[data-x="apply"]').onclick = function () {
          var out = readRows(true);
          A.fSet(scope, out);
          if (extra.apply) extra.apply(box);
          sh.close();
          A.render();
        };
        if (extra.mount) try { extra.mount(box, sh); } catch (e) { console.error(e); }
      }
    });
  }

  /* ==========================================================================
     B안 — 폰 「검색 조건」 (v3.5.2)
     --------------------------------------------------------------------------
     · 안내 박스 없이 상단 손잡이 + 슬림 헤더(제목 · ×)
     · 적용된 조건은 위쪽 칩으로. 지우기는 칩의 ×, 고치기는 칩 글씨를 누른다
     · [항목 ▾][값 입력][＋] 한 줄 바로 아래에 추천 후보(일치 항목 · 최근/자주 쓴 항목)
       를 붙여 두어 후보를 한 번 탭하면 칩이 담긴다
     · 초기화 · 기본값으로 저장 · 적용(N) 은 시트 바닥 고정 바
     · 처음 열 때 자동 포커스 없음 — 입력칸을 누르기 전에는 키보드가 마음대로 올라오지 않는다
     PC 는 v3.5.1 그대로인 openFilterA 를 쓴다
     ========================================================================== */
  function fselKey(scope) {
    var em = (S.user && S.user.email) ? String(S.user.email).trim().toLowerCase() : 'guest';
    return 'mirs.v352.fsel.' + (em || 'guest') + '.' + scope;
  }
  function freqKey(scope) {
    var em = (S.user && S.user.email) ? String(S.user.email).trim().toLowerCase() : 'guest';
    return 'mirs.v352.frec.' + (em || 'guest') + '.' + scope;
  }
  /* 최근·자주 담은 값 — { '필드\u0001값': 횟수 } */
  function freqGet(scope) {
    var raw, o;
    try { raw = localStorage.getItem(freqKey(scope)); } catch (e) { return {}; }
    if (!raw) return {};
    try { o = JSON.parse(raw); } catch (e) { return {}; }
    return (o && typeof o === 'object') ? o : {};
  }
  function freqBump(scope, rows) {
    var o = freqGet(scope), i, keys;
    for (i = 0; i < (rows || []).length; i++) {
      var r = rows[i];
      if (!r || !r.f) continue;
      var v = String(r.v == null ? '' : r.v).trim();
      if (!v) continue;
      var k = r.f + '\u0001' + v.toLowerCase();
      o[k] = (Number(o[k]) || 0) + 1;
    }
    keys = Object.keys(o);
    if (keys.length > 240) {
      keys.sort(function (a, b) { return (Number(o[b]) || 0) - (Number(o[a]) || 0); });
      var keep = {};
      keys.slice(0, 160).forEach(function (k) { keep[k] = o[k]; });
      o = keep;
    }
    try { localStorage.setItem(freqKey(scope), JSON.stringify(o)); } catch (e) { }
  }
  /* 그 항목의 값 후보 — 타이핑한 글자에 맞는 것 + 최근·자주 담은 것이 위로 */
  function candList(scope, key, typed, cap) {
    var pool = vals(scope, key) || [];
    var freq = freqGet(scope), pre = String(key || '') + '\u0001';
    var q = lc(String(typed == null ? '' : typed).trim());
    var seen = {}, out = [], i, v;
    function add(val, cnt) {
      var k = lc(val);
      if (!k || seen[k]) return;
      seen[k] = 1;
      out.push({ v: val, n: Number(cnt) || 0, pre: q ? (k.indexOf(q) === 0 ? 0 : 1) : 0 });
    }
    for (i = 0; i < pool.length; i++) {
      v = String(pool[i] == null ? '' : pool[i]).trim();
      if (!v) continue;
      if (q && lc(v).indexOf(q) < 0) continue;
      add(v, freq[pre + lc(v)]);
    }
    /* 지금 목록에는 없어도 전에 담았던 값은 최근 후보로 남긴다 */
    Object.keys(freq).forEach(function (k) {
      if (k.indexOf(pre) !== 0) return;
      var val = k.slice(pre.length);
      if (!val || seen[val]) return;
      if (q && val.indexOf(q) < 0) return;
      add(val, freq[k]);
    });
    out.sort(function (a, b) {
      if (a.pre !== b.pre) return a.pre - b.pre;
      if (a.n !== b.n) return b.n - a.n;
      return a.v.localeCompare(b.v, 'ko');
    });
    return out.slice(0, cap || (q ? 24 : 12));
  }

  function openFilterB(scope, extra) {
    extra = extra || {};
    var defs = DEFS[scope] || [];
    function copy(r) { return { f: r.f, v: String(r.v == null ? '' : r.v) }; }
    function real(rows) {
      return (rows || []).filter(function (r) {
        return r && r.f && fDef(scope, r.f) && String(r.v == null ? '' : r.v).trim();
      }).map(copy);
    }

    /* 지금 적용 중인 조건 → 없으면 저장한 기본값 */
    var applied = real(A.fList(scope));
    var state = applied.length ? applied : real(fdefGet(scope));

    var lastF = '';
    try { lastF = localStorage.getItem(fselKey(scope)) || ''; } catch (e) { }
    if (!fDef(scope, lastF)) lastF = fDef(scope, 'n') ? 'n' : ((defs[0] && defs[0].k) || '');

    var opts = '<option value="">항목 선택</option>' + defs.map(function (x) {
      return '<option value="' + x.k + '"' + (x.k === lastF ? ' selected' : '') + '>' + esc(x.t) + '</option>';
    }).join('');

    var body =
      (extra.hint ? '<p class="fbhint">' + esc(extra.hint) + '</p>' : '') +
      (extra.before || '') +
      '<div class="fbchips" id="fChips"></div>' +
      '<p class="fbempty" id="fChipsEmpty">조건이 없습니다.</p>' +
      '<div class="fedit">' +
      '<select class="inp fsel" id="fSel" aria-label="검색 항목">' + opts + '</select>' +
      '<input class="inp fval" id="fVal" type="text" autocomplete="off" enterkeyhint="done" placeholder="검색값" aria-label="검색값">' +
      '<button class="fadbtn" id="fAdd" type="button" aria-label="조건 담기" title="조건 담기">＋</button>' +
      '</div>' +
      '<div class="frecs" id="fRecs"></div>';

    A.openSheet({
      title: extra.title || '검색 조건', size: extra.size || 'narrow', body: body, noFocus: true,
      footer: '<button class="btn ghost" data-x="reset" type="button">초기화</button>' +
        '<button class="btn ghost fdef" data-x="saveDef" type="button" title="지금 이 구성으로 다음에도 열리게 저장">기본값으로 저장</button>' +
        '<div class="spacer"></div>' +
        '<button class="btn primary fapply" data-x="apply" type="button">적용<b class="fbN" hidden>0</b></button>',
      mount: function (box, sh) {
        box.classList.add('fbt');
        var chipsEl = box.querySelector('#fChips');
        var emptyEl = box.querySelector('#fChipsEmpty');
        var selEl = box.querySelector('#fSel');
        var valEl = box.querySelector('#fVal');
        var recEl = box.querySelector('#fRecs');
        var nEl = box.querySelector('.fapply .fbN');

        function lab(f) { var d = fDef(scope, f); return d ? d.t : f; }
        function paintChips() {
          chipsEl.innerHTML = state.map(function (r, i) {
            return '<span class="fbchip">' +
              '<button type="button" class="fbct" data-i="' + i + '" title="눌러서 고치기">' + esc(lab(r.f)) + ': <b>' + esc(r.v) + '</b></button>' +
              '<button type="button" class="fbx" data-i="' + i + '" aria-label="' + esc(lab(r.f) + ' ' + r.v + ' 조건 빼기') + '">×</button></span>';
          }).join('');
          emptyEl.hidden = state.length > 0;
          chipsEl.hidden = !state.length;
        }
        function paintN() {
          if (!nEl) return;
          nEl.hidden = !state.length;
          nEl.textContent = '(' + state.length + ')';
        }
        function paintRecs() {
          var f = selEl.value;
          if (!f) { recEl.innerHTML = '<p class="fbnote">항목을 고르면 그 항목의 값 후보가 나옵니다.</p>'; return; }
          var typed = valEl.value.trim();
          var pool = vals(scope, f) || [];
          var list = candList(scope, f, typed, typed ? 24 : 12);
          var head = typed ? '일치 ' + list.length + '건' : '추천 후보';
          if (!typed) {
            /* 값이 너무 많으면 전에 담았던 값만 (알파벳 무더기는 소음) */
            if (pool.length > 14) { list = list.filter(function (c) { return c.n > 0; }); head = '최근·자주 쓴 값'; }
            else head = '후보 ' + list.length + '개';
          }
          var h = '';
          if (!list.length) {
            h += '<p class="fbnote">' + (typed
              ? '일치하는 값이 없습니다. 입력한 값을 그대로 ＋로 담거나, 다른 글자를 입력하세요.'
              : '값을 입력하고 ＋를 누르면 조건으로 담깁니다.') + '</p>';
          } else {
            h += '<div class="frech">' + head + '</div>';
            h += '<div class="frecl">' + list.map(function (c) {
              return '<button class="frec' + (c.n ? ' hot' : '') + '" type="button" data-v="' + esc(c.v) + '">' +
                '<span class="frv">' + esc(c.v) + '</span>' +
                (c.n ? '<span class="frn">최근</span>' : '') +
                '<span class="fra">추가</span></button>';
            }).join('') + '</div>';
          }
          recEl.innerHTML = h;
        }
        function commit(v) {
          var f = selEl.value, val = String(v == null ? valEl.value : v).trim();
          if (!f) { A.toast('항목을 먼저 고르세요.', 'err'); try { selEl.focus(); } catch (e) { } return; }
          if (!val) { A.toast('검색값을 입력하세요.', 'err'); try { valEl.focus(); } catch (e) { } return; }
          var dup = -1;
          state.forEach(function (r, i) { if (r.f === f && lc(r.v) === lc(val)) dup = i; });
          if (dup >= 0) { A.toast('이미 담은 조건입니다.', 'err'); return; }
          state.push({ f: f, v: val });
          valEl.value = '';
          paintChips(); paintN(); paintRecs();
          /* 담긴 것이 바로 보이도록 — 칩이 위로 밀려 안 보이면 "눌러도 안 된다"로 보인다 */
          try { chipsEl.scrollIntoView({ block: 'nearest' }); } catch (e) { }
          A.toast(lab(f) + ' ' + val + ' — 조건에 담았습니다.', 'ok', 1600);
          try { valEl.focus(); } catch (e) { }
        }

        selEl.addEventListener('change', function () {
          try { localStorage.setItem(fselKey(scope), selEl.value || ''); } catch (e) { }
          paintRecs();
          if (!valEl.value) { try { valEl.focus(); } catch (e) { } }
        });
        valEl.addEventListener('input', paintRecs);
        valEl.addEventListener('keydown', function (e) {
          if (e.key === 'Enter') { e.preventDefault(); commit(); }
        });
        box.querySelector('#fAdd').onclick = function () { commit(); };
        recEl.addEventListener('click', function (e) {
          var b = e.target.closest ? e.target.closest('.frec') : null;
          if (b) commit(b.getAttribute('data-v'));
        });
        chipsEl.addEventListener('click', function (e) {
          var x = e.target.closest ? e.target.closest('.fbx') : null;
          if (x) {
            state.splice(Number(x.getAttribute('data-i')), 1);
            paintChips(); paintN(); paintRecs();
            return;
          }
          var t = e.target.closest ? e.target.closest('.fbct') : null;
          if (!t) return;
          var i = Number(t.getAttribute('data-i')), r = state[i];
          if (!r) return;
          state.splice(i, 1);
          selEl.value = r.f; valEl.value = r.v;
          paintChips(); paintN(); paintRecs();
          try { valEl.focus(); valEl.select(); } catch (e2) { }
        });

        /* 초기화 — 저장한 기본값이 있으면 그 구성으로, 없으면 비운다 */
        box.querySelector('[data-x="reset"]').onclick = function () {
          var d = fdefGet(scope);
          state = real(d);
          paintChips(); paintN(); paintRecs();
          if (d && d.length) A.toast('저장한 기본값으로 되돌렸습니다. (' + state.length + '개)', 'ok');
          else A.toast('검색 조건을 비웠습니다.', 'ok');
        };
        /* 기본값으로 저장 — 지금 칩 구성을 그대로 저장한다 (0개도 저장 · 닫지 않는다) */
        box.querySelector('[data-x="saveDef"]').onclick = function () {
          if (!fdefSet(scope, state.map(copy))) { A.toast('이 브라우저에서는 기본값을 저장할 수 없습니다.', 'err'); return; }
          A.toast('기본 검색 조건을 저장했습니다. (' + state.length + '개)', 'ok');
        };
        box.querySelector('[data-x="apply"]').onclick = function () {
          A.fSet(scope, state.map(copy));
          freqBump(scope, state);
          if (extra.apply) extra.apply(box);
          sh.close();
          A.render();
        };

        paintChips(); paintN(); paintRecs();
        if (extra.mount) try { extra.mount(box, sh); } catch (e) { console.error(e); }
      }
    });
  }

  /* 폰은 B안, PC 는 v3.5.1 그대로 */
  function openFilter(scope, extra) {
    if (A.isMobile()) return openFilterB(scope, extra);
    return openFilterA(scope, extra);
  }

  /* ------------------------------ 동작 ------------------------------ */
  A.fOpenSheet = openFilter;
  A.act('fOpen', function (v) { openFilter(v || 'stock'); });
  A.act('fClear', function (v) {
    A.fSet(v, []);
    A.render();
    A.toast('검색 조건을 지웠습니다.', 'ok');
  });
  A.act('fDrop', function (v) {
    var p = String(v || '').split(':'), scope = p[0], idx = Number(p[1]);
    var rows = A.fList(scope);
    if (isNaN(idx) || idx < 0 || idx >= rows.length) return;
    rows.splice(idx, 1);
    A.render();
  });
})();
