# -*- coding: utf-8 -*-
"""v2.1 가짜 백엔드 스모크 — 실제 Supabase·운영 데이터를 건드리지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v21_mock.py [BASE_URL]

로컬 파일 서버(예: python3 -m http.server 8777)를 BASE_URL로 준다.
Supabase 요청은 page.route로 가로채 fixture를 돌려준다.
검사: 거래명세표 · 단가추이 · 소비기한 · QC(서버/로컬) · 분할정산 · 완제품 로트 수정 ·
      초성검색 · 미검수 배지/경고 · CSV · 금지어 0 · JS 오류 0 · 가로 넘침 0
"""
import json
import os
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8777


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), partial(Quiet, directory=ROOT))
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv


BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:%d/index.html' % PORT
OUT = '/workspace/downloads/erp-v21-점검'
os.makedirs(OUT, exist_ok=True)
fails, errors, log = [], [], []


def chk(cond, label, extra=''):
    print(('  [OK]   ' if cond else '  [FAIL] ') + label + (('  ' + str(extra)) if extra != '' else ''))
    if not cond:
        fails.append(label)


# ----------------------------------------------------------------- fixtures
LOTS = [
    dict(id=1, product_name='닭가리', vendor='선우프레시', brand='에이엠에이치', origin='호주', meat_type='돈육',
         frozen_qty=100, chilled_qty=0, in_date='2026-11-20', exp_date='2026-12-01', unit_price=10500, major_category='원료육'),
    dict(id=2, product_name='닭가리', vendor='미트충전소', brand='필그림스/PILGRIMS', origin='미국', meat_type='돈육',
         frozen_qty=0, chilled_qty=50, in_date='2026-11-10', exp_date='2026-11-25', unit_price=9800, major_category='원료육'),
    dict(id=3, product_name='알전각', vendor='선우프레시', brand='에이엠에이치', origin='호주', meat_type='돈육',
         frozen_qty=700, chilled_qty=0, in_date='2026-10-02', exp_date='2028-09-24', unit_price=12000, major_category='원료육'),
    dict(id=4, product_name='목전지', vendor='태경', brand='', origin='미국', meat_type='돈육',
         frozen_qty=300, chilled_qty=10, in_date='2026-08-11', exp_date='2027-06-30', unit_price=8000, major_category='원료육'),
    dict(id=5, product_name='목전지', vendor='태경', brand='', origin='미국', meat_type='돈육',
         frozen_qty=100, chilled_qty=0, in_date='2026-11-28', exp_date='2027-06-30', unit_price=8600, major_category='원료육'),
    dict(id=6, product_name='갈비살', vendor='태경', brand='', origin='미국', meat_type='돈육',
         frozen_qty=30, chilled_qty=0, in_date='2026-09-01', exp_date=None, unit_price=15000, major_category='원료육'),
]


def logrow(i, d, t, lot, qty, price, amt, vendor='', dest='', dt='', note='', major='원료육'):
    return dict(id=i, tx_date=d, tx_type=t, warehouse='F', lot_id=lot, product_name=next(x['product_name'] for x in LOTS if x['id'] == lot),
                major_category=major, meat_type='돈육', vendor=vendor, in_date='', exp_date='',
                qty=qty, dest_type=dt, dest_detail=dest, note=note, unit_price=price, total_amount=amt,
                worker_name='테스터', worker_email='t@t', is_manual=True, created_at=d + 'T01:00:00Z')


