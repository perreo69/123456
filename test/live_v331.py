# -*- coding: utf-8 -*-
"""ERP v3.3.1 실서버 읽기 전용 스모크 — 검색 조건 「기본값으로 저장」 (저장·수정·삭제 0건).

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/live_v331.py [URL]

확인:
- 캐시 토큰 20261203_3 (css·js 전부)
- 재고·입출고·품목·거래처·소비기한 팝업 하단 [초기화] [기본값으로 저장] [검색]
- 4개 항목 기본값 저장 → 닫기·재오픈·새로고침 뒤에도 4줄, 적용은 값 있는 줄만
- 0줄 저장 → 재오픈 0줄, 활성 필터가 있으면 그 필터가 먼저
- 값이 실제 데이터에서 뽑히는지(datalist), 팝업 초기화가 저장 기본값으로 되돌리는지
- 1440·390 넘침 0, 콘솔 오류 0, Supabase 쓰기(POST·PATCH·DELETE·RPC) 0건
- 스크린샷 downloads/erp-v3-3-1-실서버/
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261203_3'
TOKEN = '20261203_3'
OUT = '/workspace/downloads/erp-v3-3-1-실서버'
os.makedirs(OUT, exist_ok=True)
errs, writes = [], []


def login(page):
    page.fill('#liEmail', 'perreo@nate.com')
    page.fill('#liPw', '123456')
    page.click('#btnLogin')
    page.wait_for_selector('#appView:not(.hidden)', timeout=45000)
    ready(page)


def ready(page):
    for _ in range(80):
        if page.evaluate("() => (window.App && App.S.booted) ? App.S.ST.lots.length : 0") > 0:
            break
        page.wait_for_timeout(400)
    page.wait_for_timeout(1500)


def shot(page, name):
    path = os.path.join(OUT, name + '.png')
    page.screenshot(path=path)
    print('  캡처', path)


def over(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def check(cond, label, extra=''):
    print(('  [OK]   ' if cond else '  [FAIL] ') + str(label) + (('  ' + str(extra)) if extra != '' else ''))
    if not cond:
        errs.append('FAIL:' + str(label))


def watch(page, tag):
    def on_req(req):
        if 'supabase.co' not in req.url:
            return
        if '/auth/v1/' in req.url:
            return
        if '/rest/v1/rpc/' in req.url or req.method in ('POST', 'PATCH', 'DELETE', 'PUT'):
            writes.append((tag, req.method, req.url.split('supabase.co')[-1][:120]))
    page.on('request', on_req)


def popup_rows(page):
    return page.evaluate("""() => [...document.querySelectorAll('.sheet .frow')].map(r => ({
        f: r.querySelector('.fsel').value, v: r.querySelector('.fval').value }))""")


def toast_text(page):
    return page.evaluate("() => { var t = document.querySelector('#toast'); return t ? t.innerText.trim() : ''; }")


def open_f(page):
    page.click('.fbtn')
    page.wait_for_timeout(500)


def close_sheet(page):
    page.keyboard.press('Escape')
    page.wait_for_timeout(350)


def drop_all_rows(page):
    for _ in range(14):
        dels = page.query_selector_all('.sheet .frow .fdel')
        if not dels:
            break
        dels[0].click()
        page.wait_for_timeout(120)


def set_row(page, i, field, value):
    sel = page.query_selector_all('.sheet .frow .fsel')[i]
    sel.select_option(field)
    page.wait_for_timeout(120)
    page.query_selector_all('.sheet .frow .fval')[i].fill(value)


def footer_btns(page):
    return page.eval_on_selector_all('.sheet .sheet-f .btn', 'els => els.map(e => e.innerText.trim())')


def clear_fdef(page):
    page.evaluate("() => Object.keys(localStorage).filter(k => k.indexOf('mirs.v33.fdef.') === 0).forEach(k => localStorage.removeItem(k))")


def go_stock_raw(page):
    page.click(".mod:has-text('원료육') .mi:has-text('재고')")
    page.wait_for_timeout(900)


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()

        print('== PC 1440×900 ==')
        page = b.new_page(viewport={'width': 1440, 'height': 900})
        page.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
        page.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
        watch(page, '1440')
        page.goto(URL, wait_until='domcontentloaded')
        page.wait_for_timeout(800)
        if page.is_visible('#loginView'):
            login(page)
        else:
            ready(page)

        srcs = page.evaluate("() => [...document.querySelectorAll('script[src]')].map(s => s.getAttribute('src'))")
        check(all(('?v=' + TOKEN) in s for s in srcs if s.startswith(('ui', 'core', 'partners'))), '캐시 토큰 ' + TOKEN + ' (스크립트 전체)', srcs[:3])
        css = page.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet]')].map(l => l.getAttribute('href'))")
        check(all(('?v=' + TOKEN) in x for x in css), '스타일 캐시 토큰 ' + TOKEN, css)
        ver = page.inner_text('.side-foot') if page.query_selector('.side-foot') else ''
        check('v3.3.1' in ver, '왼쪽 아래 버전 v3.3.1', ver.replace('\n', ' '))
        mods = page.evaluate("() => [...document.querySelectorAll('.mod .mh')].map(e => e.innerText.replace(/\\s+/g,' ').trim())")
        check(len(mods) == 5, '모듈 박스 5개 유지(회귀)', mods)
        check(page.evaluate("() => document.querySelectorAll('.mod .mi').length") == 11, '모듈 안 11줄 유지(회귀)')

        clear_fdef(page)
        go_stock_raw(page)
        if page.query_selector('.fclear'):
            page.click('.fclear')
            page.wait_for_timeout(500)

        print('-- 기본값 저장 · 4줄 --')
        open_f(page)
        check(footer_btns(page) == ['초기화', '기본값으로 저장', '검색'], '재고 팝업 하단 버튼 3개', footer_btns(page))
        check(popup_rows(page) == [{'f': '', 'v': ''}], '저장값 없는 화면은 빈 1줄', popup_rows(page))
        for name in ['원산지', '육류', '업체', '브랜드']:
            page.click('.sheet .fq:has-text("%s")' % name)
            page.wait_for_timeout(180)
        check(len(popup_rows(page)) == 4, '조건 4줄 담김', len(popup_rows(page)))
        vo = page.evaluate("() => (App.fValues('stock','o')[0]) || ''")
        vm = page.evaluate("() => (App.fValues('stock','mt')[0]) || ''")
        vv = page.evaluate("() => (App.fValues('stock','v')[0]) || ''")
        set_row(page, 0, 'o', vo)
        set_row(page, 1, 'mt', vm)
        set_row(page, 2, 'v', vv)  # 브랜드는 값 없이 항목만
        dl = page.eval_on_selector_all('#fdl_stock_o option', 'els => els.map(e => e.value)')
        check(vo and vo in dl, '원산지 칸 추천값이 실데이터', [vo, dl[:5]])
        page.click('.sheet [data-x="saveDef"]')
        page.wait_for_timeout(500)
        tt = toast_text(page)
        check('기본 검색 조건을 저장했습니다. (4개)' in tt, '저장 토스트 (4개)', tt)
        shot(page, 'pc_01b_저장토스트')
        page.wait_for_timeout(3400)
        shot(page, 'pc_01_기본값저장_4줄')
        close_sheet(page)
        open_f(page)
        rows = popup_rows(page)
        check(len(rows) == 4 and [r['f'] for r in rows] == ['o', 'mt', 'v', 'b'] and rows[0]['v'] == vo, '닫고 재오픈 → 4줄 유지', rows)
        check(rows[3]['v'] == '', '값 없는 줄은 항목만 선택 상태', rows[3])
        # 팝업 초기화 → 저장 기본값 복원
        page.query_selector_all('.sheet .frow .fval')[0].fill('zzzz')
        page.wait_for_timeout(150)
        page.click('.sheet [data-x="reset"]')
        page.wait_for_timeout(400)
        check(popup_rows(page) == rows, '팝업 초기화 → 저장 기본값 4줄로 복원', popup_rows(page))
        close_sheet(page)

        print('-- 새로고침 뒤 유지 --')
        page.reload(wait_until='domcontentloaded')
        page.wait_for_timeout(1500)
        if page.is_visible('#loginView'):
            login(page)
        else:
            ready(page)
        go_stock_raw(page)
        open_f(page)
        check(len(popup_rows(page)) == 4, '새로고침 뒤에도 4줄', popup_rows(page))
        page.click('.sheet [data-x="apply"]')
        page.wait_for_timeout(800)
        check(page.evaluate("() => App.fActive('stock')") == 3, '저장 기본값으로 검색 → 값 있는 3개 적용')
        chips = page.eval_on_selector_all('.fchips .fchip', 'els => els.map(e => e.innerText.replace(/\\s+/g," ").trim())')
        check(len(chips) == 3, '적용 칩 3개', chips)
        shot(page, 'pc_03_기본값으로_검색적용')

        print('-- 0줄 저장 · 활성 필터 우선 --')
        page.click('.fclear')
        page.wait_for_timeout(500)
        open_f(page)
        check(len(popup_rows(page)) == 4, '필터 지우고 열면 저장 기본값 4줄', len(popup_rows(page)))
        drop_all_rows(page)
        check(popup_rows(page) == [], '모든 줄 × → 0줄', len(popup_rows(page)))
        check(page.evaluate("() => { var e=document.querySelector('#fEmpty'); return e && !e.hidden; }") is True, '0줄 안내 문구')
        page.click('.sheet [data-x="saveDef"]')
        page.wait_for_timeout(500)
        check('(0개)' in toast_text(page), '0줄 저장 토스트', toast_text(page))
        page.wait_for_timeout(3400)
        shot(page, 'pc_02_기본값저장_0줄')
        close_sheet(page)
        open_f(page)
        check(popup_rows(page) == [], '닫고 재오픈 → 0줄 유지', len(popup_rows(page)))
        page.click('.sheet .fq:has-text("원산지")')
        page.wait_for_timeout(250)
        set_row(page, 0, 'o', vo)
        page.click('.sheet [data-x="apply"]')
        page.wait_for_timeout(700)
        check(page.evaluate("() => App.fActive('stock')") == 1, '0줄 기본값에서 1조건 검색')
        open_f(page)
        check(popup_rows(page) == [{'f': 'o', 'v': vo}], '적용 중 필터가 기본값(0줄)보다 먼저', popup_rows(page))
        close_sheet(page)
        page.click('.fclear')
        page.wait_for_timeout(500)

        print('-- 다른 화면도 같은 버튼 --')
        page.click(".mod:has-text('원료육') .mi:has-text('입출고')")
        page.wait_for_timeout(900)
        open_f(page)
        check(footer_btns(page) == ['초기화', '기본값으로 저장', '검색'], '입출고 팝업 하단 버튼 3개', footer_btns(page))
        close_sheet(page)
        page.click(".mod:has-text('기초·관리') .mi:has-text('품목')")
        page.wait_for_timeout(1000)
        open_f(page)
        check(footer_btns(page) == ['초기화', '기본값으로 저장', '검색'], '품목 팝업 하단 버튼 3개', footer_btns(page))
        close_sheet(page)
        page.click(".mod:has-text('기초·관리') .mi:has-text('거래처')")
        page.wait_for_timeout(1200)
        open_f(page)
        check(footer_btns(page) == ['초기화', '기본값으로 저장', '검색'], '거래처 팝업 하단 버튼 3개', footer_btns(page))
        close_sheet(page)
        page.click(".mod:has-text('원료육') .mi:has-text('재고')")
        page.wait_for_timeout(800)
        page.click('.vtab:has-text("소비기한 임박")')
        page.wait_for_timeout(900)
        open_f(page)
        check(footer_btns(page) == ['초기화', '기본값으로 저장', '검색'], '소비기한 임박 팝업 하단 버튼 3개', footer_btns(page))
        check(len(popup_rows(page)) == 1, '소비기한은 저장값 없어 빈 1줄', popup_rows(page))
        close_sheet(page)

        print('-- 넘침 · 오류 · 쓰기 --')
        check(over(page) == 0, '1440 소비기한 넘침 0', over(page))
        page.click('.vtab:has-text("원료육")')
        page.wait_for_timeout(800)
        check(over(page) == 0, '1440 재고 넘침 0', over(page))
        page.set_viewport_size({'width': 1280, 'height': 720})
        page.wait_for_timeout(600)
        check(over(page) == 0, '1280 재고 넘침 0', over(page))
        page.set_viewport_size({'width': 1440, 'height': 900})
        page.wait_for_timeout(500)
        clear_fdef(page)
        page.close()

        # ---------------- 모바일 390
        print('== 모바일 390×844 ==')
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        m = ctx.new_page()
        m.on('pageerror', lambda e: errs.append('pageerror-m:' + str(e)))
        m.on('console', lambda x: errs.append('console-m:' + x.text) if x.type == 'error' else None)
        watch(m, '390')
        m.goto(URL, wait_until='domcontentloaded')
        m.wait_for_timeout(800)
        if m.is_visible('#loginView'):
            login(m)
        else:
            ready(m)
        tabs = m.evaluate("() => [...document.querySelectorAll('.tabbar button')].map(e => e.innerText.trim())")
        check(tabs == ['대시보드', '입출고', '재고', '품목', '더보기'], '하단 5탭 유지(회귀)', tabs)
        m.click(".tabbar button:has-text('재고')")
        m.wait_for_timeout(900)
        clear_fdef(m)
        open_f(m)
        check(footer_btns(m) == ['초기화', '기본값으로 저장', '검색'], '390 팝업 하단 버튼 3개', footer_btns(m))
        geo = m.evaluate("""() => {
            var f = document.querySelector('.sheet .sheet-f');
            var bs = [...f.querySelectorAll('.btn')];
            var r = f.getBoundingClientRect();
            return { over: f.scrollWidth - f.clientWidth,
                     same: bs.every(b => Math.abs(b.getBoundingClientRect().top - bs[0].getBoundingClientRect().top) < 2),
                     inside: bs.every(b => b.getBoundingClientRect().right <= r.right + 0.5 && b.getBoundingClientRect().left >= r.left - 0.5),
                     w: bs.map(b => Math.round(b.getBoundingClientRect().width)),
                     inner: bs.map(b => b.scrollWidth - b.clientWidth) };
        }""")
        check(geo['over'] == 0 and geo['same'] and geo['inside'], '390 버튼 3개 한 줄·넘침 0', geo)
        check(all(x <= 0 for x in geo['inner']), '390 버튼 안 글자 넘침 0', geo['inner'])
        mo = m.evaluate("() => (App.fValues('stock','o')[0]) || ''")
        m.click('.sheet .fq:has-text("원산지")')
        m.wait_for_timeout(250)
        set_row(m, 0, 'o', mo)
        m.click('.sheet .fq:has-text("육류")')
        m.wait_for_timeout(250)
        vm2 = m.evaluate("() => (App.fValues('stock','mt')[0]) || ''")
        set_row(m, 1, 'mt', vm2)
        m.click('.sheet [data-x="saveDef"]')
        m.wait_for_timeout(500)
        check('(2개)' in toast_text(m), '390 저장 토스트 (2개)', toast_text(m))
        check(over(m) == 0, '390 팝업 넘침 0', over(m))
        m.wait_for_timeout(3400)
        shot(m, 'm_01_기본값저장')
        close_sheet(m)
        open_f(m)
        check(popup_rows(m) == [{'f': 'o', 'v': mo}, {'f': 'mt', 'v': vm2}], '390 재오픈 2줄 유지', popup_rows(m))
        drop_all_rows(m)
        m.click('.sheet [data-x="saveDef"]')
        m.wait_for_timeout(500)
        check('(0개)' in toast_text(m), '390 0줄 저장', toast_text(m))
        check(over(m) == 0, '390 0줄 팝업 넘침 0', over(m))
        m.wait_for_timeout(3400)
        shot(m, 'm_02_기본값저장_0줄')
        close_sheet(m)
        open_f(m)
        check(popup_rows(m) == [], '390 재오픈 0줄 유지', len(popup_rows(m)))
        close_sheet(m)
        m.screenshot(path=os.path.join(OUT, 'm_03_재오픈_0줄.png'))
        print('  캡처', os.path.join(OUT, 'm_03_재오픈_0줄.png'))
        clear_fdef(m)
        ctx.close()
        b.close()

    print()
    print('쓰기 요청', len(writes), writes[:3])
    print('오류', len(errs), errs[:8])
    print('결과', 'OK' if (not errs and not writes) else 'FAIL')
    if errs or writes:
        sys.exit(1)


if __name__ == '__main__':
    main()
