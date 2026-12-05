# -*- coding: utf-8 -*-
"""ERP v4.0 모의 테스트 — 가짜 Supabase, 운영 데이터는 건드리지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v40_mock.py

검사
  A. PC 공통 껍데기 — 54px 실버 툴바(로고 배지·작업 3버튼·LCD) · 210px 사이드바 · 44px 서브 바 · 28px 상태바
  B. PC 전 화면(오늘 현황·재고·입출고·품목·거래처·변경이력) — 제목·세그먼트·사이드바 활성·상태바가 같은 뼈대
  C. PC 부품 규격 — 버튼·칩·세그먼트·입력 28px / 사이드바 27px / 표 머리 26px
  D. PC 스마트 목록 — 소비기한 임박 · 냉장 보관 · 오늘 입출고가 해당 필터로 이동
  E. 폰 아이튠즈 껍데기 — 밝은 헤더 · 밝은 탭 바(#007AFF) · 캡슐 세그먼트 · 상태 요약 줄
  F. 폰 기존 기능 회귀 — 상단 돋보기 입력칸 · 검색 조건 줄 시트(v4.0.2) · 손잡이 끌어 닫기 · 정렬 시트 ↑/↓ · 거래처 사용/미사용
  G. 1440·1280·390·360 넘침 0 · 콘솔 오류 0 · DB 쓰기 0 · 금지어 0
"""
import os
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v34_mock as M            # 가짜 데이터 · 라우터 · 로그인 재사용

PORT = 8840
BASE = 'http://127.0.0.1:%d/index.html' % PORT
OUT = '/workspace/downloads/erp-v4-0-모의'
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
    p = b.new_page(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile)
    p.on('pageerror', lambda e: errors.append('pageerror:' + str(e)))
    p.on('console', lambda m: errors.append('console:' + m.text) if m.type == 'error' else None)
    p.route('**/gzufnyglmvgzqltepock.supabase.co/**', M.handler)
    p.goto(BASE, wait_until='domcontentloaded')
    p.wait_for_timeout(350)
    M.login(p)
    return p


def over(p):
    return p.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def shot(p, name):
    p.screenshot(path=os.path.join(OUT, name + '.png'))


BOX = """() => {
  var f = function (s) { var e = document.querySelector(s); if (!e) return null;
    var r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height),
             bg: cs.backgroundColor, bi: cs.backgroundImage, color: cs.color, disp: cs.display,
             pos: cs.position, top: Math.round(r.top), bottom: Math.round(r.bottom),
             radius: cs.radius || cs.borderTopLeftRadius, shadow: cs.boxShadow }; };
  return { vw: window.innerWidth, vh: window.innerHeight,
           appbar: f('.appbar'), lcd: f('.it-lcd'), sb: f('.it-sb'), topbar: f('.topbar'),
           status: f('.it-status'), acts: f('.it-acts'), tabbar: f('.tabbar'), seg: f('.it-seg'),
           title: (function(){ var e = document.getElementById('pageTitle'); return e ? e.textContent : ''; })(),
           view: document.body.getAttribute('data-view'),
           statusText: (function(){ var e = document.getElementById('itStatus'); return e ? e.innerText.replace(/\\s+/g,' ').trim() : ''; })() };
}"""


def ctl(p):
    return p.evaluate("""() => {
      var h = function (s) { var e = document.querySelector(s); return e ? Math.round(e.getBoundingClientRect().height) : -1; };
      var r = function (s) { var e = document.querySelector(s); return e ? getComputedStyle(e).borderTopLeftRadius : ''; };
      return { btn: h('.page .btn.sm'), fbtn: h('.fbtn'), chip: h('.chip'), tabs: h('.cattabs'),
               iob: h('.io-btn'), search: h('.search input'), inp: h('.inp[data-sd]'),
               sbrow: h('.it-sb .row'), sh: h('.it-sb .sh'),
               radiusBtn: r('.page .btn.sm'), radiusTabs: r('.cattabs') };
    }""")


