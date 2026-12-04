# -*- coding: utf-8 -*-
"""ERP v3.5.5 거래처 사용/미사용 — 로컬 모의 테스트 (가짜 Supabase · 운영 데이터 0건).

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v355_mock.py

검사:
  A. 거래처 화면(PC 1440) — 칩 `전체 · 사용 중 · 미사용` + 건수, 줄마다 상태 뱃지 + 전환 버튼
  B. [미사용] 전환 → 확인 → 뱃지·버튼 뒤집힘 → localStorage 저장 → 새로고침 뒤에도 유지
     · 칩으로 전체/사용 중/미사용 거르기 (건수 일치)
  C. 미사용 거래처는 입고 거래처 자동완성 · 출고 거래처 자동완성 · ⌘K 빠른 검색에서 빠진다
     · [사용]으로 되돌리면 다시 나온다
  D. 검색 조건 추천 후보 — 거래처 화면이 「전체/사용 중」일 때 미사용 거래처는 후보에서 빠지고,
     「미사용」으로 보고 있을 때는 후보에 있다
  E. 지난 입출고 이력은 그대로 — 거래처 상세 「최근 입출고」 · 입출고 화면에 미사용 거래처 기록 유지
  F. 품목 회귀 — [미사용 포함] 칩 · 품목 사용/미사용 전환 그대로
  G. 메뉴·부제 통일 — 메뉴 시트 sub `v3.5.5 · 7개 화면`, 거래처 설명 `거래처 등록 · 수정 · 사용/미사용`,
     더보기 하단 v3.5.5, 화면 부제 같은 문구, index.html css·js 전부 ?v=20261205_3
  H. 폰 390 · 360 — 칩 3개 · 줄 뱃지/버튼 · 전환 동작 · 가로 넘침 0
  I. 1440 · 1280 넘침 0 · JS 오류 0 · Supabase 쓰기 0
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
PORT = 8805
TODAY = datetime.date.today().isoformat()
minus = lambda n: (datetime.date.today() - datetime.timedelta(days=n)).isoformat()
plus = lambda n: (datetime.date.today() + datetime.timedelta(days=n)).isoformat()
BASE = 'http://127.0.0.1:%d/index.html' % PORT
OUT = '/workspace/downloads/erp-v3-5-5-모의'
os.makedirs(OUT, exist_ok=True)
fails, errors, writes = [], [], []

EMAIL = 'tester@mir.co.kr'
P_STORE = 'mirs.v32.' + EMAIL + '.pc.partners'
P_STORE_M = 'mirs.v32.' + EMAIL + '.mobile.partners'
USED = '주식회사 참우돈가'      # partners_data.js 에 실재하는 거래처
USED_NO = '7978102251'          # 그 사업자번호 (partnerRows 의 key)
OTHER = '주식회사 선우프레시'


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
    raw(1, '한우정육', '우육', '국내', '한우', USED, 90.70, 0, minus(2), plus(300), 21000),
    raw(2, '알전각', '우육', '호주', 'AMH', OTHER, 438.70, 0, minus(7), plus(567), 18000),
    raw(3, '목전지', '돈육', '미국', '엠에스', '주식회사 미트충전소', 1538.19, 0, minus(30), plus(210), 9800),
]
LOGS = [
    dict(id=101, tx_date=minus(2), tx_type='in', warehouse='F', lot_id=1, product_name='한우정육', major_category='원료육',
         meat_type='우육', vendor=USED, in_date=minus(2), exp_date=plus(300), qty=90.70, dest_type='', dest_detail='',
         note='', unit_price=21000, total_amount=1904700, worker_name='박한솔', is_manual=True,
         created_at=minus(2) + 'T01:00:00Z'),
    dict(id=102, tx_date=minus(7), tx_type='in', warehouse='F', lot_id=2, product_name='알전각', major_category='원료육',
         meat_type='우육', vendor=OTHER, in_date=minus(7), exp_date=plus(567), qty=438.70, dest_type='', dest_detail='',
         note='', unit_price=18000, total_amount=7896600, worker_name='정사원', is_manual=True,
         created_at=minus(7) + 'T01:00:00Z'),
    dict(id=103, tx_date=minus(30), tx_type='in', warehouse='F', lot_id=3, product_name='목전지', major_category='원료육',
         meat_type='돈육', vendor='주식회사 미트충전소', in_date=minus(30), exp_date=plus(210), qty=1538.19, dest_type='',
         dest_detail='', note='', unit_price=9800, total_amount=15074262, worker_name='박한솔', is_manual=True,
         created_at=minus(30) + 'T01:00:00Z'),
    dict(id=104, tx_date=minus(1), tx_type='out', warehouse='F', lot_id=1, product_name='한우정육', major_category='원료육',
         meat_type='우육', vendor='', in_date=minus(2), exp_date=plus(300), qty=10, dest_type='vendor',
         dest_detail=USED, note='', unit_price=0, total_amount=0, worker_name='박한솔', is_manual=True,
         created_at=minus(1) + 'T03:00:00Z'),
]
FPS = [
    dict(code='W00000001', name='양념 닭갈비', category='완제품', spec='500g', unit='개', stock=160,
         in_price=2500, out_price=4000, expiry=plus(365), supplier='자체생산', active=True),
    dict(code='W00000002', name='옛 메뉴 떡갈비', category='완제품', spec='400g', unit='개', stock=0,
         in_price=2000, out_price=3500, expiry=plus(200), supplier='자체생산', active=False),
    dict(code='M00000001', name='일식커리소스-Y 1kg', category='부재료', spec='1kg', unit='개', stock=8,
         in_price=5630, out_price=7000, expiry=plus(300), supplier='아이작', active=True),
]
FPLOTS = [
    dict(id=1, code='W00000001', lot_no='P-2611-01', category='완제품', name='양념 닭갈비', spec='500g', unit='개',
         qty=160, in_price=2500, out_price=4000, exp_date=plus(365), in_date=minus(9), supplier='자체생산', memo=''),
    dict(id=4, code='M00000001', lot_no='M-2611-04', category='부재료', name='일식커리소스-Y 1kg', spec='1kg', unit='개',
         qty=8, in_price=5630, out_price=7000, exp_date=plus(300), in_date=minus(12), supplier='아이작', memo=''),
]
FPLOGS = [
    dict(id=51, tx_date=minus(4), tx_type='OUT', code='W00000001', name='양념 닭갈비', category='완제품', spec='500g',
         unit='개', qty=6, in_price=0, out_price=4000, amount=24000, expiry=plus(365), partner='한마음식당',
         note='', source='manual', worker_name='박한솔', undone=False, lot_id=1, lot_no='P-2611-01', in_date=minus(9),
         created_at=minus(4) + 'T03:00:00Z'),
]
STATE = {'posts': [], 'fp': []}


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
        name = path.split('/rest/v1/rpc/')[1].split('?')[0]
        try:
            body = json.loads(request.post_data or '{}')
        except Exception:
            body = {}
        STATE['posts'].append(('RPC', name))
        if name == 'fp_product_save':
            STATE['fp'].append(body)
            for f in FPS:
                if f['code'] == body.get('p_code'):
                    f['active'] = bool(body.get('p_active'))
            return route.fulfill(json=dict(ok=1, code=body.get('p_code')))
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
    page.wait_for_timeout(400)
    if page.evaluate("() => !!document.querySelector('#appView:not(.hidden)')"):
        pass
    else:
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
    page.route('**/gzufnyglmvgzqlpek.supabase.co/**', handler)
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


def txt(page, sel):
    return page.evaluate("(s) => { var e = document.querySelector(s); return e ? e.innerText.trim() : ''; }", sel)


def go_partners(page):
    page.evaluate("() => App.go('manage','partners')")
    page.wait_for_timeout(700)


def chips(page):
    return page.evaluate("""() => [...document.querySelectorAll('#page .puchips .chip')].map(c => ({
        t: c.childNodes[0].textContent.trim(), n: (c.querySelector('b') || {}).textContent || '',
        on: c.classList.contains('on') }))""")


def rows(page, limit=300):
    return page.evaluate("""(lim) => [...document.querySelectorAll('#page .pt-row')].slice(0, lim).map(r => ({
        key: r.getAttribute('data-v'), name: (r.querySelector('.pr-n') || {}).innerText || '',
        badge: ((r.querySelector('.pr-n .badge') || {}).innerText || '').trim(),
        btn: ((r.querySelector('.pt-tg') || {}).innerText || '').trim() }))""", limit)


def click_ok(page):
    page.wait_for_timeout(350)
    page.click('.sheet [data-x="ok"]')
    page.wait_for_timeout(500)


def store(page, key=P_STORE):
    return page.evaluate("(k) => { try { return JSON.parse(localStorage.getItem(k) || 'null'); } catch (e) { return null; } }", key)


def combo_rows(page):
    return page.evaluate("""() => [...document.querySelectorAll('.sheet .combo-pop.open .combo-row b')].map(b => b.innerText.trim())""")


def type_combo(page, sel, text):
    """거래처 자동완성 칸에 적고, 팝업(또는 없음)이 정해질 때까지 기다렸다가 후보를 돌려준다."""
    el = page.query_selector(sel)
    if not el:
        return None
    el.click()
    el.fill('')
    el.type(text, delay=60)
    page.wait_for_timeout(900)
    return combo_rows(page)


# ------------------------------------------------------------------ A
def pc_a(b):
    print('== A. 거래처 화면 — 칩 · 뱃지 · 전환 버튼 ================================')
    page = new_page(b, 1440, 900)
    go_partners(page)
    sub = page.evaluate("() => ({ t: pageTitle.textContent, s: pageSub.textContent })")
    chk(sub['t'] == '거래처' and sub['s'] == '거래처 등록 · 수정 · 사용/미사용', '부제 = 거래처 등록 · 수정 · 사용/미사용', sub)

    c = chips(page)
    chk([x['t'] for x in c] == ['전체', '사용 중', '미사용'], '필터 칩 3개 전체 · 사용 중 · 미사용', c)
    total = int(c[0]['n'].replace(',', '')) if c else 0
    chk(total > 2000, '전체 건수 표시(사업자 파일 2,355곳 중 사용안함 제외)', c[0]['n'] if c else '')
    chk(c and c[0]['on'], '처음엔 「전체」가 켜져 있음', c[0] if c else '')
    chk(c and c[1]['n'] == c[0]['n'] and c[2]['n'] == '0', '처음엔 사용 중 = 전체 · 미사용 0', c[1:3] if c else '')

    r = rows(page, 3)
    chk(len(r) == 3 and all(x['badge'] == '사용 중' for x in r), '줄마다 「사용 중」 뱃지', [(x['name'][:12], x['badge']) for x in r])
    chk(all(x['btn'] == '미사용' for x in r), '줄마다 [미사용] 전환 버튼', [x['btn'] for x in r])
    chk(page.evaluate("() => document.querySelectorAll('#page .pt-row .pt-tg').length") > 0, '전환 버튼이 줄 안에 있음')
    chk(over(page) == 0, '1440 넘침 0', over(page))
    shot(page, 'pc_01_거래처')
    return page


# ------------------------------------------------------------------ B
def pc_b(page):
    print('== B. 미사용 전환 · 저장 · 새로고침 유지 · 칩 필터 ========================')
    page.fill('#ptQ', '참우')
    page.wait_for_timeout(700)
    r = rows(page)
    chk(len(r) == 1 and USED in r[0]['name'], '검색 「참우」 → 참우돈가 1줄', [x['name'] for x in r])
    key = r[0]['key'] if r else ''
    chk(key == USED_NO, '줄 key = 사업자번호', key)

    page.click('#page .pt-row .pt-tg')
    page.wait_for_timeout(400)
    body = txt(page, '.sheet')
    chk('미사용으로 바꿀까요' in body and '이력은 그대로' in body, '확인창 문구 — 이력은 그대로 남는다', body.replace('\n', ' ')[:80])
    click_ok(page)

    r = rows(page)
    chk(len(r) == 1 and r[0]['badge'] == '미사용' and r[0]['btn'] == '사용', '전환 뒤 뱃지 「미사용」 · 버튼 [사용]', r)
    chk('is-off' in (page.get_attribute('#page .pt-row', 'class') or ''), '미사용 줄 표시(is-off)', page.get_attribute('#page .pt-row', 'class'))
    st = store(page)
    chk(bool(st and st.get('act', {}).get(USED_NO) is False), 'localStorage 에 미사용(false) 저장', (st or {}).get('act'))
    c = chips(page)
    chk(c and c[2]['n'] == '1', '칩 「미사용」 건수 1', c[2] if c else '')

    # 새로고침 뒤에도 그대로
    page.fill('#ptQ', '')
    page.reload(wait_until='domcontentloaded')
    page.wait_for_timeout(600)
    login(page)
    go_partners(page)
    c = chips(page)
    chk(c and c[2]['n'] == '1' and c[1]['n'] != c[0]['n'], '새로고침 뒤에도 미사용 1 · 사용 중 = 전체-1', c)
    page.fill('#ptQ', '참우')
    page.wait_for_timeout(700)
    r = rows(page)
    chk(len(r) == 1 and r[0]['badge'] == '미사용', '새로고침 뒤에도 참우돈가 = 미사용', r)
    page.fill('#ptQ', '')
    page.wait_for_timeout(700)

    # 칩 필터
    page.click('#page .puchips .chip:nth-child(3)')
    page.wait_for_timeout(600)
    chk(page.evaluate("() => document.querySelectorAll('#page .pt-row').length") == 1, '「미사용」 칩 → 1줄만', '')
    r = rows(page)
    chk(r and USED in r[0]['name'] and r[0]['badge'] == '미사용', '「미사용」 칩 결과 = 참우돈가', [x['name'] for x in r])
    chk(page.evaluate("() => document.querySelector('#page .puchips .chip:nth-child(3)').classList.contains('on')"), '「미사용」 칩 켜짐')
    shot(page, 'pc_02_거래처_미사용필터')

    page.click('#page .puchips .chip:nth-child(2)')
    page.wait_for_timeout(600)
    names = [x['name'] for x in rows(page)]
    chk(len(names) > 0 and not any('참우돈가' in n for n in names), '「사용 중」 칩 → 참우돈가 없음', names[:2])
    page.click('#page .puchips .chip:nth-child(1)')
    page.wait_for_timeout(600)
    c = chips(page)
    chk(c and c[0]['on'], '「전체」 칩으로 복귀', c)
    return page


# ------------------------------------------------------------------ C
def pc_c(page):
    print('== C. 입고 · 출고 · 빠른 검색에서 미사용 거래처 제외 ======================')
    page.evaluate("() => App.ACTS['io:in']()")
    page.wait_for_timeout(800)
    chk('입고 등록' in txt(page, '.sheet'), '입고 팝업 열림')
    vd = page.query_selector('.sheet .in-row [data-f="vendor"]')
    chk(vd is not None, '입고 줄에 거래처 칸')
    got = type_combo(page, '.sheet .in-row [data-f="vendor"]', '참우')
    chk(got is not None and not any('참우돈가' in g for g in got), '입고 — 미사용 「참우돈가」 자동완성 0', got)
    got = type_combo(page, '.sheet .in-row [data-f="vendor"]', '선우')
    chk(got is not None and any('선우프레시' in g for g in got), '입고 — 사용 중 「선우프레시」는 그대로 나온다', got)
    page.keyboard.press('Escape')
    page.wait_for_timeout(400)

    page.evaluate("() => App.ACTS['io:out']()")
    page.wait_for_timeout(800)
    chk('출고 등록' in txt(page, '.sheet'), '출고 팝업 열림')
    op = page.query_selector('.sheet #outPartner')
    chk(op is not None, '출고 거래처 칸')
    got = type_combo(page, '.sheet #outPartner', '참우')
    chk(got is not None and not any('참우돈가' in g for g in got), '출고 — 미사용 「참우돈가」 자동완성 0', got)
    got = type_combo(page, '.sheet #outPartner', '선우')
    chk(got is not None and any('선우프레시' in g for g in got), '출고 — 사용 중 「선우프레시」는 그대로', got)
    page.keyboard.press('Escape')
    page.wait_for_timeout(400)

    # ⌘K 빠른 검색
    page.keyboard.press('Control+k')
    page.wait_for_timeout(400)
    page.fill('#popQ', '참우')
    page.wait_for_timeout(600)
    body = txt(page, '#popHost')
    chk('참우돈가' not in body, '⌘K 검색 — 미사용 거래처 0', body.replace('\n', ' ')[:80])
    page.fill('#popQ', '선우')
    page.wait_for_timeout(600)
    body = txt(page, '#popHost')
    chk('선우프레시' in body, '⌘K 검색 — 사용 중 거래처는 그대로', body.replace('\n', ' ')[:80])
    page.keyboard.press('Escape')
    page.wait_for_timeout(400)

    # 되돌리면 다시 나온다
    go_partners(page)
    page.fill('#ptQ', '참우')
    page.wait_for_timeout(700)
    page.click('#page .pt-row .pt-tg')
    page.wait_for_timeout(400)
    chk('다시 사용으로' in txt(page, '.sheet'), '되돌리기 확인창 문구', txt(page, '.sheet').replace('\n', ' ')[:60])
    click_ok(page)
    r = rows(page)
    chk(r and r[0]['badge'] == '사용 중' and r[0]['btn'] == '미사용', '[사용]으로 되돌림', r)
    chk(not (store(page).get('act') or {}), 'localStorage 에서 미사용 표시 삭제', store(page).get('act'))
    page.evaluate("() => App.ACTS['io:in']()")
    page.wait_for_timeout(900)
    got = type_combo(page, '.sheet .in-row [data-f="vendor"]', '참우')
    chk(got is not None and any('참우돈가' in g for g in got), '사용으로 되돌리면 입고 자동완성에 다시 나온다', got)
    page.keyboard.press('Escape')
    page.wait_for_timeout(400)
    # 다시 미사용으로 (D·E 검사용)
    page.fill('#ptQ', '참우')
    page.wait_for_timeout(700)
    page.click('#page .pt-row .pt-tg')
    click_ok(page)
    page.fill('#ptQ', '')
    page.wait_for_timeout(600)
    return page


# ------------------------------------------------------------------ D
def pc_d(page):
    print('== D. 검색 조건 추천 후보 ================================================')
    go_partners(page)
    page.wait_for_timeout(500)
    first = rows(page, 1)[0]
    nm = page.evaluate("() => document.querySelector('#page .pt-row .pr-n').childNodes[0].textContent.trim()")
    key = first['key']
    vals = page.evaluate("() => App.fValues('partners','n')")
    chk(nm in vals, '사용 중 거래처는 추천 후보에 있음', nm)
    chk(not any('참우돈가' in v for v in vals), '미사용 거래처는 추천 후보에서 빠짐', '참우돈가' in str(vals))

    # 첫 거래처를 미사용으로 → 추천 후보에서 빠진다 (추천 목록은 400값까지만 담는다 — 앞줄 거래처로 확인)
    page.evaluate("(k) => App.ACTS['partnerToggle'](k)", key)
    page.wait_for_timeout(400)
    click_ok(page)
    vals2 = page.evaluate("() => App.fValues('partners','n')")
    chk(nm not in vals2, '미사용으로 바꾸면 추천 후보에서 빠진다', nm in vals2)
    page.click('#page .puchips .chip:nth-child(3)')
    page.wait_for_timeout(700)
    vals3 = page.evaluate("() => App.fValues('partners','n')")
    chk(nm in vals3, '「미사용」으로 볼 때는 후보에 있다', nm in vals3)
    shot(page, 'pc_05_추천후보_미사용')
    page.click('#page .puchips .chip:nth-child(1)')
    page.wait_for_timeout(600)
    page.evaluate("(k) => App.ACTS['partnerToggle'](k)", key)
    page.wait_for_timeout(400)
    click_ok(page)
    vals4 = page.evaluate("() => App.fValues('partners','n')")
    chk(nm in vals4, '되돌리면 다시 후보에 있다', nm in vals4)

    page.click('#page .fbtn')
    page.wait_for_timeout(800)
    chk('검색 조건' in txt(page, '.sheet'), '검색 조건 팝업 열림')
    page.keyboard.press('Escape')
    page.wait_for_timeout(400)


# ------------------------------------------------------------------ E
def pc_e(page):
    print('== E. 지난 이력은 그대로 =================================================')
    logs = page.evaluate("() => App.S.ST.logs.filter(e => e.v === '" + USED + "' || e.p === '" + USED + "').length")
    chk(logs >= 2, '미사용 거래처의 입출고 기록이 데이터에 그대로(2건)', logs)
    go_partners(page)
    page.evaluate("() => App.ACTS['partnerOpen']('" + USED_NO + "')")
    page.wait_for_timeout(700)
    sh = txt(page, '.sheet')
    chk('미사용' in sh, '거래처 상세에 「미사용」 뱃지', sh.replace('\n', ' ')[:60])
    chk('최근 입출고' in sh and '한우정육' in sh, '거래처 상세 「최근 입출고」에 지난 기록 유지', sh.replace('\n', ' ')[:120])
    chk(page.evaluate("() => !!document.querySelector('.sheet [data-x=\"use\"]')"), '상세 시트에 [사용으로] 버튼', '')
    shot(page, 'pc_03_거래처_상세')
    page.keyboard.press('Escape')
    page.wait_for_timeout(400)

    page.evaluate("() => App.go('history')")
    page.wait_for_timeout(900)
    page.fill('#page .search input', '참우')
    page.wait_for_timeout(700)
    body = txt(page, '#page')
    chk('한우정육' in body, '입출고 화면에서도 미사용 거래처 기록이 보인다', body.replace('\n', ' ')[:100])
    chk(over(page) == 0, '1440 입출고 넘침 0', over(page))


# ------------------------------------------------------------------ F
def pc_f(page):
    print('== F. 품목 회귀 =========================================================')
    page.evaluate("() => App.go('manage','items')")
    page.wait_for_timeout(900)
    bar = txt(page, '#page .toolbar')
    chk('미사용 포함' in bar, '품목 [미사용 포함] 칩 그대로', bar.replace('\n', ' ')[:70])
    names = page.evaluate("() => [...document.querySelectorAll('#page .nm')].map(e => e.innerText)")
    chk(not any('옛 메뉴' in x for x in names), '미사용 품목은 기본 목록에서 숨김', names)
    page.click('#page .toolbar .chip')
    page.wait_for_timeout(700)
    names = page.evaluate("() => [...document.querySelectorAll('#page .nm')].map(e => e.innerText)")
    chk(any('옛 메뉴' in x for x in names), '[미사용 포함]을 켜면 미사용 품목이 보인다', names)
    chk(any('양념 닭갈비' in x for x in names), '[미사용 포함] — 사용 중 품목도 그대로', names)
    row = page.evaluate("""() => { const tr = [...document.querySelectorAll('#page table.tbl tbody tr')].find(t => t.innerText.includes('옛 메뉴'));
        return tr ? { t: tr.innerText.replace(/\\s+/g,' '), red: !!tr.querySelector('.badge.red') } : null; }""")
    chk(row and row['red'], '그 줄에 「미사용」 뱃지', row)
    chk(row and '수정' in row['t'] and '사용' in row['t'], '그 줄에 [사용] 버튼', row and row['t'])

    # [사용] 버튼 → 실제로 품목이 사용으로 돌아온다 (v3.5.5 에서 함께 고침)
    page.evaluate("""() => { const tr = [...document.querySelectorAll('#page table.tbl tbody tr')].find(t => t.innerText.includes('옛 메뉴'));
        tr.querySelector('[data-act=\"productToggle\"]').click(); }""")
    page.wait_for_timeout(400)
    chk('사용으로 되돌릴까요' in txt(page, '.sheet'), '품목 [사용] 확인창', txt(page, '.sheet').replace('\n', ' ')[:60])
    click_ok(page)
    page.wait_for_timeout(1500)
    row = page.evaluate("""() => { const tr = [...document.querySelectorAll('#page table.tbl tbody tr')].find(t => t.innerText.includes('옛 메뉴'));
        return tr ? { t: tr.innerText.replace(/\\s+/g,' '), red: !!tr.querySelector('.badge.red') } : null; }""")
    chk(row and not row['red'], '품목 [사용] → 미사용 뱃지 사라짐', row)
    chk(bool(STATE['fp']) and STATE['fp'][-1].get('p_code') == 'W00000002' and STATE['fp'][-1].get('p_active') is True,
        '서버에 active=true 로 저장', STATE['fp'][-1:])

    # 사용 중 품목 → [미사용]
    page.evaluate("""() => { const tr = [...document.querySelectorAll('#page table.tbl tbody tr')].find(t => t.innerText.includes('양념 닭갈비'));
        tr.querySelector('[data-act=\"productToggle\"]').click(); }""")
    page.wait_for_timeout(400)
    chk('미사용으로 숨길까요' in txt(page, '.sheet'), '품목 [미사용] 확인창', txt(page, '.sheet').replace('\n', ' ')[:60])
    click_ok(page)
    page.wait_for_timeout(1500)
    row = page.evaluate("""() => { const tr = [...document.querySelectorAll('#page table.tbl tbody tr')].find(t => t.innerText.includes('양념 닭갈비'));
        return tr ? tr.innerText.replace(/\\s+/g,' ') : ''; }""")
    chk('미사용' in row, '품목 [미사용] → 뱃지 생김', row)
    chk(len(STATE['fp']) >= 2 and STATE['fp'][-1].get('p_code') == 'W00000001' and STATE['fp'][-1].get('p_active') is False,
        '서버에 active=false 로 저장', STATE['fp'][-1:])
    chk(over(page) == 0, '1440 품목 넘침 0', over(page))


# ------------------------------------------------------------------ G
def pc_g(b):
    print('== G. 메뉴 · 부제 · 캐시 토큰 ============================================')
    page = new_page(b, 1440, 900)
    links = page.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet]')].map(e => e.getAttribute('href'))")
    js = page.evaluate("() => [...document.querySelectorAll('script[src]')].map(e => e.getAttribute('src'))")
    bad = [u for u in links + js if 'fonts.googleapis.com' not in u and '?v=20261205_3' not in u]
    chk(not bad, 'index css·js 전부 ?v=20261205_3 (Google Fonts 제엸)', bad)
    chk(len([u for u in links if 'fonts.googleapis.com' in u]) == 1, 'Google Fonts Noto Sans KR 링그 유지', '')
    page.click(".titem[data-top='manage']")
    page.wait_for_timeout(800)
    sub = page.evaluate("() => ({ t: pageTitle.textContent, s: pageSub.textContent })")
    chk(sub['s'] == '품목 등록 · 수정 · 사용/미사용', '품목 부제 그대로', sub)
    page.evaluate("() => App.go('manage','partners')")
    page.wait_for_timeout(700)
    chk(page.evaluate("() => pageSub.textContent") == '거래처 등록 · 수정 · 사용/미사용', '거래처 부제 = 사용/미사용',
        page.evaluate("() => pageSub.textContent"))
    page.close()

    m = new_page(b, 390, 844, mobile=True)
    m.click('#mMenu')
    m.wait_for_timeout(900)
    ms = m.evaluate("""() => { const s = document.querySelector('.sheet'); if (!s) return null;
        return { sub: (s.querySelector('.s-sub') || {}).innerText || '',
                 rows: [...s.querySelectorAll('.menurow')].map(b => ({ t: ((b.querySelector('.tx b') || {}).innerText || ''),
                        d: ((b.querySelector('.tx span') || {}).innerText || '') })) }; }""")
    chk(ms is not None, '폰 메뉴 시트 열림', '')
    if ms:
        chk(ms['sub'] == 'v3.5.5 · 7개 화면', '메뉴 시트 sub = v3.5.5 · 7개 화면', ms['sub'])
        by = {r['t']: r['d'] for r in ms['rows']}
        chk(by.get('품목') == '품목 등록 · 수정 · 사용/미사용', '메뉴 품목 설명', by.get('품목'))
        chk(by.get('거래처') == '거래처 등록 · 수정 · 사용/미사용', '메뉴 거래처 설명 = 사용/미사용', by.get('거래처'))
    shot(m, 'm_01_메뉴시트')
    m.keyboard.press('Escape')
    m.wait_for_timeout(400)
    m.click(".tabbar button[data-go='more']")
    m.wait_for_timeout(700)
    foot = txt(m, '.menufoot')
    chk('v3.5.5' in foot, '더보기 하단 v3.5.5', foot[:50])
    body = txt(m, '.menupage')
    chk('거래처 등록 · 수정 · 사용/미사용' in body, '더보기 목록 설명도 같은 문구', '')
    shot(m, 'm_02_더보기')
    m.close()


# ------------------------------------------------------------------ H
def pc_h(b):
    print('== H. 폰 390 · 360 =======================================================')
    page = new_page(b, 390, 844, mobile=True)
    page.evaluate("() => App.go('manage','partners')")
    page.wait_for_timeout(800)
    c = chips(page)
    chk([x['t'] for x in c] == ['전체', '사용 중', '미사용'], '폰 칩 3개', c)
    chk(over(page) == 0, '390 거래처 넘침 0', over(page))
    shot(page, 'm_03_거래처')
    page.fill('#ptQ', '참우')
    page.wait_for_timeout(700)
    r = rows(page)
    chk(len(r) == 1 and r[0]['badge'] == '사용 중' and r[0]['btn'] == '미사용', '폰 줄에 뱃지 + 전환 버튼', r)
    geo = page.evaluate("""() => { var b = document.querySelector('#page .pt-tg').getBoundingClientRect();
        var r = document.querySelector('#page .pt-row').getBoundingClientRect();
        return { bx: Math.round(b.right), by: Math.round(b.top), rw: Math.round(r.right), bw: Math.round(b.width) }; }""")
    chk(geo['bx'] <= geo['rw'] and geo['bw'] >= 40, '폰 전환 버튼이 줄 안 오른쪽에 붙음', geo)
    page.click('#page .pt-tg')
    page.wait_for_timeout(400)
    click_ok(page)
    r = rows(page)
    chk(r and r[0]['badge'] == '미사용', '폰에서도 전환 동작', r)
    st = store(page, P_STORE_M)
    chk(bool(st and st.get('act', {}).get(USED_NO) is False), '폰 저장소(mobile)에 미사용', (st or {}).get('act'))
    chk(over(page) == 0, '390 전환 뒤 넘침 0', over(page))
    shot(page, 'm_04_거래처_미사용')

    page.set_viewport_size({'width': 360, 'height': 780})
    page.wait_for_timeout(700)
    chk(over(page) == 0, '360 넘침 0', over(page))
    page.close()


# ------------------------------------------------------------------ I
def pc_i(b):
    print('== I. 1280 · 쓰기 0 · 오류 0 =============================================')
    page = new_page(b, 1280, 800)
    page.evaluate("() => App.go('manage','partners')")
    page.wait_for_timeout(800)
    chk(over(page) == 0, '1280 거래처 넘침 0', over(page))
    page.fill('#ptQ', '주식회사')
    page.wait_for_timeout(700)
    chk(over(page) == 0, '1280 검색 결과 넘침 0', over(page))
    shot(page, 'pc_04_거래처_1280')
    page.close()


def main():
    srv = serve()
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        try:
            page = pc_a(b)
            pc_b(page)
            pc_c(page)
            pc_d(page)
            pc_e(page)
            pc_f(page)
            page.close()
            pc_g(b)
            pc_h(b)
            pc_i(b)
        finally:
            b.close()
    srv.shutdown()
    print()
    fp_only = [p for p in STATE['posts'] if len(p) == 2 and p[1] == 'fp_product_save']
    others = [p for p in STATE['posts'] if p not in fp_only]
    print('  DB 쓰기', len(STATE['posts']), '중 품목 전환(fp_product_save)', len(fp_only), '· 그 외', others[:5])
    print('  JS 오류', len(errors), errors[:6])
    if others:
        fails.append('예상 밖 DB 쓰기 %d건' % len(others))
    if len(fp_only) < 2:
        fails.append('품목 전환 저장이 서버에 닿지 않음 %d건' % len(fp_only))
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
