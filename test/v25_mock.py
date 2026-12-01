# -*- coding: utf-8 -*-
"""v2.5 가짜 백엔드 스모크 — 실제 Supabase·운영 데이터를 건드리지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v25_mock.py

검사:
  A. 생산완료 완전 제거 — 4묶음 14줄 · 재고관리 5줄 · 대시보드 [오늘 할 일] ·
     입력 카드/버튼 · 메뉴 편집 목록 · 시작 화면 · 옛 localStorage(prod) 청소 ·
     과거 생산완료 기록은 입출고내역·LOT 역추적에서 그대로 조회
  B. 완제품 입고 — 투입 원료육(선택 · 복수 · 기본 비움) · 원료육/부자재에서는 숨김
     브랜드·원산지 — 원료육에서만 표시(완제품·부자재 숨김) · 원료육 값·저장은 그대로
  C. 선택 저장 → fp_logs.note 계보([[PR]] src:'in') · LOT 역추적에 그대로 연결
  D. 빈칸 저장 → 「직접 연결된 원료육 없음 — 입고일 직전 3일 내 해동 내역(참고)」
  E. v2.1~v2.4 회귀 — 안전장치 2종(0원 판매 차단 · 정산/연결 전표 잠금) ·
     개인 설정 3종(메뉴·화면·열) · 폰 390 · 금지어 0 · JS 오류 0 · 넘침 0
"""
import datetime
import json
import os
import re
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8783
TODAY = datetime.date.today().isoformat()


def minus(n):
    return (datetime.date.today() - datetime.timedelta(days=n)).isoformat()


T2, T5, T20 = minus(2), minus(5), minus(20)
SHORT_TODAY = TODAY[5:7] + '/' + TODAY[8:10]
SHORT_T2 = T2[5:7] + '/' + T2[8:10]
BASE = 'http://127.0.0.1:%d/index.html' % PORT

OUT = '/workspace/downloads/erp-v2-5-점검'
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
         dest_detail='', note='[[VL:{"vid":110,"a":2400000}]]', unit_price=12000, total_amount=2400000,
         worker_name='테스터', is_manual=True, created_at='2026-10-02T01:00:00Z'),
    dict(id=19, tx_date='2026-11-27', tx_type='out', warehouse='C', lot_id=1, product_name='닭가리', major_category='원료육',
         meat_type='돈육', vendor='', in_date='2026-11-20', exp_date='2026-12-01', qty=20, dest_type='vendor',
         dest_detail='한마음식당', note='', unit_price=16000, total_amount=320000, worker_name='테스터', is_manual=True,
         created_at='2026-11-27T02:00:00Z'),
    # 최근 해동 — 완제품 입고의 투입 원료육 후보
    dict(id=40, tx_date=TODAY, tx_type='thaw', warehouse='F', lot_id=1, product_name='닭가리', major_category='원료육',
         meat_type='돈육', vendor='선우프레시', in_date='2026-11-20', exp_date='2026-12-01', qty=20, dest_type='',
         dest_detail='', note='양념 닭갈비용', unit_price=0, total_amount=0, worker_name='테스터', is_manual=True,
         created_at=TODAY + 'T01:00:00Z'),
    dict(id=41, tx_date=T2, tx_type='thaw', warehouse='F', lot_id=3, product_name='알전각', major_category='원료육',
         meat_type='돈육', vendor='선우프레시', in_date='2026-10-02', exp_date='2028-09-24', qty=50, dest_type='',
         dest_detail='', note='', unit_price=0, total_amount=0, worker_name='테스터', is_manual=True,
         created_at=T2 + 'T01:00:00Z'),
    dict(id=42, tx_date=T5, tx_type='thaw', warehouse='F', lot_id=3, product_name='알전각', major_category='원료육',
         meat_type='돈육', vendor='선우프레시', in_date='2026-10-02', exp_date='2028-09-24', qty=12, dest_type='',
         dest_detail='', note='', unit_price=0, total_amount=0, worker_name='테스터', is_manual=True,
         created_at=T5 + 'T01:00:00Z'),
    dict(id=43, tx_date=T20, tx_type='thaw', warehouse='F', lot_id=1, product_name='닭가리', major_category='원료육',
         meat_type='돈육', vendor='선우프레시', in_date='2026-11-20', exp_date='2026-12-01', qty=30, dest_type='',
         dest_detail='', note='', unit_price=0, total_amount=0, worker_name='테스터', is_manual=True,
         created_at=T20 + 'T01:00:00Z'),
]
FPS = [
    dict(code='W00000001', name='양념 닭갈비', category='완제품', spec='500g', unit='개', stock=160,
         in_price=2500, out_price=4000, expiry='2026-12-05', supplier='자체생산', active=True),
]
FPLOTS = [
    dict(id=1, code='W00000001', lot_no='P-1', category='완제품', name='양념 닭갈비', spec='500g', unit='개',
         qty=100, in_price=2500, out_price=4000, exp_date='2026-12-05', in_date='2026-11-29',
         supplier='자체생산', memo=''),
    dict(id=2, code='W00000001', lot_no='P-2', category='완제품', name='양념 닭갈비', spec='500g', unit='개',
         qty=50, in_price=2400, out_price=4000, exp_date='2026-12-05', in_date=TODAY,
         supplier='한마음식당', memo=''),
    dict(id=3, code='W00000001', lot_no='P-OLD', category='완제품', name='양념 닭갈비', spec='500g', unit='개',
         qty=10, in_price=2000, out_price=4000, exp_date='2026-12-05', in_date='2026-01-05',
         supplier='태경', memo=''),
]
# 과거 생산완료 기록 — v2.5에서도 계보가 그대로 읽혀야 한다(src 없음 = 생산)
PR_OLD = {'b': [{'t': 'm', 'l': 1, 'k': 20, 'p': 10500, 'n': '닭가리'},
                {'t': 'f', 'l': None, 'q': 0, 'p': 0, 'n': ''}], 'd': '2026-11-29', 'n': '양념 닭갈비'}
