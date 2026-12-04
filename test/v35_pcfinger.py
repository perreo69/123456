# -*- coding: utf-8 -*-
"""PC 1440 규격 지문(geometry + computed style) 추출 — 개편 전/후 비교용.

  python3 test/v35_pcfinger.py <URL> <out.json>
"""
import json
import os
import sys

os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://localhost:8899/index.html'
OUT = sys.argv[2] if len(sys.argv) > 2 else '/workspace/work/pcfinger_before.json'

SIG = r"""() => {
  function sig(el){
    if(!el) return null;
    var c=getComputedStyle(el), r=el.getBoundingClientRect();
    return {t:(el.innerText||'').trim().replace(/\s+/g,' ').slice(0,24),
            x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height),
            fs:c.fontSize,fw:c.fontWeight,lh:c.lineHeight,pad:c.padding,mar:c.margin,
            bd:c.borderTopWidth+' '+c.borderTopColor,r:c.borderRadius,bg:c.backgroundColor,
            col:c.color,disp:c.display,gap:c.gap};
  }
  function many(sel,n){ return [...document.querySelectorAll(sel)].slice(0,n).map(sig); }
  return {
    appbar: sig(document.querySelector('.appbar')),
    topbar: sig(document.querySelector('.topbar')),
    page: sig(document.querySelector('#page')),
    title: sig(document.querySelector('#pageTitle')),
    iobtns: many('.io-btn',6),
    cattabs: many('.cattabs',4),
    catcells: many('.cattabs .cat',12),
    fbtn: many('.fbtn',4),
    chips: many('.chip',8),
    idx: sig(document.querySelector('.ws .idx')),
    it: many('.ws .it',3),
    itnm: many('.ws .it .nm b',3),
    itkg: many('.ws .it .kg b',3),
    doc: sig(document.querySelector('.ws .doc')),
    doch1: sig(document.querySelector('.doc .tl h1')),
    docbig: sig(document.querySelector('.doc .big')),
    lotrow: many('.doc table.lt tbody tr',2),
    fifo: sig(document.querySelector('.doc .fifo')),
    st: many('.doc .st',4),
    dh34: sig(document.querySelector('.dh34')),
    hstat: many('.dh34 .hstat',4),
    dcard: many('.dcard',2),
    df: many('.df',4),
    mcard: many('.mcard',4),
    toolbar: many('.toolbar',6),
    subtabs: many('.subtabs .stab',4),
    scrollW: document.documentElement.scrollWidth,
    innerW: window.innerWidth
  };
}"""


def ready(page):
    for _ in range(90):
        if page.evaluate("() => (window.App && App.S.booted) ? App.S.ST.lots.length : 0") > 0:
            break
        page.wait_for_timeout(400)
    page.wait_for_timeout(1500)


with sync_playwright() as p:
    b = p.chromium.launch(args=['--no-sandbox'])
    pg = b.new_page(viewport={'width': 1440, 'height': 900})
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until='domcontentloaded')
    pg.wait_for_timeout(600)
    pg.fill('#liEmail', 'perreo@nate.com')
    pg.fill('#liPw', '123456')
    pg.click('#btnLogin')
    pg.wait_for_selector('#appView:not(.hidden)', timeout=90000)
    ready(pg)
    out = {}
    for view, arg in (('dash', ''), ('stock', ''), ('history', ''), ('manage', 'items')):
        pg.evaluate("(a) => App.go(a[0], a[1])", [view, arg])
        pg.wait_for_timeout(1400)
        if view == 'stock':
            pg.click('.ws .ilist .it')
            pg.wait_for_timeout(900)
        out[view] = pg.evaluate(SIG)
        out[view]['err'] = pg.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    with open(OUT, 'w') as f:
        json.dump({'data': out, 'errs': errs}, f, ensure_ascii=False, indent=1)
    print('saved', OUT, 'errors', len(errs))
    b.close()
