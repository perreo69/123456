# -*- coding: utf-8 -*-
"""ERP v3.5.2 실서버 읽기 전용 스모크 — 저장·수정·삭제 0건.

  python3 test/live_v352.py [URL]

확인:
- index.html css·js 전부 ?v=20261204_6 (Google Fonts 링크 제외)
- 폰 390 검색 조건 B안: 안내 박스 없음 · 손잡이 + 슬림 헤더(검색 조건 · ×) · 자동 포커스 없음
  · [항목][값][＋] 한 줄 · 값 입력에 맞는 추천 후보 · 후보 탭 → 칩 · 적용(1) → 목록 줄어듦
  · visualViewport 축소 → 시트가 그 높이 안에 · 아래 바가 키보드 바로 위
  · 손잡이 120px 드래그 → 닫힘 · 40px → 원위치
- 메뉴 시트 sub 'v3.5.2 · 7개 화면' · 손잡이로 닫힘
- PC 1440 필터는 v3.5.1 그대로(안내 박스 · 행 편집 · 「검색」) · 키보드용 inline 높이 없음
- 1440 · 1280 · 390 · 360 가로 넘침 0 · 콘솔 오류 0 · Supabase 쓰기 0
- 스크린샷 downloads/erp-v3-5-2-실서버/  (m_01_필터_기본 · m_02_필터_후보 · m_03_메뉴시트)
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261204_6'
TOKEN = '20261204_6'
OUT = '/workspace/downloads/erp-v3-5-2-실서버'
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
    page = b.new_page(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile)
    page.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
    page.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
    watch(page)
    page.goto(URL, wait_until='domcontentloaded')
    page.wait_for_timeout(600)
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


def chips(page):
    return page.evaluate("() => [...document.querySelectorAll('.fbchip')].map(e => e.innerText.replace(/\\u00d7/g, '').replace(/\\s+/g, ' ').trim())")


def drag_header(page, dy=120, steps=10):
    box = page.evaluate("""() => {
        const h = document.querySelector('.sheet .sheet-h'), r = h.getBoundingClientRect();
        return { x: Math.round(r.x + r.width / 2), y: Math.round(r.y + 10) };
    }""")
    page.mouse.move(box['x'], box['y'])
    page.mouse.down()
    for i in range(1, steps + 1):
        page.mouse.move(box['x'], box['y'] + dy * i / steps)
        page.wait_for_timeout(14)
    mid = page.evaluate("() => { const s = document.querySelector('.sheet'); return s ? s.style.transform : null; }")
    page.mouse.up()
    page.wait_for_timeout(700)
    return mid, page.evaluate("() => !!document.querySelector('.veil')")


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        try:
            print('== 실서버', URL)

            # ---------------------------------------------------------------- 폰 390
            pg = new_page(b, 390, 844, mobile=True)
            links = pg.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet]')].map(e => e.href)")
            local = [u for u in links if 'fonts.googleapis.com' not in u]
            check(not [u for u in local if TOKEN not in u], '로컬 css 전부 ?v=' + TOKEN, local[:3])
            js = pg.evaluate("() => [...document.querySelectorAll('script[src]')].map(e => e.getAttribute('src'))")
            check(not [u for u in js if TOKEN not in u], 'js 전부 ?v=' + TOKEN, js[:3])
            gf = [u for u in links if 'fonts.googleapis.com' in u]
            check(len(gf) == 1 and 'Noto+Sans+KR' in gf[0] and 'display=swap' in gf[0], 'Google Fonts Noto Sans KR 링크 유지', gf[:1])
            ff = pg.evaluate("() => getComputedStyle(document.body).fontFamily.split(',')[0].replace(/\"/g, '')")
            check(ff == 'Noto Sans KR', '본문 글씨체 Noto Sans KR 유지', ff)

            pg.click(".tabbar button[data-go='stock']")
            pg.wait_for_timeout(1500)
            before_rows = pg.evaluate("() => document.querySelectorAll('.ilist .it').length")
            pg.click('.idxq .fbtn')
            pg.wait_for_timeout(900)
            txt = pg.evaluate("() => { const v = document.querySelector('.veil'); return v ? v.innerText : ''; }")
            check('필요한 조건만 추가해서 사용하세요' not in txt, '안내 박스 문구 없음', '')
            hd = pg.evaluate("""() => { const h = document.querySelector('.sheet .sheet-h'), r = h.getBoundingClientRect();
                const cs = getComputedStyle(h, ':before');
                return { h: Math.round(r.height), handle: cs.content !== 'none' && parseFloat(cs.height) > 0,
                         title: h.querySelector('h3').innerText, x: !!h.querySelector('.sheet-x') }; }""")
            check(hd['title'] == '검색 조건' and hd['x'] and hd['handle'], '손잡이 + 슬림 헤더(검색 조건 · ×)', hd)
            check(hd['h'] <= 64, '헤더 높이 64px 이하', hd['h'])
            foc = pg.evaluate("() => { const a = document.activeElement; return !!(a && a.closest && a.closest('.sheet-b')); }")
            check(not foc, '처음 열 때 자동 포커스 없음(키보드 안 올라옴)', foc)
            check('조건이 없습니다' in txt and len(chips(pg)) == 0, '빈 상태 안내', chips(pg))
            row = pg.evaluate("""() => { const e = document.querySelector('.fedit');
                const s = e.querySelector('.fsel').getBoundingClientRect(), v = e.querySelector('.fval').getBoundingClientRect(),
                      a = e.querySelector('.fadbtn').getBoundingClientRect();
                return { same: Math.abs(s.top - v.top) < 4 && Math.abs(v.top - a.top) < 4,
                         h: Math.round(a.height), selW: Math.round(s.width) }; }""")
            check(row['same'] and row['h'] >= 40 and row['selW'] >= 96, '입력 줄 [항목][값][＋] 한 줄', row)
            shot(pg, 'm_01_필터_기본')

            pg.select_option('.fedit .fsel', 'n')
            pg.wait_for_timeout(300)
            pg.click('.fedit .fval')
            pg.type('.fedit .fval', '목', delay=60)
            pg.wait_for_timeout(700)
            rec = pg.evaluate("""() => ({ head: (document.querySelector('.frech') || {}).innerText || '',
                vals: [...document.querySelectorAll('.frec .frv')].map(e => e.innerText),
                adds: document.querySelectorAll('.frec .fra').length })""")
            check(rec['vals'] and '일치' in rec['head'] and all('목' in v for v in rec['vals'][:5]), '입력에 맞는 추천 후보', rec['vals'][:3])
            check(rec['adds'] == len(rec['vals']) and rec['adds'] > 0, '후보마다 [추가]', rec['adds'])
            shot(pg, 'm_02_필터_후보')

            first = rec['vals'][0]
            pg.click('.frec')
            pg.wait_for_timeout(600)
            check(chips(pg) == ['품명: ' + first], '후보 탭 한 번에 칩', chips(pg))
            check(pg.evaluate("() => document.querySelector('.fapply').innerText.replace(/\\s+/g, '')") == '적용(1)', '적용(1)', '')

            # 키보드 밀착
            pg.evaluate("() => { App.vvBox = () => ({ top: 0, height: 460, kb: 384 }); window.dispatchEvent(new Event('resize')); }")
            pg.wait_for_timeout(500)
            ks = pg.evaluate("""() => { const v = document.querySelector('.veil'), s = v.querySelector('.sheet');
                const vb = v.getBoundingClientRect(), b = s.getBoundingClientRect(), f = s.querySelector('.sheet-f').getBoundingClientRect();
                return { vh: Math.round(vb.height), sh: Math.round(b.height), fbot: Math.round(f.bottom), kb: v.classList.contains('kb') }; }""")
            check(ks['vh'] == 460 and ks['kb'] and abs(ks['fbot'] - 460) <= 1, 'visualViewport 460 → 아래 바가 키보드 바로 위', ks)
            pg.evaluate("() => { App.vvBox = () => ({ top: 0, height: 844, kb: 0 }); window.dispatchEvent(new Event('resize')); }")
            pg.wait_for_timeout(300)

            pg.click('.fapply')
            pg.wait_for_timeout(1300)
            check(not pg.evaluate("() => !!document.querySelector('.veil')"), '적용 → 시트 닫힘', '')
            bar = pg.evaluate("""() => ({ num: (document.querySelector('.idxq .fbtn .fnum') || {}).innerText || '',
                chips: [...document.querySelectorAll('.idxfc .fchip')].map(e => e.innerText.replace(/\\s+/g, ' ').trim()),
                rows: document.querySelectorAll('.ilist .it').length })""")
            check(bar['num'] == '1' and bar['rows'] < before_rows, '적용 뒤 [필터] 배지 · 목록 줄어듦', (bar['num'], before_rows, bar['rows']))
            check(bar['chips'] and first in bar['chips'][0], '목록 위 조건 칩', bar['chips'])
            check(over(pg) == 0, '390 필터 적용 뒤 넘침 0', over(pg))

            # 손잡이 드래그
            pg.click('.idxq .fbtn')
            pg.wait_for_timeout(800)
            mid, still = drag_header(pg, 40)
            check(mid and 'translateY' in mid and still, '40px 끌면 따라오고 손 떼면 원위치', (mid, still))
            mid, still = drag_header(pg, 120)
            check(mid and 'translateY' in mid and not still, '120px 끌어내리면 닫힘', (mid, still))

            # 메뉴 시트
            pg.click('#mMenu')
            pg.wait_for_timeout(800)
            ms = pg.evaluate("""() => ({ sub: (document.querySelector('.sheet .s-sub') || {}).innerText || '',
                title: (document.querySelector('.sheet .sheet-h h3') || {}).innerText || '' })""")
            check(ms['title'] == '메뉴' and ms['sub'] == 'v3.5.2 · 7개 화면', '메뉴 시트 v3.5.2 · 7개 화면', ms)
            shot(pg, 'm_03_메뉴시트')
            mid, still = drag_header(pg, 130)
            check(not still, '메뉴 시트도 손잡이로 닫힘', still)

            pg.set_viewport_size({'width': 360, 'height': 780})
            pg.wait_for_timeout(800)
            check(over(pg) == 0, '360 재고 넘침 0', over(pg))
            pg.click('.idxq .fbtn')
            pg.wait_for_timeout(700)
            check(over(pg) == 0, '360 필터 시트 넘침 0', over(pg))
            pg.keyboard.press('Escape')
            pg.wait_for_timeout(400)
            pg.close()

            # ---------------------------------------------------------------- PC 1440
            pc = new_page(b, 1440, 900)
            pc.click(".titem[data-top='stock']")
            pc.wait_for_timeout(1400)
            pc.click('.ws .ilist .it')
            pc.wait_for_timeout(900)
            io = pc.evaluate("""() => [...document.querySelectorAll('.doc .acts .io-btn')].map(e => {
                const c = getComputedStyle(e), r = e.getBoundingClientRect();
                return { h: Math.round(r.height), r: c.borderRadius }; })""")
            check({x['h'] for x in io} == {32} and {x['r'] for x in io} == {'6px'}, 'PC 액션 32px · 6px 유지', io)
            ct = pc.evaluate("""() => [...document.querySelectorAll('.cattabs .cat')].map(e => {
                const c = getComputedStyle(e), r = e.getBoundingClientRect();
                return { h: Math.round(r.height), fs: c.fontSize }; })""")
            check({x['h'] for x in ct} == {26} and {x['fs'] for x in ct} == {'11.5px'}, 'PC 분류 탭 26px · 11.5 유지', ct[:2])
            check(over(pc) == 0, '1440 넘침 0', over(pc))

            pc.click('.idxq .fbtn')
            pc.wait_for_timeout(800)
            pa = pc.evaluate("""() => { const v = document.querySelector('.veil'), s = v.querySelector('.sheet');
                return { hint: !!s.querySelector('.fhint'), rows: s.querySelectorAll('.frow').length,
                         fbchips: s.querySelectorAll('.fbchips').length, inlineH: v.style.height || '',
                         inlineMax: s.style.maxHeight || '',
                         footer: (s.querySelector('.sheet-f') || {}).innerText.replace(/\\s+/g, ' ') || '' }; }""")
            check(pa['hint'] and pa['rows'] >= 1, 'PC 필터는 v3.5.1 그대로 (안내 박스 · 행 편집)', (pa['hint'], pa['rows']))
            check(pa['fbchips'] == 0 and pa['inlineH'] == '' and pa['inlineMax'] == '', 'PC에 B안·키보드 보정 없음', (pa['fbchips'], pa['inlineH'], pa['inlineMax']))
            check('검색' in pa['footer'], 'PC 아래 버튼 「검색」 유지', pa['footer'][:40])
            t0 = pc.evaluate("() => Math.round(document.querySelector('.sheet').getBoundingClientRect().top)")
            drag_header(pc, 120)
            t1 = pc.evaluate("() => { const v = document.querySelector('.veil'); return v ? Math.round(v.querySelector('.sheet').getBoundingClientRect().top) : null; }")
            check(t1 is not None and t1 != t0, 'PC는 헤더를 끌어도 닫히지 않고 창만 움직임', (t0, t1))
            pc.keyboard.press('Escape')
            pc.wait_for_timeout(400)

            pc.set_viewport_size({'width': 1280, 'height': 800})
            pc.wait_for_timeout(800)
            pc.click(".titem[data-top='history']")
            pc.wait_for_timeout(1300)
            check(over(pc) == 0, '1280 입출고 넘침 0', over(pc))
            body = pc.evaluate("() => document.body.innerText")
            check('줄돈' not in body and '받을돈' not in body, '금지어 줄돈·받을돈 0', '')
            pc.close()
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
