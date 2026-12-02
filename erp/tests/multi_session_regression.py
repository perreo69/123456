"""Ten independent browser sessions against a disposable, local authenticated test API.

Uses real ERP login screen, saveNext, sync and operating JS. The API implements the
revision/role checks of erp_next_internal.save_state, but is NOT Supabase Auth/Postgres.
All credentials, tokens and rows exist only in memory. No production network allowed.
"""
import asyncio, copy, hashlib, hmac, json, re, secrets, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[2]
DOMAIN = "@mirrstarfood-erp.example.com"
PERSONAL = {"__prefs","__workTasks","__workNotices"}
CLONE = copy.deepcopy
DAY = "2026-11-29"
SDK = r"""
window.supabase={createClient(url,key,opts){
 const storage=opts.auth.storage,sk=opts.auth.storageKey;
 let session=JSON.parse(storage.getItem(sk)||'null'),listeners=[];
 const request=async(path,method='GET',body=null)=>{try{
  const response=await fetch(path,{method,headers:{'Content-Type':'application/json',Authorization:'Bearer '+(session?.access_token||'')},...(body===null?{}:{body:JSON.stringify(body)})});
  const payload=await response.json();return response.ok?{data:payload,error:null}:{data:null,error:payload};
 }catch(e){return {data:null,error:{message:String(e)}}}};
 const auth={
  async signInWithPassword(v){const r=await request('/test-auth','POST',v);if(r.error)return r;session=r.data.session;storage.setItem(sk,JSON.stringify(session));return {data:{session},error:null}},
  async getSession(){return {data:{session},error:null}},
  onAuthStateChange(fn){listeners.push(fn);return {data:{subscription:{unsubscribe(){}}}}},
  async signOut(){await request('/test-logout','POST',{});session=null;storage.removeItem(sk);for(const f of listeners)f('SIGNED_OUT',null);return {error:null}}
 };
 return {auth,from(table){
 if(table==='erp_next_qc_events'){
  let filter='',inserted=null;const q={select(){return q},insert(v){inserted=v;return q},eq(k,v){filter=k+'='+v;return q},order(){return q},range(){return request('/test-qc?filter='+encodeURIComponent(filter))},single(){return inserted?request('/test-qc','POST',inserted):request('/test-qc?filter='+encodeURIComponent(filter))},maybeSingle(){return q.single()},then(resolve,reject){return request('/test-qc?filter='+encodeURIComponent(filter)).then(resolve,reject)}};return q;
 }
 let fields='',filter='';const q={select(v){fields=v;return q},eq(k,v){filter=v;return q},single(){return request('/test-read?table='+encodeURIComponent(table)+'&fields='+encodeURIComponent(fields)+'&filter='+encodeURIComponent(filter))},maybeSingle(){return q.single()}};return q},
 rpc(name,args){return request('/test-rpc/'+name,'POST',args)},removeChannel(){},channel(){return {on(){return this},subscribe(){return this}}}};
}};
"""
class State:
    def __init__(self):
        self.lock=threading.RLock()
        self.accounts={}
        self.tokens={}
        self.company={"품목관리":[{"분류":"완제품","하위분류":"자체생산","품목명":"동시검증완제품","단위":"kg","보관조건":"냉장"}]}
        self.revision=0
        self.personal={}
        self.audit=[]
        self.conflicts=0
        self.fail_next={}
        self.logins=set()
        self.passwords={}
        self.qc=[]
        for i in range(1,11):
            name=f"erp-test-{i:02}"
            uid=f"test-user-{i:02}"
            password=secrets.token_urlsafe(24)
            salt=secrets.token_bytes(16)
            self.passwords[name]=password
            self.accounts[name+DOMAIN]=(uid,salt,hashlib.scrypt(password.encode(),salt=salt,n=16384,r=8,p=1),f"테스트 {i:02}")
    def login(self,email,password):
        row=self.accounts.get(email)
        if not row or not hmac.compare_digest(row[2],hashlib.scrypt(password.encode(),salt=row[1],n=16384,r=8,p=1)):
            return 401,{"message":"invalid credentials"}
        token=secrets.token_urlsafe(32)
        with self.lock:
            self.tokens[token]=(row[0],email,row[3])
            self.logins.add(row[0])
        return 200,{"session":{"access_token":token,"user":{"id":row[0],"email":email}}}
    def qc_save(self,user,p):
        with self.lock:
            if any(r["id"]==p["id"] or (p.get("previous_id") and r.get("previous_id")==p["previous_id"]) for r in self.qc):
                return 409,{"code":"23505","message":"duplicate QC event"}
            latest=[r for r in self.qc if not any(x.get("previous_id")==r["id"] for x in self.qc)]
            if p["kind"]=="inspection" and p["payload"].get("status")!="void":
                keys={x["seq"] for x in p["payload"].get("receipts",[])}
                if any(r["kind"]=="inspection" and r["thread_id"]!=p["thread_id"] and r["payload"].get("status")!="void" and keys.intersection(x["seq"] for x in r["payload"].get("receipts",[])) for r in latest):
                    return 409,{"code":"23505","message":"receipt already inspected"}
            row=CLONE(p);row.update(created_by=user[0],actor_name=user[2],created_at="2026-11-29T10:00:00Z")
            self.qc.insert(0,row)
            return 200,CLONE(row)
    def save(self,user,p):
        with self.lock:
            uid=user[0]
            fail=self.fail_next.pop(uid,None)
            if fail=="before":
                return 503,{"message":"injected connection failure"}
            c,v=p.get("p_company"),p.get("p_personal")
            if c is None and v is None:return 400,{"message":"no changes"}
            if c is not None and (not isinstance(c,dict) or set(c)&PERSONAL or len(json.dumps(c).encode())>20000000):return 400,{"message":"invalid company"}
            if v is not None and (not isinstance(v,dict) or set(v)-PERSONAL or len(json.dumps(v).encode())>2000000):return 400,{"message":"invalid personal"}
            pr,old=self.personal.get(uid,(0,{}))
            if (c is not None and p.get("p_revision")!=self.revision) or (v is not None and p.get("p_personal_revision")!=pr):
                self.conflicts+=1
                return 409,{"code":"40001","message":"revision conflict"}
            if c is not None:
                latest=[r for r in self.qc if not any(x.get("previous_id")==r["id"] for x in self.qc)]
                claims={str(x["seq"]) for r in latest if r["kind"]=="inspection" and r["payload"].get("status")!="void" for x in r["payload"].get("receipts",[])}
                for seq in claims:
                    old=[r for r in self.company.get("입고입력",[]) if str(r.get("_seq"))==seq]
                    new=[r for r in c.get("입고입력",[]) if str(r.get("_seq"))==seq]
                    fields=("날짜","품목명","LOT","업체명","제조사 LOT","분류","하위분류","원산지","브랜드","수량","중량(kg)","단위","소비기한","보관조건","창고","보관상태","입고구분","실제 입고일","제조일")
                    if len(old)!=1 or len(new)!=1 or any(old[0].get(k)!=new[0].get(k) for k in fields):
                        return 400,{"code":"P0001","message":"erp_next_qc_receipt_locked"}
                self.company=CLONE(c);self.revision+=1
            if v is not None:pr+=1;self.personal[uid]=(pr,CLONE(v))
            self.audit.append((uid,self.revision,pr))
            if fail=="after":return 503,{"message":"injected lost acknowledgement"}
            return 200,{"company_revision":self.revision,"personal_revision":pr}
