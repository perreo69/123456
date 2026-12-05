# -*- coding: utf-8 -*-
"""ERP v4.0.3 모의 테스트 — 가짜 Supabase, 운영 데이터는 건드리지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v403_mock.py

이번 판에서 고친 것만 검사한다 (전수 점검 보고서 5개 항목).

A. 폰 390 — `+ 출고` 는 **시트만** 연다 (오늘 현황 · 입출고 · 상단 `+` 팝업)
   · 유령 view=input 페이지로 가지 않는다 · 닫으면 보던 화면·탭 그대로
B. PC 1440 — 헤더 `+ 입고 / + 해동·이동 / + 출고` · 오늘 현황 `+ 출고` 모두 시트만
C. 상단 `+`(#btnQuick) 노출 규칙 — 오늘 현황·입출고·재고 상세는 숨김, 재고·품목·거래처는 보임
   · aria-label = '빠른 입력'
D. 중복 정리 — 품목·거래처·설정·변경이력 화면의 상단 4탭 없음
   · ≡ 메뉴(화면 이동 5개)와 더보기 탭(도구·설정)이 같은 목록을 두 번 보여 주지 않는다
E. 제목 — 소비기한 임박 화면 제목이 '소비기한 임박' (전에는 '재고')
F. 대비 — 모바일 `≡`(#1D1D1F) · `···`(#3A3A3C) 아이콘이 흰 헤더에서 7:1 이상
G. 파란 버튼(.primary) 글씨는 PC·폰·시트 어디서나 #fff
H. 1440/390/360 가로 넘침 0 · 콘솔 오류 0 · DB 쓰기 0 · 금지어(줄돈/받을돈) 0
"""
import io
import os
import sys
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v34_mock as M            # 가짜 데이터 · 라우터 · 로그인 재사용

PORT = 8846
BASE = 'http://127.0.0.1:%d/index.html' % PORT
OUT = '/workspace/downloads/erp-v4-0-3-모의'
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
    p.route('**/gzufnyglmvgzqlpek.supabase.co/**', M.handler)
    p.goto(BASE, wait_until='domcontentloaded')
    p.wait_for_timeout(400)
    M.login(p)
    if mobile:
        p.cdp = p.context.new_cdp_session(p)
    return p


def shot(p, name):
    path = os.path.join(OUT, name + '.png')
    p.screenshot(path=path)
    return path


def over(p):
    return p.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def goto(p, view, arg=''):
    p.evaluate("(x) => App.go(x[0], x[1])", [view, arg or ''])
    p.wait_for_timeout(800)


def view(p):
    return p.evaluate("() => App.S.view")


def title(p):
    return p.evaluate("() => (document.getElementById('pageTitle') || {}).textContent || ''")


def nsheets(p):
    return p.evaluate("() => document.querySelectorAll('#modalRoot .veil .sheet').length")


def sheet_title(p):
    return p.evaluate("() => { var h = document.querySelector('#modalRoot .veil .sheet-h h3'); return h ? h.textContent : ''; }")


def close_sheets(p):
    for _ in range(4):
        if not nsheets(p):
            return
        p.evaluate("() => { var x = document.querySelector('#modalRoot .veil .sheet-x'); if (x) x.click(); }")
        p.wait_for_timeout(380)


def tap(p, x, y, hold=0.06):
    p.cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y, 'id': 1, 'radiusX': 6, 'radiusY': 6, 'force': 1}]})
    time.sleep(hold)
    p.cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
    p.wait_for_timeout(420)


def center(p, sel):
    return p.evaluate("""(s) => { var e = document.querySelector(s); if (!e) return null;
        var r = e.getBoundingClientRect(); if (!r.width && !r.height) return null;
        return [r.x + r.width / 2, r.y + r.height / 2]; }""", sel)


def tap_sel(p, sel):
    pt = center(p, sel)
    if not pt:
        return False
    tap(p, pt[0], pt[1])
    return True


def quick_visible(p):
    return p.evaluate("""() => { var e = document.getElementById('btnQuick'); if (!e) return null;
        var cs = getComputedStyle(e), r = e.getBoundingClientRect();
        return cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 0 && r.height > 0; }""")


def active_tab(p):
    return p.evaluate("""() => { var b = document.querySelector('#tabbar button.on');
        return b ? b.innerText.trim() : ''; }""")


