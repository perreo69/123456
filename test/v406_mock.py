# -*- coding: utf-8 -*-
"""ERP v4.0.6 모의 테스트 — 가짜 Supabase, 운영 데이터는 건드리지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v406_mock.py

v4.0.6 에서 고친 것:
A. 입력칸 초점 링 — 전 화면 · 전 팝업 · 전 시트의 input/select/textarea 에 사각 outline 0건.
   래퍼형(.pop-search · .ab-search)은 안쪽 입력칸이 아무것도 안 그리고 래퍼에만 링 하나.
B. 상단 로고 · 「미르스타푸드」를 누르면 홈(오늘 현황)으로 (PC·폰). 열린 검색 팝업은 닫힌다.
C. 「Built by LCP」 — PC 사이드바 버전 위, 폰 ≡ 메뉴 시트 하단, 폰 더보기 화면 하단.
D. 버전 v4.0.6 · 캐시 토큰 20261206_4 가 화면 곳곳에서 한 값.
E. 4폭 전 화면 가로 넘침 0 · 콘솔 오류 0 · 금지어 0.
"""
import os
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v34_mock as M  # noqa

PORT = 8851
BASE = 'http://127.0.0.1:%d/index.html' % PORT
OUT = '/workspace/downloads/erp-v4-0-6-모의'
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
                   user_agent=('Mozilla/5.0 (Linux; Android 14; SM-S918N) AppleWebKit/537.36 (KHTML, like Gecko) '
                               'SamsungBrowser/25.0 Chrome/121.0.0.0 Mobile Safari/537.36') if mobile else None)
    p.on('pageerror', lambda e: errors.append('pageerror:' + str(e)))
    p.on('console', lambda m: errors.append('console:' + m.text) if m.type == 'error' else None)
    p.route('**/gzufnyglmvgzqlpek.supabase.co/**', M.handler)
    p.route('**/gzufnyglmvgzqltepock.supabase.co/**', M.handler)
    p.goto(BASE, wait_until='domcontentloaded')
    p.wait_for_timeout(400)
    M.login(p)
    return p


def over(p):
    return p.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def nsheets(p):
    return p.evaluate("() => document.querySelectorAll('#modalRoot .veil .sheet').length")


def close(p):
    for _ in range(4):
        if not nsheets(p):
            return
        p.evaluate("() => { var x = document.querySelector('#modalRoot .veil .sheet-x'); if (x) x.click(); }")
        p.wait_for_timeout(320)


def goto(p, v, a=''):
    p.evaluate("(x) => App.go(x[0], x[1])", [v, a])
    p.wait_for_timeout(650)


def shot(p, name):
    p.screenshot(path=OUT + '/' + name + '.png')


# ---------------------------------------------------------------- 조사 프로브
PROBE = r"""
() => {
  const out = [];
  const vis = (e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none'; };
  document.querySelectorAll('input, select, textarea').forEach((e) => {
    if (!vis(e)) return;
    try { e.focus({ preventScroll: true }); } catch (x) { return; }
    const s = getComputedStyle(e);
    const ow = parseFloat(s.outlineWidth) || 0;
    const outline = s.outlineStyle !== 'none' && ow > 0;
    const cb = (e.type === 'checkbox' || e.type === 'radio');
    const wrap = e.closest('.pop-search, .ab-search');
    let ws = null;
    if (wrap) ws = getComputedStyle(wrap);
    out.push({
      path: e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + '.' + (typeof e.className === 'string' ? e.className.trim().replace(/\s+/g, '.') : ''),
      outline: outline, ow: ow, ostyle: s.outlineStyle,
      shadow: s.boxShadow || '', cb: cb,
      wrap: !!wrap,
      wrapRing: wrap ? ((ws.boxShadow !== 'none') || ws.borderTopColor !== 'rgb(191, 194, 201)') : null,
      wrapBorder: wrap ? ws.borderTopWidth : '',
      ownBorder: parseFloat(s.borderTopWidth) > 0 && s.borderTopStyle !== 'none'
    });
    e.blur();
  });
  return out;
}
"""