LOGS = [
    logrow(11, '2026-11-20', 'in', 1, 100, 10500, 1050000, '선우프레시'),
    logrow(12, '2026-11-10', 'in', 2, 50, 9800, 490000, '미트충전소'),
    logrow(13, '2026-07-15', 'in', 3, 200, 11500, 2300000, '선우프레시'),
    logrow(14, '2026-09-02', 'in', 3, 300, 11800, 3540000, '선우프레시'),
    logrow(15, '2026-10-02', 'in', 3, 200, 12000, 2400000, '선우프레시'),
    logrow(16, '2026-08-11', 'in', 4, 300, 8000, 2400000, '태경'),
    logrow(17, '2026-11-28', 'in', 5, 100, 8600, 860000, '태경'),
    logrow(18, '2026-09-01', 'in', 6, 30, 15000, 450000, '태경'),
    logrow(19, '2026-11-27', 'out', 4, 20, 11000, 220000, '한마음식당', dt='vendor'),
    logrow(20, '2026-11-27', 'out', 3, 5, 16000, 80000, '한마음식당', dt='vendor'),
    logrow(21, '2026-11-26', 'thaw', 4, 10, 0, 0, '', dt=''),
]

FPS = [dict(code='W00000001', name='양념 닭갈비', category='완제품', spec='500g', unit='개', stock=120,
            in_price=2500, out_price=4000, expiry='2026-12-05', supplier='자체생산', active=True)]
FPLOTS = [
    dict(id=1, code='W00000001', lot_no='P-1', category='완제품', name='양념 닭갈비', spec='500g', unit='개', qty=100,
         in_price=2500, out_price=4000, exp_date='2026-12-05', in_date='2026-11-29', supplier='자체생산', memo=''),
    dict(id=2, code='W00000001', lot_no='P-2', category='완제품', name='양념 닭갈비', spec='500g', unit='개', qty=20,
         in_price=2500, out_price=4000, exp_date='2026-11-20', in_date='2026-11-15', supplier='자체생산', memo=''),
]
FPLOGS = [
    dict(id=31, tx_date='2026-11-29', tx_type='IN', code='W00000001', name='양념 닭갈비', category='완제품', spec='500g',
         unit='개', qty=100, in_price=2500, out_price=0, amount=250000, expiry='2026-12-05', partner='자체생산',
         note='[[PR:{"b":[{"t":"m","l":3,"k":50,"p":12000,"n":"알전각"}],"d":"2026-11-29","n":""}]] 양념',
         source='prod', worker_name='테스터', undone=False, lot_id=1, lot_no='P-1', in_date='2026-11-29', created_at='2026-11-29T02:00:00Z'),
    dict(id=32, tx_date='2026-11-29', tx_type='OUT', code='W00000001', name='양념 닭갈비', category='완제품', spec='500g',
         unit='개', qty=10, in_price=0, out_price=4000, amount=40000, expiry='2026-12-05', partner='한마음식당',
         note='', source='manual', worker_name='테스터', undone=False, lot_id=1, lot_no='P-1', in_date='2026-11-29', created_at='2026-11-29T03:00:00Z'),
]
VOUCHERS = [
    dict(id=101, v_date='2026-11-27', v_type='sale', partner='한마음식당', tax_type='free', supply_amount=220000,
         vat_amount=0, total_amount=220000, source='meat', source_kind='meat', source_id=19, note='출고', tax_status='none', worker_name='테스터'),
    dict(id=102, v_date='2026-11-27', v_type='sale', partner='한마음식당', tax_type='free', supply_amount=80000,
         vat_amount=0, total_amount=80000, source='meat', source_kind='meat', source_id=20, note='출고', tax_status='none', worker_name='테스터'),
    dict(id=110, v_date='2026-10-02', v_type='purchase', partner='선우프레시', tax_type='free', supply_amount=2400000,
         vat_amount=0, total_amount=2400000, source='meat', source_kind='meat', source_id=15, note='입고', tax_status='none', worker_name='테스터'),
    dict(id=111, v_date='2026-11-20', v_type='purchase', partner='선우프레시', tax_type='free', supply_amount=1050000,
         vat_amount=0, total_amount=1050000, source='meat', source_kind='meat', source_id=11, note='입고', tax_status='none', worker_name='테스터'),
]
PAYMENTS = [
    dict(id=201, p_date='2026-11-28', partner='한마음식당', p_type='in', amount=200000, method='계좌이체',
         note='11월 일부 [[AL:{"v":[{"id":102,"a":80000},{"id":101,"a":120000}]}]]', worker_name='테스터'),
    dict(id=202, p_date='2026-11-25', partner='선우프레시', p_type='out', amount=500000, method='계좌이체', note='10월분', worker_name='테스터'),
]
AUDIT = [dict(id=1, action_type='재고조정', target_type='원료육', target_id='lot:3', product_name='알전각',
              summary='냉동 699.84 → 726.84 kg (+27.00)', reason='실사', actor_name='테스터',
              created_at='2026-11-25T10:00:00Z')]

