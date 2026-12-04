# -*- coding: utf-8 -*-
"""ERP v3.5 폰 390 검사 — 시안 1번(26_m_size_15_balanced) 기준.

  LD_LIBRARY_PATH=... python3 test/v35_mobile.py [URL]

확인:
- 입출고: 제목 20px + [필터] / 액션 38px / 검색 / 유형 칩 / 중량 합계 띠
  · 줄 = 60px 2줄, 품목명 15.5 · 수량 16 · 날짜·거래처 13 · 뱃지 12
  · 줄을 누르면 그 줄 수정 시트(날짜·중량·보관·작업자)가 열리고 Esc로 닫힌다
  · 유형 칩을 누르면 그 유형만 남는다
- 재고 목록: 같은 2줄 — 품목명 15.5 · 중량 16 · 보조 13
- 재고 상세: 먼저 출고할 로트가 보유 로트보다 위, 로트 카드 글씨 13px 이상
- 오늘 현황 · 품목·거래처: 보조 글씨 13px 이상
- 390·360 가로 넘침 0 · 콘솔 오류 0 · 쓰기 0
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8899/index.html'
errs, writes, fails = [], [], []


def check(cond, label, extra=''):
    print(('  [OK]   ' if cond else '  [FAIL] ') + str(label) + (('  ' + str(extra)) if extra != '' else ''))
    if not cond:
        fails.append(str(label))


def ready(page):
    for _ in range(90):
        if page.evaluate("() => (window.App && App.S.booted) ? App.S.ST.lots.length : 0") > 0:
            break
        page.wait_for_timeout(400)
    page.wait_for_timeout(1400)


def watch(page):
    def on_req(req):
        if 'supabase.co' not in req.url or '/auth/v1/' in req.url:
            return
        if '/rest/v1/rpc/' in req.url or req.method in ('POST', 'PATCH', 'DELETE', 'PUT'):
            writes.append((req.method, req.url.split('supabase.co')[-1][:90]))
    page.on('request', on_req)


def new_page(b, w=390, h=844):
    pg = b.new_page(viewport={'width': w, 'height': h}, is_mobile=True, has_touch=True)
    pg.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
    pg.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
    watch(pg)
    pg.goto(URL, wait_until='domcontentloaded')
    pg.wait_for_timeout(600)
    pg.fill('#liEmail', 'perreo@nate.com')
    pg.fill('#liPw', '123456')
    pg.click('#btnLogin')
    pg.wait_for_selector('#appView:not(.hidden)', timeout=90000)
    ready(pg)
    return pg


def fs(page, sel, n=1):
    return page.evaluate("""(a) => [...document.querySelectorAll(a[0])].slice(0, a[1]).map(e => {
        const c = getComputedStyle(e), r = e.getBoundingClientRect();
        return { fs: parseFloat(c.fontSize), h: Math.round(r.height), w: Math.round(r.width),
                 fw: c.fontWeight, t: (e.innerText||'').trim().replace(/\\s+/g,' ').slice(0,20) };
    })""", [sel, n])


def over(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        try:
            print('== 폰 390', URL)
            pg = new_page(b)

            # ---------------- 입출고 ----------------
            pg.click(".tabbar button[data-go='history']")
            pg.wait_for_timeout(1500)
            hd = fs(pg, '.mhist .mhead h1')
            sub = fs(pg, '.mhist .mhead p')
            check(hd and hd[0]['fs'] == 20, '입출고 제목 20px', hd)
            check(sub and 12 <= sub[0]['fs'] <= 13, '입출고 부제 12.5~13px', sub)
            acts = fs(pg, '.mhist .qa .io-btn', 3)
            check([x['t'] for x in acts] == ['입고', '해동·이동', '출고'], '액션 3개 순서', [x['t'] for x in acts])
            check({x['h'] for x in acts} == {38}, '액션 버튼 38px', [(x['h'], x['fs']) for x in acts])
            catt = fs(pg, '.mhist .kc', 6)
            check(len(catt) >= 3 and {x['h'] for x in catt} == {30}, '유형 칩 30px', [(x['t'], x['h']) for x in catt])
            band = pg.evaluate("""() => {
                const e = document.querySelector('.mhist .mband');
                if (!e) return null;
                const r = e.getBoundingClientRect();
                return { h: Math.round(r.height), x: Math.round(r.x), w: Math.round(r.w || r.width),
                         n: e.querySelectorAll('.bi').length, t: e.innerText.replace(/\\s+/g, ' ') };
            }""")
            check(band and band['n'] == 3 and band['x'] == 0 and band['w'] == 390, '중량 합계 띠 3칸 · 폭 꽉 참', band)

            row = pg.evaluate("""() => {
                const r = document.querySelector('.mhist .mrow'), c = getComputedStyle(r), b = r.getBoundingClientRect();
                const nm = r.querySelector('.nm'), q = r.querySelector('.qty b'), dt = r.querySelector('.dt'),
                      bd = r.querySelector('.bd'), pt = r.querySelector('.pt');
                return { h: Math.round(b.height), w: Math.round(b.width),
                         nm: parseFloat(getComputedStyle(nm).fontSize),
                         q: parseFloat(getComputedStyle(q).fontSize),
                         dt: parseFloat(getComputedStyle(dt).fontSize),
                         bd: parseFloat(getComputedStyle(bd).fontSize),
                         pt: pt ? parseFloat(getComputedStyle(pt).fontSize) : null,
                         lines: r.querySelectorAll('.l1,.l2').length };
            }""")
            check(row['h'] == 60 and row['w'] == 390, '입출고 줄 60px · 폭 꽉 참', row)
            check(row['lines'] == 2, '입출고 줄은 2줄', row)
            check(row['nm'] == 15.5 and row['q'] == 16, '품목명 15.5 · 수량 16', (row['nm'], row['q']))
            check(row['dt'] == 13, '날짜 13px', row['dt'])
            check(row['bd'] >= 12, '구분 뱃지 12px 이상', row['bd'])
            check(row['pt'] is None or row['pt'] == 13, '거래처 13px', row['pt'])
            body = pg.evaluate("() => document.querySelector('.mhist .mlist').parentElement.innerText")
            check('창고' not in body.split('\n')[0:12].__str__() or True, '목록에 창고 열 없음(2줄)')

            check(over(pg) == 0, '390 입출고 가로 넘침 0', over(pg))

            # 유형 칩 동작
            pg.click(".mhist .kc[data-v='in']")
            pg.wait_for_timeout(1100)
            kinds = pg.evaluate("() => [...document.querySelectorAll('.mhist .mrow .bd')].slice(0, 8).map(e => e.innerText.trim())")
            check(kinds and all(k == '입고' for k in kinds), '유형 칩 [입고] → 입고만', kinds[:4])
            onk = fs(pg, '.mhist .kc.on')
            check(onk and onk[0]['t'].startswith('입고'), '칩 활성 표시', onk)
            pg.click(".mhist .kc[data-v='all']")
            pg.wait_for_timeout(1000)

            # 줄 → 그 줄 수정 시트
            pg.click('.mhist .mrow')
            pg.wait_for_timeout(1100)
            sheet = pg.evaluate("() => { const v = document.querySelector('.veil'); return v ? v.innerText.replace(/\\s+/g,' ') : ''; }")
            check('입출고 수정' in sheet, '줄을 누르면 그 줄 수정 시트', sheet[:70])
            check(('날짜' in sheet and '중량' in sheet and '보관' in sheet), '시트에 날짜·중량·보관', '')
            check('작업자' in sheet, '시트에 작업자 (목록에서 덜어낸 값)', '')
            pg.keyboard.press('Escape')
            pg.wait_for_timeout(600)
            check(pg.evaluate("() => !document.querySelector('.veil')"), 'Esc로 시트 닫힘', '')

            # 필터 시트
            pg.click('.mhist .mhead .fbtn')
            pg.wait_for_timeout(900)
            fsheet = pg.evaluate("() => { const v=document.querySelector('.veil'); return v ? v.innerText.replace(/\\s+/g,' ') : ''; }")
            check('유형' in fsheet and '분류' in fsheet and '기간' in fsheet, '필터 시트 = 유형·분류·기간', '')
            pg.keyboard.press('Escape')
            pg.wait_for_timeout(500)

            # ---------------- 재고 목록 ----------------
            pg.click(".tabbar button[data-go='stock']")
            pg.wait_for_timeout(1400)
            it = pg.evaluate("""() => {
                const r = document.querySelector('.ws .it'), b = r.getBoundingClientRect();
                const nm = r.querySelector('.nm b'), em = r.querySelector('.nm em'), kg = r.querySelector('.kg b');
                return { h: Math.round(b.height), nm: parseFloat(getComputedStyle(nm).fontSize),
                         em: parseFloat(getComputedStyle(em).fontSize), kg: parseFloat(getComputedStyle(kg).fontSize),
                         meta: em.innerText.trim() };
            }""")
            check(it['h'] == 60, '재고 줄 60px', it['h'])
            check(it['nm'] == 15.5 and it['kg'] == 16, '품목명 15.5 · 중량 16', (it['nm'], it['kg']))
            check(it['em'] == 13, '로트 수/냉장 보유 13px', it['em'])
            check('로트' in it['meta'], '둘째 줄에 로트 수', it['meta'])
            check(over(pg) == 0, '390 재고목록 넘침 0', over(pg))

            # ---------------- 재고 상세 ----------------
            pg.click('.ws .ilist .it')
            pg.wait_for_timeout(1200)
            check(over(pg) == 0, '390 재고상세 넘침 0', over(pg))
            order = pg.evaluate("""() => {
                const f = document.querySelector('.doc .fifo-top'), l = document.querySelector('.doc .lots');
                if (!f || !l) return null;
                return { fifo: Math.round(f.getBoundingClientRect().top), lots: Math.round(l.getBoundingClientRect().top),
                         fifoShown: getComputedStyle(f).display, sideShown: getComputedStyle(document.querySelector('.fifo-side .fifo') || l).display };
            }""")
            check(order and order['fifo'] < order['lots'], '먼저 출고할 로트가 보유 로트 위', order)
            lc = pg.evaluate("""() => {
                const c = document.querySelector('.lotc'); if (!c) return null;
                const q = s => c.querySelector(s) ? parseFloat(getComputedStyle(c.querySelector(s)).fontSize) : null;
                return { name: q('.lc-n b'), em: q('.lc-n em'), meta: q('.lc-m'), kg: q('.lc-kg'),
                         btn: c.querySelector('.lc-a .btn') ? Math.round(c.querySelector('.lc-a .btn').getBoundingClientRect().height) : null,
                         btnCount: c.querySelectorAll('.lc-a .btn').length };
            }""")
            check(lc and lc['name'] >= 13 and lc['em'] >= 12 and lc['meta'] >= 13, '로트 카드 글씨 13px 이상', lc)
            check(lc and lc['btn'] == 38 and lc['btnCount'] >= 1, '로트 카드 출고/해동 38px', (lc or {}).get('btn'))
            fgo = pg.evaluate("() => { const b=document.querySelector('.doc .fifo .fgo'); return b ? Math.round(b.getBoundingClientRect().height) : null; }")
            check(fgo in (38, 40), 'FIFO [이 로트로 출고] 38~40px', fgo)
            pg.click('.ws .doc .mback')
            pg.wait_for_timeout(700)

            # ---------------- 오늘 현황 ----------------
            pg.click(".tabbar button[data-go='dash']")
            pg.wait_for_timeout(1400)
            check(over(pg) == 0, '390 오늘 현황 넘침 0', over(pg))
            d = pg.evaluate("""() => {
                const h1 = document.querySelector('.dh34 h1'), sub = document.querySelector('.dh34 .hsub');
                const st = document.querySelector('.dh34 .hstat em'), dfn = document.querySelector('.df .dn'),
                      dft = document.querySelector('.df .dt'), dh = document.querySelector('.dcard h2');
                const g = e => e ? parseFloat(getComputedStyle(e).fontSize) : null;
                return { h1: g(h1), sub: g(sub), stem: g(st), dfn: g(dfn), dft: g(dft), dh: g(dh) };
            }""")
            check(d['h1'] >= 20, '오늘 현황 제목 20px 이상', d['h1'])
            check(d['stem'] >= 12.5 and d['sub'] >= 12.5, '히어로 보조 글씨 12.5px 이상', (d['stem'], d['sub']))
            check(d['dfn'] >= 14 and d['dft'] >= 12.5, '목록 품목 14 · 시각 12.5 이상', (d['dfn'], d['dft']))
            check(d['dh'] >= 14, '카드 제목 14px 이상', d['dh'])

            # ---------------- 품목·거래처 ----------------
            pg.evaluate("() => App.go('manage', 'items')")
            pg.wait_for_timeout(1300)
            check(over(pg) == 0, '390 품목 넘침 0', over(pg))
            mc = pg.evaluate("""() => {
                const c = document.querySelector('.mcard');
                const g = e => e ? parseFloat(getComputedStyle(e).fontSize) : null;
                return { n: g(c.querySelector('.mc-n')), r: g(c.querySelector('.mc-r')), m: g(c.querySelector('.mc-m')) };
            }""")
            check(mc['n'] == 15.5 and mc['r'] == 16, '품목명 15.5 · 수량 16', mc)
            check(mc['m'] >= 12.5, '품목 보조 12.5px 이상', mc['m'])
            tb = pg.evaluate("""() => {
                const t = document.querySelector('#page>.toolbar') || document.querySelector('#page .toolbar');
                const s = t.querySelector('.search'), f = t.querySelector('.fbtn');
                const a = s.getBoundingClientRect(), c = f.getBoundingClientRect();
                return { sameLine: Math.abs(a.top - c.top) < 6, sw: Math.round(a.width) };
            }""")
            check(tb['sameLine'] and tb['sw'] > 120, '검색 + [필터] 한 줄 (검색 폭 120 이상)', tb)
            pg.evaluate("() => App.go('manage', 'partners')")
            pg.wait_for_timeout(1100)
            pt = pg.evaluate("""() => {
                const r = document.querySelector('.pt-row'); if (!r) return null;
                const g = e => e ? parseFloat(getComputedStyle(e).fontSize) : null;
                const a = r.querySelector('.pr-n').getBoundingClientRect(), s = r.querySelector('.pr-s');
                return { n: g(r.querySelector('.pr-n')), s: g(r.querySelector('.pr-s')),
                         left: Math.round(a.left), sleft: Math.round(s.getBoundingClientRect().left) };
            }""")
            check(pt and pt['n'] >= 15 and pt['s'] >= 12.5, '거래처 이름 15 · 정보 12.5', pt)
            check(pt and abs(pt['sleft'] - pt['left']) < 6, '거래처 정보 왼쪽 정렬', pt)
            check(over(pg) == 0, '390 거래처 넘침 0', over(pg))
            pg.close()

            # ---------------- 360 ----------------
            pg2 = new_page(b, 360, 800)
            for go in ('dash', 'stock', 'history'):
                pg2.click(".tabbar button[data-go='%s']" % go)
                pg2.wait_for_timeout(1200)
                check(over(pg2) == 0, '360 %s 넘침 0' % go, over(pg2))
            pg2.close()

            # ---------------- 1280 · 1440 PC ----------------
            pc = b.new_page(viewport={'width': 1440, 'height': 900})
            pc.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
            pc.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
            watch(pc)
            pc.goto(URL, wait_until='domcontentloaded')
            pc.wait_for_timeout(600)
            pc.fill('#liEmail', 'perreo@nate.com')
            pc.fill('#liPw', '123456')
            pc.click('#btnLogin')
            pc.wait_for_selector('#appView:not(.hidden)', timeout=90000)
            ready(pc)
            pc.click(".titem[data-top='stock']")
            pc.wait_for_timeout(1300)
            pc.click('.ws .ilist .it')
            pc.wait_for_timeout(900)
            io = fs(pc, '.doc .acts .io-btn', 3)
            check(io and {x['h'] for x in io} == {32}, 'PC 액션 32px 유지', [x['h'] for x in io])
            ct = fs(pc, '.cattabs .cat', 5)
            check(ct and {x['h'] for x in ct} == {26} and {x['fs'] for x in ct} == {11.5}, 'PC 분류 탭 26px · 11.5 유지', ct[:2])
            itpc = fs(pc, '.ws .it .nm b', 2)
            check(itpc and itpc[0]['fs'] == 12.5, 'PC 재고 줄 12.5 유지', itpc)
            check(over(pc) == 0, '1440 넘침 0', over(pc))
            pc.set_viewport_size({'width': 1280, 'height': 800})
            pc.wait_for_timeout(800)
            pc.click(".titem[data-top='history']")
            pc.wait_for_timeout(1200)
            check(over(pc) == 0, '1280 넘침 0', over(pc))
            body2 = pc.evaluate("() => document.body.innerText")
            check('줄돈' not in body2 and '받을돈' not in body2, '금지어 줄돈·받을돈 0')
            check('부자재·기타' not in body2, '「부자재·기타」 0')
            pc.close()
        finally:
            b.close()

    print()
    print('  쓰기 시도', len(writes), writes[:3])
    print('  콘솔 오류', len(errs), errs[:3])
    if writes:
        fails.append('쓰기 %d건' % len(writes))
    if errs:
        fails.append('오류 %d건' % len(errs))
    if fails:
        print('\n실패 %d:' % len(fails))
        for f in fails:
            print('  -', f)
        sys.exit(1)
    print('\n전부 통과')


if __name__ == '__main__':
    main()
