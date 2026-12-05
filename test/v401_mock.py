# -*- coding: utf-8 -*-
"""ERP v4.0.1 모의 테스트 — 가짜 Supabase, 운영 데이터는 건드리지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v401_mock.py

검사 (전부 **실제 터치** — CDP Input.dispatchTouchEvent 로 touchstart/move/end + pointer)
  A. 검색 조건 시트 — 빈 값 ＋ → 시트 안 토스트가 시트 위에 또렷하게 보임(픽셀 확인까지)
  B. 검색 조건 시트 — 값 입력 ＋ → 칩 1개만(유령 클릭 0) · 키보드 올라온 상태에서도 1개
  C. 검색 조건 시트 — 추천 후보 [추가] · 칩 × · 초기화 · 기본값으로 저장 · 적용
  D. 손잡이 터치 스와이프 닫기 — 검색 조건 · 메뉴 · 정렬 기준 · 입고 등록 · 출고 등록 · 해동·이동
  E. 짧게 끌면 제자리로 돌아오고, 그 뒤에도 × 로 닫힌다
  F. 메뉴 시트 행 · 정렬 시트 행도 터치로 눌린다
  G. 390·360 넘침 0 · 콘솔 오류 0 · DB 쓰기 0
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

PORT = 8843
BASE = 'http://127.0.0.1:%d/index.html' % PORT
OUT = '/workspace/downloads/erp-v4-0-1-모의'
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


def new_page(b, w, h):
    p = b.new_page(viewport={'width': w, 'height': h}, is_mobile=True, has_touch=True,
                   user_agent='Mozilla/5.0 (Linux; Android 14; SM-S918N) AppleWebKit/537.36 '
                              '(KHTML, like Gecko) SamsungBrowser/25.0 Chrome/121.0.0.0 Mobile Safari/537.36')
    p.on('pageerror', lambda e: errors.append('pageerror:' + str(e)))
    p.on('console', lambda m: errors.append('console:' + m.text) if m.type == 'error' else None)
    p.route('**/gzufnyglmvgzqltepock.supabase.co/**', M.handler)
    p.goto(BASE, wait_until='domcontentloaded')
    p.wait_for_timeout(400)
    M.login(p)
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
    p.wait_for_timeout(320)


def swipe(p, x, y, dy, steps=8, delay=0.018):
    touch(p, 'touchStart', (x, y))
    for i in range(steps):
        time.sleep(delay)
        touch(p, 'touchMove', (x, y + dy * (i + 1) / steps))
    touch(p, 'touchEnd', None)
    p.wait_for_timeout(620)


def center(p, sel):
    return p.evaluate("""(s) => { var e = document.querySelector(s); if (!e) return null;
        var r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }""", sel)


def handle_pt(p):
    return p.evaluate("""() => { var h = document.querySelector('.veil .sheet-h'); if (!h) return null;
        var r = h.getBoundingClientRect(); return [r.x + Math.min(80, r.width / 2), r.y + 9]; }""")


def nsheets(p):
    return p.evaluate("() => document.querySelectorAll('.veil .sheet').length")


def title(p):
    return p.evaluate("() => { var h = document.querySelector('.veil .sheet-h h3'); return h ? h.textContent : ''; }")


def dark_at(p, rect):
    """그 사각형 한가운데 픽셀이 어두운지 (토스트가 실제로 그려졌는지)"""
    clip = {'x': rect[0], 'y': rect[1], 'width': max(2, rect[2]), 'height': max(2, rect[3])}
    png = p.screenshot(clip=clip)
    im = Image.open(io_bytes(png)).convert('RGB')
    a = np.asarray(im).reshape(-1, 3)
    return float(a.mean())


def io_bytes(b):
    import io
    return io.BytesIO(b)


# ------------------------------------------------------------------- 검사
def a_empty_plus(b):
    print('== A. 빈 값 ＋ — 시트 안 토스트 =======================================')
    p = new_page(b, 412, 915)
    p.evaluate("() => App.go('stock','raw')")
    p.wait_for_timeout(700)
    p.evaluate("() => document.querySelector('#page .idxq .fbtn').click()")
    p.wait_for_timeout(650)
    chk(title(p) == '검색 조건', '검색 조건 시트 열림', title(p))

    pt = center(p, '.veil #fAdd')
    tap(p, pt[0], pt[1])
    t = p.evaluate("""() => { var e = document.querySelector('.veil .sheet .sheet-toast');
        if (!e) return null; var r = e.getBoundingClientRect(), cs = getComputedStyle(e);
        var inp = document.querySelector('.veil #fVal').getBoundingClientRect();
        return { txt: e.innerText.replace(/\\s+/g, ' ').trim(), op: cs.opacity, z: cs.zIndex,
                 rect: [r.x, r.y, r.width, r.height], vh: window.innerHeight, vw: window.innerWidth,
                 inpBottom: Math.round(inp.bottom) }; }""")
    chk(t is not None, '＋ 눌렀을 때 시트 안 토스트가 생김', t and t['txt'])
    chk(t and '검색값을 입력하세요' in t['txt'], '토스트 문구 = 검색값을 입력하세요', t and t['txt'])
    chk(t and t['op'] == '1' and int(t['z']) >= 5, '토스트가 보이고(z=9) 시트 내용 위', t and (t['op'], t['z']))
    chk(t and t['rect'][1] >= 0 and t['rect'][1] + t['rect'][3] <= t['vh'], '토스트가 화면 안', t and t['rect'])
    chk(t and t['rect'][1] > t['inpBottom'] + 30, '토스트가 입력줄 아래(가리지 않음)',
        t and (round(t['rect'][1]), t['inpBottom']))
    mean = dark_at(p, t['rect']) if t else 255
    chk(mean < 90, '토스트 픽셀이 실제로 어둡게 그려짐', round(mean, 1))
    shot(p, 'a_01_빈값_토스트')

    # 초기화 · 기본값 · 적용 버튼도 터치로 눌린다
    pt = center(p, '.veil [data-x="saveDef"]')
    tap(p, pt[0], pt[1])
    msg = p.evaluate("() => { var e = document.querySelector('.veil .sheet .sheet-toast'); return e ? e.innerText : ''; }")
    chk('기본 검색 조건을 저장' in msg, '[기본값으로 저장] 터치 동작', msg)
    chk(nsheets(p) == 1, '저장해도 시트는 닫히지 않음', nsheets(p))
    p.close()


def f_value_plus(b):
    print('== B. 값 입력 ＋ — 칩 1개 · 키보드 상태 ===============================')
    p = new_page(b, 412, 915)
    p.evaluate("() => App.go('stock','raw')")
    p.wait_for_timeout(700)
    p.evaluate("() => document.querySelector('#page .idxq .fbtn').click()")
    p.wait_for_timeout(650)

    p.fill('.veil #fVal', '로인')
    p.wait_for_timeout(250)
    pt = center(p, '.veil #fAdd')
    tap(p, pt[0], pt[1])
    chips = p.evaluate("() => [...document.querySelectorAll('.veil .fbchip')].map(e => e.innerText.replace(/\\s+/g, ''))")
    chk(len(chips) == 1, '＋ 한 번에 칩 1개만 (유령 클릭 0)', chips)
    chk(chips and chips[0].startswith('품명:로인'), '칩 = 품명:로인', chips)
    chk(p.evaluate("() => document.querySelector('.veil #fVal').value") == '', '담은 뒤 입력칸 비움')
    chk('조건에 담았습니다' in p.evaluate("() => { var e = document.querySelector('.veil .sheet-toast'); return e ? e.innerText : ''; }"),
        '담김 확인 토스트', )
    shot(p, 'b_01_칩담김')

    # 키보드가 올라온 상태 (visualViewport 줄어듦) 에서도 ＋ 가 먹는다
    p.evaluate("""() => { window.__vv = App.vvBox;
        App.vvBox = function () { return { top: 0, height: 470, kb: 445 }; }; }""")
    p.wait_for_timeout(350)
    p.fill('.veil #fVal', '알전각')
    p.wait_for_timeout(250)
    pt = center(p, '.veil #fAdd')
    tap(p, pt[0], pt[1])
    chips = p.evaluate("() => [...document.querySelectorAll('.veil .fbchip')].map(e => e.innerText.replace(/\\s+/g, ''))")
    chk(len(chips) == 2 and any('알전각' in c for c in chips), '키보드 올라온 상태에서도 ＋ 동작', chips)
    p.evaluate("() => { App.vvBox = window.__vv; }")
    p.wait_for_timeout(250)
    p.close()


def c_other_buttons(b):
    print('== C. 추천 후보 · 칩 × · 초기화 · 적용 ===============================')
    p = new_page(b, 412, 915)
    p.evaluate("() => App.go('stock','raw')")
    p.wait_for_timeout(700)
    p.evaluate("() => document.querySelector('#page .idxq .fbtn').click()")
    p.wait_for_timeout(650)

    n_cand = p.evaluate("() => document.querySelectorAll('.veil .frec').length")
    chk(n_cand > 0, '추천 후보 있음', n_cand)
    want = p.evaluate("() => { var e = document.querySelector('.veil .frec .frv'); return e ? e.textContent : ''; }")
    pt = center(p, '.veil .frec')
    tap(p, pt[0], pt[1])
    chips = p.evaluate("() => [...document.querySelectorAll('.veil .fbchip')].map(e => e.innerText.replace(/\\s+/g, ''))")
    chk(len(chips) == 1 and want.replace(' ', '') in chips[0].replace(' ', ''), '추천 후보 [추가] 터치 → 칩', (want, chips))

    pt = center(p, '.veil .fbx')
    tap(p, pt[0], pt[1])
    chips = p.evaluate("() => [...document.querySelectorAll('.veil .fbchip')].map(e => e.innerText.replace(/\\s+/g, ''))")
    chk(len(chips) == 0, '칩 × 터치 → 하나만 빠짐(유령 클릭 0)', chips)

    pt = center(p, '.veil #fVal')
    tap(p, pt[0], pt[1])
    p.evaluate("() => { var i = document.querySelector('.veil #fVal'); i.value = '로인'; i.dispatchEvent(new Event('input', {bubbles:true})); }")
    p.wait_for_timeout(200)
    pt = center(p, '.veil #fAdd')
    tap(p, pt[0], pt[1])
    chk(p.evaluate("() => document.querySelectorAll('.veil .fbchip').length") == 1, '다시 담김')

    pt = center(p, '.veil [data-x="reset"]')
    tap(p, pt[0], pt[1])
    chk(p.evaluate("() => document.querySelectorAll('.veil .fbchip').length") == 0, '[초기화] 터치 동작')
    msg = p.evaluate("() => { var e = document.querySelector('.veil .sheet-toast'); return e ? e.innerText : ''; }")
    chk('비웠습니다' in msg or '되돌렸습니다' in msg, '초기화 토스트', msg)

    p.evaluate("() => { var i = document.querySelector('.veil #fVal'); i.value = '알전각'; i.dispatchEvent(new Event('input', {bubbles:true})); }")
    p.wait_for_timeout(150)
    tap(p, *center(p, '.veil #fAdd'))
    pt = center(p, '.veil [data-x="apply"]')
    tap(p, pt[0], pt[1])
    p.wait_for_timeout(700)
    chk(nsheets(p) == 0, '[적용] 터치 → 시트 닫힘', nsheets(p))
    fl = p.evaluate("() => (App.S.stk || {}).fl || []")
    chk(len(fl) == 1 and fl[0].get('v') == '알전각', '적용된 조건이 화면에 반영', fl)
    fbtn = p.evaluate("() => { var e = document.querySelector('#page .idxq .fbtn.on b.fnum'); return e ? e.textContent : ''; }")
    chk(fbtn == '1', '[필터] 버튼에 조건 수 1', fbtn)
    shot(p, 'c_01_적용후')
    p.close()


SHEETS = [
    ('검색 조건', "() => { App.go('stock','raw'); }", "() => document.querySelector('#page .idxq .fbtn').click()"),
    ('메뉴', None, "() => document.getElementById('mMenu').click()"),
    ('정렬 기준', "() => App.go('stock','raw')", "() => document.querySelector('#page .sortbtn').click()"),
    ('입고 등록', None, "() => App.openIn()"),
    ('출고 등록', None, "() => App.openOutSheet(null, null)"),
]


def d_handle_all(b):
    print('== D. 손잡이 터치 스와이프 — 모든 시트 ================================')
    p = new_page(b, 412, 915)
    for name, pre, opener in SHEETS:
        if pre:
            p.evaluate(pre)
            p.wait_for_timeout(650)
        p.evaluate(opener)
        p.wait_for_timeout(700)
        t = title(p)
        hp = handle_pt(p)
        if not hp:
            chk(False, name + ' 시트가 열리지 않음', t)
            continue
        swipe(p, hp[0], hp[1], 260)
        closed = nsheets(p) == 0
        chk(t == name and closed, name + ' — 손잡이 터치로 닫힘', (t, nsheets(p)))
        if nsheets(p):
            p.evaluate("() => { var x = document.querySelector('.veil .sheet-x'); if (x) x.click(); }")
            p.wait_for_timeout(400)

    # 해동 · 이동 (입출고 화면의 버튼으로)
    p.evaluate("() => App.go('history')")
    p.wait_for_timeout(800)
    ok = p.evaluate("""() => { var b = document.querySelector('#page [data-act="io"][data-v="thaw"]');
        if (!b) return false; b.click(); return true; }""")
    p.wait_for_timeout(700)
    t = title(p)
    hp = handle_pt(p)
    if hp:
        swipe(p, hp[0], hp[1], 260)
        chk('해동' in t and nsheets(p) == 0, '해동 · 이동 — 손잡이 터치로 닫힘', (t, nsheets(p)))
    else:
        chk(False, '해동 · 이동 시트가 열리지 않음', ok)
    p.close()


def e_snap_back(b):
    print('== E. 짧게 끌면 제자리 · 그 뒤 × 로 닫힘 ==============================')
    p = new_page(b, 412, 915)
    p.evaluate("() => App.go('stock','raw')")
    p.wait_for_timeout(700)
    p.evaluate("() => document.querySelector('#page .idxq .fbtn').click()")
    p.wait_for_timeout(650)
    hp = handle_pt(p)
    swipe(p, hp[0], hp[1], 40, steps=5, delay=0.05)
    still = nsheets(p) == 1
    tf = p.evaluate("() => { var s = document.querySelector('.veil .sheet'); return s ? s.style.transform : 'gone'; }")
    chk(still and tf in ('', 'translate3d(0,0,0)'), '40px 만 끌면 닫히지 않고 제자리', (nsheets(p), tf))
    pt = center(p, '.veil .sheet-x')
    tap(p, pt[0], pt[1])
    p.wait_for_timeout(400)
    chk(nsheets(p) == 0, '그 뒤 × 터치로 닫힘', nsheets(p))

    # 손잡이를 잡은 채 위로 끌어도 시트가 사라지지 않는다
    p.evaluate("() => document.querySelector('#page .idxq .fbtn').click()")
    p.wait_for_timeout(650)
    hp = handle_pt(p)
    swipe(p, hp[0], hp[1], -120, steps=6)
    chk(nsheets(p) == 1, '위로 끌어도 닫히지 않음', nsheets(p))
    p.close()


def f_rows(b):
    print('== F. 메뉴 · 정렬 시트 행 터치 ======================================')
    p = new_page(b, 412, 915)
    p.evaluate("() => document.getElementById('mMenu').click()")
    p.wait_for_timeout(700)
    pt = center(p, '.veil .menurow[data-act="menuGo"]')
    tap(p, pt[0], pt[1])
    p.wait_for_timeout(800)
    chk(nsheets(p) == 0, '메뉴 행 터치 → 시트 닫힘', nsheets(p))
    view = p.evaluate("() => App.S.view")
    chk(view not in ('', None), '메뉴 행 터치 → 화면 이동', view)

    p.evaluate("() => App.go('stock','raw')")
    p.wait_for_timeout(700)
    p.evaluate("() => document.querySelector('#page .sortbtn').click()")
    p.wait_for_timeout(650)
    pt = center(p, '.veil .msort-row:nth-child(2)')
    tap(p, pt[0], pt[1])
    p.wait_for_timeout(700)
    chk(nsheets(p) == 0, '정렬 행 터치 → 시트 닫힘', nsheets(p))
    lab = p.evaluate("() => { var e = document.querySelector('#page .sortbtn'); return e ? e.innerText.replace(/\\s+/g, '') : ''; }")
    chk('이름순' in lab, '정렬 행 터치 → 이름순으로 바뀜', lab)
    p.close()


def g_fit(b):
    print('== G. 390 · 360 마무리 =============================================')
    for w, h in ((390, 844), (360, 800)):
        p = new_page(b, w, h)
        p.evaluate("() => App.go('stock','raw')")
        p.wait_for_timeout(700)
        chk(over(p) == 0, str(w) + ' 재고 넘침 0', over(p))
        p.evaluate("() => document.querySelector('#page .idxq .fbtn').click()")
        p.wait_for_timeout(650)
        chk(over(p) == 0, str(w) + ' 검색 조건 시트 넘침 0', over(p))
        box = p.evaluate("""() => { var s = document.querySelector('.veil .sheet'); var r = s.getBoundingClientRect();
            var f = s.querySelector('.sheet-f').getBoundingClientRect();
            return { bottom: Math.round(r.bottom), vh: window.innerHeight, fbottom: Math.round(f.bottom) }; }""")
        chk(box['bottom'] <= box['vh'] + 1 and box['fbottom'] <= box['vh'] + 1,
            str(w) + ' 시트·아래 바가 화면 안', box)
        if w == 390:
            shot(p, 'g_01_검색조건_390')
        p.close()


def main():
    srv = serve()
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(args=['--no-sandbox'])
            # 터치 도구가 페이지마다 CDP 세션을 쓰므로 전역으로 하나 붙인다
            a_empty_plus(b)
            f_value_plus(b)
            c_other_buttons(b)
            d_handle_all(b)
            e_snap_back(b)
            f_rows(b)
            g_fit(b)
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
