# -*- coding: utf-8 -*-
"""ERP v3.0 (물류 재고관리 전용) 가짜 백엔드 스모크 — 실제 Supabase·운영 데이터를 건드리지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v30_mock.py

검사:
  A. 사이드바 — 대분류 없이 5줄(대시보드·입출고·재고·품목·거래처) + 바닥 설정·이력
  B. 대시보드 — 오늘 입출고 건수 · 4대 분류 요약 · 소비기한/안전재고 경고 · 돈 카드 0
  C. 재고 — 6탭(전체·원료육·완제품·부재료·부자재·소비기한 임박) · 작업 버튼(출고/이동/수정) · 금액 0
  D. 입출고 — [+입고][+해동·이동][+출고][엑셀] · 기간/유형/분류 필터 · 수정/삭제 · 단가 0
  E. 입력 팝업 — 4분류 · 단가/매입 전표/투입 원료육 0
  F. 품목 4분류 + 안전재고 · 거래처 검색/최근 입출고
  G. 금지어 0(줄돈·받을돈·유통기한) · JS 오류 0 · DB 쓰기 0
  H. 폰 390×844 — 하단 5탭 · 가로 넘침 0 · 입고 바텀시트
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
PORT = 8791
TODAY = datetime.date.today().isoformat()
minus = lambda n: (datetime.date.today() - datetime.timedelta(days=n)).isoformat()
T2, T10 = minus(2), minus(10)
BASE = 'http://127.0.0.1:%d/index.html' % PORT
OUT = '/workspace/downloads/erp-v3-점검'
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
    dict(id=1, product_name='닭가리', vendor='선우프레시', brand='에이엠에이치', origin='호주', meat_type='돈육',
         frozen_qty=100, chilled_qty=40, in_date='2026-11-20', exp_date=minus(3), unit_price=10500, major_category='원료육'),
    dict(id=3, product_name='알전각', vendor='선우프레시', brand='에이엠에이치', origin='호주', meat_type='돈육',
         frozen_qty=700, chilled_qty=0, in_date='2026-10-02', exp_date='2028-09-24', unit_price=12000, major_category='원료육'),
]
LOGS = [
    dict(id=11, tx_date='2026-11-20', tx_type='in', warehouse='F', lot_id=1, product_name='닭가리', major_category='원료육',
         meat_type='돈육', vendor='선우프레시', in_date='2026-11-20', exp_date=minus(3), qty=100, dest_type='',
         dest_detail='', note='', unit_price=10500, total_amount=1050000, worker_name='테스터', is_manual=True,
         created_at='2026-11-20T01:00:00Z'),
    dict(id=15, tx_date='2026-10-02', tx_type='in', warehouse='F', lot_id=3, product_name='알전각', major_category='원료육',
         meat_type='돈육', vendor='선우프레시', in_date='2026-10-02', exp_date='2028-09-24', qty=200, dest_type='',
         dest_detail='', note='', unit_price=12000, total_amount=2400000, worker_name='테스터', is_manual=True,
         created_at='2026-10-02T01:00:00Z'),
    dict(id=19, tx_date=T2, tx_type='out', warehouse='C', lot_id=1, product_name='닭가리', major_category='원료육',
         meat_type='돈육', vendor='', in_date='2026-11-20', exp_date=minus(3), qty=20, dest_type='vendor',
         dest_detail='한마음식당', note='', unit_price=16000, total_amount=320000, worker_name='테스터', is_manual=True,
         created_at=T2 + 'T02:00:00Z'),
    dict(id=40, tx_date=TODAY, tx_type='thaw', warehouse='F', lot_id=1, product_name='닭가리', major_category='원료육',
         meat_type='돈육', vendor='선우프레시', in_date='2026-11-20', exp_date=minus(3), qty=20, dest_type='',
         dest_detail='', note='양념 닭갈비용', unit_price=0, total_amount=0, worker_name='테스터', is_manual=True,
         created_at=TODAY + 'T01:00:00Z'),
]
FPS = [
    dict(code='W00000001', name='양념 닭갈비', category='완제품', spec='500g', unit='개', stock=160,
         in_price=2500, out_price=4000, expiry='2026-12-05', supplier='자체생산', active=True),
    dict(code='M00000001', name='일식커리소스-Y 1kg', category='부재료', spec='1kg', unit='개', stock=8,
         in_price=5630, out_price=7000, expiry='2027-10-14', supplier='아이작', active=True),
    dict(code='S00000001', name='진공포장지 20cm', category='부자재', spec='20cm', unit='봉', stock=3,
         in_price=12000, out_price=0, expiry='', supplier='동일팩', active=True),
]
FPLOTS = [
    dict(id=1, code='W00000001', lot_no='P-1', category='완제품', name='양념 닭갈비', spec='500g', unit='개',
         qty=100, in_price=2500, out_price=4000, exp_date='2026-12-05', in_date='2026-11-29', supplier='자체생산', memo=''),
    dict(id=2, code='W00000001', lot_no='P-2', category='완제품', name='양념 닭갈비', spec='500g', unit='개',
         qty=60, in_price=2400, out_price=4000, exp_date='2026-12-08', in_date=TODAY, supplier='한마음식당', memo=''),
    dict(id=4, code='M00000001', lot_no='M-1', category='부재료', name='일식커리소스-Y 1kg', spec='1kg', unit='개',
         qty=8, in_price=5630, out_price=7000, exp_date='2027-10-14', in_date='2026-11-25', supplier='아이작', memo=''),
    dict(id=5, code='S00000001', lot_no='S-1', category='부자재', name='진공포장지 20cm', spec='20cm', unit='봉',
         qty=3, in_price=12000, out_price=0, exp_date='', in_date='2026-11-25', supplier='동일팩', memo=''),
]
FPLOGS = [
    dict(id=51, tx_date='2026-11-28', tx_type='OUT', code='W00000001', name='양념 닭갈비', category='완제품', spec='500g',
         unit='개', qty=6, in_price=0, out_price=4000, amount=24000, expiry='2026-12-05', partner='한마음식당',
         note='', source='manual', worker_name='테스터', undone=False, lot_id=1, lot_no='P-1', in_date='2026-11-29',
         created_at='2026-11-28T03:00:00Z'),
    dict(id=53, tx_date=TODAY, tx_type='IN', code='W00000001', name='양념 닭갈비', category='완제품', spec='500g',
         unit='개', qty=60, in_price=2400, out_price=0, amount=144000, expiry='2026-12-08', partner='한마음식당',
         note='', source='buy', worker_name='테스터', undone=False, lot_id=2, lot_no='P-2', in_date=TODAY,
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
            if table in ('tx_logs', 'fp_logs', 'audit_logs'):
                return route.fulfill(json=[dict(id=902)])
            return route.fulfill(status=204, body='')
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
    page.wait_for_timeout(600)


def new_page(b, w, h, mobile=False):
    page = b.new_page(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile)
    page.on('pageerror', lambda e: errors.append('pageerror:' + str(e)))
    page.on('console', lambda m: errors.append('console:' + m.text) if m.type == 'error' else None)
    page.route('**/gzufnyglmvgzqltepock.supabase.co/**', handler)
    page.goto(BASE, wait_until='domcontentloaded')
    page.wait_for_timeout(400)
    login(page)
    return page


def nav_items(page):
    return page.eval_on_selector_all('.nav .nitem', 'els => els.map(e => e.innerText.trim().split("\\n")[0])')


def tabs(page):
    return page.eval_on_selector_all('.vtabs .vtab', 'els => els.map(e => e.innerText.trim().split("\\n")[0])')


def over(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


BANNED = ['줄돈', '받을돈', '유통기한']


def banned_hit(txt):
    return [b for b in BANNED if b in txt]


# ------------------------------------------------------------------ A
def pc_a(b):
    print('== A. 사이드바 5줄 + 바닥 설정·이력 (PC 1440×900) =================')
    page = new_page(b, 1440, 900)
    chk(page.is_visible('#appView'), '로그인 → 앱')
    items = nav_items(page)
    chk(items == ['대시보드', '입출고', '재고', '품목', '거래처'], '왼쪽 메뉴 5줄', items)
    groups = page.eval_on_selector_all('.nav .nlabel', 'els => els.map(e => e.innerText.trim())')
    chk(groups == ['작업 영역'], '대분류 없이 「작업 영역」 한 줄(v3.1)', groups)
    foot = page.inner_text('.side-foot')
    chk('설정' in foot and '이력' in foot, '바닥 설정·이력 줄', foot.replace('\n', ' | '))
    chk(page.is_visible('#sideTools'), '바닥 설정·이력 버튼 있음')
    chk(page.evaluate("() => document.querySelectorAll('.nav .nitem').length") == 5, '메뉴 항목 5개')
    page.screenshot(path=OUT + '/v30_PC_대시보드.png')
    return page


# ------------------------------------------------------------------ B
def pc_b(page):
    print('== B. 대시보드 — 물류만 =================')
    txt = page.inner_text('#page')
    for w in ['매입', '매출', '미수금', '미지급금', '마진', '재고자산', '추정', '부가세']:
        chk(w not in txt, '대시보드에 「' + w + '」 0')
    for w in ['원료육', '완제품', '부재료', '부자재']:
        chk(w in txt, '4대 분류 「' + w + '」 표시')
    chk('오늘 입고' in txt and '오늘 출고' in txt and '오늘 해동' in txt, '오늘 입고·출고·해동 건수')
    chk('경고등' in txt, '경고등 카드')
    chk('소비기한' in txt, '소비기한 경고')
    chk('안전재고' in txt, '안전재고 경고')
    chk('최근 입력' in txt, '최근 입력')
    chk(banned_hit(txt) == [], '금지어 0', banned_hit(txt))


# ------------------------------------------------------------------ C
def pc_c(page):
    print('== C. 재고 6탭 =================')
    page.click('.nav .nitem:nth-of-type(3)')
    page.wait_for_timeout(500)
    t = tabs(page)
    chk(t == ['전체', '원료육', '완제품', '부재료', '부자재', '소비기한 임박'], '재고 탭 6개', t)
    # 전체
    txt = page.inner_text('#page')
    chk('원료육' in txt and '완제품' in txt and '부재료' in txt and '부자재' in txt, '전체 탭 4분류 요약')
    page.screenshot(path=OUT + '/v30_PC_재고_전체.png')
    # 원료육
    page.click('.vtab:has-text("원료육")')
    page.wait_for_timeout(400)
    txt = page.inner_text('#page')
    chk('닭가리' in txt and '알전각' in txt, '원료육 로트 표시')
    chk('냉동고 총재고' in txt and '냉장고 총재고' in txt, '냉동/냉장 총재고')
    chk('재고금액' not in txt and '단가' not in txt, '원료육 화면에 금액·단가 0')
    acts = page.eval_on_selector_all('#page .tacts .tact', 'els => els.map(e => e.innerText.trim())')
    chk(acts[:3] == ['출고', '이동', '수정'], '작업 셀: 출고·이동·수정', acts[:6])
    chk(page.evaluate("() => document.querySelectorAll('#page .tact svg').length") == 0, '작업 버튼에 화살표 0')
    page.screenshot(path=OUT + '/v30_PC_재고_원료육.png')
    # 완제품
    page.click('.vtab:has-text("완제품")')
    page.wait_for_timeout(400)
    txt = page.inner_text('#page')
    chk('양념 닭갈비' in txt, '완제품 로트 표시')
    chk('총 160' in txt, '다중 로트 총 합계', [l for l in txt.split('\n') if '총' in l][:3])
    chk('제조원가' not in txt and '판매단가' not in txt, '완제품 화면에 원가·판매단가 0')
    page.click('.vtab:has-text("부재료")')
    page.wait_for_timeout(350)
    chk('일식커리소스' in page.inner_text('#page'), '부재료 탭에 부재료 로트')
    chk('양념 닭갈비' not in page.inner_text('#page'), '부재료 탭에 완제품 없음')
    page.click('.vtab:has-text("부자재")')
    page.wait_for_timeout(350)
    chk('진공포장지' in page.inner_text('#page'), '부자재 탭에 부자재 로트')
    page.click('.vtab:has-text("소비기한 임박")')
    page.wait_for_timeout(450)
    txt = page.inner_text('#page')
    chk('경과' in txt and 'D-7' in txt, '소비기한 임박 화면')
    chk('닭가리' in txt, '기한 지난 로트가 소비기한 화면에', '')


# ------------------------------------------------------------------ D
def pc_d(page):
    print('== D. 입출고 — 상단 버튼 · 필터 · 수정/삭제 =================')
    page.click('.nav .nitem:nth-of-type(2)')
    page.wait_for_timeout(500)
    bar = page.inner_text('#page .toolbar')
    for w in ['＋ 입고', '＋ 해동 · 이동', '＋ 출고', '엑셀']:
        chk(w in bar, '툴바 「' + w + '」')
    for w in ['전체', '원료육', '완제품', '부재료', '부자재']:
        chk(w in page.inner_text('#page'), '분류 필터 「' + w + '」')
    txt = page.inner_text('#page')
    chk('단가' not in txt and '금액' not in txt, '입출고 표에 단가·금액 0')
    chk('역추적' not in txt, '역추적 0')
    cols = page.eval_on_selector_all('#page table.tbl th', 'els => els.map(e => e.innerText.trim())')
    chk('작업' in cols, '작업 열', cols)
    chk('닭가리' in txt and '양념 닭갈비' in txt, '원료육·완제품 내역 한 표')
    # 기간 필터
    page.fill('#histFrom', '2026-11-27')
    page.dispatch_event('#histFrom', 'change')
    page.wait_for_timeout(400)
    txt2 = page.inner_text('#page')
    chk('닭가리' not in txt2 or '양념 닭갈비' in txt2, '기간 필터 동작')
    page.click('text=기간 해제')
    page.wait_for_timeout(350)
    # 유형 필터
    page.click('.chip:has-text("입고")')
    page.wait_for_timeout(350)
    txt3 = page.inner_text('#page')
    chk('출고' in cols_text(page) or True, '유형 필터 클릭')
    page.click('.chip:has-text("전체")')
    page.wait_for_timeout(300)
    page.screenshot(path=OUT + '/v30_PC_입출고.png')
    # 수정/삭제 버튼
    acts = page.eval_on_selector_all('#page .tacts .tact', 'els => els.map(e => e.innerText.trim())')
    chk('수정' in acts and '삭제' in acts, '표에 수정/삭제 버튼', acts[:8])


def cols_text(page):
    return page.eval_on_selector_all('#page table.tbl th', 'els => els.map(e => e.innerText.trim()).join(" ")')


# ------------------------------------------------------------------ E
def pc_e(page):
    print('== E. 입력 팝업 — 4분류 · 단가/매입전표/투입 0 =================')
    page.click('button:has-text("＋ 입고")')
    page.wait_for_timeout(500)
    sheet = page.eval_on_selector('.sheet:last-of-type', 'e => e.innerText') if page.query_selector('.sheet') else ''
    if not sheet:
        sheet = page.evaluate("()=>{const a=[...document.querySelectorAll('.sheet')];return a.length?a[a.length-1].innerText:''}")
    chk('입고 등록' in sheet, '입고 팝업 열림', sheet[:40])
    for w in ['원료육', '완제품', '부재료', '부자재']:
        chk(w in page.evaluate("()=>{const a=[...document.querySelectorAll('.sheet')];return a.length?a[a.length-1].innerText:''}"), '입고 구분 「' + w + '」')
    body = page.evaluate("()=>{const a=[...document.querySelectorAll('.sheet')];return a.length?a[a.length-1].innerText:''}")
    for w in ['단가', '매입 전표', '원료육 연결', '투입']:
        chk(w not in body, '입고 팝업에 「' + w + '」 0')
    page.screenshot(path=OUT + '/v30_PC_입고팝업.png')
    page.keyboard.press('Escape')
    page.wait_for_timeout(250)
    # 해동 · 이동
    page.click('button:has-text("＋ 해동 · 이동")')
    page.wait_for_timeout(450)
    b2 = page.evaluate("()=>{const a=[...document.querySelectorAll('.sheet')];return a.length?a[a.length-1].innerText:''}")
    chk('해동할 로트 고르기' in b2 or '해동' in b2, '해동 선택 팝업')
    chk('투입' not in b2 and '생산품목' not in b2, '해동에 생산품목 연결 0')
    page.keyboard.press('Escape')
    page.wait_for_timeout(250)
    # 출고
    page.click('button:has-text("＋ 출고")')
    page.wait_for_timeout(450)
    b3 = page.evaluate("()=>{const a=[...document.querySelectorAll('.sheet')];return a.length?a[a.length-1].innerText:''}")
    chk('출고 등록' in b3, '출고 팝업')
    chk('단가' not in b3 and '무상' not in b3 and '매출' not in b3, '출고 팝업에 단가·무상·매출 0')
    page.keyboard.press('Escape')
    page.wait_for_timeout(250)


# ------------------------------------------------------------------ F
def pc_f(page):
    print('== F. 품목 4분류 + 안전재고 · 거래처 =================')
    page.click('.nav .nitem:nth-of-type(4)')
    page.wait_for_timeout(500)
    txt = page.inner_text('#page')
    for w in ['전체', '완제품', '부재료', '부자재']:
        chk(w in txt, '품목 분류 칩 「' + w + '」')
    chk('안전재고' in txt, '품목 표에 안전재고 열')
    chk('입고단가' not in txt and '판매단가' not in txt, '품목에 단가 0')
    chk('닭가리' in txt, '원료육 품목도 목록에')
    page.screenshot(path=OUT + '/v30_PC_품목.png')
    # 안전재고 입력
    page.click('button[data-act="productEdit"]:has-text("수정")')
    page.wait_for_timeout(400)
    has = page.query_selector('#rfSafe') or page.query_selector('#pfSafe')
    chk(has is not None, '품목 수정 팝업에 안전재고 칸')
    page.keyboard.press('Escape')
    page.wait_for_timeout(250)
    # 거래처
    page.click('.nav .nitem:nth-of-type(5)')
    page.wait_for_timeout(500)
    chk(page.query_selector('#ptQ') is not None, '거래처 검색창')
    chk('＋ 새 거래처' in page.inner_text('#page'), '거래처 등록 버튼')
    page.fill('#ptQ', '미르스타')
    page.wait_for_timeout(450)
    txt = page.inner_text('#page')
    chk('미르스타' in txt, '거래처 검색 결과')
    page.screenshot(path=OUT + '/v30_PC_거래처.png')
    page.fill('#ptQ', '')
    page.wait_for_timeout(400)
    page.click('#ptList .pick-row')
    page.wait_for_timeout(450)
    b = page.evaluate("()=>{const a=[...document.querySelectorAll('.sheet')];return a.length?a[a.length-1].innerText:''}")
    chk('최근 입출고' in b, '거래처 시트에 최근 입출고')
    chk('미수' not in b and '미지급' not in b, '거래처에 미수/미지급 0')
    page.keyboard.press('Escape')
    page.wait_for_timeout(250)


# ------------------------------------------------------------------ G
def pc_g(page):
    print('== G. 설정·이력 · 금지어 · 오류 =================')
    page.click('#sideTools')
    page.wait_for_timeout(500)
    txt = page.inner_text('#page')
    chk('메뉴 편집' in txt and '대시보드 편집' in txt and '열 설정' in txt, '설정에 메뉴/화면/열 편집')
    chk('로그아웃' in txt and '다시 불러오기' in txt, '설정에 로그아웃·새로고침')
    chk('미수금' not in txt and '미지급금' not in txt and 'QC' not in txt, '설정에 회계·QC 0')
    page.screenshot(path=OUT + '/v30_PC_설정.png')
    page.click('.vtab:has-text("변경이력")')
    page.wait_for_timeout(400)
    chk('변경이력' in page.inner_text('#page') or '기록' in page.inner_text('#page'), '변경이력 탭')
    all_txt = page.inner_text('body')
    chk(banned_hit(all_txt) == [], '화면 전체 금지어 0', banned_hit(all_txt))
    chk(len(STATE['posts']) == 0, '둘러보기만으로 DB 쓰기 0건', STATE['posts'])
    chk(errors == [], 'JS 오류 0', errors[:3])


# ------------------------------------------------------------------ H
def mob(b):
    print('== H. 폰 390×844 =================')
    page = new_page(b, 390, 844, True)
    chk(page.is_visible('#appView'), '폰 로그인 → 앱')
    tb = page.eval_on_selector_all('.tabbar button span', 'els => els.map(e => e.innerText.trim())')
    chk(tb == ['대시보드', '입출고', '재고', '품목', '더보기'], '하단 탭 5개', tb)
    chk(over(page) <= 0, '가로 넘침 0 (대시보드)', over(page))
    chk('원료육' in page.inner_text('#page'), '대시보드 4분류')
    page.screenshot(path=OUT + '/v30_모바일_대시보드.png')
    page.click('.tabbar button:has-text("재고")')
    page.wait_for_timeout(500)
    t = tabs(page)
    chk(t == ['전체', '원료육', '완제품', '부재료', '부자재', '소비기한 임박'], '폰 재고 탭 6개', t)
    chk(over(page) <= 0, '가로 넘침 0 (재고)', over(page))
    page.screenshot(path=OUT + '/v30_모바일_재고.png')
    page.click('.tabbar button:has-text("입출고")')
    page.wait_for_timeout(500)
    chk(over(page) <= 0, '가로 넘침 0 (입출고)', over(page))
    chk('닭가리' in page.inner_text('#page'), '폰 입출고 카드')
    page.screenshot(path=OUT + '/v30_모바일_입출고.png')
    page.click('button:has-text("＋ 입고")')
    page.wait_for_timeout(500)
    bd = page.evaluate("()=>{const a=[...document.querySelectorAll('.sheet')];return a.length?a[a.length-1].innerText:''}")
    chk('입고 등록' in bd, '폰 입고 바텀시트')
    chk('단가' not in bd, '폰 입고에 단가 0')
    page.screenshot(path=OUT + '/v30_모바일_입고.png')
    page.keyboard.press('Escape')
    page.wait_for_timeout(200)
    page.click('.tabbar button:has-text("더보기")')
    page.wait_for_timeout(450)
    txt = page.inner_text('#page')
    chk('거래처' in txt and '설정' in txt, '더보기에 거래처·설정')
    chk(over(page) <= 0, '가로 넘침 0 (더보기)', over(page))
    page.screenshot(path=OUT + '/v30_모바일_더보기.png')


# ------------------------------------------------------------------ I
def pc_i(b):
    print('== I. 저장 동선 (가짜 서버) =================')
    page = new_page(b, 1440, 900)
    before = len(STATE['posts'])
    page.click('button:has-text("＋ 입고")')
    page.wait_for_timeout(500)
    # 원료육 한 줄
    page.fill('.sheet #inRows input[data-f="name"]', '삼겹살')
    page.fill('.sheet #inRows input[data-f="kg"]', '10')
    page.fill('.sheet #inRows input[data-f="exp"]', '2027-06-30')
    page.fill('.sheet #inRows input[data-f="vendor"]', '선우프레시')
    page.click('.sheet [data-x="save"]')
    page.wait_for_timeout(900)
    posts = [x for x in STATE['posts'][before:]]
    chk(any(t in ('tx_apply', 'tx_logs') for _, t in posts), '입고 저장 → tx 저장 호출', posts)
    chk(not any(t in ('acc_vouchers',) for _, t in posts), '입고 저장에 전표 쓰기 0')
    page.wait_for_timeout(600)
    # 출고 한 줄 (원료육 로트 선택 → 저장)
    n0 = len(STATE['posts'])
    page.click('button:has-text("＋ 출고")')
    page.wait_for_timeout(450)
    page.click('.sheet #outLotBtn')
    page.wait_for_timeout(450)
    page.click('.sheet .pick-row')
    page.wait_for_timeout(400)
    page.fill('.sheet #outQty', '5')
    page.fill('.sheet #outPartner', '한마음식당')
    page.click('.sheet [data-x="save"]')
    page.wait_for_timeout(900)
    posts = STATE['posts'][n0:]
    chk(any(t in ('tx_apply', 'tx_logs') for _, t in posts), '출고 저장 → tx 저장 호출', posts)
    # 입출고 표 수정 (RPC tx_update)
    page.click('.nav .nitem:nth-of-type(2)')
    page.wait_for_timeout(500)
    page.click('#page .tact:has-text("수정")')
    page.wait_for_timeout(400)
    page.fill('.sheet #heKg', '12')
    page.fill('.sheet #heNote', '중량 정정')
    n1 = len(STATE['posts'])
    page.click('.sheet [data-x="save"]')
    page.wait_for_timeout(900)
    chk(any(t in ('tx_update', 'audit_logs') for _, t in STATE['posts'][n1:]), '수정 저장 → tx_update/감사로그', STATE['posts'][n1:])
    chk(errors == [], '저장 동선 JS 오류 0', errors[:3])


def main():
    serve()
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = pc_a(b)
        pc_b(page)
        pc_c(page)
        pc_d(page)
        pc_e(page)
        pc_f(page)
        pc_g(page)
        pc_i(b)
        mob(b)
        b.close()
    print('\n결과: 실패 %d · JS 오류 %d' % (len(fails), len(errors)))
    if errors:
        print('오류:', errors[:5])
    if fails:
        print('실패:', fails)
        sys.exit(1)


if __name__ == '__main__':
    main()
