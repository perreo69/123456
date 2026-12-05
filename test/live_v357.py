# -*- coding: utf-8 -*-
"""ERP v3.5.7 실서버 읽기 전용 스모크 — Supabase 저장·수정·삭제 0건.

  python3 test/live_v357.py [URL]

확인:
- index.html css·js 전부 ?v=20261205_5 (Google Fonts 제외)
- 파비콘 3종(favicon-32 · logo 256 · apple-touch-icon) HTTP 200 + naturalWidth > 0
- 로그인 카드 로고(42px 딥네이비 원판 위) · PC 1440 헤더 로고(30px) · 폰 390 헤더 로고(28px)
  · 정사각 비율 유지(찌그러짐 0) · 헤더 밖으로 잘림 0 · 실제 픽셀 로드(naturalWidth 256)
- 메뉴 시트·메뉴 화면의 버전 표기 v3.5.7 (2곳)
- 1440 · 1280 · 390 · 360 가로 넘침 0 · 콘솔 오류 0
- 스크린샷 downloads/erp-v3-5-7-실서버/m_01_헤더로고.png · pc_01_헤더로고.png
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261205_5'
TOKEN = '20261205_5'
OUT = '/workspace/downloads/erp-v3-5-7-실서버'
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


def new_page(b, w, h, mobile=False, login=True):
    page = b.new_page(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile)
    page.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
    page.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
    watch(page)
    page.goto(URL, wait_until='domcontentloaded')
    page.wait_for_timeout(700)
    if login:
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


MARK = """() => { const i = document.querySelector('.appbar .ab-mark'); if (!i) return null;
    const r = i.getBoundingClientRect(); const bar = document.querySelector('.appbar').getBoundingClientRect();
    const cs = getComputedStyle(i);
    return { w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10,
             nx: i.naturalWidth, ny: i.naturalHeight, done: i.complete,
             src: i.getAttribute('src'),
             clipTop: Math.round(r.top - bar.top), clipBottom: Math.round(bar.bottom - r.bottom),
             vis: cs.visibility + '/' + cs.display + '/' + cs.opacity,
             objFit: cs.objectFit }; }"""


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        try:
            print('== 실서버', URL)

            # ---------------------------------------------------- 파비콘·정적 자원 (비로그인)
            # 네트워크 기록을 위해 별도 페이지 없이 request 컨텍스트 사용
            ctx = b.new_context()
            for path, label in (('assets/favicon-32.png', '파비콘 32'),
                                ('assets/logo.png', '로고 256'),
                                ('assets/apple-touch-icon.png', '애플터치 180')):
                resp = ctx.request.get(URL.split('?')[0] + path + '?v=' + TOKEN)
                body = resp.body()
                check(resp.status == 200 and len(body) > 500, label + ' HTTP 200', (resp.status, len(body)))
            ctx.close()

            # ---------------------------------------------------- 로그인 화면 (비로그인)
            lg = new_page(b, 1440, 900, login=False)
            heads = lg.evaluate("() => [...document.querySelectorAll('link[rel=icon],link[rel=apple-touch-icon]')].map(l => l.getAttribute('href'))")
            check(len(heads) == 3, 'head 에 파비콘 링크 3개', heads)
            check(all(TOKEN in (h or '') for h in heads), '파비콘 링크에 ?v=' + TOKEN, heads)
            li = lg.evaluate("""() => { const i = document.querySelector('.login-card .logo'); if (!i) return null;
                const r = i.getBoundingClientRect(); const cs = getComputedStyle(i);
                return { w: Math.round(r.width), h: Math.round(r.height), nx: i.naturalWidth,
                         src: i.getAttribute('src'), tag: i.tagName,
                         bg: cs.backgroundColor, radius: cs.borderRadius }; }""")
            check(li is not None and li['tag'] == 'IMG', '로그인 로고 = img (큐브 SVG 아님)', li)
            check(li and li['w'] == li['h'] == 42 and li['nx'] == 256, '로그인 로고 42×42 · 256px 원본 로드', li)
            check(li and li['radius'].startswith('50%'), '로그인 로고 원형 원판', li['radius'] if li else '')
            check(lg.evaluate("() => document.querySelectorAll('.login-card .logo svg').length") == 0,
                  '로그인 카드에 남은 큐브 SVG 0', '')
            fav = lg.evaluate("""async (u) => { const done = (src) => new Promise(res => {
                    const im = new Image(); im.onload = () => res([src, im.naturalWidth, im.naturalHeight]);
                    im.onerror = () => res([src, 0, 0]); im.src = src; });
                const hs = [...document.querySelectorAll('link[rel=icon],link[rel=apple-touch-icon]')].map(l => l.href);
                return await Promise.all(hs.map(done)); }""", '')
            check(len(fav) == 3 and all(w > 0 for _, w, _ in fav), '파비콘 3종 실제 디코드(naturalWidth > 0)', fav)
            shot(lg, 'pc_02_로그인', clip={'x': 0, 'y': 0, 'width': 1440, 'height': 620})
            lg.set_viewport_size({'width': 390, 'height': 844})
            lg.wait_for_timeout(500)
            shot(lg, 'm_02_로그인', clip={'x': 0, 'y': 0, 'width': 390, 'height': 520})
            check(over(lg) == 0, '390 로그인 넘침 0', over(lg))
            lg.close()

            # ---------------------------------------------------- PC 1440
            pc = new_page(b, 1440, 900)
            links = pc.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet]')].map(e => e.getAttribute('href'))")
            js = pc.evaluate("() => [...document.querySelectorAll('script[src]')].map(e => e.getAttribute('src'))")
            bad = [u for u in links + js if 'fonts.googleapis.com' not in u and TOKEN not in u]
            check(not bad, '로컬 css·js 전부 ?v=' + TOKEN, bad[:3])
            mk = pc.evaluate(MARK)
            check(mk is not None, 'PC 헤더 로고 있음', mk)
            check(mk and mk['w'] == 30 and mk['h'] == 30, 'PC 헤더 로고 30×30', (mk['w'], mk['h']) if mk else '')
            check(mk and mk['nx'] == 256 and mk['done'], 'PC 헤더 로고 실제 픽셀 로드(256)', (mk['nx'], mk['done']) if mk else '')
            check(mk and mk['clipTop'] >= 0 and mk['clipBottom'] >= 0, 'PC 헤더 로고 세로로 잘리지 않음',
                  (mk['clipTop'], mk['clipBottom']) if mk else '')
            check(mk and 'visible' in mk['vis'] and 'none' not in mk['vis'], 'PC 헤더 로고 보임', mk['vis'] if mk else '')
            check(mk and mk['objFit'] == 'contain', 'PC 헤더 로고 비율 유지(object-fit: contain)', mk['objFit'] if mk else '')
            check(pc.evaluate("() => document.querySelectorAll('.ab-mark svg, .ab-brand svg').length") == 0,
                  '헤더 브랜드에 남은 큐브 SVG 0', '')
            check(over(pc) == 0, '1440 넘침 0', over(pc))
            shot(pc, 'pc_01_헤더로고', clip={'x': 0, 'y': 0, 'width': 1440, 'height': 120})
            el = pc.query_selector('.appbar .ab-brand')
            if el:
                path = os.path.join(OUT, 'pc_01b_브랜드확대.png')
                el.screenshot(path=path)
                print('  캡처', path)

            # 버전 표기 — 메뉴 화면(PC) · 메뉴 시트(폰 전용, 아래 폰 단계에서)
            pc.evaluate("() => App.go('more')")
            pc.wait_for_timeout(1200)
            foot = pc.evaluate("() => { const f = document.querySelector('.menufoot'); return f ? f.innerText : ''; }")
            check('미르스타푸드 ERP v3.5.7' in foot, '메뉴 화면 버전 v3.5.7', foot[:60])
            check(over(pc) == 0, '1440 메뉴 넘침 0', over(pc))
            pc.evaluate("() => App.go('dash')")
            pc.wait_for_timeout(1000)
            body = pc.evaluate("() => document.body.innerText")
            check('줄돈' not in body and '받을돈' not in body, '금지어 줄돈·받을돈 0', '')
            pc.set_viewport_size({'width': 1280, 'height': 800})
            pc.wait_for_timeout(800)
            check(over(pc) == 0, '1280 넘침 0', over(pc))
            mk = pc.evaluate(MARK)
            check(mk and mk['w'] == 30 and mk['h'] == 30, '1280 헤더 로고 30×30', (mk['w'], mk['h']) if mk else '')
            pc.close()

            # ---------------------------------------------------- 폰 390 · 360
            m = new_page(b, 390, 844, mobile=True)
            mk = m.evaluate(MARK)
            check(mk is not None, '폰 헤더 로고 있음', mk)
            check(mk and mk['w'] == 28 and mk['h'] == 28, '폰 헤더 로고 28×28', (mk['w'], mk['h']) if mk else '')
            check(mk and mk['nx'] == 256 and mk['done'], '폰 헤더 로고 실제 픽셀 로드(256)', (mk['nx'], mk['done']) if mk else '')
            check(mk and mk['clipTop'] >= 0 and mk['clipBottom'] >= 0, '폰 헤더 로고 잘리지 않음(위아래)',
                  (mk['clipTop'], mk['clipBottom']) if mk else '')
            check(mk and 'visible' in mk['vis'] and 'none' not in mk['vis'], '폰 헤더 로고 보임', mk['vis'] if mk else '')
            check(over(m) == 0, '390 넘침 0', over(m))
            shot(m, 'm_01_헤더로고', clip={'x': 0, 'y': 0, 'width': 390, 'height': 120})
            el = m.query_selector('.appbar .ab-brand')
            if el:
                path = os.path.join(OUT, 'm_01b_브랜드확대.png')
                el.screenshot(path=path)
                print('  캡처', path)
            m.evaluate("() => App.go('dash')")
            m.wait_for_timeout(800)
            m.click('#mMenu')
            m.wait_for_timeout(900)
            sheet = m.evaluate("() => { const s = document.querySelector('.sheet'); return s ? s.innerText : ''; }")
            check('v3.5.7' in sheet and '7개 화면' in sheet, '폰 메뉴 시트 버전 v3.5.7', (sheet or '')[:60])
            check(over(m) == 0, '390 메뉴 시트 넘침 0', over(m))
            m.screenshot(path=os.path.join(OUT, 'm_01d_메뉴시트.png'))
            m.keyboard.press('Escape')
            m.wait_for_timeout(500)
            m.evaluate("() => App.go('more')")
            m.wait_for_timeout(1200)
            foot = m.evaluate("() => { const f = document.querySelector('.menufoot'); return f ? f.innerText : ''; }")
            check('v3.5.7' in foot, '폰 메뉴 화면 버전 v3.5.7', foot[:60])
            check(over(m) == 0, '390 메뉴 넘침 0', over(m))
            m.screenshot(path=os.path.join(OUT, 'm_01c_메뉴.png'))
            m.set_viewport_size({'width': 360, 'height': 780})
            m.wait_for_timeout(700)
            m.evaluate("() => App.go('dash')")
            m.wait_for_timeout(900)
            mk = m.evaluate(MARK)
            check(mk and mk['w'] == 28 and mk['h'] == 28, '360 헤더 로고 28×28', (mk['w'], mk['h']) if mk else '')
            check(over(m) == 0, '360 넘침 0', over(m))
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
