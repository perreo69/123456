# -*- coding: utf-8 -*-
"""ERP v4.0.2 모의 테스트 — 가짜 Supabase, 운영 데이터는 건드리지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v402_mock.py

A. PC(1440×900) — 재고 · 입출고 · 품목 · 거래처 · 소비기한 검색 조건
   열기 → ＋ 조건 추가(2줄, 3줄) → × 삭제 → 값 넣고 기본값으로 저장 → 검색(적용) → 다시 열어 저장값 확인
B. 폰(390×844, 실제 터치) — 검색 조건 ＋ 가 **빈 줄을 한 줄씩 새로** 만든다 (0→1→2→3)
   → × 삭제 → 기본값으로 저장 → 검색(적용)
C. 폰 — 손잡이 **위로** 끌면 확장(화면의 94%)에 고정 · **아래로** 끌면 접힌 뒤 닫힘
   (검색 조건 · 메뉴 · 정렬 기준 · 입고 등록 · 출고 등록 · 해동·이동)
D. 폰 — 키보드가 올라온 상태(visualViewport 470)에서도 확장 시트가 화면 밖으로 나가지 않는다
E. 폰 — 시트 안 토스트가 아래 바 위에 그려진다 (픽셀)
F. PC 1440 · 폰 390/360 가로 넘침 0 · 콘솔 오류 0 · DB 쓰기 0
"""
import os
import sys
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v34_mock as M            # 가짜 데이터 · 라우터 · 로그인 재사용

PORT = 8845
BASE = 'http://127.0.0.1:%d/index.html' % PORT
OUT = '/workspace/downloads/erp-v4-0-2-모의'
os.makedirs(OUT, exist_ok=True)

fails, errors = [], []


def chk(cond, label, extra=''):
    print(('  [OK]   ' if cond else '  [FAIL] ') + label + (('  ' + str(extra)) if extra != '' else ''))
    if not cond:
        fails.append(label)


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def new_page(b, w, h, mobile=False):
    p = b.new_page(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                   user_agent=('Mozilla/5.0 (Linux; Android 14; SM-S918N) AppleWebKit/537.36 '
                               '(KHTML, like Gecko) SamsungBrowser/25.0 Chrome/121.0.0.0 Mobile Safari/537.36')
                   if mobile else None)
    p.on('pageerror', lambda e: errors.append('pageerror:' + str(e)))
    p.on('console', lambda m: errors.append('console:' + m.text) if m.type == 'error' else None)
    p.route('**/gzufnyglmvgzqltepock.supabase.co/**', M.handler)
    p.goto(BASE, wait_until='domcontentloaded')
    p.wait_for_timeout(400)
    M.login(p)
    p.evaluate("() => { try { localStorage.clear(); } catch (e) {} }")   # 기본값 저장이 검사끼리 새지 않게
    if mobile:
        p.cdp = p.context.new_cdp_session(p)
    return p


def shot(p, name):
    path = os.path.join(OUT, name + '.png')
    p.screenshot(path=path)
    return path


def over(p):
    return p.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


# ---------------------------------------------------------------- 터치 도구
def touch(p, typ, pt):
    pts = [] if pt is None else [{'x': pt[0], 'y': pt[1], 'id': 1, 'radiusX': 6, 'radiusY': 6, 'force': 1}]
    p.cdp.send('Input.dispatchTouchEvent', {'type': typ, 'touchPoints': pts})


def tap(p, x, y, hold=0.06):
    touch(p, 'touchStart', (x, y))
    time.sleep(hold)
    touch(p, 'touchEnd', None)
    p.wait_for_timeout(360)


