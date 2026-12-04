# -*- coding: utf-8 -*-
"""ERP v3.4.1 실서버 읽기 전용 스모크 — 저장·수정·삭제 0건.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/live_v341.py [URL]

확인:
- 캐시 토큰 20261204_2 (css·js 전부) · v34.css / ui-v34.js 실림
- PC 1440: 상단 셸 52px · 화면 안 액션 [+ 입고][+ 해동·이동][+ 출고] 순서·높이(32px) 통일
  · 분류 탭 5칸(전체·원료육·완제품·부재료·부자재) 통일 · [필터] 박스 버튼 통일
  · 오늘 현황 중복 카드 0 · 재고 FIFO · 입출고 표
- 폰 390: 헤더 1줄 · 입출고 액션 1줄+검색 1줄 · 필터 시트(유형·분류·기간) · 적용 칩
  · 재고 상세 FIFO가 로트 위 · 로트 카드 출고 · 더보기 = 7개 메뉴(v3.3.1 0)
- 1440 · 1280 · 390 가로 넘침 0, 콘솔 오류 0, Supabase 쓰기(POST·PATCH·DELETE·RPC) 0
- 금지어(줄돈·받을돈) 0, 분류명 부자재·기타 0
- 스크린샷 downloads/erp-v3-4-1-실서버/
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261204_2'
TOKEN = '20261204_2'
OUT = '/workspace/downloads/erp-v3-4-1-실서버'
os.makedirs(OUT, exist_ok=True)
errs, writes, fails = [], [], []


def login(page):
    page.fill('#liEmail', 'perreo@nate.com')
    page.fill('#liPw', '123456')
    page.click('#btnLogin')
    page.wait_for_selector('#appView:not(.hidden)', timeout=90000)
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


def alltxt(page, sel):
    return page.evaluate("(s) => [...document.querySelectorAll(s)].map(e => e.innerText.trim().replace(/\\s+/g,' '))", sel)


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
            check(any('ui-v24.js' in u for u in src['js']), 'ui-v24.js 실림')

            # 2. 셸
            hdr = page.evaluate("""() => {
                var bar = document.querySelector('.appbar'), cs = getComputedStyle(bar);
                var cta = document.querySelector('#btnQuick');
                return { h: Math.round(bar.getBoundingClientRect().height), bg: cs.backgroundColor,
                         cta: cta ? getComputedStyle(cta).display : 'none',
                         tabs: [...bar.querySelectorAll('.titem')].map(e => e.innerText.trim()) };
            }""")
            check(abs(hdr['h'] - 52) < 1 and hdr['bg'] == 'rgb(10, 21, 38)', '상단 셸 52px 딥네이비', (hdr['h'], hdr['bg']))
            check(hdr['tabs'] == ['오늘 현황', '재고', '입출고', '품목·거래처'], '주 메뉴 4개', hdr['tabs'])
            check(hdr['cta'] == 'none', 'PC 상단 빠른 입고/출고 숨김(화면 액션과 중복 0)', hdr['cta'])

            # 3. 재고 — 분류 탭 · 필터 · 상세 액션
            page.click(".titem[data-top='stock']")
            page.wait_for_timeout(1400)
            cats = alltxt(page, '.ws .idx .cattabs .cat')
            check(cats == ['전체', '원료육', '완제품', '부재료', '부자재'], '재고 분류 탭 5칸', cats)
            check(page.query_selector('.ws .idx .fbtn') is not None, '재고 [필터] 박스 버튼')
            page.click('.ws .ilist .it')
            page.wait_for_timeout(900)
            doc = page.evaluate("""() => {
                var d = document.querySelector('.ws .doc');
                var bs = [...d.querySelectorAll('.acts .io-btn')];
                return { acts: bs.map(e => e.innerText.trim()), h: bs.map(e => Math.round(e.getBoundingClientRect().height)),
                         fifo: !!d.querySelector('.fifo'), lots: d.querySelectorAll('table.lt tbody tr').length };
            }""")
            check(doc['acts'] == ['입고', '해동·이동', '출고'], '상세 액션 순서 = 입고 → 해동·이동 → 출고', doc['acts'])
            check(len(set(doc['h'])) == 1 and doc['h'][0] == 32, '상세 액션 높이 32px 통일', doc['h'])
            check(doc['fifo'] and doc['lots'] > 0, 'FIFO 카드 · 보유 로트', (doc['fifo'], doc['lots']))
            check(over(page) == 0, '1440 재고 넘침 0', over(page))
            shot(page, 'pc_01_재고')

            # 4. 입출고
            page.click(".titem[data-top='history']")
            page.wait_for_timeout(1200)
            hb = page.evaluate("""() => {
                var t = document.querySelector('#page .toolbar.iohead');
                var bs = [...t.querySelectorAll('.io-btn')];
                return { acts: bs.map(e => e.innerText.trim()), h: bs.map(e => Math.round(e.getBoundingClientRect().height)),
                         fbtn: 'fbtn' in ((t.querySelector('.fbtn')||{}).classList || {}),
                         rows: document.querySelectorAll('#page table.tbl tbody tr').length };
            }""")
            check(hb['acts'] == ['입고', '해동·이동', '출고'], '입출고 액션 순서 동일', hb['acts'])
            check(len(set(hb['h'])) == 1 and hb['h'][0] == 32, '입출고 액션 높이 32px 동일', hb['h'])
            check(hb['fbtn'], '입출고 [필터] 같은 박스 버튼')
            c2 = alltxt(page, '#page .cattabs .cat')
            check(c2 == ['전체', '원료육', '완제품', '부재료', '부자재'], '입출고 분류 탭 5칸 동일', c2)
            check(hb['rows'] > 0, '입출고 실이력 줄', hb['rows'])
            check(over(page) == 0, '1440 입출고 넘침 0', over(page))
            shot(page, 'pc_02_입출고')

            # 5. 오늘 현황
            page.click(".titem[data-top='dash']")
            page.wait_for_timeout(1400)
            body = page.evaluate("() => document.querySelector('#page').innerText")
            check('4대 분류 재고' not in body, '중복 「4대 분류 재고」 카드 없음')
            check('오늘 입출고' in body and '소비기한 임박' in body, '오늘 입출고 · 소비기한 임박')
            check(alltxt(page, '#page .dact .io-btn') == ['입고', '해동·이동', '출고'], '오늘 현황 액션도 같은 3개')
            check(over(page) == 0, '1440 오늘 현황 넘침 0', over(page))
            shot(page, 'pc_03_오늘현황')

            # 6. 품목·거래처
            page.click(".titem[data-top='manage']")
            page.wait_for_timeout(1000)
            tabs = alltxt(page, '.subtabs .stab')
            check(tabs == ['품목', '거래처', '설정', '변경이력'], '품목·거래처 서브탭', tabs)
            ic = alltxt(page, '#page .cattabs .cat')
            check(ic == ['전체', '원료육', '완제품', '부재료', '부자재'], '품목 분류 탭 5칸 동일', ic)
            shot(page, 'pc_04_품목거래처')

            page.set_viewport_size({'width': 1280, 'height': 800})
            page.wait_for_timeout(600)
            page.click(".titem[data-top='stock']")
            page.wait_for_timeout(900)
            check(over(page) == 0, '1280 재고 넘침 0', over(page))
            bd = page.evaluate("() => document.body.innerText")
            check('줄돈' not in bd and '받을돈' not in bd, '금지어 줄돈·받을돈 0건')
            check('부자재·기타' not in bd, '분류명 부자재·기타 0건')
            page.close()

            # 7. 폰 390
            pg = new_page(b, 390, 844, mobile=True)
            hd = pg.evaluate("""() => {
                var bar = document.querySelector('.appbar'), br = document.querySelector('.ab-brand');
                return { dir: getComputedStyle(br).flexDirection,
                         nameDir: getComputedStyle(document.querySelector('.ab-name')).flexDirection,
                         brandH: Math.round(br.getBoundingClientRect().height),
                         barH: Math.round(bar.getBoundingClientRect().height),
                         bottom: Math.round(br.getBoundingClientRect().bottom),
                         barBottom: Math.round(bar.getBoundingClientRect().bottom) };
            }""")
            check(hd['dir'] == 'row' and hd['nameDir'] == 'row', '폰 헤더 로고·이름 1줄', hd)
            check(hd['bottom'] <= hd['barBottom'] - 1, '이름이 네이비 바에서 잘리지 않음', (hd['bottom'], hd['barBottom']))

            pg.click(".tabbar button[data-go='dash']")
            pg.wait_for_timeout(1200)
            body = pg.evaluate("() => document.querySelector('#page').innerText")
            check('4대 분류 재고' not in body, '폰 오늘 현황 중복 없음')
            check(over(pg) == 0, '390 오늘 현황 넘침 0', over(pg))
            shot(pg, 'm_01_오늘현황')

            pg.click(".tabbar button[data-go='stock']")
            pg.wait_for_timeout(1200)
            check(over(pg) == 0, '390 재고목록 넘침 0', over(pg))
            shot(pg, 'm_02_재고목록')
            pg.click('.ws .ilist .it')
            pg.wait_for_timeout(1000)
            d = pg.evaluate("""() => {
                var doc = document.querySelector('.ws .doc');
                var top = doc.querySelector('.fifo-top'), lots = doc.querySelector('.lots');
                var bs = [...doc.querySelectorAll('.acts .io-btn')];
                return { fifo: !!top, fy: top ? Math.round(top.getBoundingClientRect().y) : -1,
                         ly: lots ? Math.round(lots.getBoundingClientRect().y) : -1,
                         acts: bs.map(e => e.innerText.trim()), h: bs.map(e => Math.round(e.getBoundingClientRect().height)),
                         lotBtn: doc.querySelectorAll('.lotc .lc-a .btn').length,
                         cta: getComputedStyle(document.querySelector('#btnQuick')).display };
            }""")
            check(d['fifo'] and d['fy'] < d['ly'], '폰 상세 FIFO가 로트보다 위', (d['fy'], d['ly']))
            check(d['acts'] == ['입고', '해동·이동', '출고'], '폰 상세 액션 순서 동일', d['acts'])
            check(d['lotBtn'] > 0, '로트 카드에서 바로 출고', d['lotBtn'])
            check(d['cta'] == 'none', '상세에서 상단 + 숨김', d['cta'])
            check(over(pg) == 0, '390 상세 넘침 0', over(pg))
            shot(pg, 'm_03_재고상세')
            pg.click('.ws .doc .mback')
            pg.wait_for_timeout(600)

            pg.click(".tabbar button[data-go='history']")
            pg.wait_for_timeout(1200)
            geo = pg.evaluate("""() => {
                var head = document.querySelector('#page .iohead'), first = document.querySelector('#page .mcard');
                return { h: head ? Math.round(head.getBoundingClientRect().height) : -1,
                         y: first ? Math.round(first.getBoundingClientRect().y) : -1,
                         n: document.querySelectorAll('#page .mcard').length,
                         top: getComputedStyle(document.querySelector('.topbar')).display };
            }""")
            check(0 < geo['h'] < 60 and 0 < geo['y'] < 500, '폰 입출고 = 액션 1줄 + 내역 바로 보임', (geo['h'], geo['y']))
            check(geo['n'] > 0, '폰 입출고 내역', geo['n'])
            check(over(pg) == 0, '390 입출고 넘침 0', over(pg))
            shot(pg, 'm_04_입출고')

            pg.click('#page .iohead .fbtn')
            pg.wait_for_timeout(900)
            sh = pg.evaluate("() => (document.querySelector('.sheet')||{}).innerText || ''")
            check('유형' in sh and '분류' in sh and '기간' in sh, '필터 시트 = 유형·분류·기간', sh.replace('\n', ' | ')[:70])
            check(alltxt(pg, '.sheet .cattabs .cat') == ['전체', '원료육', '완제품', '부재료', '부자재'], '필터 시트 분류 탭 동일')
            check(over(pg) == 0, '390 필터 시트 넘침 0', over(pg))
            shot(pg, 'm_05_입출고필터시트')
            pg.keyboard.press('Escape')
            pg.wait_for_timeout(400)

            pg.click(".tabbar button[data-go='more']")
            pg.wait_for_timeout(1000)
            rows = alltxt(pg, '.menupage .menurow .tx b')
            check(rows[:7] == ['오늘 현황', '재고', '입출고', '품목', '거래처', '변경이력', '설정'], '더보기 = v3.4 메뉴 7개', rows[:7])
            check(pg.evaluate("() => !document.body.innerText.includes('v3.3.1')"), 'v3.3.1 잔재 0')
            check(over(pg) == 0, '390 더보기 넘침 0', over(pg))
            shot(pg, 'm_06_더보기')

            # 8. 입력 시트 — 계속 입력 옵션(저장은 하지 않는다)
            pg.click('.appbar .ab-cta')
            pg.wait_for_timeout(600)
            pg.click('#popHost [data-v="in"]')
            pg.wait_for_timeout(900)
            check(pg.query_selector('.sheet #inGo') is not None, '입고 시트에 「저장 후 계속」', '')
            check(pg.query_selector('.sheet [data-mo="brandorigin"]') is not None, '원료육 입고 = 브랜드·원산지')
            pg.keyboard.press('Escape')
            pg.wait_for_timeout(400)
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
