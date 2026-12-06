# -*- coding: utf-8 -*-
"""ERP v4.0.6 실서버 읽기 전용 스모크 — Supabase 저장·수정·삭제 0건.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/live_v406.py [URL]

  · perreo@nate.com 으로 로그인해 PC 1440 · 1280, 폰 390 · 360 을 돈다. 저장 버튼은 누르지 않는다.
  · v4.0.6 확인
      A 입력칸 초점 — 전 화면 · 상단 검색 팝업 · 입출고/해동/검색조건 시트의 input·select·textarea
        에 사각 outline 0건. 래퍼형(.pop-search · .ab-search)은 안쪽이 아무것도 안 그리고
        래퍼에만 둥근 링 하나.
      B 상단 로고 · 「미르스타푸드」 클릭 → 오늘 현황 (PC·폰). 열린 검색 팝업은 닫힌다.
      C 「Built by LCP」 — PC 사이드바 버전 위 / 폰 ≡ 메뉴 시트 하단 · 더보기 하단. AI 클리셰 0.
      D 버전 v4.0.6 · 캐시 토큰 20261206_4 · 가로 넘침 0 · 금지어 0 · 콘솔 오류 0 · DB 쓰기 0
  · 스크린샷 downloads/erp-v4-0-6-실서버/
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261206_4'
TOKEN = '20261206_4'
VER = 'v4.0.6'
OUT = '/workspace/downloads/erp-v4-0-6-실서버'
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
    page.wait_for_selector('#appView:not(.hidden)', timeout=120000)
    ready(page)
    return page


def over(p):
    return p.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def shot(p, name):
    path = os.path.join(OUT, name + '.png')
    p.screenshot(path=path)
    print('  캡처', path)
    return path


def goto(p, v, a=''):
    p.evaluate("(x) => App.go(x[0], x[1])", [v, a])
    p.wait_for_timeout(900)


def close(p):
    for _ in range(4):
        if not p.evaluate("() => document.querySelectorAll('#modalRoot .veil .sheet').length"):
            return
        p.evaluate("() => { var x = document.querySelector('#modalRoot .veil .sheet-x'); if (x) x.click(); }")
        p.wait_for_timeout(380)


PROBE = r"""
() => {
  const out = [];
  const vis = (e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none'; };
  document.querySelectorAll('input, select, textarea').forEach((e) => {
    if (!vis(e) || e.id === 'abSearch') return;   /* 초점을 주면 상단 검색 팝업이 열린다 */
    try { e.focus({ preventScroll: true }); } catch (x) { return; }
    const s = getComputedStyle(e);
    const ow = parseFloat(s.outlineWidth) || 0;
    const outline = s.outlineStyle !== 'none' && ow > 0;
    const cb = (e.type === 'checkbox' || e.type === 'radio');
    const wrap = e.closest('.pop-search, .ab-search');
    let ws = null;
    if (wrap) ws = getComputedStyle(wrap);
    out.push({
      path: e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + '.' +
            (typeof e.className === 'string' ? e.className.trim().replace(/\s+/g, '.') : ''),
      outline: outline, ow: ow,
      shadow: s.boxShadow || '', cb: cb, wrap: !!wrap,
      wrapRing: wrap ? ((ws.boxShadow !== 'none') || /143, 182, 240/.test(ws.borderTopColor)) : null,
      ownBorder: parseFloat(s.borderTopWidth) > 0 && s.borderTopStyle !== 'none'
    });
    e.blur();
  });
  return out;
}
"""

SCREENS = [('오늘현황', 'dash', ''), ('재고_전체', 'stock', 'all'), ('재고_원료육', 'stock', 'raw'),
           ('재고_완제품', 'stock', 'fg'), ('재고_부재료', 'stock', 'mat'), ('재고_부자재', 'stock', 'sub'),
           ('입출고_전체', 'history', ''), ('입출고_원료육', 'history', 'raw'),
           ('품목', 'manage', 'items'), ('거래처', 'manage', 'partners'), ('변경이력', 'manage', 'audit'),
           ('소비기한', 'expiry', 'all'), ('설정', 'settings', ''), ('엑셀', 'excel', 'import'), ('더보기', 'more', '')]


def scan(p, label):
    rows = p.evaluate(PROBE)
    bad = [r for r in rows if r['outline'] and not r['cb']]
    check(not bad, '%s — 입력칸 사각 outline 0건 (%d칸)' % (label, len(rows)),
          [b['path'] + ' w=%s' % b['ow'] for b in bad[:4]])
    wrapbad = [r for r in rows if r['wrap'] and (r['ownBorder'] or r['shadow'] not in ('none', ''))]
    check(not wrapbad, '%s — 래퍼형 입력칸이 스스로 테두리/그림자를 안 그린다' % label,
          [w['path'] for w in wrapbad[:4]])
    return rows


def version_and_assets(ctx, base):
    r = ctx.request.get(base + 'index.html?v=' + TOKEN)
    html = r.text()
    check(r.status == 200 and html.count(TOKEN) >= 2, 'index.html ?v=' + TOKEN, r.status)
    check(VER in html and 'v4.0.5' not in html, 'index.html 버전 ' + VER)
    for path in ('itunes.css', 'v34.css', 'style.css', 'ui.js', 'ui-io.js', 'ui-v34.js', 'ui-more.js', 'ui-v40.js'):
        rr = ctx.request.get(base + path + '?v=' + TOKEN)
        check(rr.status == 200 and len(rr.body()) > 500, path + ' HTTP 200', (rr.status, len(rr.body())))


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--no-sandbox'])
        print('== 실서버', URL)
        ctx = b.new_context()
        base = URL.split('?')[0]
        version_and_assets(ctx, base)
        ctx.close()

        # ------------------------------------------------ PC
        for W, H in [(1440, 900), (1280, 800)]:
            print('== PC', W)
            p = new_page(b, W, H)
            worst = 0
            for name, v, a in SCREENS:
                goto(p, v, a)
                o = over(p)
                worst = max(worst, o)
                scan(p, '%d %s' % (W, name))
                body = p.evaluate("() => document.body.innerText")
                check('줄돈' not in body and '받을돈' not in body, '%d %s — 금지어 0' % (W, name))
                check('AI-assisted' not in body, '%d %s — AI 클리셰 문구 0' % (W, name))
            check(worst == 0, '%d — 전 화면 가로 넘침 0' % W, worst)

            # 사이드바 서명
            s = p.evaluate("""() => {
                const sb = document.querySelector('.it-sb');
                const sign = sb.querySelector('.sbsign'), foot = sb.querySelector('.sbfoot');
                if (!sign || !foot) return null;
                const r1 = sign.getBoundingClientRect(), r2 = foot.getBoundingClientRect();
                return { sign: sign.innerText.trim(), foot: foot.innerText.trim(),
                         above: r1.bottom <= r2.top + 1,
                         inside: r1.left >= 0 && r1.right <= innerWidth && r1.bottom <= innerHeight,
                         cursorBrand: getComputedStyle(document.querySelector('.ab-brand')).cursor };
            }""")
            check(s and s['sign'] == 'Built by LCP', '%d — 사이드바 Built by LCP' % W, s and s['sign'])
            check(s and VER in s['foot'], '%d — 사이드바 버전 %s' % (W, VER), s and s['foot'])
            check(s and s['above'] and s['inside'], '%d — 서명이 버전 위 · 화면 안' % W, s)
            check(s and s['cursorBrand'] == 'pointer', '%d — 상단 로고 cursor:pointer' % W)
            p.keyboard.press('Escape')
            goto(p, 'dash', '')
            p.evaluate("() => { var h=document.getElementById('popHost'); if(h) h.hidden = true; }")
            p.wait_for_timeout(500)
            shot(p, 'pc%d_사이드바_LCP' % W)

            # 로고 → 홈
            goto(p, 'stock', 'raw')
            p.click('.ab-brand')
            p.wait_for_timeout(800)
            check(p.evaluate("() => document.body.getAttribute('data-view')") == 'dash', '%d — 재고에서 로고 클릭 → 오늘 현황' % W,
                  p.evaluate("() => document.body.getAttribute('data-view')"))
            p.keyboard.press('Control+k')
            p.wait_for_timeout(800)
            open_ = p.evaluate("() => !document.getElementById('popHost').hidden")
            rows = scan(p, '%d 상단 검색 팝업' % W)
            pop = [r for r in rows if r['wrap']]
            check(open_ and bool(pop) and all(r['wrapRing'] for r in pop), '%d — 팝업 래퍼에 링 하나' % W,
                  [(r['path'], r['wrapRing']) for r in pop[:2]])
            shot(p, 'pc%d_상단검색_포커스' % W)
            p.click('.ab-brand')
            p.wait_for_timeout(700)
            check(p.evaluate("() => document.getElementById('popHost').hidden"), '%d — 팝업 열린 채 로고 클릭하면 닫힌다' % W)

            # 시트 입력칸
            for fn, nm in (('App.openIn()', '입고시트'), ('App.openOut(null,null)', '출고시트'), ('App.openThaw()', '해동시트')):
                p.evaluate('() => ' + fn)
                p.wait_for_timeout(900)
                scan(p, '%d %s' % (W, nm))
                if nm == '입고시트':
                    shot(p, 'pc%d_입고시트_포커스' % W)
                close(p)
            goto(p, 'stock', 'all')
            p.evaluate("() => { var b=document.querySelector('[data-act=fOpen]'); if (b) b.click(); }")
            p.wait_for_timeout(900)
            if p.evaluate("() => document.querySelectorAll('#modalRoot .veil .sheet').length"):
                scan(p, '%d 검색조건시트' % W)
                close(p)
            p.close()

        # ------------------------------------------------ 폰
        for W, H in [(390, 844), (360, 780)]:
            print('== 폰', W)
            p = new_page(b, W, H, True)
            worst = 0
            for name, v, a in SCREENS:
                goto(p, v, a)
                worst = max(worst, over(p))
                scan(p, '%d %s' % (W, name))
            check(worst == 0, '%d — 전 화면 가로 넘침 0' % W, worst)

            # 상단 돋보기 팝업 — 신고된 자리
            goto(p, 'dash', '')
            p.click('.ab-search')
            p.wait_for_timeout(900)
            rows = scan(p, '%d 상단 검색 팝업' % W)
            pop = [r for r in rows if r['wrap']]
            check(bool(pop) and all(not r['outline'] and not r['ownBorder'] for r in pop),
                  '%d — 팝업 안쪽 입력칸은 테두리·outline 0' % W, [(r['path'], r['outline']) for r in pop[:2]])
            check(bool(pop) and all(r['wrapRing'] for r in pop), '%d — 팝업 래퍼에 링 하나' % W,
                  [(r['path'], r['wrapRing']) for r in pop[:2]])
            if W == 390:
                # 캡처는 «입력칸에 초점이 간 상태» 로 — 조사 뒤 다시 초점을 준다
                p.evaluate("() => { var q=document.getElementById('popQ'); if(q) q.focus(); }")
                p.wait_for_timeout(500)
                shot(p, 'm_01_상단검색_포커스')
            p.click('.ab-brand')
            p.wait_for_timeout(700)
            check(p.evaluate("() => document.getElementById('popHost').hidden"), '%d — 팝업 열린 채 로고 누르면 닫힌다' % W)
            check(p.evaluate("() => document.body.getAttribute('data-view')") == 'dash', '%d — 로고 → 오늘 현황' % W)

            # ≡ 메뉴 시트
            p.evaluate("() => document.getElementById('mMenu').click()")
            p.wait_for_timeout(800)
            m = p.evaluate("""() => {
                const sh = document.querySelector('#modalRoot .veil .sheet');
                const block = sh && sh.querySelector('.sheet-b .lcp-foot');
                const note = sh && sh.querySelector('.sheet-b .menufoot');
                if (!block) return null;
                const r = block.getBoundingClientRect(), s = sh.getBoundingClientRect();
                const b = sh.querySelector('.sheet-b');
                return { txt: block.innerText.replace(/\s+/g, ' ').trim(),
                         inside: r.left >= s.left - 1 && r.right <= s.right + 1 && r.bottom <= s.bottom + 1,
                         aboveFooter: r.bottom <= sh.querySelector('.sheet-f').getBoundingClientRect().top + 1,
                         afterNote: note ? r.top >= note.getBoundingClientRect().top : false,
                         scrollX: b.scrollWidth - b.clientWidth };
            }""")
            check(m and 'Built by LCP' in m['txt'] and VER in m['txt'], '%d — 메뉴 시트 하단 서명' % W, m and m['txt'])
            check(m and m['inside'] and m['aboveFooter'] and m['afterNote'] and m['scrollX'] <= 0,
                  '%d — 메뉴 시트 안 제자리 · 넘침 0' % W, m)
            if W == 390:
                shot(p, 'm_02_메뉴시트_LCP')
            close(p)

            # 더보기
            goto(p, 'more', '')
            v = p.evaluate("""() => {
                const f = document.querySelector('.menupage .lcp-foot');
                if (!f) return null;
                const r = f.getBoundingClientRect();
                return { txt: f.innerText.replace(/\s+/g, ' ').trim(),
                         inside: r.left >= 0 && r.right <= innerWidth,
                         over: document.documentElement.scrollWidth - innerWidth };
            }""")
            check(v and 'Built by LCP' in v['txt'] and VER in v['txt'], '%d — 더보기 하단 서명' % W, v and v['txt'])
            check(v and v['inside'] and v['over'] <= 0, '%d — 더보기 서명 화면 안' % W, v)
            if W == 390:
                shot(p, 'm_03_더보기_LCP')

            # 다른 입력 포커스 상태 (검색 조건 시트)
            goto(p, 'stock', 'all')
            p.evaluate("() => { var b=document.querySelector('[data-act=fOpen]'); if (b) b.click(); }")
            p.wait_for_timeout(900)
            if p.evaluate("() => document.querySelectorAll('#modalRoot .veil .sheet').length"):
                scan(p, '%d 검색조건시트' % W)
                p.evaluate("() => { var e=document.querySelector('#modalRoot .veil .sheet .sheet-b input[type=text]'); if(e) e.focus(); }")
                p.wait_for_timeout(400)
                if W == 390:
                    shot(p, 'm_04_검색조건_포커스')
                close(p)
            p.close()

        b.close()

    print()
    print('  DB 쓰기 시도', len(writes), writes[:3])
    print('  콘솔 오류', len(errs), errs[:3])
    check(not writes, 'DB 쓰기 0')
    check(not errs, '콘솔 오류 0')
    print('전부 통과' if not fails else ('실패 %d건: %s' % (len(fails), fails)))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
