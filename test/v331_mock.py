# -*- coding: utf-8 -*-
"""ERP v3.3.1 「검색 조건」 기본값 저장 모의 테스트 — 가짜 Supabase, 운영 데이터를 건드리지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v331_mock.py

검사:
  A. 재고(원료육) — 검색창 오른쪽 [필터] 버튼 · 팝업(제목·안내·행·+조건 추가·추천 칩 8개)
     원산지 2줄(호주 OR 미국) + 육류 돈육 = AND/OR 조합, 적용 칩·배지·×·초기화
  B. 입출고 — 팝업 8항목 · 구분 '입고'로 거르기 · 결과 확인
  C. 품목 — 팝업 9항목 · 하위분류(구분) 필터
  D. 거래처 — 팝업 5항목 · 사업자번호 필터
  E. 1440/1280/390 가로 넘침 0 · 폰 팝업 행 넘침 0 · JS 오류 0 · DB 쓰기 0
  I. 기본값으로 저장(v3.3.1) — 4줄 저장 → 재오픈·새로고침 유지 · 초기화 복원 · 0줄 저장 · 활성 필터 우선
  J. 폰 390 하단 버튼 3개 한 줄(넘침 0) · 0줄 저장
"""
import datetime
import json
import os
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8793
TODAY = datetime.date.today().isoformat()
minus = lambda n: (datetime.date.today() - datetime.timedelta(days=n)).isoformat()
BASE = 'http://127.0.0.1:%d/index.html' % PORT
OUT = '/workspace/downloads/erp-v3-3-1-점검'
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


LOTS = [
    dict(id=1, product_name='삼겹살', vendor='선우프레시', brand='에이엠에이치', origin='호주', meat_type='돈육',
         frozen_qty=100, chilled_qty=40, in_date='2026-11-20', exp_date='2027-11-20', unit_price=10500, major_category='원료육'),
    dict(id=2, product_name='목전지', vendor='미트박스', brand='엠에스', origin='미국', meat_type='돈육',
         frozen_qty=300, chilled_qty=0, in_date='2026-11-10', exp_date='2027-10-02', unit_price=9800, major_category='원료육'),
    dict(id=3, product_name='갈비살', vendor='선우프레시', brand='에이엠에이치', origin='미국', meat_type='우육',
         frozen_qty=500, chilled_qty=0, in_date='2026-10-02', exp_date='2028-09-24', unit_price=18000, major_category='원료육'),
    dict(id=4, product_name='닭가리', vendor='한마음유통', brand='하림', origin='국내', meat_type='계육',
         frozen_qty=80, chilled_qty=0, in_date='2026-11-25', exp_date='2027-05-25', unit_price=6200, major_category='원료육'),
]
LOGS = [
    dict(id=11, tx_date='2026-11-20', tx_type='in', warehouse='F', lot_id=1, product_name='삼겹살', major_category='원료육',
         meat_type='돈육', vendor='선우프레시', in_date='2026-11-20', exp_date='2027-11-20', qty=140, dest_type='',
         dest_detail='', note='', unit_price=10500, total_amount=1470000, worker_name='박한솔', is_manual=True,
         created_at='2026-11-20T01:00:00Z'),
    dict(id=12, tx_date='2026-11-10', tx_type='in', warehouse='F', lot_id=2, product_name='목전지', major_category='원료육',
         meat_type='돈육', vendor='미트박스', in_date='2026-11-10', exp_date='2027-10-02', qty=300, dest_type='',
         dest_detail='', note='', unit_price=9800, total_amount=2940000, worker_name='정사원', is_manual=True,
         created_at='2026-11-10T01:00:00Z'),
    dict(id=19, tx_date=minus(2), tx_type='out', warehouse='C', lot_id=1, product_name='삼겹살', major_category='원료육',
         meat_type='돈육', vendor='', in_date='2026-11-20', exp_date='2027-11-20', qty=20, dest_type='vendor',
         dest_detail='한마음식당', note='', unit_price=16000, total_amount=320000, worker_name='박한솔', is_manual=True,
         created_at=minus(2) + 'T02:00:00Z'),
    dict(id=40, tx_date=TODAY, tx_type='thaw', warehouse='F', lot_id=2, product_name='목전지', major_category='원료육',
         meat_type='돈육', vendor='미트박스', in_date='2026-11-10', exp_date='2027-10-02', qty=20, dest_type='',
         dest_detail='', note='양념용', unit_price=0, total_amount=0, worker_name='정사원', is_manual=True,
         created_at=TODAY + 'T01:00:00Z'),
]
FPS = [
    dict(code='W00000001', name='양념 닭갈비', category='완제품', spec='500g', unit='개', stock=160,
         in_price=2500, out_price=4000, expiry='2027-12-05', supplier='자체생산', active=True),
    dict(code='M00000001', name='일식커리소스-Y 1kg', category='부재료', spec='1kg', unit='개', stock=8,
         in_price=5630, out_price=7000, expiry='2027-10-14', supplier='아이작', active=True),
    dict(code='S00000001', name='진공포장지 20cm', category='부자재', spec='20cm', unit='봉', stock=3,
         in_price=12000, out_price=0, expiry='', supplier='동일팩', active=True),
]
FPLOTS = [
    dict(id=1, code='W00000001', lot_no='P-1', category='완제품', name='양념 닭갈비', spec='500g', unit='개',
         qty=100, in_price=2500, out_price=4000, exp_date='2027-12-05', in_date='2026-11-29', supplier='자체생산', memo=''),
    dict(id=2, code='W00000001', lot_no='P-2', category='완제품', name='양념 닭갈비', spec='500g', unit='개',
         qty=60, in_price=2400, out_price=4000, exp_date='2027-12-08', in_date=TODAY, supplier='한마음식당', memo=''),
    dict(id=4, code='M00000001', lot_no='M-1', category='부재료', name='일식커리소스-Y 1kg', spec='1kg', unit='개',
         qty=8, in_price=5630, out_price=7000, exp_date='2027-10-14', in_date='2026-11-25', supplier='아이작', memo=''),
    dict(id=5, code='S00000001', lot_no='S-1', category='부자재', name='진공포장지 20cm', spec='20cm', unit='봉',
         qty=3, in_price=12000, out_price=0, exp_date='', in_date='2026-11-25', supplier='동일팩', memo=''),
]
FPLOGS = [
    dict(id=51, tx_date='2026-11-28', tx_type='OUT', code='W00000001', name='양념 닭갈비', category='완제품', spec='500g',
         unit='개', qty=6, in_price=0, out_price=4000, amount=24000, expiry='2027-12-05', partner='한마음식당',
         note='', source='manual', worker_name='박한솔', undone=False, lot_id=1, lot_no='P-1', in_date='2026-11-29',
         created_at='2026-11-28T03:00:00Z'),
    dict(id=53, tx_date=TODAY, tx_type='IN', code='W00000001', name='양념 닭갈비', category='완제품', spec='500g',
         unit='개', qty=60, in_price=2400, out_price=0, amount=144000, expiry='2027-12-08', partner='한마음식당',
         note='', source='buy', worker_name='정사원', undone=False, lot_id=2, lot_no='P-2', in_date=TODAY,
         created_at=TODAY + 'T02:00:00Z'),
]
STATE = {'posts': []}