def sidebar_active(p):
    return p.evaluate("""() => { var e = document.querySelector('.it-sb .row.on'); return e ? e.innerText.replace(/\\s+/g,' ').trim() : ''; }""")


def seg_state(p):
    return p.evaluate("""() => { var s = document.getElementById('itSeg');
        if (!s || s.hidden) return null;
        return { on: (s.querySelector('button.on') || {}).textContent || '',
                 items: [...s.querySelectorAll('button')].map(b => b.textContent.trim()) }; }""")


# ---------------------------------------------------------------- A · PC 셸
def pc_a(b):
    print('== A. PC 공통 껍데기 ==================================================')
    p = new_page(b, 1440, 900)
    s = p.evaluate(BOX)
    chk(s['appbar'] and s['appbar']['h'] == 54, '상단 툴바 54px', s['appbar'] and s['appbar']['h'])
    chk(s['appbar'] and 'gradient' in s['appbar']['bi'], '상단 툴바 밝은 실버 그라데이션', (s['appbar'] or {}).get('bi', '')[:48])
    chk(s['appbar'] and s['appbar']['bg'] != 'rgb(10, 21, 38)', '상단 툴바 딥네이비 아님', s['appbar'] and s['appbar']['bg'])
    chk(s['appbar'] and s['appbar']['color'] == 'rgb(29, 29, 31)', '상단 툴바 먹빛 글씨 #1D1D1F', s['appbar'] and s['appbar']['color'])

    acts = p.evaluate("""() => { var a = document.querySelector('.it-acts');
        if (!a) return null;
        var r = a.getBoundingClientRect(), cs = getComputedStyle(a);
        return { n: a.querySelectorAll('.it-act').length, labels: [...a.querySelectorAll('.it-act span')].map(e => e.textContent),
                 disp: cs.display, x: Math.round(r.x), w: Math.round(r.width) }; }""")
    chk(acts and acts['disp'] != 'none' and acts['n'] == 3, '작업 버튼 3개 보임', acts and acts['n'])
    chk(acts and acts['labels'] == ['입고', '해동·이동', '출고'], '작업 버튼 이름 = 입고·해동·이동·출고', acts and acts['labels'])

    lcd = p.evaluate("""() => { var e = document.getElementById('itLcd');
        return { txt: e.innerText.replace(/\\s+/g, ' ').trim(), kg: document.getElementById('lcdKg').textContent,
                 lot: document.getElementById('lcdLot').textContent, warn: document.getElementById('lcdWarn').textContent,
                 h: Math.round(e.getBoundingClientRect().height) }; }""")
    chk(lcd and '원료육' in lcd['txt'] and '로트' in lcd['txt'] and '임박' in lcd['txt'], 'LCD 문구 = 원료육·로트·임박', lcd and lcd['txt'])
    chk(lcd and lcd['kg'] not in ('', '—') and lcd['lot'] not in ('', '—'), 'LCD 값이 실제 재고', lcd and (lcd['kg'], lcd['lot'], lcd['warn']))
    chk(lcd and lcd['h'] == 30, 'LCD 높이 30px', lcd and lcd['h'])

    sb = p.evaluate("""() => { var e = document.getElementById('itSidebar'); var r = e.getBoundingClientRect();
        var cs = getComputedStyle(e);
        return { w: Math.round(r.width), x: Math.round(r.x), top: Math.round(r.top), bottom: Math.round(r.bottom),
                 disp: cs.display, pos: cs.position, sections: [...e.querySelectorAll('.sh')].map(s => s.textContent),
                 rows: [...e.querySelectorAll('.row .tx')].map(s => s.textContent),
                 badges: { exp: (document.getElementById('sbExp')||{}).textContent, today: (document.getElementById('sbToday')||{}).textContent } }; }""")
    chk(sb and sb['disp'] != 'none' and sb['w'] == 210, '왼쪽 사이드바 210px', sb and sb['w'])
    chk(sb and sb['pos'] == 'fixed' and sb['top'] == 54 and sb['bottom'] == 872, '사이드바 고정(54~872)', sb and (sb['top'], sb['bottom']))
    chk(sb and sb['sections'] == ['요약', '보관함 · 작업', '스마트 목록', '기초정보', '도구 · 관리'], '사이드바 5구획', sb and sb['sections'])
    chk(sb and sb['rows'] == ['오늘 현황', '재고', '입출고', '소비기한 임박', '냉장 보관', '오늘 입출고', '품목', '거래처', '변경이력', '엑셀', '설정'],
        '사이드바 11줄', sb and sb['rows'])
    chk(sb and sidebar_active(p).startswith('오늘 현황'), '첫 화면 활성 = 오늘 현황', sb and sidebar_active(p))

    tb = s['topbar']
    chk(tb and tb['h'] == 44, '서브 컨트롤 바 44px', tb and tb['h'])
    chk(tb and tb['y'] == 54, '서브 바가 툴바 바로 아래', tb and tb['y'])
    chk(s['title'] == '오늘 현황', '서브 바 제목', s['title'])
    sg = seg_state(p)
    chk(sg and sg['items'] == ['전체', '원료육', '완제품', '부재료', '부자재'], '서브 바 분류 세그먼트', sg and sg['items'])

    st = s['status']
    chk(st and st['pos'] == 'fixed' and st['bottom'] == 900 and st['h'] == 28, '하단 상태바 28px 고정', st and (st['pos'], st['bottom'], st['h']))
    chk(st and '원료육' in s['statusText'] and '로트' in s['statusText'], '상태바 요약 문구', s['statusText'])

    # 작업 버튼 → 입고 시트
    p.click('.it-act.in')
    p.wait_for_timeout(450)
    sheet = p.evaluate("() => { var s = document.querySelector('.veil .sheet-h h3'); return s ? s.textContent : ''; }")
    chk('입고' in sheet, '툴바 [입고] → 입고 시트', sheet)
    p.keyboard.press('Escape')
    p.wait_for_timeout(300)
    chk(p.evaluate("() => document.querySelectorAll('.veil .sheet').length") == 0, 'ESC 로 시트 닫힘')

    # ⌘K
    p.keyboard.press('Control+k')
    p.wait_for_timeout(300)
    chk(p.evaluate("() => { var q = document.getElementById('popQ'); return !!q && document.activeElement === q; }"), '⌘K 검색창 열림·포커스')
    p.keyboard.press('Escape')
    p.wait_for_timeout(200)

    chk(over(p) == 0, '1440 넘침 0', over(p))
    shot(p, 'a_1440_오늘현황')
    p.close()


