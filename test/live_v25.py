# -*- coding: utf-8 -*-
"""v2.5.2 실서버 화면 확인 — 읽기 전용(저장·수정·삭제를 누르지 않는다).

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/live_v25.py [URL]

- 1440: 14줄 사이드바(생산완료 없음) · 입력 카드 3개 · 캐시 토큰 20261201_5
        완제품 입고 투입 원료육 **꼬리표** — 품목 선택 전에는 아무것도 없음 ·
        품목 선택 후 「+ 원료육 연결」 버튼만 · 누르면 목록 · 체크하면 꼬리표 · 바깥을 누르면 닫힘
        브랜드·원산지는 원료육 전용 · LOT 역추적 3일 후보
- 390 : 폰에서도 같은 꼬리표 방식 · 넘침 0
- 쓰기 요청(POST·PATCH·DELETE·RPC 저장)이 한 건이라도 나가면 실패로 기록한다.
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261201_5'
TOKEN = '20261201_5'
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


def chips(page):
    return page.eval_on_selector_all('.sheet .thaw-chip', 'els => els.map(e => e.innerText.replace(/\\s+/g, " ").trim())')


def link_open(page):
    return page.eval_on_selector_all('.sheet .thaw-link.open', 'e => e.length')


def first_product(page):
    return page.evaluate("""() => {
      const list = (App.S.FP.fps || []).filter(p => p.active !== false && p.cat === '완제품');
      return list.length ? list[0].n : '';
    }""")


def pick_first_product(page):
    name = first_product(page)
    page.fill('.in-row[data-i="0"] [data-f="pname"]', name)
    page.wait_for_timeout(500)
    page.click('.in-row[data-i="0"] .combo-pop .combo-row')
    page.wait_for_timeout(550)
    return name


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
          nav: [...document.querySelectorAll('.nav .nitem')].map(e => e.innerText.trim().split('\\n')[0]),
          src: [...document.querySelectorAll('script[src]')].map(s => s.getAttribute('src')).join(' '),
          css: [...document.querySelectorAll('link[rel=stylesheet]')].map(s => s.getAttribute('href')).join(' '),
          ioProd: App.ACTS['io:prod'] === undefined,
          thaw14: (() => {
            const t = App.today(); const out = [];
            (App.S.ST.logs || []).forEach(e => {
              if (e.t !== 'thaw' || !e.lid) return;
              const gap = ((new Date(t + 'T00:00:00')) - (new Date(String(e.d) + 'T00:00:00'))) / 86400000;
              if (gap >= 0 && gap <= 14) out.push(e.d);
            });
            return out.length;
          })()
        })""")
        print('LIVE', {k: info[k] for k in ('lots', 'logs', 'fpLots', 'fpLogs', 'thaw14')})
        check('사이드바 14줄', len(info['nav']) == 14, info['nav'])
        check('생산완료 줄 없음', '생산완료' not in info['nav'])
        check('ACT io:prod 제거', info['ioProd'] is True)
        check('캐시 토큰 %s (js)' % TOKEN, TOKEN in info['src'], info['src'][:100])
        check('캐시 토큰 %s (css)' % TOKEN, TOKEN in info['css'], info['css'][:100])
        check('최근 2주 해동 내역 있음(꼬리표 조건)', info['thaw14'] > 0, info['thaw14'])

        # 대시보드 · 입력 카드
        p.evaluate("() => App.go('dash','')")
        p.wait_for_timeout(800)
        check('대시보드 넘침 0', over(p) == 0, over(p))
        p.evaluate("() => App.go('input','in')")
        p.wait_for_timeout(700)
        cards = p.eval_on_selector_all('#page .io-card', 'els => els.map(e => e.innerText.trim().split("\\n")[0])')
        check('입력 카드 3개', cards == ['입고', '해동 · 이동', '출고'], cards)

        # ---- 완제품 입고 — 투입 원료육 꼬리표 (저장은 누르지 않는다)
        p.evaluate("() => App.ACTS.io('in')")
        p.wait_for_timeout(900)
        check('기본 원료육 — 꼬리표 줄 없음', p.eval_on_selector_all('.sheet .thaw-link', 'e => e.length') == 0)
        check('기본 원료육 — 브랜드·원산지 표시',
              p.eval_on_selector_all('.in-row[data-i="0"] [data-f="brand"], .in-row[data-i="0"] [data-f="origin"]', 'e => e.length') == 2)
        shot(p, '1440_00_원료육입고')
        p.click('.in-row[data-i="0"] [data-k="kind"][data-v="fg"]')
        p.wait_for_timeout(700)
        check('완제품 · 품목 선택 전 — 아무것도 없음',
              p.eval_on_selector_all('.sheet .thaw-link', 'e => e.length') == 0)
        check('완제품 · 품목 선택 전 — 「투입 원료육」 글자 0',
              '투입 원료육' not in p.evaluate("() => { const a=[...document.querySelectorAll('.sheet')]; return a.length?a[a.length-1].innerText:''; }"))
        check('완제품 — 브랜드·원산지 숨김',
              p.eval_on_selector_all('.in-row[data-i="0"] [data-f="brand"], .in-row[data-i="0"] [data-f="origin"]', 'e => e.length') == 0)
        shot(p, '1440_01_완제품_품목선택전_버튼없음')

        name = pick_first_product(p)
        print('  품목', name)
        n_link = p.eval_on_selector_all('.sheet .thaw-link', 'e => e.length')
        check('품목 선택 후 — 꼬리표 줄 1개', n_link == 1, n_link)
        check('버튼 글자 + 원료육 연결', p.inner_text('.sheet .thaw-link .thaw-add') == '+ 원료육 연결',
              p.inner_text('.sheet .thaw-link .thaw-add'))
        check('기본값 — 꼬리표 0개', len(chips(p)) == 0, chips(p))
        check('목록은 닫혀 있음', not p.is_visible('.sheet .thaw-link .thaw-pop'))
        chk_h = p.evaluate("""() => { const l = document.querySelector('.sheet .thaw-link');
          return l ? Math.round(l.getBoundingClientRect().height) : -1; }""")
        check('한 줄 높이 34px 이하', 0 < chk_h <= 34, chk_h)
        shot(p, '1440_02_완제품_품목선택후_버튼만')

        p.click('.sheet .thaw-link .thaw-add')
        p.wait_for_timeout(500)
        check('누르면 목록 열림', p.is_visible('.sheet .thaw-link .thaw-pop') and link_open(p) == 1)
        cand = p.eval_on_selector_all('.sheet .thaw-link .tp-row', 'els => els.map(e => e.innerText.replace(/\\s+/g, " ").trim())')
        check('최근 해동 후보 표시', len(cand) > 0, cand[:3])
        check('목록에 고르지 않아도 저장 안내', '고르지 않아도 저장됩니다' in p.inner_text('.sheet .thaw-link .pop-f'))
        check('목록 열림 — 넘침 0', over(p) == 0, over(p))
        shot(p, '1440_03_원료육_목록열림')

        cbs = p.query_selector_all('.sheet .thaw-link input[data-th]')
        cbs[0].check()
        if len(cbs) > 1:
            cbs[1].check()
        p.wait_for_timeout(400)
        ch = chips(p)
        check('체크하면 꼬리표', len(ch) >= 1, ch)
        check('꼬리표 모양 — 날짜 품명 kg ×', all(x.endswith('×') and 'kg' in x for x in ch), ch)
        p.evaluate("""() => { const c=[...document.querySelectorAll('.sheet .thaw-link')]; if (c.length) c[0].scrollIntoView({block:'center'}); }""")
        p.wait_for_timeout(300)
        shot(p, '1440_04_꼬리표붙음')

        p.click('#inDate')
        p.wait_for_timeout(400)
        check('바깥을 누르면 목록이 닫힌다', link_open(p) == 0)
        check('닫혀도 꼬리표 유지', len(chips(p)) == len(ch))
        p.keyboard.press('Escape')
        p.wait_for_timeout(400)

        # ---- LOT 역추적 (직접 연결 없는 로트 → 3일 후보)
        p.evaluate("() => App.go('track','')")
        p.wait_for_timeout(1100)
        shot(p, '1440_05_역추적_목록')
        pick = p.evaluate("""() => {
          const lots = App.S.FP.fpLots || [];
          function minus(d, n) { const t = new Date(d + 'T00:00:00'); t.setDate(t.getDate() - n); return t.toISOString().slice(0, 10); }
          let best = null, bestN = -1;
          lots.forEach(l => {
            const tr = App.traceFp(l.id); if (!tr) return;
            const meat = tr.inputs.filter(x => x.kind === 'meat').length;
            if (tr.pr && meat > 0) return;
            const base = (tr.pr && tr.pr.d) || l.inD || '';
            let n = 0;
            if (base) { const from = minus(base, 3);
              (App.S.ST.logs || []).forEach(e => { if (e.t === 'thaw' && e.d >= from && e.d <= base) n++; }); }
            if (n > bestN) { bestN = n; best = { id: l.id, near: n, base: base, n2: l.n }; }
          });
          return best;
        }""")
        if pick:
            p.evaluate("(id) => App.ACTS.traceOpen('fp:' + id)", pick['id'])
            p.wait_for_timeout(900)
            txt = p.evaluate("() => { const a=[...document.querySelectorAll('.sheet')]; return a.length?a[a.length-1].innerText:''; }")
            check('역추적 — 3일 해동 후보 섹션', '입고일 직전 3일 내 해동 내역' in txt, txt[:80].replace('\n', '|'))
            shot(p, '1440_06_역추적_해동후보')
            p.keyboard.press('Escape')
            p.wait_for_timeout(300)
        else:
            print('  (완제품 로트가 없어 역추적 화면은 건너뜀)')

        # ---- 폰
        m = b.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        watch(m, 'mobile')
        m.on('pageerror', lambda e: errs.append('m-pageerror:' + str(e)))
        m.on('console', lambda x: errs.append('m-console:' + x.text)
             if x.type == 'error' and 'Failed to load resource' not in x.text else None)
        m.goto(URL, wait_until='domcontentloaded')
        m.wait_for_timeout(800)
        login(m)
        m.evaluate("() => App.ACTS.io('in')")
        m.wait_for_timeout(900)
        m.click('.in-row[data-i="0"] [data-k="kind"][data-v="fg"]')
        m.wait_for_timeout(600)
        check('폰 — 품목 선택 전 없음', m.eval_on_selector_all('.sheet .thaw-link', 'e => e.length') == 0)
        name = pick_first_product(m)
        check('폰 — 품목 선택 후 꼬리표 줄', m.eval_on_selector_all('.sheet .thaw-link', 'e => e.length') == 1)
        check('폰 — 버튼 글자', m.inner_text('.sheet .thaw-link .thaw-add') == '+ 원료육 연결')
        check('폰 — 넘침 0', over(m) == 0, over(m))
        m.evaluate("""() => { const c=[...document.querySelectorAll('.sheet .thaw-link')]; if (c.length) c[0].scrollIntoView({block:'center'}); }""")
        m.wait_for_timeout(300)
        shot(m, '390_01_꼬리표_버튼만')
        m.click('.sheet .thaw-link .thaw-add')
        m.wait_for_timeout(500)
        check('폰 — 목록 열림', m.is_visible('.sheet .thaw-link .thaw-pop'))
        check('폰 목록 — 넘침 0', over(m) == 0, over(m))
        shot(m, '390_02_원료육_목록열림')
        mcb = m.query_selector_all('.sheet .thaw-link input[data-th]')
        mcb[0].check()
        if len(mcb) > 1:
            mcb[1].check()
        m.wait_for_timeout(400)
        check('폰 — 꼬리표', len(chips(m)) >= 1, chips(m))
        m.click('#inDate')
        m.wait_for_timeout(400)
        check('폰 — 바깥을 누르면 닫힘', link_open(m) == 0)
        shot(m, '390_03_꼬리표붙음')
        m.keyboard.press('Escape')
        m.wait_for_timeout(300)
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
