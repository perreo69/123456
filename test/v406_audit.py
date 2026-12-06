# -*- coding: utf-8 -*-
"""v4.0.6 입력칸 포커스 링 전수 조사 — 어떤 입력칸이 «이중 테두리» 를 그리는지 찾는다.

  LD_LIBRARY_PATH=/workspace/tool-results/chromelibs python3 test/v406_audit.py [URL]

· 실서버(기본) 또는 로컬 주소. 로그인은 perreo@nate.com (읽기 전용 — 저장 버튼은 누르지 않는다)
· 각 화면·팝업·시트의 input/select/textarea 를 실제로 focus() 한 뒤
  자기 자신의 outline·box-shadow·border 와 «테두리를 그리는 조상 래퍼» 를 함께 읽는다.
· 래퍼가 테두리를 그리는데 안쪽 입력칸도 outline/그림자를 그리면 double 로 기록.
"""
import json
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://perreo69.github.io/123456/?v=20261206_4'

PROBE = r"""
() => {
  const out = [];
  const sel = 'input, select, textarea';
  const vis = (e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none' && s.opacity !== '0'; };
  const draws = (s) => {
    const bw = ['Top','Right','Bottom','Left'].map(k => parseFloat(s['border'+k+'Width']) || 0);
    const hasB = bw.some(x => x > 0) && s.borderTopStyle !== 'none' || s.borderBottomStyle !== 'none';
    const hasShadow = s.boxShadow && s.boxShadow !== 'none';
    const bg = s.backgroundColor && !/rgba\(0, 0, 0, 0\)|transparent/.test(s.backgroundColor);
    return { hasB, hasShadow, bg, r: s.borderTopLeftRadius };
  };
  const path = (e) => {
    const p = [];
    let n = e;
    for (let i = 0; i < 3 && n && n !== document.body; i++) {
      p.push(n.tagName.toLowerCase() + (n.id ? '#' + n.id : '') +
        (n.className && typeof n.className === 'string' ? '.' + n.className.trim().split(/\s+/).join('.') : ''));
      n = n.parentElement;
    }
    return p.join(' < ');
  };
  document.querySelectorAll(sel).forEach((e) => {
    if (!vis(e)) return;
    const before = document.activeElement;
    try { e.focus({ preventScroll: true }); } catch (x) { return; }
    const s = getComputedStyle(e);
    const ow = parseFloat(s.outlineWidth) || 0;
    const outline = s.outlineStyle !== 'none' && ow > 0;
    const shadow = s.boxShadow && s.boxShadow !== 'none';
    const own = draws(s);
    let wrap = null, wn = e.parentElement;
    for (let i = 0; i < 3 && wn && wn !== document.body; i++) {
      const ws = getComputedStyle(wn);
      const wd = draws(ws);
      if (wd.hasB || wd.hasShadow) { wrap = { el: wn, s: ws, d: wd }; break; }
      wn = wn.parentElement;
    }
    out.push({
      tag: e.tagName.toLowerCase(),
      type: e.type || '',
      id: e.id || '',
      cls: (typeof e.className === 'string' ? e.className : ''),
      path: path(e),
      outline: outline, ow: ow, ostyle: s.outlineStyle, ocolor: s.outlineColor, ooffset: s.outlineOffset,
      shadow: shadow ? s.boxShadow : '',
      ownBorder: own.hasB, ownRadius: own.r,
      wrapPath: wrap ? path(wrap.el) : '',
      wrapBorder: wrap ? wrap.d.hasB : false,
      wrapShadow: wrap ? (wrap.d.hasShadow ? wrap.s.boxShadow : '') : '',
      wrapFocusWithin: wrap ? (wrap.el.matches(':focus-within') ? getComputedStyle(wrap.el).boxShadow : '') : '',
      double: !!(wrap && (wrap.d.hasB) && (outline || (shadow && wrap.d.hasShadow)))
    });
    if (before && before.focus) { try { before.focus({ preventScroll: true }); } catch (x) {} }
  });
  return out;
}
"""

SCREENS = [('dash', ''), ('stock', 'all'), ('stock', 'raw'), ('stock', 'fg'), ('history', ''),
           ('history', 'raw'), ('manage', 'items'), ('manage', 'partners'), ('manage', 'audit'),
           ('settings', ''), ('excel', 'import'), ('more', ''), ('expiry', 'all')]


