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
PORT = 8806
TODAY = datetime.date.today().isoformat()
minus = lambda n: (datetime.date.today() - datetime.timedelta(days=n)).isoformat()
plus = lambda n: (datetime.date.today() + datetime.timedelta(days=n)).isoformat()
BASE = 'http://127.0.0.1:%d/index.html' % PORT
OUT = '/workspace/downloads/erp-v3-4-2-모의'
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




# ------------------------------------------------------------------ 규격 실측
SIGJS = r"""(s) => [...document.querySelectorAll(s)].map(e => {
  var c = getComputedStyle(e), r = e.getBoundingClientRect();
  return { t: (e.innerText || '').trim().replace(/\s+/g, ' ').slice(0, 12),
           h: Math.round(r.height), r: c.borderRadius, fs: c.fontSize, fw: c.fontWeight,
           pad: c.padding, bw: c.borderTopWidth, bd: c.borderTopColor, bg: c.backgroundColor,
           img: c.backgroundImage !== 'none', col: c.color };
})"""


def st(page, sel):
    return page.evaluate(SIGJS, sel)


def key(rows, *fields):
    return [tuple(x[f] for f in fields) for x in rows]


def pc(b):
    keys = ('h', 'r', 'fs', 'fw', 'pad', 'bw', 'bd')
    S = {}
    page = new_page(b, 1440, 900)
    print('== A. 셸 · 캐시 토큰 ====================================================')
    hdr = page.evaluate("""() => {
        var bar = document.querySelector('.appbar'), cs = getComputedStyle(bar);
        var cta = document.querySelector('#btnQuick');
        return { h: Math.round(bar.getBoundingClientRect().height), bg: cs.backgroundColor,
                 tabs: [...bar.querySelectorAll('.titem')].map(e => e.innerText.trim()),
                 cta: cta ? getComputedStyle(cta).display : 'none',
                 refs: [...document.querySelectorAll('link[rel=stylesheet]')].map(e => e.getAttribute('href'))
                       .concat([...document.querySelectorAll('script[src]')].map(e => e.getAttribute('src'))) };
    }""")
    chk(abs(hdr['h'] - 52) < 1 and hdr['bg'] == 'rgb(10, 21, 38)', '셸 52px 딥네이비', (hdr['h'], hdr['bg']))
    chk(hdr['tabs'] == ['오늘 현황', '재고', '입출고', '품목·거래처'], '주 메뉴 4개', hdr['tabs'])
    chk(hdr['cta'] == 'none', 'PC 상단 빠른 입고/출고 숨김', hdr['cta'])
    bad = [u for u in hdr['refs'] if 'v=20261204_3' not in u]
    chk(not bad, 'css·js 전부 ?v=20261204_3', bad[:2])

    print('== B. 재고 ==============================================================')
    page.click(".titem[data-top='stock']")
    page.wait_for_timeout(800)
    S['stock_tabs'] = st(page, '.ws .idx .cattabs .cat')
    S['stock_track'] = st(page, '.ws .idx .cattabs')
    S['stock_fbtn'] = st(page, '.ws .idx .fbtn')
    chk([x['t'] for x in S['stock_tabs']] == ['전체', '원료육', '완제품', '부재료', '부자재'], '재고 분류 탭 5칸', [x['t'] for x in S['stock_tabs']])
    page.click(".ws .ilist .it")
    page.wait_for_timeout(600)
    S['stock_io'] = st(page, '.doc .acts .io-btn')
    chk([x['t'] for x in S['stock_io']] == ['입고', '해동·이동', '출고'], '재고 상세 액션 3개', [x['t'] for x in S['stock_io']])
    chk(over(page) == 0, '1440 재고 넘침 0', over(page))
    shot(page, 'pc_01_재고')

    print('== C. 입출고 ============================================================')
    page.click(".titem[data-top='history']")
    page.wait_for_timeout(900)
    S['hist_io'] = st(page, '#page .toolbar.iohead .io-btn')
    S['hist_tabs'] = st(page, '#page .filterbar .cattabs .cat')
    S['hist_track'] = st(page, '#page .filterbar .cattabs')
    S['hist_fbtn'] = st(page, '#page .toolbar.iohead .fbtn')
    S['hist_xls'] = st(page, '#page .toolbar.iohead .btn.ghost')
    S['hist_col'] = st(page, '#page .filterbar .btn.ghost')
    S['hist_kind'] = st(page, '#page .filterbar .chip')
    S['hist_period'] = st(page, '#page .chip.period')
    S['hist_date'] = st(page, '#page .periodbar .inp[data-sd]')
    chk(page.query_selector('#page table.tbl tbody tr') is not None, '입출고 표')
    chk(over(page) == 0, '1440 입출고 넘침 0', over(page))
    shot(page, 'pc_02_입출고')

    print('== D. 오늘 현황 =========================================================')
    page.click(".titem[data-top='dash']")
    page.wait_for_timeout(1000)
    S['dash_io'] = st(page, '#page .dact .io-btn')
    S['dash_tabs'] = st(page, '#page .dcat .cattabs .cat')
    S['dash_track'] = st(page, '#page .dcat .cattabs')
    chk([x['t'] for x in S['dash_io']] == ['입고', '해동·이동', '출고'], '오늘 현황 액션 3개', [x['t'] for x in S['dash_io']])
    chk(over(page) == 0, '1440 오늘 현황 넘침 0', over(page))
    shot(page, 'pc_03_오늘현황')

    print('== E. 품목·거래처 =======================================================')
    page.click(".titem[data-top='manage']")
    page.wait_for_timeout(800)
    S['mg_tabs'] = st(page, '#page .toolbar .cattabs .cat')
    S['mg_track'] = st(page, '#page .toolbar .cattabs')
    S['mg_fbtn'] = st(page, '#page .toolbar .fbtn')
    S['mg_new'] = st(page, '#page .toolbar .btn.sm:not(.fbtn):not(.ghost)')
    chk([x['t'] for x in S['mg_tabs']] == ['전체', '원료육', '완제품', '부재료', '부자재'], '품목 분류 탭 5칸', [x['t'] for x in S['mg_tabs']])
    chk(over(page) == 0, '1440 품목 넘침 0', over(page))
    shot(page, 'pc_04_품목거래처')

    print('== F. 100% 통일 검증 ====================================================')
    # 1) 액션 버튼 — 세 화면 같은 높이·모서리·글자·패딩·테두리
    io = {k: key(S[k], *keys) for k in ('stock_io', 'hist_io', 'dash_io')}
    chk(len(set(map(tuple, io.values()))) == 1, '액션 버튼 규격이 재고·입출고·오늘 현황에서 완전히 같다', io)
    chk(io['hist_io'][1] == (32, '6px', '12px', '700', '0px 12px', '1px', 'rgb(214, 222, 233)')
        and io['hist_io'][0] == (32, '6px', '12px', '700', '0px 12px', '1px', 'rgb(29, 78, 216)'),
        '액션 버튼 = 32px · 6px · 12px/700 (입고=파랑 테두리, 나머지 #D6DEE9)', io['hist_io'][:2])
    prim = {k: [x['t'] for x in S[k] if x['img'] or (x['col'] == 'rgb(255, 255, 255)')] for k in io}
    chk(all(v == ['입고'] for v in prim.values()), '파란 버튼은 세 화면 모두 「입고」 하나', prim)

    # 2) 분류 탭 — 트랙·칸·활성
    trk = {k: key(S[k], 'h', 'r', 'pad', 'bw', 'bd', 'bg') for k in ('stock_track', 'hist_track', 'dash_track', 'mg_track')}
    chk(len(set(map(tuple, trk.values()))) == 1, '분류 탭 트랙(높이·모서리·패딩·테두리·배경)이 4화면 동일', trk)
    chk(trk['mg_track'][0] == (32, '6px', '2px', '1px', 'rgb(220, 228, 239)', 'rgb(232, 238, 246)'),
        '분류 탭 트랙 = 32px · 6px · #E8EEF6', trk['mg_track'][0])
    cats = {k: key(S[k], 'h', 'r', 'fs', 'fw', 'pad') for k in ('stock_tabs', 'hist_tabs', 'dash_tabs', 'mg_tabs')}
    flat = {k: set(v) for k, v in cats.items()}
    off = {k: {t for t in v if t[3] == '600'} for k, v in flat.items()}
    on = {k: {t for t in v if t[3] == '800'} for k, v in flat.items()}
    chk(len({frozenset(v) for v in off.values()}) == 1, '분류 탭 비활성 칸(높이·모서리·글자·패딩) 4화면 동일', off)
    chk(len({frozenset(v) for v in on.values()}) == 1, '분류 탭 활성 칸 4화면 동일', on)
    chk(list(off['mg_tabs'])[0] == (26, '4px', '11.5px', '600', '0px 12px'), '분류 탭 칸 = 26px · 4px · 11.5px/600', list(off['mg_tabs'])[0])
    onst = {k: [(x['bg'], x['col']) for x in S[k] if x['fw'] == '800'] for k in ('stock_tabs', 'hist_tabs', 'dash_tabs', 'mg_tabs')}
    chk(len({str(v) for v in onst.values()}) == 1 and list(onst.values())[0][0] == ('rgb(255, 255, 255)', 'rgb(12, 24, 41)'),
        '분류 탭 활성 = 흰 배경 · 먹색 글자 (4화면 동일)', onst)

    # 3) 보조 버튼 — [필터][엑셀][열 설정][+ 새 품목]
    sec = {'재고 필터': S['stock_fbtn'], '입출고 필터': S['hist_fbtn'], '엑셀': S['hist_xls'],
           '열 설정': S['hist_col'], '품목 필터': S['mg_fbtn'], '새 품목': S['mg_new']}
    sk = {k: key(v, 'h', 'r', 'fs', 'bw', 'bd') for k, v in sec.items()}
    chk(len({tuple(v[0]) for v in sk.values() if v}) == 1, '보조 버튼 [필터][엑셀][열 설정][+ 새 품목] 규격 동일', sk)
    chk(list(sk['엑셀'])[0] == (32, '6px', '12px', '1px', 'rgb(214, 222, 233)'), '보조 버튼 = 32px · 6px · 테두리 #D6DEE9', list(sk['엑셀'])[0])

    # 4) 유형 · 기간 칩
    ch = key(S['hist_kind'], 'h', 'r', 'fs', 'bw', 'bd')
    pe = key(S['hist_period'], 'h', 'r', 'fs', 'bw', 'bd')
    chk(set(ch) == set(pe) == {(32, '6px', '12px', '1px', 'rgb(187, 211, 247)'), (32, '6px', '12px', '1px', 'rgb(214, 222, 233)')},
        '유형 칩 · 기간 칩 = 같은 세그먼트 규격(활성·비활성 모두)', (ch, pe))
    chk((32, '6px', '12px', '1px', 'rgb(214, 222, 233)') in ch and (32, '6px', '12px', '1px', 'rgb(214, 222, 233)') in pe,
        '칩 = 32px · 6px · 테두리 #D6DEE9', (ch, pe))
    chon = [(x['bg'], x['col']) for x in S['hist_period'] if x['fw'] == '700']
    chk(chon and chon[0] == ('rgb(238, 244, 255)', 'rgb(29, 78, 216)'), '칩 활성 = 연한 파랑 · 파랑 글자', chon)
    dt = key(S['hist_date'], 'h', 'r')
    chk(set(dt) == {(32, '6px')}, '기간 날짜 입력 = 32px · 6px', dt)

    page.set_viewport_size({'width': 1280, 'height': 800})
    page.wait_for_timeout(500)
    page.click(".titem[data-top='stock']")
    page.wait_for_timeout(700)
    chk(over(page) == 0, '1280 재고 넘침 0', over(page))
    page.click(".titem[data-top='history']")
    page.wait_for_timeout(700)
    chk(over(page) == 0, '1280 입출고 넘침 0', over(page))
    body = page.evaluate("() => document.body.innerText")
    chk('줄돈' not in body and '받을돈' not in body, '금지어 줄돈·받을돈 0건')
    chk('부자재·기타' not in body, '분류명 「부자재·기타」 0건')
    page.close()


