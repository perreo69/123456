# -*- coding: utf-8 -*-
"""ERP v3.0 실서버 읽기 전용 스모크 — 저장·수정·삭제를 누르지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/live_v30.py [URL]

- 1440×900: 5줄 사이드바(대분류 0) · 재고 6탭 · 대시보드에 돈 카드 0 · 토큰 20261202_1
- 1280×720: 대시보드·재고·입출고 가로 넘침 0
- 390×844 : 하단 5탭 · 넘침 0
- 쓰기 요청(POST·PATCH·DELETE·RPC)이 한 건이라도 나가면 실패로 기록한다.
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261202_1'
TOKEN = '20261202_1'
OUT = '/workspace/downloads/erp-v3-실서버'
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
    page.wait_for_timeout(1000)


def shot(page, name):
    path = os.path.join(OUT, name + '.png')
    page.screenshot(path=path)
    print('  캡처', path)


def over(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def check(cond, label, extra=''):
    tag = '  [OK]   ' if cond else '  [FAIL] '
    msg = tag + str(label)
    if extra != '':
        msg = msg + '  ' + str(extra)
    print(msg)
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

        # -------- PC 1440×900
        print('== PC 1440×900 ==')
        page = b.new_page(viewport={'width': 1440, 'height': 900})
        page.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
        page.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
        watch(page, '1440')
        page.goto(URL, wait_until='domcontentloaded')
        page.wait_for_timeout(600)
        login(page)
        chk_src = page.evaluate("() => (document.querySelector('script[src*=\"ui.js\"]')||{}).src || ''")
        check(TOKEN in chk_src, '캐시 토큰 ' + TOKEN, chk_src)
        items = page.eval_on_selector_all('.nav .nitem', 'els => els.map(e => e.innerText.trim().split("\\n")[0])')
        check(items == ['대시보드', '입출고', '재고', '품목', '거래처'], '사이드바 5줄', items)
        groups = page.eval_on_selector_all('.nav .nlabel', 'els => els.map(e => e.innerText.trim())')
        check(groups == [], '대분류 0', groups)
        txt = page.inner_text('#page')
        for w in ['매입', '매출', '미수금', '미지급금', '마진', '재고자산']:
            check(w not in txt, '대시보드에 「' + w + '」 0')
        for w in ['원료육', '완제품', '부재료', '부자재', '경고등']:
            check(w in txt, '대시보드 「' + w + '」')
        check(over(page) <= 0, '가로 넘침 0 (대시보드)', over(page))
        shot(page, 'v30_실서버_PC_대시보드_1440')

        page.click('.nav .nitem:nth-of-type(3)')
        page.wait_for_timeout(800)
        t = page.eval_on_selector_all('.vtabs .vtab', 'els => els.map(e => e.innerText.trim().split("\\n")[0])')
        check(t == ['전체', '원료육', '완제품', '부재료', '부자재', '소비기한 임박'], '재고 6탭', t)
        check(over(page) <= 0, '가로 넘침 0 (재고)', over(page))
        shot(page, 'v30_실서버_PC_재고_1440')
        page.click('.vtab:has-text("원료육")')
        page.wait_for_timeout(700)
        t2 = page.inner_text('#page')
        check('원료육' in t2 and ('냉동고 총재고' in t2), '원료육 표', '')
        check('재고금액' not in t2 and '단가' not in t2, '원료육 금액·단가 0')
        shot(page, 'v30_실서버_PC_재고_원료육_1440')

        page.click('.nav .nitem:nth-of-type(2)')
        page.wait_for_timeout(800)
        bar = page.inner_text('#page .toolbar')
        check('＋ 입고' in bar and '＋ 출고' in bar and '엑셀' in bar, '입출고 4버튼')
        check('단가' not in page.inner_text('#page'), '입출고 단가 0')
        check(over(page) <= 0, '가로 넘침 0 (입출고)', over(page))
        shot(page, 'v30_실서버_PC_입출고_1440')
        page.click('button:has-text("＋ 입고")')
        page.wait_for_timeout(700)
        shot(page, 'v30_실서버_PC_입고팝업_1440')
        check('단가' not in page.evaluate("()=>{const a=[...document.querySelectorAll('.sheet')];return a.length?a[a.length-1].innerText:''}"), '실서버 입고 팝업 단가 0')
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)
        page.click('button:has-text("＋ 출고")')
        page.wait_for_timeout(700)
        shot(page, 'v30_실서버_PC_출고팝업_1440')
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)
        page.close()

        # -------- PC 1280×720
        print('== PC 1280×720 ==')
        page = b.new_page(viewport={'width': 1280, 'height': 720})
        watch(page, '1280')
        page.goto(URL, wait_until='domcontentloaded')
        page.wait_for_timeout(600)
        login(page)
        check(over(page) <= 0, '가로 넘침 0 (대시보드 1280)', over(page))
        shot(page, 'v30_실서버_PC_대시보드_1280')
        page.click('.nav .nitem:nth-of-type(2)')
        page.wait_for_timeout(700)
        check(over(page) <= 0, '가로 넘침 0 (입출고 1280)', over(page))
        shot(page, 'v30_실서버_PC_입출고_1280')
        page.click('.nav .nitem:nth-of-type(3)')
        page.wait_for_timeout(700)
        check(over(page) <= 0, '가로 넘침 0 (재고 1280)', over(page))
        shot(page, 'v30_실서버_PC_재고_1280')
        page.close()

        # -------- 폰 390×844
        print('== 폰 390×844 ==')
        page = b.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        page.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
        watch(page, '390')
        page.goto(URL, wait_until='domcontentloaded')
        page.wait_for_timeout(600)
        login(page)
        tb = page.eval_on_selector_all('.tabbar button span', 'els => els.map(e => e.innerText.trim())')
        check(tb == ['대시보드', '입출고', '재고', '품목', '더보기'], '하단 5탭', tb)
        check(over(page) <= 0, '가로 넘침 0 (대시보드 390)', over(page))
        shot(page, 'v30_실서버_모바일_대시보드')
        page.click('.tabbar button:has-text("재고")')
        page.wait_for_timeout(700)
        check(over(page) <= 0, '가로 넘침 0 (재고 390)', over(page))
        shot(page, 'v30_실서버_모바일_재고')
        page.click('.tabbar button:has-text("입출고")')
        page.wait_for_timeout(700)
        check(over(page) <= 0, '가로 넘침 0 (입출고 390)', over(page))
        shot(page, 'v30_실서버_모바일_입출고')
        page.close()
        b.close()

    check(not writes, '실서버 쓰기 요청 0건', writes[:3])
    print('\n결과: 실패 %d · 쓰기 %d · 오류 %d' % (len(errs), len(writes), len(errs)))
    if errs:
        print('실패:', errs)
        sys.exit(1)


if __name__ == '__main__':
    main()
