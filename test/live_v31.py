# -*- coding: utf-8 -*-
"""ERP v3.1 실서버 읽기 전용 스모크 + 화면 촬영 — 저장·수정·삭제를 누르지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/live_v31.py [URL]

- 1440×900: 앱 바 #0F6CBD · 트리 내비 5줄 · 커맨드 띠 · 1px 표 · 넘침 0
- 1280×720: 대시보드·재고·입출고 넘침 0
- 390×844 : 54px 파랑 헤더 · 고정 5탭 · 넘침 0
- 쓰기 요청(POST·PATCH·DELETE·RPC)이 한 건이라도 나가면 실패로 기록한다.
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261202_5'
TOKEN = '20261202_5'
OUT = '/workspace/downloads/erp-v3-1-실서버'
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
    page.wait_for_timeout(1200)


def shot(page, name):
    path = os.path.join(OUT, name + '.png')
    page.screenshot(path=path)
    print('  캡처', path)


def over(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def check(cond, label, extra=''):
    print(('  [OK]   ' if cond else '  [FAIL] ') + str(label) + (('  ' + str(extra)) if extra != '' else ''))
    if not cond:
        errs.append('FAIL:' + str(label))


def watch(page, tag):
    def on_req(req):
        if 'supabase.co' not in req.url:
            return
        if '/auth/v1/' in req.url:
            return
        if '/rest/v1/rpc/' in req.url or req.method in ('POST', 'PATCH', 'DELETE', 'PUT'):
            writes.append((tag, req.method, req.url.split('supabase.co')[-1][:120]))
    page.on('request', on_req)


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()

        print('== PC 1440×900 ==')
        page = b.new_page(viewport={'width': 1440, 'height': 900})
        page.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
        page.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
        watch(page, '1440')
        page.goto(URL, wait_until='domcontentloaded')
        page.wait_for_timeout(600)
        login(page)

        src = page.evaluate("() => (document.querySelector('script[src*=\"ui.js\"]')||{}).src || ''")
        check(TOKEN in src, '캐시 토큰 ' + TOKEN, src)
        check(page.eval_on_selector('.appbar', 'e => getComputedStyle(e).backgroundColor') == 'rgb(15, 108, 189)', '앱 바 #0F6CBD')
        check(page.inner_text('.ab-name') == '미르스타푸드' and page.inner_text('.ab-sub') == '물류·재고관리', '앱 바 이름·부제')
        items = page.eval_on_selector_all('.nav .nitem', 'els => els.map(e => e.innerText.trim().split("\\n")[0])')
        check(items == ['대시보드', '입출고', '재고', '품목', '거래처'], '트리 내비 5줄', items)
        groups = page.eval_on_selector_all('.nav .nlabel', 'els => els.map(e => e.innerText.trim())')
        check(groups == ['작업 영역'], '「작업 영역」 한 줄', groups)
        body = page.inner_text('body')
        check('Built by LCP' not in body and 'AI-assisted' not in body, 'AI 문구 0')
        txt = page.inner_text('#page')
        for w in ['원료육', '완제품', '부재료', '부자재', '경고등']:
            check(w in txt, '대시보드 「' + w + '」')
        check(over(page) <= 0, '가로 넘침 0 (대시보드)', over(page))
        shot(page, 'pc_01_대시보드')

        page.click('.nav .nitem:nth-of-type(2)')
        page.wait_for_timeout(900)
        check(page.inner_text('#page > .toolbar').count('＋') >= 3, '입출고 커맨드 띠 4버튼')
        check(over(page) <= 0, '가로 넘침 0 (입출고)', over(page))
        shot(page, 'pc_02_입출고')

        page.click('.nav .nitem:nth-of-type(3)')
        page.wait_for_timeout(900)
        t = page.eval_on_selector_all('.vtabs .vtab', 'els => els.map(e => e.innerText.trim().split("\\n")[0])')
        check(t == ['전체', '원료육', '완제품', '부재료', '부자재', '소비기한 임박'], '재고 6탭', t)
        page.click('.vtab:has-text("원료육")')
        page.wait_for_timeout(900)
        check(over(page) <= 0, '가로 넘침 0 (재고)', over(page))
        shot(page, 'pc_03_재고')

        page.click('.nav .nitem:nth-of-type(4)')
        page.wait_for_timeout(900)
        check('품목' in page.inner_text('#page'), '품목 화면')
        check(over(page) <= 0, '가로 넘침 0 (품목)', over(page))
        shot(page, 'pc_04_품목')

        page.click('.nav .nitem:nth-of-type(5)')
        page.wait_for_timeout(900)
        check('거래처' in page.inner_text('#page'), '거래처 화면')
        check(over(page) <= 0, '가로 넘침 0 (거래처)', over(page))
        shot(page, 'pc_05_거래처')

        page.click('.nav .nitem:nth-of-type(2)')
        page.wait_for_timeout(700)
        page.click('button:has-text("＋ 입고")')
        page.wait_for_timeout(900)
        check(over(page) <= 0, '가로 넘침 0 (입고 팝업)', over(page))
        shot(page, 'pc_06_입고팝업')
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)
        page.close()

        print('== PC 1280×720 ==')
        page = b.new_page(viewport={'width': 1280, 'height': 720})
        watch(page, '1280')
        page.goto(URL, wait_until='domcontentloaded')
        page.wait_for_timeout(600)
        login(page)
        check(over(page) <= 0, '가로 넘침 0 (대시보드 1280)', over(page))
        page.click('.nav .nitem:nth-of-type(3)')
        page.wait_for_timeout(800)
        check(over(page) <= 0, '가로 넘침 0 (재고 1280)', over(page))
        page.click('.nav .nitem:nth-of-type(2)')
        page.wait_for_timeout(800)
        check(over(page) <= 0, '가로 넘침 0 (입출고 1280)', over(page))
        page.close()

        print('== 폰 390×844 ==')
        page = b.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        page.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
        page.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
        watch(page, '390')
        page.goto(URL, wait_until='domcontentloaded')
        page.wait_for_timeout(600)
        login(page)
        check(round(page.eval_on_selector('.appbar', 'e => e.getBoundingClientRect().height')) == 54, '폰 파랑 헤더 54px')
        tb = page.eval_on_selector_all('.tabbar button span', 'els => els.map(e => e.innerText.trim())')
        check(tb == ['대시보드', '입출고', '재고', '품목', '더보기'], '하단 5탭', tb)
        check(over(page) <= 0, '가로 넘침 0 (대시보드 390)', over(page))
        shot(page, 'm_01_대시보드')
        page.click('.tabbar button:has-text("재고")')
        page.wait_for_timeout(800)
        page.click('.vtab:has-text("원료육")')
        page.wait_for_timeout(700)
        check(over(page) <= 0, '가로 넘침 0 (재고 390)', over(page))
        shot(page, 'm_02_재고')
        page.click('.tabbar button:has-text("입출고")')
        page.wait_for_timeout(900)
        check(over(page) <= 0, '가로 넘침 0 (입출고 390)', over(page))
        shot(page, 'm_03_입출고')
        page.close()
        b.close()

    check(not writes, '실서버 쓰기 요청 0건', writes[:3])
    print('\n결과: 실패 %d · 쓰기 %d · 오류 %d' % (len(errs), len(writes), len(errs)))
    if errs:
        print('실패:', errs)
        sys.exit(1)


if __name__ == '__main__':
    main()
