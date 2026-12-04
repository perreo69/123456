# -*- coding: utf-8 -*-
"""ERP v3.5.1 실서버 읽기 전용 스모크 — 저장·수정·삭제 0건.

  python3 test/live_v351.py [URL]

확인:
- index.html css·js 전부 ?v=20261204_5 (Google Fonts 링크 제외)
- Google Fonts Noto Sans KR(400;500;600;700;800, display=swap) 링크 실림
- document.fonts.check 로 Noto Sans KR 실제 로드 (400·600·700·800) · gstatic woff2 수신
- 본문 계산 스타일 font-family 첫 칸 = "Noto Sans KR"
- 폰 390: 자간 -.012em · 숫자 고정폭(tnum) 시안 1번과 동일
- 1440 · 1280 · 390 · 360 가로 넘침 0 · 콘솔 오류 0 · Supabase 쓰기 0
- 금지어(줄돈·받을돈) 0
- 스크린샷 downloads/erp-v3-5-1-실서버/
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261204_5'
TOKEN = '20261204_5'
OUT = '/workspace/downloads/erp-v3-5-1-실서버'
os.makedirs(OUT, exist_ok=True)
errs, writes, fails, fonts_dl = [], [], [], []

SIGJS = r"""(s) => [...document.querySelectorAll(s)].map(e => {
  var c = getComputedStyle(e), r = e.getBoundingClientRect();
  return { t: (e.innerText || '').trim().replace(/\s+/g, ' ').slice(0, 12),
           h: Math.round(r.height), r: c.borderRadius, fs: c.fontSize, fw: c.fontWeight,
           ls: c.letterSpacing, ff: c.fontFamily.split(',')[0].replace(/"/g, ''),
           pad: c.padding, col: c.color };
})"""


def st(page, sel):
    return page.evaluate(SIGJS, sel)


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


def font_state(page):
    return page.evaluate("""() => ({
        family: getComputedStyle(document.body).fontFamily,
        ls: getComputedStyle(document.body).letterSpacing,
        fs: getComputedStyle(document.body).fontSize,
        feat: getComputedStyle(document.body).fontFeatureSettings,
        vnum: getComputedStyle(document.body).fontVariantNumeric,
        check: {
            400: document.fonts.check('400 16px "Noto Sans KR"', '가나다'),
            500: document.fonts.check('500 16px "Noto Sans KR"', '가나다'),
            600: document.fonts.check('600 16px "Noto Sans KR"', '가나다'),
            700: document.fonts.check('700 16px "Noto Sans KR"', '가나다'),
            800: document.fonts.check('800 16px "Noto Sans KR"', '가나다')
        },
        faces: [...document.fonts].filter(f => f.family.replace(/"/g, '') === 'Noto Sans KR')
                 .reduce((a, f) => { a[f.weight + '/' + f.status] = (a[f.weight + '/' + f.status] || 0) + 1; return a; }, {})
    })""")


def watch(page, tag):
    def on_req(req):
        u = req.url
        if 'fonts.gstatic.com' in u:
            fonts_dl.append((tag, u.rsplit('/', 1)[-1][:40]))
        if 'supabase.co' not in u:
            return
        if '/auth/v1/' in u:
            return
        if '/rest/v1/rpc/' in u or req.method in ('POST', 'PATCH', 'DELETE', 'PUT'):
            writes.append((tag, req.method, u.split('supabase.co')[-1][:120]))
    page.on('request', on_req)


def new_page(b, w, h, mobile=False):
    page = b.new_page(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile)
    page.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
    page.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
    watch(page, '%dx%d' % (w, h))
    page.goto(URL, wait_until='domcontentloaded')
    page.wait_for_timeout(500)
    login(page)
    page.evaluate("() => document.fonts.ready")
    page.wait_for_timeout(600)
    return page


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        try:
            print('== 실서버', URL)

            # ---------- PC 1440 ----------
            page = new_page(b, 1440, 900)
            links = page.evaluate("""() => [...document.querySelectorAll('link[rel=stylesheet]')].map(e => e.href)""")
            local = [u for u in links if 'fonts.googleapis.com' not in u]
            bad = [u for u in local if TOKEN not in u]
            check(not bad, '로컬 css 전부 ?v=' + TOKEN, bad[:3])
            js = page.evaluate("""() => [...document.querySelectorAll('script[src]')].map(e => e.getAttribute('src'))""")
            badj = [u for u in js if TOKEN not in u]
            check(not badj, 'js 전부 ?v=' + TOKEN, badj[:3])
            gf = [u for u in links if 'fonts.googleapis.com' in u]
            check(len(gf) == 1 and 'Noto+Sans+KR' in gf[0] and 'display=swap' in gf[0]
                  and all(str(w) in gf[0] for w in (400, 500, 600, 700, 800)), 'Google Fonts Noto Sans KR 400;500;600;700;800 + display=swap', gf)

            f = font_state(page)
            print('  body font:', f['family'][:70])
            page.evaluate("() => Promise.all([400, 500, 600, 700, 800].map(w => document.fonts.load(w + ' 16px \"Noto Sans KR\"', '가나다0123')))")
            page.wait_for_timeout(1200)
            f = font_state(page)
            check(f['family'].replace('"', '').split(',')[0].strip() == 'Noto Sans KR', '본문 font-family 첫 칸 = Noto Sans KR', f['family'].split(',')[0])
            check(all(f['check'].values()), 'document.fonts.check 400·500·600·700·800 전부 로드', f['check'])
            loaded = {k: v for k, v in f['faces'].items() if k.endswith('loaded')}
            check(len(loaded) >= 5, 'Noto Sans KR @font-face loaded (가중치 5종)', f['faces'])
            check(len(set(x[1] for x in fonts_dl if x[0] == '1440x900')) > 0, 'fonts.gstatic.com woff2 실제 수신', len(fonts_dl))
            num_feat = page.evaluate("() => getComputedStyle(document.querySelector('.num') || document.body).fontFeatureSettings")
            ls_pc = page.evaluate("() => getComputedStyle(document.body).letterSpacing")
            check(ls_pc == '-0.078px', 'PC 본문 자간 -.006em 그대로 (v3.4.2 규격 불변)', ls_pc)

            page.click(".titem[data-top='stock']")
            page.wait_for_timeout(1300)
            page.click('.ws .ilist .it')
            page.wait_for_timeout(900)
            io = st(page, '.doc .acts .io-btn')
            check([x['t'] for x in io] == ['입고', '해동·이동', '출고'], 'PC 재고 상세 액션 3개', [x['t'] for x in io])
            ios = st(page, '.doc .acts .io-btn')
            check({x['ff'] for x in ios} == {'Noto Sans KR'}, 'PC 버튼도 Noto Sans KR', {x['ff'] for x in ios})
            check({x['h'] for x in ios} == {32} and {x['r'] for x in ios} == {'6px'}, 'PC 액션 32px · 6px 유지 (v3.4.2 규격)', [(x['h'], x['r']) for x in ios])
            check(over(page) == 0, '1440 재고 넘침 0', over(page))
            shot(page, 'pc_01_재고')

            page.click(".titem[data-top='history']")
            page.wait_for_timeout(1300)
            check(page.query_selector('#page table.tbl tbody tr') is not None, 'PC 입출고 표 실이력')
            check(over(page) == 0, '1440 입출고 넘침 0', over(page))
            shot(page, 'pc_02_입출고')

            page.set_viewport_size({'width': 1280, 'height': 800})
            page.wait_for_timeout(800)
            check(over(page) == 0, '1280 입출고 넘침 0', over(page))
            page.click(".titem[data-top='stock']")
            page.wait_for_timeout(900)
            check(over(page) == 0, '1280 재고 넘침 0', over(page))
            body_txt = page.evaluate("() => document.body.innerText")
            check('줄돈' not in body_txt and '받을돈' not in body_txt, '금지어 줄돈·받을돈 0건')
            page.close()

            # ---------- 폰 390 ----------
            pg = new_page(b, 390, 844, mobile=True)
            pg.evaluate("() => Promise.all([400, 500, 600, 700, 800].map(w => document.fonts.load(w + ' 16px \"Noto Sans KR\"', '가나다0123')))")
            pg.wait_for_timeout(1200)
            f = font_state(pg)
            print('  폰 body letter-spacing:', f['ls'], '· font-size', f['fs'], '· tnum', f['feat'], '·', f['vnum'])
            check(f['family'].replace('"', '').split(',')[0].strip() == 'Noto Sans KR', '폰 본문 font-family = Noto Sans KR', f['family'].split(',')[0])
            check(all(f['check'].values()), '폰 document.fonts.check 5종 로드', f['check'])
            check(f['ls'] == '-0.156px', '폰 본문 자간 -.012em (13px→-0.156px)', f['ls'])
            check('tnum' in f['feat'] and 'tabular-nums' in f['vnum'], '폰 본문 숫자 고정폭 tabular-nums', (f['feat'], f['vnum']))
            check(f['fs'] == '13px', '폰 본문 13px 유지', f['fs'])

            pg.click(".tabbar button[data-go='stock']")
            pg.wait_for_timeout(1200)
            tabs = st(pg, '.ws .idx .cattabs .cat')
            check([x['t'] for x in tabs] == ['전체', '원료육', '완제품', '부재료', '부자재'], '폰 재고 분류 탭 5칸', [x['t'] for x in tabs])
            check([(x['bg'] if 'bg' in x else '', x['col']) for x in tabs if x['fw'] == '800'] != [], '폰 분류 탭 활성칸 있음')
            check(over(pg) == 0, '390 재고목록 넘침 0', over(pg))
            shot(pg, 'm_02_재고목록')

            pg.click(".tabbar button[data-go='history']")
            pg.wait_for_timeout(1300)
            m_io = st(pg, '#page .qa .io-btn')
            check([x['t'] for x in m_io] == ['입고', '해동·이동', '출고'], '폰 입출고 액션 3개', [x['t'] for x in m_io])
            check({x['h'] for x in m_io} == {38} and {x['r'] for x in m_io} == {'8px'}, '폰 액션 38px · 8px (시안 1번 v3.5 규격)', [(x['h'], x['r']) for x in m_io])
            check({x['ff'] for x in m_io} == {'Noto Sans KR'}, '폰 버튼도 Noto Sans KR', {x['ff'] for x in m_io})
            check(over(pg) == 0, '390 입출고 넘침 0', over(pg))
            shot(pg, 'm_04_입출고')

            pg.screenshot(path=os.path.join(OUT, 'm_06_글씨체_확대.png'),
                          clip={'x': 0, 'y': 150, 'width': 390, 'height': 320})
            print('  캡처', os.path.join(OUT, 'm_06_글씨체_확대.png'))

            pg.set_viewport_size({'width': 360, 'height': 780})
            pg.wait_for_timeout(900)
            check(over(pg) == 0, '360 입출고 넘침 0', over(pg))
            pg.click(".tabbar button[data-go='stock']")
            pg.wait_for_timeout(1000)
            check(over(pg) == 0, '360 재고목록 넘침 0', over(pg))
            pg.close()
        finally:
            b.close()

    print()
    print('  폰트 파일 수신', len(fonts_dl), fonts_dl[:4])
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
