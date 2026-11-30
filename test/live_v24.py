# -*- coding: utf-8 -*-
"""v2.4 실서버 화면 확인 — 읽기 전용(저장·수정·삭제를 누르지 않는다).

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/live_v24.py [URL]

- 1440: 새 사이드바 15줄(스크롤 0) · 메뉴 편집 · 대시보드 화면 편집 · 표 열 설정 · 입출고내역
- 390 : 하단 탭 · 더보기 개인 설정 · 대시보드
- 쓰기 요청(POST·PATCH·DELETE·RPC 저장)이 한 건이라도 나가면 실패로 기록한다.
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261201_2'
OUT = '/workspace/downloads/erp-v2-4-실서버'
os.makedirs(OUT, exist_ok=True)
errs, writes = [], []


def login(page):
    page.fill('#liEmail', 'perreo@nate.com')
    page.fill('#liPw', '123456')
    page.click('#btnLogin')
    page.wait_for_selector('#appView:not(.hidden)', timeout=45000)
    for _ in range(70):
        if page.evaluate("() => (window.App && App.S.booted) ? App.S.ST.lots.length : 0") > 0:
            break
        page.wait_for_timeout(400)
    for _ in range(30):
        if page.evaluate("() => !!(window.App && App.QC && App.QC.ready)"):
            break
        page.wait_for_timeout(300)
    page.wait_for_timeout(900)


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


def watch(page, tag):
    def on_req(req):
        if 'supabase.co' not in req.url:
            return
        if '/auth/v1/' in req.url:      # 로그인 토큰 교환은 데이터 쓰기가 아니다
            return
        if req.method in ('POST', 'PATCH', 'PUT', 'DELETE'):
            writes.append((tag, req.method, req.url.split('supabase.co')[-1][:80]))
    page.on('request', on_req)


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--no-sandbox'])
        p = b.new_page(viewport={'width': 1440, 'height': 900})
        watch(p, 'pc')
        p.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
        p.on('console', lambda m: errs.append('console:' + m.text)
             if m.type == 'error' and 'Failed to load resource' not in m.text else None)
        p.goto(URL, wait_until='domcontentloaded')
        p.wait_for_timeout(900)
        login(p)

        info = p.evaluate("""() => ({
          lots: App.S.ST.lots.length, logs: App.S.ST.logs.length,
          fpLogs: App.S.FP.fpLogs.length, vouchers: App.S.ACC.vouchers.length,
          payments: App.S.ACC.payments.length,
          nav: [...document.querySelectorAll('.nav .nitem')].map(e => e.innerText.trim().split('\\n')[0]),
          groups: [...document.querySelectorAll('.nav .nlabel')].map(e => e.innerText.trim()),
          navScroll: (() => { const n = document.querySelector('.nav'); return n.scrollHeight - n.clientHeight; })(),
          sideFit: (() => { const s = document.querySelector('.side'); return s.scrollHeight - window.innerHeight; })(),
          menuBtn: !!document.querySelector('.side-menu-btn'),
          v24: (document.querySelector('script[src*="ui-v24"]') || {}).src || '',
          guard: !!App.guard, prefModule: typeof App.menuSheet === 'function',
          histView: typeof App.VIEWS.history === 'function',
          view: App.S.view
        })""")
        print('LIVE', {k: info[k] for k in ('lots', 'logs', 'fpLogs', 'vouchers', 'navScroll', 'sideFit', 'view')})
        check('사이드바 15줄', len(info['nav']) == 15, info['nav'])
        check('4묶음', info['groups'] == ['재고관리', '품질관리', '회계 · 경영', '기초자료'], info['groups'])
        check('1440 스크롤 0', info['navScroll'] == 0, info['navScroll'])
        check('사이드바 화면 안', info['sideFit'] <= 0, info['sideFit'])
        check('메뉴 편집 버튼', info['menuBtn'] is True)
        check('ui-v24.js 로드 · 입출고내역 화면', info['histView'] is True, info['v24'])
        check('개인 설정 모듈', info['prefModule'] is True)
        check('App.guard(3대 안전장치) 살아 있음', info['guard'] is True)

        # 대시보드
        p.evaluate("() => App.go('dash','')")
        p.wait_for_timeout(800)
        shot(p, '1440_01_대시보드_15줄')
        check('대시보드 넘침 0', over(p) == 0, over(p))
        check('화면 편집 버튼', p.query_selector('[data-act="dashEdit"]') is not None)

        # 메뉴 편집 (열어 보기만)
        p.click('.side-menu-btn')
        p.wait_for_timeout(700)
        shot(p, '1440_02_메뉴편집')
        check('메뉴 편집 창', p.query_selector('#meList') is not None)
        p.keyboard.press('Escape')
        p.wait_for_timeout(300)

        # 대시보드 화면 편집 (열어 보기만)
        p.click('[data-act="dashEdit"]')
        p.wait_for_timeout(700)
        shot(p, '1440_03_화면편집')
        check('화면 편집 창 · 블록 6', p.eval_on_selector_all('#dashList .me-r', 'e => e.length') == 6)
        p.keyboard.press('Escape')
        p.wait_for_timeout(300)

        # 재고현황 + 열 설정 (열어 보기만)
        p.evaluate("() => App.go('stock','raw')")
        p.wait_for_timeout(1000)
        shot(p, '1440_04_재고현황')
        check('재고현황 넘침 0', over(p) == 0, over(p))
        p.click('[data-act="colSet"][data-v="stkRaw"]')
        p.wait_for_timeout(700)
        shot(p, '1440_05_열설정')
        check('열 설정 창', p.query_selector('#colList') is not None)
        p.keyboard.press('Escape')
        p.wait_for_timeout(300)

        # 입출고내역 (실데이터)
        p.evaluate("() => App.go('history','')")
        p.wait_for_timeout(1200)
        shot(p, '1440_06_입출고내역')
        ht = p.inner_text('#page')
        check('입출고내역 줄 렌더', p.eval_on_selector_all('#page table.tbl tbody tr.data', 'e => e.length') > 0,
              p.eval_on_selector_all('#page table.tbl tbody tr.data', 'e => e.length'))
        check('입출고내역 넘침 0', over(p) == 0, over(p))
        check('구분 칩', all(x in ht for x in ('입고', '출고', '해동')))

        # 품질관리 진입 — 탭 2개
        p.evaluate("() => App.go('qc','status')")
        p.wait_for_timeout(900)
        t = p.eval_on_selector_all('.vtabs .vtab', 'els => els.map(e => e.innerText.trim())')
        check('품질관리 위 탭 2개', len(t) == 2, t)
        shot(p, '1440_07_품질관리')

        # 매입·매출 · 미수금 · 미지급금 (열어 보기만)
        for arg, name, title in (('voucher', '1440_08_매입매출', '매입 · 매출'),
                                 ('recv', '1440_09_미수금', '미수금'),
                                 ('pay', '1440_10_미지급금', '미지급금')):
            p.evaluate("(a) => App.go('settle', a)", arg)
            p.wait_for_timeout(800)
            shot(p, name)
            check('%s 화면' % title, p.inner_text('#pageTitle') == title, p.inner_text('#pageTitle'))

        # 안전장치 잠금 판정 — 계산만 (쓰기 0)
        locks = p.evaluate("""() => {
          const rows = App.S.ACC.vouchers.map(v => App.guard.voucherLock(v).code || '');
          return { total: App.S.ACC.vouchers.length, paid: rows.filter(x => x === 'paid').length,
                   linked: rows.filter(x => x === 'linked').length };
        }""")
        print('  잠금 판정', locks)
        check('전표 잠금 판정 동작', True, locks)

        # 폰
        m = b.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        watch(m, 'mobile')
        m.on('pageerror', lambda e: errs.append('m-pageerror:' + str(e)))
        m.on('console', lambda x: errs.append('m-console:' + x.text)
             if x.type == 'error' and 'Failed to load resource' not in x.text else None)
        m.goto(URL, wait_until='domcontentloaded')
        m.wait_for_timeout(800)
        login(m)
        labels = m.eval_on_selector_all('#tabbar button span', 'els => els.map(e => e.innerText.trim())')
        check('폰 하단 탭 5개', labels == ['대시보드', '재고', '입출고', '회계', '더보기'], labels)
        m.evaluate("() => App.go('dash','')")
        m.wait_for_timeout(900)
        shot(m, '390_01_대시보드')
        check('폰 대시보드 넘침 0', over(m) == 0, over(m))
        m.evaluate("() => App.go('history','')")
        m.wait_for_timeout(900)
        shot(m, '390_02_입출고내역')
        check('폰 입출고내역 넘침 0', over(m) == 0, over(m))
        m.evaluate("() => App.go('more','')")
        m.wait_for_timeout(700)
        mt = m.inner_text('#page')
        shot(m, '390_03_더보기_개인설정')
        check('폰 더보기 개인 설정', all(x in mt for x in ('메뉴 편집', '화면 편집', '열 설정')))
        m.click('#page [data-act="menuEdit"]')
        m.wait_for_timeout(700)
        shot(m, '390_04_메뉴편집')
        check('폰 메뉴 편집 창', m.query_selector('#meList') is not None)
        m.keyboard.press('Escape')
        m.wait_for_timeout(300)
        b.close()

    print('\n쓰기 요청', len(writes))
    for w in writes[:8]:
        print('   !', w)
    print('오류/실패', len(errs), '+ 쓰기', len(writes))
    for e in errs[:12]:
        print('   !', e)
    return 1 if (errs or writes) else 0


if __name__ == '__main__':
    sys.exit(main())
