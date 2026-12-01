# -*- coding: utf-8 -*-
"""v2.2 가짜 백엔드 스모크 — 실제 Supabase·운영 데이터를 건드리지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v22_mock.py

검사: 양식 받기(.xlsx 13열) · 사방넷/경리나라/세금계산서 내보내기 · .xls 안내 ·
      매입 전표 직접 입력 · 입고 → 기존 매입 전표 연결([[VL:]], 자동 전표 없음) ·
      전표 상세 연결 표시/해제 · 완제품 입고의 투입 원료육 후보(v2.5) ·
      폰 재고 정렬 칩 · PC 팝업 제목줄 드래그 · 금지어 0 · JS 오류 0 · 가로 넘침 0
"""
import datetime
import json
import os
import sys
import threading
import zipfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8778
TODAY = datetime.date.today().isoformat()

OUT = '/workspace/downloads/erp-v22-점검'
os.makedirs(OUT, exist_ok=True)
fails, errors = [], []


def chk(cond, label, extra=''):
    print(('  [OK]   ' if cond else '  [FAIL] ') + label + (('  ' + str(extra)) if extra != '' else ''))
    if not cond:
        fails.append(label)


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:%d/index.html' % PORT

LOTS = [
    dict(id=1, product_name='닭가리', vendor='선우프레시', brand='에이엠에이치', origin='호주', meat_type='돈육',
         frozen_qty=100, chilled_qty=40, in_date='2026-11-20', exp_date='2026-12-01', unit_price=10500, major_category='원료육'),
    dict(id=3, product_name='알전각', vendor='선우프레시', brand='에이엠에이치', origin='호주', meat_type='돈육',
         frozen_qty=700, chilled_qty=0, in_date='2026-10-02', exp_date='2028-09-24', unit_price=12000, major_category='원료육'),
]
LOGS = [
    dict(id=11, tx_date='2026-11-20', tx_type='in', warehouse='F', lot_id=1, product_name='닭가리', major_category='원료육',
         meat_type='돈육', vendor='선우프레시', in_date='2026-11-20', exp_date='2026-12-01', qty=100, dest_type='',
         dest_detail='', note='', unit_price=10500, total_amount=1050000, worker_name='테스터', is_manual=True,
         created_at='2026-11-20T01:00:00Z'),
    dict(id=15, tx_date='2026-10-02', tx_type='in', warehouse='F', lot_id=3, product_name='알전각', major_category='원료육',
         meat_type='돈육', vendor='선우프레시', in_date='2026-10-02', exp_date='2028-09-24', qty=200, dest_type='',
         dest_detail='', note='[[VL:{"vid":130,"a":1050000}]]', unit_price=12000, total_amount=2400000,
         worker_name='테스터', is_manual=True, created_at='2026-10-02T01:00:00Z'),
    dict(id=19, tx_date='2026-11-27', tx_type='out', warehouse='C', lot_id=1, product_name='닭가리', major_category='원료육',
         meat_type='돈육', vendor='', in_date='2026-11-20', exp_date='2026-12-01', qty=20, dest_type='vendor',
         dest_detail='한마음식당', note='', unit_price=16000, total_amount=320000, worker_name='테스터', is_manual=True,
         created_at='2026-11-27T02:00:00Z'),
    dict(id=21, tx_date=TODAY, tx_type='thaw', warehouse='F', lot_id=1, product_name='닭가리', major_category='원료육',
         meat_type='돈육', vendor='선우프레시', in_date='2026-11-20', exp_date='2026-12-01', qty=20, dest_type='',
         dest_detail='', note='오늘 해동', unit_price=0, total_amount=0, worker_name='테스터', is_manual=True,
         created_at=TODAY + 'T01:00:00Z'),
]
FPS = [dict(code='W00000001', name='양념 닭갈비', category='완제품', spec='500g', unit='개', stock=100,
            in_price=2500, out_price=4000, expiry='2026-12-05', supplier='자체생산', active=True)]
FPLOTS = [dict(id=1, code='W00000001', lot_no='P-1', category='완제품', name='양념 닭갈비', spec='500g', unit='개',
               qty=100, in_price=2500, out_price=4000, exp_date='2026-12-05', in_date='2026-11-29',
               supplier='자체생산', memo='')]
