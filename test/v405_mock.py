# -*- coding: utf-8 -*-
"""ERP v4.0.5 모의 테스트 — 가짜 Supabase, 운영 데이터는 건드리지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v405_mock.py

v4.0.5 에서 고친 것:
A. 원료육 입고에 육류(돈육/우육/계육) 칸 — 새 품명도 meat_type 이 함께 저장된다
B. 완제품·부재료·부자재 입고에서 품명을 직접 타이핑해도 줄이 사라지지 않는다
C. 완제품·부재료·부자재 입출고 줄에 [수정] — 날짜·거래처·비고를 고친다(PATCH fp_logs)
D. 출고 시 보관(냉동/냉장)을 고를 수 있다 — 냉동·냉장이 같이 있는 로트도 냉동 출고
E. 재고 좌측 요약 kg 이 검색·필터한 목록만 합산한다
F. 새 거래처의 '대표'가 저장된다
G. 자동완성 Enter — 적은 이름과 꼭 같은 후보를 먼저 고른다
H. 회귀 — 입고 실패 줄 유지 · 출고/해동 잔량 차단 · 로트 수정 사유 필수
I. 4폭 전 화면 가로 넘침 0 · 콘솔 오류 0
"""
import json
import os
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v34_mock as M  # noqa

PORT = 8849
BASE = 'http://127.0.0.1:%d/index.html' % PORT
OUT = '/workspace/downloads/erp-v4-0-5-모의'
os.makedirs(OUT, exist_ok=True)
fails, errors = [], []


def chk(cond, label, extra=''):
    print(('  [OK]   ' if cond else '  [FAIL] ') + label + (('  ' + str(extra)) if extra != '' else ''))
    if not cond:
        fails.append(label)


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def new_page(b, w, h, mobile=False):
    p = b.new_page(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                   user_agent=('Mozilla/5.0 (Linux; Android 14; SM-S918N) AppleWebKit/537.36 (KHTML, like Gecko) '
                               'SamsungBrowser/25.0 Chrome/121.0.0.0 Mobile Safari/537.36') if mobile else None)
    p.on('pageerror', lambda e: errors.append('pageerror:' + str(e)))
    p.on('console', lambda m: errors.append('console:' + m.text) if m.type == 'error' else None)
    p.reqs = []
    p.on('request', lambda r: p.reqs.append((r.method, r.url.split('supabase.co')[-1][:90], r.post_data or ''))
         if 'supabase.co' in r.url and '/auth/v1/' not in r.url and r.method in ('POST', 'PATCH', 'DELETE') else None)
    p.route('**/gzufnyglmvgzqlpek.supabase.co/**', M.handler)
    p.route('**/gzufnyglmvgzqltepock.supabase.co/**', M.handler)
    p.goto(BASE, wait_until='domcontentloaded')
    p.wait_for_timeout(400)
    M.login(p)
    return p


def over(p):
    return p.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def toast(p):
    return p.evaluate("() => (document.getElementById('toast') || {}).innerText || ''")


def nsheets(p):
    return p.evaluate("() => document.querySelectorAll('#modalRoot .veil .sheet').length")


def close(p):
    for _ in range(4):
        if not nsheets(p):
            return
        p.evaluate("() => { var x = document.querySelector('#modalRoot .veil .sheet-x'); if (x) x.click(); }")
        p.wait_for_timeout(320)


def goto(p, v, a=''):
    p.evaluate("(x) => App.go(x[0], x[1])", [v, a])
    p.wait_for_timeout(650)


def setf(p, f, v, row=None):
    p.evaluate("""([f,v,row]) => {
        var host = row === null ? document.querySelector('.sheet') : document.querySelectorAll('.sheet .in-row')[row];
        var e = host.querySelector('[data-f="'+f+'"]'); if(!e) return;
        e.value = v; e.dispatchEvent(new Event('input',{bubbles:true})); e.dispatchEvent(new Event('change',{bubbles:true}));
    }""", [f, v, row])


