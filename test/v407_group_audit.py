# -*- coding: utf-8 -*-
"""ERP «버튼 묶음» 폭 전수 조사(넓게) — .seg 뿐 아니라 테두리를 두른 버튼 묶음 전부.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v407_group_audit.py

  판정: 테두리(border)를 두른 상자 안에 버튼이 2개 이상인데
        «상자 안쪽 폭 - 버튼 폭 합» 이 8px 을 넘으면 오른쪽에 빈 자리가 남은 비대칭 묶음.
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
import v34_mock as M  # noqa

PORT = 8854
BASE = 'http://127.0.0.1:%d/index.html' % PORT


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
    p.wait_for_timeout(520)


def open_sheet(p, kind, arg=''):
    """시트 열기 — 실제 버튼을 눌러 연다(없으면 evaluate)."""
    try:
        if kind == 'in':
            p.evaluate("() => App.openIn()")
        elif kind == 'out':
            p.evaluate("() => App.openOut(null, null)")
        elif kind == 'thaw':
            p.evaluate("() => App.openThaw()")
    except Exception as e:
        print('   시트 못 엶', kind, e)
    p.wait_for_timeout(900)


def close(p):
    for _ in range(4):
        if not p.evaluate("() => document.querySelectorAll('#modalRoot .veil .sheet, #modalRoot .veil .dlg, #modalRoot .veil .modal').length"):
            return
        p.evaluate("() => { var x = document.querySelector('#modalRoot .veil .sheet-x, #modalRoot .veil [data-x=cancel]'); if (x) x.click(); }")
        p.wait_for_timeout(300)


PROBE = r"""
() => {
  const out = [];
  const vis = (e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const btns = [...document.querySelectorAll('button')].filter(vis);
  const groups = new Set();
  btns.forEach((b) => {
    let e = b.parentElement, depth = 0;
    while (e && depth < 3) {
      const kids = [...e.children].filter((c) => c.tagName === 'BUTTON' && vis(c));
      const s = getComputedStyle(e);
      const border = (parseFloat(s.borderTopWidth) || 0) > 0 || (parseFloat(s.borderLeftWidth) || 0) > 0;
      if (kids.length >= 2 && border) { groups.add(e); break; }
      if (e.tagName === 'LABEL' || e.classList.contains('field')) break;
      e = e.parentElement; depth++;
    }
  });
  groups.forEach((g) => {
    const gs = getComputedStyle(g), gr = g.getBoundingClientRect();
    const kids = [...g.children].filter((c) => c.tagName === 'BUTTON' && vis(c));
    const bw = kids.map((b) => Math.round(b.getBoundingClientRect().width));
    const inner = gr.width - (parseFloat(gs.borderLeftWidth) || 0) - (parseFloat(gs.borderRightWidth) || 0)
                  - (parseFloat(gs.paddingLeft) || 0) - (parseFloat(gs.paddingRight) || 0);
    const gap = parseFloat(gs.columnGap || gs.gap) || 0;
    const sum = bw.reduce((s, x) => s + x, 0) + gap * Math.max(0, kids.length - 1);
    out.push({ cls: g.className || g.tagName, labels: kids.map((b) => b.innerText.replace(/\s+/g, ' ').trim()),
               widths: bw, box: Math.round(inner), sum: Math.round(sum), empty: Math.round(inner - sum),
               host: (g.closest('.sheet, .menupage, .toolbar, main') || {}).className || '' });
  });
  return out;
}
"""

SCREENS = [('dash', ''), ('stock', 'all'), ('history', ''), ('manage', 'items'), ('manage', 'partners'),
           ('manage', 'audit'), ('settings', ''), ('excel', 'import'), ('expiry', 'all'), ('more', '')]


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
                for r in p.evaluate(PROBE):
                    r['where'] = '%s %s/%s' % (tag, v, a)
                    rows.append(r)
            for kind in ('in', 'out', 'thaw'):
                open_sheet(p, kind)
                for r in p.evaluate(PROBE):
                    r['where'] = '%s %s시트' % (tag, kind)
                    rows.append(r)
                close(p)
            # 품목 · 거래처 수정/등록 시트
            goto(p, 'manage', 'items')
            p.evaluate("() => { const r = document.querySelector('.pick-row, .it-row, tbody tr'); if (r) r.click(); }")
            p.wait_for_timeout(800)
            for r in p.evaluate(PROBE):
                r['where'] = '%s 품목수정' % tag
                rows.append(r)
            close(p)
            goto(p, 'manage', 'partners')
            p.evaluate("() => { const r = document.querySelector('.pick-row, .it-row, tbody tr'); if (r) r.click(); }")
            p.wait_for_timeout(800)
            for r in p.evaluate(PROBE):
                r['where'] = '%s 거래처수정' % tag
                rows.append(r)
            close(p)
            p.close()
        b.close()
    srv.shutdown()

    seen, uniq = set(), []
    for r in rows:
        k = (r['where'], r['cls'], tuple(r['labels']))
        if k in seen:
            continue
        seen.add(k)
        uniq.append(r)
    print('묶음 %d개 (중복 제거 %d)' % (len(rows), len(uniq)))
    bad = [r for r in uniq if r['empty'] > 8]
    for r in uniq:
        if r['empty'] > 8:
            print('  <== %-28s %-22s %-34s 칸 %4d 합 %4d 빈 %4d' % (r['where'][:28], r['cls'][:22],
                                                                '/'.join(r['labels'])[:34], r['box'], r['sum'], r['empty']))
    print('빈 자리 > 8px : %d건' % len(bad))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