STATE = {'qc': [], 'qc_seq': 0, 'posts': []}


def qc_row_from(body):
    STATE['qc_seq'] += 1
    row = dict(body)
    row['id'] = STATE['qc_seq']
    row['created_at'] = '2026-11-30T01:30:00Z'
    STATE['qc'].append(row)
    return row


def handler(route, request):
    url = request.url
    path = url.split('supabase.co')[1]
    if '/auth/v1/token' in path:
        return route.fulfill(json=dict(access_token='mock-access', refresh_token='mock-refresh', expires_in=3600,
                                       user=dict(id='u1', email='tester@mir.co.kr', user_metadata=dict(name='테스터'))))
    if '/auth/v1/logout' in path:
        return route.fulfill(json={})
    if '/rest/v1/rpc/' in path:
        body = request.post_data
        STATE['posts'].append(('rpc', path, body))
        if 'tx_apply' in path or 'fp_tx_apply' in path:
            return route.fulfill(json=dict(id=999, lot_id=1))
        return route.fulfill(json=dict(ok=1))
    if '/rest/v1/' in path:
        table = path.split('/rest/v1/')[1].split('?')[0]
        method = request.method
        if method in ('POST', 'PATCH'):
            body = json.loads(request.post_data or '{}')
            STATE['posts'].append((method, table, body))
            if table == 'qc_events':
                return route.fulfill(json=[qc_row_from(body)])
            if table == 'fp_logs':
                return route.fulfill(json=[dict(id=901, **body)])
            if table == 'audit_logs':
                return route.fulfill(json=[dict(id=1, **body)])
            if table == 'tx_logs':
                return route.fulfill(json=[dict(id=902, **body)])
            return route.fulfill(status=204, body='')
        if table == 'qc_events':
            if os.environ.get('MOCK_QC_404') == '1':
                return route.fulfill(status=404, json=dict(message="Could not find the table 'public.qc_events' in the schema cache"))
            return route.fulfill(json=STATE['qc'])
        data = {'lots': LOTS, 'tx_logs': LOGS, 'fp_products': FPS, 'fp_logs': FPLOGS, 'fp_lots': FPLOTS,
                'acc_vouchers': VOUCHERS, 'acc_payments': PAYMENTS, 'acc_expenses': [], 'audit_logs': AUDIT}
        return route.fulfill(json=data.get(table, []))
    return route.fulfill(status=404, json={})


def login(page):
    page.fill('#liEmail', 'tester@mir.co.kr')
    page.fill('#liPw', 'mock')
    page.click('#btnLogin')
    page.wait_for_selector('#appView:not(.hidden)', timeout=20000)
    for _ in range(40):
        if page.evaluate("() => (window.App && App.S.booted) ? App.S.ST.lots.length : 0") > 0:
            break
        page.wait_for_timeout(250)
    page.wait_for_timeout(600)