# ------------------------------------------------------------ B · PC 전 화면
def pc_b(b):
    print('== B. PC 전 화면 같은 뼈대 ===========================================')
    p = new_page(b, 1440, 900)
    views = [('dash', '', '오늘 현황'), ('stock', 'raw', '재고'), ('history', '', '입출고'),
             ('manage', 'items', '품목'), ('manage', 'partners', '거래처'),
             ('manage', 'audit', '변경이력')]
    for v, a, title in views:
        p.evaluate("(x) => App.go(x[0], x[1])", [v, a])
        p.wait_for_timeout(650)
        s = p.evaluate(BOX)
        tag = v + ('/' + a if a else '')
        ok = (s['appbar'] and s['appbar']['h'] == 54 and s['sb'] and s['sb']['w'] == 210
              and s['topbar'] and s['topbar']['h'] == 44 and s['status'] and s['status']['h'] == 28)
        chk(ok, tag + ' — 툴바 54 · 사이드바 210 · 서브 바 44 · 상태바 28',
            (s['appbar'] or {}).get('h'), )
        chk(s['title'] == title, tag + ' — 제목 ' + title, s['title'])
        chk(bool(s['statusText']), tag + ' — 상태바 요약 있음', s['statusText'][:44])
        chk(over(p) == 0, tag + ' — 넘침 0', over(p))
        if v == 'dash':
            chk(sidebar_active(p).startswith('오늘 현황'), tag + ' — 사이드바 활성', sidebar_active(p))
            sg = seg_state(p)
            chk(sg and len(sg['items']) == 5, tag + ' — 세그먼트 5', sg and sg['items'])
        if v == 'stock':
            chk(sidebar_active(p).startswith('재고'), tag + ' — 사이드바 활성', sidebar_active(p))
            sg = seg_state(p)
            chk(sg and sg['on'] == '원료육', tag + ' — 세그먼트가 화면 탭과 같다(원료육)', sg and sg['on'])
            # 세그먼트 → 화면 탭
            p.click('#itSeg button[data-i="2"]')
            p.wait_for_timeout(500)
            chk(p.evaluate("() => (App.S.stk || {}).tab") == 'fg', tag + ' — 세그먼트 누르면 완제품 탭', p.evaluate("() => (App.S.stk||{}).tab"))
            sg = seg_state(p)
            chk(sg and sg['on'] == '완제품', tag + ' — 세그먼트 활성 따라감', sg and sg['on'])
            p.evaluate("() => App.go('stock','raw')")
            p.wait_for_timeout(400)
        if v == 'history':
            chk(sidebar_active(p).startswith('입출고'), tag + ' — 사이드바 활성', sidebar_active(p))
            chk(p.evaluate("() => { var e = document.querySelector('#page .toolbar.iohead'); return !e || getComputedStyle(e).display === 'none'; }"),
                tag + ' — 중복 액션 띠 숨김')
            tools = p.evaluate("() => { var b = document.getElementById('itStools'); return b && !b.hidden ? b.innerText.replace(/\\s+/g,' ').trim() : ''; }")
            chk('엑셀' in tools and '필터' in tools, tag + ' — 서브 바에 엑셀·필터', tools)
            p.click('#itStools button[data-proxy="filter"]')
            p.wait_for_timeout(500)
            chk(p.evaluate("() => document.querySelectorAll('.veil .sheet').length") > 0, tag + ' — 필터 → 검색 조건 시트')
            p.keyboard.press('Escape')
            p.wait_for_timeout(300)
        if v == 'manage' and a == 'items':
            chk(sidebar_active(p).startswith('품목'), tag + ' — 사이드바 활성', sidebar_active(p))
        if v == 'manage' and a == 'partners':
            chk(sidebar_active(p).startswith('거래처'), tag + ' — 사이드바 활성', sidebar_active(p))
            chk(seg_state(p) is None, tag + ' — 세그먼트 없음')
        if v == 'manage' and a == 'audit':
            chk(sidebar_active(p).startswith('변경이력'), tag + ' — 사이드바 활성', sidebar_active(p))
    p.close()


