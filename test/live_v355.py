# -*- coding: utf-8 -*-
"""ERP v3.5.5 실서버 읽기 전용 스모크 — Supabase 저장·수정·삭제 0건.

  python3 test/live_v355.py [URL]

확인:
- index.html css·js 전부 ?v=20261205_3 (Google Fonts 링크 제외)
- PC 1440 거래처 화면
  · 부제 '거래처 등록 · 수정 · 사용/미사용'
  · 칩 `전체 · 사용 중 · 미사용` + 건수 (사업자 파일 2,355 − 사용안함 1 = 2,354)
  · 줄마다 `사용 중` 뱃지 + [미사용] 전환 버튼
  · 스크린샷 pc_01_거래처.png
- 미사용 전환 → 입고 거래처 자동완성에서 빠짐 → 되돌리면 다시 나옴
  (localStorage 에만 쓰고 Supabase 는 건드리지 않는다)
- 폰 390 거래처 화면 — 칩 3개 · 줄 뱃지/버튼 · 넘침 0 · 스크린샷 m_01_거래처.png
- 폰 390 메뉴 시트 — sub `v3.5.5 · 7개 화면`, 「거래처」 설명 `거래처 등록 · 수정 · 사용/미사용`
  · 스크린샷 m_02_메뉴시트.png
- 「더보기」 화면 아래 v3.5.5 표기
- 1440 · 1280 · 390 · 360 가로 넘침 0 · 콘솔 오류 0 · Supabase 쓰기 0
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261205_3'
TOKEN = '20261205_3'
OUT = '/workspace/downloads/erp-v3-5-5-실서버'
os.makedirs(OUT, exist_ok=True)
errs, writes, fails = [], [], []
PARTNER_DESC = '거래처 등록 · 수정 · 사용/미사용'
ITEM_DESC = '품목 등록 · 수정 · 사용/미사용'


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


def txt(page, sel):
    return page.evaluate("(s) => { var e = document.querySelector(s); return e ? e.innerText.trim() : ''; }", sel)


def chips(page):
    return page.evaluate("""() => [...document.querySelectorAll('#page .puchips .chip')].map(c => ({
        t: c.childNodes[0].textContent.trim(), n: (c.querySelector('b') || {}).textContent || '',
        on: c.classList.contains('on') }))""")


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        try:
            print('== 실서버', URL)

            # ---------------------------------------------------------------- PC 1440
            pc = new_page(b, 1440, 900)
            links = pc.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet]')].map(e => e.getAttribute('href'))")
            js = pc.evaluate("() => [...document.querySelectorAll('script[src]')].map(e => e.getAttribute('src'))")
            bad = [u for u in links + js if 'fonts.googleapis.com' not in u and TOKEN not in u]
            check(not bad, '로컬 css·js 전부 ?v=' + TOKEN, bad[:3])
            gf = [u for u in links if 'fonts.googleapis.com' in u]
            check(len(gf) == 1 and 'Noto+Sans+KR' in gf[0], 'Google Fonts Noto Sans KR 링크 유지', gf[:1])

            pc.evaluate("() => App.go('manage','partners')")
            pc.wait_for_timeout(1600)
            sub = pc.evaluate("() => ({ t: pageTitle.textContent, s: pageSub.textContent })")
            check(sub['t'] == '거래처' and sub['s'] == PARTNER_DESC, 'PC 거래처 부제 = ' + PARTNER_DESC, sub)

            c = chips(pc)
            check([x['t'] for x in c] == ['전체', '사용 중', '미사용'], '필터 칩 3개 전체 · 사용 중 · 미사용', c)
            total = int(c[0]['n'].replace(',', '')) if c else 0
            check(total > 2000, '전체 건수 표시', c[0]['n'] if c else '')
            check(c and c[2]['n'] == '0', '아직 미사용 0건(처음 상태)', c[2] if c else '')
            rows = pc.evaluate("""() => [...document.querySelectorAll('#page .pt-row')].slice(0, 5).map(r => ({
                name: ((r.querySelector('.pr-n') || {}).innerText || '').trim(),
                btn: ((r.querySelector('.pt-tg') || {}).innerText || '').trim() }))""")
            check(len(rows) == 5, '거래처 줄 5개 이상', len(rows))
            check(all('사용 중' in r['name'] for r in rows), '줄마다 「사용 중」 뱃지', rows[:2])
            check(all(r['btn'] == '미사용' for r in rows), '줄마다 [미사용] 전환 버튼', [r['btn'] for r in rows])
            check(over(pc) == 0, '1440 거래처 넘침 0', over(pc))
            shot(pc, 'pc_01_거래처')

            # 미사용 전환 → 입고 자동완성에서 빠짐 → 되돌리기 (localStorage 만)
            name = pc.evaluate("() => document.querySelector('#page .pt-row .pr-n').childNodes[0].textContent.trim()")
            key = pc.evaluate("() => document.querySelector('#page .pt-row').getAttribute('data-v')")
            keyq = name.split(' ')[0][:2]
            pc.click('#page .pt-row .pt-tg')
            pc.wait_for_timeout(600)
            check(name.split(' ')[0] in txt(pc, '.sheet') or '미사용으로 바꿀까요' in txt(pc, '.sheet'), '전환 확인창', txt(pc, '.sheet').replace('\n', ' ')[:60])
            pc.click('.sheet [data-x="ok"]')
            pc.wait_for_timeout(800)
            after = pc.evaluate("""() => ({ badge: (document.querySelector('#page .pt-row .pr-n .badge') || {}).innerText || '',
                btn: (document.querySelector('#page .pt-row .pt-tg') || {}).innerText || '' })""")
            check(after['badge'].strip() == '미사용' and after['btn'].strip() == '사용', '전환 뒤 뱃지·버튼', after)
            c2 = chips(pc)
            check(c2 and c2[2]['n'] == '1', '칩 「미사용」 = 1', c2[2] if c2 else '')

            pc.evaluate("() => App.ACTS['io:in']()")
            pc.wait_for_timeout(1000)
            vd = pc.query_selector('.sheet .in-row [data-f="vendor"]')
            got = []
            if vd:
                vd.click()
                vd.fill('')
                vd.type(keyq, delay=60)
                pc.wait_for_timeout(900)
                got = pc.evaluate("() => [...document.querySelectorAll('.sheet .combo-pop.open .combo-row b')].map(b => b.innerText.trim())")
            check(not any(name[:4] in g for g in got), '미사용 거래처는 입고 자동완성에 0', got[:4])
            pc.keyboard.press('Escape')
            pc.wait_for_timeout(500)
            pc.evaluate("() => App.ACTS['partnerToggle']('" + key + "')")
            pc.wait_for_timeout(600)
            pc.click('.sheet [data-x="ok"]')
            pc.wait_for_timeout(800)
            back = pc.evaluate("""() => ({ badge: (document.querySelector('#page .pt-row .pr-n .badge') || {}).innerText || '',
                n: (document.querySelectorAll('#page .puchips .chip')[2].querySelector('b') || {}).textContent })""")
            check(back['badge'].strip() == '사용 중' and back['n'] == '0', '되돌리면 사용 중 · 미사용 0', back)

            # 입출고 · 재고 화면 넘침
            pc.evaluate("() => App.go('history')")
            pc.wait_for_timeout(1200)
            check(over(pc) == 0, '1440 입출고 넘침 0', over(pc))
            body = pc.evaluate("() => document.body.innerText")
            check('줄돈' not in body and '받을돈' not in body, '금지어 줄돈·받을돈 0', '')

            pc.set_viewport_size({'width': 1280, 'height': 800})
            pc.wait_for_timeout(900)
            pc.evaluate("() => App.go('manage','partners')")
            pc.wait_for_timeout(1000)
            check(over(pc) == 0, '1280 거래처 넘침 0', over(pc))
            pc.close()

            # ---------------------------------------------------------------- 폰 390
            m = new_page(b, 390, 844, mobile=True)
            m.evaluate("() => App.go('manage','partners')")
            m.wait_for_timeout(1500)
            c = chips(m)
            check([x['t'] for x in c] == ['전체', '사용 중', '미사용'], '폰 칩 3개', c)
            mr = m.evaluate("""() => [...document.querySelectorAll('#page .pt-row')].slice(0, 3).map(r => ({
                name: ((r.querySelector('.pr-n') || {}).innerText || '').trim(),
                btn: ((r.querySelector('.pt-tg') || {}).innerText || '').trim() }))""")
            check(len(mr) == 3 and all('사용 중' in r['name'] and r['btn'] == '미사용' for r in mr), '폰 줄 뱃지 + 전환 버튼', mr)
            check(over(m) == 0, '390 거래처 넘침 0', over(m))
            shot(m, 'm_01_거래처')

            m.click('#mMenu')
            m.wait_for_timeout(1000)
            ms = m.evaluate("""() => { const s = document.querySelector('.sheet'); if (!s) return null;
                return { sub: (s.querySelector('.s-sub') || {}).innerText || '',
                         rows: [...s.querySelectorAll('.menurow')].map(b => ({ t: ((b.querySelector('.tx b') || {}).innerText || ''),
                                d: ((b.querySelector('.tx span') || {}).innerText || '') })) }; }""")
            check(ms is not None, '메뉴 시트 열림', '')
            if ms:
                check(ms['sub'] == 'v3.5.5 · 7개 화면', '메뉴 시트 sub = v3.5.5 · 7개 화면', ms['sub'])
                by = {r['t']: r['d'] for r in ms['rows']}
                check(by.get('품목') == ITEM_DESC, '「품목」 설명 = ' + ITEM_DESC, by.get('품목'))
                check(by.get('거래처') == PARTNER_DESC, '「거래처」 설명 = ' + PARTNER_DESC, by.get('거래처'))
                check(by.get('거래처') == ITEM_DESC.replace('품목', '거래처'), '품목·거래처 설명이 같은 틀', by.get('거래처'))
                check(over(m) == 0, '390 메뉴 시트 넘침 0', over(m))
            shot(m, 'm_02_메뉴시트')
            m.keyboard.press('Escape')
            m.wait_for_timeout(600)

            m.click(".tabbar button[data-go='more']")
            m.wait_for_timeout(900)
            foot = txt(m, '.menufoot')
            check('v3.5.5' in foot, '더보기 화면 아래 v3.5.5 표기', foot[:50])
            check(PARTNER_DESC in txt(m, '.menupage'), '더보기 목록 설명도 같은 문구', '')
            check(over(m) == 0, '390 더보기 넘침 0', over(m))
            m.set_viewport_size({'width': 360, 'height': 780})
            m.wait_for_timeout(800)
            m.evaluate("() => App.go('manage','partners')")
            m.wait_for_timeout(900)
            check(over(m) == 0, '360 거래처 넘침 0', over(m))
            m.close()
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
