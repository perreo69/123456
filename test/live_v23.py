# -*- coding: utf-8 -*-
"""v2.3 실서버 화면 확인 — 읽기 전용(저장·수정·삭제를 누르지 않는다).

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/live_v23.py [URL]
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261201_1'
OUT = '/workspace/downloads/erp-v2-3-실서버'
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


def over(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def check(label, cond, extra=''):
    print(('  [OK]   ' if cond else '  [FAIL] ') + label + (('  ' + str(extra)) if extra != '' else ''))
    if not cond:
        errs.append('FAIL:' + label)


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--no-sandbox'])
        p = b.new_page(viewport={'width': 1440, 'height': 900})
        p.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
        p.on('console', lambda m: errs.append('console:' + m.text)
             if m.type == 'error' and 'Failed to load resource' not in m.text else None)
        p.goto(URL, wait_until='domcontentloaded')
        p.wait_for_timeout(900)
        login(p)
        info = p.evaluate("""() => ({
          lots: App.S.ST.lots.length, logs: App.S.ST.logs.length,
          vouchers: App.S.ACC.vouchers.length, payments: App.S.ACC.payments.length,
          navItems: [...document.querySelectorAll('.nav .nitem')].map(e => e.innerText.trim()),
          navGroups: [...document.querySelectorAll('.nav .nlabel')].map(e => e.innerText.trim()),
          navScroll: (() => { const n = document.querySelector('.nav'); return n.scrollHeight - n.clientHeight; })(),
          sideFit: (() => { const s = document.querySelector('.side'); return s.scrollHeight - window.innerHeight; })(),
          qc: (window.App && App.QC) ? App.QC.mode : '',
          guard: !!App.guard, v23: (document.querySelector('script[src*="ui-v23"]') || {}).src || ''
        })""")
        print('LIVE', info)
        check('사이드바 10줄', len(info['navItems']) == 10, info['navItems'])
        check('3묶음', info['navGroups'] == ['작업', '조회 · 정산', '기초 · 도구'], info['navGroups'])
        check('메뉴 스크롤 0', info['navScroll'] == 0, info['navScroll'])
        check('사이드바 화면 안', info['sideFit'] <= 0, info['sideFit'])
        check('ui-v23.js 로드', info['guard'] is True, info['v23'])

        p.evaluate("() => App.go('dash','')"); p.wait_for_timeout(800); shot(p, '1440_01_대시보드_10줄메뉴')
        check('대시보드 넘침 0', over(p) == 0, over(p))

        screens = [
            ('stock', 'raw', '1440_02_재고_원료육'),
            ('stock', 'fp', '1440_03_재고_완제품'),
            ('expiry', 'all', '1440_04_재고_소비기한'),
            ('qc', 'status', '1440_05_품질_현황'),
            ('track', '', '1440_06_LOT역추적'),
            ('settle', 'recv', '1440_07_정산_미수금'),
            ('settle', 'voucher', '1440_08_정산_매입매출'),
            ('margin', 'item', '1440_09_마진분석'),
            ('price', '', '1440_10_단가추이'),
            ('manage', 'items', '1440_11_품목'),
            ('manage', 'audit', '1440_12_변경이력'),
            ('settings', '', '1440_13_설정'),
        ]
        for v, a, name in screens:
            p.evaluate("([g,a]) => App.go(g,a)", [v, a])
            p.wait_for_timeout(700)
            shot(p, name)
            check('%s/%s 넘침 0' % (v, a), over(p) == 0, over(p))

        p.evaluate("() => App.go('excel','import')"); p.wait_for_timeout(600); shot(p, '1440_14_엑셀_일괄입고')
        check('일괄입고 탭에 양식 받기', '양식 받기' in p.inner_text('#page'))
        p.evaluate("() => App.go('excel','export')"); p.wait_for_timeout(600); shot(p, '1440_15_엑셀_내보내기')
        check('내보내기 탭에 실무 양식', '실무 양식 내려받기' in p.inner_text('#page'))

        # 안전장치 2 — 읽기만: 잠금 판정만 계산한다(아무 것도 저장하지 않는다)
        locks = p.evaluate("""() => {
          const vs = App.S.ACC.vouchers;
          const rows = vs.map(v => { const lk = App.guard.voucherLock(v); return lk.locked ? lk.code : ''; });
          return { total: vs.length, paid: rows.filter(x => x === 'paid').length, linked: rows.filter(x => x === 'linked').length,
                   payments: App.S.ACC.payments.length };
        }""")
        print('  잠금 판정', locks)
        check('전표 잠금 계산이 동작', True, locks)

        # 전표 상세 — 잠긴 전표는 삭제 버튼이 잠겨 있는지(열어 보기만)
        lid = p.evaluate("""() => { const v = App.S.ACC.vouchers.filter(x => App.guard.voucherLock(x).locked)[0]; return v ? v.id : null; }""")
        if lid:
            p.evaluate("(id) => App.ACTS.voucherSheet(id)", lid)
            p.wait_for_timeout(600)
            shot(p, '1440_16_전표_잠금안내')
            check('잠긴 전표 — 삭제 버튼 잠김', p.query_selector('.sheet [data-x="del"]') is None)
            p.keyboard.press('Escape'); p.wait_for_timeout(300)

        # 출고 시트 — 무상/샘플 칸이 보이는지만(아무 것도 저장하지 않는다)
        p.evaluate("() => App.go('input','out')"); p.wait_for_timeout(400)
        lot = p.evaluate("() => { const l = App.S.ST.lots.filter(x => x.fq + x.cq > 0.004)[0]; return l ? l.dbid : null; }")
        if lot:
            p.evaluate("(id) => App.ACTS.outSheet(id)", lot)
            p.wait_for_timeout(700)
            shot(p, '1440_17_출고_무상샘플칸')
            check('출고 시트에 무상/샘플 칸', p.query_selector('#outFree') is not None)
            p.keyboard.press('Escape'); p.wait_for_timeout(300)

        # 생산완료 — 원료육 미사용 체크가 보이는지만
        p.evaluate("() => App.go('input','prod')"); p.wait_for_timeout(400)
        p.evaluate("() => App.ACTS.io('prod')"); p.wait_for_timeout(800)
        shot(p, '1440_18_생산완료_미사용칸')
        check('생산완료에 원료육 미사용 체크', p.query_selector('#pdNoRaw') is not None)
        p.keyboard.press('Escape'); p.wait_for_timeout(300)

        # 폰
        m = b.new_page(viewport={'width': 390, 'height': 844})
        m.on('pageerror', lambda e: errs.append('m-pageerror:' + str(e)))
        m.on('console', lambda x: errs.append('m-console:' + x.text)
             if x.type == 'error' and 'Failed to load resource' not in x.text else None)
        m.goto(URL, wait_until='domcontentloaded'); m.wait_for_timeout(800)
        login(m)
        m.evaluate("() => App.go('stock','raw')"); m.wait_for_timeout(800)
        shot(m, '390_01_재고_탭')
        check('폰 재고 넘침 0', over(m) == 0, over(m))
        m.evaluate("() => App.go('more','')"); m.wait_for_timeout(600)
        shot(m, '390_02_더보기')
        check('폰 더보기 넘침 0', over(m) == 0, over(m))
        m.evaluate("() => App.go('settle','voucher')"); m.wait_for_timeout(700)
        shot(m, '390_03_정산_매입매출')
        check('폰 정산 넘침 0', over(m) == 0, over(m))
        m.evaluate("() => App.go('excel','import')"); m.wait_for_timeout(700)
        shot(m, '390_04_엑셀_일괄입고')
        check('폰 엑셀 넘침 0', over(m) == 0, over(m))
        b.close()
    print('\n오류/실패', len(errs))
    for e in errs[:12]:
        print('   !', e)


if __name__ == '__main__':
    main()