# ------------------------------------------------------------------ A
def a_raw_meat(b):
    print('== A. 원료육 입고 — 육류를 고를 수 있고 함께 저장된다')
    p = new_page(b, 1440, 900)
    p.evaluate("() => App.openIn()")
    p.wait_for_timeout(600)
    has = p.evaluate("() => !!document.querySelector('.sheet [data-f=meat]')")
    chk(has, '원료육 입고 줄에 육류 칸이 있다')
    opts = p.evaluate("() => [...document.querySelectorAll('.sheet [data-f=meat] option')].map(o=>o.value)")
    chk(opts == ['', '돈육', '우육', '계육', '양육'], '육류 선택지 = 선택/돈육/우육/계육/양육', opts)
    # 완제품으로 바꾸면 육류 칸이 사라진다
    p.evaluate("() => document.querySelector('.sheet [data-k=kind][data-v=fg]').click()")
    p.wait_for_timeout(300)
    chk(not p.evaluate("() => !!document.querySelector('.sheet [data-f=meat]')"), '완제품 줄에는 육류 칸이 없다')

    p2 = new_page(b, 1440, 900)
    p2.evaluate("() => App.openIn()")
    p2.wait_for_timeout(600)
    setf(p2, 'name', '새품명-PCL')
    setf(p2, 'kg', '12.5')
    setf(p2, 'exp', '2027-05-01')
    setf(p2, 'vendor', '미트테스트-PCL')
    setf(p2, 'meat', '돈육')
    setf(p2, 'brand', '도드람한돈')
    setf(p2, 'origin', '국내산')
    p2.reqs.clear()
    p2.evaluate("() => document.querySelector('.sheet [data-x=save]').click()")
    p2.wait_for_timeout(1000)
    rpc = [r for r in p2.reqs if 'tx_apply' in r[1]]
    chk(len(rpc) == 1 and '"p_meat":"돈육"' in rpc[0][2], '저장 본문에 육류=돈육이 들어간다', rpc[:1])
    p2.screenshot(path=OUT + '/v405_a_meat.png')
    close(p2)
    p2.close()
    p.close()


# ------------------------------------------------------------------ B
def b_fp_typing(b):
    print('== B. 완제품 입고 — 이름만 타이핑해도 줄이 살아남는다')
    p = new_page(b, 1440, 900)
    p.evaluate("() => App.openIn()")
    p.wait_for_timeout(600)
    p.evaluate("() => document.querySelector('.sheet [data-k=kind][data-v=fg]').click()")
    p.wait_for_timeout(300)
    setf(p, 'pname', '양념 닭갈비')
    setf(p, 'kg', '30')
    setf(p, 'vendor', '미트박스')
    p.reqs.clear()
    p.evaluate("() => document.querySelector('.sheet [data-x=save]').click()")
    p.wait_for_timeout(1200)
    fp = [r for r in p.reqs if 'fp_tx_apply' in r[1]]
    chk(len(fp) == 1 and '"p_qty":30' in fp[0][2], '콤보를 고르지 않아도 그 줄이 저장된다', fp[:1])
    chk(nsheets(p) == 0, '저장되면 시트가 닫힌다', nsheets(p))
    p.screenshot(path=OUT + '/v405_b_fp_typed.png')
    close(p)

    # 자체생산 구분 — 업체 칸에 '자체생산'을 적지 않아도 퀵필터에 잡힌다
    p.evaluate("() => App.openIn()")
    p.wait_for_timeout(600)
    p.evaluate("() => document.querySelector('.sheet [data-k=kind][data-v=fg]').click()")
    p.wait_for_timeout(300)
    chk(p.evaluate("() => !!document.querySelector('.sheet [data-f=src]')"), '완제품 줄에 자체생산/사입 구분이 있다')
    setf(p, 'pname', '양념 닭갈비')
    setf(p, 'kg', '10')
    setf(p, 'exp', '2027-06-01')
    setf(p, 'vendor', '플랜트')
    setf(p, 'src', 'made')
    p.reqs.clear()
    p.evaluate("() => document.querySelector('.sheet [data-x=save]').click()")
    p.wait_for_timeout(1100)
    fp2 = [r for r in p.reqs if 'fp_tx_apply' in r[1]]
    chk(len(fp2) == 1 and '[자체생산]' in fp2[0][2], '자체생산은 비고에 [자체생산] 으로 남는다', fp2[:1])
    close(p)
    p.close()