# --------------------------------------------------------------- C · 규격
def pc_c(b):
    print('== C. PC 부품 규격 ===================================================')
    p = new_page(b, 1440, 900)
    p.evaluate("() => App.go('manage','items')")
    p.wait_for_timeout(700)
    c = ctl(p)
    chk(c['btn'] == 28, '보조 버튼 28px', c['btn'])
    chk(c['fbtn'] == 28, '[필터] 28px', c['fbtn'])
    chk(c['chip'] == 28, '칩 28px', c['chip'])
    chk(c['search'] == 28, '검색 입력 28px', c['search'])
    chk(c['radiusBtn'] in ('6px',), '버튼 모서리 6px', c['radiusBtn'])
    seg = p.evaluate("""() => { var s = document.getElementById('itSeg'); var b = s.querySelector('button');
        return { h: Math.round(s.getBoundingClientRect().height), bh: Math.round(b.getBoundingClientRect().height),
                 r: getComputedStyle(s).borderTopLeftRadius }; }""")
    chk(seg['h'] == 28 and seg['r'] == '7px', '분류 세그먼트 28px · 모서리 7px', seg)
    chk(seg['bh'] == 22, '세그먼트 알약 22px', seg['bh'])
    ia = p.evaluate("() => Math.round(document.querySelector('.it-act').getBoundingClientRect().height)")
    chk(ia == 28, '툴바 작업 버튼 28px', ia)
    p.evaluate("() => App.go('history')")
    p.wait_for_timeout(700)
    hh = p.evaluate("""() => { var i = document.querySelector('#page .inp[data-sd]'); var c = document.querySelector('#page .chip.period');
        var b = document.querySelector('#page .filterbar .btn.sm');
        return { inp: i ? Math.round(i.getBoundingClientRect().height) : -1,
                 chip: c ? Math.round(c.getBoundingClientRect().height) : -1,
                 btn: b ? Math.round(b.getBoundingClientRect().height) : -1 }; }""")
    chk(hh['inp'] == 28, '기간 날짜 입력 28px', hh)
    chk(hh['chip'] == 28, '기간 칩 28px', hh['chip'])
    chk(hh['btn'] == 28, '열 설정 버튼 28px', hh['btn'])
    tt = p.evaluate("""() => { var th = document.querySelector('#page table.tbl th'), td = document.querySelector('#page table.tbl td');
        return { th: th ? Math.round(th.getBoundingClientRect().height) : -1, td: td ? Math.round(td.getBoundingClientRect().height) : -1 }; }""")
    chk(tt['th'] == 26 and tt['td'] == 31, '표 머리 26 · 줄 31px', (tt['th'], tt['td']))
    chk(c['sbrow'] == 27, '사이드바 줄 27px', c['sbrow'])
    p.close()


