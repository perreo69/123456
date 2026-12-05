# -*- coding: utf-8 -*-
"""ERP v4.0.3 실서버 읽기 전용 스모크 — Supabase 저장·수정·삭제 0건.

  python3 test/live_v403.py [URL]

확인 (폰은 **실제 터치** — CDP Input.dispatchTouchEvent)
  · index.html 의 css·js·로고 전부 ?v=20261206_1 · 버전 표기 v4.0.3
  · PC 1440 — 헤더 +입고/+해동·이동/+출고 모두 **시트만** (유령 view=input 없음)
    · 닫으면 보던 화면 그대로 · App.VIEWS.input 없음
  · 폰 390 — 오늘 현황·입출고 `+ 출고` → 시트만 · 닫으면 화면·하단 탭 그대로
  · 상단 `+` — 오늘 현황·입출고·재고 상세 숨김 / 재고·품목·거래처 보임 · aria-label '빠른 입력'
  · 품목·거래처·설정·변경이력 화면 안 4탭 없음
  · ≡ 메뉴(화면 이동 5개) ↔ 더보기(도구·설정 5줄) — 같은 줄 0
  · 소비기한 임박 제목 '소비기한 임박' · ≡(#1D1D1F)····(#3A3A3C) 대비 7:1 이상
  · 파란 버튼 글씨 #fff (PC·폰·시트)
  · 가로 넘침 0(1440/390/360) · 콘솔 오류 0 · DB 쓰기 0 · 금지어 0
  · 스크린샷 downloads/erp-v4-0-3-실서버/
"""
import io
import os
import sys
import time

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright
from PIL import Image

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261206_1'
TOKEN = '20261206_1'
OUT = '/workspace/downloads/erp-v4-0-3-실서버'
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
    page = b.new_page(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                      user_agent=('Mozilla/5.0 (Linux; Android 14; SM-S918N) AppleWebKit/537.36 (KHTML, like Gecko) '
                                  'SamsungBrowser/25.0 Chrome/121.0.0.0 Mobile Safari/537.36') if mobile else None)
    page.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
    page.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
    watch(page)
    page.goto(URL, wait_until='domcontentloaded')
    page.wait_for_timeout(700)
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


def touch(p, typ, pt):
    pts = [] if pt is None else [{'x': pt[0], 'y': pt[1], 'id': 1, 'radiusX': 6, 'radiusY': 6, 'force': 1}]
    p.cdp.send('Input.dispatchTouchEvent', {'type': typ, 'touchPoints': pts})


def tap_pt(p, pt, hold=0.06):
    touch(p, 'touchStart', pt)
    time.sleep(hold)
    touch(p, 'touchEnd', None)
    p.wait_for_timeout(460)


def center(p, sel):
    return p.evaluate("""(s) => { var e = document.querySelector(s); if (!e) return null;
        var r = e.getBoundingClientRect(); if (!r.width && !r.height) return null;
        return [r.x + r.width / 2, r.y + r.height / 2]; }""", sel)


def tap_sel(p, sel):
    pt = center(p, sel)
    if not pt:
        return False
    tap_pt(p, pt)
    return True


def nsheets(p):
    return p.evaluate("() => document.querySelectorAll('#modalRoot .veil .sheet').length")


def sheet_title(p):
    return p.evaluate("() => { var h = document.querySelector('#modalRoot .veil .sheet-h h3'); return h ? h.textContent : ''; }")


def close_all(p):
    for _ in range(4):
        if not nsheets(p):
            return
        p.evaluate("() => { var x = document.querySelector('#modalRoot .veil .sheet-x'); if (x) x.click(); }")
        p.wait_for_timeout(420)


def goto(p, view, arg=''):
    p.evaluate("(x) => App.go(x[0], x[1])", [view, arg or ''])
    p.wait_for_timeout(1100)


def view(p):
    return p.evaluate("() => App.S.view")


def ptitle(p):
    return p.evaluate("() => (document.getElementById('pageTitle') || {}).textContent || ''")


def active_tab(p):
    return p.evaluate("() => { var b = document.querySelector('#tabbar button.on'); return b ? b.innerText.trim() : ''; }")


def quick_visible(p):
    return p.evaluate("""() => { var e = document.getElementById('btnQuick'); if (!e) return null;
        var cs = getComputedStyle(e), r = e.getBoundingClientRect();
        return cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 0 && r.height > 0; }""")


