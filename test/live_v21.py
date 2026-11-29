# -*- coding: utf-8 -*-
"""v2.1 실서버 화면 확인 — 읽기 전용(저장·수정·삭제를 누르지 않는다).

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/live_v21.py [URL]
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261130_1'
OUT = '/workspace/downloads/erp-v2-1-실서버'
os.makedirs(OUT, exist_ok=True)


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
    page.wait_for_timeout(700)


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={'width': 1440, 'height': 900})
        p.goto(URL, wait_until='domcontentloaded')
        p.wait_for_timeout(700)
        login(p)
        info = p.evaluate("""() => ({
          lots: App.S.ST.lots.length, logs: App.S.ST.logs.length,
          vouchers: App.S.ACC.vouchers.length, payments: App.S.ACC.payments.length,
          priceRows: (App.priceRows||function(){return []})().length,
          expiryRows: (App.expiryRows||function(){return []})().length,
          qcMode: App.QC.mode, qcRows: App.QC.rows.length,
          uninspected: App.QC.summary().uninspected,
          uninspectedRecent: App.QC.summary().uninspectedRecent,
          stmtVoucher: (App.S.ACC.vouchers.filter(v=>v.t==='sale'&&v.src)[0]||{}).id || null
        })""")
        print('LIVE', info)
        for g, a, name in [('dash', '', '대시보드'), ('price', '', '단가추이'), ('expiry', 'all', '소비기한'),
                           ('qc', 'status', '품질현황'), ('qc', 'inspect', '입고검수'), ('qc', 'temp', '온도기록'),
                           ('settle', 'recv', '미수금'), ('settle', 'voucher', '매입매출'), ('stock', 'raw', '원료육재고')]:
            p.evaluate("([g,a]) => App.go(g,a)", [g, a])
            p.wait_for_timeout(600)
            p.screenshot(path=os.path.join(OUT, '1440_%s.png' % name))

        if info['priceRows']:
            p.evaluate("() => App.go('price','')")
            p.wait_for_timeout(400)
            p.evaluate("() => App.ACTS.priceOpen(App.priceRows()[0].n)")
            p.wait_for_timeout(500)
            p.screenshot(path=os.path.join(OUT, '1440_단가그래프.png'))
            p.keyboard.press('Escape')
            p.wait_for_timeout(300)

        if info['stmtVoucher']:
            p.evaluate("(id) => App.openStatement(App.S.ACC.vouchers.find(v => v.id === id))", info['stmtVoucher'])
            p.wait_for_timeout(700)
            p.screenshot(path=os.path.join(OUT, '1440_거래명세표.png'))
            html = p.evaluate("""(id) => {
              let html=''; const real = window.open;
              window.open = () => ({ document:{open(){},write(s){html=s},close(){}}, focus(){}, print(){}, close(){} });
              App.stmt.print(App.stmt.data(App.S.ACC.vouchers.find(v => v.id === id)));
              window.open = real; return html;
            }""", info['stmtVoucher'])
            p.keyboard.press('Escape')
            p.wait_for_timeout(300)
            if html:
                pp = b.new_page(viewport={'width': 1080, 'height': 1450})
                pp.set_content(html)
                pp.wait_for_timeout(800)
                pp.screenshot(path=os.path.join(OUT, '1440_거래명세표_A4.png'), full_page=True)
                pp.close()

        first = p.evaluate("() => (App.aging('sale')[0] || {}).partner || (App.aging('purchase')[0] || {}).partner || ''")
        if first:
            tab = 'recv' if p.evaluate("() => App.aging('sale').length > 0") else 'pay'
            p.evaluate("(t) => App.go('settle', t)", tab)
            p.wait_for_timeout(500)
            p.evaluate("(x) => App.ACTS.partnerSettle(x)", first)
            p.wait_for_timeout(600)
            p.screenshot(path=os.path.join(OUT, '1440_분할정산.png'))
            p.keyboard.press('Escape')

        m = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        m.goto(URL, wait_until='domcontentloaded')
        m.wait_for_timeout(700)
        login(m)
        for g, a, name in [('qc', 'status', '품질현황'), ('price', '', '단가추이'), ('expiry', 'all', '소비기한')]:
            m.evaluate("([g,a]) => App.go(g,a)", [g, a])
            m.wait_for_timeout(600)
            m.screenshot(path=os.path.join(OUT, '390_%s.png' % name))
        m.close()
        b.close()
    print('saved', OUT)


if __name__ == '__main__':
    main()
