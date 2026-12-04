# -*- coding: utf-8 -*-
"""ERP v3.5.6 재고 정렬 선택 시트 · 오름/내림 반전 — 로컬 모의 테스트 (가짜 Supabase · 운영 데이터 0건).

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v356_mock.py

검사:
  A. PC 1440 재고 — `중량순 ↓` 버튼 · 시트 4가지 · 지금 기준 체크 · 나머지는 기본 방향
  B. 폰 390 — 정렬 버튼 탭 → 바텀시트 열림 (손잡이 끌어 닫기 · × · 바깥 탭)
  C. 중량순 다시 탭 → 내림 ↔ 오름 반전 (첫 줄 목전지 → 돈삼겹) · 라벨 `중량순 ↑`
  D. 이름순 · 소비기한순 · 최근입고순 — 각 항목 기본 방향 정확 · 다시 누르면 역순
  E. 폰 390 · 360 · 1280 — 가로 넘침 0, 라벨 잘림 0
  F. index.html css·js 전부 ?v=20261205_4 · 메뉴 시트 sub v3.5.6
  G. JS 오류 0 · Supabase 쓰기 0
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
PORT = 8806
minus = lambda n: (datetime.date.today() - datetime.timedelta(days=n)).isoformat()
plus = lambda n: (datetime.date.today() + datetime.timedelta(days=n)).isoformat()
BASE = 'http://127.0.0.1:%d/index.html' % PORT
TOKEN = '20261205_4'
OUT = '/workspace/downloads/erp-v3-5-6-모의'
os.makedirs(OUT, exist_ok=True)
fails, errors, writes = [], [], []
EMAIL = 'tester@mir.co.kr'

V = '주식회사 참우돈가'
OTHER = '주식회사 미트충전소'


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


def raw(i, name, meat, origin, brand, vendor, fq, cq, ind, exp):
    return dict(id=i, product_name=name, vendor=vendor, brand=brand, origin=origin, meat_type=meat,
                frozen_qty=fq, chilled_qty=cq, in_date=ind, exp_date=exp, unit_price=10000,
                major_category='원료육')


# 중량 · 이름 · 소비기한 · 입고일이 서로 다른 5품목 — 어느 방향으로도 순서가 확실하다
LOTS = [
    raw(1, '한우정육', '우육', '국내', '한우', V, 90.70, 0, minus(2), plus(300)),
    raw(2, '알전각', '우육', '호주', 'AMH', OTHER, 438.70, 0, minus(7), plus(567)),
    raw(3, '목전지', '돈육', '미국', '엠에스', OTHER, 1538.19, 0, minus(30), plus(210)),
    raw(4, '돈삼겹', '돈육', '국내', '미트', V, 20.00, 0, minus(5), plus(400)),
    raw(5, '갈비살', '우육', '국내', '한우', V, 500.00, 0, minus(1), plus(100)),
]
LOGS = [dict(id=100 + l['id'], tx_date=l['in_date'], tx_type='in', warehouse='F', lot_id=l['id'],
             product_name=l['product_name'], major_category='원료육', meat_type=l['meat_type'],
             vendor=l['vendor'], in_date=l['in_date'], exp_date=l['exp_date'],
             qty=l['frozen_qty'], dest_type='', dest_detail='', note='', unit_price=10000,
             total_amount=l['frozen_qty'] * 10000, worker_name='박한솔', is_manual=True,
             created_at=l['in_date'] + 'T01:00:00Z') for l in LOTS]
STATE = {'posts': []}

# 기대 순서
EXP = {
    ('q', -1): ['목전지', '갈비살', '알전각', '한우정육', '돈삼겹'],
    ('q', 1): ['돈삼겹', '한우정육', '알전각', '갈비살', '목전지'],
    ('n', 1): ['갈비살', '돈삼겹', '목전지', '알전각', '한우정육'],
    ('n', -1): ['한우정육', '알전각', '목전지', '돈삼겹', '갈비살'],
    ('e', 1): ['갈비살', '목전지', '한우정육', '돈삼겹', '알전각'],
    ('e', -1): ['알전각', '돈삼겹', '한우정육', '목전지', '갈비살'],
    ('i', -1): ['갈비살', '한우정육', '돈삼겹', '알전각', '목전지'],
    ('i', 1): ['목전지', '알전각', '돈삼겹', '한우정육', '갈비살'],
}


def handler(route, request):
    path = request.url
    if '/auth/v1/token' in path:
        return route.fulfill(json=dict(access_token='mock-access', refresh_token='mock-refresh', expires_in=3600,
                                       user=dict(id='u1', email=EMAIL)))
    if '/auth/v1/user' in path:
        return route.fulfill(json=dict(id='u1', email=EMAIL))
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
        data = {'lots': LOTS, 'tx_logs': LOGS, 'fp_products': [], 'fp_logs': [], 'fp_lots': [],
                'acc_vouchers': [], 'acc_payments': [], 'acc_expenses': [], 'audit_logs': []}
        return route.fulfill(json=data.get(table, []))
    return route.fulfill(status=404, json={})


def login(page):
    page.wait_for_timeout(400)
    page.fill('#liEmail', EMAIL)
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


def shot(page, name, **kw):
    path = os.path.join(OUT, name + '.png')
    page.screenshot(path=path, **kw)
    print('  캡처', path)


def go_stock(page, wait=900):
    page.evaluate("() => App.go('stock','raw')")
    page.wait_for_timeout(wait)


def btn(page):
    return page.evaluate("""() => { const b = document.querySelector('#page .sortbtn'); if (!b) return null;
        return { t: b.innerText.replace(/\\s+/g, ' ').trim(), aria: b.getAttribute('aria-label') || '' }; }""")


def order(page):
    return page.evaluate("() => [...document.querySelectorAll('#page .ilist .it .nm b')].map(b => b.innerText.trim())")


def sheet(page):
    return page.evaluate("""() => { const s = document.querySelector('.sheet'); if (!s) return null;
        return { title: (s.querySelector('h3') || {}).innerText || '',
                 sub: (s.querySelector('.s-sub') || {}).innerText || '',
                 hint: (s.querySelector('.msort-hint') || {}).innerText || '',
                 rows: [...s.querySelectorAll('.msort-row')].map(r => ({
                    k: r.getAttribute('data-ms'), nm: (r.querySelector('.msort-nm') || {}).innerText || '',
                    dir: (r.querySelector('.msort-dir') || {}).innerText.replace(/\\s+/g, ' ').trim(),
                    on: r.classList.contains('on'),
                    ck: !!r.querySelector('.msort-ck svg'),
                    pressed: r.getAttribute('aria-pressed') })) }; }""")


def sheet_w(page):
    return page.evaluate("""() => { const s = document.querySelector('.sheet'); if (!s) return null;
        const r = s.getBoundingClientRect(); return { w: Math.round(r.width), h: Math.round(r.height) }; }""")


def open_sort(page):
    page.click('#page .sortbtn')
    page.wait_for_timeout(700)


def pick(page, key):
    page.click('.sheet .msort-row[data-ms="%s"]' % key)
    page.wait_for_timeout(800)


# ------------------------------------------------------------------ A · PC
def pc_a(b):
    print('\nA. PC 1440 재고 — 정렬 버튼 · 시트')
    page = new_page(b, 1440, 900)
    links = page.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet]')].map(e => e.getAttribute('href'))")
    js = page.evaluate("() => [...document.querySelectorAll('script[src]')].map(e => e.getAttribute('src'))")
    bad = [u for u in links + js if 'fonts.googleapis.com' not in u and TOKEN not in u]
    chk(not bad, 'index.html css·js 전부 ?v=' + TOKEN, bad[:3])

    go_stock(page)
    bt = btn(page)
    chk(bt is not None, 'PC 정렬 버튼 있음', bt)
    chk(bt and bt['t'].startswith('중량순') and '↓' in bt['t'] and '⌄' not in bt['t'], 'PC 라벨 `중량순 ↓`', bt['t'] if bt else '')
    chk(bt and '내림차순' in bt['aria'], 'PC aria-label 에 방향', bt['aria'] if bt else '')
    chk(order(page) == EXP[('q', -1)], 'PC 첫 정렬 중량 내림', order(page)[:3])
    chk(over(page) == 0, '1440 재고 넘침 0', over(page))

    open_sort(page)
    s = sheet(page)
    chk(s is not None, 'PC 시트 열림', '')
    if s:
        chk(s['title'] == '정렬 기준', '시트 제목 `정렬 기준`', s['title'])
        chk(s['sub'] == '중량순 ↓', '시트 sub `중량순 ↓`', s['sub'])
        chk([r['nm'] for r in s['rows']] == ['중량순', '이름순', '소비기한순', '최근입고순'], '4가지 기준', [r['nm'] for r in s['rows']])
        chk([r['dir'] for r in s['rows']] == ['↓ 많은 순', '↑ 가나다순', '↑ 임박한 순', '↓ 최신순'],
            '각 기준 기본 방향 표시', [r['dir'] for r in s['rows']])
        chk(s['rows'][0]['on'] and s['rows'][0]['ck'] and s['rows'][0]['pressed'] == 'true', '지금 기준 체크 + aria-pressed', s['rows'][0])
        chk(not any(r['on'] or r['ck'] for r in s['rows'][1:]), '안 고른 기준은 체크 없음', '')
        chk('다시 누르면' in s['hint'], '시트 안내문 `같은 항목 다시 누르면 ↑·↓`', s['hint'])
        chk(over(page) == 0, '1440 시트 넘침 0', over(page))
        shot(page, 'pc_01_정렬시트')
    pick(page, 'q')
    chk(order(page) == EXP[('q', 1)], 'PC 중량순 다시 → 적은 순', order(page)[:3])
    chk((btn(page) or {}).get('t', '').startswith('중량순'), 'PC 라벨 유지(방향 ↑)', btn(page))
    go_stock(page)
    return page


# ------------------------------------------------------------------ B · 폰 시트
def m_b(b):
    print('\nB. 폰 390 — 정렬 바텀시트 · 닫기')
    page = new_page(b, 390, 844, mobile=True)
    go_stock(page, 1200)
    bt = btn(page)
    chk(bt and bt['t'].startswith('중량순') and '↓' in bt['t'], '폰 라벨 `중량순 ↓`', bt['t'] if bt else '')
    chk(order(page) == EXP[('q', -1)], '폰 첫 정렬 중량 내림', order(page)[:3])
    chk(over(page) == 0, '390 재고 넘침 0', over(page))

    open_sort(page)
    s = sheet(page)
    w = sheet_w(page)
    chk(s is not None and len(s['rows']) == 4, '폰 시트 4줄 열림', '')
    chk(w and w['w'] == 390, '폰 시트 가로 꽉(390)', w)
    chk(over(page) == 0, '390 시트 넘침 0', over(page))
    shot(page, 'm_01_정렬시트')

    page.click('.sheet .sheet-x')          # × 닫기
    page.wait_for_timeout(600)
    chk(sheet(page) is None, '× 로 닫힘', '')

    open_sort(page)
    page.mouse.click(195, 60)              # 바깥(위) 탭
    page.wait_for_timeout(600)
    chk(sheet(page) is None, '바깥 탭으로 닫힘', '')

    open_sort(page)
    hd = page.query_selector('.sheet .sheet-h')
    r = hd.bounding_box()
    x = r['x'] + r['width'] / 2
    y = r['y'] + 12
    page.mouse.move(x, y)
    page.mouse.down()
    for k in range(1, 9):
        page.mouse.move(x, y + k * 22)
        page.wait_for_timeout(30)
    page.mouse.up()
    page.wait_for_timeout(800)
    chk(sheet(page) is None, '손잡이(시트 헤더) 끌어내려 닫힘', '')
    chk(order(page) == EXP[('q', -1)], '닫기만으로는 정렬이 안 바뀐다', order(page)[:2])
    page.close()


# ------------------------------------------------------------------ C · 반전
def m_c(b):
    print('\nC. 폰 390 — 같은 항목 다시 누르면 오름/내림 반전')
    page = new_page(b, 390, 844, mobile=True)
    go_stock(page, 1200)
    open_sort(page)
    pick(page, 'q')
    chk(sheet(page) is None, '고르면 시트 닫힘', '')
    chk(order(page) == EXP[('q', 1)], '중량순 다시 → 적은 순(돈삼겹 20kg 첫 줄)', order(page))
    bt = btn(page)
    chk(bt and bt['t'].startswith('중량순') and '↑' in bt['t'], '라벨 `중량순 ↑`', bt['t'] if bt else '')
    chk(over(page) == 0, '390 반전 뒤 넘침 0', over(page))
    shot(page, 'm_02_정렬반전')

    open_sort(page)
    s = sheet(page)
    chk(s and s['rows'][0]['on'] and s['rows'][0]['dir'] == '↑ 적은 순', '시트에 현재 방향 `↑ 적은 순`', s['rows'][0] if s else '')
    chk(s and s['sub'] == '중량순 ↑', '시트 sub 도 `중량순 ↑`', s['sub'] if s else '')
    pick(page, 'q')
    chk(order(page) == EXP[('q', -1)], '한 번 더 → 많은 순 복귀', order(page)[:3])
    page.close()


# ------------------------------------------------------------------ D · 네 가지
def m_d(b):
    print('\nD. 폰 390 — 이름 · 소비기한 · 최근입고 각 기본 방향 + 반전')
    page = new_page(b, 390, 844, mobile=True)
    go_stock(page, 1200)
    for key, label in [('n', '이름순'), ('e', '소비기한순'), ('i', '최근입고순')]:
        open_sort(page)
        pick(page, key)
        d = 1 if key in ('n', 'e') else -1
        chk(order(page) == EXP[(key, d)], label + ' 기본 방향', order(page))
        bt = btn(page)
        chk(bt and bt['t'].startswith(label) and ('↑' if d == 1 else '↓') in bt['t'],
            label + ' 라벨 `' + label + ' ' + ('↑' if d == 1 else '↓') + '`', bt['t'] if bt else '')
        if key == 'n':
            shot(page, 'm_03_이름순')
        open_sort(page)
        s = sheet(page)
        chk(s and [r['on'] for r in s['rows']].count(True) == 1, label + ' 시트 체크 1개', '')
        pick(page, key)
        chk(order(page) == EXP[(key, -d)], label + ' 다시 누르면 역순', order(page))
        open_sort(page)
        pick(page, key)                     # 원래 기본 방향으로 되돌려 둔다
    chk(over(page) == 0, '390 네 가지 뒤 넘침 0', over(page))
    page.close()


# ------------------------------------------------------------------ E · 폭
def m_e(b):
    print('\nE. 360 · 1280 — 라벨 · 시트 넘침')
    page = new_page(b, 360, 780, mobile=True)
    go_stock(page, 1200)
    chk(over(page) == 0, '360 재고 넘침 0', over(page))
    open_sort(page)
    w = sheet_w(page)
    chk(w and w['w'] == 360, '360 시트 가로 꽉', w)
    chk(over(page) == 0, '360 시트 넘침 0', over(page))
    shot(page, 'm_04_정렬시트_360')
    page.keyboard.press('Escape')
    page.wait_for_timeout(500)
    page.set_viewport_size({'width': 390, 'height': 844})
    page.wait_for_timeout(600)
    go_stock(page, 800)
    open_sort(page)
    pick(page, 'i')
    open_sort(page)
    pick(page, 'i')
    bt = btn(page)
    chk(bt and '최근입고순' in bt['t'] and '↑' in bt['t'], '긴 라벨 `최근입고순 ↑` (기본 ↓ 에서 한 번 더)', bt['t'] if bt else '')
    lblw = page.evaluate("""() => { const b = document.querySelector('#page .sortbtn'); const m = document.querySelector('#page .idxm');
        return b && m ? { b: Math.round(b.getBoundingClientRect().right), m: Math.round(m.getBoundingClientRect().right) } : null; }""")
    chk(lblw and lblw['b'] <= lblw['m'] + 1, '긴 라벨이 목록 줄 안에 들어감', lblw)
    chk(over(page) == 0, '390 긴 라벨 넘침 0', over(page))
    page.close()

    page = new_page(b, 1280, 800)
    go_stock(page, 1000)
    chk(over(page) == 0, '1280 재고 넘침 0', over(page))
    open_sort(page)
    chk(over(page) == 0, '1280 시트 넘침 0', over(page))
    page.close()


# ------------------------------------------------------------------ F · 버전
def m_f(b):
    print('\nF. 버전 표기 · 메뉴')
    page = new_page(b, 390, 844, mobile=True)
    page.click('#mMenu')
    page.wait_for_timeout(900)
    s = page.evaluate("""() => { const s = document.querySelector('.sheet'); return s ? {
        sub: (s.querySelector('.s-sub') || {}).innerText || '',
        rows: [...s.querySelectorAll('.menulist .menurow .tx b')].map(b => b.innerText.trim()) } : null; }""")
    chk(s is not None, '메뉴 시트 열림', '')
    chk(s and s['sub'] == 'v3.5.6 · 7개 화면', '메뉴 시트 sub = v3.5.6 · 7개 화면', s['sub'] if s else '')
    chk(s and s['rows'][:7] == ['오늘 현황', '재고', '입출고', '품목', '거래처', '변경이력', '설정'], '메뉴 7개 그대로', s['rows'] if s else '')
    page.keyboard.press('Escape')
    page.wait_for_timeout(500)
    page.click(".tabbar button[data-go='more']")
    page.wait_for_timeout(800)
    foot = page.evaluate("() => (document.querySelector('.menufoot') || {}).innerText || ''")
    chk('v3.5.6' in foot, '더보기 화면 v3.5.6 표기', foot[:60])
    page.close()


def main():
    srv = serve()
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        try:
            pc = pc_a(b)
            pc.close()
            m_b(b)
            m_c(b)
            m_d(b)
            m_e(b)
            m_f(b)
        finally:
            b.close()
    srv.shutdown()
    print()
    print('  DB 쓰기', len(STATE['posts']), STATE['posts'][:4])
    print('  JS 오류', len(errors), errors[:6])
    if STATE['posts']:
        fails.append('예상 밖 DB 쓰기 %d건' % len(STATE['posts']))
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
