# -*- coding: utf-8 -*-
"""ERP v4.0.1 실서버 읽기 전용 스모크 — Supabase 저장·수정·삭제 0건.

  python3 test/live_v401.py [URL]

확인 (폰은 **실제 터치** — CDP Input.dispatchTouchEvent)
  · index.html 의 css·js·로고 전부 ?v=20261205_7 · 버전 표기 v4.0.1
  · 검색 조건 시트 — 손잡이 터치 스와이프로 닫힘
  · 검색 조건 — 빈 값 ＋ → 시트 안 토스트가 또렷하게 보임(픽셀) · 값 넣고 ＋ → 칩 1개
  · 메뉴 시트 · 정렬 기준 시트 — 손잡이 터치 스와이프로 닫힘
  · 가로 넘침 0 · 콘솔 오류 0 · DB 쓰기 0
  · 스크린샷 downloads/erp-v4-0-1-실서버/
"""
import io
import os
import sys
import time

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright
import numpy as np
from PIL import Image

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261205_7'
TOKEN = '20261205_7'
OUT = '/workspace/downloads/erp-v4-0-1-실서버'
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
    page = b.new_page(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                      user_agent=('Mozilla/5.0 (Linux; Android 14; SM-S918N) AppleWebKit/537.36 (KHTML, like Gecko) '
                                  'SamsungBrowser/25.0 Chrome/121.0.0.0 Mobile Safari/537.36') if mobile else None)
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
    if mobile:
        page.cdp = page.context.new_cdp_session(page)
    return page


