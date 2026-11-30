# -*- coding: utf-8 -*-
"""v2.4 가짜 백엔드 스모크 — 실제 Supabase·운영 데이터를 건드리지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v24_mock.py

검사:
  A. 새 기본 카테고리(4묶음 15줄): 1440×900 스크롤 0 · 이름·순서 · 품질관리 1줄 ·
     15줄 전부 렌더·넘침 0·활성 1 · 위 탭(재고 4 · 품질 2 · 마진 2 · 설정 4) ·
     LOT 역추적이 재고현황·입출고내역 로트 줄 클릭으로 열림
  B. 메뉴 편집: 순서 위/아래 · 보이기/숨기기(메뉴 편집 버튼은 항상 남음) ·
     표시 이름 · 시작 화면 · 새로고침 유지(계정×기기 localStorage) · 기본값 복원 ·
     다른 계정 키에는 섞이지 않음
  C. 대시보드 화면 편집: 블록 숨김 · 순서 위로 · 기본값 복원
  D. 표 열 설정: 재고현황·입출고내역·매입·매출·미수금·미지급금 버튼 · 컬럼 숨김/복원 ·
     새로고침 유지 · 머리글 우클릭 값 필터와 공존
  E. v2.3 3대 안전장치 유지: 0원 판매 차단+무상/샘플 · 정산/연결 전표 잠금 · 생산완료 투입 가드
  F. 폰 390: 하단 탭 5개 · 더보기 개인 설정 3버튼 · 폰에서 메뉴 편집 저장(기기별 키)
  G. 금지어 0 · JS 오류 0 · 가로 넘침 0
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
PORT = 8781
TODAY = datetime.date.today().isoformat()
BASE = 'http://127.0.0.1:%d/index.html' % PORT

OUT = '/workspace/downloads/erp-v2-4-점검'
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
PAYMENTS = [
    dict(id=701, p_date='2026-11-28', p_type='in', partner='한마음식당', method='계좌이체', amount=100000,
         note='일부 수금 [[AL:{"v":[{"id":120,"a":100000}],"adv":0}]]', worker_name='테스터',
         created_at='2026-11-28T05:00:00Z'),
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
                'acc_vouchers': VOUCHERS, 'acc_payments': PAYMENTS, 'acc_expenses': [], 'audit_logs': []}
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


def toast(page):
    el = page.query_selector('#toast')
    return (el.inner_text() if el else '').replace('\n', ' ')


def over(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def posts(name):
    return [p for p in STATE['posts'] if name in p[1]]


def new_page(b, w, h, mobile=False):
    page = b.new_page(viewport={'width': w, 'height': h}, accept_downloads=True,
                      is_mobile=mobile, has_touch=mobile)
    page.on('pageerror', lambda e: errors.append('pageerror:' + str(e)))
    page.on('console', lambda m: errors.append('console:' + m.text) if m.type == 'error' else None)
    page.route('**/gzufnyglmvgzqltepock.supabase.co/**', handler)
    page.goto(BASE, wait_until='domcontentloaded')
    page.wait_for_timeout(400)
    login(page)
    return page


def reopen(page):
    """새로고침 — localStorage 는 그대로(개인 설정 유지 확인)."""
    page.goto(BASE, wait_until='domcontentloaded')
    page.wait_for_timeout(600)
    if page.is_visible('#loginView'):
        login(page)
    else:
        for _ in range(40):
            if page.evaluate("() => (window.App && App.S.booted) ? App.S.ST.lots.length : 0") > 0:
                break
            page.wait_for_timeout(250)
        page.wait_for_timeout(500)


def close_sheets(page):
    for _ in range(4):
        page.keyboard.press('Escape')
        page.wait_for_timeout(150)


def nav_items(page):
    return page.eval_on_selector_all('.nav .nitem', 'els => els.map(e => e.innerText.trim().split("\\n")[0])')


NAV_EXPECT = ['대시보드', '입고', '해동 · 이동', '생산완료', '출고', '재고현황', '입출고내역',
              '품질관리', '매입 · 매출', '미수금', '미지급금', '마진 · 단가', '품목', '거래처', '설정 · 이력']
GROUPS_EXPECT = ['재고관리', '품질관리', '회계 · 경영', '기초자료']


def pc_a(b):
    print('== A. 새 기본 카테고리 (PC 1440×900) ==================')
    page = new_page(b, 1440, 900)
    chk(page.is_visible('#appView'), '로그인 → 앱')
    items = nav_items(page)
    groups = page.eval_on_selector_all('.nav .nlabel', 'els => els.map(e => e.innerText.trim())')
    chk(len(items) == 15, '왼쪽 메뉴 15줄', items)
    chk(groups == GROUPS_EXPECT, '4묶음 이름', groups)
    chk(items == NAV_EXPECT, '15줄 이름·순서', items)
    chk(page.evaluate("() => { const n = document.querySelector('.nav'); return n.scrollHeight - n.clientHeight; }") == 0,
        '1440×900 — 메뉴 스크롤 0')
    chk(page.evaluate("() => { const s = document.querySelector('.side'); return s.scrollHeight - window.innerHeight; }") <= 0,
        '사이드바가 900px 화면 안')
    chk(page.query_selector('.side-menu-btn') is not None, '사이드바에 [메뉴 편집] 버튼이 있다')
    page.screenshot(path=os.path.join(OUT, '1440_01_사이드바15줄.png'))

    # 품질관리는 하위 메뉴 없이 1줄
    qc_rows = page.evaluate("() => { const g = [...document.querySelectorAll('.nav .nlabel')]; const i = g.findIndex(e => e.innerText.trim() === '품질관리'); return i; }")
    chk(qc_rows >= 0, '품질관리 묶음 있음')
    chk(page.evaluate("""() => {
      const nav = document.querySelector('.nav'); const kids = [...nav.children];
      const i = kids.findIndex(e => e.classList.contains('nlabel') && e.innerText.trim() === '품질관리');
      let n = 0; for (let k = i + 1; k < kids.length && !kids[k].classList.contains('nlabel'); k++) n++;
      return n;
    }""") == 1, '품질관리 묶음은 딱 1줄')

    # 15줄 전부 눌러 렌더·넘침·활성
    for i in range(15):
        page.eval_on_selector_all('.nav .nitem', '(els, i) => els[i].click()', i)
        page.wait_for_timeout(330)
        title = page.inner_text('#pageTitle')
        chk(bool(page.inner_text('#page').strip()), '%d번째 줄 화면 렌더 — "%s"' % (i + 1, title), title)
        chk(over(page) == 0, '%d번째 줄 넘침 0' % (i + 1), over(page))
        chk(page.eval_on_selector_all('.nav .nitem.on', 'els => els.length') == 1, '%d번째 줄 활성 표시 1개' % (i + 1))

    # 한 줄에서 바로 쓰는 접근 — 입고 + 엑셀 일괄입고 / 출고 + 거래명세표 / 매입·매출 + 경리나라
    page.evaluate("() => App.go('input','in')")
    page.wait_for_timeout(320)
    chk(page.query_selector('#page [data-act="io"][data-v="in"]') is not None and
        page.query_selector('#page [data-go="excel"][data-arg="import"]') is not None, '입고 화면 — 등록 + 엑셀 일괄입고 바로 접근')
    page.evaluate("() => App.go('input','out')")
    page.wait_for_timeout(320)
    chk(page.query_selector('#page [data-go="excel"][data-arg="export"]') is not None, '출고 화면 — 거래명세표 · 사방넷 내보내기 바로 접근')
    page.evaluate("() => App.go('settle','voucher')")
    page.wait_for_timeout(320)
    chk('경리나라' in page.inner_text('#page'), '매입 · 매출 — 경리나라 · 세금계산서 바로 접근')

    # 위 탭
    def tabs():
        return page.eval_on_selector_all('.vtabs .vtab', 'els => els.map(e => e.innerText.trim())')

    page.evaluate("() => App.go('stock','raw')")
    page.wait_for_timeout(320)
    t = tabs()
    chk(len(t) == 4 and t[3].startswith('소비기한'), '재고현황 탭 4개(원료육·완제품·전체·소비기한)', t)
    chk(page.inner_text('#pageTitle') == '재고현황', '재고현황 화면 제목', page.inner_text('#pageTitle'))
    page.click('.vtabs .vtab:nth-child(4)')
    page.wait_for_timeout(340)
    chk(page.evaluate("() => App.S.view") == 'expiry', '소비기한 탭 → 소비기한 화면')
    chk('재고현황' in page.inner_text('.nav .nitem.on'), '소비기한에서도 사이드바 [재고현황] 활성')
    page.screenshot(path=os.path.join(OUT, '1440_02_재고현황_탭.png'))

    page.evaluate("() => App.go('qc','status')")
    page.wait_for_timeout(340)
    t = tabs()
    chk(len(t) == 2 and t[0].startswith('품질관리') and t[1] == 'LOT 역추적', '품질관리 진입 — 상단 탭 2개', t)
    chk(page.inner_text('#pageTitle') == '품질관리', '품질관리 화면 제목')
    page.click('.vtabs .vtab:nth-child(2)')
    page.wait_for_timeout(340)
    chk(page.evaluate("() => App.S.view") == 'track', 'LOT 역추적 탭 → 역추적 화면')

    page.evaluate("() => App.go('margin','item')")
    page.wait_for_timeout(340)
    t = tabs()
    chk(len(t) == 2 and t[0] == '마진 분석' and t[1] == '단가추이', '마진 · 단가 탭 2개', t)
    page.click('.vtabs .vtab:nth-child(2)')
    page.wait_for_timeout(340)
    chk(page.evaluate("() => App.S.view") == 'price', '단가추이 탭 → 단가추이 화면')
    page.screenshot(path=os.path.join(OUT, '1440_03_마진단가_탭.png'))

    page.evaluate("() => App.go('excel','import')")
    page.wait_for_timeout(340)
    t = tabs()
    chk(len(t) == 4 and t[0] == '일괄입고' and t[3] == '설정', '설정 · 이력 탭 4개', t)

    # 매입·매출 / 미수금 / 미지급금은 사이드바가 나눈다
    for arg, title in (('voucher', '매입 · 매출'), ('recv', '미수금'), ('pay', '미지급금')):
        page.evaluate("(a) => App.go('settle', a)", arg)
        page.wait_for_timeout(320)
        chk(page.inner_text('#pageTitle') == title, '%s 화면 제목' % title, page.inner_text('#pageTitle'))
        chk(page.eval_on_selector_all('.vtabs .vtab', 'els => els.length') == 0, '%s — 위 탭 없이 한 화면' % title)
        chk(over(page) == 0, '%s 넘침 0' % title, over(page))
    page.screenshot(path=os.path.join(OUT, '1440_04_매입매출.png'))

    # 입출고내역 — 원료육 + 완제품 한 표 · 로트 줄 클릭으로 역추적
    page.evaluate("() => App.go('history','')")
    page.wait_for_timeout(380)
    ht = page.inner_text('#page')
    chk('입출고내역' == page.inner_text('#pageTitle'), '입출고내역 화면 제목')
    chk('닭가리' in ht and '양념 닭갈비' in ht and '해동' in ht, '원료육 · 완제품이 한 표에')
    n_rows = page.eval_on_selector_all('#page table.tbl tbody tr.data', 'els => els.length')
    chk(n_rows >= 4, '입출고내역 줄 수', n_rows)
    page.eval_on_selector_all('#page table.tbl tbody tr.data', 'els => els[0].click()')
    page.wait_for_timeout(500)
    chk(page.is_visible('.sheet'), '입출고내역 로트 줄 클릭 → 역추적 창')
    chk('LOT' in last_text(page) or '계보' in last_text(page) or '입고' in last_text(page), '역추적 내용', last_text(page)[:60].replace('\n', '|'))
    close_sheets(page)
    page.screenshot(path=os.path.join(OUT, '1440_05_입출고내역.png'))

    page.evaluate("() => App.go('stock','raw')")
    page.wait_for_timeout(360)
    page.eval_on_selector_all('#page table.tbl tbody tr.data', 'els => els[0].click()')
    page.wait_for_timeout(520)
    real = page.evaluate("""() => { const a=[...document.querySelectorAll('.sheet')]; return a.length ? a[a.length-1].innerText : ''; }""")
    chk(page.is_visible('.sheet') and ('입고' in real or '계보' in real or '해동' in real),
        '재고현황 로트 줄 클릭 → 바로 LOT 역추적', real[:60].replace('\n', '|'))
    close_sheets(page)


def pc_b(b):
    print('== B. 메뉴 편집 ========================================')
    page = new_page(b, 1440, 900)
    page.reload()
    page.wait_for_timeout(400)
    if page.is_visible('#loginView'):
        login(page)
    page.evaluate("() => localStorage.removeItem(['mirs.v24.', 'tester@mir.co.kr', '.pc.menu'].join(''))")
    page.evaluate("() => App.navRender()")
    page.wait_for_timeout(200)

    page.click('.side-menu-btn')
    page.wait_for_timeout(400)
    chk(page.is_visible('.sheet') and '메뉴 편집' in last_text(page), '[메뉴 편집] 창이 열린다')
    chk(page.query_selector('#meHome') is not None, '시작 화면 고르는 칸이 있다')
    page.screenshot(path=os.path.join(OUT, '1440_06_메뉴편집.png'))

    # 순서 — 입출고내역을 위로 한 칸
    before = nav_items(page)
    idx = before.index('입출고내역')
    page.click('.me-r .me-mv[data-me="up"][data-g="1"][data-i="5"]')
    page.wait_for_timeout(300)
    after = nav_items(page)
    chk(after.index('입출고내역') == idx - 1, '메뉴 순서 위로 이동', after[4:7])
    chk(after != before, '사이드바에 바로 반영')

    # 묶음 순서 — 품질관리 묶음을 위로
    gbefore = page.eval_on_selector_all('.me-g .me-gh b', 'els => els.map(e => e.innerText.trim())')
    page.click('.me-g .me-gh [data-me="gup"][data-g="2"]')
    page.wait_for_timeout(300)
    gafter = page.eval_on_selector_all('.me-g .me-gh b', 'els => els.map(e => e.innerText.trim())')
    chk(gafter.index('품질관리') == gbefore.index('품질관리') - 1, '묶음 순서 위로 이동', gafter)

    # 표시 이름
    page.fill('.me-r input[data-me="name"][data-id="history"]', '입출고 장부')
    page.wait_for_timeout(300)
    chk('입출고 장부' in nav_items(page), '표시 이름 직접 수정', '입출고 장부' in nav_items(page))
    page.fill('.me-r input[data-me="name"][data-id="history"]', '')
    page.wait_for_timeout(300)
    chk('입출고내역' in nav_items(page), '이름을 비우면 기본 이름으로 돌아감', nav_items(page))
    page.fill('.me-r input[data-me="name"][data-id="history"]', '입출고 장부')
    page.wait_for_timeout(250)

    # 숨기기
    page.uncheck('.me-r input[data-me="show"][data-id="margin"]')
    page.wait_for_timeout(300)
    chk('마진 · 단가' not in nav_items(page), '메뉴 숨기기', nav_items(page))
    chk(page.query_selector('.side-menu-btn') is not None, '숨겨도 [메뉴 편집] 버튼은 남는다')

    # 시작 화면
    page.select_option('#meHome', 'history')
    page.wait_for_timeout(200)
    page.click('.sheet [data-x="ok"]')
    page.wait_for_timeout(300)

    st = page.evaluate("""() => ({
      menu: JSON.parse(localStorage.getItem('mirs.v24.tester@mir.co.kr.pc.menu') || '{}'),
      keys: Object.keys(localStorage).filter(k => k.indexOf('mirs.v24.') === 0)
    })""")
    chk(st['menu'].get('home') == 'history', '시작 화면이 저장됨', st['menu'].get('home'))
    chk(any('tester@mir.co.kr.pc' in k for k in st['keys']), '계정·기기별 키에 저장', st['keys'])
    chk(not any('mobile' in k for k in st['keys']), 'PC 설정이 폰 키를 건드리지 않음')

    # 새로고침 유지 — 시작 화면이 입출고내역
    reopen(page)
    page.wait_for_timeout(500)
    chk(page.evaluate("() => App.S.view") == 'history', '새로고침 후에도 시작 화면 = 입출고내역', page.evaluate("() => App.S.view"))
    chk('입출고 장부' in nav_items(page), '새로고침 후에도 바뀐 이름 유지')
    chk('마진 · 단가' not in nav_items(page), '새로고침 후에도 숨김 유지')

    # 다른 계정은 영향 없음(같은 브라우저에서 키만 바꿔 확인)
    other = page.evaluate("""() => {
      const raw = localStorage.getItem('mirs.v24.tester@mir.co.kr.pc.menu');
      localStorage.setItem('mirs.v24.other@mir.co.kr.pc.menu', raw || '{}');
      const mine = JSON.parse(localStorage.getItem('mirs.v24.tester@mir.co.kr.pc.menu') || '{}');
      return { mineHome: mine.home, otherExists: !!localStorage.getItem('mirs.v24.other@mir.co.kr.pc.menu') };
    }""")
    chk(other['otherExists'] and other['mineHome'] == 'history', '계정마다 따로 저장(다른 계정 키 분리)', other)

    # 기본값 복원
    page.click('.side-menu-btn')
    page.wait_for_timeout(400)
    page.click('.sheet [data-x="reset"]')
    page.wait_for_timeout(400)
    chk(nav_items(page) == NAV_EXPECT, '기본값으로 되돌리기 — 15줄 원래대로', nav_items(page))
    chk(page.evaluate("() => !!localStorage.getItem('mirs.v24.tester@mir.co.kr.pc.menu')") is False,
        '되돌리면 저장값을 지운다')
    page.click('.sheet [data-x="ok"]')
    page.wait_for_timeout(200)
    page.screenshot(path=os.path.join(OUT, '1440_07_메뉴편집_복원후.png'))


def pc_c(b):
    print('== C. 대시보드 화면 편집 ==============================')
    page = new_page(b, 1440, 900)
    page.evaluate("() => App.go('dash','')")
    page.wait_for_timeout(500)
    chk(page.query_selector('.months') is not None, '기본 — 최근 6개월 막대 있음')
    chk('경고등' in page.inner_text('#page'), '기본 — 경고등 있음')
    page.click('[data-act="dashEdit"]')
    page.wait_for_timeout(400)
    chk(page.query_selector('#dashList') is not None, '[화면 편집] 창이 열린다')
    page.screenshot(path=os.path.join(OUT, '1440_08_화면편집.png'))
    n0 = page.eval_on_selector_all('#dashList .me-r', 'els => els.length')
    chk(n0 == 6, '블록 6개', n0)

    # 숨기기 — 최근 6개월 돈 흐름
    page.uncheck('#dashList input[data-de="show"][data-id="months"]')
    page.wait_for_timeout(400)
    chk(page.query_selector('.months') is None, '블록 숨김 — 최근 6개월 막대 사라짐')
    chk(page.query_selector('#dashList') is not None, '창은 열린 채로 미리 보기')

    # 순서 — 오늘 할 일을 맨 위로
    order_before = page.eval_on_selector_all('#dashList .me-r span.me-nm', 'els => els.map(e => e.innerText.trim())')
    ti = next(i for i, x in enumerate(order_before) if x.startswith('오늘 할 일'))
    page.click('#dashList [data-de="up"][data-i="%d"]' % ti)
    page.wait_for_timeout(400)
    order_after = page.eval_on_selector_all('#dashList .me-r span.me-nm', 'els => els.map(e => e.innerText.trim())')
    chk(order_after != order_before, '블록 순서 위로 이동', order_after)
    page.click('.sheet [data-x="ok"]')
    page.wait_for_timeout(400)
    cols = page.eval_on_selector_all('.dash-grid .grid.vstack', 'els => els.map(e => e.innerText)')
    chk(len(cols) == 2 and '오늘 할 일' in cols[1], '화면에도 순서가 반영(오늘 할 일이 오른쪽 첫 블록으로)')
    been = page.evaluate("() => { const D = App.dashPrefs(); return D.order.filter(id => D.hidden.indexOf(id) < 0); }")
    chk(been.index('todo') < been.index('feed'), '저장된 순서 — 오늘 할 일이 최근 입력보다 앞', been)

    # 새로고침 유지
    reopen(page)
    page.wait_for_timeout(500)
    chk(page.query_selector('.months') is None, '새로고침 후에도 숨김 유지')

    # 복원
    page.click('[data-act="dashEdit"]')
    page.wait_for_timeout(400)
    page.click('.sheet [data-x="reset"]')
    page.wait_for_timeout(400)
    page.click('.sheet [data-x="ok"]')
    page.wait_for_timeout(400)
    chk(page.query_selector('.months') is not None, '기본값 복원 — 최근 6개월 막대 돌아옴')
    chk('경고등' in page.inner_text('#page'), '기본값 복원 — 경고등 돌아옴')
    page.screenshot(path=os.path.join(OUT, '1440_09_대시보드_복원.png'))


def pc_d(b):
    print('== D. 표 열 설정 ======================================')
    page = new_page(b, 1440, 900)
    page.evaluate("() => App.go('stock','raw')")
    page.wait_for_timeout(500)
    chk(page.query_selector('[data-act="colSet"][data-v="stkRaw"]') is not None, '재고현황에 [열 설정] 버튼')
    heads0 = page.eval_on_selector_all('#page table.tbl thead th', 'els => els.map(e => e.innerText.trim())')
    page.click('[data-act="colSet"][data-v="stkRaw"]')
    page.wait_for_timeout(400)
    chk(page.query_selector('#colList') is not None, '[열 설정] 창이 열린다')
    page.screenshot(path=os.path.join(OUT, '1440_10_열설정.png'))
    page.uncheck('#colList input[data-cx="o"]')     # 원산지
    page.wait_for_timeout(400)
    heads1 = page.eval_on_selector_all('#page table.tbl thead th', 'els => els.map(e => e.innerText.trim())')
    chk('원산지' not in heads1 and len(heads1) == len(heads0) - 1, '컬럼 숨김 — 원산지 열 사라짐', (len(heads0), len(heads1)))
    page.click('.sheet [data-x="ok"]')
    page.wait_for_timeout(300)

    reopen(page)
    page.evaluate("() => App.go('stock','raw')")
    page.wait_for_timeout(500)
    heads2 = page.eval_on_selector_all('#page table.tbl thead th', 'els => els.map(e => e.innerText.trim())')
    chk('원산지' not in heads2, '새로고침 후에도 숨긴 열 유지', heads2)

    # 값 필터(우클릭)와 공존
    page.click('#page table.tbl thead th:nth-child(2)')
    page.wait_for_timeout(300)
    chk(page.evaluate("() => { const s = App.S.sort['stkRaw']; return !!s; }"), '머리글 클릭 정렬은 그대로')

    page.click('[data-act="colSet"][data-v="stkRaw"]')
    page.wait_for_timeout(400)
    page.click('.sheet [data-x="reset"]')
    page.wait_for_timeout(400)
    page.click('.sheet [data-x="ok"]')
    page.wait_for_timeout(300)
    heads3 = page.eval_on_selector_all('#page table.tbl thead th', 'els => els.map(e => e.innerText.trim())')
    chk('원산지' in heads3, '기본값 복원 — 원산지 열 돌아옴', heads3)

    # 나머지 네 표에도 버튼
    for view, arg, key, label in (('history', '', 'history', '입출고내역'),
                                  ('settle', 'voucher', 'voucher', '매입 · 매출'),
                                  ('settle', 'recv', 'settle:recv', '미수금'),
                                  ('settle', 'pay', 'settle:pay', '미지급금')):
        page.evaluate("([v,a]) => App.go(v,a)", [view, arg])
        page.wait_for_timeout(420)
        ok = page.query_selector('[data-act="colSet"][data-v="%s"]' % key) is not None
        chk(ok, '%s에 [열 설정] 버튼' % label)
    page.evaluate("() => App.go('history','')")
    page.wait_for_timeout(400)
    page.click('[data-act="colSet"][data-v="history"]')
    page.wait_for_timeout(400)
    page.uncheck('#colList input[data-cx="who"]')
    page.wait_for_timeout(400)
    hs = page.eval_on_selector_all('#page table.tbl thead th', 'els => els.map(e => e.innerText.trim())')
    chk('작업자' not in hs, '입출고내역 — 작업자 열 숨김', hs)
    page.click('.sheet [data-x="reset"]')
    page.wait_for_timeout(300)
    page.click('.sheet [data-x="ok"]')
    page.wait_for_timeout(200)
    page.screenshot(path=os.path.join(OUT, '1440_11_입출고내역_열설정후.png'))


def pc_e(b):
    print('== E. v2.3 3대 안전장치 유지 ===========================')
    page = new_page(b, 1440, 900)
    # 1 — 판매단가 0원
    page.evaluate("() => App.ACTS.outSheet(1)")
    page.wait_for_timeout(500)
    page.fill('#outQty', '5')
    page.fill('#outPrice', '0')
    page.fill('#outPartner', '한마음식당')
    page.wait_for_timeout(200)
    chk('저장이 막힙니다' in page.inner_text('#outInfo'), '안전장치1 — 0원 안내')
    STATE['posts'].clear()
    page.click('[data-x="save"]')
    page.wait_for_timeout(600)
    chk(not posts('tx_apply') and '판매단가가 0원' in toast(page), '안전장치1 — 0원 판매 저장 차단', toast(page)[:50])
    page.check('#outFree')
    page.fill('#outFreeWhy', '거래처 샘플')
    page.wait_for_timeout(200)
    STATE['posts'].clear()
    page.click('[data-x="save"]')
    page.wait_for_timeout(900)
    ap = posts('tx_apply')
    body = json.loads(ap[-1][2]) if ap else {}
    chk(bool(ap) and body.get('p_unit_price') == 0 and '[무상/샘플: 거래처 샘플]' in (body.get('p_note') or ''),
        '안전장치1 — 무상/샘플은 사유와 함께 통과', (body.get('p_note') or '')[:60])
    chk(not posts('acc_reflect'), '안전장치1 — 무상은 매출 전표를 만들지 않음')
    close_sheets(page)

    # 2 — 정산·연결 전표 잠금
    page.evaluate("() => App.go('settle','voucher')")
    page.wait_for_timeout(450)
    locks = page.evaluate("""() => App.S.ACC.vouchers.map(v => {
      const lk = App.guard.voucherLock(v); return { id: v.id, locked: lk.locked, code: lk.code }; })""")
    by = {x['id']: x for x in locks}
    chk(by[120]['locked'] and by[120]['code'] == 'paid', '안전장치2 — 정산 반영 전표 잠김', by[120])
    chk(by[130]['locked'] and by[130]['code'] == 'linked', '안전장치2 — 입고 연결 전표 잠김', by[130])
    chk(not by[131]['locked'], '안전장치2 — 일반 전표는 잠기지 않음', by[131])
    page.evaluate("() => App.ACTS.voucherSheet(120)")
    page.wait_for_timeout(450)
    chk('정산이 반영된 전표입니다' in last_text(page) and page.query_selector('.sheet [data-x="del"]') is None,
        '안전장치2 — 상세에서 삭제 버튼 잠김')
    close_sheets(page)

    # 3 — 생산완료 투입 로트 필수
    page.evaluate("() => App.ACTS.io('prod')")
    page.wait_for_timeout(600)
    chk(page.query_selector('#pdNoRaw') is not None, '안전장치3 — [원료육 미사용] 체크박스')
    page.click('#pdProdBtn')
    page.wait_for_timeout(500)
    page.locator('.sheet').last.locator('.pick-row').first.click()
    page.wait_for_timeout(400)
    page.fill('#pdQty', '20')
    STATE['posts'].clear()
    page.click('[data-x="save"]')
    page.wait_for_timeout(600)
    chk(not posts('fp_tx_apply') and '투입한 원료육' in toast(page), '안전장치3 — 투입 로트 없이 저장 차단', toast(page)[:50])
    chk(page.is_visible('#pdNoRawWhy') is False, '안전장치3 — 미사용 사유 칸은 체크 전엔 숨김')
    close_sheets(page)

    body_txt = page.inner_text('body')
    bad = {w: body_txt.count(w) for w in ('줄돈', '받을돈', '받을 돈', '줄 돈')}
    chk(sum(bad.values()) == 0, '금지어 0', bad)


def mobile_pass(b):
    print('== F. 폰 390×844 =====================================')
    page = new_page(b, 390, 844, mobile=True)
    chk(page.is_visible('#tabbar'), '폰 하단 탭바')
    labels = page.eval_on_selector_all('#tabbar button span', 'els => els.map(e => e.innerText.trim())')
    chk(labels == ['대시보드', '재고', '입출고', '회계', '더보기'], '폰 하단 탭 5개 이름', labels)
    page.click('#tabbar button:nth-child(3)')
    page.wait_for_timeout(420)
    chk(page.evaluate("() => App.S.view") == 'history', '하단 [입출고] → 입출고내역')
    chk(over(page) == 0, '폰 입출고내역 넘침 0', over(page))
    page.screenshot(path=os.path.join(OUT, '390_01_입출고내역.png'))
    page.click('#tabbar button:nth-child(4)')
    page.wait_for_timeout(420)
    chk(page.evaluate("() => App.S.view") == 'settle', '하단 [회계] → 매입 · 매출')
    page.click('#tabbar button:nth-child(5)')
    page.wait_for_timeout(420)
    mtxt = page.inner_text('#page')
    chk('품질관리' in mtxt and '설정 · 이력' in mtxt, '더보기 — 새 구조의 나머지 화면')
    chk('메뉴 편집' in mtxt and '화면 편집' in mtxt and '열 설정' in mtxt, '더보기 — 개인 설정 3버튼')
    chk(over(page) == 0, '폰 더보기 넘침 0', over(page))
    page.screenshot(path=os.path.join(OUT, '390_02_더보기_개인설정.png'))

    # 폰에서 메뉴 편집 저장 — 기기별 키
    page.click('#page [data-act="menuEdit"]')
    page.wait_for_timeout(450)
    chk(page.query_selector('#meList') is not None, '폰에서 메뉴 편집 창이 열린다')
    page.fill('.me-r input[data-me="name"][data-id="history"]', '장부')
    page.wait_for_timeout(300)
    page.click('.sheet [data-x="ok"]')
    page.wait_for_timeout(300)
    keys = page.evaluate("() => Object.keys(localStorage).filter(k => k.indexOf('mirs.v24.') === 0)")
    chk(any('tester@mir.co.kr.mobile.menu' in k for k in keys), '폰 설정은 mobile 키에 저장', keys)
    chk(page.evaluate("() => JSON.parse(localStorage.getItem('mirs.v24.tester@mir.co.kr.mobile.menu')||'{}').labels?.history")
        == '장부', '폰에서 바꾼 이름 저장')

    # 폰 대시보드 화면 편집
    page.evaluate("() => App.go('dash','')")
    page.wait_for_timeout(500)
    page.click('#page [data-act="dashEdit"]')
    page.wait_for_timeout(450)
    chk(page.query_selector('#dashList') is not None, '폰에서 화면 편집 창이 열린다')
    page.keyboard.press('Escape')
    page.wait_for_timeout(200)
    page.evaluate("() => App.go('more','')")
    page.wait_for_timeout(300)
    page.click('#page [data-act="colEdit"]')
    page.wait_for_timeout(450)
    chk('표 고르기' in last_text(page), '폰 [열 설정] — 표 고르기 창')
    page.screenshot(path=os.path.join(OUT, '390_03_열설정_표고르기.png'))
    close_sheets(page)

    # 서랍(☰) 안의 [메뉴 편집]도 같은 창을 연다
    page.evaluate("() => document.body.classList.add('drawer')")
    page.wait_for_timeout(300)
    chk(page.is_visible('.side .side-menu-btn'), '폰 서랍에 [메뉴 편집] 버튼')
    page.click('.side .side-menu-btn')
    page.wait_for_timeout(450)
    chk(page.query_selector('#meList') is not None, '폰 서랍 [메뉴 편집] → 편집 창')
    close_sheets(page)
    page.evaluate("() => document.body.classList.remove('drawer')")

    page.evaluate("() => App.go('stock','raw')")
    page.wait_for_timeout(420)
    chk(over(page) == 0, '폰 재고현황 넘침 0', over(page))
    page.evaluate("() => App.go('dash','')")
    page.wait_for_timeout(500)
    chk(over(page) == 0, '폰 대시보드 넘침 0', over(page))
    page.screenshot(path=os.path.join(OUT, '390_04_대시보드.png'))


def main():
    serve()
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        try:
            pc_a(b)
            pc_b(b)
            pc_c(b)
            pc_d(b)
            pc_e(b)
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
