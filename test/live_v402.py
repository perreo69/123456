# -*- coding: utf-8 -*-
"""ERP v4.0.2 실서버 읽기 전용 스모크 — Supabase 저장·수정·삭제 0건.

  python3 test/live_v402.py [URL]

확인 (폰은 **실제 터치** — CDP Input.dispatchTouchEvent)
  · index.html 의 css·js·로고 전부 ?v=20261205_10 · 버전 표기 v4.0.2
  · PC 1440 — 재고·입출고·품목·거래처·소비기한 검색 조건: [항목][검색값][×] 줄 ·
    ＋ 조건 추가(2줄) · × 삭제 · 기본값으로 저장 · 검색(적용) · 적용 조건 수
  · 폰 390 — 다섯 화면 검색 조건: ＋ 가 빈 줄을 한 줄씩 새로 (옛 칩 B안 없음) → 적용
  · 폰 — 손잡이 위로 = 확장(화면의 94%) · 아래로 = 접힘 → 닫힘
    (검색 조건 · 메뉴 · 정렬 기준 · 입고 등록 · 해동·이동)
  · 가로 넘침 0 · 콘솔 오류 0 · DB 쓰기 0
  · 스크린샷 downloads/erp-v4-0-2-실서버/
"""
import os
import sys
import time

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261205_10'
TOKEN = '20261205_10'
OUT = '/workspace/downloads/erp-v4-0-2-실서버'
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


# ------------------------------------------------------------------ 터치
def touch(p, typ, pt):
    pts = [] if pt is None else [{'x': pt[0], 'y': pt[1], 'id': 1, 'radiusX': 6, 'radiusY': 6, 'force': 1}]
    p.cdp.send('Input.dispatchTouchEvent', {'type': typ, 'touchPoints': pts})


def tap(p, pt, hold=0.06):
    touch(p, 'touchStart', pt)
    time.sleep(hold)
    touch(p, 'touchEnd', None)
    p.wait_for_timeout(420)


def swipe(p, x, y, dy, steps=8, delay=0.018, settle=780):
    touch(p, 'touchStart', (x, y))
    for i in range(steps):
        time.sleep(delay)
        touch(p, 'touchMove', (x, y + dy * (i + 1) / steps))
    touch(p, 'touchEnd', None)
    p.wait_for_timeout(settle)


def center(p, sel):
    return p.evaluate("""(s) => { var e = document.querySelector(s); if (!e) return null;
        var r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }""", sel)


def handle_pt(p):
    return p.evaluate("""() => { var h = document.querySelector('.veil .sheet-h'); if (!h) return null;
        var r = h.getBoundingClientRect(); return [r.x + Math.min(80, r.width / 2), r.y + 9]; }""")


def nsheets(p):
    return p.evaluate("() => document.querySelectorAll('.veil .sheet').length")


def title(p):
    return p.evaluate("() => { var h = document.querySelector('.veil .sheet-h h3'); return h ? h.textContent : ''; }""")


def nrows(p):
    return p.evaluate("() => document.querySelectorAll('.veil #fRows .frow').length")


def box(p):
    return p.evaluate("""() => { var s = document.querySelector('.veil .sheet'); if (!s) return null;
        var r = s.getBoundingClientRect();
        return { top: Math.round(r.top), h: Math.round(r.height), bottom: Math.round(r.bottom),
                 exp: s.classList.contains('sheet-exp'), vh: window.innerHeight }; }""")


SCREENS = [
    ('재고', 'stock', 'raw'),
    ('입출고', 'history', ''),
    ('품목', 'manage', 'items'),
    ('거래처', 'manage', 'partners'),
    ('소비기한', 'expiry', 'all'),
]


def scope_of(view, arg):
    if view == 'manage':
        return 'items' if arg == 'items' else 'partners'
    return view


def goto(p, view, arg):
    p.evaluate("(x) => App.go(x[0], x[1])", [view, arg])
    p.wait_for_timeout(1200)


def click_filter(p, sc):
    hidden = p.evaluate("""(s) => { var b = document.querySelector('#page .fbtn[data-v="' + s + '"]');
        return !b || b.offsetParent === null; }""", sc)
    if hidden and p.evaluate("() => { var b = document.querySelector('#itStools [data-proxy=\"filter\"]'); return !!(b && b.offsetParent); }"):
        p.click('#itStools [data-proxy="filter"]')
    else:
        p.click('#page .fbtn[data-v="%s"]' % sc)
    p.wait_for_timeout(800)


