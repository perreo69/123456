# -*- coding: utf-8 -*-
"""ERP v4.0 실서버 읽기 전용 스모크 — Supabase 저장·수정·삭제 0건.

  python3 test/live_v40.py [URL]

확인
  · index.html 의 css·js·로고 전부 ?v=20261205_6 (Google Fonts 제외)
  · 버전 표기 v4.0 (PC 메뉴 화면 · 폰 메뉴 시트/더보기 · ui-v34 메뉴 시트)
  · PC 1440/1280 — 54px 실버 툴바(LCD 값) · 210px 고정 사이드바 · 44px 서브 바(세그먼트) · 28px 상태바
    · 오늘 현황·재고·입출고·품목·거래처·변경이력 전 화면에서 같은 뼈대
  · 폰 390/360 — 밝은 헤더 · 밝은 탭 바(#007AFF) · 캡슐 세그먼트 · 탭 바 위 24px 상태 줄
  · 가로 넘침 0 · 콘솔 오류 0 · 금지어 0
  · 스크린샷 downloads/erp-v4-0-실서버/ 여섯 장
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261205_6'
TOKEN = '20261205_6'
OUT = '/workspace/downloads/erp-v4-0-실서버'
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


def shot(page, name):
    path = os.path.join(OUT, name + '.png')
    page.screenshot(path=path)
    print('  캡처', path)


BOX = """() => {
  var f = function (s) { var e = document.querySelector(s); if (!e) return null;
    var r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height),
             bg: cs.backgroundColor, bi: cs.backgroundImage, color: cs.color, disp: cs.display,
             pos: cs.position, bottom: Math.round(r.bottom), top: Math.round(r.top) }; };
  return { appbar: f('.appbar'), lcd: f('.it-lcd'), sb: f('.it-sb'), topbar: f('.topbar'),
           status: f('.it-status'), tabbar: f('.tabbar'),
           title: (function(){ var e = document.getElementById('pageTitle'); return e ? e.textContent : ''; })(),
           kg: (function(){ var e = document.getElementById('lcdKg'); return e ? e.textContent : ''; })(),
           statusText: (function(){ var e = document.getElementById('itStatus'); return e ? e.innerText.replace(/\\s+/g,' ').trim() : ''; })() };
}"""


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        try:
            print('== 실서버', URL)

            # ------------------------------------------------- 버전·자원
            ctx = b.new_context()
            for path in ('itunes.css', 'ui-v40.js', 'index.html'):
                resp = ctx.request.get(URL.split('?')[0] + path + '?v=' + TOKEN)
                check(resp.status == 200 and len(resp.body()) > 500, path + ' HTTP 200', (resp.status, len(resp.body())))
            ctx.close()

            lg = new_page(b, 1440, 900, login=False)
            heads = lg.evaluate("() => [...document.querySelectorAll('link[rel=icon],link[rel=apple-touch-icon]')].map(l => l.getAttribute('href'))")
            check(len(heads) == 3 and all(TOKEN in h for h in heads), '파비콘 3종 ?v=' + TOKEN, heads)
            lg.close()

            # ------------------------------------------------- PC 1440
            pc = new_page(b, 1440, 900)
            links = pc.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet],script[src]')].map(e => e.getAttribute('href') || e.getAttribute('src'))")
            bad = [u for u in links if 'fonts.googleapis.com' not in u and TOKEN not in u]
            check(not bad, 'css·js 전부 ?v=' + TOKEN, bad[:3])
            s = pc.evaluate(BOX)
            check(s['appbar'] and s['appbar']['h'] == 54, 'PC 툴바 54px', s['appbar'] and s['appbar']['h'])
            check(s['appbar'] and 'gradient' in s['appbar']['bi'], 'PC 툴바 아이튠즈 실버', (s['appbar'] or {}).get('bi', '')[:40])
            check(s['lcd'] and s['lcd']['disp'] != 'none', 'LCD 전광판 보임', s['lcd'] and s['lcd']['disp'])
            check(s['kg'] not in ('', '—'), 'LCD 원료육 값', s['kg'])
            check(s['sb'] and s['sb']['w'] == 210 and s['sb']['pos'] == 'fixed', '사이드바 210px 고정', s['sb'] and (s['sb']['w'], s['sb']['pos']))
            check(s['topbar'] and s['topbar']['h'] == 44, '서브 바 44px', s['topbar'] and s['topbar']['h'])
            check(s['status'] and s['status']['h'] == 28 and s['status']['bottom'] == 900, '상태바 28px 아래 고정', s['status'] and (s['status']['h'], s['status']['bottom']))

            views = [('dash', '', '오늘 현황', None), ('stock', 'raw', '재고', 'pc_01_재고'),
                     ('history', '', '입출고', 'pc_02_입출고'), ('manage', 'items', '품목', 'pc_03_품목'),
                     ('manage', 'partners', '거래처', None), ('manage', 'audit', '변경이력', None)]
            for v, a, title, snap in views:
                pc.evaluate("(x) => App.go(x[0], x[1])", [v, a])
                pc.wait_for_timeout(1300)
                s = pc.evaluate(BOX)
                tag = v + ('/' + a if a else '')
                ok = (s['appbar'] and s['appbar']['h'] == 54 and s['sb'] and s['sb']['w'] == 210
                      and s['topbar'] and s['topbar']['h'] == 44 and s['status'] and s['status']['h'] == 28)
                check(ok, tag + ' — 툴바·사이드바·서브 바·상태바 그대로')
                check(s['title'] == title, tag + ' — 제목 ' + title, s['title'])
                check(bool(s['statusText']), tag + ' — 상태바 요약', s['statusText'][:40])
                check(over(pc) == 0, tag + ' — 넘침 0', over(pc))
                if snap:
                    shot(pc, snap)
                    if v == 'stock':
                        el = pc.query_selector('.appbar')
                        if el:
                            el.screenshot(path=os.path.join(OUT, 'pc_00_툴바확대.png'))
            body = pc.evaluate("() => document.body.innerText")
            check('줄돈' not in body and '받을돈' not in body, '금지어 0', '')
            pc.evaluate("() => App.go('more')")
            pc.wait_for_timeout(900)
            foot = pc.evaluate("() => { var f = document.querySelector('.menufoot'); return f ? f.innerText : ''; }")
            check('v4.0' in foot, 'PC 메뉴 버전 v4.0', foot[:50])

            pc.set_viewport_size({'width': 1280, 'height': 800})
            pc.wait_for_timeout(1200)
            pc.evaluate("() => App.go('stock','raw')")
            pc.wait_for_timeout(1200)
            s = pc.evaluate(BOX)
            check(s['sb'] and s['sb']['w'] == 210 and s['status'] and s['status']['bottom'] == 800, '1280 뼈대 유지')
            check(over(pc) == 0, '1280 넘침 0', over(pc))
            pc.close()

            # ------------------------------------------------- 폰 390
            m = new_page(b, 390, 844, mobile=True)
            s = m.evaluate(BOX)
            check(s['appbar'] and s['appbar']['bg'] != 'rgb(10, 21, 38)', '폰 헤더 딥네이비 아님', s['appbar'] and s['appbar']['bg'])
            check(s['appbar'] and 'gradient' in s['appbar']['bi'], '폰 헤더 밝은 실버', (s['appbar'] or {}).get('bi', '')[:40])
            tab = m.evaluate("""() => { var e = document.getElementById('tabbar'); var r = e.getBoundingClientRect();
                var on = e.querySelector('button.on');
                return { h: Math.round(r.height), bottom: Math.round(r.bottom), pos: getComputedStyle(e).position,
                         color: on ? getComputedStyle(on).color : '' }; }""")
            check(tab['pos'] == 'fixed' and tab['bottom'] == 844, '폰 탭 바 아래 고정', tab)
            check(tab['color'] == 'rgb(0, 122, 255)', '활성 탭 #007AFF', tab['color'])
            status = m.evaluate("() => { var e = document.getElementById('itStatus'); var r = e.getBoundingClientRect(); return { h: Math.round(r.height), bottom: Math.round(r.bottom), t: e.innerText.replace(/\\s+/g,' ').trim() }; }")
            check(status['h'] == 24 and abs(status['bottom'] - (844 - tab['h'])) <= 1, '상태 줄이 탭 바 위 24px', status)
            check(bool(status['t']), '상태 줄 문구', status['t'][:40])
            seg = m.evaluate("""() => { var t = document.querySelector('.cattabs'); if (!t) return null;
                var on = t.querySelector('.cat.on');
                return { h: Math.round(t.getBoundingClientRect().height), r: getComputedStyle(t).borderTopLeftRadius,
                         on: on ? on.textContent.trim() : '' }; }""")
            check(seg and seg['h'] == 36 and seg['r'] == '9px', '폰 캡슐 세그먼트 36px', seg)
            check(over(m) == 0, '390 넘침 0', over(m))
            m.evaluate("() => App.go('stock','raw')")
            m.wait_for_timeout(1300)
            check(over(m) == 0, '390 재고 넘침 0', over(m))
            shot(m, 'm_01_재고')
            m.evaluate("() => App.go('history')")
            m.wait_for_timeout(1200)
            check(over(m) == 0, '390 입출고 넘침 0', over(m))
            shot(m, 'm_02_입출고')
            m.evaluate("() => App.go('dash')")
            m.wait_for_timeout(1200)
            check(over(m) == 0, '390 오늘 현황 넘침 0', over(m))
            shot(m, 'm_03_오늘현황')

            # 읽기만 하는 확인 — 검색 팝업 · 검색 조건 시트
            m.click('.appbar .ab-search')
            m.wait_for_timeout(600)
            check(m.evaluate("() => { var q = document.getElementById('popQ'); return !!q && q.getBoundingClientRect().width > 220; }"),
                  '폰 상단 돋보기 검색칸', '')
            m.keyboard.press('Escape')
            m.wait_for_timeout(300)
            m.evaluate("() => App.go('stock','raw')")
            m.wait_for_timeout(1000)
            m.click('#page .idxq .fbtn')
            m.wait_for_timeout(700)
            check(m.evaluate("() => document.querySelectorAll('.veil .sheet.fbt').length") > 0, '폰 검색 조건 시트(B안)')
            m.keyboard.press('Escape')
            m.wait_for_timeout(400)
            body = m.evaluate("() => document.body.innerText")
            check('줄돈' not in body and '받을돈' not in body, '폰 금지어 0', '')

            m.click('#mMenu')
            m.wait_for_timeout(800)
            sheet = m.evaluate("() => { var s = document.querySelector('.sheet'); return s ? s.innerText : ''; }")
            check('v4.0' in sheet, '폰 메뉴 시트 버전 v4.0', (sheet or '')[:60])
            m.keyboard.press('Escape')
            m.wait_for_timeout(400)
            m.close()

            # ------------------------------------------------- 폰 360
            m = new_page(b, 360, 800, mobile=True)
            for v, a in [('dash', ''), ('stock', 'raw'), ('history', ''), ('manage', 'items')]:
                m.evaluate("(x) => App.go(x[0], x[1])", [v, a])
                m.wait_for_timeout(1000)
                check(over(m) == 0, '360 ' + v + ' 넘침 0', over(m))
            st = m.evaluate("() => Math.round(document.getElementById('itStatus').getBoundingClientRect().bottom)")
            check(abs(st - (800 - 52)) <= 1, '360 상태 줄 위치', st)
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