def scan(p, label):
    rows = p.evaluate(PROBE)
    bad = [r for r in rows if r['outline'] and not r['cb']]
    chk(not bad, '%s — 입력칸 사각 outline 0건 (%d칸)' % (label, len(rows)), [b['path'] + ' w=%s' % b['ow'] for b in bad[:4]])
    wrapbad = [r for r in rows if r['wrap'] and (r['ownBorder'] or r['shadow'] not in ('none', ''))]
    chk(not wrapbad, '%s — 래퍼형 입력칸이 스스로 테두리/그림자를 그리지 않는다' % label,
        [w['path'] + ' ' + w['shadow'][:30] for w in wrapbad[:4]])
    return rows


# ---------------------------------------------------------------- A
def a_focus(b):
    print('== A. 입력칸 초점 링 — 전 화면 · 전 팝업 · 전 시트')
    SCREENS = [('dash', ''), ('stock', 'all'), ('stock', 'raw'), ('stock', 'fg'), ('history', ''),
               ('history', 'raw'), ('manage', 'items'), ('manage', 'partners'), ('manage', 'audit'),
               ('settings', ''), ('excel', 'import'), ('more', ''), ('expiry', 'all')]
    for w, h, mob in [(1440, 900, False), (1280, 800, False), (390, 844, True), (360, 780, True)]:
        p = new_page(b, w, h, mob)
        tag = '%dx%d' % (w, h)
        for v, a in SCREENS:
            goto(p, v, a)
            scan(p, '%s %s/%s' % (tag, v, a))
        # 상단 검색 팝업
        goto(p, 'dash', '')
        if mob:
            p.click('.ab-search')
        else:
            p.keyboard.press('Control+k')
        p.wait_for_timeout(700)
        rows = scan(p, tag + ' 상단 검색 팝업')
        pop = [r for r in rows if r['wrap']]
        chk(bool(pop) and all(r['wrapRing'] for r in pop), tag + ' — 래퍼(.pop-search)에 포커스 링이 뜬다',
            [(r['path'], r['wrapRing']) for r in pop[:2]])
        p.keyboard.press('Escape')
        p.wait_for_timeout(300)
        # 시트 · 필터 시트
        for fn, nm in (('App.openIn()', '입고시트'), ('App.openOut(null,null)', '출고시트'), ('App.openThaw()', '해동시트')):
            try:
                p.evaluate('() => ' + fn)
                p.wait_for_timeout(800)
                scan(p, '%s %s' % (tag, nm))
                close(p)
            except Exception as e:
                print('   skip', nm, e)
        p.evaluate("() => { var b=document.querySelector('[data-act=fOpen]'); if (b) b.click(); }")
        p.wait_for_timeout(700)
        if nsheets(p):
            scan(p, tag + ' 필터시트')
            close(p)
        if mob:
            p.evaluate("() => document.getElementById('mMenu').click()")
            p.wait_for_timeout(600)
            scan(p, tag + ' 메뉴시트')
            close(p)
        p.close()


