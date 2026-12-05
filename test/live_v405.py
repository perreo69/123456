# -*- coding: utf-8 -*-
"""ERP v4.0.5 실서버 읽기 전용 전수 스캔 — Supabase 저장·수정·삭제 0건.

  python3 test/live_v405.py [URL]

  · perreo@nate.com 으로 로그인해 PC 1440 · 1280, 폰 390 · 360 전 화면을 돈다
  · 저장(저장 버튼)은 누르지 않는다. 시트·팝업을 열어 배치만 본다.
  · v4.0.5 확인: 입고 시트 육류 칸 · 출고 시트 보관(냉동/냉장) · 완제품 줄 [수정] 버튼
                 · 재고 요약 kg = 검색 목록 합계
  · 확인: 버전/캐시 토큰 · 가로 넘침 0 · 콘솔 오류 0 · DB 쓰기 0 · 금지어 0
          · 소비기한 6탭 잘림 0 · 거래처 배지 화면 밖 0 · 1280 로트 표 머리글 정상
          · 오늘 입출고 숫자 일치 · 거래처 수 일치
  · 스크린샷 downloads/erp-v4-0-4-실서버/
"""
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261206_3'
TOKEN = '20261206_3'
VER = 'v4.0.5'
OUT = '/workspace/downloads/erp-v4-0-5-실서버'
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
    page.wait_for_timeout(1800)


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
    p.wait_for_timeout(1000)


def close(p):
    for _ in range(4):
        if not p.evaluate("() => document.querySelectorAll('#modalRoot .veil .sheet').length"):
            return
        p.evaluate("() => { var x = document.querySelector('#modalRoot .veil .sheet-x'); if (x) x.click(); }")
        p.wait_for_timeout(380)


_NEW = True

