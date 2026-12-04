# -*- coding: utf-8 -*-
"""v3.5 PC 1440 캡처 (읽기 전용).

  python3 test/v35_pcshot.py <URL> <outdir>
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8899/index.html'
OUT = sys.argv[2] if len(sys.argv) > 2 else '/workspace/work/shots-v35pc'
os.makedirs(OUT, exist_ok=True)

with sync_playwright() as p:
    b = p.chromium.launch(args=['--no-sandbox'])
    pg = b.new_page(viewport={'width': 1440, 'height': 900})
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.goto(URL, wait_until='domcontentloaded')
    pg.wait_for_timeout(700)
    pg.fill('#liEmail', 'perreo@nate.com')
    pg.fill('#liPw', '123456')
    pg.click('#btnLogin')
    pg.wait_for_selector('#appView:not(.hidden)', timeout=90000)
    for _ in range(90):
        if pg.evaluate("() => (window.App && App.S.booted) ? App.S.ST.lots.length : 0") > 0:
            break
        pg.wait_for_timeout(400)
    pg.wait_for_timeout(1600)
    pg.click(".titem[data-top='stock']")
    pg.wait_for_timeout(1400)
    pg.click('.ws .ilist .it')
    pg.wait_for_timeout(1000)
    pg.screenshot(path=os.path.join(OUT, 'pc_01_재고.png'))
    pg.click(".titem[data-top='history']")
    pg.wait_for_timeout(1300)
    pg.screenshot(path=os.path.join(OUT, 'pc_02_입출고.png'))
    pg.click(".titem[data-top='dash']")
    pg.wait_for_timeout(1400)
    pg.screenshot(path=os.path.join(OUT, 'pc_03_오늘현황.png'))
    print('캡처 완료', OUT, '오류', len(errs))
    b.close()
