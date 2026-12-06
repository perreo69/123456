# -*- coding: utf-8 -*-
"""ERP v4.0.7 모의 테스트 — 가짜 Supabase, 운영 데이터는 건드리지 않는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v407_mock.py

v4.0.7 에서 고친 것:
A. 서명 두 줄 — 「Built by LCP」 아래 「AI-assisted development」, 그 아래 버전.
   PC 사이드바 · 폰 ≡ 메뉴 시트 하단 · 폰 더보기 하단 세 곳, 글자 그대로.
B. 두 줄의 톤 — by 600 · sub 400(더 연한 회색) · 버전이 두 줄 아래.
C. 버전 v4.0.7 · 캐시 토큰 20261206_5 가 한 값. 옛 값(v4.0.6 · 20261206_4) 0.
D. 4폭 전 화면 가로 넘침 0 · 금지어 0 · 콘솔 오류 0.
"""
import os
import re
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v34_mock as M  # noqa

PORT = 8852
BASE = 'http://127.0.0.1:%d/index.html' % PORT
OUT = '/workspace/downloads/erp-v4-0-7-모의'
os.makedirs(OUT, exist_ok=True)
VER = 'v4.0.7'
TOKEN = '20261206_5'
BY = 'Built by LCP'
SUB = 'AI-assisted development'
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
    p.route('**/gzufnyglmvgzqlpek.supabase.co/**', M.handler)
    p.route('**/gzufnyglmvgzqltepock.supabase.co/**', M.handler)
    p.goto(BASE, wait_until='domcontentloaded')
    p.wait_for_timeout(400)
    M.login(p)
    return p


def over(p):
    return p.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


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
    p.wait_for_timeout(600)


def shot(p, name):
    p.screenshot(path=OUT + '/' + name + '.png')


BLOCK = r"""
() => {
  const f = [...document.querySelectorAll('.lcp-foot')].find((e) => {
    const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1;
  });
  if (!f) return null;
  const kids = [...f.children];
  const line = (e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return { t: e.innerText.replace(/\s+/g, ' ').trim(), top: r.top, bottom: r.bottom, left: r.left,
             right: r.right, wgt: s.fontWeight, col: s.color, size: s.fontSize }; };
  const rows = kids.map(line);
  const r = f.getBoundingClientRect();
  return { lines: rows.map((x) => x.t), order: rows.map((x) => Math.round(x.top)),
           by: rows[0], sub: rows[1], ver: rows[2],
           inside: r.left >= -1 && r.right <= innerWidth + 1 && r.bottom <= innerHeight + 1,
           over: document.documentElement.scrollWidth - innerWidth,
           align: rows.map((x) => Math.round(x.left)) };
}
"""


def check_block(p, tag, where, version_inside=True):
    d = p.evaluate(BLOCK)
    chk(bool(d), '%s %s — 서명 블록이 있다' % (tag, where))
    if not d:
        return
    chk(d['lines'][:2] == [BY, SUB], '%s %s — 두 줄 글자 그대로' % (tag, where), d['lines'])
    if version_inside:
        chk(VER in d['ver']['t'], '%s %s — 셋째 줄이 버전(%s)' % (tag, where, VER), d['ver']['t'])
        chk(d['order'][0] < d['order'][1] < d['order'][2], '%s %s — by → sub → 버전 순서' % (tag, where), d['order'])
        chk(len(set(d['align'])) == 1, '%s %s — 세 줄 왼쪽 정렬이 같다' % (tag, where), d['align'])
        ver = d['ver']
    else:
        chk(d['order'][0] < d['order'][1], '%s %s — by → sub 순서' % (tag, where), d['order'])
        chk(len(set(d['align'][:2])) == 1, '%s %s — 두 줄 왼쪽 정렬이 같다' % (tag, where), d['align'])
        ver = p.evaluate("() => { const f = document.querySelector('.it-sb .sbfoot'); return f ? f.innerText.trim() : ''; }")
        chk(VER in ver, '%s %s — 그 아래 버전 %s' % (tag, where, VER), ver)
    chk(d['by']['wgt'] == '600', '%s %s — Built by LCP 굵기 600' % (tag, where), d['by']['wgt'])
    chk(d['sub']['wgt'] == '400', '%s %s — AI-assisted development 굵기 400' % (tag, where), d['sub']['wgt'])
    chk(d['by']['col'] != d['sub']['col'], '%s %s — 두 줄 색이 다르다(sub 이 더 연함)' % (tag, where),
        (d['by']['col'], d['sub']['col']))
    chk(d['inside'], '%s %s — 서명이 화면 안' % (tag, where), d)
    chk(d['over'] <= 0, '%s %s — 가로 넘침 0' % (tag, where), d['over'])