PR_OLD['b'] = [PR_OLD['b'][0]]
FPLOGS = [
    dict(id=51, tx_date='2026-11-28', tx_type='OUT', code='W00000001', name='양념 닭갈비', category='완제품', spec='500g',
         unit='개', qty=6, in_price=0, out_price=4000, amount=24000, expiry='2026-12-05', partner='한마음식당',
         note='', source='manual', worker_name='테스터', undone=False, lot_id=1, lot_no='P-1', in_date='2026-11-29',
         created_at='2026-11-28T03:00:00Z'),
    dict(id=52, tx_date='2026-11-29', tx_type='IN', code='W00000001', name='양념 닭갈비', category='완제품', spec='500g',
         unit='개', qty=100, in_price=2500, out_price=0, amount=250000, expiry='2026-12-05', partner='자체생산',
         note='[[PR:' + json.dumps(PR_OLD, ensure_ascii=False) + ']] 양념 닭갈비', source='prod', worker_name='테스터',
         undone=False, lot_id=1, lot_no='P-1', in_date='2026-11-29', created_at='2026-11-29T02:00:00Z'),
    dict(id=53, tx_date=TODAY, tx_type='IN', code='W00000001', name='양념 닭갈비', category='완제품', spec='500g',
         unit='개', qty=50, in_price=2400, out_price=0, amount=120000, expiry='2026-12-05', partner='한마음식당',
         note='', source='buy', worker_name='테스터', undone=False, lot_id=2, lot_no='P-2', in_date=TODAY,
         created_at=TODAY + 'T02:00:00Z'),
    dict(id=54, tx_date='2026-01-05', tx_type='IN', code='W00000001', name='양념 닭갈비', category='완제품', spec='500g',
         unit='개', qty=10, in_price=2000, out_price=0, amount=20000, expiry='2026-12-05', partner='태경',
         note='', source='buy', worker_name='테스터', undone=False, lot_id=3, lot_no='P-OLD', in_date='2026-01-05',
         created_at='2026-01-05T02:00:00Z'),
]
VOUCHERS = [
    dict(id=110, v_date='2026-10-02', v_type='purchase', partner='선우프레시', tax_type='free', supply_amount=2400000,
         vat_amount=0, total_amount=2400000, source='meat', source_kind='meat', source_id=15, note='입고',
         tax_status='none', worker_name='테스터'),
    dict(id=111, v_date='2026-11-20', v_type='purchase', partner='선우프레시', tax_type='free', supply_amount=1050000,
         vat_amount=0, total_amount=1050000, source='meat', source_kind='meat', source_id=11, note='입고',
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


NAV_EXPECT = ['대시보드', '입고', '해동 · 이동', '출고', '재고현황', '입출고내역',
              '품질관리', '매입 · 매출', '미수금', '미지급금', '마진 · 단가', '품목', '거래처', '설정 · 이력']
GROUPS_EXPECT = ['재고관리', '품질관리', '회계 · 경영', '기초자료']


# ------------------------------------------------------------------ A
def pc_a(b):
    print('== A. 생산완료 완전 제거 (PC 1440×900) ==================')
    page = new_page(b, 1440, 900)
    chk(page.is_visible('#appView'), '로그인 → 앱')
    items = nav_items(page)
    groups = page.eval_on_selector_all('.nav .nlabel', 'els => els.map(e => e.innerText.trim())')
    chk(len(items) == 14, '왼쪽 메뉴 14줄', items)
    chk(groups == GROUPS_EXPECT, '4묶음 이름', groups)
    chk(items == NAV_EXPECT, '14줄 이름·순서(생산완료 없음)', items)
    chk('생산완료' not in page.inner_text('.nav'), '사이드바 어디에도 「생산완료」 0')
    stock_rows = page.evaluate("""() => {
      const nav = document.querySelector('.nav'); const kids = [...nav.children];
      const i = kids.findIndex(e => e.classList.contains('nlabel') && e.innerText.trim() === '재고관리');
      let n = 0; for (let k = i + 1; k < kids.length && !kids[k].classList.contains('nlabel'); k++) n++;
      return n;
    }""")
    chk(stock_rows == 5, '재고관리 5줄(입고 · 해동·이동 · 출고 · 재고현황 · 입출고내역)', stock_rows)
    chk(page.evaluate("() => { const n = document.querySelector('.nav'); return n.scrollHeight - n.clientHeight; }") == 0,
        '1440×900 — 메뉴 스크롤 0')
    chk(page.evaluate("() => document.querySelector('.side').scrollHeight - window.innerHeight") <= 0,
        '사이드바가 900px 화면 안')
    page.screenshot(path=os.path.join(OUT, '1440_01_사이드바14줄.png'))

    # 대시보드 [오늘 할 일]
    page.evaluate("() => App.go('dash','')")
    page.wait_for_timeout(500)
    chk(page.query_selector('#page [data-act="newin"]') is not None, '대시보드 [오늘 할 일] — 입고 등록 있음')
    chk(page.query_selector('#page [data-act="newout"]') is not None, '대시보드 [오늘 할 일] — 출고 있음')
    chk(page.query_selector('#page [data-act="newprod"]') is None, '대시보드 [오늘 할 일] — 생산완료 버튼 없음')
    chk('생산완료' not in page.inner_text('#page'), '대시보드 화면에 「생산완료」 0')
    page.screenshot(path=os.path.join(OUT, '1440_02_대시보드.png'))

    # 입력 화면 카드
    page.evaluate("() => App.go('input','in')")
    page.wait_for_timeout(400)
    cards = page.eval_on_selector_all('#page .io-card', 'els => els.map(e => e.innerText.trim().split("\\n")[0])')
    chk(len(cards) == 3 and cards == ['입고', '해동 · 이동', '출고'], '입력 화면 카드 3개(생산완료 없음)', cards)
    chk(page.query_selector('#page [data-act="io"][data-v="prod"]') is None, '입력 화면에 prod 버튼 없음')
    chk(page.evaluate("() => App.ACTS['io:prod'] === undefined"), 'ACT io:prod 제거')
    chk(page.evaluate("() => App.NAVDEF.prod === undefined"), '메뉴 정의에서 prod 제거')
    chk(page.inner_text('#pageTitle') == '입고', '입력 화면 제목', page.inner_text('#pageTitle'))
    page.screenshot(path=os.path.join(OUT, '1440_03_입력카드3개.png'))

    # 옛 주소(#/input/prod)로 들어와도 입고로 떨어진다
    page.evaluate("() => App.go('input','prod')")
    page.wait_for_timeout(400)
    chk(page.evaluate("() => App.S.q.input") == 'in', '옛 prod 주소 → 입고로 대체', page.evaluate("() => App.S.q.input"))

    # 메뉴 편집 목록 · 시작 화면 선택지
    page.click('.side-menu-btn')
    page.wait_for_timeout(500)
    rows = page.eval_on_selector_all('.me-r input[data-me="name"]', 'els => els.map(e => e.getAttribute("data-id"))')
    chk(len(rows) == 14, '메뉴 편집 목록 14줄', rows)
    chk('prod' not in rows, '메뉴 편집에 prod 없음')
    opts = page.eval_on_selector_all('#meHome option', 'els => els.map(e => e.innerText.trim())')
    chk('생산완료' not in opts and len(opts) == 14, '시작 화면 선택지 14개(생산완료 없음)', opts)
    page.screenshot(path=os.path.join(OUT, '1440_04_메뉴편집14줄.png'))
    page.keyboard.press('Escape')
    page.wait_for_timeout(250)

    # 14줄 전부 눌러 렌더·넘침·활성
    for i in range(14):
        page.eval_on_selector_all('.nav .nitem', '(els, i) => els[i].click()', i)
        page.wait_for_timeout(330)
        chk(bool(page.inner_text('#page').strip()), '%d번째 줄 화면 렌더 — "%s"' % (i + 1, page.inner_text('#pageTitle')))
        chk(over(page) == 0, '%d번째 줄 넘침 0' % (i + 1), over(page))
        chk(page.eval_on_selector_all('.nav .nitem.on', 'els => els.length') == 1, '%d번째 줄 활성 표시 1개' % (i + 1))
    page.screenshot(path=os.path.join(OUT, '1440_05_입출고내역.png'))

    # 과거 생산완료 기록은 그대로 조회된다
    page.evaluate("() => App.go('history','')")
    page.wait_for_timeout(500)
    ht = page.inner_text('#page')
    chk('양념 닭갈비' in ht and '생산' in ht, '입출고내역 — 과거 생산완료 기록(생산) 그대로 보임')
    chk(page.eval_on_selector_all('#page .chip', 'els => els.map(e => e.innerText.trim())').count('생산') == 1,
        '구분 칩 [생산] 유지(과거 기록 조회용)')
    page.evaluate("() => App.ACTS.traceOpen('fp:1')")
    page.wait_for_timeout(700)
    tx = last_text(page)
    chk('생산완료' in tx and '닭가리' in tx, 'LOT 역추적 — 과거 생산완료 계보 그대로', tx[:50].replace('\n', '|'))
    close_sheets(page)

    # 옛 localStorage 에 prod 가 남아 있어도 오류 없이 정리된다
    page.evaluate("""() => {
      const key = 'mirs.v24.tester@mir.co.kr.pc.menu';
      localStorage.setItem(key, JSON.stringify({ v:1,
        layout:[{g:'', items:['dash']},{g:'재고관리', items:['in','thaw','prod','out','stock','history']}],
        hidden:['prod'], labels:{prod:'생산완료'}, home:'prod' }));
    }""")
    before_err = len(errors)
    reopen(page)
    page.wait_for_timeout(600)
    after = nav_items(page)
    chk(len(after) == 14 and '생산완료' not in after, '옛 prod 설정 — 14줄로 정리되어 그려짐', after)
    chk(page.evaluate("() => App.S.view") == 'dash', '옛 시작 화면(prod) → 대시보드로', page.evaluate("() => App.S.view"))
    st = page.evaluate("() => JSON.parse(localStorage.getItem('mirs.v24.tester@mir.co.kr.pc.menu') || '{}')")
    ids = [i for g in st.get('layout', []) for i in g.get('items', [])]
    chk('prod' not in ids, '저장본에서 prod 를 조용히 청소', ids)
    chk('prod' not in st.get('hidden', []) and 'prod' not in st.get('labels', {}), '숨김·이름 설정에서도 prod 청소')
    chk(st.get('home') == 'dash', '시작 화면도 dash 로 정리', st.get('home'))
    chk(len(errors) == before_err, 'prod 청소 중 JS 오류 0', errors[before_err:])
    page.screenshot(path=os.path.join(OUT, '1440_06_옛설정청소.png'))
    return page


# ------------------------------------------------------------------ B
def pick_product(page, row, name):
    page.fill('.in-row[data-i="%d"] [data-f="pname"]' % row, name)
    page.wait_for_timeout(400)
    page.click('.in-row[data-i="%d"] .combo-pop .combo-row' % row)
    page.wait_for_timeout(450)


def pc_b(b):
    print('== B. 완제품 입고 — 투입 원료육(선택·복수·기본 비움) ==========')
    page = new_page(b, 1440, 900)
    page.evaluate("() => App.go('input','in')")
    page.wait_for_timeout(300)
    page.evaluate("() => App.ACTS.io('in')")
    page.wait_for_timeout(600)
    chk(page.query_selector('.sheet .in-row[data-i="0"]') is not None, '입고 시트 열림')
    chk(page.eval_on_selector_all('.in-row[data-i="0"] [data-f="brand"]', 'e => e.length') == 1,
        '기본(원료육) — 브랜드 칸 표시')
    chk(page.eval_on_selector_all('.in-row[data-i="0"] [data-f="origin"]', 'e => e.length') == 1,
        '기본(원료육) — 원산지 칸 표시')
    chk(page.eval_on_selector_all('.sheet .thaw-pick', 'e => e.length') == 0, '기본(원료육) — 투입 원료육 영역 숨김')

    page.click('.in-row[data-i="0"] [data-k="kind"][data-v="fg"]')
    page.wait_for_timeout(450)
    chk(page.eval_on_selector_all('.sheet .thaw-pick', 'e => e.length') == 1, '완제품 — 투입 원료육 영역 표시')
    chk(page.eval_on_selector_all('.in-row[data-i="0"] [data-f="brand"]', 'e => e.length') == 0,
        '완제품 — 브랜드 칸 숨김')
    chk(page.eval_on_selector_all('.in-row[data-i="0"] [data-f="origin"]', 'e => e.length') == 0,
        '완제품 — 원산지 칸 숨김')
    chk(page.eval_on_selector_all('.in-row[data-i="0"] [data-mo="brandorigin"]', 'e => e.length') == 0,
        '완제품 — 브랜드·원산지 묶음 자체가 없음')
    chk('브랜드' not in last_text(page) and '원산지' not in last_text(page), '완제품 — 화면 글자에도 브랜드·원산지 0',
        last_text(page)[:70].replace('\n', '|'))
    stxt = last_text(page)
    chk('투입 원료육' in stxt and '선택' in stxt and '비워두세요' in stxt, '투입 원료육 — 선택·모르면 비움 안내', stxt[:80].replace('\n', '|'))
    labels = page.eval_on_selector_all('.sheet .thaw-pick .tp-row', 'els => els.map(e => e.innerText.replace(/\\s+/g, " ").trim())')
    chk(len(labels) == 3, '최근 2주 해동 3건만 후보(20일 전 제외)', labels)
    chk(any(SHORT_TODAY in x and '해동' in x and '닭가리' in x for x in labels),
        '표시 형식 — %s 해동 · 닭가리 20kg' % SHORT_TODAY, labels)
    chk(any('선우프레시' in x and '11/20 입고' in x for x in labels), '거래처 · 입고일까지 한 줄에', labels)
    chk(any(SHORT_T2 in x and '알전각' in x for x in labels), '2일 전 해동(알전각)도 후보', labels)
    chk(page.eval_on_selector_all('.sheet input[data-th]:checked', 'e => e.length') == 0, '기본값 비움 — 체크 0개')
    page.screenshot(path=os.path.join(OUT, '1440_07_완제품입고_투입원료육.png'))
    chk(page.input_value('.in-row[data-i="0"] [data-f="unit"]') == '개', '완제품으로 바꾸면 단위가 개로',
        page.input_value('.in-row[data-i="0"] [data-f="unit"]'))

    page.click('.in-row[data-i="0"] [data-k="kind"][data-v="mat"]')
    page.wait_for_timeout(400)
    chk(page.eval_on_selector_all('.sheet .thaw-pick', 'e => e.length') == 0, '부자재 — 투입 원료육 숨김')
    chk(page.eval_on_selector_all('.in-row[data-i="0"] [data-f="brand"], .in-row[data-i="0"] [data-f="origin"]', 'e => e.length') == 0,
        '부자재 — 브랜드·원산지 숨김')
    page.click('.in-row[data-i="0"] [data-k="kind"][data-v="raw"]')
    page.wait_for_timeout(400)
    chk(page.eval_on_selector_all('.sheet .thaw-pick', 'e => e.length') == 0, '원료육 — 투입 원료육 숨김')
    chk(page.eval_on_selector_all('.in-row[data-i="0"] [data-f="brand"], .in-row[data-i="0"] [data-f="origin"]', 'e => e.length') == 2,
        '원료육으로 돌아오면 브랜드·원산지 다시 표시')

    page.click('.in-row[data-i="0"] [data-k="kind"][data-v="fg"]')
    page.wait_for_timeout(450)
    cbs = page.query_selector_all('.in-row[data-i="0"] input[data-th]')
    cbs[0].check()
    cbs[1].check()
    page.wait_for_timeout(250)
    page.click('.sheet [data-x="add"]')
    page.wait_for_timeout(450)
    chk(page.eval_on_selector_all('.in-row[data-i="0"] input[data-th]:checked', 'e => e.length') == 2,
        '복수 선택(2건) — 줄을 다시 그려도 유지')
    chk(page.eval_on_selector_all('.in-row[data-i="1"] .thaw-pick', 'e => e.length') == 0,
        '추가한 둘째 줄(원료육)에는 투입 원료육 없음')

    # 원료육 값은 구분을 오가도 남아 있고, 저장은 예전처럼 원료육만 브랜드·원산지를 보낸다
    page.click('.in-row[data-i="0"] [data-k="kind"][data-v="raw"]')
    page.wait_for_timeout(400)
    page.fill('.in-row[data-i="0"] [data-f="brand"]', '에이엠에이치')
    page.fill('.in-row[data-i="0"] [data-f="origin"]', '호주')
    page.wait_for_timeout(250)
    page.click('.in-row[data-i="0"] [data-k="kind"][data-v="fg"]')
    page.wait_for_timeout(400)
    page.click('.in-row[data-i="0"] [data-k="kind"][data-v="raw"]')
    page.wait_for_timeout(400)
    chk(page.input_value('.in-row[data-i="0"] [data-f="brand"]') == '에이엠에이치', '숨겼다 다시 보여도 브랜드 값 유지',
        page.input_value('.in-row[data-i="0"] [data-f="brand"]'))
    chk(page.input_value('.in-row[data-i="0"] [data-f="origin"]') == '호주', '원산지 값 유지',
        page.input_value('.in-row[data-i="0"] [data-f="origin"]'))
    page.screenshot(path=os.path.join(OUT, '1440_12_원료육입고_브랜드표시.png'))

    page.fill('.in-row[data-i="0"] [data-f="name"]', '알전각')
    page.fill('.in-row[data-i="0"] [data-f="kg"]', '10')
    page.fill('.in-row[data-i="0"] [data-f="exp"]', '280924')
    page.fill('.in-row[data-i="0"] [data-f="vendor"]', '선우프레시')
    page.wait_for_timeout(250)
    STATE['posts'].clear()
    page.click('.sheet [data-x="save"]')
    page.wait_for_timeout(1200)
    aps = posts('tx_apply')
    body = json.loads(aps[-1][2]) if aps else {}
    chk(bool(aps) and body.get('p_major') == '원료육', '원료육 입고 저장 호출', body.get('p_major'))
    chk(body.get('p_brand') == '에이엠에이치' and body.get('p_origin') == '호주',
        '원료육 저장 — 브랜드·원산지 그대로 전송(저장 로직 유지)', (body.get('p_brand'), body.get('p_origin')))
    page.evaluate("() => App.ACTS.io('in')")
    page.wait_for_timeout(500)
    chk(page.eval_on_selector_all('.in-row[data-i="0"] [data-f="brand"]', 'e => e.length') == 1,
        '다시 열어도 기본 원료육 — 브랜드 칸 표시')
    page.keyboard.press('Escape')
    page.wait_for_timeout(300)
    return page


# ------------------------------------------------------------------ C / D
def pc_cd(page):
    print('== C/D. 저장 → 계보 연결 · 빈칸 → 직전 3일 해동 후보 ==========')
    # --- D 먼저: 계보가 빈 로트(P-2)는 참고 후보가 자동으로 보인다
    page.evaluate("() => App.ACTS.traceOpen('fp:2')")
    page.wait_for_timeout(700)
    txt = last_text(page)
    chk('직접 연결된 원료육 없음' in txt, '빈 로트 — 「직접 연결된 원료육 없음」 안내')
    chk('입고일 직전 3일 내 해동 내역(참고)' in txt, '섹션 제목 그대로', txt[:120].replace('\n', '|'))
    near = page.evaluate("""() => { const a=[...document.querySelectorAll('.sheet')]; const s=a[a.length-1];
      return [...s.querySelectorAll('.tp-row')].map(e => e.innerText.replace(/\\s+/g,' ').trim()); }""")
    chk(len(near) == 2, '입고일(오늘) 직전 3일 내 해동 2건 자동 표시', near)
    chk(all((SHORT_TODAY in x or SHORT_T2 in x) for x in near), '3일 창 안의 해동만', near)
    chk(any('닭가리' in x for x in near) and any('알전각' in x for x in near), '후보에 원료육 이름·중량', near)
    page.screenshot(path=os.path.join(OUT, '1440_08_역추적_해동후보.png'))
    close_sheets(page)

    # 오래된 로트는 후보 없음 — 화면이 깨지지 않는다
    page.evaluate("() => App.ACTS.traceOpen('fp:3')")
    page.wait_for_timeout(600)
    t3 = last_text(page)
    chk('입고일 직전 3일 내 해동 내역이 없습니다' in t3, '3일 내 해동이 없으면 없다고 표시', t3[-90:].replace('\n', '|'))
    close_sheets(page)

    # 역추적 목록 — 재고가 있는 완제품 로트는 계보가 없어도 목록에 서고, 눌러서 후보를 본다
    page.evaluate("() => App.go('track','')")
    page.wait_for_timeout(700)
    tl = page.inner_text('#page')
    chk('완제품 로트' in tl, '역추적 목록 — 완제품 로트 제목', tl[:60].replace('\n', '|'))
    chk('연결 없음' in tl, '계보 없는 로트도 목록에(연결 없음)')
    n_rows = page.eval_on_selector_all('#page table.tbl tbody tr.data', 'e => e.length')
    chk(n_rows >= 3, '목록에 재고·계보 로트가 함께', n_rows)
    page.screenshot(path=os.path.join(OUT, '1440_11_역추적_목록.png'))
    page.eval_on_selector_all('#page table.tbl tbody tr.data', '(els) => { const r = els.find(e => e.innerText.indexOf("연결 없음") >= 0); if (r) r.click(); }')
    page.wait_for_timeout(700)
    chk('입고일 직전 3일 내 해동 내역' in last_text(page), '목록에서 누르면 3일 해동 후보', last_text(page)[:60].replace('\n', '|'))
    close_sheets(page)

    # --- C: 투입 원료육을 고른 채 저장 → note 계보
    page.evaluate("() => App.go('input','in')")
    page.wait_for_timeout(300)
    page.evaluate("() => App.ACTS.io('in')")
    page.wait_for_timeout(600)
    page.click('.in-row[data-i="0"] [data-k="kind"][data-v="fg"]')
    page.wait_for_timeout(400)
    pick_product(page, 0, '양념 닭갈비')
    cbs = page.query_selector_all('.in-row[data-i="0"] input[data-th]')
    cbs[0].check()
    cbs[1].check()
    page.fill('.in-row[data-i="0"] [data-f="kg"]', '50')
    page.fill('.in-row[data-i="0"] [data-f="exp"]', '261231')
    page.fill('.in-row[data-i="0"] [data-f="price"]', '4000')
    page.fill('.in-row[data-i="0"] [data-f="vendor"]', '한마음식당')
    page.wait_for_timeout(300)
    STATE['posts'].clear()
    page.click('.sheet [data-x="save"]')
    page.wait_for_timeout(1400)
    aps = posts('fp_tx_apply')
    body = json.loads(aps[-1][2]) if aps else {}
    note = body.get('p_note') or ''
    m = re.search(r'\[\[PR:([\s\S]*?)\]\]', note)
    block = json.loads(m.group(1)) if m else {}
    chk(bool(aps), '완제품 입고 저장 호출', body.get('p_code'))
    chk(body.get('p_type') == 'IN' and body.get('p_source') == 'buy', '완제품 입고(IN · source buy)', (body.get('p_type'), body.get('p_source')))
    chk(bool(m), 'fp_logs.note 에 계보 블록([[PR]])', note[:40])
    chk(block.get('src') == 'in', '계보 블록 src:in — 입고 계보로 표시', block.get('src'))
    bs = block.get('b') or []
    chk(len(bs) == 2 and all(x.get('t') == 'm' for x in bs), '고른 해동 로트 2건이 계보에', bs)
    chk(sorted(int(x.get('th')) for x in bs) == [40, 41], '해동 로트(TH) 그대로 연결', [x.get('th') for x in bs])
    chk(sorted(str(x.get('l')) for x in bs) == ['1', '3'], '원료육 로트 id 연결', [x.get('l') for x in bs])
    chk(all(int(x.get('k')) == 0 for x in bs), '투입량은 미기록(0) — 모르면 비워 둔다는 규칙', [x.get('k') for x in bs])
    chk('투입 원료육 1건 계보 연결' in toast(page), '저장 알림에 계보 연결 안내', toast(page)[:70])

    # 그 note 로 역추적을 그려 보면 TH→IN 계보가 이어진다
    page.evaluate("""(note) => {
      const g = App.S.FP.fpLogs.find(x => x.lotId === 2 && x.t === 'IN');
      g.note = note;
      App.ACTS.traceOpen('fp:2');
    }""", note)
    page.wait_for_timeout(800)
    ct = last_text(page)
    chk('완제품 입고' in ct, '역추적 — 완제품 입고 단계', ct[:90].replace('\n', '|'))
    chk('닭가리' in ct and '알전각' in ct, '역추적 — 고른 원료육 2건이 계보에')
    chk(ct.count('해동') >= 2, '역추적 — 해동 단계(TH) 표시', ct.count('해동'))
    chk('투입량 미기록' in ct, '역추적 — 투입량 미기록 표시')
    chk('직접 연결된 원료육 없음' not in ct, '연결된 로트에는 후보 섹션이 뜨지 않는다')
    chk('생산완료' not in ct, '입고 계보에는 「생산완료」 라벨 0')
    page.screenshot(path=os.path.join(OUT, '1440_09_역추적_연결.png'))
    close_sheets(page)

    # 입출고내역에서도 이 줄은 「입고」로 보인다(생산 아님)
    page.evaluate("() => App.go('history','')")
    page.wait_for_timeout(600)
    row = page.evaluate("""() => {
      const rows = [...document.querySelectorAll('#page table.tbl tbody tr.data')];
      const r = rows.find(x => x.innerText.indexOf('양념 닭갈비') >= 0 && x.innerText.indexOf('한마음식당') >= 0);
      return r ? r.innerText.replace(/\\s+/g, ' ').trim() : '';
    }""")
    chk(row != '' and '입고' in row and '생산' not in row.replace('생산투입', ''), '입출고내역 — 계보 붙은 입고는 「입고」', row[:90])
    page.screenshot(path=os.path.join(OUT, '1440_10_입출고내역_입고.png'))


# ------------------------------------------------------------------ E
def pc_e(b):
    print('== E. v2.1~v2.4 회귀 (안전장치 · 개인 설정 · 금지어) ==========')
    page = new_page(b, 1440, 900)

    # 안전장치 1 — 판매단가 0원 차단 + 무상/샘플
    page.evaluate("() => App.go('input','out')")
    page.wait_for_timeout(300)
    page.evaluate("() => App.ACTS.outSheet(1)")
    page.wait_for_timeout(600)
    chk(page.query_selector('#outFree') is not None, '출고 시트에 [무상 / 샘플 출고]')
    page.fill('#outQty', '5')
    page.fill('#outPrice', '0')
    page.fill('#outPartner', '한마음식당')
    page.wait_for_timeout(250)
    chk('저장이 막힙니다' in page.inner_text('#outInfo'), '0원 판매 — 저장 전 안내')
    STATE['posts'].clear()
    page.click('.sheet [data-x="save"]')
    page.wait_for_timeout(700)
    chk(not posts('tx_apply'), '0원 판매 — 실제로 막힘(전송 0)', [p[1] for p in STATE['posts']])
    chk('판매단가가 0원' in toast(page), '0원 판매 — 이유를 알려 줌', toast(page)[:60])
    page.check('#outFree')
    page.wait_for_timeout(300)
    page.fill('#outFreeWhy', '거래처 샘플')
    page.wait_for_timeout(200)
    STATE['posts'].clear()
    page.click('.sheet [data-x="save"]')
    page.wait_for_timeout(1000)
    ap = posts('tx_apply')
    body = json.loads(ap[-1][2]) if ap else {}
    chk(bool(ap) and body.get('p_unit_price') == 0, '무상/샘플 — 0원으로 저장', body.get('p_unit_price'))
    chk('[무상/샘플: 거래처 샘플]' in (body.get('p_note') or ''), '무상/샘플 — 비고에 사유')
    chk(not posts('acc_reflect'), '무상/샘플 — 매출 전표 안 만듦')
    close_sheets(page)

    # 안전장치 2 — 정산·연결 전표 잠금
    locks = page.evaluate("""() => {
      const out = {};
      (App.S.ACC.vouchers || []).forEach(v => { out[v.id] = App.guard.voucherLock(v).code || ''; });
      return out;
    }""")
    chk(locks.get('120') == 'paid', '정산된 매출 전표 → 잠금(paid)', locks)
    chk(locks.get('110') == 'linked', '입고가 연결된 전표 → 잠금(linked)', locks)
    page.evaluate("() => App.go('settle','voucher')")
    page.wait_for_timeout(600)
    vt = page.inner_text('#page')
    chk('정산됨' in vt, '전표 목록에 [정산됨] 배지')
    page.eval_on_selector_all('#page table.tbl tbody tr.data', '(els) => { const r = els.find(e => e.innerText.indexOf("연결됨") >= 0); if (r) r.click(); }')
    page.wait_for_timeout(700)
    st = last_text(page)
    chk('입고가 연결된 전표입니다' in st and '잠겨' in st, '연결 전표 상세 — 잠금 안내', st[:90].replace('\n', '|'))
    chk(page.query_selector('.sheet [data-x="del"]') is None, '연결 전표 — 삭제 버튼 잠김(없음)')
    close_sheets(page)

    # 개인 설정 1 — 메뉴 편집(이름 · 숨김 · 시작 화면)
    page.click('.side-menu-btn')
    page.wait_for_timeout(500)
    page.fill('.me-r input[data-me="name"][data-id="history"]', '입출고 장부')
    page.wait_for_timeout(300)
    chk('입출고 장부' in nav_items(page), '메뉴 이름 바꾸기 바로 반영')
    page.uncheck('.me-r input[data-me="show"][data-id="margin"]')
    page.wait_for_timeout(300)
    chk('마진 · 단가' not in nav_items(page), '메뉴 숨기기')
    page.select_option('#meHome', 'history')
    page.wait_for_timeout(200)
    page.click('.sheet [data-x="ok"]')
    page.wait_for_timeout(300)
    reopen(page)
    page.wait_for_timeout(700)
    chk(page.evaluate("() => App.S.view") == 'history', '새로고침 후 시작 화면 = 입출고내역', page.evaluate("() => App.S.view"))
    chk('입출고 장부' in nav_items(page), '새로고침 후 이름 유지')
    chk('마진 · 단가' not in nav_items(page), '새로고침 후 숨김 유지')

    # 개인 설정 2 — 화면 편집(블록 숨김)
    page.evaluate("() => App.go('dash','')")
    page.wait_for_timeout(400)
    page.click('#page [data-act="dashEdit"]')
    page.wait_for_timeout(500)
    page.uncheck('.sheet input[data-de="show"][data-id="feed"]')
    page.wait_for_timeout(300)
    page.click('.sheet [data-x="ok"]')
    page.wait_for_timeout(300)
    chk('최근 입력' not in page.inner_text('#page'), '화면 편집 — 블록 숨김')
    page.click('#page [data-act="dashEdit"]')
    page.wait_for_timeout(400)
    page.click('.sheet [data-x="reset"]')
    page.wait_for_timeout(400)
    page.keyboard.press('Escape')
    page.wait_for_timeout(200)
    chk('최근 입력' in page.inner_text('#page'), '화면 편집 — 기본값 복원')

    # 개인 설정 3 — 열 설정
    page.evaluate("() => App.go('stock','raw')")
    page.wait_for_timeout(500)
    before_cols = page.eval_on_selector_all('#page table.tbl thead th', 'els => els.length')
    page.click('#page [data-act="colSet"]')
    page.wait_for_timeout(600)
    chk(page.query_selector('#colList') is not None, '열 설정 창')
    page.click('#colList input[data-cx]')
    page.wait_for_timeout(300)
    page.click('.sheet [data-x="ok"]')
    page.wait_for_timeout(500)
    after_cols = page.eval_on_selector_all('#page table.tbl thead th', 'els => els.length')
    chk(after_cols == before_cols - 1, '열 숨김 — 머리글 하나 줄어듦', (before_cols, after_cols))
    page.click('#page [data-act="colSet"]')
    page.wait_for_timeout(500)
    page.click('.sheet [data-x="reset"]')
    page.wait_for_timeout(400)
    page.keyboard.press('Escape')
    page.wait_for_timeout(300)
    chk(page.eval_on_selector_all('#page table.tbl thead th', 'els => els.length') == before_cols, '열 설정 — 기본값 복원')

    # 금지어 0 — 화면 + 원본
    banned = ['받을 돈', '줄 돈', '받을돈', '줄돈']
    texts = []
    for view, arg in (('dash', ''), ('input', 'in'), ('stock', 'raw'), ('history', ''), ('settle', 'voucher'),
                      ('settle', 'recv'), ('settle', 'pay'), ('qc', 'status'), ('track', ''),
                      ('manage', 'items'), ('excel', 'import'), ('settings', '')):
        page.evaluate("(a) => App.go(a[0], a[1])", [view, arg])
        page.wait_for_timeout(360)
        texts.append(page.inner_text('#page'))
    bad = [w for w in banned for t in texts if w in t]
    chk(not bad, '화면 12곳 금지어 0', bad)
    src_bad = []
    for f in ('index.html', 'ui.js', 'ui-io.js', 'ui-more.js', 'ui-v21.js', 'ui-v22.js', 'ui-v23.js',
              'ui-v24.js', 'ui-qc.js', 'core.js', 'style.css', 'mobile.css'):
        s = open(os.path.join(ROOT, f), encoding='utf-8').read()
        for w in banned:
            if w in s:
                src_bad.append((f, w))
    chk(not src_bad, '원본 파일 금지어 0', src_bad)
    return page


# ------------------------------------------------------------------ F
def pc_f(b):
    print('== F. 폰 390 =============================================')
    page = new_page(b, 390, 844, mobile=True)
    labels = page.eval_on_selector_all('#tabbar button span', 'els => els.map(e => e.innerText.trim())')
    chk(labels == ['대시보드', '재고', '입출고', '회계', '더보기'], '폰 하단 탭 5개', labels)
    page.evaluate("() => App.go('dash','')")
    page.wait_for_timeout(600)
    chk(over(page) == 0, '폰 대시보드 넘침 0', over(page))
    chk(page.query_selector('#page [data-act="newprod"]') is None, '폰 대시보드 — 생산완료 버튼 없음')
    page.screenshot(path=os.path.join(OUT, '390_01_대시보드.png'))

    # 폰에서 [더보기] 메뉴 편집에 생산완료 없음
    page.evaluate("() => App.go('more','')")
    page.wait_for_timeout(500)
    mt = page.inner_text('#page')
    chk(all(x in mt for x in ('메뉴 편집', '화면 편집', '열 설정')), '폰 더보기 — 개인 설정 3버튼')
    page.click('#page [data-act="menuEdit"]')
    page.wait_for_timeout(600)
    rows = page.eval_on_selector_all('.me-r input[data-me="name"]', 'els => els.map(e => e.getAttribute("data-id"))')
    chk(len(rows) == 14 and 'prod' not in rows, '폰 메뉴 편집 14줄(prod 없음)', len(rows))
    chk('생산완료' not in last_text(page), '폰 메뉴 편집에 「생산완료」 0')
    page.screenshot(path=os.path.join(OUT, '390_02_메뉴편집.png'))
    page.keyboard.press('Escape')
    page.wait_for_timeout(300)

    # 폰 완제품 입고 — 투입 원료육 · 브랜드·원산지는 원료육 전용
    page.evaluate("() => App.ACTS.io('in')")
    page.wait_for_timeout(700)
    chk(page.eval_on_selector_all('.in-row[data-i="0"] [data-f="brand"], .in-row[data-i="0"] [data-f="origin"]', 'e => e.length') == 2,
        '폰 기본(원료육) — 브랜드·원산지 표시')
    chk(over(page) == 0, '폰 원료육 입고 시트 넘침 0', over(page))
    page.evaluate("""() => { const b=document.querySelector('.in-row[data-i=\"0\"] [data-f=\"brand\"]'); if (b) b.scrollIntoView({block:'center'}); }""")
    page.wait_for_timeout(400)
    page.screenshot(path=os.path.join(OUT, '390_06_원료육입고_브랜드표시.png'))
    page.click('.in-row[data-i="0"] [data-k="kind"][data-v="fg"]')
    page.wait_for_timeout(500)
    chk(page.eval_on_selector_all('.sheet .thaw-pick', 'e => e.length') == 1, '폰 완제품 입고 — 투입 원료육 표시')
    chk(page.eval_on_selector_all('.in-row[data-i="0"] [data-f="brand"], .in-row[data-i="0"] [data-f="origin"]', 'e => e.length') == 0,
        '폰 완제품 입고 — 브랜드·원산지 숨김')
    n = page.eval_on_selector_all('.sheet .thaw-pick .tp-row', 'e => e.length')
    chk(n == 3, '폰 후보 3건(최근 2주)', n)
    chk(page.eval_on_selector_all('.sheet input[data-th]:checked', 'e => e.length') == 0, '폰 기본값 비움')
    chk(over(page) == 0, '폰 입고 시트 넘침 0', over(page))
    page.evaluate("() => { const s=[...document.querySelectorAll('.sheet')]; if (s.length) s[s.length-1].scrollTop = 0; }")
    page.screenshot(path=os.path.join(OUT, '390_07_완제품입고_브랜드숨김.png'))
    page.screenshot(path=os.path.join(OUT, '390_03_완제품입고_투입원료육.png'))
    page.evaluate("""() => {
      const rows = [...document.querySelectorAll('.sheet .thaw-pick')];
      if (rows.length) rows[0].scrollIntoView({block:'center'});
    }""")
    page.wait_for_timeout(300)
    page.screenshot(path=os.path.join(OUT, '390_04_투입원료육_확대.png'))
    page.keyboard.press('Escape')
    page.wait_for_timeout(300)

    # 폰 역추적 — 해동 후보
    page.evaluate("() => App.ACTS.traceOpen('fp:2')")
    page.wait_for_timeout(600)
    chk('입고일 직전 3일 내 해동 내역(참고)' in last_text(page), '폰 역추적 — 해동 후보 섹션')
    chk(over(page) == 0, '폰 역추적 넘침 0', over(page))
    page.screenshot(path=os.path.join(OUT, '390_05_역추적_해동후보.png'))
    page.keyboard.press('Escape')
    page.wait_for_timeout(200)
    return page


def main():
    srv = serve()
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(args=['--no-sandbox'])
            p = pc_a(b)
            p.close()
            p = pc_b(b)
            pc_cd(p)
            p.close()
            p = pc_e(b)
            p.close()
            p = pc_f(b)
            p.close()
            b.close()
    finally:
        srv.shutdown()

    print('\n실패 %d · JS 오류 %d' % (len(fails), len(errors)))
    for f in fails:
        print('   FAIL', f)
    for e in errors[:15]:
        print('   ERR ', e)
    return 1 if (fails or errors) else 0


if __name__ == '__main__':
    sys.exit(main())
