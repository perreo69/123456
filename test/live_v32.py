# -*- coding: utf-8 -*-
"""ERP v3.2 실서버 읽기 전용 스모크 + 화면 촬영 — 저장·수정·삭제를 누르지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/live_v32.py [URL]

- 1440×900: 4대 모듈 박스 사이드바(대시보드 · 원료육 · 완제품 · 부재료 · 부자재·기타 · 기초·관리),
  사이드바 내부 스크롤 0, 입출고 검색창이 필터 줄 맨 왼쪽, 기간 프리셋 오늘·이번주·이번달·전체
- 분류별 입출고 자동 필터 + `+ 해동·이동`은 원료육에서만 / 완제품 재고는 자체생산·사입상품 필터
- 1280×720 · 390×844 넘침 0, 콘솔 오류 0, 쓰기 요청(POST·PATCH·DELETE·RPC) 0건
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261203_1'
TOKEN = '20261203_1'
OUT = '/workspace/downloads/erp-v3-2-실서버'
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
    page.wait_for_timeout(1500)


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
        page.wait_for_timeout(700)
        login(page)

        src = page.evaluate("() => (document.querySelector('script[src*=\"ui.js\"]')||{}).src || ''")
        check(TOKEN in src, '캐시 토큰 ' + TOKEN, src)
        check(page.eval_on_selector('.appbar', 'e => getComputedStyle(e).backgroundColor') == 'rgb(15, 108, 189)', '앱 바 #0F6CBD')

        mods = page.evaluate("() => [...document.querySelectorAll('.mod .mh')].map(e => e.innerText.replace(/\\s+/g,' ').trim())")
        check(len(mods) == 5, '모듈 박스 5개 (원료육·완제품·부재료·부자재·기초·관리)', mods)
        check(all(m.startswith(('원료육', '완제품', '부재료', '부자재·기타', '기초·관리')) for m in mods), '모듈 이름', mods)
        rows = page.evaluate("() => [...document.querySelectorAll('.mod .mi')].map(e => e.innerText.replace(/\\s+/g,' ').trim())")
        check(len(rows) == 11, '모듈 안 11줄 (4모듈×2 + 기초·관리 3)', rows)
        nav = page.evaluate("() => { var n = document.querySelector('.nav'); return [n.scrollHeight, n.clientHeight]; }")
        check(nav[0] <= nav[1] + 1, '사이드바 내부 스크롤 없음 (1440×900)', nav)
        box = page.evaluate("() => { var m = document.querySelector('.mod'); var s = getComputedStyle(m); return [s.borderTopColor, s.borderTopWidth]; }")
        check(box[1] == '1px', '모듈 박스 1px 테두리', box)
        head = page.eval_on_selector('.mod .mh', 'e => getComputedStyle(e).backgroundColor')
        check(head == 'rgb(233, 239, 246)', '모듈 타이틀 바 #E9EFF6', head)
        shot(page, 'pc_01_대시보드')

        print('-- 원료육 입출고 --')
        page.click(".mod:has-text('원료육') .mi:has-text('입출고')")
        page.wait_for_timeout(900)
        check(page.evaluate("() => App.S.view + '/' + App.S.q.history") == 'history/raw', '사이드바 클릭 → 원료육 입출고로 필터')
        btns = page.evaluate("() => [...document.querySelectorAll('.page > .toolbar')][0].innerText.replace(/\\n/g, '|')")
        check('해동' in btns, '원료육 입출고에 + 해동·이동 표시', btns)
        xs = page.evaluate("""() => {
            var s = document.querySelector('.filterbar .search').getBoundingClientRect();
            var c = document.querySelector('.filterbar .chips').getBoundingClientRect();
            return [Math.round(s.left), Math.round(s.right), Math.round(c.left)];
        }""")
        check(xs[0] < xs[2] and xs[1] <= xs[2] + 6, '검색창이 필터 줄 맨 왼쪽', xs)
        pres = page.evaluate("() => [...document.querySelectorAll('.periodbar .chip')].map(e => e.innerText.trim())")
        check(pres == ['오늘', '이번주', '이번달', '전체'], '기간 프리셋 4개', pres)
        page.click(".periodbar .chip:has-text('오늘')")
        page.wait_for_timeout(700)
        r = page.evaluate("() => [App.S.hist.from, App.S.hist.to]")
        check(r[0] == r[1] and len(r[0]) == 10, '오늘 = 시작일·끝일 같은 날', r)
        today_rows = page.evaluate("() => document.querySelectorAll('table.tbl tbody tr').length")
        page.click(".periodbar .chip:has-text('전체')")
        page.wait_for_timeout(700)
        check(today_rows < page.evaluate("() => document.querySelectorAll('table.tbl tbody tr').length"), '오늘 < 전체 건수', today_rows)
        page.click(".periodbar .chip:has-text('오늘')")
        page.wait_for_timeout(700)
        shot(page, 'pc_02_원료육_입출고')
        page.click(".periodbar .chip:has-text('전체')")
        page.wait_for_timeout(500)

        print('-- 완제품 재고 --')
        page.click(".mod:has-text('완제품') .mi:has-text('재고')")
        page.wait_for_timeout(900)
        check(page.evaluate("() => App.S.view + '/' + App.S.q.stock") == 'stock/fg', '사이드바 클릭 → 완제품 재고')
        tb = page.evaluate("() => document.querySelectorAll('.page .toolbar')[0].innerText.replace(/\\n/g, '|')")
        check('해동' not in tb, '완제품 재고에 해동·이동 없음', tb)
        chips = page.evaluate("() => [...document.querySelectorAll('.page .toolbar .chip')].map(e => e.innerText.trim())")
        check('자체생산' in chips and '사입상품' in chips, '자체생산 · 사입상품 필터', chips)
        shot(page, 'pc_03_완제품_재고')

        print('-- 부자재 입출고 --')
        page.click(".mod:has-text('부자재·기타') .mi:has-text('입출고')")
        page.wait_for_timeout(900)
        check(page.evaluate("() => App.S.q.history") == 'sub', '부자재·기타 입출고로 필터')
        bbts = page.evaluate("() => [...document.querySelectorAll('.page > .toolbar')][0].innerText.replace(/\\n/g, '|')")
        check('해동' not in bbts, '부자재 입출고에 해동·이동 숨김', bbts)
        shot(page, 'pc_04_부자재_입출고')

        print('-- 원료육 재고 --')
        page.click(".mod:has-text('원료육') .mi:has-text('재고')")
        page.wait_for_timeout(900)
        rb = page.evaluate("() => document.querySelectorAll('.page .toolbar')[0].innerText.replace(/\\n/g, '|')")
        check('해동' in rb, '원료육 재고에 + 해동·이동 표시', rb)

        check(over(page) == 0, '1440 넘침 0', over(page))
        page.click('.modrow:has-text("대시보드")')
        page.wait_for_timeout(700)
        check(over(page) == 0, '대시보드 1440 넘침 0', over(page))

        print('== 1280×720 ==')
        page.set_viewport_size({'width': 1280, 'height': 720})
        page.wait_for_timeout(900)
        check(over(page) == 0, '1280 대시보드 넘침 0', over(page))
        page.click(".mod:has-text('원료육') .mi:has-text('입출고')")
        page.wait_for_timeout(900)
        check(over(page) == 0, '1280 입출고 넘침 0', over(page))
        page.set_viewport_size({'width': 1440, 'height': 900})
        page.wait_for_timeout(500)
        page.close()

        print('== 모바일 390×844 ==')
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        m = ctx.new_page()
        m.on('pageerror', lambda e: errs.append('pageerror-m:' + str(e)))
        m.on('console', lambda x: errs.append('console-m:' + x.text) if x.type == 'error' else None)
        watch(m, '390')
        m.goto(URL, wait_until='domcontentloaded')
        m.wait_for_timeout(700)
        login(m)
        tabs = m.evaluate("() => [...document.querySelectorAll('.tabbar button')].map(e => e.innerText.trim())")
        check(tabs == ['대시보드', '입출고', '재고', '품목', '더보기'], '하단 5탭 유지', tabs)
        m.click(".tabbar button[data-go='history']")
        m.wait_for_timeout(900)
        pres = m.evaluate("() => [...document.querySelectorAll('.periodbar .chip')].map(e => e.innerText.trim())")
        check(pres == ['오늘', '이번주', '이번달', '전체'], '모바일 기간 프리셋 4개', pres)
        cats = m.evaluate("() => [...document.querySelectorAll('.filterbar .chips')].slice(-1)[0].innerText.replace(/\\n/g, '|')")
        check('원료육' in cats and '부자재' in cats, '모바일 4대 분류 칩 유지', cats)
        check(over(m) == 0, '390 넘침 0', over(m))
        shot(m, 'm_01_입출고')
        ctx.close()
        b.close()

    print()
    print('쓰기 요청', len(writes), writes[:3])
    print('오류', len(errs), errs[:8])
    print('결과', 'OK' if (not errs and not writes) else 'FAIL')


if __name__ == '__main__':
    main()