def make_server(state):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def respond(self,status,body,mime="application/json"):
            if mime=="application/json":body=json.dumps(body,ensure_ascii=False).encode()
            elif isinstance(body,str):body=body.encode()
            self.send_response(status);self.send_header("Content-Type",mime+"; charset=utf-8");self.send_header("Content-Length",str(len(body)));self.send_header("Cache-Control","no-store");self.end_headers();self.wfile.write(body)
        def user(self):
            return state.tokens.get(self.headers.get("Authorization","").removeprefix("Bearer "))
        def do_POST(self):
            path=urlparse(self.path).path
            p=json.loads(self.rfile.read(int(self.headers.get("Content-Length","0"))) or b"{}")
            if path=="/test-auth":return self.respond(*state.login(p.get("email",""),p.get("password","")))
            user=self.user()
            if not user:return self.respond(401,{"message":"login required"})
            if path in ("/rest/v1/rpc/erp_next_save","/rest/v1/rpc/erp_next_cancel_receipt_save"):return self.respond(*state.save(user,p))
            if path=="/test-logout":
                with state.lock:state.tokens.pop(self.headers.get("Authorization","").removeprefix("Bearer "),None)
                return self.respond(200,{})
            if path=="/test-rpc/erp_next_work":return self.respond(200,{"staff":[],"messages":[]})
            if path=="/test-qc":return self.respond(*state.qc_save(user,p))
            return self.respond(404,{"message":"not allowed"})
        def do_GET(self):
            parsed=urlparse(self.path);path=parsed.path
            if path=="/test-sdk.js":return self.respond(200,SDK,"text/javascript")
            if path=="/test-qc":
                if not self.user():return self.respond(401,{"message":"login required"})
                f=parse_qs(parsed.query).get("filter",[""])[0]
                with state.lock:
                    if f.startswith("id="):v=next((CLONE(r) for r in state.qc if r["id"]==f[3:]),None)
                    elif f.startswith("thread_id="):v=[CLONE(r) for r in state.qc if r["thread_id"]==f[10:]]
                    else:v=CLONE(state.qc)
                return self.respond(200,v)
            if path=="/rest/v1/erp_next_company_state":
                if not self.user():return self.respond(401,{"message":"login required"})
                with state.lock:return self.respond(200,[{"revision":state.revision,"body":CLONE(state.company)}])
            if path=="/test-read":
                user=self.user()
                if not user:return self.respond(401,{"message":"login required"})
                q=parse_qs(parsed.query);table=q["table"][0];fields=q["fields"][0].split(",");f=q.get("filter",[""])[0]
                with state.lock:
                    if table=="erp_staff" and f==user[0]:v={"is_admin":False,"display_name":user[2]}
                    elif table=="erp_next_company_state" and f=="1":v={"revision":state.revision,"body":CLONE(state.company)}
                    elif table=="erp_next_personal_state" and f==user[0]:
                        p=state.personal.get(user[0]);v={"revision":p[0],"body":CLONE(p[1])} if p else None
                    else:return self.respond(403,{"message":"not allowed"})
                return self.respond(200,{k:v[k] for k in fields if k in v} if v is not None else None)
            if path in ("/erp/","/erp/index.html"):
                source=(ROOT/"erp/index.html").read_text()
                source=re.sub(r'https://cdn\.jsdelivr\.net/npm/@supabase/supabase-js[^"\']+',"/test-sdk.js",source)
                source=re.sub(r"const URL_BASE='https://[^']+'",f"const URL_BASE='http://127.0.0.1:{self.server.server_port}'",source,count=1)
                # No external push or device enrollment in disposable test sessions.
                source=re.sub(r'<script[^>]*src=["\']\./push-client\.js[^"\']*["\'][^>]*></script>',"",source)
                return self.respond(200,source,"text/html")
            if path=="/erp-next/operating.html":return self.respond(200,(ROOT/path.lstrip("/")).read_text(),"text/html")
            if re.fullmatch(r"/erp/[a-zA-Z0-9_-]+\.js",path) and path!="/erp/push-client.js":
                f=ROOT/path.lstrip("/")
                if f.is_file():return self.respond(200,f.read_text(),"text/javascript")
            return self.respond(404,{"message":"not allowed"})
    return ThreadingHTTPServer(("127.0.0.1",0),Handler)

