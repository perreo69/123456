# -*- coding: utf-8 -*-
"""ERP v3.5.4 실서버 읽기 전용 스모크 — 저장·수정·삭제 0건.

  python3 test/live_v354.py [URL]

확인:
- index.html css·js 전부 ?v=20261205_2 (Google Fonts 링크 제외)
- 폰 390 메뉴 시트(#mMenu) — sub 'v3.5.4 · 7개 화면'
  · 「입출고」 아이콘이 양방향(⇅) 아이콘 — 아래 탭 바 「입출고」와 같은 SVG
  · 「품목」 설명 '품목 등록 · 수정 · 사용/미사용' · 「거래처」 설명 '거래처 등록 · 수정 · 조회'
  · 메뉴 시트에 '최근 입출고'·'품목 마스터' 0건
- 「더보기」 화면 아래 v3.5.4 표기
- 화면 상단 부제(#pageSub)도 같은 문구 (품목·거래처)
- 1440 · 1280 · 390 · 360 가로 넘침 0 · 콘솔 오류 0 · Supabase 쓰기 0
- 스크린샷 downloads/erp-v3-5-4-실서버/  (m_01_메뉴시트 · m_02_더보기 · m_03_탭바 · pc_01_거래처)
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261205_2'
TOKEN = '20261205_2'
OUT = '/workspace/downloads/erp-v3-5-4-실서버'
os.makedirs(OUT, exist_ok=True)
errs, writes, fails = [], [], []

# v3.5.4 양방향 입출고 아이콘 (ui.js ICON.io · index.html 탭 바와 같은 path)
IO_PATHS = ['M8.2 20.2V3.8', 'M15.8 3.8v16.4']
ITEM_DESC = '품목 등록 · 수정 · 사용/미사용'
PARTNER_DESC = '거래처 등록 · 수정 · 조회'


def check(cond, label, extra=''):
    print(('  [OK]   ' if cond else '  [FAIL] ') + str(label) + (('  ' + str(extra)) if extra != '' else ''))
    if not cond:
        fails.append('FAIL:' + str(label))


def ready(page):
    for _ in range(90):
        if page.evaluate("() => (window.App && App.S.booted) ? App.S.ST.lots.length : 0") > 0:
            break
        page.wait_for_timeout(400)
    page.wait_for_timeout(1600)


def watch(page):
    def on_req(req):
        if 'supabase.co' not in req.url or '/auth/v1/' in req.url:
            return
        if '/rest/v1/rpc/' in req.url or req.method in ('POST', 'PATCH', 'DELETE', 'PUT'):
            writes.append((req.method, req.url.split('supabase.co')[-1][:100]))
    page.on('request', on_req)


def new_page(b, w, h, mobile=False):
    page = b.new_page(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile)
    page.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
    page.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
    watch(page)
    page.goto(URL, wait_until='domcontentloaded')
    page.wait_for_timeout(600)
    page.fill('#liEmail', 'perreo@nate.com')
    page.fill('#liPw', '123456')
    page.click('#btnLogin')
    page.wait_for_selector('#appView:not(.hidden)', timeout=90000)
    ready(page)
    return page


def over(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def shot(page, name, **kw):
    path = os.path.join(OUT, name + '.png')
    page.screenshot(path=path, **kw)
    print('  캡처', path)


def icon_of(svg_html):
    """SVG 안의 path d 만 모아 비교용 문자열로."""
    import re
    return [d.strip() for d in re.findall(r'd="([^"]+)"', svg_html or '')]


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        try:
            print('== 실서버', URL)

            # ---------------------------------------------------------------- 폰 390
            pg = new_page(b, 390, 844, mobile=True)
            links = pg.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet]')].map(e => e.href)")
            local = [u for u in links if 'fonts.googleapis.com' not in u]
            check(not [u for u in local if TOKEN not in u], '로컬 css 전부 ?v=' + TOKEN, local[:3])
            js = pg.evaluate("() => [...document.querySelectorAll('script[src]')].map(e => e.getAttribute('src'))")
            check(not [u for u in js if TOKEN not in u], 'js 전부 ?v=' + TOKEN, js[:3])
            gf = [u for u in links if 'fonts.googleapis.com' in u]
            check(len(gf) == 1 and 'Noto+Sans+KR' in gf[0], 'Google Fonts Noto Sans KR 링크 유지', gf[:1])

            # 하단 탭 바 입출고 아이콘 (기준)
            tab_io = pg.evaluate("""() => { const b = document.querySelector(".tabbar button[data-go='history'] svg");
                return b ? b.outerHTML : ''; }""")
            tab_paths = icon_of(tab_io)
            check(all(any(x in d for d in tab_paths) for x in IO_PATHS) and len(tab_paths) == 2,
                  '탭 바 「입출고」 = 양방향(⇅) 아이콘', tab_paths)

            # 메뉴 시트
            pg.click('#mMenu')
            pg.wait_for_timeout(900)
            ms = pg.evaluate("""() => {
                const sheet = document.querySelector('.sheet');
                if (!sheet) return null;
                const rows = [...sheet.querySelectorAll('.menurow')].map(b => ({
                    t: (b.querySelector('.tx b') || {}).innerText || '',
                    d: (b.querySelector('.tx span') || {}).innerText || '',
                    icon: (b.querySelector('.ic svg') || {}).outerHTML || ''
                }));
                return { sub: (sheet.querySelector('.s-sub') || {}).innerText || '',
                         title: (sheet.querySelector('.s-t') || sheet.querySelector('h3') || {}).innerText || '',
                         rows: rows, txt: sheet.innerText };
            }""")
            check(ms is not None, '메뉴 시트 열림', '')
            if ms:
                check(ms['sub'] == 'v3.5.4 · 7개 화면', '메뉴 시트 sub = v3.5.4 · 7개 화면', ms['sub'])
                by = {r['t']: r for r in ms['rows']}
                io = by.get('입출고', {})
                io_paths = icon_of(io.get('icon', ''))
                check(all(any(x in d for d in io_paths) for x in IO_PATHS) and len(io_paths) == 2,
                      '메뉴 「입출고」 아이콘 = 양방향(⇅)', io_paths)
                check(io_paths == tab_paths, '메뉴 「입출고」 아이콘 = 탭 바 아이콘 (완전 동일)', (io_paths, tab_paths))
                check(io.get('d') == '입고 · 해동·이동 · 출고 내역', '「입출고」 설명 그대로', io.get('d'))
                check(by.get('품목', {}).get('d') == ITEM_DESC, '「품목」 설명 = ' + ITEM_DESC, by.get('품목', {}).get('d'))
                check(by.get('거래처', {}).get('d') == PARTNER_DESC, '「거래처」 설명 = ' + PARTNER_DESC, by.get('거래처', {}).get('d'))
                check('최근 입출고' not in ms['txt'], '메뉴 시트에 「최근 입출고」 0건', '')
                check('품목 마스터' not in ms['txt'], '메뉴 시트에 「품목 마스터」 0건', '')
                check(over(pg) == 0, '390 메뉴 시트 넘침 0', over(pg))
            shot(pg, 'm_01_메뉴시트')
            pg.locator('.sheet').screenshot(path=os.path.join(OUT, 'm_01_메뉴시트_아이콘확대.png'))
            print('  캡처', os.path.join(OUT, 'm_01_메뉴시트_아이콘확대.png'))
            pg.keyboard.press('Escape')
            pg.wait_for_timeout(500)

            # 더보기 화면 (같은 목록을 쓰는 곳)
            pg.click(".tabbar button[data-go='more']")
            pg.wait_for_timeout(900)
            more = pg.evaluate("""() => { const mp = document.querySelector('.menupage');
                return { foot: (document.querySelector('.menufoot') || {}).innerText || '',
                         txt: mp ? mp.innerText : '',
                         io: ((mp && mp.querySelector("[data-act='menuGo'][data-v='history'] .ic svg")) || {}).outerHTML || '' }; }""")
            check('v3.5.4' in more['foot'], '더보기 화면 아래 v3.5.4 표기', more['foot'][:50])
            check(all(any(x in d for d in icon_of(more['io'])) for x in IO_PATHS), '더보기 「입출고」도 같은 양방향 아이콘',
                  icon_of(more['io']))
            check(ITEM_DESC in more['txt'] and PARTNER_DESC in more['txt'], '더보기 목록 설명도 같은 문구', '')
            check('최근 입출고' not in more['txt'], '더보기 화면에 「최근 입출고」 0건', '')
            check(over(pg) == 0, '390 더보기 넘침 0', over(pg))
            shot(pg, 'm_02_더보기')

            # 탭 바 확대 캡처
            pg.click(".tabbar button[data-go='history']")
            pg.wait_for_timeout(1300)
            tb = pg.evaluate("() => { const t = document.querySelector('#tabbar').getBoundingClientRect(); return {y: t.y, h: t.height}; }")
            pg.locator('#tabbar').screenshot(path=os.path.join(OUT, 'm_03_탭바.png'))
            print('  캡처', os.path.join(OUT, 'm_03_탭바.png'), tb)

            pg.set_viewport_size({'width': 360, 'height': 780})
            pg.wait_for_timeout(800)
            check(over(pg) == 0, '360 넘침 0', over(pg))
            pg.click('#mMenu')
            pg.wait_for_timeout(800)
            check(over(pg) == 0, '360 메뉴 시트 넘침 0', over(pg))
            pg.keyboard.press('Escape')
            pg.wait_for_timeout(400)
            pg.close()

            # ---------------------------------------------------------------- PC 1440
            pc = new_page(b, 1440, 900)
            pc.click(".titem[data-top='manage']")
            pc.wait_for_timeout(1300)
            sub = pc.evaluate("() => ({ t: document.getElementById('pageTitle').textContent, s: document.getElementById('pageSub').textContent })")
            check(sub['t'] == '품목' and sub['s'] == ITEM_DESC, 'PC 품목 화면 부제 = ' + ITEM_DESC, sub)

            pc.evaluate("() => App.go('manage','partners')")
            pc.wait_for_timeout(1400)
            sub = pc.evaluate("() => ({ t: document.getElementById('pageTitle').textContent, s: document.getElementById('pageSub').textContent })")
            check(sub['t'] == '거래처' and sub['s'] == PARTNER_DESC, 'PC 거래처 화면 부제 = ' + PARTNER_DESC, sub)
            shot(pc, 'pc_01_거래처')

            # PC 메뉴 시트도 같은 아이콘·설명
            pc.click('#mMenu')
            pc.wait_for_timeout(900)
            pcm = pc.evaluate("""() => { const sh = document.querySelector('.sheet');
                const rows = [...sh.querySelectorAll('.menurow')].map(b => ({
                    t: (b.querySelector('.tx b') || {}).innerText || '',
                    d: (b.querySelector('.tx span') || {}).innerText || '',
                    icon: (b.querySelector('.ic svg') || {}).outerHTML || '' }));
                return { sub: (sh.querySelector('.s-sub') || {}).innerText || '', rows: rows }; }""")
            by = {r['t']: r for r in pcm['rows']}
            check(pcm['sub'] == 'v3.5.4 · 7개 화면', 'PC 메뉴 시트 sub = v3.5.4 · 7개 화면', pcm['sub'])
            check(by.get('품목', {}).get('d') == ITEM_DESC and by.get('거래처', {}).get('d') == PARTNER_DESC,
                  'PC 메뉴 시트 설명도 통일', (by.get('품목', {}).get('d'), by.get('거래처', {}).get('d')))
            check(all(any(x in d for d in icon_of(by.get('입출고', {}).get('icon', ''))) for x in IO_PATHS),
                  'PC 메뉴 「입출고」 양방향 아이콘', icon_of(by.get('입출고', {}).get('icon', '')))
            pc.keyboard.press('Escape')
            pc.wait_for_timeout(500)
            check(over(pc) == 0, '1440 넘침 0', over(pc))

            pc.set_viewport_size({'width': 1280, 'height': 800})
            pc.wait_for_timeout(800)
            pc.click(".titem[data-top='history']")
            pc.wait_for_timeout(1300)
            check(over(pc) == 0, '1280 입출고 넘침 0', over(pc))
            body = pc.evaluate("() => document.body.innerText")
            check('줄돈' not in body and '받을돈' not in body, '금지어 줄돈·받을돈 0', '')
            pc.close()
        finally:
            b.close()

    print()
    print('  쓰기 시도', len(writes), writes[:4])
    print('  콘솔 오류', len(errs), errs[:4])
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