# ---------------------------------------------------------------- A·B
def a_signature(b):
    print('== A·B. 서명 배치 · 톤')
    for w, h in [(1440, 900), (1280, 800)]:
        tag = 'PC%d' % w
        p = new_page(b, w, h)
        goto(p, 'dash', '')
        check_block(p, tag, '사이드바', version_inside=False)
        s = p.evaluate("""() => {
            const sb = document.querySelector('.it-sb');
            const sign = sb.querySelector('.sbsign'), foot = sb.querySelector('.sbfoot');
            if (!sign || !foot) return null;
            const r1 = sign.getBoundingClientRect(), r2 = foot.getBoundingClientRect();
            return { foot: foot.innerText.trim(), above: r1.bottom <= r2.top + 1,
                     sbOver: sb.scrollHeight - sb.clientHeight };
        }""")
        chk(s and VER in s['foot'], '%s — 사이드바 버전 %s' % (tag, VER), s and s['foot'])
        chk(s and s['above'], '%s — 서명 두 줄이 버전 위' % tag, s)
        chk(s and s['sbOver'] <= 0, '%s — 사이드바 세로 스크롤 0' % tag, s and s['sbOver'])
        if w == 1440:
            shot(p, 'pc1440_사이드바_LCP')
        p.close()

    for w, h in [(390, 844), (360, 780)]:
        tag = '폰%d' % w
        p = new_page(b, w, h, True)
        goto(p, 'dash', '')
        p.evaluate("() => document.getElementById('mMenu').click()")
        p.wait_for_timeout(750)
        m = p.evaluate(BLOCK)
        chk(m and m['lines'][:2] == [BY, SUB], '%s 메뉴시트 — 두 줄' % tag, m and m['lines'])
        chk(m and VER in m['ver']['t'] and m['order'][0] < m['order'][1] < m['order'][2],
            '%s 메뉴시트 — by → sub → 버전' % tag, m and (m['lines'], m['order']))
        chk(m and m['inside'], '%s 메뉴시트 — 시트 안 제자리' % tag, m)
        if w == 390:
            shot(p, 'm390_메뉴시트_LCP')
        close(p)

        goto(p, 'more', '')
        check_block(p, tag, '더보기')
        if w == 390:
            shot(p, 'm390_더보기_LCP')
        p.close()


# ---------------------------------------------------------------- C
def c_version(b):
    print('== C. 버전 %s · 캐시 토큰 %s' % (VER, TOKEN))
    html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    chk(html.count(TOKEN) >= 20, 'index.html ?v=%s (링크 전부)' % TOKEN, html.count(TOKEN))
    chk('20261206_4' not in html, 'index.html 에 옛 토큰 0')
    chk('v4.0.6' not in html, 'index.html 에 옛 버전 0')
    for fn in ('ui-v34.js', 'ui-v40.js', 'ui-more.js', 'itunes.css'):
        body = open(os.path.join(ROOT, fn), encoding='utf-8').read()
        code = re.sub(r'/\*[\s\S]*?\*/', '', body)
        code = re.sub(r'(?m)^\s*//.*$', '', code)
        chk('v4.0.6' not in code, '%s — 코드에 옛 버전 0 (주석 제외)' % fn,
            [l for l in code.splitlines() if 'v4.0.6' in l][:2])

    p = new_page(b, 1440, 900)
    chk(VER in p.evaluate("() => (document.querySelector('.sbfoot')||{}).innerText||''"), 'C — .sbfoot 에 ' + VER)
    goto(p, 'settings', '')
    st = p.evaluate("() => (document.getElementById('stLeft')||{}).innerText || ''")
    chk(VER in st, 'C — 설정 상태바 버전', st)
    links = p.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet],script[src],img[src],link[rel=icon]')]"
                       ".map(e => e.getAttribute('href') || e.getAttribute('src'))")
    bad = [u for u in links if u and 'fonts.googleapis.com' not in u and TOKEN not in u]
    chk(not bad, 'C — css·js·로고 전부 ?v=' + TOKEN, bad[:3])
    body = p.evaluate("() => document.body.innerText")
    chk(body.count(SUB) == 1, 'C — 화면에 AI-assisted development 한 번(사이드바)', body.count(SUB))
    p.close()