# ------------------------------------------------------------------ C
def c_fp_edit(b):
    print('== C. 완제품 입출고 줄 수정 — 날짜·거래처·비고')
    p = new_page(b, 1440, 900)
    goto(p, 'history', 'fg')
    has = p.evaluate("""() => {
        var rows = Array.from(document.querySelectorAll('#page tbody tr'));
        return rows.some(tr => tr.querySelector('[data-act=histEditFp]'));
    }""")
    chk(has, '완제품 줄에 [수정] 버튼이 있다')
    p.evaluate("() => document.querySelector('[data-act=histEditFp]').click()")
    p.wait_for_timeout(600)
    chk(nsheets(p) == 1, '수정 시트가 열린다', nsheets(p))
    chk(p.evaluate("() => !!document.getElementById('feDate') && !!document.getElementById('fePartner') && !!document.getElementById('feNote')"),
        '날짜·거래처·비고 칸이 있다')
    chk('수량' in p.evaluate("() => (document.querySelector('.sheet .hint')||{}).innerText||''"),
        '수량은 삭제 후 재입력 안내')
    p.evaluate("() => { document.getElementById('fePartner').value='새거래처-PCL'; document.getElementById('feNote').value='거래처 정정'; }")
    p.reqs.clear()
    p.evaluate("() => document.querySelector('.sheet [data-x=save]').click()")
    p.wait_for_timeout(1000)
    pt = [r for r in p.reqs if r[0] == 'PATCH' and 'fp_logs' in r[1]]
    chk(len(pt) == 1 and '새거래처-PCL' in pt[0][2] and '거래처 정정' in pt[0][2], 'fp_logs PATCH 로 거래처·비고를 고친다', pt[:1])
    chk(not [r for r in p.reqs if 'rpc/' in r[1]], '재고 RPC 는 부르지 않는다(수량 불변)', p.reqs)
    p.screenshot(path=OUT + '/v405_c_fp_edit.png')
    close(p)
    p.close()


# ------------------------------------------------------------------ D
def d_out_warehouse(b):
    print('== D. 출고 — 냉동/냉장을 골라 나간다')
    p = new_page(b, 1440, 900)
    p.evaluate("() => App.openOut(null, null)")
    p.wait_for_timeout(600)
    chk(p.evaluate("() => !!document.getElementById('outWh')"), '출고 시트에 보관(냉동/냉장) 선택이 있다')
    # 알전각 lot1 — 냉동 672.84 / 냉장 189.64
    p.evaluate("() => document.getElementById('outLotBtn').click()")
    p.wait_for_timeout(500)
    p.evaluate("""() => { var it=[...document.querySelectorAll('#modalRoot .veil .sheet .pick-row')].filter(r=>/알전각/.test(r.textContent))[0];
        if(it) it.click(); }""")
    p.wait_for_timeout(500)
    cur = p.evaluate("() => [...document.querySelectorAll('#outWh button')].filter(b=>b.classList.contains('on')).map(b=>b.textContent)")
    chk(cur == ['냉장'], '로트를 고르면 기본은 냉장(냉장 재고가 있을 때)', cur)
    p.evaluate("() => { var b=[...document.querySelectorAll('#outWh button')].filter(x=>x.textContent==='냉동')[0]; if(b) b.click(); }")
    p.wait_for_timeout(250)
    cur2 = p.evaluate("() => [...document.querySelectorAll('#outWh button')].filter(b=>b.classList.contains('on')).map(b=>b.textContent)")
    chk(cur2 == ['냉동'], '[냉동]을 누르면 냉동으로 바뀐다', cur2)
    lt = p.evaluate("() => (document.getElementById('outLotTxt')||{}).textContent||''")
    chk('냉동' in lt, '로트 이름표도 고른 창고로 바뀐다', lt)
    left = p.evaluate("() => (document.getElementById('outInfo')||{}).innerText||''")
    chk('냉동 672.84' in left.replace('\n', ' ') or '672.84' in left, '남은 잔량도 고른 창고 기준', left.replace('\n', ' | '))
    p.evaluate("() => { document.getElementById('outQty').value='50'; document.getElementById('outPartner').value='한마음식당'; }")
    p.reqs.clear()
    p.evaluate("() => document.querySelector('.sheet [data-x=save]').click()")
    p.wait_for_timeout(1000)
    rpc = [r for r in p.reqs if 'tx_apply' in r[1]]
    chk(len(rpc) == 1 and '"p_wh":"F"' in rpc[0][2] and '"p_kg":50' in rpc[0][2], '냉동에서 50kg 출고로 저장된다', rpc[0][2][:110])
    p.screenshot(path=OUT + '/v405_d_out_wh.png')
    close(p)
    # 잔량 초과는 그대로 막힌다
    p.evaluate("() => App.openOut(null, null)")
    p.wait_for_timeout(500)
    p.evaluate("() => document.getElementById('outLotBtn').click()")
    p.wait_for_timeout(450)
    p.evaluate("() => { var it=document.querySelectorAll('#modalRoot .veil .sheet .pick-row'); if(it.length) it[0].click(); }")
    p.wait_for_timeout(450)
    p.evaluate("() => { document.getElementById('outQty').value='99999'; document.getElementById('outPartner').value='한마음식당'; }")
    p.reqs.clear()
    p.evaluate("() => document.querySelector('.sheet [data-x=save]').click()")
    p.wait_for_timeout(700)
    chk('잔량보다 많습니다' in toast(p) and not [r for r in p.reqs if 'rpc/' in r[1]], '잔량 초과는 저장하지 않는다', toast(p))
    close(p)
    p.close()


