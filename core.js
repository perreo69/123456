/* ============================================================================
   원료육 입출고 ERP · Supabase 연동 웹앱
   ----------------------------------------------------------------------------
   이 파일은 세 부분으로 나뉩니다.
     CORE : 순수 계산(재고 합계·정렬·CSV). 화면/DOM/네트워크를 건드리지 않는다.
     API  : Supabase Auth(로그인) + PostgREST(조회) + RPC(저장/취소) + 실시간
     UI   : 화면 그리기와 입력 처리
   재고 계산과 검증은 Supabase의 tx_apply / tx_undo 함수가 한 트랜잭션에서
   처리합니다(POST /rest/v1/rpc/tx_apply). 그래서 PC와 폰에서 동시에 눌러도
   재고가 어긋나지 않습니다.
   ============================================================================ */

/* ============================== CONFIG ============================== */
var CONFIG = {
  SUPABASE_URL: 'https://gzufnyglmvgzqltepock.supabase.co',
  SUPABASE_ANON_KEY: 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Imd6dWZueWdsbXZnenFsdGVwb2NrIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTQ4NDg3NDAsImV4cCI6MjExMDQyNDc0MH0.xFxZA9BjTCLJMmhMUbm93CrSqfqtcAz_GCrkf4t4vCc',
  /* 실시간(웹소켓)이 막히면 이 주기로 다시 불러옵니다 */
  POLL_MS: 60000
};

