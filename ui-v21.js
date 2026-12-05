/* ============================================================================
   미르스타푸드 ERP v2.1 · 거래명세표(A4 2부) · 단가추이 · 소비기한 · CSV
   ----------------------------------------------------------------------------
   · core.js 의 ERP.stmt* · ERP.priceStats · ERP.csvQuote 를 그대로 쓴다.
   · 새 DB 표 없이 지금 있는 로트·전표만으로 돈다.
   ========================================================================== */
(function () {
  'use strict';
  var A = App, S = A.S;
  var esc = A.esc, nf = A.nf, won = A.won, kgv = A.kg, qty = A.qty;

  function field(label, inner, cls) {
    return '<label class="field ' + (cls || '') + '"><span>' + esc(label) + '</span>' + inner + '</label>';
  }
  function badge(t, k) { return '<span class="badge ' + (k || '') + '">' + esc(t) + '</span>'; }
  function kpi(l, v, s) {
    return '<div class="kpi"><div class="k-lbl"><i class="dot"></i>' + esc(l) + '</div>' +
      '<div class="k-val">' + v + '</div><div class="k-sub">' + esc(s || '') + '</div></div>';
  }
  function todayTag() { return A.today().replace(/-/g, ''); }

  /* ============================== CSV 내보내기 ============================== */
  /* rows: [[머리글...], [값...]] — 엑셀에서 바로 열리게 BOM + 수식 인젝션 방지 */
  A.csvDownload = function (rows, filename) {
    var cell = function (v) {
      var t = v === null || v === undefined ? '' : String(v);
      if (/^[=+\-@\t\r]/.test(t)) t = "'" + t;
      return '"' + t.replace(/"/g, '""') + '"';
    };
    var text = '\ufeff' + rows.map(function (r) { return r.map(cell).join(','); }).join('\r\n');
    try {
      var blob = new Blob([text], { type: 'text/csv;charset=utf-8;' });
      var a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = filename.replace(/[\\/:*?"<>|]/g, '_') + '.csv';
      document.body.appendChild(a); a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); if (a.parentNode) a.parentNode.removeChild(a); }, 800);
      A.toast('CSV로 내려받았습니다 — ' + a.download, 'ok');
    } catch (e) { A.toast('CSV를 만들지 못했습니다: ' + (e.message || ''), 'err'); }
    return true;
  };
  A.act('csv', function (v) {
    var f = A.CSVJOB[v];
    var j = (typeof f === 'function') ? f() : (A.csvJobsCurrent[v] ? A.csvJobsCurrent[v]() : null);
    if (!j || !j.rows || j.rows.length < 2) { A.toast('내보낼 줄이 없습니다.', 'err'); return; }
    A.csvDownload(j.rows, j.name);
  });
  A.CSVJOB = {};
  function csvBtn(job, label) {
    A.CSVJOB[job] = function () { return A.csvJobsCurrent[job]; };
    return '<button class="btn sm ghost" data-act="csv" data-v="' + job + '" title="엑셀에서 열리는 CSV">CSV</button>' + (label ? '' : '');
  }
  A.csvJobsCurrent = {};

  /* ============================== 공급자 정보 ============================== */
  /* v64 설정 키를 그대로 읽는다 — 예전에 저장한 상호·등록번호·직인 설정이 살아 있다 */
  var SUP_KEY = 'mirsfood.supplier.v1';
  var STAMP_DEFAULT = 'stamp.png';
  var SUP_DEFAULT = {
    name: '(주)미르스타푸드', bizNo: '212-86-12646', owner: '조욱',
    addr: '경기도 광주시 초월읍 무들로 84-11 (대쌍령리)',
    tel: '031-767-5517', fax: '070-4109-5522', email: '',
    biz: '도소매외', item: '식육가공외', project: '광주공장',
    bank: '국민은행 348301-04-270779 (주)미르스타푸드',
    stampOn: '1', stampUrl: STAMP_DEFAULT
  };
  function supInfo() {
    var o = {};
    try { o = JSON.parse(localStorage.getItem(SUP_KEY) || '{}') || {}; } catch (e) { o = {}; }
    var out = {}, k;
    for (k in SUP_DEFAULT) if (SUP_DEFAULT.hasOwnProperty(k)) out[k] = SUP_DEFAULT[k];
    for (k in o) {
      if (!SUP_DEFAULT.hasOwnProperty(k)) continue;
      var sv = String(o[k] === null || o[k] === undefined ? '' : o[k]);
      if (sv !== '') out[k] = sv;
    }
    return out;
  }
  A.supInfo = supInfo;
  A.act('supEdit', function () {
    var o = supInfo();
    var body = '<div class="fgrid">' +
      field('상호', '<input class="inp" id="supName" value="' + esc(o.name) + '">') +
      field('등록번호', '<input class="inp" id="supBizNo" value="' + esc(o.bizNo) + '">') +
      field('성명(대표)', '<input class="inp" id="supOwner" value="' + esc(o.owner) + '">') +
      field('사업장주소', '<input class="inp" id="supAddr" value="' + esc(o.addr) + '">') +
      field('업태', '<input class="inp" id="supBiz" value="' + esc(o.biz) + '">') +
      field('종목', '<input class="inp" id="supItem" value="' + esc(o.item) + '">') +
      field('전화번호', '<input class="inp" id="supTel" value="' + esc(o.tel) + '">') +
      field('팩스번호', '<input class="inp" id="supFax" value="' + esc(o.fax) + '">') +
      field('프로젝트/현장', '<input class="inp" id="supProject" value="' + esc(o.project) + '">') +
      field('입금 계좌', '<input class="inp" id="supBank" value="' + esc(o.bank) + '">') +
      '</div>' +
      '<label class="row" style="margin-top:12px;gap:8px"><input type="checkbox" id="supStamp"' + (o.stampOn === '0' ? '' : ' checked') + '> 성명 옆에 직인(stamp.png) 찍기</label>' +
      '<p class="hint" style="margin:10px 0 0">이 값은 공급자 칸에 그대로 찍힙니다. 거래명세표에만 쓰이고 저장 위치는 이 브라우저입니다.</p>';
    A.openSheet({
      title: '공급자 정보', sub: '거래명세표 공급자 칸', body: body,
      footer: '<button class="btn ghost" data-x="c">닫기</button><div class="spacer"></div><button class="btn primary" data-x="s">저장</button>',
      mount: function (box, sh) {
        box.querySelector('[data-x="c"]').onclick = sh.close;
        box.querySelector('[data-x="s"]').onclick = function () {
          var v = {};
          ['name:supName', 'bizNo:supBizNo', 'owner:supOwner', 'addr:supAddr', 'biz:supBiz', 'item:supItem',
            'tel:supTel', 'fax:supFax', 'project:supProject', 'bank:supBank'].forEach(function (p) {
            var q = p.split(':');
            v[q[0]] = box.querySelector('#' + q[1]).value.trim();
          });
          v.stampOn = box.querySelector('#supStamp').checked ? '1' : '0';
          v.stampUrl = STAMP_DEFAULT;
          try { localStorage.setItem(SUP_KEY, JSON.stringify(v)); } catch (e) { }
          sh.close(); A.toast('공급자 정보를 저장했습니다.', 'ok'); A.render();
        };
      }
    });
  });

  /* ============================== 거래명세표 ============================== */
  function stmtEsc(v) { return esc(v === null || v === undefined ? '' : v); }
  function dash(v) { var t = String(v === null || v === undefined ? '' : v).trim(); return t ? t : '-'; }
  function numCell(v, money) {
    var n = Number(v || 0);
    if (!n) return '';
    return money ? nf(n) : nf(n, 3).replace(/\.?0+$/, '');
  }
  /* 전표 하나 → 명세표 품목 줄 */
  function lineOfVoucher(v) {
    if (v.src === 'meat' && v.srcId) {
      var lg = null, i;
      for (i = 0; i < S.ST.logs.length; i++) if (Number(S.ST.logs[i].dbid) === Number(v.srcId)) { lg = S.ST.logs[i]; break; }
      if (lg) {
        return {
          name: lg.n, spec: (ERP.whName(lg.w) || '') + (lg.mt ? ' · ' + lg.mt : ''),
          qty: lg.k, unit: 'kg', price: lg.price, supply: lg.amt || Math.round(lg.k * (lg.price || 0)),
          vat: 0, note: A.cleanNote(lg.note)
        };
      }
    }
    if (v.src === 'fp' && v.srcId) {
      var g = null, j;
      for (j = 0; j < S.FP.fpLogs.length; j++) if (Number(S.FP.fpLogs[j].id) === Number(v.srcId)) { g = S.FP.fpLogs[j]; break; }
      if (g) {
        return {
          name: g.n, spec: g.spec || '', qty: g.q, unit: g.unit || '개',
          price: g.outp || g.inp || 0, supply: g.amt || Math.round(g.q * (g.outp || 0)),
          vat: v.vat || 0, note: A.cleanNote(g.note)
        };
      }
    }
    return {
      name: v.note || (v.t === 'purchase' ? '매입' : '매출'), spec: '', qty: 0, unit: '',
      price: 0, supply: v.supply, vat: v.vat, note: v.note || ''
    };
  }
  /* 같은 거래처 · 같은 날짜 · 같은 구분의 전표를 한 장으로 묶는다(다품목) */
  function stmtData(v, opt) {
    opt = opt || {};
    var group = opt.group !== false;
    var list = [v], i;
    if (group) {
      list = S.ACC.vouchers.filter(function (x) {
        return x.t === v.t && x.partner === v.partner && x.d === v.d;
      });
      if (!list.length) list = [v];
    }
    var lines = [], seen = {};
    list.forEach(function (x) {
      var l = lineOfVoucher(x);
      var key = [l.name, l.spec, l.price, l.unit].join('\u0001');
      if (seen[key]) {
        var t = seen[key];
        t.qty += Number(l.qty) || 0; t.supply += Number(l.supply) || 0; t.vat += Number(l.vat) || 0;
      } else { seen[key] = l; lines.push(l); }
    });
    var supply = 0, vat = 0;
    lines.forEach(function (l) { supply += Number(l.supply) || 0; vat += Number(l.vat) || 0; });
    var buyer = (ERP.partnerBuyer ? ERP.partnerBuyer(v.partner) : null) || {};
    return {
      id: v.id, vids: list.map(function (x) { return x.id; }),
      date: v.d, partner: v.partner, type: v.t, lines: lines,
      supply: Math.round(supply), vat: Math.round(vat), total: Math.round(supply + vat),
      buyer: buyer, printedAt: new Date().toLocaleString('ko-KR')
    };
  }

  function partHtml(tone, label, d, sup) {
    var buyer = d.buyer || {};
    var qtySum = 0;
    d.lines.forEach(function (l) { qtySum += Number(l.qty) || 0; });
    var stamp = (sup.stampOn !== '0')
      ? '<img class="stmt-stamp" src="' + stmtEsc(sup.stampUrl || STAMP_DEFAULT) + '" alt="직인" onerror="this.style.display=\'none\'">' : '';
    var h = [];
    h.push('<section class="stmt-part ' + tone + '">');
    h.push('<div class="sp-head"><div class="sp-title">거래명세표</div>' +
      '<div class="sp-keep">(' + stmtEsc(label) + ')</div>' +
      '<div class="sp-page">PAGE&nbsp;&nbsp;1 / 1</div></div>');
    h.push('<div class="sp-top"><div class="sp-left">' +
      '<div class="sp-line"><span class="k">프로젝트/현장</span><span class="v">' + stmtEsc(dash(sup.project)) + '</span></div>' +
      '<div class="sp-line"><span class="k">일 자</span><span class="v">' + stmtEsc(d.date || '') + '</span>' +
      '<span class="k sub">등록번호</span><span class="v">' + stmtEsc(dash(buyer.bizNo)) + '</span></div>' +
      '<div class="sp-line"><span class="k">거래처</span><span class="v grow"><b>' + stmtEsc(dash(buyer.name || d.partner)) + '</b>' +
      (buyer.owner ? ' / ' + stmtEsc(buyer.owner) : '') + '</span></div>' +
      '<div class="sp-line"><span class="k">주 소</span><span class="v grow">' + stmtEsc(dash(buyer.addr)) + '</span></div>' +
      '<div class="sp-line"><span class="k">전화번호</span><span class="v">' + stmtEsc(dash(buyer.tel)) + '</span>' +
      '<span class="k sub">팩스번호</span><span class="v">' + stmtEsc(dash(buyer.fax)) + '</span></div>' +
      '<div class="sp-sum"><span class="lab">합계금액</span><span class="amt">' + nf(d.total) + '</span></div>' +
      '</div><div class="sp-right"><div class="sp-sup">' +
      '<div class="k">등록번호</div><div class="v span3">' + stmtEsc(dash(sup.bizNo)) + '</div>' +
      '<div class="k">상 호</div><div class="v">' + stmtEsc(dash(sup.name)) + '</div>' +
      '<div class="k">성 명</div><div class="v own">' + stmtEsc(dash(sup.owner)) + stamp + '</div>' +
      '<div class="k">사업장주소</div><div class="v span3 addr">' + stmtEsc(dash(sup.addr)) + '</div>' +
      '<div class="k">업 태</div><div class="v">' + stmtEsc(dash(sup.biz)) + '</div>' +
      '<div class="k">종 목</div><div class="v">' + stmtEsc(dash(sup.item)) + '</div>' +
      '<div class="k">전화번호</div><div class="v">' + stmtEsc(dash(sup.tel)) + '</div>' +
      '<div class="k">팩스번호</div><div class="v">' + stmtEsc(dash(sup.fax)) + '</div>' +
      '</div></div></div>');
    h.push('<table class="sp-items"><colgroup><col style="width:7.5%"><col style="width:30%"><col style="width:12%">' +
      '<col style="width:9%"><col style="width:9.5%"><col style="width:13%"><col style="width:11%"><col style="width:8%">' +
      '</colgroup><thead><tr><th>월일</th><th>품목</th><th>규격</th><th>수량</th><th>단가</th>' +
      '<th>공급가액</th><th>세액</th><th>비고</th></tr></thead><tbody>');
    var mm = String(d.date || '').slice(5, 7) + '-' + String(d.date || '').slice(8, 10);
    var rowsHtml = d.lines.map(function (l) {
      return '<tr><td class="c">' + stmtEsc(mm) + '</td><td class="nm">' + stmtEsc(l.name || '') + '</td>' +
        '<td class="c">' + stmtEsc(l.spec || '') + '</td><td class="r">' + (l.qty > 0 ? stmtEsc(numCell(l.qty)) : '') + '</td>' +
        '<td class="r">' + (l.price ? nf(l.price) : '-') + '</td><td class="r">' + (l.supply ? nf(l.supply) : '') + '</td>' +
        '<td class="r">' + (l.vat ? nf(l.vat) : '') + '</td><td class="c">' + stmtEsc(l.note || '') + '</td></tr>';
    }).join('');
    h.push(rowsHtml);
    for (var p = d.lines.length; p < 8; p++) h.push('<tr class="blank"><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>');
    h.push('<tr class="qsum"><td colspan="3" class="c">수량총계</td><td class="r">' + (qtySum ? stmtEsc(numCell(qtySum)) : '') +
      '</td><td colspan="4"></td></tr></tbody></table>');
    h.push('<table class="sp-bottom"><colgroup><col style="width:14%"><col style="width:21%"><col style="width:12%"><col style="width:16%">' +
      '<col style="width:11%"><col style="width:12%"><col style="width:7%"><col style="width:7%"></colgroup>' +
      '<tr><td class="lb">전미수잔액</td><td colspan="2"></td><td class="lb">합 계</td><td class="num">' + (d.supply ? nf(d.supply) : '') + '</td>' +
      '<td class="num">' + (d.vat ? nf(d.vat) : '') + '</td><td colspan="2"></td></tr>' +
      '<tr><td class="lb">총합계</td><td class="num b">' + nf(d.total) + '</td><td class="lb">입금액</td><td></td>' +
      '<td class="lb">총미수잔액</td><td></td><td class="lb">인수자</td><td></td></tr></table>');
    h.push('<div class="sp-foot"><span>' + stmtEsc(sup.bank || '') + '</span>' +
      '<span>Print Date : ' + stmtEsc(d.printedAt || '') + '</span></div>');
    h.push('</section>');
    return h.join('');
  }

  var STMT_PAGE = [
    '@page{size:A4 portrait;margin:5mm}',
    '*{box-sizing:border-box}body{margin:0;background:#eef0f4;font-family:-apple-system,BlinkMacSystemFont,"Malgun Gothic","Noto Sans KR",sans-serif}',
    '.stmt-tools{position:sticky;top:0;display:flex;align-items:center;gap:8px;padding:10px 14px;background:#fff;border-bottom:1px solid #dde1e8;z-index:5}',
    '.stmt-tools b{font-size:13px}.stmt-tools span{font-size:11.5px;color:#6C6C70}',
    '.stmt-tools button{margin-left:auto;height:34px;padding:0 14px;border-radius:9px;border:1px solid #c9cfda;background:#fff;font-size:13px;font-weight:600;cursor:pointer}',
    '.stmt-tools button.p{background:#007AFF;border-color:#007AFF;color:#fff}',
    '@media print{body{background:#fff}.stmt-tools{display:none}.stmt-sheet{width:198mm;max-width:none;padding:0;margin:0;box-shadow:none}.stmt-part{height:141mm;min-height:0;page-break-inside:avoid;break-inside:avoid}.stmt-cut{height:3mm;margin:0}}'
  ].join('\n');
  var STMT_SHEET = [
    '.stmt-sheet{width:210mm;max-width:100%;background:#fff;padding:5mm 6mm;margin:10px auto;box-shadow:0 4px 18px rgba(0,0,0,.12)}',
    '.stmt-part{--sc:#c0392b;--sl:#e6b3ac;--sf:#fdf6f5;--sh:#f8d7d1;--zb:#fdeeeb;box-sizing:border-box;min-height:139mm;display:flex;flex-direction:column;font-size:10px;color:#1f2733;background:#fff;padding-top:2.6mm}',
    '.stmt-part.buy{--sc:#1f4e9c;--sl:#b3c6e2;--sf:#f6f9fe;--sh:#d6e3f7;--zb:#eef4fd}',
    '.sp-head{position:relative;text-align:center;padding:.6mm 0 2.4mm}',
    '.sp-title{font-size:20px;font-weight:800;letter-spacing:9px;color:var(--sc);line-height:1.15}',
    '.sp-keep{font-size:9px;font-weight:800;color:var(--sc);letter-spacing:.5px;margin-top:.6mm}',
    '.sp-page{position:absolute;right:0;top:1mm;font-size:8.6px;color:var(--sc);font-weight:700}',
    '.sp-top{display:flex;align-items:flex-start}',
    '.sp-left{width:52%;box-sizing:border-box;padding:1mm 4mm 0 1mm;display:flex;flex-direction:column;min-height:34mm}',
    '.sp-right{flex:1 1 auto;min-width:0}',
    '.sp-line{display:flex;align-items:baseline;gap:1.4mm;min-height:5.4mm}',
    '.sp-line .k{flex:0 0 auto;color:var(--sc);font-weight:800;font-size:9px;letter-spacing:-.2px}',
    '.sp-line .k:after{content:" :"}',
    '.sp-line .k.sub{margin-left:auto}',
    '.sp-line .v{flex:0 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:9.6px;color:#1f2733}',
    '.sp-line .v.grow{flex:1 1 auto}.sp-line .v b{font-weight:800}',
    '.sp-sum{display:flex;align-items:stretch;border:1px solid var(--sc);height:9mm;margin-top:auto}',
    '.sp-sum .lab{width:24%;display:flex;align-items:center;justify-content:center;font-weight:800;color:var(--sc);border-right:1px solid var(--sc);letter-spacing:2px;font-size:9.6px}',
    '.sp-sum .amt{flex:1 1 auto;display:flex;align-items:center;justify-content:flex-end;padding-right:4mm;font-size:19px;font-weight:800;font-variant-numeric:tabular-nums}',
    '.sp-sup{display:grid;grid-template-columns:13% 35% 13% 39%;gap:1px;background:var(--sl);border:1px solid var(--sc)}',
    '.sp-sup>div{background:#fff;padding:.55mm 1mm;font-size:9.2px;min-height:5.4mm;display:flex;align-items:center;min-width:0;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;line-height:1.3}',
    '.sp-sup>div.k{background:var(--sf);color:var(--sc);font-weight:800;font-size:8.6px;justify-content:center;padding:.55mm .4mm}',
    '.sp-sup>div.span3{grid-column:span 3}',
    '.sp-sup>div.addr{white-space:normal;line-height:1.35;max-height:11mm;font-size:9px}',
    '.sp-sup>div.own{font-weight:800;color:#22303f;font-size:9.8px;gap:1.8mm;overflow:hidden}',
    '.stmt-stamp{width:8.6mm;height:8.6mm;object-fit:contain;opacity:.92;flex:0 0 auto}',
    'table.sp-items{width:100%;height:100%;flex:1 1 auto;border-collapse:collapse;table-layout:fixed;border:1px solid var(--sc);margin-top:1.6mm}',
    'table.sp-items th{background:var(--sh);color:var(--sc);font-weight:800;font-size:8.6px;border:1px solid var(--sl);padding:.7mm .5mm;text-align:center;height:4.8mm}',
    'table.sp-items td{border:1px solid var(--sl);padding:.55mm 1mm;font-size:9.2px;height:4.4mm;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;vertical-align:middle;background:#fff}',
    'table.sp-items tbody tr:nth-child(even) td{background:var(--zb)}',
    'table.sp-items td.r{text-align:right;font-variant-numeric:tabular-nums}',
    'table.sp-items td.c{text-align:center}table.sp-items td.nm{font-weight:700}',
    'table.sp-items tr.blank td{color:transparent}',
    'table.sp-items tr.qsum td{font-weight:800;background:var(--sh);color:var(--sc)}',
    'table.sp-bottom{width:100%;border-collapse:collapse;table-layout:fixed;border:1px solid var(--sc);border-top:0}',
    'table.sp-bottom td{border:1px solid var(--sl);padding:.55mm 1.4mm;font-size:9.2px;height:5.4mm;vertical-align:middle}',
    'table.sp-bottom td.lb{text-align:center;background:var(--sf);color:var(--sc);font-weight:800}',
    'table.sp-bottom td.num{text-align:right;font-variant-numeric:tabular-nums}',
    'table.sp-bottom td.num.b{font-weight:800;font-size:10.5px}',
    '.sp-foot{display:flex;justify-content:space-between;gap:4mm;margin-top:1.6mm;padding-top:1mm;border-top:1px solid var(--sc);font-size:8.8px;color:var(--sc);font-weight:700}',
    '.stmt-cut{height:4mm;margin:1.6mm 0;border-top:1px dotted #aeb9c7}'
  ].join('\n');
  var STMT_CSS = STMT_PAGE + '\n' + STMT_SHEET;
  function ensureStmtCss() {
    if (document.getElementById('stmtCss')) return;
    var s = document.createElement('style');
    s.id = 'stmtCss';
    s.textContent = STMT_SHEET;
    document.head.appendChild(s);
  }

  function openStmtPrint(d, opt) {
    opt = opt || {};
    var sup = supInfo();
    try { sup.stampUrl = new URL(sup.stampUrl || STAMP_DEFAULT, location.href).href; } catch (e) { }
    var title = (d.partner || '거래처') + '_' + String(d.date || '').replace(/-/g, '') + '_거래명세표';
    var body = partHtml('sup', '공급자 보관용', d, sup) +
      '<div class="stmt-cut"></div>' +
      partHtml('buy', '공급 받는자 보관용', d, sup);
    var html = '<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">' +
      '<meta name="viewport" content="width=device-width, initial-scale=1">' +
      '<title>' + esc(title) + '</title><style>' + STMT_CSS + '</style></head><body>' +
      '<div class="stmt-tools"><b>거래명세표</b><span>' + esc(d.partner || '') + ' · ' + esc(d.date || '') + ' · ' +
      d.lines.length + '개 품목 · 합계 ' + won(d.total) + ' · A4 한 장에 2부</span>' +
      '<button onclick="window.print()" class="p">인쇄 · PDF 저장</button>' +
      '<button onclick="window.close()" style="margin-left:6px">닫기</button></div>' +
      '<div class="stmt-sheet">' + body + '</div>' +
      '<script>window.addEventListener("load",function(){setTimeout(function(){try{window.focus();window.print()}catch(e){}},350)})<\/script>' +
      '</body></html>';
    var w = window.open('', '_blank');
    if (!w) { A.toast('팝업이 막혀 있습니다. 주소창 오른쪽의 팝업 허용을 눌러 주세요.', 'err', 6000); return; }
    try {
      w.document.open(); w.document.write(html); w.document.close();
    } catch (e) { A.toast('명세표 창을 열지 못했습니다: ' + (e.message || ''), 'err'); }
    return w;
  }

  /* 명세표 미리보기 시트 (화면에서 먼저 확인하고 인쇄) */
  function openStmtSheet(v) {
    var d = stmtData(v);
    ensureStmtCss();
    var buyer = d.buyer || {};
    var sup = supInfo();
    var body = '<div class="stat-line"><span>거래처 <b>' + esc(d.partner) + '</b></span><span>일자 <b>' + esc(d.date) + '</b></span>' +
      '<span>' + (d.type === 'purchase' ? '매입' : '매출') + ' 전표 <b>' + d.vids.length + '건</b></span>' +
      '<span>합계 <b>' + won(d.total) + '</b></span></div>' +
      '<div class="stmt-mini" id="stmtMini">' + partHtml('sup', '공급자 보관용', d, sup) + '</div>' +
      '<p class="hint" style="margin:8px 0 0">A4 한 장에 [공급자 보관용]·[공급 받는자 보관용] 2부가 함께 인쇄됩니다. ' +
      '품목이 여러 줄이면 같은 거래처·같은 날짜 전표를 한 장으로 묶습니다.</p>';
    A.openSheet({
      title: '거래명세표', sub: d.partner + ' · ' + d.date, size: 'wide', body: body,
      footer: '<button class="btn ghost" data-x="c">닫기</button>' +
        '<div class="spacer"></div>' +
        '<button class="btn" data-x="sup">공급자 정보</button>' +
        '<button class="btn primary" data-x="p">인쇄 · PDF</button>',
      mount: function (box, sh) {
        box.querySelector('[data-x="c"]').onclick = sh.close;
        box.querySelector('[data-x="sup"]').onclick = function () { A.ACTS['supEdit'] && A.ACTS['supEdit'](); };
        box.querySelector('[data-x="p"]').onclick = function () { openStmtPrint(d); };
      }
    });
  }
  A.stmt = { open: openStmtSheet, data: stmtData, print: openStmtPrint };
  A.act('stmtVoucher', function (v) {
    var id = Number(v);
    var vv = S.ACC.vouchers.filter(function (x) { return x.id === id; })[0];
    if (!vv) { A.toast('전표를 찾을 수 없습니다. 새로고침해 주세요.', 'err'); return; }
    openStmtSheet(vv);
  });

  /* ============================== 단가추이 ============================== */
  /* 입고 로트 단가(tx_logs type=in, 단가>0)만 쓴다 — 매입 전표와 같은 원천 */
  function normName(v) {
    var t = String(v === null || v === undefined ? '' : v);
    try { t = t.normalize('NFKC'); } catch (e) { }
    return t.replace(/\s+/g, ' ').trim();
  }
  function priceRows() {
    var by = {}, order = [], i, e;
    for (i = 0; i < S.ST.logs.length; i++) {
      e = S.ST.logs[i];
      if (e.t !== 'in' || !(Number(e.price) > 0)) continue;
      var key = normName(e.n);
      if (!key) continue;
      if (!by[key]) { by[key] = { n: String(e.n || '').trim(), logs: [] }; order.push(key); }
      by[key].logs.push(e);
    }
    var list = order.map(function (k) {
      var g = by[k], logs = g.logs.slice().sort(function (a, b) {
        if (a.d !== b.d) return a.d < b.d ? -1 : 1;
        return Number(a.dbid) - Number(b.dbid);
      });
      var sum = 0, kgSum = 0, min = Infinity, max = -Infinity, vendors = {};
      logs.forEach(function (x) {
        var p = Number(x.price), k2 = Number(x.k || 0);
        sum += p * k2; kgSum += k2;
        if (p < min) min = p; if (p > max) max = p;
        if (!vendors[x.v]) vendors[x.v] = { v: x.v || '(업체 없음)', logs: [] };
        vendors[x.v].logs.push(x);
      });
      var last = logs[logs.length - 1], prev = logs.length > 1 ? logs[logs.length - 2] : null;
      var vlist = Object.keys(vendors).map(function (vk) {
        var vs = vendors[vk].logs, l2 = vs[vs.length - 1], s2 = 0, k3 = 0;
        vs.forEach(function (x) { s2 += Number(x.price) * Number(x.k || 0); k3 += Number(x.k || 0); });
        return { v: vendors[vk].v, last: Number(l2.price), d: l2.d, avg: k3 > 0 ? Math.round(s2 / k3) : 0, cnt: vs.length };
      }).sort(function (a, b) { return b.last - a.last; });
      var months = {};
      logs.forEach(function (x) {
        var ym = String(x.d || '').slice(0, 7);
        if (!ym) return;
        if (!months[ym]) months[ym] = { ym: ym, v: 0, k: 0 };
        months[ym].v += Number(x.price) * Number(x.k || 0);
        months[ym].k += Number(x.k || 0);
      });
      var series = Object.keys(months).sort().map(function (ym) {
        var m = months[ym];
        return { ym: ym, p: m.k > 0 ? Math.round(m.v / m.k) : 0, k: Math.round(m.k * 100) / 100 };
      }).filter(function (p) { return p.p > 0; });
      var lastP = Number(last.price), prevP = prev ? Number(prev.price) : 0;
      return {
        n: g.n || k, cnt: logs.length, kg: Math.round(kgSum * 100) / 100,
        last: lastP, lastD: last.d, lastV: last.v || '',
        prev: prevP, prevD: prev ? prev.d : '',
        avg: kgSum > 0 ? Math.round(sum / kgSum) : (logs.length ? Math.round(sum / logs.length) : 0),
        min: isFinite(min) ? Math.round(min) : 0, max: isFinite(max) ? Math.round(max) : 0,
        pct: prevP > 0 ? Math.round((lastP - prevP) / prevP * 1000) / 10 : 0,
        vendors: vlist, series: series, logs: logs.slice().reverse()
      };
    });
    list.sort(function (a, b) { return a.n.localeCompare(b.n, 'ko'); });
    return list;
  }

  function chartSvg(series, opt) {
    opt = opt || {};
    if (!series || !series.length) return '<div class="empty" style="padding:20px">표시할 단가 이력이 없습니다.</div>';
    var W = 640, H = 220, L = 54, R = 14, T = 14, B = 30;
    var pts = series.slice(-24);
    var ys = pts.map(function (p) { return p.p; });
    var min = Math.min.apply(null, ys), max = Math.max.apply(null, ys);
    if (min === max) { min = Math.max(0, min - 100); max = max + 100; }
    var pad = (max - min) * 0.12; min = Math.max(0, min - pad); max = max + pad;
    var xw = (W - L - R) / Math.max(1, pts.length - 1);
    var y = function (v) { return T + (H - T - B) * (1 - (v - min) / (max - min)); };
    var x = function (i) { return L + xw * i; };
    var line = pts.map(function (p, i) { return (i ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(p.p).toFixed(1); }).join(' ');
    var area = line + ' L' + x(pts.length - 1).toFixed(1) + ' ' + y(min).toFixed(1) + ' L' + x(0).toFixed(1) + ' ' + y(min).toFixed(1) + ' Z';
    var grid = '';
    for (var g = 0; g <= 4; g++) {
      var v = min + (max - min) * g / 4, yy = y(v);
      grid += '<line x1="' + L + '" y1="' + yy.toFixed(1) + '" x2="' + (W - R) + '" y2="' + yy.toFixed(1) + '" stroke="#E6E7EC" stroke-width="1"/>' +
        '<text x="' + (L - 6) + '" y="' + (yy + 3.5).toFixed(1) + '" text-anchor="end" font-size="9.5" fill="#8E8E93">' + nf(Math.round(v)) + '</text>';
    }
    var dots = '', labels = '';
    pts.forEach(function (p, i) {
      dots += '<circle cx="' + x(i).toFixed(1) + '" cy="' + y(p.p).toFixed(1) + '" r="3.2" fill="#007AFF"><title>' + esc(p.ym) + ' · ' + nf(p.p) + '원/kg · ' + nf(p.k, 1) + 'kg</title></circle>';
      if (i === 0 || i === pts.length - 1 || i % Math.ceil(pts.length / 6) === 0) {
        labels += '<text x="' + x(i).toFixed(1) + '" y="' + (H - 10) + '" text-anchor="middle" font-size="9.5" fill="#8E8E93">' + esc(p.ym.slice(2)) + '</text>';
      }
    });
    return '<div class="chart-wrap"><svg viewBox="0 0 ' + W + ' ' + H + '" class="chart-svg" role="img" aria-label="' + esc(opt.title || '단가 추이') + '">' +
      '<defs><linearGradient id="pgrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="rgba(0,122,255,.22)"/><stop offset="1" stop-color="rgba(0,122,255,0)"/></linearGradient></defs>' +
      grid + '<path d="' + area + '" fill="url(#pgrad)"/><path d="' + line + '" fill="none" stroke="#007AFF" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>' +
      dots + labels + '</svg></div>';
  }

  function vendorCompare(row) {
    var best = row.vendors.length ? row.vendors[row.vendors.length - 1].last : 0;
    var h = '<div class="sec-t">거래처별 단가 비교</div>';
    if (!row.vendors.length) return h + '<p class="hint">업체가 적힌 입고가 없습니다.</p>';
    h += '<div class="tbl-wrap"><table class="tbl"><thead><tr><th>업체</th><th class="r">최근 단가</th><th class="r">최근 입고일</th>' +
      '<th class="r">평균 단가</th><th class="r">횟수</th><th class="r">최저 대비</th></tr></thead><tbody>';
    row.vendors.forEach(function (v) {
      var diff = best > 0 ? Math.round((v.last - best) / best * 1000) / 10 : 0;
      h += '<tr class="data"><td>' + esc(v.v) + '</td><td class="r"><b>' + nf(v.last) + '</b></td>' +
        '<td class="r">' + A.dShort2(v.d) + '</td><td class="r">' + nf(v.avg) + '</td>' +
        '<td class="r">' + v.cnt + '</td><td class="r">' + (diff ? (diff > 0 ? '+' : '') + diff + '%' : '최저') + '</td></tr>';
    });
    return h + '</tbody></table></div>';
  }

  function priceSheet(name) {
    var rows = priceRows().filter(function (r) { return r.n === name; });
    if (!rows.length) { A.toast('단가 이력이 없습니다.', 'err'); return; }
    var r = rows[0];
    var body = '<div class="stat-line"><span>최근 <b>' + nf(r.last) + '원/kg</b> (' + A.dShort2(r.lastD) + ')</span>' +
      '<span>직전 <b>' + (r.prev ? nf(r.prev) + '원/kg' : '-') + '</b></span>' +
      '<span>변동 <b style="color:' + (r.pct > 0 ? 'var(--red)' : (r.pct < 0 ? 'var(--green)' : 'inherit')) + '">' +
      (r.pct ? (r.pct > 0 ? '+' : '') + r.pct + '%' : '—') + '</b></span>' +
      '<span>평균 <b>' + nf(r.avg) + '</b></span><span>최저 <b>' + nf(r.min) + '</b></span><span>최고 <b>' + nf(r.max) + '</b></span>' +
      '<span>입고 <b>' + r.cnt + '회</b> · ' + kgv(r.kg) + '</span></div>' +
      chartSvg(r.series, { title: name + ' 단가 추이' }) +
      '<p class="hint" style="margin:6px 0 0">월 단가는 그 달 입고 중량으로 가중평균한 값입니다(원/kg, 부가세 제외).</p>' +
      vendorCompare(r);
    A.openSheet({
      title: name, sub: '단가 추이 · 거래처 비교', size: 'wide', body: body,
      footer: '<button class="btn ghost" data-x="c">닫기</button><div class="spacer"></div>' +
        '<button class="btn" data-x="csv">CSV</button>',
      mount: function (box, sh) {
        box.querySelector('[data-x="c"]').onclick = sh.close;
        box.querySelector('[data-x="csv"]').onclick = function () {
          var out = [['월', '가중평균 단가(원/kg)', '중량(kg)']];
          r.series.forEach(function (p) { out.push([p.ym, p.p, p.k]); });
          A.csvDownload(out, name + '_단가추이_' + todayTag());
        };
      }
    });
  }
  A.act('priceOpen', function (v) { priceSheet(v); });

  A.VIEWS.price = function () {
    var F = S.prf = S.prf || { q: '', sort: 'pct' };
    var all = priceRows();
    var list = all.filter(function (r) {
      if (!F.q) return true;
      return ERP.textHit(r.n + ' ' + r.lastV, F.q);
    });
    var up = all.filter(function (r) { return r.pct > 0; }).length;
    var down = all.filter(function (r) { return r.pct < 0; }).length;
    var topUp = all.slice().sort(function (a, b) { return b.pct - a.pct; })[0];
    var topDn = all.slice().sort(function (a, b) { return a.pct - b.pct; })[0];

    var h = '<div class="toolbar">' +
      '<div class="search"><input type="text" id="prQ" value="' + esc(F.q) + '" placeholder="품목 · 업체 (초성 ㄱㄹ)"></div>' +
      '<div class="chips">' + [['pct', '변동률 순'], ['n', '이름 순'], ['last', '최근가 순'], ['cnt', '입고 횟수 순']].map(function (x) {
        return '<button class="chip soft' + (F.sort === x[0] ? ' on' : '') + '" data-act="prSort" data-v="' + x[0] + '">' + x[1] + '</button>';
      }).join('') + '</div>' +
      '<div class="spacer"></div>' + csvBtn('price') +
      '<span class="tiny muted">입고 로트 단가 기준 · ' + all.length + '품목</span></div>';

    h += '<div class="kpis k4" style="margin-bottom:12px">' +
      kpi('단가가 오른 품목', up + '개', '직전 입고가보다 높음') +
      kpi('단가가 내린 품목', down + '개', '직전 입고가보다 낮음') +
      kpi('가장 많이 오른 품목', topUp && topUp.pct > 0 ? (topUp.pct > 0 ? '+' : '') + topUp.pct + '%' : '—', topUp ? topUp.n : '') +
      kpi('가장 많이 내린 품목', topDn && topDn.pct < 0 ? topDn.pct + '%' : '—', topDn && topDn.pct < 0 ? topDn.n : '') + '</div>';

    var sortFn = {
      pct: function (a, b) { return Math.abs(b.pct) - Math.abs(a.pct); },
      n: function (a, b) { return a.n.localeCompare(b.n, 'ko'); },
      last: function (a, b) { return b.last - a.last; },
      cnt: function (a, b) { return b.cnt - a.cnt; }
    }[F.sort] || null;
    if (sortFn) list = list.slice().sort(sortFn);

    if (A.isMobile()) {
      h += '<div class="mlist">';
      if (!list.length) h += '<div class="empty"><b>단가 이력이 없습니다</b>단가를 넣고 입고를 저장하면 쌓입니다.</div>';
      list.slice(0, 80).forEach(function (r) {
        h += '<div class="mcard" data-act="priceOpen" data-v="' + esc(r.n) + '">' +
          '<div class="mc-h"><span class="mc-n">' + esc(r.n) + '</span><span class="mc-r">' + nf(r.last) + '원</span></div>' +
          '<div class="mc-m"><span>평균 ' + nf(r.avg) + '</span><span>최저 ' + nf(r.min) + '</span><span>최고 ' + nf(r.max) + '</span></div>' +
          '<div class="mc-m">' + badge(r.pct > 0 ? '+' + r.pct + '%' : (r.pct < 0 ? r.pct + '%' : '변동 없음'), r.pct > 0 ? 'red' : (r.pct < 0 ? 'green' : '')) +
          '<span>' + A.dShort2(r.lastD) + '</span><span>' + r.cnt + '회</span></div></div>';
      });
      h += '</div>';
      return h;
    }
    var cols = [
      { k: 'n', t: '품목', w: 220, html: function (r) { return '<span class="nm">' + esc(r.n) + '</span>' + (r.lastV ? '<div class="sub">' + esc(r.lastV) + '</div>' : ''); } },
      { k: 'last', t: '최근 단가', w: 110, r: true, html: function (r) { return '<b>' + nf(r.last) + '</b>'; } },
      { k: 'prev', t: '직전 단가', w: 110, r: true, html: function (r) { return r.prev ? nf(r.prev) : '-'; } },
      { k: 'pct', t: '변동률', w: 90, r: true, html: function (r) { return r.pct ? badge((r.pct > 0 ? '+' : '') + r.pct + '%', r.pct > 0 ? 'red' : 'green') : '<span class="muted">—</span>'; } },
      { k: 'avg', t: '평균', w: 100, r: true, html: function (r) { return nf(r.avg); } },
      { k: 'min', t: '최저', w: 100, r: true, html: function (r) { return nf(r.min); } },
      { k: 'max', t: '최고', w: 100, r: true, html: function (r) { return nf(r.max); } },
      { k: 'cnt', t: '입고 횟수', w: 86, r: true },
      { k: 'lastD', t: '최근 입고', w: 100, r: true, html: function (r) { return A.dShort2(r.lastD); } },
      { k: 'x', t: '', w: 84, c: true, sort: false, html: function (r) { return '<button class="btn sm" data-act="priceOpen" data-v="' + esc(r.n) + '">그래프</button>'; } }
    ];
    h += '<div class="card"><div class="card-b flush">' + A.tableHTML(cols, list, {
      key: 'price', emptyTitle: '단가 이력이 없습니다', empty: '입고에 단가를 넣으면 품목별 추이가 쌓입니다.',
      onRow: function (r) { priceSheet(r.n); }
    }) + '</div></div>' +
      '<p class="hint" style="margin-top:8px">단가는 입고 로트의 매입단가(원/kg, 부가세 제외)를 그 달 중량으로 가중평균한 값입니다. ' +
      '그래프를 누르면 월별 추이와 거래처별 최근 단가를 한 화면에서 비교합니다.</p>';

    A.csvJobsCurrent.price = function () {
      var out = [['품목', '최근 단가', '최근 입고일', '직전 단가', '변동률(%)', '평균', '최저', '최고', '입고 횟수', '누적 중량(kg)']];
      list.forEach(function (r) { out.push([r.n, r.last, r.lastD, r.prev, r.pct, r.avg, r.min, r.max, r.cnt, r.kg]); });
      return { rows: out, name: '단가추이_' + todayTag() };
    };
    return h;
  };
  A.VIEWS['price:bind'] = function (host) {
    var q = host.querySelector('#prQ');
    if (q) q.addEventListener('input', function () {
      S.prf.q = q.value; clearTimeout(q._t);
      q._t = setTimeout(function () { A.render(); var n = A.$('prQ'); if (n) { n.focus(); n.setSelectionRange(n.value.length, n.value.length); } }, 240);
    });
  };
  A.act('prSort', function (v) { S.prf.sort = v; A.render(); });

  /* ============================== 소비기한 ============================== */
  function expiryRows() {
    var t = A.today(), out = [];
    S.ST.lots.forEach(function (l) {
      var q = l.fq + l.cq;
      if (q <= 0.004) return;
      var d = l.e ? A.daysBetween(l.e, t) : null;
      out.push({
        kind: 'raw', catn: '원료육', id: l.dbid, n: l.n, lot: 'L-' + l.dbid, q: q, unit: 'kg',
        e: l.e || '', d: d, wh: (l.fq > 0.004 ? '냉동' : '냉장'), sup: l.v || '', price: l.price || 0
      });
    });
    S.FP.fpLots.forEach(function (l) {
      if (l.qty <= 0.0005) return;
      var d = l.e ? A.daysBetween(l.e, t) : null;
      var whk = 'R';
      try { whk = ERP.uniWhOfMemo(l.memo) || 'R'; } catch (e) { whk = 'R'; }
      out.push({
        kind: 'fp', catn: ({ fg: '완제품', mat: '부재료', sub: '부자재' })[A.fpGroupOfCode(l.code, l.cat)] || '완제품',
        id: l.id, n: l.n, lot: l.lot || '', q: l.qty, unit: l.unit || '개',
        e: l.e || '', d: d, wh: (ERP.UNI_WH_NAME && ERP.UNI_WH_NAME[whk]) || '창고', sup: l.sup || '', price: l.inp || 0
      });
    });
    out.sort(function (a, b) {
      var ad = a.d === null ? 99999 : a.d, bd = b.d === null ? 99999 : b.d;
      return ad - bd;
    });
    return out;
  }
  function expState(r) {
    if (!r.e) return { k: 'none', t: '미등록' };
    if (r.d === null) return { k: 'none', t: '미등록' };
    if (r.d < 0) return { k: 'over', t: Math.abs(r.d) + '일 경과' };
    if (r.d <= 7) return { k: 'd7', t: 'D-' + r.d };
    if (r.d <= 30) return { k: 'd30', t: 'D-' + r.d };
    return { k: 'ok', t: 'D-' + r.d };
  }
  A.VIEWS.expiry = function (q) {
    var tab = q || 'all';
    var F = S.exf = S.exf || { q: '' };
    if (q && q !== tab) tab = q;
    var all = expiryRows();
    var past = all.filter(function (r) { return r.d !== null && r.d < 0; });
    var d7 = all.filter(function (r) { return r.d !== null && r.d >= 0 && r.d <= 7; });
    var d30 = all.filter(function (r) { return r.d !== null && r.d > 7 && r.d <= 30; });
    var none = all.filter(function (r) { return r.d === null; });
    var list = {
      all: all,
      over: past, d7: d7, d30: d30, none: none
    }[tab] || all;
    list = list.filter(function (r) { return !F.q || ERP.textHit(r.n + ' ' + r.lot + ' ' + r.sup, F.q); });
    list = list.filter(function (r) {
      var st = expState(r);
      var sl = st.k === 'over' ? '경과' : (st.k === 'd7' ? 'D-7 이내' : (st.k === 'd30' ? 'D-30 이내' : (st.k === 'none' ? '미등록' : '정상')));
      return A.fMatch(F.fl, { n: r.n, cat: r.catn || (r.kind === 'raw' ? '원료육' : '완제품'), wh: r.wh, v: r.sup, status: sl });
    });
    if (tab === 'all') list = list.slice(0, 600);

    var h = '<div class="toolbar"><div class="seg">' +
      [['over', '경과 ' + past.length], ['d7', 'D-7 ' + d7.length], ['d30', 'D-30 ' + d30.length], ['none', '미등록 ' + none.length], ['all', '전체']].map(function (x) {
        return '<button type="button" class="' + (tab === x[0] ? 'on' : '') + '" data-act="expTab" data-v="' + x[0] + '">' + x[1] + '</button>';
      }).join('') + '</div>' +
      '<div class="search"><input type="text" id="exQ" value="' + esc(F.q) + '" placeholder="품목 · 업체 (초성 ㄱㄹ)"></div>' +
      A.fBar('expiry') +
      '<div class="spacer"></div>' + csvBtn('expiry') +
      '<span class="tiny muted">소비기한 있는 로트만 D-day 순</span></div>';

    function qsum(rows) {
      var rq = 0, fq = 0;
      rows.forEach(function (r) { if (r.kind === 'raw') rq += r.q; else fq += r.q; });
      return { raw: rq, fp: fq };
    }
    var ps = qsum(past), s7 = qsum(d7), s30 = qsum(d30);
    h += '<div class="kpis k4" style="margin-bottom:12px">' +
      kpi('경과', past.length + '로트', kgv(ps.raw) + (ps.fp ? ' · ' + nf(ps.fp, 0) + '개' : '')) +
      kpi('D-7 이내', d7.length + '로트', kgv(s7.raw) + (s7.fp ? ' · ' + nf(s7.fp, 0) + '개' : '')) +
      kpi('D-30 이내', d30.length + '로트', kgv(s30.raw) + (s30.fp ? ' · ' + nf(s30.fp, 0) + '개' : '')) +
      kpi('기한 미등록', none.length + '로트', '기한을 채우면 경고가 정확해집니다') + '</div>';

    if (A.isMobile()) {
      h += '<div class="mlist">';
      if (!list.length) h += '<div class="empty"><b>해당하는 로트가 없습니다</b>다른 탭을 눌러 보세요.</div>';
      list.forEach(function (r) {
        var st = expState(r);
        h += '<div class="mcard" data-act="expOpen" data-v="' + r.kind + ':' + r.id + '">' +
          '<div class="mc-h"><span class="mc-n">' + esc(r.n) + '</span><span class="mc-r">' + (r.kind === 'raw' ? kgv(r.q) : qty(r.q, r.unit)) + '</span></div>' +
          '<div class="mc-m"><span>' + badge(st.t, st.k === 'over' ? 'red' : (st.k === 'd7' ? 'red' : (st.k === 'd30' ? 'orange' : (st.k === 'none' ? 'purple' : '')))) + '</span>' +
          '<span>' + esc(r.wh) + '</span><span>' + A.dShort2(r.e) + '</span></div>' +
          '<div class="mc-m"><span>' + esc(r.sup || r.lot || '') + '</span></div></div>';
      });
      h += '</div>';
      return h;
    }
    var cols = [
      { k: 'catn', t: '분류', w: 82, c: true, html: function (r) { return esc(r.catn || (r.kind === 'raw' ? '원료육' : '완제품')); } },
      { k: 'n', t: '품목', w: 230, html: function (r) { return '<span class="nm">' + esc(r.n) + '</span>' + (r.lot ? '<div class="sub">' + esc(r.lot) + '</div>' : ''); } },
      { k: 'wh', t: '보관', w: 80, c: true },
      { k: 'q', t: '재고', w: 110, r: true, html: function (r) { return r.kind === 'raw' ? kgv(r.q) : qty(r.q, r.unit); } },
      { k: 'e', t: '소비기한', w: 110, r: true, html: function (r) { return r.e ? A.dShort2(r.e) : '<span class="muted">미등록</span>'; } },
      { k: 'd', t: '남은 기한', w: 120, r: true, html: function (r) {
        var st = expState(r);
        var k2 = st.k === 'over' || st.k === 'd7' ? 'red' : (st.k === 'd30' ? 'orange' : (st.k === 'none' ? 'purple' : ''));
        return st.k === 'ok' ? '<span class="muted">' + st.t + '</span>' : badge(st.t, k2);
      } },
      { k: 'sup', t: '업체', w: 160 },
      { k: 'x', t: '', w: 150, c: true, sort: false, html: function (r) {
        return '<button class="btn sm" data-act="expOpen" data-v="' + r.kind + ':' + r.id + '">로트</button>' +
          ' <button class="btn sm ghost" data-act="expOut" data-v="' + r.kind + ':' + r.id + '">출고</button>';
      } }
    ];
    h += '<div class="card"><div class="card-b flush">' + A.tableHTML(cols, list, {
      key: 'expiry', emptyTitle: '해당하는 로트가 없습니다', empty: '다른 탭을 눌러 보세요.',
      onRow: function (r) { openExpLot(r); }
    }) + '</div></div>' +
      '<p class="hint" style="margin-top:8px">경과·D-7 로트는 출고 화면에서도 경고가 뜹니다. 기한이 비어 있는 로트는 ' +
      '로트 [작업]에서 소비기한을 채워 주세요.</p>';

    A.csvJobsCurrent.expiry = function () {
      var out = [['구분', '품목', '로트·업체', '보관', '재고', '단위', '소비기한', '남은 기한', '업체']];
      list.forEach(function (r) {
        var st = expState(r);
        out.push([r.kind === 'raw' ? '원료육' : '완제품', r.n, r.lot, r.wh, r.q, r.unit, r.e || '미등록', st.t, r.sup]);
      });
      return { rows: out, name: '소비기한_' + tab + '_' + todayTag() };
    };
    return h;
  };
  A.VIEWS['expiry:bind'] = function (host) {
    var q = host.querySelector('#exQ');
    if (q) q.addEventListener('input', function () {
      S.exf.q = q.value; clearTimeout(q._t);
      q._t = setTimeout(function () { A.render(); var n = A.$('exQ'); if (n) { n.focus(); n.setSelectionRange(n.value.length, n.value.length); } }, 240);
    });
  };
  A.act('expTab', function (v) { A.go('expiry', v); });
  function openExpLot(r) {
    if (r.kind === 'raw') {
      if (A.ACTS['lotSheet']) A.ACTS['lotSheet'](r.id);
    } else {
      if (A.ACTS['fpSheet']) A.ACTS['fpSheet'](r.id);
    }
  }
  A.act('expOpen', function (v) {
    var p = String(v).split(':');
    openExpLot({ kind: p[0], id: Number(p[1]) });
  });
  A.act('expOut', function (v) {
    var p = String(v).split(':');
    if (p[0] === 'raw') { if (A.ACTS['outSheet']) A.ACTS['outSheet'](p[1]); }
    else { if (A.ACTS['outSheet']) A.ACTS['outSheet']('fp:' + p[1]); }
  });

  /* 대시보드·다른 화면에서 바로 쓸 수 있게 */
  A.priceRows = priceRows;
  A.expiryRows = expiryRows;
  A.openStatement = openStmtSheet;
})();