# ------------------------------------------------------------------ E
def e_stock_sum(b):
    print('== E. 재고 요약 kg — 검색한 목록만 합산')
    p = new_page(b, 1440, 900)
    goto(p, 'stock', 'raw')
    def summ():
        return p.evaluate("() => (document.querySelector('.idxm')||{}).innerText||''")
    allm = summ()
    p.fill('#stkQ', '알전각')
    p.wait_for_timeout(900)
    one = summ()
    num = lambda t: [float(x.replace(',', '')) for x in __import__('re').findall(r'[\d,]+\.\d+', t)]
    a, o = num(allm), num(one)
    chk(a and o and o[0] < a[0], '검색하면 요약 kg 이 줄어든다', (allm.replace('\n', ' '), one.replace('\n', ' ')))
    chk(o and abs(o[0] - 672.84 - 189.64 - 438.70 - 821.10) < 0.02, '요약 kg = 보이는 품목 합계', one.replace('\n', ' '))
    p.screenshot(path=OUT + '/v405_e_stock_sum.png')
    p.close()


# ------------------------------------------------------------------ F
def f_partner_own(b):
    print('== F. 새 거래처 — 대표가 저장된다')
    p = new_page(b, 1440, 900)
    goto(p, 'manage', 'partners')
    p.evaluate("() => document.querySelector('[data-act=partnerNew]').click()")
    p.wait_for_timeout(500)
    p.evaluate("""() => { document.getElementById('pnName').value='테스트-PCL';
        document.getElementById('pnTel').value='031-000-9999';
        document.getElementById('pnOwn').value='김대표';
        document.querySelector('.sheet [data-x=s]').click(); }""")
    p.wait_for_timeout(700)
    row = p.evaluate("() => (App.partnerRows()||[]).filter(p=>p.n==='테스트-PCL')[0]||{}")
    chk(row.get('own') == '김대표', '등록한 대표가 목록에 남는다', row)
    p.close()


