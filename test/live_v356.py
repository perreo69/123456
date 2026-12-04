# -*- coding: utf-8 -*-
"""ERP v3.5.6 실서버 읽기 전용 스모크 — Supabase 저장·수정·삭제 0건.

  python3 test/live_v356.py [URL]

확인:
- index.html css·js 전부 ?v=20261205_4 (Google Fonts 링크 제외)
- 폰 390 재고 → `중량순 ↓` 버튼 탭 → 정렬 선택 바텀시트 (4가지 · 지금 기준 체크 · 방향)
  · 스크린샷 m_01_정렬시트.png
- `중량순` 다시 탭 → 내림 ↔ 오름 반전 (첫 줄 로인립 2,901.54kg → 가장 가벼운 품목)
  · 라벨 `중량순 ↑` · 스크린샷 m_02_정렬반전.png
- `이름순` 탭 → 가나다순 + 라벨 `이름순 ↑`
- 손잡이(시트 헤더) 끌어내려 닫기 · × 닫기 · 바깥 탭 닫기
- PC 1440 재고 — 정렬 버튼·목록 그대로(모바일 전용 변경이 PC 를 건드리지 않음) · 넘침 0
- 1440 · 1280 · 390 · 360 가로 넘침 0 · 콘솔 오류 0 · Supabase 쓰기 0
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261205_4'
TOKEN = '20261205_4'
OUT = '/workspace/downloads/erp-v3-5-6-실서버'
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


def shot(page, name, **kw):
    path = os.path.join(OUT, name + '.png')
    page.screenshot(path=path, **kw)
    print('  캡처', path)


def go_stock(page, wait=1300):
    page.evaluate("() => App.go('stock','raw')")
    page.wait_for_timeout(wait)


def btn(page):
    return page.evaluate("""() => { const b = document.querySelector('#page .sortbtn'); if (!b) return null;
        return { t: b.innerText.replace(/\\s+/g, ' ').trim(), aria: b.getAttribute('aria-label') || '' }; }""")


def rows(page):
    return page.evaluate("""() => [...document.querySelectorAll('#page .ilist .it')].map(b => ({
        n: ((b.querySelector('.nm b') || {}).innerText || '').trim(),
        q: ((b.querySelector('.kg b') || {}).innerText || '').trim() }))""")


def sheet(page):
    return page.evaluate("""() => { const s = document.querySelector('.sheet'); if (!s) return null;
        return { title: (s.querySelector('h3') || {}).innerText || '',
                 sub: (s.querySelector('.s-sub') || {}).innerText || '',
                 hint: (s.querySelector('.msort-hint') || {}).innerText || '',
                 rows: [...s.querySelectorAll('.msort-row')].map(r => ({
                    k: r.getAttribute('data-ms'), nm: (r.querySelector('.msort-nm') || {}).innerText || '',
                    dir: (r.querySelector('.msort-dir') || {}).innerText.replace(/\\s+/g, ' ').trim(),
                    on: r.classList.contains('on'), ck: !!r.querySelector('.msort-ck svg') })) }; }""")


def open_sort(page):
    page.click('#page .sortbtn')
    page.wait_for_timeout(700)


def pick(page, key):
    page.click('.sheet .msort-row[data-ms="%s"]' % key)
    page.wait_for_timeout(900)


def kgnum(s):
    try:
        return float(str(s).replace(',', ''))
    except Exception:
        return None


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        try:
            print('== 실서버', URL)

            # ---------------------------------------------------------------- 폰 390
            m = new_page(b, 390, 844, mobile=True)
            links = m.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet]')].map(e => e.getAttribute('href'))")
            js = m.evaluate("() => [...document.querySelectorAll('script[src]')].map(e => e.getAttribute('src'))")
            bad = [u for u in links + js if 'fonts.googleapis.com' not in u and TOKEN not in u]
            check(not bad, '로컬 css·js 전부 ?v=' + TOKEN, bad[:3])

            go_stock(m, 1600)
            bt = btn(m)
            check(bt is not None, '폰 정렬 버튼 있음', bt)
            check(bt and bt['t'].startswith('중량순') and '↓' in bt['t'], '폰 라벨 `중량순 ↓`', bt['t'] if bt else '')
            first = rows(m)
            check(len(first) > 10, '폰 재고 줄 그려짐', len(first))
            check(first and first[0]['n'] == '로인립' and first[0]['q'].startswith('2,901.54'),
                  '중량 내림 첫 줄 = 로인립 2,901.54kg', first[:2])
            check(over(m) == 0, '390 재고 넘침 0', over(m))

            open_sort(m)
            s = sheet(m)
            check(s is not None, '정렬 바텀시트 열림', '')
            if s:
                check(s['title'] == '정렬 기준' and s['sub'] == '중량순 ↓', '시트 제목·sub `정렬 기준` `중량순 ↓`', (s['title'], s['sub']))
                check([r['nm'] for r in s['rows']] == ['중량순', '이름순', '소비기한순', '최근입고순'], '4가지 기준', [r['nm'] for r in s['rows']])
                check(s['rows'][0]['on'] and s['rows'][0]['ck'] and s['rows'][0]['dir'] == '↓ 많은 순',
                      '지금 기준 체크 + `↓ 많은 순`', s['rows'][0])
                check([r['dir'] for r in s['rows']] == ['↓ 많은 순', '↑ 가나다순', '↑ 임박한 순', '↓ 최신순'],
                      '네 기준 기본 방향', [r['dir'] for r in s['rows']])
                check('다시 누르면' in s['hint'], '안내문 있음', s['hint'])
            h = m.evaluate("() => { const s = document.querySelector('.sheet'); const r = s.getBoundingClientRect(); return Math.round(r.width); }")
            check(h == 390, '폰 시트 가로 꽉(390)', h)
            check(over(m) == 0, '390 시트 넘침 0', over(m))
            shot(m, 'm_01_정렬시트')

            pick(m, 'q')                       # 같은 항목 다시 → 반전
            check(sheet(m) is None, '고르면 시트 닫힘', '')
            asc = rows(m)
            check(asc and asc[0]['n'] != '로인립', '반전 — 첫 줄이 로인립에서 바뀜', asc[:2])
            vals = [kgnum(x['q']) for x in asc]
            vals = [v for v in vals if v is not None]
            check(vals and vals[0] == min(vals), '오름차순 — 첫 줄이 최소 중량', (asc[0] if asc else '', min(vals) if vals else ''))
            bt = btn(m)
            check(bt and bt['t'].startswith('중량순') and '↑' in bt['t'], '라벨 `중량순 ↑`', bt['t'] if bt else '')
            check(over(m) == 0, '390 반전 뒤 넘침 0', over(m))
            shot(m, 'm_02_정렬반전')

            open_sort(m)
            s = sheet(m)
            check(s and s['rows'][0]['dir'] == '↑ 적은 순' and s['sub'] == '중량순 ↑', '시트가 현재 방향 `↑ 적은 순`', s['rows'][0] if s else '')
            pick(m, 'n')                       # 이름순
            nm = rows(m)
            names = [x['n'] for x in nm]
            ko = m.evaluate("(a) => a.slice().sort((x, y) => x.localeCompare(y, 'ko'))", names)
            check(names == ko, '이름순 — 가나다 정렬', names[:4])
            bt = btn(m)
            check(bt and bt['t'].startswith('이름순') and '↑' in bt['t'], '라벨 `이름순 ↑`', bt['t'] if bt else '')
            open_sort(m)
            check(sheet(m) and sheet(m)['rows'][1]['on'] and sheet(m)['rows'][1]['ck'], '이름순 줄에 체크', sheet(m)['rows'][1] if sheet(m) else '')
            pick(m, 'n')
            rev = [x['n'] for x in rows(m)]
            check(rev == list(reversed(ko)), '이름순 다시 → 역순', rev[:4])

            # 닫기 세 가지
            open_sort(m)
            m.click('.sheet .sheet-x')
            m.wait_for_timeout(600)
            check(sheet(m) is None, '× 로 닫힘', '')
            open_sort(m)
            m.mouse.click(195, 55)
            m.wait_for_timeout(600)
            check(sheet(m) is None, '바깥 탭으로 닫힘', '')
            open_sort(m)
            hd = m.query_selector('.sheet .sheet-h')
            r = hd.bounding_box()
            x, y = r['x'] + r['width'] / 2, r['y'] + 14
            m.mouse.move(x, y)
            m.mouse.down()
            for k in range(1, 9):
                m.mouse.move(x, y + k * 22)
                m.wait_for_timeout(30)
            m.mouse.up()
            m.wait_for_timeout(900)
            check(sheet(m) is None, '손잡이 끌어내려 닫힘', '')
            check([x['n'] for x in rows(m)] == rev, '닫기만으로는 정렬 그대로', [x['n'] for x in rows(m)][:2])

            m.set_viewport_size({'width': 360, 'height': 780})
            m.wait_for_timeout(700)
            go_stock(m, 1000)
            check(over(m) == 0, '360 재고 넘침 0', over(m))
            open_sort(m)
            check(over(m) == 0, '360 시트 넘침 0', over(m))
            m.keyboard.press('Escape')
            m.wait_for_timeout(500)
            m.close()

            # ---------------------------------------------------------------- PC 1440
            pc = new_page(b, 1440, 900)
            go_stock(pc, 1400)
            pbt = btn(pc)
            check(pbt is not None and '⌄' not in pbt['t'], 'PC 정렬 버튼 그대로(모바일 변경이 PC 를 안 건드림)', pbt)
            check(over(pc) == 0, '1440 재고 넘침 0', over(pc))
            open_sort(pc)
            check(sheet(pc) is not None, 'PC 시트 열림(가운데 창)', '')
            check(over(pc) == 0, '1440 시트 넘침 0', over(pc))
            shot(pc, 'pc_01_정렬시트')
            pc.keyboard.press('Escape')
            pc.wait_for_timeout(500)
            pc.evaluate("() => App.go('history')")
            pc.wait_for_timeout(1300)
            check(over(pc) == 0, '1440 입출고 넘침 0', over(pc))
            body = pc.evaluate("() => document.body.innerText")
            check('줄돈' not in body and '받을돈' not in body, '금지어 줄돈·받을돈 0', '')
            pc.set_viewport_size({'width': 1280, 'height': 800})
            pc.wait_for_timeout(800)
            go_stock(pc, 1000)
            check(over(pc) == 0, '1280 재고 넘침 0', over(pc))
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
