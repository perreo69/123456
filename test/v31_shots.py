# -*- coding: utf-8 -*-
"""v3.1 MS Dynamics 톤 — 로컬 모의 백엔드 화면 촬영(실 DB 무관).

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v31_shots.py
"""
import os
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8793
OUT = '/workspace/downloads/erp-v3-1-점검'
os.makedirs(OUT, exist_ok=True)
errors = []

# v30 모의 자료·핸들러를 그대로 쓴다(테스트 실행부 앞까지만)
src = open(os.path.join(ROOT, 'test', 'v30_mock.py'), encoding='utf-8').read()
prefix = src.split('# ------------------------------------------------------------------ A')[0]
prefix = prefix.replace("PORT = 8791", "PORT = %d" % PORT)
g = {'__name__': 'mockdata', '__file__': os.path.join(ROOT, 'test', 'v30_mock.py'), 'OUT': OUT}
exec(compile(prefix, 'v30_mock_prefix', 'exec'), g)
handler = g['handler']
BASE = 'http://127.0.0.1:%d/index.html' % PORT


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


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
    page = b.new_page(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                      device_scale_factor=1)
    page.on('pageerror', lambda e: errors.append('pageerror:' + str(e)))
    page.on('console', lambda m: errors.append('console:' + m.text) if m.type == 'error' else None)
    page.route('**/gzufnyglmvgzqltepock.supabase.co/**', handler)
    page.goto(BASE, wait_until='domcontentloaded')
    page.wait_for_timeout(400)
    login(page)
    return page


def shot(page, name):
    path = os.path.join(OUT, name + '.png')
    page.screenshot(path=path)
    print('  ', path)


def over(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def main():
    serve()
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = new_page(b, 1440, 900)
        print('PC 넘침', over(p))
        shot(p, 'pc_01_대시보드')
        steps = [('history', '', 'pc_02_입출고'), ('stock', 'all', 'pc_03_재고_전체'),
                 ('stock', 'raw', 'pc_03b_재고_원료육'), ('stock', 'fg', 'pc_03c_재고_완제품'),
                 ('manage', 'items', 'pc_04_품목'), ('manage', 'partners', 'pc_05_거래처'),
                 ('settings', '', 'pc_06_설정'), ('manage', 'audit', 'pc_07_변경이력'),
                 ('expiry', 'all', 'pc_08_소비기한'), ('excel', '', 'pc_09_엑셀')]
        for v, q, name in steps:
            p.evaluate("([v,q]) => App.go(v,q)", [v, q])
            p.wait_for_timeout(550)
            print('  넘침', name, over(p))
            shot(p, name)
        # 입력 팝업
        p.evaluate("() => App.go('history','')")
        p.wait_for_timeout(400)
        p.click('button:has-text("＋ 입고")')
        p.wait_for_timeout(600)
        shot(p, 'pc_10_입고팝업')
        p.keyboard.press('Escape')
        p.wait_for_timeout(300)
        p.click('button:has-text("＋ 출고")')
        p.wait_for_timeout(600)
        shot(p, 'pc_11_출고팝업')
        p.keyboard.press('Escape')
        p.wait_for_timeout(300)
        p.click('button:has-text("＋ 해동 · 이동")')
        p.wait_for_timeout(600)
        shot(p, 'pc_12_이동팝업')
        p.keyboard.press('Escape')
        p.wait_for_timeout(300)

        m = new_page(b, 390, 844, mobile=True)
        print('MO 넘침', over(m))
        shot(m, 'm_01_대시보드')
        for v, q, name in [('stock', 'raw', 'm_02_재고'), ('history', '', 'm_03_입출고'),
                           ('manage', 'items', 'm_04_품목'), ('manage', 'partners', 'm_05_거래처'),
                           ('more', '', 'm_06_더보기'), ('settings', '', 'm_07_설정')]:
            m.evaluate("([v,q]) => App.go(v,q)", [v, q])
            m.wait_for_timeout(500)
            print('  넘침', name, over(m))
            shot(m, name)
        m.evaluate("() => App.go('history','')")
        m.wait_for_timeout(400)
        m.click('button:has-text("＋ 입고")')
        m.wait_for_timeout(700)
        shot(m, 'm_08_입고시트')
        m.keyboard.press('Escape')
        m.wait_for_timeout(300)
        # 서랍
        m.click('#mMenu')
        m.wait_for_timeout(400)
        shot(m, 'm_09_서랍')
        m.mouse.click(370, 420)
        m.wait_for_timeout(400)
        # 앱 바 검색
        m.evaluate("() => App.go('dash','')")
        m.wait_for_timeout(300)
        m.set_viewport_size({'width': 390, 'height': 844})
        # 로그인 화면
        lg = b.new_page(viewport={'width': 1440, 'height': 900})
        lg.route('**/gzufnyglmvgzqltepock.supabase.co/**', handler)
        lg.goto(BASE, wait_until='domcontentloaded')
        lg.wait_for_timeout(900)
        shot(lg, 'pc_11_로그인')
        lg.set_viewport_size({'width': 390, 'height': 844})
        lg.wait_for_timeout(300)
        shot(lg, 'm_10_로그인')
        # 1280 확인
        p.set_viewport_size({'width': 1280, 'height': 720})
        p.evaluate("() => App.go('stock','raw')")
        p.wait_for_timeout(500)
        print('  1280 넘침', over(p))
        shot(p, 'pc_12_1280_재고')
        b.close()
    print('JS 오류', len(errors), errors[:6])


if __name__ == '__main__':
    main()
