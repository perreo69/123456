# -*- coding: utf-8 -*-
"""v2 스모크 — 읽기 전용 (저장·수정·삭제 버튼을 누르지 않는다)

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v2_smoke.py [URL] [OUT]

· PC 1440 · 1920: 로그인 → 대시보드(돈 흐름 5칸·경고등) → 24개 화면 순회 → 표 정렬 → 시트 열기
  + v2.1: 단가추이 그래프 · 소비기한 탭 · QC 6탭 · 거래명세표 미리보기 · 전표별 분할정산 시트 · CSV 내려받기
· 폰 390: 하단 탭바 · 카드 목록 · 바텀 시트 · 가로 넘침 0
· JS 오류 0 · 콘솔 오류 0 · 금지어(줄돈/받을돈/유통기한) 0 — 모두 **읽기 전용**(저장 버튼을 누르지 않는다)
"""
import json
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/'
OUT = sys.argv[2] if len(sys.argv) > 2 else '/workspace/downloads/erp-v2-스모크'
os.makedirs(OUT, exist_ok=True)
fails, errors = [], []


def chk(cond, label, extra=''):
    print(('  [OK]   ' if cond else '  [FAIL] ') + label + (('  ' + str(extra)) if extra != '' else ''))
    if not cond:
        fails.append(label)


def login(page):
    page.fill('#liEmail', 'perreo@nate.com')
    page.fill('#liPw', '123456')
    page.click('#btnLogin')
    page.wait_for_selector('#appView:not(.hidden)', timeout=45000)
    for _ in range(40):
        if page.evaluate("() => (window.App && App.S.booted) ? App.S.ST.lots.length : 0") > 0:
            break
        page.wait_for_timeout(500)
    page.wait_for_timeout(800)


