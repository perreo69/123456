# -*- coding: utf-8 -*-
"""v2.3 가짜 백엔드 스모크 — 실제 Supabase·운영 데이터를 건드리지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v23_mock.py

검사: (v2.4 구조로 갱신) 왼쪽 4묶음 15줄(1440 스크롤 0·줄 수·이름) · 묶음 위 탭(재고 4·품질 2·마진 2·도구 4) ·
      탭 ↔ 화면 ↔ 사이드바 활성 표시 · 폰 하단 탭 5개와 더보기 ·
      안전장치 1 판매단가 0원 저장 차단 + 무상/샘플 사유만 통과(전표 0) ·
      안전장치 2 정산·연결된 전표 삭제 잠김/일반 전표는 삭제 가능 ·
      안전장치 3 생산완료 투입 로트 필수 + 원료육 미사용 체크 ·
      금지어 0 · JS 오류 0 · 가로 넘침 0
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
PORT = 8779
TODAY = datetime.date.today().isoformat()

OUT = '/workspace/downloads/erp-v2-3-점검'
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
# 정산이 반영된 매출 전표(120) — 안전장치 2 검사용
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


def close_sheets(page):
    for _ in range(4):
        page.keyboard.press('Escape')
        page.wait_for_timeout(150)


NAV_EXPECT = ['대시보드', '입고', '해동 · 이동', '생산완료', '출고', '재고현황', '입출고내역',
              '품질관리', '매입 · 매출', '미수금', '미지급금', '마진 · 단가', '품목', '거래처', '설정 · 이력']


def pc_pass(b):
    print('== PC 1440x900 ========================================')
    page = new_page(b, 1440, 900)
    chk(page.is_visible('#appView'), '로그인 → 앱')

    # ---------------- 왼쪽 4묶음 15줄 (v2.4)
    items = page.eval_on_selector_all('.nav .nitem', 'els => els.map(e => e.innerText.trim())')
    groups = page.eval_on_selector_all('.nav .nlabel', 'els => els.map(e => e.innerText.trim())')
    chk(len(items) == 15, '왼쪽 메뉴 15줄', items)
    chk(groups == ['재고관리', '품질관리', '회계 · 경영', '기초자료'], '왼쪽 4묶음 이름', groups)
    chk([i.split('\n')[0] for i in items] == NAV_EXPECT, '15줄 이름·순서', items)
    nav_scroll = page.evaluate("() => { const n = document.querySelector('.nav'); return n.scrollHeight - n.clientHeight; }")
    chk(nav_scroll == 0, '메뉴 스크롤 없이 다 들어옴', nav_scroll)
    side_fit = page.evaluate("() => { const s = document.querySelector('.side'); return s.scrollHeight - window.innerHeight; }")
    chk(side_fit <= 0, '사이드바가 900px 화면 안', side_fit)
    nav_h = page.evaluate("() => Math.round(document.querySelector('.nav').getBoundingClientRect().height)")
    chk(nav_h > 240, '메뉴 영역 높이', nav_h)
    page.screenshot(path=os.path.join(OUT, '1440_01_사이드바15줄.png'))

    # ---------------- 15줄 전부 눌러 렌더·넘침
    for i in range(15):
        page.eval_on_selector_all('.nav .nitem', '(els, i) => els[i].click()', i)
        page.wait_for_timeout(320)
        title = page.inner_text('#pageTitle')
        body = page.inner_text('#page')
        chk(bool(body.strip()), '%d번째 줄 화면 렌더 — "%s"' % (i + 1, title), title)
        chk(over(page) == 0, '%d번째 줄 넘침 0' % (i + 1), over(page))
        on = page.eval_on_selector_all('.nav .nitem.on', 'els => els.length')
        chk(on == 1, '%d번째 줄 활성 표시 1개' % (i + 1), on)

    # ---------------- 묶음 위 탭
    def tabs():
        return page.eval_on_selector_all('.vtabs .vtab', 'els => els.map(e => e.innerText.trim())')

    page.evaluate("() => App.go('stock','raw')")
    page.wait_for_timeout(300)
    t = tabs()
    chk(len(t) == 4 and t[0].startswith('원료육') and t[3].startswith('소비기한'), '재고 탭 4개(원료육·완제품·전체·소비기한)', t)
    chk(page.inner_text('#pageTitle') == '재고현황', '재고현황 화면 제목', page.inner_text('#pageTitle'))
    page.click('.vtabs .vtab:nth-child(4)')
    page.wait_for_timeout(350)
    chk(page.evaluate("() => App.S.view") == 'expiry', '소비기한 탭 → 소비기한 화면')
    chk(page.eval_on_selector_all('.nav .nitem.on', 'e => e.length') == 1 and '재고' in page.inner_text('.nav .nitem.on'),
        '소비기한 화면에서도 사이드바 [재고] 활성')
    page.screenshot(path=os.path.join(OUT, '1440_02_재고_소비기한탭.png'))
    page.click('.vtabs .vtab:nth-child(2)')
    page.wait_for_timeout(350)
    chk(page.evaluate("() => [App.S.view, App.S.q.stock].join('/')") == 'stock/fp', '완제품 탭 → stock/fp')
    chk(over(page) == 0, '재고 완제품 넘침 0', over(page))

    page.evaluate("() => App.go('qc','status')")
    page.wait_for_timeout(350)
    t = tabs()
    chk(len(t) == 2 and t[0].startswith('품질관리') and t[1] == 'LOT 역추적', '품질 · 역추적 탭 2개', t)
    page.click('.vtabs .vtab:nth-child(2)')
    page.wait_for_timeout(350)
    chk(page.evaluate("() => App.S.view") == 'track', 'LOT 역추적 탭 → 역추적 화면')

    page.evaluate("() => App.go('settle','recv')")
    page.wait_for_timeout(350)
    t = tabs()
    chk(len(t) == 0, '미수금 화면은 위 탭 없이 한 화면(v2.4)', t)
    page.evaluate("() => App.go('settle','pay')")
    page.wait_for_timeout(350)
    chk(page.evaluate("() => [App.S.view, App.S.q.settle].join('/')") == 'settle/pay', '미지급금 화면')
    page.evaluate("() => App.go('margin','item')")
    page.wait_for_timeout(350)
    t = tabs()
    chk(len(t) == 2 and t[0] == '마진 분석' and t[1] == '단가추이', '마진 · 단가 탭 2개', t)
    chk(over(page) == 0, '마진 화면 넘침 0', over(page))
    page.screenshot(path=os.path.join(OUT, '1440_03_정산_마진탭.png'))

    page.evaluate("() => App.go('manage','items')")
    page.wait_for_timeout(350)
    t = tabs()
    chk(len(t) == 0 and page.inner_text('#pageTitle') == '품목', '품목 화면은 사이드바가 나눈다(v2.4)', t)
    chk(over(page) == 0, '품목 화면 넘침 0', over(page))

    page.evaluate("() => App.go('excel','import')")
    page.wait_for_timeout(350)
    t = tabs()
    chk(len(t) == 4 and t[0] == '일괄입고' and t[1] == '내보내기' and t[2] == '변경이력' and t[3] == '설정', '설정 · 이력 탭 4개', t)
    chk('양식 받기' in page.inner_text('#page'), '일괄입고 탭에 [양식 받기]')
    chk('실무 양식 내려받기' not in page.inner_text('#page'), '내보내기 카드는 일괄입고 탭에서 빠짐')
    page.click('.vtabs .vtab:nth-child(2)')
    page.wait_for_timeout(350)
    chk('실무 양식 내려받기' in page.inner_text('#page'), '내보내기 탭에 실무 양식 내려받기')
    page.screenshot(path=os.path.join(OUT, '1440_04_엑셀_내보내기탭.png'))
    page.click('.vtabs .vtab:nth-child(3)')
    page.wait_for_timeout(350)
    chk(page.evaluate("() => [App.S.view, App.S.q.manage].join('/')") == 'manage/audit', '변경이력 탭 → manage/audit')
    chk('설정 · 이력' in page.inner_text('.nav .nitem.on'), '변경이력에서도 사이드바 [설정 · 이력] 활성')
    page.click('.vtabs .vtab:nth-child(4)')
    page.wait_for_timeout(350)
    chk(page.evaluate("() => App.S.view") == 'settings', '설정 탭 → 설정 화면')

    # ---------------- 안전장치 1 — 판매단가 0원
    print('-- 안전장치 1: 판매단가 0원 --')
    page.evaluate("() => App.go('input','out')")
    page.wait_for_timeout(300)
    page.evaluate("() => App.ACTS.outSheet(1)")
    page.wait_for_timeout(450)
    chk(page.query_selector('#outFree') is not None, '출고 시트에 [무상 / 샘플 출고]')
    page.fill('#outQty', '5')
    page.fill('#outPrice', '0')
    page.fill('#outPartner', '한마음식당')
    page.wait_for_timeout(200)
    info = page.inner_text('#outInfo')
    chk('저장이 막힙니다' in info, '단가 0원 안내 문구', info[:70].replace('\n', '|'))
    STATE['posts'].clear()
    page.click('[data-x="save"]')
    page.wait_for_timeout(600)
    chk(not posts('tx_apply'), '0원 판매 — 저장이 실제로 막힘(전송 0)', [p[1] for p in STATE['posts']])
    chk('판매단가가 0원' in toast(page), '0원 판매 — 막는 이유를 알려 줌', toast(page)[:60])
    chk(page.is_visible('.sheet'), '0원 판매 — 시트가 열린 채로 남는다')

    page.check('#outFree')
    page.wait_for_timeout(250)
    STATE['posts'].clear()
    page.click('[data-x="save"]')
    page.wait_for_timeout(500)
    chk(not posts('tx_apply') and '사유를 적어 주세요' in toast(page), '무상 체크만 하고 사유 없으면 막힘', toast(page)[:50])
    page.fill('#outFreeWhy', '거래처 샘플')
    page.wait_for_timeout(200)
    STATE['posts'].clear()
    page.click('[data-x="save"]')
    page.wait_for_timeout(900)
    ap = posts('tx_apply')
    body = json.loads(ap[-1][2]) if ap else {}
    chk(bool(ap) and body.get('p_unit_price') == 0 and body.get('p_amount') == 0, '무상/샘플 — 0원으로 저장', body)
    chk('[무상/샘플: 거래처 샘플]' in (body.get('p_note') or ''), '비고에 [무상/샘플: 사유] 기록', body.get('p_note'))
    chk(not posts('acc_reflect'), '무상/샘플 — 매출 전표를 만들지 않는다', [p[1] for p in STATE['posts']])

    # 판매인데 단가를 넣으면 그대로 저장(전표 자동)
    page.wait_for_timeout(400)
    page.evaluate("() => App.ACTS.outSheet(1)")
    page.wait_for_timeout(450)
    page.fill('#outQty', '5')
    page.fill('#outPrice', '16000')
    page.fill('#outPartner', '한마음식당')
    STATE['posts'].clear()
    page.click('[data-x="save"]')
    page.wait_for_timeout(900)
    ap = posts('tx_apply')
    body = json.loads(ap[-1][2]) if ap else {}
    chk(bool(ap) and body.get('p_unit_price') == 16000 and '[무상/샘플' not in (body.get('p_note') or ''), '정상 판매는 그대로 저장', body)
    chk(bool(posts('acc_reflect')), '정상 판매 — 매출 전표 반영 호출')

    # ---------------- 안전장치 3 — 생산완료 투입 로트 필수
    print('-- 안전장치 3: 생산완료 투입 로트 --')
    page.evaluate("() => App.go('input','prod')")
    page.wait_for_timeout(300)
    page.evaluate("() => App.ACTS.io('prod')")
    page.wait_for_timeout(500)
    chk(page.query_selector('#pdNoRaw') is not None, '생산완료에 [원료육 미사용] 체크박스')
    page.click('#pdProdBtn')
    page.wait_for_timeout(500)
    page.locator('.sheet').last.locator('.pick-row').first.click()
    page.wait_for_timeout(400)
    page.fill('#pdQty', '20')
    STATE['posts'].clear()
    page.click('[data-x="save"]')
    page.wait_for_timeout(600)
    chk(not posts('fp_tx_apply'), '투입 로트 없이 저장 — 막힘(전송 0)', [p[1] for p in STATE['posts']])
    chk('투입한 원료육' in toast(page), '투입 로트 없이 저장 — 이유 안내', toast(page)[:60])
    page.check('#pdNoRaw')
    page.wait_for_timeout(250)
    chk(page.is_visible('#pdNoRawWhy'), '미사용 체크 → 사유 칸 열림')
    page.fill('#pdNoRawWhy', '완제품 단순 재포장')
    STATE['posts'].clear()
    page.click('[data-x="save"]')
    page.wait_for_timeout(1000)
    ap = posts('fp_tx_apply')
    body = json.loads(ap[-1][2]) if ap else {}
    chk(bool(ap) and body.get('p_source') == 'prod' and body.get('p_type') == 'IN', '미사용 체크 — 생산완료 저장', body.get('p_source'))
    chk('[원료육 미사용' in (body.get('p_note') or ''), '비고에 [원료육 미사용: 사유]', (body.get('p_note') or '')[:80])
    for _ in range(3):
        page.keyboard.press('Escape'); page.wait_for_timeout(150)

    # 투입 로트를 넣으면 그대로 저장
    close_sheets(page)
    page.evaluate("() => App.go('input','prod')")
    page.wait_for_timeout(300)
    page.evaluate("() => App.ACTS.io('prod')")
    page.wait_for_timeout(800)
    page.click('#pdProdBtn')
    page.wait_for_timeout(500)
    page.locator('.sheet').last.locator('.pick-row').first.click()
    page.wait_for_timeout(400)
    page.fill('#pdQty', '20')
    page.fill('.pd-in [data-f="kg"]', '3')
    STATE['posts'].clear()
    page.click('[data-x="save"]')
    page.wait_for_timeout(1000)
    ap = posts('fp_tx_apply')
    chk(bool(ap) and '[원료육 미사용' not in (json.loads(ap[-1][2]).get('p_note') or ''), '투입 로트 있으면 그대로 저장')
    chk(bool(posts('tx_apply')), '투입 로트 — 원료육 차감 호출')

    # ---------------- 안전장치 2 — 정산·연결된 전표는 삭제 잠김
    print('-- 안전장치 2: 정산·연결 전표 잠금 --')
    page.evaluate("() => App.go('settle','voucher')")
    page.wait_for_timeout(400)
    locks = page.evaluate("""() => App.S.ACC.vouchers.map(v => {
      const lk = App.guard.voucherLock(v);
      return { id: v.id, t: v.t, locked: lk.locked, code: lk.code };
    })""")
    paid_lock = [x for x in locks if x['id'] == 120][0]
    link_lock = [x for x in locks if x['id'] == 130][0]
    free_lock = [x for x in locks if x['id'] == 131][0]
    chk(paid_lock['locked'] and paid_lock['code'] == 'paid', '정산 반영 전표(매출 120) 잠김', paid_lock)
    chk(link_lock['locked'] and link_lock['code'] == 'linked', '입고 연결 전표(매입 130) 잠김', link_lock)
    chk(not free_lock['locked'], '정산·연결 없는 전표(131)는 잠기지 않음', free_lock)
    table_txt = page.inner_text('#page')
    chk('정산됨' in table_txt and '연결됨' in table_txt, '전표 목록에 잠금 표시(정산됨·연결됨)')

    page.evaluate("() => App.ACTS.voucherSheet(120)")
    page.wait_for_timeout(450)
    st = last_text(page)
    chk('정산이 반영된 전표입니다' in st, '정산 전표 상세 — 잠금 안내', st[:80].replace('\n', '|'))
    chk(page.query_selector('.sheet [data-x="del"]') is None and '전표 삭제 잠김' in st, '정산 전표 — 삭제 버튼 잠김')
    forfeit = page.evaluate("""() => {
      const v = App.S.ACC.vouchers.filter(x => x.id === 120)[0];
      return App.guard.voucherLock(v).why;
    }""")
    chk('정산' in forfeit and ('취소' in forfeit), '왜 잠겼는지·어떻게 푸는지 안내', forfeit[:80])
    close_sheets(page)

    page.evaluate("() => App.ACTS.voucherSheet(130)")
    page.wait_for_timeout(450)
    st = last_text(page)
    chk('입고가 연결된 전표입니다' in st, '연결 전표 상세 — 잠금 안내', st[:80].replace('\n', '|'))
    chk('연결 해제' in st, '연결 전표 — [연결 해제]로 먼저 푸는 길을 알려 줌')
    close_sheets(page)

    page.evaluate("() => App.ACTS.voucherSheet(131)")
    page.wait_for_timeout(450)
    st = last_text(page)
    chk(page.query_selector('.sheet [data-x="del"]') is not None and '전표 삭제 잠김' not in st, '잠기지 않은 전표는 삭제 버튼 그대로')
    close_sheets(page)

    # 입출고 원본 잠금 헬퍼 — [[VL:]] 걸린 입고 줄
    ent = page.evaluate("""() => {
      const e = App.S.ST.logs.filter(x => x.dbid === 15)[0];
      const lk = App.guard.entryLock({ note: e.note, srcId: 0 });
      return { locked: lk.locked, why: lk.why };
    }""")
    chk(ent['locked'] and '연결' in ent['why'], '연결된 입고 줄도 잠금 판정', ent)

    # ---------------- 금지어
    body_txt = page.inner_text('body')
    bad = {w: body_txt.count(w) for w in ('줄돈', '받을돈', '받을 돈', '줄 돈')}
    chk(sum(bad.values()) == 0, '금지어 0', bad)
    page.evaluate("() => App.go('dash','')")
    page.wait_for_timeout(500)
    page.screenshot(path=os.path.join(OUT, '1440_05_대시보드_최종.png'))


def mobile_pass(b):
    print('== 폰 390x844 =========================================')
    page = new_page(b, 390, 844, mobile=True)
    chk(page.is_visible('#tabbar'), '폰 하단 탭바')
    labels = page.eval_on_selector_all('#tabbar button span', 'els => els.map(e => e.innerText.trim())')
    chk(labels == ['대시보드', '재고', '입출고', '회계', '더보기'], '폰 하단 탭 5개 이름', labels)
    page.click('#tabbar button:nth-child(2)')
    page.wait_for_timeout(400)
    chk(page.evaluate("() => App.S.view") == 'stock', '하단 [재고] → 재고 화면')
    t = page.eval_on_selector_all('.vtabs .vtab', 'els => els.map(e => e.innerText.trim())')
    chk(len(t) == 4, '폰에도 재고 위 탭 4개', t)
    chk(over(page) == 0, '폰 재고 넘침 0', over(page))
    page.screenshot(path=os.path.join(OUT, '390_01_재고_탭.png'))
    page.click('#tabbar button:nth-child(5)')
    page.wait_for_timeout(400)
    chk(page.evaluate("() => App.S.view") == 'more', '하단 [더보기] → 더보기')
    mtxt = page.inner_text('#page')
    chk('품질관리' in mtxt and '설정 · 이력' in mtxt and '바로 가기' in mtxt, '더보기 = 나머지 화면 + 바로 가기')
    chk(over(page) == 0, '폰 더보기 넘침 0', over(page))
    page.screenshot(path=os.path.join(OUT, '390_02_더보기.png'))
    page.evaluate("() => App.go('settle','voucher')")
    page.wait_for_timeout(400)
    chk(over(page) == 0, '폰 정산 · 마진 넘침 0', over(page))
    page.evaluate("() => App.go('input','out')")
    page.wait_for_timeout(300)
    page.evaluate("() => App.ACTS.outSheet(1)")
    page.wait_for_timeout(500)
    w = page.evaluate("() => { const s = document.querySelector('.sheet'); return s ? [Math.round(s.getBoundingClientRect().width), window.innerWidth] : null; }")
    chk(w and w[0] <= w[1] + 1, '폰 출고 시트가 화면 안', w)
    chk(page.query_selector('#outFree') is not None, '폰 출고 시트에 [무상 / 샘플 출고]')
    chk(over(page) == 0, '폰 출고 시트 넘침 0', over(page))
    page.screenshot(path=os.path.join(OUT, '390_03_출고시트_무상샘플.png'))
    page.keyboard.press('Escape')
    page.wait_for_timeout(300)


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