# ---------------------------------------------------------------- B
def b_brand_home(b):
    print('== B. 상단 로고 · 「미르스타푸드」 → 홈(오늘 현황)')
    for w, h, mob in [(1440, 900, False), (390, 844, True)]:
        tag = '%dx%d' % (w, h)
        p = new_page(b, w, h, mob)
        chk(p.evaluate("() => getComputedStyle(document.querySelector('.ab-brand')).cursor") == 'pointer',
            tag + ' — 로고에 cursor:pointer')
        goto(p, 'stock', 'raw')
        p.click('.ab-brand')
        p.wait_for_timeout(700)
        chk(p.evaluate("() => document.body.getAttribute('data-view')") == 'dash', '%s — 재고에서 로고 클릭 → 오늘 현황' % tag,
            p.evaluate("() => document.body.getAttribute('data-view')"))
        chk(p.evaluate("() => (document.getElementById('pageTitle')||{}).innerText") == '오늘 현황',
            tag + ' — 화면 제목 오늘 현황')

        # 검색 팝업을 열어 둔 채 로고를 누르면 팝업이 닫히고 홈으로
        if mob:
            p.click('.ab-search')
        else:
            p.keyboard.press('Control+k')
        p.wait_for_timeout(600)
        opened = p.evaluate("() => !document.getElementById('popHost').hidden")
        p.click('.ab-brand')
        p.wait_for_timeout(600)
        chk(opened and p.evaluate("() => document.getElementById('popHost').hidden"),
            tag + ' — 검색 팝업이 열린 채 로고를 눌러도 닫힌다')
        chk(p.evaluate("() => document.body.getAttribute('data-view')") == 'dash', tag + ' — 그대로 오늘 현황')
        # 키보드 접근
        chk(p.evaluate("() => document.querySelector('.ab-brand').getAttribute('tabindex')") == '0',
            tag + ' — 로고가 키보드 초점을 받는다')
        chk('홈' in p.evaluate("() => document.querySelector('.ab-brand').getAttribute('aria-label') || ''"),
            tag + ' — aria-label 에 홈 안내')
        p.close()


# ---------------------------------------------------------------- C
def c_lcp(b):
    print('== C. 「Built by LCP」 배치')
    # PC — 사이드바 버전 위
    p = new_page(b, 1440, 900)
    order = p.evaluate("""() => {
        const sb = document.querySelector('.it-sb');
        const sign = sb.querySelector('.sbsign'), foot = sb.querySelector('.sbfoot');
        if (!sign || !foot) return null;
        const r1 = sign.getBoundingClientRect(), r2 = foot.getBoundingClientRect();
        return { sign: sign.innerText.trim(), foot: foot.innerText.trim(),
                 signBottom: Math.round(r1.bottom), footTop: Math.round(r2.top),
                 signW: Math.round(r1.width), sbW: Math.round(sb.getBoundingClientRect().width),
                 inside: r1.left >= 0 && r1.right <= innerWidth && r1.bottom <= innerHeight };
    }""")
    chk(order and order['sign'] == 'Built by LCP', 'PC — 사이드바에 Built by LCP', order and order['sign'])
    chk(order and 'v4.0.6' in order['foot'], 'PC — 버전 v4.0.6', order and order['foot'])
    chk(order and order['signBottom'] <= order['footTop'] + 1, 'PC — 서명이 버전 위에 있다', order)
    chk(order and order['inside'], 'PC — 서명이 화면 안(넘침 0)')
    chk('AI-assisted' not in p.evaluate("() => document.body.innerText"), 'PC — AI 클리셰 문구 0')
    shot(p, 'pc1440_사이드바_LCP')
    p.close()

    # 폰 — ≡ 메뉴 시트 · 더보기
    for w, h in [(390, 844), (360, 780)]:
        tag = '%d' % w
        p = new_page(b, w, h, True)
        p.evaluate("() => document.getElementById('mMenu').click()")
        p.wait_for_timeout(700)
        m = p.evaluate("""() => {
            const sh = document.querySelector('#modalRoot .veil .sheet');
            const block = sh && sh.querySelector('.sheet-b .lcp-foot');
            const note = sh && sh.querySelector('.sheet-b .menufoot');
            if (!block) return null;
            const r = block.getBoundingClientRect(), s = sh.getBoundingClientRect();
            return { txt: block.innerText.replace(/\s+/g, ' ').trim(),
                     inside: r.left >= s.left - 1 && r.right <= s.right + 1 && r.bottom <= s.bottom + 1,
                     aboveFooter: r.bottom <= sh.querySelector('.sheet-f').getBoundingClientRect().top + 1,
                     afterNote: note ? r.top >= note.getBoundingClientRect().top : false,
                     scrollX: sh.querySelector('.sheet-b').scrollWidth - sh.querySelector('.sheet-b').clientWidth };
        }""")
        chk(m and 'Built by LCP' in m['txt'] and 'v4.0.6' in m['txt'],
            tag + ' — ≡ 메뉴 시트 하단에 Built by LCP · v4.0.6', m and m['txt'])
        chk(m and m['inside'] and m['aboveFooter'] and m['afterNote'], tag + ' — 메뉴 시트 안 제자리', m)
        chk(m and m['scrollX'] <= 0, tag + ' — 메뉴 시트 가로 넘침 0', m and m['scrollX'])
        if w == 390:
            shot(p, 'm390_메뉴시트_LCP')
        close(p)

        goto(p, 'more', '')
        v = p.evaluate("""() => {
            const f = document.querySelector('.menupage .lcp-foot');
            if (!f) return null;
            const r = f.getBoundingClientRect();
            return { txt: f.innerText.replace(/\s+/g, ' ').trim(),
                     inside: r.left >= 0 && r.right <= innerWidth, over: document.documentElement.scrollWidth - innerWidth };
        }""")
        chk(v and 'Built by LCP' in v['txt'] and 'v4.0.6' in v['txt'],
            tag + ' — 더보기 화면 하단에 Built by LCP · 버전', v and v['txt'])
        chk(v and v['inside'] and v['over'] <= 0, tag + ' — 더보기 넘침 0', v)
        if w == 390:
            shot(p, 'm390_더보기_LCP')
        p.close()