/* ============================== CORE:START ============================== */
var ERP = (function () {
  'use strict';
  var EPS = 0.004;

  function r2(x) {
    var v = Math.round(Number(x) * 100) / 100;
    return v === 0 ? 0 : v;
  }
  function r0(x) { return Math.round(Number(x) || 0); }
  function nz(x) { return x === undefined || x === null ? '' : String(x); }
  function s(x) { return nz(x).replace(/^\s+|\s+$/g, ''); }
  function pad2(n) { return (n < 10 ? '0' : '') + n; }

  /* ---------- 대분류 / 소분류 ---------- */
  /* v5: 원료육 ERP에서는 대분류를 화면·표·폼·CSV 어디에도 보이지 않는다.
     DB(lots.major_category)에는 예전 값 호환을 위해 '원료육'만 조용히 유지한다. */
  var MAJORS = ['원료육', '완제품', '소스', '향신료', '야채', '부자재', '기타'];
  var MAJOR_DEFAULT = '원료육';
  /* 옛 대분류 이름은 새 일곱 구분으로 읽는다(DB 마이그레이션 없이 화면만 맞춤) */
  var MAJOR_OLD = { '완제품(자체생산)': '완제품', '완제품(매입)': '완제품', '완제품(외부매입)': '완제품',
    '야채/농산물': '야채', '야채류': '야채', '소스/양념': '소스', '부자재': '부자재', '부재료': '부자재' };
  function majorName(v) { var t = s(v); return MAJOR_OLD[t] || t || MAJOR_DEFAULT; }

  /* 옛 표기(돈/우/계/양)는 새 표기로 읽는다 (DB 마이그레이션 전 데이터도 안전하게) */
  var MEAT_OLD = { '돈': '돈육', '우': '우육', '계': '계육', '양': '양육' };
  var MEATS = ['돈육', '우육', '계육', '양육'];
  function meatName(v) {
    var t = s(v);
    return MEAT_OLD[t] || t;
  }

  /* 출고처 구분: 현장 / 업체 / 택배 / 기타 */
  var DEST_KEYS = ['site', 'vendor', 'courier', 'other'];
  var DEST_NAME = { site: '현장', vendor: '업체', courier: '택배', other: '기타' };
  var DEST_LABEL = { site: '생산품목', vendor: '업체명 (비고)', courier: '수령처·내역 (비고)', other: '사유 (비고)' };
  var DEST_HINT = {
    site: '현장(생산품목)으로 나간 물량입니다. 적은 생산품목이 입출고 내역의 생산품목 칸에 들어갑니다.',
    vendor: '업체로 판매·이동한 출고입니다. 구분은 [출고]로 기록되고, 업체명은 비고 칸에 적힙니다.',
    courier: '택배로 보낸 출고입니다. 구분은 [택배], 받는 곳·운송장은 비고 칸에 적힙니다.',
    other: '현장·업체·택배 밖의 출고입니다. 구분은 [기타], 사유는 비고 칸에 적힙니다.'
  };
  function destKey(v) {
    v = s(v);
    return Object.prototype.hasOwnProperty.call(DEST_NAME, v) ? v : 'site';
  }
  function destName(v) { return DEST_NAME[destKey(v)]; }

  function typeName(t) {
    return t === 'in' ? '입고' : (t === 'thaw' ? '해동' : (t === 're' ? '재냉동' : (t === 'base' ? '기초재고' : '출고')));
  }
  /* 입출고 내역의 구분은 6가지: 입고 · 출고(업체) · 해동 · 현장 · 택배 · 기타
     (재냉동은 되돌리는 내부 이동이라 '기타'로 묶고, 사유는 비고에 적는다) */
  var KIND_NAME = { in: '입고', vendor: '출고', thaw: '해동', site: '현장', courier: '택배', other: '기타' };
  var KIND_KEYS = ['in', 'vendor', 'thaw', 'site', 'courier', 'other'];
  function kindKey(e) {
    if (!e) return 'other';
    if (e.t === 'in') return 'in';
    if (e.t === 'thaw') return 'thaw';
    if (e.t === 'out') return destKey(e.dt);
    return 'other';
  }
  function kindName(e) { return KIND_NAME[kindKey(e)] || '기타'; }
  /* 생산품목 칸: 현장 출고의 생산품목, 해동의 생산품명만 적는다.
     업체·택배·기타 출고의 업체명·수령처·사유는 비고 칸으로 간다. */
  function prodOf(e) {
    if (!e) return '';
    if (e.t === 'thaw') return e.p || '';
    if (e.t === 'out' && destKey(e.dt) === 'site') return e.p || '';
    return '';
  }
  function noteOf(e) {
    if (!e) return '';
    var parts = [];
    if (e.t === 'out' && destKey(e.dt) !== 'site' && e.p) parts.push(e.p);
    if (e.note) parts.push(e.note);
    return parts.join(' · ').replace(/\s+/g, ' ');
  }
  function whName(w) { return w === 'C' ? '냉장고' : '냉동고'; }
  /* 창고 열: 이동은 어디서 → 어디로, 그 밖엔 재고가 있는 창고 */
  function moveName(e) {
    if (e.t === 'thaw') return '냉동고→냉장고';
    if (e.t === 're') return '냉장고→냉동고';
    return whName(e.w);
  }

  /* ---------- DB 행 → 화면용 상태 ---------- */
  /* 이력의 브랜드: 이력 행에 brand 값이 있으면 그것, 없으면 그 이력이 가리키는 로트의 브랜드.
     (tx_logs에는 브랜드 열이 없고, 브랜드는 로트(lots.brand)에만 있다) */
  function lotKey(n, v, i, e) {
    return [nz(n), nz(v), nz(i), nz(e)].join('\u0001');
  }
  function stateFrom(lotsRows, logRows) {
    var lots = [], logs = [], i, r;
    lotsRows = lotsRows || [];
    logRows = logRows || [];
    for (i = 0; i < lotsRows.length; i++) {
      r = lotsRows[i];
      lots.push({
        id: 'L' + r.id, dbid: Number(r.id), n: nz(r.product_name),
        major: majorName(r.major_category), mt: meatName(r.meat_type),
        o: nz(r.origin), v: nz(r.vendor), b: nz(r.brand),
        i: nz(r.in_date), e: nz(r.exp_date),
        fq: r2(r.frozen_qty), cq: r2(r.chilled_qty),
        price: r2(r.unit_price), up: nz(r.updated_at)
      });
    }
    /* 로트 id·로트 키 → 브랜드 (이력은 lot_id 또는 제품명·업체명·입고일·소비기한으로 로트를 찾는다) */
    var brandById = {}, brandByKey = {};
    for (i = 0; i < lots.length; i++) {
      var L = lots[i];
      if (!L.b) continue;
      if (brandById[L.dbid] === undefined) brandById[L.dbid] = L.b;
      var lk = lotKey(L.n, L.v, L.i, L.e);
      if (brandByKey[lk] === undefined) brandByKey[lk] = L.b;
    }
    for (i = 0; i < logRows.length; i++) {
      r = logRows[i];
      var pr = r2(r.unit_price);
      var lid2 = r.lot_id === null || r.lot_id === undefined ? '' : String(r.lot_id);
      var lbr = lid2 !== '' ? brandById[Number(lid2)] : undefined;
      if (!lbr) lbr = brandByKey[lotKey(r.product_name, r.vendor, r.in_date, r.exp_date)];
      var brand = nz(r.brand) || lbr || '';
      var lt = nz(r.tx_type) || 'out';
      var dtt = nz(r.dest_type);
      logs.push({
        id: 'H' + r.id, dbid: Number(r.id), d: nz(r.tx_date), w: nz(r.warehouse) || 'F',
        t: lt, n: nz(r.product_name),
        major: majorName(r.major_category), mt: meatName(r.meat_type),
        v: nz(r.vendor), b: brand, i: nz(r.in_date), e: nz(r.exp_date), k: r2(r.qty),
        price: pr, amt: r2(r.total_amount),
        p: nz(r.dest_detail), dt: dtt, note: nz(r.note),
        lid: lid2,
        worker: nz(r.worker_name), email: nz(r.worker_email),
        act: r.is_manual !== false, at: nz(r.created_at)
      });
    }
    return { lots: lots, logs: logs, loadedAt: Date.now() };
  }

  function lotValue(l) { return r0((l.fq + l.cq) * l.price); }

  function totals(st) {
    var f = 0, c = 0, lf = 0, lc = 0, live = 0, mine = 0, value = 0, i;
    for (i = 0; i < st.lots.length; i++) {
      var l = st.lots[i];
      f += l.fq; c += l.cq;
      value += (l.fq + l.cq) * l.price;
      if (l.fq > EPS) lf++;
      if (l.cq > EPS) lc++;
      if (l.fq > EPS || l.cq > EPS) live++;
    }
    for (i = 0; i < st.logs.length; i++) if (st.logs[i].act) mine++;
    return { frozen: r2(f), chilled: r2(c), liveFrozen: lf, liveChilled: lc, live: live, manual: mine, value: r0(value) };
  }

  function getLot(st, id) {
    for (var i = 0; i < st.lots.length; i++) if (st.lots[i].id === id) return st.lots[i];
    return null;
  }
  function getLog(st, id) {
    for (var i = 0; i < st.logs.length; i++) if (st.logs[i].dbid === Number(id)) return st.logs[i];
    return null;
  }
  function qtyOf(lot, wh) { return wh === 'F' ? lot.fq : lot.cq; }

  function sortLots(a, b) {
    var an = a.e || '9999-99-99', bn = b.e || '9999-99-99';
    if (an !== bn) return an < bn ? -1 : 1;
    var ai = a.i || '9999-99-99', bi = b.i || '9999-99-99';
    if (ai !== bi) return ai < bi ? -1 : 1;
    return a.v < b.v ? -1 : (a.v > b.v ? 1 : 0);
  }

  /* ---------- 표 컬럼 정의 (머리글 · 정렬 · 필터가 모두 여기서 나온다) ---------- */
  var LOT_COLS = [
    { k: 'mt', t: '육류', w: 96 },
    { k: 'n', t: '제품명', w: 156 },
    { k: 'o', t: '원산지', w: 90 },
    { k: 'v', t: '업체명', w: 104 },
    { k: 'b', t: '브랜드', w: 84 },
    { k: 'i', t: '입고일', w: 96 },
    { k: 'e', t: '소비기한', w: 104 },
    { k: 'qty', t: '재고(kg)', w: 104, num: true },
    { k: 'price', t: '입고단가(원/kg)', w: 112, num: true },
    { k: 'amt', t: '재고금액(원)', w: 112, num: true }
  ];
  var LOG_COLS = [
    { k: 'd', t: '날짜', w: 92 },
    { k: 't', t: '구분', w: 74 },
    { k: 'n', t: '제품명', w: 142 },
    { k: 'v', t: '업체명', w: 100 },
    { k: 'b', t: '브랜드', w: 80 },
    { k: 'i', t: '입고일', w: 92 },
    { k: 'e', t: '소비기한', w: 100 },
    { k: 'k', t: '중량(kg)', w: 80, num: true },
    { k: 'inp', t: '입고단가(원/kg)', w: 96, num: true },
    { k: 'outp', t: '출고단가(원/kg)', w: 96, num: true },
    { k: 'amt', t: '금액(원)', w: 108, num: true },
    { k: 'prod', t: '생산품목', w: 128 },
    { k: 'note', t: '비고', w: 158 },
    { k: 'worker', t: '작업자', w: 78 }
  ];
  function lotCols(wh) {
    var out = [], i, c;
    for (i = 0; i < LOT_COLS.length; i++) {
      c = LOT_COLS[i];
      out.push({ k: c.k, t: c.k === 'qty' ? (wh === 'F' ? '냉동고 재고(kg)' : '냉장고 재고(kg)') : c.t,
        w: c.w, num: !!c.num });
    }
    return out;
  }
  function colDef(list, k) {
    for (var i = 0; i < list.length; i++) if (list[i].k === k) return list[i];
    return null;
  }

  /* 셀에 들어가는 값 (정렬·필터·표시가 같은 값을 쓴다) */
  function lotCell(l, k, wh) {
    if (k === 'mt') return l.mt;
    if (k === 'n') return l.n;
    if (k === 'o') return l.o;
    if (k === 'v') return l.v;
    if (k === 'b') return l.b;
    if (k === 'i') return l.i;
    if (k === 'e') return l.e;
    if (k === 'qty') return qtyOf(l, wh);
    if (k === 'price') return l.price;
    if (k === 'amt') return r0(qtyOf(l, wh) * l.price);
    return '';
  }
  function logCell(e, k) {
    if (k === 'd') return e.d;
    if (k === 't') return kindName(e);
    if (k === 'n') return e.n;
    if (k === 'v') return e.v;
    if (k === 'b') return e.b;
    if (k === 'i') return e.i;
    if (k === 'e') return e.e;
    if (k === 'k') return e.k;
    /* 입고단가·출고단가를 나눠 둔다: 입고 건은 입고단가만, 출고 건은 출고단가만, 해동·재냉동은 둘 다 비운다 */
    if (k === 'inp') return e.t === 'in' ? e.price : '';
    if (k === 'outp') return e.t === 'out' ? e.price : '';
    if (k === 'amt') return e.amt;
    if (k === 'prod') return prodOf(e);
    if (k === 'note') return noteOf(e);
    if (k === 'worker') return e.worker;
    return '';
  }
  /* 필터에 쓰는 값 키 (빈 값은 '-') */
  function cellKey(v) {
    var t = s(v);
    return t === '' ? '-' : t;
  }

  function cmpVal(a, b, numeric) {
    if (numeric) return (Number(a) || 0) - (Number(b) || 0);
    return String(a).localeCompare(String(b), 'ko');
  }

  /* 컬럼 필터: cols = { 컬럼키: [허용값...] }, 비었으면 통과 */
  function passCols(cols, getter) {
    if (!cols) return true;
    for (var k in cols) {
      if (!Object.prototype.hasOwnProperty.call(cols, k)) continue;
      var allow = cols[k];
      if (!allow || !allow.length) continue;
      var v = cellKey(getter(k));
      var hit = false;
      for (var i = 0; i < allow.length; i++) if (String(allow[i]) === v) { hit = true; break; }
      if (!hit) return false;
    }
    return true;
  }

  /* 컬럼에 실제로 나오는 값 목록 (필터 체크박스) */
  function uniqValues(rows, k, cell) {
    var out = [], seen = {}, i, v;
    for (i = 0; i < rows.length; i++) {
      v = cellKey(cell(rows[i], k));
      if (seen[v]) continue;
      seen[v] = 1;
      out.push(v);
    }
    out.sort(function (a, b) {
      var na = /^-?[\d.]+$/.test(a), nb = /^-?[\d.]+$/.test(b);
      if (na && nb) return Number(a) - Number(b);
      return a.localeCompare(b, 'ko');
    });
    return out;
  }

  /* ---------- 기간 ---------- */
  function dateAdd(dstr, days) {
    var m = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(s(dstr));
    if (!m) return '';
    var t = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])));
    t.setUTCDate(t.getUTCDate() + Number(days || 0));
    return t.getUTCFullYear() + '-' + pad2(t.getUTCMonth() + 1) + '-' + pad2(t.getUTCDate());
  }
  function inRange(d, from, to) {
    var v = s(d);
    if (!s(from) && !s(to)) return true;
    if (!v) return false;
    if (s(from) && v < s(from)) return false;
    if (s(to) && v > s(to)) return false;
    return true;
  }
  /* 오늘 / 이번주(월~일) / 이번달 / 유통임박(30일) */
  function presetRange(key, todayStr) {
    var t = s(todayStr);
    if (key === 'today') return { from: t, to: t };
    if (key === 'week') {
      var m = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(t);
      if (!m) return { from: '', to: '' };
      var dow = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]))).getUTCDay();
      var back = (dow + 6) % 7;
      return { from: dateAdd(t, -back), to: dateAdd(t, 6 - back) };
    }
    if (key === 'month') return monthRange(t);
    if (key === 'soon') return { from: t, to: dateAdd(t, 30) };
    return { from: '', to: '' };
  }
  function monthRange(todayStr) {
    var t = s(todayStr);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(t)) return { from: '', to: '' };
    var first = t.slice(0, 8) + '01';
    var next = dateAdd(first, 32).slice(0, 8) + '01';
    return { from: first, to: dateAdd(next, -1) };
  }
  function rangeOf(key, todayStr) {
    if (key === 'month') return monthRange(todayStr);
    return presetRange(key, todayStr);
  }

  /* ---------- 기간 선택 달력 도우미 (2개월 팝업) ---------- */
  function ymd(y, m, d) {
    return String(y) + '-' + pad2(Number(m)) + '-' + pad2(Number(d));
  }
  function ymOf(dstr) {
    var m = /^(\d{4})-(\d{1,2})/.exec(s(dstr) || '');
    return m ? { y: Number(m[1]), m: Number(m[2]) } : { y: 0, m: 0 };
  }
  function lastDay(y, m) {
    return new Date(Date.UTC(Number(y), Number(m), 0)).getUTCDate();
  }
  function monthRangeOf(y, m) {
    return { from: ymd(y, m, 1), to: ymd(y, m, lastDay(y, m)) };
  }
  function fmtKorDate(dstr) {
    var m = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(s(dstr));
    if (!m) return '-';
    return m[1] + '년 ' + Number(m[2]) + '월 ' + Number(m[3]) + '일';
  }
  function fmtKorMonth(y, m) { return Number(y) + '년 ' + Number(m) + '월'; }
  var WEEK_NAMES = ['일', '월', '화', '수', '목', '금', '토'];

  /* 달력 한 달치: 7일×여러 주. inMonth=false 는 앞·뒤 달 날짜 */
  function monthMatrix(y, m) {
    y = Number(y); m = Number(m);
    if (!(m >= 1 && m <= 12)) return [];
    var first = new Date(Date.UTC(y, m - 1, 1));
    var startDow = first.getUTCDay();
    var start = Date.UTC(y, m - 1, 1 - startDow);
    var weeks = [], w = [], i, d, dm, dy;
    for (i = 0; i < 42; i++) {
      d = new Date(start + i * 86400000);
      dy = d.getUTCFullYear(); dm = d.getUTCMonth() + 1;
      w.push({ d: ymd(dy, dm, d.getUTCDate()), day: d.getUTCDate(), y: dy, m: dm,
        inMonth: dm === m && dy === y, dow: d.getUTCDay() });
      if (w.length === 7) { weeks.push(w); w = []; }
    }
    while (weeks.length > 4) {
      var last = weeks[weeks.length - 1], any = false;
      for (i = 0; i < last.length; i++) if (last[i].inMonth) any = true;
      if (any) break;
      weeks.pop();
    }
    return weeks;
  }

  /* 기간 선택 팝업의 빠른 버튼 (그림과 같은 3줄) */
  var PERIOD_QUICK = [
    [['today', '오늘'], ['yesterday', '전일'], ['week', '주간'], ['prevweek', '전주'],
      ['month', '당월'], ['prevmonth', '전월'], ['year', '올해']],
    [['h1', '상반기'], ['h2', '하반기'], ['q1', '1/4분기'], ['q2', '2/4분기'],
      ['q3', '3/4분기'], ['q4', '4/4분기'], ['uptoday', '오늘까지']],
    [['m1', '1월'], ['m2', '2월'], ['m3', '3월'], ['m4', '4월'], ['m5', '5월'], ['m6', '6월'],
      ['m7', '7월'], ['m8', '8월'], ['m9', '9월'], ['m10', '10월'], ['m11', '11월'], ['m12', '12월']]
  ];

  /* key → { from, to }  (baseYear 는 팝업의 기준연도)
     today: 오늘 · yesterday: 전일 · week/prevweek: 주간/전주(월~일)
     month/prevmonth: 당월/전월 · year/h1/h2/q1~q4/uptoday: 기준연도 기준
     m1~m12: 기준연도의 그 달 */
  function periodRange(key, todayStr, baseYear) {
    var t = s(todayStr);
    var y = Number(baseYear) || Number(t.slice(0, 4)) || 2026;
    if (key === 'today') return { from: t, to: t };
    if (key === 'yesterday') { var yd = dateAdd(t, -1); return { from: yd, to: yd }; }
    if (key === 'week') return presetRange('week', t);
    if (key === 'prevweek') return presetRange('week', dateAdd(t, -7));
    if (key === 'month') return monthRange(t);
    if (key === 'prevmonth') return monthRange(dateAdd(monthRange(t).from, -1));
    if (key === 'year') return { from: ymd(y, 1, 1), to: ymd(y, 12, 31) };
    if (key === 'h1') return { from: ymd(y, 1, 1), to: ymd(y, 6, 30) };
    if (key === 'h2') return { from: ymd(y, 7, 1), to: ymd(y, 12, 31) };
    if (/^q[1-4]$/.test(key)) {
      var q = Number(key.slice(1));
      return { from: ymd(y, (q - 1) * 3 + 1, 1), to: ymd(y, q * 3, lastDay(y, q * 3)) };
    }
    if (key === 'uptoday') {
      var sameYear = t && t.slice(0, 4) === String(y);
      return { from: ymd(y, 1, 1), to: sameYear ? t : ymd(y, 12, 31) };
    }
    if (/^m(1[0-2]|[1-9])$/.test(key)) {
      var mm = Number(key.slice(1));
      return monthRangeOf(y, mm);
    }
    return { from: '', to: '' };
  }
  /* 그 기간이 어떤 빠른 버튼과 같은지 (팝업에서 선택 표시) */
  function periodKeyOf(from, to, todayStr, baseYear) {
    var all = [], i, j;
    for (i = 0; i < PERIOD_QUICK.length; i++) for (j = 0; j < PERIOD_QUICK[i].length; j++) all.push(PERIOD_QUICK[i][j][0]);
    for (i = 0; i < all.length; i++) {
      var r = periodRange(all[i], todayStr, baseYear);
      if (r.from === s(from) && r.to === s(to)) return all[i];
    }
    return '';
  }

  /* ---------- 재고 묶음 ---------- */
  /* opt: { major, dateField:'in'|'exp', from, to, cols, sortKey, sortDir } */
  function filterLots(st, wh, q, showZero, opt) {
    opt = opt || {};
    var rows = [], i, l, qq = s(q).toLowerCase();
    for (i = 0; i < st.lots.length; i++) {
      l = st.lots[i];
      if (!showZero && qtyOf(l, wh) <= EPS) continue;
      var base = opt.dateField === 'exp' ? l.e : l.i;
      if (!inRange(base, opt.from, opt.to)) continue;
      if (qq) {
        /* v7: 파텔 ↔ PATEL 처럼 한↔영 브랜드를 서로 찾는다 */
        if (!textHit([l.n, l.v, l.o, l.i, l.b, l.e, l.mt].join(' '), q)) continue;
      }
      if (!passCols(opt.cols, function (k) { return lotCell(l, k, wh); })) continue;
      rows.push(l);
    }
    return rows;
  }

  /* 제품명 묶음 + 정렬. wh 재고가 0인 로트는 showZero 일 때만. */
  function grouped(st, wh, q, showZero, opt) {
    opt = opt || {};
    var rows = filterLots(st, wh, q, showZero, opt);
    var i, j, groups = {}, order = [], out = [];
    for (i = 0; i < rows.length; i++) {
      var k = rows[i].n;
      if (!groups[k]) { groups[k] = []; order.push(k); }
      groups[k].push(rows[i]);
    }
    order.sort(function (a, b) { return a.localeCompare(b, 'ko'); });
    if (opt.sortKey === 'n' && opt.sortDir === -1) order.reverse();

    var sk = opt.sortKey, sd = opt.sortDir === -1 ? -1 : 1;
    var def = sk && colDef(LOT_COLS, sk);
    for (i = 0; i < order.length; i++) {
      var list = groups[order[i]];
      if (sk && sk !== 'n') {
        list.sort(function (a, b) {
          var c = cmpVal(lotCell(a, sk, wh), lotCell(b, sk, wh), def && def.num);
          if (c !== 0) return sd * c;
          return sortLots(a, b);
        });
      } else {
        list.sort(sortLots);
      }
      var sum = 0, live = 0, amt = 0;
      for (j = 0; j < list.length; j++) {
        sum += qtyOf(list[j], wh);
        amt += qtyOf(list[j], wh) * list[j].price;
        if (qtyOf(list[j], wh) > EPS) live++;
      }
      out.push({ name: order[i], lots: list, sum: r2(sum), live: live, amt: r0(amt) });
    }
    return out;
  }

  function countLive(st, wh) {
    var n = 0;
    for (var i = 0; i < st.lots.length; i++) if (qtyOf(st.lots[i], wh) > EPS) n++;
    return n;
  }

  /* ---------- 입출고 내역 필터/정렬 ---------- */
  function sortLogsDesc(logs) {
    var out = logs.slice();
    out.sort(function (a, b) {
      if (a.d !== b.d) return a.d < b.d ? 1 : -1;
      return (b.dbid || 0) - (a.dbid || 0);
    });
    return out;
  }
  function sortLogsAsc(logs) {
    var out = logs.slice();
    out.sort(function (a, b) {
      if (a.d !== b.d) return a.d < b.d ? -1 : 1;
      return (a.dbid || 0) - (b.dbid || 0);
    });
    return out;
  }

  /* opt: { q, type(구분 6종 키), from, to, cols, sortKey, sortDir } */
  function filterLogs(st, opt) {
    opt = opt || {};
    var out = [], i, e, qq = s(opt.q).toLowerCase();
    for (i = 0; i < st.logs.length; i++) {
      e = st.logs[i];
      if (opt.type && opt.type !== 'all' && kindKey(e) !== opt.type) continue;
      if (!inRange(e.d, opt.from, opt.to)) continue;
      if (qq) {
        if (!textHit([e.n, e.v, e.b, e.p, e.note, e.i, e.d, e.worker, kindName(e),
          e.t === 'out' ? destName(e.dt) : '', e.mt].join(' '), opt.q)) continue;
      }
      if (!passCols(opt.cols, function (k) { return logCell(e, k); })) continue;
      out.push(e);
    }
    if (opt.sortKey) {
      var def = colDef(LOG_COLS, opt.sortKey), sd = opt.sortDir === -1 ? -1 : 1;
      out.sort(function (a, b) {
        var c = cmpVal(logCell(a, opt.sortKey), logCell(b, opt.sortKey), def && def.num);
        if (c !== 0) return sd * c;
        return (b.dbid || 0) - (a.dbid || 0);
      });
    } else {
      out = sortLogsDesc(out);
    }
    return out;
  }

  /* ==========================================================================
     v7 — 축산 브랜드 한↔영 사전 + 한글 검색 보조(초성·음역)
     같은 브랜드를 파텔로 쳐도 PATEL 로, PATEL 로 쳐도 파텔로 찾는다.
     ========================================================================== */
  var BRANDS = [
    { en: 'PATEL', ko: '파텔' },
    { en: 'SWIFT', ko: '스위프트' },
    { en: 'KILCOY', ko: '킬코이' },
    { en: 'TYSON', ko: '타이슨' },
    { en: 'IBP', ko: '아이비피' },
    { en: 'ABP', ko: '에이비피' },
    { en: 'CARGILL', ko: '카길' },
    { en: 'DANISH CROWN', ko: '데니쉬크라운', alt: ['데니시크라운'] },
    { en: "PILGRIM'S", ko: '필그림', alt: ['PILGRIMS', '필그림스'] },
    { en: 'RIBASAM', ko: '리바삼' },
    { en: 'SEARA', ko: '씨에라', alt: ['시에라'] },
    { en: 'SADIA', ko: '사디아' },
    { en: 'AURORA', ko: '오로라' },
    { en: 'BRF', ko: '비알에프' },
    { en: 'DODRAM', ko: '도드람', alt: ['도드람푸드'] },
    { en: 'HARIM', ko: '하림' },
    { en: 'JBS', ko: '제이비에스' },
    { en: 'VION', ko: '비온' },
    { en: 'TONNIES', ko: '퇴니스', alt: ['TÖNNIES'] },
    { en: 'EL POZO', ko: '엘포소' },
    { en: 'TEYS', ko: '테이스', alt: ['티스'] },
    { en: 'SILVER FERN', ko: '실버펀', alt: ['실버펀팜스'] },
    { en: 'GREENLEA', ko: '그린리' },
    { en: 'SMITHFIELD', ko: '스미스필드' },
    { en: 'CHERRYBRO', ko: '체리부로' },
    { en: 'MANIKER', ko: '마니커' },
    /* 실무에서 함께 쓰는 브랜드 */
    { en: 'KEKEN', ko: '케켄' },
    { en: 'AGROSUPER', ko: '아그로슈퍼' },
    { en: 'SEABOARD', ko: '씨보드' },
    { en: 'ROSIDER', ko: '로시데르' },
    { en: 'CRV', ko: '씨알브이' },
    { en: 'AMH', ko: '에이엠에이치' },
    { en: 'IFT', ko: '아이에프티' },
    { en: 'HKFOODS', ko: '에이치케이푸즈', alt: ['HK FOODS'] },
    { en: 'RALPHS', ko: '랄프스' },
    { en: 'GREEN MOUNTAIN', ko: '그린마운틴' },
    { en: 'INDIANA', ko: '인디아나' },
    { en: 'WESTPORT', ko: '웨스트포트' }
  ];
  /* 비교용 정규화: 대문자 + 공백·따옴표·가운뎃점·붙임표 제거 ('Pilgrim\'s' → 'PILGRIMS') */
  function brandNorm(v) {
    return s(v).toUpperCase().replace(/[\s'`´’".,·\-_()]/g, '');
  }
  var BRAND_INDEX = {};      /* 정규화 토큰 → 사전 항목 */
  var BRAND_EN = [];         /* 표준 영문 브랜드 목록 (자동완성) */
  (function () {
    for (var i = 0; i < BRANDS.length; i++) {
      var b = BRANDS[i];
      b.tokens = [b.en, b.ko].concat(b.alt || []);
      b.keys = [];
      for (var j = 0; j < b.tokens.length; j++) {
        var k = brandNorm(b.tokens[j]);
        if (!k) continue;
        b.keys.push(k);
        if (!BRAND_INDEX[k]) BRAND_INDEX[k] = b;
      }
      BRAND_EN.push(b.en);
    }
  })();
  /* 검색어를 브랜드 사전으로 넓힌다: '파텔' → [파텔, PATEL] / 'patel' → [PATEL, 파텔] */
  function brandTerms(q) {
    var out = [], seen = {}, push = function (v) {
      var t = brandNorm(v);
      if (!t || seen[t]) return;
      seen[t] = 1; out.push(t);
    };
    var raw = s(q);
    if (!raw) return out;
    push(raw);
    var n = brandNorm(raw);
    if (!n) return out;
    var hit = BRAND_INDEX[n];
    if (hit) { for (var i = 0; i < hit.keys.length; i++) push(hit.keys[i]); return out; }
    if (n.length >= 2) {
      for (var j = 0; j < BRANDS.length; j++) {
        var keys = BRANDS[j].keys, on = false;
        for (var k = 0; k < keys.length; k++) {
          if (keys[k].length >= 2 && (keys[k].indexOf(n) >= 0 || n.indexOf(keys[k]) >= 0)) { on = true; break; }
        }
        if (on) for (var m = 0; m < keys.length; m++) push(keys[m]);
      }
    }
    return out;
  }
  /* 표준 영문 브랜드명 (모르면 입력값 그대로) */
  function brandStandard(v) {
    var raw = s(v);
    if (!raw) return '';
    var part = raw.split('/')[0];
    var hit = BRAND_INDEX[brandNorm(raw)] || BRAND_INDEX[brandNorm(part)];
    return hit ? hit.en : raw;
  }
  function brandKoOf(v) {
    var hit = BRAND_INDEX[brandNorm(String(v).split('/')[0])] || BRAND_INDEX[brandNorm(v)];
    return hit ? hit.ko : '';
  }
  function brandList() { return BRAND_EN.slice(); }

  /* ---------- 한글 검색 보조 ---------- */
  var CHO = ['ㄱ', 'ㄲ', 'ㄴ', 'ㄷ', 'ㄸ', 'ㄹ', 'ㅁ', 'ㅂ', 'ㅃ', 'ㅅ', 'ㅆ', 'ㅇ', 'ㅈ', 'ㅉ', 'ㅊ', 'ㅋ', 'ㅌ', 'ㅍ', 'ㅎ'];
  /* 문자열의 초성만: '파텔' → 'ㅍㅌ' */
  function chosung(v) {
    var t = s(v), out = '', i, c;
    for (i = 0; i < t.length; i++) {
      c = t.charCodeAt(i);
      if (c >= 0xAC00 && c <= 0xD7A3) out += CHO[Math.floor((c - 0xAC00) / 588)];
      else if (c >= 0x3131 && c <= 0x314E) out += t.charAt(i);
      else out += ' ';
    }
    return out;
  }
  /* 한글 → 로마자(국어의 로마자 표기법 축약) : 사전에 없는 브랜드도 '파텔'→'patel' 로 맞춰 본다 */
  var R_CHO = ['g', 'kk', 'n', 'd', 'tt', 'r', 'm', 'b', 'pp', 's', 'ss', '', 'j', 'jj', 'ch', 'k', 't', 'p', 'h'];
  var R_JUNG = ['a', 'ae', 'ya', 'yae', 'eo', 'e', 'yeo', 'ye', 'o', 'wa', 'wae', 'oe', 'yo', 'u', 'wo', 'we', 'wi', 'yu', 'eu', 'ui', 'i'];
  var R_JONG = ['', 'k', 'k', 'ks', 'n', 'nj', 'nh', 't', 'l', 'lk', 'lm', 'lb', 'ls', 'lt', 'lp', 'lh', 'm', 'p', 'ps', 't', 't', 'ng', 't', 't', 'k', 't', 'p', 'h'];
  function romanizeKo(v) {
    var t = s(v), out = '', i, c;
    for (i = 0; i < t.length; i++) {
      c = t.charCodeAt(i);
      if (c >= 0xAC00 && c <= 0xD7A3) {
        var n = c - 0xAC00;
        out += R_CHO[Math.floor(n / 588)] + R_JUNG[Math.floor((n % 588) / 28)] + R_JONG[n % 28];
      } else out += t.charAt(i);
    }
    return out;
  }
  /* 검색어 하나가 글뭉치에 걸리는지 — 직접 포함 + 브랜드 사전 + 초성 + 음역 */
  function textHit(hay, q) {
    var qq = s(q);
    if (!qq) return true;
    var h = s(hay);
    if (!h) return false;
    var hl = h.toLowerCase(), ql = qq.toLowerCase();
    if (hl.indexOf(ql) >= 0) return true;
    var hn = brandNorm(h).toLowerCase(), qn = brandNorm(qq).toLowerCase();
    if (hn && qn && hn.indexOf(qn) >= 0) return true;
    var terms = brandTerms(qq), i;
    for (i = 0; i < terms.length; i++) {
      var tk = terms[i].toLowerCase();
      if (tk !== qn && (hl.indexOf(tk) >= 0 || hn.indexOf(tk) >= 0)) return true;
    }
    if (/^[ㄱ-ㅎ]+$/.test(qq) && chosung(h).indexOf(qq) >= 0) return true;
    if (/[가-힣]/.test(qq)) {
      var rq = romanizeKo(qq).replace(/[^a-z0-9]/gi, '').toLowerCase();
      if (rq.length >= 3 && hn.indexOf(rq) >= 0) return true;
    }
    return false;
  }

  /* ==========================================================================
     v7 — 거래명세표 (A4 인쇄)
       o = { kind:'meat'|'fp'|'voucher', ref, logs, fpLogs }
     ref 의 날짜 + 거래처가 같은 출고를 묶어 품목 줄을 만들고,
     직접 입력한 매출 전표는 전표 금액 한 줄로 채운다.
     ========================================================================== */
  var STMT_MERGE = true;
  function stmtLine(o) {
    var qty = Math.round((Number(o.qty) || 0) * 1000) / 1000;
    var price = r0(o.price);
    var supply = r0(o.supply);
    if (!supply && qty > 0 && price > 0) supply = Math.round(qty * price);
    var vat = 0;
    if (o.tax === 'tax') vat = (o.vat === undefined || o.vat === null) ? Math.round(supply * VAT_RATE) : r0(o.vat);
    return {
      name: s(o.name), spec: s(o.spec), qty: qty, unit: s(o.unit) || 'kg',
      price: price, supply: supply, vat: vat, total: r0(supply + vat), note: s(o.note)
    };
  }
  function stmtSum(lines) {
    var supply = 0, vat = 0, total = 0, i;
    for (i = 0; i < lines.length; i++) { supply += lines[i].supply; vat += lines[i].vat; total += lines[i].total; }
    return { supply: r0(supply), vat: r0(vat), total: r0(total) };
  }
  /* 같은 품목·규격·단가는 한 줄로 합친다 (로트가 여러 개여도 명세표는 한 줄) */
  function stmtMerge(lines) {
    if (!STMT_MERGE) return lines;
    var out = [], map = {}, i, k, l;
    for (i = 0; i < lines.length; i++) {
      l = lines[i];
      k = [l.name, l.spec, l.price, l.unit].join('\u0001');
      if (!map[k]) { map[k] = { name: l.name, spec: l.spec, qty: 0, unit: l.unit, price: l.price, supply: 0, vat: 0, total: 0, note: l.note }; out.push(map[k]); }
      var t = map[k];
      t.qty = Math.round((t.qty + l.qty) * 1000) / 1000;
      t.supply += l.supply; t.vat += l.vat; t.total += l.total;
      if (!t.note && l.note) t.note = l.note;
    }
    for (i = 0; i < out.length; i++) { out[i].supply = r0(out[i].supply); out[i].vat = r0(out[i].vat); out[i].total = r0(out[i].total); }
    return out;
  }
  function stmtMeat(o) {
    var ref = o.ref || {}, d = s(ref.d), partner = s(ref.p), rows = [], i, e;
    for (i = 0; i < (o.logs || []).length; i++) {
      e = o.logs[i];
      if (e.t !== 'out') continue;
      if (d && s(e.d) !== d) continue;
      if (partner && s(e.p) !== partner) continue;
      rows.push(stmtLine({
        name: e.n, spec: whName(e.w) + (e.mt ? ' · ' + e.mt : ''), qty: e.k, unit: 'kg',
        price: e.price, supply: e.amt, tax: 'free', note: noteOf(e)
      }));
    }
    return rows;
  }
  function stmtFp(o) {
    var ref = o.ref || {}, d = s(ref.d), partner = s(ref.p), rows = [], i, g;
    for (i = 0; i < (o.fpLogs || []).length; i++) {
      g = o.fpLogs[i];
      if (g.undone || g.t !== 'OUT') continue;
      if (d && s(g.d) !== d) continue;
      if (partner && s(g.p) !== partner) continue;
      rows.push(stmtLine({
        name: g.n, spec: g.spec, qty: g.q, unit: g.unit || '개',
        price: g.outp, supply: g.amt, tax: 'tax', note: g.note
      }));
    }
    return rows;
  }
  function stmtVoucher(o) {
    var v = o.ref || {};
    return [stmtLine({
      name: v.note || (v.t === 'purchase' ? '매입' : '매출'), spec: '',
      qty: 0, unit: '', price: 0, supply: v.supply, vat: v.vat, tax: v.tax === 'free' ? 'free' : 'tax',
      note: v.note || ''
    })];
  }
  /* kind = 'meat' | 'fp' | 'voucher' */
  function stmtData(o) {
    o = o || {};
    var kind = o.kind || 'meat', ref = o.ref || {};
    var lines = [], date = '', partner = '', srcName = '출고';
    if (kind === 'meat') {
      lines = stmtMeat(o); date = s(ref.d); partner = s(ref.p); srcName = '원료육 출고';
    } else if (kind === 'fp') {
      lines = stmtFp(o); date = s(ref.d); partner = s(ref.p); srcName = '완제품 출고';
    } else {
      lines = stmtVoucher(o); date = s(ref.d); partner = s(ref.partner); srcName = '전표';
    }
    lines = stmtMerge(lines);
    var sum = stmtSum(lines);
    var tax = 'free';
    for (var i = 0; i < lines.length; i++) if (lines[i].vat > 0) tax = 'tax';
    return {
      date: date, partner: partner, tax: tax, lines: lines,
      supply: sum.supply, vat: sum.vat, total: sum.total,
      source: srcName, note: s(ref.note)
    };
  }

  /* v10 — 한 거래(전표 여러 건)의 품목 줄들을 한 장의 거래명세표로 묶는다 */
  function stmtGroupData(v, lines) {
    v = v || {};
    var out = [], sum, i, l, tax = 'free';
    for (i = 0; i < (lines || []).length; i++) {
      l = lines[i] || {};
      out.push(stmtLine({
        name: l.name, spec: l.spec, qty: l.qty, unit: l.unit, price: l.price,
        supply: l.supply, vat: l.vat, tax: l.tax === 'free' ? 'free' : 'tax', note: l.note
      }));
      if (out[out.length - 1].vat > 0) tax = 'tax';
    }
    sum = stmtSum(out);
    return {
      date: s(v.d), partner: s(v.partner), tax: tax, lines: out,
      supply: sum.supply, vat: sum.vat, total: sum.total,
      source: '전표', note: s(v.note)
    };
  }

  /* ---------- CSV ---------- */
  function csvQuote(rows) {
    var out = [], r, c, cells, v;
    for (r = 0; r < rows.length; r++) {
      cells = [];
      for (c = 0; c < rows[r].length; c++) {
        v = rows[r][c] === null || rows[r][c] === undefined ? '' : String(rows[r][c]);
        cells.push('"' + v.replace(/"/g, '""') + '"');
      }
      out.push(cells.join(','));
    }
    return out.join('\r\n');
  }

  /* 입출고 내역 CSV — 날짜, 구분, 제품명, 업체명, 브랜드, 입고일, 소비기한, 중량, 입고단가, 출고단가, 금액, 생산품목, 비고, 작업자 */
  function csv(st) {
    var head = ['날짜', '구분', '제품명', '업체명', '브랜드', '입고일', '소비기한', '중량(kg)',
      '입고단가(원/kg)', '출고단가(원/kg)', '금액(원)', '생산품목', '비고', '작업자'];
    var rows = [head];
    var list = sortLogsDesc(st.logs);
    for (var i = 0; i < list.length; i++) {
      var e = list[i];
      var isIn = e.t === 'in', isOut = e.t === 'out';
      rows.push([
        e.d, adjOf(e.note) ? '재고조정' : kindName(e), e.n, e.v, e.b || '', e.i, e.e, Number(e.k).toFixed(2),
        isIn ? Number(e.price || 0).toFixed(2) : '',
        isOut ? Number(e.price || 0).toFixed(2) : '',
        r0(e.amt),
        prodOf(e), noteOf(e), e.worker || ''
      ]);
    }
    return csvQuote(rows);
  }

  /* 재고 CSV — 제품명, 육류, 원산지, 업체명, 브랜드, 입고일, 소비기한, 재고(kg), 단가, 금액 */
  function stockCsv(st, wh) {
    var head = ['제품명', '육류', '원산지', '업체명', '브랜드', '입고일', '소비기한',
      wh === 'F' ? '냉동고 재고(kg)' : '냉장고 재고(kg)', '단가(원/kg)', '재고금액(원)'];
    var rows = [head];
    var groups = grouped(st, wh, '', false);
    for (var i = 0; i < groups.length; i++) {
      for (var j = 0; j < groups[i].lots.length; j++) {
        var l = groups[i].lots[j];
        var q = qtyOf(l, wh);
        if (q <= EPS) continue;
        rows.push([l.n, l.mt, l.o, l.v, l.b, l.i, l.e, Number(q).toFixed(2),
          Number(l.price || 0).toFixed(2), r0(q * l.price)]);
      }
    }
    return csvQuote(rows);
  }

  /* ==========================================================================
     실무 양식 내보내기
       · 사방넷 풀필먼트 엑셀입고   : 시트 '엑셀입고',   1행 헤더 8열
       · 경리나라 매출거래명세표     : 시트 '일괄등록',   1행 헤더 20열
     헤더 이름과 순서는 사용자가 준 원본 양식과 똑같이 맞춘다. 바꾸지 말 것.
     ========================================================================== */

  /* 'YYYY-MM-DD' → 'YYYYMMDD' (사방넷 소비기한·제조일자 형식) */
  function ymd8(v) {
    var m = /^(\d{4})-(\d{1,2})-(\d{1,2})/.exec(s(v));
    if (!m) return '';
    return m[1] + pad2(Number(m[2])) + pad2(Number(m[3]));
  }
  /* 'YYYY-MM-DD' → 'MMDD' (경리나라 품목월일 형식) */
  function mmdd(v) {
    var m = /^(\d{4})-(\d{1,2})-(\d{1,2})/.exec(s(v));
    if (!m) return '';
    return pad2(Number(m[2])) + pad2(Number(m[3]));
  }
  /* 값이 있는 것만 '/'로 잇는다 */
  function joinSlash(parts) {
    var out = [];
    for (var i = 0; i < parts.length; i++) {
      var v = s(parts[i]);
      if (v) out.push(v);
    }
    return out.join('/');
  }

  /* 이력 한 건이 가리키는 로트 (원산지·브랜드는 로트에만 있다) */
  function lotOf(st, e) {
    var i, l;
    if (e.lid) {
      for (i = 0; i < st.lots.length; i++) if (st.lots[i].id === 'L' + e.lid) return st.lots[i];
    }
    for (i = 0; i < st.lots.length; i++) {
      l = st.lots[i];
      if (l.n === e.n && l.v === e.v && l.i === e.i && l.e === e.e) return l;
    }
    return null;
  }

  /* 날짜 범위 조건 — opt.range: 'today' | 'range' | 'all' */
  function inDateRange(d, opt) {
    opt = opt || {};
    d = s(d);
    if (opt.range === 'all') return true;
    if (opt.range === 'range') {
      if (!s(opt.from) && !s(opt.to)) return true;
      if (s(opt.from) && d < s(opt.from)) return false;
      if (s(opt.to) && d > s(opt.to)) return false;
      return true;
    }
    return d === s(opt.today);
  }

  /* 사방넷 풀필먼트 '엑셀입고' 양식 — 헤더 8열 */
  var SABANG_HEAD = ['매입처', '출고상품코드', '출고상품명', '수량', '제조일자', '유통기한', '로케이션', '입고메모'];
  function sabangnetRows(st, opt) {
    opt = opt || {};
    var rows = [SABANG_HEAD.slice()];
    var list = sortLogsAsc(st.logs);
    for (var i = 0; i < list.length; i++) {
      var e = list[i];
      var isIn = e.t === 'in';
      var isThaw = e.t === 'thaw';
      if (!isIn && !(opt.thaw && isThaw)) continue;
      /* v52 — 재고조정 줄은 매입 양식에 넣지 않는다(들어온 물건이 아니라 장부 정정) */
      if (adjOf(e.note)) continue;
      if (!inDateRange(e.d, opt)) continue;
      var lot = lotOf(st, e);
      var qty = Math.abs(Number(e.k) || 0);
      if (!(qty > 0)) continue;
      /* 해동은 냉장고로 들어오는 입고라 로케이션을 냉장고로 적는다 */
      var wh = isThaw ? 'C' : e.w;
      rows.push([
        s(e.v),                                        /* 매입처 (업체명) */
        '',                                            /* 출고상품코드 */
        s(e.n),                                        /* 출고상품명 */
        qty,                                           /* 수량 (양수 kg) */
        '',                                            /* 제조일자 */
        ymd8(e.e),                                     /* 소비기한 YYYYMMDD */
        whName(wh),                                    /* 로케이션 냉동고 / 냉장고 */
        joinSlash([lot ? lot.o : '', lot ? lot.b : '', e.note]) /* 입고메모 원산지/브랜드/비고 */
      ]);
    }
    return rows;
  }

  /* 경리나라 '매출거래명세표 일괄등록' 양식 — 헤더 20열
     단가가 있으면 단가·공급가액·세액을 채운다 (부가세 별도면 10%) */
  var SALES_HEAD = ['거래일자', '구분', '거래처명', '사업자번호', '부가세구분', '프로젝트/현장', '창고',
    '품목월일', '품목코드', '품목명', '규격', '수량', '단위', '단가', '공급가액', '세액', '품목비고',
    '입금액', '인수자', '공통메모'];
  function salesRows(st, opt) {
    opt = opt || {};
    var vat = s(opt.vat) || '면세';
    var rows = [SALES_HEAD.slice()];
    var list = sortLogsAsc(st.logs);
    for (var i = 0; i < list.length; i++) {
      var e = list[i];
      if (e.t !== 'out') continue;
      if (!opt.allOut && e.dt !== 'vendor') continue;
      if (adjOf(e.note)) continue;   /* v52 — 재고조정은 매출이 아니다 */
      if (!inDateRange(e.d, opt)) continue;
      var qty = Math.abs(Number(e.k) || 0);
      if (!(qty > 0)) continue;
      var lot = lotOf(st, e);
      var price = Number(e.price || 0) > 0 ? Number(e.price) : (lot ? Number(lot.price || 0) : 0);
      var supply = r0(qty * price);
      var tax = vat === '별도' ? r0(supply * 0.1) : 0;
      rows.push([
        s(e.d),                                        /* 거래일자 YYYY-MM-DD */
        '사업자',                                      /* 구분 */
        s(e.p) || destName(e.dt),                      /* 거래처명 */
        '',                                            /* 사업자번호 */
        vat,                                           /* 부가세구분 면세/별도/없음 */
        e.dt === 'site' ? '현장' : '',                 /* 프로젝트/현장 */
        whName(e.w),                                   /* 창고 */
        mmdd(e.d),                                     /* 품목월일 MMDD */
        '',                                            /* 품목코드 */
        s(e.n),                                        /* 품목명 */
        joinSlash([lot ? lot.o : '', lot ? lot.b : '']), /* 규격 원산지/브랜드 */
        qty,                                           /* 수량 (양수) */
        'kg',                                          /* 단위 */
        price,                                         /* 단가 */
        supply,                                        /* 공급가액 */
        tax,                                           /* 세액 */
        s(e.note),                                     /* 품목비고 */
        '', '', ''                                     /* 입금액·인수자·공통메모 */
      ]);
    }
    return rows;
  }

  /* ---------- 입고 단가 이력 (가격 변동·오타 확인) ---------- */
  /* 같은 품목(대분류 포함)의 과거 입고 단가를 날짜·번호 순으로 모은다. 단가 0(미입력)은 뺀다. */
  function priceStats(st, name, major) {
    var key = s(name).toLowerCase();
    var res = { count: 0, last: 0, lastDate: '', prev: 0, prevDate: '', min: 0, max: 0, avg: 0,
      firstDate: '', first: 0 };
    if (!key) return res;
    var rows = [], i, e;
    for (i = 0; i < st.logs.length; i++) {
      e = st.logs[i];
      if (e.t !== 'in') continue;
      if (!(Number(e.price) > 0)) continue;
      if (s(e.n).toLowerCase() !== key) continue;
      if (major && major !== 'all' && e.major !== major) continue;
      rows.push(e);
    }
    rows.sort(function (a, b) {
      if (a.d !== b.d) return a.d < b.d ? -1 : 1;
      return (a.dbid || 0) - (b.dbid || 0);
    });
    if (!rows.length) return res;
    var sum = 0, min = Infinity, max = -Infinity;
    for (i = 0; i < rows.length; i++) {
      var p = Number(rows[i].price);
      sum += p;
      if (p < min) min = p;
      if (p > max) max = p;
    }
    var lastRow = rows[rows.length - 1];
    res.count = rows.length;
    res.min = r0(min);
    res.max = r0(max);
    res.avg = r0(sum / rows.length);
    res.last = r0(lastRow.price);
    res.lastDate = lastRow.d;
    res.first = r0(rows[0].price);
    res.firstDate = rows[0].d;
    if (rows.length > 1) {
      res.prev = r0(rows[rows.length - 2].price);
      res.prevDate = rows[rows.length - 2].d;
    }
    return res;
  }
  /* 새로 입력한 단가를 직전가와 비교 */
  function priceCompare(stat, price) {
    var p = Number(price) || 0;
    var res = { has: !!(stat && stat.count > 0), base: 0, delta: 0, pct: 0, dir: 'none', warn: false, warnAvg: false };
    if (!res.has || !(p > 0)) return res;
    var base = Number(stat.last) || 0;
    res.base = base;
    res.delta = r0(p - base);
    res.pct = base > 0 ? Math.round((p - base) / base * 1000) / 10 : 0;
    res.dir = p > base + 0.004 ? 'up' : (p < base - 0.004 ? 'down' : 'same');
    res.warn = base > 0 && Math.abs(res.pct) >= 30;
    res.warnAvg = Number(stat.avg) > 0 && Math.abs(Math.round((p - stat.avg) / stat.avg * 1000) / 10) >= 30;
    res.warn = res.warn || res.warnAvg;
    return res;
  }

  /* ---------- 입고 단가 변동 표 (v6) ----------
     tx_logs 의 입고(type='in', 단가>0)만 품목명으로 묶어 직전 입고가와 최근 입고가를 비교한다.
     입고가 2번 이상인 품목만 나온다(비교할 직전가가 있어야 변동을 말할 수 있다). */
  var CHG_COLS = [
    { k: 'n', t: '제품명', w: 160 },
    { k: 'mt', t: '육류', w: 92 },
    { k: 'v', t: '최근 업체', w: 128 },
    { k: 'prev', t: '직전 단가(원/kg)', w: 118, num: true },
    { k: 'last', t: '최근 단가(원/kg)', w: 118, num: true },
    { k: 'delta', t: '변동액(원/kg)', w: 112, num: true },
    { k: 'pct', t: '변동률(%)', w: 100, num: true },
    { k: 'd', t: '최근 입고일', w: 110 },
    { k: 'cnt', t: '입고 횟수', w: 86, num: true }
  ];
  function chgRows(st) {
    var byKey = {}, out = [], i, e, key, rows, j;
    var logs = (st && st.logs) || [];
    for (i = 0; i < logs.length; i++) {
      e = logs[i];
      if (e.t !== 'in') continue;
      if (!(Number(e.price) > 0)) continue;
      key = s(e.n).toLowerCase();
      if (!key) continue;
      if (!byKey[key]) byKey[key] = [];
      byKey[key].push(e);
    }
    for (key in byKey) {
      if (!Object.prototype.hasOwnProperty.call(byKey, key)) continue;
      rows = byKey[key];
      if (rows.length < 2) continue;
      rows.sort(function (a, b) {
        if (a.d !== b.d) return a.d < b.d ? -1 : 1;
        return (a.dbid || 0) - (b.dbid || 0);
      });
      var last = rows[rows.length - 1], prev = rows[rows.length - 2];
      var lp = Number(last.price) || 0, pp = Number(prev.price) || 0;
      var delta = r0(lp - pp);
      var pct = pp > 0 ? Math.round((lp - pp) / pp * 1000) / 10 : 0;
      out.push({
        n: last.n, mt: last.mt, v: last.v, prev: r0(pp), last: r0(lp),
        delta: delta, pct: pct, d: last.d, cnt: rows.length,
        dir: delta > 0 ? 'up' : (delta < 0 ? 'down' : 'same')
      });
    }
    out.sort(function (a, b) {
      var c = Math.abs(b.pct) - Math.abs(a.pct);
      if (c !== 0) return c;
      return a.d < b.d ? 1 : (a.d > b.d ? -1 : 0);
    });
    return out;
  }
  function chgCell(r, k) {
    if (k === 'n') return r.n;
    if (k === 'mt') return r.mt;
    if (k === 'v') return r.v;
    if (k === 'prev') return r.prev;
    if (k === 'last') return r.last;
    if (k === 'delta') return r.delta;
    if (k === 'pct') return r.pct;
    if (k === 'd') return r.d;
    if (k === 'cnt') return r.cnt;
    return '';
  }
  /* opt: { q, from, to, cols, sortKey, sortDir } — 정렬을 고르지 않으면 |변동률| 큰 순 */
  function filterChg(list, opt) {
    opt = opt || {};
    var out = [], i, r, qq = s(opt.q).toLowerCase();
    for (i = 0; i < (list || []).length; i++) {
      r = list[i];
      if (!inRange(r.d, opt.from, opt.to)) continue;
      if (qq) {
        if (!textHit([r.n, r.mt, r.v, r.d, String(r.prev), String(r.last)].join(' '), opt.q)) continue;
      }
      if (!passCols(opt.cols, function (k) { return chgCell(r, k); })) continue;
      out.push(r);
    }
    if (opt.sortKey) {
      var def = colDef(CHG_COLS, opt.sortKey), sd = opt.sortDir === -1 ? -1 : 1;
      out.sort(function (a, b) {
        var c = cmpVal(chgCell(a, opt.sortKey), chgCell(b, opt.sortKey), def && def.num);
        if (c !== 0) return sd * c;
        return Math.abs(b.pct) - Math.abs(a.pct);
      });
    } else {
      out.sort(function (a, b) {
        var c = Math.abs(b.pct) - Math.abs(a.pct);
        if (c !== 0) return c;
        return a.d < b.d ? 1 : (a.d > b.d ? -1 : 0);
      });
    }
    return out;
  }
  /* 같은 기간 원료육 현장(생산 투입) 출고 합계 — 완제품 자체생산 참고용 */
  function siteInput(st, from, to) {
    var cnt = 0, kg = 0, amt = 0, i, e;
    var logs = (st && st.logs) || [];
    for (i = 0; i < logs.length; i++) {
      e = logs[i];
      if (e.t !== 'out' || destKey(e.dt) !== 'site') continue;
      if (!inRange(e.d, from, to)) continue;
      cnt++;
      kg += Number(e.k) || 0;
      amt += Number(e.amt) || 0;
    }
    return { cnt: cnt, kg: r2(kg), amt: r0(amt) };
  }

  /* ==========================================================================
     v8 · 생산·원가 (현장 투입) + 입출고 → 회계 자동 연동
     ----------------------------------------------------------------------------
     현장 출고는 매출이 아니라 생산투입이다. 원료육(tx_logs, dest=현장)과
     완제품·부자재(박스·포장지·소스 등, fp_logs source=site)를 한데 모아
     일별·월별 투입금액과 품목별 실제 제조원가를 낸다.
     ========================================================================== */
  var FP_SITE_SRC = 'site';

  /* 자체생산 입고인가 — 거래처가 '자체생산'이거나 비고에 [자체생산]이 있다(기존 기록 호환) */
  function selfMadeLog(g) {
    if (!g || g.t !== 'IN') return false;
    if (s(g.p) === '자체생산') return true;
    return s(g.note).indexOf('[자체생산]') >= 0;
  }
  /* 완제품·부자재 현장소모(생산투입)인가 — source='site' 또는 예전 기록의 거래처 '현장…' */
  function isFpSiteUse(g) {
    if (!g || g.t !== 'OUT' || g.undone) return false;
    if (s(g.src) === FP_SITE_SRC) return true;
    return s(g.p).indexOf('현장') === 0;
  }

  /* 현장 투입 한 줄기 — 원료육 · 완제품·부자재를 같은 모양으로 만든다 */
  function siteCostRows(st) {
    var out = [], i, e, g;
    st = st || {};
    for (i = 0; i < (st.logs || []).length; i++) {
      e = st.logs[i];
      if (!e || e.t !== 'out' || destKey(e.dt) !== 'site') continue;
      out.push({
        kind: 'meat', id: e.dbid, d: nz(e.d), item: s(prodOf(e)), name: nz(e.n),
        qty: Number(e.k) || 0, unit: 'kg', amount: r0(e.amt), worker: nz(e.worker)
      });
    }
    for (i = 0; i < (st.fpLogs || []).length; i++) {
      g = st.fpLogs[i];
      if (!isFpSiteUse(g)) continue;
      out.push({
        kind: 'fp', id: g.id, d: nz(g.d), item: s(g.p).replace(/^현장\s*:?\s*/, ''), name: nz(g.n),
        qty: Number(g.q) || 0, unit: nz(g.unit) || '개', amount: r0(g.amt), worker: nz(g.worker)
      });
    }
    return out;
  }

  function prodRows(st, from, to) {
    var all = siteCostRows(st), out = [], i;
    for (i = 0; i < all.length; i++) if (inRange(all[i].d, from, to)) out.push(all[i]);
    return out;
  }

  /* 기간 전체 생산투입 요약 — 매출·미수금은 항상 0원(분리 집계) */
  function prodSummary(st, from, to) {
    var rows = prodRows(st, from, to);
    var meat = 0, fp = 0, cntM = 0, cntF = 0, i, r;
    for (i = 0; i < rows.length; i++) {
      r = rows[i];
      if (r.kind === 'meat') { meat += r.amount; cntM++; } else { fp += r.amount; cntF++; }
    }
    return { meat: r0(meat), fp: r0(fp), total: r0(meat + fp), cntM: cntM, cntF: cntF,
      cnt: cntM + cntF, sales: 0, rows: rows };
  }

  /* 일별·월별 생산투입 표 */
  function prodByPeriod(st, from, to, unit) {
    var rows = prodRows(st, from, to), map = {}, order = [], i, r, key;
    for (i = 0; i < rows.length; i++) {
      r = rows[i];
      key = unit === 'month' ? ymKey(r.d) : (s(r.d) || '날짜 없음');
      if (!map[key]) { map[key] = { period: key, meat: 0, fp: 0, total: 0, cnt: 0, cntM: 0, cntF: 0 }; order.push(key); }
      if (r.kind === 'meat') { map[key].meat += r.amount; map[key].cntM++; } else { map[key].fp += r.amount; map[key].cntF++; }
      map[key].cnt++;
    }
    var out = [];
    for (i = 0; i < order.length; i++) {
      r = map[order[i]];
      r.meat = r0(r.meat); r.fp = r0(r.fp); r.total = r0(r.meat + r.fp);
      out.push(r);
    }
    out.sort(function (a, b) { return a.period < b.period ? 1 : (a.period > b.period ? -1 : 0); });
    return out;
  }

  function normName(v) { return s(v).toLowerCase().replace(/\s+/g, ''); }
  function nameMatch(a, b) {
    var x = normName(a), y = normName(b);
    if (!x || !y) return false;
    return x === y || x.indexOf(y) >= 0 || y.indexOf(x) >= 0;
  }

  /* 품목별 실제 제조원가 — 생산품목으로 모은 현장 투입원가 ÷ 자체생산 입고수량 */
  function prodCostItems(st, from, to) {
    var rows = prodRows(st, from, to), map = {}, order = [], i, j, g, key;
    for (i = 0; i < rows.length; i++) {
      var r = rows[i];
      key = s(r.item);
      if (!map[key]) { map[key] = { item: key, cost: 0, cnt: 0, kg: 0, rows: [] }; order.push(key); }
      map[key].cost += r.amount;
      map[key].cnt++;
      if (r.kind === 'meat') map[key].kg += r.qty;
      map[key].rows.push(r);
    }
    var out = [];
    for (i = 0; i < order.length; i++) {
      var m = map[order[i]];
      var produced = 0, unit = '개', code = '', name = m.item;
      if (m.item) {
        for (j = 0; j < (st.fpLogs || []).length; j++) {
          g = st.fpLogs[j];
          if (!selfMadeLog(g)) continue;
          if (!inRange(g.d, from, to)) continue;
          if (!nameMatch(g.n, m.item)) continue;
          produced += Number(g.q) || 0;
          unit = nz(g.unit) || unit;
          if (!code) code = nz(g.code);
          name = nz(g.n) || name;
        }
        var p = code ? fpProductOf(st.fps, code) : null;
        if (!p) {
          for (j = 0; j < (st.fps || []).length; j++) {
            if (nameMatch(st.fps[j].n, m.item)) { p = st.fps[j]; break; }
          }
        }
        if (p) { unit = nz(p.unit) || unit; code = nz(p.code) || code; name = nz(p.n) || name; }
      }
      var salePrice = p ? (Number(p.outp) || 0) : 0;
      var cost = r0(m.cost);
      var unitCost = produced > 0.0001 ? Math.round(cost / produced) : 0;
      var margin = (produced > 0.0001 && salePrice > 0) ? Math.round(salePrice - unitCost) : 0;
      out.push({
        item: m.item, name: name, cost: cost, cnt: m.cnt, kg: r2(m.kg),
        produced: r3(produced), unit: unit, unitCost: unitCost,
        salePrice: salePrice, margin: margin,
        marginPct: (salePrice > 0 && produced > 0.0001) ? Math.round(margin / salePrice * 1000) / 10 : 0,
        code: code, missing: !m.item
      });
    }
    out.sort(function (a, b) {
      if (a.missing !== b.missing) return a.missing ? 1 : -1;
      return b.cost - a.cost;
    });
    return out;
  }

  /* 입출고 → 전표 자동 연동 규칙 (프론트 전용 · DB 변경 없음)
     acc_reflect(kind='meat'|'fp', id) 가 source_kind+source_id 로 중복을 막는다. */
  function linkItemOf(kind, id) {
    var n = Number(id);
    if (!kind || !(n > 0)) return null;
    if (kind !== 'meat' && kind !== 'fp') return null;
    return { kind: kind, id: n };
  }
  function linkOfMeat(e) {
    if (!e || !(Number(e.amt) > 0)) return null;
    if (e.t === 'in') return linkItemOf('meat', e.dbid);
    if (e.t === 'out' && destKey(e.dt) !== 'site') return linkItemOf('meat', e.dbid);
    return null;                      /* 현장 출고는 매출 전표를 만들지 않는다 */
  }
  function linkOfFp(g) {
    if (!g || g.undone || !(Number(g.amt) > 0)) return null;
    if (g.t === 'IN') return selfMadeLog(g) ? null : linkItemOf('fp', g.id);
    if (isFpSiteUse(g)) return null;  /* 현장소모·생산투입은 매출 전표를 만들지 않는다 */
    return linkItemOf('fp', g.id);
  }

  var PROD_COLS = {
    day: [
      { k: 'period', t: '날짜', w: 118 },
      { k: 'meat', t: '원료육 투입', w: 150, num: true },
      { k: 'fp', t: '완제품·부자재 투입', w: 176, num: true },
      { k: 'total', t: '합계', w: 150, num: true },
      { k: 'cnt', t: '건수', w: 84, num: true }
    ],
    month: [
      { k: 'period', t: '월', w: 118 },
      { k: 'meat', t: '원료육 투입', w: 150, num: true },
      { k: 'fp', t: '완제품·부자재 투입', w: 176, num: true },
      { k: 'total', t: '합계', w: 150, num: true },
      { k: 'cnt', t: '건수', w: 84, num: true }
    ],
    cost: [
      { k: 'item', t: '생산품목', w: 210 },
      { k: 'cost', t: '투입원가', w: 140, num: true },
      { k: 'produced', t: '자체생산 수량', w: 138, num: true },
      { k: 'unitCost', t: '1단위당 제조원가', w: 168, num: true },
      { k: 'salePrice', t: '판매단가', w: 130, num: true },
      { k: 'margin', t: '예상 마진', w: 130, num: true },
      { k: 'marginPct', t: '마진율(%)', w: 110, num: true }
    ]
  };
  function prodCell(r, k) {
    if (!r) return '';
    if (k === 'item') return s(r.item) || '(미지정)';
    if (k === 'total') return String(r.total);
    if (k === 'cnt') return String(r.cnt);
    return String(r[k] === undefined || r[k] === null ? '' : r[k]);
  }

  /* ---------- xlsx 만들기 (외부 라이브러리·CDN 없이 ZIP store + OOXML) ---------- */
  var CRC_TABLE = null;
  function crc32(bytes) {
    if (!CRC_TABLE) {
      CRC_TABLE = [];
      for (var n = 0; n < 256; n++) {
        var c = n;
        for (var k = 0; k < 8; k++) c = (c & 1) ? (0xEDB88320 ^ (c >>> 1)) : (c >>> 1);
        CRC_TABLE[n] = c >>> 0;
      }
    }
    var v = -1;
    for (var i = 0; i < bytes.length; i++) v = (v >>> 8) ^ CRC_TABLE[(v ^ bytes[i]) & 0xFF];
    return (v ^ -1) >>> 0;
  }
  function utf8(sv) {
    var out = [], i, c, c2, cp;
    for (i = 0; i < sv.length; i++) {
      c = sv.charCodeAt(i);
      if (c < 0x80) out.push(c);
      else if (c < 0x800) out.push(0xC0 | (c >> 6), 0x80 | (c & 0x3F));
      else if (c >= 0xD800 && c <= 0xDBFF && i + 1 < sv.length) {
        c2 = sv.charCodeAt(i + 1);
        if (c2 >= 0xDC00 && c2 <= 0xDFFF) {
          cp = 0x10000 + ((c - 0xD800) << 10) + (c2 - 0xDC00);
          out.push(0xF0 | (cp >> 18), 0x80 | ((cp >> 12) & 0x3F), 0x80 | ((cp >> 6) & 0x3F), 0x80 | (cp & 0x3F));
          i++;
        } else out.push(0xE0 | (c >> 12), 0x80 | ((c >> 6) & 0x3F), 0x80 | (c & 0x3F));
      } else out.push(0xE0 | (c >> 12), 0x80 | ((c >> 6) & 0x3F), 0x80 | (c & 0x3F));
    }
    return out;
  }
  function push16(a, v) { a.push(v & 0xFF, (v >>> 8) & 0xFF); }
  function push32(a, v) { a.push(v & 0xFF, (v >>> 8) & 0xFF, (v >>> 16) & 0xFF, (v >>> 24) & 0xFF); }
  /* 파일 목록 → ZIP(무압축 store) 바이트 배열. [ {name:'a.xml', data:'<xml/>'} ] */
  function zipStore(files) {
    var out = [], central = [], i, f, nameB, dataB, crc, off = 0;
    var DOS_TIME = 0, DOS_DATE = 0x21; /* 1980-01-01 00:00 */
    for (i = 0; i < files.length; i++) {
      f = files[i];
      nameB = utf8(f.name);
      dataB = utf8(f.data);
      crc = crc32(dataB);
      f._off = off;
      push32(out, 0x04034b50);
      push16(out, 20); push16(out, 0x0800); push16(out, 0);
      push16(out, DOS_TIME); push16(out, DOS_DATE);
      push32(out, crc); push32(out, dataB.length); push32(out, dataB.length);
      push16(out, nameB.length); push16(out, 0);
      for (var k = 0; k < nameB.length; k++) out.push(nameB[k]);
      for (var d = 0; d < dataB.length; d++) out.push(dataB[d]);
      off += 30 + nameB.length + dataB.length;
    }
    var cdStart = off, cdSize = 0;
    for (i = 0; i < files.length; i++) {
      f = files[i];
      nameB = utf8(f.name);
      dataB = utf8(f.data);
      crc = crc32(dataB);
      push32(central, 0x02014b50);
      push16(central, 20); push16(central, 20); push16(central, 0x0800); push16(central, 0);
      push16(central, DOS_TIME); push16(central, DOS_DATE);
      push32(central, crc); push32(central, dataB.length); push32(central, dataB.length);
      push16(central, nameB.length); push16(central, 0); push16(central, 0);
      push16(central, 0); push16(central, 0); push32(central, 0);
      push32(central, f._off);
      for (var j = 0; j < nameB.length; j++) central.push(nameB[j]);
      cdSize += 46 + nameB.length;
    }
    for (var m = 0; m < central.length; m++) out.push(central[m]);
    push32(out, 0x06054b50);
    push16(out, 0); push16(out, 0);
    push16(out, files.length); push16(out, files.length);
    push32(out, cdSize); push32(out, cdStart); push16(out, 0);
    return out;
  }

  function xmlEsc(v) {
    return String(v === null || v === undefined ? '' : v)
      .replace(/[\x00-\x08\x0B\x0C\x0E-\x1F]/g, '')
      .replace(/[&<>"']/g, function (c) {
        return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&apos;' }[c];
      });
  }
  function colName(n) {
    var out = '';
    while (n > 0) { var m = (n - 1) % 26; out = String.fromCharCode(65 + m) + out; n = Math.floor((n - 1) / 26); }
    return out;
  }
  function numStr(v) {
    var n = Number(v);
    if (!isFinite(n)) return '0';
    return String(n);
  }
  function cellXml(ref, v, style) {
    var st2 = style ? ' s="' + style + '"' : '';
    if (v === null || v === undefined || v === '') return '<c r="' + ref + '"' + st2 + '/>';
    if (typeof v === 'number' && isFinite(v)) return '<c r="' + ref + '"' + st2 + '><v>' + numStr(v) + '</v></c>';
    return '<c r="' + ref + '"' + st2 + ' t="inlineStr"><is><t xml:space="preserve">' + xmlEsc(v) + '</t></is></c>';
  }
  function sheetXml(sheet) {
    var rows = sheet.rows || [], widths = sheet.widths || [], out = [], i, j, r;
    var maxCol = 1;
    for (i = 0; i < rows.length; i++) if (rows[i] && rows[i].length > maxCol) maxCol = rows[i].length;
    out.push('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>');
    out.push('<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">');
    out.push('<dimension ref="A1:' + colName(maxCol) + Math.max(1, rows.length) + '"/>');
    out.push('<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>');
    out.push('<sheetFormatPr defaultRowHeight="15"/>');
    if (widths.length) {
      out.push('<cols>');
      for (i = 0; i < widths.length; i++) {
        out.push('<col min="' + (i + 1) + '" max="' + (i + 1) + '" width="' + widths[i] + '" customWidth="1"/>');
      }
      out.push('</cols>');
    }
    out.push('<sheetData>');
    for (i = 0; i < rows.length; i++) {
      r = rows[i] || [];
      out.push('<row r="' + (i + 1) + '">');
      for (j = 0; j < r.length; j++) out.push(cellXml(colName(j + 1) + (i + 1), r[j], i === 0 ? 1 : 0));
      out.push('</row>');
    }
    out.push('</sheetData></worksheet>');
    return out.join('');
  }
  var XML_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
  function stylesXml() {
    return XML_HEAD +
      '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' +
      '<fonts count="2"><font><sz val="11"/><name val="맑은 고딕"/></font>' +
      '<font><b/><sz val="11"/><name val="맑은 고딕"/></font></fonts>' +
      '<fills count="2"><fill><patternFill patternType="none"/></fill>' +
      '<fill><patternFill patternType="gray125"/></fill></fills>' +
      '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>' +
      '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>' +
      '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>' +
      '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>' +
      '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>' +
      '</styleSheet>';
  }
  /* sheets: [ {name:'엑셀입고', rows:[[...],...], widths:[14,12,...]} ] → xlsx 바이트(숫자 배열) */
  function xlsxBytes(sheets) {
    var files = [], i, n = sheets.length;
    var ct = [XML_HEAD, '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
      '<Default Extension="xml" ContentType="application/xml"/>',
      '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
      '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'];
    for (i = 0; i < n; i++) {
      ct.push('<Override PartName="/xl/worksheets/sheet' + (i + 1) + '.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>');
    }
    ct.push('</Types>');
    files.push({ name: '[Content_Types].xml', data: ct.join('') });
    files.push({ name: '_rels/.rels', data: XML_HEAD +
      '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
      '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>' +
      '</Relationships>' });
    var wb = [XML_HEAD, '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" ',
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'];
    for (i = 0; i < n; i++) wb.push('<sheet name="' + xmlEsc(sheets[i].name) + '" sheetId="' + (i + 1) + '" r:id="rId' + (i + 1) + '"/>');
    wb.push('</sheets></workbook>');
    files.push({ name: 'xl/workbook.xml', data: wb.join('') });
    var rels = [XML_HEAD, '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'];
    for (i = 0; i < n; i++) {
      rels.push('<Relationship Id="rId' + (i + 1) + '" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet' + (i + 1) + '.xml"/>');
    }
    rels.push('<Relationship Id="rId' + (n + 1) + '" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>');
    rels.push('</Relationships>');
    files.push({ name: 'xl/_rels/workbook.xml.rels', data: rels.join('') });
    files.push({ name: 'xl/styles.xml', data: stylesXml() });
    for (i = 0; i < n; i++) files.push({ name: 'xl/worksheets/sheet' + (i + 1) + '.xml', data: sheetXml(sheets[i]) });
    return zipStore(files);
  }

  /* 자동완성·필터 목록 (지금 데이터에서 뽑는다) */
  function dict(st) {
    var names = [], vendors = [], origins = [], brands = [], products = [], majors = [], meats = [];
    var seen = { n: {}, v: {}, o: {}, b: {}, p: {}, m: {}, t: {} };
    /* majors 는 완제품·회계 모드 호환용으로만 남기고 화면에는 쓰지 않는다 */
    function add(arr, seenMap, v) {
      v = s(v);
      if (!v || seenMap[v]) return;
      seenMap[v] = 1;
      arr.push(v);
    }
    var i, l, e;
    for (i = 0; i < MAJORS.length; i++) add(majors, seen.m, MAJORS[i]);
    for (i = 0; i < MEATS.length; i++) add(meats, seen.t, MEATS[i]);
    for (i = 0; i < st.lots.length; i++) {
      l = st.lots[i];
      add(names, seen.n, l.n);
      add(vendors, seen.v, l.v);
      add(origins, seen.o, l.o);
      add(brands, seen.b, l.b);
      add(majors, seen.m, l.major);
      add(meats, seen.t, l.mt);
    }
    for (i = 0; i < st.logs.length; i++) {
      e = st.logs[i];
      add(names, seen.n, e.n);
      add(vendors, seen.v, e.v);
      add(meats, seen.t, e.mt);
      add(products, seen.p, prodOf(e));
    }
    return { names: names, vendors: vendors, origins: origins, brands: brands,
      products: products, majors: majors, meats: meats };
  }

  /* 택배·기타 출고처는 그동안 쓴 이름을 자동완성으로 재사용한다. */
  function destHistory(st) {
    var courier = [], other = [], seenC = {}, seenO = {}, i, e, v;
    for (i = 0; i < st.logs.length; i++) {
      e = st.logs[i];
      if (e.t !== 'out' || !e.p) continue;
      v = s(e.p);
      if (e.dt === 'courier' && !seenC[v]) { seenC[v] = 1; courier.push(v); }
      if (e.dt === 'other' && !seenO[v]) { seenO[v] = 1; other.push(v); }
    }
    return { courier: courier, other: other };
  }

  /* 서버에 보내기 전에 비어 있는 필수칸만 먼저 걸러 준다 (최종 검증은 서버 함수) */
  function precheck(p) {
    if (p.type === 'in') {
      if (!s(p.name)) return { msg: '제품명을 입력하세요.', field: 'name' };
      if (p.wh !== 'F' && p.wh !== 'C') return { msg: '받는 창고를 선택하세요.', field: 'wh' };
      if (!s(p.in_date)) return { msg: '입고일을 입력하세요.', field: 'inDate' };
      if (!s(p.exp_date)) return { msg: '소비기한을 입력하세요.', field: 'expiry' };
    } else if (p.type === 'out') {
      if (!s(p.lot_id)) return { msg: '먼저 재고표에서 출고할 로트를 선택하세요.', field: 'lot' };
      if (p.wh !== 'F' && p.wh !== 'C') return { msg: '냉동고·냉장고 중에서 고르세요.', field: 'wh' };
      if (!s(p.dest)) {
        return { msg: '출고처를 입력하세요. (' + destName(p.dest_type) + ' · ' + DEST_LABEL[destKey(p.dest_type)] + ')', field: 'dest' };
      }
    } else {
      if (!s(p.lot_id)) return { msg: '먼저 재고표에서 ' + (p.type === 'thaw' ? '해동' : '재냉동') + '할 로트를 선택하세요.', field: 'lot' };
    }
    if (!(Number(p.kg) > 0)) return { msg: '중량(kg)은 0보다 커야 합니다.', field: 'kg' };
    if (p.price !== undefined && p.price !== '' && Number(p.price) < 0) {
      return { msg: '단가(원/kg)는 0보다 작을 수 없습니다.', field: 'price' };
    }
    if (p.amount !== undefined && p.amount !== '' && Number(p.amount) < 0) {
      return { msg: '금액(원)은 0보다 작을 수 없습니다.', field: 'amount' };
    }
    return null;
  }

  /* 수정 모달에서 저장하기 전 확인 */
  function precheckUpdate(p) {
    if (!s(p.date)) return { msg: '거래일을 입력하세요.', field: 'date' };
    if (!(Number(p.kg) > 0)) return { msg: '중량(kg)은 0보다 커야 합니다.', field: 'kg' };
    if (Number(p.price) < 0) return { msg: '단가(원/kg)는 0보다 작을 수 없습니다.', field: 'price' };
    if (Number(p.amount) < 0) return { msg: '금액(원)은 0보다 작을 수 없습니다.', field: 'amount' };
    if (p.type === 'out' && !s(p.dest)) return { msg: '출고처를 입력하세요.', field: 'dest' };
    return null;
  }

  /* ==========================================================================
     v4 · 완제품 ERP (fp_products · fp_logs)
     ========================================================================== */
  var FP_CATS = ['완제품', '치킨', '피자', '소시지', '소스', '부재료', '향신료', '야채류'];
  /* v8: 재고관리 대분류 묶음 — 전체 / 완제품 / 부자재·포장지 / 야채·소스 */
  var FP_CAT_GROUPS = {
    '완제품': ['완제품'],
    '부자재·포장지': ['부재료', '부자재', '포장지', '포장', '박스', '향신료'],
    '야채·소스': ['야채류', '야채', '소스', '양념']
  };
  function fpCatGroup(cat) {
    var c = s(cat), g;
    for (g in FP_CAT_GROUPS) {
      if (!Object.prototype.hasOwnProperty.call(FP_CAT_GROUPS, g)) continue;
      if (FP_CAT_GROUPS[g].indexOf(c) >= 0) return g;
    }
    if (/포장|박스|부재|향신/.test(c)) return '부자재·포장지';
    if (/야채|소스|양념/.test(c)) return '야채·소스';
    return '기타';
  }
  function fpCatMatch(cat, sel) {
    if (!sel || sel === 'all') return true;
    sel = s(sel);
    if (Object.prototype.hasOwnProperty.call(FP_CAT_GROUPS, sel)) return fpCatGroup(cat) === sel;
    return s(cat) === sel;
  }
  var FP_UNITS = ['개', '팩', '박스', '봉', '병', 'kg', 'g', 'L', 'ml'];
  function r3(x) { var v = Math.round(Number(x) * 1000) / 1000; return v === 0 ? 0 : v; }
  function fpTypeKey(t) { return String(t === undefined || t === null ? '' : t).toUpperCase() === 'OUT' ? 'OUT' : 'IN'; }
  function fpTypeName(t) { return fpTypeKey(t) === 'OUT' ? '출고' : '입고'; }

  function fpProductFrom(r) {
    var q = r3(r.stock);
    var ip = Number(r.in_price) || 0, op = Number(r.out_price) || 0;
    return {
      code: nz(r.code), cat: nz(r.category) || '완제품', n: nz(r.name),
      spec: nz(r.spec), unit: nz(r.unit) || '개',
      stock: q, inp: r2(ip), outp: r2(op), amt: Math.round(q * ip),
      e: nz(r.expiry), sup: nz(r.supplier), bc: nz(r.barcode),
      active: r.active !== false
    };
  }
  function fpLogFrom(r) {
    return {
      id: Number(r.id), d: nz(r.tx_date), t: fpTypeKey(r.tx_type),
      code: nz(r.code), n: nz(r.name), cat: nz(r.category),
      spec: nz(r.spec), unit: nz(r.unit) || '개', q: r3(r.qty),
      inp: r2(r.in_price), outp: r2(r.out_price), amt: r2(r.amount),
      e: nz(r.expiry), p: nz(r.partner), note: nz(r.note), src: nz(r.source) || 'manual',
      worker: nz(r.worker_name), email: nz(r.worker_email), undone: r.undone === true,
      at: nz(r.created_at), lotId: r.lot_id === null || r.lot_id === undefined ? null : Number(r.lot_id),
      lot: nz(r.lot_no), inD: nz(r.in_date)
    };
  }
  /* v6 — 완제품·부자재 로트 한 줄 */
  function fpLotFrom(r) {
    return {
      id: Number(r.id), code: nz(r.code), lot: nz(r.lot_no), cat: nz(r.category) || '완제품',
      n: nz(r.name), spec: nz(r.spec), unit: nz(r.unit) || '개',
      inD: nz(r.in_date), e: nz(r.exp_date), qty: r3(r.qty),
      inp: r2(r.in_price), outp: r2(r.out_price), sup: nz(r.supplier), memo: nz(r.memo)
    };
  }
  function fpStateFrom(prodRows, logRows, lotRows) {
    var fps = [], fpLogs = [], fpLots = [], i;
    prodRows = prodRows || []; logRows = logRows || [];
    for (i = 0; i < prodRows.length; i++) fps.push(fpProductFrom(prodRows[i]));
    for (i = 0; i < logRows.length; i++) fpLogs.push(fpLogFrom(logRows[i]));
    for (i = 0; i < (lotRows || []).length; i++) fpLots.push(fpLotFrom(lotRows[i]));
    return { fps: fps, fpLogs: fpLogs, fpLots: fpLots };
  }
  /* 한 상품의 로트(소비기한 빠른 순) */
  function fpLotsOf(fps, code) {
    var out = [], i, L;
    for (i = 0; i < (fps.fpLots || []).length; i++) {
      L = fps.fpLots[i];
      if (L.code === code) out.push(L);
    }
    out.sort(function (a, b) {
      var ae = a.e || '9999-99-99', be = b.e || '9999-99-99';
      if (ae !== be) return ae < be ? -1 : 1;
      var ai = a.inD || '9999-99-99', bi = b.inD || '9999-99-99';
      if (ai !== bi) return ai < bi ? -1 : 1;
      return a.id - b.id;
    });
    return out;
  }
  /* 재고 표에 뿌릴 줄 — 로트가 있으면 로트 단위, 없으면(v6 전 DB) 품목 단위 */
  function fpStockList(fps, fpLots) {
    fps = fps || []; fpLots = fpLots || [];
    if (!fpLots.length) return fps.slice();
    var out = [], byCode = {}, has = {}, i, p, L;
    var sorted = fpLots.slice().sort(function (a, b) {
      if (a.code !== b.code) return a.code < b.code ? -1 : 1;
      var ae = a.e || '9999-99-99', be = b.e || '9999-99-99';
      if (ae !== be) return ae < be ? -1 : 1;
      var ai = a.inD || '9999-99-99', bi = b.inD || '9999-99-99';
      if (ai !== bi) return ai < bi ? -1 : 1;
      return Number(a.id) - Number(b.id);
    });
    for (i = 0; i < fps.length; i++) byCode[fps[i].code] = fps[i];
    for (i = 0; i < sorted.length; i++) {
      L = sorted[i];
      p = byCode[L.code];
      if (!p) continue;
      has[L.code] = 1;
      out.push({
        code: p.code, cat: p.cat, n: p.n, spec: p.spec || L.spec, unit: p.unit || L.unit,
        stock: L.qty, inp: L.inp > 0 ? L.inp : p.inp, outp: p.outp,
        amt: Math.round(L.qty * (L.inp > 0 ? L.inp : p.inp)),
        e: L.e, lot: L.lot, inD: L.inD, lotId: L.id, sup: p.sup, bc: p.bc, active: p.active,
        memo: L.memo || '', _lot: true
      });
    }
    /* 로트 줄이 하나도 없는 품목(초기 등록만 하고 입고 전)도 보이게 */
    for (i = 0; i < fps.length; i++) {
      p = fps[i];
      if (has[p.code]) continue;
      out.push({ code: p.code, cat: p.cat, n: p.n, spec: p.spec, unit: p.unit, stock: p.stock,
        inp: p.inp, outp: p.outp, amt: p.amt, e: p.e, lot: '', inD: '', lotId: null,
        sup: p.sup, bc: p.bc, active: p.active, memo: '', _lot: false });
    }
    return out;
  }

  function fpTotals(fps) {
    var stock = 0, amt = 0, hold = 0, noPrice = 0, total = 0, active = 0, i, p;
    fps = fps || [];
    for (i = 0; i < fps.length; i++) {
      p = fps[i];
      total++;
      if (p.active) active++;
      if (p.stock > 0.0004) {
        hold++;
        stock += p.stock;
        amt += p.stock * p.inp;
        if (p.inp <= 0) noPrice++;
      }
    }
    return { stock: r3(stock), amount: Math.round(amt), hold: hold, noPrice: noPrice,
      total: total, active: active, priced: total - noPrice };
  }
  function fpToday(fps, fpLogs, d0) {
    var cnt = 0, amt = 0, i, g;
    for (i = 0; i < (fpLogs || []).length; i++) {
      g = fpLogs[i];
      if (g.d !== d0 || g.undone) continue;
      cnt++;
      amt += g.amt;
    }
    return { cnt: cnt, amount: Math.round(amt) };
  }

  /* ---------- 표 열 ---------- */
  var FP_COLS = {
    G: [
      { k: 'cat', t: '대분류', w: 86 },
      { k: 'code', t: '상품코드', w: 110 },
      { k: 'n', t: '상품명', w: 200 },
      { k: 'spec', t: '규격', w: 110 },
      { k: 'unit', t: '단위', w: 58 },
      { k: 'lot', t: '로트', w: 150 },
      { k: 'inD', t: '입고일', w: 104 },
      { k: 'e', t: '소비기한', w: 126 },
      { k: 'stock', t: '재고', w: 82, num: true },
      { k: 'inp', t: '입고단가', w: 96, num: true },
      { k: 'outp', t: '출고단가', w: 96, num: true },
      { k: 'amt', t: '재고금액', w: 112, num: true }
    ],
    L: [
      { k: 'd', t: '날짜', w: 100 },
      { k: 't', t: '구분', w: 62 },
      { k: 'code', t: '상품코드', w: 108 },
      { k: 'n', t: '상품명', w: 190 },
      { k: 'spec', t: '규격', w: 110 },
      { k: 'unit', t: '단위', w: 58 },
      { k: 'lot', t: '로트', w: 150 },
      { k: 'q', t: '수량', w: 78, num: true },
      { k: 'inp', t: '입고단가', w: 94, num: true },
      { k: 'outp', t: '출고단가', w: 94, num: true },
      { k: 'amt', t: '금액', w: 108, num: true },
      { k: 'e', t: '소비기한', w: 104 },
      { k: 'p', t: '거래처 · 비고', w: 170 },
      { k: 'worker', t: '작업자', w: 96 }
    ],
    P: [
      { k: 'cat', t: '대분류', w: 86 },
      { k: 'code', t: '상품코드', w: 110 },
      { k: 'n', t: '상품명', w: 220 },
      { k: 'spec', t: '규격', w: 120 },
      { k: 'unit', t: '단위', w: 58 },
      { k: 'stock', t: '재고', w: 82, num: true },
      { k: 'inp', t: '입고단가', w: 96, num: true },
      { k: 'outp', t: '출고단가', w: 96, num: true },
      { k: 'amt', t: '재고금액', w: 112, num: true }
    ]
  };
  function fpCols(tab) { return FP_COLS[tab] || FP_COLS.G; }

  function fpCell(p, k) {
    if (!p) return '';
    if (k === 'cat') return s(p.cat);
    if (k === 'code') return s(p.code);
    if (k === 'n') return s(p.n);
    if (k === 'spec') return s(p.spec);
    if (k === 'unit') return s(p.unit);
    if (k === 'stock') return r3(p.stock);
    if (k === 'inp') return p.inp > 0 ? String(p.inp) : '';
    if (k === 'outp') return p.outp > 0 ? String(p.outp) : '';
    if (k === 'amt') return p.inp > 0 ? String(p.amt) : '';
    if (k === 'e') return s(p.e);
    if (k === 'lot') return s(p.lot);
    if (k === 'inD') return s(p.inD);
    if (k === 'sup') return s(p.sup);
    if (k === 'bc') return s(p.bc);
    return '';
  }
  function fpLogCell(g, k) {
    if (!g) return '';
    if (k === 'd') return s(g.d);
    if (k === 't') return fpTypeName(g.t);
    if (k === 'code') return s(g.code);
    if (k === 'n') return s(g.n);
    if (k === 'spec') return s(g.spec);
    if (k === 'unit') return s(g.unit);
    if (k === 'q') return r3(g.q);
    if (k === 'inp') return g.t === 'IN' && g.inp > 0 ? String(g.inp) : '';
    if (k === 'outp') return g.t === 'OUT' && g.outp > 0 ? String(g.outp) : '';
    if (k === 'amt') return g.amt > 0 ? String(g.amt) : '';
    if (k === 'e') return s(g.e);
    if (k === 'lot') return s(g.lot);
    if (k === 'inD') return s(g.inD);
    if (k === 'p') return s(g.p) + (g.note ? ' · ' + s(g.note) : '');
    if (k === 'worker') return s(g.worker);
    return '';
  }

  function fpMatch(p, q) {
    if (!q) return true;
    if (!q) return true;
    return textHit([p.code, p.n, p.cat, p.spec, p.unit, p.sup, p.bc].join(' '), q);
  }
  function fpMoveCodes(fpLogs, from, to) {
    var m = {}, i, g;
    if (!from && !to) return null;
    for (i = 0; i < (fpLogs || []).length; i++) {
      g = fpLogs[i];
      if (g.undone) continue;
      if (from && g.d < from) continue;
      if (to && g.d > to) continue;
      m[g.code] = 1;
    }
    return m;
  }
  function fpFilteredProducts(fps, fpLogs, o) {
    o = o || {};
    var q = s(o.q).toLowerCase(), out = [], i, p, moved = fpMoveCodes(fpLogs, o.from, o.to);
    for (i = 0; i < (fps || []).length; i++) {
      p = fps[i];
      if (o.cat && o.cat !== 'all' && !fpCatMatch(p.cat, o.cat)) continue;
      if (o.activeOnly && !p.active) continue;
      if (!o.showZero && !(p.stock > 0.0004)) continue;
      if (moved && !moved[p.code]) continue;
      if (!fpMatch(p, q)) continue;
      out.push(p);
    }
    var key = o.sortKey || '', dir = o.sortDir === -1 ? -1 : 1;
    out.sort(function (a, b) {
      if (key) {
        var av = fpCell(a, key), bv = fpCell(b, key);
        var an = Number(av), bn = Number(bv);
        var c = (av !== '' && bv !== '' && isFinite(an) && isFinite(bn)) ? (an - bn) : String(av).localeCompare(String(bv), 'ko');
        if (c !== 0) return c * dir;
      }
      if (a.cat !== b.cat) return a.cat < b.cat ? -1 : 1;
      var an = String(a.n), bn = String(b.n);
      if (an !== bn) return an.localeCompare(bn, 'ko');
      var ae2 = a.e || '9999-99-99', be2 = b.e || '9999-99-99';
      if (ae2 !== be2) return ae2 < be2 ? -1 : 1;
      return String(a.lot || '').localeCompare(String(b.lot || ''));
    });
    return out;
  }
  function fpFilteredLogs(fpLogs, o) {
    o = o || {};
    var q = s(o.q).toLowerCase(), out = [], i, g, cols = o.cols || {};
    for (i = 0; i < (fpLogs || []).length; i++) {
      g = fpLogs[i];
      if (o.type && o.type !== 'all' && g.t !== o.type) continue;
      if (o.cat && o.cat !== 'all' && !fpCatMatch(g.cat, o.cat)) continue;
      if (o.from && g.d < o.from) continue;
      if (o.to && g.d > o.to) continue;
      if (q) {
        if (!textHit([g.d, fpTypeName(g.t), g.code, g.n, g.cat, g.spec, g.p, g.note, g.worker].join(' '), o.q)) continue;
      }
      var skip = false;
      for (var k in cols) {
        if (!Object.prototype.hasOwnProperty.call(cols, k)) continue;
        if (cols[k] && cols[k].length && cols[k].indexOf(String(fpLogCell(g, k))) < 0) { skip = true; break; }
      }
      if (skip) continue;
      out.push(g);
    }
    var key = o.sortKey || 'd', dir = o.sortKey ? (o.sortDir === -1 ? -1 : 1) : -1;
    out.sort(function (a, b) {
      var av = fpLogCell(a, key), bv = fpLogCell(b, key);
      var an = Number(av), bn = Number(bv);
      var c = (av !== '' && bv !== '' && isFinite(an) && isFinite(bn)) ? (an - bn) : String(av).localeCompare(String(bv), 'ko');
      if (c !== 0) return c * dir;
      return (b.id || 0) - (a.id || 0);
    });
    return out;
  }
  function fpProductOf(fps, code) {
    for (var i = 0; i < (fps || []).length; i++) if (fps[i].code === code) return fps[i];
    return null;
  }
  /* 상품명·코드로 찾기 (정확 → 부분, 하나만 남으면 그 상품) */
  function fpFind(fps, q) {
    q = s(q);
    if (!q) return null;
    var i, p, qu = q.toUpperCase(), hits = [];
    for (i = 0; i < (fps || []).length; i++) if (String(fps[i].code).toUpperCase() === qu) return fps[i];
    for (i = 0; i < (fps || []).length; i++) if (fps[i].n === q) return fps[i];
    var ql = q.toLowerCase();
    for (i = 0; i < (fps || []).length; i++) {
      p = fps[i];
      if ((p.n + ' ' + p.spec).toLowerCase().indexOf(ql) >= 0 || String(p.code).toLowerCase().indexOf(ql) >= 0) hits.push(p);
    }
    if (hits.length === 1) return hits[0];
    for (i = 0; i < hits.length; i++) if (hits[i].n.toLowerCase() === ql) return hits[i];
    return null;
  }
  /* 새 상품코드 — 기존 코드가 W00100016 형식이면 다음 번호, 아니면 P0001 형식 */
  function fpNextCode(fps) {
    var i, m, max = 0, allW = true, p;
    for (i = 0; i < (fps || []).length; i++) {
      p = fps[i];
      m = /^W(\d{8,})$/.exec(String(p.code).toUpperCase());
      if (!m) { allW = false; continue; }
      if (Number(m[1]) > max) max = Number(m[1]);
    }
    if (!(fps || []).length || allW) {
      var next = max ? max + 1 : 1;
      var pad = '00000000' + next;
      return 'W' + pad.slice(-8);
    }
    var n = 0;
    for (i = 0; i < fps.length; i++) {
      m = /^P(\d+)$/.exec(String(fps[i].code).toUpperCase());
      if (m && Number(m[1]) > n) n = Number(m[1]);
    }
    var t = '0000' + (n + 1);
    return 'P' + t.slice(-4);
  }

  /* ---------- 완제품 엑셀 양식 ---------- */
  var FP_TX_HEAD = ['날짜', '구분', '상품코드', '상품명', '규격', '단위', '수량', '입고단가', '출고단가', '로트번호', '입고일', '소비기한', '거래처', '비고'];
  var FP_PRICE_HEAD = ['상품코드', '상품명', '규격', '단위', '입고단가', '출고단가', '현재고'];
  function fpTxRows(fps, opt) {
    opt = opt || {};
    var rows = [FP_TX_HEAD.slice()];
    rows.push([s(opt.today) || ymd(new Date()), '입고', s(opt.sampleCode) || 'W00000001', s(opt.sampleName) || '예시 상품 — 지우고 쓰세요',
      '500g*2', '팩', 10, 3000, '', '', s(opt.today) || ymd(new Date()), '2027-01-01', '삼양사', '예시 줄입니다']);
    rows.push([s(opt.today) || ymd(new Date()), '출고', s(opt.sampleCode) || 'W00000001', '', '', '', 2, '', 4500, '', '', '', '미트박스', '상품명은 비워도 코드로 찾습니다']);
    return rows;
  }
  function fpPriceRows(fps) {
    var rows = [FP_PRICE_HEAD.slice()], list = (fps || []).slice().sort(function (a, b) { return a.code < b.code ? -1 : 1; }), i, p;
    for (i = 0; i < list.length; i++) {
      p = list[i];
      rows.push([p.code, p.n, p.spec, p.unit, p.inp > 0 ? p.inp : '', p.outp > 0 ? p.outp : '', p.stock]);
    }
    return rows;
  }
  function fpStockRows(list) {
    var rows = [['대분류', '상품코드', '상품명', '규격', '단위', '로트', '입고일', '소비기한', '재고', '입고단가', '출고단가', '재고금액', '매입처']];
    var q = 0, a = 0, i, p;
    for (i = 0; i < (list || []).length; i++) {
      p = list[i];
      q += p.stock; a += p.amt;
      rows.push([p.cat, p.code, p.n, p.spec, p.unit, p.lot || '', p.inD || '', p.e || '', p.stock, p.inp, p.outp, p.amt, p.sup]);
    }
    rows.push(['합계', '', '', '', '', '', '', '', r3(q), '', '', Math.round(a), '']);
    return rows;
  }
  function fpLogRows(list) {
    var rows = [['날짜', '구분', '상품코드', '상품명', '규격', '단위', '수량', '입고단가', '출고단가', '금액', '소비기한', '거래처', '비고', '작업자', '취소']];
    var i, g;
    for (i = 0; i < (list || []).length; i++) {
      g = list[i];
      rows.push([g.d, fpTypeName(g.t), g.code, g.n, g.spec, g.unit, g.q, g.inp || '', g.outp || '', g.amt || '',
        g.e, g.p, g.note, g.worker, g.undone ? '취소됨' : '']);
    }
    return rows;
  }

  /* ==========================================================================
     v4 · 회계 ERP (acc_vouchers · acc_payments · acc_expenses)
     ========================================================================== */
  var VAT_RATE = 0.1;
  var ACC_TYPE = { sale: '매출', purchase: '매입' };
  var ACC_TAX = { tax: '과세', free: '면세' };
  var ACC_DOC = { none: '미발행', issued: '발행', received: '수령' };
  var ACC_DOC_SHORT = { none: '미발행', issued: '발행완료', received: '수령완료' };
  var ACC_PAY = { 'in': '수금', out: '지급' };
  var ACC_METHODS = ['계좌이체', '카드', '현금', '어음', '기타'];
  var ACC_EXPENSE_CATS = ['택배비', '부자재', '전기세', '수도·가스', '임대료', '급여', '식대', '차량유지비', '수수료', '통신비', '세금·공과', '기타'];
  var ACC_INCOME_CATS = ['이자수익', '보조금', '기타수입', '기타'];

  function accTypeName(t) { return ACC_TYPE[t] || '매출'; }
  function accDocName(t, v) {
    if (t === 'purchase') return v === 'received' ? '수령완료' : '미수령';
    return v === 'issued' ? '발행완료' : '미발행';
  }
  /* 부가세 계산 — 과세면 10%, 금액이 부가세 포함이면 거꾸로 계산 */
  function accVat(amount, taxType, included) {
    var a = r2(amount), supply, vat;
    if (taxType === 'free') return { supply: a, vat: 0, total: a };
    if (included) {
      supply = Math.round(a / 1.1 * 100) / 100;
      vat = r2(a - supply);
      return { supply: supply, vat: vat, total: a };
    }
    vat = Math.round(a * VAT_RATE * 100) / 100;
    return { supply: a, vat: vat, total: r2(a + vat) };
  }
  function accVoucherFrom(r) {
    return {
      id: Number(r.id), d: nz(r.v_date), t: r.v_type === 'purchase' ? 'purchase' : 'sale',
      partner: nz(r.partner), tax: r.tax_type === 'free' ? 'free' : 'tax',
      supply: r2(r.supply_amount), vat: r2(r.vat_amount), total: r2(r.total_amount),
      doc: nz(r.tax_status) || 'none', note: nz(r.note), src: nz(r.source) || 'manual',
      srcKind: nz(r.source_kind), srcId: r.source_id === null || r.source_id === undefined ? null : Number(r.source_id),
      worker: nz(r.worker_name), at: nz(r.created_at)
    };
  }
  function accPaymentFrom(r) {
    return {
      id: Number(r.id), d: nz(r.p_date), partner: nz(r.partner),
      t: r.p_type === 'out' ? 'out' : 'in', amount: r2(r.amount),
      method: nz(r.method), note: nz(r.note), worker: nz(r.worker_name), at: nz(r.created_at)
    };
  }
  function accExpenseFrom(r) {
    return {
      id: Number(r.id), d: nz(r.e_date), t: r.e_type === 'income' ? 'income' : 'expense',
      cat: nz(r.category) || '기타', partner: nz(r.partner),
      supply: r2(r.supply_amount), vat: r2(r.vat_amount), amount: r2(r.amount),
      tax: r.tax_type === 'tax' ? 'tax' : 'free', method: nz(r.method), note: nz(r.note),
      worker: nz(r.worker_name), at: nz(r.created_at)
    };
  }
  function accStateFrom(vRows, pRows, eRows) {
    var vouchers = [], payments = [], expenses = [], i;
    for (i = 0; i < (vRows || []).length; i++) vouchers.push(accVoucherFrom(vRows[i]));
    for (i = 0; i < (pRows || []).length; i++) payments.push(accPaymentFrom(pRows[i]));
    for (i = 0; i < (eRows || []).length; i++) expenses.push(accExpenseFrom(eRows[i]));
    return { vouchers: vouchers, payments: payments, expenses: expenses };
  }

  function inPeriod(d, from, to) {
    d = s(d);
    if (!d) return true;
    if (from && d < from) return false;
    if (to && d > to) return false;
    return true;
  }

  /* 거래처별 원장 — 매출·수금·미수 / 매입·지급·미지급 */
  function accLedger(acc, from, to, q) {
    var map = {}, order = [], i, row, k;
    function get(name) {
      k = s(name) || '(거래처 없음)';
      if (!map[k]) { map[k] = { partner: k, sale: 0, received: 0, receivable: 0, purchase: 0, paid: 0, payable: 0 }; order.push(k); }
      return map[k];
    }
    for (i = 0; i < acc.vouchers.length; i++) {
      row = acc.vouchers[i];
      if (!inPeriod(row.d, from, to)) continue;
      var L = get(row.partner);
      if (row.t === 'sale') L.sale += row.total; else L.purchase += row.total;
    }
    for (i = 0; i < acc.payments.length; i++) {
      row = acc.payments[i];
      if (!inPeriod(row.d, from, to)) continue;
      var P = get(row.partner);
      if (row.t === 'in') P.received += row.amount; else P.paid += row.amount;
    }
    var out = [], qq = s(q).toLowerCase();
    for (i = 0; i < order.length; i++) {
      var r = map[order[i]];
      r.sale = r2(r.sale); r.received = r2(r.received); r.purchase = r2(r.purchase); r.paid = r2(r.paid);
      r.receivable = r2(r.sale - r.received);
      r.payable = r2(r.purchase - r.paid);
      r.balance = r2(r.receivable - r.payable);
      if (qq && !textHit(r.partner, q)) continue;
      out.push(r);
    }
    out.sort(function (a, b) {
      var av = Math.abs(a.balance), bv = Math.abs(b.balance);
      if (av !== bv) return bv - av;
      return a.partner.localeCompare(b.partner, 'ko');
    });
    return out;
  }
  /* 전체 미수·미지급 합계 (기간 무관 — 지금 남은 돈) */
  function accBalance(acc) {
    var receivable = 0, payable = 0, i, r;
    var led = accLedger(acc, '', '', '');
    for (i = 0; i < led.length; i++) {
      r = led[i];
      if (r.receivable > 0) receivable += r.receivable;
      if (r.payable > 0) payable += r.payable;
    }
    return { receivable: Math.round(receivable), payable: Math.round(payable) };
  }
  /* 세금계산서 미발행(매출) / 미수령(매입) */
  function accTaxPending(acc, from, to) {
    var saleCnt = 0, saleAmt = 0, buyCnt = 0, buyAmt = 0, i, v;
    for (i = 0; i < acc.vouchers.length; i++) {
      v = acc.vouchers[i];
      if (!inPeriod(v.d, from, to)) continue;
      if (v.tax !== 'tax' || v.doc !== 'none') continue;
      if (v.t === 'sale') { saleCnt++; saleAmt += v.total; }
      else { buyCnt++; buyAmt += v.total; }
    }
    return { saleCnt: saleCnt, saleAmount: Math.round(saleAmt), buyCnt: buyCnt, buyAmount: Math.round(buyAmt) };
  }
  function ymKey(d) { return s(d).slice(0, 7); }
  function accMonthly(acc, from, to) {
    var map = {}, order = [], i, v, m;
    function get(mm) {
      if (!map[mm]) { map[mm] = { ym: mm, sale: 0, purchase: 0, expense: 0, income: 0, profit: 0 }; order.push(mm); }
      return map[mm];
    }
    for (i = 0; i < acc.vouchers.length; i++) {
      v = acc.vouchers[i];
      if (!inPeriod(v.d, from, to)) continue;
      m = get(ymKey(v.d));
      if (v.t === 'sale') m.sale += v.supply; else m.purchase += v.supply;
    }
    for (i = 0; i < acc.expenses.length; i++) {
      v = acc.expenses[i];
      if (!inPeriod(v.d, from, to)) continue;
      m = get(ymKey(v.d));
      if (v.t === 'income') m.income += v.supply; else m.expense += v.supply;
    }
    var out = [];
    for (i = 0; i < order.length; i++) {
      var r = map[order[i]];
      r.sale = Math.round(r.sale); r.purchase = Math.round(r.purchase);
      r.expense = Math.round(r.expense); r.income = Math.round(r.income);
      r.profit = Math.round(r.sale + r.income - r.purchase - r.expense);
      out.push(r);
    }
    out.sort(function (a, b) { return a.ym < b.ym ? 1 : (a.ym > b.ym ? -1 : 0); });
    return out;
  }
  /* 이번 달 요약 */
  function accTotals(acc, ym) {
    var sale = 0, purchase = 0, expense = 0, income = 0, i, v;
    for (i = 0; i < acc.vouchers.length; i++) {
      v = acc.vouchers[i];
      if (ymKey(v.d) !== ym) continue;
      if (v.t === 'sale') sale += v.supply; else purchase += v.supply;
    }
    for (i = 0; i < acc.expenses.length; i++) {
      v = acc.expenses[i];
      if (ymKey(v.d) !== ym) continue;
      if (v.t === 'income') income += v.supply; else expense += v.supply;
    }
    return { sale: Math.round(sale), purchase: Math.round(purchase), expense: Math.round(expense),
      income: Math.round(income), profit: Math.round(sale + income - purchase - expense) };
  }
  function accSum(acc, from, to) {
    var sale = 0, purchase = 0, expense = 0, income = 0, i, v;
    for (i = 0; i < acc.vouchers.length; i++) {
      v = acc.vouchers[i];
      if (!inPeriod(v.d, from, to)) continue;
      if (v.t === 'sale') sale += v.total; else purchase += v.total;
    }
    for (i = 0; i < acc.expenses.length; i++) {
      v = acc.expenses[i];
      if (!inPeriod(v.d, from, to)) continue;
      if (v.t === 'income') income += v.amount; else expense += v.amount;
    }
    return { sale: Math.round(sale), purchase: Math.round(purchase), expense: Math.round(expense), income: Math.round(income) };
  }

  /* ---------- 회계 표 열 ---------- */
  var ACC_COLS = {
    V: [
      { k: 'd', t: '전표일자', w: 104 },
      { k: 't', t: '구분', w: 74 },
      { k: 'partner', t: '거래처', w: 180 },
      { k: 'tax', t: '과세', w: 72 },
      { k: 'supply', t: '공급가액', w: 116, num: true },
      { k: 'vat', t: '부가세', w: 104, num: true },
      { k: 'total', t: '합계금액', w: 120, num: true },
      { k: 'doc', t: '세금계산서', w: 112 },
      { k: 'src', t: '출처', w: 92 },
      { k: 'note', t: '적요', w: 210 }
    ],
    R: [
      { k: 'partner', t: '거래처', w: 180 },
      { k: 'sale', t: '총 매출', w: 116, num: true },
      { k: 'received', t: '총 수금', w: 116, num: true },
      { k: 'receivable', t: '남은 미수금', w: 126, num: true },
      { k: 'purchase', t: '총 매입', w: 116, num: true },
      { k: 'paid', t: '총 지급', w: 116, num: true },
      { k: 'payable', t: '남은 미지급금', w: 130, num: true },
      { k: 'balance', t: '미수금−미지급금', w: 130, num: true }
    ],
    E: [
      { k: 'd', t: '날짜', w: 104 },
      { k: 't', t: '구분', w: 62 },
      { k: 'cat', t: '항목', w: 116 },
      { k: 'partner', t: '거래처 · 적요', w: 200 },
      { k: 'supply', t: '공급가액', w: 112, num: true },
      { k: 'vat', t: '부가세', w: 100, num: true },
      { k: 'amount', t: '금액', w: 118, num: true },
      { k: 'method', t: '수단', w: 88 }
    ],
    M: [
      { k: 'ym', t: '월', w: 96 },
      { k: 'sale', t: '매출', w: 130, num: true },
      { k: 'purchase', t: '매입원가', w: 130, num: true },
      { k: 'expense', t: '일반경비', w: 130, num: true },
      { k: 'income', t: '기타수입', w: 110, num: true },
      { k: 'profit', t: '순이익', w: 130, num: true }
    ],
    /* v8: 구매관리 · 판매관리 전용 (같은 전표를 종류별로 나눠 본다) */
    B: [
      { k: 'd', t: '전표일자', w: 104 },
      { k: 'partner', t: '거래처', w: 180 },
      { k: 'supply', t: '공급가액', w: 116, num: true },
      { k: 'vat', t: '부가세', w: 100, num: true },
      { k: 'total', t: '합계금액', w: 120, num: true },
      { k: 'doc', t: '세금계산서', w: 112 },
      { k: 'src', t: '출처', w: 92 },
      { k: 'note', t: '적요', w: 200 }
    ],
    S: [
      { k: 'd', t: '전표일자', w: 104 },
      { k: 'partner', t: '거래처', w: 180 },
      { k: 'supply', t: '공급가액', w: 116, num: true },
      { k: 'vat', t: '부가세', w: 100, num: true },
      { k: 'total', t: '합계금액', w: 120, num: true },
      { k: 'doc', t: '세금계산서', w: 112 },
      { k: 'src', t: '출처', w: 92 },
      { k: 'note', t: '적요', w: 200 }
    ]
  };
  function accCols(tab) { return ACC_COLS[tab] || ACC_COLS.V; }
  function voucherCols(kind) { return ACC_COLS[kind === 'buy' ? 'B' : 'S']; }
  function accCell(r, k) {
    if (!r) return '';
    if (k === 'd') return s(r.d);
    if (k === 't') return ACC_TYPE[r.t] || (r.t === 'income' ? '수입' : '경비');
    if (k === 'partner') return s(r.partner);
    if (k === 'tax') return ACC_TAX[r.tax] || '';
    if (k === 'supply') return String(r.supply);
    if (k === 'vat') return String(r.vat);
    if (k === 'total') return String(r.total);
    if (k === 'doc') return ACC_DOC[r.doc] || '';
    if (k === 'src') return r.src === 'meat' ? '원료육' : (r.src === 'fp' ? '완제품' : '직접');
    if (k === 'note') return s(r.note);
    if (k === 'sale') return String(r.sale);
    if (k === 'received') return String(r.received);
    if (k === 'receivable') return String(r.receivable);
    if (k === 'purchase') return String(r.purchase);
    if (k === 'paid') return String(r.paid);
    if (k === 'payable') return String(r.payable);
    if (k === 'balance') return String(r.balance);
    if (k === 'cat') return s(r.cat);
    if (k === 'amount') return String(r.amount);
    if (k === 'method') return s(r.method);
    if (k === 'ym') return s(r.ym);
    if (k === 'expense') return String(r.expense);
    if (k === 'income') return String(r.income);
    if (k === 'profit') return String(r.profit);
    return '';
  }
  function accFilterVouchers(acc, o) {
    o = o || {};
    var q = s(o.q).toLowerCase(), out = [], i, v, cols = o.cols || {};
    for (i = 0; i < acc.vouchers.length; i++) {
      v = acc.vouchers[i];
      if (o.type && o.type !== 'all' && v.t !== o.type) continue;
      if (!inPeriod(v.d, o.from, o.to)) continue;
      if (q) {
        if (!textHit([v.d, accTypeName(v.t), v.partner, ACC_TAX[v.tax], v.note, accDocName(v.t, v.doc)].join(' '), o.q)) continue;
      }
      var skip = false;
      for (var k in cols) {
        if (!Object.prototype.hasOwnProperty.call(cols, k)) continue;
        if (cols[k] && cols[k].length && cols[k].indexOf(String(accCell(v, k))) < 0) { skip = true; break; }
      }
      if (skip) continue;
      out.push(v);
    }
    var key = o.sortKey || 'd', dir = o.sortKey ? (o.sortDir === -1 ? -1 : 1) : -1;
    out.sort(function (a, b) {
      var av = accCell(a, key), bv = accCell(b, key);
      var an = Number(av), bn = Number(bv);
      var c = (av !== '' && bv !== '' && isFinite(an) && isFinite(bn)) ? (an - bn) : String(av).localeCompare(String(bv), 'ko');
      if (c !== 0) return c * dir;
      return (b.id || 0) - (a.id || 0);
    });
    return out;
  }
  function accFilterExpenses(acc, o) {
    o = o || {};
    var q = s(o.q).toLowerCase(), out = [], i, v, cols = o.cols || {};
    for (i = 0; i < acc.expenses.length; i++) {
      v = acc.expenses[i];
      if (o.type && o.type !== 'all' && v.t !== o.type) continue;
      if (!inPeriod(v.d, o.from, o.to)) continue;
      if (q) {
        if (!textHit([v.d, v.cat, v.partner, v.note, v.method, v.t === 'income' ? '수입' : '경비'].join(' '), o.q)) continue;
      }
      var skip = false;
      for (var k in cols) {
        if (!Object.prototype.hasOwnProperty.call(cols, k)) continue;
        if (cols[k] && cols[k].length && cols[k].indexOf(String(accCell(v, k))) < 0) { skip = true; break; }
      }
      if (skip) continue;
      out.push(v);
    }
    out.sort(function (a, b) {
      if (a.d !== b.d) return a.d < b.d ? 1 : -1;
      return (b.id || 0) - (a.id || 0);
    });
    return out;
  }

  /* 회계 내려받기용 행 */
  function accVoucherRows(list) {
    var rows = [['전표일자', '구분', '거래처', '과세구분', '공급가액', '부가세', '합계금액', '세금계산서', '출처', '적요']];
    for (var i = 0; i < (list || []).length; i++) {
      var v = list[i];
      rows.push([v.d, accTypeName(v.t), v.partner, ACC_TAX[v.tax], v.supply, v.vat, v.total,
        accDocName(v.t, v.doc), accCell(v, 'src'), v.note]);
    }
    return rows;
  }
  function accLedgerRows(list) {
    var rows = [['거래처', '총 매출', '총 수금', '남은 미수금', '총 매입', '총 지급', '남은 미지급금', '미수금−미지급금']];
    for (var i = 0; i < (list || []).length; i++) {
      var r = list[i];
      rows.push([r.partner, r.sale, r.received, r.receivable, r.purchase, r.paid, r.payable, r.balance]);
    }
    return rows;
  }
  function accExpenseRows(list) {
    var rows = [['날짜', '구분', '항목', '거래처', '공급가액', '부가세', '금액', '수단', '적요']];
    for (var i = 0; i < (list || []).length; i++) {
      var v = list[i];
      rows.push([v.d, v.t === 'income' ? '수입' : '경비', v.cat, v.partner, v.supply, v.vat, v.amount, v.method, v.note]);
    }
    return rows;
  }
  function accMonthRows(list) {
    var rows = [['월', '매출', '매입원가', '일반경비', '기타수입', '순이익']], sum = [0, 0, 0, 0, 0], i, r;
    for (i = 0; i < (list || []).length; i++) {
      r = list[i];
      rows.push([r.ym, r.sale, r.purchase, r.expense, r.income, r.profit]);
      sum[0] += r.sale; sum[1] += r.purchase; sum[2] += r.expense; sum[3] += r.income; sum[4] += r.profit;
    }
    if (list && list.length) rows.push(['합계', sum[0], sum[1], sum[2], sum[3], sum[4]]);
    return rows;
  }

  /* ==========================================================================
     엑셀 읽기 — 외부 라이브러리 없이 ZIP + deflate 를 직접 푼다
     (인터넷이 막혀도 .xlsx 업로드가 된다. .csv 도 받는다)
     ========================================================================== */
  function inflateRaw(src, outLen) {
    var out = new Uint8Array(outLen > 0 ? outLen + 64 : Math.max(256, src.length * 8 + 256));
    var op = 0, pos = 0, bitbuf = 0, bitcnt = 0;
    var LBASE = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258];
    var LEXT = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0];
    var DBASE = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577];
    var DEXT = [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13];
    function ensure(n) {
      if (op + n <= out.length) return;
      var o2 = new Uint8Array(Math.max(out.length * 2, op + n + 256));
      o2.set(out);
      out = o2;
    }
    function bits(n) {
      while (bitcnt < n) {
        if (pos >= src.length) throw new Error('압축 데이터가 일찍 끝났습니다.');
        bitbuf |= src[pos++] << bitcnt;
        bitcnt += 8;
      }
      var v = bitbuf & ((1 << n) - 1);
      bitbuf >>>= n;
      bitcnt -= n;
      return v;
    }
    function buildHuff(lens) {
      var counts = [], maxBits = 0, i, sym;
      for (i = 0; i < 16; i++) counts[i] = 0;
      for (sym = 0; sym < lens.length; sym++) {
        if (lens[sym] > 0) { counts[lens[sym]]++; if (lens[sym] > maxBits) maxBits = lens[sym]; }
      }
      var next = [], code = 0;
      counts[0] = 0;
      for (i = 1; i <= 15; i++) { code = (code + counts[i - 1]) << 1; next[i] = code; }
      var map = {};
      for (sym = 0; sym < lens.length; sym++) {
        var len = lens[sym];
        if (!len) continue;
        map[len * 65536 + next[len]] = sym;
        next[len]++;
      }
      return { maxBits: maxBits, map: map };
    }
    function decode(h) {
      var code = 0, len;
      for (len = 1; len <= h.maxBits; len++) {
        code = (code << 1) | bits(1);
        var sym = h.map[len * 65536 + code];
        if (sym !== undefined) return sym;
      }
      throw new Error('압축 데이터를 읽지 못했습니다.');
    }
    var fixedLit = null, fixedDist = null;
    function fixed() {
      if (!fixedLit) {
        var l = [], i;
        for (i = 0; i < 144; i++) l[i] = 8;
        for (i = 144; i < 256; i++) l[i] = 9;
        for (i = 256; i < 280; i++) l[i] = 7;
        for (i = 280; i < 288; i++) l[i] = 8;
        fixedLit = buildHuff(l);
        var d = [];
        for (i = 0; i < 30; i++) d[i] = 5;
        fixedDist = buildHuff(d);
      }
    }
    var last = 0;
    while (!last) {
      last = bits(1);
      var type = bits(2);
      if (type === 0) {
        bitbuf = 0; bitcnt = 0;
        if (pos + 4 > src.length) throw new Error('압축 데이터가 일찍 끝났습니다.');
        var len = src[pos] | (src[pos + 1] << 8);
        pos += 4;
        ensure(len);
        for (var s0 = 0; s0 < len; s0++) out[op++] = src[pos++];
      } else if (type === 1) {
        fixed();
        for (;;) {
          var sym1 = decode(fixedLit);
          if (sym1 < 256) { ensure(1); out[op++] = sym1; }
          else if (sym1 === 256) break;
          else {
            var li = sym1 - 257;
            var length = LBASE[li] + bits(LEXT[li]);
            var ds = decode(fixedDist);
            var dist = DBASE[ds] + bits(DEXT[ds]);
            ensure(length);
            for (var k1 = 0; k1 < length; k1++) { out[op] = out[op - dist]; op++; }
          }
        }
      } else if (type === 2) {
        var hlit = bits(5) + 257, hdist = bits(5) + 1, hclen = bits(4) + 4;
        var order = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15];
        var clens = [], i2;
        for (i2 = 0; i2 < 19; i2++) clens[i2] = 0;
        for (i2 = 0; i2 < hclen; i2++) clens[order[i2]] = bits(3);
        var ch = buildHuff(clens);
        var lens2 = [], n2 = 0;
        while (n2 < hlit + hdist) {
          var cs = decode(ch);
          if (cs < 16) { lens2[n2++] = cs; }
          else if (cs === 16) {
            var rep = 3 + bits(2), pv = lens2[n2 - 1];
            while (rep--) lens2[n2++] = pv;
          } else if (cs === 17) {
            var rep2 = 3 + bits(3);
            while (rep2--) lens2[n2++] = 0;
          } else {
            var rep3 = 11 + bits(7);
            while (rep3--) lens2[n2++] = 0;
          }
        }
        var litLens = lens2.slice(0, hlit), distLens = lens2.slice(hlit, hlit + hdist);
        var litH = buildHuff(litLens), distH = buildHuff(distLens);
        for (;;) {
          var sym2 = decode(litH);
          if (sym2 < 256) { ensure(1); out[op++] = sym2; }
          else if (sym2 === 256) break;
          else {
            var li2 = sym2 - 257;
            var length2 = LBASE[li2] + bits(LEXT[li2]);
            var dcode = decode(distH);
            var dist2 = DBASE[dcode] + bits(DEXT[dcode]);
            ensure(length2);
            for (var k2 = 0; k2 < length2; k2++) { out[op] = out[op - dist2]; op++; }
          }
        }
      } else {
        throw new Error('지원하지 않는 압축 방식입니다.');
      }
    }
    return out.subarray(0, op);
  }

  function unzip(bytes) {
    var i, eocd = -1;
    for (i = bytes.length - 22; i >= 0 && i >= bytes.length - 66000; i--) {
      if (bytes[i] === 0x50 && bytes[i + 1] === 0x4b && bytes[i + 2] === 0x05 && bytes[i + 3] === 0x06) { eocd = i; break; }
    }
    if (eocd < 0) throw new Error('엑셀(ZIP) 파일이 아닙니다.');
    function u16(p) { return bytes[p] | (bytes[p + 1] << 8); }
    function u32(p) { return (bytes[p] | (bytes[p + 1] << 8) | (bytes[p + 2] << 16) | (bytes[p + 3] << 24)) >>> 0; }
    var count = u16(eocd + 10), cdOff = u32(eocd + 16), p = cdOff, files = {};
    for (i = 0; i < count; i++) {
      if (u32(p) !== 0x02014b50) break;
      var nameLen = u16(p + 28), extraLen = u16(p + 30), cmtLen = u16(p + 32);
      var method = u16(p + 10), csize = u32(p + 20), usize = u32(p + 24), lho = u32(p + 42);
      var name = '';
      for (var j = 0; j < nameLen; j++) name += String.fromCharCode(bytes[p + 46 + j]);
      var lnl = u16(lho + 26), lel = u16(lho + 28), start = lho + 30 + lnl + lel;
      var raw = bytes.subarray(start, start + csize);
      var data;
      if (method === 0) data = raw;
      else if (method === 8) data = inflateRaw(raw, usize);
      else throw new Error('엑셀 안의 압축 방식을 풀 수 없습니다.');
      files[name] = data;
      p += 46 + nameLen + extraLen + cmtLen;
    }
    return files;
  }
  function bytesToStr(b) {
    var out = [], i, c, c2;
    for (i = 0; i < b.length; i++) {
      c = b[i];
      if (c < 0x80) out.push(String.fromCharCode(c));
      else if (c < 0xE0) out.push(String.fromCharCode(((c & 0x1F) << 6) | (b[++i] & 0x3F)));
      else if (c < 0xF0) { c2 = b[++i]; out.push(String.fromCharCode(((c & 0x0F) << 12) | ((c2 & 0x3F) << 6) | (b[++i] & 0x3F))); }
      else {
        var cp = ((c & 0x07) << 18) | ((b[++i] & 0x3F) << 12) | ((b[++i] & 0x3F) << 6) | (b[++i] & 0x3F);
        cp -= 0x10000;
        out.push(String.fromCharCode(0xD800 + (cp >> 10), 0xDC00 + (cp & 0x3FF)));
      }
    }
    return out.join('');
  }
  function xmlText(v) {
    return String(v || '').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"')
      .replace(/&apos;/g, "'").replace(/&#(\d+);/g, function (m, d) { return String.fromCharCode(Number(d)); })
      .replace(/&amp;/g, '&');
  }
  function tagTexts(sv, tag) {
    var re = new RegExp('<' + tag + '[^>]*>([\\s\\S]*?)<\\/' + tag + '>', 'g'), m, out = [];
    while ((m = re.exec(sv))) out.push(xmlText(m[1].replace(/<[^>]+>/g, '')));
    return out;
  }
  function colIndex(ref) {
    var m = /^([A-Z]+)/.exec(String(ref || '').toUpperCase());
    if (!m) return -1;
    var n = 0;
    for (var i = 0; i < m[1].length; i++) n = n * 26 + (m[1].charCodeAt(i) - 64);
    return n - 1;
  }
  /* .xlsx 바이트 → 2차원 배열 (첫 시트) */
  function xlsxRows(bytes) {
    var files = unzip(bytes);
    var shared = [];
    if (files['xl/sharedStrings.xml']) {
      var ss = bytesToStr(files['xl/sharedStrings.xml']);
      var re = /<si[^>]*>([\s\S]*?)<\/si>/g, m;
      while ((m = re.exec(ss))) {
        var ts = tagTexts(m[1], 't');
        shared.push(ts.join(''));
      }
    }
    var sheetName = 'xl/worksheets/sheet1.xml';
    if (!files[sheetName]) {
      for (var k in files) if (Object.prototype.hasOwnProperty.call(files, k) && /^xl\/worksheets\/sheet\d+\.xml$/.test(k)) { sheetName = k; break; }
    }
    if (!files[sheetName]) throw new Error('엑셀에서 표(시트)를 찾지 못했습니다.');
    var sx = bytesToStr(files[sheetName]);
    var rows = [], rowRe = /<row[^>]*>([\s\S]*?)<\/row>/g, rm;
    while ((rm = rowRe.exec(sx))) {
      var cells = [], cellRe = /<c([^>]*?)(?:\/>|>([\s\S]*?)<\/c>)/g, cm;
      while ((cm = cellRe.exec(rm[1]))) {
        var attrs = cm[1] || '', inner = cm[2] || '';
        var refM = /r="([A-Z]+\d+)"/.exec(attrs);
        var idx = refM ? colIndex(refM[1]) : cells.length;
        if (idx < 0) idx = cells.length;
        var tM = /t="([^"]+)"/.exec(attrs);
        var type = tM ? tM[1] : 'n';
        var val = '';
        if (type === 'inlineStr') {
          val = tagTexts(inner, 't').join('');
        } else {
          var vm = /<v[^>]*>([\s\S]*?)<\/v>/.exec(inner);
          var raw = vm ? xmlText(vm[1]) : '';
          if (type === 's') val = shared[Number(raw)] !== undefined ? shared[Number(raw)] : '';
          else if (type === 'b') val = raw === '1' ? 'TRUE' : 'FALSE';
          else if (type === 'str') val = raw;
          else if (raw === '') val = '';
          else val = isFinite(Number(raw)) ? Number(raw) : raw;
        }
        while (cells.length < idx) cells.push('');
        cells[idx] = val;
      }
      rows.push(cells);
    }
    return rows;
  }
  /* .csv 텍스트 → 2차원 배열 */
  function csvRows(text) {
    text = String(text || '').replace(/^\uFEFF/, '').replace(/\r\n/g, '\n').replace(/\r/g, '\n');
    var rows = [], row = [], cell = '', q = false, i, ch;
    for (i = 0; i < text.length; i++) {
      ch = text.charAt(i);
      if (q) {
        if (ch === '"') {
          if (text.charAt(i + 1) === '"') { cell += '"'; i++; }
          else q = false;
        } else cell += ch;
      } else if (ch === '"') q = true;
      else if (ch === ',' || ch === '\t') { row.push(cell); cell = ''; }
      else if (ch === '\n') { row.push(cell); rows.push(row); row = []; cell = ''; }
      else cell += ch;
    }
    if (cell !== '' || row.length) { row.push(cell); rows.push(row); }
    return rows;
  }

  /* ---------- 업로드 양식 읽기 (머리글 이름은 조금 달라도 된다) ---------- */
  function toDateStr(v) {
    if (v === null || v === undefined || v === '') return '';
    if (typeof v === 'number' && v > 20000 && v < 80000) {
      var dt = new Date(Math.round((v - 25569) * 86400 * 1000));
      return dt.getUTCFullYear() + '-' + pad2(dt.getUTCMonth() + 1) + '-' + pad2(dt.getUTCDate());
    }
    var t = String(v).replace(/^\s+|\s+$/g, '');
    var m = /^(\d{4})[.\-\/년\s]+(\d{1,2})[.\-\/월\s]+(\d{1,2})/.exec(t);
    if (m) return m[1] + '-' + pad2(Number(m[2])) + '-' + pad2(Number(m[3]));
    m = /^(\d{2})[.\-\/](\d{1,2})[.\-\/](\d{1,2})$/.exec(t);
    if (m) return (Number(m[1]) < 70 ? '20' : '19') + m[1] + '-' + pad2(Number(m[2])) + '-' + pad2(Number(m[3]));
    return '';
  }
  function toNum(v) {
    if (v === null || v === undefined || v === '') return 0;
    if (typeof v === 'number') return isFinite(v) ? v : 0;
    var t = String(v).replace(/[, \u20a9\ufeff]/g, '').replace(/원|개|kg|팩|박스|봉|병|g|L|ml/gi, '');
    var neg = /^\(.*\)$/.test(t);
    t = t.replace(/[()]/g, '');
    var n = Number(t);
    if (!isFinite(n)) return 0;
    return neg ? -n : n;
  }
  function normHead(v) {
    return String(v === null || v === undefined ? '' : v).replace(/[\s\(\)\[\]\/\*\-]/g, '').toLowerCase();
  }
  var HEAD_MAP = {
    date: ['날짜', '일자', '거래일', '거래일자', '입출고일', '전표일자', 'txdate', 'date'],
    type: ['구분', '입출고', '입출고구분', '종류', 'type'],
    code: ['상품코드', '코드', '출고상품코드', '품목코드', 'code'],
    name: ['상품명', '품목명', '출고상품명', '품명', 'name', '적요', '내용'],
    spec: ['규격', '사이즈', 'spec'],
    unit: ['단위', 'unit'],
    qty: ['수량', '중량', 'qty', '입출고수량'],
    inprice: ['입고단가', '매입단가', '원가', 'inprice'],
    outprice: ['출고단가', '판매단가', '단가', 'outprice', 'price'],
    expiry: ['소비기한', 'expiry'],
    lot: ['로트', '로트번호', '로트번호/코드', 'lot', 'lotno'],
    ind: ['입고일', '입고일자', 'indate'],
    partner: ['거래처', '거래처명', '업체명', '매입처', 'partner', '사용처'],
    note: ['비고', '메모', 'note'],
    amount: ['금액', '합계', '합계금액', 'amount', 'total'],
    supply: ['공급가액', '공급가', 'supply'],
    vat: ['부가세', '세액', '부가세액', 'vat'],
    out: ['출금', '지출', '출금액', 'withdraw'],
    'in': ['입금', '수입', '입금액', 'deposit'],
    category: ['항목', '분류', '카테고리', 'category'],
    method: ['수단', '결제수단', '카드', 'method']
  };
  function mapHeader(row) {
    var map = {}, i, key, list, j, h;
    for (i = 0; i < row.length; i++) {
      h = normHead(row[i]);
      if (!h) continue;
      for (key in HEAD_MAP) {
        if (!Object.prototype.hasOwnProperty.call(HEAD_MAP, key)) continue;
        if (map[key] !== undefined) continue;
        list = HEAD_MAP[key];
        for (j = 0; j < list.length; j++) {
          if (h === normHead(list[j])) { map[key] = i; break; }
        }
      }
      /* '기한'으로 끝나는 열은 소비기한 열로 본다 (예전 양식의 머리글도 읽는다) */
      if (map.expiry === undefined && h.length >= 2 && h.slice(-2) === '기한') map.expiry = i;
    }
    return map;
  }
  /* kind: 'fp_tx' | 'fp_price' | 'acc_expense' */
  function parseSheet(rows, kind) {
    var out = [], skipped = 0, i, headIdx = -1, map = null, m;
    if (!rows || !rows.length) return { rows: out, skipped: 0, error: '읽을 줄이 없습니다.' };
    for (i = 0; i < Math.min(15, rows.length); i++) {
      m = mapHeader(rows[i] || []);
      if (m.qty !== undefined || m.price !== undefined || m.name !== undefined || m.code !== undefined ||
          m.amount !== undefined || m.out !== undefined || m['in'] !== undefined) {
        headIdx = i; map = m; break;
      }
    }
    if (headIdx < 0) return { rows: out, skipped: 0, error: '머리글 줄을 찾지 못했습니다. 양식의 열 이름을 확인해 주세요.' };
    function cell(row, k) { return map[k] === undefined ? '' : row[map[k]]; }
    for (i = headIdx + 1; i < rows.length; i++) {
      var r = rows[i];
      if (!r || !r.length) continue;
      if (kind === 'fp_tx') {
        var qty = toNum(cell(r, 'qty'));
        var code = s(cell(r, 'code')), name = s(cell(r, 'name'));
        if (!(qty > 0) || (!code && !name)) { if (name || code) skipped++; continue; }
        var tn = s(cell(r, 'type'));
        var type = (/출고|OUT|판매|반품|출하/i.test(tn)) ? 'OUT' : 'IN';
        out.push({
          date: toDateStr(cell(r, 'date')), type: type, code: code, name: name,
          spec: s(cell(r, 'spec')), unit: s(cell(r, 'unit')), qty: qty,
          price: toNum(cell(r, 'inprice')) || toNum(cell(r, 'outprice')) || 0,
          expiry: toDateStr(cell(r, 'expiry')), partner: s(cell(r, 'partner')),
          lot_no: s(cell(r, 'lot')), in_date: toDateStr(cell(r, 'ind')),
          note: s(cell(r, 'note'))
        });
      } else if (kind === 'fp_price') {
        var c2 = s(cell(r, 'code')), n2 = s(cell(r, 'name'));
        if (!c2 && !n2) { skipped++; continue; }
        var ip = cell(r, 'inprice'), op = cell(r, 'outprice');
        out.push({
          code: c2, name: n2, spec: s(cell(r, 'spec')), unit: s(cell(r, 'unit')),
          in_price: ip === '' ? null : toNum(ip), out_price: op === '' ? null : toNum(op)
        });
      } else {
        var outAmt = toNum(cell(r, 'out')), inAmt = toNum(cell(r, 'in'));
        var amt = toNum(cell(r, 'amount'));
        var isIncome = inAmt > 0 && outAmt <= 0;
        var val = outAmt > 0 ? outAmt : (inAmt > 0 ? inAmt : amt);
        if (!(val > 0)) { skipped++; continue; }
        out.push({
          date: toDateStr(cell(r, 'date')), type: isIncome ? 'income' : 'expense',
          category: s(cell(r, 'category')), partner: s(cell(r, 'partner')),
          amount: val, tax_type: 'free', method: s(cell(r, 'method')),
          note: s(cell(r, 'name')) || s(cell(r, 'note'))
        });
      }
    }
    return { rows: out, skipped: skipped, error: out.length ? '' : '올릴 줄이 없습니다. 양식의 열 이름을 확인해 주세요.' };
  }

  /* ==========================================================================
     v8.1 — 거래처 DB(2,350) + 스마트 부분검색(공백 토큰 AND)
       partners_data.js 가 window.MIRS_PARTNERS 에 [열 배열] 로 담아 둔다.
       검색은 '알전' → '알전각', '자 슈프' → '탐나는피자 슈프림불고기' 처럼
       공백으로 나눈 모든 토큰이 들어 있으면 맞는 것으로 본다.
     ========================================================================== */
  var PARTNER_KEYS = ['no', 'n', 'a', 'k', 'tel', 'hp', 'fax', 'own', 'addr', 'biz', 'item', 'acct', 'email', 'mgr', 'mgrTel'];
  var PARTNERS = [], PARTNER_BY_NAME = {};
  function bizDigits(v) { return String(v === null || v === undefined ? '' : v).replace(/[^0-9]/g, ''); }
  function bizFmt(v) {
    var d = bizDigits(v);
    if (d.length === 10) return d.slice(0, 3) + '-' + d.slice(3, 5) + '-' + d.slice(5);
    return s(v);
  }
  function partnerLoad(head, rows) {
    var keys = (head && head.length) ? head : PARTNER_KEYS;
    var out = [], map = {}, i, j, r, p, hay;
    for (i = 0; i < (rows || []).length; i++) {
      r = rows[i] || [];
      p = {};
      for (j = 0; j < keys.length; j++) p[keys[j]] = s(r[j]);
      if (!p.n && !p.no) continue;
      p.noFmt = bizFmt(p.no);
      p.off = /^\(사용안함\)/.test(p.a) || /^\(사용안함\)/.test(p.n);
      hay = [p.n, p.a, p.own, p.biz, p.item, p.addr, p.tel, p.fax, p.no, p.noFmt].join(' ').toLowerCase();
      p.hay = hay;
      out.push(p);
      if (p.n && !map[p.n]) map[p.n] = p;
      if (p.a && !map[p.a]) map[p.a] = p;
    }
    PARTNERS = out; PARTNER_BY_NAME = map;
    return out.length;
  }
  function partnerList() { return PARTNERS; }
  function partnerCount() { return PARTNERS.length; }
  function partnerByName(name) { var t = s(name); return t ? (PARTNER_BY_NAME[t] || null) : null; }
  /* ---------- 공백 토큰 AND 검색 ---------- */
  function smartTokens(q) {
    var t = String(q === null || q === undefined ? '' : q).toLowerCase();
    t = t.replace(/[·,;:\/\\()\[\]{}"'`]+/g, ' ');
    var arr = t.split(/\s+/), out = [], i;
    for (i = 0; i < arr.length; i++) if (arr[i]) out.push(arr[i]);
    return out;
  }
  function smartHit(hay, q) {
    var toks = smartTokens(q), i, h = String(hay === null || hay === undefined ? '' : hay).toLowerCase();
    if (!toks.length) return true;
    for (i = 0; i < toks.length; i++) {
      if (h.indexOf(toks[i]) >= 0) continue;
      if (/^[ㄱ-ㅎ]+$/.test(toks[i]) && chosung(h).indexOf(toks[i]) >= 0) continue;
      return false;
    }
    return true;
  }
  /* 0 = 정확히 같음 · 1 = 앞에서 시작 · 2 = 통째로 포함 · 3 = 토큰이 단어 앞 · 4 = 토큰 포함 · -1 = 안 맞음 */
  function smartScore(hay, q, label) {
    var qq = s(q).toLowerCase();
    if (!qq) return 0;
    var h = String(hay === null || hay === undefined ? '' : hay).toLowerCase();
    var l = String(label === null || label === undefined ? '' : label).toLowerCase();
    if (l === qq) return 0;
    if (l.indexOf(qq) === 0) return 1;
    if (h.indexOf(qq) >= 0) return 2;
    if (!smartHit(h, q)) return -1;
    var toks = smartTokens(q), i, atStart = true, tk;
    for (i = 0; i < toks.length; i++) {
      tk = toks[i].replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      if (!new RegExp('(^|[\\s·,;:/(\\[-])' + tk).test(h)) { atStart = false; break; }
    }
    return atStart ? 3 : 4;
  }
  /* items: [{v: 값, t: 제목, s: 보조설명, h: 검색용 문자열}] → 순위 정렬 */
  function smartPick(items, q, limit) {
    var qq = s(q), out = [], i, it, sc;
    var list = items || [];
    if (!qq) { for (i = 0; i < list.length && (!limit || out.length < limit); i++) out.push(list[i]); return out; }
    var ranked = [];
    for (i = 0; i < list.length; i++) {
      it = list[i];
      sc = smartScore(it.h || it.v, qq, it.t || it.v);
      if (sc < 0) continue;
      ranked.push({ it: it, sc: sc, len: String(it.t || it.v || '').length, ord: i });
    }
    ranked.sort(function (a, b) {
      if (a.sc !== b.sc) return a.sc - b.sc;
      if (a.len !== b.len) return a.len - b.len;
      return a.ord - b.ord;
    });
    for (i = 0; i < ranked.length && (!limit || out.length < limit); i++) out.push(ranked[i].it);
    return out;
  }
  /* 거래처 이름·별칭·사업자번호로 한 건 찾기 */
  function partnerOf(q) {
    var t = s(q);
    if (!t) return null;
    var i, p, d = bizDigits(t);
    if (d.length === 10) for (i = 0; i < PARTNERS.length; i++) if (PARTNERS[i].no === d) return PARTNERS[i];
    p = partnerByName(t);
    if (p) return p;
    var hit = smartPick(partnerItems(), t, 1);
    return hit.length ? hit[0].p : null;
  }
  function partnerItems() {
    var out = [], i, p;
    for (i = 0; i < PARTNERS.length; i++) {
      p = PARTNERS[i];
      out.push({
        p: p, v: p.n, t: p.n, h: p.hay,
        s: [p.a && p.a !== p.n ? p.a : '', p.noFmt, p.own, p.addr].filter(function (x) { return !!x; }).join(' · ')
          + (p.off ? '  (사용안함)' : '')
      });
    }
    return out;
  }
  function partnerSuggest(q, limit) {
    return smartPick(partnerItems(), q, limit || 12);
  }
  /* 명세표 공급받는자 칸 — 거래처 DB에서 등록번호·상호·주소·전화·팩스·대표자를 채운다 */
  function partnerBuyer(nameOrPartner) {
    var p = (nameOrPartner && nameOrPartner.n !== undefined) ? nameOrPartner : partnerOf(nameOrPartner);
    if (!p) return { name: s(nameOrPartner && nameOrPartner.n !== undefined ? nameOrPartner.n : nameOrPartner), bizNo: '', owner: '', addr: '', tel: '', fax: '', found: false };
    return {
      name: p.n, alias: p.a, bizNo: p.noFmt, owner: p.own, addr: p.addr,
      tel: p.tel || p.hp || '', fax: p.fax, biz: p.biz, item: p.item, found: true
    };
  }

  /* ==========================================================================
     v17 — 통합 재고 · 통합 수불
       원료육(lots·tx_logs)과 완제품·부자재(fp_products·fp_lots·fp_logs)를
       같은 표준 줄로 합친다.
       · 구분은 일곱 가지로 통일한다 — 원료육 · 완제품 · 소스 · 향신료 · 야채 · 부자재 · 기타
       · v18 통합 재고 12칸: 품목코드·창고·입고일을 빼고 원산지와 브랜드를 두 칸으로 나눈다.
       · 재고: 로트 한 줄 = 창고 한 곳. 일곱 구분 모두 냉동 · 냉장 · 실온을 고른다.
               원료육은 냉동고 · 냉장고로 부르고, 해동으로 옮겨진 로트는 냉장(해동)으로 보여 준다.
       · 완제품은 대분류가 완제품 하나이고, 자체생산/외부매입은 세부분류 칸에 자체 / 매입으로 쓴다.
       · 제조일은 fp_lots.memo 의 mfg:YYYY-MM-DD 꼬리표로 두고, 없으면 입고일을 쓴다.
       · 수불: 이력 한 건 = 한 줄. 그 거래 직후 로트에 남은 수량을 잔여재고로 계산한다.
     ========================================================================== */
  var UNI_CATS = ['원료육', '완제품', '소스', '향신료', '야채', '부자재', '기타'];
  var UNI_GROUP_KEYS = ['meat', 'fg', 'sauce', 'spice', 'veg', 'sub', 'etc'];
  var UNI_WH_NAME = { F: '냉동', C: '냉장', A: '실온' };
  /* 원료육은 냉동고 · 냉장고로 부른다 */
  var UNI_WH_MEAT = { F: '냉동고', C: '냉장고', A: '냉장고' };
  var UNI_WH_KEYS = ['F', 'C', 'A'];
  var UNI_GROUPS = { all: '전체', meat: '원료육', fg: '완제품', mat: '부재료', sauce: '소스', spice: '향신료',
    veg: '야채', sub: '부자재', etc: '기타' };
  /* 기존 표기(부자재·소스 · 완제품(자체생산) · 야채류 · 부재료 …)를 일곱 구분으로 옮긴다.
     모르는 이름은 완제품으로 둔다(fp_products 의 기본 대분류가 완제품이다). */
  var UNI_CAT_RULES = [
    { g: 'sub', re: /부재|부자재|포장|박스|테이프|라벨|용기|봉투|트레이|완충재|소모품/ },
    { g: 'spice', re: /향신|후추|시즈닝|파우더|소금|고춧가루|마늘가루|양념가루/ },
    { g: 'veg', re: /야채|채소|농산|양파|대파|쪽파|당근|버섯|감자|마늘|배추|무청|무우|상추|깻잎|파프리카/ },
    { g: 'sauce', re: /소스|양념|드레싱|케찹|케첩|마요|시럽|식초|간장/ },
    { g: 'meat', re: /원료육|원육|생육|정육/ },
    { g: 'fg', re: /완제품|치킨|피자|소시지|떡갈비|튀김|만두|너겟|스테이크|함박|돈까스|돈가스|핫도그/ },
    { g: 'etc', re: /기타|잡화|기타품목/ }
  ];
  function uniCatGroupOfName(cat) {
    var c = s(cat), i, r;
    if (!c) return 'fg';
    for (i = 0; i < UNI_CAT_RULES.length; i++) {
      r = UNI_CAT_RULES[i];
      if (r.re.test(c)) return r.g;
    }
    return 'fg';
  }
  function uniGroupName(g) { return UNI_GROUPS[g] || UNI_GROUPS.etc; }
  function uniGroupOrder(g) {
    var i = UNI_GROUP_KEYS.indexOf(g);
    return i < 0 ? UNI_GROUP_KEYS.length : i;
  }
  /* v38 — 오른쪽 재고 표를 «맨 처음 원료육 화면»처럼 슬림하게 되돌린다.
     원료육 = 육류 · 원산지 · 업체명 · 브랜드 · 입고일 · 소비기한 · 재고 (+ 맨 끝 작업)
     완제품 · 부재료 · 부자재 = 구분 · 규격/코드 · 거래처 · 입고일 · 소비기한 · 재고 (+ 작업)
     품명은 품목 띠 줄에 한 번만, 창고는 전체 재고에서만 재고 숫자 앞 점으로 붙는다. */
  var UNI_COLS = [
    { k: 'sub', t: '육류', w: 74, f: 1 },
    { k: 'org', t: '원산지', w: 106, f: 1 },
    { k: 'vendor', t: '업체명', w: 176, f: 1 },
    { k: 'brnd', t: '브랜드', w: 150, f: 1 },
    { k: 'inD', t: '입고일', w: 118, f: 1 },
    { k: 'e', t: '소비기한', w: 188, f: 1 },
    { k: 'qty', t: '재고', w: 196, num: true }
  ];
  /* v38 — 완제품 · 부재료(소스·향신료·야채) · 부자재도 같은 1단 표 원리로 7칸 */
  var UNI_FP_COLS = [
    { k: 'sub', t: '구분', w: 96, f: 1 },
    { k: 'spec', t: '규격/코드', w: 168 },
    { k: 'vendor', t: '거래처', w: 208, f: 1 },
    { k: 'inD', t: '입고일', w: 118, f: 1 },
    { k: 'e', t: '소비기한', w: 188, f: 1 },
    { k: 'qty', t: '재고', w: 168, num: true }
  ];
  var UNI_VIEW_COLS = {
    meat: UNI_COLS,
    fg: UNI_FP_COLS,
    etc: UNI_FP_COLS
  };
  /* CSV 는 화면보다 넓게 — 품명 · 로트번호 · 창고 · 단가 · 재고금액까지 «모든 필드»를 그대로 내보낸다. */
  var UNI_CSV_COLS = [
    { k: 'cat', t: '품목구분' },
    { k: 'sub', t: '세부분류' },
    { k: 'n', t: '품명' },
    { k: 'spec', t: '규격/단위' },
    { k: 'org', t: '원산지' },
    { k: 'vendor', t: '업체명' },
    { k: 'brnd', t: '브랜드' },
    { k: 'lot', t: '로트번호' },
    { k: 'wh', t: '창고' },
    { k: 'inD', t: '입고일' },
    { k: 'e', t: '소비기한' },
    { k: 'qty', t: '재고' },
    { k: 'price', t: '단가' },
    { k: 'amt', t: '재고금액' }
  ];
  /* 구분 키 → 그 전용 화면의 열. 빈 값(all)이면 원료육과 같은 8칸(품목 칸은 띠 줄이 맡는다) */
  function uniViewCols(g) {
    if (g === 'meat') return UNI_VIEW_COLS.meat;
    if (g === 'fg') return UNI_VIEW_COLS.fg;
    if (g && (UNI_GROUP_KEYS.indexOf(g) >= 0 || g === 'mat')) return UNI_VIEW_COLS.etc;
    return UNI_COLS;
  }
  var UNI_TX_COLS = [
    { k: 'd', t: '날짜', w: 106, f: 1 },
    { k: 'gc', t: '품목구분', w: 122, f: 1 },
    { k: 'tk', t: '거래구분', w: 92, f: 1 },
    { k: 'code', t: '품목코드', w: 100, f: 1 },
    { k: 'n', t: '품목명', w: 228, f: 1 },
    { k: 'spec', t: '규격·단위', w: 108 },
    { k: 'lot', t: '로트번호', w: 122 },
    { k: 'p', t: '거래처·생산품목', w: 184, f: 1 },
    { k: 'inQ', t: '입고수량', w: 82, num: true },
    { k: 'outQ', t: '출고수량', w: 96, num: true },
    { k: 'bal', t: '잔여재고', w: 92, num: true },
    { k: 'price', t: '단가(원)', w: 86, num: true },
    { k: 'amt', t: '금액(원)', w: 104, num: true },
    { k: 'worker', t: '작업자', w: 70, f: 1 }
  ];
  function uniPad(n, w) {
    var t = String(n);
    while (t.length < w) t = '0' + t;
    return t;
  }
  function uniYymm(d) {
    var t = s(d).replace(/[^0-9]/g, '');
    return t.length >= 6 ? t.slice(2, 6) : '';
  }
  /* 로트번호 — 입고일(YYMM) + 번호. LOT-2611-014 */
  function uniLotNo(d, id) {
    return 'LOT-' + (uniYymm(d) || '0000') + '-' + uniPad(Math.abs(Number(id) || 0), 3);
  }
  /* 원료육 품목코드 — 품목명·육류 이름을 정렬해 RM-1001 부터 붙인다(같은 데이터면 늘 같은 코드) */
  function uniMeatCodes(lots) {
    var keys = [], seen = {}, out = {}, i, l, k;
    for (i = 0; i < (lots || []).length; i++) {
      l = lots[i];
      if (!l) continue;
      k = nz(l.n) + '\u0001' + nz(l.mt);
      if (seen[k]) continue;
      seen[k] = 1; keys.push(k);
    }
    keys.sort(function (a, b) { return a < b ? -1 : (a > b ? 1 : 0); });
    for (i = 0; i < keys.length; i++) out[keys[i]] = 'RM-' + (1001 + i);
    return out;
  }
  function uniMeatCodeOf(map, x) {
    if (!x) return '';
    return map[nz(x.n) + '\u0001' + nz(x.mt)] || '';
  }
  /* 완제품·부자재 통합 구분 — 품목의 세부분류를 일곱 구분 중 하나로 옮긴다.
     원료육은 lots 에서만 나오므로 fp 품목은 원료육으로 두지 않는다(기타로 둔다). */
  function uniFpCat(p, fpLogs) {
    var g = uniCatGroupOfName(p && p.cat);
    return g === 'meat' ? '기타' : uniGroupName(g);
  }
  /* 완제품 자체/매입 — 자체생산 입고이거나 품목 매입처가 '자체생산'이면 자체 */
  function uniFpFlag(p, fpLogs) {
    var i;
    if (s(p && p.sup).indexOf('자체생산') >= 0) return '자체';
    if (s(p && p.cat).indexOf('자체생산') >= 0) return '자체';
    if (s(p && p.cat).indexOf('외부매입') >= 0) return '매입';
    for (i = 0; i < (fpLogs || []).length; i++) {
      if (fpLogs[i] && fpLogs[i].code === p.code && selfMadeLog(fpLogs[i])) return '자체';
    }
    return '매입';
  }
  function uniGroupOf(cat) {
    var t = s(cat);
    if (t === '원료육') return 'meat';
    return uniCatGroupOfName(t);
  }
  /* fp_lots.memo 에 적어 두는 보관 위치 꼬리표 — 기존 글은 그대로 두고 wh:F/wh:C/wh:A 만 바꾼다 */
  var UNI_WH_TAG = /(?:\[)?\bwh\s*[:=]\s*([FCA])(?:\])?/i;
  function uniWhOfMemo(memo) {
    var m = UNI_WH_TAG.exec(s(memo));
    if (!m) return 'A';
    var w = String(m[1]).toUpperCase();
    return w === 'F' || w === 'C' ? w : 'A';
  }
  function uniMemoWh(memo, wh) {
    var w = wh === 'F' ? 'F' : (wh === 'C' ? 'C' : 'A');
    var rest = s(memo).replace(UNI_WH_TAG, ' ').replace(/\s+/g, ' ').replace(/^\s+|\s+$/g, '');
    if (w === 'A') return rest;                 /* 실온은 꼬리표를 달지 않는다(기본값) */
    return (rest ? rest + ' ' : '') + 'wh:' + w;
  }
  /* v18 — 제조일 꼬리표(fp_lots.memo 의 mfg:YYYY-MM-DD). 입고할 때 완제품 줄에서 받는다. */
  var UNI_MFG_TAG = /(?:\[)?\bmfg\s*[:=]\s*([0-9]{4}-[0-9]{2}-[0-9]{2})(?:\])?/i;
  function uniMfgOfMemo(memo) {
    var m = UNI_MFG_TAG.exec(s(memo));
    return m ? m[1] : '';
  }
  function uniMemoMfg(memo, mfg) {
    var rest = s(memo).replace(UNI_MFG_TAG, ' ').replace(/\s+/g, ' ').replace(/^\s+|\s+$/g, '');
    var d = s(mfg).slice(0, 10);
    if (!/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(d)) return rest;
    return (rest ? rest + ' ' : '') + 'mfg:' + d;
  }
  /* 규격/단위 칸 — 규격에 단위가 이미 들어 있으면 한 번만 적는다 (1박스/10EA / 박스 → 1박스/10EA) */
  function uniSpecText(spec, unit) {
    var sp = s(spec), un = s(unit);
    if (!sp && !un) return '-';
    if (!sp) return un;
    if (!un || sp === un) return sp;
    if (sp.indexOf(un) >= 0) return sp;
    return sp + ' / ' + un;
  }
  function uniObMeat(l) {
    var parts = [], o = s(l && l.o), b = s(l && l.b) || s(l && l.v);
    if (o) parts.push(o);
    if (b && b !== o) parts.push(b);
    return parts.join(' · ') || '-';
  }
  /* 세부분류 칸 — 완제품은 자체 / 매입, 나머지는 품목 세부분류 */
  function uniSubText(r) {
    if (!r) return '-';
    if (r.cat === '완제품' && r.flag) return r.flag;
    return r.sub || '-';
  }

  /* ---------- 통합 재고 줄 ---------- */
  /* v19 — opt.zero = 재고 0 포함. 재고가 다 나가 0 이 된 로트도 한 줄로 만든다.
     (과거 소진 로트를 다시 볼 수 있게. 기본값은 예전처럼 0 로트를 감춘다.) */
  function uniMeatStockRow(l, codes, wh, thaw, qty) {
    return { kind: 'meat', g: 'meat', cat: '원료육', sub: l.mt || '-', code: uniMeatCodeOf(codes, l),
      n: l.n, spec: 'kg', unit: 'kg', ob: uniObMeat(l), lot: uniLotNo(l.i, l.dbid),
      org: l.o || '', brnd: l.b || '', mfg: '',
      wh: wh, thaw: !!thaw, flag: '', inD: l.i || '', e: l.e || '', qty: r2(qty), price: r2(l.price),
      amt: r0(qty * l.price), lotId: l.id, dbid: l.dbid, vendor: l.v || '' };
  }
  function uniStockRows(st, opt) {
    st = st || {};
    var showZero = !!(opt && opt.zero);
    var out = [], codes = uniMeatCodes(st.lots), i, l, p, cat, list, thawed = {}, thawKeys = {};
    var fQ, cQ, th, keepF, keepC;   /* v19 — 0 포함 판단용 */
    /* 해동 이력이 있는 로트 — 냉장 줄을 냉장(해동)으로 보여 준다.
       로트 id 가 없는 예전 이력은 이름·업체·입고일·소비기한으로 찾는다. */
    for (i = 0; i < (st.logs || []).length; i++) {
      l = st.logs[i];
      if (!l || l.t !== 'thaw') continue;
      if (l.lid) thawed['L' + l.lid] = 1;
      else thawKeys['M||' + [l.n, l.v, l.i, l.e].join('|')] = 1;
    }
    for (i = 0; i < (st.lots || []).length; i++) {
      l = st.lots[i];
      if (!l) continue;
      fQ = r2(l.fq); cQ = r2(l.cq);
      th = !!(thawed['L' + l.dbid] || thawKeys['M||' + [l.n, l.v, l.i, l.e].join('|')]);
      keepF = fQ > EPS || (showZero && fQ < -EPS);
      keepC = cQ > EPS || (showZero && cQ < -EPS);
      if (!keepF && !keepC) {
        /* 0 이하 — 재고 0 포함일 때만, 로트 하나에 한 줄(해동 이력이 있으면 냉장) */
        if (showZero && fQ > -EPS && cQ > -EPS) out.push(uniMeatStockRow(l, codes, th ? 'C' : 'F', th, 0));
        continue;
      }
      if (keepF) out.push(uniMeatStockRow(l, codes, 'F', false, fQ));
      if (keepC) out.push(uniMeatStockRow(l, codes, 'C', th, cQ));
    }
    list = fpStockList(st.fps || [], st.fpLots || []);
    for (i = 0; i < list.length; i++) {
      p = list[i];
      if (!p) continue;
      /* v43 — 미사용(active=false) 품목은 기본 재고조회에서 감춘다.
         되돌릴 길은 「재고 0 포함」 하나로 남긴다(따로 체크박스를 늘리지 않는다). */
      if (p.active === false && !showZero) continue;
      if (!(p.stock > 0.0004) && !showZero) continue;
      cat = uniFpCat(p, st.fpLogs);
      out.push({ kind: 'fp', g: uniGroupOf(cat), cat: cat, sub: p.cat || '-', code: p.code, n: p.n,
        spec: p.spec || '-', unit: p.unit || '개',
        ob: cat === '완제품' ? (uniFpFlag(p, st.fpLogs) === '자체' ? '자사' : (p.sup || '-')) : (p.sup || '-'),
        flag: cat === '완제품' ? uniFpFlag(p, st.fpLogs) : '',
        org: '', brnd: p.sup || '', mfg: uniMfgOfMemo(p.memo) || (p.inD || ''),
        lot: p.lot || (p.lotId ? uniLotNo(p.inD, p.lotId) : '-'),
        wh: uniWhOfMemo(p.memo), thaw: false, inD: p.inD || '', e: p.e || '', qty: r3(p.stock), price: r2(p.inp),
        amt: Math.round(p.stock * p.inp), lotId: p.lotId, code: p.code, sup: p.sup || '', memo: p.memo || '',
        active: p.active !== false, _lot: p._lot !== false });
    }
    return out;
  }
  /* 창고 이름 — 원료육은 냉동고 · 냉장고(해동으로 옮긴 로트는 냉장(해동)), 나머지는 냉동 · 냉장 · 실온 */
  function uniWhText(r) {
    if (!r) return '-';
    if (r.kind === 'meat') {
      if (r.wh === 'C') return r.thaw ? '냉장(해동)' : '냉장고';
      return '냉동고';
    }
    return UNI_WH_NAME[r.wh] || '-';
  }
  function uniCell(r, k) {
    if (!r) return '';
    if (k === 'cat') return r.cat;
    if (k === 'sub') return uniSubText(r);
    if (k === 'code') return r.code;
    if (k === 'n') return r.n;
    if (k === 'spec') return uniSpecText(r.spec, r.unit);
    if (k === 'ob') return r.ob;
    if (k === 'org') return r.org || '';
    if (k === 'brnd') return r.brnd || '';
    if (k === 'mfg') return r.mfg || '';
    if (k === 'lot') return r.lot;
    if (k === 'vendor') return r.vendor || r.sup || '';
    if (k === 'wh') return uniWhText(r);
    if (k === 'inD') return r.inD || '';
    if (k === 'e') return r.e || '';
    if (k === 'qty') return r.qty;
    if (k === 'price') return r.price > 0 ? r.price : '';
    if (k === 'amt') return r.price > 0 ? r.amt : '';
    return '';
  }
  function uniGroupHit(g, sel) {
    if (!sel || sel === 'all') return true;
    if (sel === 'fgself' || sel === 'fgbuy') return g === 'fg';   /* v16 칩 이름 호환 */
    /* v25 — 부재료(전체 재고) = 소스 + 향신료 + 야채를 함께 */
    if (sel === 'mat') return g === 'sauce' || g === 'spice' || g === 'veg';
    return g === sel;
  }
  function uniSortStock(list, key, dir) {
    var d = dir === -1 ? -1 : 1;
    list.sort(function (a, b) {
      if (key) {
        var av = uniCell(a, key), bv = uniCell(b, key);
        var an = Number(av), bn = Number(bv);
        var num = (av !== '' && bv !== '' && isFinite(an) && isFinite(bn) && typeof av === 'number');
        var sa = av === '' ? '\uffff' : String(av), sbv = bv === '' ? '\uffff' : String(bv);
        var c = num ? (an - bn) : sa.localeCompare(sbv, 'ko');
        if (c !== 0) return c * d;
      }
      var ae = a.e || '9999-99-99', be = b.e || '9999-99-99';
      if (ae !== be) return ae < be ? -1 : 1;
      if (a.n !== b.n) return String(a.n).localeCompare(String(b.n), 'ko');
      return String(a.lot).localeCompare(String(b.lot));
    });
    return list;
  }
  function uniFilterStock(rows, o) {
    o = o || {};
    var out = [], i, r, cols = o.cols || {}, k, skip, seen = {};
    for (i = 0; i < (rows || []).length; i++) {
      r = rows[i];
      if (!uniGroupHit(r.g, o.g)) continue;
      /* 해동 칩 = 해동해 냉장으로 옮긴 원료육 로트만 */
      if (o.wh === 'T') {
        if (!(r.kind === 'meat' && r.wh === 'C' && r.thaw)) continue;
      } else if (o.wh && o.wh !== 'all' && r.wh !== o.wh) continue;
      if (o.flag && o.flag !== 'all' && r.flag !== o.flag) continue;
      if (o.q && !textHit([r.n, r.code, r.lot, r.sub, r.ob, r.org, r.brnd, r.cat, r.spec, r.unit, r.vendor].join(' '), o.q)) continue;
      skip = false;
      for (k in cols) {
        if (!Object.prototype.hasOwnProperty.call(cols, k)) continue;
        if (cols[k] && cols[k].length && cols[k].indexOf(String(uniCell(r, k))) < 0) { skip = true; break; }
      }
      if (skip) continue;
      out.push(r);
    }
    return uniSortStock(out, o.sortKey, o.sortDir);
  }
  function uniStockTotals(rows) {
    var amt = 0, items = {}, lots = 0, i, r, k, n = 0;
    for (i = 0; i < (rows || []).length; i++) {
      r = rows[i];
      amt += Number(r.amt) || 0;
      lots++;
      k = r.kind + '|' + r.code + '|' + r.n;
      if (!items[k]) { items[k] = 1; n++; }
    }
    return { rows: lots, items: n, amount: Math.round(amt) };
  }
  /* v28 — 대표 품목(품명 묶음).
     같은 구분 · 같은 품명끼리 한 묶음으로 모으고 로트 수 · 총 재고 · 총 재고금액을 낸다.
     묶음 순서는 품명 ㄱㄷ 순(품명 머리글을 다시 누르면 거꾸로)이고, 세부분류·로트 수·
     총 재고·총 재고금액 머리글도 그 값으로 정렬한다. 묶음 속 로트는
     평평한 표와 같은 정렬(기본 소비기한 → 입고일 → 로트번호)을 그대로 따른다. */
  function uniGroupRows(rows, o) {
    o = o || {};
    var byKey = {}, order = [], out = [], i, r, k, g;
    var key = o.sortKey || '', d = o.sortDir === -1 ? -1 : 1;
    /* 묶음 대표 값을 정렬할 때는 속 로트까지 흔들지 않는다(로트는 늘 소비기한 순) */
    var lotKey = (key === 'cat' || key === 'sub' || key === 'lots' || key === 'qty' || key === 'amt') ? 'e' : (key || 'e');
    for (i = 0; i < (rows || []).length; i++) {
      r = rows[i];
      if (!r) continue;
      k = s(r.cat) + '\u0001' + s(r.n);
      if (!byKey[k]) {
        byKey[k] = { n: r.n || '', cat: r.cat || '', sub: uniSubText(r) || '-',
          spec: uniSpecText(r.spec, r.unit) || '-', unit: r.unit || '', flag: r.flag || '',
          active: true, rows: [], lots: 0, qty: 0, amt: 0, price: 0 };
        order.push(k);
      }
      g = byKey[k];
      g.rows.push(r);
      g.qty += Number(r.qty) || 0;
      g.amt += Number(r.amt) || 0;
    }
    for (i = 0; i < order.length; i++) {
      g = byKey[order[i]];
      g.lots = g.rows.length;
      /* v43 — 미사용 품목 표시(띠 줄 꼬리표 · 자동완성 제외의 기준) */
      g.active = !(g.rows.length && g.rows[0].active === false);
      /* 묶음 속 줄 — 평평한 표와 같은 정렬(기본은 소비기한 → 입고일 → 로트번호) */
      uniSortStock(g.rows, lotKey, o.sortDir);
      g.qty = r2(g.qty);
      g.amt = r0(g.amt);
      g.price = g.qty > EPS ? Math.round(g.amt / g.qty) : 0;   /* 평균 단가(참고용) */
      /* v38 — 띠 줄만으로 정렬할 수 있는 대표값(원산지 · 업체명 · 브랜드 · 입고일 · 소비기한) */
      g.org = uniCell(g.rows[0], 'org');
      g.vendor = uniCell(g.rows[0], 'vendor');
      g.brnd = uniCell(g.rows[0], 'brnd');
      g.inD = uniCell(g.rows[0], 'inD');
      g.e = uniCell(g.rows[0], 'e');
      out.push(g);
    }
    out.sort(function (a, b) {
      var c = 0;
      if (key === 'qty' || key === 'amt' || key === 'lots') c = (Number(a[key]) || 0) - (Number(b[key]) || 0);
      else if (key === 'cat') c = String(a.cat).localeCompare(String(b.cat), 'ko');
      else if (key === 'sub') c = String(a.sub).localeCompare(String(b.sub), 'ko');
      else if (key === 'n') c = String(a.n).localeCompare(String(b.n), 'ko');
      else if (key === 'org' || key === 'vendor' || key === 'brnd' || key === 'inD' || key === 'e') {
        var as = a[key] === '' || a[key] === undefined ? '\uffff' : String(a[key]);
        var bs = b[key] === '' || b[key] === undefined ? '\uffff' : String(b[key]);
        c = as.localeCompare(bs, 'ko');
      }
      if (c !== 0) return c * d;
      c = String(a.n).localeCompare(String(b.n), 'ko');
      if (c !== 0) return c;
      return String(a.cat).localeCompare(String(b.cat), 'ko');
    });
    return out;
  }
  /* v36 — 품목 띠 줄의 접힘 여부를 기억하는 열쇠(화면 + 구분 + 품명).
     기본은 「펼침」이고, 사용자가 띠를 눌러 접은 묶음만 map 에 1 로 남는다. */
  function uniGroupKey(view, g) {
    if (!g) return '';
    return s(view) + '|' + s(g.cat) + '|' + s(g.n);
  }
  function uniGroupClosed(map, view, g) {
    var k = uniGroupKey(view, g);
    return !!(k && map && map[k]);
  }
  /* 칩에 붙는 품목 수 — 재고 줄 전체 기준(필터와 무관) */
  function uniCatCounts(rows) {
    var out = { all: 0, meat: 0, fg: 0, sauce: 0, spice: 0, veg: 0, sub: 0, etc: 0 }, seen = {}, i, r, k;
    for (i = 0; i < (rows || []).length; i++) {
      r = rows[i];
      k = r.kind + '|' + r.code;
      if (seen[k]) continue;
      seen[k] = 1;
      out.all++;
      out[r.g] = (out[r.g] || 0) + 1;
    }
    return out;
  }

  /* v25 — 왼쪽 네 품목 카드의 배지 숫자. 화면과 같은 조건으로 센다(품목 단위).
     원료육 전체/냉동고/냉장고 · 완제품 전체/자체/매입 · 부재료 전체/소스/향신료/야채 · 부자재 */
  function uniNavCounts(rows) {
    var out = { meatAll: 0, meatF: 0, meatC: 0, fgAll: 0, fgSelf: 0, fgBuy: 0,
      matAll: 0, sauce: 0, spice: 0, veg: 0, sub: 0 };
    var seen = {}, i, r, item, k;
    function bump(key, itemKey) {
      var s = key + '|' + itemKey;
      if (seen[s]) return;
      seen[s] = 1; out[key]++;
    }
    for (i = 0; i < (rows || []).length; i++) {
      r = rows[i];
      item = r.kind + '|' + r.code;
      if (r.g === 'meat') {
        bump('meatAll', item);
        if (r.wh === 'F') bump('meatF', item);
        else if (r.wh === 'C') bump('meatC', item);
      } else if (r.g === 'fg') {
        bump('fgAll', item);
        if (r.flag === '자체') bump('fgSelf', item);
        else if (r.flag === '매입') bump('fgBuy', item);
      } else if (r.g === 'sauce' || r.g === 'spice' || r.g === 'veg') {
        bump('matAll', item);
        bump(r.g, item);
      } else if (r.g === 'sub') {
        bump('sub', item);
      }
    }
    return out;
  }

  /* ---------- 통합 입출고 줄 ---------- */
  function uniPartnerText(e) {
    if (!e) return '';
    if (e.t === 'in') return s(e.v) || s(e.p) || '';
    if (e.t === 'thaw') return '냉동고 → 냉장고';
    if (e.t === 're') return '냉장고 → 냉동고';
    var d = destKey(e.dt), base = s(e.p), note = s(e.note), parts = [];
    if (d === 'site') {
      if (base) parts.push('현장 · ' + base); else parts.push('현장');
    } else if (base) parts.push(base);
    if (note) parts.push(note);
    return parts.join(' · ');
  }
  /* fp_lots.memo 찾기 — 이력의 lot_id 로 그 로트의 보관 위치 꼬리표를 읽는다 */
  function fpLotMemoOf(st, code, lotId) {
    var i, L, list = (st && st.fpLots) || [];
    if (lotId !== null && lotId !== undefined && lotId !== '') {
      for (i = 0; i < list.length; i++) {
        L = list[i];
        if (L && Number(L.id) === Number(lotId)) return s(L.memo);
      }
    }
    for (i = 0; i < list.length; i++) {
      L = list[i];
      if (L && code && L.code === code) return s(L.memo);
    }
    return '';
  }
  function uniFpCatForLog(g, fps) {
    var p = null, i;
    for (i = 0; i < (fps || []).length; i++) if (fps[i].code === g.code) { p = fps[i]; break; }
    if (!p) p = { code: g.code, cat: g.cat, sup: '' };
    return uniGroupName(uniCatGroupOfName(p.cat || g.cat));
  }
  function uniTxRows(st) {
    st = st || {};
    var out = [], codes = uniMeatCodes(st.lots), i, e, g, cat, asc, run = {}, k;
    for (i = 0; i < (st.logs || []).length; i++) {
      e = st.logs[i];
      if (!e) continue;
      var isIn = !(e.t === 'out' || e.t === 'thaw' || e.t === 're');
      var adjM = adjOf(e.note);
      out.push({
        kind: 'meat', id: e.dbid, d: e.d || '', seq: Number(e.dbid) || 0, t: e.t,
        tk: adjM ? '재고조정' : (e.t === 'base' ? '입고' : kindName(e)), gc: '원료육', g: 'meat', cat: '원료육', flag: '',
        code: uniMeatCodeOf(codes, e), n: e.n, spec: 'kg', unit: 'kg',
        lot: e.lid ? uniLotNo(e.i, Number(e.lid)) : '-',
        p: adjM ? adjP(adjM) : uniPartnerText(e), adj: adjM,
        inQ: isIn ? r2(e.k) : 0, outQ: e.t === 'out' ? r2(e.k) : 0,
        /* v40 — 해동·재냉동은 입고·출고가 아니라 창고 이동이라 두 칸이 모두 비었다. 옮긴 수량을 따로 들고 다닌다 */
        mv: (e.t === 'thaw' || e.t === 're') ? r2(e.k) : 0,
        bal: 0, price: r2(e.price), amt: r2(e.amt), worker: e.worker || '', email: e.email || '',
        note: e.note || '', act: e.act === true, wh: e.w || 'F',
        lotKey: e.lid ? ('M|L' + e.lid) : ('M||' + [e.n, e.v, e.i, e.e].join('|'))
      });
    }
    for (i = 0; i < (st.fpLogs || []).length; i++) {
      g = st.fpLogs[i];
      if (!g || g.undone) continue;
      cat = uniFpCatForLog(g, st.fps);
      var adjF = adjOf(g.note);
      out.push({
        kind: 'fp', id: g.id, d: g.d || '', seq: 1000000 + (Number(g.id) || 0), t: g.t,
        tk: adjF ? '재고조정' : (g.t === 'IN' ? '입고' : (isFpSiteUse(g) ? '현장' : '출고')),
        gc: cat, g: uniGroupOf(cat), cat: cat, code: g.code, n: g.n,
        flag: cat === '완제품' ? (selfMadeLog(g) ? '자체' : '매입') : '',
        spec: g.spec || '-', unit: g.unit || '개', lot: g.lot || (g.lotId ? uniLotNo(g.inD, g.lotId) : '-'),
        p: adjF ? adjP(adjF) : (g.t === 'IN' ? (selfMadeLog(g) ? '자체생산' : (g.p || ''))
          : (isFpSiteUse(g) ? ('현장' + (s(g.p) ? ' · ' + s(g.p) : '')) : (g.p || ''))), adj: adjF,
        inQ: g.t === 'IN' ? r3(g.q) : 0, outQ: g.t === 'OUT' ? r3(g.q) : 0, bal: 0,
        price: g.t === 'IN' ? r2(g.inp) : r2(g.outp), amt: r2(g.amt),
        worker: g.worker || '', email: g.email || '', note: g.note || '', act: true,
        wh: uniWhOfMemo(fpLotMemoOf(st, g.code, g.lotId)),
        lotKey: 'F|' + g.code + '|' + (g.lotId || g.lot || '')
      });
    }
    /* 로트별 지금고 — 잔여재고의 기준점(lots · fp_lots 의 지금 수량) */
    var qtyOf = {}, move = {};
    for (i = 0; i < (st.lots || []).length; i++) {
      if (!st.lots[i]) continue;
      var lq = r2((st.lots[i].fq || 0) + (st.lots[i].cq || 0));
      qtyOf['M|L' + st.lots[i].dbid] = lq;
      /* 로트 id 가 없는 예전 이력은 이름·업체·입고일·소비기한으로 묶인다 — 같은 열쇠의 재고를 합쳐 둔다 */
      var fk = 'M||' + [st.lots[i].n, st.lots[i].v, st.lots[i].i || '', st.lots[i].e || ''].join('|');
      qtyOf[fk] = r2((qtyOf[fk] || 0) + lq);
    }
    for (i = 0; i < (st.fpLots || []).length; i++) {
      g = st.fpLots[i];
      if (!g) continue;
      qtyOf['F|' + g.code + '|' + g.id] = r3(g.qty);
    }
    /* 잔여재고 — 로트마다 날짜·입력 순서대로 입고는 더하고 출고는 뺐다(해동·재냉동은 그대로).
       기록이 일부만 남은 로트도 마지막 줄 = 지금 재고가 되게 기초 수량을 앞에 둔다. */
    asc = out.slice().sort(function (a, b) {
      if (a.d !== b.d) return a.d < b.d ? -1 : 1;
      return a.seq - b.seq;
    });
    for (i = 0; i < asc.length; i++) {
      k = asc[i].lotKey;
      move[k] = r3((move[k] || 0) + asc[i].inQ - asc[i].outQ);
    }
    for (k in move) {
      if (!Object.prototype.hasOwnProperty.call(move, k)) continue;
      run[k] = Object.prototype.hasOwnProperty.call(qtyOf, k) ? r3(qtyOf[k] - move[k]) : 0;
    }
    for (i = 0; i < asc.length; i++) {
      k = asc[i].lotKey;
      run[k] = r3((run[k] || 0) + asc[i].inQ - asc[i].outQ);
      asc[i].bal = run[k];
    }
    return out;
  }
  function uniTxCell(e, k) {
    if (!e) return '';
    if (k === 'd') return e.d;
    if (k === 'gc') return e.gc;
    if (k === 'tk') return e.tk;
    if (k === 'code') return e.code;
    if (k === 'n') return e.n;
    if (k === 'spec') return uniSpecText(e.spec, e.unit);
    if (k === 'lot') return e.lot;
    if (k === 'p') return e.p;
    if (k === 'inQ') return e.inQ;
    if (k === 'outQ') return e.outQ;
    if (k === 'bal') return e.bal;
    if (k === 'price') return e.price > 0 ? e.price : '';
    if (k === 'amt') return e.amt > 0 ? e.amt : '';
    if (k === 'worker') return e.worker;
    return '';
  }
  function uniFilterTx(rows, o) {
    o = o || {};
    var out = [], i, r, cols = o.cols || {}, k, skip;
    for (i = 0; i < (rows || []).length; i++) {
      r = rows[i];
      if (o.from && r.d < o.from) continue;
      if (o.to && r.d > o.to) continue;
      if (!uniGroupHit(r.g, o.g)) continue;
      if (o.flag && o.flag !== 'all' && r.flag !== o.flag) continue;
      if (o.tk && o.tk !== 'all' && r.tk !== o.tk) continue;
      if (o.q && !textHit([r.d, r.gc, r.tk, r.code, r.n, r.spec, r.lot, r.p, r.note, r.worker].join(' '), o.q)) continue;
      skip = false;
      for (k in cols) {
        if (!Object.prototype.hasOwnProperty.call(cols, k)) continue;
        if (cols[k] && cols[k].length && cols[k].indexOf(String(uniTxCell(r, k))) < 0) { skip = true; break; }
      }
      if (skip) continue;
      out.push(r);
    }
    var key = o.sortKey || 'd', dir = o.sortDir === 1 ? 1 : -1;
    out.sort(function (a, b) {
      var av = uniTxCell(a, key), bv = uniTxCell(b, key);
      var an = Number(av), bn = Number(bv);
      var num = (av !== '' && bv !== '' && isFinite(an) && isFinite(bn) && typeof av === 'number');
      var c = num ? (an - bn) : String(av).localeCompare(String(bv), 'ko');
      if (c !== 0) return c * dir;
      return (a.seq - b.seq) * dir;
    });
    return out;
  }
  function uniTxCounts(rows) {
    var out = { all: 0, meat: 0, fg: 0, sauce: 0, spice: 0, veg: 0, sub: 0, etc: 0, tk: {} }, i, r;
    for (i = 0; i < (rows || []).length; i++) {
      r = rows[i];
      out.all++;
      out[r.g] = (out[r.g] || 0) + 1;
      out.tk[r.tk] = (out.tk[r.tk] || 0) + 1;
    }
    return out;
  }
  /* ---------- v52 재고 직접 수정(재고조정) 기록 ----------
     DB 를 새로 만들지 않고 기록한다. tx_logs · fp_logs 의 note 열 맨 앞에
     「[재고조정]」 꼬리표를 붙여 한 줄을 남기고, 입출고 내역에서는 그 꼬리표를
     읽어 「재고조정」 배지 · 변경 전→후 · 수정자 · 사유로 보여 준다.
     형식: [재고조정] 냉동고 699.84 → 726.84 kg (+27.00) | 사유: 실사 조정 | 수정자: 박한솔 (perreo@nate.com) | 변경: 단가 0 → 12,000 */
  var ADJ_TAG = '[재고조정]';
  function adjNum(x) {
    var v = Math.round((Number(x) || 0) * 100) / 100;
    return String(v);
  }
  function adjSigned(x) {
    var v = Math.round((Number(x) || 0) * 100) / 100;
    return (v > 0 ? '+' : '') + v.toFixed(2);
  }
  function adjNote(p) {
    p = p || {};
    var parts = [ADJ_TAG + ' ' + s(p.wh) + ' ' + adjNum(p.before) + ' → ' + adjNum(p.after) +
      (s(p.unit) ? ' ' + s(p.unit) : '') + ' (' + adjSigned(p.delta) + ')'];
    parts.push('사유: ' + (s(p.why) || '직접 수정'));
    parts.push('수정자: ' + (s(p.by) || '-') + (s(p.email) ? ' (' + s(p.email) + ')' : ''));
    if (p.changes && p.changes.length) parts.push('변경: ' + p.changes.join(', '));
    return parts.join(' | ');
  }
  function adjOf(note) {
    var t = s(note);
    if (t.indexOf(ADJ_TAG) !== 0) return null;
    var o = { raw: t, wh: '', unit: '', before: 0, after: 0, delta: 0, why: '', by: '', email: '', changes: '', ok: false };
    var seg = t.split('|'), i, k, v;
    var m = /^\[재고조정\]\s*(.+?)\s+([0-9][0-9,]*(?:\.[0-9]+)?)\s*→\s*([0-9][0-9,]*(?:\.[0-9]+)?)\s*([^\s(]*)\s*\(\s*([+-]?[0-9][0-9,]*(?:\.[0-9]+)?)\s*\)\s*$/.exec(s(seg[0]));
    if (m) {
      o.ok = true;
      o.wh = m[1]; o.unit = m[4] || '';
      o.before = Number(String(m[2]).replace(/,/g, ''));
      o.after = Number(String(m[3]).replace(/,/g, ''));
      o.delta = Number(String(m[5]).replace(/,/g, ''));
    }
    for (i = 1; i < seg.length; i++) {
      k = s(seg[i]);
      if (k.indexOf('사유:') === 0) o.why = s(k.slice(3));
      else if (k.indexOf('수정자:') === 0) {
        v = s(k.slice(4));
        var mm = /^(.*?)\s*\(([^)]*)\)\s*$/.exec(v);
        if (mm) { o.by = s(mm[1]); o.email = s(mm[2]); } else o.by = v;
      } else if (k.indexOf('변경:') === 0) o.changes = s(k.slice(3));
    }
    return o;
  }
  /* 조정 줄의 「거래처·생산품목」 자리 — 사유 · 수정자 */
  function adjP(a) {
    if (!a) return '';
    return (s(a.why) || '직접 수정') + (s(a.by) ? ' · ' + s(a.by) : '');
  }
  var UNI_TX_KINDS = ['전체', '입고', '출고', '해동', '현장', '재고조정', '기타'];

  return {
    UNI_CATS: UNI_CATS, UNI_WH_NAME: UNI_WH_NAME, UNI_WH_MEAT: UNI_WH_MEAT, UNI_GROUPS: UNI_GROUPS,
    UNI_COLS: UNI_COLS, UNI_VIEW_COLS: UNI_VIEW_COLS, UNI_FP_COLS: UNI_FP_COLS, UNI_CSV_COLS: UNI_CSV_COLS,
    uniViewCols: uniViewCols, uniSubText: uniSubText,
    uniMfgOfMemo: uniMfgOfMemo, uniMemoMfg: uniMemoMfg, UNI_MFG_TAG: UNI_MFG_TAG,
    UNI_GROUP_KEYS: UNI_GROUP_KEYS, UNI_WH_KEYS: UNI_WH_KEYS, UNI_WH_TAG: UNI_WH_TAG,
    uniCatGroupOfName: uniCatGroupOfName, uniGroupName: uniGroupName, uniGroupOrder: uniGroupOrder,
    uniWhOfMemo: uniWhOfMemo, uniMemoWh: uniMemoWh, uniFpFlag: uniFpFlag, uniWhText: uniWhText,
    fpLotMemoOf: fpLotMemoOf,
    UNI_TX_COLS: UNI_TX_COLS, UNI_TX_KINDS: UNI_TX_KINDS,
    ADJ_TAG: ADJ_TAG, adjNote: adjNote, adjOf: adjOf, adjSigned: adjSigned, adjNum: adjNum, adjP: adjP,
    uniLotNo: uniLotNo, uniMeatCodes: uniMeatCodes, uniMeatCodeOf: uniMeatCodeOf,
    uniFpCat: uniFpCat, uniFpCatForLog: uniFpCatForLog, uniGroupOf: uniGroupOf,
    uniStockRows: uniStockRows, uniCell: uniCell, uniFilterStock: uniFilterStock,
    uniStockTotals: uniStockTotals, uniCatCounts: uniCatCounts, uniGroupHit: uniGroupHit,
    uniGroupRows: uniGroupRows, uniNavCounts: uniNavCounts,
    uniGroupKey: uniGroupKey, uniGroupClosed: uniGroupClosed,
    uniTxRows: uniTxRows, uniTxCell: uniTxCell, uniFilterTx: uniFilterTx, uniTxCounts: uniTxCounts,
    uniPartnerText: uniPartnerText, uniSpecText: uniSpecText,
    EPS: EPS, r2: r2, r0: r0, r3: r3, MAJORS: MAJORS, MAJOR_DEFAULT: MAJOR_DEFAULT, majorName: majorName,
    MEATS: MEATS, meatName: meatName,
    DESTS: DEST_KEYS, DEST_NAME: DEST_NAME, DEST_LABEL: DEST_LABEL, DEST_HINT: DEST_HINT,
    destKey: destKey, destName: destName, typeName: typeName, whName: whName, moveName: moveName,
    KIND_NAME: KIND_NAME, KIND_KEYS: KIND_KEYS, kindKey: kindKey, kindName: kindName,
    prodOf: prodOf, noteOf: noteOf,
    stateFrom: stateFrom, totals: totals, getLot: getLot, getLog: getLog, qtyOf: qtyOf, lotValue: lotValue,
    sortLots: sortLots, LOT_COLS: LOT_COLS, LOG_COLS: LOG_COLS, lotCols: lotCols,
    lotCell: lotCell, logCell: logCell, cellKey: cellKey, passCols: passCols, uniqValues: uniqValues,
    dateAdd: dateAdd, inRange: inRange, presetRange: presetRange, rangeOf: rangeOf, monthRange: monthRange,
    ymd: ymd, ymOf: ymOf, lastDay: lastDay, monthRangeOf: monthRangeOf, fmtKorDate: fmtKorDate,
    fmtKorMonth: fmtKorMonth, WEEK_NAMES: WEEK_NAMES, monthMatrix: monthMatrix,
    PERIOD_QUICK: PERIOD_QUICK, periodRange: periodRange, periodKeyOf: periodKeyOf,
    grouped: grouped, filterLots: filterLots, countLive: countLive,
    /* v7 브랜드 한↔영 · 거래명세표 */
    BRANDS: BRANDS, brandNorm: brandNorm, brandTerms: brandTerms, brandStandard: brandStandard,
    brandKoOf: brandKoOf, brandList: brandList, chosung: chosung, romanizeKo: romanizeKo,
    textHit: textHit, stmtLine: stmtLine, stmtSum: stmtSum, stmtMerge: stmtMerge, stmtData: stmtData,
    stmtGroupData: stmtGroupData,
    sortLogsDesc: sortLogsDesc, sortLogsAsc: sortLogsAsc, filterLogs: filterLogs,
    priceStats: priceStats, priceCompare: priceCompare,
    CHG_COLS: CHG_COLS, chgRows: chgRows, chgCell: chgCell, filterChg: filterChg, siteInput: siteInput,
    csv: csv, stockCsv: stockCsv, csvQuote: csvQuote, dict: dict, destHistory: destHistory,
    precheck: precheck, precheckUpdate: precheckUpdate,
    SABANG_HEAD: SABANG_HEAD, SALES_HEAD: SALES_HEAD, sabangnetRows: sabangnetRows, salesRows: salesRows,
    lotOf: lotOf, ymd8: ymd8, mmdd: mmdd, inDateRange: inDateRange,
    xlsxBytes: xlsxBytes, zipStore: zipStore, crc32: crc32, colName: colName,
    /* v4 완제품 */
    FP_CATS: FP_CATS, FP_UNITS: FP_UNITS, fpTypeKey: fpTypeKey, fpTypeName: fpTypeName,
    fpStateFrom: fpStateFrom, fpTotals: fpTotals, fpToday: fpToday,
    fpLotFrom: fpLotFrom, fpLotsOf: fpLotsOf, fpStockList: fpStockList,
    FP_COLS: FP_COLS, fpCols: fpCols, fpCell: fpCell, fpLogCell: fpLogCell,
    fpFilteredProducts: fpFilteredProducts, fpFilteredLogs: fpFilteredLogs,
    fpProductOf: fpProductOf, fpFind: fpFind, fpNextCode: fpNextCode,
    FP_TX_HEAD: FP_TX_HEAD, FP_PRICE_HEAD: FP_PRICE_HEAD,
    fpTxRows: fpTxRows, fpPriceRows: fpPriceRows, fpStockRows: fpStockRows, fpLogRows: fpLogRows,
    /* v4 회계 */
    VAT_RATE: VAT_RATE, ACC_TYPE: ACC_TYPE, ACC_TAX: ACC_TAX, ACC_DOC: ACC_DOC,
    ACC_PAY: ACC_PAY, ACC_METHODS: ACC_METHODS, ACC_EXPENSE_CATS: ACC_EXPENSE_CATS,
    ACC_INCOME_CATS: ACC_INCOME_CATS, ACC_COLS: ACC_COLS, accCols: accCols,
    accTypeName: accTypeName, accDocName: accDocName, accVat: accVat,
    accStateFrom: accStateFrom, accLedger: accLedger, accBalance: accBalance,
    accTaxPending: accTaxPending, accMonthly: accMonthly, accTotals: accTotals, accSum: accSum,
    accCell: accCell, accFilterVouchers: accFilterVouchers, accFilterExpenses: accFilterExpenses,
    accVoucherRows: accVoucherRows, accLedgerRows: accLedgerRows,
    accExpenseRows: accExpenseRows, accMonthRows: accMonthRows, ymKey: ymKey, inPeriod: inPeriod,
    /* v8 생산·원가 · 자동 연동 */
    FP_CAT_GROUPS: FP_CAT_GROUPS, fpCatGroup: fpCatGroup, fpCatMatch: fpCatMatch,
    selfMadeLog: selfMadeLog, isFpSiteUse: isFpSiteUse, siteCostRows: siteCostRows,
    prodRows: prodRows, prodSummary: prodSummary, prodByPeriod: prodByPeriod,
    prodCostItems: prodCostItems, nameMatch: nameMatch,
    /* v8.1 거래처 DB · 스마트 부분검색 */
    partnerLoad: partnerLoad, partnerList: partnerList, partnerCount: partnerCount, partnerByName: partnerByName,
    partnerOf: partnerOf, partnerSuggest: partnerSuggest, partnerBuyer: partnerBuyer, partnerItems: partnerItems,
    bizFmt: bizFmt, bizDigits: bizDigits,
    smartTokens: smartTokens, smartHit: smartHit, smartScore: smartScore, smartPick: smartPick,
    linkItemOf: linkItemOf, linkOfMeat: linkOfMeat, linkOfFp: linkOfFp,
    PROD_COLS: PROD_COLS, prodCell: prodCell, voucherCols: voucherCols,
    /* 엑셀 읽기 */
    inflateRaw: inflateRaw, unzip: unzip, xlsxRows: xlsxRows, csvRows: csvRows,
    parseSheet: parseSheet, toDateStr: toDateStr, toNum: toNum, mapHeader: mapHeader
  };
})();
/* ============================== CORE:END ============================== */

