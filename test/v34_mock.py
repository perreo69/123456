# -*- coding: utf-8 -*-
"""ERP v3.4 「백지 설계」 모의 테스트 — 가짜 Supabase, 운영 데이터는 건드리지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v34_mock.py

검사:
  A. 상단 딥네이비 셸 — 왼쪽 사이드바 없음 · 주 메뉴 4개 · 빠른 입출고 · ⌘K · 알림 · 사용자
  B. 재고 2패널 — 분류 세그먼트 · 퀵필터 · 정렬 · 품목 클릭 → 상세 · 보유 로트 표
     · 실제 tx_logs 타임라인 · FIFO 카드 · [이 로트로 출고] → 출고 팝업 로트 채워짐
  C. 오늘 현황 — 전체 창고 요약 · 냉동/냉장 비중 · 경보 · 최근 입력
  D. 입출고 — [+ 입고][+ 해동·이동][+ 출고][엑셀] · 기간 프리셋 · [필터](기본값 저장 버튼)
  E. 품목·거래처 — 서브탭 품목 · 거래처 · 설정 · 변경이력
  F. 폰 390 — 하단 4탭 · 목록 → 상세 → ← 목록 · 넘침 0
  G. 1440/1280/390 가로 넘침 0 · JS 오류 0 · DB 쓰기 0
"""
import datetime
import os
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8804
TODAY = datetime.date.today().isoformat()
minus = lambda n: (datetime.date.today() - datetime.timedelta(days=n)).isoformat()
plus = lambda n: (datetime.date.today() + datetime.timedelta(days=n)).isoformat()
BASE = 'http://127.0.0.1:%d/index.html' % PORT
OUT = '/workspace/downloads/erp-v3-4-모의'
os.makedirs(OUT, exist_ok=True)
fails, errors, writes = [], [], []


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


def raw(i, name, meat, origin, brand, vendor, fq, cq, ind, exp, price=10000):
    return dict(id=i, product_name=name, vendor=vendor, brand=brand, origin=origin, meat_type=meat,
                frozen_qty=fq, chilled_qty=cq, in_date=ind, exp_date=exp, unit_price=price,
                major_category='원료육')


