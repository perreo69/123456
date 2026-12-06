# -*- coding: utf-8 -*-
"""ERP v4.0.7 실서버 읽기 전용 스모크 — Supabase 저장·수정·삭제 0건.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/live_v407.py [URL]

  · perreo@nate.com 으로 로그인해 PC 1440 · 1280, 폰 390 · 360 을 돈다. 저장 버튼은 누르지 않는다.
  · v4.0.7 확인
      A 서명 세 줄 — Built by LCP(600) → AI-assisted development(400 연회색) → 버전.
        PC 사이드바 · 폰 ≡ 메뉴 시트 하단 · 폰 더보기 하단 세 곳, 글자 그대로 · 순서 · 정렬 · 화면 안.
      B 버전 v4.0.7 · 캐시 토큰 20261206_5 가 화면 곳곳과 모든 link·script 에서 한 값.
      C 입고 등록 「보관」 냉동고 | 냉장고 50:50 · 칸 안 낱말 묶음(.seg) 빈 자리 0건.
      D 전 화면 가로 넘침 0 · 금지어 0 · 콘솔 오류 0 · DB 쓰기 0
  · 스크린샷 downloads/erp-v4-0-7-실서버/
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261206_5'
TOKEN = '20261206_5'
VER = 'v4.0.7'
OUT = '/workspace/downloads/erp-v4-0-7-실서버'
os.makedirs(OUT, exist_ok=True)
BY, SUB = 'Built by LCP', 'AI-assisted development'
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


BLOCK = r"""
() => {
  const f = [...document.querySelectorAll('.lcp-foot')].find((e) => {
    const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1;
  });
  if (!f) return null;
  const line = (e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return { t: e.innerText.replace(/\s+/g, ' ').trim(), top: r.top, left: r.left,
             wgt: s.fontWeight, col: s.color, size: s.fontSize }; };
  const rows = [...f.children].map(line);
  const r = f.getBoundingClientRect();
  return { lines: rows.map((x) => x.t), order: rows.map((x) => Math.round(x.top)),
           by: rows[0], sub: rows[1], ver: rows[2],
           inside: r.left >= -1 && r.right <= innerWidth + 1 && r.bottom <= innerHeight + 1,
           align: rows.map((x) => Math.round(x.left)),
           over: document.documentElement.scrollWidth - innerWidth };
}
"""

SEG = r"""
() => {
  const out = [];
  const vis = (e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none'; };
  document.querySelectorAll('.seg').forEach((g) => {
    if (!vis(g)) return;
    const gs = getComputedStyle(g), gr = g.getBoundingClientRect();
    const btns = [...g.children].filter((c) => c.tagName === 'BUTTON');
    if (!btns.length) return;
    const bw = btns.map((b) => Math.round(b.getBoundingClientRect().width));
    const inner = gr.width - (parseFloat(gs.borderLeftWidth) || 0) - (parseFloat(gs.borderRightWidth) || 0);
    const gap = parseFloat(gs.columnGap || gs.gap) || 0;
    const sum = bw.reduce((s, x) => s + x, 0) + gap * Math.max(0, btns.length - 1);
    out.push({ labels: btns.map((b) => b.innerText.replace(/\s+/g, ' ').trim()), widths: bw,
               empty: Math.round(inner - sum), field: !!g.closest('.field') });
  });
  return out;
}
"""

SCREENS = [('오늘현황', 'dash', ''), ('재고_전체', 'stock', 'all'), ('재고_원료육', 'stock', 'raw'),
           ('재고_완제품', 'stock', 'fg'), ('재고_부재료', 'stock', 'mat'), ('재고_부자재', 'stock', 'sub'),
           ('입출고_전체', 'history', ''), ('입출고_원료육', 'history', 'raw'),
           ('품목', 'manage', 'items'), ('거래처', 'manage', 'partners'), ('변경이력', 'manage', 'audit'),
           ('소비기한', 'expiry', 'all'), ('설정', 'settings', ''), ('엑셀', 'excel', 'import'), ('더보기', 'more', '')]


def version_and_assets(ctx, base):
    r = ctx.request.get(base + 'index.html?v=' + TOKEN)
    html = r.text()
    check(r.status == 200 and html.count(TOKEN) >= 2, 'index.html ?v=' + TOKEN, r.status)
    check(VER in html and 'v4.0.6' not in html, 'index.html 버전 ' + VER)
    for path in ('itunes.css', 'v34.css', 'style.css', 'ui.js', 'ui-io.js', 'ui-v34.js', 'ui-more.js', 'ui-v40.js'):
        rr = ctx.request.get(base + path + '?v=' + TOKEN)
        check(rr.status == 200 and len(rr.body()) > 500, path + ' HTTP 200', (rr.status, len(rr.body())))
    css = ctx.request.get(base + 'itunes.css?v=' + TOKEN).text()
    check('.field > .seg > button' in css and 'flex: 1 1 0' in css, 'itunes.css — 칸 안 .seg 균등 규칙')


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
                body = p.evaluate("() => document.body.innerText")
                check('줄돈' not in body and '받을돈' not in body, '%d %s — 금지어 0' % (W, name))
            check(worst == 0, '%d — 전 화면 가로 넘침 0' % W, worst)

            goto(p, 'dash', '')
            d = p.evaluate(BLOCK)
            check(d and d['lines'][:2] == [BY, SUB], '%d — 사이드바 두 줄' % W, d and d['lines'])
            check(d and d['order'][0] < d['order'][1], '%d — Built by LCP 아래 AI-assisted development' % W,
                  d and d['order'])
            check(d and d['by']['wgt'] == '600' and d['sub']['wgt'] == '400' and d['by']['col'] != d['sub']['col'],
                  '%d — 굵기 600/400 · 색 구분' % W, d and (d['by']['wgt'], d['sub']['wgt'], d['by']['col'], d['sub']['col']))
            check(d and len(set(d['align'][:2])) == 1 and d['inside'], '%d — 두 줄 왼쪽 정렬 · 화면 안' % W, d)
            foot = p.evaluate("() => { const f = document.querySelector('.it-sb .sbfoot'); return f ? f.innerText.trim() : ''; }")
            check(VER in foot, '%d — 그 아래 버전 %s' % (W, VER), foot)
            sh = p.evaluate("""() => {
                const sb = document.querySelector('.it-sb');
                const s = sb.querySelector('.sbsign'), f = sb.querySelector('.sbfoot');
                return { above: s.getBoundingClientRect().bottom <= f.getBoundingClientRect().top + 1,
                         sbOver: sb.scrollHeight - sb.clientHeight };
            }""")
            check(sh['above'] and sh['sbOver'] <= 0, '%d — 서명이 버전 위 · 사이드바 스크롤 0' % W, sh)
            shot(p, 'pc%d_사이드바_LCP' % W)

            # 입고 등록 시트 — 보관 50:50
            p.evaluate("() => App.openIn()")
            p.wait_for_timeout(1000)
            seg = p.evaluate("""() => {
                const f = [...document.querySelectorAll('.field')].find((x) => x.innerText.startsWith('보관'));
                const b = f && f.querySelectorAll('.seg button');
                if (!b || b.length !== 2) return null;
                return [Math.round(b[0].getBoundingClientRect().width), Math.round(b[1].getBoundingClientRect().width)];
            }""")
            check(seg and abs(seg[0] - seg[1]) <= 1, '%d — 입고 「보관」 냉동고·냉장고 50:50' % W, seg)
            holes = [g for g in p.evaluate(SEG) if g['field'] and g['empty'] > 4]
            check(not holes, '%d — 입고 시트 칸 안 묶음 빈 자리 0' % W, holes[:3])
            shot(p, 'pc%d_입고시트_보관' % W)
            close(p)

            # 출고 등록 시트 — 네 칸 균등
            p.evaluate("() => App.openOut(null, null)")
            p.wait_for_timeout(1000)
            holes = [g for g in p.evaluate(SEG) if g['field'] and g['empty'] > 4]
            check(not holes, '%d — 출고 시트 칸 안 묶음 빈 자리 0' % W, holes[:3])
            shot(p, 'pc%d_출고시트_묶음' % W)
            close(p)

            # 해동 · 이동 시트
            p.evaluate("() => App.openThaw()")
            p.wait_for_timeout(900)
            holes = [g for g in p.evaluate(SEG) if g['field'] and g['empty'] > 4]
            check(not holes, '%d — 해동 시트 칸 안 묶음 빈 자리 0' % W, holes[:3])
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
                body = p.evaluate("() => document.body.innerText")
                check('줄돈' not in body and '받을돈' not in body, '%d %s — 금지어 0' % (W, name))
            check(worst == 0, '%d — 전 화면 가로 넘침 0' % W, worst)

            # ≡ 메뉴 시트
            goto(p, 'dash', '')
            p.evaluate("() => document.getElementById('mMenu').click()")
            p.wait_for_timeout(900)
            m = p.evaluate(BLOCK)
            check(m and m['lines'][:2] == [BY, SUB] and VER in m['ver']['t'],
                  '%d — 메뉴 시트 하단 세 줄' % W, m and m['lines'])
            check(m and m['order'][0] < m['order'][1] < m['order'][2] and m['inside'],
                  '%d — by → sub → 버전 순서 · 시트 안' % W, m and m['order'])
            check(m and m['by']['wgt'] == '600' and m['sub']['wgt'] == '400',
                  '%d — 메뉴 시트 굵기 600/400' % W, m and (m['by']['wgt'], m['sub']['wgt']))
            if W == 390:
                shot(p, 'm_01_메뉴시트_LCP')
            close(p)

            # 더보기
            goto(p, 'more', '')
            v = p.evaluate(BLOCK)
            check(v and v['lines'][:2] == [BY, SUB] and VER in v['ver']['t'],
                  '%d — 더보기 하단 세 줄' % W, v and v['lines'])
            check(v and v['order'][0] < v['order'][1] < v['order'][2] and v['inside'] and v['over'] <= 0,
                  '%d — 더보기 순서 · 화면 안' % W, v)
            if W == 390:
                shot(p, 'm_02_더보기_LCP')

            # 입고 등록 시트 — 보관 50:50 · 저장은 누르지 않는다
            p.evaluate("() => App.openIn()")
            p.wait_for_timeout(1100)
            seg = p.evaluate("""() => {
                const f = [...document.querySelectorAll('.field')].find((x) => x.innerText.startsWith('보관'));
                const b = f && f.querySelectorAll('.seg button');
                if (!b || b.length !== 2) return null;
                return [Math.round(b[0].getBoundingClientRect().width), Math.round(b[1].getBoundingClientRect().width)];
            }""")
            check(seg and abs(seg[0] - seg[1]) <= 1, '%d — 입고 「보관」 냉동고·냉장고 50:50' % W, seg)
            holes = [g for g in p.evaluate(SEG) if g['field'] and g['empty'] > 4]
            check(not holes, '%d — 입고 시트 칸 안 묶음 빈 자리 0' % W, holes[:3])
            if W == 390:
                shot(p, 'm_03_입고시트_보관')
            close(p)

            # 출고 시트
            p.evaluate("() => App.openOut(null, null)")
            p.wait_for_timeout(1000)
            w4 = p.evaluate(SEG)
            big = [g for g in w4 if g['field'] and g['empty'] > 4]
            check(not big, '%d — 출고 시트 칸 안 묶음 빈 자리 0' % W, big[:3])
            if W == 390:
                shot(p, 'm_04_출고시트_묶음')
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