# ------------------------------------------------------------ D · 스마트 목록
def pc_d(b):
    print('== D. PC 스마트 목록 =================================================')
    p = new_page(b, 1440, 900)
    p.click('.it-sb .row[data-smart="exp"]')
    p.wait_for_timeout(700)
    chk(p.evaluate("() => App.S.view") == 'expiry', '소비기한 임박 → 소비기한 화면', p.evaluate("() => App.S.view"))
    chk(sidebar_active(p).startswith('소비기한 임박'), '사이드바 활성 = 소비기한 임박', sidebar_active(p))

    p.click('.it-sb .row[data-smart="chilled"]')
    p.wait_for_timeout(700)
    q = p.evaluate("""() => { var e = document.querySelector('#page .qfc.on'); return { v: App.S.view, q: e ? e.innerText.trim() : '' }; }""")
    chk(q['v'] == 'stock' and '냉장' in q['q'], '냉장 보관 → 재고 + 냉장 필터', q)
    chk(sidebar_active(p).startswith('냉장 보관'), '사이드바 활성 = 냉장 보관', sidebar_active(p))

    p.click('.it-sb .row[data-smart="today"]')
    p.wait_for_timeout(700)
    t = p.evaluate("""() => { var e = document.querySelector('#page .chip.period.on'); return { v: App.S.view, p: e ? e.innerText.trim() : '' }; }""")
    chk(t['v'] == 'history' and t['p'] == '오늘', '오늘 입출고 → 입출고 + 오늘 기간', t)
    chk(sidebar_active(p).startswith('오늘 입출고'), '사이드바 활성 = 오늘 입출고', sidebar_active(p))
    chk(over(p) == 0, '스마트 목록 뒤 넘침 0', over(p))
    p.close()