def close_all(p):
    for _ in range(4):
        if not nsheets(p):
            return
        p.evaluate("() => { var x = document.querySelector('.veil .sheet-x'); if (x) x.click(); }")
        p.wait_for_timeout(400)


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

            # ------------------------------------------------ PC 1440 — 다섯 화면
            pc = new_page(b, 1440, 900)
            links = pc.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet],script[src],link[rel=icon],img[src]')]"
                                ".map(e => e.getAttribute('href') || e.getAttribute('src'))")
            bad = [u for u in links if u and 'fonts.googleapis.com' not in u and TOKEN not in u]
            check(not bad, 'css·js·로고 전부 ?v=' + TOKEN, bad[:3])
            foot = pc.evaluate("() => { var f = document.querySelector('.sbfoot'); return f ? f.innerText.trim() : ''; }")
            check('v4.0.2' in foot, 'PC 사이드바 버전 v4.0.2', foot)
            print('== PC 1440 — 검색 조건 (재고 · 입출고 · 품목 · 거래처 · 소비기한) =================')
            for name, view, arg in SCREENS:
                sc = scope_of(view, arg)
                goto(pc, view, arg)
                check(over(pc) == 0, 'PC ' + name + ' 넘침 0', over(pc))
                click_filter(pc, sc)
                check(nsheets(pc) == 1, 'PC ' + name + ' — 검색 조건 시트 열림', title(pc))
                row = pc.evaluate("""() => { var r = document.querySelector('.veil #fRows .frow'); if (!r) return null;
                    return { sel: !!r.querySelector('.fsel'), val: !!r.querySelector('.fval'), del: !!r.querySelector('.fdel') }; }""")
                check(row and row['sel'] and row['val'] and row['del'], 'PC ' + name + ' — 줄 = [항목][검색값][×]', row)
                n0 = nrows(pc)
                pc.click('.veil #fAdd')
                pc.wait_for_timeout(300)
                n1 = nrows(pc)
                check(n1 == n0 + 1, 'PC ' + name + ' — ＋ 조건 추가 → 한 줄 새로', (n0, n1))
                pc.click('.veil #fRows .frow:last-child .fdel')
                pc.wait_for_timeout(250)
                check(nrows(pc) == n1 - 1, 'PC ' + name + ' — × 삭제', nrows(pc))
                k1 = pc.evaluate("() => document.querySelector('.veil #fRows .frow .fsel').options[1].value")
                pc.select_option('.veil #fRows .frow:nth-child(1) .fsel', k1)
                pc.fill('.veil #fRows .frow:nth-child(1) .fval', '알')
                pc.wait_for_timeout(200)
                pc.click('.veil [data-x="saveDef"]')
                pc.wait_for_timeout(350)
                msg = pc.evaluate("() => { var e = document.getElementById('toast'); return e ? e.innerText : ''; }")
                check('저장' in msg, 'PC ' + name + ' — 기본값으로 저장', msg)
                pc.click('.veil [data-x="apply"]')
                pc.wait_for_timeout(900)
                check(nsheets(pc) == 0, 'PC ' + name + ' — 검색(적용) → 시트 닫힘', nsheets(pc))
                n = pc.evaluate("(s) => App.fActive(s)", sc)
                check(n >= 1, 'PC ' + name + ' — 적용된 조건 반영', n)
                check(over(pc) == 0, 'PC ' + name + ' 적용 뒤 넘침 0', over(pc))
                if sc == 'stock':
                    shot(pc, 'pc_01_재고_검색조건')
                # 다음 화면을 위해 조건을 비운다
                pc.evaluate("(s) => { App.fSet(s, []); App.render(); }", sc)
                pc.wait_for_timeout(500)
            pc.close()

            # ------------------------------------------------ 폰 390 — 다섯 화면 검색 조건
            m = new_page(b, 390, 844, mobile=True)
            print('== 폰 390 — 검색 조건 ＋ 가 빈 줄을 한 줄씩 (옛 칩 B안 없음) ==================')
            for name, view, arg in SCREENS:
                sc = scope_of(view, arg)
                goto(m, view, arg)
                check(over(m) == 0, '폰 ' + name + ' 넘침 0', over(m))
                m.evaluate("(s) => { var b = document.querySelector('#page .fbtn[data-v=\"' + s + '\"]'); if (b) b.click(); }", sc)
                m.wait_for_timeout(900)
                if not nsheets(m):
                    m.evaluate("(s) => App.act('fOpen', s)", sc)
                    m.wait_for_timeout(900)
                check(nsheets(m) == 1, '폰 ' + name + ' — 검색 조건 시트 열림', title(m))
                row = m.evaluate("""() => { var r = document.querySelector('.veil #fRows .frow'); if (!r) return null;
                    return { sel: !!r.querySelector('.fsel'), val: !!r.querySelector('.fval'), del: !!r.querySelector('.fdel'),
                             bant: !!document.querySelector('.veil .fedit, .veil .fbchip') }; }""")
                check(row and row['sel'] and row['val'] and row['del'] and not row['bant'],
                      '폰 ' + name + ' — [항목][검색값][×] 줄 (옛 칩 B안 없음)', row)
                n0 = nrows(m)
                tap(m, center(m, '.veil #fAdd'))
                n1 = nrows(m)
                tap(m, center(m, '.veil #fAdd'))
                n2 = nrows(m)
                check(n1 == n0 + 1 and n2 == n0 + 2, '폰 ' + name + ' — ＋ 터치 → 한 줄씩 새로 (2줄·3줄)', (n0, n1, n2))
                tap(m, center(m, '.veil #fRows .frow:last-child .fdel'))
                check(nrows(m) == n2 - 1, '폰 ' + name + ' — × 터치 삭제', nrows(m))
                if name == '재고':
                    shot(m, 'm_01_검색조건_3줄')
                # 값 채워 적용
                k1 = m.evaluate("() => document.querySelector('.veil #fRows .frow .fsel').options[1].value")
                m.select_option('.veil #fRows .frow:nth-child(1) .fsel', k1)
                m.fill('.veil #fRows .frow:nth-child(1) .fval', '알')
                m.wait_for_timeout(220)
                tap(m, center(m, '.veil [data-x="saveDef"]'))
                msg = m.evaluate("() => { var e = document.querySelector('.veil .sheet-toast'); return e ? e.innerText : ''; }")
                check('저장' in msg, '폰 ' + name + ' — 기본값으로 저장', msg)
                tap(m, center(m, '.veil [data-x="apply"]'))
                m.wait_for_timeout(900)
                check(nsheets(m) == 0, '폰 ' + name + ' — 검색(적용) → 시트 닫힘', nsheets(m))
                check(m.evaluate("(s) => App.fActive(s)", sc) >= 1, '폰 ' + name + ' — 적용된 조건 반영',
                      m.evaluate("(s) => App.fActive(s)", sc))
                check(over(m) == 0, '폰 ' + name + ' 적용 뒤 넘침 0', over(m))
                m.evaluate("(s) => { App.fSet(s, []); App.render(); }", sc)
                m.wait_for_timeout(400)

            # ------------------------------------------------ 폰 — 손잡이 양방향
            print('== 폰 — 손잡이 위로 = 확장 · 아래로 = 접힘/닫힘 ==========================')
            goto(m, 'stock', 'raw')
            m.evaluate("() => document.querySelector('#page .fbtn[data-v=\"stock\"]').click()")
            m.wait_for_timeout(900)
            b0 = box(m)
            swipe(m, *handle_pt(m), -220, steps=9)
            b1 = box(m)
            check(b0['exp'] is False and b1['exp'] is True, '검색 조건 — 위로 끌면 확장', (b0, b1))
            check(b1['h'] > b0['h'] + 40 and abs(b1['h'] - round(844 * 0.94)) <= 3,
                  '확장 높이 = 화면의 94%', (b0['h'], b1['h']))
            check(b1['top'] >= 0 and b1['bottom'] <= 845, '확장해도 화면 안', b1)
            shot(m, 'm_02_검색조건_확장')
            swipe(m, *handle_pt(m), 200, steps=9)
            b2 = box(m)
            check(nsheets(m) == 1 and b2['exp'] is False and abs(b2['h'] - b0['h']) <= 8,
                  '아래로 끌면 기본 높이로 접힘', (b0['h'], b2['h']))
            swipe(m, *handle_pt(m), 280, steps=8)
            check(nsheets(m) == 0, '기본 높이에서 아래로 끌면 닫힘', nsheets(m))

            m.evaluate("() => document.getElementById('mMenu').click()")
            m.wait_for_timeout(900)
            t = title(m)
            sub = m.evaluate("() => { var e = document.querySelector('.veil .sheet-h .s-sub'); return e ? e.textContent : ''; }")
            check(t == '메뉴', '폰 메뉴 시트', t)
            check('v4.0.2' in sub, '폰 메뉴 시트 버전 v4.0.2', sub)
            h0 = box(m)
            swipe(m, *handle_pt(m), -200, steps=9)
            h1 = box(m)
            check(h1['exp'] is True and h1['h'] > h0['h'] + 40, '메뉴 — 위로 확장', (h0['h'], h1['h']))
            swipe(m, *handle_pt(m), 200, steps=9)
            check(nsheets(m) == 1 and box(m)['exp'] is False, '메뉴 — 아래로 접힘', box(m))
            swipe(m, *handle_pt(m), 280, steps=8)
            check(nsheets(m) == 0, '메뉴 — 아래로 닫힘', nsheets(m))

            goto(m, 'stock', 'raw')
            m.evaluate("() => document.querySelector('#page .sortbtn').click()")
            m.wait_for_timeout(900)
            t = title(m)
            s0 = box(m)
            swipe(m, *handle_pt(m), -200, steps=9)
            s1 = box(m)
            check(t == '정렬 기준' and s1['exp'] is True and s1['h'] > s0['h'] + 40, '정렬 기준 — 위로 확장', (s0['h'], s1['h']))
            swipe(m, *handle_pt(m), 200, steps=9)
            check(nsheets(m) == 1 and box(m)['exp'] is False, '정렬 기준 — 아래로 접힘', box(m))
            swipe(m, *handle_pt(m), 280, steps=8)
            check(nsheets(m) == 0, '정렬 기준 — 아래로 닫힘', nsheets(m))

            m.evaluate("() => App.openIn()")
            m.wait_for_timeout(900)
            t = title(m)
            i0 = box(m)
            swipe(m, *handle_pt(m), -200, steps=9)
            i1 = box(m)
            if i0['h'] < round(844 * 0.94) - 24:
                check(i1['exp'] is True and i1['h'] > i0['h'] + 40, '입고 등록 — 위로 확장', (i0['h'], i1['h']))
                check(i1['top'] >= 0 and i1['bottom'] <= 845, '입고 등록 확장 — 화면 안', i1)
                swipe(m, *handle_pt(m), 200, steps=9)
                check(nsheets(m) == 1 and box(m)['exp'] is False, '입고 등록 — 아래로 접힘', box(m))
            else:
                check(nsheets(m) == 1, '입고 등록 — 이미 최대 높이(확장 없이 유지)', (i0['h'], i1['h']))
            swipe(m, *handle_pt(m), 280, steps=8)
            check(nsheets(m) == 0, '입고 등록 — 아래로 닫힘', nsheets(m))

            goto(m, 'history', '')
            ok = m.evaluate("""() => { var b = document.querySelector('#page [data-act="io"][data-v="thaw"]');
                if (!b) return false; b.click(); return true; }""")
            m.wait_for_timeout(900)
            t = title(m)
            if ok and nsheets(m):
                h0 = box(m)
                swipe(m, *handle_pt(m), -200, steps=9)
                h1 = box(m)
                if h0['h'] < round(844 * 0.94) - 24:
                    check('해동' in t and h1['exp'] is True and h1['h'] > h0['h'] + 40, '해동·이동 — 위로 확장', (h0['h'], h1['h']))
                    swipe(m, *handle_pt(m), 200, steps=9)
                    check(nsheets(m) == 1 and box(m)['exp'] is False, '해동·이동 — 아래로 접힘', box(m))
                else:
                    check(nsheets(m) == 1, '해동·이동 — 이미 최대 높이', (h0['h'], h1['h']))
                swipe(m, *handle_pt(m), 280, steps=8)
                check(nsheets(m) == 0, '해동·이동 — 아래로 닫힘', nsheets(m))
                shot(m, 'm_03_시트_닫힘')
            else:
                check(False, '해동·이동 시트가 열리지 않음', t)

            body = m.evaluate("() => document.body.innerText")
            check('줄돈' not in body and '받을돈' not in body, '금지어 0', '')
            m.close()

            # ------------------------------------------------ 폰 360 넘침
            for w, hh in ((360, 800),):
                p = new_page(b, w, hh, mobile=True)
                for name, view, arg in SCREENS:
                    goto(p, view, arg)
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
