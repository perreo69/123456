# -*- coding: utf-8 -*-
"""v3.5 폰 390 화면 캡처 — 로컬 또는 실서버.

  python3 test/v35_shot.py <URL> <outdir>
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8899/index.html'
OUT = sys.argv[2] if len(sys.argv) > 2 else '/workspace/work/shots-v35'
os.makedirs(OUT, exist_ok=True)
errs = []


def ready(page):
    for _ in range(90):
        if page.evaluate("() => (window.App && App.S.booted) ? App.S.ST.lots.length : 0") > 0:
            break
        page.wait_for_timeout(400)
    page.wait_for_timeout(1600)


def shot(pg, name, full=False):
    pg.screenshot(path=os.path.join(OUT, name + '.png'), full_page=full)
    print('  캡처', name)


with sync_playwright() as p:
    b = p.chromium.launch(args=['--no-sandbox'])
    pg = b.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    pg.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
    pg.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
    pg.goto(URL, wait_until='domcontentloaded')
    pg.wait_for_timeout(700)
    pg.fill('#liEmail', 'perreo@nate.com')
    pg.fill('#liPw', '123546')
    pg.fill('#liPw', '123456')
    pg.click('#btnLogin')
    pg.wait_for_selector('#appView:not(.hidden)', timeout=90000)
    ready(pg)

    pg.click(".tabbar button[data-go='dash']")
    pg.wait_for_timeout(1500)
    shot(pg, 'm_01_오늘현황')
    shot(pg, 'm_01_오늘현황_full', True)

    pg.click(".tabbar button[data-go='stock']")
    pg.wait_for_timeout(1500)
    shot(pg, 'm_02_재고목록')
    shot(pg, 'm_02_재고목록_full', True)
    pg.click('.ws .ilist .it')
    pg.wait_for_timeout(1200)
    shot(pg, 'm_03_재고상세')
    shot(pg, 'm_03_재고상세_full', True)
    pg.evaluate("() => { var d=document.querySelector('.ws .doc'); if(d){d.scrollTop=0;} window.scrollTo(0,0); }")
    pg.wait_for_timeout(300)
    # 상세 아래쪽(FIFO · 로트 카드 · 타임라인)
    pg.evaluate("() => window.scrollTo(0, 780)")
    pg.wait_for_timeout(500)
    shot(pg, 'm_03_재고상세_b')
    pg.evaluate("() => window.scrollTo(0, 1500)")
    pg.wait_for_timeout(500)
    shot(pg, 'm_03_재고상세_c')
    pg.click('.ws .doc .mback')
    pg.wait_for_timeout(700)

    pg.click(".tabbar button[data-go='history']")
    pg.wait_for_timeout(1500)
    shot(pg, 'm_04_입출고')
    shot(pg, 'm_04_입출고_full', True)
    # 행 하나 눌러 상세 시트
    pg.click('.mhist .mrow')
    pg.wait_for_timeout(900)
    shot(pg, 'm_04b_입출고_상세시트')
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(600)

    pg.evaluate("() => App.go('manage', 'items')")
    pg.wait_for_timeout(1400)
    shot(pg, 'm_05_품목')
    shot(pg, 'm_05_품목_full', True)
    pg.evaluate("() => App.go('manage', 'partners')")
    pg.wait_for_timeout(1200)
    shot(pg, 'm_05b_거래처')

    print('  오류', len(errs), errs[:4])
    print('  넘침', pg.evaluate("() => document.documentElement.scrollWidth - window.innerWidth"))
    b.close()
