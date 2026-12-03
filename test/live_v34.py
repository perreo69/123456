# -*- coding: utf-8 -*-
"""ERP v3.4 실서버 읽기 전용 스모크 — 저장·수정·삭제 0건.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/live_v34.py [URL]

확인:
- 캐시 토큰 20261204_1 (css·js 전부) · v34.css / ui-v34.js 실림
- 상단 딥네이비 셸 52px · 왼쪽 사이드바 0 · 주 메뉴 4개 · 빠른 입출고 · ⌘K · 알림 · 사용자
- 재고 2패널(인덱스 380px) · 품목 클릭 → 상세 · 보유 로트 · FIFO · 실제 이력만
- 오늘 현황 히어로(원료육 kg · 냉동/냉장 비중) · 입출고 4버튼·기간·필터 · 품목·거래처 서브탭
- 폰 390 목록 → 상세 → ← 목록 · 하단 4탭
- 1440 · 1280 · 390 가로 넘침 0, 콘솔 오류 0, Supabase 쓰기(POST·PATCH·DELETE·RPC) 0건
- 금지어(줄돈·받을돈) 0건
- 스크린샷 downloads/erp-v3-4-실서버/
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261204_1'
TOKEN = '20261204_1'
OUT = '/workspace/downloads/erp-v3-4-실서버'
os.makedirs(OUT, exist_ok=True)
errs, writes, fails = [], [], []


def login(page):
    page.fill('#liEmail', 'perreo@nate.com')
    page.fill('#liPw', '123456')
    page.click('#btnLogin')
    page.wait_for_selector('#appView:not(.hidden)', timeout=60000)
    ready(page)


def ready(page):
    for _ in range(90):
        if page.evaluate("() => (window.App && App.S.booted) ? App.S.ST.lots.length : 0") > 0:
            break
        page.wait_for_timeout(400)
    page.wait_for_timeout(1800)


def shot(page, name):
    path = os.path.join(OUT, name + '.png')
    page.screenshot(path=path)
    print('  캡처', path)


def over(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def check(cond, label, extra=''):
    print(('  [OK]   ' if cond else '  [FAIL] ') + str(label) + (('  ' + str(extra)) if extra != '' else ''))
    if not cond:
        fails.append('FAIL:' + str(label))


def watch(page, tag):
    def on_req(req):
        if 'supabase.co' not in req.url:
            return
        if '/auth/v1/' in req.url:
            return
        if '/rest/v1/rpc/' in req.url or req.method in ('POST', 'PATCH', 'DELETE', 'PUT'):
            writes.append((tag, req.method, req.url.split('supabase.co')[-1][:120]))
    page.on('request', on_req)


def new_page(b, w, h, mobile=False):
    page = b.new_page(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile)
    page.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
    page.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
    watch(page, '%dx%d' % (w, h))
    page.goto(URL, wait_until='domcontentloaded')
    page.wait_for_timeout(500)
    login(page)
    return page


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        try:
            print('== 실서버', URL)
            page = new_page(b, 1440, 900)

            # 1. 캐시 토큰
            src = page.evaluate("""() => ({
                css: [...document.querySelectorAll('link[rel=stylesheet]')].map(e => e.getAttribute('href')),
                js: [...document.querySelectorAll('script[src]')].map(e => e.getAttribute('src'))
            })""")
            allref = src['css'] + src['js']
            bad = [u for u in allref if TOKEN not in u]
            check(not bad, 'css·js 전부 ?v=' + TOKEN, bad[:3])
            check(any('v34.css' in u for u in src['css']), 'v34.css 실림')
            check(any('ui-v34.js' in u for u in src['js']), 'ui-v34.js 실림')
            check(any('ui-v34.js' in u for u in src['js']) and '20261204' in URL, '새 캐시 우회 주소로 접속')

            # 2. 셸
            hdr = page.evaluate("""() => {
                var bar = document.querySelector('.appbar'), cs = getComputedStyle(bar);
                var side = document.querySelector('.side');
                return { h: Math.round(bar.getBoundingClientRect().height), bg: cs.backgroundColor,
                         side: side ? getComputedStyle(side).display : 'none',
                         tabs: [...bar.querySelectorAll('.titem')].map(e => e.innerText.trim()),
                         cta: !!document.querySelector('#btnQuick'), srch: !!document.querySelector('#abSearch'),
                         bell: !!document.querySelector('#btnBell') };
            }""")
            check(abs(hdr['h'] - 52) < 1 and hdr['bg'] == 'rgb(10, 21, 38)', '상단 딥네이비 셸 52px', (hdr['h'], hdr['bg']))
            check(hdr['side'] == 'none', '왼쪽 사이드바 없음')
            check(hdr['tabs'] == ['오늘 현황', '재고', '입출고', '품목·거래처'], '주 메뉴 4개', hdr['tabs'])
            check(hdr['cta'] and hdr['srch'] and hdr['bell'], '빠른 입출고 · ⌘K · 알림')

            # 3. 재고 2패널
            page.click(".titem[data-top='stock']")
            page.wait_for_timeout(1200)
            geo = page.evaluate("""() => {
                var a = document.querySelector('.ws .idx'), d = document.querySelector('.ws .doc');
                if (!a || !d) return null;
                return [Math.round(a.getBoundingClientRect().width), Math.round(d.getBoundingClientRect().left),
                        document.querySelectorAll('.ws .ilist .it').length,
                        document.querySelectorAll('.ws .doc table.lt tbody tr').length];
            }""")
            check(geo is not None, '재고 2패널 존재')
            check(geo and abs(geo[0] - 380) <= 2 and geo[1] >= 379, '인덱스 380px · 상세는 오른쪽', geo and geo[:2])
            check(geo and geo[2] > 0, '품목 인덱스에 실재고 품목', geo and geo[2])

            first = page.evaluate("""() => {
                var b = document.querySelector('.ws .ilist .it');
                return b ? { name: b.querySelector('.nm b').innerText, key: b.getAttribute('data-v') } : null;
            }""")
            page.click(".ws .ilist .it:nth-child(1) , .ws .ilist li:nth-child(1) .it")
            page.wait_for_timeout(900)
            doc = page.evaluate("""() => {
                var d = document.querySelector('.ws .doc');
                return { title: (d.querySelector('.tl h1') || {}).innerText || '',
                         lots: d.querySelectorAll('table.lt tbody tr').length,
                         fifo: !!d.querySelector('.fifo'), fgo: !!d.querySelector('.fgo'),
                         tl: (d.querySelector('.evs') || {}).innerText || '',
                         acts: [...d.querySelectorAll('.acts .btn')].map(e => e.innerText.trim()) };
            }""")
            check(doc['title'] != '', '품목 클릭 → 상세 제목', doc['title'])
            check(doc['lots'] > 0, '보유 로트 표', doc['lots'])
            check(doc['fifo'] and doc['fgo'], 'FIFO 카드 · [이 로트로 출고]')
            check(doc['acts'][:3] == ['출고', '해동·이동', '입고'], '상세 [출고][해동·이동][입고]', doc['acts'])
            check(('입고' in doc['tl']) or ('기록이 없습니다' in doc['tl']), '최근 입출고 = 실제 이력', doc['tl'].replace('\n', ' | ')[:70])
            check(over(page) == 0, '1440 재고 넘침 0', over(page))
            shot(page, 'pc_01_재고_마스터디테일')

            # 용어
            body = page.evaluate("() => document.body.innerText")
            check('줄돈' not in body and '받을돈' not in body, '금지어 줄돈·받을돈 0건')

            # 4. 입출고
            page.click(".titem[data-top='history']")
            page.wait_for_timeout(1000)
            bar = page.evaluate("() => (document.querySelector('#page .toolbar') || {}).innerText || ''")
            check(all(k in bar for k in ['입고', '해동', '출고', '엑셀']), '입출고 [+ 입고][+ 해동·이동][+ 출고][엑셀]', bar.replace('\n', ' ')[:60])
            per = page.evaluate("() => [...document.querySelectorAll('#page .chip.period')].map(e => e.innerText.trim())")
            check(per == ['오늘', '이번주', '이번달', '전체'], '기간 프리셋', per)
            check(page.query_selector('#page .fbtn') is not None, '검색 조건 [필터]')
            rows = page.evaluate("() => document.querySelectorAll('#page table.tbl tbody tr').length")
            check(rows > 0, '입출고 실이력 줄', rows)
            check(over(page) == 0, '1440 입출고 넘침 0', over(page))
            shot(page, 'pc_02_입출고')

            # 5. 오늘 현황
            page.click(".titem[data-top='dash']")
            page.wait_for_timeout(1200)
            hero = page.evaluate("() => (document.querySelector('.dh34') || {}).innerText || ''")
            check('오늘 현황' in hero and 'kg' in hero, '오늘 현황 히어로 · 원료육 kg', hero.replace('\n', ' | ')[:80])
            check('냉동' in hero and '냉장' in hero, '냉동/냉장 비중')
            check(over(page) == 0, '1440 오늘 현황 넘침 0', over(page))
            shot(page, 'pc_03_오늘현황')

            # 6. 품목·거래처 서브탭
            page.click(".titem[data-top='manage']")
            page.wait_for_timeout(900)
            tabs = page.evaluate("() => [...document.querySelectorAll('.subtabs .stab')].map(e => e.innerText.trim())")
            check(tabs == ['품목', '거래처', '설정', '변경이력'], '품목·거래처 서브탭 4개', tabs)

            # 7. 1280 넘침
            page.set_viewport_size({'width': 1280, 'height': 800})
            page.wait_for_timeout(600)
            page.click(".titem[data-top='stock']")
            page.wait_for_timeout(900)
            check(over(page) == 0, '1280 재고 넘침 0', over(page))
            page.close()

            # 8. 폰 390
            pg = new_page(b, 390, 844, mobile=True)
            tb = pg.evaluate("""() => {
                var t = document.querySelector('.tabbar');
                return { d: getComputedStyle(t).display,
                         items: [...t.querySelectorAll('button')].map(e => e.innerText.trim()) };
            }""")
            check(tb['d'] == 'grid' and tb['items'] == ['오늘 현황', '재고', '입출고', '더보기'], '폰 하단 4탭', tb['items'])
            check(over(pg) == 0, '390 넘침 0', over(pg))
            pg.click(".tabbar button[data-go='stock']")
            pg.wait_for_timeout(1200)
            check(pg.evaluate("() => getComputedStyle(document.querySelector('.ws .doc')).display") == 'none', '폰 재고 = 목록만')
            n = pg.evaluate("() => document.querySelectorAll('.ws .ilist .it').length")
            check(n > 0, '폰 품목 목록', n)
            check(over(pg) == 0, '390 목록 넘침 0', over(pg))
            shot(pg, 'm_01_재고목록')

            pg.click(".ws .ilist .it")
            pg.wait_for_timeout(900)
            check(pg.evaluate("() => getComputedStyle(document.querySelector('.ws .doc')).display") != 'none', '폰 품목 탭 → 상세')
            check(pg.is_visible('.ws .doc .mback'), '상세 ← 목록 버튼')
            cards = pg.evaluate("() => document.querySelectorAll('.ws .doc .lotc, .ws .doc table.lt tbody tr').length")
            check(cards > 0, '폰 상세 로트', cards)
            check(over(pg) == 0, '390 상세 넘침 0', over(pg))
            shot(pg, 'm_02_재고상세')
            pg.click('.ws .doc .mback')
            pg.wait_for_timeout(600)
            check(pg.evaluate("() => getComputedStyle(document.querySelector('.ws .doc')).display") == 'none', '← 목록 복귀')
            pg.close()
        finally:
            b.close()

    print()
    print('  쓰기 시도', len(writes), writes[:5])
    print('  콘솔 오류', len(errs), errs[:5])
    if writes:
        fails.append('쓰기 %d건' % len(writes))
    if errs:
        fails.append('콘솔 오류 %d건' % len(errs))
    if fails:
        print('\n실패 %d:' % len(fails))
        for f in fails:
            print('  -', f)
        sys.exit(1)
    print('\n전부 통과')


if __name__ == '__main__':
    main()
