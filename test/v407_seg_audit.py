# -*- coding: utf-8 -*-
"""ERP 이 낱말 묶음(.seg · 탭 · 토글) 폭 배분 전수 조사 — 읽기만 한다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v407_seg_audit.py [라벨]

  화면(오늘 현황·재고·입출고·품목·거래처·변경이력·설정·엑셀·더보기·소비기한)과
  시트(입고·출고·해동·검색조건)를 1440 · 390 두 폭에서 열어, 보이는 .seg · .it-seg ·
  .toolbar>.seg · .qc-check .seg 마다 «칸 폭»과 «글자 폭»을 잰다.

  부등(非等) 판정:
    empty  = 묶음 안쪽 폭 - (버튼 폭 합 + 테두리·간격) > 6px   → 오른쪽에 빈 자리가 남는다
    spill  = 버튼 폭 합이 묶음보다 크다(스크롤로 넘침)
  둘 다 0 이면 «버튼이 묶음을 꽉 채운 균등 배분» 이다.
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

PORT = 8853
BASE = 'http://127.0.0.1:%d/index.html' % PORT
LABEL = sys.argv[1] if len(sys.argv) > 1 else 'audit'
OUT = '/workspace/downloads/erp-v4-0-7-전수점검'
os.makedirs(OUT, exist_ok=True)


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def new_page(b, w, h, mobile=False):
    p = b.new_page(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile)
    p.route('**/gzufnyglmvgzqlpek.supabase.co/**', M.handler)
    p.route('**/gzufnyglmvgzqltepock.supabase.co/**', M.handler)
    p.goto(BASE, wait_until='domcontentloaded')
    p.wait_for_timeout(400)
    M.login(p)
    return p


def goto(p, v, a=''):
    p.evaluate("(x) => App.go(x[0], x[1])", [v, a])
    p.wait_for_timeout(550)


def nsheets(p):
    return p.evaluate("() => document.querySelectorAll('#modalRoot .veil .sheet').length")


def close(p):
    for _ in range(4):
        if not nsheets(p):
            return
        p.evaluate("() => { var x = document.querySelector('#modalRoot .veil .sheet-x'); if (x) x.click(); }")
        p.wait_for_timeout(300)


PROBE = r"""
() => {
  const out = [];
  const vis = (e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none'; };
  document.querySelectorAll('.seg, .it-seg').forEach((g) => {
    if (!vis(g)) return;
    const gs = getComputedStyle(g);
    const gr = g.getBoundingClientRect();
    const btns = [...g.children].filter((c) => c.tagName === 'BUTTON' || c.classList.contains('pill'));
    if (!btns.length) return;
    const bw = btns.map((b) => Math.round(b.getBoundingClientRect().width));
    const inner = gr.width - (parseFloat(gs.borderLeftWidth) || 0) - (parseFloat(gs.borderRightWidth) || 0)
                  - (parseFloat(gs.paddingLeft) || 0) - (parseFloat(gs.paddingRight) || 0);
    const gap = parseFloat(gs.columnGap || gs.gap) || 0;
    const sum = bw.reduce((s, x) => s + x, 0) + gap * Math.max(0, btns.length - 1);
    out.push({
      cls: g.className, host: (g.closest('.field, .row, .toolbar, .qc-check, .sheet, main') || {}).className || '',
      labels: btns.map((b) => b.innerText.replace(/\s+/g, ' ').trim()),
      widths: bw, box: Math.round(inner), sum: Math.round(sum),
      empty: Math.round(inner - sum), scroll: g.scrollWidth - g.clientWidth,
      display: gs.display, over: gs.overflowX
    });
  });
  return out;
}
"""

SCREENS = [('dash', ''), ('stock', 'all'), ('stock', 'raw'), ('stock', 'fg'), ('history', ''),
           ('history', 'raw'), ('manage', 'items'), ('manage', 'partners'), ('manage', 'audit'),
           ('settings', ''), ('excel', 'import'), ('more', ''), ('expiry', 'all')]


def collect(p, tag, where, rows):
    for r in p.evaluate(PROBE):
        r['where'] = where
        r['tag'] = tag
        rows.append(r)


def main():
    srv = serve()
    rows = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for w, h, mob in [(1440, 900, False), (390, 844, True)]:
            tag = '%dx%d' % (w, h)
            p = new_page(b, w, h, mob)
            for v, a in SCREENS:
                goto(p, v, a)
                collect(p, tag, '%s/%s' % (v, a), rows)
            # 시트 — 입고 · 출고 · 해동
            for fn, nm in (('App.openIn()', '입고'), ('App.openOut(null,null)', '출고'), ('App.openThaw()', '해동')):
                try:
                    p.evaluate('() => ' + fn)
                    p.wait_for_timeout(850)
                    collect(p, tag, nm + '시트', rows)
                    if mob and nm == '입고':
                        # 원료육 · 비원료육 두 줄 모두 보이게
                        p.screenshot(path=os.path.join(OUT, '%s_in_%s.png' % (LABEL, tag)))
                    close(p)
                except Exception as e:
                    print('   skip', nm, e)
            # 검색 조건 시트
            goto(p, 'stock', 'all')
            p.evaluate("() => { var b=document.querySelector('[data-act=fOpen]'); if (b) b.click(); }")
            p.wait_for_timeout(750)
            if nsheets(p):
                collect(p, tag, '검색조건시트', rows)
                close(p)
            p.close()
        b.close()
    srv.shutdown()

    bad = [r for r in rows if r['empty'] > 6 or r['scroll'] > 0]
    seen, uniq = set(), []
    for r in rows:
        k = (r['tag'], r['where'], r['cls'], tuple(r['labels']))
        if k in seen:
            continue
        seen.add(k)
        uniq.append(r)
    print('묶음 %d개 (중복 제거 %d)' % (len(rows), len(uniq)))
    print('%-46s %-26s %-30s %6s %6s %6s' % ('자리', 'class', '글자', '칸', '합', '빈자리'))
    for r in uniq:
        mark = ' <==' if (r['empty'] > 6 or r['scroll'] > 0) else ''
        print('%-46s %-26s %-30s %6d %6d %6d%s' % (r['where'][:46], r['cls'][:26],
                                                   '/'.join(r['labels'])[:30], r['box'], r['sum'], r['empty'], mark))
    print('\n부등/빈자리 %d건' % len([r for r in uniq if r['empty'] > 6 or r['scroll'] > 0]))
    with open(os.path.join(OUT, 'seg-%s.json' % LABEL), 'w', encoding='utf-8') as f:
        json.dump(uniq, f, ensure_ascii=False, indent=1)
    return 1 if any(r['empty'] > 6 for r in uniq) else 0


if __name__ == '__main__':
    sys.exit(main())
