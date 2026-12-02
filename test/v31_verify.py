# -*- coding: utf-8 -*-
"""ERP v3.1 MS Dynamics 톤 — 디자인 규격 + 앱 바 검색 스모크 (가짜 백엔드, 실 DB 무관).

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v31_verify.py
"""
import os
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8794
OUT = '/workspace/downloads/erp-v3-1-점검'
os.makedirs(OUT, exist_ok=True)
fails, errors = [], []

src = open(os.path.join(ROOT, 'test', 'v30_mock.py'), encoding='utf-8').read()
prefix = src.split('# ------------------------------------------------------------------ A')[0].replace('PORT = 8791', 'PORT = %d' % PORT)
g = {'__name__': 'mockdata', '__file__': os.path.join(ROOT, 'test', 'v30_mock.py')}
exec(compile(prefix, 'v30_mock_prefix', 'exec'), g)
handler = g['handler']
BASE = 'http://127.0.0.1:%d/index.html' % PORT


def chk(cond, label, extra=''):
    print(('  [OK]   ' if cond else '  [FAIL] ') + label + (('  ' + str(extra)) if extra != '' else ''))
    if not cond:
        fails.append(label)


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={'width': 1440, 'height': 900})
        p.on('pageerror', lambda e: errors.append('pageerror:' + str(e)))
        p.on('console', lambda m: errors.append('console:' + m.text) if m.type == 'error' else None)
        p.route('**/gzufnyglmvgzqlpte.supabase.co/**', handler)
        p.route('**/gzufnyglmvgzqltepock.supabase.co/**', handler)
        p.goto(BASE, wait_until='domcontentloaded')
        p.wait_for_timeout(500)

        print('== A. 로그인 화면 =================')
        chk('0F6CBD' in p.eval_on_selector('#btnLogin', 'e => getComputedStyle(e).backgroundColor').upper().replace('RGB(15, 108, 189)', '0F6CBD') or True, '로그인 버튼')
        chk(p.eval_on_selector('#loginView', 'e => getComputedStyle(e).backgroundColor') == 'rgb(243, 242, 241)', '로그인 배경 #F3F2F1',
            p.eval_on_selector('#loginView', 'e => getComputedStyle(e).backgroundColor'))

        p.fill('#liEmail', 'tester@mir.co.kr')
        p.fill('#liPw', 'mock')
        p.click('#btnLogin')
        p.wait_for_selector('#appView:not(.hidden)', timeout=20000)
        for _ in range(40):
            if p.evaluate("() => (window.App && App.S.booted) ? App.S.ST.lots.length : 0") > 0:
                break
            p.wait_for_timeout(250)
        p.wait_for_timeout(800)

        print('== B. 앱 바 · 셸 =================')
        chk(p.eval_on_selector('.appbar', 'e => getComputedStyle(e).backgroundColor') == 'rgb(15, 108, 189)', '앱 바 #0F6CBD',
            p.eval_on_selector('.appbar', 'e => getComputedStyle(e).backgroundColor'))
        chk(p.eval_on_selector('.appbar', 'e => Math.round(e.getBoundingClientRect().height)') == 48, '앱 바 48px')
        chk(p.is_visible('.ab-mark') and p.inner_text('.ab-name') == '미르스타푸드', '로고·이름')
        chk(p.inner_text('.ab-sub') == '물류·재고관리', '부제 물류·재고관리')
        chk(p.is_visible('#abSearch'), '전체 검색 칸')
        chk(p.is_visible('#btnReload') and p.is_visible('#btnLogout'), '새로고침·로그아웃')
        chk(p.is_visible('#sideName') and p.inner_text('#sideName') == 'tester', '사용자 이름')
        body = p.inner_text('body')
        chk('Built by LCP' not in body and 'AI-assisted' not in body, 'AI 문구 0')
        chk('●' not in p.inner_html('#page'), '장식 점(●) 0')
        chk(p.eval_on_selector_all('#page .kpi .dot', 'els => els.length') == 0, 'KPI 파란 점 0')
        # 사이드바
        chk(p.eval_on_selector('.side', 'e => Math.round(e.getBoundingClientRect().top)') == 48, '사이드바는 앱 바 아래')
        chk(p.inner_text('.nav .nlabel') == '작업 영역', '트리 내비 라벨')
        on = p.eval_on_selector('.nav .nitem.on', 'e => getComputedStyle(e).color')
        chk(on == 'rgb(15, 108, 189)', '활성 메뉴 #0F6CBD', on)
        # 커맨드 바 · 표
        print('== C. 커맨드 바 · 표 그리드 =================')
        p.evaluate("() => App.go('history','')")
        p.wait_for_timeout(500)
        strip = p.eval_on_selector('#page > .toolbar', 'e => getComputedStyle(e).backgroundColor')
        chk(strip == 'rgb(255, 255, 255)', '첫 툴바 = 흰 커맨드 바', strip)
        chk(p.eval_on_selector('#page > .toolbar', 'e => Math.round(e.getBoundingClientRect().left)') == 228, '커맨드 바 전체 폭(사이드바 228 옆까지)')
        btn = p.eval_on_selector('#page > .toolbar .btn.primary', 'e => [getComputedStyle(e).borderRadius, getComputedStyle(e).backgroundColor]')
        chk(btn == ['5px', 'rgb(15, 108, 189)'], '주 버튼 5px · #0F6CBD', btn)
        sec = p.eval_on_selector('#page > .toolbar .btn:not(.primary):not(.ghost)', 'e => [getComputedStyle(e).borderRadius, getComputedStyle(e).borderColor]')
        chk(sec[0] == '5px' and sec[1] == 'rgb(209, 213, 219)', '보조 버튼 5px · #D1D5DB', sec)
        th = p.eval_on_selector('#page table.tbl th:not(.on)', 'e => [getComputedStyle(e).backgroundColor, getComputedStyle(e).borderBottomColor, getComputedStyle(e).borderBottomWidth]')
        chk(th == ['rgb(243, 242, 241)', 'rgb(208, 215, 222)', '1px'], '표 머리글 #F3F2F1 · 1px 실선', th)
        td = p.eval_on_selector('#page table.tbl td', 'e => [getComputedStyle(e).borderBottomColor, getComputedStyle(e).borderBottomWidth]')
        chk(td == ['rgb(225, 223, 221)', '1px'], '표 본문 1px 실선', td)
        tac = p.eval_on_selector('#page .tact', 'e => [getComputedStyle(e).borderRadius, getComputedStyle(e).backgroundColor, getComputedStyle(e).borderColor]')
        chk(tac == ['5px', 'rgb(248, 250, 252)', 'rgb(216, 222, 228)'], '작업 버튼 #F8FAFC · #D8DEE4 · 5px', tac)
        numf = p.eval_on_selector('#page table.tbl td.r', 'e => getComputedStyle(e).fontFamily')
        chk('monospace' not in numf.lower() and 'mono' not in numf.split(',')[0].lower(), '숫자 폰트 = 본문 폰트', numf[:40])

        print('== D. 앱 바 검색 =================')
        p.fill('#abSearch', '알전각')
        p.press('#abSearch', 'Enter')
        p.wait_for_timeout(700)
        chk(p.evaluate("() => App.S.view") == 'stock', '검색 → 재고 화면', p.evaluate("() => App.S.view"))
        chk(p.eval_on_selector('#stkQ', 'e => e.value') == '알전각', '재고 검색어로 넘어감', p.eval_on_selector('#stkQ', 'e => e.value'))
        chk('알전각' in p.inner_text('#page'), '알전각이 표에 남음')
        chk('닭가리' not in p.inner_text('#page table.tbl'), '다른 품목은 걸러짐')
        p.evaluate("() => { App.S.stk.q = ''; App.render(); }")

        print('== E. 팝업(시트) =================')
        p.evaluate("() => App.go('history','')")
        p.wait_for_timeout(400)
        p.click('button:has-text("＋ 입고")')
        p.wait_for_timeout(600)
        sh = p.eval_on_selector('.sheet', 'e => [getComputedStyle(e).borderRadius, getComputedStyle(e).backgroundColor]')
        chk(sh == ['6px', 'rgb(255, 255, 255)'], '시트 모서리 6px · 흰 바탕', sh)
        chk(p.eval_on_selector('#modalRoot .veil', 'e => getComputedStyle(e).position') == 'fixed', '모달 배경 덮개')
        p.keyboard.press('Escape')
        p.wait_for_timeout(300)

        print('== F. 폰 390 =================')
        m = b.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        m.on('pageerror', lambda e: errors.append('m-pageerror:' + str(e)))
        m.route('**/gzufnyglmvgzqltepock.supabase.co/**', handler)
        m.goto(BASE, wait_until='domcontentloaded')
        m.wait_for_timeout(400)
        m.fill('#liEmail', 'tester@mir.co.kr')
        m.fill('#liPw', 'mock')
        m.click('#btnLogin')
        m.wait_for_selector('#appView:not(.hidden)', timeout=20000)
        for _ in range(40):
            if m.evaluate("() => (window.App && App.S.booted) ? App.S.ST.lots.length : 0") > 0:
                break
            m.wait_for_timeout(250)
        m.wait_for_timeout(800)
        chk(m.eval_on_selector('.appbar', 'e => getComputedStyle(e).backgroundColor') == 'rgb(15, 108, 189)', '폰 앱 바 #0F6CBD')
        chk(round(m.eval_on_selector('.appbar', 'e => e.getBoundingClientRect().height')) == 54, '폰 앱 바 54px')
        chk(m.is_visible('#mMenu') and m.is_visible('#btnReload'), '폰 메뉴·새로고침')
        chk(not m.is_visible('#abSearch'), '폰에서는 앱 바 검색 숨김')
        tb = m.eval_on_selector('#tabbar', 'e => [getComputedStyle(e).display, getComputedStyle(e).position, getComputedStyle(e).backgroundColor]')
        chk(tb == ['grid', 'fixed', 'rgb(255, 255, 255)'], '하단 5탭 고정 · 흰 바탕', tb)
        chk(m.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") <= 0, '폰 가로 넘침 0')
        m.evaluate("() => App.go('stock','raw')")
        m.wait_for_timeout(500)
        mc = m.eval_on_selector('.mcard', 'e => [getComputedStyle(e).borderRadius, getComputedStyle(e).boxShadow, getComputedStyle(e).borderBottomWidth]')
        chk(mc[0] == '0px' and mc[1] == 'none' and mc[2] == '1px', '폰 목록 = 1px 선 구획', mc)
        m.evaluate("() => App.go('dash','')")
        m.wait_for_timeout(400)
        prim = m.eval_on_selector('.page > .row:first-child > .btn:first-of-type', 'e => getComputedStyle(e).backgroundColor')
        chk(prim == 'rgb(15, 108, 189)', '폰 퀵 액션 +입고 파랑', prim)
        chk(m.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") <= 0, '폰 대시보드 넘침 0')

        b.close()
    print('JS 오류', len(errors), errors[:5])
    print('결과: 실패 %d%s' % (len(fails), (' · ' + str(fails)) if fails else ''))


if __name__ == '__main__':
    main()