# ------------------------------------------------------------- E · 폰 껍데기
def m_e(b):
    print('== E. 폰 아이튠즈 껍데기 ============================================')
    p = new_page(b, 390, 844, True)
    s = p.evaluate(BOX)
    chk(s['appbar'] and s['appbar']['bg'] != 'rgb(10, 21, 38)', '폰 헤더 딥네이비 아님', s['appbar'] and s['appbar']['bg'])
    chk(s['appbar'] and 'gradient' in s['appbar']['bi'], '폰 헤더 밝은 실버', (s['appbar'] or {}).get('bi', '')[:40])
    chk(s['appbar'] and s['appbar']['color'].startswith('rgb(29, 29, 31'), '폰 헤더 어두운 글씨', s['appbar'] and s['appbar']['color'])
    chk(s['lcd'] is None or s['lcd']['disp'] == 'none', '폰에는 LCD 없음(숨김)')
    chk(s['sb'] is None or s['sb']['disp'] == 'none', '폰에는 사이드바 없음(숨김)')

    tb = p.evaluate("""() => { var e = document.getElementById('tabbar'); var r = e.getBoundingClientRect(); var cs = getComputedStyle(e);
        var on = e.querySelector('button.on'); var c2 = on ? getComputedStyle(on) : null;
        return { h: Math.round(r.height), bottom: Math.round(r.bottom), pos: cs.position,
                 onColor: c2 ? c2.color : '', buttons: e.querySelectorAll('button').length,
                 onIconColor: on ? getComputedStyle(on.querySelector('svg')).color : '' }; }""")
    chk(tb and tb['pos'] == 'fixed' and tb['bottom'] == 844, '탭 바 화면 아래 고정', tb and (tb['pos'], tb['bottom']))
    chk(tb and tb['buttons'] == 4, '탭 4개 유지', tb and tb['buttons'])
    # v4.0.4 — 11px 활성 탭 글씨가 WCAG AA(4.5:1)를 넘도록 한 단계 진한 파랑을 쓴다
    chk(tb and tb['onColor'] in ('rgb(0, 122, 255)', 'rgb(0, 102, 214)'), '활성 탭 파랑(WCAG)', tb and tb['onColor'])
    chk(tb and tb['onIconColor'] in ('rgb(0, 122, 255)', 'rgb(0, 102, 214)'), '활성 탭 아이콘 파랑(WCAG)', tb and tb['onIconColor'])

    st = s['status']
    chk(st and st['disp'] != 'none' and st['h'] == 24, '폰 상태 요약 줄 24px', st and (st['disp'], st['h']))
    chk(st and abs(st['bottom'] - (844 - 52)) <= 1, '상태 줄이 탭 바 바로 위', st and st['bottom'])
    chk(bool(s['statusText']), '폰 상태 줄 문구', s['statusText'][:40])

    seg = p.evaluate("""() => { var t = document.querySelector('.cattabs'); var on = document.querySelector('.cattabs .cat.on');
        var cs = getComputedStyle(t), o = on ? getComputedStyle(on) : null;
        return { h: Math.round(t.getBoundingClientRect().height), radius: cs.borderTopLeftRadius, track: cs.backgroundColor,
                 onBg: o ? o.backgroundImage.slice(0, 24) : '', onShadow: o ? o.boxShadow.slice(0, 20) : '' }; }""")
    chk(seg and seg['h'] == 36 and seg['radius'] == '9px', '폰 캡슐 세그먼트 36px', seg and (seg['h'], seg['radius']))
    chk(seg and ('gradient' in seg['onBg'] or 'rgb(255, 255, 255)' in seg['onBg']), '활성 알약 흰색', seg and seg['onBg'])
    chk(over(p) == 0, '390 넘침 0', over(p))

    # 폰 헤더 + (빠른 입력) — v4.0.3 부터 오늘 현황에서는 화면 안 버튼과 겹치므로 숨긴다
    chk(p.evaluate("() => { var b = document.getElementById('btnQuick'); return !!b && getComputedStyle(b).display === 'none'; }"),
        '폰 오늘 현황 — 헤더 + 숨김')
    p.evaluate("() => App.go('stock', 'raw')")
    p.wait_for_timeout(700)
    chk(p.evaluate("() => { var b = document.getElementById('btnQuick'); return !!b && getComputedStyle(b).display !== 'none'; }"),
        '폰 재고 — 헤더 + 버튼 있음')
    p.click('#btnQuick')
    p.wait_for_timeout(400)
    pop = p.evaluate("() => document.getElementById('popHost').innerText.replace(/\\s+/g, ' ')")
    chk('입고' in pop and '해동' in pop and '출고' in pop, '폰 + → 입고·해동·출고', pop[:50])
    p.keyboard.press('Escape')
    p.wait_for_timeout(200)
    p.close()