def main():
    report = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--no-sandbox'])
        for w, h, mob in [(1440, 900, False), (390, 844, True)]:
            key = '%dx%d' % (w, h)
            p = b.new_page(viewport={'width': w, 'height': h}, is_mobile=mob, has_touch=mob,
                           user_agent=('Mozilla/5.0 (Linux; Android 14; SM-S918N) AppleWebKit/537.36 (KHTML, like Gecko) '
                                       'SamsungBrowser/25.0 Chrome/121.0.0.0 Mobile Safari/537.36') if mob else None)
            p.goto(URL, wait_until='domcontentloaded')
            p.wait_for_timeout(800)
            p.fill('#liEmail', 'perreo@nate.com')
            p.fill('#liPw', '123456')
            p.click('#btnLogin')
            p.wait_for_selector('#appView:not(.hidden)', timeout=120000)
            for _ in range(60):
                if p.evaluate("() => (window.App && App.S.booted) ? App.S.ST.lots.length : 0") > 0:
                    break
                p.wait_for_timeout(400)
            p.wait_for_timeout(1500)

            rows = []
            for v, a in SCREENS:
                p.evaluate("(x) => App.go(x[0], x[1])", [v, a])
                p.wait_for_timeout(700)
                got = p.evaluate(PROBE)
                rows += [dict(x, screen=v + '/' + a) for x in got]

            # 상단 검색 팝업 (폰 돋보기 / PC ⌘K)
            p.evaluate("() => App.go('dash', '')")
            p.wait_for_timeout(500)
            if mob:
                p.evaluate("() => document.querySelector('.ab-search').click()")
            else:
                p.keyboard.press('Control+k')
            p.wait_for_timeout(800)
            rows += [dict(x, screen='pop-search') for x in p.evaluate(PROBE)]
            p.keyboard.press('Escape')
            p.wait_for_timeout(300)

            # 입고·출고 시트
            for fn, nm in (('App.openIn()', 'sheet-in'), ('App.openOut(null,null)', 'sheet-out'),
                           ('App.openThaw()', 'sheet-thaw')):
                try:
                    p.evaluate('() => ' + fn)
                    p.wait_for_timeout(900)
                    rows += [dict(x, screen=nm) for x in p.evaluate(PROBE)]
                    p.evaluate("() => { var x=document.querySelector('#modalRoot .veil .sheet-x'); if(x) x.click(); }")
                    p.wait_for_timeout(350)
                except Exception as e:
                    print('  skip', nm, e)

            # 폰 메뉴 시트
            if mob:
                p.evaluate("() => document.getElementById('mMenu').click()")
                p.wait_for_timeout(700)
                rows += [dict(x, screen='menu-sheet') for x in p.evaluate(PROBE)]
                p.evaluate("() => { var x=document.querySelector('#modalRoot .veil .sheet-x'); if(x) x.click(); }")
                p.wait_for_timeout(300)

            # 검색 조건 필터 시트
            try:
                p.evaluate("() => { var b=document.querySelector('[data-act=fOpen]'); if(b) b.click(); }")
                p.wait_for_timeout(800)
                rows += [dict(x, screen='filter-sheet') for x in p.evaluate(PROBE)]
                p.evaluate("() => { var x=document.querySelector('#modalRoot .veil .sheet-x'); if(x) x.click(); }")
            except Exception:
                pass

            report[key] = rows
            p.close()
        b.close()

    if len(sys.argv) > 2:
        open(sys.argv[2], 'w', encoding='utf-8').write(json.dumps(report, ensure_ascii=False))
    print()
    for k, rows in report.items():
        dbl = [r for r in rows if r['double']]
        outl = [r for r in rows if r['outline']]
        print('== %s — 입력칸 %d개 · outline 그리는 칸 %d · 이중 테두리 %d' % (k, len(rows), len(outl), len(dbl)))
        seen = set()
        for r in dbl:
            sig = r['path']
            if sig in seen:
                continue
            seen.add(sig)
            print('   [DOUBLE] %-28s %s' % (r['screen'], sig))
        for r in outl:
            if r['double']:
                continue
            print('   [outline] %-27s %s  (w=%s %s)' % (r['screen'], r['path'], r['ow'], r['ostyle']))


if __name__ == '__main__':
    main()
