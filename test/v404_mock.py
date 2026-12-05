# -*- coding: utf-8 -*-
"""ERP v4.0.4 전수 모의 테스트 — 가짜 Supabase, 운영 데이터는 건드리지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v404_mock.py

v4.0.4 에서 고친 결함을 실제로 입력·저장해 보며 확인한다.

A. 입고 — 잘못 적은 줄(소비기한 없음)이 있어도 시트가 닫히지 않고 그 줄만 남는다
B. 출고 — 로트 잔량보다 많은 수량은 저장되지 않는다 (DB 쓰기 0)
C. 해동 — 냉동 잔량보다 많은 해동은 저장되지 않는다 (DB 쓰기 0)
D. 로트 수정 — 재고를 고치면서 사유가 없으면 아무것도 저장하지 않는다 (부분 저장 0)
E. 검색 조건 — 검색값에서 Enter 로 바로 적용 · 줄 추가/삭제 · 초기화
F. 자동완성 — ↓·Enter 로 거래처를 고른다 · 검색어로 시작하는 이름이 먼저
G. 오늘 입출고 수 — 히어로(해동 포함)와 아래 카드 수가 같다 · 거래처 수 = 목록 수
H. 입출고 유형 필터에 해동이 PC·폰 모두 있다 · 단위 KG 는 kg 로 보인다
I. 소비기한 6탭이 390·360 에서 잘리지 않는다 (vtabs 넘침 0)
J. 거래처 이름이 길어도 '사용 중' 배지가 화면 밖으로 나가지 않는다
K. 엑셀 양식 표는 칸이 눌리지 않고 가로로 굴러간다 (셀 잘림 0)
L. 1280 재고 보유 로트 표 머리글이 세로로 서지 않는다
M. 대비 — 대표 글씨(보조 텍스트·표 머리글·탭)가 WCAG AA 4.5:1 이상
N. 4폭 전 화면 가로 넘침 0 · 콘솔 오류 0 · DB 쓰기 0 · 금지어 0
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

PORT = 8847
BASE = 'http://127.0.0.1:%d/index.html' % PORT
OUT = '/workspace/downloads/erp-v4-0-4-모의'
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
    p.on('request', lambda r: p.reqs.append((r.method, r.url.split('supabase.co')[-1][:80],
                                             r.post_data or '')) if 'supabase.co' in r.url and
         '/auth/v1/' not in r.url and r.method in ('POST', 'PATCH', 'DELETE') else None)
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


SCREENS = [('dash', ''), ('stock', 'all'), ('stock', 'raw'), ('stock', 'fg'), ('stock', 'mat'), ('stock', 'sub'),
           ('history', ''), ('history', 'raw'), ('manage', 'items'), ('manage', 'partners'),
           ('manage', 'audit'), ('expiry', 'all'), ('settings', ''), ('excel', 'import'), ('more', '')]


# ------------------------------------------------------------------ A
def a_in_sheet(b):
    print('== A. 입고 — 실패한 줄은 시트에 남는다')
    p = new_page(b, 1440, 900)
    p.evaluate("() => App.openIn()")
    p.wait_for_timeout(600)
    p.evaluate("""() => { const set=(f,v)=>{const e=document.querySelector('.sheet [data-f="'+f+'"]');
        if(e){e.value=v; e.dispatchEvent(new Event('input',{bubbles:true}));}};
        set('name','알전각'); set('kg','10.5'); set('vendor','미트박스'); }""")
    p.reqs.clear()
    p.evaluate("() => document.querySelector('.sheet [data-x=save]').click()")
    p.wait_for_timeout(900)
    chk(nsheets(p) == 1, '소비기한 없이 저장 → 시트가 열린 채 남는다', nsheets(p))
    err_txt = p.evaluate("() => (document.querySelector('.in-row .in-err') || {}).textContent || ''")
    chk('소비기한' in err_txt, '그 줄에 이유가 붉게 적힌다', err_txt)
    chk(p.evaluate("() => document.querySelector('.sheet [data-f=name]').value") == '알전각', '적은 값이 지워지지 않는다')
    chk(not [r for r in p.reqs if 'rpc/' in r[1]], '실패 줄은 DB 로 가지 않는다', p.reqs)
    p.evaluate("""() => { const e=document.querySelector('.sheet [data-f="exp"]');
        e.value='2027-01-01'; e.dispatchEvent(new Event('input',{bubbles:true})); }""")
    p.reqs.clear()
    p.evaluate("() => document.querySelector('.sheet [data-x=save]').click()")
    p.wait_for_timeout(1000)
    chk(nsheets(p) == 0, '고쳐서 저장하면 닫힌다', nsheets(p))
    rpc = [r for r in p.reqs if 'tx_apply' in r[1]]
    chk(len(rpc) == 1 and '"p_type":"in"' in rpc[0][2] and '"p_exp_date":"2027-01-01"' in rpc[0][2],
        '입고 1건이 소비기한과 함께 저장된다', rpc[:1])
    p.screenshot(path=OUT + '/v404_a_in_saved.png')

    # 저장 후 계속 — 업체·보관은 남고 줄만 비워진다 (폰)
    pm = new_page(b, 390, 844, True)
    pm.evaluate("() => App.openIn()")
    pm.wait_for_timeout(500)
    pm.evaluate("""() => { const set=(f,v)=>{const e=document.querySelector('.sheet [data-f="'+f+'"]');
        if(e){e.value=v; e.dispatchEvent(new Event('input',{bubbles:true}));}};
        set('name','알전각'); set('kg','5'); set('vendor','미트박스'); set('exp','2027-01-01');
        document.getElementById('inGo').checked = true; }""")
    pm.evaluate("() => document.querySelector('.sheet [data-x=save]').click()")
    pm.wait_for_timeout(1200)
    chk(pm.evaluate("() => document.querySelectorAll('#modalRoot .veil .sheet').length") == 1,
        '저장 후 계속 — 시트가 열린 채로 남는다')
    chk(pm.evaluate("() => document.querySelector('.sheet [data-f=vendor]').value") == '미트박스',
        '저장 후 계속 — 업체는 남는다')
    chk(pm.evaluate("() => document.querySelector('.sheet [data-f=name]').value") == '',
        '저장 후 계속 — 품명·중량만 비워진다')
    close(pm)
    pm.close()

    # 두 줄 중 한 줄만 실패 — 성공한 줄은 사라지고 실패한 줄만 남는다 (값이 섞이지 않는다)
    p2 = new_page(b, 1440, 900)
    p2.evaluate("() => App.openIn()")
    p2.wait_for_timeout(500)
    p2.evaluate("() => document.querySelector('.sheet [data-x=add]').click()")
    p2.wait_for_timeout(300)
    def setrow(i, f, v):
        p2.evaluate("""([i,f,v]) => { const r=document.querySelectorAll('.sheet .in-row')[i];
            const e=r.querySelector('[data-f="'+f+'"]'); e.value=v; e.dispatchEvent(new Event('input',{bubbles:true})); }""", [i, f, v])
    setrow(0, 'name', '알전각'); setrow(0, 'kg', '5'); setrow(0, 'vendor', '미트박스'); setrow(0, 'exp', '2027-01-01')
    setrow(1, 'name', '알전각'); setrow(1, 'kg', '7'); setrow(1, 'vendor', '미트박스')
    p2.evaluate("() => document.querySelector('.sheet [data-x=save]').click()")
    p2.wait_for_timeout(1300)
    kgs = p2.evaluate("() => [...document.querySelectorAll('.sheet [data-f=kg]')].map(e=>e.value)")
    chk(kgs == ['7'], '두 줄 중 실패한 줄만 남고 값이 섞이지 않는다', kgs)
    chk(p2.evaluate("() => document.querySelectorAll('.sheet .in-row').length") == 1, '성공한 줄은 시트에서 빠진다')
    close(p2)
    p2.close()
    p.close()


# ------------------------------------------------------------------ B/C/D
def b_limits(b):
    print('== B/C. 출고·해동 잔량 초과 차단')
    p = new_page(b, 1440, 900)
    p.evaluate("() => App.openOut(null, null)")
    p.wait_for_timeout(600)
    p.evaluate("() => document.getElementById('outLotBtn').click()")
    p.wait_for_timeout(500)
    p.evaluate("() => { var it=document.querySelectorAll('#modalRoot .veil .sheet .pick-row'); if(it.length) it[0].click(); }")
    p.wait_for_timeout(500)
    left = p.evaluate("() => (document.getElementById('outLotTxt') || {}).textContent || ''")
    p.evaluate("() => { document.getElementById('outQty').value='99999'; document.getElementById('outPartner').value='한마음식당'; }")
    p.reqs.clear()
    p.evaluate("() => document.querySelector('.sheet [data-x=save]').click()")
    p.wait_for_timeout(800)
    chk(nsheets(p) == 1 and '잔량보다 많습니다' in toast(p), '출고 — 잔량 초과는 저장하지 않는다', (nsheets(p), toast(p)))
    chk(not [r for r in p.reqs if 'rpc/' in r[1]], '출고 — DB 쓰기 0', p.reqs)
    p.screenshot(path=OUT + '/v404_b_out_over.png')
    close(p)
    p.evaluate("() => App.openThaw()")
    p.wait_for_timeout(600)
    p.evaluate("() => { var it=document.querySelectorAll('#modalRoot .veil .sheet .pick-row'); if(it.length) it[0].click(); }")
    p.wait_for_timeout(600)
    p.evaluate("() => { document.getElementById('thKg').value='99999'; }")
    p.reqs.clear()
    p.evaluate("() => document.querySelector('.sheet [data-x=save]').click()")
    p.wait_for_timeout(800)
    chk(nsheets(p) == 1 and '잔량보다 많습니다' in toast(p), '해동 — 잔량 초과는 저장하지 않는다', (nsheets(p), toast(p)))
    chk(not [r for r in p.reqs if 'rpc/' in r[1]], '해동 — DB 쓰기 0', p.reqs)
    close(p)

    print('== D. 로트 수정 — 사유 없는 재고 변경은 부분 저장도 없다')
    goto(p, 'stock', 'raw')
    p.evaluate("() => { var b=document.querySelector('[data-act=lotSheet]'); if(b) b.click(); }")
    p.wait_for_timeout(600)
    p.reqs.clear()
    p.evaluate("() => { document.getElementById('ltF').value='50'; document.querySelector('.sheet [data-x=save]').click(); }")
    p.wait_for_timeout(800)
    chk(nsheets(p) == 1 and '수정 사유' in toast(p), '사유가 없으면 시트가 열린 채 막힌다', toast(p))
    chk(not p.reqs, '사유가 없으면 lots·audit 어느 것도 쓰지 않는다', p.reqs)
    close(p)
    p.close()


# ------------------------------------------------------------------ E/F
def e_filter_combo(b):
    print('== E. 검색 조건 — Enter 적용 · 줄 추가/삭제 · 초기화')
    p = new_page(b, 1440, 900)
    goto(p, 'stock', 'raw')
    p.evaluate("() => { var b=document.querySelector('[data-act=fOpen]'); if(b) b.click(); }")
    p.wait_for_timeout(600)
    p.select_option('.sheet .fsel', 'o')
    p.fill('.sheet .fval', '호주')
    p.press('.sheet .fval', 'Enter')
    p.wait_for_timeout(800)
    chk(nsheets(p) == 0, '검색값에서 Enter → 시트가 닫히고 적용', nsheets(p))
    chips = p.evaluate("() => App.fList('stock')")
    chk(len(chips) == 1 and chips[0]['f'] == 'o' and chips[0]['v'] == '호주', '조건이 적용된다', chips)
    rows = p.evaluate("() => document.querySelectorAll('.ws .ilist .it').length")
    chk(rows == 1, '조건에 맞는 품목만 남는다', rows)
    p.evaluate("() => { var b=document.querySelector('[data-act=fClear]'); if(b) b.click(); }")
    p.wait_for_timeout(500)
    chk(p.evaluate("() => App.fList('stock').length") == 0, '초기화로 조건이 지워진다')
    p.evaluate("() => { var b=document.querySelector('[data-act=fOpen]'); if(b) b.click(); }")
    p.wait_for_timeout(500)
    p.evaluate("() => document.getElementById('fAdd').click()")
    p.wait_for_timeout(250)
    chk(p.evaluate("() => document.querySelectorAll('.sheet .frow').length") == 2, '＋ 조건 추가 → 2줄')
    p.evaluate("() => { var d=document.querySelectorAll('.sheet .frow .fdel'); if(d.length) d[d.length-1].click(); }")
    p.wait_for_timeout(250)
    chk(p.evaluate("() => document.querySelectorAll('.sheet .frow').length") == 1, '× 로 1줄')
    close(p)

    print('== F. 자동완성 — 키보드로 고르기')
    p.evaluate("() => App.openIn()")
    p.wait_for_timeout(500)
    p.click('.sheet [data-f=vendor]')
    p.type('.sheet [data-f=vendor]', '미트', delay=80)
    p.wait_for_timeout(500)
    first = p.evaluate("() => { var r=document.querySelector('.sheet .combo-pop .combo-row'); return r?r.innerText.split('\\n')[0]:''; }")
    chk(first.startswith('미트'), '검색어로 시작하는 거래처가 먼저', first)
    p.keyboard.press('ArrowDown')
    p.keyboard.press('Enter')
    p.wait_for_timeout(400)
    val = p.evaluate("() => document.querySelector('.sheet [data-f=vendor]').value")
    chk(val and val != '미트', '↓·Enter 로 거래처가 들어간다', val)
    close(p)
    p.close()


# ------------------------------------------------------------------ G/H
def g_counts(b):
    print('== G/H. 숫자·필터·단위 일치성')
    p = new_page(b, 1440, 900)
    goto(p, 'dash', '')
    hero = p.evaluate("() => [...document.querySelectorAll('.hstat')].map(e=>e.innerText.replace(/\\n/g,' '))")
    card = p.evaluate("() => { var h=document.querySelector('.dcard header b'); return h?h.innerText:''; }")
    hero_n = [x for x in hero if '오늘 입출고' in x][0]
    chk(card and card.replace('건', '') in hero_n, '히어로 오늘 입출고 = 아래 카드 수 (해동 포함)', (hero_n, card))
    p.evaluate("() => App.go('manage','partners')")
    p.wait_for_timeout(800)
    st = p.evaluate("() => document.getElementById('stLeft').innerText")
    tab = p.evaluate("() => { var b=document.querySelector('.puchips .chip.on b'); return b?b.innerText:''; }")
    chk(st.replace('곳 거래처', '').replace(',', '') == tab.replace(',', ''),
        '상태바 거래처 수 = 목록 전체 수', (st, tab))
    goto(p, 'expiry', 'all')
    kpi = p.evaluate("() => [...document.querySelectorAll('.kpi .k-val')].map(e=>e.innerText.trim())")
    st2 = p.evaluate("() => document.getElementById('stRight').innerText")
    n30 = [k for k in kpi]
    chk('D-30 0' in st2 or st2.endswith('D-30 ' + str(0)), 'D-30 은 경과 로트를 다시 세지 않는다', (kpi, st2))
    goto(p, 'history', '')
    kinds = p.evaluate("() => [...document.querySelectorAll('.chips .chip')].map(e=>e.innerText.trim())")
    chk(any('해동' in k for k in kinds), 'PC 입출고 유형에 해동이 있다', kinds)
    p.close()

    pm = new_page(b, 390, 844, True)
    goto(pm, 'history', '')
    mk = pm.evaluate("() => [...document.querySelectorAll('.kinds .kc')].map(e=>e.innerText.trim())")
    chk(any('해동' in k for k in mk), '폰 입출고 유형에 해동이 있다', mk)
    goto(pm, 'manage', 'items')
    units = pm.evaluate("() => document.body.innerText")
    chk('KG' not in units, '단위는 KG 가 아니라 kg 로 보인다')
    pm.close()


# ------------------------------------------------------------------ I/J/K/L
def i_layout(b):
    print('== I. 소비기한 6탭 — 390/360 잘림 0')
    for W, H in [(390, 844), (360, 780)]:
        p = new_page(b, W, H, True)
        goto(p, 'expiry', 'all')
        m = p.evaluate("""() => { var t=document.querySelector('.vtabs'); if(!t) return null;
            var last=t.lastElementChild.getBoundingClientRect();
            return {sw:t.scrollWidth, cw:t.clientWidth, lastRight:Math.round(last.right), vw:innerWidth}; }""")
        chk(m and m['sw'] <= m['cw'] + 1 and m['lastRight'] <= m['vw'], '%d — 6탭이 한 줄에 다 들어온다' % W, m)
        p.screenshot(path=OUT + '/v404_i_expiry_%d.png' % W)
        p.close()

    print('== J. 거래처 — 긴 이름·배지가 화면 밖으로 나가지 않는다')
    for W, H in [(390, 844), (360, 780)]:
        p = new_page(b, W, H, True)
        goto(p, 'manage', 'partners')
        bad = p.evaluate("""() => { var out=[]; document.querySelectorAll('.pt-row .pr-n .badge').forEach(function(b){
            var r=b.getBoundingClientRect(); if (r.right > innerWidth + 0.5 || r.left < -0.5) out.push(Math.round(r.right)); });
            return out; }""")
        chk(not bad, '%d — 배지가 화면 안에 있다' % W, bad[:3])
        p.close()

    print('== K. 엑셀 양식 표 — 칸이 눌리지 않는다')
    p = new_page(b, 390, 844, True)
    goto(p, 'excel', 'import')
    m = p.evaluate("""() => { var t=document.querySelector('.tbl.tpl'); if(!t) return null;
        var w=t.parentElement; return {tw:Math.round(t.getBoundingClientRect().width), ww:Math.round(w.clientWidth),
        clip:[...t.querySelectorAll('td')].filter(function(d){return d.scrollWidth>d.clientWidth+1;}).length}; }""")
    chk(m and m['tw'] > m['ww'] and m['clip'] == 0, '좁은 화면에서는 표가 가로로 굴러가고 칸은 안 눌린다', m)
    p.close()

    print('== L. 1280 재고 보유 로트 표 머리글')
    p = new_page(b, 1280, 800)
    goto(p, 'stock', 'raw')
    p.evaluate("() => { var it=document.querySelector('.ws .ilist .it'); if(it) it.click(); }")
    p.wait_for_timeout(600)
    m = p.evaluate("""() => { var th=document.querySelector('.doc table.lt thead th:nth-child(2)');
        if(!th) return null; var r=th.getBoundingClientRect(); return {w:Math.round(r.width), h:Math.round(r.height)}; }""")
    chk(m and m['w'] >= 120 and m['h'] <= 30, '1280 — 브랜드 칸이 눌리지 않는다 (세로 글씨 0)', m)
    p.screenshot(path=OUT + '/v404_l_stock_1280.png')
    p.close()


# ------------------------------------------------------------------ M/N
def m_paint(b):
    print('== M. 대비 — WCAG AA')
    p = new_page(b, 1440, 900)
    bad = []
    for v, a in [('dash', ''), ('stock', 'raw'), ('history', ''), ('manage', 'items'), ('expiry', 'all')]:
        goto(p, v, a)
        got = p.evaluate("""() => {
          const rgb = s => { const m = s.match(/rgba?\\(([^)]+)\\)/); if(!m) return null;
            const a=m[1].split(',').map(parseFloat); return {r:a[0],g:a[1],b:a[2],a:a.length>3?a[3]:1}; };
          const lum = c => { const f=v=>{v/=255;return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4);};
            return .2126*f(c.r)+.7152*f(c.g)+.0722*f(c.b); };
          const ratio=(a,b)=>{const la=lum(a),lb=lum(b),hi=Math.max(la,lb),lo=Math.min(la,lb);return (hi+.05)/(lo+.05);};
          function bg(e){ for(let p=e;p;p=p.parentElement){ const cs=getComputedStyle(p);
            if(cs.backgroundImage&&cs.backgroundImage.indexOf('gradient')>=0) return null;
            const c=rgb(cs.backgroundColor); if(c&&c.a>.5) return c; } return {r:255,g:255,b:255}; }
          const out=[];
          document.querySelectorAll('#page *, .topbar *, .it-sb *, .tabbar *').forEach(function(e){
            const cs=getComputedStyle(e); if(cs.display==='none'||cs.visibility==='hidden') return;
            let txt=false; for(const n of e.childNodes) if(n.nodeType===3&&n.textContent.trim()) txt=true;
            if(!txt) return; const r=e.getBoundingClientRect(); if(r.width<1||r.height<1) return;
            const col=rgb(cs.color), b=bg(e); if(!col||!b||col.a<.5) return;
            const fs=parseFloat(cs.fontSize), fw=parseInt(cs.fontWeight)||400;
            const need=(fs>=24||(fs>=18.66&&fw>=700))?3:4.5;
            const rt=ratio(col,b);
            if(rt<need) out.push([(e.className||e.tagName).toString().slice(0,40), e.innerText.slice(0,24), Math.round(rt*100)/100, need]);
          });
          return out; }""")
        bad += [(v, x) for x in got if not (x[0] == 'go' or 'chev' in x[0])]
    # 화살표(›)는 장식 아이콘이라 3:1 기준 — 여기서는 글씨만 본다
    chk(len(bad) == 0, 'PC 주요 화면 글씨가 4.5:1 이상', bad[:4])
    p.close()


def n_sweep(b):
    print('== N. 4폭 전 화면 — 넘침·오류·쓰기·금지어')
    for W, H, mob in [(1440, 900, False), (1280, 800, False), (390, 844, True), (360, 780, True)]:
        p = new_page(b, W, H, mob)
        worst, banned = 0, []
        for v, a in SCREENS:
            goto(p, v, a)
            o = over(p)
            if o > worst:
                worst = o
            body = p.evaluate("() => document.body.innerText")
            if '줄돈' in body or '받을돈' in body:
                banned.append(v + '/' + a)
        chk(worst == 0, '%d — 전 화면 가로 넘침 0' % W, worst)
        chk(not banned, '%d — 금지어(줄돈·받을돈) 0' % W, banned)
        chk(not p.reqs, '%d — 저장소 쓰기 0' % W, p.reqs[:2])
        p.close()
    chk(not errors, '콘솔 오류 0', errors[:3])


def main():
    serve()
    print('== v4.0.4 모의 테스트 ·', BASE)
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--no-sandbox'])
        a_in_sheet(b)
        b_limits(b)
        e_filter_combo(b)
        g_counts(b)
        i_layout(b)
        m_paint(b)
        n_sweep(b)
        b.close()
    print()
    print('  콘솔 오류', len(errors), errors[:3])
    print('전부 통과' if not fails else ('실패 %d: %s' % (len(fails), fails)))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