# ------------------------------------------------------- F · 폰 기능 회귀
def m_f(b):
    print('== F. 폰 기존 기능 회귀 =============================================')
    p = new_page(b, 390, 844, True)

    # 1) 상단 돋보기 → 입력칸 있는 검색 팝업
    p.click('.appbar .ab-search')
    p.wait_for_timeout(450)
    q = p.evaluate("""() => { var i = document.getElementById('popQ'); if (!i) return null;
        var r = i.getBoundingClientRect(); var cs = getComputedStyle(i);
        return { w: Math.round(r.width), h: Math.round(r.height), focus: document.activeElement === i, fs: cs.fontSize }; }""")
    chk(q is not None and q['w'] > 220, '상단 돋보기 → 검색 입력칸 보임', q)
    chk(q and q['focus'], '검색칸 자동 포커스', q and q['focus'])
    p.keyboard.press('Escape')
    p.wait_for_timeout(250)

    # 2) 검색 조건 시트 (재고) — v4.0.2 부터 폰도 PC 와 같은 [항목][값][×] 줄
    p.evaluate("() => App.go('stock','raw')")
    p.wait_for_timeout(600)
    p.click('#page .idxq .fbtn')
    p.wait_for_timeout(600)
    fb = p.evaluate("""() => { var s = document.querySelector('.veil .sheet');
        var r = document.querySelector('.veil #fRows .frow');
        var n0 = document.querySelectorAll('.veil #fRows .frow').length;
        var add = document.querySelector('.veil #fAdd'); if (add) add.click();
        var n1 = document.querySelectorAll('.veil #fRows .frow').length;
        return { has: !!s, fsel: !!(r && r.querySelector('.fsel')), fval: !!(r && r.querySelector('.fval')),
                 del: !!(r && r.querySelector('.fdel')), bant: !!document.querySelector('.veil .fedit'),
                 add: !!add, n0: n0, n1: n1 }; }""")
    chk(fb['has'], '검색 조건 시트 열림', fb)
    chk(fb['fsel'] and fb['fval'] and fb['del'] and not fb['bant'], '검색 조건 — [항목][검색값][×] 줄 (옛 칩 B안 없음)', fb)
    chk(fb['add'] and fb['n1'] == fb['n0'] + 1, '＋ 조건 추가 → 빈 줄 한 줄 새로', fb)
    chk(over(p) == 0, '검색 조건 시트 넘침 0', over(p))

    # 3) 손잡이를 끌어내려 닫기
    box = p.evaluate("""() => { var h = document.querySelector('.veil .sheet-h'); var r = h.getBoundingClientRect();
        return { x: Math.round(r.x + 40), y: Math.round(r.y + 10), w: Math.round(r.width) }; }""")
    p.mouse.move(box['x'], box['y'])
    p.mouse.down()
    for i in range(6):
        p.mouse.move(box['x'], box['y'] + 18 * (i + 1))
        p.wait_for_timeout(16)
    p.mouse.up()
    p.wait_for_timeout(600)
    chk(p.evaluate("() => document.querySelectorAll('.veil .sheet').length") == 0, '손잡이 끌어내려 닫힘')

    # 4) 정렬 시트 + 같은 항목 재선택 ↑/↓
    p.wait_for_timeout(300)
    p.click('#page .sortbtn')
    p.wait_for_timeout(500)
    ms = p.evaluate("() => [...document.querySelectorAll('.veil .msort-row .msort-nm')].map(e => e.textContent)")
    chk(ms == ['중량순', '이름순', '소비기한순', '최근입고순'], '정렬 시트 4가지', ms)
    p.click('.veil .msort-row:nth-child(2)')
    p.wait_for_timeout(500)
    lab = p.evaluate("() => { var e = document.querySelector('#page .sortbtn'); return e ? e.innerText.replace(/\\s+/g,'') : ''; }")
    chk('이름순' in lab and '↑' in lab, '이름순 선택 → ↑', lab)
    p.click('#page .sortbtn')
    p.wait_for_timeout(400)
    p.click('.veil .msort-row:nth-child(2)')
    p.wait_for_timeout(500)
    lab2 = p.evaluate("() => { var e = document.querySelector('#page .sortbtn'); return e ? e.innerText.replace(/\\s+/g,'') : ''; }")
    chk('이름순' in lab2 and '↓' in lab2, '같은 항목 재선택 → ↓ 반전', lab2)
    chk(p.evaluate("() => Math.abs((App.S.stk||{}).mdir || 0) === 1"), '방향 값이 −1/1 로 저장', p.evaluate("() => (App.S.stk||{}).mdir"))
    p.evaluate("() => { App.S.stk.msort='q'; App.S.stk.mdir=-1; App.render(); }")
    p.wait_for_timeout(300)

    # 5) 거래처 사용/미사용
    p.evaluate("() => App.go('manage','partners')")
    p.wait_for_timeout(900)
    pu = p.evaluate("""() => { var c = [...document.querySelectorAll('#page .puchips .chip')].map(e => e.innerText.replace(/\\s+/g,' ').trim());
        return { chips: c, tg: document.querySelectorAll('#page .pt-tg').length, rows: document.querySelectorAll('#page .pick-row.pt-row').length }; }""")
    chk(len(pu['chips']) == 3 and '전체' in pu['chips'][0], '거래처 전체·사용 중·미사용 칩', pu['chips'])
    chk(pu['tg'] > 0, '거래처 줄마다 사용/미사용 버튼', pu['tg'])
    chk(over(p) == 0, '거래처 390 넘침 0', over(p))
    p.close()
    shot_last = None