FPLOGS = [
    dict(id=41, tx_date='2026-11-28', tx_type='OUT', code='W00000001', name='양념 닭갈비', category='완제품', spec='500g',
         unit='개', qty=6, in_price=0, out_price=4000, amount=24000, expiry='2026-12-05', partner='한마음식당',
         note='', source='manual', worker_name='테스터', undone=False, lot_id=1, lot_no='P-1', in_date='2026-11-29',
         created_at='2026-11-28T03:00:00Z'),
]
VOUCHERS = [
    dict(id=110, v_date='2026-10-02', v_type='purchase', partner='선우프레시', tax_type='free', supply_amount=2400000,
         vat_amount=0, total_amount=2400000, source='meat', source_kind='meat', source_id=15, note='입고',
         tax_status='none', worker_name='테스터'),
    dict(id=111, v_date='2026-11-20', v_type='purchase', partner='선우프레시', tax_type='free', supply_amount=1050000,
         vat_amount=0, total_amount=1050000, source='meat', source_kind='meat', source_id=11, note='입고',
         tax_status='none', worker_name='테스터'),
    dict(id=130, v_date='2026-11-24', v_type='purchase', partner='선우프레시', tax_type='free', supply_amount=1050000,
         vat_amount=0, total_amount=1050000, source='', source_kind='', source_id=None, note='계산서 먼저',
         tax_status='none', worker_name='테스터'),
    dict(id=131, v_date='2026-11-25', v_type='purchase', partner='태경', tax_type='free', supply_amount=1100000,
         vat_amount=0, total_amount=1100000, source='', source_kind='', source_id=None, note='12월 선매입',
         tax_status='none', worker_name='테스터'),
    dict(id=120, v_date='2026-11-27', v_type='sale', partner='한마음식당', tax_type='tax', supply_amount=220000,
         vat_amount=22000, total_amount=242000, source='meat', source_kind='meat', source_id=19, note='출고',
         tax_status='none', worker_name='테스터'),
]
STATE = {'posts': []}


def handler(route, request):
    path = request.url.split('supabase.co')[1]
    if '/auth/v1/token' in path:
        return route.fulfill(json=dict(access_token='mock-access', refresh_token='mock-refresh', expires_in=3600,
                                       user=dict(id='u1', email='tester@mir.co.kr', user_metadata=dict(name='테스터'))))
    if '/auth/v1/logout' in path:
        return route.fulfill(json={})
    if '/rest/v1/rpc/' in path:
        STATE['posts'].append(('rpc', path.split('/rpc/')[-1], request.post_data))
        if 'tx_apply' in path or 'fp_tx_apply' in path:
            return route.fulfill(json=dict(id=999, lot_id=1))
        return route.fulfill(json=dict(ok=1))
    if '/rest/v1/' in path:
        table = path.split('/rest/v1/')[1].split('?')[0]
        if request.method in ('POST', 'PATCH'):
            body = json.loads(request.post_data or '{}')
            STATE['posts'].append((request.method, table, body))
            if table in ('tx_logs', 'fp_logs', 'audit_logs'):
                return route.fulfill(json=[dict(id=902, **body)] if request.method == 'POST' else dict())
            return route.fulfill(status=204, body='')
        data = {'lots': LOTS, 'tx_logs': LOGS, 'fp_products': FPS, 'fp_logs': FPLOGS, 'fp_lots': FPLOTS,
                'acc_vouchers': VOUCHERS, 'acc_payments': [], 'acc_expenses': [], 'audit_logs': []}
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


def last_text(page, sel='.sheet'):
    return page.evaluate("(sel)=>{const a=[...document.querySelectorAll(sel)];return a.length?a[a.length-1].innerText:''}", sel)


