# -*- coding: utf-8 -*-
"""v2.2 실서버 화면 확인 — 읽기 전용(저장·수정·삭제를 누르지 않는다).

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/live_v22.py [URL]
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261130_4'
OUT = '/workspace/downloads/erp-v2-2-실서버'
os.makedirs(OUT, exist_ok=True)
errs = []


def login(page):
    page.fill('#liEmail', 'perreo@nate.com')
    page.fill('#liPw', '123456')
    page.click('#btnLogin')
    page.wait_for_selector('#appView:not(.hidden)', timeout=45000)
    for _ in range(60):
        if page.evaluate("() => (window.App && App.S.booted) ? App.S.ST.lots.length : 0") > 0:
            break
        page.wait_for_timeout(400)
    for _ in range(30):
        if page.evaluate("() => !!(window.App && App.QC && App.QC.ready)"):
            break
        page.wait_for_timeout(300)
    page.wait_for_timeout(800)


def shot(page, name):
    path = os.path.join(OUT, name + '.png')
    page.screenshot(path=path)
    print('  캡처', path)


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--no-sandbox'])
        p = b.new_page(viewport={'width': 1440, 'height': 900})
        p.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
        p.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
        p.goto(URL, wait_until='domcontentloaded')
        p.wait_for_timeout(900)
        login(p)
        info = p.evaluate("""() => ({
          lots: App.S.ST.lots.length, logs: App.S.ST.logs.length,
          vouchers: App.S.ACC.vouchers.length, payments: App.S.ACC.payments.length,
          openPurchase: (App.v22 ? App.v22.purchaseOpen().length : null),
          openPurchaseAmt: (App.v22 ? App.v22.purchaseOpen().reduce((a,x)=>a+x.left,0) : null),
          linkedMeat: App.S.ST.logs.filter(e => App.v22 && App.v22.parseVL(e.note)).length,
          v22: !!App.v22, ver: (document.querySelector('script[src*="ui-v22"]')||{}).src || ''
        })""")
        print('LIVE', info)

        p.evaluate("() => App.go('dash','')"); p.wait_for_timeout(700); shot(p, '1440_01_대시보드')
        p.evaluate("() => App.go('stock','raw')"); p.wait_for_timeout(800); shot(p, '1440_02_원료육재고')
        p.evaluate("() => App.go('excel','')"); p.wait_for_timeout(700); shot(p, '1440_03_엑셀_양식과_내보내기')
        p.evaluate("() => App.go('settle','voucher')"); p.wait_for_timeout(800); shot(p, '1440_04_매입매출_전표입력버튼')

        # 값 필터 팝업(읽기만)
        th = p.query_selector('th[data-fil]')
        if th:
            th.click(button='right'); p.wait_for_timeout(500)
            shot(p, '1440_05_머리글_값필터')
            p.keyboard.press('Escape'); p.wait_for_timeout(200)
            p.evaluate("() => { const f=document.querySelector('.filt-pop'); if(f) f.remove(); }")

        # 전표 상세 — 연결 블록 (닫기만)
        vid = p.evaluate("() => { const v=App.S.ACC.vouchers.filter(x=>x.t==='purchase'); return v.length? v[v.length-1].id : null; }")
        if vid:
            p.evaluate("(id) => App.ACTS.voucherSheet(id)", vid)
            p.wait_for_timeout(600)
            shot(p, '1440_06_전표상세_연결블록')
            p.keyboard.press('Escape'); p.wait_for_timeout(300)

        # 확인창 — 열고 취소(아무 것도 바꾸지 않는다)
        p.evaluate("() => App.confirmBox('확인창 동작 확인 — 취소를 누르면 닫힙니다.', '확인', function(){})")
        p.wait_for_timeout(400)
        shot(p, '1440_07_확인창')
        p.click('.sheet [data-x="no"]'); p.wait_for_timeout(300)
        print('  확인창 닫힘:', not p.evaluate("() => !!document.querySelector('.sheet')"))

        # 입고 시트 — 전표 연결 칸 (닫기만)
        p.evaluate("() => App.go('input','in')"); p.wait_for_timeout(400)
        p.evaluate("() => App.ACTS.io('in')"); p.wait_for_timeout(700)
        shot(p, '1440_08_입고시트_전표연결')
        p.keyboard.press('Escape'); p.wait_for_timeout(300)

        # 폰
        m = b.new_page(viewport={'width': 390, 'height': 844})
        m.on('pageerror', lambda e: errs.append('m-pageerror:' + str(e)))
        m.goto(URL, wait_until='domcontentloaded'); m.wait_for_timeout(800)
        login(m)
        m.evaluate("() => App.go('stock','raw')"); m.wait_for_timeout(800)
        m.screenshot(path=os.path.join(OUT, '390_01_재고_정렬칩.png'))
        wide = m.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        print('  390 넘침', wide)
        m.evaluate("() => App.go('excel','')"); m.wait_for_timeout(700)
        m.screenshot(path=os.path.join(OUT, '390_02_엑셀화면.png'))
        m.evaluate("() => App.go('input','in')"); m.wait_for_timeout(400)
        m.evaluate("() => App.ACTS.io('in')"); m.wait_for_timeout(700)
        m.screenshot(path=os.path.join(OUT, '390_03_입고시트.png'))
        print('  390 엑셀 넘침', m.evaluate("() => document.documentElement.scrollWidth - window.innerWidth"))
        b.close()
    print('오류', len(errs), errs[:5])


if __name__ == '__main__':
    main()
