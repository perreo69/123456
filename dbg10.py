import os
os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright
URL='https://perreo69.github.io/123456/?v=20261205_6'
with sync_playwright() as pw:
    b=pw.chromium.launch(args=['--no-sandbox']); p=b.new_page(viewport={'width':1440,'height':900})
    p.goto(URL); p.wait_for_timeout(700)
    p.fill('#liEmail','perreo@nate.com'); p.fill('#liPw','123456'); p.click('#btnLogin')
    p.wait_for_selector('#appView:not(.hidden)', timeout=90000); p.wait_for_timeout(4000)
    p.evaluate("()=>App.go('manage','items')"); p.wait_for_timeout(1500)
    print(p.evaluate("""()=>{
      var all=[...document.querySelectorAll('#page .cattabs')].map(t=>({n:t.querySelectorAll('.cat').length, on:(t.querySelector('.cat.on')||{}).textContent, disp:getComputedStyle(t).display}));
      var seg=document.getElementById('itSeg');
      return {tabs:all, segOn:(seg.querySelector('button.on')||{}).textContent,
              segBtns:[...seg.querySelectorAll('button')].map(b=>b.textContent+':'+b.className),
              focus:document.activeElement?document.activeElement.outerHTML.slice(0,80):''};
    }"""))
    p.screenshot(path='/workspace/downloads/erp-v4-0-모의/live_items.png')
    b.close()