LOTS = [
    raw(1, '알전각', '우육', '호주', '스위프트/SWIFT', '선우프레시', 672.84, 189.64, minus(10), plus(457), 18500),
    raw(2, '알전각', '우육', '호주', 'AMH', '(주)선우프레시', 438.70, 0, minus(7), plus(567), 18000),
    raw(3, '알전각', '우육', '호주', 'AMH', '(주)선우프레시', 821.10, 0, minus(3), plus(561), 18200),
    raw(4, '로인립', '돈육', '국내', '도드람', '미트박스', 2901.54, 0, minus(20), plus(300), 12000),
    raw(5, '목전지', '돈육', '미국', '엠에스', '미트박스', 1538.19, 0, minus(30), plus(210), 9800),
    raw(6, '닭정육', '계육', '국내', '하림', '한마음유통', 986.00, 200.00, minus(15), plus(120), 6200),
    raw(7, '미추리삼겹', '돈육', '국내', '미트팜', '미트팜', 333.33, 0, minus(120), minus(5), 11000),
    raw(8, '등갈비', '돈육', '국내', '도드람', '미트박스', 755.50, 0, minus(25), plus(200), 13000),
]
LOGS = [
    dict(id=101, tx_date=minus(10), tx_type='in', warehouse='F', lot_id=1, product_name='알전각', major_category='원료육',
         meat_type='우육', vendor='선우프레시', in_date=minus(10), exp_date=plus(457), qty=862.48, dest_type='',
         dest_detail='', note='', unit_price=18500, total_amount=15955880, worker_name='박한솔', is_manual=True,
         created_at=minus(10) + 'T01:00:00Z'),
    dict(id=102, tx_date=minus(7), tx_type='in', warehouse='F', lot_id=2, product_name='알전각', major_category='원료육',
         meat_type='우육', vendor='(주)선우프레시', in_date=minus(7), exp_date=plus(567), qty=438.70, dest_type='',
         dest_detail='', note='', unit_price=18000, total_amount=7896600, worker_name='정사원', is_manual=True,
         created_at=minus(7) + 'T01:00:00Z'),
    dict(id=103, tx_date=minus(3), tx_type='in', warehouse='F', lot_id=3, product_name='알전각', major_category='원료육',
         meat_type='우육', vendor='(주)선우프레시', in_date=minus(3), exp_date=plus(561), qty=821.10, dest_type='',
         dest_detail='', note='', unit_price=18200, total_amount=14944020, worker_name='정사원', is_manual=True,
         created_at=minus(3) + 'T02:00:00Z'),
    dict(id=104, tx_date=TODAY, tx_type='thaw', warehouse='F', lot_id=1, product_name='알전각', major_category='원료육',
         meat_type='우육', vendor='선우프레시', in_date=minus(10), exp_date=plus(457), qty=189.64, dest_type='',
         dest_detail='', note='양념용', unit_price=0, total_amount=0, worker_name='박한솔', is_manual=True,
         created_at=TODAY + 'T00:30:00Z'),
    dict(id=105, tx_date=minus(1), tx_type='out', warehouse='C', lot_id=1, product_name='알전각', major_category='원료육',
         meat_type='우육', vendor='', in_date=minus(10), exp_date=plus(457), qty=40, dest_type='vendor',
         dest_detail='한마음식당', note='', unit_price=0, total_amount=0, worker_name='박한솔', is_manual=True,
         created_at=minus(1) + 'T03:00:00Z'),
    dict(id=106, tx_date=minus(20), tx_type='in', warehouse='F', lot_id=4, product_name='로인립', major_category='원료육',
         meat_type='돈육', vendor='미트박스', in_date=minus(20), exp_date=plus(300), qty=2901.54, dest_type='',
         dest_detail='', note='', unit_price=12000, total_amount=34818480, worker_name='박한솔', is_manual=True,
         created_at=minus(20) + 'T01:00:00Z'),
    dict(id=107, tx_date=minus(30), tx_type='in', warehouse='F', lot_id=5, product_name='목전지', major_category='원료육',
         meat_type='돈육', vendor='미트박스', in_date=minus(30), exp_date=plus(210), qty=1538.19, dest_type='',
         dest_detail='', note='', unit_price=9800, total_amount=15074262, worker_name='박한솔', is_manual=True,
         created_at=minus(30) + 'T01:00:00Z'),
    dict(id=108, tx_date=minus(15), tx_type='in', warehouse='F', lot_id=6, product_name='닭정육', major_category='원료육',
         meat_type='계육', vendor='한마음유통', in_date=minus(15), exp_date=plus(120), qty=1186, dest_type='',
         dest_detail='', note='', unit_price=6200, total_amount=7353200, worker_name='정사원', is_manual=True,
         created_at=minus(15) + 'T01:00:00Z'),
    dict(id=109, tx_date=minus(120), tx_type='in', warehouse='F', lot_id=7, product_name='미추리삼겹', major_category='원료육',
         meat_type='돈육', vendor='미트팜', in_date=minus(120), exp_date=minus(5), qty=333.33, dest_type='',
         dest_detail='', note='', unit_price=11000, total_amount=3666630, worker_name='박한솔', is_manual=True,
         created_at=minus(120) + 'T01:00:00Z'),
    dict(id=110, tx_date=minus(25), tx_type='in', warehouse='F', lot_id=8, product_name='등갈비', major_category='원료육',
         meat_type='돈육', vendor='미트박스', in_date=minus(25), exp_date=plus(200), qty=755.50, dest_type='',
         dest_detail='', note='', unit_price=13000, total_amount=9821500, worker_name='박한솔', is_manual=True,
         created_at=minus(25) + 'T01:00:00Z'),
]
FPS = [
    dict(code='W00000001', name='양념 닭갈비', category='완제품', spec='500g', unit='개', stock=160,
         in_price=2500, out_price=4000, expiry=plus(365), supplier='자체생산', active=True),
    dict(code='M00000001', name='일식커리소스-Y 1kg', category='부재료', spec='1kg', unit='개', stock=8,
         in_price=5630, out_price=7000, expiry=plus(300), supplier='아이작', active=True),
    dict(code='S00000001', name='진공포장지 20cm', category='부자재', spec='20cm', unit='봉', stock=3,
         in_price=12000, out_price=0, expiry='', supplier='동일팩', active=True),
]
FPLOTS = [
    dict(id=1, code='W00000001', lot_no='P-2611-01', category='완제품', name='양념 닭갈비', spec='500g', unit='개',
         qty=100, in_price=2500, out_price=4000, exp_date=plus(365), in_date=minus(9), supplier='자체생산', memo=''),
    dict(id=2, code='W00000001', lot_no='P-2612-02', category='완제품', name='양념 닭갈비', spec='500g', unit='개',
         qty=60, in_price=2400, out_price=4000, exp_date=plus(368), in_date=TODAY, supplier='한마음식당', memo=''),
    dict(id=4, code='M00000001', lot_no='M-2611-04', category='부재료', name='일식커리소스-Y 1kg', spec='1kg', unit='개',
         qty=8, in_price=5630, out_price=7000, exp_date=plus(300), in_date=minus(12), supplier='아이작', memo=''),
    dict(id=5, code='S00000001', lot_no='S-2611-05', category='부자재', name='진공포장지 20cm', spec='20cm', unit='봉',
         qty=3, in_price=12000, out_price=0, exp_date='', in_date=minus(12), supplier='동일팩', memo=''),
]
FPLOGS = [
    dict(id=51, tx_date=minus(4), tx_type='OUT', code='W00000001', name='양념 닭갈비', category='완제품', spec='500g',
         unit='개', qty=6, in_price=0, out_price=4000, amount=24000, expiry=plus(365), partner='한마음식당',
         note='', source='manual', worker_name='박한솔', undone=False, lot_id=1, lot_no='P-2611-01', in_date=minus(9),
         created_at=minus(4) + 'T03:00:00Z'),
    dict(id=53, tx_date=TODAY, tx_type='IN', code='W00000001', name='양념 닭갈비', category='완제품', spec='500g',
         unit='개', qty=60, in_price=2400, out_price=0, amount=144000, expiry=plus(368), partner='한마음식당',
         note='', source='buy', worker_name='정사원', undone=False, lot_id=2, lot_no='P-2612-02', in_date=TODAY,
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
    page.route('**/gzufnyglmvgzqlpek.supabase.co/**', handler)
    page.route('**/gzufnyglmvgzqltepock.supabase.co/**', handler)
    page.goto(BASE, wait_until='domcontentloaded')
    page.wait_for_timeout(400)
    login(page)
    return page


def over(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def shot(page, name):
    path = os.path.join(OUT, name + '.png')
    page.screenshot(path=path)
    print('  캡처', path)


def txt(page, sel):
    return page.evaluate("(s) => { var e = document.querySelector(s); return e ? e.innerText.trim() : ''; }", sel)


# ------------------------------------------------------------------ A
def pc_a(b):
    print('== A. 상단 딥네이비 셸 ===================================================')
    page = new_page(b, 1440, 900)
    hdr = page.evaluate("""() => {
        var bar = document.querySelector('.appbar');
        if (!bar) return null;
        var cs = getComputedStyle(bar);
        var side = document.querySelector('.side');
        return { h: bar.getBoundingClientRect().height, bg: cs.backgroundColor,
                 sideShown: side ? getComputedStyle(side).display : 'none',
                 tabs: [...bar.querySelectorAll('.titem')].map(e => e.innerText.trim().replace(/\\s+/g, ' ')),
                 cta: !!document.querySelector('#btnQuick'), search: !!document.querySelector('#abSearch'),
                 bell: !!document.querySelector('#btnBell'), user: !!document.querySelector('.ab-user'),
                 mainLeft: Math.round(document.querySelector('.main').getBoundingClientRect().left) };
    }""")
    chk(hdr is not None, '상단 셸이 있다')
    chk(hdr and abs(hdr['h'] - 52) < 1, '셸 높이 52px', hdr and hdr['h'])
    chk(hdr and hdr['bg'] == 'rgb(10, 21, 38)', '딥네이비 #0A1526', hdr and hdr['bg'])
    chk(hdr and hdr['sideShown'] == 'none', '왼쪽 사이드바 없음', hdr and hdr['sideShown'])
    chk(hdr and hdr['tabs'] == ['오늘 현황', '재고', '입출고', '품목·거래처'], '주 메뉴 4개', hdr and hdr['tabs'])
    chk(hdr and hdr['cta'] and hdr['search'] and hdr['bell'] and hdr['user'], '빠른 입출고 · ⌘K · 알림 · 사용자')
    chk(hdr and hdr['mainLeft'] == 0, '본문이 왼쪽 끝부터', hdr and hdr['mainLeft'])

    page.click('#btnQuick')
    page.wait_for_timeout(250)
    pop = txt(page, '#popHost')
    chk('입고' in pop and '해동' in pop and '출고' in pop, '빠른 입출고 메뉴 3가지', pop.replace('\n', ' | ')[:90])
    page.keyboard.press('Escape')
    page.wait_for_timeout(150)
    chk(page.evaluate("() => document.querySelector('#popHost').hidden"), 'ESC 로 닫힘')

    page.keyboard.press('Control+k')
    page.wait_for_timeout(250)
    chk(page.evaluate("() => !!document.querySelector('#popQ')"), '⌘K 검색창 열림')
    page.fill('#popQ', '알전')
    page.wait_for_timeout(300)
    r = txt(page, '#popRes')
    chk('알전각' in r, '⌘K 검색 결과에 알전각', r.replace('\n', ' | ')[:80])
    page.keyboard.press('Escape')


# ------------------------------------------------------------------ B
def pc_b(b):
    print('== B. 재고 2패널 마스터·디테일 ==========================================')
    page = new_page(b, 1440, 900)
    page.click(".titem[data-top='stock']")
    page.wait_for_timeout(700)
    chk(page.query_selector('.ws .idx') is not None, '왼쪽 품목 인덱스')
    chk(page.query_selector('.ws .doc') is not None, '오른쪽 상세 워크스페이스')
    geo = page.evaluate("""() => {
        var a = document.querySelector('.ws .idx').getBoundingClientRect();
        var d = document.querySelector('.ws .doc').getBoundingClientRect();
        return [Math.round(a.width), Math.round(a.left), Math.round(d.left), Math.round(d.width)];
    }""")
    chk(abs(geo[0] - 380) <= 2, '인덱스 폭 380px', geo[0])
    chk(geo[1] == 0, '인덱스가 왼쪽 끝', geo[1])
    chk(geo[2] >= 379, '상세가 인덱스 오른쪽', geo[2])

    seg = page.evaluate("() => [...document.querySelectorAll('.ws .idx .pill')].map(e => e.innerText.trim())")
    chk(seg == ['전체', '원료육', '완제품', '부재료', '부자재'], '분류 세그먼트 5칸', seg)
    qf = page.evaluate("() => [...document.querySelectorAll('.ws .qfc')].map(e => e.innerText.trim().replace(/\\s+/g,''))")
    chk(len(qf) == 3 and '냉동' in qf[0] and '냉장' in qf[1] and '만료' in qf[2], '퀵필터 냉동·냉장·만료·임박', qf)
    chk(page.query_selector('.ws .idx .search input') is not None, '인덱스 안 검색창')
    chk(page.evaluate("() => !!document.querySelector('.ws .idx .fchips, .ws .idx .qfbtn')"), '[필터] 자리')

    n = page.evaluate("() => document.querySelectorAll('.ws .ilist .it').length")
    chk(n == 6, '원료육 품목 6개(알전각 3로트 합산)', n)
    first = page.evaluate("() => { var e = document.querySelector('.ws .ilist .it.on'); return e ? e.innerText.trim().replace(/\\s+/g,' ') : ''; }")
    chk('로인립' in first, '중량순 1번 = 로인립', first)

    # 품목 클릭 → 상세
    page.click(".ws .it:has-text('알전각')")
    page.wait_for_timeout(500)
    t = txt(page, '.ws .doc .tl h1')
    chk(t == '알전각', '선택 품목 상세 제목', t)
    st = page.evaluate("""() => [...document.querySelectorAll('.ws .doc .stats .st')].map(e => e.innerText.replace(/\\n/g,' '))""")
    chk(any('보유 로트' in x for x in st) and any('최단 소비기한' in x for x in st), '상세 스탯 4칸', st)
    chk(page.query_selector('.ws .doc .comp .trk') is not None, '냉동/냉장 비율 바')
    rows = page.evaluate("() => document.querySelectorAll('.ws .doc table.lt tbody tr').length")
    chk(rows == 3, '보유 로트 3줄', rows)
    head = page.evaluate("() => [...document.querySelectorAll('.ws .doc table.lt thead th')].map(e => e.innerText.trim())")
    chk(head[:5] == ['보관', '브랜드 / 원산지 · 업체', '로트', '입고일', '소비기한'], '로트 표 머리글', head)

    tl = txt(page, '.ws .doc .evs')
    chk('입고' in tl and '해동' in tl and '출고' in tl, '타임라인에 실제 입고·해동·출고', tl.replace('\n', ' | ')[:100])
    chk('LOT-' not in tl, '없는 로트번호를 지어내지 않는다', '')

    fifo = txt(page, '.ws .doc .fifo')
    chk('L-1' in fifo, 'FIFO = 가장 오래 보관 로트(L-1)', fifo.replace('\n', ' | ')[:80])
    chk('이 로트로 출고' in fifo, 'FIFO [이 로트로 출고] 버튼')

    page.click('.ws .doc .fgo')
    page.wait_for_timeout(600)
    sheet = txt(page, '.sheet')
    chk('출고 등록' in sheet, '출고 팝업 열림', sheet[:40])
    chk('알전각' in sheet, '출고 팝업에 품목이 채워짐', '')
    page.keyboard.press('Escape')
    page.wait_for_timeout(300)

    # 상세 헤더의 세 버튼 — 그 품목이 채워진 채로 열린다
    page.click(".ws .doc .acts .btn:has-text('입고')")
    page.wait_for_timeout(700)
    sh_in = txt(page, '.sheet')
    chk('입고 등록' in sh_in, '상세 [입고] → 입고 팝업')
    chk(page.evaluate("() => [...document.querySelectorAll('.sheet input')].some(i => i.value === '알전각')"), '상세 [입고]에 품목 채워짐',
        page.evaluate("() => [...document.querySelectorAll('.sheet input')].map(i => i.value).filter(Boolean).slice(0,4)"))
    page.keyboard.press('Escape')
    page.wait_for_timeout(400)

    page.click(".ws .doc .acts .btn:has-text('해동')")
    page.wait_for_timeout(700)
    sh_th = txt(page, '.sheet')
    chk('해동' in sh_th and '알전각' in sh_th, '상세 [해동·이동]에 로트 채워짐', sh_th.replace('\n', ' | ')[:60])
    page.keyboard.press('Escape')
    page.wait_for_timeout(400)

    page.click(".ws .doc .acts .btn:has-text('출고')")
    page.wait_for_timeout(700)
    sh_out = txt(page, '.sheet')
    chk('출고 등록' in sh_out and '알전각' in sh_out, '상세 [출고]에 로트 채워짐', sh_out.replace('\n', ' | ')[:60])
    page.keyboard.press('Escape')
    page.wait_for_timeout(400)

    # 분류 전환
    page.click(".ws .idx .pill:has-text('완제품')")
    page.wait_for_timeout(600)
    n2 = page.evaluate("() => document.querySelectorAll('.ws .ilist .it').length")
    chk(n2 == 1, '완제품 탭 품목 1개', n2)
    page.click(".ws .idx .pill:has-text('원료육')")
    page.wait_for_timeout(500)

    # 퀵필터
    page.click(".ws .qfc.ex")
    page.wait_for_timeout(400)
    n3 = page.evaluate("() => document.querySelectorAll('.ws .ilist .it').length")
    chk(n3 == 1, '만료·임박(D-30) 1품목', n3)
    page.click(".ws .qfc.ex")
    page.wait_for_timeout(400)

    # 정렬 순환
    s1 = txt(page, '.ws .idx .sortbtn')
    page.click('.ws .idx .sortbtn')
    page.wait_for_timeout(350)
    s2 = txt(page, '.ws .idx .sortbtn')
    chk(s1 != s2 and '이름순' in s2, '정렬 바뀜(중량순→이름순)', (s1, s2))

    page.click(".ws .it:has-text('알전각')")
    page.wait_for_timeout(400)
    shot(page, 'pc_01_재고_마스터디테일')
    chk(over(page) == 0, '1440 넘침 0', over(page))


# ------------------------------------------------------------------ C
def pc_c(b):
    print('== C. 오늘 현황 ==========================================================')
    page = new_page(b, 1440, 900)
    page.click(".titem[data-top='dash']")
    page.wait_for_timeout(700)
    hero = txt(page, '.dh34')
    chk('오늘 현황' in hero, '히어로 제목')
    chk('원료육 재고' in hero and 'kg' in hero, '전체 창고 요약 kg', hero.replace('\n', ' | ')[:120])
    chk('냉동' in txt(page, '.dh34 .hbar') and '냉장' in txt(page, '.dh34 .hbar'), '냉동/냉장 비중 바')
    body = txt(page, '#page')
    chk('소비기한' in body or '경고등' in body, '소비기한 경보 블록')
    chk('최근 입력' in body, '오늘 입출고 내역', '')
    shot(page, 'pc_03_오늘현황')
    chk(over(page) == 0, '1440 넘침 0', over(page))


# ------------------------------------------------------------------ D
def pc_d(b):
    print('== D. 입출고 =============================================================')
    page = new_page(b, 1440, 900)
    page.click(".titem[data-top='history']")
    page.wait_for_timeout(700)
    bar = txt(page, '#page .toolbar')
    chk('입고' in bar and '해동' in bar and '출고' in bar and '엑셀' in bar, '상단 [+ 입고][+ 해동·이동][+ 출고][엑셀]', bar.replace('\n', ' ')[:80])
    per = page.evaluate("() => [...document.querySelectorAll('#page .chip.period')].map(e => e.innerText.trim())")
    chk(per == ['오늘', '이번주', '이번달', '전체'], '기간 프리셋 4개', per)
    chk(page.evaluate("() => document.querySelectorAll('#page input[data-sd]').length") >= 2, '시작~끝 기간 입력')
    chk(page.query_selector('#page .fbtn') is not None, '검색 조건 [필터]')
    page.click('#page .fbtn')
    page.wait_for_timeout(450)
    sh = txt(page, '.sheet')
    chk('검색 조건' in sh, '검색 조건 팝업')
    chk('기본값으로 저장' in sh, '기본값으로 저장 버튼', '')
    page.keyboard.press('Escape')
    page.wait_for_timeout(300)
    rows = page.evaluate("() => document.querySelectorAll('#page table.tbl tbody tr').length")
    chk(rows >= 5, '입출고 표 줄 있음', rows)
    shot(page, 'pc_02_입출고')
    chk(over(page) == 0, '1440 넘침 0', over(page))


# ------------------------------------------------------------------ E
def pc_e(b):
    print('== E. 품목·거래처 ========================================================')
    page = new_page(b, 1440, 900)
    page.click(".titem[data-top='manage']")
    page.wait_for_timeout(700)
    tabs = page.evaluate("() => [...document.querySelectorAll('.subtabs .stab')].map(e => e.innerText.trim())")
    chk(tabs == ['품목', '거래처', '설정', '변경이력'], '서브탭 4개', tabs)
    page.click(".subtabs .stab:has-text('거래처')")
    page.wait_for_timeout(500)
    chk(page.query_selector('#page .search, #page .toolbar') is not None, '거래처 화면 내용')
    chk(page.evaluate("() => [...document.querySelectorAll('.subtabs .stab')].some(e => e.classList.contains('on') && e.innerText.trim() === '거래처')"), '거래처 탭 활성')
    page.click(".subtabs .stab:has-text('설정')")
    page.wait_for_timeout(500)
    chk('내 계정' in txt(page, '#page'), '설정 화면')
    page.click(".subtabs .stab:has-text('변경이력')")
    page.wait_for_timeout(500)
    chk(page.evaluate("() => !!document.querySelector('.subtabs .stab.on')"), '변경이력 전환')
    chk(over(page) == 0, '1440 넘침 0', over(page))


# ------------------------------------------------------------------ F
def pc_f(b):
    print('== F. 폰 390 ============================================================')
    page = new_page(b, 390, 844, mobile=True)
    tb = page.evaluate("""() => {
        var t = document.querySelector('.tabbar');
        var r = t.getBoundingClientRect();
        return { shown: getComputedStyle(t).display, h: Math.round(r.height), bottom: Math.round(r.bottom),
                 items: [...t.querySelectorAll('button')].map(e => e.innerText.trim()) };
    }""")
    chk(tb['shown'] == 'grid' and tb['items'] == ['오늘 현황', '재고', '입출고', '더보기'], '하단 내비 4탭', tb['items'])
    chk(tb['bottom'] >= 840, '하단 내비가 화면 아래에 붙음', tb['bottom'])
    chk(page.evaluate("() => getComputedStyle(document.querySelector('.tnav')).display") == 'none', '폰에서 상단 메뉴 숨김')
    chk(over(page) == 0, '390 넘침 0', over(page))

    page.click(".tabbar button[data-go='stock']")
    page.wait_for_timeout(700)
    chk(page.query_selector('.ws .doc') is not None, '재고 상세 패널 존재')
    chk(page.evaluate("() => getComputedStyle(document.querySelector('.ws .doc')).display") == 'none', '처음엔 목록만')
    shot(page, 'm_01_재고목록')
    chk(over(page) == 0, '390 목록 넘침 0', over(page))

    page.click(".ws .it:has-text('알전각')")
    page.wait_for_timeout(600)
    chk(page.evaluate("() => getComputedStyle(document.querySelector('.ws .doc')).display") != 'none', '품목 탭 → 상세')
    chk(page.evaluate("() => getComputedStyle(document.querySelector('.ws .idx')).display") == 'none', '상세에서 목록 숨김')
    chk(page.query_selector('.ws .doc .mback') is not None and page.is_visible('.ws .doc .mback'), '← 목록 버튼')
    shot(page, 'm_02_재고상세')
    chk(over(page) == 0, '390 상세 넘침 0', over(page))
    page.click('.ws .doc .mback')
    page.wait_for_timeout(500)
    chk(page.evaluate("() => getComputedStyle(document.querySelector('.ws .doc')).display") == 'none', '← 목록으로 복귀')

    page.click(".tabbar button[data-go='more']")
    page.wait_for_timeout(600)
    chk('거래처' in txt(page, '#page') and '설정' in txt(page, '#page'), '더보기 화면')
    chk(over(page) == 0, '390 더보기 넘침 0', over(page))


# ------------------------------------------------------------------ G
def pc_g(b):
    print('== G. 1280 넘침 =========================================================')
    page = new_page(b, 1280, 800)
    page.click(".titem[data-top='stock']")
    page.wait_for_timeout(700)
    chk(over(page) == 0, '1280 재고 넘침 0', over(page))
    page.click(".titem[data-top='history']")
    page.wait_for_timeout(600)
    chk(over(page) == 0, '1280 입출고 넘침 0', over(page))


def main():
    srv = serve()
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        try:
            pc_a(b)
            pc_b(b)
            pc_c(b)
            pc_d(b)
            pc_e(b)
            pc_f(b)
            pc_g(b)
        finally:
            b.close()
    srv.shutdown()
    print()
    print('  쓰기 시도', len([x for x in STATE['posts']]), STATE['posts'][:5])
    print('  JS 오류', len(errors), errors[:6])
    if errors:
        fails.append('JS 오류 %d' % len(errors))
    if len(fails):
        print('\n실패 %d:' % len(fails))
        for f in fails:
            print('  -', f)
        sys.exit(1)
    print('\n전부 통과')


if __name__ == '__main__':
    main()