def over(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def posts(name):
    return [p for p in STATE['posts'] if name in p[1]]


def new_page(b, w, h):
    page = b.new_page(viewport={'width': w, 'height': h}, accept_downloads=True)
    page.on('pageerror', lambda e: errors.append('pageerror:' + str(e)))
    page.on('console', lambda m: errors.append('console:' + m.text) if m.type == 'error' else None)
    page.route('**/gzufnyglmvgzqltepock.supabase.co/**', handler)
    page.goto(BASE, wait_until='domcontentloaded')
    page.wait_for_timeout(400)
    login(page)
    return page


def grab(page, selector, name):
    """내려받기 1건을 잡아 파일로 저장하고 (이름, 크기, 경로)를 돌려준다"""
    path = os.path.join(OUT, name)
    with page.expect_download(timeout=15000) as dl:
        page.click(selector)
    d = dl.value
    d.save_as(path)
    return d.suggested_filename, os.path.getsize(path), path


def pc_pass(b):
    print('== PC 1440x900 ========================================')
    page = new_page(b, 1440, 900)
    chk(page.is_visible('#appView'), '로그인 → 앱')

    # ---------------- 엑셀 화면: 양식 받기 · .xls 안내
    page.evaluate("() => App.go('excel','')")
    page.wait_for_timeout(300)
    txt = page.inner_text('#page')
    chk('양식 받기' in txt, '엑셀 화면에 [양식 받기]')
    acc = page.get_attribute('#xlsFile', 'accept') or ''
    chk('.xls' in acc and '.xlsx' in acc and '.csv' in acc, '.xls · .xlsx · .csv 업로드 허용', acc)
    chk(over(page) == 0, 'excel 넘침 0', over(page))

    # 양식 파일 — 13열 + 설명 시트
    name, size, path = grab(page, '[data-act="xlTemplate"]', '입고양식.xlsx')
    chk(name.startswith('입고_일괄등록_양식_') and size > 2000, '양식 받기 파일', (name, size))
    with zipfile.ZipFile(path) as z:
        sheet = z.read('xl/worksheets/sheet1.xml').decode('utf-8')
    chk('수량(중량)' in sheet and '세부분류' in sheet and '품목코드' in sheet, '양식 13열(수량(중량)·세부분류·품목코드)')

    # 사방넷 · 경리나라 · 세금계산서 — v2.3부터 [내보내기] 탭
    page.evaluate("() => App.go('excel','export')")
    page.wait_for_timeout(350)
    chk('실무 양식 내려받기' in page.inner_text('#page'), '내보내기 카드')
    page.evaluate("() => App.ACTS.xlRange('all')")
    page.wait_for_timeout(300)
    name, size, path = grab(page, '[data-act="xlSabang"]', '사방넷.xlsx')
    chk(name.startswith('사방넷_엑셀입고_') and size > 1000, '사방넷 8열 내보내기', (name, size))
    with zipfile.ZipFile(path) as z:
        s = z.read('xl/worksheets/sheet1.xml').decode('utf-8')
    chk('출고상품명' in s and '로케이션' in s, '사방넷 머리글 8열')
    name, size, path = grab(page, '[data-act="xlSales"]', '경리나라.xlsx')
    chk(name.startswith('매출거래명세표_일괄등록_'), '경리나라 20열 내보내기', (name, size))
    with zipfile.ZipFile(path) as z:
        ss = z.read('xl/worksheets/sheet1.xml').decode('utf-8')
    chk('양념 닭갈비' in ss and '한마음식당' in ss, '경리나라 양식에 완제품 판매출고 포함')
    chk(('닭가리' in ss) and ('양념 닭갈비' in ss), '원료육·완제품 매출이 한 양식에')
    name, size, _ = grab(page, '[data-act="xlTax"]', '세금계산서.xlsx')
    chk(name.startswith('세금계산서_발행대상_'), '세금계산서 발행대상 내보내기', (name, size))

    # ---------------- 양식 그대로 올리기(업로드 ↔ 양식 호환)
    page.evaluate("() => App.go('excel','import')")
    page.wait_for_timeout(350)
    csv_path = os.path.join(OUT, '입고_양식_채움.csv')
    with open(csv_path, 'w', encoding='utf-8') as f:
        f.write('구분,품목코드,품목명,세부분류,보관위치,원산지,브랜드,거래처,입고일,소비기한,수량(중량),단가,비고\n')
        f.write('원료육,,등갈비,돈육,냉동고,국내,TEYS,선우프레시,2026-11-25,2027-09-09,10,9500,시험\n')
        f.write('완제품,W00000001,양념 닭갈비,,실온,,,태경,2026-11-25,2027-10-14,8,5630,시험\n')
    page.set_input_files('#xlsFile', csv_path)
    page.wait_for_timeout(700)
    prev = page.inner_text('#xlsPrev')
    chk('원료육' in prev and '완제품' in prev, '양식 CSV를 업로드하면 구분까지 읽는다', prev[:80].replace('\n', '|'))
    chk('등갈비' in prev and '10.00' in prev, '업로드 미리보기 값', prev[:60].replace('\n', '|'))
    STATE['posts'].clear()
    page.click('[data-act="xlsSave"]')
    page.wait_for_timeout(250)
    page.click('.sheet [data-x="ok"]')
    page.wait_for_timeout(1200)
    kinds = [p for p in STATE['posts'] if p[1] in ('tx_apply', 'fp_tx_apply')]
    chk(any('tx_apply' == k[1] for k in kinds) and any('fp_tx_apply' == k[1] for k in kinds),
        '양식 업로드 저장 — 원료육·완제품 각각 저장', [k[1] for k in kinds])

    # 예전 .xls(BIFF)는 안내만 — 조용히 실패하지 않는다
    page.evaluate("() => App.go('excel','')")
    page.wait_for_timeout(400)
    ole = os.path.join(OUT, '예전형식.xls')
    with open(ole, 'wb') as f:
        f.write(b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1' + b'\x00' * 64)
    page.set_input_files('#xlsFile', ole)
    page.wait_for_timeout(600)
    tst = page.inner_text('#toast') if page.query_selector('#toast') else ''
    chk('예전 .xls' in tst, '.xls(BIFF) 업로드에 안내 문구', tst.replace('\n', '|')[:60])

    # ---------------- 매입 전표 직접 입력
    STATE['posts'].clear()
    page.evaluate("() => App.go('settle','voucher')")
    page.wait_for_timeout(300)
    chk('＋ 매입 전표' in page.inner_text('#page'), '매입·매출 화면에 [＋ 매입 전표]')
    page.click('[data-act="vAdd"][data-v="purchase"]')
    page.wait_for_timeout(350)
    chk(page.is_visible('#nvPartner'), '전표 입력 시트')
    page.fill('#nvPartner', '태경')
    page.fill('#nvAmt', '1100000')
    page.fill('#nvNote', '12월 선매입')
    page.click('[data-x="s"]')
    page.wait_for_timeout(600)
    vp = posts('acc_voucher_save')
    ok = bool(vp) and json.loads(vp[-1][2])
    body = json.loads(vp[-1][2]) if vp else {}
    chk(ok and body.get('p_partner') == '태경' and body.get('p_amount') == 1100000 and body.get('p_type') == 'purchase',
        '전표 저장 RPC 인자', body)

    # ---------------- 입고 → 기존 매입 전표 연결
    STATE['posts'].clear()
    page.evaluate("() => App.go('input','in')")
    page.wait_for_timeout(300)
    page.evaluate("() => App.ACTS.io('in')")
    page.wait_for_timeout(400)
    chk(page.is_visible('.in-row'), '입고 시트')
    chk(page.query_selector('.in-row [data-k="vl"]') is not None, '입고 줄에 [매입 전표 연결]')
    row = page.query_selector('.in-row')
    row.query_selector('[data-f="name"]').fill('닭가리')
    row.query_selector('[data-f="kg"]').fill('10')
    row.query_selector('[data-f="exp"]').fill('27.06.30')
    row.query_selector('[data-f="exp"]').press('Tab')
    row.query_selector('[data-f="vendor"]').fill('선우프레시')
    row.query_selector('[data-f="price"]').fill('10500')
    page.wait_for_timeout(200)
    page.click('.in-row [data-k="vl"]')
    page.wait_for_timeout(400)
    ptxt = last_text(page)
    chk('기존 매입 전표에 연결' in ptxt and '태경' in ptxt, '전표 고르기 목록(직접 등록·남은 금액 있는 전표만)')
    chk('남은' in ptxt, '남은 금액 표시')
    page.click('.pick-row')          # 자동 생성 전표(110·111)는 목록에 없고, 직접 등록한 130만 남는다
    page.wait_for_timeout(350)
    label = page.inner_text('.in-row [data-k="vl"]')
    chk('태경' in label, '입고 줄에 연결된 전표 표시', label)
    STATE['posts'].clear()
    page.click('[data-x="save"]')
    page.wait_for_timeout(900)
    applied = posts('tx_apply')
    refl = posts('acc_reflect')
    note = json.loads(applied[-1][2]).get('p_note') if applied else ''
    chk(bool(applied) and '[[VL:' in (note or ''), '저장된 입고 비고에 [[VL:]] 연결', note)
    chk('"vid":131' in (note or '').replace(' ', ''), '연결된 전표 id 131(직접 등록)', note)
    chk(not refl, '연결한 줄은 매입 전표를 새로 만들지 않는다', refl)

    # ---------------- 전표 상세: 연결 표시 + 연결 해제
    page.evaluate("() => App.go('settle','voucher')")
    page.wait_for_timeout(300)
    page.evaluate("() => App.ACTS.voucherSheet(130)")
    page.wait_for_timeout(400)
    stxt = last_text(page)
    chk('연결된 입고' in stxt and '알전각' in stxt, '전표 상세에 연결된 입고 표시(직접 연결)')
    chk('연결 금액' in stxt and '실물 처리' in stxt, '연결 금액·실물 처리 표시')
    STATE['posts'].clear()
    page.click('[data-act="vlUnlink"]')
    page.wait_for_timeout(300)
    page.click('.sheet [data-x="ok"]')
    page.wait_for_timeout(700)
    pat = [p for p in STATE['posts'] if p[0] == 'PATCH' and p[1] == 'tx_logs']
    chk(bool(pat) and '[[VL:' not in json.dumps(pat[-1][2], ensure_ascii=False), '연결 해제가 tx_logs 비고를 지운다', pat[-1][2] if pat else None)
    for _ in range(3):
        page.keyboard.press('Escape'); page.wait_for_timeout(180)
    page.wait_for_timeout(200)
    # 자동 생성 전표는 1:1로 붙어 있다고만 말한다(미입고 금액 오해 없음)
    page.evaluate("() => App.ACTS.voucherSheet(110)")
    page.wait_for_timeout(400)
    atxt = last_text(page)
    chk('자동으로' in atxt and '입고 완료' in atxt and '아직 붙은' not in atxt, '자동 생성 전표 — 실물 1:1 표시', atxt[:60].replace('\n', '|'))
    for _ in range(3):
        page.keyboard.press('Escape'); page.wait_for_timeout(180)

    # ---------------- 표 머리글 우클릭 값 필터
    page.evaluate("() => App.go('settle','voucher')")
    page.wait_for_timeout(350)
    rows_all = page.eval_on_selector_all('table.tbl tbody tr', 'els => els.length')
    th = page.query_selector('th[data-fil="t"]')
    th.click(button='right')
    page.wait_for_timeout(300)
    chk(page.is_visible('.filt-pop'), '머리글 우클릭 → 값 필터 팝업')
    chk('매입' in page.inner_text('.filt-pop'), '값 이름이 한글(매입·매출)')
    page.click('.filt-pop label.fp-row:has-text("매출")')
    page.click('.filt-pop [data-x="ok"]')
    page.wait_for_timeout(400)
    rows_sale = page.eval_on_selector_all('table.tbl tbody tr', 'els => els.length')
    chk(rows_sale < rows_all and rows_sale >= 1, '필터 적용 — 매출만 남는다', (rows_all, rows_sale))
    chk(page.query_selector('th.filtered .fmark') is not None, '필터 걸린 머리글 표시(⏷)')
    page.query_selector('th[data-fil="t"]').click(button='right')
    page.wait_for_timeout(250)
    page.click('.filt-pop [data-x="clear"]')
    page.wait_for_timeout(400)
    chk(page.eval_on_selector_all('table.tbl tbody tr', 'els => els.length') == rows_all, '필터 풀기 — 원래 줄 수')

    # ---------------- v2.5 — 완제품 입고의 투입 원료육 후보(생산완료 시트 대체)
    page.evaluate("() => App.go('input','in')")
    page.wait_for_timeout(300)
    page.evaluate("() => App.ACTS.io('in')")
    page.wait_for_timeout(500)
    page.click('.in-row[data-i="0"] [data-k="kind"][data-v="fg"]')
    page.wait_for_timeout(450)
    chk(page.eval_on_selector_all('.sheet .thaw-link', 'e => e.length') == 0,
        '완제품 입고 — 품목 선택 전에는 투입 원료육 줄이 없다')
    page.fill('.in-row[data-i="0"] [data-f="pname"]', '양념 닭갈비')
    page.wait_for_timeout(400)
    page.click('.in-row[data-i="0"] .combo-pop .combo-row')
    page.wait_for_timeout(450)
    chk(page.inner_text('.sheet .thaw-link .thaw-add') == '+ 원료육 연결', '완제품 입고 — 「+ 원료육 연결」 작은 버튼')
    chk(not page.is_visible('.sheet .thaw-link .thaw-pop'), '투입 원료육 — 목록은 누를 때만 열린다')
    page.click('.sheet .thaw-link .thaw-add')
    page.wait_for_timeout(350)
    ins = page.evaluate("""() => [...document.querySelectorAll('.sheet .thaw-link .tp-row')].map(r => r.innerText.replace(/\\s+/g,' ').trim())""")
    chk(len(ins) >= 1 and any('닭가리' in x for x in ins), '완제품 입고 — 최근 해동 로트 후보', ins)
    chk('고르지 않아도 저장됩니다' in last_text(page), '후보 안내 문구(고르지 않아도 저장)')
    page.keyboard.press('Escape')
    page.wait_for_timeout(250)

    # ---------------- PC 팝업 제목줄 드래그
    page.evaluate("() => App.openSheet({title:'드래그 시험', body:'<p>x</p>'})")
    page.wait_for_timeout(300)
    before = page.evaluate("() => { const a=[...document.querySelectorAll('.sheet')]; const r=a[a.length-1].getBoundingClientRect(); return [r.left, r.top]; }")
    hd = page.query_selector_all('.sheet-h')[-1]
    box = hd.bounding_box()
    page.mouse.move(box['x'] + 60, box['y'] + 12)
    page.mouse.down()
    page.mouse.move(box['x'] + 160, box['y'] + 92, steps=8)
    page.mouse.up()
    page.wait_for_timeout(250)
    after = page.evaluate("() => { const a=[...document.querySelectorAll('.sheet')]; const r=a[a.length-1].getBoundingClientRect(); return [r.left, r.top]; }")
    chk(abs(after[0] - before[0]) > 30 and abs(after[1] - before[1]) > 30, 'PC 팝업 제목줄로 이동', (before, after))
    page.keyboard.press('Escape')

    # ---------------- 금지어
    body = page.inner_text('body')
    bad = {w: body.count(w) for w in ('줄돈', '받을돈', '받을 돈', '줄 돈', '유통기한')}
    chk(sum(bad.values()) == 0, '금지어 0', bad)
    path = os.path.join(OUT, 'PC_엑셀화면.png')
    page.evaluate("() => App.go('excel','')")
    page.wait_for_timeout(300)
    page.screenshot(path=path)
    print('  캡처:', path)


def mobile_pass(b):
    print('== 폰 390x844 =========================================')
    page = new_page(b, 390, 844)
    page.evaluate("() => App.go('stock','raw')")
    page.wait_for_timeout(400)
    chips = page.eval_on_selector_all('.chips button', "els => els.map(e => e.innerText)")
    chk(any('소비기한 임박' in c for c in chips), '폰 재고 정렬 칩', chips)
    first_before = page.eval_on_selector('.mband b', 'e => e.innerText')
    page.click('[data-act="stkMsort"][data-v="e"]')
    page.wait_for_timeout(350)
    first_after = page.eval_on_selector('.mband b', 'e => e.innerText')
    chk(first_before != first_after or first_after == '닭가리', '정렬 칩이 순서를 바꾼다', (first_before, first_after))
    chk(over(page) == 0, '폰 재고 넘침 0', over(page))
    page.evaluate("() => App.go('excel','')")
    page.wait_for_timeout(350)
    chk(over(page) == 0, '폰 엑셀 화면 넘침 0', over(page))
    page.evaluate("() => App.ACTS.xlTemplate && 0")
    page.screenshot(path=os.path.join(OUT, '폰390_재고정렬.png'))
    page.evaluate("() => App.go('input','in')")
    page.wait_for_timeout(300)
    page.evaluate("() => App.ACTS.io('in')")
    page.wait_for_timeout(400)
    w = page.evaluate("() => { const s = document.querySelector('.sheet'); return s ? [s.getBoundingClientRect().width, window.innerWidth] : null; }")
    chk(w and w[0] <= w[1] + 1, '폰 입고 시트가 화면 안', w)
    chk(over(page) == 0, '폰 입고 시트 넘침 0', over(page))
    page.screenshot(path=os.path.join(OUT, '폰390_입고전표연결.png'))
    page.keyboard.press('Escape')


def main():
    serve()
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        try:
            pc_pass(b)
            mobile_pass(b)
        finally:
            b.close()
    print('\n== 결과: 실패 %d개 · JS/콘솔 오류 %d개' % (len(fails), len(errors)))
    for e in errors[:12]:
        print('   !', e)
    for f in fails:
        print('   ×', f)
    return 1 if (fails or errors) else 0


if __name__ == '__main__':
    sys.exit(main())