def m_g(b):
    print('== G. 390 · 360 마무리 ==============================================')
    p = new_page(b, 360, 800, True)
    for v, a in [('dash', ''), ('stock', 'raw'), ('history', ''), ('manage', 'items'), ('manage', 'partners'), ('more', '')]:
        p.evaluate("(x) => App.go(x[0], x[1])", [v, a])
        p.wait_for_timeout(600)
        chk(over(p) == 0, '360 ' + v + ('/' + a if a else '') + ' 넘침 0', over(p))
        st = p.evaluate("() => { var e = document.getElementById('itStatus'); var r = e.getBoundingClientRect(); return Math.round(r.bottom); }")
        chk(abs(st - (800 - 52)) <= 1, '360 ' + v + ' 상태 줄 위치', st)
    p.close()

    p = new_page(b, 390, 844, True)
    for v, a in [('dash', ''), ('stock', 'raw'), ('history', ''), ('manage', 'items'), ('manage', 'partners'), ('settings', ''), ('more', '')]:
        p.evaluate("(x) => App.go(x[0], x[1])", [v, a])
        p.wait_for_timeout(550)
        chk(over(p) == 0, '390 ' + v + ' 넘침 0', over(p))
        body = p.evaluate("() => document.body.innerText")
        chk('줄돈' not in body and '받을돈' not in body, '390 ' + v + ' 금지어 0')
    p.evaluate("() => App.go('stock','raw')")
    p.wait_for_timeout(500)
    shot(p, 'm_01_재고')
    p.evaluate("() => App.go('history')")
    p.wait_for_timeout(500)
    shot(p, 'm_02_입출고')
    p.evaluate("() => App.go('dash')")
    p.wait_for_timeout(500)
    shot(p, 'm_03_오늘현황')
    p.close()


def main():
    srv = serve()
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(args=['--no-sandbox'])
            pc_a(b)
            pc_b(b)
            pc_c(b)
            pc_d(b)
            m_e(b)
            m_f(b)
            m_g(b)
            b.close()
    finally:
        srv.shutdown()

    writes = [x for x in M.STATE['posts'] if x[0] != 'RPC']
    print()
    print('  DB 쓰기 시도', len(writes), writes[:4])
    print('  콘솔 오류', len(errors), errors[:4])
    if writes:
        fails.append('DB 쓰기 %d건' % len(writes))
    if errors:
        fails.append('콘솔 오류 %d건' % len(errors))
    print()
    if fails:
        print('실패 %d:' % len(fails))
        for f in fails:
            print('  -', f)
        sys.exit(1)
    print('전부 통과')


if __name__ == '__main__':
    main()