SCREENS = [('오늘현황', 'dash', ''), ('재고_전체', 'stock', 'all'), ('재고_원료육', 'stock', 'raw'),
           ('재고_완제품', 'stock', 'fg'), ('재고_부재료', 'stock', 'mat'), ('재고_부자재', 'stock', 'sub'),
           ('입출고_전체', 'history', ''), ('입출고_원료육', 'history', 'raw'),
           ('품목', 'manage', 'items'), ('거래처', 'manage', 'partners'), ('변경이력', 'manage', 'audit'),
           ('소비기한', 'expiry', 'all'), ('설정', 'settings', ''), ('엑셀', 'excel', 'import'), ('더보기', 'more', '')]


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--no-sandbox'])
        print('== 실서버', URL)

        # ------------------------------------------------ 버전 · 자원
        ctx = b.new_context()
        base = URL.split('?')[0]
        r = ctx.request.get(base + 'index.html?v=' + TOKEN)
        html = r.text()
        check(r.status == 200 and TOKEN in html, 'index.html ?v=' + TOKEN, r.status)
        check(VER in html, 'index.html 버전 ' + VER)
        check('20261206_2' not in html, '옛 캐시 토큰(20261206_2) 없음')
        for path in ('itunes.css', 'v34.css', 'ui.js', 'ui-io.js', 'ui-v34.js', 'ui-more.js', 'ui-v40.js', 'ui-filter.js'):
            rr = ctx.request.get(base + path + '?v=' + TOKEN)
            check(rr.status == 200 and len(rr.body()) > 500, path + ' HTTP 200', (rr.status, len(rr.body())))
        ctx.close()

        # ------------------------------------------------ PC 1440 · 1280
        for W, H in [(1440, 900), (1280, 800)]:
            print('== PC', W)
            p = new_page(b, W, H)
            links = p.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet],script[src],link[rel=icon],img[src]')]"
                               ".map(e => e.getAttribute('href') || e.getAttribute('src'))")
            bad = [u for u in links if u and 'fonts.googleapis.com' not in u and TOKEN not in u]
            check(not bad, '%d — css·js·로고 전부 ?v=%s' % (W, TOKEN), bad[:3])
            foot = p.evaluate("() => { var f=document.querySelector('.sbfoot'); return f?f.innerText.trim():''; }")
            check(VER in foot, '%d — 사이드바 버전 %s' % (W, VER), foot)
            worst = 0
            for name, v, a in SCREENS:
                goto(p, v, a)
                o = over(p)
                if o > worst:
                    worst = o
                body = p.evaluate("() => document.body.innerText")
                check('줄돈' not in body and '받을돈' not in body, '%d %s — 금지어 0' % (W, name))
                if W == 1440 or name in ('재고_원료육', '소비기한', '품목', '거래처'):
                    shot(p, 'pc%d_%s' % (W, name))
            check(worst == 0, '%d — 전 화면 가로 넘침 0' % W, worst)

            # 1280 로트 표 머리글
            goto(p, 'stock', 'raw')
            p.evaluate("() => { var it=document.querySelector('.ws .ilist .it'); if (it) it.click(); }")
            p.wait_for_timeout(800)
            m = p.evaluate("""() => { var th=document.querySelector('.doc table.lt thead th:nth-child(2)');
                if(!th) return null; var r=th.getBoundingClientRect(); return {w:Math.round(r.width), h:Math.round(r.height)}; }""")
            check(m and m['w'] >= 110 and m['h'] <= 32, '%d — 보유 로트 머리글 정상(세로 글씨 0)' % W, m)
            shot(p, 'pc%d_로트표' % W)

            # 오늘 입출고 숫자 일치
            goto(p, 'dash', '')
            hero = p.evaluate("() => [...document.querySelectorAll('.hstat')].map(e=>e.innerText.replace(/\\n/g,' '))")
            card = p.evaluate("() => { var h=document.querySelector('.dcard header b'); return h?h.innerText:''; }")
            hn = [x for x in hero if '오늘 입출고' in x]
            check(hn and card.replace('건', '') in hn[0], '%d — 오늘 입출고 수 일치' % W, (hn, card))
            # 거래처 수 일치
            goto(p, 'manage', 'partners')
            st = p.evaluate("() => document.getElementById('stLeft').innerText")
            tab = p.evaluate("() => { var b=document.querySelector('.puchips .chip.on b'); return b?b.innerText:''; }")
            check(st.replace('곳 거래처', '').replace(',', '') == tab.replace(',', ''), '%d — 거래처 수 일치' % W, (st, tab))

            # 시트 — 열어만 본다 (저장 안 함)
            p.evaluate("() => App.openOut(null, null)")
            p.wait_for_timeout(900)
            check(p.evaluate("() => document.querySelectorAll('#modalRoot .veil .sheet').length") == 1, '%d — 출고 시트 열림' % W)
            check(p.evaluate("() => !!document.getElementById('outWh')"), '%d — 출고 시트에 보관(냉동/냉장)' % W)
            # 냉동·냉장이 같이 있는 실제 로트로 바꿔 본다 → 잔량이 창고 기준으로 바뀐다
            p.evaluate("() => document.getElementById('outLotBtn').click()")
            p.wait_for_timeout(700)
            p.evaluate("""() => {
                var it=[...document.querySelectorAll('#modalRoot .veil .sheet .pick-row')].filter(function(r){
                    var t = r.textContent.replace(/\s+/g, ' ');
                    return t.indexOf('냉동') >= 0 && t.indexOf('냉장') >= 0 &&
                           t.indexOf('냉동 0') < 0 && t.indexOf('냉장 0') < 0;
                })[0];
                if (!it) it = document.querySelector('#modalRoot .veil .sheet .pick-row');
                if (it) it.click();
            }""")
            p.wait_for_timeout(700)
            if p.evaluate("() => !!document.getElementById('outWh')"):
                p.evaluate("""() => { var b=[...document.querySelectorAll('#outWh button')].filter(x=>x.textContent==='냉동')[0]; if(b) b.click(); }""")
                p.wait_for_timeout(400)
                info = p.evaluate("() => (document.getElementById('outInfo')||{}).innerText||''")
                cur = p.evaluate("() => [...document.querySelectorAll('#outWh button')].filter(b=>b.classList.contains('on')).map(b=>b.textContent)")
                check(cur == ['냉동'], '%d — 보관을 냉동으로 바꿀 수 있다' % W, cur)
                check('냉동' in info, '%d — 남은 잔량이 고른 창고 기준' % W, info.replace('\n', ' | ')[:70])
            shot(p, 'pc%d_출고시트_보관' % W)
            close(p)
            check(over(p) == 0, '%d — 출고 시트 가로 넘침 0' % W, over(p))
            shot(p, 'pc%d_출고시트' % W)
            p.evaluate("() => App.openIn()")
            p.wait_for_timeout(900)
            check(p.evaluate("() => document.querySelectorAll('#modalRoot .veil .sheet').length") == 1, '%d — 입고 시트 열림' % W)
            check(p.evaluate("() => !!document.querySelector('.sheet [data-f=meat]')"), '%d — 입고 시트에 육류 칸' % W)
            shot(p, 'pc%d_입고시트' % W)
            close(p)
            p.close()

        # ------------------------------------------------ 폰 390 · 360
        for W, H in [(390, 844), (360, 780)]:
            print('== 폰', W)
            p = new_page(b, W, H, True)
            worst = 0
            for name, v, a in SCREENS:
                goto(p, v, a)
                o = over(p)
                if o > worst:
                    worst = o
                if W == 390 or name in ('소비기한', '거래처', '재고_원료육', '엑셀'):
                    shot(p, 'm%d_%s' % (W, name))
            check(worst == 0, '%d — 전 화면 가로 넘침 0' % W, worst)

            goto(p, 'expiry', 'all')
            m = p.evaluate("""() => { var t=document.querySelector('.vtabs'); if(!t) return null; var last=t.lastElementChild.getBoundingClientRect();
                return {sw:t.scrollWidth, cw:t.clientWidth, lastRight:Math.round(last.right), vw:innerWidth}; }""")
            check(m and m['sw'] <= m['cw'] + 1 and m['lastRight'] <= m['vw'], '%d — 소비기한 6탭 잘림 0' % W, m)

            goto(p, 'manage', 'partners')
            bad = p.evaluate("""() => { var out=[]; document.querySelectorAll('.pt-row .pr-n .badge').forEach(function(b){
                var r=b.getBoundingClientRect(); if (r.right > innerWidth + .5 || r.left < -.5) out.push(Math.round(r.right)); }); return out; }""")
            check(not bad, '%d — 거래처 배지 화면 밖 0' % W, bad[:3])

            # 시트들
            goto(p, 'dash', '')
            p.evaluate("() => App.openOut(null, null)")
            p.wait_for_timeout(900)
            shot(p, 'm%d_출고시트' % W)
            check(over(p) == 0, '%d — 출고 시트 넘침 0' % W)
            close(p)
            p.evaluate("() => App.openIn()")
            p.wait_for_timeout(900)
            shot(p, 'm%d_입고시트' % W)
            check(over(p) == 0, '%d — 입고 시트 넘침 0' % W)
            close(p)
            p.evaluate("() => App.openThaw()")
            p.wait_for_timeout(900)
            shot(p, 'm%d_해동고르기' % W)
            close(p)
            p.evaluate("() => document.getElementById('btnQuick').click()")
            p.wait_for_timeout(500)
            shot(p, 'm%d_빠른입력' % W)
            p.keyboard.press('Escape')
            p.wait_for_timeout(300)
            p.evaluate("() => document.getElementById('mMenu').click()")
            p.wait_for_timeout(700)
            shot(p, 'm%d_메뉴' % W)
            close(p)
            p.evaluate("() => { var b=document.querySelector('[data-act=fOpen]'); if (b) b.click(); }")
            p.wait_for_timeout(700)
            shot(p, 'm%d_검색조건' % W)
            check(over(p) == 0, '%d — 검색 조건 시트 넘침 0' % W)
            close(p)
            p.close()

        # ------------------------------------------------ v4.0.5 새 기능 확인
        print('== v4.0.5 — 완제품 줄 수정 · 재고 요약 합계')
        p = new_page(b, 1440, 900)
        goto(p, 'history', 'fg')
        check(p.evaluate("() => [...document.querySelectorAll('#page tbody tr')].some(tr => !!tr.querySelector('[data-act=histEditFp]'))"),
              '완제품 입출고 줄에 [수정] 버튼')
        p.evaluate("() => { var x=document.querySelector('[data-act=histEditFp]'); if(x) x.click(); }")
        p.wait_for_timeout(800)
        check(p.evaluate("() => !!document.getElementById('feDate') && !!document.getElementById('fePartner')"),
              '완제품 줄 수정 시트 — 날짜·거래처 칸')
        shot(p, 'pc1440_완제품줄수정')
        close(p)
        goto(p, 'stock', 'raw')
        p.fill('#stkQ', 'PCL')
        p.wait_for_timeout(1200)
        t = p.evaluate("() => (document.querySelector('.idxm')||{}).innerText||''")
        exp = p.evaluate("() => Math.round(App.S.ST.lots.filter(l=>/PCL/.test(l.n) && (l.fq+l.cq)>0.004).reduce((a,l)=>a+l.fq+l.cq,0)*100)/100")
        import re as _re
        nums = [float(x.replace(',', '')) for x in _re.findall(r'[\d,]+\.\d+', t)]
        check(nums and abs(nums[0] - exp) < 0.03, '재고 검색 시 요약 kg = 화면 품목 합계', (t.replace('\n', ' '), exp))
        shot(p, 'pc1440_재고PCL요약')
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
