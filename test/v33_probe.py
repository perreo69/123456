# -*- coding: utf-8 -*-
"""실서버 읽기 전용 데이터 탐침 — 원산지·육류·업체 분포만 본다 (쓰기 0)."""
import os
os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright

URL = 'https://perreo69.github.io/123456/?v=20261203_2'

with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={'width': 1440, 'height': 900})
    page.goto(URL, wait_until='domcontentloaded')
    page.wait_for_timeout(800)
    page.fill('#liEmail', 'perreo@nate.com')
    page.fill('#liPw', '123456')
    page.click('#btnLogin')
    page.wait_for_selector('#appView:not(.hidden)', timeout=45000)
    for _ in range(80):
        if page.evaluate("() => (window.App && App.S.booted) ? App.S.ST.lots.length : 0") > 0:
            break
        page.wait_for_timeout(400)
    page.wait_for_timeout(1500)
    print(page.evaluate("""() => {
      var lots = App.S.ST.lots, m = {}, mt = {}, v = {};
      lots.forEach(l => { if ((l.fq+l.cq) <= 0.004) return;
        if (l.o) m[l.o] = (m[l.o]||0)+1;
        if (l.mt) mt[l.mt] = (mt[l.mt]||0)+1;
        if (l.v) v[l.v] = (v[l.v]||0)+1; });
      var top = o => Object.keys(o).sort((a,b)=>o[b]-o[a]).slice(0,8).map(k=>k+':'+o[k]);
      return {lots: lots.length, origin: top(m), meat: top(mt), vendor: top(v),
              fps: App.S.FP.fps.length, partners: (App.partnerRows()||[]).length};
    }"""))
    b.close()
