# -*- coding: utf-8 -*-
"""v2.1 화면 캡처 — 가짜 백엔드로 PC 1440·1920 / 폰 390 의 새 화면을 찍는다."""
import os
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v21_mock as M
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = '/workspace/downloads/erp-v2-1-화면'
os.makedirs(OUT, exist_ok=True)
PORT = 8791


def main():
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), partial(M.Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = 'http://127.0.0.1:%d/index.html' % PORT
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for w, h in ((1440, 900), (1920, 1080)):
            M.STATE['qc'] = []
            M.STATE['qc_seq'] = 0
            p = b.new_page(viewport={'width': w, 'height': h})
            p.route('**/gzufnyglmvgzqltepock.supabase.co/**', M.handler)
            p.goto(base, wait_until='domcontentloaded')
            p.wait_for_timeout(400)
            M.login(p)
            tag = '%d' % w
            for g, a, name in [('price', '', '단가추이'), ('expiry', 'all', '소비기한'), ('qc', 'status', '품질현황'),
                               ('qc', 'inspect', '입고검수'), ('qc', 'temp', '온도기록'), ('qc', 'rule', '관리기준'),
                               ('settle', 'recv', '미수금'), ('settle', 'voucher', '매입매출')]:
                p.evaluate("([g,a]) => App.go(g,a)", [g, a])
                p.wait_for_timeout(400)
                p.screenshot(path=os.path.join(OUT, '%s_%s_%s.png' % (tag, name, g)))

            # 단가 그래프
            p.evaluate("() => App.go('price','')"); p.wait_for_timeout(300)
            p.evaluate("() => App.ACTS.priceOpen('알전각')"); p.wait_for_timeout(450)
            p.screenshot(path=os.path.join(OUT, '%s_단가그래프_시트.png' % tag))
            p.keyboard.press('Escape'); p.wait_for_timeout(200)

            # 명세표 미리보기
            p.evaluate("() => App.openStatement(App.S.ACC.vouchers.find(x => x.id === 101))")
            p.wait_for_timeout(500)
            p.screenshot(path=os.path.join(OUT, '%s_거래명세표_미리보기.png' % tag))
            html = p.evaluate("""() => {
              let html='';
              const real = window.open;
              window.open = () => ({ document:{open(){},write(s){html=s},close(){}}, focus(){}, print(){}, close(){} });
              App.stmt.print(App.stmt.data(App.S.ACC.vouchers.find(x => x.id === 101)));
              window.open = real; return html;
            }""")
            p.keyboard.press('Escape'); p.wait_for_timeout(200)
            if html:
                pp = b.new_page(viewport={'width': 1100, 'height': 1500})
                pp.set_content(html)
                pp.wait_for_timeout(500)
                pp.screenshot(path=os.path.join(OUT, '%s_거래명세표_A4.png' % tag), full_page=True)
                pp.close()

            # 분할 정산
            p.evaluate("() => App.go('settle','recv')"); p.wait_for_timeout(300)
            p.evaluate("() => App.ACTS.partnerSettle('한마음식당')"); p.wait_for_timeout(450)
            p.screenshot(path=os.path.join(OUT, '%s_분할정산_시트.png' % tag))
            p.keyboard.press('Escape')

            # 검수 시트 (온도 차트)
            p.evaluate("() => App.go('qc','inspect')"); p.wait_for_timeout(300)
            p.evaluate("() => App.ACTS.qcInsOne(1)"); p.wait_for_timeout(400)
            p.fill('#qcTemps', '08:30 -18.4\n14:00 -19.1\n20:00 -17.2')
            p.click('[data-x=parse]'); p.wait_for_timeout(300)
            p.screenshot(path=os.path.join(OUT, '%s_입고검수_시트.png' % tag))
            p.keyboard.press('Escape')

            # 출고 경고
            p.evaluate("() => App.go('stock','raw')"); p.wait_for_timeout(300)
            p.evaluate("() => App.ACTS.outSheet(2)"); p.wait_for_timeout(450)
            p.screenshot(path=os.path.join(OUT, '%s_출고_경고.png' % tag))
            p.close()

        # 폰
        M.STATE['qc'] = []
        m = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        m.route('**/gzufnyglmvgzqltepock.supabase.co/**', M.handler)
        m.goto(base, wait_until='domcontentloaded'); m.wait_for_timeout(400)
        M.login(m)
        for g, a, name in [('price', '', '단가추이'), ('expiry', 'all', '소비기한'), ('qc', 'status', '품질현황'),
                           ('qc', 'inspect', '입고검수')]:
            m.evaluate("([g,a]) => App.go(g,a)", [g, a]); m.wait_for_timeout(400)
            m.screenshot(path=os.path.join(OUT, '390_%s_%s.png' % (name, g)))
        m.evaluate("() => App.go('qc','inspect')"); m.wait_for_timeout(300)
        m.evaluate("() => App.ACTS.qcInsOne(1)"); m.wait_for_timeout(450)
        m.screenshot(path=os.path.join(OUT, '390_입고검수_시트.png'))
        m.close()
        b.close()
    print('saved to', OUT)


if __name__ == '__main__':
    main()