BASE={"날짜":DAY,"분류":"원료육","하위분류":"우육","품목명":"동시검증원료","원산지":"미국","업체명":"동시검증공급처","브랜드":"TEST","보관상태":"냉동","창고":"냉동고","소비기한":"2027-11-29","수량":10,"단위":"kg","거래유형":"비거래","_autoLot":True}
async def run(browser):
    state=State();server=make_server(state);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    origin=f"http://127.0.0.1:{server.server_port}"
    contexts=[];pages=[];frames=[];errors=[]
    async def guard(route):
        if route.request.url.startswith(origin+"/"):await route.continue_()
        else:await route.abort()
    async def login(i,reload=False):
        pg=pages[i]
        if reload:await pg.reload(wait_until="domcontentloaded")
        else:await pg.goto(origin+"/erp/",wait_until="domcontentloaded")
        if not reload:
            await pg.locator("#uid").fill(f"erp-test-{i+1:02}")
            await pg.locator("#pw").fill(state.passwords[f"erp-test-{i+1:02}"])
            await pg.locator("#submit").click()
        await pg.frame_locator("#app").locator("#main h1").wait_for(timeout=20000)
        await pg.evaluate("()=>clearInterval(pollTimer)")
        assert await pg.locator("#who").inner_text()==f"테스트 {i+1:02}"
        frames[i]=next(f for f in pg.frames if "/erp-next/operating.html" in f.url)
        assert await frames[i].evaluate("()=>host.actor().id")==f"test-user-{i+1:02}"
    async def sync(i):
        # Only retry read-only synchronization when Chromium replaces a page context.
        # Never retry a mutation; verify the original authenticated actor after navigation.
        pg=pages[i]
        for attempt in range(3):
            try:
                await pg.evaluate("()=>sync()")
                frame=next(f for f in pg.frames if "/erp-next/operating.html" in f.url)
                assert await frame.evaluate("()=>host.actor().id")==f"test-user-{i+1:02}"
                frames[i]=frame
                return
            except Exception as exc:
                if attempt==2 or "Execution context was destroyed" not in str(exc):
                    raise
                await pg.wait_for_load_state("domcontentloaded")
                await pg.frame_locator("#app").locator("#main h1").wait_for(timeout=20000)
                await pg.evaluate("()=>clearInterval(pollTimer)")
    async def sync_all():
        await asyncio.gather(*(sync(i) for i in range(10)))
    async def recover(i):
        if not await pages[i].evaluate("()=>erpNextHost.ready()"):await login(i,True)
        await sync(i)
    async def recover_all():
        await asyncio.gather(*(recover(i) for i in range(10)))
    async def race(indices,expression,arg=None):
        return await asyncio.gather(*(frames[i].evaluate(expression,arg) for i in indices))
    def company():return CLONE(state.company)
    def count(p):return len(state.company.get(p,[]))
    receipt="(r)=>{const ok=saveEvent('입고입력',r);return {valid:ok,saved:ok&&persist(),lot:r.LOT,seq:r._seq,local:rows('입고입력').length}}"
    try:
        for i in range(10):
            mobile=i>=5
            c=await browser.new_context(viewport={"width":390 if mobile else 1440,"height":844 if mobile else 900},is_mobile=mobile,has_touch=mobile,service_workers="block")
            await c.route("**/*",guard);contexts.append(c)
            pg=await c.new_page();pages.append(pg);frames.append(None)
            pg.on("pageerror",lambda e,i=i:errors.append((i,str(e))))
        await pages[0].goto(origin+"/erp/")
        await pages[0].locator("#uid").fill("erp-test-01");await pages[0].locator("#pw").fill("wrong-password");await pages[0].locator("#submit").click()
        await pages[0].wait_for_function("document.getElementById('message').textContent.includes('확인해 주세요')")
        assert not await pages[0].locator("#shell").is_visible()
        await asyncio.gather(*(login(i) for i in range(10)))
        assert len(state.logins)==10 and len(state.tokens)==10
        print("10 independent authenticated local test sessions: 5 PC + 5 mobile; wrong password rejected",flush=True)
        # Separate personal changes; no company change or cross-account preference leak.
        personal=await race(range(10),"(unused)=>{data.__prefs={...(data.__prefs||{}),testMarker:host.actor().id};return persist()}")
        assert all(personal) and len(state.personal)==10 and state.revision==0
        for uid,(_,body) in state.personal.items():assert body["__prefs"]["testMarker"]==uid
        print("10 personal settings saves: isolated, company revision unchanged",flush=True)
        # Same snapshot: all generate the same candidate LOT/sequence. One commits, others roll back.
        initial=await race(range(10),receipt,BASE)
        assert all(x["valid"] for x in initial),initial
        assert sum(x["saved"] for x in initial)==1 and len({x["lot"] for x in initial})==1,initial
        assert count("입고입력")==1 and state.conflicts==9
        assert all(x["local"]==(1 if x["saved"] else 0) for x in initial)
        assert sum(await asyncio.gather(*(pg.evaluate("()=>erpNextHost.ready()") for pg in pages)))==1
        await recover_all()
        for i,x in enumerate(initial):
            if x["saved"]:continue
            await sync(i);r=await frames[i].evaluate(receipt,BASE);assert r["saved"],r
        await sync_all()
        records=state.company["입고입력"]
        assert len(records)==10 and len({r["LOT"] for r in records})==10 and len({r["_seq"] for r in records})==10
        assert len({r["_registeredBy"] for r in records})==10
        assert all(await race(range(10),"(x)=>inventory().length===10"))
        print("10-way simultaneous receipt: 1 commit / 9 stale rejects; retries: 10 unique LOTs, sequences and actors",flush=True)
        # Dedicated QC store uses the real shell bridge. Ten concurrent claims of
        # one receipt are rejected except one, without a company-state write.
        qc_before=company();rev_before=state.revision
        claim="(seq)=>{const id=qcUuid(),r=qcReceiptRows().find(x=>x.seq===seq);return host.qc('save',{row:{id,thread_id:id,previous_id:null,kind:'inspection',payload:{date:r.date,target:'동시검수',status:'draft',receipts:[r],files:[]}}}).then(x=>({ok:true,id:x.id,actor:x.created_by}),()=>({ok:false}))}"
        qcs=await race(range(10),claim,str(records[0]["_seq"]))
        assert sum(x["ok"] for x in qcs)==1 and len(state.qc)==1,qcs
        first=state.qc[0]
        revise="(r)=>{const id=qcUuid();return host.qc('save',{row:{id,thread_id:r.thread_id,previous_id:r.id,kind:r.kind,payload:{...r.payload,status:'reviewed',decision:'확인',reviewNote:'테스트 확인',reason:'담당자 확인'}}}).then(x=>({ok:true,id:x.id}),()=>({ok:false}))}"
        reviews=await race([1,7],revise,first)
        assert sum(x["ok"] for x in reviews)==1 and len(state.qc)==2,reviews
        list_counts=await race(range(10),"(x)=>host.qc('list').then(r=>r.items.length)")
        assert list_counts==[2]*10 and company()==qc_before and state.revision==rev_before
        assert len({r['id'] for r in state.qc})==2
        print("QC: 10 concurrent receipt claims / one saved; concurrent review / one saved; all accounts see same history; company snapshot and revision unchanged",flush=True)
        blocked=await frames[3].evaluate("(seq)=>{const ok=cancelPhysical('입고입력',seq,'격리 검수 차단');return {ok,saved:ok&&persist()}}",records[0]["_seq"])
        assert not blocked["saved"] and company()==qc_before and await pages[3].evaluate("()=>erpNextHost.ready()")
        unclaimed=records[9]["_seq"]
        assert await frames[3].evaluate("(seq)=>cancelPhysical('입고입력',seq,'격리 취소')&&persist()",unclaimed)
        await sync_all()
        assert not any(r["_seq"]==unclaimed for r in state.company["입고입력"])
        assert (await frames[3].evaluate(receipt,BASE))["saved"]
        await sync_all()
        print("QC-linked cancellation rejected at server; independent receipt cancellation archived",flush=True)
        # Two sessions withdraw 8 kg from one 10 kg lot. Only one can commit.
        lot=records[0]["LOT"]
        out="(lot)=>{const r={...inventory().find(x=>x.LOT===lot),'날짜':'2026-11-29','구분':'출고','수량':8,'거래유형':'비거래'};const valid=saveEvent('출고입력',r);return {valid,saved:valid&&persist()}}"
        result=await race([0,5],out,lot);assert all(x["valid"] for x in result) and sum(x["saved"] for x in result)==1,result
        await recover_all();assert await frames[2].evaluate("(l)=>inventory().find(x=>x.LOT===l)['수량']",lot)==2
        assert not (await frames[2].evaluate(out,lot))["valid"]
        print("Concurrent 8+8 kg withdrawals from 10 kg: one committed, 2 kg left, overdraw rejected",flush=True)
        # Distinct thaw batches and production assignment.
        lot2=records[1]["LOT"]
        thaw="(lot)=>{const r={...inventory().find(x=>x.LOT===lot),'날짜':'2026-11-29','구분':'해동','출발상태':'냉동','도착상태':'해동','출발창고':'냉동고','도착창고':'냉장고','수량':6,'생산품목':'동시검증완제품',_trackThaw:true};const valid=saveEvent('이동입력',r);return {valid,saved:valid&&persist(),lot:r._toLot}}"
        h=await race([1,6],thaw,lot2);assert all(x["valid"] for x in h) and sum(x["saved"] for x in h)==1,h
        await recover_all()
        assert count("이동입력")==1 and not (await frames[3].evaluate(thaw,lot2))["valid"]
        thaw_lot=next(x["lot"] for x in h if x["saved"])
        issue="(lot)=>{const r={...inventory().find(x=>x.LOT===lot),'날짜':'2026-11-29','구분':'생산 투입','거래유형':'비거래','수량':4};return saveEvent('출고입력',r)&&persist()}"
        assert await frames[3].evaluate(issue,thaw_lot)
        await sync_all()
        issue_seq=state.company["출고입력"][-1]["_seq"]
        raw_before=await frames[2].evaluate("()=>JSON.stringify(inventory().filter(r=>r['분류']==='원료육'))")
        finish={**BASE,"분류":"완제품","하위분류":"자체생산","품목명":"동시검증완제품","업체명":"","원산지":"","브랜드":"","보관상태":"냉장","창고":"냉장고","수량":3,"입고구분":"자체생산","_productionIssues":[issue_seq]}
        made=await race([2,7],receipt,finish);assert all(x["valid"] for x in made) and sum(x["saved"] for x in made)==1,made
        await recover_all()
        assert (await frames[8].evaluate(receipt,finish))["saved"]
        await sync_all()
        finished=[r for r in state.company["입고입력"] if r["품목명"]=="동시검증완제품"]
        assert len(finished)==2 and len({r["LOT"] for r in finished})==2 and all(not r.get("_productionIssues") for r in finished)
        assert await frames[8].evaluate("()=>JSON.stringify(inventory().filter(r=>r['분류']==='원료육'))")==raw_before
        assert await frames[8].evaluate("(l)=>traceReceipt(l).LOT",thaw_lot)==lot2
        print("Concurrent thaw and independent finished-goods receipt: separate LOTs, source trace retained, no raw-material auto-deduction",flush=True)
        # Finance-first registration, then split receipts competing for same remaining quantity.
        trade={"kind":"매입","날짜":DAY,"거래처":BASE["업체명"],"품목명":BASE["품목명"],"수량":10,"단위":"kg","단가":100,"세금구분":"면세","정산금액":0}
        create="(t)=>{const valid=createTrade(t);return {valid,saved:valid&&persist(),id:t.id}}"
        before=count("입고입력")
        t=await frames[4].evaluate(create,trade);assert t["saved"] and count("입고입력")==before
        await sync_all()
        part={**BASE,"수량":6,"거래유형":"매입","_tradeId":t["id"]}
        two=await race([4,9],receipt,part);assert all(x["valid"] for x in two) and sum(x["saved"] for x in two)==1,two
        await recover_all()
        assert not (await frames[0].evaluate(receipt,part))["valid"]
        assert (await frames[0].evaluate(receipt,{**part,"수량":4}))["saved"]
        await sync_all()
        tcheck=await frames[1].evaluate("(id)=>({q:tradeQuantity(tradeOf(id)),rows:financeRows('매입관리').filter(r=>r._tradeRecord===id||r._tradeId===id).length,balance:financeRows('미지급금').find(r=>r._tradeRecord===id)['잔액']})",t["id"])
        assert tcheck=={"q":10,"rows":1,"balance":1000},tcheck
        print("Finance-first split receipt: no stock before fulfillment; quantity 10 / 10, one finance record",flush=True)
        # Race two settlements of 600 on same 1000 balance.
        settle="(v)=>{const valid=settleBatch('매입','동시검증공급처','2026-11-29',[{key:'T:'+v.id,amount:v.amount}]);return {valid,saved:valid&&persist()}}"
        pay=await race([0,9],settle,{"id":t["id"],"amount":600})
        assert all(x["valid"] for x in pay) and sum(x["saved"] for x in pay)==1,pay
        await recover_all()
        assert not (await frames[4].evaluate(settle,{"id":t["id"],"amount":600}))["valid"]
        assert (await frames[4].evaluate(settle,{"id":t["id"],"amount":400}))["saved"]
        await sync_all()
        assert not await frames[5].evaluate("(id)=>financeRows('미지급금').some(r=>r._tradeRecord===id)",t["id"])
        assert sum(a["amount"] for b in state.company["__settlementBatches"] for a in b["allocations"])==1000
        print("Concurrent payment: one 600 commit, 600 retry rejected, remaining 400 settled exactly",flush=True)
        # Receipt-first financial matching by two accounts: one transaction, one linked receipt.
        direct={**BASE,"품목명":"역연결검증","거래유형":"매입","단가":100,"세금구분":"면세","_autoTrade":True}
        d=await frames[5].evaluate(receipt,direct);assert d["saved"]
        await sync_all()
        link="(v)=>{const snapshot=cloneState(data);const t={kind:'매입','날짜':'2026-11-29','거래처':'동시검증공급처','품목명':'역연결검증','수량':10,'단위':'kg','단가':100,'세금구분':'면세','정산금액':0};const valid=createTrade(t)&&attachTrade(t,[v]);if(!valid){data=snapshot;return {valid:false,saved:false}}return {valid:true,saved:persist(),id:t.id}}"
        links=await race([1,6],link,d["seq"]);assert all(x["valid"] for x in links) and sum(x["saved"] for x in links)==1,links
        await recover_all();assert not (await frames[8].evaluate(link,d["seq"]))["valid"]
        assert await frames[8].evaluate("()=>financeRows('매입관리').filter(r=>r['품목명']==='역연결검증').length")==1
        print("Receipt-first concurrent accounting attachment: one match, duplicate rejected",flush=True)
        # Sales-first flow and simultaneous fulfillment from the same finished-goods stock.
        final_lot=next(x["lot"] for x in made if x["saved"])
        sales_trade={"kind":"매출","날짜":DAY,"거래처":"동시검증판매처","품목명":"동시검증완제품","수량":3,"단위":"kg","단가":200,"세금구분":"면세","정산금액":0}
        st=await frames[2].evaluate(create,sales_trade);assert st["saved"]
        await sync_all()
        ship="(v)=>{const r={...inventory().find(x=>x.LOT===v.lot),'날짜':'2026-11-29','구분':'출고','수량':v.amount,'거래유형':'매출','판매처':'동시검증판매처',_tradeId:v.id};const valid=saveEvent('출고입력',r);return {valid,saved:valid&&persist()}}"
        order={"lot":final_lot,"id":st["id"],"amount":2}
        ships=await race([2,7],ship,order);assert all(x["valid"] for x in ships) and sum(x["saved"] for x in ships)==1,ships
        await recover_all()
        assert not (await frames[3].evaluate(ship,order))["valid"]
        assert (await frames[3].evaluate(ship,{**order,"amount":1}))["saved"]
        await sync_all()
        assert await frames[5].evaluate("(id)=>financeRows('미수금').find(r=>r._tradeRecord===id)['잔액']",st["id"])==600
        take="(id)=>{const valid=settleBatch('매출','동시검증판매처','2026-11-29',[{key:'T:'+id,amount:400}]);return {valid,saved:valid&&persist()}}"
        collections=await race([4,9],take,st["id"]);assert all(x["valid"] for x in collections) and sum(x["saved"] for x in collections)==1,collections
        await recover_all()
        assert not (await frames[5].evaluate(take,st["id"]))["valid"]
        assert await frames[5].evaluate("(id)=>financeRows('미수금').find(r=>r._tradeRecord===id)['잔액']",st["id"])==200
        print("Concurrent shipment and receivable collection: stock and sales remain correct; excess collection rejected",flush=True)
        # Open dialog blocks remote application; stale write cannot silently overwrite.
        await frames[0].evaluate("()=>openEditor('입고입력')")
        fresh=await frames[1].evaluate(receipt,{**BASE,"품목명":"편집중 동기화검증"})
        assert fresh["saved"]
        await sync(0)
        assert await frames[0].evaluate("()=>!rows('입고입력').some(r=>r['품목명']==='편집중 동기화검증')")
        await frames[0].evaluate("()=>$('editor').close()")
        await sync(0)
        assert await frames[0].evaluate("()=>rows('입고입력').some(r=>r['품목명']==='편집중 동기화검증')")
        await sync_all()
        print("Open editor defers remote sync; closing and refreshing applies another employee's saved record",flush=True)
        # Simulate both precommit loss and lost acknowledgement after commit.
        before=company();state.fail_next["test-user-08"]="before"
        failed=await frames[7].evaluate(receipt,{**BASE,"품목명":"연결실패검증"})
        assert failed["valid"] and not failed["saved"] and company()==before
        await recover(7);assert not await frames[7].evaluate("()=>rows('입고입력').some(r=>r['품목명']==='연결실패검증')")
        state.fail_next["test-user-09"]="after"
        uncertain=await frames[8].evaluate(receipt,{**BASE,"품목명":"응답유실검증"})
        assert uncertain["valid"] and not uncertain["saved"]
        assert sum(r["품목명"]=="응답유실검증" for r in state.company["입고입력"])==1
        await recover(8);assert await frames[8].evaluate("()=>rows('입고입력').filter(r=>r['품목명']==='응답유실검증').length")==1
        await sync_all()
        assert all(await race(range(10),"()=>replayStock().errors.length===0"))
        assert len({r["_seq"] for p in ("입고입력","출고입력","이동입력") for r in state.company.get(p,[])})==sum(count(p) for p in ("입고입력","출고입력","이동입력"))
        print("Network loss before commit and lost acknowledgement after commit: blocked and refresh reconciled; no duplicate",flush=True)
        await sync_all()
        old_count=count("입고입력")
        independent=await race(range(10),"(base)=>{const r={...base,'품목명':'독립입고-'+host.actor().id};const ok=saveEvent('입고입력',r);return ok&&persist()}",BASE)
        assert all(independent),independent
        assert count("입고입력")==old_count+10
        await sync_all()
        created=[r for r in state.company["입고입력"] if r["품목명"].startswith("독립입고-")]
        assert len(created)==10 and len({r["LOT"] for r in created})==10 and len({r["_seq"] for r in created})==10 and len({r["_registeredBy"] for r in created})==10
        assert all(await race(range(10),"()=>replayStock().errors.length===0"))
        assert not errors,errors
        print("Independent 10-way receipt operations: automatic revalidation and retries; all saved with unique LOTs and sequences",flush=True)
        # Multi-item batch conflicts must never partially commit or overwrite other staff.
        await sync_all()
        before_batch=count("입고입력")
        batch="(base)=>{multiQueue=[];const a={...base,'품목명':'복수검증 A-'+host.actor().id},b={...base,'품목명':'복수검증 B-'+host.actor().id};const valid=multiApply('입고입력',a,-1,true)&&multiApply('입고입력',b,-1,false);const saved=valid&&persist();multiQueue=[];return {valid,saved}}"
        batches=await race([0,5],batch,BASE)
        assert all(x["valid"] for x in batches) and sum(x["saved"] for x in batches)==1,batches
        assert count("입고입력")==before_batch+2
        await recover_all()
        assert all(await race(range(10),"(n)=>rows('입고입력').length===n",before_batch+2))
        print("Multi-item competing saves: one full batch committed, no partial records; all ten sessions agree",flush=True)
        print(f"PASS ten-session isolated regression: {state.revision} company commits; {state.conflicts} stale-save rejections; {len(state.logins)} distinct actors; zero inventory replay errors",flush=True)
    finally:
        await asyncio.gather(*(c.close() for c in contexts),return_exceptions=True)
        server.shutdown();server.server_close();thread.join(timeout=3)
async def main():
    async with async_playwright() as p:
        browser=await p.chromium.launch(headless=True)
        try:await run(browser)
        finally:await browser.close()
if __name__=="__main__":asyncio.run(main())