# ---------------------------------------------------------------- D
def d_sweep(b):
    print('== D. 4폭 전 화면 넘침 · 금지어 · 서명 한 벌')
    SCREENS = [('dash', ''), ('stock', 'all'), ('stock', 'raw'), ('stock', 'fg'), ('stock', 'mat'), ('stock', 'sub'),
               ('history', ''), ('history', 'raw'), ('manage', 'items'), ('manage', 'partners'),
               ('manage', 'audit'), ('settings', ''), ('excel', 'import'), ('more', ''), ('expiry', 'all')]
    DUP = r"""
    () => {
      const bad = [];
      document.querySelectorAll('.lcp-foot').forEach((f) => {
        const r = f.getBoundingClientRect();
        if (r.width < 2 || r.height < 2) return;
        const t = f.innerText.replace(/\s+/g, ' ').trim();
        if (t.split('Built by LCP').length - 1 !== 1 || t.split('AI-assisted development').length - 1 !== 1)
          bad.push(t);
      });
      return bad;
    }
    """
    for w, h, mob in [(1440, 900, False), (1280, 800, False), (390, 844, True), (360, 780, True)]:
        p = new_page(b, w, h, mob)
        bad, words, dup = [], [], []
        for v, a in SCREENS:
            goto(p, v, a)
            o = over(p)
            if o > 0:
                bad.append((v, a, o))
            body = p.evaluate("() => document.body.innerText")
            if '줄돈' in body or '받을돈' in body:
                words.append((v, a))
            dd = p.evaluate(DUP)
            if dd:
                dup.append((v, a, dd[:1]))
        chk(not bad, '%dx%d 전 화면 가로 넘침 0' % (w, h), bad[:3])
        chk(not words, '%dx%d 금지어 0' % (w, h), words[:3])
        chk(not dup, '%dx%d 서명 블록마다 두 줄 한 번씩' % (w, h), dup[:3])
        p.close()


SEG = r"""
() => {
  const out = [];
  const vis = (e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none'; };
  document.querySelectorAll('.seg').forEach((g) => {
    if (!vis(g)) return;
    const gs = getComputedStyle(g), gr = g.getBoundingClientRect();
    const btns = [...g.children].filter((c) => c.tagName === 'BUTTON');
    if (!btns.length) return;
    const bw = btns.map((b) => Math.round(b.getBoundingClientRect().width));
    const inner = gr.width - (parseFloat(gs.borderLeftWidth) || 0) - (parseFloat(gs.borderRightWidth) || 0);
    const gap = parseFloat(gs.columnGap || gs.gap) || 0;
    const sum = bw.reduce((s, x) => s + x, 0) + gap * Math.max(0, btns.length - 1);
    out.push({ labels: btns.map((b) => b.innerText.replace(/\s+/g, ' ').trim()), widths: bw,
               empty: Math.round(inner - sum), field: !!g.closest('.field') });
  });
  return out;
}
"""


# ---------------------------------------------------------------- E
def e_segments(b):
    print('== E. 낱말 묶음 폭 — 칸 안 .seg 가 빈 자리 없이 균등하게')
    for w, h, mob in [(1440, 900, False), (390, 844, True)]:
        tag = '%dx%d' % (w, h)
        p = new_page(b, w, h, mob)
        holes = []
        for fn, nm in (('App.openIn()', '입고시트'), ('App.openOut(null,null)', '출고시트'), ('App.openThaw()', '해동시트')):
            p.evaluate('() => ' + fn)
            p.wait_for_timeout(800)
            for g in p.evaluate(SEG):
                if g['field'] and g['empty'] > 4:
                    holes.append((nm, '/'.join(g['labels']), g['empty']))
            if nm == '입고시트':
                seg = p.evaluate("""() => {
                    const f = [...document.querySelectorAll('.field')].find((x) => x.innerText.startsWith('보관'));
                    const b = f && f.querySelectorAll('.seg button');
                    return b && b.length === 2 ? [Math.round(b[0].getBoundingClientRect().width),
                                                  Math.round(b[1].getBoundingClientRect().width)] : null;
                }""")
                chk(seg and abs(seg[0] - seg[1]) <= 1, '%s 입고 「보관」 냉동고·냉장고 50:50' % tag, seg)
                if mob:
                    shot(p, 'm390_입고시트_보관')
            close(p)
        chk(not holes, '%s 칸 안 묶음 빈 자리 0건' % tag, holes[:4])
        p.close()


def main():
    srv = serve()
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        a_signature(b)
        c_version(b)
        d_sweep(b)
        e_segments(b)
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
