import os, sys, threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/tool-results/chromelibs')
from playwright.sync_api import sync_playwright
ROOT='/workspace/work/repo-123456'; sys.path.insert(0,ROOT+'/test')
import v34_mock as M
class Q(SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
srv=ThreadingHTTPServer(('127.0.0.1',8860), partial(Q,directory=ROOT))
threading.Thread(target=srv.serve_forever,daemon=True).start()
with sync_playwright() as pw:
    b=pw.chromium.launch(args=['--no-sandbox']); p=b.new_page(viewport={'width':1440,'height':900})
    p.route('**/gzufnyglmvgzqltepock.supabase.co/**', M.handler)
    p.goto('http://127.0.0.1:8860/index.html'); p.wait_for_timeout(300); M.login(p)
    p.evaluate("()=>App.go('manage','items')"); p.wait_for_timeout(800)
    print(p.evaluate("""()=>{
      var all=[...document.querySelectorAll('#page .cattabs')].map(t=>({n:t.querySelectorAll('.cat').length, on:(t.querySelector('.cat.on')||{}).textContent, disp:getComputedStyle(t).display, cls:t.className}));
      var seg=document.getElementById('itSeg');
      return {tabs:all, segOn:(seg.querySelector('button.on')||{}).textContent, itemState:JSON.stringify(window.App.S.item||{})};
    }"""))
    b.close()
srv.shutdown()
