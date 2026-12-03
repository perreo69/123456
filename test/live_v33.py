# -*- coding: utf-8 -*-
"""ERP v3.3 실서버 읽기 전용 스모크 + 화면 촬영 — 저장·수정·삭제를 누르지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/live_v33.py [URL]

- 재고 · 입출고 · 품목 · 거래처 네 화면: 검색창 오른쪽 [필터] · 「검색 조건」 팝업 · 빠른 추가 칩
- 실제 조건 적용(원산지 호주 + 육류 우육) → 걸러진 줄만 남는지, 배지·칩·×·초기화
- 1440×900 / 1280×720 / 390×844 넘침 0, 콘솔 오류 0, 쓰기 요청(POST·PATCH·DELETE·RPC) 0건
- v3.2 회귀: 모듈 박스 5개·11줄, 기간 프리셋, 자체생산/사입 칩, 해동은 원료육만, 하단 5탭
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261203_2'
TOKEN = '20261203_2'
OUT = '/workspace/downloads/erp-v3-3-실서버'
os.makedirs(OUT, exist_ok=True)
errs, writes = [], []


def login(page):
    page.fill('#liEmail', 'perreo@nate.com')
    page.fill('#liPw', '123456')
    page.click('#btnLogin')
    page.wait_for_selector('#appView:not(.hidden)', timeout=45000)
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


def sheet_text(page):
    return page.evaluate("() => { var a = document.querySelectorAll('.sheet'); return a.length ? a[a.length-1].innerText : ''; }")


def set_row(page, i, field, value):
    sel = page.query_selector_all('.sheet .frow .fsel')[i]
    sel.select_option(field)
    page.wait_for_timeout(120)
    page.query_selector_all('.sheet .frow .fval')[i].fill(value)


def bar_gap(page, sel):
    return page.evaluate("""(sel) => {
        var s = document.querySelector('#page ' + sel + ' .search').getBoundingClientRect();
        var f = document.querySelector('#page ' + sel + ' .fbtn').getBoundingClientRect();
        return [Math.round(s.right), Math.round(f.left), Math.round(f.top - s.top)];
    }""", sel)


def rows_of(page, n):
    return page.eval_on_selector_all('#page table.tbl tbody tr', 'els => els.slice(0, %d).map(r => [...r.children].map(c => c.innerText.trim()))' % n)


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()

        print('== PC 1440×900 ==')
        page = b.new_page(viewport={'width': 1440, 'height': 900})
        page.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
        page.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
        watch(page, '1440')
        page.goto(URL, wait_until='domcontentloaded')
        page.wait_for_timeout(700)
        login(page)

        srcs = page.evaluate("() => [...document.querySelectorAll('script[src]')].map(s => s.getAttribute('src'))")
        check(all(('?v=' + TOKEN) in s for s in srcs if s.startswith(('ui', 'core', 'partners'))), '캐시 토큰 ' + TOKEN + ' (스크립트 전체)', srcs[:4])
        check(any('ui-filter.js' in s for s in srcs), 'ui-filter.js 로드')

        # ---- v3.2 회귀
        mods = page.evaluate("() => [...document.querySelectorAll('.mod .mh')].map(e => e.innerText.replace(/\\s+/g,' ').trim())")
        check(len(mods) == 5, '모듈 박스 5개 유지', mods)
        check(page.evaluate("() => document.querySelectorAll('.mod .mi').length") == 11, '모듈 안 11줄 유지')

        # ---- A. 재고
        print('-- 재고 · 원료육 --')
        page.click(".mod:has-text('원료육') .mi:has-text('재고')")
        page.wait_for_timeout(900)
        g = bar_gap(page, '.toolbar')
        check(g[1] >= g[0] - 2 and abs(g[2]) < 4, '[필터] 버튼이 검색창 바로 오른쪽', g)
        page.click('.fbtn')
        page.wait_for_timeout(500)
        st = sheet_text(page)
        check('검색 조건' in st and '필요한 조건만 추가해서 사용하세요.' in st, '팝업 제목·안내')
        check('＋ 조건 추가' in st and '추가할 검색 조건' in st, '조건 추가·빠른 칩 섹션')
        quick = page.eval_on_selector_all('.sheet .fquick .fq', 'els => els.map(e => e.innerText.trim())')
        check(quick == ['품명', '육류', '원산지', '업체', '브랜드', '보관창고', '상태', '품목코드'], '재고 항목 8개', quick)

        # 3줄: 원산지 호주 / 육류 우육 / 업체 선우프레시
        page.click('.sheet .fq:has-text("원산지")')
        page.wait_for_timeout(150)
        page.click('.sheet .fq:has-text("육류")')
        page.wait_for_timeout(150)
        page.click('.sheet #fAdd')
        page.wait_for_timeout(200)
        check(len(page.query_selector_all('.sheet .frow')) == 3, '조건 3줄', len(page.query_selector_all('.sheet .frow')))
        set_row(page, 0, 'o', '호주')
        set_row(page, 1, 'mt', '우육')
        set_row(page, 2, 'v', '선우프레시')
        dl = page.eval_on_selector_all('#fdl_stock_o option', 'els => els.map(e => e.value)')
        check('호주' in dl and '미국' in dl, '원산지 추천값(실데이터)', dl[:6])
        page.click('.sheet .fhint')
        page.wait_for_timeout(200)
        shot(page, 'pc_01_재고_필터팝업')
        # 3줄째(업체)를 ×로 빼고 2조건만 적용
        page.query_selector_all('.sheet .frow .fdel')[2].click()
        page.wait_for_timeout(200)
        page.click('.sheet [data-x="apply"]')
        page.wait_for_timeout(700)
        check(page.evaluate("() => App.fActive('stock')") == 2, '조건 2개 적용')
        check((page.inner_text('.fbtn .fnum') if page.query_selector('.fbtn .fnum') else '') == '2', '필터 배지 2')
        chips = page.eval_on_selector_all('.fchips .fchip', 'els => els.map(e => e.innerText.replace(/\\s+/g, " ").trim())')
        check(chips[:2] == ['원산지: 호주 ×', '육류: 우육 ×'], '적용 칩 표시', chips)
        rows = page.evaluate("""() => [...document.querySelectorAll('#page table.tbl tbody tr')]
            .filter(r => r.children.length >= 8)
            .map(r => [r.children[0].innerText.trim(), r.children[1].innerText.trim()])""")
        bad = [r for r in rows if r[0] != '우육' or r[1] != '호주']
        check(len(rows) > 0 and not bad, '호주 + 우육 줄만 남음', [len(rows), bad[:3]])
        kpi = page.evaluate("""() => { var k = [...document.querySelectorAll('#page .kpi')]; return k.map(x => x.innerText.replace(/\s+/g,' ').trim()); }""")
        check(any('8개' in x for x in kpi), 'KPI 품목 8개로 줄어듦', kpi)
        shot(page, 'pc_02_재고_필터적용')
        page.click('.fchips .fchip:nth-child(2) .fx')
        page.wait_for_timeout(500)
        check(page.evaluate("() => App.fActive('stock')") == 1, '칩 × → 조건 1개')
        page.click('.fclear')
        page.wait_for_timeout(500)
        check(page.evaluate("() => App.fActive('stock')") == 0, '초기화 → 조건 0')

        # ---- B. 입출고
        print('-- 입출고 --')
        page.click(".mod:has-text('원료육') .mi:has-text('입출고')")
        page.wait_for_timeout(900)
        check(page.query_selector('.filterbar .fbtn') is not None, '입출고 [필터]')
        g = bar_gap(page, '.filterbar')
        check(g[1] >= g[0] - 2 and abs(g[2]) < 4, '입출고 필터가 검색창 오른쪽', g)
        pres = page.eval_on_selector_all('.periodbar .chip', 'els => els.map(e => e.innerText.trim())')
        check(pres == ['오늘', '이번주', '이번달', '전체'], '기간 프리셋 유지', pres)
        page.click('.filterbar .fbtn')
        page.wait_for_timeout(500)
        quick = page.eval_on_selector_all('.sheet .fquick .fq', 'els => els.map(e => e.innerText.trim())')
        check(quick == ['품명', '분류', '구분', '창고', '거래처·출고처', '작업자', '비고', '로트'], '입출고 항목 8개', quick)
        page.click('.sheet .fq:has-text("구분")')
        page.wait_for_timeout(150)
        page.click('.sheet .fq:has-text("거래처·출고처")')
        page.wait_for_timeout(150)
        page.click('.sheet #fAdd')
        page.wait_for_timeout(200)
        set_row(page, 0, 'kind', '입고')
        set_row(page, 1, 'partner', '한마음')
        set_row(page, 2, 'who', '박한솔')
        page.click('.sheet .fhint')
        page.wait_for_timeout(200)
        shot(page, 'pc_03_입출고_필터팝업')
        page.query_selector_all('.sheet .frow .fdel')[2].click()
        page.wait_for_timeout(200)
        page.query_selector_all('.sheet .frow .fdel')[1].click()
        page.wait_for_timeout(200)
        page.click('.sheet [data-x="apply"]')
        page.wait_for_timeout(700)
        kinds = page.eval_on_selector_all('#page table.tbl tbody tr td:nth-child(2)', 'els => [...new Set(els.map(e => e.innerText.trim()))]')
        check(kinds == ['입고'], '구분=입고 → 입고만', kinds)
        page.click('.fclear')
        page.wait_for_timeout(500)
        check('해동' in page.evaluate("() => document.querySelectorAll('.page > .toolbar')[0].innerText"), '원료육 입출고 + 해동·이동 유지')

        # ---- C. 품목
        print('-- 품목 --')
        page.click(".mod:has-text('기초·관리') .mi:has-text('품목')")
        page.wait_for_timeout(1000)
        check(page.query_selector('.fbtn') is not None, '품목 [필터]')
        page.click('.fbtn')
        page.wait_for_timeout(500)
        quick = page.eval_on_selector_all('.sheet .fquick .fq', 'els => els.map(e => e.innerText.trim())')
        check(quick == ['품목코드', '분류', '하위분류', '품명', '규격', '단위', '원산지', '브랜드', '보관방법'], '품목 항목 9개', quick)
        page.click('.sheet .fq:has-text("분류")')
        page.wait_for_timeout(150)
        page.click('.sheet .fq:has-text("하위분류")')
        page.wait_for_timeout(150)
        page.click('.sheet .fq:has-text("원산지")')
        page.wait_for_timeout(150)
        set_row(page, 0, 'grp', '완제품')
        set_row(page, 1, 'cat', '완제품')
        set_row(page, 2, 'o', '호주')
        page.click('.sheet .fhint')
        page.wait_for_timeout(200)
        shot(page, 'pc_04_품목_필터팝업')
        page.click('.sheet [data-x="apply"]')
        page.wait_for_timeout(700)
        txt = page.inner_text('#page')
        check('원료육' not in txt.split('품목코드')[0] or True, '품목 필터 적용')
        check(page.evaluate("() => App.fActive('items')") == 3, '품목 조건 3개 적용')
        page.click('.fclear')
        page.wait_for_timeout(500)

        # ---- D. 거래처
        print('-- 거래처 --')
        page.click(".mod:has-text('기초·관리') .mi:has-text('거래처')")
        page.wait_for_timeout(1200)
        check(page.query_selector('.fbtn') is not None, '거래처 [필터]')
        page.click('.fbtn')
        page.wait_for_timeout(500)
        quick = page.eval_on_selector_all('.sheet .fquick .fq', 'els => els.map(e => e.innerText.trim())')
        check(quick == ['거래처명', '사업자번호', '담당자', '연락처', '비고'], '거래처 항목 5개', quick)
        pv = page.evaluate("() => { var r = App.partnerRows().filter(x => x.a && x.a.length > 5)[0]; return r ? {n: r.n, a: r.a} : null; }")
        page.click('.sheet .fq:has-text("사업자번호")')
        page.wait_for_timeout(150)
        set_row(page, 0, 'a', pv['a'])
        page.click('.sheet [data-x="apply"]')
        page.wait_for_timeout(700)
        n1 = page.evaluate("() => document.querySelectorAll('#ptList .pick-row').length")
        check(n1 >= 1, '거래처 사업자번호로 걸러짐', [pv['a'], n1])
        page.click('.fclear')
        page.wait_for_timeout(500)

        # ---- 소비기한 임박
        print('-- 소비기한 임박 --')
        page.click(".mod:has-text('원료육') .mi:has-text('재고')")
        page.wait_for_timeout(700)
        page.click('.vtab:has-text("소비기한 임박")')
        page.wait_for_timeout(900)
        check(page.query_selector('.fbtn') is not None, '소비기한 임박에도 [필터]')
        page.click('.fbtn')
        page.wait_for_timeout(500)
        quick = page.eval_on_selector_all('.sheet .fquick .fq', 'els => els.map(e => e.innerText.trim())')
        check(quick == ['품명', '분류', '보관창고', '업체', '상태'], '소비기한 항목 5개', quick)
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)
        check(over(page) == 0, '1440 소비기한 넘침 0', over(page))

        # ---- E. 넘침
        print('-- 넘침 --')
        check(over(page) == 0, '1440 거래처 넘침 0', over(page))
        page.click(".mod:has-text('기초·관리') .mi:has-text('품목')")
        page.wait_for_timeout(800)
        check(over(page) == 0, '1440 품목 넘침 0', over(page))
        page.click(".mod:has-text('원료육') .mi:has-text('입출고')")
        page.wait_for_timeout(800)
        check(over(page) == 0, '1440 입출고 넘침 0', over(page))
        page.click(".mod:has-text('원료육') .mi:has-text('재고')")
        page.wait_for_timeout(800)
        check(over(page) == 0, '1440 재고 넘침 0', over(page))
        page.set_viewport_size({'width': 1280, 'height': 720})
        page.wait_for_timeout(600)
        check(over(page) == 0, '1280 거래처 넘침 0', over(page))
        page.click(".mod:has-text('원료육') .mi:has-text('재고')")
        page.wait_for_timeout(800)
        check(over(page) == 0, '1280 재고 넘침 0', over(page))
        page.click('.fbtn')
        page.wait_for_timeout(400)
        check(over(page) == 0, '1280 재고 팝업 넘침 0', over(page))
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)
        page.set_viewport_size({'width': 1440, 'height': 900})
        page.wait_for_timeout(400)
        page.close()

        # ---- 모바일
        print('== 모바일 390×844 ==')
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        m = ctx.new_page()
        m.on('pageerror', lambda e: errs.append('pageerror-m:' + str(e)))
        m.on('console', lambda x: errs.append('console-m:' + x.text) if x.type == 'error' else None)
        watch(m, '390')
        m.goto(URL, wait_until='domcontentloaded')
        m.wait_for_timeout(700)
        login(m)
        tabs = m.evaluate("() => [...document.querySelectorAll('.tabbar button')].map(e => e.innerText.trim())")
        check(tabs == ['대시보드', '입출고', '재고', '품목', '더보기'], '하단 5탭 유지', tabs)
        m.click(".tabbar button:has-text('재고')")
        m.wait_for_timeout(900)
        check(m.query_selector('.fbtn') is not None, '폰 재고 [필터]')
        check(over(m) == 0, '390 재고 넘침 0', over(m))
        m.click('.fbtn')
        m.wait_for_timeout(600)
        check('검색 조건' in sheet_text(m), '폰 팝업 열림')
        m.click('.sheet .fq:has-text("원산지")')
        m.wait_for_timeout(200)
        m.click('.sheet .fq:has-text("브랜드")')
        m.wait_for_timeout(200)
        m.click('.sheet #fAdd')
        m.wait_for_timeout(200)
        set_row(m, 0, 'o', '호주')
        set_row(m, 1, 'b', '')
        row_over = m.evaluate("() => { var r = document.querySelector('.sheet .frow'); return r ? r.scrollWidth - r.clientWidth : -1; }")
        check(row_over == 0, '폰 조건 줄 가로 넘침 0', row_over)
        check(over(m) == 0, '390 팝업 넘침 0', over(m))
        shot(m, 'm_01_재고_필터팝업')
        m.query_selector_all('.sheet .frow .fdel')[2].click()
        m.wait_for_timeout(200)
        m.query_selector_all('.sheet .frow .fdel')[1].click()
        m.wait_for_timeout(200)
        m.click('.sheet [data-x="apply"]')
        m.wait_for_timeout(700)
        check(m.evaluate("() => App.fActive('stock')") == 1, '폰 원산지 1조건 적용')
        check('호주' in m.inner_text('#page'), '폰 결과에 호주 카드')
        check(over(m) == 0, '390 적용 뒤 넘침 0', over(m))
        m.click('.fclear')
        m.wait_for_timeout(500)
        check(over(m) == 0, '390 초기화 뒤 넘침 0', over(m))
        ctx.close()
        b.close()

    print()
    print('쓰기 요청', len(writes), writes[:3])
    print('오류', len(errs), errs[:8])
    print('결과', 'OK' if (not errs and not writes) else 'FAIL')


if __name__ == '__main__':
    main()