# ------------------------------------------------------------------ G
def g_combo_enter(b):
    print('== G. 자동완성 Enter — 꼭 같은 이름 우선')
    p = new_page(b, 1440, 900)
    goto(p, 'manage', 'items')
    p.evaluate("() => App.openIn()")
    p.wait_for_timeout(600)
    # '알전각' 은 LOTS 의 이름, '알전각 스페셜' 같은 유사 후보를 앞에 두기 어려우므로
    # 꼭 같은 값이 있을 때 Enter 가 그 값을 고르는지만 본다
    p.evaluate("""() => { var r=document.querySelector('.sheet .in-row');
        var e=r.querySelector('[data-f=name]'); e.focus(); e.value='알전각';
        e.dispatchEvent(new Event('input',{bubbles:true})); }""")
    p.wait_for_timeout(400)
    p.keyboard.press('Enter')
    p.wait_for_timeout(300)
    v = p.evaluate("() => document.querySelector('.sheet [data-f=name]').value")
    chk(v == '알전각', 'Enter 로 정확히 같은 후보가 들어간다', v)
    close(p)
    p.close()


# ------------------------------------------------------------------ H
def h_regression(b):
    print('== H. 회귀 — 실패 줄 유지 · 사유 필수')
    p = new_page(b, 1440, 900)
    p.evaluate("() => App.openIn()")
    p.wait_for_timeout(600)
    setf(p, 'name', '알전각')
    setf(p, 'kg', '10.5')
    setf(p, 'vendor', '미트박스')
    p.reqs.clear()
    p.evaluate("() => document.querySelector('.sheet [data-x=save]').click()")
    p.wait_for_timeout(800)
    chk(nsheets(p) == 1 and '소비기한' in p.evaluate("() => (document.querySelector('.in-row .in-err')||{}).textContent||''"),
        '소비기한 없는 줄은 이유와 함께 남는다')
    chk(not [r for r in p.reqs if 'rpc/' in r[1]], '실패 줄은 DB 로 가지 않는다')
    close(p)
    goto(p, 'stock', 'raw')
    p.evaluate("() => { var b=document.querySelector('[data-act=lotSheet]'); if(b) b.click(); }")
    p.wait_for_timeout(600)
    p.evaluate("() => { document.getElementById('ltF').value='50'; document.querySelector('.sheet [data-x=save]').click(); }")
    p.wait_for_timeout(800)
    chk(nsheets(p) == 1 and '수정 사유' in toast(p), '재고 수정은 사유가 없으면 막힌다', toast(p))
    close(p)
    p.close()


# ------------------------------------------------------------------ I
def i_sweep(b):
    print('== I. 4폭 전 화면 넘침·오류 0')
    SCREENS = [('dash', ''), ('stock', 'all'), ('stock', 'raw'), ('stock', 'fg'), ('stock', 'mat'), ('stock', 'sub'),
               ('history', ''), ('history', 'raw'), ('manage', 'items'), ('manage', 'partners'),
               ('manage', 'audit'), ('settings', ''), ('excel', 'import'), ('more', '')]
    for w, h, mob in [(1440, 900, False), (1280, 800, False), (390, 844, True), (360, 780, True)]:
        p = new_page(b, w, h, mob)
        bad = []
        for v, a in SCREENS:
            goto(p, v, a)
            o = over(p)
            if o > 0:
                bad.append((v, a, o))
        chk(not bad, '%dx%d 전 화면 가로 넘침 0' % (w, h), bad[:3])
        p.close()
    ver = None
    p = new_page(b, 1440, 900)
    ver = p.evaluate("() => (document.querySelector('.sbfoot')||{}).innerText||''")
    chk('v4.0.5' in ver, '화면 아래 버전 v4.0.5', ver)
    p.close()


def main():
    srv = serve()
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        a_raw_meat(b)
        b_fp_typing(b)
        c_fp_edit(b)
        d_out_warehouse(b)
        e_stock_sum(b)
        f_partner_own(b)
        g_combo_enter(b)
        h_regression(b)
        i_sweep(b)
        b.close()
    srv.shutdown()
    print('\n=== 결과: 실패 %d / 콘솔오류 %d ===' % (len(fails), len(errors)))
    if fails:
        print('실패:', fails)
    if errors:
        print('오류:', errors[:8])
    sys.exit(1 if fails or errors else 0)


if __name__ == '__main__':
    main()