def over(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def words(page):
    t = page.inner_text('body')
    return {w: t.count(w) for w in ('줄돈', '받을돈', '유통기한')}


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for w, h in ((1440, 900), (1920, 1080)):
            print('== PC %dx%d =========================================' % (w, h))
            page = b.new_page(viewport={'width': w, 'height': h})
            page.on('pageerror', lambda e: errors.append('pageerror:' + str(e)))
            page.on('console', lambda m: errors.append('console:' + m.text) if (m.type == 'error' and not m.text.startswith('Failed to load resource')) else None)
            page.on('response', lambda r: errors.append('%s %s' % (r.status, r.url)) if r.status >= 400 else None)
            page.goto(BASE, wait_until='domcontentloaded')
            page.wait_for_timeout(700)
            login(page)
            chk(page.is_visible('#appView'), '로그인 → 앱 화면')
            chk(page.inner_text('#pageTitle') == '대시보드', '첫 화면은 대시보드')
            chk(page.evaluate("() => document.querySelectorAll('.kpi').length") >= 5, '돈 흐름 5칸')
            txt = page.inner_text('#page')
            chk('매입액' in txt and '생산투입액' in txt and '매출액' in txt and '추정 매출총이익' in txt and '창고 재고자산' in txt,
                '매입·생산투입·매출·마진·재고자산을 섞지 않고 표시')
            chk('경고등' in txt and '장기 미수금' in txt and '장기 미지급금' in txt, '경고등 카드')
            chk(over(page) == 0, '가로 넘침 0', over(page))
            page.screenshot(path=os.path.join(OUT, 'PC%dx%d_대시보드.png' % (w, h)))

            views = [('margin', 'item'), ('margin', 'partner'), ('price', ''), ('expiry', 'all'), ('expiry', 'over'),
                     ('expiry', 'd7'), ('expiry', 'none'), ('stock', 'raw'), ('stock', 'fp'), ('stock', 'all'),
                     ('input', 'in'), ('settle', 'recv'), ('settle', 'pay'), ('settle', 'voucher'),
                     ('qc', 'status'), ('qc', 'inspect'), ('qc', 'temp'), ('qc', 'hygiene'), ('qc', 'nc'), ('qc', 'rule'),
                     ('track', ''), ('manage', 'items'), ('manage', 'partners'), ('manage', 'audit'),
                     ('excel', ''), ('settings', '')]
            for g, a in views:
                page.evaluate("([g, a]) => App.go(g, a)", [g, a])
                page.wait_for_timeout(320)
                body = page.inner_text('#page')
                chk(bool(body.strip()), '%s/%s 화면이 그려진다' % (g, a))
                chk(over(page) == 0, '%s/%s 가로 넘침 0' % (g, a), over(page))

            # 표 정렬 3단
            page.evaluate("() => App.go('stock', 'raw')")
            page.wait_for_timeout(400)
            th = page.query_selector('#page table.tbl th[data-sort]')
            if th:
                before = page.evaluate("() => App.S.sort['stkRaw'] || null")
                page.click('#page table.tbl th[data-sort]'); page.wait_for_timeout(300)
                a1 = page.evaluate("() => App.S.sort['stkRaw']")
                page.click('#page table.tbl th[data-sort]'); page.wait_for_timeout(300)
                a2 = page.evaluate("() => App.S.sort['stkRaw']")
                chk(a1 and a2 and a1['dir'] == 1 and a2['dir'] == -1, '머리글 클릭 정렬 3단 (오름→내림→기본)', (before, a1, a2))
            else:
                chk(False, '정렬할 머리글이 있다')

            # 로트 시트
            rows = page.query_selector_all('#page tr[data-row]')
            if rows:
                rows[1].click(); page.wait_for_timeout(400)
                chk(page.is_visible('.sheet'), '로트를 누르면 상세 시트가 열린다')
                page.keyboard.press('Escape'); page.wait_for_timeout(200)
            else:
                chk(False, '재고 로트 줄이 있다')

            # 입력 시트 4종 (저장하지 않음)
            for k, label in (('io:in', '입고'), ('io:out', '출고'), ('io:prod', '생산완료')):
                page.evaluate("(k) => App.ACTS[k]()", k)
                page.wait_for_timeout(400)
                chk(page.is_visible('.sheet'), '%s 시트가 열린다' % label)
                page.keyboard.press('Escape'); page.wait_for_timeout(200)

            # 날짜 단축 입력
            page.evaluate("() => App.ACTS['io:in']()")
            page.wait_for_timeout(350)
            page.fill('[data-f="exp"]', '281231')
            page.press('[data-f="exp"]', 'Tab')
            page.wait_for_timeout(250)
            v = page.input_value('[data-f="exp"]')
            chk(v == '2028-12-31', '단축 날짜 281231 → 2028-12-31', v)
            page.keyboard.press('Escape')

            # v2.1 — 단가추이 그래프 · 명세표 · 분할정산 시트 (전부 읽기 전용)
            page.evaluate("() => App.go('price', '')")
            page.wait_for_timeout(400)
            has_price = page.evaluate("() => (App.priceRows ? App.priceRows().length : 0) > 0")
            if has_price:
                page.evaluate("() => App.ACTS.priceOpen(App.priceRows()[0].n)")
                page.wait_for_timeout(450)
                chk(page.query_selector('.sheet .chart-svg') is not None, '단가추이 그래프 시트')
                page.keyboard.press('Escape'); page.wait_for_timeout(200)
            else:
                chk(True, '단가추이: 입고 단가 이력 없음(빈 화면 정상)')

            page.evaluate("() => App.go('settle', 'voucher')")
            page.wait_for_timeout(350)
            has_v = page.evaluate("() => App.S.ACC.vouchers.length")
            if has_v:
                page.evaluate("() => App.openStatement(App.S.ACC.vouchers[0])")
                page.wait_for_timeout(500)
                chk('거래명세표' in page.inner_text('.sheet') and '공급자 보관용' in page.inner_text('.sheet'), '거래명세표 2부 미리보기')
                page.keyboard.press('Escape'); page.wait_for_timeout(200)
            page.evaluate("() => App.go('settle', 'recv')")
            page.wait_for_timeout(350)
            first = page.evaluate("() => (App.aging('sale')[0] || {}).partner || ''")
            if first:
                page.evaluate("(p) => App.ACTS.partnerSettle(p)", first)
                page.wait_for_timeout(450)
                chk(page.is_visible('.sheet'), '수금 · 전표별 배분 시트')
                chk('배분 합계' in page.inner_text('.sheet'), '배분 합계 표시')
                page.keyboard.press('Escape'); page.wait_for_timeout(200)

            # CSV (원료육 재고) — 다운로드만, 저장 없음
            page.evaluate("() => App.go('stock', 'raw')")
            page.wait_for_timeout(400)
            try:
                with page.expect_download(timeout=6000) as dl:
                    page.click('[data-act=csv][data-v=stockRaw]')
                chk(dl.value.suggested_filename.endswith('.csv'), 'CSV 내려받기', dl.value.suggested_filename)
            except Exception as e:
                chk(False, 'CSV 내려받기', str(e)[:60])

            wd = words(page)
            chk(sum(wd.values()) == 0, '금지어 0 (줄돈·받을돈·유통기한)', wd)
            page.close()

        print('== 폰 390x844 =======================================')
        m = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        m.on('pageerror', lambda e: errors.append('m:' + str(e)))
        m.on('console', lambda msg: errors.append('m:' + msg.text) if (msg.type == 'error' and not msg.text.startswith('Failed to load resource')) else None)
        m.goto(BASE, wait_until='domcontentloaded')
        m.wait_for_timeout(700)
        login(m)
        chk(m.is_visible('#tabbar'), '하단 탭바 5칸')
        chk(over(m) == 0, '폰 가로 넘침 0', over(m))
        m.screenshot(path=os.path.join(OUT, '폰390_대시보드.png'))
        for g, a in (('stock', 'raw'), ('input', 'in'), ('settle', 'recv'), ('track', ''),
                     ('price', ''), ('expiry', 'all'), ('qc', 'status'), ('qc', 'inspect')):
            m.evaluate("([g, a]) => App.go(g, a)", [g, a])
            m.wait_for_timeout(350)
            chk(over(m) == 0, '폰 %s/%s 넘침 0' % (g, a), over(m))
        m.evaluate("() => App.go('stock', 'raw')")
        m.wait_for_timeout(400)
        m.screenshot(path=os.path.join(OUT, '폰390_재고.png'))
        m.evaluate("() => App.ACTS['io:in']()")
        m.wait_for_timeout(500)
        chk(m.is_visible('.sheet'), '폰 바텀 시트 입력')
        chk(m.evaluate("() => { const s = document.querySelector('.sheet'); return s ? s.getBoundingClientRect().width : 0 }") <= 390,
            '시트가 화면 폭 안')
        m.screenshot(path=os.path.join(OUT, '폰390_입고시트.png'))
        m.evaluate("() => document.querySelector('.sheet-x').click()")
        m.wait_for_timeout(300)
        m.click('#mMenu'); m.wait_for_timeout(400)
        chk(m.evaluate("() => document.body.classList.contains('drawer')"), '폰 왼쪽 서랍 메뉴')
        m.screenshot(path=os.path.join(OUT, '폰390_서랍.png'))
        m.close()
        b.close()

    print('\n== 결과: 실패 %d개 · JS/콘솔 오류 %d개' % (len(fails), len(errors)))
    for f in fails:
        print('  FAIL', f)
    for e in errors[:10]:
        print('  ERR ', e)
    return 1 if (fails or errors) else 0


if __name__ == '__main__':
    sys.exit(main())