def swipe(p, x, y, dy, steps=8, delay=0.018, settle=700):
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
                 exp: s.classList.contains('sheet-exp'), tf: s.style.transform || '',
                 vh: window.innerHeight, op: getComputedStyle(s).transform }; }""")


def toast(p):
    return p.evaluate("""() => { var e = document.querySelector('.veil .sheet .sheet-toast'); if (!e) return null;
        var r = e.getBoundingClientRect(), cs = getComputedStyle(e);
        var f = document.querySelector('.veil .sheet-f');
        return { txt: e.innerText.replace(/\\s+/g, ' ').trim(), op: cs.opacity, z: cs.zIndex,
                 rect: [r.x, r.y, r.width, r.height], fTop: f ? Math.round(f.getBoundingClientRect().top) : 0 }; }""")


def mean_dark(p, rect):
    clip = {'x': rect[0], 'y': rect[1], 'width': max(2, rect[2]), 'height': max(2, rect[3])}
    import io
    im = Image.open(io.BytesIO(p.screenshot(clip=clip))).convert('RGB')
    return float(np.asarray(im).reshape(-1, 3).mean())


SCREENS = [
    ('재고', 'stock', 'raw'),
    ('입출고', 'history', ''),
    ('품목', 'manage', 'items'),
    ('거래처', 'manage', 'partners'),
    ('소비기한', 'expiry', 'all'),
]


def goto(p, view, arg):
    p.evaluate("(x) => App.go(x[0], x[1])", [view, arg])
    p.wait_for_timeout(900)


def pc_rows(scope):
    """PC 검색 조건 — 줄 추가/삭제/저장/적용"""
    return scope


def a_pc(b):
    print('== A. PC 1440 — 검색 조건 (재고 · 입출고 · 품목 · 거래처 · 소비기한) ==========')
    p = new_page(b, 1440, 900)
    for name, view, arg in SCREENS:
        goto(p, view, arg)
        sc = scope_of(view, arg)
        n = p.evaluate("(s) => document.querySelectorAll('#page .fbtn[data-v=\"' + s + '\"]').length", sc)
        if not n:
            chk(False, name + ' — [필터] 버튼이 없음')
            continue
        click_filter(p, sc)
        p.wait_for_timeout(600)
        chk(nsheets(p) == 1, name + ' — 검색 조건 시트 열림', title(p))
        cols = p.evaluate("""() => { var r = document.querySelector('.veil #fRows .frow');
            if (!r) return null;
            var g = getComputedStyle(r);
            return { sel: !!r.querySelector('.fsel'), val: !!r.querySelector('.fval'),
                     del: !!r.querySelector('.fdel'), cols: g.gridTemplateColumns }; }""")
        chk(cols and cols['sel'] and cols['val'] and cols['del'],
            name + ' — 줄 = [항목][검색값][×]', cols)
        r0 = nrows(p)
        p.click('.veil #fAdd')
        p.wait_for_timeout(220)
        r1 = nrows(p)
        p.click('.veil #fAdd')
        p.wait_for_timeout(220)
        r2 = nrows(p)
        chk(r1 == r0 + 1 and r2 == r0 + 2, name + ' — ＋ 조건 추가 → 한 줄씩 새로 (2줄·3줄)', (r0, r1, r2))
        # 새로 생긴 줄은 항목이 비어 있고 값 입력칸이 붙어 있다
        fresh = p.evaluate("""() => { var rs = document.querySelectorAll('.veil #fRows .frow');
            var r = rs[rs.length - 1];
            return { f: r.querySelector('.fsel').value, v: r.querySelector('.fval').value }; }""")
        chk(fresh['f'] == '' and fresh['v'] == '', name + ' — 새 줄은 빈 [항목 선택][검색값]', fresh)
        p.click('.veil #fRows .frow:last-child .fdel')
        p.wait_for_timeout(200)
        chk(nrows(p) == r2 - 1, name + ' — × 로 한 줄 삭제', nrows(p))

        # 두 줄 모두 항목·값을 채운다
        k1, k2 = p.evaluate("""() => { var r = document.querySelector('.veil #fRows .frow');
            var o = r.querySelector('.fsel').options;
            return [o[1] ? o[1].value : 'n', o[2] ? o[2].value : 'o']; }""")
        p.select_option('.veil #fRows .frow:nth-child(1) .fsel', k1)
        p.fill('.veil #fRows .frow:nth-child(1) .fval', '알')
        p.select_option('.veil #fRows .frow:nth-child(2) .fsel', k2)
        p.fill('.veil #fRows .frow:nth-child(2) .fval', '1')
        p.wait_for_timeout(150)
        p.click('.veil [data-x="saveDef"]')
        p.wait_for_timeout(260)
        msg = p.evaluate("() => { var e = document.getElementById('toast'); return e ? e.innerText : ''; }")
        chk('저장' in msg, name + ' — 기본값으로 저장', msg)
        chk(nsheets(p) == 1, name + ' — 저장해도 시트는 그대로', nsheets(p))
        p.click('.veil [data-x="apply"]')
        p.wait_for_timeout(700)
        chk(nsheets(p) == 0, name + ' — 검색(적용) → 시트 닫힘', nsheets(p))
        fl = p.evaluate("(s) => ((App.S[s]) || {}).fl || []", {'stock': 'stk', 'history': 'hist',
                                                               'items': 'if_', 'partners': 'pf_',
                                                               'expiry': 'exf'}[sc])
        chk(len(fl) == 2 and fl[0].get('v') == '알', name + ' — 적용된 조건 반영', fl)
        num = p.evaluate("(s) => App.fActive(s)", sc)
        chk(num == 2, name + ' — [필터] 조건 수 2', num)
        # 다시 열면 적용 중인 조건 2줄이 그대로
        click_filter(p, sc)
        p.wait_for_timeout(600)
        chk(nrows(p) == 2, name + ' — 다시 열면 적용 중인 2줄', nrows(p))
        p.keyboard.press('Escape')
        p.wait_for_timeout(300)
        chk(over(p) == 0, name + ' — PC 넘침 0', over(p))
        if sc == 'stock':
            shot(p, 'a_pc_재고_검색조건')
    p.close()


def drag_sheet(p, label, need=''):
    """손잡이 양방향 — 내용이 짧으면 위로 확장, 화면보다 길면 확장 없이 아래로 닫기"""
    t = title(p)
    if (need and need not in t) or not nsheets(p):
        chk(False, label + ' 시트가 열리지 않음', t)
        return
    h0 = box(p)
    swipe(p, *handle_pt(p), -200, steps=9)
    h1 = box(p)
    if h0['h'] < round(h0['vh'] * 0.94) - 24:
        chk(h1['exp'] is True and h1['h'] > h0['h'] + 40, label + ' — 위로 확장', (h0['h'], h1['h']))
        chk(h1['top'] >= 0 and h1['bottom'] <= h0['vh'] + 1, label + ' 확장 — 화면 안', h1)
        swipe(p, *handle_pt(p), 200, steps=9)
        chk(nsheets(p) == 1 and box(p)['exp'] is False, label + ' — 아래로 접힘', box(p))
    else:
        chk(nsheets(p) == 1, label + ' — 이미 최대 높이(확장 없이 유지)', (h0['h'], h1['h']))
    swipe(p, *handle_pt(p), 280, steps=8)
    chk(nsheets(p) == 0, label + ' — 아래로 닫힘', nsheets(p))


def close_all(p):
    for _ in range(4):
        if not nsheets(p):
            return
        p.evaluate("() => { var x = document.querySelector('.veil .sheet-x'); if (x) x.click(); }")
        p.wait_for_timeout(350)


def click_filter(p, sc):
    """[필터] — 입출고 PC 는 서브 바의 대리 버튼이 진짜 버튼을 눌러 준다"""
    if p.evaluate("() => document.querySelectorAll('#page .fbtn[data-v=\"history\"]').length") and \
            not p.evaluate("() => { var b = document.querySelector('#page .fbtn[data-v=\"history\"]'); return b && b.offsetParent !== null; }"):
        p.click('#itStools [data-proxy="filter"]')
    else:
        p.click('#page .fbtn[data-v="%s"]' % sc)
    p.wait_for_timeout(600)


def scope_of(view, arg):
    if view == 'manage':
        return 'items' if arg == 'items' else 'partners'
    return view


def b_mobile_rows(b):
    print('== B. 폰 390 — 검색 조건 ＋ 가 빈 줄을 한 줄씩 (0→1→2→3) ==================')
    p = new_page(b, 390, 844, mobile=True)
    goto(p, 'stock', 'raw')
    p.evaluate("() => { try { localStorage.clear(); } catch (e) {} }")
    p.evaluate("() => document.querySelector('#page .fbtn[data-v=\"stock\"]').click()")
    p.wait_for_timeout(800)
    chk(title(p) == '검색 조건', '폰 검색 조건 시트 열림', title(p))
    # 처음엔 빈 1줄 (PC 와 같다)
    chk(nrows(p) == 1, '처음 — 빈 줄 1개', nrows(p))
    chk(p.evaluate("() => !!document.querySelector('.veil .fedit, .veil .fbchip')") is False,
        '옛 칩 B안(.fedit/.fbchip) 없음')
    # 0줄로 만든 뒤 ＋ → 1줄
    p.evaluate("() => { var d = document.querySelector('.veil #fRows .frow .fdel'); d.click(); }")
    p.wait_for_timeout(200)
    chk(nrows(p) == 0, '× 로 모두 지우면 0줄', nrows(p))
    tap(p, *center(p, '.veil #fAdd'))
    chk(nrows(p) == 1, '0줄에서 ＋ 터치 → 1줄 새로', nrows(p))
    tap(p, *center(p, '.veil #fAdd'))
    chk(nrows(p) == 2, '1줄에서 ＋ 터치 → 2줄', nrows(p))
    tap(p, *center(p, '.veil #fAdd'))
    chk(nrows(p) == 3, '2줄에서 ＋ 터치 → 3줄', nrows(p))
    cols = p.evaluate("""() => { var r = document.querySelectorAll('.veil #fRows .frow');
        var z = r[r.length - 1];
        return { sel: !!z.querySelector('.fsel'), val: !!z.querySelector('.fval'), del: !!z.querySelector('.fdel'),
                 cols: getComputedStyle(z).gridTemplateColumns }; }""")
    chk(cols['sel'] and cols['val'] and cols['del'], '새 줄 = [항목][검색값][×]', cols)
    shot(p, 'b_01_f폰_3줄')

    # 둘째 줄 × 터치 → 2줄 (한 줄만 빠진다)
    tap(p, *center(p, '.veil #fRows .frow:nth-child(2) .fdel'))
    chk(nrows(p) == 2, '× 터치 → 한 줄만 삭제', nrows(p))

    # 값 채우고 기본값 저장 → 적용
    p.select_option('.veil #fRows .frow:nth-child(1) .fsel', 'n')
    p.fill('.veil #fRows .frow:nth-child(1) .fval', '알')
    p.select_option('.veil #fRows .frow:nth-child(2) .fsel', 'o')
    p.fill('.veil #fRows .frow:nth-child(2) .fval', '호주')
    p.wait_for_timeout(180)
    tap(p, *center(p, '.veil [data-x="saveDef"]'))
    msg = p.evaluate("() => { var e = document.querySelector('.veil .sheet-toast'); return e ? e.innerText : ''; }")
    chk('기본 검색 조건을 저장' in msg and '2개' in msg, '기본값으로 저장 (2개)', msg)
    tap(p, *center(p, '.veil [data-x="apply"]'))
    p.wait_for_timeout(700)
    chk(nsheets(p) == 0, '검색(적용) → 시트 닫힘', nsheets(p))
    fl = p.evaluate("() => (App.S.stk || {}).fl || []")
    chk(len(fl) == 2, '적용된 조건 2개', fl)
    num = p.evaluate("() => { var e = document.querySelector('#page .fbtn[data-v=\"stock\"] .fnum'); return e ? e.textContent : ''; }")
    chk(num == '2', '[필터] 버튼 조건 수 2', num)
    shot(p, 'b_02_적용후')

    # 다시 열면 적용 중 2줄 · 초기화는 저장한 기본값 2줄로
    p.evaluate("() => document.querySelector('#page .fbtn[data-v=\"stock\"]').click()")
    p.wait_for_timeout(700)
    chk(nrows(p) == 2, '다시 열면 적용 중 2줄', nrows(p))
    tap(p, *center(p, '.veil #fRows .frow:first-child .fdel'))
    chk(nrows(p) == 1, '줄 하나 지움', nrows(p))
    tap(p, *center(p, '.veil [data-x="reset"]'))
    chk(nrows(p) == 2, '초기화 → 저장한 기본값 2줄', nrows(p))
    p.evaluate("() => { var x = document.querySelector('.veil .sheet-x'); x.click(); }")
    p.wait_for_timeout(400)
    p.close()


def c_drag(b):
    print('== C. 폰 — 손잡이 위로 = 확장 · 아래로 = 접힘/닫힘 =========================')
    p = new_page(b, 390, 844, mobile=True)
    goto(p, 'stock', 'raw')

    p.evaluate("() => document.querySelector('#page .fbtn[data-v=\"stock\"]').click()")
    p.wait_for_timeout(800)
    b0 = box(p)
    chk(nsheets(p) == 1 and b0['exp'] is False, '검색 조건 시트 — 처음엔 기본 높이', b0)
    hp = handle_pt(p)
    swipe(p, hp[0], hp[1], -220, steps=9)
    b1 = box(p)
    chk(b1['exp'] is True, '위로 끌면 확장 상태(sheet-exp)', b1)
    chk(b1['h'] > b0['h'] + 40, '위로 끌면 시트 높이가 실제로 커짐', (b0['h'], b1['h']))
    want = round(844 * 0.94)
    chk(abs(b1['h'] - want) <= 3, '확장 높이 = 화면의 94% (' + str(want) + ')', b1['h'])
    chk(b1['top'] >= 0 and b1['bottom'] <= 844 + 1, '확장해도 화면 안', b1)
    chk(b1['tf'] in ('', 'translate3d(0,0,0)', 'none'), '확장 뒤 제자리(transform 없음)', b1['tf'])
    shot(p, 'c_01_검색조건_확장')

    # 확장 상태에서 손잡이를 짧게 잡았다 놓아도 그대로 확장 유지
    tap(p, *handle_pt(p))
    chk(box(p)['exp'] is True and nsheets(p) == 1, '손잡이 탭 → 확장 유지', box(p))

    # 아래로 200 → 기본 높이로 접힘(닫히지 않음)
    swipe(p, *handle_pt(p), 200, steps=9)
    b2 = box(p)
    chk(nsheets(p) == 1 and b2['exp'] is False, '아래로 끌면 확장 → 기본 높이로 접힘', b2)
    chk(abs(b2['h'] - b0['h']) <= 6, '접힌 높이 = 처음 높이', (b0['h'], b2['h']))
    chk(b2['top'] >= 0 and b2['bottom'] <= 844 + 1, '접힌 뒤에도 화면 안', b2)

    # 기본 높이에서 아래로 크게 → 닫힘
    swipe(p, *handle_pt(p), 260, steps=8)
    chk(nsheets(p) == 0, '기본 높이에서 아래로 끌면 닫힘', nsheets(p))

    # 메뉴 시트
    p.evaluate("() => document.getElementById('mMenu').click()")
    p.wait_for_timeout(800)
    drag_sheet(p, '메뉴', need='메뉴')

    # 정렬 기준 시트
    close_all(p)
    goto(p, 'stock', 'raw')
    p.evaluate("() => document.querySelector('#page .sortbtn').click()")
    p.wait_for_timeout(800)
    drag_sheet(p, '정렬 기준', need='정렬 기준')

    # 입고 등록 (내용이 화면보다 길다)
    close_all(p)
    p.evaluate("() => App.openIn()")
    p.wait_for_timeout(800)
    drag_sheet(p, '입고 등록', need='입고')

    # 출고 등록
    close_all(p)
    p.evaluate("() => App.openOutSheet(null, null)")
    p.wait_for_timeout(800)
    drag_sheet(p, '출고 등록', need='출고')

    # 해동·이동
    close_all(p)
    goto(p, 'history', '')
    ok = p.evaluate("""() => { var b = document.querySelector('#page [data-act="io"][data-v="thaw"]');
        if (!b) return false; b.click(); return true; }""")
    p.wait_for_timeout(800)
    if ok and nsheets(p):
        drag_sheet(p, '해동·이동', need='해동')
    else:
        chk(False, '해동·이동 시트가 열리지 않음')

    # 짧게(40px) 끌면 제자리
    close_all(p)
    goto(p, 'stock', 'raw')
    p.evaluate("() => document.querySelector('#page .fbtn[data-v=\"stock\"]').click()")
    p.wait_for_timeout(700)
    swipe(p, *handle_pt(p), 40, steps=5, delay=0.05)
    chk(nsheets(p) == 1 and box(p)['exp'] is False, '짧게(40px) 끌면 닫히지 않고 제자리', box(p))
    p.evaluate("() => document.querySelector('.veil .sheet-x').click()")
    p.wait_for_timeout(400)
    p.close()


def d_keyboard(b):
    print('== D. 폰 — 키보드가 올라와도 확장 시트가 화면 밖으로 나가지 않는다 ============')
    p = new_page(b, 390, 844, mobile=True)
    goto(p, 'stock', 'raw')
    p.evaluate("() => document.querySelector('#page .fbtn[data-v=\"stock\"]').click()")
    p.wait_for_timeout(700)
    swipe(p, *handle_pt(p), -200, steps=9)
    chk(box(p)['exp'] is True, '확장 상태', box(p)['exp'])
    p.evaluate("""() => { window.__vv = App.vvBox;
        App.vvBox = function () { return { top: 0, height: 470, kb: 445 }; };
        window.dispatchEvent(new Event('resize')); }""")
    p.wait_for_timeout(500)
    b1 = box(p)
    chk(b1['h'] <= round(470 * 0.94) + 2, '키보드 위(470)에서 확장 높이도 줄어든다', b1['h'])
    chk(b1['top'] >= 0 and b1['bottom'] <= 470 + 2, '시트 상단·하단이 키보드 위 화면 안', b1)
    # 시트 안에서 줄을 더해도 화면 밖으로 나가지 않는다
    p.evaluate("() => { for (var i = 0; i < 4; i++) document.querySelector('.veil #fAdd').click(); }")
    p.wait_for_timeout(400)
    b2 = box(p)
    chk(b2['top'] >= 0 and b2['bottom'] <= 470 + 2, '줄을 더해도 키보드 위 화면 안', b2)
    p.evaluate("() => { App.vvBox = window.__vv; window.dispatchEvent(new Event('resize')); }")
    p.wait_for_timeout(300)
    p.close()


def e_toast(b):
    print('== E. 폰 — 시트 안 토스트가 아래 바 위에 보인다 ============================')
    p = new_page(b, 390, 844, mobile=True)
    goto(p, 'stock', 'raw')
    p.evaluate("() => document.querySelector('#page .fbtn[data-v=\"stock\"]').click()")
    p.wait_for_timeout(800)
    # 값 없이 저장 → 안내 토스트는 없으니, ＋ 로 새 줄을 만들어 focus 상태에서 저장 토스트를 본다
    tap(p, *center(p, '.veil [data-x="saveDef"]'))
    t = toast(p)
    chk(t is not None and '기본 검색 조건을 저장' in t['txt'], '저장 토스트 문구', t and t['txt'])
    chk(t and t['op'] == '1' and int(t['z']) >= 5, '토스트가 보이고 시트 위(z≥5)', t and (t['op'], t['z']))
    chk(t and t['rect'][3] > 4 and t['rect'][1] + t['rect'][3] <= t['fTop'] + 2,
        '토스트가 아래 바 바로 위(가리지 않음)', t and (round(t['rect'][1] + t['rect'][3]), t['fTop']))
    if t:
        mean = mean_dark(p, t['rect'])
        chk(mean < 90, '토스트 픽셀이 실제로 어둡게 그려짐', round(mean, 1))
    shot(p, 'e_01_시트토스트')
    p.close()


def f_fit(b):
    print('== F. PC 1440 · 폰 390/360 넘침 0 ======================================')
    p = new_page(b, 1440, 900)
    for name, view, arg in SCREENS + [('오늘 현황', 'dash', '')]:
        goto(p, view, arg)
        chk(over(p) == 0, 'PC ' + name + ' 넘침 0', over(p))
    p.close()
    for w, h in ((390, 844), (360, 800)):
        p = new_page(b, w, h, mobile=True)
        for name, view, arg in SCREENS:
            goto(p, view, arg)
            chk(over(p) == 0, str(w) + ' ' + name + ' 넘침 0', over(p))
            p.evaluate("(s) => { var b = document.querySelector('#page .fbtn[data-v=\"' + s + '\"]'); if (b) b.click(); }",
                       scope_of(view, arg))
            p.wait_for_timeout(600)
            if nsheets(p):
                chk(over(p) == 0, str(w) + ' ' + name + ' 검색 조건 넘침 0', over(p))
                bb = box(p)
                chk(bb['bottom'] <= h + 1 and bb['top'] >= 0, str(w) + ' ' + name + ' 시트 화면 안', bb)
                if w == 390 and name == '재고':
                    shot(p, 'f_01_검색조건_390')
                p.evaluate("() => { var x = document.querySelector('.veil .sheet-x'); if (x) x.click(); }")
                p.wait_for_timeout(350)
        p.close()


def main():
    srv = serve()
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(args=['--no-sandbox'])
            a_pc(b)
            b_mobile_rows(b)
            c_drag(b)
            d_keyboard(b)
            e_toast(b)
            f_fit(b)
            b.close()
    finally:
        srv.shutdown()

    writes = [x for x in M.STATE['posts'] if x[0] != 'RPC']
    print()
    print('  DB 쓰기 시도', len(writes), writes[:4])
    print('  콘솔 오류', len(errors), errors[:4])
    if writes:
        fails.append('DB 쓰기 %d건' % len(writes))
    if errors:
        fails.append('콘솔 오류 %d건' % len(errors))
    print()
    if fails:
        print('실패 %d:' % len(fails))
        for f in fails:
            print('  -', f)
        sys.exit(1)
    print('전부 통과')


if __name__ == '__main__':
    main()