def lum(rgbv):
    def f(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgbv
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def ratio(a, b):
    la, lb = lum(a), lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def rgb(s):
    return tuple(int(x) for x in s.replace('rgba(', '').replace('rgb(', '').replace(')', '').split(',')[:3])


PRIMARY_SCAN = """() => {
  var out = [];
  document.querySelectorAll('*').forEach(function (e) {
    var cls = (e.className && e.className.baseVal === undefined) ? e.className : '';
    if (!/\\bprimary\\b/.test(cls)) return;
    var cs = getComputedStyle(e);
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    var r = e.getBoundingClientRect();
    if (!r.width || !r.height) return;
    var bg = cs.backgroundImage || '';
    if (bg.indexOf('gradient') < 0 && cs.backgroundColor === 'rgba(0, 0, 0, 0)') return;
    out.push({ cls: String(cls), color: cs.color, txt: (e.innerText || '').trim().slice(0, 24) });
  });
  return out;
}"""


def blue_white(p, where):
    rows = p.evaluate(PRIMARY_SCAN)
    bad = [r for r in rows if r['color'] != 'rgb(255, 255, 255)']
    check(not bad, where + ' — 파란 버튼 ' + str(len(rows)) + '개 글씨 #fff 아닌 것 0', bad[:2])
    return rows


PC_SCREENS = [('오늘 현황', 'dash', ''), ('재고', 'stock', 'raw'), ('입출고', 'history', ''),
              ('품목', 'manage', 'items'), ('거래처', 'manage', 'partners'), ('변경이력', 'manage', 'audit'),
              ('소비기한', 'expiry', 'all'), ('설정', 'settings', ''), ('엑셀', 'excel', 'import'),
              ('더보기', 'more', '')]


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--no-sandbox'])
        try:
            print('== 실서버', URL)

            # ------------------------------------------------ 버전 · 자원
            ctx = b.new_context()
            r = ctx.request.get(URL.split('?')[0] + 'index.html?v=' + TOKEN)
            html = r.text()
            check(r.status == 200 and TOKEN in html, 'index.html ?v=' + TOKEN, r.status)
            check(TOKEN.replace('20261206_1', '20261205_10') not in html, '옛 캐시 토큰(20261205_10) 없음')
            check('v4.0.3' in html, 'index.html 버전 표기 v4.0.3')
            for path in ('itunes.css', 'v34.css', 'ui.js', 'ui-io.js', 'ui-v34.js', 'ui-more.js', 'ui-v40.js'):
                rr = ctx.request.get(URL.split('?')[0] + path + '?v=' + TOKEN)
                check(rr.status == 200 and len(rr.body()) > 500, path + ' HTTP 200', (rr.status, len(rr.body())))
            ctx.close()

            # ------------------------------------------------ PC 1440
            print('== PC 1440 — + 출고는 시트만 · 제목 · 탭 · 파란 버튼 =========================')
            pc = new_page(b, 1440, 900)
            links = pc.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet],script[src],link[rel=icon],img[src]')]"
                                ".map(e => e.getAttribute('href') || e.getAttribute('src'))")
            bad = [u for u in links if u and 'fonts.googleapis.com' not in u and TOKEN not in u]
            check(not bad, 'css·js·로고 전부 ?v=' + TOKEN, bad[:3])
            foot = pc.evaluate("() => { var f = document.querySelector('.sbfoot'); return f ? f.innerText.trim() : ''; }")
            check('v4.0.3' in foot, 'PC 사이드바 버전 v4.0.3', foot)

            goto(pc, 'dash', '')
            for cls, need, name in (('in', '입고', '입고'), ('th', '해동', '해동·이동'), ('ou', '출고', '출고')):
                pc.click('button.it-act.' + cls)
                pc.wait_for_timeout(900)
                check(nsheets(pc) == 1 and need in sheet_title(pc), 'PC 헤더 + ' + name + ' — 시트만', sheet_title(pc))
                check(view(pc) == 'dash' and '#/input' not in pc.evaluate("() => location.hash"),
                    'PC 헤더 + ' + name + ' — 화면·주소 그대로', (view(pc), pc.evaluate("() => location.hash")))
                if name == '출고':
                    shot(pc, 'pc_01_출고시트')
                close_all(pc)
                check(nsheets(pc) == 0 and view(pc) == 'dash' and ptitle(pc) == '오늘 현황',
                    'PC 헤더 + ' + name + ' — 닫으면 오늘 현황', (view(pc), ptitle(pc)))
            check(pc.evaluate("() => typeof App.VIEWS.input") == 'undefined', '유령 화면 A.VIEWS.input 없음')

            for name, v, arg in PC_SCREENS:
                goto(pc, v, arg)
                check(over(pc) == 0, 'PC ' + name + ' 넘침 0', over(pc))
                blue_white(pc, 'PC ' + name)
                if v in ('manage', 'settings'):
                    n = pc.evaluate("() => document.querySelectorAll('#page .subtabs, #page .stab').length")
                    check(n == 0, 'PC ' + name + ' — 화면 안 4탭 없음', n)
                if v == 'expiry':
                    check(ptitle(pc) == '소비기한 임박', 'PC 소비기한 — 제목', ptitle(pc))
                    shot(pc, 'pc_02_소비기한')
                if v == 'manage' and arg == 'items':
                    shot(pc, 'pc_03_품목_탭제거')
                if v == 'expiry':
                    blue_white(pc, 'PC 소비기한')
            body = pc.evaluate("() => document.body.innerText")
            check('줄돈' not in body and '받을돈' not in body, 'PC 금지어 0')
            pc.evaluate("() => App.openOutSheet(null, null)")
            pc.wait_for_timeout(900)
            blue_white(pc, 'PC 출고 시트')
            close_all(pc)
            pc.close()

            # ------------------------------------------------ 폰 390
            print('== 폰 390 — + 출고 시트만 · 상단 + 규칙 · 메뉴 ===============================')
            m = new_page(b, 390, 844, mobile=True)
            goto(m, 'dash', '')
            check(quick_visible(m) is False, '폰 오늘 현황 — 상단 + 숨김', quick_visible(m))
            shot(m, 'm_01_오늘현황')
            before_tab = active_tab(m)
            ok = tap_sel(m, '#page .dact .io-btn[data-v="out"]')
            m.wait_for_timeout(900)
            check(ok and nsheets(m) == 1 and '출고' in sheet_title(m), '폰 오늘 현황 + 출고 — 시트만', sheet_title(m))
            check(view(m) == 'dash' and '#/input' not in m.evaluate("() => location.hash"),
                '폰 오늘 현황 + 출고 — 화면·주소 그대로', (view(m), m.evaluate("() => location.hash")))
            shot(m, 'm_02_출고시트')
            close_all(m)
            check(view(m) == 'dash' and ptitle(m) == '오늘 현황' and active_tab(m) == before_tab,
                '폰 시트 닫으면 보던 화면·탭 그대로', (view(m), active_tab(m)))

            goto(m, 'history', '')
            check(quick_visible(m) is False, '폰 입출고 — 상단 + 숨김', quick_visible(m))
            ok = tap_sel(m, '#page .io-btn[data-v="out"]')
            m.wait_for_timeout(900)
            check(ok and nsheets(m) == 1 and '출고' in sheet_title(m), '폰 입출고 + 출고 — 시트만', sheet_title(m))
            close_all(m)
            check(view(m) == 'history' and active_tab(m) == '입출고', '폰 입출고 — 닫은 뒤 그대로', (view(m), active_tab(m)))

            for name, v, arg, want in (('재고', 'stock', 'raw', True), ('품목', 'manage', 'items', True),
                                       ('거래처', 'manage', 'partners', True), ('소비기한', 'expiry', 'all', True),
                                       ('설정', 'settings', '', True), ('엑셀', 'excel', 'import', True),
                                       ('더보기', 'more', '', True)):
                goto(m, v, arg)
                check(quick_visible(m) == want, '폰 ' + name + ' — 상단 + ' + ('보임' if want else '숨김'), quick_visible(m))
                check(over(m) == 0, '폰 ' + name + ' 넘침 0', over(m))
                blue_white(m, '폰 ' + name)
                if v == 'stock':
                    shot(m, 'm_03_재고')
                if v in ('manage', 'settings'):
                    n = m.evaluate("() => document.querySelectorAll('#page .subtabs, #page .stab').length")
                    check(n == 0, '폰 ' + name + ' — 화면 안 4탭 없음', n)
                if v == 'expiry':
                    check(ptitle(m) == '소비기한 임박', '폰 소비기한 — 제목', ptitle(m))
                    shot(m, 'm_04_소비기한')
            aria = m.evaluate("() => document.getElementById('btnQuick').getAttribute('aria-label')")
            check(aria == '빠른 입력', '상단 + aria-label = 빠른 입력', aria)

            # 재고 상세 — + 숨김 · ··· 대비
            goto(m, 'stock', 'raw')
            m.evaluate("() => { var e = document.querySelector('.ws .ilist .it'); if (e) e.click(); }")
            m.wait_for_timeout(1100)
            check(m.evaluate("() => document.body.classList.contains('stk-doc')"), '폰 재고 상세 — stk-doc')
            check(quick_visible(m) is False, '폰 재고 상세 — 상단 + 숨김', quick_visible(m))
            cols = m.evaluate("""() => { var mn = document.querySelector('.appbar .ab-menu'), dt = document.querySelector('.doc .dots');
                return { menu: mn ? getComputedStyle(mn).color : null, dots: dt ? getComputedStyle(dt).color : null }; }""")
            check(cols['menu'] == 'rgb(29, 29, 31)', '≡ 색 #1D1D1F', cols['menu'])
            check(cols['dots'] == 'rgb(58, 58, 60)', '··· 색 #3A3A3C', cols['dots'])
            box = m.evaluate("""() => { var e = document.querySelector('.appbar'); var r = e.getBoundingClientRect();
                return [Math.round(r.x + r.width * 0.55), Math.round(r.y + r.height * 0.5), 6, 6]; }""")
            im = Image.open(io.BytesIO(m.screenshot(clip={'x': box[0], 'y': box[1], 'width': box[2], 'height': box[3]}))).convert('RGB')
            px = list(im.getdata())
            bg = tuple(int(v) for v in sorted(px)[len(px) // 2])
            c1 = ratio(rgb(cols['menu']), bg)
            check(c1 >= 7, '≡ 대비 %.2f:1 (헤더 %s)' % (c1, bg), round(c1, 2))
            check(ratio(rgb(cols['dots']), (255, 255, 255)) >= 7, '··· 대비 %.2f:1 (흰 바탕)' % ratio(rgb(cols['dots']), (255, 255, 255)))
            shot(m, 'm_05_재고상세')
            m.click('#page .mback')
            m.wait_for_timeout(800)

            # ≡ 메뉴 ↔ 더보기
            m.evaluate("() => document.getElementById('mMenu').click()")
            m.wait_for_timeout(1100)
            check(nsheets(m) == 1 and sheet_title(m) == '메뉴', '≡ 메뉴 시트 열림', sheet_title(m))
            menu = m.evaluate("""() => Array.from(document.querySelectorAll('#modalRoot .veil .sheet .menurow .tx b')).map(b => b.textContent.trim())""")
            check(menu == ['오늘 현황', '재고', '입출고', '품목', '거래처'], '≡ 메뉴 = 화면 이동 5개', menu)
            shot(m, 'm_06_메뉴시트')
            close_all(m)
            goto(m, 'more', '')
            more = m.evaluate("""() => Array.from(document.querySelectorAll('#page .menurow .tx b')).map(b => b.textContent.trim())""")
            check(more == ['설정', '변경이력', '엑셀', '서버에서 다시 불러오기', '로그아웃'], '더보기 = 도구·설정 5줄', more)
            check(not (set(menu) & set(more)), '≡ ↕ 더보기 같은 줄 0', sorted(set(menu) & set(more)))
            shot(m, 'm_07_더보기')

            body = m.evaluate("() => document.body.innerText")
            check('줄돈' not in body and '받을돈' not in body, '폰 금지어 0')
            m.close()

            # ------------------------------------------------ 폰 360 넘침
            for w, hh in ((360, 800),):
                p = new_page(b, w, hh, mobile=True)
                for name, v, arg in (('오늘 현황', 'dash', ''), ('재고', 'stock', 'raw'), ('입출고', 'history', ''),
                                     ('품목', 'manage', 'items'), ('거래처', 'manage', 'partners'),
                                     ('소비기한', 'expiry', 'all'), ('설정', 'settings', ''), ('더보기', 'more', '')):
                    goto(p, v, arg)
                    check(over(p) == 0, str(w) + ' ' + name + ' 넘침 0', over(p))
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
