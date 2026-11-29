/* ============================================================================
   미르스타푸드 ERP v2.1 · QC / HACCP
   ----------------------------------------------------------------------------
   · append-only 기록 — 정정은 새 줄 + previous_id, 취소는 status 'void' 줄.
   · 저장 위치: Supabase `qc_events`(sql/v2_qc.sql 실행 시) → 없으면 이 브라우저(localStorage).
     표가 없어도 화면·기록이 그대로 돌고, 표를 만든 뒤에는 서버에 쌓인다.
   · 자동 적합 판정은 하지 않는다. 기준 대비 벗어난 값은 «참고 표시»만 하고
     판정(적합/보류/부적합)은 담당자가 고른다.
   ========================================================================== */
(function () {
  'use strict';
  var A = App, S = A.S;
  var esc = A.esc, nf = A.nf, won = A.won, kgv = A.kg, qty = A.qty;

  function field(label, inner, cls) {
    return '<label class="field ' + (cls || '') + '"><span>' + esc(label) + '</span>' + inner + '</label>';
  }
  function badge(t, k) { return '<span class="badge ' + (k || '') + '">' + esc(t) + '</span>'; }
  function kpi(l, v, s, cls) {
    return '<div class="kpi ' + (cls || '') + '"><div class="k-lbl"><i class="dot"></i>' + esc(l) + '</div>' +
      '<div class="k-val">' + v + '</div><div class="k-sub">' + esc(s || '') + '</div></div>';
  }
  function todayTag() { return A.today().replace(/-/g, ''); }
  function num(v, d) { var n = Number(v); return isFinite(n) ? n : 0; }

  /* ============================== 저장소 ============================== */
  var KEY = 'mirsfood.erp.qc.v1';
  var QC = { mode: 'unknown', rows: [], err: '', ready: false, loading: null, at: 0 };
  A.QC = QC;

  function localRead() {
    try {
      var o = JSON.parse(localStorage.getItem(KEY) || '{}') || {};
      return { seq: Number(o.seq || 0), rows: Array.isArray(o.rows) ? o.rows : [] };
    } catch (e) { return { seq: 0, rows: [] }; }
  }
  function localWrite(o) {
    try { localStorage.setItem(KEY, JSON.stringify(o)); } catch (e) { }
  }
  function parsePayload(v) {
    if (!v) return {};
    if (typeof v === 'object') return v;
    try { return JSON.parse(v) || {}; } catch (e) { return {}; }
  }
  function norm(r) {
    return {
      id: Number(r.id), thread: String(r.thread_id || r.thread || ''),
      prev: r.previous_id === null || r.previous_id === undefined ? null : Number(r.previous_id),
      kind: String(r.kind || 'note'), status: String(r.status || 'ok'),
      payload: parsePayload(r.payload),
      refLot: r.ref_lot === null || r.ref_lot === undefined ? null : Number(r.ref_lot),
      refFp: r.ref_fp_lot === null || r.ref_fp_lot === undefined ? null : Number(r.ref_fp_lot),
      actor: String(r.actor_name || ''), email: String(r.actor_email || ''),
      date: String(r.recorded_at || '').slice(0, 10), at: String(r.created_at || ''),
      note: String(r.note || '')
    };
  }

  QC.load = function (force) {
    if (QC.loading && !force) return QC.loading;
    if (QC.mode === 'local' && QC.missing && !force) { return Promise.resolve(QC); }
    QC.loading = SB.db.rest('qc_events?select=*&order=id.asc&limit=5000').then(function (rows) {
      QC.mode = 'server'; QC.err = '';
      QC.rows = (rows || []).map(norm);
      QC.ready = true; QC.at = Date.now();
      /* 표를 나중에 만들었으면 이 브라우저에 남아 있던 기록을 한 번만 올린다 */
      var st = localRead();
      if (!st.migrated && st.rows.length) {
        var seq = 0;
        function next() {
          if (seq >= st.rows.length) {
            st.migrated = true; localWrite(st);
            return QC.load(true);
          }
          var r = st.rows[seq++];
          var row = {
            thread_id: r.thread_id, previous_id: null, kind: r.kind, status: r.status,
            payload: r.payload || {}, ref_lot: r.ref_lot === undefined ? null : r.ref_lot,
            ref_fp_lot: r.ref_fp_lot === undefined ? null : r.ref_fp_lot,
            actor_name: r.actor_name || '', actor_email: r.actor_email || '',
            recorded_at: r.recorded_at || A.today(), note: r.note || ''
          };
          return SB.db.rest('qc_events', { method: 'POST', body: row, headers: { Prefer: 'return=minimal' } })
            .then(next, next);
        }
        return next();
      }
      return QC;
    }, function (e) {
      QC.mode = 'local';
      QC.missing = /표를 찾을 수 없습니다|PGRST205|does not exist|schema cache/i.test((e && e.message) || '');
      QC.err = (e && e.message) || '서버 QC 표를 읽지 못했습니다.';
      var st = localRead();
      QC.rows = st.rows.map(norm);
      QC.seq = st.seq;
      QC.ready = true; QC.at = Date.now();
      return QC;
    });
    return QC.loading;
  };
  function addLocal(row) {
    var st = localRead();
    st.seq = Number(st.seq || 0) + 1;
    var full = {};
    for (var k in row) if (row.hasOwnProperty(k)) full[k] = row[k];
    full.id = -st.seq;
    full.created_at = new Date().toISOString();
    st.rows.push(full);
    localWrite(st);
    QC.rows = st.rows.map(norm);
    QC.ready = true;
    return full;
  }
  QC.add = function (ev) {
    var row = {
      thread_id: ev.thread, previous_id: ev.prev === undefined ? null : ev.prev,
      kind: ev.kind, status: ev.status || 'ok', payload: ev.payload || {},
      ref_lot: ev.refLot === undefined ? null : ev.refLot,
      ref_fp_lot: ev.refFp === undefined ? null : ev.refFp,
      actor_name: S.user.name || '', actor_email: S.user.email || '',
      recorded_at: ev.date || A.today(), note: ev.note || ''
    };
    if (QC.mode === 'server') {
      return SB.db.rest('qc_events', {
        method: 'POST', body: row, headers: { Prefer: 'return=representation' }
      }).then(function (r) {
        return QC.load(true).then(function () { return r; });
      });
    }
    addLocal(row);
    return Promise.resolve(row);
  };

  /* 쓰레드·입고이력 색인 — 화면을 그릴 때마다 다시 세지 않는다 */
  var IDX = { key: '', threads: null, inLog: null };
  function indexes() {
    var key = [S.loadedAt, QC.at, QC.rows.length, S.ST.logs.length].join('|');
    if (IDX.key === key && IDX.threads) return IDX;
    var map = {}, order = [], inLog = {};
    QC.rows.forEach(function (r) {
      if (!map[r.thread]) { map[r.thread] = []; order.push(r.thread); }
      map[r.thread].push(r);
    });
    var th = {};
    order.forEach(function (t) {
      var list = map[t], last = list[list.length - 1];
      th[t] = { thread: t, last: last, events: list, active: last && last.status !== 'void' ? last : null };
    });
    S.ST.logs.forEach(function (e) {
      if (e.t !== 'in') return;
      var k = String(e.lid);
      var cur = inLog[k];
      if (!cur || e.d > cur.d || (e.d === cur.d && Number(e.dbid) > Number(cur.dbid))) inLog[k] = e;
    });
    IDX = { key: key, threads: th, inLog: inLog };
    return IDX;
  }
  QC.threads = function () { return indexes().threads; };
  QC.active = function (kind) {
    var th = QC.threads(), out = [];
    Object.keys(th).forEach(function (t) {
      var x = th[t];
      if (x.active && x.active.kind === kind) out.push(x.active);
    });
    out.sort(function (a, b) { return a.date < b.date ? 1 : (a.date > b.date ? -1 : 0); });
    return out;
  };
  QC.lotEvent = function (lotId, fp) {
    var th = indexes().threads;
    var t = (fp ? 'inspect:fp:' : 'inspect:lot:') + lotId;
    return th[t] ? th[t].active : null;
  };

  /* ============================== 관리기준 ============================== */
  var RULE_DEFAULT = [
    { code: 'R-01', name: '냉장 보관온도', kind: 'temp', min: -2, max: 5, unit: '℃', cycle: '1일 2회', doc: 'HACCP-01', rev: '1' },
    { code: 'R-02', name: '냉동 보관온도', kind: 'temp', min: -25, max: -18, unit: '℃', cycle: '1일 2회', doc: 'HACCP-02', rev: '1' },
    { code: 'R-03', name: '운송 차량 온도', kind: 'temp', min: -5, max: 5, unit: '℃', cycle: '입고마다', doc: 'HACCP-03', rev: '1' },
    { code: 'R-04', name: '가열 중심온도', kind: 'ccp', min: 75, max: 100, unit: '℃', cycle: '생산마다', doc: 'CCP-01', rev: '1' },
    { code: 'R-05', name: '금속검출', kind: 'ccp', min: 0, max: 0, unit: 'mm', cycle: '생산마다', doc: 'CCP-02', rev: '1' }
  ];
  QC.rules = function () {
    var th = QC.threads(), out = {}, order = [];
    Object.keys(th).forEach(function (t) {
      var x = th[t];
      if (!x.active || x.active.kind !== 'rule') return;
      var p = x.active.payload || {};
      if (!p.code) return;
      out[p.code] = p; order.push(p.code);
    });
    var merged = RULE_DEFAULT.map(function (d) {
      return out[d.code] ? out[d.code] : d;
    });
    order.forEach(function (c) {
      if (!RULE_DEFAULT.some(function (d) { return d.code === c; })) {
        var p = out[c]; merged.push(p);
      }
    });
    return merged;
  };
  QC.rule = function (code) {
    var list = QC.rules(), hit = null;
    list.forEach(function (r) { if (r.code === code) hit = r; });
    return hit;
  };

  /* ============================== 요약 ============================== */
  function liveRawLots() {
    return S.ST.lots.filter(function (l) { return l.fq + l.cq > 0.004; });
  }
  function lastInLog(lotId) { return indexes().inLog[String(lotId)] || null; }
  function uninspected() {
    var out = [];
    liveRawLots().forEach(function (l) {
      if (QC.lotEvent(l.dbid, false)) return;
      var lg = lastInLog(l.dbid);
      out.push({ lot: l, log: lg, d: lg ? lg.d : (l.i || '') });
    });
    out.sort(function (a, b) { return (b.d || '') > (a.d || '') ? 1 : -1; });
    return out;
  }
  function todayIns() {
    var t = A.today(), seen = {}, out = [];
    S.ST.logs.forEach(function (e) {
      if (e.t !== 'in' || e.d !== t) return;
      var k = String(e.lid);
      if (seen[k]) return;
      seen[k] = 1;
      var l = A.lotById(e.lid);
      if (l) out.push({ lot: l, log: e });
    });
    return out;
  }
  function recentBadTemps(days) {
    var t = A.today(), out = [];
    QC.active('temperature').forEach(function (e) {
      if (e.status !== 'bad' && e.status !== 'hold') return;
      var d = A.daysBetween(e.date, t);
      if (d !== null && d > (days || 30)) return;
      out.push(e);
    });
    return out;
  }
  function openNC() {
    return QC.active('nc').filter(function (e) { return e.status !== 'closed'; });
  }
  QC.summary = function () {
    var ins = todayIns();
    var un = uninspected();
    var unRecent = un.filter(function (x) { return x.d && A.daysBetween(A.today(), x.d) !== null && A.daysBetween(A.today(), x.d) <= 30; });
    var exp = A.expiryAlerts ? A.expiryAlerts() : [];
    var past = exp.filter(function (a) { return a.d < 0; });
    var d7 = exp.filter(function (a) { return a.d >= 0 && a.d <= 7; });
    var hy = QC.active('hygiene').filter(function (e) {
      var d = A.daysBetween(A.today(), e.date);
      return d !== null && d <= 7;
    });
    var ccp = QC.active('ccp').filter(function (e) {
      var d = A.daysBetween(A.today(), e.date);
      return d !== null && d <= 7;
    });
    return {
      todayIn: ins.length, uninspected: un.length, uninspectedRecent: unRecent.length,
      tempBad: recentBadTemps(14).length, expiryPast: past.length, expiry7: d7.length,
      hygieneWeek: hy.length, ccpWeek: ccp.length, ncOpen: openNC().length,
      unRecent: unRecent, ins: ins, past: past, d7: d7
    };
  };
  /* 재고·출고 화면의 미검수 배지 — 최근 30일 입고분만 */
  QC.lotBadge = function (lotId, fp) {
    if (fp) return '';
    var act = QC.lotEvent(lotId, false);
    if (act) {
      if (act.status === 'bad') return badge('부적합', 'red');
      if (act.status === 'hold') return badge('보류', 'orange');
      return '';
    }
    var lg = lastInLog(lotId);
    if (!lg) return '';
    var d = A.daysBetween(A.today(), lg.d);
    if (d === null || d > 30) return '';
    return badge('미검수', 'purple');
  };
  QC.statusText = function (st) {
    return { ok: '적합', bad: '부적합', hold: '보류', void: '취소', open: '미처리', closed: '처리완료', draft: '작성중' }[st] || st;
  };
  function statusBadge(st) {
    var k = st === 'ok' || st === 'closed' ? 'green' : (st === 'bad' || st === 'open' ? 'red' : (st === 'hold' ? 'orange' : (st === 'void' ? '' : 'blue')));
    return badge(QC.statusText(st), k);
  }

  /* ============================== 온도 붙여넣기 파싱 ============================== */
  /* "08:30 4.2" · "08:30\t-18.5℃" · "4.2 5.1 3.8" · "08시30분 -19" 모두 읽는다 */
  function parseTemps(text) {
    var out = [];
    String(text || '').split(/[\n\r;]+/).forEach(function (line) {
      var s = String(line).replace(/\t/g, ' ').trim();
      if (!s) return;
      var tm = '';
      var m = /(\d{1,2})\s*[:시]\s*(\d{1,2})?/.exec(s);
      if (m) {
        tm = ('0' + m[1]).slice(-2) + ':' + ('0' + (m[2] || '0')).slice(-2);
        s = s.replace(m[0], ' ');
      }
      var re = /-?\d{1,3}(?:\.\d+)?/g, mm;
      while ((mm = re.exec(s)) !== null) {
        var v = Number(mm[0]);
        if (!isFinite(v)) continue;
        if (Math.abs(v) > 200) continue;
        out.push({ t: tm || '', v: v });
      }
    });
    return out;
  }
  A.qcParseTemps = parseTemps;

  function tempChart(points, rule) {
    if (!points || !points.length) return '<div class="hint" style="padding:6px 0">파싱된 온도가 없습니다.</div>';
    var W = 560, H = 150, L = 42, R = 10, T = 12, B = 24;
    var vals = points.map(function (p) { return p.v; });
    var min = Math.min.apply(null, vals), max = Math.max.apply(null, vals);
    if (rule && rule.min !== undefined && rule.min !== null && num(rule.min) !== 0) min = Math.min(min, num(rule.min));
    if (rule && rule.max !== undefined && rule.max !== null && num(rule.max) !== 0) max = Math.max(max, num(rule.max));
    if (min === max) { min -= 2; max += 2; }
    var pad = (max - min) * 0.15; min -= pad; max += pad;
    var xw = (W - L - R) / Math.max(1, points.length - 1);
    var y = function (v) { return T + (H - T - B) * (1 - (v - min) / (max - min)); };
    var x = function (i) { return L + xw * i; };
    var d = points.map(function (p, i) { return (i ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(p.v).toFixed(1); }).join(' ');
    var out = '<div class="chart-wrap"><svg viewBox="0 0 ' + W + ' ' + H + '" class="chart-svg" role="img" aria-label="온도 기록">';
    out += '<line x1="' + L + '" y1="' + y(min) + '" x2="' + (W - R) + '" y2="' + y(min) + '" stroke="#E6E7EC"/>';
    out += '<line x1="' + L + '" y1="' + y(max) + '" x2="' + (W - R) + '" y2="' + y(max) + '" stroke="#E6E7EC"/>';
    if (rule && (num(rule.min) || num(rule.max))) {
      out += '<rect x="' + L + '" y="' + y(num(rule.max)).toFixed(1) + '" width="' + (W - L - R) + '" height="' +
        Math.abs(y(num(rule.min)) - y(num(rule.max))).toFixed(1) + '" fill="rgba(29,154,78,.07)"/>';
      out += '<text x="' + (W - R) + '" y="' + (y(num(rule.max)) - 3).toFixed(1) + '" text-anchor="end" font-size="9" fill="#1D9A4E">기준 ' +
        num(rule.min) + '~' + num(rule.max) + (rule.unit || '') + '</text>';
    }
    out += '<path d="' + d + '" fill="none" stroke="#007AFF" stroke-width="2"/>';
    points.forEach(function (p, i) {
      var bad = rule && ((num(rule.min) && p.v < num(rule.min)) || (num(rule.max) && p.v > num(rule.max)));
      out += '<circle cx="' + x(i).toFixed(1) + '" cy="' + y(p.v).toFixed(1) + '" r="3" fill="' + (bad ? '#D92B20' : '#007AFF') + '"><title>' +
        esc((p.t ? p.t + ' · ' : '') + p.v + (rule && rule.unit ? rule.unit : '℃')) + '</title></circle>';
    });
    var step = Math.ceil(points.length / 8);
    points.forEach(function (p, i) {
      if (i % step === 0 || i === points.length - 1) {
        out += '<text x="' + x(i).toFixed(1) + '" y="' + (H - 8) + '" text-anchor="middle" font-size="9" fill="#8E8E93">' + esc(p.t || String(i + 1)) + '</text>';
      }
    });
    out += '</svg></div>';
    return out;
  }

  /* ============================== 공통 기록 목록 ============================== */
  function evSummary(e) {
    var p = e.payload || {};
    if (e.kind === 'inspect') {
      var bad = 0, total = 0;
      var c = p.checks || {};
      Object.keys(c).forEach(function (k) { total++; if (c[k] === 'bad') bad++; });
      var lot = e.refLot ? A.lotById(e.refLot) : null;
      return (lot ? lot.n : (p.name || '로트')) + (bad ? ' · 확인항목 부적합 ' + bad + '/' + total : ' · 확인항목 적합') +
        (p.temps && p.temps.length ? ' · 온도 ' + p.temps.length + '건' : '');
    }
    if (e.kind === 'temperature') {
      return (p.place || '온도') + ' · ' + (p.values || []).map(function (x) { return x.v; }).slice(0, 4).join(', ') +
        ((p.values || []).length > 4 ? ' 외' : '') + (p.unit || '℃');
    }
    if (e.kind === 'hygiene') {
      var bad2 = 0, tot2 = 0;
      Object.keys(p.items || {}).forEach(function (k) { tot2++; if (p.items[k] === 'bad') bad2++; });
      return (p.place || '위생점검') + ' · ' + (tot2 - bad2) + '/' + tot2 + ' 적합';
    }
    if (e.kind === 'edu') return (p.subject || '위생교육') + ' · ' + (p.target || '') + (p.hours ? ' · ' + p.hours + '시간' : '');
    if (e.kind === 'ccp') return (p.name || 'CCP') + ' · ' + (p.value !== undefined && p.value !== '' ? p.value + (p.unit || '') : '측정값 없음');
    if (e.kind === 'nc') return (p.target || '부적합') + ' · ' + (p.detail || '').slice(0, 40);
    if (e.kind === 'rule') return (p.code || '') + ' ' + (p.name || '') + (p.min !== undefined ? ' · 기준 ' + p.min + '~' + p.max + (p.unit || '') : '');
    return p.memo || e.note || '';
  }
  function evList(kind, rows, opt) {
    opt = opt || {};
    var h = '<div class="qc-list">';
    if (!rows.length) return '<div class="empty"><b>' + esc(opt.emptyTitle || '기록이 없습니다') + '</b>' + esc(opt.empty || '첫 기록을 남겨 보세요.') + '</div>';
    rows.slice(0, opt.limit || 60).forEach(function (e) {
      h += '<div class="qc-row">' +
        '<span class="qc-d">' + esc(A.dShort2(e.date)) + '</span>' +
        statusBadge(e.status) +
        '<span class="qc-t">' + esc(evSummary(e)) + '</span>' +
        '<span class="qc-a muted">' + esc(e.actor || '') + '</span>' +
        (e.prev ? '<span class="tiny muted" title="정정 기록">정정</span>' : '') +
        '<span class="qc-x">' +
        '<button class="btn sm ghost" data-act="qcCorrect" data-v="' + e.id + '">정정</button>' +
        '<button class="btn sm ghost" data-act="qcVoid" data-v="' + e.id + '">취소</button>' +
        '</span></div>';
    });
    h += '</div>';
    return h;
  }

  /* ============================== 화면 ============================== */
  var TABS = [
    ['status', '품질현황'], ['inspect', '입고검수'], ['temp', '온도·CCP'],
    ['hygiene', '위생·교육'], ['nc', '부적합'], ['rule', '기준·문서']
  ];
  A.VIEWS.qc = function (q) {
    var tab = q || 'status';
    if (!QC.ready && !QC.loading) QC.load();
    var h = '<div class="toolbar"><div class="seg">' + TABS.map(function (x) {
      return '<button type="button" class="' + (tab === x[0] ? 'on' : '') + '" data-act="qcTab" data-v="' + x[0] + '">' + x[1] + '</button>';
    }).join('') + '</div><div class="spacer"></div>' +
      '<button class="btn sm ghost qc-reload" data-act="qcReload">↻ 새로고침</button>' + csvBtnQc(tab) + '</div>';
    if (QC.mode === 'local') {
      h += '<div class="warnline qc-local"><div><b>이 브라우저에만 저장 중</b> — ' +
        'QC 표(qc_events)가 아직 없어 기록이 이 기기에만 남습니다. Supabase SQL Editor에서 <b>sql/v2_qc.sql</b>을 한 번 실행하면 ' +
        '그다음부터 서버에 쌓이고 PC·폰에서 함께 보입니다. (지금까지 이 브라우저에 남긴 기록은 지워지지 않고, 표를 만든 뒤 한 번만 서버로 올립니다.)</div></div>';
    }
    if (tab === 'status') h += qcStatus();
    else if (tab === 'inspect') h += qcInspect();
    else if (tab === 'temp') h += qcTemp();
    else if (tab === 'hygiene') h += qcHygiene();
    else if (tab === 'nc') h += qcNc();
    else h += qcRule();
    return h;
  };
  A.act('qcTab', function (v) { A.go('qc', v); });
  A.act('qcReload', function () { QC.load(true).then(function () { A.toast('QC 기록을 다시 불러왔습니다.', 'ok'); A.render(); }); });
  function csvBtnQc(tab) {
    return '<button class="btn sm ghost" data-act="qcCsv" data-v="' + tab + '">CSV</button>';
  }
  A.act('qcCsv', function (tab) {
    var rows = [['날짜', '종류', '상태', '내용', '작성자', '비고']];
    var kindMap = { status: null, inspect: 'inspect', temp: null, hygiene: null, nc: 'nc', rule: 'rule' };
    QC.rows.forEach(function (e) {
      if (tab === 'inspect' && e.kind !== 'inspect') return;
      if (tab === 'temp' && e.kind !== 'temperature' && e.kind !== 'ccp') return;
      if (tab === 'hygiene' && e.kind !== 'hygiene' && e.kind !== 'edu') return;
      if (tab === 'nc' && e.kind !== 'nc') return;
      if (tab === 'rule' && e.kind !== 'rule') return;
      rows.push([e.date, e.kind, QC.statusText(e.status), evSummary(e), e.actor, e.note || '']);
    });
    A.csvDownload(rows, 'QC_' + tab + '_' + todayTag());
  });

  /* ---------- 품질현황 ---------- */
  function qcStatus() {
    var sm = QC.summary();
    var h = '<div class="kpis k4" style="margin-bottom:12px">' +
      kpi('오늘 입고', sm.todayIn + '로트', '입고검수 대상') +
      kpi('미검수', sm.uninspected + '로트', '최근 30일 ' + sm.uninspectedRecent + '로트', sm.uninspected ? 'margin' : '') +
      kpi('온도·CCP 이상', sm.tempBad + '건', '최근 14일 판정 부적합·보류') +
      kpi('부적합 미처리', sm.ncOpen + '건', '조치가 끝나지 않음') + '</div>';
    h += '<div class="kpis k4" style="margin-bottom:14px">' +
      kpi('소비기한 경과', sm.expiryPast + '로트', '바로 폐기·재고조정 판단') +
      kpi('D-7 임박', sm.expiry7 + '로트', '출고 전 확인') +
      kpi('이번 주 위생점검', sm.hygieneWeek + '건', '기록이 없으면 점검 필요') +
      kpi('이번 주 CCP', sm.ccpWeek + '건', '') + '</div>';

    h += '<div class="grid grid2">';
    /* 확인 필요 사항 */
    h += '<div class="card"><div class="card-h"><h2>확인 필요 사항</h2><span class="h-sub">눌러서 바로 처리</span></div><div class="card-b" style="padding-top:4px">';
    h += qcWarn('red', '미검수 입고', sm.uninspected ? sm.uninspectedRecent + '로트 (최근 30일)' : '없음',
      sm.unRecent[0] ? (sm.unRecent[0].lot.n + ' · ' + A.dShort2(sm.unRecent[0].d)) : '모두 검수 기록이 있습니다',
      '<button class="btn sm" data-act="qcTab" data-v="inspect">검수하기</button>');
    h += qcWarn('orange', '온도·CCP 이상', sm.tempBad ? sm.tempBad + '건' : '없음',
      sm.tempBad ? '판정이 부적합·보류인 기록이 있습니다' : '최근 14일 이상 없음',
      '<button class="btn sm ghost" data-act="qcTab" data-v="temp">보기</button>');
    h += qcWarn('orange', '소비기한', sm.expiryPast ? '경과 ' + sm.expiryPast + ' · D-7 ' + sm.expiry7 : '없음',
      sm.past[0] ? (sm.past[0].n + ' ' + Math.abs(sm.past[0].d) + '일 경과') : '임박 로트 없음',
      '<button class="btn sm ghost" data-act="qcTab" data-v="nc">부적합 등록</button>');
    h += qcWarn(sm.ncOpen ? 'red' : 'green', '부적합 미처리', sm.ncOpen ? sm.ncOpen + '건' : '없음',
      sm.ncOpen ? '조치 완료로 바꿔 주세요' : '모두 처리됐습니다',
      '<button class="btn sm ghost" data-act="qcTab" data-v="nc">보기</button>');
    h += '</div></div>';

    /* 최근 기록 */
    h += '<div class="card"><div class="card-h"><h2>최근 기록</h2><span class="h-sub">append-only · 정정은 새 줄</span></div>' +
      '<div class="card-b" style="padding-top:6px">' + evList('all', QC.rows.slice().reverse(), { limit: 12, emptyTitle: 'QC 기록이 없습니다', empty: '입고검수부터 남겨 보세요.' }) + '</div></div>';
    h += '</div>';
    h += '<p class="hint" style="margin-top:10px">QC는 재고·회계를 건드리지 않습니다. 검수 결과는 참고 기록이고, 출고를 막지 않습니다. ' +
      '기록은 지워지지 않고 정정·취소 줄이 더해집니다.</p>';
    return h;
  }
  function qcWarn(kind, title, num, sub, right) {
    var icon = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">' +
      (kind === 'red' ? '<path d="M12 8v5M12 16.5v.5"/><circle cx="12" cy="12" r="8.5"/>' :
        kind === 'green' ? '<path d="m5 12.5 4.5 4.5L19 7.5"/>' : '<circle cx="12" cy="12" r="8.5"/><path d="M12 8v4l2.5 1.5"/>') + '</svg>';
    return '<div class="w-item"><span class="w-ic ' + kind + '">' + icon + '</span>' +
      '<span class="w-txt"><b>' + esc(title) + '</b><span>' + esc(num) + '</span>' +
      '<span class="muted" style="font-size:11px">' + esc(sub) + '</span></span>' + (right || '') + '</div>';
  }

  /* ---------- 입고검수 ---------- */
  function qcInspect() {
    var sm = QC.summary();
    var list = uninspected();
    var h = '<div class="toolbar" style="margin-top:2px">' +
      '<div class="search"><input type="text" id="qcInQ" placeholder="로트 · 업체 (초성 ㄱㄹ)"></div>' +
      '<span class="tiny muted">미검수 ' + list.length + '로트 · 최근 30일 ' + sm.uninspectedRecent + '</span>' +
      '<div class="spacer"></div>' +
      '<button class="btn primary sm" data-act="qcInsNew">＋ 입고검수 등록</button></div>';
    h += '<div class="card"><div class="card-h"><h2>미검수 입고 로트</h2><span class="h-sub">여러 LOT을 한 번에 검수합니다</span></div><div class="card-b flush">';
    if (A.isMobile()) {
      h += '<div class="mlist" style="padding:10px">';
      if (!list.length) h += '<div class="empty"><b>미검수 로트가 없습니다</b>모두 검수 기록이 있습니다.</div>';
      list.slice(0, 60).forEach(function (x) {
        h += '<div class="mcard" data-act="qcInsOne" data-v="' + x.lot.dbid + '">' +
          '<div class="mc-h"><span class="mc-n">' + esc(x.lot.n) + '</span><span class="mc-r">' + kgv(x.lot.fq + x.lot.cq) + '</span></div>' +
          '<div class="mc-m"><span>' + esc(x.lot.v || '업체 없음') + '</span><span>입고 ' + A.dShort2(x.d) + '</span><span>' + esc(x.lot.o || '') + '</span></div>' +
            '<div class="mc-a"><button class="btn sm primary" data-act="qcInsOne" data-v="' + x.lot.dbid + '">검수</button></div></div>';
      });
      h += '</div>';
    } else {
      var cols = [
        { k: 'd', t: '입고일', w: 100, html: function (r) { return A.dShort2(r.d); } },
        { k: 'n', t: '품목', w: 240, html: function (r) { return '<span class="nm">' + esc(r.lot.n) + '</span>'; } },
        { k: 'v', t: '업체', w: 180, html: function (r) { return esc(r.lot.v || '-'); } },
        { k: 'lot', t: '브랜드 · 원산지', w: 170, html: function (r) { return esc((r.lot.b || '') + (r.lot.o ? ' · ' + r.lot.o : '')); } },
        { k: 'e', t: '소비기한', w: 110, html: function (r) { return A.dShort2(r.lot.e); } },
        { k: 'q', t: '입고 중량', w: 110, r: true, html: function (r) { return kgv(r.lot.fq + r.lot.cq); } },
        { k: 'x', t: '', w: 90, c: true, sort: false, html: function (r) { return '<button class="btn sm" data-act="qcInsOne" data-v="' + r.lot.dbid + '">검수</button>'; } }
      ];
      var rows = list.slice(0, 200).map(function (x) {
        return { d: x.d, n: x.lot.n, v: x.lot.v, lot: x.lot, e: x.lot.e, q: x.lot.fq + x.lot.cq, id: x.lot.dbid };
      });
      h += A.tableHTML(cols, rows, { key: 'qcUn', emptyTitle: '미검수 로트가 없습니다', empty: '모두 검수 기록이 있습니다.', onRow: function (r) { qcInsForm([r.id]); } });
    }
    h += '</div></div>';
    h += '<div class="card" style="margin-top:14px"><div class="card-h"><h2>최근 입고검수</h2>' +
      '<span class="h-sub">정정은 새 줄로 남습니다</span></div><div class="card-b" style="padding-top:6px">' +
      evList('inspect', QC.active('inspect'), { emptyTitle: '입고검수 기록이 없습니다', empty: '미검수 로트에서 첫 검수를 남겨 보세요.' }) + '</div></div>';
    h += '<p class="hint" style="margin-top:10px">검수는 참고 기록입니다 — 자동으로 적합/부적합을 정하지 않고 담당자가 판정합니다. ' +
      '운송 온도는 기록지에서 그대로 붙여넣으면 시각·값을 읽어 차트로 보여 줍니다.</p>';
    return h;
  }
  A.VIEWS['qc:bind'] = function (host) {
    var q = host.querySelector('#qcInQ');
    if (q) q.addEventListener('input', function () { filterRows(host, q.value); });
  };
  function filterRows(host, v) {
    var needle = String(v || '').toLowerCase();
    host.querySelectorAll('.tbl tbody tr.data, .mlist .mcard').forEach(function (el) {
      el.style.display = (el.textContent || '').toLowerCase().indexOf(needle) >= 0 ? '' : 'none';
    });
  }
  A.act('qcInsNew', function () { qcInsForm([]); });
  A.act('qcInsOne', function (v) { qcInsForm([Number(v)]); });

  var CHECKS = ['포장 상태', '표시사항', '소비기한', '제품 온도·상태', '운송 차량 위생'];
  function qcInsForm(lotIds) {
    var list = uninspected();
    var items = list.map(function (x) {
      return { id: x.lot.dbid, lot: x.lot, d: x.d, on: lotIds.indexOf(Number(x.lot.dbid)) >= 0 };
    });
    var rule = QC.rule('R-03') || {};
    var body = '<div class="field"><span>검수할 로트 (여러 개 선택)</span>' +
      '<div class="qc-pick" id="qcPick">' +
      (items.length ? items.slice(0, 120).map(function (it) {
        return '<label class="qc-pick-row"><input type="checkbox" data-lot="' + it.id + '"' + (it.on ? ' checked' : '') + '>' +
          '<span class="qpr-n">' + esc(it.lot.n) + '</span>' +
          '<span class="qpr-s">' + esc(it.lot.v || '') + ' · ' + A.dShort2(it.d) + ' · ' + kgv(it.lot.fq + it.lot.cq) + '</span></label>';
      }).join('') : '<p class="hint" style="margin:4px 0">미검수 로트가 없습니다. 목록에서 다시 고르세요.</p>') +
      '</div></div>' +
      '<div class="fgrid" style="margin-top:10px">' +
      field('판정', '<select class="inp" id="qcJudge"><option value="ok">적합</option><option value="hold">보류 (추가 확인)</option><option value="bad">부적합</option></select>') +
      field('검수일', A.dateInput(A.today(), 'qcDate')) +
      '</div>';
    body += '<div class="sec-t">확인 항목</div><div class="qc-checks" id="qcChecks">' +
      CHECKS.map(function (c, i) {
        return '<div class="qc-check"><span>' + esc(c) + '</span><div class="seg">' +
          '<button type="button" class="on" data-ch="' + esc(c) + '" data-v="ok">적합</button>' +
          '<button type="button" data-ch="' + esc(c) + '" data-v="bad">부적합</button></div></div>';
      }).join('') + '</div>';
    body += '<div class="sec-t">운송 온도기록 붙여넣기</div>' +
      '<p class="hint" style="margin:0 0 6px">예: <span class="mono">08:30 4.2</span> 줄마다 하나씩. 시각이 없어도 됩니다. 기준 ' +
      (rule.min !== undefined ? num(rule.min) + '~' + num(rule.max) + (rule.unit || '℃') : '미설정') + ' 대비 <b>참고 표시</b>만 합니다.</p>' +
      '<textarea class="inp" id="qcTemps" rows="4" placeholder="08:30 -18.5&#10;14:00 -19.2"></textarea>' +
      '<div class="row" style="margin-top:8px"><button class="btn sm" type="button" data-x="parse">파싱 · 차트</button>' +
      '<span class="tiny muted" id="qcTempsMsg">0건</span></div>' +
      '<div id="qcTempsView" style="margin-top:8px"></div>' +
      '<div class="fgrid" style="margin-top:12px">' +
      field('메모', '<input class="inp" id="qcMemo" placeholder="예: 포장 눌림 2박스, 사진 별도">', 'full') + '</div>';
    A.openSheet({
      title: '입고검수', sub: '여러 LOT 한 번에 · 판정은 담당자', size: 'wide', body: body,
      footer: '<span class="tiny muted" id="qcSelCnt"></span><div class="spacer"></div>' +
        '<button class="btn ghost" data-x="c">취소</button><button class="btn primary" data-x="s">검수 저장</button>',
      mount: function (box, sh) {
        var parsed = [];
        function sel() {
          return Array.prototype.slice.call(box.querySelectorAll('#qcPick input[data-lot]:checked')).map(function (x) { return Number(x.getAttribute('data-lot')); });
        }
        function cnt() { box.querySelector('#qcSelCnt').textContent = sel().length + '로트 선택'; }
        box.querySelectorAll('#qcPick input[data-lot]').forEach(function (x) { x.addEventListener('change', cnt); });
        cnt();
        box.querySelectorAll('[data-ch]').forEach(function (b) {
          b.onclick = function () {
            var ch = b.getAttribute('data-ch'), v = b.getAttribute('data-v');
            box.querySelectorAll('[data-ch="' + ch + '"]').forEach(function (x) { x.classList.toggle('on', x === b); });
          };
        });
        box.querySelector('[data-x="parse"]').onclick = function () {
          parsed = parseTemps(box.querySelector('#qcTemps').value);
          box.querySelector('#qcTempsMsg').textContent = parsed.length + '건 파싱';
          box.querySelector('#qcTempsView').innerHTML = tempChart(parsed, rule);
          var bad = parsed.filter(function (p) { return (num(rule.min) && p.v < num(rule.min)) || (num(rule.max) && p.v > num(rule.max)); }).length;
          if (bad) box.querySelector('#qcTempsMsg').textContent = parsed.length + '건 · 기준 이탈 ' + bad + '건(참고)';
        };
        box.querySelector('[data-x="c"]').onclick = sh.close;
        box.querySelector('[data-x="s"]').onclick = function () {
          var ids = sel();
          if (!ids.length) { A.toast('검수할 로트를 하나 이상 고르세요.', 'err'); return; }
          var date = A.parseSmartDate(box.querySelector('#qcDate').value) || A.today();
          var judge = box.querySelector('#qcJudge').value;
          var checks = {};
          box.querySelectorAll('[data-ch]').forEach(function (b) {
            if (!b.classList.contains('on')) return;
            checks[b.getAttribute('data-ch')] = b.getAttribute('data-v');
          });
          if (!parsed.length) parsed = parseTemps(box.querySelector('#qcTemps').value);
          var memo = box.querySelector('#qcMemo').value.trim();
          var btn = box.querySelector('[data-x="s"]'); btn.disabled = true;
          var jobs = ids.map(function (id) {
            var lot = A.lotById(id) || {};
            return QC.add({
              thread: 'inspect:lot:' + id, kind: 'inspect', status: judge, date: date,
              refLot: id,
              payload: {
                name: lot.n || '', vendor: lot.v || '', brand: lot.b || '', origin: lot.o || '',
                checks: checks, temps: parsed, memo: memo,
                rule: { code: rule.code || '', min: rule.min, max: rule.max, unit: rule.unit }
              },
              note: memo
            });
          });
          Promise.all(jobs).then(function () {
            sh.close();
            A.toast(ids.length + '로트 검수 저장 · ' + QC.statusText(judge), 'ok', 3800);
            A.render();
          }, function (e) {
            btn.disabled = false;
            A.toast((e && e.message) || '저장하지 못했습니다.', 'err', 6000);
          });
        };
      }
    });
  }

  /* ---------- 온도 · CCP ---------- */
  function qcTemp() {
    var temps = QC.active('temperature');
    var ccps = QC.active('ccp');
    var rules = QC.rules().filter(function (r) { return r.kind === 'temp'; });
    var rule = rules[0] || {};
    var h = '<div class="toolbar" style="margin-top:2px"><div class="chips">' +
      '<button class="chip soft on" data-act="qcTempNew" data-v="temperature">＋ 온도 기록</button>' +
      '<button class="chip soft" data-act="qcTempNew" data-v="ccp">＋ CCP 점검</button></div>' +
      '<div class="spacer"></div><span class="tiny muted">기준서 ' + QC.rules().length + '개 · 기록 ' + (temps.length + ccps.length) + '건</span></div>';
    h += '<div class="grid grid2">';
    h += '<div class="card"><div class="card-h"><h2>온도 기록</h2><span class="h-sub">최근 60건</span></div><div class="card-b" style="padding-top:6px">' +
      evList('temperature', temps, { limit: 60, emptyTitle: '온도 기록이 없습니다', empty: '냉장·냉동·운송 온도를 남겨 보세요.' }) + '</div></div>';
    h += '<div class="card"><div class="card-h"><h2>CCP 점검</h2><span class="h-sub">가열 · 금속검출 등</span></div><div class="card-b" style="padding-top:6px">' +
      evList('ccp', ccps, { limit: 60, emptyTitle: 'CCP 기록이 없습니다', empty: '생산 중 점검한 값을 남겨 보세요.' }) + '</div></div>';
    h += '</div>';
    if (temps.length) {
      var pts = [];
      temps.slice(0, 12).reverse().forEach(function (e) {
        (e.payload.values || []).forEach(function (v) { pts.push({ t: A.dShort2(e.date), v: num(v.v) }); });
      });
      h += '<div class="card" style="margin-top:14px"><div class="card-h"><h2>최근 온도 흐름</h2>' +
        '<span class="h-sub">기준 ' + (rule.min !== undefined ? num(rule.min) + '~' + num(rule.max) + (rule.unit || '℃') : '미설정') + '</span></div>' +
        '<div class="card-b">' + tempChart(pts, rule) + '</div></div>';
    }
    h += '<p class="hint" style="margin-top:10px">기준에서 벗어난 값은 빨간 점으로 <b>표시만</b> 합니다. 적합/부적합 판정은 기록할 때 담당자가 고릅니다.</p>';
    return h;
  }
  A.act('qcTempNew', function (v) { qcTempForm(v === 'ccp' ? 'ccp' : 'temperature'); });
  function qcTempForm(kind) {
    var ruleList = QC.rules().filter(function (r) { return r.kind === (kind === 'ccp' ? 'ccp' : 'temp'); });
    var body = '<div class="fgrid">' +
      field('기준', '<select class="inp" id="qtRule">' + ruleList.map(function (r) {
        return '<option value="' + esc(r.code) + '">' + esc(r.code + ' ' + r.name) + ' (' + num(r.min) + '~' + num(r.max) + (r.unit || '') + ')</option>';
      }).join('') + '</select>') +
      field('날짜', A.dateInput(A.today(), 'qtDate')) +
      field('장소 · 대상', '<input class="inp" id="qtPlace" placeholder="' + (kind === 'ccp' ? '예: 1호기 가열' : '예: 1냉장고 · 운송차 3호') + '">') +
      field('판정', '<select class="inp" id="qtJudge"><option value="ok">적합</option><option value="hold">보류</option><option value="bad">부적합</option></select>') +
      '</div>';
    if (kind === 'ccp') {
      body += '<div class="fgrid" style="margin-top:10px">' +
        field('측정값', '<input class="inp r" id="qtValue" inputmode="decimal" placeholder="예: 78.4">') +
        field('단위', '<input class="inp" id="qtUnit" value="℃">') + '</div>';
    } else {
      body += '<div class="sec-t">측정값</div>' +
        '<textarea class="inp" id="qtVals" rows="3" placeholder="08:30 -18.4&#10;14:00 -19.1"></textarea>' +
        '<div class="row" style="margin-top:8px"><button class="btn sm" type="button" data-x="parse">파싱 · 차트</button>' +
        '<span class="tiny muted" id="qtMsg">0건</span></div><div id="qtView" style="margin-top:8px"></div>';
    }
    body += '<div class="fgrid" style="margin-top:12px">' + field('메모', '<input class="inp" id="qtMemo" placeholder="예: 문 열림 후 재측정">', 'full') + '</div>';
    A.openSheet({
      title: kind === 'ccp' ? 'CCP 점검 기록' : '온도 기록', size: 'wide', body: body,
      footer: '<button class="btn ghost" data-x="c">취소</button><div class="spacer"></div><button class="btn primary" data-x="s">저장</button>',
      mount: function (box, sh) {
        var parsed = [];
        var rule = ruleList[0] || {};
        box.querySelector('#qtRule').onchange = function () {
          rule = QC.rule(this.value) || {};
          if (kind !== 'ccp' && parsed.length) box.querySelector('#qtView').innerHTML = tempChart(parsed, rule);
        };
        var pb = box.querySelector('[data-x="parse"]');
        if (pb) pb.onclick = function () {
          parsed = parseTemps(box.querySelector('#qtVals').value);
          box.querySelector('#qtMsg').textContent = parsed.length + '건';
          box.querySelector('#qtView').innerHTML = tempChart(parsed, rule);
          var bad = parsed.filter(function (p) { return (num(rule.min) && p.v < num(rule.min)) || (num(rule.max) && p.v > num(rule.max)); }).length;
          if (bad) box.querySelector('#qtMsg').textContent = parsed.length + '건 · 기준 이탈 ' + bad + '건(참고)';
        };
        box.querySelector('[data-x="c"]').onclick = sh.close;
        box.querySelector('[data-x="s"]').onclick = function () {
          var date = A.parseSmartDate(box.querySelector('#qtDate').value) || A.today();
          var code = box.querySelector('#qtRule').value;
          rule = QC.rule(code) || {};
          var place = box.querySelector('#qtPlace').value.trim();
          var judge = box.querySelector('#qtJudge').value;
          var memo = box.querySelector('#qtMemo').value.trim();
          var payload = {
            rule: code, ruleName: rule.name || '', place: place, unit: rule.unit || '℃', memo: memo,
            min: rule.min, max: rule.max
          };
          if (kind === 'ccp') {
            var val = box.querySelector('#qtValue').value;
            if (val === '') { A.toast('측정값을 입력하세요.', 'err'); return; }
            payload.value = Number(val);
            payload.unit = box.querySelector('#qtUnit').value.trim() || rule.unit || '';
            payload.name = rule.name || 'CCP';
          } else {
            parsed = parsed.length ? parsed : parseTemps(box.querySelector('#qtVals').value);
            if (!parsed.length) { A.toast('온도 값을 붙여넣거나 입력하세요.', 'err'); return; }
            payload.values = parsed;
            payload.place = place || rule.name || '온도';
          }
          var btn = box.querySelector('[data-x="s"]'); btn.disabled = true;
          QC.add({
            thread: (kind === 'ccp' ? 'ccp:' : 'temp:') + date + ':' + (place || rule.code || '') + ':' + Date.now(),
            kind: kind === 'ccp' ? 'ccp' : 'temperature', status: judge, date: date, payload: payload, note: memo
          }).then(function () {
            sh.close(); A.toast('기록했습니다.', 'ok'); A.render();
          }, function (e) { btn.disabled = false; A.toast((e && e.message) || '저장하지 못했습니다.', 'err', 6000); });
        };
      }
    });
  }

  /* ---------- 위생 · 교육 ---------- */
  var HY_ITEMS = ['개인위생(복장·손 씻기)', '작업장 청결', '기구·설비 세척', '방충·방서', '폐기물·배수', '냉장·냉동 온도기록'];
  function qcHygiene() {
    var hy = QC.active('hygiene'), edu = QC.active('edu');
    var h = '<div class="toolbar" style="margin-top:2px"><div class="chips">' +
      '<button class="chip soft on" data-act="qcHyNew" data-v="hygiene">＋ 위생점검</button>' +
      '<button class="chip soft" data-act="qcHyNew" data-v="edu">＋ 위생교육</button></div>' +
      '<div class="spacer"></div><span class="tiny muted">이번 주 점검 ' + QC.summary().hygieneWeek + '건</span></div>';
    h += '<div class="grid grid2">';
    h += '<div class="card"><div class="card-h"><h2>위생점검</h2><span class="h-sub">일일 · 주간</span></div><div class="card-b" style="padding-top:6px">' +
      evList('hygiene', hy, { emptyTitle: '위생점검 기록이 없습니다', empty: '오늘 점검을 남겨 보세요.' }) + '</div></div>';
    h += '<div class="card"><div class="card-h"><h2>위생교육</h2><span class="h-sub">대상 · 내용 · 시간</span></div><div class="card-b" style="padding-top:6px">' +
      evList('edu', edu, { emptyTitle: '교육 기록이 없습니다', empty: '월 1회 교육을 남겨 보세요.' }) + '</div></div>';
    h += '</div>';
    return h;
  }
  A.act('qcHyNew', function (v) { qcHygieneForm(v === 'edu' ? 'edu' : 'hygiene'); });
  function qcHygieneForm(kind) {
    var body;
    if (kind === 'edu') {
      body = '<div class="fgrid">' +
        field('교육명', '<input class="inp" id="qeSubject" placeholder="예: 개인위생 교육">') +
        field('날짜', A.dateInput(A.today(), 'qeDate')) +
        field('대상', '<input class="inp" id="qeTarget" placeholder="예: 생산팀 전원">') +
        field('시간', '<input class="inp r" id="qeHours" inputmode="decimal" placeholder="예: 1">') +
        field('내용', '<input class="inp" id="qeContent" placeholder="예: 손 씻기·복장 규정">', 'full') + '</div>';
    } else {
      body = '<div class="fgrid">' +
        field('점검일', A.dateInput(A.today(), 'qeDate')) +
        field('구분', '<select class="inp" id="qePlace"><option>일일점검</option><option>주간점검</option><option>월간점검</option></select>') +
        '</div><div class="sec-t">점검 항목</div><div class="qc-checks">' +
        HY_ITEMS.map(function (c) {
          return '<div class="qc-check"><span>' + esc(c) + '</span><div class="seg">' +
            '<button type="button" class="on" data-hy="' + esc(c) + '" data-v="ok">적합</button>' +
            '<button type="button" data-hy="' + esc(c) + '" data-v="bad">부적합</button></div></div>';
        }).join('') + '</div>' +
        '<div class="sec-t">지적사항 · 조치</div><textarea class="inp" id="qeMemo" rows="3"></textarea>';
    }
    A.openSheet({
      title: kind === 'edu' ? '위생교육 기록' : '위생점검', body: body,
      footer: '<button class="btn ghost" data-x="c">취소</button><div class="spacer"></div><button class="btn primary" data-x="s">저장</button>',
      mount: function (box, sh) {
        box.querySelectorAll('[data-hy]').forEach(function (b) {
          b.onclick = function () {
            var c = b.getAttribute('data-hy');
            box.querySelectorAll('[data-hy="' + c + '"]').forEach(function (x) { x.classList.toggle('on', x === b); });
          };
        });
        box.querySelector('[data-x="c"]').onclick = sh.close;
        box.querySelector('[data-x="s"]').onclick = function () {
          var date = A.parseSmartDate(box.querySelector('#qeDate').value) || A.today();
          var ev, msg;
          if (kind === 'edu') {
            var subject = box.querySelector('#qeSubject').value.trim();
            if (!subject) { A.toast('교육명을 입력하세요.', 'err'); return; }
            ev = {
              thread: 'edu:' + date + ':' + subject, kind: 'edu', status: 'ok', date: date,
              payload: { subject: subject, target: box.querySelector('#qeTarget').value.trim(), hours: box.querySelector('#qeHours').value, content: box.querySelector('#qeContent').value.trim() },
              note: box.querySelector('#qeContent').value.trim()
            };
            msg = '교육 기록을 남겼습니다.';
          } else {
            var items = {}, bad = 0;
            box.querySelectorAll('[data-hy]').forEach(function (b) {
              if (!b.classList.contains('on')) return;
              items[b.getAttribute('data-hy')] = b.getAttribute('data-v');
              if (b.getAttribute('data-v') === 'bad') bad++;
            });
            var memo = box.querySelector('#qeMemo').value.trim();
            ev = {
              thread: 'hygiene:' + date + ':' + Date.now(), kind: 'hygiene', status: bad ? 'bad' : 'ok', date: date,
              payload: { place: box.querySelector('#qePlace').value, items: items, memo: memo }, note: memo
            };
            msg = '위생점검 저장 · ' + (bad ? '부적합 ' + bad + '항목' : '전 항목 적합');
          }
          QC.add(ev).then(function () { sh.close(); A.toast(msg, 'ok'); A.render(); },
            function (e) { A.toast((e && e.message) || '저장하지 못했습니다.', 'err', 6000); });
        };
      }
    });
  }

  /* ---------- 부적합 ---------- */
  function qcNc() {
    var list = QC.active('nc');
    var open = list.filter(function (e) { return e.status !== 'closed'; });
    var h = '<div class="toolbar" style="margin-top:2px"><div class="spacer"></div>' +
      '<span class="tiny muted">미처리 ' + open.length + ' · 전체 ' + list.length + '</span>' +
      '<button class="btn primary sm" data-act="qcNcNew">＋ 부적합 등록</button></div>';
    h += '<div class="card"><div class="card-b" style="padding-top:6px">' + evList('nc', list, {
      emptyTitle: '부적합 기록이 없습니다', empty: '문제가 생겼을 때 대상·내용·조치를 남겨 두세요.'
    }) + '</div></div>';
    h += '<p class="hint" style="margin-top:10px">부적합은 재고를 자동으로 줄이지 않습니다. 실제 재고를 고칠 때는 재고 화면의 로트 [작업]에서 사유와 함께 조정합니다.</p>';
    return h;
  }
  A.act('qcNcNew', function () { qcNcForm(); });
  function qcNcForm() {
    var lots = liveRawLots().slice(0, 300).map(function (l) {
      return '<option value="' + l.dbid + '">' + esc(l.n + ' · ' + (l.v || '') + ' · ' + A.dShort2(l.e)) + '</option>';
    }).join('');
    var body = '<div class="fgrid">' +
      field('대상 로트', '<select class="inp" id="qnLot"><option value="">(로트 없음 · 문서만)</option>' + lots + '</select>') +
      field('발생일', A.dateInput(A.today(), 'qnDate')) +
      field('유형', '<select class="inp" id="qnType"><option>원료 이상</option><option>이물</option><option>온도 이탈</option><option>표시사항</option><option>포장·파손</option><option>기타</option></select>') +
      field('심각도', '<select class="inp" id="qnLevel"><option>보통</option><option>중요</option><option>심각</option></select>') +
      field('내용', '<input class="inp" id="qnDetail" placeholder="예: 개봉 시 이물 발견">', 'full') +
      field('조치', '<input class="inp" id="qnAction" placeholder="예: 해당 박스 격리 후 반품">', 'full') +
      '</div>';
    A.openSheet({
      title: '부적합 등록', body: body,
      footer: '<button class="btn ghost" data-x="c">취소</button><div class="spacer"></div><button class="btn primary" data-x="s">등록</button>',
      mount: function (box, sh) {
        box.querySelector('[data-x="c"]').onclick = sh.close;
        box.querySelector('[data-x="s"]').onclick = function () {
          var detail = box.querySelector('#qnDetail').value.trim();
          if (!detail) { A.toast('내용을 입력하세요.', 'err'); return; }
          var lotId = box.querySelector('#qnLot').value;
          var lot = lotId ? A.lotById(Number(lotId)) : null;
          var date = A.parseSmartDate(box.querySelector('#qnDate').value) || A.today();
          QC.add({
            thread: 'nc:' + date + ':' + Date.now(), kind: 'nc', status: 'open', date: date,
            refLot: lotId ? Number(lotId) : null,
            payload: {
              target: lot ? lot.n : '문서', lotId: lotId ? Number(lotId) : null,
              type: box.querySelector('#qnType').value, level: box.querySelector('#qnLevel').value,
              detail: detail, action: box.querySelector('#qnAction').value.trim()
            }, note: detail
          }).then(function () { sh.close(); A.toast('부적합을 등록했습니다.', 'ok'); A.render(); },
            function (e) { A.toast((e && e.message) || '등록하지 못했습니다.', 'err', 6000); });
        };
      }
    });
  }

  /* ---------- 기준 · 문서 ---------- */
  function qcRule() {
    var rules = QC.rules();
    var th = QC.threads();
    var ruleEvents = [];
    Object.keys(th).forEach(function (t) {
      var x = th[t];
      if (x.active && x.active.kind === 'rule') ruleEvents.push(x.active);
    });
    var h = '<div class="toolbar" style="margin-top:2px">' +
      '<span class="tiny muted">관리기준서 ' + rules.length + '개 · 등록·개정 기록 ' + ruleEvents.length + '건</span>' +
      '<div class="spacer"></div>' +
      '<button class="btn primary sm" data-act="qcRuleNew">＋ 관리기준 등록 · 개정</button></div>';
    var cols = [
      { k: 'code', t: '기준코드', w: 100, html: function (r) { return '<span class="mono" style="font-size:11.5px">' + esc(r.code) + '</span>'; } },
      { k: 'name', t: '기준명', w: 220, html: function (r) { return '<span class="nm">' + esc(r.name) + '</span>'; } },
      { k: 'kind', t: '구분', w: 90, c: true, html: function (r) { return r.kind === 'ccp' ? 'CCP' : '온도·위생'; } },
      { k: 'min', t: '하한', w: 90, r: true, html: function (r) { return num(r.min) + (r.unit || ''); } },
      { k: 'max', t: '상한', w: 90, r: true, html: function (r) { return num(r.max) + (r.unit || ''); } },
      { k: 'cycle', t: '점검주기', w: 110 },
      { k: 'doc', t: '문서번호', w: 120 },
      { k: 'rev', t: '개정', w: 70, c: true }
    ];
    h += '<div class="card"><div class="card-b flush">' + A.tableHTML(cols, rules, { key: 'qcRule', sort: 'code', dir: 1 }) + '</div></div>';
    h += '<div class="card" style="margin-top:14px"><div class="card-h"><h2>등록 · 개정 기록</h2><span class="h-sub">개정 전 기준도 남습니다</span></div>' +
      '<div class="card-b" style="padding-top:6px">' +
      evList('rule', ruleEvents, { emptyTitle: '기준 등록 기록이 없습니다', empty: '내장 기본 기준은 참고값입니다. 회사 기준서로 등록해 두세요.' }) + '</div></div>';
    h += '<p class="hint" style="margin-top:10px">기준을 등록하면 온도·CCP 기록의 «기준 대비» 표시가 이 값으로 바뀝니다. 판정은 그대로 담당자가 합니다.</p>';
    return h;
  }
  A.act('qcRuleNew', function () { qcRuleForm(); });
  function qcRuleForm() {
    var body = '<div class="fgrid">' +
      field('기준코드', '<input class="inp" id="qrCode" placeholder="예: R-01">') +
      field('기준명', '<input class="inp" id="qrName" placeholder="예: 냉장 보관온도">') +
      field('구분', '<select class="inp" id="qrKind"><option value="temp">온도·위생</option><option value="ccp">CCP</option></select>') +
      field('단위', '<input class="inp" id="qrUnit" value="℃">') +
      field('하한', '<input class="inp r" id="qrMin" inputmode="decimal" value="0">') +
      field('상한', '<input class="inp r" id="qrMax" inputmode="decimal" value="0">') +
      field('점검주기', '<input class="inp" id="qrCycle" placeholder="예: 1일 2회">') +
      field('문서번호', '<input class="inp" id="qrDoc" placeholder="예: HACCP-01">') +
      field('개정번호', '<input class="inp" id="qrRev" value="1">') +
      field('적용일', A.dateInput(A.today(), 'qrFrom')) +
      field('개정 사유', '<input class="inp" id="qrWhy" placeholder="예: 2026년 기준서 개정">', 'full') + '</div>';
    A.openSheet({
      title: '관리기준 등록 · 개정', sub: '기존 코드는 개정으로 남습니다', body: body,
      footer: '<button class="btn ghost" data-x="c">취소</button><div class="spacer"></div><button class="btn primary" data-x="s">저장</button>',
      mount: function (box, sh) {
        box.querySelector('[data-x="c"]').onclick = sh.close;
        box.querySelector('[data-x="s"]').onclick = function () {
          var code = box.querySelector('#qrCode').value.trim();
          var name = box.querySelector('#qrName').value.trim();
          var mn = Number(box.querySelector('#qrMin').value || 0), mx = Number(box.querySelector('#qrMax').value || 0);
          if (!code || !name) { A.toast('기준코드와 기준명을 입력하세요.', 'err'); return; }
          if (mx && mn > mx) { A.toast('하한이 상한보다 큽니다. 기준을 확인하세요.', 'err'); return; }
          var th = QC.threads();
          var cur = th['rule:' + code] ? th['rule:' + code].active : null;
          QC.add({
            thread: 'rule:' + code, kind: 'rule', status: 'ok', prev: cur ? cur.id : null,
            date: A.parseSmartDate(box.querySelector('#qrFrom').value) || A.today(),
            payload: {
              code: code, name: name, kind: box.querySelector('#qrKind').value, unit: box.querySelector('#qrUnit').value.trim(),
              min: mn, max: mx, cycle: box.querySelector('#qrCycle').value.trim(),
              doc: box.querySelector('#qrDoc').value.trim(), rev: box.querySelector('#qrRev').value.trim() || '1'
            },
            note: box.querySelector('#qrWhy').value.trim()
          }).then(function () { sh.close(); A.toast('관리기준을 저장했습니다.', 'ok'); A.render(); },
            function (e) { A.toast((e && e.message) || '저장하지 못했습니다.', 'err', 6000); });
        };
      }
    });
  }

  /* ============================== 정정 · 취소 ============================== */
  function findEvent(id) {
    var hit = null;
    QC.rows.forEach(function (r) { if (Number(r.id) === Number(id)) hit = r; });
    return hit;
  }
  A.act('qcCorrect', function (v) {
    var e = findEvent(v);
    if (!e) { A.toast('기록을 찾을 수 없습니다. 새로고침해 주세요.', 'err'); return; }
    var body = '<div class="stat-line"><span>' + esc(A.dFull(e.date)) + '</span>' + statusBadge(e.status) +
      '<span>' + esc(evSummary(e)) + '</span></div>' +
      '<div class="sec-t">원래 기록</div>' +
      '<div class="qc-orig">' + esc(JSON.stringify(e.payload, null, 1)).replace(/\n/g, '<br>') + '</div>' +
      '<div class="fgrid" style="margin-top:12px">' +
      field('정정 후 판정', '<select class="inp" id="qcCJudge"><option value="ok"' + (e.status === 'ok' ? ' selected' : '') + '>적합</option>' +
        '<option value="hold"' + (e.status === 'hold' ? ' selected' : '') + '>보류</option>' +
        '<option value="bad"' + (e.status === 'bad' ? ' selected' : '') + '>부적합</option>' +
        '<option value="closed"' + (e.status === 'closed' ? ' selected' : '') + '>처리완료</option></select>') +
      field('정정 사유', '<input class="inp" id="qcCWhy" placeholder="예: 담당자 판정 오기">') +
      field('메모', '<input class="inp" id="qcCMemo" placeholder="바뀐 내용만 적어 주세요">', 'full') + '</div>' +
      '<p class="hint" style="margin:8px 0 0">정정은 원래 기록을 지우지 않고 새 줄로 남습니다(previous_id).</p>';
    A.openSheet({
      title: '기록 정정', sub: evSummary(e).slice(0, 40), body: body,
      footer: '<button class="btn ghost" data-x="c">닫기</button><div class="spacer"></div><button class="btn primary" data-x="s">정정 저장</button>',
      mount: function (box, sh) {
        box.querySelector('[data-x="c"]').onclick = sh.close;
        box.querySelector('[data-x="s"]').onclick = function () {
          var why = box.querySelector('#qcCWhy').value.trim();
          if (!why) { A.toast('정정 사유를 적어 주세요.', 'err'); return; }
          var p = {};
          for (var k in e.payload) if (e.payload.hasOwnProperty(k)) p[k] = e.payload[k];
          var memo = box.querySelector('#qcCMemo').value.trim();
          if (memo) p.memo = memo;
          p.correctedFrom = e.id;
          p.reason = why;
          QC.add({
            thread: e.thread, kind: e.kind, status: box.querySelector('#qcCJudge').value,
            prev: e.id, date: e.date, payload: p, refLot: e.refLot, refFp: e.refFp, note: why
          }).then(function () { sh.close(); A.toast('정정을 남겼습니다.', 'ok'); A.render(); },
            function (err) { A.toast((err && err.message) || '저장하지 못했습니다.', 'err', 6000); });
        };
      }
    });
  });
  A.act('qcVoid', function (v) {
    var e = findEvent(v);
    if (!e) return;
    var body = '<p style="font-size:13px;margin:2px 0 10px">' + esc(evSummary(e)) + ' 기록을 <b>취소</b>합니다. 원래 줄은 지워지지 않고 취소 줄이 더해집니다.</p>' +
      '<label class="field"><span>취소 사유</span><input class="inp" id="qcVWhy" placeholder="예: 다른 로트로 잘못 기록"></label>';
    A.openSheet({
      title: '기록 취소', size: 'narrow', body: body,
      footer: '<button class="btn ghost" data-x="c">닫기</button><div class="spacer"></div><button class="btn danger" data-x="s">취소 처리</button>',
      mount: function (box, sh) {
        box.querySelector('[data-x="c"]').onclick = sh.close;
        box.querySelector('[data-x="s"]').onclick = function () {
          var why = box.querySelector('#qcVWhy').value.trim();
          if (!why) { A.toast('취소 사유를 적어 주세요.', 'err'); return; }
          QC.add({
            thread: e.thread, kind: e.kind, status: 'void', prev: e.id, date: e.date,
            payload: e.payload, refLot: e.refLot, refFp: e.refFp, note: why
          }).then(function () { sh.close(); A.toast('취소 줄을 남겼습니다.', 'ok'); A.render(); },
            function (err) { A.toast((err && err.message) || '저장하지 못했습니다.', 'err', 6000); });
        };
      }
    });
  });
})();