# ---------------------------------------------------------------- D
def d_version(b):
    print('== D. 버전 v4.0.6 · 캐시 토큰')
    p = new_page(b, 1440, 900)
    txt = p.evaluate("() => document.body.innerText")
    chk('v4.0.6' in p.evaluate("() => (document.querySelector('.sbfoot')||{}).innerText||''"), 'D — .sbfoot 에 v4.0.6')
    goto(p, 'settings', '')
    st = p.evaluate("() => (document.getElementById('stLeft')||{}).innerText || ''")
    chk('v4.0.6' in st, 'D — 설정 상태바 버전', st)
    chk('v4.0.5' not in txt.replace('v4.0.6', ''), 'D — 화면에 옛 버전(v4.0.5) 없음')
    links = p.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet],script[src],img[src],link[rel=icon]')]"
                       ".map(e => e.getAttribute('href') || e.getAttribute('src'))")
    bad = [u for u in links if u and 'fonts.googleapis.com' not in u and '20261206_4' not in u]
    chk(not bad, 'D — css·js·로고 전부 ?v=20261206_4', bad[:3])
    p.close()


# ---------------------------------------------------------------- E
def e_sweep(b):
    print('== E. 4폭 전 화면 넘침 · 금지어 · 오류')
    SCREENS = [('dash', ''), ('stock', 'all'), ('stock', 'raw'), ('stock', 'fg'), ('stock', 'mat'), ('stock', 'sub'),
               ('history', ''), ('history', 'raw'), ('manage', 'items'), ('manage', 'partners'),
               ('manage', 'audit'), ('settings', ''), ('excel', 'import'), ('more', ''), ('expiry', 'all')]
    for w, h, mob in [(1440, 900, False), (1280, 800, False), (390, 844, True), (360, 780, True)]:
        p = new_page(b, w, h, mob)
        bad, words = [], []
        for v, a in SCREENS:
            goto(p, v, a)
            o = over(p)
            if o > 0:
                bad.append((v, a, o))
            body = p.evaluate("() => document.body.innerText")
            if '줄돈' in body or '받을돈' in body:
                words.append((v, a))
        chk(not bad, '%dx%d 전 화면 가로 넘침 0' % (w, h), bad[:3])
        chk(not words, '%dx%d 금지어 0' % (w, h), words[:3])
        p.close()


def main():
    srv = serve()
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        a_focus(b)
        b_brand_home(b)
        c_lcp(b)
        d_version(b)
        e_sweep(b)
        b.close()
    srv.shutdown()
    print('\n=== 결과: 실패 %d / 콘솔오류 %d ===' % (len(fails), len(errors)))
    if fails:
        print('실패:', fails)
    if errors:
        print('오류:', errors[:8])
    sys.exit(1 if fails or errors else 0)


if __name__ == '__main__':
    main()
