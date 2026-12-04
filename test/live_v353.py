# -*- coding: utf-8 -*-
"""ERP v3.5.3 실서버 읽기 전용 스모크 — 저장·수정·삭제 0건.

  python3 test/live_v353.py [URL]

확인:
- index.html css·js 전부 ?v=20261205_1 (Google Fonts 링크 제외)
- 폰 390 상단 돋보기 탭 → 팝업 안 #popQ 표시(가로 꽉·돋보기 아이콘·플레이스홀더) · 포커스 · 입력
  · 「목전지」 입력 → 결과 필터링 · 결과 행 탭 → 해당 품목 재고 화면 이동 + 팝업 닫힘
- 상단 바 돋보기는 폰에서 36px 아이콘 그대로 (입력칸 숨김)
- 메뉴 시트 sub 'v3.5.3 · 7개 화면'
- PC 1440: 상단 검색 230px 입력칸 그대로 · 팝업 입력칸도 표시 · v3.5.2 화면 규격 유지
- 1440 · 1280 · 390 · 360 가로 넘침 0 · 콘솔 오류 0 · Supabase 쓰기 0
- 스크린샷 downloads/erp-v3-5-3-실서버/  (m_01_상단검색_열림 · m_02_상단검색_입력 · pc_01_상단검색)
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261205_1'
TOKEN = '20261205_1'
OUT = '/workspace/downloads/erp-v3-5-3-실서버'
os.makedirs(OUT, exist_ok=True)
errs, writes, fails = [], [], []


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


def shot(page, name):
    path = os.path.join(OUT, name + '.png')
    page.screenshot(path=path)
    print('  캡처', path)


def popq(page):
    return page.evaluate("""() => {
        const q = document.querySelector('#popQ');
        const box = q ? q.closest('.pop-search') : null;
        const cs = q ? getComputedStyle(q) : null;
        const host = document.querySelector('#popHost');
        const br = box ? box.getBoundingClientRect() : null;
        const hr = host ? host.getBoundingClientRect() : null;
        const ic = box ? box.querySelector('svg') : null;
        return { popOpen: !!host && !host.hidden, hasQ: !!q,
                 disp: cs ? cs.display : null, vis: cs ? cs.visibility : null,
                 w: q ? Math.round(q.getBoundingClientRect().width) : 0,
                 h: q ? Math.round(q.getBoundingClientRect().height) : 0,
                 boxW: br ? Math.round(br.width) : 0, boxH: br ? Math.round(br.height) : 0,
                 hostW: hr ? Math.round(hr.width) : 0,
                 ph: q ? q.getAttribute('placeholder') : null,
                 fs: cs ? cs.fontSize : null,
                 icon: !!ic, iconLeft: !!(ic && br && ic.getBoundingClientRect().left < br.left + 26),
                 focused: document.activeElement ? document.activeElement.id : '' };
    }""")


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

            bar = pg.evaluate("""() => { const s = document.querySelector('.appbar .ab-search');
                const r = s.getBoundingClientRect(), i = s.querySelector('input'), c = getComputedStyle(i);
                return { w: Math.round(r.width), h: Math.round(r.height), inp: c.display }; }""")
            check(bar['w'] <= 40 and bar['inp'] == 'none', '폰 상단 바 돋보기 = 아이콘만(입력칸 숨김) 유지', bar)

            pg.click('.appbar .ab-search')
            pg.wait_for_timeout(900)
            s1 = popq(pg)
            check(s1['popOpen'] and s1['hasQ'], '돋보기 탭 → 빠른 검색 팝업 열림', s1['popOpen'])
            check(s1['disp'] != 'none' and s1['vis'] != 'hidden' and s1['h'] >= 30,
                  '팝업 안 입력칸 표시 (display:none 아님)', (s1['disp'], s1['h']))
            check(abs(s1['boxW'] - (s1['hostW'] - 22)) <= 6 and s1['w'] >= 250,
                  '입력칸이 팝업 가로 꽉', (s1['boxW'], s1['hostW'], s1['w']))
            check(s1['ph'] == '품목 · 로트 · 브랜드 · 업체', '플레이스홀더 「품목 · 로트 · 브랜드 · 업체」', s1['ph'])
            check(s1['icon'] and s1['iconLeft'], '입력칸 왼쪽 돋보기 아이콘', s1['icon'])
            check(s1['focused'] == 'popQ', '팝업 열리면 입력칸에 포커스', s1['focused'])
            check(over(pg) == 0, '390 팝업 열림 넘침 0', over(pg))
            shot(pg, 'm_01_상단검색_열림')

            shown = pg.evaluate("() => document.querySelectorAll('#popRes .hp-it').length")
            pg.type('#popQ', '목전지', delay=90)
            pg.wait_for_timeout(800)
            res = pg.evaluate("""() => ({ head: (document.querySelector('#popRes .hp-h') || {}).innerText || '',
                rows: [...document.querySelectorAll('#popRes .hp-it')].map(e => e.querySelector('.nm b').innerText),
                val: document.querySelector('#popQ').value })""")
            check(res['val'] == '목전지', '입력이 그대로 들어감', res['val'])
            check('검색 결과' in res['head'], '입력하면 결과 머리글이 「검색 결과 N개」', res['head'][:30])
            check(0 < len(res['rows']) <= shown and all('목전지' in r for r in res['rows']),
                  '「목전지」로 결과 필터링', (shown, res['rows'][:5]))
            shot(pg, 'm_02_상단검색_입력')

            first = res['rows'][0]
            pg.click('#popRes .hp-it')
            pg.wait_for_timeout(1600)
            after = pg.evaluate("""() => { const doc = document.querySelector('.doc');
                return { closed: !!document.querySelector('#popHost').hidden,
                         view: (document.body.dataset.view || ''),
                         body: document.body.innerText }; }""")
            check(after['closed'], '결과 행 탭 → 팝업 닫힘', after['closed'])
            check(after['view'] == 'stock' and first in after['body'],
                  '결과 행 탭 → 그 품목 재고 화면으로 이동', (after['view'], first))
            check(over(pg) == 0, '이동 뒤 390 넘침 0', over(pg))

            # 거래처 결과 행도 확인
            pg.click('.appbar .ab-search')
            pg.wait_for_timeout(700)
            pg.type('#popQ', '참우', delay=80)
            pg.wait_for_timeout(800)
            pt = pg.evaluate("""() => [...document.querySelectorAll('#popRes .hp-it[data-act=popPartner] .nm b')].map(e => e.innerText)""")
            check(len(pt) >= 1, '거래처 결과 행 표시', pt[:2])
            pg.click("#popRes .hp-it[data-act='popPartner']")
            pg.wait_for_timeout(1500)
            pv = pg.evaluate("""() => ({ view: document.body.dataset.view,
                head: (document.querySelector('.ttl h1') || {}).innerText,
                hidden: document.querySelector('#popHost').hidden })""")
            check(pv['view'] == 'manage' and pv['head'] == '거래처' and pv['hidden'],
                  '거래처 결과 탭 → 거래처 화면 이동 + 팝업 닫힘', pv)

            # 메뉴 시트 · 더보기 화면 버전 표기
            pg.click('#mMenu')
            pg.wait_for_timeout(800)
            ms = pg.evaluate("""() => ({ sub: (document.querySelector('.sheet .s-sub') || {}).innerText || '' })""")
            check(ms['sub'] == 'v3.5.3 · 7개 화면', '메뉴 시트 v3.5.3 · 7개 화면', ms['sub'])
            pg.keyboard.press('Escape')
            pg.wait_for_timeout(500)
            pg.click(".tabbar button[data-go='more']")
            pg.wait_for_timeout(900)
            foot = pg.evaluate("() => (document.querySelector('.menufoot') || {}).innerText || ''")
            check('v3.5.3' in foot, '더보기 화면 아래 v3.5.3 표기', foot[:50])
            pg.click(".tabbar button[data-go='stock']")
            pg.wait_for_timeout(1200)

            pg.set_viewport_size({'width': 360, 'height': 780})
            pg.wait_for_timeout(800)
            pg.click('.appbar .ab-search')
            pg.wait_for_timeout(700)
            s2 = popq(pg)
            check(s2['disp'] != 'none' and s2['w'] >= 230, '360 폭에서도 팝업 입력칸 표시', (s2['w'], s2['boxW']))
            check(over(pg) == 0, '360 팝업 넘침 0', over(pg))
            pg.keyboard.press('Escape')
            pg.wait_for_timeout(400)
            check(over(pg) == 0, '360 재고 넘침 0', over(pg))
            pg.close()

            # ---------------------------------------------------------------- PC 1440
            pc = new_page(b, 1440, 900)
            pbar = pc.evaluate("""() => { const s = document.querySelector('.appbar .ab-search');
                const r = s.getBoundingClientRect(), i = s.querySelector('input'), c = getComputedStyle(i);
                return { w: Math.round(r.width), inp: c.display, ph: i.getAttribute('placeholder') }; }""")
            check(pbar['w'] == 230 and pbar['inp'] != 'none', 'PC 상단 검색 230px 입력칸 그대로', pbar)
            pc.click('#abSearch')
            pc.wait_for_timeout(800)
            s3 = popq(pc)
            check(s3['popOpen'] and s3['disp'] != 'none' and s3['boxW'] >= 300 and s3['w'] >= 220,
                  'PC 팝업 입력칸도 가로 꽉 표시', (s3['disp'], s3['boxW'], s3['w']))
            check(s3['boxH'] == 32, 'PC 팝업 입력칸 높이 32px — v3.5.2 외관 그대로', s3['boxH'])
            shot(pc, 'pc_01_상단검색')
            pc.keyboard.press('Escape')
            pc.wait_for_timeout(500)

            pc.click(".titem[data-top='stock']")
            pc.wait_for_timeout(1400)
            pc.click('.ws .ilist .it')
            pc.wait_for_timeout(900)
            io = pc.evaluate("""() => [...document.querySelectorAll('.doc .acts .io-btn')].map(e => {
                const c = getComputedStyle(e), r = e.getBoundingClientRect();
                return { h: Math.round(r.height), r: c.borderRadius }; })""")
            check({x['h'] for x in io} == {32} and {x['r'] for x in io} == {'6px'}, 'PC 액션 32px · 6px 유지 (v3.5.2 그대로)', io)
            ct = pc.evaluate("""() => [...document.querySelectorAll('.cattabs .cat')].map(e => {
                const c = getComputedStyle(e), r = e.getBoundingClientRect();
                return { h: Math.round(r.height), fs: c.fontSize }; })""")
            check({x['h'] for x in ct} == {26} and {x['fs'] for x in ct} == {'11.5px'}, 'PC 분류 탭 26px · 11.5 유지', ct[:2])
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
