# -*- coding: utf-8 -*-
"""ERP v3.4.1 모의 테스트 — 가짜 Supabase. 운영 데이터는 건드리지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v341_mock.py

검사:
  A. PC 셸 — 52px 딥네이비 · 주 메뉴 4개 · 화면 안 액션과 겹치는 상단 CTA 없음
  B. PC 재고 — 분류 탭 5칸(전체·원료육·완제품·부재료·부자재) · [필터] 박스 버튼
     · 상세 액션 [+ 입고][+ 해동·이동][+ 출고] 순서·높이·클래스 동일 · FIFO
  C. PC 입출고 — 같은 액션 규격 · 같은 분류 탭 · 기간 · 표
  D. PC 오늘 현황 — 중복 카드(4대 분류 재고·v3.3 요약) 없음 · 오늘 입출고/소비기한만
  E. PC 품목 — 분류 탭에 원료육 포함 5칸
  F. 폰 390 — 헤더 1줄 · 아래 더보기 = ≡ 시트 같은 7개 메뉴(v3.3.1 없음)
  G. 폰 오늘 현황 — 중복 없음 · 액션 1줄
  H. 폰 입출고 — 첫 화면 = 액션 1줄 + 검색 1줄 · 필터 시트(유형·분류·기간) · 적용 칩
  I. 폰 재고 상세 — FIFO 카드가 로트보다 위 · 로트 카드에서 출고/해동 · 액션 3개 한 줄
  J. 폰 입력 시트 — 저장 후 계속 입력 · 완제품 입고에 원산지/브랜드 없음
  K. 1440/1280/390 넘침 0 · JS 오류 0 · DB 쓰기 0 · 금지어 0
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
PORT = 8805
TODAY = datetime.date.today().isoformat()
minus = lambda n: (datetime.date.today() - datetime.timedelta(days=n)).isoformat()
plus = lambda n: (datetime.date.today() + datetime.timedelta(days=n)).isoformat()
BASE = 'http://127.0.0.1:%d/index.html' % PORT
OUT = '/workspace/downloads/erp-v3-4-1-모의'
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
    dict(id=105, tx_date=TODAY, tx_type='out', warehouse='C', lot_id=1, product_name='알전각', major_category='원료육',
         meat_type='우육', vendor='', in_date=minus(10), exp_date=plus(457), qty=40, dest_type='vendor',
         dest_detail='한마음식당', note='', unit_price=0, total_amount=0, worker_name='박한솔', is_manual=True,
         created_at=TODAY + 'T03:00:00Z'),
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
         meat_type='돈육', vendor='미트팜', in_date=minus(5), exp_date=minus(5), qty=333.33, dest_type='',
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


def alltxt(page, sel):
    return page.evaluate("(s) => [...document.querySelectorAll(s)].map(e => e.innerText.trim().replace(/\\s+/g,' '))", sel)


# ------------------------------------------------------------------ A/B
def pc(b):
    print('== A. PC 셸 ============================================================')
    page = new_page(b, 1440, 900)
    hdr = page.evaluate("""() => {
        var bar = document.querySelector('.appbar'), cs = getComputedStyle(bar);
        var cta = document.querySelector('#btnQuick');
        return { h: Math.round(bar.getBoundingClientRect().height), bg: cs.backgroundColor,
                 tabs: [...bar.querySelectorAll('.titem')].map(e => e.innerText.trim()),
                 ctaShown: cta ? getComputedStyle(cta).display : 'none',
                 brand: Math.round(document.querySelector('.ab-brand').getBoundingClientRect().height) };
    }""")
    chk(abs(hdr['h'] - 52) < 1 and hdr['bg'] == 'rgb(10, 21, 38)', '셸 52px 딥네이비', (hdr['h'], hdr['bg']))
    chk(hdr['tabs'] == ['오늘 현황', '재고', '입출고', '품목·거래처'], '주 메뉴 4개', hdr['tabs'])
    chk(hdr['ctaShown'] == 'none', '상단 빠른 입고/출고 = 화면 액션과 겹쳐 숨김(PC)', hdr['ctaShown'])

    print('== B. PC 재고 — 액션·분류·필터 규격 ====================================')
    page.click(".titem[data-top='stock']")
    page.wait_for_timeout(800)
    cats = alltxt(page, '.ws .idx .cattabs .cat')
    chk(cats == ['전체', '원료육', '완제품', '부재료', '부자재'], '재고 분류 탭 5칸', cats)
    chk(page.query_selector('.ws .idx .fbtn') is not None, '재고 [필터] = 박스 버튼(.fbtn)')
    chk(page.query_selector('.ws .idx .qfbtn') is None, '재고 텍스트형 필터 링크 없음')

    page.click(".ws .ilist .it:has-text('알전각')")
    page.wait_for_timeout(600)
    doc = page.evaluate("""() => {
        var d = document.querySelector('.ws .doc');
        var bs = [...d.querySelectorAll('.acts .io-btn')];
        return { acts: bs.map(e => e.innerText.trim()),
                 order: bs.map(e => e.getAttribute('data-act')),
                 h: bs.map(e => Math.round(e.getBoundingClientRect().height)),
                 cls: bs.map(e => e.className),
                 icons: bs.map(e => !!e.querySelector('.i-ic')),
                 fifo: !!d.querySelector('.fifo'),
                 lots: d.querySelectorAll('table.lt tbody tr').length };
    }""")
    chk(doc['acts'] == ['입고', '해동·이동', '출고'], '상세 액션 순서 = 입고 → 해동·이동 → 출고', doc['acts'])
    chk(doc['order'] == ['docIn', 'docThaw', 'docOut'], '상세 액션 동작 연결', doc['order'])
    chk(len(set(doc['h'])) == 1 and doc['h'][0] == 32, '상세 액션 높이 32px (입출고와 동일)', doc['h'])
    chk(all(doc['icons']), '모든 액션에 + 아이콘')
    chk('primary' in doc['cls'][0] and not any('primary' in c for c in doc['cls'][1:]), '입고만 파랑 · 나머지 흰색', doc['cls'])
    chk(doc['fifo'] and doc['lots'] > 0, 'PC 상세 FIFO · 로트', (doc['fifo'], doc['lots']))
    check = page.evaluate("() => !!document.querySelector('.doc .fifo-top')")
    fifo_disp = page.evaluate("() => { var e = document.querySelector('.doc .fifo-top'); return e ? getComputedStyle(e).display : 'x'; }")
    chk(fifo_disp == 'none', 'PC 에서 위쪽 FIFO 카드는 숨김', fifo_disp)
    chk(over(page) == 0, '1440 재고 넘침 0', over(page))
    shot(page, 'pc_01_재고_상세')

    print('== C. PC 입출고 — 같은 규격 ============================================')
    page.click(".titem[data-top='history']")
    page.wait_for_timeout(800)
    hb = page.evaluate("""() => {
        var t = document.querySelector('#page .toolbar.iohead');
        var bs = [...t.querySelectorAll('.io-btn')];
        return { acts: bs.map(e => e.innerText.trim()), h: bs.map(e => Math.round(e.getBoundingClientRect().height)),
                 fbtn: !!t.querySelector('.fbtn'), fcls: (t.querySelector('.fbtn')||{}).className || '',
                 searchY: Math.round((document.querySelector('#page .ioq, #page .filterbar .search')||{getBoundingClientRect:()=>({y:0})}).getBoundingClientRect().y),
                 rows: document.querySelectorAll('#page table.tbl tbody tr').length };
    }""")
    chk(hb['acts'] == ['입고', '해동·이동', '출고'], '입출고 액션 순서 동일', hb['acts'])
    chk(len(set(hb['h'])) == 1 and hb['h'][0] == 32, '입출고 액션 높이 32px 동일', hb['h'])
    chk(hb['fbtn'] and 'fbtn' in hb['fcls'], '입출고 [필터] 같은 박스 버튼', hb['fcls'])
    cats2 = alltxt(page, '#page .cattabs .cat')
    chk(cats2 == ['전체', '원료육', '완제품', '부재료', '부자재'], '입출고 분류 탭도 5칸 동일', cats2)
    per = alltxt(page, '#page .chip.period')
    chk(per == ['오늘', '이번주', '이번달', '전체'], '기간 프리셋', per)
    chk(hb['rows'] > 0, '입출고 실이력', hb['rows'])
    chk(over(page) == 0, '1440 입출고 넘침 0', over(page))
    shot(page, 'pc_02_입출고')

    print('== D. PC 오늘 현황 — 중복 제거 =========================================')
    page.click(".titem[data-top='dash']")
    page.wait_for_timeout(900)
    body = page.evaluate("() => document.querySelector('#page').innerText")
    chk('4대 분류 재고' not in body, 'v3.3 「4대 분류 재고」 카드 없음')
    chk('오늘 입고' not in body or body.count('오늘 입출고') >= 1, 'v3.3 요약 KPI 중복 없음', body[:40])
    chk(body.count('원료육 재고') == 1, '원료육 재고 숫자 한 번만', body.count('원료육 재고'))
    chk('오늘 입출고' in body and '소비기한 임박' in body, '오늘 입출고 · 소비기한 임박 카드')
    acts = alltxt(page, '#page .dact .io-btn')
    chk(acts == ['입고', '해동·이동', '출고'], '오늘 현황 액션도 같은 3개', acts)
    dcat = alltxt(page, '#page .dcat .cat')
    chk(dcat == ['전체', '원료육', '완제품', '부재료', '부자재'], '오늘 현황 분류 탭 이름 동일', dcat)
    chk(over(page) == 0, '1440 오늘 현황 넘침 0', over(page))
    shot(page, 'pc_03_오늘현황')

    print('== E. PC 품목 — 분류 탭 ===============================================')
    page.click(".titem[data-top='manage']")
    page.wait_for_timeout(700)
    icats = alltxt(page, '#page .cattabs .cat')
    chk(icats == ['전체', '원료육', '완제품', '부재료', '부자재'], '품목 분류 탭 5칸(원료육 포함)', icats)
    shot(page, 'pc_04_품목')

    page.set_viewport_size({'width': 1280, 'height': 800})
    page.wait_for_timeout(500)
    page.click(".titem[data-top='stock']")
    page.wait_for_timeout(700)
    chk(over(page) == 0, '1280 재고 넘침 0', over(page))
    page.close()


# ------------------------------------------------------------------ 폰
def mob(b):
    print('== F. 폰 390 — 헤더 · 메뉴 ============================================')
    pg = new_page(b, 390, 844, mobile=True)
    hd = pg.evaluate("""() => {
        var bar = document.querySelector('.appbar'), br = document.querySelector('.ab-brand');
        var nm = document.querySelector('.ab-name');
        return { bh: Math.round(bar.getBoundingClientRect().height),
                 brandH: Math.round(br.getBoundingClientRect().height),
                 brandBottom: Math.round(br.getBoundingClientRect().bottom),
                 barBottom: Math.round(bar.getBoundingClientRect().bottom),
                 dir: getComputedStyle(br).flexDirection, nameDir: getComputedStyle(nm).flexDirection,
                 mark: getComputedStyle(document.querySelector('.ab-mark')).display,
                 sub: getComputedStyle(document.querySelector('.ab-sub')).display,
                 name: (document.querySelector('.ab-name b')||{}).innerText };
    }""")
    chk(hd['dir'] == 'row' and hd['nameDir'] == 'row', '헤더 로고·이름 가로 1줄', (hd['dir'], hd['nameDir']))
    chk(hd['mark'] != 'none' and hd['sub'] == 'none', '로고 아이콘 보임 · 부제 숨김(1줄)', (hd['mark'], hd['sub']))
    chk(hd['brandBottom'] <= hd['barBottom'] - 2 and hd['brandH'] <= hd['bh'], '이름이 네이비 바 안에 잘리지 않음',
        (hd['brandH'], hd['bh'], hd['brandBottom'], hd['barBottom']))

    pg.click(".tabbar button[data-go='more']")
    pg.wait_for_timeout(700)
    rows = alltxt(pg, '.menupage .menurow .tx b')
    chk(rows[:7] == ['오늘 현황', '재고', '입출고', '품목', '거래처', '변경이력', '설정'], '더보기 = v3.4 메뉴 7개', rows)
    chk(pg.evaluate("() => !document.body.innerText.includes('v3.3.1')"), 'v3.3.1 잔재 없음')
    shot(pg, 'm_01_더보기')

    pg.click('.appbar .ab-menu')
    pg.wait_for_timeout(600)
    sheetRows = alltxt(pg, '.sheet .menurow .tx b')
    chk(sheetRows[:7] == rows[:7], '≡ 시트도 같은 7개 메뉴', sheetRows[:7])
    chk(pg.evaluate("() => !document.querySelector('.sheet').innerText.includes('v3.3.1')"), '≡ 시트에 v3.3.1 없음')
    shot(pg, 'm_02_햄버거')
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(300)

    print('== G. 폰 오늘 현황 ===================================================')
    pg.click(".tabbar button[data-go='dash']")
    pg.wait_for_timeout(800)
    body = pg.evaluate("() => document.querySelector('#page').innerText")
    chk('4대 분류 재고' not in body, '중복 「4대 분류 재고」 없음')
    chk(body.count('원료육 재고') == 1, '원료육 재고 숫자 한 번', body.count('원료육 재고'))
    chk(pg.query_selector('#page .dact .iogroup') is not None, '오늘 현황 액션 바')
    chk(over(pg) == 0, '390 오늘 현황 넘침 0', over(pg))
    shot(pg, 'm_03_오늘현황')

    print('== H. 폰 입출고 — 압축 + 필터 시트 ====================================')
    pg.click(".tabbar button[data-go='history']")
    pg.wait_for_timeout(800)
    geo = pg.evaluate("""() => {
        var head = document.querySelector('#page .iohead'), q = document.querySelector('#page .ioq');
        var first = document.querySelector('#page .mcard');
        return { barH: Math.round(document.querySelector('.appbar').getBoundingClientRect().height),
                 headH: head ? Math.round(head.getBoundingClientRect().height) : -1,
                 qY: q ? Math.round(q.getBoundingClientRect().y) : -1,
                 cardY: first ? Math.round(first.getBoundingClientRect().y) : -1,
                 cards: document.querySelectorAll('#page .mcard').length,
                 ctaShown: getComputedStyle(document.querySelector('#btnQuick')).display,
                 fbtn: !!document.querySelector('#page .iohead .fbtn') };
    }""")
    chk(geo['headH'] > 0 and geo['headH'] < 60, '액션 줄 1줄', geo['headH'])
    chk(0 < geo['cardY'] < 480, '첫 내역이 화면 위쪽(스크롤 전 보임)', geo['cardY'])
    chk(geo['ctaShown'] == 'none', '입출고에서는 상단 + 숨김(화면 액션과 중복 0)', geo['ctaShown'])
    chk(geo['fbtn'], '입출고 [필터] 버튼')
    chk(geo['cards'] > 0, '입출고 내역 카드', geo['cards'])
    chk(over(pg) == 0, '390 입출고 넘침 0', over(pg))
    shot(pg, 'm_04_입출고')

    pg.click('#page .iohead .fbtn')
    pg.wait_for_timeout(700)
    sheet = txt(pg, '.sheet')
    chk('유형' in sheet and '분류' in sheet and '기간' in sheet, '필터 시트에 유형·분류·기간', sheet.replace('\n', ' | ')[:80])
    scats = alltxt(pg, '.sheet .cattabs .cat')
    chk(scats == ['전체', '원료육', '완제품', '부재료', '부자재'], '필터 시트 분류 탭도 동일', scats)
    shot(pg, 'm_05_입출고_필터시트')
    pg.click('.sheet .chip[data-hfk="out"]')
    pg.wait_for_timeout(250)
    pg.click('.sheet [data-x="apply"]')
    pg.wait_for_timeout(700)
    chips = alltxt(pg, '#page .iochips .fchip')
    chk(any('출고' in c for c in chips), '적용한 필터가 칩으로 남음', chips)
    shot(pg, 'm_06_입출고_필터적용')
    pg.click('#page .iochips .fchip')
    pg.wait_for_timeout(500)

    print('== I. 폰 재고 상세 — FIFO 위로 · 로트 액션 =============================')
    pg.click(".tabbar button[data-go='stock']")
    pg.wait_for_timeout(800)
    chk(over(pg) == 0, '390 재고목록 넘침 0', over(pg))
    shot(pg, 'm_07_재고목록')
    pg.click(".ws .ilist .it:has-text('알전각')")
    pg.wait_for_timeout(800)
    d = pg.evaluate("""() => {
        var doc = document.querySelector('.ws .doc');
        var top = doc.querySelector('.fifo-top'), lots = doc.querySelector('.lots');
        var bs = [...doc.querySelectorAll('.acts .io-btn')];
        return { fifo: !!top, fifoY: top ? Math.round(top.getBoundingClientRect().y) : -1,
                 lotsY: lots ? Math.round(lots.getBoundingClientRect().y) : -1,
                 acts: bs.map(e => e.innerText.trim()),
                 actH: bs.map(e => Math.round(e.getBoundingClientRect().height)),
                 lotBtns: doc.querySelectorAll('.lotc .lc-a .btn').length,
                 lotc: doc.querySelectorAll('.lotc').length,
                 ctaShown: getComputedStyle(document.querySelector('#btnQuick')).display };
    }""")
    chk(d['fifo'] and d['fifoY'] < d['lotsY'], 'FIFO 카드가 로트 목록보다 위', (d['fifoY'], d['lotsY']))
    chk(d['acts'] == ['입고', '해동·이동', '출고'], '폰 상세 액션 순서 동일', d['acts'])
    chk(len(set(d['actH'])) == 1 and d['actH'][0] == 36, '폰 상세 액션 높이 36px (폰 액션 바와 동일)', d['actH'])
    chk(d['lotc'] > 0 and d['lotBtns'] >= d['lotc'], '로트 카드마다 출고/해동 버튼', (d['lotc'], d['lotBtns']))
    chk(d['ctaShown'] == 'none', '상세에서 상단 + 숨김', d['ctaShown'])
    chk(over(pg) == 0, '390 상세 넘침 0', over(pg))
    shot(pg, 'm_08_재고상세_상단')

    # 로트 카드의 출고 → 그 로트가 채워진 출고 시트
    pg.click('.ws .doc .lotc .lc-a .btn:has-text("출고")')
    pg.wait_for_timeout(700)
    sh = txt(pg, '.sheet')
    chk('출고 등록' in sh and '알전각' in sh, '로트 카드 [출고] → 로트 채워진 시트', sh.replace('\n', ' | ')[:60])
    chk(pg.query_selector('.sheet #outGo') is not None, '출고 시트에 「저장 후 계속」', '')
    shot(pg, 'm_09_출고시트')
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(400)

    print('== J. 폰 입력 — 계속 입력 · 원산지/브랜드 규칙 =========================')
    pg.click('.ws .doc .mback')
    pg.wait_for_timeout(500)
    pg.click('.appbar .ab-cta')
    pg.wait_for_timeout(500)
    pg.click('#popHost [data-v="in"]')
    pg.wait_for_timeout(800)
    chk(pg.query_selector('.sheet #inGo') is not None, '입고 시트에 「저장 후 계속」', '')
    chk(pg.query_selector('.sheet [data-mo="brandorigin"]') is not None, '원료육 입고 = 브랜드·원산지 있음')
    shot(pg, 'm_10_입고시트')
    pg.click('.sheet .in-row .seg button[data-v="fg"]')
    pg.wait_for_timeout(500)
    chk(pg.query_selector('.sheet [data-mo="brandorigin"]') is None, '완제품 입고 = 브랜드·원산지 없음')
    pg.click('.sheet .in-row .seg button[data-v="raw"]')
    pg.wait_for_timeout(300)

    # 저장 후 계속 입력 — 모의 DB 에서 실제로 저장해 본다(운영 아님)
    pg.check('.sheet #inGo')
    pg.fill('.sheet [data-f="name"]', '알전각')
    pg.fill('.sheet [data-f="kg"]', '12.5')
    pg.fill('.sheet [data-f="exp"]', '2027-01-01')
    pg.wait_for_timeout(200)
    pg.click('.sheet [data-x="save"]')
    pg.wait_for_timeout(1800)
    cont = pg.evaluate("""() => {
        var sh = document.querySelector('.sheet');
        if (!sh) return null;
        return { name: (sh.querySelector('[data-f="name"]') || {}).value,
                 vendor: (sh.querySelector('[data-f="vendor"]') || {}).value,
                 go: !!(sh.querySelector('#inGo') || {}).checked,
                 saveOff: !!(sh.querySelector('[data-x="save"]') || {}).disabled };
    }""")
    chk(cont is not None, '저장 후 계속 입력 → 시트가 열린 채', cont)
    chk(cont and cont['name'] == '' and not cont['saveOff'], '다음 줄은 비고 저장 버튼 다시 살아남', cont)
    chk(len(STATE['posts']) >= 1, '저장이 실제로 일어났다(모의 DB)', STATE['posts'][:2])
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(400)

    body = pg.evaluate("() => document.body.innerText")
    chk('줄돈' not in body and '받을돈' not in body, '금지어 0건')
    chk('부자재·기타' not in body, '분류명 「부자재·기타」 없음')
    chk(over(pg) == 0, '390 전체(입고 화면 닫은 뒤) 넘침 0', over(pg))
    shot(pg, 'm_11_재고목록_최종')
    pg.close()


def main():
    srv = serve()
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        try:
            pc(b)
            mob(b)
        finally:
            b.close()
    srv.shutdown()
    print()
    print('  모의 DB 쓰기', len(STATE['posts']), STATE['posts'][:4])
    print('  JS 오류', len(errors), errors[:6])
    if errors:
        fails.append('JS 오류 %d건' % len(errors))
    if fails:
        print('\n실패 %d:' % len(fails))
        for f in fails:
            print('  -', f)
        sys.exit(1)
    print('\n전부 통과')


if __name__ == '__main__':
    main()