def handler(route, request):
    path = request.url
    if '/auth/v1/token' in path:
        return route.fulfill(json=dict(access_token='mock-access', refresh_token='mock-refresh', expires_in=3600,
                                       user=dict(id='u1', email='tester@mir.co.kr')))
    if '/auth/v1/user' in path:
        return route.fulfill(json=dict(id='u1', email='tester@mir.co.kr'))
    if '/auth/v1/logout' in path:
        return route.fulfill(json={})
    if '/rest/v1/rpc/' in path:
        STATE['posts'].append(('RPC', path.split('/rest/v1/rpc/')[1].split('?')[0]))
        return route.fulfill(json=dict(ok=1, id=999, lot_id=1))
    if '/rest/v1/' in path:
        table = path.split('/rest/v1/')[1].split('?')[0]
        if request.method in ('POST', 'PATCH', 'DELETE'):
            STATE['posts'].append((request.method, table))
            return route.fulfill(json=[dict(id=902)])
        data = {'lots': LOTS, 'tx_logs': LOGS, 'fp_products': FPS, 'fp_logs': FPLOGS, 'fp_lots': FPLOTS,
                'acc_vouchers': [], 'acc_payments': [], 'acc_expenses': [], 'audit_logs': []}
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
    page.wait_for_timeout(700)


def new_page(b, w, h, mobile=False):
    page = b.new_page(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile)
    page.on('pageerror', lambda e: errors.append('pageerror:' + str(e)))
    page.on('console', lambda m: errors.append('console:' + m.text) if m.type == 'error' else None)
    page.route('**/gzufnyglmvgzqltepock.supabase.co/**', handler)
    page.goto(BASE, wait_until='domcontentloaded')
    page.wait_for_timeout(400)
    login(page)
    return page


