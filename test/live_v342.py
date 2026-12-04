# -*- coding: utf-8 -*-
"""ERP v3.4.2 실서버 읽기 전용 스모크 — 저장·수정·삭제 0건.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/live_v342.py [URL]

확인:
- 캐시 토큰 20261204_3 (css·js 전부) · v34.css / ui-v34.js 실림
- PC 1440: 버튼·분류 탭·툴바 규격이 4화면에서 계산 스타일까지 동일
  · 액션 [+ 입고][+ 해동·이동][+ 출고] = 32px · 6px · 12px/700 · 테두리 #D6DEE9
  · 분류 탭 트랙 = 32px · 6px · #E8EEF6 / 칸 = 26px · 4px · 11.5px
  · [필터][엑셀][열 설정][+ 새 품목] = 32px · 6px · 같은 테두리
  · 유형·기간 칩 = 32px · 6px · 같은 테두리
- 폰 390: v3.4.1 손가락 크기(액션 36px) 유지 · 분류 탭 활성색 PC와 동일
- 1440 · 1280 · 390 가로 넘침 0 · 콘솔 오류 0 · Supabase 쓰기 0
- 금지어(줄돈·받을돈) 0, 분류명 「부자재・기타」 0
- 스크린샷 downloads/erp-v3-4-2-실서버/
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261204_3'
TOKEN = '20261204_3'
OUT = '/workspace/downloads/erp-v3-4-2-실서버'
os.makedirs(OUT, exist_ok=True)
errs, writes, fails = [], [], []

SIGJS = r"""(s) => [...document.querySelectorAll(s)].map(e => {
  var c = getComputedStyle(e), r = e.getBoundingClientRect();
  return { t: (e.innerText || '').trim().replace(/\s+/g, ' ').slice(0, 12),
           h: Math.round(r.height), r: c.borderRadius, fs: c.fontSize, fw: c.fontWeight,
           pad: c.padding, bw: c.borderTopWidth, bd: c.borderTopColor, bg: c.backgroundColor,
           img: c.backgroundImage !== 'none', col: c.color };
})"""


def st(page, sel):
    return page.evaluate(SIGJS, sel)


def key(rows, *fields):
    return [tuple(x[f] for f in fields) for x in rows]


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
    keys = ('h', 'r', 'fs', 'fw', 'pad', 'bw', 'bd')
    S = {}
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        try:
            print('== 실서버', URL)
            page = new_page(b, 1440, 900)

            src = page.evaluate("""() => ({
                css: [...document.querySelectorAll('link[rel=stylesheet]')].map(e => e.getAttribute('href')),
                js: [...document.querySelectorAll('script[src]')].map(e => e.getAttribute('src'))})""")
            allref = src['css'] + src['js']
            bad = [u for u in allref if TOKEN not in u]
            check(not bad, 'css·js 전부 ?v=' + TOKEN, bad[:3])
            check(any('v34.css' in u for u in src['css']), 'v34.css 실림')
            check(any('ui-v34.js' in u for u in src['js']), 'ui-v34.js 실림')

            hdr = page.evaluate("""() => {
                var bar = document.querySelector('.appbar'), cs = getComputedStyle(bar);
                var cta = document.querySelector('#btnQuick');
                return { h: Math.round(bar.getBoundingClientRect().height), bg: cs.backgroundColor,
                         cta: cta ? getComputedStyle(cta).display : 'none',
                         tabs: [...bar.querySelectorAll('.titem')].map(e => e.innerText.trim()) };
            }""")
            check(abs(hdr['h'] - 52) < 1 and hdr['bg'] == 'rgb(10, 21, 38)', '상단 셸 52px 딥네이비', (hdr['h'], hdr['bg']))
            check(hdr['tabs'] == ['오늘 현황', '재고', '입출고', '품목·거래처'], '주 메뉴 4개', hdr['tabs'])
            check(hdr['cta'] == 'none', 'PC 상단 빠른 입고/출고 숨김', hdr['cta'])

            # 재고
            page.click(".titem[data-top='stock']")
            page.wait_for_timeout(1400)
            S['stock_tabs'] = st(page, '.ws .idx .cattabs .cat')
            S['stock_track'] = st(page, '.ws .idx .cattabs')
            S['stock_fbtn'] = st(page, '.ws .idx .fbtn')
            check([x['t'] for x in S['stock_tabs']] == ['전체', '원료육', '완제품', '부재료', '부자재'], '재고 분류 탭 5칸', [x['t'] for x in S['stock_tabs']])
            page.click('.ws .ilist .it')
            page.wait_for_timeout(900)
            S['stock_io'] = st(page, '.doc .acts .io-btn')
            check([x['t'] for x in S['stock_io']] == ['입고', '해동·이동', '출고'], '재고 상세 액션 3개', [x['t'] for x in S['stock_io']])
            check(over(page) == 0, '1440 재고 넘침 0', over(page))
            shot(page, 'pc_01_재고')

            # 입출고
            page.click(".titem[data-top='history']")
            page.wait_for_timeout(1300)
            S['hist_io'] = st(page, '#page .toolbar.iohead .io-btn')
            S['hist_tabs'] = st(page, '#page .filterbar .cattabs .cat')
            S['hist_track'] = st(page, '#page .filterbar .cattabs')
            S['hist_fbtn'] = st(page, '#page .toolbar.iohead .fbtn')
            S['hist_xls'] = st(page, '#page .toolbar.iohead .btn.ghost')
            S['hist_col'] = st(page, '#page .filterbar .btn.ghost')
            S['hist_kind'] = st(page, '#page .filterbar .chip')
            S['hist_period'] = st(page, '#page .chip.period')
            S['hist_date'] = st(page, '#page .periodbar .inp[data-sd]')
            check(page.query_selector('#page table.tbl tbody tr') is not None, '입출고 표 실이력')
            check(over(page) == 0, '1440 입출고 넘침 0', over(page))
            shot(page, 'pc_02_입출고')

            # 오늘 현황
            page.click(".titem[data-top='dash']")
            page.wait_for_timeout(1400)
            S['dash_io'] = st(page, '#page .dact .io-btn')
            S['dash_tabs'] = st(page, '#page .dcat .cattabs .cat')
            S['dash_track'] = st(page, '#page .dcat .cattabs')
            body = page.evaluate("() => document.querySelector('#page').innerText")
            check('오늘 입출고' in body and '소비기한 임박' in body, '오늘 입출고 · 소비기한 임박')
            check(over(page) == 0, '1440 오늘 현황 넘침 0', over(page))
            shot(page, 'pc_03_오늘현황')

            # 품목·거래처
            page.click(".titem[data-top='manage']")
            page.wait_for_timeout(1100)
            S['mg_tabs'] = st(page, '#page .toolbar .cattabs .cat')
            S['mg_track'] = st(page, '#page .toolbar .cattabs')
            S['mg_fbtn'] = st(page, '#page .toolbar .fbtn')
            S['mg_new'] = st(page, '#page .toolbar .btn.sm:not(.fbtn):not(.ghost)')
            check(alltxt(page, '.subtabs .stab') == ['품목', '거래처', '설정', '변경이력'], '품목·거래처 서브탭')
            check([x['t'] for x in S['mg_tabs']] == ['전체', '원료육', '완제품', '부재료', '부자재'], '품목 분류 탭 5칸', [x['t'] for x in S['mg_tabs']])
            check(over(page) == 0, '1440 품목 넘침 0', over(page))
            shot(page, 'pc_04_품목거래처')

            # ---- 100% 통일 (계산 스타일 비교) ----
            io = {k: key(S[k], *keys) for k in ('stock_io', 'hist_io', 'dash_io')}
            check(len(set(map(tuple, io.values()))) == 1, '액션 버튼 규격 3화면 동일', io['hist_io'])
            check(set(io['hist_io'][1:]) == {(32, '6px', '12px', '700', '0px 12px', '1px', 'rgb(214, 222, 233)')},
                  '보조 액션 = 32px · 6px · 12px/700 · #D6DEE9', io['hist_io'][1:])
            check(io['hist_io'][0] == (32, '6px', '12px', '700', '0px 12px', '1px', 'rgb(29, 78, 216)'), '입고 = 같은 규격의 파란 테두리', io['hist_io'][0])
            prim = {k: [x['t'] for x in S[k] if x['img'] or x['col'] == 'rgb(255, 255, 255)'] for k in io}
            check(all(v == ['입고'] for v in prim.values()), '파란 버튼은 3화면 모두 「입고」 하나', prim)

            trk = {k: key(S[k], 'h', 'r', 'pad', 'bw', 'bd', 'bg') for k in ('stock_track', 'hist_track', 'dash_track', 'mg_track')}
            check(len(set(map(tuple, trk.values()))) == 1, '분류 탭 트랙 4화면 동일', trk['mg_track'])
            check(trk['mg_track'][0] == (32, '6px', '2px', '1px', 'rgb(220, 228, 239)', 'rgb(232, 238, 246)'), '트랙 = 32px · 6px · #E8EEF6', trk['mg_track'][0])
            cats = {k: key(S[k], 'h', 'r', 'fs', 'fw', 'pad') for k in ('stock_tabs', 'hist_tabs', 'dash_tabs', 'mg_tabs')}
            off = {k: {t for t in v if t[3] == '600'} for k, v in cats.items()}
            on = {k: {t for t in v if t[3] == '800'} for k, v in cats.items()}
            check(len({frozenset(v) for v in off.values()}) == 1, '분류 탭 비활성 칸 4화면 동일', off)
            check(len({frozenset(v) for v in on.values()}) == 1, '분류 탭 활성 칸 4화면 동일', on)
            check(list(off['mg_tabs'])[0] == (26, '4px', '11.5px', '600', '0px 12px'), '칸 = 26px · 4px · 11.5px/600 · 0 12px', list(off['mg_tabs'])[0])
            onst = {k: [(x['bg'], x['col']) for x in S[k] if x['fw'] == '800'] for k in ('stock_tabs', 'hist_tabs', 'dash_tabs', 'mg_tabs')}
            check(len({str(v) for v in onst.values()}) == 1 and list(onst.values())[0][0] == ('rgb(255, 255, 255)', 'rgb(12, 24, 41)'),
                  '분류 탭 활성 = 흰 배경 · 먹색 (4화면 동일)', onst)

            sec = {'재고 필터': S['stock_fbtn'], '입출고 필터': S['hist_fbtn'], '엑셀': S['hist_xls'],
                   '열 설정': S['hist_col'], '품목 필터': S['mg_fbtn'], '새 품목': S['mg_new']}
            sk = {k: key(v, 'h', 'r', 'fs', 'bw', 'bd') for k, v in sec.items()}
            check(len({tuple(v[0]) for v in sk.values() if v}) == 1, '보조 버튼 6개 규격 동일', sk)
            check(list(sk['엑셀'])[0] == (32, '6px', '12px', '1px', 'rgb(214, 222, 233)'), '보조 버튼 = 32px · 6px · #D6DEE9', list(sk['엑셀'])[0])

            ch = key(S['hist_kind'], 'h', 'r', 'fs', 'bw', 'bd')
            pe = key(S['hist_period'], 'h', 'r', 'fs', 'bw', 'bd')
            check(set(ch) == set(pe) == {(32, '6px', '12px', '1px', 'rgb(187, 211, 247)'), (32, '6px', '12px', '1px', 'rgb(214, 222, 233)')},
                  '유형 칩 · 기간 칩 = 같은 6px 세그먼트 규격', (ch, pe))
            dt = key(S['hist_date'], 'h', 'r')
            check(set(dt) == {(32, '6px')}, '기간 날짜 입력 = 32px · 6px', dt)

            page.set_viewport_size({'width': 1280, 'height': 800})
            page.wait_for_timeout(700)
            page.click(".titem[data-top='stock']")
            page.wait_for_timeout(900)
            check(over(page) == 0, '1280 재고 넘침 0', over(page))
            page.click(".titem[data-top='history']")
            page.wait_for_timeout(900)
            check(over(page) == 0, '1280 입출고 넘침 0', over(page))
            bd = page.evaluate("() => document.body.innerText")
            check('줄돈' not in bd and '받을돈' not in bd, '금지어 줄돈·받을돈 0건')
            check('부자재·기타' not in bd, '분류명 「부자재·기타」 0건')
            page.close()

            # ---- 폰 390 ----
            pg = new_page(b, 390, 844, mobile=True)
            hd = pg.evaluate("""() => {
                var br = document.querySelector('.ab-brand'), nm = document.querySelector('.ab-name');
                return { dir: getComputedStyle(br).flexDirection, nameDir: getComputedStyle(nm).flexDirection,
                         bottom: Math.round(br.getBoundingClientRect().bottom),
                         barBottom: Math.round(document.querySelector('.appbar').getBoundingClientRect().bottom) };
            }""")
            check(hd['dir'] == 'row' and hd['nameDir'] == 'row', '폰 헤더 1줄', hd)
            check(hd['bottom'] <= hd['barBottom'] - 1, '이름이 네이비 바에서 잘리지 않음', (hd['bottom'], hd['barBottom']))

            pg.click(".tabbar button[data-go='dash']")
            pg.wait_for_timeout(1200)
            m_dash = st(pg, '#page .dact .io-btn')
            check([x['t'] for x in m_dash] == ['입고', '해동·이동', '출고'], '폰 오늘 현황 액션 3개', [x['t'] for x in m_dash])
            check(over(pg) == 0, '390 오늘 현황 넘침 0', over(pg))
            shot(pg, 'm_01_오늘현황')

            pg.click(".tabbar button[data-go='stock']")
            pg.wait_for_timeout(1100)
            m_tabs = st(pg, '.ws .idx .cattabs .cat')
            check([x['t'] for x in m_tabs] == ['전체', '원료육', '완제품', '부재료', '부자재'], '폰 재고 분류 탭 5칸', [x['t'] for x in m_tabs])
            check([(x['bg'], x['col']) for x in m_tabs if x['fw'] == '800'] == [('rgb(255, 255, 255)', 'rgb(12, 24, 41)')], '폰 분류 탭 활성색 PC와 동일')
            check(over(pg) == 0, '390 재고목록 넘침 0', over(pg))
            shot(pg, 'm_02_재고목록')
            pg.click('.ws .ilist .it')
            pg.wait_for_timeout(900)
            check(over(pg) == 0, '390 재고 상세 넘침 0', over(pg))
            shot(pg, 'm_03_재고상세')
            pg.click('.ws .doc .mback')
            pg.wait_for_timeout(600)

            pg.click(".tabbar button[data-go='history']")
            pg.wait_for_timeout(1200)
            m_io = st(pg, '#page .toolbar.iohead .io-btn')
            check([x['t'] for x in m_io] == ['입고', '해동·이동', '출고'], '폰 입출고 액션 3개', [x['t'] for x in m_io])
            check({x['h'] for x in m_io} == {36} and {x['r'] for x in m_io} == {'8px'}, '폰 액션 36px · 8px 유지(v3.4.1 그대로)', [(x['h'], x['r']) for x in m_io])
            check(over(pg) == 0, '390 입출고 넘침 0', over(pg))
            shot(pg, 'm_04_입출고')

            pg.click('#page .iohead .fbtn')
            pg.wait_for_timeout(900)
            sheet = pg.evaluate("() => (document.querySelector('.sheet')||{}).innerText || ''")
            check('유형' in sheet and '분류' in sheet and '기간' in sheet, '폰 필터 시트 = 유형·분류·기간')
            check([x['t'] for x in st(pg, '.sheet .cattabs .cat')] == ['전체', '원료육', '완제품', '부재료', '부자재'], '필터 시트 분류 탭 5칸')
            check(over(pg) == 0, '390 필터 시트 넘침 0', over(pg))
            shot(pg, 'm_05_입출고필터시트')
            pg.keyboard.press('Escape')
            pg.wait_for_timeout(500)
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