def over(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def words(page):
    t = page.inner_text('body')
    return {w: t.count(w) for w in ('줄돈', '받을돈', '받을 돈', '줄 돈', '유통기한')}


VIEWS = [('dash', ''), ('margin', 'item'), ('price', ''), ('expiry', 'all'), ('expiry', 'over'), ('expiry', 'd7'),
         ('stock', 'raw'), ('stock', 'fp'), ('stock', 'all'), ('settle', 'recv'), ('settle', 'pay'), ('settle', 'voucher'),
         ('qc', 'status'), ('qc', 'inspect'), ('qc', 'temp'), ('qc', 'hygiene'), ('qc', 'nc'), ('qc', 'rule'),
         ('track', ''), ('manage', 'items'), ('manage', 'audit'), ('settings', '')]


def pc_pass(b, w, h):
    print('== PC %dx%d =========================================' % (w, h))
    STATE['qc'] = []
    STATE['qc_seq'] = 0
    page = b.new_page(viewport={'width': w, 'height': h})
    page.on('pageerror', lambda e: errors.append('pageerror:' + str(e)))
    page.on('console', lambda m: errors.append('console:' + m.text) if m.type == 'error' else None)
    page.on('response', lambda r: errors.append('%s %s' % (r.status, r.url)) if r.status >= 400 and 'supabase' not in r.url else None)
    page.route('**/gzufnyglmvgzqltepock.supabase.co/**', handler)
    page.goto(BASE, wait_until='domcontentloaded')
    page.wait_for_timeout(500)
    login(page)
    chk(page.is_visible('#appView'), '로그인 → 앱')

    for g, a in VIEWS:
        page.evaluate("([g,a]) => App.go(g,a)", [g, a])
        page.wait_for_timeout(260)
        body = page.inner_text('#page')
        chk(bool(body.strip()), '%s/%s 렌더' % (g, a))
        chk(over(page) == 0, '%s/%s 넘침 0' % (g, a), over(page))

    # ---- 단가추이: 그래프 시트 + 거래처 비교
    page.evaluate("() => App.go('price','')")
    page.wait_for_timeout(300)
    chk('알전각' in page.inner_text('#page'), '단가추이 표에 품목')
    page.evaluate("() => App.ACTS.priceOpen('알전각')")
    page.wait_for_timeout(400)
    chk(page.is_visible('.sheet'), '단가 그래프 시트 열림')
    chk(page.query_selector('.sheet .chart-svg') is not None, '단가 차트 SVG')
    chk('거래처별 단가 비교' in page.inner_text('.sheet'), '거래처별 비교 표')
    page.keyboard.press('Escape'); page.wait_for_timeout(250)

    # ---- 거래명세표: 같은 거래처·날짜 2전표 → 한 장 2줄
    d = page.evaluate("""() => {
      const v = App.S.ACC.vouchers.find(x => x.id === 101);
      const d = App.stmt.data(v);
      return {lines:d.lines.length, total:d.total, partner:d.partner, buyer:d.buyer.name, vids:d.vids.length};
    }""")
    chk(d['lines'] == 2 and d['vids'] == 2, '명세표 다품목 묶음(2전표→2줄)', d)
    chk(d['total'] == 300000, '명세표 합계', d['total'])
    page.evaluate("() => App.openStatement(App.S.ACC.vouchers.find(x => x.id === 101))")
    page.wait_for_timeout(450)
    txt = page.inner_text('.sheet')
    chk('거래명세표' in txt and '공급자 보관용' in txt, '명세표 미리보기(2부)')
    chk('직인' in page.evaluate("() => document.querySelector('#stmtMini').innerHTML"), '직인 이미지 포함')
    page.keyboard.press('Escape'); page.wait_for_timeout(200)
    # 인쇄 창(팝업) HTML 생성 확인 — window.open 을 가로채 내용만 검사
    pop = page.evaluate("""() => {
      let html = '';
      const real = window.open;
      window.open = () => ({ document: { open(){}, write(s){ html = s; }, close(){} }, focus(){}, print(){}, close(){} });
      App.stmt.print(App.stmt.data(App.S.ACC.vouchers.find(x => x.id === 101)));
      window.open = real;
      return {len: html.length, two: (html.match(/stmt-part /g)||[]).length, page: /@page/.test(html), stamp: /stamp\\.png/.test(html)};
    }""")
    chk(pop['two'] == 2 and pop['page'] and pop['stamp'], 'A4 인쇄 HTML 2부+@page+직인', pop)

    # ---- 분할 정산: 명시 배분 → 남은 금액
    ag = page.evaluate("""() => {
      const r = App.aging('sale').find(x => x.partner === '한마음식당');
      return r ? {total:r.total, rows:r.rows.map(x=>({id:x.id,total:x.total,alloc:x.alloc}))} : null;
    }""")
    chk(ag and ag['total'] == 100000, '전표별 배분 반영(300,000 중 200,000 정산)', ag)
    adv = page.evaluate("""() => {
      App.S.ACC.payments.push({id:9999,d:'2026-11-29',partner:'한마음식당',t:'in',amount:50000,method:'',note:'선수금 [[AL:{\\"v\\":[],\\"adv\\":1}]]'});
      const r = App.aging('sale').find(x => x.partner === '한마음식당');
      return r ? r.total : null;
    }""")
    chk(adv == 100000, '선수금으로 둔 입금은 전표를 깎지 않는다', adv)
    page.evaluate("() => App.go('settle','recv')")
    page.wait_for_timeout(300)
    page.evaluate("() => App.ACTS.partnerSettle('한마음식당')")
    page.wait_for_timeout(400)
    chk(page.query_selector('#alList .al-row') is not None, '수금 시트에 전표별 배분 줄')
    chk('배분 합계' in page.inner_text('.sheet'), '배분 합계 표시')
    page.evaluate("() => { const b = document.querySelector('[data-x=fifo]'); if (b) b.click(); }")
    page.wait_for_timeout(200)
    chk(page.evaluate("() => document.querySelectorAll('#alList input[data-v]:checked').length") >= 1, 'FIFO 자동 배분 버튼')
    chk('취소' in page.inner_text('.sheet'), '지난 수금 취소 버튼')
    page.keyboard.press('Escape'); page.wait_for_timeout(250)
    page.evaluate("() => App.ACTS.payCancelList()")
    page.wait_for_timeout(350)
    chk('정산 취소' in page.inner_text('.sheet') and '한마음식당' in page.inner_text('.sheet'), '정산 취소 목록')
    page.keyboard.press('Escape'); page.wait_for_timeout(200)

    # ---- 소비기한: 경과/미등록 구분
    ex = page.evaluate("""() => {
      const rows = App.expiryRows();
      return {over: rows.filter(r=>r.d!==null&&r.d<0).length, none: rows.filter(r=>r.d===null).length, all: rows.length};
    }""")
    chk(ex['over'] >= 2 and ex['none'] >= 1, '소비기한 경과·미등록 분리', ex)

    # ---- 미검수 배지 + 출고 경고
    page.evaluate("() => App.go('stock','raw')")
    page.wait_for_timeout(350)
    chk('미검수' in page.inner_text('#page'), '재고 표에 미검수 배지')
    page.evaluate("() => App.ACTS.outSheet(2)")
    page.wait_for_timeout(450)
    info = page.inner_text('#outInfo')
    chk('미검수' in info, '출고 시트 미검수 경고', info[:60])
    page.keyboard.press('Escape'); page.wait_for_timeout(200)

    # ---- 초성 검색
    page.fill('#stkQ', 'ㄱㄹ')
    page.wait_for_timeout(600)
    t2 = page.inner_text('#page')
    chk('닭가리' in t2 or '갈비살' in t2, '초성 검색 ㄱㄹ 결과', t2[:80].replace('\n', ' '))
    page.fill('#stkQ', '')
    page.wait_for_timeout(500)

    # ---- 완제품 로트 수량 수정 필드
    page.evaluate("() => App.ACTS.fpSheet(1)")
    page.wait_for_timeout(400)
    chk(page.query_selector('#fpQty') is not None and page.query_selector('#fpWhy') is not None, '완제품 로트 수량·사유 입력')
    page.keyboard.press('Escape'); page.wait_for_timeout(200)

    # ---- QC 서버 모드 + 기록 추가/정정/취소
    qc = page.evaluate("""() => ({mode: App.QC.mode, ready: App.QC.ready, rows: App.QC.rows.length})""")
    chk(qc['mode'] == 'server' and qc['ready'], 'QC 서버 표 읽기', qc)
    page.evaluate("() => App.go('qc','inspect')")
    page.wait_for_timeout(400)
    chk('미검수' in page.inner_text('#page'), '입고검수 화면 미검수 목록')
    page.evaluate("() => App.ACTS.qcInsOne(1)")
    page.wait_for_timeout(450)
    chk(page.query_selector('#qcPick input[data-lot]') is not None, '검수 시트 로트 선택')
    page.fill('#qcTemps', '08:30 -18.4\n14:00 -19.1')
    page.click('[data-x=parse]')
    page.wait_for_timeout(250)
    chk(page.query_selector('#qcTempsView .chart-svg') is not None, '운송온도 파싱 차트')
    chk('2건' in page.inner_text('#qcTempsMsg'), '온도 2건 파싱', page.inner_text('#qcTempsMsg'))
    page.click('[data-x=s]')
    page.wait_for_timeout(700)
    q2 = page.evaluate("() => App.QC.rows.length")
    chk(q2 == 1, 'QC 검수 저장(서버 POST)', q2)
    chk(page.evaluate("() => App.QC.lotEvent(1,false) !== null"), '로트 검수 상태 연결')

    # 정정 → previous_id
    first_id = page.evaluate("() => App.QC.rows[0].id")
    page.evaluate("(id) => App.ACTS.qcCorrect(id)", first_id)
    page.wait_for_timeout(400)
    page.fill('#qcCWhy', '판정 오기')
    page.click('[data-x=s]')
    page.wait_for_timeout(600)
    chk(page.evaluate("() => App.QC.rows.length") == 2, 'QC 정정 새 줄')
    chk(page.evaluate("(id) => App.QC.rows[1].prev === id", first_id), '정정 previous_id 연결')
    # 취소 → void
    rid = page.evaluate("() => App.QC.rows[1].id")
    page.evaluate("(id) => App.ACTS.qcVoid(id)", rid)
    page.wait_for_timeout(400)
    page.fill('#qcVWhy', '중복 기록')
    page.click('[data-x=s]')
    page.wait_for_timeout(600)
    chk(page.evaluate("() => App.QC.rows[2].status") == 'void', 'QC 취소 줄(void)')
    chk(page.evaluate("() => App.QC.lotEvent(1,false) === null"), '취소 후 검수 상태 해제')

    # 온도 기록
    page.evaluate("() => App.ACTS.qcTempNew('temperature')")
    page.wait_for_timeout(400)
    page.fill('#qtVals', '09:00 -19.2\n15:00 -18.6')
    page.click('[data-x=parse]')
    page.wait_for_timeout(250)
    page.click('[data-x=s]')
    page.wait_for_timeout(600)
    chk(page.evaluate("() => App.QC.active('temperature').length") == 1, '온도 기록 저장')
    page.evaluate("() => App.go('qc','temp')")
    page.wait_for_timeout(400)
    chk('최근 온도 흐름' in page.inner_text('#page'), '온도 흐름 차트 카드')

    # 기준 등록
    page.evaluate("() => App.go('qc','rule')")
    page.wait_for_timeout(350)
    chk('냉장 보관온도' in page.inner_text('#page'), '관리기준 기본값 목록')

    # ---- CSV 다운로드 (재고)
    page.evaluate("() => App.go('stock','raw')")
    page.wait_for_timeout(350)
    try:
        with page.expect_download(timeout=5000) as dl:
            page.click('[data-act=csv][data-v=stockRaw]')
        p = dl.value.path()
        head = open(p, 'r', encoding='utf-8-sig').readline()
        chk('품명' in head and '냉동(kg)' in head, 'CSV 내려받기(원료육 재고)', head[:40])
    except Exception as e:
        chk(False, 'CSV 내려받기(원료육 재고)', str(e)[:80])

    wd = words(page)
    chk(sum(wd.values()) == 0, '금지어 0', wd)
    page.screenshot(path=os.path.join(OUT, 'PC%d_대시보드.png' % w))
    page.close()


def mobile_pass(b):
    print('== 폰 390x844 =======================================')
    m = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    m.on('pageerror', lambda e: errors.append('m:' + str(e)))
    m.on('console', lambda msg: errors.append('m:' + msg.text) if msg.type == 'error' else None)
    m.route('**/gzufnyglmvgzqltepock.supabase.co/**', handler)
    m.goto(BASE, wait_until='domcontentloaded')
    m.wait_for_timeout(500)
    login(m)
    chk(m.is_visible('#tabbar'), '폰 하단 탭바')
    for g, a in [('price', ''), ('expiry', 'all'), ('qc', 'status'), ('qc', 'inspect'), ('stock', 'raw'), ('settle', 'recv')]:
        m.evaluate("([g,a]) => App.go(g,a)", [g, a])
        m.wait_for_timeout(320)
        chk(over(m) == 0, '폰 %s/%s 넘침 0' % (g, a), over(m))
    m.evaluate("() => App.ACTS.qcInsOne(1)")
    m.wait_for_timeout(450)
    chk(m.is_visible('.sheet'), '폰 검수 바텀시트')
    chk(m.evaluate("() => { const s=document.querySelector('.sheet'); return s? s.getBoundingClientRect().width:0 }") <= 390, '시트 폭 화면 안')
    m.screenshot(path=os.path.join(OUT, '폰390_입고검수.png'))
    m.evaluate("() => document.querySelector('.sheet-x').click()")
    m.wait_for_timeout(300)
    m.evaluate("() => App.openStatement(App.S.ACC.vouchers.find(x => x.id === 101))")
    m.wait_for_timeout(450)
    chk(over(m) == 0, '폰 명세표 시트 넘침 0', over(m))
    m.screenshot(path=os.path.join(OUT, '폰390_명세표.png'))
    m.close()


def local_mode(b):
    print('== QC 표 없음(로컬 폴백) ============================')
    os.environ['MOCK_QC_404'] = '1'
    page = b.new_page(viewport={'width': 1440, 'height': 900})
    page.on('pageerror', lambda e: errors.append('L:' + str(e)))
    page.route('**/gzufnyglmvgzqltepock.supabase.co/**', handler)
    page.goto(BASE, wait_until='domcontentloaded')
    page.wait_for_timeout(400)
    login(page)
    qc = page.evaluate("() => ({mode: App.QC.mode, rows: App.QC.rows.length})")
    chk(qc['mode'] == 'local', '표가 없으면 로컬 모드', qc)
    page.evaluate("() => App.go('qc','status')")
    page.wait_for_timeout(350)
    chk('이 브라우저에만 저장 중' in page.inner_text('#page'), '로컬 저장 안내 배너')
    page.evaluate("() => App.go('qc','inspect')")
    page.wait_for_timeout(350)
    page.evaluate("() => App.ACTS.qcInsOne(1)")
    page.wait_for_timeout(400)
    page.click('[data-x=s]')
    page.wait_for_timeout(600)
    chk(page.evaluate("() => App.QC.rows.length") == 1, '로컬 저장 동작')
    page.evaluate("() => App.go('qc','status')")
    page.wait_for_timeout(350)
    chk('적합' in page.inner_text('#page'), '로컬 기록이 현황에 보임')
    page.close()
    os.environ['MOCK_QC_404'] = '0'


def main():
    serve()
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pc_pass(b, 1440, 900)
        pc_pass(b, 1920, 1080)
        mobile_pass(b)
        local_mode(b)
        b.close()
    print('\n== 결과: 실패 %d개 · JS/콘솔 오류 %d개' % (len(fails), len(errors)))
    for f in fails:
        print('  FAIL', f)
    for e in errors[:12]:
        print('  ERR ', e)
    return 1 if (fails or errors) else 0


if __name__ == '__main__':
    sys.exit(main())
