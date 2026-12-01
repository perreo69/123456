# -*- coding: utf-8 -*-
"""v2.5 실서버 화면 확인 — 읽기 전용(저장·수정·삭제를 누르지 않는다).

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/live_v25.py [URL]

- 1440: 14줄 사이드바(생산완료 없음) · 대시보드 [오늘 할 일] 2버튼 · 메뉴 편집 14줄 ·
        입력 카드 3개 · 완제품 입고의 [투입 원료육] · 브랜드·원산지는 원료육 전용(완제품 숨김) ·
        LOT 역추적(직접 연결 없으면 3일 후보)
- 390 : 하단 탭 · 원료육/완제품 입고의 브랜드·원산지 표시·숨김 · 투입 원료육 · 역추적
- 쓰기 요청(POST·PATCH·DELETE·RPC 저장)이 한 건이라도 나가면 실패로 기록한다.
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261201_4'
OUT = '/workspace/downloads/erp-v2-5-실서버'
os.makedirs(OUT, exist_ok=True)
errs, writes = [], []


def login(page):
    page.fill('#liEmail', 'perreo@nate.com')
    page.fill('#liPw', '123456')
    page.click('#btnLogin')
    page.wait_for_selector('#appView:not(.hidden)', timeout=45000)
    for _ in range(70):
        if page.evaluate("() => (window.App && App.S.booted) ? App.S.ST.lots.length : 0") > 0:
            break
        page.wait_for_timeout(400)
    for _ in range(30):
        if page.evaluate("() => !!(window.App && App.QC && App.QC.ready)"):
            break
        page.wait_for_timeout(300)
    page.wait_for_timeout(900)


def shot(page, name):
    path = os.path.join(OUT, name + '.png')
    page.screenshot(path=path)
    print('  캡처', path)


def over(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def check(label, cond, extra=''):
    print(('  [OK]   ' if cond else '  [FAIL] ') + label + (('  ' + str(extra)) if extra != '' else ''))
    if not cond:
        errs.append('FAIL:' + label)


def watch(page, tag):
    def on_req(req):
        if 'supabase.co' not in req.url:
            return
        if '/auth/v1/' in req.url:      # 로그인 토큰 교환은 데이터 쓰기가 아니다
            return
        if req.method in ('POST', 'PATCH', 'PUT', 'DELETE'):
            writes.append((tag, req.method, req.url.split('supabase.co')[-1][:80]))
    page.on('request', on_req)


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--no-sandbox'])
        p = b.new_page(viewport={'width': 1440, 'height': 900})
        watch(p, 'pc')
        p.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
        p.on('console', lambda m: errs.append('console:' + m.text)
             if m.type == 'error' and 'Failed to load resource' not in m.text else None)
        p.goto(URL, wait_until='domcontentloaded')
        p.wait_for_timeout(900)
        login(p)

        info = p.evaluate("""() => ({
          lots: App.S.ST.lots.length, logs: App.S.ST.logs.length,
          fpLots: App.S.FP.fpLots.length, fpLogs: App.S.FP.fpLogs.length,
          vouchers: App.S.ACC.vouchers.length,
          nav: [...document.querySelectorAll('.nav .nitem')].map(e => e.innerText.trim().split('\\n')[0]),
          groups: [...document.querySelectorAll('.nav .nlabel')].map(e => e.innerText.trim()),
          navScroll: (() => { const n = document.querySelector('.nav'); return n.scrollHeight - n.clientHeight; })(),
          sideFit: (() => { const s = document.querySelector('.side'); return s.scrollHeight - window.innerHeight; })(),
          ioProd: App.ACTS['io:prod'] === undefined,
          navProd: App.NAVDEF.prod === undefined,
          v25: [...document.querySelectorAll('script[src]')].map(s => s.getAttribute('src')).join(' ')
        })""")
        print('LIVE', {k: info[k] for k in ('lots', 'logs', 'fpLots', 'fpLogs', 'vouchers', 'navScroll', 'sideFit')})
        check('사이드바 14줄', len(info['nav']) == 14, info['nav'])
        check('생산완료 줄 없음', '생산완료' not in info['nav'])
        check('4묶음', info['groups'] == ['재고관리', '품질관리', '회계 · 경영', '기초자료'], info['groups'])
        check('1440 스크롤 0', info['navScroll'] == 0, info['navScroll'])
        check('사이드바 화면 안', info['sideFit'] <= 0, info['sideFit'])
        check('ACT io:prod 제거', info['ioProd'] is True)
        check('메뉴 정의에서 prod 제거', info['navProd'] is True)
        check('캐시 토큰 20261201_4', '20261201_4' in info['v25'], info['v25'][:120])

        # 대시보드
        p.evaluate("() => App.go('dash','')")
        p.wait_for_timeout(900)
        shot(p, '1440_01_대시보드')
        check('대시보드 넘침 0', over(p) == 0, over(p))
        check('오늘 할 일 — 입고 등록', p.query_selector('#page [data-act="newin"]') is not None)
        check('오늘 할 일 — 출고', p.query_selector('#page [data-act="newout"]') is not None)
        check('오늘 할 일 — 생산완료 없음', p.query_selector('#page [data-act="newprod"]') is None)
        check('대시보드에 「생산완료」 0', '생산완료' not in p.inner_text('#page'))

        # 메뉴 편집 (열어 보기만)
        p.click('.side-menu-btn')
        p.wait_for_timeout(800)
        shot(p, '1440_02_메뉴편집_14줄')
        rows = p.eval_on_selector_all('.me-r input[data-me="name"]', 'els => els.map(e => e.getAttribute("data-id"))')
        check('메뉴 편집 14줄 · prod 없음', len(rows) == 14 and 'prod' not in rows, len(rows))
        p.keyboard.press('Escape')
        p.wait_for_timeout(300)

        # 입력 화면 — 카드 3개
        p.evaluate("() => App.go('input','in')")
        p.wait_for_timeout(800)
        cards = p.eval_on_selector_all('#page .io-card', 'els => els.map(e => e.innerText.trim().split("\\n")[0])')
        check('입력 카드 3개', cards == ['입고', '해동 · 이동', '출고'], cards)
        shot(p, '1440_03_입력카드3개')

        # 완제품 입고 — 투입 원료육 · 브랜드·원산지는 원료육 전용 (저장은 누르지 않는다)
        p.evaluate("() => App.ACTS.io('in')")
        p.wait_for_timeout(900)
        check('기본 원료육 — 투입 원료육 숨김', p.eval_on_selector_all('.sheet .thaw-pick', 'e => e.length') == 0)
        check('기본 원료육 — 브랜드·원산지 표시',
              p.eval_on_selector_all('.in-row[data-i="0"] [data-f="brand"], .in-row[data-i="0"] [data-f="origin"]', 'e => e.length') == 2)
        shot(p, '1440_09_원료육입고_브랜드표시')
        p.click('.in-row[data-i="0"] [data-k="kind"][data-v="fg"]')
        p.wait_for_timeout(700)
        check('완제품 — 투입 원료육 영역', p.eval_on_selector_all('.sheet .thaw-pick', 'e => e.length') == 1)
        check('완제품 — 브랜드·원산지 숨김',
              p.eval_on_selector_all('.in-row[data-i="0"] [data-f="brand"], .in-row[data-i="0"] [data-f="origin"]', 'e => e.length') == 0)
        check('완제품 — 브랜드·원산지 묶음 없음',
              p.eval_on_selector_all('.in-row[data-i="0"] [data-mo="brandorigin"]', 'e => e.length') == 0)
        shot(p, '1440_완제품입고_브랜드숨김')
        check('투입 원료육 — 기본 비움', p.eval_on_selector_all('.sheet input[data-th]:checked', 'e => e.length') == 0)
        cand = p.eval_on_selector_all('.sheet .thaw-pick .tp-row', 'els => els.map(e => e.innerText.replace(/\\s+/g, " ").trim())')
        check('최근 해동 후보 표시', len(cand) > 0, cand[:3])
        shot(p, '1440_04_완제품입고_투입원료육')
        p.evaluate("""() => { const r=[...document.querySelectorAll('.sheet .thaw-pick')]; if (r.length) r[0].scrollIntoView({block:'center'}); }""")
        p.wait_for_timeout(400)
        shot(p, '1440_05_투입원료육_확대')
        p.keyboard.press('Escape')
        p.wait_for_timeout(400)

        # LOT 역추적 — 직접 연결이 없는 완제품 로트 하나
        p.evaluate("() => App.go('track','')")
        p.wait_for_timeout(1200)
        shot(p, '1440_06_역추적_목록')
        pick = p.evaluate("""() => {
          const lots = App.S.FP.fpLots || [];
          function minus(d, n) { const t = new Date(d + 'T00:00:00'); t.setDate(t.getDate() - n); return t.toISOString().slice(0, 10); }
          let best = null, bestN = -1, linked = null;
          lots.forEach(l => {
            const tr = App.traceFp(l.id); if (!tr) return;
            const meat = tr.inputs.filter(x => x.kind === 'meat').length;
            if (tr.pr && meat > 0) { if (!linked) linked = l.id; return; }
            const base = (tr.pr && tr.pr.d) || l.inD || '';
            let n = 0;
            if (base) {
              const from = minus(base, 3);
              (App.S.ST.logs || []).forEach(e => { if (e.t === 'thaw' && e.d >= from && e.d <= base) n++; });
            }
            if (n > bestN) { bestN = n; best = { id: l.id, near: n, base: base, qty: l.qty, n: l.n }; }
          });
          return { cand: best, linked: linked, total: lots.length };
        }""")
        print('  역추적 로트', pick)
        if pick['cand']:
            p.evaluate("(id) => App.ACTS.traceOpen('fp:' + id)", pick['cand']['id'])
            p.wait_for_timeout(900)
            txt = p.evaluate("() => { const a=[...document.querySelectorAll('.sheet')]; return a.length ? a[a.length-1].innerText : ''; }")
            check('직접 연결 없는 로트 — 3일 해동 후보 섹션', '입고일 직전 3일 내 해동 내역' in txt, txt[:90].replace('\n', '|'))
            rows = p.eval_on_selector_all('.sheet .tp-row', 'e => e.length')
            print('  후보 줄', rows, '| 3일 창 해동', pick['cand']['near'])
            shot(p, '1440_07_역추적_해동후보')
            p.keyboard.press('Escape')
            p.wait_for_timeout(300)
        else:
            check('직접 연결 없는 완제품 로트 있음', False, 'none')
        if pick['linked']:
            p.evaluate("(id) => App.ACTS.traceOpen('fp:' + id)", pick['linked'])
            p.wait_for_timeout(900)
            shot(p, '1440_08_역추적_연결계보')
            p.keyboard.press('Escape')
            p.wait_for_timeout(300)
        else:
            print('  (운영 데이터에 투입 원료육이 연결된 완제품 로트가 아직 없음 — 화면만 확인)')

        # 폰
        m = b.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        watch(m, 'mobile')
        m.on('pageerror', lambda e: errs.append('m-pageerror:' + str(e)))
        m.on('console', lambda x: errs.append('m-console:' + x.text)
             if x.type == 'error' and 'Failed to load resource' not in x.text else None)
        m.goto(URL, wait_until='domcontentloaded')
        m.wait_for_timeout(800)
        login(m)
        labels = m.eval_on_selector_all('#tabbar button span', 'els => els.map(e => e.innerText.trim())')
        check('폰 하단 탭 5개', labels == ['대시보드', '재고', '입출고', '회계', '더보기'], labels)
        m.evaluate("() => App.go('dash','')")
        m.wait_for_timeout(900)
        shot(m, '390_01_대시보드')
        check('폰 대시보드 넘침 0', over(m) == 0, over(m))
        check('폰 대시보드 — 생산완료 버튼 없음', m.query_selector('#page [data-act="newprod"]') is None)
        m.evaluate("() => App.ACTS.io('in')")
        m.wait_for_timeout(800)
        check('폰 기본 원료육 — 브랜드·원산지 표시',
              m.eval_on_selector_all('.in-row[data-i="0"] [data-f="brand"], .in-row[data-i="0"] [data-f="origin"]', 'e => e.length') == 2)
        check('폰 원료육 입고 넘침 0', over(m) == 0, over(m))
        m.evaluate("""() => { const b=document.querySelector('.in-row[data-i=\"0\"] [data-f=\"brand\"]'); if (b) b.scrollIntoView({block:'center'}); }""")
        m.wait_for_timeout(400)
        shot(m, '390_04_원료육입고_브랜드표시')
        m.click('.in-row[data-i="0"] [data-k="kind"][data-v="fg"]')
        m.wait_for_timeout(700)
        check('폰 완제품 입고 — 투입 원료육', m.eval_on_selector_all('.sheet .thaw-pick', 'e => e.length') == 1)
        check('폰 완제품 입고 — 브랜드·원산지 숨김',
              m.eval_on_selector_all('.in-row[data-i="0"] [data-f="brand"], .in-row[data-i="0"] [data-f="origin"]', 'e => e.length') == 0)
        shot(m, '390_05_완제품입고_브랜드숨김')
        check('폰 투입 원료육 넘침 0', over(m) == 0, over(m))
        m.evaluate("""() => { const r=[...document.querySelectorAll('.sheet .thaw-pick')]; if (r.length) r[0].scrollIntoView({block:'center'}); }""")
        m.wait_for_timeout(400)
        shot(m, '390_02_입고_투입원료육')
        m.keyboard.press('Escape')
        m.wait_for_timeout(400)
        m.evaluate("() => App.go('track','')")
        m.wait_for_timeout(900)
        shot(m, '390_03_역추적')
        check('폰 역추적 넘침 0', over(m) == 0, over(m))
        b.close()

    print('\n쓰기 요청', len(writes))
    for w in writes[:8]:
        print('   !', w)
    print('오류/실패', len(errs), '+ 쓰기', len(writes))
    for e in errs[:12]:
        print('   !', e)
    return 1 if (errs or writes) else 0


if __name__ == '__main__':
    sys.exit(main())