def mob(b):
    S = {}
    pg = new_page(b, 390, 844, mobile=True)
    print('== G. 폰 390 ===========================================================')
    hd = pg.evaluate("""() => {
        var br = document.querySelector('.ab-brand'), nm = document.querySelector('.ab-name');
        return { dir: getComputedStyle(br).flexDirection, nameDir: getComputedStyle(nm).flexDirection,
                 bottom: Math.round(br.getBoundingClientRect().bottom),
                 barBottom: Math.round(document.querySelector('.appbar').getBoundingClientRect().bottom) };
    }""")
    chk(hd['dir'] == 'row' and hd['nameDir'] == 'row', '폰 헤더 1줄', hd)
    chk(hd['bottom'] <= hd['barBottom'] - 1, '이름이 네이비 바에서 잘리지 않음', (hd['bottom'], hd['barBottom']))

    pg.click(".tabbar button[data-go='dash']")
    pg.wait_for_timeout(1000)
    S['m_dash'] = st(pg, '#page .dact .io-btn')
    S['m_tabs'] = st(pg, '#page .dcat .cattabs .cat')
    chk([x['t'] for x in S['m_dash']] == ['입고', '해동·이동', '출고'], '폰 오늘 현황 액션 3개', [x['t'] for x in S['m_dash']])
    chk(over(pg) == 0, '390 오늘 현황 넘침 0', over(pg))
    shot(pg, 'm_01_오늘현황')

    pg.click(".tabbar button[data-go='stock']")
    pg.wait_for_timeout(900)
    chk(over(pg) == 0, '390 재고목록 넘침 0', over(pg))
    S['m_stock_tabs'] = st(pg, '.ws .idx .cattabs .cat')
    chk([x['t'] for x in S['m_stock_tabs']] == ['전체', '원료육', '완제품', '부재료', '부자재'], '폰 재고 분류 탭 5칸', [x['t'] for x in S['m_stock_tabs']])
    shot(pg, 'm_02_재고목록')
    pg.click('.ws .ilist .it')
    pg.wait_for_timeout(800)
    chk(over(pg) == 0, '390 재고 상세 넘침 0', over(pg))
    shot(pg, 'm_03_재고상세')
    pg.click('.ws .doc .mback')
    pg.wait_for_timeout(500)

    pg.click(".tabbar button[data-go='history']")
    pg.wait_for_timeout(900)
    S['m_io'] = st(pg, '#page .toolbar.iohead .io-btn')
    chk([x['t'] for x in S['m_io']] == ['입고', '해동·이동', '출고'], '폰 입출고 액션 3개', [x['t'] for x in S['m_io']])
    chk(over(pg) == 0, '390 입출고 넘침 0', over(pg))
    shot(pg, 'm_04_입출고')

    pg.click('#page .iohead .fbtn')
    pg.wait_for_timeout(800)
    S['m_sheet'] = st(pg, '.sheet .cattabs .cat')
    chk([x['t'] for x in S['m_sheet']] == ['전체', '원료육', '완제품', '부재료', '부자재'], '폰 필터 시트 분류 탭 5칸', [x['t'] for x in S['m_sheet']])
    chk(over(pg) == 0, '390 필터 시트 넘침 0', over(pg))
    shot(pg, 'm_05_입출고필터시트')
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(400)

    # 폰 액션 버튼은 v3.4.1 손가락 크기(36px) 그대로 · 분류 탭 활성색은 PC와 같다
    chk({x['h'] for x in S['m_io']} == {36}, '폰 액션 버튼 36px 유지', {x['h'] for x in S['m_io']})
    chk({x['r'] for x in S['m_io']} == {'8px'}, '폰 액션 버튼 모서리 8px 유지', {x['r'] for x in S['m_io']})
    onm = [(x['bg'], x['col'], x['r']) for x in S['m_stock_tabs'] if x['fw'] == '800']
    chk(onm and onm[0][:2] == ('rgb(255, 255, 255)', 'rgb(12, 24, 41)'), '폰 분류 탭 활성 = PC와 같은 흰 배경 · 먹색', onm)

    pg.click(".tabbar button[data-go='more']")
    pg.wait_for_timeout(700)
    chk(over(pg) == 0, '390 더보기 넘침 0', over(pg))
    shot(pg, 'm_06_더보기')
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