def lum(rgb):
    def f(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def ratio(a, b):
    la, lb = lum(a), lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def rgb(s):
    n = [int(x) for x in s.replace('rgba(', '').replace('rgb(', '').replace(')', '').split(',')[:3]]
    return tuple(n)


# 파란 버튼 글씨색 — 화면·시트에 보이는 .primary 전부
PRIMARY_SCAN = """() => {
  var out = [];
  document.querySelectorAll('*').forEach(function (e) {
    var cs = getComputedStyle(e);
    if (!/\\bprimary\\b/.test(e.className && e.className.baseVal === undefined ? e.className : '')) return;
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    var r = e.getBoundingClientRect();
    if (!r.width || !r.height) return;
    var bg = cs.backgroundImage || '';
    if (bg.indexOf('gradient') < 0 && cs.backgroundColor === 'rgba(0, 0, 0, 0)') return;
    out.push({ cls: String(e.className), color: cs.color, bg: bg.slice(0, 60), txt: (e.innerText || '').trim().slice(0, 24) });
  });
  return out;
}"""


def blue_white(p, where):
    rows = p.evaluate(PRIMARY_SCAN)
    bad = [r for r in rows if r['color'] != 'rgb(255, 255, 255)']
    chk(not bad, where + ' — 파란 버튼 ' + str(len(rows)) + '개 중 글씨가 #fff 아닌 것 0', bad[:3])
    return rows


# ============================================================ A. 폰 — 유령 페이지
def a_mobile_ghost(b):
    print('== A. 폰 390 — + 출고는 시트만 (유령 view=input 없음) ==================')
    p = new_page(b, 390, 844, mobile=True)

    cases = [
        ('오늘 현황', 'dash', '', '#page .dact .io-btn[data-v="out"]', '오늘 현황'),
        ('입출고', 'history', '', '#page .io-btn[data-v="out"]', '입출고'),
    ]
    for name, v, arg, sel, tab in cases:
        goto(p, v, arg)
        before_view, before_title = view(p), title(p)
        ok = tap_sel(p, sel)
        p.wait_for_timeout(600)
        chk(ok, name + ' — ＋ 출고 버튼을 눌렀다', sel)
        chk(nsheets(p) == 1 and '출고' in sheet_title(p), name + ' — 출고 등록 시트만 열림', (nsheets(p), sheet_title(p)))
        chk(view(p) == before_view, name + ' — 화면(view) 그대로', (before_view, view(p)))
        chk(title(p) == before_title, name + ' — 제목 그대로', (before_title, title(p)))
        chk('#/input' not in p.evaluate("() => location.hash"), name + ' — 주소에 /input 없음', p.evaluate("() => location.hash"))
        chk(p.evaluate("() => document.body.getAttribute('data-view')") == before_view,
            name + ' — body[data-view] 그대로', p.evaluate("() => document.body.getAttribute('data-view')"))
        chk(active_tab(p) == tab, name + ' — 하단 탭 ' + tab + ' 켜짐', active_tab(p))
        chk(over(p) == 0, name + ' — 시트 위에서도 넘침 0', over(p))
        if name == '오늘 현황':
            shot(p, 'a_01_출고시트_열림')
        close_sheets(p)
        chk(nsheets(p) == 0 and view(p) == before_view and title(p) == before_title,
            name + ' — 시트를 닫으면 보던 화면 그대로', (view(p), title(p)))
        chk(active_tab(p) == tab, name + ' — 닫은 뒤에도 탭 ' + tab + ' 켜짐', active_tab(p))
        chk(over(p) == 0, name + ' — 닫은 뒤 넘침 0', over(p))
        shot(p, 'a_02_' + name + '_닫은뒤')

    # 상단 + → 빠른 입력 → 출고
    goto(p, 'manage', 'items')
    before = view(p)
    tap_sel(p, '#btnQuick')
    p.wait_for_timeout(500)
    chk(p.evaluate("() => !document.getElementById('popHost').hidden"), '상단 + → 빠른 입력 팝업 열림')
    tap_sel(p, '#popHost .hp-r[data-v="out"]')
    p.wait_for_timeout(700)
    chk(nsheets(p) == 1 and '출고' in sheet_title(p), '빠른 입력 › 출고 — 시트만 열림', sheet_title(p))
    chk(view(p) == before, '빠른 입력 › 출고 — 화면 그대로', (before, view(p)))
    close_sheets(p)
    chk(view(p) == before and p.evaluate("() => document.getElementById('popHost').hidden"),
        '닫은 뒤 품목 화면 그대로 · 팝업 닫힘', view(p))

    # 재고 상세의 [출고]도 화면을 바꾸지 않는다
    goto(p, 'stock', 'raw')
    p.evaluate("() => { var e = document.querySelector('.ws .ilist .it'); if (e) e.click(); }")
    p.wait_for_timeout(700)
    tap_sel(p, '#page .acts .io-btn[data-act="docOut"]')
    p.wait_for_timeout(700)
    chk(nsheets(p) == 1 and view(p) == 'stock', '재고 상세 [출고] — 시트만 · 재고 화면 유지', (nsheets(p), view(p)))
    close_sheets(p)
    chk(view(p) == 'stock' and p.evaluate("() => document.body.classList.contains('stk-doc')"),
        '재고 상세 [출고] 닫은 뒤 — 상세 화면과 상단 + 숨김 그대로', view(p))
    p.close()


# ============================================================ B. PC — 헤더 3버튼
def b_pc(b):
    print('== B. PC 1440 — 헤더 +입고/+해동·이동/+출고 · 오늘 현황 +출고 = 시트만 =======')
    p = new_page(b, 1440, 900)
    goto(p, 'dash', '')
    for cls, need, name in (('in', '입고', '입고'), ('th', '해동', '해동·이동'), ('ou', '출고', '출고')):
        before = view(p)
        p.click('button.it-act.' + cls)
        p.wait_for_timeout(700)
        chk(nsheets(p) == 1 and need in sheet_title(p), 'PC 헤더 + ' + name + ' — 시트만', (nsheets(p), sheet_title(p)))
        chk(view(p) == before, 'PC 헤더 + ' + name + ' — view 그대로', (before, view(p)))
        chk('#/input' not in p.evaluate("() => location.hash"), 'PC 헤더 + ' + name + ' — 주소 그대로', p.evaluate("() => location.hash"))
        close_sheets(p)
        chk(nsheets(p) == 0 and view(p) == 'dash', 'PC 헤더 + ' + name + ' — 닫으면 오늘 현황', view(p))

    # PC 오늘 현황의 화면 안 입출고 묶음은 설계상 숨김(헤더 텍스트 3버튼이 그 역할)
    chk(p.evaluate("() => { var e = document.querySelector('#page .dact .iogroup'); return e ? getComputedStyle(e).display : 'none'; }") == 'none',
        'PC 오늘 현황 — 중복 입출고 묶음은 숨김(헤더가 대표)', '')
    chk(over(p) == 0, 'PC 오늘 현황 — 넘침 0(4px 넘침 소멸)', over(p))
    shot(p, 'b_02_PC_오늘현황')

    # 유령 페이지 자체가 사라졌는지
    chk(p.evaluate("() => typeof App.VIEWS.input") == 'undefined', 'A.VIEWS.input(유령 화면) 제거됨')
    p.evaluate("() => App.go('input', 'out')")
    p.wait_for_timeout(600)
    chk(view(p) == 'dash', "go('input') → 대시보드로 안전하게", view(p))
    p.close()


# ============================================================ C. 상단 + 규칙
def c_quick(b):
    print('== C. 상단 + 노출 규칙 · aria-label ====================================')
    p = new_page(b, 390, 844, mobile=True)
    rules = [
        ('오늘 현황', 'dash', '', False),
        ('입출고', 'history', '', False),
        ('재고', 'stock', 'raw', True),
        ('품목', 'manage', 'items', True),
        ('거래처', 'manage', 'partners', True),
        ('소비기한 임박', 'expiry', 'all', True),
        ('설정', 'settings', '', True),
        ('엑셀', 'excel', 'import', True),
        ('더보기', 'more', '', True),
    ]
    for name, v, arg, want in rules:
        goto(p, v, arg)
        q = quick_visible(p)
        chk(q == want, '폰 ' + name + ' — 상단 + ' + ('보임' if want else '숨김'), q)
        if name == '오늘 현황':
            shot(p, 'c_01_오늘현황_플러스숨김')
        if name == '재고':
            shot(p, 'c_02_재고_플러스보임')

    # 재고 상세 — 숨김
    goto(p, 'stock', 'raw')
    p.evaluate("() => { var e = document.querySelector('.ws .ilist .it'); if (e) e.click(); }")
    p.wait_for_timeout(700)
    chk(p.evaluate("() => document.body.classList.contains('stk-doc')"), '재고 상세(폰) — stk-doc 상태')
    chk(quick_visible(p) is False, '재고 상세 — 상단 + 숨김', quick_visible(p))
    shot(p, 'c_03_재고상세_플러스숨김')
    p.click('#page .mback')
    p.wait_for_timeout(600)

    aria = p.evaluate("() => document.getElementById('btnQuick').getAttribute('aria-label')")
    chk(aria == '빠른 입력', '상단 + aria-label = 빠른 입력', aria)
    p.close()


# ============================================================ D. 중복 정리
def d_dupes(b):
    print('== D. 중복 정리 — 상단 4탭 · ≡ 메뉴 ↔ 더보기 ===========================')
    p = new_page(b, 390, 844, mobile=True)
    for name, v, arg in (('품목', 'manage', 'items'), ('거래처', 'manage', 'partners'),
                         ('설정', 'settings', ''), ('변경이력', 'manage', 'audit')):
        goto(p, v, arg)
        n = p.evaluate("() => document.querySelectorAll('#page .subtabs, #page .stab').length")
        chk(n == 0, '폰 ' + name + ' — 화면 안 4탭 없음', n)
        chk(title(p) in (name, '품목 · 거래처', '설정 · 이력'), '폰 ' + name + ' — 제목', title(p))
        if name == '품목':
            shot(p, 'd_01_품목_탭제거')

    # ≡ 메뉴 — 업무 화면 이동만
    goto(p, 'dash', '')
    p.evaluate("() => document.getElementById('mMenu').click()")
    p.wait_for_timeout(800)
    chk(nsheets(p) == 1 and sheet_title(p) == '메뉴', '≡ 메뉴 시트 열림', sheet_title(p))
    menu = p.evaluate("""() => Array.from(document.querySelectorAll('#modalRoot .veil .sheet .menurow .tx b')).map(function (b) { return b.textContent.trim(); })""")
    chk(menu == ['오늘 현황', '재고', '입출고', '품목', '거래처'], '≡ 메뉴 = 업무 화면 5개', menu)
    chk(not any(x in menu for x in ('설정', '변경이력', '엑셀', '로그아웃')), '≡ 메뉴에 도구·설정 없음', menu)
    shot(p, 'd_02_메뉴시트')
    close_sheets(p)

    # 더보기 탭 — 계정 · 도구 · 설정
    goto(p, 'more', '')
    more = p.evaluate("""() => Array.from(document.querySelectorAll('#page .menurow .tx b')).map(function (b) { return b.textContent.trim(); })""")
    chk(more == ['설정', '변경이력', '엑셀', '서버에서 다시 불러오기', '로그아웃'], '더보기 = 도구·설정 5줄', more)
    chk(not any(x in more for x in ('오늘 현황', '재고', '입출고', '품목', '거래처')), '더보기 화면 이동 목록 없음(중복 0)', more)
    who = p.evaluate("() => { var e = document.querySelector('#page .mp-who'); return e ? e.innerText.replace(/\\s+/g, ' ').trim() : ''; }")
    chk('tester@mir.co.kr' in who, '더보기 — 계정(이메일) 보임', who)
    shot(p, 'd_03_더보기')
    chk(not (set(menu) & set(more)), '≡ 메뉴 ↕ 더보기 — 같은 줄 0개', sorted(set(menu) & set(more)))

    # 더보기에서 설정·엑셀이 실제로 열리는지 (동선 유지)
    tap_sel(p, '#page .menurow:nth-child(1)')
    p.wait_for_timeout(700)
    chk(view(p) == 'settings', '더보기 › 설정 — 설정 화면 열림', view(p))
    goto(p, 'more', '')
    tap_sel(p, '#page .menurow:nth-child(3)')
    p.wait_for_timeout(700)
    chk(view(p) == 'excel', '더보기 › 엑셀 — 엑셀 화면 열림', view(p))
    p.close()


# ============================================================ E. 제목
def e_title(b):
    print('== E. 소비기한 임박 — 제목 ============================================')
    p = new_page(b, 1440, 900)
    goto(p, 'expiry', 'all')
    chk(title(p) == '소비기한 임박', 'PC 소비기한 임박 — 제목', title(p))
    sub = p.evaluate("() => document.getElementById('pageSub').textContent")
    chk('경과' in sub and 'D-7' in sub, 'PC 소비기한 임박 — 부제', sub)
    shot(p, 'e_01_PC_소비기한제목')
    goto(p, 'stock', 'raw')
    chk(title(p) == '재고', 'PC 재고 — 제목은 그대로 재고', title(p))
    p.evaluate("() => document.querySelector('#page .vtab') && 0")
    p.close()

    m = new_page(b, 390, 844, mobile=True)
    goto(m, 'expiry', 'all')
    chk(title(m) == '소비기한 임박', '폰 소비기한 임박 — 제목', title(m))
    shot(m, 'e_02_폰_소비기한제목')
    m.close()


# ============================================================ F. 대비
def f_contrast(b):
    print('== F. 모바일 ≡ · ··· 아이콘 대비 =======================================')
    p = new_page(b, 390, 844, mobile=True)
    goto(p, 'stock', 'raw')
    p.evaluate("() => { var e = document.querySelector('.ws .ilist .it'); if (e) e.click(); }")
    p.wait_for_timeout(800)
    vals = p.evaluate("""() => {
        var mn = document.querySelector('.appbar .ab-menu');
        var dt = document.querySelector('.doc .dots');
        var hd = document.querySelector('.appbar');
        var hcs = hd ? getComputedStyle(hd) : null;
        return { menu: mn ? getComputedStyle(mn).color : null,
                 dots: dt ? getComputedStyle(dt).color : null,
                 headBg: hcs ? (hcs.backgroundColor || '') : '' };
    }""")
    chk(vals['menu'] == 'rgb(29, 29, 31)', '≡ 아이콘 색 #1D1D1F', vals['menu'])
    chk(vals['dots'] == 'rgb(58, 58, 60)', '··· 아이콘 색 #3A3A3C', vals['dots'])
    # 헤더 실제 픽셀(로고 옆 빈 곳)로 대비 계산
    box = p.evaluate("""() => { var e = document.querySelector('.appbar'); var r = e.getBoundingClientRect();
        return [Math.round(r.x + r.width * 0.55), Math.round(r.y + r.height * 0.5), 6, 6]; }""")
    im = Image.open(io.BytesIO(p.screenshot(clip={'x': box[0], 'y': box[1], 'width': box[2], 'height': box[3]}))).convert('RGB')
    bg = tuple(int(v) for v in sorted(im.getdata())[len(list(im.getdata())) // 2])  # 중간 픽셀
    c1 = ratio(rgb(vals['menu']), bg)
    chk(c1 >= 7, '≡ 대비 %.2f:1 (헤더 배경 %s) — 7:1 이상' % (c1, bg), round(c1, 2))
    # 로트 카드(폰)의 ··· 도 같은 색인지
    dots2 = p.evaluate("""() => { var e = document.querySelector('.lt-mob .dots') || document.querySelector('.doc .dots');
        return e ? getComputedStyle(e).color : null; }""")
    chk(dots2 in ('rgb(58, 58, 60)',), '폰 로트 카드 ··· 아이콘 색 #3A3A3C', dots2)
    c2 = ratio(rgb(vals['dots']), (255, 255, 255))
    chk(c2 >= 7, '··· 대비 %.2f:1 (흰 바탕) — 7:1 이상' % c2, round(c2, 2))
    shot(p, 'f_01_헤더아이콘')
    p.close()


# ============================================================ G. 파란 버튼
def g_blue(b):
    print('== G. 파란 버튼 글씨색 #fff ==========================================')
    p = new_page(b, 1440, 900)
    screens = [('오늘 현황', 'dash', ''), ('재고', 'stock', 'raw'), ('입출고', 'history', ''),
               ('품목', 'manage', 'items'), ('거래처', 'manage', 'partners'), ('소비기한', 'expiry', 'all'),
               ('설정', 'settings', ''), ('엑셀', 'excel', 'import'), ('변경이력', 'manage', 'audit')]
    for name, v, arg in screens:
        goto(p, v, arg)
        rows = blue_white(p, 'PC ' + name)
        if v == 'dash':
            chk(all(r['color'] == 'rgb(255, 255, 255)' for r in rows), 'PC 오늘 현황 — 보이는 파란 버튼 글씨 #fff', [(r['txt'], r['color']) for r in rows])
    # 시트 푸터 저장 버튼
    p.evaluate("() => App.openOutSheet(null, null)")
    p.wait_for_timeout(700)
    rows = blue_white(p, 'PC 출고 등록 시트')
    chk(any('저장' in (r['txt'] or '') for r in rows), '출고 시트 — 저장 버튼이 파란 .primary', [r['txt'] for r in rows])
    close_sheets(p)
    p.close()

    for w, hh in ((390, 844), (360, 800)):
        m = new_page(b, w, hh, mobile=True)
        for name, v, arg in screens:
            goto(m, v, arg)
            rows = blue_white(m, str(w) + ' ' + name)
            if v == 'dash' and w == 390:
                chk(len(rows) >= 1 and any('입고' in (r['txt'] or '') for r in rows),
                    '390 오늘 현황 — ＋ 입고 파란 버튼 글씨 #fff', [(r['txt'], r['color']) for r in rows])
        # 폰: 출고·입고 시트 + 검색 조건 시트
        m.evaluate("() => App.openOutSheet(null, null)")
        m.wait_for_timeout(700)
        blue_white(m, str(w) + ' 출고 시트')
        if w == 390:
            shot(m, 'g_01_폰_출고시트')
        close_sheets(m)
        m.evaluate("() => App.openIn()")
        m.wait_for_timeout(700)
        blue_white(m, str(w) + ' 입고 시트')
        close_sheets(m)
        goto(m, 'stock', 'raw')
        m.evaluate("() => document.querySelector('#page .fbtn[data-v=\"stock\"]').click()")
        m.wait_for_timeout(800)
        blue_white(m, str(w) + ' 검색 조건 시트')
        close_sheets(m)
        m.close()


# ============================================================ H. 넘침·오류·쓰기
def h_fit(b):
    print('== H. 1440/390/360 넘침 0 · 금지어 0 ==================================')
    screens = [('오늘 현황', 'dash', ''), ('재고', 'stock', 'raw'), ('재고 전체', 'stock', 'all'),
               ('입출고', 'history', ''), ('품목', 'manage', 'items'), ('거래처', 'manage', 'partners'),
               ('변경이력', 'manage', 'audit'), ('소비기한', 'expiry', 'all'), ('설정', 'settings', ''),
               ('엑셀', 'excel', 'import'), ('더보기', 'more', '')]
    p = new_page(b, 1440, 900)
    for name, v, arg in screens:
        goto(p, v, arg)
        chk(over(p) == 0, 'PC ' + name + ' 넘침 0', over(p))
    body = p.evaluate("() => document.body.innerText")
    chk('줄돈' not in body and '받을돈' not in body, 'PC 금지어 0')
    p.close()

    for w, hh in ((390, 844), (360, 800)):
        m = new_page(b, w, hh, mobile=True)
        for name, v, arg in screens:
            goto(m, v, arg)
            chk(over(m) == 0, str(w) + ' ' + name + ' 넘침 0', over(m))
            if v == 'stock' and name == '재고':
                shot(m, 'h_01_폰_재고_' + str(w))
        body = m.evaluate("() => document.body.innerText")
        chk('줄돈' not in body and '받을돈' not in body, str(w) + ' 금지어 0')
        m.close()


def main():
    srv = serve()
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(args=['--no-sandbox'])
            a_mobile_ghost(b)
            b_pc(b)
            c_quick(b)
            d_dupes(b)
            e_title(b)
            f_contrast(b)
            g_blue(b)
            h_fit(b)
            b.close()
    finally:
        srv.shutdown()

    writes = [x for x in M.STATE['posts'] if x[0] != 'RPC']
    print()
    print('  DB 쓰기 시도', len(writes), writes[:4])
    print('  콘솔 오류', len(errors), errors[:5])
    if writes:
        fails.append('DB 쓰기 %d' % len(writes))
    if errors:
        fails.append('콘솔 오류 %d' % len(errors))
    if fails:
        print('\n실패 %d:' % len(fails))
        for f in fails:
            print('  -', f)
        sys.exit(1)
    print('\n전부 통과')


if __name__ == '__main__':
    main()