/* ============================== API:START ============================== */
var SB = (function () {
  'use strict';
  var URL_ = String(CONFIG.SUPABASE_URL).replace(/\/+$/, '');
  var KEY = CONFIG.SUPABASE_ANON_KEY;
  var SESKEY = 'meatERP.session.v1';
  var ses = null;

  /* ---------- 도우미 ---------- */
  function errOf(msg, kind, status) {
    var e = new Error(msg);
    e.kind = kind || 'app';
    e.status = status || 0;
    return e;
  }
  function readBody(res) {
    var ct = res.headers && res.headers.get('content-type') || '';
    if (ct.indexOf('json') >= 0) return res.json().catch(function () { return null; });
    return res.text().then(function (t) { return t; });
  }
  function errMessage(body, status) {
    var m = body && (body.msg || body.message || body.error_description || body.error);
    if (typeof m !== 'string') m = '';
    if (/Invalid login credentials/i.test(m)) return '이메일 또는 비밀번호가 맞지 않습니다.';
    if (/Email not confirmed/i.test(m)) return '이메일 확인이 아직 안 됐습니다. 받은 메일의 확인 링크를 누르거나, 관리자에게 계정 확인을 요청하세요.';
    if (/User already registered|already been registered/i.test(m)) return '이미 가입된 이메일입니다. 위의 로그인 탭에서 로그인해 주세요.';
    if (/Password should be at least|password.*too short/i.test(m)) return '비밀번호가 너무 짧습니다. 6자 이상으로 만들어 주세요.';
    if (/Unable to validate email|invalid.*email/i.test(m)) return '이메일 형식이 올바르지 않습니다.';
    if (/For security purposes|only request this after/i.test(m)) return '잠시 뒤 다시 시도해 주세요. (연속 요청 제한)';
    if (status === 429) return '시도가 너무 잦습니다. 1분 뒤 다시 시도해 주세요.';
    if (status === 401) return '로그인이 만료되었습니다. 다시 로그인해 주세요.';
    if (/Could not find the table|relation .* does not exist|PGRST205|schema cache/i.test(m)) {
      return 'DB 표를 찾을 수 없습니다. supabase_setup.sql을 먼저 실행해 주세요.';
    }
    if (/Could not find the function|PGRST202/i.test(m)) {
      return 'DB 함수를 찾을 수 없습니다. Supabase SQL Editor에서 supabase_migrate_v4.sql을 실행해 주세요.';
    }
    if (/column .* does not exist|PGRST204/i.test(m)) {
      return 'DB에 새 열이 없습니다. supabase_migrate_v4.sql을 실행해 주세요.';
    }
    if (/permission denied/i.test(m)) return '이 작업을 할 권한이 없습니다. 로그인 상태를 확인해 주세요.';
    if (/JWT expired|invalid JWT|token is expired/i.test(m)) return '로그인이 만료되었습니다. 다시 로그인해 주세요.';
    if (/duplicate key value/i.test(m)) return '같은 내용이 이미 있습니다. 새로고침 후 다시 시도해 주세요.';
    if (m) return m;
    return '요청을 처리하지 못했습니다. (' + status + ')';
  }
  function request(url, opts) {
    return fetch(url, opts).then(function (res) {
      return readBody(res).then(function (body) {
        if (res.ok) return body;
        throw errOf(errMessage(body, res.status), 'http', res.status);
      });
    }, function () {
      throw errOf('인터넷 연결을 확인해 주세요. (서버에 닿지 않습니다)', 'network', 0);
    });
  }
  function authUrl(path) { return URL_ + '/auth/v1/' + path; }
  function authReq(path, body, token) {
    var h = { apikey: KEY, 'Content-Type': 'application/json' };
    if (token) h.Authorization = 'Bearer ' + token;
    var opts = { method: body ? 'POST' : 'GET', headers: h };
    if (body) opts.body = JSON.stringify(body);
    return request(authUrl(path), opts);
  }

  /* ---------- 세션 ---------- */
  function sesFrom(tok) {
    var u = (tok && tok.user) || {};
    var meta = u.user_metadata || {};
    var email = u.email || '';
    return {
      access: tok.access_token, refresh: tok.refresh_token,
      exp: Date.now() + Number(tok.expires_in || 3600) * 1000,
      email: email, name: meta.name || meta.full_name || email.split('@')[0], uid: u.id || ''
    };
  }
  function persist() {
    try {
      if (ses) localStorage.setItem(SESKEY, JSON.stringify(ses));
      else localStorage.removeItem(SESKEY);
    } catch (e) { /* 저장 못 하는 환경 무시 */ }
  }
  function readStored() {
    try {
      var raw = localStorage.getItem(SESKEY);
      if (!raw) return null;
      var s = JSON.parse(raw);
      if (s && s.access && s.refresh) return s;
    } catch (e) { /* 무시 */ }
    return null;
  }
  function signIn(email, pw) {
    return authReq('token?grant_type=password', { email: email, password: pw }).then(function (r) {
      if (!r || !r.access_token) throw errOf('로그인하지 못했습니다. 계정 확인 상태를 확인해 주세요.', 'auth');
      ses = sesFrom(r); persist(); return ses;
    });
  }
  function signUp(email, pw, name) {
    return authReq('signup', { email: email, password: pw, data: { name: name || '' } }).then(function (r) {
      if (r && r.access_token) { ses = sesFrom(r); persist(); return { session: ses }; }
      return { confirm: true, email: (r && r.email) || email };
    });
  }
  function refresh() {
    if (!ses || !ses.refresh) return Promise.reject(errOf('다시 로그인해 주세요.', 'auth', 401));
    return authReq('token?grant_type=refresh_token', { refresh_token: ses.refresh }).then(function (r) {
      ses = sesFrom(r); persist(); return ses;
    }, function (e) {
      ses = null; persist();
      throw errOf('로그인이 만료되었습니다. 다시 로그인해 주세요.', 'auth', 401);
    });
  }
  function signOut() {
    var t = ses && ses.access;
    ses = null; persist();
    if (!t) return Promise.resolve();
    return request(authUrl('logout'), { method: 'POST', headers: { apikey: KEY, Authorization: 'Bearer ' + t } })
      .catch(function () { /* 서버 로그아웃 실패해도 기기에서는 지운다 */ });
  }
  function ensure() {
    if (!ses) return Promise.reject(errOf('로그인이 필요합니다.', 'auth', 401));
    if (ses.exp - Date.now() > 60000) return Promise.resolve(ses);
    return refresh();
  }

  /* ---------- 데이터 ---------- */
  function rest(path, opts, retried) {
    opts = opts || {};
    return ensure().then(function (s) {
      var h = { apikey: KEY, Authorization: 'Bearer ' + s.access };
      if (opts.body) h['Content-Type'] = 'application/json';
      if (opts.headers) for (var k in opts.headers) if (opts.headers.hasOwnProperty(k)) h[k] = opts.headers[k];
      var o = { method: opts.method || 'GET', headers: h };
      if (opts.body) o.body = JSON.stringify(opts.body);
      return fetch(URL_ + '/rest/v1/' + path, o).then(function (res) {
        if (res.status === 401 && !retried) {
          return refresh().then(function () { return rest(path, opts, true); });
        }
        return readBody(res).then(function (body) {
          if (res.ok) return body;
          throw errOf(errMessage(body, res.status), 'http', res.status);
        });
      }, function () {
        throw errOf('인터넷 연결을 확인해 주세요.', 'network', 0);
      });
    });
  }
  var PAGE = 1000;
  function selectAll(table, order, keyCol) {
    var keyName = keyCol || 'id';
    var out = [];
    var seen = {};
    function step(from, pageNo) {
      if (pageNo > 40) return out;
      var headers = { Range: from + '-' + (from + PAGE - 1), 'Range-Unit': 'items' };
      return rest(table + '?select=*&order=' + order, { headers: headers }).then(function (rows) {
        rows = rows || [];
        for (var i = 0; i < rows.length; i++) {
          var key = String(rows[i][keyName]);
          if (seen[key]) continue;
          seen[key] = 1;
          out.push(rows[i]);
        }
        if (rows.length < PAGE) return out;
        return step(from + PAGE, pageNo + 1);
      });
    }
    return step(0, 0);
  }
  function loadAll() {
    return Promise.all([selectAll('lots', 'id.asc'), selectAll('tx_logs', 'id.asc')])
      .then(function (r) { return { lots: r[0] || [], logs: r[1] || [] }; });
  }
  /* v4: 완제품·회계 표는 아직 없는 DB(v3)일 수 있으므로 실패해도 앱이 멈추지 않게 따로 읽는다 */
  function loadAllV4() {
    var names = ['fp_products', 'fp_logs', 'fp_lots', 'acc_vouchers', 'acc_payments', 'acc_expenses'];
    return Promise.all(names.map(function (t) {
      return selectAll(t, t === 'fp_products' ? 'code.asc' : 'id.asc',
                       t === 'fp_products' ? 'code' : 'id').then(function (rows) {
        return { ok: true, rows: rows || [] };
      }, function () { return { ok: false, rows: [] }; });
    })).then(function (r) {
      return {
        fps: r[0].rows, fpLogs: r[1].rows, fpLots: r[2].rows, vouchers: r[3].rows,
        payments: r[4].rows, expenses: r[5].rows,
        /* fp_lots 는 v6 표라 아직 없는 DB(v5)도 있다 — 없어도 앱은 그대로 돈다 */
        v6: r[2].ok,
        v4: r[0].ok && r[1].ok && r[3].ok && r[4].ok && r[5].ok
      };
    });
  }
  /* 저장: 화면 파라미터 → DB 함수 파라미터 */
  function apply(p) {
    return rest('rpc/tx_apply', {
      method: 'POST', body: {
        p_date: p.date || null,
        p_type: p.type,
        p_wh: p.wh || null,
        p_lot_id: p.lot_id === null || p.lot_id === undefined || p.lot_id === '' ? null : Number(p.lot_id),
        p_kg: Number(p.kg || 0),
        p_dest_type: p.dest_type || '',
        p_dest: p.dest || '',
        p_note: p.note || '',
        p_name: p.name || '',
        p_vendor: p.vendor || '',
        p_in_date: p.in_date || null,
        p_exp_date: p.exp_date || null,
        p_meat: p.meat || '',
        p_origin: p.origin || '',
        p_brand: p.brand || '',
        p_major: p.major || '원료육',
        p_unit_price: Number(p.price || 0),
        p_amount: p.amount === undefined || p.amount === null || p.amount === '' ? null : Number(p.amount)
      }
    });
  }
  /* 입력한 이력 수정 (서버가 예전 영향을 되돌리고 새 값으로 다시 계산) */
  function update(p) {
    return rest('rpc/tx_update', {
      method: 'POST', body: {
        p_log_id: Number(p.logId),
        p_date: p.date || null,
        p_kg: Number(p.kg || 0),
        p_unit_price: Number(p.price || 0),
        p_amount: p.amount === undefined || p.amount === null || p.amount === '' ? null : Number(p.amount),
        p_dest_type: p.dest_type || '',
        p_dest: p.dest || '',
        p_note: p.note || '',
        p_wh: p.wh || null
      }
    });
  }
  /* 로트 정보(대분류·소분류·품목명·브랜드·원산지·업체·기준단가·날짜) 수정 */
  function lotUpdate(p) {
    return rest('rpc/lot_update', {
      method: 'POST', body: {
        p_lot_id: Number(p.lotId),
        p_major: p.major || null,
        p_meat: p.meat === undefined ? null : String(p.meat || ''),
        p_name: p.name || null,
        p_brand: p.brand === undefined ? null : String(p.brand || ''),
        p_origin: p.origin === undefined ? null : String(p.origin || ''),
        p_vendor: p.vendor === undefined ? null : String(p.vendor || ''),
        p_unit_price: p.price === undefined || p.price === null || p.price === '' ? null : Number(p.price),
        p_in_date: p.in_date || null,
        p_exp_date: p.exp_date || null
      }
    });
  }
  function undo(logId) { return rest('rpc/tx_undo', { method: 'POST', body: { p_log_id: Number(logId) } }); }

  /* ---------- v4 완제품 ---------- */
  function fpProductSave(p) {
    return rest('rpc/fp_product_save', { method: 'POST', body: {
      p_code: p.code || '', p_category: p.cat || '완제품', p_name: p.name || '',
      p_spec: p.spec || '', p_unit: p.unit || '개',
      p_in_price: Number(p.inp || 0), p_out_price: Number(p.outp || 0),
      p_expiry: p.expiry || null, p_supplier: p.sup || '', p_barcode: p.bc || '',
      p_active: p.active !== false
    } });
  }
  function fpApply(p) {
    return rest('rpc/fp_tx_apply', { method: 'POST', body: {
      p_code: p.code || '', p_type: p.type || 'IN', p_qty: Number(p.qty || 0),
      p_date: p.date || null,
      p_price: p.price === undefined || p.price === null || p.price === '' ? null : Number(p.price),
      p_expiry: p.expiry || null, p_partner: p.partner || '', p_note: p.note || '',
      p_allow_negative: !!p.allowNegative, p_source: p.source || 'manual',
      p_lot_no: p.lotNo || '',
      p_lot_id: p.lotId === null || p.lotId === undefined || p.lotId === '' ? null : Number(p.lotId),
      p_in_date: p.inDate || null
    } });
  }
  function fpUndo(id) { return rest('rpc/fp_tx_undo', { method: 'POST', body: { p_log_id: Number(id) } }); }
  /* v4.0.5 — 완제품·부재료·부자재 입출고 줄의 날짜·거래처·비고만 고친다.
     수량은 재고가 같이 움직여야 해서 여기서 다루지 않는다(지우고 다시 입력). */
  function fpLogUpdate(p) {
    var body = { partner: p.partner || '', note: p.note || '' };
    if (p.date) body.tx_date = p.date;
    return rest('fp_logs?id=eq.' + Number(p.id), { method: 'PATCH', body: body, headers: { Prefer: 'return=minimal' } });
  }
  /* v17 — 로트의 보관 위치(냉동/냉장/실온)를 fp_lots.memo 의 wh:F 꼬리표로 저장한다.
     fp_tx_apply 에는 창고 인자가 없어서(새 SQL 금지) 이미 있는 memo 열을 쓴다. */
  function fpLotMemo(lotId, memo) {
    return rest('fp_lots?id=eq.' + Number(lotId), {
      method: 'PATCH', body: { memo: memo || '' },
      headers: { Prefer: 'return=minimal' }
    });
  }
  function fpBatch(rows, allowNegative) {
    return rest('rpc/fp_batch', { method: 'POST', body: { p_rows: rows || [], p_allow_negative: !!allowNegative } });
  }
  function fpBatchPrice(rows) {
    return rest('rpc/fp_batch_price', { method: 'POST', body: { p_rows: rows || [] } });
  }

  /* ---------- v52 재고 직접 수정(재고조정) — 새 SQL 없이 기존 열만 쓴다 ----------
     · 재고는 lots · fp_lots 의 수량을 그대로 고친다(둘 다 authenticated 쓰기 권한이 있다).
     · 이력은 tx_logs · fp_logs 에 한 줄씩 넣고 note 맨 앞에 「[재고조정]」 꼬리표를 단다.
       두 표 모두 재고를 건드리는 트리거가 없어서(tx_apply 함수만 재고를 움직인다) 직접 넣어도
       이중 계산이 생기지 않는다. 단가는 0 으로 두어 매입·매출·전표 집계에 잡히지 않게 한다. */
  function lotSetQty(lotId, frozen, chilled) {
    var body = {};
    if (frozen !== null && frozen !== undefined) body.frozen_qty = Number(frozen);
    if (chilled !== null && chilled !== undefined) body.chilled_qty = Number(chilled);
    return rest('lots?id=eq.' + Number(lotId), {
      method: 'PATCH', body: body, headers: { Prefer: 'return=minimal' }
    });
  }
  function txLogAdd(row) {
    return rest('tx_logs', {
      method: 'POST', body: row, headers: { Prefer: 'return=representation' }
    });
  }
  function txLogRemove(id) {
    return rest('tx_logs?id=eq.' + Number(id), { method: 'DELETE', headers: { Prefer: 'return=minimal' } });
  }
  function fpLotSetQty(lotId, qty) {
    return rest('fp_lots?id=eq.' + Number(lotId), {
      method: 'PATCH', body: { qty: Number(qty), updated_at: new Date().toISOString() },
      headers: { Prefer: 'return=minimal' }
    });
  }
  function fpLogAdd(row) {
    return rest('fp_logs', {
      method: 'POST', body: row, headers: { Prefer: 'return=representation' }
    });
  }
  function fpLogRemove(id) {
    return rest('fp_logs?id=eq.' + Number(id), { method: 'DELETE', headers: { Prefer: 'return=minimal' } });
  }
  function fpProductStock(code, stock) {
    return rest('fp_products?code=eq.' + encodeURIComponent(code), {
      method: 'PATCH', body: { stock: Number(stock), updated_at: new Date().toISOString() },
      headers: { Prefer: 'return=minimal' }
    });
  }

  /* ---------- v54 변경이력(audit_logs) — 표가 아직 없어도 앱은 그대로 돈다 ----------
     audit_logs.sql 을 아직 실행하지 않은 DB 에서는 404 / PGRST205 가 오는데,
     그때는 오류를 띄우지 않고 조용히 { ok:false } 로 돌려준다(무중단). */
  function auditLoad(limit) {
    return rest('audit_logs?select=*&order=created_at.desc&limit=' + (Number(limit) || 2000)).then(function (rows) {
      return { ok: true, rows: rows || [] };
    }, function () {
      return { ok: false, rows: [] };
    });
  }
  function auditAdd(row) {
    return rest('audit_logs', {
      method: 'POST', body: row, headers: { Prefer: 'return=representation' }
    }).then(function (res) { return res && res[0] ? res[0] : null; }, function () { return null; });
  }

  /* ---------- v4 회계 ---------- */
  function accVoucherSave(p) {
    return rest('rpc/acc_voucher_save', { method: 'POST', body: {
      p_id: p.id === null || p.id === undefined || p.id === '' ? null : Number(p.id),
      p_date: p.date || null, p_type: p.type || 'sale', p_partner: p.partner || '',
      p_tax_type: p.tax || 'tax', p_amount: Number(p.amount || 0),
      p_vat_included: !!p.vatIncluded, p_tax_status: p.doc || 'none', p_note: p.note || ''
    } });
  }
  function accVoucherDelete(id) { return rest('rpc/acc_voucher_delete', { method: 'POST', body: { p_id: Number(id) } }); }
  function accReflect(items, taxType) {
    return rest('rpc/acc_reflect', { method: 'POST', body: { p_items: items || [], p_tax_type: taxType || 'auto' } });
  }
  function accPaymentSave(p) {
    return rest('rpc/acc_payment_save', { method: 'POST', body: {
      p_id: p.id === null || p.id === undefined || p.id === '' ? null : Number(p.id),
      p_date: p.date || null, p_partner: p.partner || '', p_type: p.type || 'in',
      p_amount: Number(p.amount || 0), p_method: p.method || '', p_note: p.note || ''
    } });
  }
  function accPaymentDelete(id) { return rest('rpc/acc_payment_delete', { method: 'POST', body: { p_id: Number(id) } }); }
  function accExpenseSave(p) {
    return rest('rpc/acc_expense_save', { method: 'POST', body: {
      p_id: p.id === null || p.id === undefined || p.id === '' ? null : Number(p.id),
      p_date: p.date || null, p_type: p.type || 'expense', p_category: p.cat || '기타',
      p_partner: p.partner || '', p_amount: Number(p.amount || 0),
      p_tax_type: p.tax || 'free', p_vat_included: p.vatIncluded !== false,
      p_method: p.method || '', p_note: p.note || ''
    } });
  }
  function accExpenseDelete(id) { return rest('rpc/acc_expense_delete', { method: 'POST', body: { p_id: Number(id) } }); }

  /* ---------- v5 입고 사진 대기함 (inbound_photos) ---------- */
  function photoIds() {
    return rest('inbound_photos?select=id&status=eq.pending&order=created_at.asc&limit=100');
  }
  function photoList() {
    return rest('inbound_photos?select=id,image_data,file_name,memo,uploader_name,status,lot_id,created_at&status=eq.pending&order=created_at.asc&limit=20');
  }
  function photoUpload(p) {
    return rest('rpc/photo_upload', { method: 'POST', body: {
      p_image: p.image || '', p_file: p.file || '', p_memo: p.memo || '', p_name: p.name || ''
    } });
  }
  function photoMark(id, status, lotId) {
    return rest('rpc/photo_mark', { method: 'POST', body: {
      p_id: Number(id), p_status: status || 'registered', p_lot_id: lotId === null || lotId === undefined ? null : Number(lotId)
    } });
  }
  function photoDelete(id) {
    return rest('rpc/photo_delete', { method: 'POST', body: { p_id: Number(id) } });
  }

  function restore() {
    ses = readStored();
    return ses;
  }

  return {
    auth: { signIn: signIn, signUp: signUp, signOut: signOut, refresh: refresh, ensure: ensure, restore: restore, session: function () { return ses; } },
    db: { loadAll: loadAll, apply: apply, update: update, lotUpdate: lotUpdate, undo: undo, rest: rest,
      loadAllV4: loadAllV4,
      fpProductSave: fpProductSave, fpApply: fpApply, fpUndo: fpUndo, fpLotMemo: fpLotMemo,
      fpLogUpdate: fpLogUpdate,
      fpBatch: fpBatch, fpBatchPrice: fpBatchPrice,
      lotSetQty: lotSetQty, txLogAdd: txLogAdd, txLogRemove: txLogRemove,
      fpLotSetQty: fpLotSetQty, fpLogAdd: fpLogAdd, fpLogRemove: fpLogRemove, fpProductStock: fpProductStock,
      auditLoad: auditLoad, auditAdd: auditAdd,
      accVoucherSave: accVoucherSave, accVoucherDelete: accVoucherDelete, accReflect: accReflect,
      accPaymentSave: accPaymentSave, accPaymentDelete: accPaymentDelete,
      accExpenseSave: accExpenseSave, accExpenseDelete: accExpenseDelete,
      photoIds: photoIds, photoList: photoList, photoUpload: photoUpload, photoMark: photoMark, photoDelete: photoDelete },
    errOf: errOf
  };
})();

