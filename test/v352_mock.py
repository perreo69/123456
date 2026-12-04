# -*- coding: utf-8 -*-
"""ERP v3.5.2 폰 검색 조건 B안 · 손잡이 닫기 · 키보드 밀착 — 로컬 모의 테스트.

  python3 -m http.server 8899 --bind 127.0.0.1 &      (저장소 루트에서)
  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v352_mock.py [URL]

확인(폰 390 · 실서버는 읽기만):
- index.html css·js 전부 ?v=20261204_6
- 검색 조건 B안
  · 안내 박스("필요한 조건만 추가해서 사용하세요.") 없음 · 손잡이 + 슬림 헤더(제목 · ×)
  · 처음 열 때 자동 포커스 없음(키보드가 마음대로 올라오지 않는다)
  · [항목 ▾][값][＋] 한 줄 + 바로 아래 추천 후보(일치 항목) · 후보 탭 한 번에 칩
  · 칩 × 지우기 · 칩 글씨 눌러 고치기 · 적용(N) 숫자
  · 적용 → 목록 줄어듦 · [필터] 배지 · 상단 칩 · 초기화로 원복
  · 기본값으로 저장 → 다시 열면 칩 유지 · 초기화 → 저장한 기본값 복원
  · 최근·자주 쓴 값(다시 열면 '최근' 표시)
  · visualViewport 축소(키보드) → 시트가 그 높이 안에 · 아래 바가 키보드 바로 위
  · 손잡이 드래그 120px → 닫힘 · 40px → 원위치
- 메뉴 시트 sub 'v3.5.2 · 7개 화면' · 드래그로 닫힘 · 상세/수정 시트 드래그로 닫힘
- PC 1440: 필터는 기존 v3.5.1 그대로(안내 박스 · 행 편집 · '검색' 버튼), 시트에 키보드용 inline 높이 없음,
  헤더를 끌어도 닫히지 않고 창만 움직임 · 액션 32px · 분류 탭 26px 유지
- 390 · 360 가로 넘침 0 · 콘솔 오류 0 · Supabase 쓰기 0
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8899/index.html'
TOKEN = '20261204_6'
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


def new_page(b, w=390, h=844, mobile=True):
    pg = b.new_page(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile)
    pg.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
    pg.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
    watch(pg)
    pg.goto(URL, wait_until='domcontentloaded')
    pg.wait_for_timeout(500)
    pg.fill('#liEmail', 'perreo@nate.com')
    pg.fill('#liPw', '123456')
    pg.click('#btnLogin')
    pg.wait_for_selector('#appView:not(.hidden)', timeout=90000)
    ready(pg)
    return pg


def over(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def sheet_state(page):
    return page.evaluate("""() => {
        const v = document.querySelector('.veil');
        if (!v) return null;
        const s = v.querySelector('.sheet'), b = s.getBoundingClientRect(), vb = v.getBoundingClientRect();
        const f = s.querySelector('.sheet-f'), fb = f ? f.getBoundingClientRect() : null;
        return { list: [...v.classList].join(' '), open: true,
                 vt: Math.round(vb.top), vh: Math.round(vb.height),
                 st: Math.round(b.top), sh: Math.round(b.height),
                 ft: fb ? Math.round(fb.top) : null, fbot: fb ? Math.round(fb.bottom) : null,
                 inlineH: v.style.height || '', title: (s.querySelector('.sheet-h h3') || {}).innerText || '' };
    }""")


def chips(page):
    return page.evaluate("() => [...document.querySelectorAll('.fbchip')].map(e => e.innerText.replace(/\u00d7/g, '').replace(/\\s+/g, ' ').trim())")


def drag_header(page, dy=120, steps=10):
    box = page.evaluate("""() => {
        const h = document.querySelector('.sheet .sheet-h'), r = h.getBoundingClientRect();
        return { x: Math.round(r.x + r.width / 2), y: Math.round(r.y + 10) };
    }""")
    page.mouse.move(box['x'], box['y'])
    page.mouse.down()
    mid = None
    for i in range(1, steps + 1):
        page.mouse.move(box['x'], box['y'] + dy * i / steps)
        page.wait_for_timeout(14)
        if i == steps:
            mid = page.evaluate("() => { const s = document.querySelector('.sheet'); return s ? s.style.transform : null; }")
    page.mouse.up()
    page.wait_for_timeout(600)
    return mid, page.evaluate("() => !!document.querySelector('.veil')")


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        try:
            # ---------------------------------------------------------------- 폰 390
            pg = new_page(b)
            print('== 폰 390', URL)

            links = pg.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet]')].map(e => e.href)")
            local = [u for u in links if 'fonts.googleapis.com' not in u]
            check(local and not [u for u in local if TOKEN not in u], 'css 전부 ?v=' + TOKEN, local[:2])
            js = pg.evaluate("() => [...document.querySelectorAll('script[src]')].map(e => e.getAttribute('src'))")
            check(js and not [u for u in js if TOKEN not in u], 'js 전부 ?v=' + TOKEN, js[:2])

            # 재고 목록 → 필터
            pg.click(".tabbar button[data-go='stock']")
            pg.wait_for_timeout(1400)
            before_n = pg.evaluate("() => document.querySelectorAll('.ilist .it').length")
            pg.click('.idxq .fbtn')
            pg.wait_for_timeout(800)

            html = pg.evaluate("() => { const v = document.querySelector('.veil'); return v ? v.innerText : ''; }")
            check('필요한 조건만 추가해서 사용하세요' not in html, '안내 박스 문구 없음', '')
            check('검색 조건' in html, '슬림 헤더 제목 「검색 조건」', html.split('\n')[0][:20])
            sh = pg.evaluate("""() => {
                const h = document.querySelector('.sheet .sheet-h');
                const cs = getComputedStyle(h, ':before');
                const x = h.querySelector('.sheet-x');
                const r = h.getBoundingClientRect();
                return { handle: cs.content !== 'none' && parseFloat(cs.height) > 0, handleW: cs.width,
                         x: !!x && x.getBoundingClientRect().width > 0, h: Math.round(r.height),
                         title: parseFloat(getComputedStyle(h.querySelector('h3')).fontSize) };
            }""")
            check(sh['handle'], '상단 손잡이 있음', sh['handleW'])
            check(sh['x'], '헤더 × 닫기 버튼', '')
            check(sh['h'] <= 64, '슬림 헤더 (높이 64px 이하)', sh['h'])

            focus = pg.evaluate("() => { const a = document.activeElement; return { tag: a ? a.tagName : '', inSheet: !!(a && a.closest && a.closest('.sheet-b')) }; }")
            check(not focus['inSheet'], '처음 열 때 자동 포커스 없음 (키보드 안 올라옴)', focus)

            st0 = sheet_state(pg)
            check(st0['vh'] == 844 and st0['fbot'] == 844, '폰 시트 바닥 = 화면 아래(844)', st0)
            check(len(chips(pg)) == 0 and '조건이 없습니다' in html, '빈 상태 안내', chips(pg))

            row = pg.evaluate("""() => {
                const e = document.querySelector('.fedit');
                const s = e.querySelector('.fsel').getBoundingClientRect(), v = e.querySelector('.fval').getBoundingClientRect();
                const a = e.querySelector('.fadbtn').getBoundingClientRect();
                return { n: e.children.length, sameLine: Math.abs(s.top - v.top) < 4 && Math.abs(v.top - a.top) < 4,
                         selW: Math.round(s.width), valW: Math.round(v.width), addW: Math.round(a.width),
                         addH: Math.round(a.height) };
            }""")
            check(row['n'] == 3 and row['sameLine'], '입력 줄 = [항목][값][＋] 한 줄', row)
            check(row['selW'] >= 96 and row['valW'] >= 140 and row['addH'] >= 40, '항목 96+ · 값 140+ · ＋ 40px+', row)

            # 항목 고르고 값 입력 → 추천 후보
            pg.select_option('.fedit .fsel', 'n')
            pg.wait_for_timeout(400)
            pg.click('.fedit .fval')
            pg.type('.fedit .fval', '목', delay=50)
            pg.wait_for_timeout(600)
            recs = pg.evaluate("""() => ({
                head: (document.querySelector('.frech') || {}).innerText || '',
                vals: [...document.querySelectorAll('.frec .frv')].map(e => e.innerText),
                adds: document.querySelectorAll('.frec .fra').length,
                h: (document.querySelector('.frec') || {getBoundingClientRect:()=>({height:0})}).getBoundingClientRect().height
            })""")
            check(recs['vals'] and all('목' in v for v in recs['vals'][:5]), '입력한 글자에 맞는 추천 후보', recs['vals'][:3])
            check('일치' in recs['head'], '후보 머리 「일치 N건」', recs['head'])
            check(recs['adds'] == len(recs['vals']) and recs['adds'] > 0, '후보마다 [추가] 버튼', recs['adds'])
            check(recs['h'] >= 42, '후보 줄 42px 이상(탭)', round(recs['h']))

            first = recs['vals'][0]
            pg.click('.frec')
            pg.wait_for_timeout(500)
            ch = chips(pg)
            check(len(ch) == 1 and first in ch[0], '후보 탭 → 칩 담김', ch)
            check(pg.evaluate("() => document.querySelector('.fedit .fval').value") == '', '담은 뒤 값 칸 비움', '')
            check(pg.evaluate("() => document.querySelector('.sheet-f .fapply').innerText.replace(/\\s+/g, '')") == '적용(1)', '적용(1) 숫자 갱신', '')

            # Enter 로 하나 더 + 줄바꿈
            pg.click('.fedit .fval')
            pg.type('.fedit .fval', '알전각', delay=40)
            pg.wait_for_timeout(400)
            pg.keyboard.press('Enter')
            pg.wait_for_timeout(500)
            ch = chips(pg)
            check(len(ch) == 2 and '알전각' in ch[1], 'Enter 로 조건 담기', ch)
            lay = pg.evaluate("""() => {
                const c = [...document.querySelectorAll('.fbchip')].map(e => e.getBoundingClientRect());
                const b = document.querySelector('.fbchips').getBoundingClientRect();
                return { w: Math.round(b.width), left: Math.round(c[0].left - b.left), gap: Math.round(c[1].left - c[0].right),
                         over: Math.round(document.documentElement.scrollWidth - window.innerWidth) };
            }""")
            check(lay['left'] < 8, '칩 왼쪽 여백 시트 본문과 맞음', lay)
            check(lay['over'] == 0, '390 칩 가로 넘침 0', lay['over'])
            check(pg.evaluate("() => document.querySelector('.sheet-f .fapply').innerText.replace(/\\s+/g, '')") == '적용(2)', '적용(2)', '')

            # 칩 × 지우기 → 남은 칩 글씨 → 입력 줄로 (고치기)
            pg.click('.fbchip .fbx')
            pg.wait_for_timeout(400)
            check(len(chips(pg)) == 1 and '알전각' in chips(pg)[0], '칩 ×로 하나 지움', chips(pg))
            pg.click('.fbchip .fbct')
            pg.wait_for_timeout(400)
            check(len(chips(pg)) == 0 and pg.evaluate("() => document.querySelector('.fedit .fval').value") == '알전각',
                  '칩 글씨를 누르면 입력 줄로 올라와 고칠 수 있다',
                  pg.evaluate("() => document.querySelector('.fedit .fval').value"))
            pg.keyboard.press('Enter')
            pg.wait_for_timeout(400)
            check(len(chips(pg)) == 1 and '알전각' in chips(pg)[0], '다시 담기', chips(pg))

            # 적용 → 목록
            pg.click('.sheet-f .fapply')
            pg.wait_for_timeout(1200)
            check(not pg.evaluate("() => !!document.querySelector('.veil')"), '적용 → 시트 닫힘', '')
            bar = pg.evaluate("""() => {
                const b = document.querySelector('.idxq .fbtn');
                const num = b ? b.querySelector('.fnum') : null;
                const c = [...document.querySelectorAll('.idxfc .fchip')].map(e => e.innerText.replace(/\\s+/g, ' ').trim());
                return { num: num ? num.innerText : '', chips: c, on: b ? b.classList.contains('on') : false,
                         rows: document.querySelectorAll('.ilist .it').length };
            }""")
            check(bar['num'] == '1' and bar['on'], '[필터] 배지 1 + 켜짐', bar)
            check(bar['chips'] and '알전각' in bar['chips'][0], '목록 위 적용 조건 칩', bar['chips'])
            check(bar['rows'] < before_n, '적용 후 목록 줄어듦', (before_n, bar['rows']))
            check(over(pg) == 0, '390 필터 적용 뒤 넘침 0', over(pg))

            # 다시 열면 적용 조건이 칩으로 + 최근·자주 쓴 값
            pg.click('.idxq .fbtn')
            pg.wait_for_timeout(700)
            check(chips(pg) == ['품명: 알전각'], '다시 열면 적용 조건이 칩', chips(pg))
            pg.select_option('.fedit .fsel', 'n')
            pg.wait_for_timeout(400)
            rec = pg.evaluate("""() => ({ head: (document.querySelector('.frech') || {}).innerText || '',
                                          hot: [...document.querySelectorAll('.frec.hot .frv')].map(e => e.innerText) })""")
            check('최근' in rec['head'] and '알전각' in rec['hot'], '최근·자주 쓴 값에 방금 담은 값', rec)

            # 기본값으로 저장 → 초기화하면 그 구성으로
            pg.click('[data-x="saveDef"]')
            pg.wait_for_timeout(500)
            saved = pg.evaluate("() => localStorage.getItem(App.fDefKey('stock'))")
            check(saved and '알전각' in saved, '기본값으로 저장 → localStorage', (saved or '')[:60])
            pg.click('[data-x="reset"]')
            pg.wait_for_timeout(500)
            check(chips(pg) == ['품명: 알전각'], '초기화 → 저장한 기본값으로 복원', chips(pg))
            pg.click('.sheet-f .fapply')
            pg.wait_for_timeout(1000)

            # 필터 완전히 비우기 → 전체 복귀
            pg.click('.idxfc .fclear')
            pg.wait_for_timeout(1100)
            back = pg.evaluate("""() => ({ rows: document.querySelectorAll('.ilist .it').length,
                                          chips: document.querySelectorAll('.idxfc .fchip').length,
                                          num: document.querySelector('.idxq .fbtn .fnum') ? 1 : 0 })""")
            check(back['rows'] == before_n and back['chips'] == 0 and back['num'] == 0,
                  '목록 [초기화] → 전체 복귀 · 칩·배지 사라짐', (back, before_n))
            pg.evaluate("() => { localStorage.removeItem(App.fDefKey('stock')); }")
            pg.wait_for_timeout(200)
            pg.click('.idxq .fbtn')
            pg.wait_for_timeout(600)
            check(len(chips(pg)) == 0 and '조건이 없습니다' in pg.evaluate("() => document.querySelector('.veil').innerText"),
                  '기본값 지운 뒤 열면 빈 상태', chips(pg))
            pg.keyboard.press('Escape')
            pg.wait_for_timeout(400)

            # ---------------- 키보드(visualViewport) 밀착 ----------------
            pg.click('.idxq .fbtn')
            pg.wait_for_timeout(700)
            pg.click('.fedit .fval')
            pg.wait_for_timeout(300)
            pg.evaluate("() => { App.vvBox = () => ({ top: 0, height: 460, kb: 384 }); window.dispatchEvent(new Event('resize')); }")
            pg.wait_for_timeout(500)
            ks = sheet_state(pg)
            check(ks['vh'] == 460 and 'kb' in ks['list'], 'visualViewport 460 → 시트 높이 460 · kb 표시', ks)
            check(ks['st'] >= 0 and ks['sh'] <= 460, '시트가 키보드 위 영역 안에', (ks['st'], ks['sh']))
            check(ks['fbot'] is not None and abs(ks['fbot'] - 460) <= 1, '아래 고정 바가 키보드 바로 위(460)', ks['fbot'])
            check(ks['fbot'] is not None and ks['ft'] < ks['fbot'], '아래 바가 시트 바닥에 붙음', (ks['ft'], ks['fbot']))
            vis = pg.evaluate("""() => {
                const a = document.querySelector('.fapply').getBoundingClientRect();
                const v = document.querySelector('.fedit .fval').getBoundingClientRect();
                return { applyVisible: a.width > 0 && a.bottom <= 461, editVisible: v.top >= 0 && v.bottom <= 461 };
            }""")
            check(vis['applyVisible'] and vis['editVisible'], '키보드가 올라와도 입력 줄 · 적용 버튼이 보인다', vis)
            pg.evaluate("() => { App.vvBox = () => ({ top: 0, height: 844, kb: 0 }); window.dispatchEvent(new Event('resize')); }")
            pg.wait_for_timeout(400)
            check(sheet_state(pg)['vh'] == 844, '키보드 내려가면 원래 높이로', sheet_state(pg)['vh'])

            # ---------------- 손잡이 드래그 ----------------
            mid, still = drag_header(pg, 40)
            check(mid and 'translateY' in mid and still, '조금(40px) 끌면 실시간 따라오고 손 떼면 원위치', (mid, still))
            check(pg.evaluate("() => { const s = document.querySelector('.sheet'); return !s.style.transform; }"), 'transform 원복', '')
            mid, still = drag_header(pg, 120)
            check(mid and 'translateY' in mid, '끄는 동안 translateY 실시간 반영', mid)
            check(not still, '120px 끌어내리면 닫힘', still)

            # ---------------- 메뉴 시트 ----------------
            pg.click('#mMenu')
            pg.wait_for_timeout(700)
            ms = pg.evaluate("""() => ({ sub: (document.querySelector('.sheet .s-sub') || {}).innerText || '',
                                        title: (document.querySelector('.sheet .sheet-h h3') || {}).innerText || '' })""")
            check(ms['title'] == '메뉴', '메뉴 바텀시트 열림', ms['title'])
            check(ms['sub'] == 'v3.5.2 · 7개 화면', '메뉴 sub = v3.5.2 · 7개 화면', ms['sub'])
            mid, still = drag_header(pg, 130)
            check(not still, '메뉴 시트도 손잡이로 닫힘', still)

            # ---------------- 상세/입력 시트 ----------------
            pg.click(".tabbar button[data-go='history']")
            pg.wait_for_timeout(1300)
            pg.click('.mhist .mrow')
            pg.wait_for_timeout(900)
            t = pg.evaluate("() => (document.querySelector('.sheet .sheet-h h3') || {}).innerText || ''")
            check('수정' in t, '입출고 수정 시트', t)
            mid, still = drag_header(pg, 160)
            check(not still, '상세/입력 바텀시트도 손잡이로 닫힘', still)

            # ---------------- 360 ----------------
            pg.set_viewport_size({'width': 360, 'height': 780})
            pg.wait_for_timeout(600)
            pg.click(".tabbar button[data-go='stock']")
            pg.wait_for_timeout(1100)
            pg.click('.idxq .fbtn')
            pg.wait_for_timeout(700)
            check(over(pg) == 0, '360 필터 시트 넘침 0', over(pg))
            w = pg.evaluate("""() => {
                const f = document.querySelector('.sheet-f'), b = f.getBoundingClientRect();
                const bs = [...f.querySelectorAll('.btn')].map(e => e.getBoundingClientRect());
                return { line: Math.max(...bs.map(r => r.top + r.height / 2)) - Math.min(...bs.map(r => r.top + r.height / 2)) < 8,
                         over: Math.round(b.right - window.innerWidth) };
            }""")
            check(w['line'] and w['over'] <= 0, '360 아래 바 3버튼 한 줄 · 넘침 0', w)
            pg.keyboard.press('Escape')
            pg.wait_for_timeout(400)
            pg.evaluate("() => { localStorage.removeItem(App.fDefKey('stock')); localStorage.removeItem('mirs.v352.fsel.perreo@nate.com.stock'); }")
            pg.close()

            # ---------------------------------------------------------------- PC 1440
            pc = new_page(b, 1440, 900, mobile=False)
            print('== PC 1440')
            pc.click(".titem[data-top='stock']")
            pc.wait_for_timeout(1300)
            pc.click('.ws .ilist .it')
            pc.wait_for_timeout(900)
            io = pc.evaluate("""() => [...document.querySelectorAll('.doc .acts .io-btn')].map(e => {
                const c = getComputedStyle(e), r = e.getBoundingClientRect();
                return { h: Math.round(r.height), r: c.borderRadius, t: e.innerText.trim() }; })""")
            check([x['h'] for x in io] == [32, 32, 32] and {x['r'] for x in io} == {'6px'}, 'PC 액션 32px · 6px 유지', [(x['h'], x['r']) for x in io])
            ct = pc.evaluate("""() => [...document.querySelectorAll('.cattabs .cat')].map(e => {
                const c = getComputedStyle(e), r = e.getBoundingClientRect();
                return { h: Math.round(r.height), fs: c.fontSize }; })""")
            check({x['h'] for x in ct} == {26} and {x['fs'] for x in ct} == {'11.5px'}, 'PC 분류 탭 26px · 11.5 유지', ct[:2])

            # PC 필터 = 기존 A안
            pc.click('.idxq .fbtn')
            pc.wait_for_timeout(800)
            pa = pc.evaluate("""() => { const v = document.querySelector('.veil'); const s = v.querySelector('.sheet');
                return { hint: !!s.querySelector('.fhint'), rows: s.querySelectorAll('.frow').length,
                         quick: s.querySelectorAll('.fquick .fq').length, fbchips: s.querySelectorAll('.fbchips').length,
                         footer: (s.querySelector('.sheet-f') || {}).innerText || '',
                         inlineH: v.style.height || '', inlineMax: s.style.maxHeight || '',
                         title: (s.querySelector('.sheet-h h3') || {}).innerText || '' }; }""")
            check(pa['hint'] and pa['rows'] >= 1, 'PC 필터는 v3.5.1 그대로 (안내 박스 · 행 편집)', (pa['hint'], pa['rows']))
            check(pa['quick'] > 0 and pa['fbchips'] == 0, 'PC 필터에 B안 칩 없음', pa['fbchips'])
            check('검색' in pa['footer'] and '적용' not in pa['footer'], 'PC 아래 버튼은 「검색」 그대로', pa['footer'].replace('\n', ' ')[:40])
            check(pa['inlineH'] == '' and pa['inlineMax'] == '', 'PC 시트에 키보드용 inline 높이 없음', (pa['inlineH'], pa['inlineMax']))

            # PC 헤더 드래그 → 닫히지 않고 창만 움직인다
            before_pos = pc.evaluate("() => { const r = document.querySelector('.sheet').getBoundingClientRect(); return { t: Math.round(r.top), l: Math.round(r.left) }; }")
            box = pc.evaluate("""() => { const h = document.querySelector('.sheet .sheet-h'), r = h.getBoundingClientRect();
                return { x: Math.round(r.x + r.width / 2), y: Math.round(r.y + 10) }; }""")
            pc.mouse.move(box['x'], box['y']); pc.mouse.down()
            for i in range(1, 8):
                pc.mouse.move(box['x'], box['y'] + i * 20); pc.wait_for_timeout(16)
            pc.mouse.up(); pc.wait_for_timeout(400)
            after = pc.evaluate("() => { const v = document.querySelector('.veil'); if (!v) return null; const r = v.querySelector('.sheet').getBoundingClientRect(); return { t: Math.round(r.top), l: Math.round(r.left) }; }")
            check(after is not None, 'PC는 헤더를 끌어도 시트가 닫히지 않는다', after)
            check(after is not None and after['t'] != before_pos['t'], 'PC는 창이 따라 움직인다(기존 동작)', (before_pos, after))
            pc.keyboard.press('Escape')
            pc.wait_for_timeout(400)
            check(over(pc) == 0, '1440 넘침 0', over(pc))
            body_txt = pc.evaluate("() => document.body.innerText")
            check('줄돈' not in body_txt and '받을돈' not in body_txt, '금지어 줄돈·받을돈 0', '')
            pc.close()
        finally:
            b.close()

    print()
    print('  쓰기 시도', len(writes), writes[:3])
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