def over(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def rows_text(page):
    return page.evaluate("() => (document.querySelector('#page table.tbl tbody')||{}).innerText || document.querySelector('#page').innerText")


def sheet_text(page):
    return page.evaluate("() => { var a = document.querySelectorAll('.sheet'); return a.length ? a[a.length-1].innerText : ''; }")


def set_row(page, i, field, value):
    """팝업 i번째 줄: 항목 선택 + 값 입력"""
    sel = page.query_selector_all('.sheet .frow .fsel')[i]
    sel.select_option(field)
    page.wait_for_timeout(120)
    inp = page.query_selector_all('.sheet .frow .fval')[i]
    inp.fill(value)


def go_stock_raw(page):
    page.click(".mod:has-text('원료육') .mi:has-text('재고')")
    page.wait_for_timeout(600)


# ------------------------------------------------------------------ A
def pc_a(b):
    print('== A. 재고(원료육) 검색 조건 — 검색창 오른쪽 [필터] · AND/OR =================')
    page = new_page(b, 1440, 900)
    go_stock_raw(page)
    chk(page.query_selector('.fbtn') is not None, '재고에 [필터] 버튼')
    pos = page.evaluate("""() => {
        var s = document.querySelector('#page .search').getBoundingClientRect();
        var f = document.querySelector('#page .fbtn').getBoundingClientRect();
        return [Math.round(s.left), Math.round(s.right), Math.round(f.left), Math.round(f.top - s.top)];
    }""")
    chk(pos[2] >= pos[1] - 2 and abs(pos[3]) < 4, '필터 버튼이 검색창 바로 오른쪽', pos)

    page.click('.fbtn')
    page.wait_for_timeout(450)
    st = sheet_text(page)
    chk('검색 조건' in st, '팝업 제목 「검색 조건」')
    chk('필요한 조건만 추가해서 사용하세요.' in st, '안내 줄')
    chk('＋ 조건 추가' in st, '+ 조건 추가 버튼')
    chk('추가할 검색 조건' in st, '추가할 검색 조건 섹션')
    quick = page.eval_on_selector_all('.sheet .fquick .fq', 'els => els.map(e => e.innerText.trim())')
    chk(quick == ['품명', '육류', '원산지', '업체', '브랜드', '보관창고', '상태', '품목코드'], '재고 추천 칩 8개', quick)
    opts = page.eval_on_selector_all('.sheet .frow .fsel', 'els => els.length ? [...els[0].options].map(o => o.text) : []')
    chk(opts[1:] == quick, '항목 선택 목록 = 추천 칩', opts)
    page.click('.sheet .fq:has-text("원산지")')
    page.wait_for_timeout(200)
    page.click('.sheet .fq:has-text("원산지")')
    page.wait_for_timeout(200)
    chk(len(page.query_selector_all('.sheet .frow')) == 2, '같은 항목을 두 번 누르면 줄이 둘(OR)', len(page.query_selector_all('.sheet .frow')))
    page.click('.sheet .fq:has-text("육류")')
    page.wait_for_timeout(200)
    chk(len(page.query_selector_all('.sheet .frow')) == 3, '다른 항목 칩으로 세 번째 줄', len(page.query_selector_all('.sheet .frow')))

    # 1줄: 원산지(빈 줄 재사용) → 호주, 2줄: 원산지 → 미국, 3줄: 육류 → 돈육
    set_row(page, 0, 'o', '호주')
    set_row(page, 1, 'o', '미국')
    set_row(page, 2, 'mt', '돈육')
    # datalist 연결 확인
    dl = page.evaluate("() => document.querySelectorAll('.sheet .frow .fval')[0].getAttribute('list')")
    chk(dl == 'fdl_stock_o', '원산지 칸에 추천 목록(datalist) 연결', dl)
    vals = page.eval_on_selector_all('#fdl_stock_o option', 'els => els.map(e => e.value)')
    chk('호주' in vals and '미국' in vals, '추천값에 실제 원산지', vals)
    page.screenshot(path=OUT + '/mock_A_재고_필터팝업.png')
    page.click('.sheet [data-x="apply"]')
    page.wait_for_timeout(500)
    txt = rows_text(page)
    chk('삼겹살' in txt and '목전지' in txt, '호주 OR 미국 + 돈육 → 삼겹살·목전지', txt[:80])
    chk('갈비살' not in txt and '닭가리' not in txt, '우육·계육 줄은 빠짐')
    chk(page.evaluate("() => App.fActive('stock')") == 3, '적용 조건 3개')
    badge = page.inner_text('.fbtn .fnum') if page.query_selector('.fbtn .fnum') else ''
    chk(badge == '3', '필터 버튼에 건수 배지 3', badge)
    chips = page.eval_on_selector_all('.fchips .fchip', 'els => els.map(e => e.innerText.replace(/\\s+/g, " ").trim())')
    chk(len(chips) == 3 and '원산지: 호주' in chips[0], '적용 조건 칩', chips)

    # × 로 한 줄 빼기
    page.click('.fchips .fchip:nth-child(2) .fx')
    page.wait_for_timeout(400)
    chk(page.evaluate("() => App.fActive('stock')") == 2, '칩 × → 조건 2개')
    txt = rows_text(page)
    chk('목전지' not in txt and '삼겹살' in txt, '미국 조건을 빼면 삼겹살만')
    page.screenshot(path=OUT + '/mock_A_재고_필터적용.png')

    # 초기화
    page.click('.fclear')
    page.wait_for_timeout(400)
    chk(page.evaluate("() => App.fActive('stock')") == 0, '초기화 → 조건 0')
    chk('갈비살' in rows_text(page), '초기화 뒤 전체 다시 표시')
    chk(page.query_selector('.fchips') is None, '초기화 뒤 칩 없음')
    return page


# ------------------------------------------------------------------ B
def pc_b(page):
    print('== B. 입출고 검색 조건 =================')
    page.click(".mod:has-text('원료육') .mi:has-text('입출고')")
    page.wait_for_timeout(700)
    chk(page.query_selector('.filterbar .fbtn') is not None, '입출고 필터 줄에 [필터]')
    page.click('.filterbar .fbtn')
    page.wait_for_timeout(450)
    quick = page.eval_on_selector_all('.sheet .fquick .fq', 'els => els.map(e => e.innerText.trim())')
    chk(quick == ['품명', '분류', '구분', '창고', '거래처·출고처', '작업자', '비고', '로트'], '입출고 항목 8개', quick)
    page.screenshot(path=OUT + '/mock_B_입출고_필터팝업.png')
    page.click('.sheet .fq:has-text("구분")')
    page.wait_for_timeout(200)
    set_row(page, 0, 'kind', '입고')
    page.click('.sheet [data-x="apply"]')
    page.wait_for_timeout(500)
    kinds = page.eval_on_selector_all('#page table.tbl tbody tr td:nth-child(2)', 'els => [...new Set(els.map(e => e.innerText.trim()))]')
    chk(kinds == ['입고'], '구분=입고 → 입고 줄만', kinds)
    page.click('.fclear')
    page.wait_for_timeout(400)
    # 거래처·출고처
    page.click('.filterbar .fbtn')
    page.wait_for_timeout(400)
    page.click('.sheet .fq:has-text("거래처·출고처")')
    page.wait_for_timeout(200)
    set_row(page, 0, 'partner', '한마음식당')
    page.click('.sheet [data-x="apply"]')
    page.wait_for_timeout(500)
    txt = rows_text(page)
    chk('한마음식당' in txt and '삼겹살' in txt, '거래처·출고처 = 한마음식당', txt[:80])
    page.click('.fclear')
    page.wait_for_timeout(400)


# ------------------------------------------------------------------ C
def pc_c(page):
    print('== C. 품목 검색 조건 =================')
    page.click(".mod:has-text('기초·관리') .mi:has-text('품목')")
    page.wait_for_timeout(700)
    chk(page.query_selector('.fbtn') is not None, '품목에 [필터]')
    page.click('.fbtn')
    page.wait_for_timeout(450)
    quick = page.eval_on_selector_all('.sheet .fquick .fq', 'els => els.map(e => e.innerText.trim())')
    chk(quick == ['품목코드', '분류', '하위분류', '품명', '규격', '단위', '원산지', '브랜드', '보관방법'], '품목 항목 9개', quick)
    page.screenshot(path=OUT + '/mock_C_품목_필터팝업.png')
    page.click('.sheet .fq:has-text("분류")')
    page.wait_for_timeout(200)
    set_row(page, 0, 'grp', '완제품')
    page.click('.sheet [data-x="apply"]')
    page.wait_for_timeout(500)
    txt = rows_text(page)
    chk('양념 닭갈비' in txt and '삼겹살' not in txt and '일식커리소스' not in txt, '분류=완제품', txt[:80])
    page.click('.fclear')
    page.wait_for_timeout(400)
    # 원산지로 원료육만
    page.click('.fbtn')
    page.wait_for_timeout(400)
    page.click('.sheet .fq:has-text("원산지")')
    page.wait_for_timeout(200)
    set_row(page, 0, 'o', '미국')
    page.click('.sheet [data-x="apply"]')
    page.wait_for_timeout(500)
    txt = rows_text(page)
    chk('목전지' in txt and '갈비살' in txt and '삼겹살' not in txt, '원산지=미국 → 원료육 품목', txt[:80])
    page.click('.fclear')
    page.wait_for_timeout(400)


# ------------------------------------------------------------------ D
def pc_d(page):
    print('== D. 거래처 검색 조건 =================')
    page.click(".mod:has-text('기초·관리') .mi:has-text('거래처')")
    page.wait_for_timeout(800)
    chk(page.query_selector('.fbtn') is not None, '거래처에 [필터]')
    page.click('.fbtn')
    page.wait_for_timeout(450)
    quick = page.eval_on_selector_all('.sheet .fquick .fq', 'els => els.map(e => e.innerText.trim())')
    chk(quick == ['거래처명', '사업자번호', '담당자', '연락처', '비고'], '거래처 항목 5개', quick)
    # 실제 거래처 목록에서 사업자번호 하나를 골라 건다
    pv = page.evaluate("() => { var r = App.partnerRows().filter(x => x.a && x.a.length > 5)[0]; return r ? {n: r.n, a: r.a} : null; }")
    chk(pv is not None, '거래처 데이터에 사업자번호 있는 곳', pv)
    page.click('.sheet .fq:has-text("사업자번호")')
    page.wait_for_timeout(200)
    set_row(page, 0, 'a', pv['a'])
    page.click('.sheet [data-x="apply"]')
    page.wait_for_timeout(500)
    cnt = page.evaluate("() => document.querySelectorAll('#ptList .pick-row').length")
    chk(cnt >= 1, '사업자번호로 1곳 이상', cnt)
    first = page.eval_on_selector('#ptList .pick-row .pr-n', 'e => e.innerText.trim()')
    chk(pv['n'][:4] in first, '걸러진 곳이 그 거래처', [pv['n'], first])
    page.screenshot(path=OUT + '/mock_D_거래처_필터적용.png')
    page.click('.fclear')
    page.wait_for_timeout(400)


# ------------------------------------------------------------------ G
def pc_g(page):
    print('== G. 재고 전체·완제품 탭 · 입출고 창고 =================')
    page.click(".mod:has-text('원료육') .mi:has-text('재고')")
    page.wait_for_timeout(600)
    page.click('.vtab:has-text("전체")')
    page.wait_for_timeout(500)
    page.click('.fbtn')
    page.wait_for_timeout(400)
    page.click('.sheet .fq:has-text("원산지")')
    page.wait_for_timeout(200)
    set_row(page, 0, 'o', '미국')
    page.click('.sheet [data-x="apply"]')
    page.wait_for_timeout(500)
    txt = page.inner_text('#page')
    chk('목전지' in txt and '갈비살' in txt and '삼겹살' not in txt and '닭가리' not in txt, '전체 탭 원산지=미국', txt[:120])
    page.click('.fclear')
    page.wait_for_timeout(400)
    page.click('.vtab:has-text("완제품")')
    page.wait_for_timeout(500)
    page.click('.fbtn')
    page.wait_for_timeout(400)
    page.click('.sheet .fq:has-text("품목코드")')
    page.wait_for_timeout(200)
    set_row(page, 0, 'code', 'W00000001')
    page.click('.sheet [data-x="apply"]')
    page.wait_for_timeout(500)
    txt = page.inner_text('#page')
    chk('양념 닭갈비' in txt, '완제품 탭 품목코드 필터', txt[:80])
    page.click('.fclear')
    page.wait_for_timeout(400)
    # 입출고 창고
    page.click(".mod:has-text('원료육') .mi:has-text('입출고')")
    page.wait_for_timeout(700)
    page.click('.filterbar .fbtn')
    page.wait_for_timeout(400)
    page.click('.sheet .fq:has-text("창고")')
    page.wait_for_timeout(200)
    set_row(page, 0, 'wh', '냉장')
    page.click('.sheet [data-x="apply"]')
    page.wait_for_timeout(500)
    kinds = page.eval_on_selector_all('#page table.tbl tbody tr td:nth-child(2)', 'els => [...new Set(els.map(e => e.innerText.trim()))]')
    chk(kinds == ['출고'], '창고=냉장 → 냉장(출고) 줄만', kinds)
    page.click('.fclear')
    page.wait_for_timeout(400)


# ------------------------------------------------------------------ H
def pc_h(page):
    print('== H. 소비기한 임박의 검색 조건 =================')
    page.click(".mod:has-text('원료육') .mi:has-text('재고')")
    page.wait_for_timeout(600)
    page.click('.vtab:has-text("소비기한 임박")')
    page.wait_for_timeout(700)
    chk(page.query_selector('.fbtn') is not None, '소비기한 임박에도 [필터]')
    page.click('.fbtn')
    page.wait_for_timeout(400)
    quick = page.eval_on_selector_all('.sheet .fquick .fq', 'els => els.map(e => e.innerText.trim())')
    chk(quick == ['품명', '분류', '보관창고', '업체', '상태'], '소비기한 항목 5개', quick)
    page.click('.sheet .fq:has-text("상태")')
    page.wait_for_timeout(200)
    set_row(page, 0, 'status', '미등록')
    page.click('.sheet [data-x="apply"]')
    page.wait_for_timeout(500)
    txt = page.inner_text('#page')
    chk('진공포장지' in txt and '삼겹살' not in txt, '상태=미등록 → 기한 없는 로트만', txt[:100])
    page.click('.fclear')
    page.wait_for_timeout(400)


# ------------------------------------------------------------------ E
def pc_e(page):
    print('== E. 넘침 · 오류 · 쓰기 =================')
    page.set_viewport_size({'width': 1280, 'height': 720})
    page.wait_for_timeout(500)
    chk(over(page) == 0, '1280 거래처 넘침 0', over(page))
    go_stock_raw(page)
    chk(over(page) == 0, '1280 재고 넘침 0', over(page))
    page.click('.fbtn')
    page.wait_for_timeout(300)
    chk(over(page) == 0, '1280 팝업 넘침 0', over(page))
    page.keyboard.press('Escape')
    page.set_viewport_size({'width': 1440, 'height': 900})
    page.wait_for_timeout(300)
    chk(errors == [], 'JS 오류 0', errors[:3])
    chk(len(STATE['posts']) == 0, '필터 조작으로 DB 쓰기 0건', STATE['posts'])


# ------------------------------------------------------------------ F
def mob(b):
    print('== F. 폰 390×844 =================')
    page = new_page(b, 390, 844, True)
    page.click(".tabbar button:has-text('재고')")
    page.wait_for_timeout(700)
    chk(page.query_selector('.fbtn') is not None, '폰 재고에 [필터]')
    chk(over(page) == 0, '390 재고 넘침 0', over(page))
    page.click('.fbtn')
    page.wait_for_timeout(500)
    chk('검색 조건' in sheet_text(page), '폰 팝업 열림')
    row_over = page.evaluate("""() => {
        var r = document.querySelector('.sheet .frow');
        return r ? r.scrollWidth - r.clientWidth : -1;
    }""")
    chk(row_over == 0, '팝업 조건 줄 가로 넘침 0', row_over)
    chk(over(page) == 0, '390 팝업 넘침 0', over(page))
    page.screenshot(path=OUT + '/mock_F_폰_필터팝업.png')
    page.click('.sheet .fq:has-text("원산지")')
    page.wait_for_timeout(200)
    set_row(page, 0, 'o', '호주')
    page.click('.sheet [data-x="apply"]')
    page.wait_for_timeout(500)
    chk(page.evaluate("() => App.fActive('stock')") == 1, '폰에서 조건 적용')
    txt = page.inner_text('#page')
    chk('삼겹살' in txt and '목전지' not in txt, '폰 카드도 걸러짐', txt[:80])
    chk(over(page) == 0, '390 조건 적용 뒤 넘침 0', over(page))
    page.screenshot(path=OUT + '/mock_F_폰_필터적용.png')


# ------------------------------------------------------------------ I
FDEF_MAIL = 'tester@mir.co.kr'
WANT4 = [{'f': 'o', 'v': '호주'}, {'f': 'mt', 'v': '돈육'}, {'f': 'v', 'v': '선우프레시'}, {'f': 'b', 'v': ''}]


def fdef_key(scope):
    return 'mirs.v33.fdef.%s.%s' % (FDEF_MAIL, scope)


def ls_get(page, key):
    return page.evaluate('(k) => localStorage.getItem(k)', key)


def popup_rows(page):
    return page.evaluate("""() => [...document.querySelectorAll('.sheet .frow')].map(r => ({
        f: r.querySelector('.fsel').value, v: r.querySelector('.fval').value }))""")


def open_f(page):
    page.click('.fbtn')
    page.wait_for_timeout(450)


def close_sheet(page):
    page.keyboard.press('Escape')
    page.wait_for_timeout(320)


def drop_all_rows(page):
    for _ in range(12):
        dels = page.query_selector_all('.sheet .frow .fdel')
        if not dels:
            break
        dels[0].click()
        page.wait_for_timeout(110)


def toast_text(page):
    return page.evaluate("() => { var t = document.querySelector('#toast'); return t ? t.innerText.trim() : ''; }")


def pc_i(page):
    print('== I. 기본 검색 조건 저장 (v3.3.1) =================')
    page.evaluate("() => Object.keys(localStorage).filter(k => k.indexOf('mirs.v33.fdef.') === 0).forEach(k => localStorage.removeItem(k))")
    page.set_viewport_size({'width': 1440, 'height': 900})
    go_stock_raw(page)
    if page.query_selector('.fclear'):
        page.click('.fclear')
        page.wait_for_timeout(400)

    k = page.evaluate("() => App.fDefKey('stock')")
    chk(k == fdef_key('stock'), 'localStorage 키 = 계정이메일·화면별', k)

    open_f(page)
    foot = page.eval_on_selector_all('.sheet .sheet-f .btn', 'els => els.map(e => e.innerText.trim())')
    chk(foot == ['초기화', '기본값으로 저장', '검색'], '팝업 하단 버튼 3개 (초기화·기본값으로 저장·검색)', foot)
    chk(popup_rows(page) == [{'f': '', 'v': ''}], '저장한 기본값 없는 화면은 빈 1줄', popup_rows(page))
    chk(ls_get(page, fdef_key('stock')) is None, '아직 저장값 없음', ls_get(page, fdef_key('stock')))

    # 4개 항목 담기 — 원산지(값) · 육류(값) · 업체(값) · 브랜드(값 없음)
    for name in ['원산지', '육류', '업체', '브랜드']:
        page.click('.sheet .fq:has-text("%s")' % name)
        page.wait_for_timeout(160)
    chk(len(popup_rows(page)) == 4, '조건 4줄', len(popup_rows(page)))
    set_row(page, 0, 'o', '호주')
    set_row(page, 1, 'mt', '돈육')
    set_row(page, 2, 'v', '선우프레시')
    page.screenshot(path=OUT + '/mock_I1_기본값저장_4줄_저장전.png')

    page.click('.sheet [data-x="saveDef"]')
    page.wait_for_timeout(400)
    tt = toast_text(page)
    chk('기본 검색 조건을 저장했습니다. (4개)' in tt, '저장 토스트 「기본 검색 조건을 저장했습니다. (4개)」', tt)
    chk(page.query_selector('.sheet') is not None, '저장해도 팝업이 닫히지 않음')
    raw = ls_get(page, fdef_key('stock'))
    chk(raw is not None, 'localStorage에 저장됨', raw)
    try:
        got = json.loads(raw) if raw else None
    except Exception:
        got = None
    chk(got == WANT4, '저장 내용 = 4줄 {f,v} 그대로 (빈 값 줄 포함)', got)

    close_sheet(page)
    open_f(page)
    chk(popup_rows(page) == WANT4, '닫고 재오픈 → 4줄 그대로', popup_rows(page))

    # 초기화 → 저장한 기본값으로 복원
    page.query_selector_all('.sheet .frow .fval')[0].fill('미국')
    page.wait_for_timeout(150)
    page.click('.sheet [data-x="reset"]')
    page.wait_for_timeout(350)
    chk(popup_rows(page) == WANT4, '팝업 초기화 → 저장한 기본값 4줄로 복원', popup_rows(page))
    close_sheet(page)

    # 새로고침 뒤에도 유지
    page.reload(wait_until='domcontentloaded')
    page.wait_for_timeout(1400)
    if page.is_visible('#loginView'):
        login(page)
    for _ in range(40):
        if page.evaluate("() => (window.App && App.S.booted) ? App.S.ST.lots.length : 0") > 0:
            break
        page.wait_for_timeout(250)
    page.wait_for_timeout(700)
    go_stock_raw(page)
    open_f(page)
    chk(popup_rows(page) == WANT4, '새로고침(재로그인) 뒤에도 4줄 유지', popup_rows(page))
    # 값 있는 3개만 실제 검색에 걸린다
    page.click('.sheet [data-x="apply"]')
    page.wait_for_timeout(600)
    chk(page.evaluate("() => App.fActive('stock')") == 3, '저장 기본값으로 검색 → 값 있는 3개 적용')
    txt = rows_text(page)
    chk('삼겹살' in txt and '목전지' not in txt, '저장 기본값 검색 결과(호주+돈육+선우프레시 → 삼겹살)', txt[:80])
    page.click('.fclear')
    page.wait_for_timeout(400)

    # ---- 0줄 저장
    open_f(page)
    drop_all_rows(page)
    chk(popup_rows(page) == [], '모든 줄 × → 0줄', len(popup_rows(page)))
    chk(page.evaluate("() => { var e = document.querySelector('#fEmpty'); return e && !e.hidden; }") is True, '0줄일 때 안내 문구', '')
    page.click('.sheet [data-x="saveDef"]')
    page.wait_for_timeout(400)
    chk('(0개)' in toast_text(page), '0줄 저장 토스트', toast_text(page))
    chk(ls_get(page, fdef_key('stock')) == '[]', '0줄은 []로 저장', ls_get(page, fdef_key('stock')))
    page.screenshot(path=OUT + '/mock_I2_기본값저장_0줄.png')
    close_sheet(page)
    open_f(page)
    chk(popup_rows(page) == [], '닫고 재오픈 → 0줄 유지', len(popup_rows(page)))
    # 0줄에서 빠른 칩으로 바로 추가
    page.click('.sheet .fq:has-text("원산지")')
    page.wait_for_timeout(250)
    chk(popup_rows(page) == [{'f': 'o', 'v': ''}], '0줄에서도 칩으로 바로 추가', popup_rows(page))
    set_row(page, 0, 'o', '미국')
    page.click('.sheet [data-x="apply"]')
    page.wait_for_timeout(600)
    chk(page.evaluate("() => App.fActive('stock')") == 1, '0줄 기본값에서 1조건 검색')

    # ---- 활성 필터 우선 (기본값 0줄보다 적용 중 필터가 먼저)
    open_f(page)
    chk(popup_rows(page) == [{'f': 'o', 'v': '미국'}], '적용 중 필터가 기본값보다 먼저 보임', popup_rows(page))
    page.click('.sheet [data-x="reset"]')
    page.wait_for_timeout(320)
    chk(popup_rows(page) == [], '적용 중이라도 팝업 초기화 → 저장 기본값 0줄', len(popup_rows(page)))
    close_sheet(page)
    chk(page.evaluate("() => App.fActive('stock')") == 1, '닫기만 하면 적용 필터는 그대로')
    page.click('.fclear')
    page.wait_for_timeout(400)
    open_f(page)
    chk(popup_rows(page) == [], '필터 지운 뒤 열면 저장 기본값 0줄', len(popup_rows(page)))
    close_sheet(page)

    # ---- 화면(scope)별로 따로
    page.click(".mod:has-text('기초·관리') .mi:has-text('품목')")
    page.wait_for_timeout(800)
    open_f(page)
    chk(popup_rows(page) == [{'f': '', 'v': ''}], '다른 화면(품목)은 영향 없음 — 빈 1줄', popup_rows(page))
    page.click('.sheet .fq:has-text("분류")')
    page.wait_for_timeout(200)
    set_row(page, 0, 'grp', '완제품')
    page.click('.sheet [data-x="saveDef"]')
    page.wait_for_timeout(400)
    chk(ls_get(page, fdef_key('items')) is not None, '품목도 따로 저장 (키 %s)' % fdef_key('items'))
    chk(ls_get(page, fdef_key('stock')) == '[]', '재고 키는 그대로 []', ls_get(page, fdef_key('stock')))
    close_sheet(page)
    page.click(".mod:has-text('원료육') .mi:has-text('재고')")
    page.wait_for_timeout(700)
    open_f(page)
    chk(popup_rows(page) == [], '재고는 여전히 0줄 기본값', len(popup_rows(page)))
    close_sheet(page)
    page.screenshot(path=OUT + '/mock_I3_기본값저장_재고화면.png')


# ------------------------------------------------------------------ J
def mob_j(b):
    print('== J. 폰 390 하단 버튼 3개 · 0줄 저장 =================')
    page = new_page(b, 390, 844, True)
    page.click(".tabbar button:has-text('재고')")
    page.wait_for_timeout(800)
    open_f(page)
    foot = page.eval_on_selector_all('.sheet .sheet-f .btn', 'els => els.map(e => e.innerText.trim())')
    chk(foot == ['초기화', '기본값으로 저장', '검색'], '폰 하단 버튼 3개', foot)
    geo = page.evaluate("""() => {
        var f = document.querySelector('.sheet .sheet-f');
        var bs = [...f.querySelectorAll('.btn')];
        var r = f.getBoundingClientRect();
        return { over: f.scrollWidth - f.clientWidth,
                 same: bs.every(b => Math.abs(b.getBoundingClientRect().top - bs[0].getBoundingClientRect().top) < 2),
                 inside: bs.every(b => b.getBoundingClientRect().right <= r.right + 0.5 && b.getBoundingClientRect().left >= r.left - 0.5),
                 w: bs.map(b => Math.round(b.getBoundingClientRect().width)), fw: Math.round(r.width) };
    }""")
    chk(geo['over'] == 0 and geo['same'] and geo['inside'], '390에서 버튼 3개가 한 줄·넘침 0', geo)
    chk(over(page) == 0, '390 팝업 넘침 0', over(page))
    chk(popup_rows(page) == [{'f': '', 'v': ''}], '폰도 저장값 없으면 빈 1줄', popup_rows(page))
    page.click('.sheet .fq:has-text("원산지")')
    page.wait_for_timeout(200)
    set_row(page, 0, 'o', '호주')
    page.click('.sheet [data-x="saveDef"]')
    page.wait_for_timeout(400)
    chk('(1개)' in toast_text(page), '폰에서 기본값 저장 토스트', toast_text(page))
    page.screenshot(path=OUT + '/mock_J1_폰_기본값저장.png')
    close_sheet(page)
    open_f(page)
    chk(popup_rows(page) == [{'f': 'o', 'v': '호주'}], '폰 재오픈 1줄 유지', popup_rows(page))
    drop_all_rows(page)
    page.click('.sheet [data-x="saveDef"]')
    page.wait_for_timeout(400)
    chk('(0개)' in toast_text(page), '폰 0줄 저장', toast_text(page))
    chk(over(page) == 0, '390 0줄 팝업 넘침 0', over(page))
    page.screenshot(path=OUT + '/mock_J2_폰_0줄.png')
    close_sheet(page)
    open_f(page)
    chk(popup_rows(page) == [], '폰 재오픈 0줄 유지', len(popup_rows(page)))
    page.screenshot(path=OUT + '/mock_J3_폰_0줄_재오픈.png')
    page.keyboard.press('Escape')
    page.wait_for_timeout(300)


def main():
    serve()
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = pc_a(b)
        pc_b(page)
        pc_c(page)
        pc_d(page)
        pc_g(page)
        pc_h(page)
        pc_e(page)
        pc_i(page)
        page.close()
        mob(b)
        mob_j(b)
        b.close()
    print('\n결과: 실패 %d · JS 오류 %d' % (len(fails), len(errors)))
    if errors:
        print('오류:', errors[:5])
    if fails:
        print('실패:', fails)
        sys.exit(1)


if __name__ == '__main__':
    main()