/* ---------- 실시간(웹소켓) + 주기 재조회 ---------- */
var LIVE = (function () {
  'use strict';
  var ws = null, ref = 0, joined = false, topic = 'realtime:erp', hb = null, retry = 0;
  var onChange = null, onState = null, stopped = true, stateText = 'off';

  function wsUrl() {
    var base = String(CONFIG.SUPABASE_URL).replace(/^http/, 'ws').replace(/\/+$/, '');
    return base + '/realtime/v1/websocket?apikey=' + encodeURIComponent(CONFIG.SUPABASE_ANON_KEY) + '&vsn=1.0.0';
  }
  function send(obj) { try { if (ws && ws.readyState === 1) ws.send(JSON.stringify(obj)); } catch (e) { } }
  function join() {
    var s = SB.auth.session();
    if (!s) return;
    ref += 1;
    send({
      topic: topic, event: 'phx_join', ref: String(ref), join_ref: String(ref),
      payload: {
        config: {
          broadcast: { ack: false, self: false },
          presence: { key: '' },
          postgres_changes: [
            { event: '*', schema: 'public', table: 'lots' },
            { event: '*', schema: 'public', table: 'tx_logs' },
            { event: '*', schema: 'public', table: 'fp_products' },
            { event: '*', schema: 'public', table: 'fp_logs' },
            { event: '*', schema: 'public', table: 'acc_vouchers' },
            { event: '*', schema: 'public', table: 'acc_payments' },
            { event: '*', schema: 'public', table: 'acc_expenses' },
            { event: '*', schema: 'public', table: 'inbound_photos' }
          ]
        },
        access_token: s.access
      }
    });
  }
  function setState(t) {
    stateText = t;
    if (typeof onState === 'function') onState(t);
  }
  function connect() {
    if (stopped) return;
    if (typeof WebSocket === 'undefined') { setState('poll'); return; }
    try { ws = new WebSocket(wsUrl()); } catch (e) { setState('poll'); return; }
    ws.onopen = function () {
      joined = false; retry = 0; join(); setState('connecting');
      hb = setInterval(function () { ref += 1; send({ topic: 'phoenix', event: 'heartbeat', payload: {}, ref: String(ref) }); }, 25000);
    };
    ws.onmessage = function (ev) {
      var msg;
      try { msg = JSON.parse(ev.data); } catch (e) { return; }
      if (!msg || !msg.event) return;
      if (msg.event === 'phx_reply' && msg.payload && msg.payload.status === 'ok') {
        if (msg.topic === topic) { joined = true; setState('live'); }
      } else if (msg.event === 'phx_error' || msg.event === 'phx_close') {
        setState('poll');
      } else if (msg.event === 'postgres_changes') {
        if (typeof onChange === 'function') onChange();
      }
    };
    ws.onclose = function () {
      if (hb) { clearInterval(hb); hb = null; }
      joined = false;
      setState('poll');
      if (stopped) return;
      retry += 1;
      var wait = Math.min(30000, 1500 * retry);
      setTimeout(connect, wait);
    };
    ws.onerror = function () { /* onclose가 이어서 처리 */ };
  }
  function start(cb, stCb) {
    onChange = cb; onState = stCb || null; stopped = false; retry = 0;
    connect();
  }
  function stop() {
    stopped = true; onChange = null;
    if (hb) { clearInterval(hb); hb = null; }
    try { if (ws) ws.close(); } catch (e) { }
    ws = null; joined = false; stateText = 'off';
  }
  function state() { return stateText; }
  return { start: start, stop: stop, state: state };
})();