def over(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def shot(page, name):
    path = os.path.join(OUT, name + '.png')
    page.screenshot(path=path)
    print('  캡처', path)
    return path


# ------------------------------------------------------------------ 터치
def touch(p, typ, pt):
    pts = [] if pt is None else [{'x': pt[0], 'y': pt[1], 'id': 1, 'radiusX': 6, 'radiusY': 6, 'force': 1}]
    p.cdp.send('Input.dispatchTouchEvent', {'type': typ, 'touchPoints': pts})


def tap(p, pt, hold=0.06):
    touch(p, 'touchStart', pt)
    time.sleep(hold)
    touch(p, 'touchEnd', None)
    p.wait_for_timeout(420)


def swipe(p, x, y, dy, steps=8, delay=0.018):
    touch(p, 'touchStart', (x, y))
    for i in range(steps):
        time.sleep(delay)
        touch(p, 'touchMove', (x, y + dy * (i + 1) / steps))
    touch(p, 'touchEnd', None)
    p.wait_for_timeout(750)


def center(p, sel):
    return p.evaluate("""(s) => { var e = document.querySelector(s); if (!e) return null;
        var r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }""", sel)


def handle_pt(p):
    return p.evaluate("""() => { var h = document.querySelector('.veil .sheet-h'); if (!h) return null;
        var r = h.getBoundingClientRect(); return [r.x + Math.min(80, r.width / 2), r.y + 9]; }""")


def nsheets(p):
    return p.evaluate("() => document.querySelectorAll('.veil .sheet').length")


def mean_dark(p, rect):
    clip = {'x': rect[0], 'y': rect[1], 'width': max(2, rect[2]), 'height': max(2, rect[3])}
    im = Image.open(io.BytesIO(p.screenshot(clip=clip))).convert('RGB')
    return float(np.asarray(im).reshape(-1, 3).mean())


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--no-sandbox'])
        try:
            print('== 실서버', URL)

            # ------------------------------------------------ 버전 · 자원
            ctx = b.new_context()
            for path in ('itunes.css', 'ui.js', 'ui-filter.js', 'index.html'):
                r = ctx.request.get(URL.split('?')[0] + path + '?v=' + TOKEN)
                check(r.status == 200 and len(r.body()) > 500, path + ' HTTP 200 (?v=' + TOKEN + ')', (r.status, len(r.body())))
            ctx.close()

            # ------------------------------------------------ PC 1440
            pc = new_page(b, 1440, 900)
            links = pc.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet],script[src],link[rel=icon],img[src]')]"
                                ".map(e => e.getAttribute('href') || e.getAttribute('src'))")
            bad = [u for u in links if u and 'fonts.googleapis.com' not in u and TOKEN not in u]
            check(not bad, 'css·js·로고 전부 ?v=' + TOKEN, bad[:3])
            foot = pc.evaluate("() => { var f = document.querySelector('.sbfoot'); return f ? f.innerText.trim() : ''; }")
            check('v4.0.1' in foot, 'PC 사이드바 버전 v4.0.1', foot)
            check(over(pc) == 0, 'PC 넘침 0', over(pc))
            pc.evaluate("() => App.go('more')")
            pc.wait_for_timeout(900)
            foot2 = pc.evaluate("() => { var f = document.querySelector('.menufoot'); return f ? f.innerText : ''; }")
            check('v4.0.1' in foot2, 'PC 메뉴 버전 v4.0.1', foot2[:60])
            # PC 검색 조건 시트는 그대로 열린다 (마우스 환경은 손대지 않았다)
            pc.evaluate("() => App.go('stock','raw')")
            pc.wait_for_timeout(1400)
            pc.click('#page .idxq .fbtn')
            pc.wait_for_timeout(800)
            check(pc.evaluate("() => document.querySelectorAll('.veil .sheet').length") == 1, 'PC 검색 조건 시트 열림')
            pc.keyboard.press('Escape')
            pc.wait_for_timeout(400)
            shot(pc, 'pc_01_재고')
            pc.close()

            # ------------------------------------------------ 폰 412 (삼성 인터넷 UA)
            m = new_page(b, 412, 915, mobile=True)
            m.evaluate("() => App.go('stock','raw')")
            m.wait_for_timeout(1500)
            check(over(m) == 0, '폰 재고 넘침 0', over(m))

            # ① 검색 조건 — 손잡이 터치로 닫기
            m.evaluate("() => document.querySelector('#page .idxq .fbtn').click()")
            m.wait_for_timeout(900)
            t = m.evaluate("() => { var h = document.querySelector('.veil .sheet-h h3'); return h ? h.textContent : ''; }")
            check(t == '검색 조건', '폰 검색 조건 시트', t)
            shot(m, 'm_01_검색조건')
            hp = handle_pt(m)
            swipe(m, hp[0], hp[1], 260)
            check(nsheets(m) == 0, '검색 조건 — 손잡이 터치로 닫힘', nsheets(m))

            # ② 빈 값 ＋ → 시트 안 토스트
            m.evaluate("() => document.querySelector('#page .idxq .fbtn').click()")
            m.wait_for_timeout(900)
            tap(m, center(m, '.veil #fAdd'))
            tt = m.evaluate("""() => { var e = document.querySelector('.veil .sheet .sheet-toast');
                if (!e) return null; var r = e.getBoundingClientRect(), cs = getComputedStyle(e);
                return { txt: e.innerText.replace(/\\s+/g, ' ').trim(), op: cs.opacity, z: cs.zIndex,
                         rect: [r.x, r.y, r.width, r.height], vh: window.innerHeight }; }""")
            check(tt is not None and '검색값을 입력하세요' in tt['txt'], '빈 값 ＋ → 시트 안 토스트', tt and tt['txt'])
            check(tt and tt['op'] == '1' and int(tt['z']) >= 5, '토스트가 시트 위에 보임', tt and (tt['op'], tt['z']))
            check(tt and tt['rect'][1] >= 0 and tt['rect'][1] + tt['rect'][3] <= tt['vh'], '토스트가 화면 안', tt and tt['rect'])
            if tt:
                check(mean_dark(m, tt['rect']) < 90, '토스트가 실제로 어둡게 그려짐', round(mean_dark(m, tt['rect']), 1))
            shot(m, 'm_02_빈값토스트')

            # ③ 값 넣고 ＋ → 칩 1개
            m.fill('.veil #fVal', '로인')
            m.wait_for_timeout(350)
            tap(m, center(m, '.veil #fAdd'))
            chips = m.evaluate("() => [...document.querySelectorAll('.veil .fbchip')].map(e => e.innerText.replace(/\\s+/g, ''))")
            check(len(chips) == 1, '＋ 터치 → 칩 1개 (유령 클릭 0)', chips)
            check(chips and chips[0].startswith('품명:로인'), '칩 = 품명:로인', chips)
            shot(m, 'm_03_칩담김')

            # ④ 다시 손잡이로 닫기 (칩이 담긴 상태에서도)
            hp = handle_pt(m)
            swipe(m, hp[0], hp[1], 260)
            check(nsheets(m) == 0, '칩 담은 뒤에도 손잡이로 닫힘', nsheets(m))

            # ⑤ 메뉴 시트
            m.evaluate("() => document.getElementById('mMenu').click()")
            m.wait_for_timeout(900)
            t = m.evaluate("() => { var h = document.querySelector('.veil .sheet-h h3'); return h ? h.textContent : ''; }")
            check(t == '메뉴', '폰 메뉴 시트', t)
            sub = m.evaluate("() => { var e = document.querySelector('.veil .sheet-h .s-sub'); return e ? e.textContent : ''; }")
            check('v4.0.1' in sub, '폰 메뉴 시트 버전 v4.0.1', sub)
            shot(m, 'm_04_메뉴')
            hp = handle_pt(m)
            swipe(m, hp[0], hp[1], 260)
            check(nsheets(m) == 0, '메뉴 — 손잡이 터치로 닫힘', nsheets(m))

            # ⑥ 정렬 기준 시트
            m.evaluate("() => App.go('stock','raw')")
            m.wait_for_timeout(1200)
            m.evaluate("() => document.querySelector('#page .sortbtn').click()")
            m.wait_for_timeout(900)
            t = m.evaluate("() => { var h = document.querySelector('.veil .sheet-h h3'); return h ? h.textContent : ''; }")
            check(t == '정렬 기준', '폰 정렬 기준 시트', t)
            shot(m, 'm_05_정렬')
            hp = handle_pt(m)
            swipe(m, hp[0], hp[1], 260)
            check(nsheets(m) == 0, '정렬 기준 — 손잡이 터치로 닫힘', nsheets(m))

            check(over(m) == 0, '폰 정리 뒤 넘침 0', over(m))
            shot(m, 'm_06_재고_마무리')
            body = m.evaluate("() => document.body.innerText")
            check('줄돈' not in body and '받을돈' not in body, '금지어 0', '')
            m.close()

            # ------------------------------------------------ 폰 390 · 360 넘침
            for w, h in ((390, 844), (360, 800)):
                p = new_page(b, w, h, mobile=True)
                for v, a in (('stock', 'raw'), ('history', ''), ('dash', '')):
                    p.evaluate("(x) => App.go(x[0], x[1])", [v, a])
                    p.wait_for_timeout(1100)
                    check(over(p) == 0, str(w) + ' ' + v + ' 넘침 0', over(p))
                p.close()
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
