"""Isolated browser regression tests; never use production credentials or endpoints."""
import json, os, re
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "erp-next" / "operating.html"
ART = ROOT / "erp" / "tests" / "artifacts"
ART.mkdir(parents=True, exist_ok=True)
SOURCE = APP.read_text(encoding="utf-8")
ORIGIN = "http://erp-test.invalid"
HOST = """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"><style>html,body,iframe{margin:0;width:100%;height:100%;border:0;display:block}</style></head><body><script>
window.testState={};window.testSaves=0;window.testReject=false;window.testQc=[];window.testQcFiles=new Map();
window.erpNextHost={ready:()=>true,initial:()=>structuredClone(window.testState),actor:()=>({id:'test-only',name:'테스트',admin:true}),save:s=>{if(window.testReject)return false;window.testState=structuredClone(s);window.testSaves++;return true},qc:async(action,p)=>{if(action==='list')return {items:structuredClone(window.testQc),limited:false};if(action==='history')return structuredClone(window.testQc.filter(r=>r.thread_id===p.thread));if(action==='upload'){window.testQcFiles.set(p.path,p.file);return {path:p.path,name:p.file.name,size:p.file.size,type:p.file.type}}if(action==='download')return window.testQcFiles.get(p.path);if(action==='save'){const r=structuredClone(p.row);if(window.testQc.some(x=>x.id===r.id||r.previous_id&&x.previous_id===r.previous_id))throw Error('QC conflict');Object.assign(r,{created_by:'test-only',actor_name:'테스트',created_at:new Date().toISOString()});window.testQc.unshift(r);return structuredClone(r)}throw Error('unknown QC action')},work:async()=>({staff:[],messages:[]}),account:()=>{},refresh:()=>{},logout:()=>{}};
</script><iframe src="/erp-next/operating.html"></iframe></body></html>"""
def bulk_registration(page, app, frame, main, width):
    """Exercise preview, batch commit and the company-state host, with isolated data only."""
    initial = page.evaluate("()=>structuredClone(testState)")
    day = app.evaluate("today()")
    close = frame.locator("#excelBulkClose")
    submit = frame.locator("#excelBulkCommit")

    def open_from_menu(route, kind):
        app.evaluate("(p)=>go(p)", route)
        main.locator(".erp-more summary").click()
        button = main.locator('[data-excel-bulk="'+kind+'"]')
        expect(button).to_be_visible()
        bounds = button.bounding_box()
        assert bounds and bounds["x"]>=-2 and bounds["x"]+bounds["width"]<=width+2,(route,kind,bounds)
        button.click()
        expect(frame.locator("#excelBulkDialog")).to_be_visible()
        bounds = frame.locator("#excelBulkDialog").bounding_box()
        assert bounds and bounds["x"]>=-2 and bounds["x"]+bounds["width"]<=width+2

    def load(rows, digest):
        app.evaluate("""([rows,digest])=>{excelBulkMatrix=rows;excelBulkHash=digest;excelBulkContent=excelCanonical(excelBulkPage,rows);excelBulkName='test-cgp.xlsx';excelBulkPreview()}""",[rows,digest])

    def confirm(dialog):
        assert "일괄등록" in dialog.message or "재냉동" in dialog.message, dialog.message
        dialog.accept()

    def commit():
        page.on("dialog",confirm)
        try:
            submit.click()
        finally:
            page.remove_listener("dialog",confirm)

    try:
        open_from_menu("브랜드관리","브랜드관리")
        load([["브랜드","원산지"],["샘플 브랜드-cgp","국내산"],["샘플 브랜드-cgp","국내산"]],"brand")
        expect(frame.locator("#excelBulkStatus")).to_contain_text("중복 1건")
        commit()
        expect(close).not_to_be_visible()
        open_from_menu("품목분류관리","품목분류관리")
        load([["분류","하위분류"],["샘플 분류-cgp","하위-cgp"],["샘플 분류-cgp","하위-cgp"]],"category")
        expect(frame.locator("#excelBulkStatus")).to_contain_text("중복 1건")
        commit()
        open_from_menu("거래처관리","거래처관리")
        load([["업체명"],["샘플 업체-cgp"]],"party")
        commit()
        app.evaluate("""()=>{for(const [name,cat,sub,storage] of [['샘플 원료-cgp','원료육','우육','냉동'],['샘플 제품-cgp','완제품','자체생산','냉장']])data['품목관리']=[...rows('품목관리'),stampRecord({'품목명':name,'분류':cat,'하위분류':sub,'단위':'kg','보관조건':storage})];if(!persist())throw Error('fixture setup')}""")
        open_from_menu("재고현황","기초재고")
        load([["날짜","분류","품목명","수량","단위"],[day,"원료육","샘플 원료-cgp","10","kg"]],"opening")
        expect(submit).to_be_enabled()
        commit()
        expect(close).not_to_be_visible()
        lot=page.evaluate("testState['입고입력'].find(x=>x['품목명']==='샘플 원료-cgp').LOT")
        assert page.evaluate("testState['입고입력'].find(x=>x['품목명']==='샘플 원료-cgp')['입고구분']")=="기초재고"
        open_from_menu("입출고내역","출고입력")
        heads=["날짜","LOT","판매처","수량","단위"]
        state_before=page.evaluate("JSON.stringify(testState)")
        load([heads,[day,lot,"샘플 업체-cgp","8","kg"],[day,lot,"샘플 업체-cgp","3","kg"]],"bad-batch")
        expect(submit).to_be_disabled()
        expect(frame.locator("#excelBulkStatus")).to_contain_text("오류 1건")
        assert page.evaluate("JSON.stringify(testState)")==state_before
        close.click()

        app.evaluate("go('입출고내역')")
        main.locator('[data-new="출고입력"]').click()
        frame.locator('#txEntryControls [data-excel-bulk="출고입력"]').click()
        expect(frame.locator("#excelBulkDialog")).to_be_visible()
        load([heads,[day,lot,"샘플 업체-cgp","2","kg"]],"issue")
        expect(submit).to_be_enabled()
        commit()
        expect(close).not_to_be_visible()
        open_from_menu("입출고내역","출고입력")
        load([heads,[day,lot,"샘플 업체-cgp","2","kg"]],"issue")
        expect(submit).to_be_disabled()
        expect(frame.locator("#excelBulkStatus")).to_contain_text("이미 등록된 동일")
        close.click()
        open_from_menu("입출고내역","출고입력")
        reordered=["LOT","수량","날짜","판매처","단위"]
        load([reordered,[lot,"2",day,"샘플 업체-cgp","kg"]],"same-content-new-bytes")
        expect(frame.locator("#excelBulkStatus")).to_contain_text("기존 등록과 입력값이 같습니다")
        before=page.evaluate("JSON.stringify(testState)")
        messages=[]
        def reject_repeat(dialog):
            messages.append(dialog.message)
            if "입력값이 같습니다" in dialog.message:dialog.dismiss()
            else:dialog.accept()
        page.on("dialog",reject_repeat)
        try:submit.click()
        finally:page.remove_listener("dialog",reject_repeat)
        assert len(messages)==2 and page.evaluate("JSON.stringify(testState)")==before
        close.click()

        open_from_menu("입출고내역","이동입력")
        mheads=["날짜","LOT","구분","생산품목","수량","단위","출발상태","출발창고"]
        load([mheads,[day,lot,"재냉동","","1","kg"]],"wrong-state")
        expect(submit).to_be_disabled()
        load([mheads,[day,lot,"해동","샘플 제품-cgp","4","kg"]],"thaw")
        expect(submit).to_be_enabled()
        commit()
        hlot=page.evaluate("testState['이동입력'].find(x=>x['품목명']==='샘플 원료-cgp')._toLot")
        assert hlot and hlot!=lot
        open_from_menu("입출고내역","이동입력")
        load([mheads,[day,hlot,"재냉동","","1","kg","해동","냉장고"],[day,hlot,"냉장보관","","1","kg","해동","냉장고"]],"after-thaw")
        expect(submit).to_be_enabled()
        page.evaluate("testReject=true")
        state_before=page.evaluate("JSON.stringify(testState)")
        commit()
        expect(close).to_be_visible()
        assert page.evaluate("JSON.stringify(testState)")==state_before
        page.evaluate("testReject=false")
        commit()
        expect(close).not_to_be_visible()
        summary=app.evaluate("""()=>inventory().filter(r=>r['품목명']==='샘플 원료-cgp').map(r=>[r['보관상태'],qtyOf(r)]).sort()""")
        assert summary==[["냉동",1],["냉동",4],["냉장",1],["해동",2]],summary
        assert page.evaluate("testState['출고입력'].filter(r=>r['품목명']==='샘플 원료-cgp').length")==1
        print("Excel bulk preview, atomic save, duplicate, rollback, freeze/thaw, viewport passed",flush=True)
    finally:
        page.evaluate("(initial)=>{testState=initial;testReject=false}",initial)

def outbound_expiry(page, app, frame, main):
    """An expired LOT is not shippable even by single-row entry; a same-day LOT is."""
    start=page.evaluate("()=>structuredClone(testState)")
    app.evaluate("""()=>{const day=today(),past=shiftDay(day,-1),old=shiftDay(day,-2);
    data['입고입력']=[...rows('입고입력'),...['과거','당일'].map((label,i)=>({'품목명':'기한검증'+label,'날짜':old,'LOT':'EXP-'+i,'분류':'원료육','하위분류':'우육','업체명':'검증업체','보관상태':'냉동','창고':'냉동고','단위':'kg','수량':5,'소비기한':i?day:past,_seq:i+1}))];if(!persist())throw Error('expiry fixture failed');go('입출고내역')}""")
    try:
        baseline=page.evaluate("JSON.stringify(testState)")
        for label,allowed in [('과거',False),('당일',True)]:
            main.locator('[data-new="출고입력"]').click()
            frame.locator('#coreStockQuery').fill('기한검증'+label)
            choice=frame.locator('.qe-choice')
            expect(choice).to_have_count(1)
            choice.click()
            frame.locator('#fields [name="수량"]').fill('2')
            frame.locator('#editorform button[type=submit]').click()
            if not allowed:
                expect(frame.locator('#editor')).to_be_visible()
                expect(frame.locator('#toast')).to_contain_text('소비기한이 경과한 LOT')
                assert page.evaluate("JSON.stringify(testState)")==baseline
                def discard(d):
                    assert d.type=='confirm' and '저장하지 않고' in d.message
                    d.accept()
                page.on('dialog',discard)
                try:frame.locator('#closeEditor').click()
                finally:page.remove_listener('dialog',discard)
            else:
                expect(frame.locator('#editor')).not_to_be_visible()
                assert page.evaluate("""()=>testState['출고입력'].filter(r=>r.LOT==='EXP-1'&&Number(r['수량'])===2).length""")==1
        outcomes=app.evaluate("""()=>{const item=inventory().find(r=>r.LOT==='EXP-0'),before=JSON.stringify(data),r={...item,'날짜':today(),'구분':'생산 투입','수량':1,'소비기한':''};const accepted=saveEvent('출고입력',r);return {blocked:!accepted,unchanged:JSON.stringify(data)===before}}""")
        assert all(outcomes.values()),outcomes
        print('Expired single outbound and production input blocked, expiry-day outbound passed',flush=True)
    finally:
        page.evaluate("(start)=>{testState=start}",start)

def master_single_validation(page, app, frame, main):
    """Manual master entry must follow the same identity checks as Excel."""
    start=page.evaluate("()=>structuredClone(testState)")
    try:
        for target,field in [('품목관리','품목명'),('거래처관리','업체명'),('브랜드관리','브랜드')]:
            app.evaluate('(p)=>go(p)',target)
            for i in range(2):
                main.locator('[data-new="'+target+'"]').click()
                editor=frame.locator('#editor')
                editor.locator('[name="'+field+'"]').fill('중복검증')
                if target=='품목관리':
                    editor.locator('[name="분류"]').select_option('원료육')
                    editor.locator('[name="하위분류"]').select_option('우육')
                    if not i:
                        editor.locator('[type=submit]').click()
                        expect(frame.locator('#toast')).to_contain_text('단위를 선택')
                    editor.locator('[name="단위"]').select_option('kg')
                    if not i:
                        editor.locator('[type=submit]').click()
                        expect(frame.locator('#toast')).to_contain_text('원료육 보관방법')
                    editor.locator('[name="보관조건"]').select_option('냉동')
                if not i:
                    prev=page.evaluate("JSON.stringify(testState)")
                    page.evaluate("testReject=true")
                    try:
                        editor.locator('[type=submit]').click()
                        expect(editor.locator(".erp-form-save-error")).to_contain_text("서버 저장을 확인하지 못했습니다")
                        expect(editor.locator('[name="'+field+'"]')).to_have_value('중복검증')
                        assert page.evaluate("JSON.stringify(testState)")==prev
                    finally:
                        page.evaluate("testReject=false")
                editor.locator('[type=submit]').click()
                if not i:expect(editor).not_to_be_visible()
                else:
                    expect(editor).to_be_visible()
                    expect(frame.locator('#toast')).to_contain_text('이미 등록된')
                    editor.locator('#closeEditor').click()
                assert page.evaluate('(p)=>testState[p].length',target)==1
        print('Manual master: item, party, brand duplicate prevention and required meat storage/unit passed',flush=True)
    finally:
        page.evaluate('(start)=>{testState=start}',start)

def phone_keyboard_popup(page, app, frame, main):
    """Simulate the top viewport shrinking under an Android keyboard."""
    for p,new,selector,close in [
        ('거래처관리','[data-new="거래처관리"]','#editor','#closeEditor'),
        ('품목관리','[data-new="품목관리"]','#editor','#closeEditor'),
        ('일정관리','#workNew','#workEditor','#workClose'),
        ('입출고내역','[data-new="입고입력"]','#editor','#closeEditor'),
    ]:
        app.evaluate('(p)=>go(p)',p)
        main.locator(new).tap()
        panel=frame.locator(selector)
        panel.locator('#workNote' if p=='일정관리' else '[name="수량"]' if p=='입출고내역' else 'input[type=text]:visible').last.tap()
        try:
            page.evaluate("""()=>{Object.defineProperty(visualViewport,'height',{configurable:true,get:()=>300});visualViewport.dispatchEvent(new Event('resize'))}""")
            expect(frame.locator('html')).to_have_class(re.compile('erp-popup-keyboard'))
            result=app.evaluate("""sel=>({panel:document.querySelector(sel).getBoundingClientRect().bottom,
              save:document.querySelector(sel+' button[type=submit]').getBoundingClientRect().bottom,
              field:document.activeElement.getBoundingClientRect().bottom, visible:parent.visualViewport.height})""",selector)
            assert max(result["panel"],result["save"],result["field"])<=result["visible"]+1,(p,result)
        finally:
            page.evaluate("""()=>{delete visualViewport.height;visualViewport.dispatchEvent(new Event('resize'))}""")
            panel.locator(close).tap()
            expect(panel).not_to_be_visible()
    print('Mobile keyboard geometry: vendor, item, schedule and receipt inputs and Save are visible',flush=True)

def mobile_capture_regression(page, app, frame, main):
    """Recreate the Android captures: search focus, keyboard, validation and long LOT."""
    for target in ["재고현황","입출고내역","품목관리","거래처관리","브랜드관리","소비기한관리"]:
        app.evaluate("(p)=>go(p)",target)
        search=main.locator(".searchbox input").first
        search.tap()
        inner=search.evaluate("(e)=>{const s=getComputedStyle(e);return [s.borderTopWidth,s.outlineStyle,s.boxShadow]}")
        outer=search.evaluate("(e)=>{const s=getComputedStyle(e.closest('.searchbox'));return [s.borderTopWidth,s.borderTopColor,s.boxShadow]}")
        assert inner==["0px","none","none"] and outer[:2]==["1px","rgb(20, 110, 198)"] and outer[2]=="rgb(212, 230, 246) 0px 0px 0px 3px",(target,inner,outer)
    app.evaluate("go('입출고내역')")
    main.locator('[data-new="입고입력"]').tap()
    editor=frame.locator("#editor")
    before=page.evaluate("JSON.stringify(testState)")
    editor.locator('button[type=submit]').tap()
    expect(editor.locator('.erp-entry-error').first).to_be_visible()
    expect(editor.locator('[data-erp-entry-error]').first).to_have_attribute("aria-invalid","true")
    assert page.evaluate("JSON.stringify(testState)")==before
    look=editor.locator('.qe-picker input[placeholder*="검색"]').first
    look.tap()
    ring=look.evaluate("(e)=>{const s=getComputedStyle(e);return [s.outlineStyle,s.boxShadow]}")
    assert ring[0]=="none" and ring[1]=="rgb(212, 230, 246) 0px 0px 0px 3px",ring
    active=editor.locator('[name="수량"]')
    active.tap()
    try:
        page.evaluate("""()=>{Object.defineProperty(visualViewport,'height',{configurable:true,get:()=>320});
            Object.defineProperty(visualViewport,'offsetTop',{configurable:true,get:()=>36});visualViewport.dispatchEvent(new Event('resize'))}""")
        expect(frame.locator('html')).to_have_class(re.compile('erp-popup-keyboard'))
        state=app.evaluate("""()=>{const rect=e=>e.getBoundingClientRect(),area=rect(document.querySelector('#editor .dialogbody')),
         bar=rect(document.querySelector('#editor .dialogactions')),ed=rect(document.querySelector('#editor')),field=rect(document.activeElement);
         return {bodyEnd:area.bottom,actionTop:bar.top,fieldEnd:field.bottom,barEnd:bar.bottom,
          editorEnd:ed.bottom,visibleEnd:parent.visualViewport.height+parent.visualViewport.offsetTop,
          mode:getComputedStyle(document.querySelector('#editor .dialogactions')).position}}""")
        assert state['mode']=='static' and state['bodyEnd']<=state['actionTop']+1 and state['fieldEnd']<=state['bodyEnd']+1,(state)
        assert state['barEnd']<=state['editorEnd']+1 and state['editorEnd']<=state['visibleEnd']+1,state
    finally:
        page.evaluate("""()=>{delete visualViewport.height;delete visualViewport.offsetTop;visualViewport.dispatchEvent(new Event('resize'))}""")
    editor.locator("#closeEditor").tap()
    expect(editor).not_to_be_visible()

def browser_back_keeps_dirty_receipt(page, ctx, app, frame, main):
    """Native Chromium back, with and without a dirty transaction."""
    app.evaluate("go('입출고내역')")
    main.locator('[data-new="입고입력"]').click()
    client=ctx.new_cdp_session(page)
    nav=client.send("Page.getNavigationHistory")
    entries=nav["entries"]
    previous=entries[nav["currentIndex"]-1]["id"]
    field=frame.locator('#editor [name="수량"]')
    field.click()
    field.fill('2')
    assert app.evaluate("txDraftDirty()")
    seen=[]
    def dismiss(d):
        seen.append(d.type)
        d.dismiss()
    page.on("dialog",dismiss)
    try:
        client.send("Page.navigateToHistoryEntry", {"entryId":previous})
        expect(frame.locator("#editor")).to_be_visible()
        expect(field).to_have_value('2')
        assert seen==["beforeunload"],seen
    finally:
        page.remove_listener("dialog",dismiss)
    field.fill('')
    assert not app.evaluate("txDraftDirty()")
    print('Browser Back prompted on a dirty receipt, cancel preserved the draft',flush=True)

def run(browser, label, width, height, mobile):
    context = browser.new_context(viewport={"width":width,"height":height}, is_mobile=mobile, has_touch=mobile, device_scale_factor=1)
    page = context.new_page()
    page.set_default_timeout(4500)
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    # Serve only local synthetic content. Block all external network requests.
    def route(req):
        url = req.request.url
        if url == ORIGIN + "/":
            req.fulfill(status=200, content_type="text/html; charset=utf-8", body=HOST)
        elif url == ORIGIN + "/before":
            req.fulfill(status=200, content_type="text/html; charset=utf-8", body="<!doctype html><title>Previous test page</title>")
        elif url.split("?",1)[0] == ORIGIN + "/erp/ui-standard-20261206.css":
            req.fulfill(path=str(ROOT / "erp/ui-standard-20261206.css"), content_type="text/css")
        elif url == ORIGIN + "/erp-next/operating.html":
            req.fulfill(status=200, content_type="text/html; charset=utf-8", body=SOURCE)
        elif url == ORIGIN + "/erp/mirstar-brand-20261205.png":
            req.fulfill(path=str(ROOT / "erp/mirstar-brand-20261205.png"), content_type="image/png")
        else:
            req.abort()
    context.route("**/*", route)
    try:
        page.goto(ORIGIN + "/before", wait_until="domcontentloaded")
        page.goto(ORIGIN + "/", wait_until="domcontentloaded")
        frame = page.frame_locator("iframe")
        main = frame.locator("#main")
        expect(main.locator("h1")).to_be_visible(timeout=10000)
        logo = frame.locator("#brandHome img.logo")
        expect(logo).to_be_visible()
        expect(logo).to_have_js_property("naturalWidth", 512)
        app = page.frames[1]
        dimensions = app.evaluate("()=>({width:innerWidth,mobile:matchMedia('(max-width:760px)').matches})")
        print(label+": viewport "+str(dimensions),flush=True)
        assert abs(dimensions["width"]-width)<=2 and dimensions["mobile"]==mobile, dimensions
        if mobile:
            expect(frame.locator("#hamb")).to_be_visible(timeout=5000)
        def confirm_discard(dialog):
            if dialog.type=="confirm" and dialog.message=="저장하지 않고 나가시겠습니까?":
                dialog.accept()
            else:
                errors.append("Unexpected dialog near editor exit: "+dialog.message)
                dialog.dismiss()
        def close_editor():
            # The fixture intentionally changes the form. Use the same confirmation an operator sees.
            page.on("dialog",confirm_discard)
            try:
                frame.locator("#closeEditor").click()
                expect(frame.locator("#editor")).not_to_be_visible()
            finally:
                page.remove_listener("dialog",confirm_discard)
        def nav(group,target):
            if mobile:
                frame.locator("#hamb").click()
            if group=="재고관리" and target in {"입고입력","입출고내역","출고입력","이동입력"}:
                toggle=frame.locator('[data-tx-nav="입출고"]')
                if toggle.get_attribute("aria-expanded") != "true":toggle.click()
                frame.locator("#sidebar [data-tx-history]").click()
                expect(main.locator("h1")).to_have_text("입출고 내역")
                if target!="입출고내역":
                    if mobile:main.locator("#txHistoryKind").select_option(target)
                    else:main.locator('.tx-kind-desktop [data-page="'+target+'"]').click()
                assert app.evaluate("page")==target
            elif group=="재고관리" and target=="재고현황":
                toggle=frame.locator('[data-tx-nav="재고"]')
                if toggle.get_attribute("aria-expanded") != "true":toggle.click()
                frame.locator('#sidebar [data-stock=""]').click()
                expect(main.locator("h1")).to_have_text("재고현황")
            else:
                # Dormant screens are not in the shipping menu; their saved-data readers and
                # controls are still tested in the isolated browser without changing shipped flags.
                app.evaluate("(p)=>{closeNav();page=p;query=from=to='';conditions=[];sortCol='';if(profitPages.has(p)){[from,to]=periodPreset('month');profitQuery='';profitSort='margin'}render()}",target)
                expect(main.locator("h1")).to_be_visible()
        def layout(name):
            bounds = app.evaluate("""()=>{const d=document.documentElement;return {width:innerWidth,scroll:d.scrollWidth}}""")
            assert bounds["scroll"] <= bounds["width"] + 2, (name,bounds)
            page.screenshot(path=str(ART / (label+"-"+name+".png")))
        # Start with clean navigation state; later tests intentionally enter hidden routes.
        shell_source=(ROOT / "erp" / "index.html").read_text(encoding="utf-8")
        for style_id in ("erp-mobile-popup-fixed","erp-mobile-sort-ui","erp-mobile-edit-unified"):
            css=re.search(r'<style id="'+style_id+r'">(.*?)</style>',shell_source,re.S)
            assert css,style_id
            app.add_style_tag(content=css.group(1))
        browser_back_keeps_dirty_receipt(page, context, app, frame, main)
        page.reload(wait_until="domcontentloaded")
        expect(main.locator("h1")).to_be_visible()
        app=page.frames[1]
        for style_id in ("erp-mobile-popup-fixed","erp-mobile-sort-ui","erp-mobile-edit-unified"):
            css=re.search(r'<style id="'+style_id+r'">(.*?)</style>',shell_source,re.S)
            app.add_style_tag(content=css.group(1))
        if mobile:
            phone_keyboard_popup(page, app, frame, main)
            mobile_capture_regression(page,app,frame,main)
        master_single_validation(page, app, frame, main)
        page.reload(wait_until="domcontentloaded")
        expect(main.locator("h1")).to_be_visible()
        app=page.frames[1]
        outbound_expiry(page, app, frame, main)
        page.reload(wait_until="domcontentloaded")
        expect(main.locator("h1")).to_be_visible()
        app=page.frames[1]
        for style_id in ("erp-mobile-popup-fixed","erp-mobile-sort-ui","erp-mobile-edit-unified"):
            css=re.search(r'<style id="'+style_id+r'">(.*?)</style>',shell_source,re.S)
            app.add_style_tag(content=css.group(1))
        bulk_registration(page, app, frame, main, width)
        page.reload(wait_until="domcontentloaded")
        expect(main.locator("h1")).to_be_visible()
        app=page.frames[1]
        # Report screens are temporarily unavailable across all menu entry points.
        checks=app.evaluate("""()=>{const names=['재고보고서','매입보고서','매출보고서','생산보고서'],old=data.__prefs,original=JSON.stringify(data);try{data.__prefs={...(old||{}),[device()]:{...preferences(),home:names[0],favorites:names,quickActions:names,widgets:names.map(x=>x+' 건수')}};nav();const checks={menu:!document.querySelector('#sidebar [data-group="보고서"]'),favorites:names.every(x=>!document.querySelector('#sidebar [data-page="'+x+'"]')),catalog:names.every(x=>!allPages().includes(x)&&!quickKeys.includes(x)&&!widgetOptions.includes(x+' 건수')),start:startupPage()==='대시보드',preserved:names.every(x=>Object.hasOwn(cfg,x)&&readOnly.has(x)&&Array.isArray(source(x)))};go(names[0]);checks.direct=page==='대시보드';return checks}finally{if(old===undefined)delete data.__prefs;else data.__prefs=old;nav();render();if(JSON.stringify(data)!==original)throw Error('Report visibility changed data')}}""")
        assert all(checks.values()),checks
        app.evaluate("go('입고입력')")
        main.locator('[data-new="입고입력"]').click()
        # New receipt layout: preserve all inputs, but keep product detail and finance folded.
        expect(frame.locator("#qeReceiptQuery")).to_be_visible()
        saved_style=app.evaluate("""()=>{const s=getComputedStyle(document.querySelector('#editor button[type="submit"]'));return [s.backgroundColor,s.color]}""")
        assert saved_style==["rgb(20, 91, 199)","rgb(255, 255, 255)"],saved_style
        assert app.evaluate("""()=>getComputedStyle(document.querySelector('#txEntryControls [data-tx-mode][aria-pressed=true]')).backgroundColor""")=="rgb(234, 242, 255)"
        assert app.evaluate("""()=>[...document.querySelectorAll('#txEntryControls button')].every(x=>getComputedStyle(x).minHeight===(innerWidth<=760?'44px':'38px'))""")
        assert app.evaluate("""()=>{const c=q=>getComputedStyle(document.querySelector(q));const phone=innerWidth<=760;return c('#editor.tx-page .dialoghead').backgroundColor===(phone?'rgb(38, 51, 69)':'rgba(0, 0, 0, 0)')&&c('#txEntryControls').backgroundColor===(phone?'rgba(0, 0, 0, 0)':'rgb(255, 255, 255)')&&c('#editTitle').fontSize===(phone?'20px':'26px')}""")
        expect(frame.locator("#fields .qe-section").first.locator("summary")).to_have_text("품목 정보 직접 입력 / 수정")
        expect(frame.locator('#fields [name="LOT"]')).not_to_be_visible()
        expect(frame.locator('#fields [name="수량"]')).to_be_visible()
        for name in ("창고","보관상태","보관조건"):
            expect(frame.locator('#fields [name="'+name+'"]')).to_have_count(0)
        expect(frame.locator('#fields [name="품목명"]')).not_to_be_visible()
        # Exercise search and selection with isolated master data, without persisting it.
        close_editor()
        app.evaluate("""()=>{window.qeOldMaster=data['품목관리'];data['품목관리']=[{'품목코드':'QEA','품목명':'검증알전각','분류':'원료육','하위분류':'우육','원산지':'호주','브랜드':'AMH','단위':'kg'},{'품목코드':'QEB','품목명':'검증폭립','분류':'완제품','하위분류':'매입판매','단위':'팩'},{'품목코드':'QEC','품목명':'검증포장박스','분류':'부자재','하위분류':'박스','단위':'개'}];openEditor('입고입력')}""")
        q=frame.locator("#qeReceiptQuery")
        q.fill("AMH")
        expect(frame.locator(".qe-choice")).to_have_count(1)
        frame.locator(".qe-choice").click()
        expect(frame.locator('#fields [name="품목명"]')).to_have_value("검증알전각")
        expect(frame.locator('#fields [name="브랜드"]')).to_have_value("AMH")
        expect(frame.locator('#fields [name="원산지"]')).to_have_value("호주")
        expect(frame.locator('#fields [name="수량"]')).to_have_value("")
        expect(frame.locator('#fields [name="LOT"]')).to_have_value("")
        q.fill("폭립")
        q.press("Enter")
        expect(frame.locator('#fields [name="분류"]')).to_have_value("완제품")
        expect(frame.locator('#fields [name="단위"]')).to_have_value("팩")
        q.fill("ㅍㅈ")
        expect(frame.locator(".qe-choice")).to_have_count(1)
        frame.locator(".qe-choice").click()
        expect(frame.locator('#fields [name="단위"]')).to_have_value("개")
        app.evaluate("""()=>{if(window.qeOldMaster===undefined)delete data['품목관리'];else data['품목관리']=window.qeOldMaster;delete window.qeOldMaster}""")
        assert frame.locator('#fields [name="품목명"]').count()==1
        assert frame.locator('#fields [name="단가"]').count()==1
        close_editor()
        diet=app.evaluate("""()=>{const retired=['이력추적'],before=JSON.stringify(data);const checks={retired:retired.every(x=>!allPages().includes(x)&&!quickOptions.some(o=>o[1]===x)&&Object.hasOwn(cfg,x)),cards:['미처리 작업','월간 현황'].every(x=>!widgetOptions.includes(x)),finance:quickOptions.every(o=>!(linkedFinancePages.has(o[1])&&o[3]==='new')),range:JSON.stringify(priceRangeQuick())===JSON.stringify(listRangeQuick)};go('이력추적');checks.history=page==='입출고내역';go('재고조정');checks.adjust=page==='재고조정'&&!!document.querySelector('[data-stock-adjust]')&&allPages().includes('재고조정')&&quickOptions.some(o=>o[1]==='재고조정'&&o[3]==='page')&&!quickOptions.some(o=>o[1]==='재고조정'&&o[3]==='new');go('대시보드');checks.unchanged=before===JSON.stringify(data);return checks}""")
        assert all(diet.values()),diet
        layout("dashboard")
        nav("재고관리","입고입력")
        layout("inbound")
        # Register buttons are peer actions, one tap from the heading on all widths.
        registration=main.locator('.logistics-register-group [data-new="입고입력"]')
        expect(registration).to_be_visible()
        expect(main.locator('.logistics-register-group [data-new]')).to_have_count(3)
        assert app.evaluate("""()=>[...document.querySelectorAll('.logistics-register-group [data-new]')].every(e=>{const r=e.getBoundingClientRect();return r.left>=-1&&r.right<=innerWidth+1&&r.top<innerHeight&&r.height>=33})""")
        app.evaluate("""()=>{data['품목관리']=[...(data['품목관리']||[]),{'품목명':'자동검증꽃갈비','분류':'원료육','하위분류':'우육','원산지':'미국','브랜드':'TEST','단위':'kg','보관조건':'냉동'}]}""")
        expect(main.locator(".footerbar")).to_have_count(0)
        if not mobile:
            expect(main.locator("#searchsubmit")).not_to_be_visible()
        main.locator('[data-period="custom"]:visible').first.click()
        expect(frame.locator("#rangeDialog")).to_be_visible()
        expect(frame.locator('[data-range-preset="all"]')).to_have_text("전체")
        frame.locator("#rangeCancel").click()
        dates=app.evaluate("""()=>{from='2026-11-01';to='2026-11-30';const ok=match({'날짜':'2026-11-20'})&&!match({'날짜':''})&&!match({'날짜':'2026-02-31'});from=to='';return ok}""")
        assert dates
        assert app.evaluate("()=>searchIncludes('참선우','ㅊㅅㅇ')&&searchIncludes('참선우','선')&&!searchIncludes('참선우','ㄱㄱㄱ')")
        main.locator("#filterbtn").click()
        expect(frame.locator("#addcondition")).to_be_visible()
        frame.locator('[data-addfield="품목명"]').click()
        expect(frame.locator('[data-addfield="품목명"]')).to_have_count(0)
        expect(frame.locator("#conditionrows .condition")).to_have_count(1)
        frame.locator("#addcondition").click()
        expect(frame.locator("#conditionrows .condition")).to_have_count(2)
        assert app.evaluate("()=>draft.length===2&&draft[0].field!==draft[1].field")
        frame.locator('[data-remove="1"]').click()
        expect(frame.locator("#conditionrows .condition")).to_have_count(1)
        frame.locator("#closefilter").click()
        main.locator('[data-new="입고입력"]').click()
        expect(frame.locator("#editor")).to_be_visible()
        form=frame.locator("#editorform")
        def field(name): return form.locator('[name="'+name+'"]')
        def setfield(name,value):
            if name=="LOT" and field("제조사 LOT").count(): name="제조사 LOT"
            el=field(name)
            if el.count():
                # User-visible collapsed sections must be opened before interacting.
                if not el.is_visible():
                    section=el.locator("xpath=ancestor::details[1]")
                    if section.count() and section.get_attribute("open") is None:
                        section.locator("summary").click()
                if el.evaluate("(e)=>e.tagName")== "SELECT": el.select_option(label=value)
                else: el.fill(value)
        for k,v in {"날짜":"2026-11-20","품목명":"자동검증꽃갈비","업체명":"테스트업체","분류":"원료육","하위분류":"우육","원산지":"미국","브랜드":"TEST","보관상태":"냉동","창고":"냉동고","LOT":"TEST-1","수량":"10","단위":"kg"}.items():
            setfield(k,v)
        # The shipping logistics form intentionally omits finance inputs.
        expect(field("거래유형")).not_to_be_visible()
        expect(field("단가")).not_to_be_visible()
        page.screenshot(path=str(ART/(label+"-editor.png")))
        box=frame.locator("#editor").bounding_box()
        assert box and box["x"]>=-2 and box["x"]+box["width"]<=width+2, box
        form.locator('button[type="submit"]').click()
        expect(frame.locator("#editor")).not_to_be_visible()
        state=page.evaluate("window.testState")
        assert len(state["입고입력"])==1, state
        assert float(state["입고입력"][0]["수량"])==10
        assert state['입고입력'][0]['보관조건']=='냉동' and state['입고입력'][0]['창고']=='냉동고'
        assert state['입고입력'][0]['LOT']=='R-261120-001' and state['입고입력'][0]['제조사 LOT']=='TEST-1',state
        expect(main.locator("#resultcount")).to_contain_text("1")
        main.locator("#search").fill("없는품목")
        expect(main.locator("#resultcount")).to_contain_text("0")
        main.locator("#search").fill("자동검증꽃")
        expect(main.locator("#resultcount")).to_contain_text("1")
        main.locator("#reset").click()
        main.locator('[data-new="입고입력"]').click()
        close_editor()
        expect(frame.locator("#editor")).not_to_be_visible()
        assert len(page.evaluate("window.testState")["입고입력"])==1
        # Exercise actual application inventory replay and sequence/identity logic with isolated state.
        result=app.evaluate("""()=>{const r=rows('입고입력')[0], original=structuredClone(r); const move={...r,'날짜':'2026-11-21','구분':'해동','출발상태':'냉동','도착상태':'해동','출발창고':'냉동고','도착창고':'냉장고','수량':4};const moved=saveEvent('이동입력',move);const afterMove=inventory().map(x=>[x['보관상태'],Number(x['수량'])]);const out={...r,'날짜':'2026-11-22','구분':'출고','수량':2,'거래유형':'비거래','단가':null};const sold=saveEvent('출고입력',out);const bad=saveEvent('출고입력',{...out,'수량':100});const after=inventory().reduce((a,x)=>a+Number(x['수량']),0);const edit=saveEvent('입고입력',{...r,'비고':'수정 테스트'},0);const kept=rows('입고입력')[0];return {moved,afterMove,sold,bad,after,edit,seq:kept._seq===original._seq&&move._seq<out._seq&&original._seq<move._seq,registered:kept._registeredAt===original._registeredAt&&kept._registeredBy===original._registeredBy}}""")
        assert result["moved"] and result["sold"] and not result["bad"], result
        assert sorted(x[1] for x in result["afterMove"])==[4,6] and result["after"]==8, result
        assert result["edit"] and result["seq"] and result["registered"],result
        # Paired frozen and thawed LOTs must be filtered by movement type.
        app.evaluate("openEditor('이동입력')")
        query=frame.locator("#coreStockQuery")
        search_choices=frame.locator(".qe-choice")
        query.fill("자동검증꽃갈비")
        expect(search_choices).to_have_count(1)
        expect(search_choices.first).to_contain_text("냉동")
        search_choices.first.click()
        kind=frame.locator('#editorform [name="구분"]')
        kind.select_option(label="재냉동")
        expect(frame.locator(".qe-selected")).to_contain_text("재고를 다시 선택")
        query.fill("자동검증꽃갈비")
        expect(search_choices).to_have_count(1)
        expect(search_choices.first).to_contain_text("해동")
        assert app.evaluate("""()=>[...$('coreStockPick').options].filter(x=>x.value).every(x=>x.textContent.includes(' · 해동 · '))""")
        search_choices.first.click()
        kind.select_option(label="냉장보관")
        expect(frame.locator(".qe-selected")).to_contain_text("해동")
        close_editor()
        safety=app.evaluate("""()=>{const r=rows('입고입력')[0],snapshot=JSON.stringify(data),old=structuredClone(data);try{r['소비기한']='2027-01-01';const after=JSON.stringify(data);const conflict=saveEvent('입고입력',{...r,'소비기한':'2027-02-01'});const rejected=!conflict&&JSON.stringify(data)===after;const preview=dashboardStockPreview();return {rejected,preview:preview.includes('자동검증꽃갈비')&&preview.includes('8 kg')}}finally{data=old;if(JSON.stringify(data)!==snapshot)throw Error('fixture restore failed')}}""")
        assert all(safety.values()),safety
        storage=app.evaluate("""()=>{const old=data,before=JSON.stringify(data);try{data=structuredClone(data);const r={...rows('입고입력')[0],'품목명':'보관방법검증소스','분류':'부재료','하위분류':'소스','LOT':'STORAGE-1','수량':5,'날짜':'2026-11-23'};data['품목관리'].push({'품목명':r['품목명'],'분류':r['분류'],'하위분류':r['하위분류'],'단위':r['단위'],'보관조건':'실온'});const prepared=prepareReceiptStorage(r)==='',accepted=saveEvent('입고입력',r);const item=inventory().find(x=>x.LOT==='STORAGE-1');const condition=item?.['보관조건']==='실온'&&item?.['창고']===noStockLocation&&viewValue(item,'창고','재고현황')==='';const out={...item,'날짜':'2026-11-24','구분':'출고','거래유형':'비거래','수량':2};const sold=saveEvent('출고입력',out);const move={...item,'날짜':'2026-11-24','구분':'기타 이동','출발상태':noStockLocation,'도착상태':'냉장','출발창고':noStockLocation,'도착창고':'냉장고','수량':1};const rejected=!saveEvent('이동입력',move);const left=inventory().find(x=>x.LOT==='STORAGE-1');return {prepared,accepted,condition,sold,rejected,preserved:left?.['수량']===3&&left?.['보관조건']==='실온',columns:cfg['품목관리'].includes('보관조건')&&columnLabel('보관조건')==='보관방법'}}finally{data=old;if(JSON.stringify(data)!==before)throw Error('fixture restore failed')}}""")
        assert all(storage.values()),storage
        app.evaluate("go('대시보드')")
        expect(main.locator(".diet-stock-preview")).to_contain_text("8 kg")
        assert app.evaluate("""()=>{const c=q=>getComputedStyle(document.querySelector(q));return c('.ws-dash-heading h1').fontSize==='26px'&&c('.ws-dash-metrics .metric').borderTopWidth==='1px'&&c('.quick').borderRadius===(innerWidth<=760?'11px':'8px')&&c('main .panelhead').backgroundColor==='rgb(255, 255, 255)'}""")
        assert app.evaluate("""()=>{const rr=[...document.querySelectorAll('#main .quick-link[data-new]')];return rr.length>=3&&rr.every(x=>{const s=getComputedStyle(x);return s.backgroundColor==='rgb(255, 255, 255)'&&s.color==='rgb(20, 91, 199)'&&s.minHeight===(innerWidth<=760?'44px':'38px')})}""")
        amber_check=app.evaluate(r"""()=>{const node=document.createElement('div');node.innerHTML='<div class="ws-dash-metrics"><button class="metric" data-page="소비기한관리"><span class="metricicon orange">임박</span></button><button class="metric" data-page="재고현황"><span class="metricicon">재고</span></button></div><div class="storage-state" data-state="해동">해동</div><div class="expiry-alert-summary"><span class="expiry-soon">임박</span><span class="expiry-late">만료</span></div><div class="ux-expiring">임박</div><div class="notice-dot"></div><div class="bulk-duplicate">중복</div>';document.querySelector('#main').append(node);try{const st=q=>getComputedStyle(node.querySelector(q));const [a,b]=[st('[data-page="소비기한관리"]'),st('[data-page="재고현황"]')];return {dashboard:a.borderTopColor===b.borderTopColor,icons:st('.metricicon.orange').backgroundColor===st('[data-page="재고현황"] .metricicon').backgroundColor,thaw:st('.storage-state').color==='rgb(68, 92, 118)',soon:st('.expiry-soon').backgroundColor===(innerWidth<=760?'rgb(231, 237, 243)':'rgb(255, 218, 36)')&&st('.expiry-soon').color===(innerWidth<=760?'rgb(52, 67, 87)':'rgb(49, 36, 4)'),late:st('.expiry-late').backgroundColor==='rgb(207, 32, 72)'&&st('.expiry-late').color==='rgb(255, 255, 255)',mobile:innerWidth>760||st('.ux-expiring').backgroundColor==='rgb(237, 241, 245)',notice:st('.notice-dot').backgroundColor===getComputedStyle(document.body).getPropertyValue('--blue').trim().replace(/^#([\da-f]{2})([\da-f]{2})([\da-f]{2})$/i,(_,r,g,b)=>'rgb('+[r,g,b].map(x=>parseInt(x,16)).join(', ')+')'),duplicates:st('.bulk-duplicate').color==='rgb(68, 92, 118)'}}finally{node.remove()}}""")
        assert all(amber_check.values()),amber_check
        attention=app.evaluate("""()=>{const metric=document.querySelector('.ws-dash-metrics button[data-page="소비기한관리"]'),old=metric.getAttribute('data-erp-attention');metric.setAttribute('data-erp-attention','1');try{return [getComputedStyle(metric).borderTopColor,getComputedStyle(metric.querySelector('.metricicon')).backgroundColor]}finally{if(old===null)metric.removeAttribute('data-erp-attention');else metric.setAttribute('data-erp-attention',old)}}""")
        assert attention==["rgb(216, 225, 237)" if mobile else "rgb(203, 213, 225)","rgb(238, 242, 247)"],attention
        assert app.evaluate("""()=>{const states=[['냉동','frozen'],['냉장','chilled'],['해동','thawed']];return states.every(([name,role])=>stateCell('출발상태',name).includes(role)&&stateCell('도착상태',name).includes(role))&&stateCell('상태','완료').includes('data-erp-tone="ok"')&&stateCell('검수결과','부적합').includes('data-erp-tone="error"')&&stateCell('품목명','완료')==='완료'}""")
        app.evaluate("go('입출고내역')")
        assert app.evaluate("""()=>getComputedStyle(document.querySelector("#main")).getPropertyValue("--erp-yellow").trim()""")=="#ffda24"
        peer_buttons=main.locator(".logistics-register-group button")
        expect(peer_buttons).to_have_count(3)
        for peer in peer_buttons.all():
            expect(peer).to_have_css("background-color","rgb(255, 255, 255)")
            expect(peer).to_have_css("color","rgb(20, 91, 199)")
        expect(main.locator("#csv")).to_have_css("background-color","rgb(237, 248, 242)" if mobile else "rgb(0, 125, 70)")
        if mobile: expect(main.locator("#csv")).to_have_css("color","rgb(0, 125, 70)")
        style_contract=app.evaluate("""()=>{const pick=q=>{const s=getComputedStyle(document.querySelector(q));return [s.backgroundColor,s.color,s.borderTopColor,s.borderRadius,s.minHeight]};return {secondary:[pick('#filterbtn'),pick('#reset'),pick('#csv')],primary:[...document.querySelectorAll('.logistics-register-group button')].map(e=>{const s=getComputedStyle(e);return [s.borderRadius,s.minHeight,s.color]})}}""")
        assert app.evaluate("""()=>getComputedStyle(document.querySelector('#main .erp-query-panel')).backgroundColor""")=="rgb(255, 255, 255)"
        assert style_contract["secondary"][0]==style_contract["secondary"][1],style_contract
        assert style_contract["secondary"][0][-2:]==style_contract["secondary"][2][-2:],style_contract
        assert all(x==["7px","44px" if mobile else "38px","rgb(20, 91, 199)"] for x in style_contract["primary"]),style_contract
        app.evaluate("go('매입관리')")
        expect(main.locator('[data-new="매입관리"]')).to_have_count(0)
        assert app.evaluate("viewValue({상태:'미정산'},'상태','미지급금')==='미정산 · 별도 자료'")
        assert app.evaluate("()=>{openEditor('매입관리');return !$('editor').open}")
        # Raw-meat PC presentation keeps measured widths and unified display names.
        saved_before=page.evaluate("JSON.stringify(window.testState)")
        app.evaluate("go('재고현황',{category:'원료육',warehouse:''})")
        expect(main.locator('.sky-stock-card')).to_have_count(0)
        expect(frame.locator("body>header")).to_have_css("background-color","rgb(38, 51, 69)")
        expect(frame.locator("#brandHome")).to_have_css("color","rgb(255, 255, 255)")
        expect(main.locator("#filterbtn")).to_have_css("background-color","rgb(255, 255, 255)")
        expect(main.locator("#csv")).to_have_css("background-color","rgb(237, 248, 242)" if mobile else "rgb(0, 125, 70)")
        if mobile: expect(main.locator("#csv")).to_have_css("color","rgb(0, 125, 70)")
        expect(main.locator(".stock-color-mix")).to_have_attribute("aria-label","보관상태별 중량: 냉동 4 kg, 해동 4 kg")
        expect(main.locator(".stock-color-mix>i")).to_have_count(2)
        expect(main.locator(".stock-color-mix i[data-stock-color=frozen]")).to_have_css("background-color","rgb(22, 140, 250)")
        expect(main.locator(".stock-color-mix i[data-stock-color=thawed]")).to_have_css("background-color","rgb(182, 228, 38)")
        expect(main.locator(".stock-color-state[data-stock-color=thawed]").first).to_be_visible()
        assert app.evaluate("""()=>{const r={'보관상태':'냉장','단위':'kg','수량':2};const bar=stockMixHtml([r,{...r,'단위':'개','수량':99}]);return bar.includes('냉장 2 kg')&&bar.includes('chilled')&&stockMixHtml([{...r,'단위':'개'}])===''&&stockExpiryTag(-1).includes('late')&&stockExpiryTag(5).includes('D-5')&&stockExpiryTag(8)===''&&stockExpiryTag(null)===''}""")
        main.locator("#search").fill("없는품목")
        expect(main.locator(".stock-color-mix")).to_have_count(0)
        main.locator("#search").fill("")
        expect(main.locator(".stock-color-mix")).to_be_visible()
        assert app.evaluate("""()=>inventory().filter(r=>r['분류']==='원료육').map(r=>[r['창고'],Number(r['수량'])]).sort()""")==[["냉동고",4],["냉장고",4]]
        if mobile:
            expect(main.locator("table.raw-meat-fit")).to_have_count(0)
            expect(main.locator("#mobileStockList .stock-mobile-item")).to_have_count(2)
            expect(main.locator("#mobileStockList .diet-stock-total")).to_have_text("합계 8 kg")
            expect(main.locator("#mobileStockList .diet-stock-total")).to_have_css("background-color","rgb(238, 242, 247)")
        else:
            meat_table=main.locator("table.raw-meat-fit")
            expect(meat_table).to_be_visible()
            expect(meat_table.locator("thead th").first).to_have_css("background-color","rgb(238, 242, 247)")
            for key,label_text in [('하위분류','육류'),('품목명','품목명'),('수량','중량(kg)'),('업체명','거래처')]:
                expect(meat_table.locator('th[data-sort="'+key+'"]')).to_have_text(label_text)
            measure_columns="()=>[...document.querySelectorAll('table.raw-meat-fit th')].map(e=>e.getBoundingClientRect().width)"
            widths=app.evaluate(measure_columns)
            assert len(widths)==11 and widths[5]>widths[1],widths
            expect(meat_table.locator("th.swa-col")).to_have_text("작업")
            expect(meat_table.locator("[data-stock-work]")).to_have_count(2)
            check_fit=app.evaluate("""()=>{const t=document.querySelector('table.raw-meat-fit');const rr=[...t.tBodies[0].rows];return {heights:rr.map(r=>r.getBoundingClientRect().height),fit:[...t.querySelectorAll('th,td')].every(c=>c.scrollWidth<=c.clientWidth+2),totals:[...t.querySelectorAll('.stock-inline-total')].every(x=>getComputedStyle(x).visibility==='visible')}}""")
            assert max(check_fit["heights"])-min(check_fit["heights"])<1 and check_fit["fit"] and check_fit["totals"],check_fit
            main.locator("#search").fill("없는품목")
            expect(main.locator("#resultcount")).to_contain_text("0")
            assert all(abs(a-b)<1 for a,b in zip(widths,app.evaluate(measure_columns)))
            main.locator("#reset").click()
            # Reset clears the selected stock category as well as the query.
            app.evaluate("go('재고현황',{category:'원료육',warehouse:''})")
            meat_table.locator('th[data-sort="품목명"]').click()
            assert all(abs(a-b)<1 for a,b in zip(widths,app.evaluate(measure_columns)))
            expect(meat_table.locator('th[data-sort="단위"]')).to_have_count(0)
            assert app.evaluate("getComputedStyle(document.querySelector('table.raw-meat-fit td[data-column=수량]')).textAlign")=="right"
            assert app.evaluate("getComputedStyle(document.querySelector('table.raw-meat-fit td[data-column=소비기한]')).textAlign")=="center"
            assert app.evaluate("getComputedStyle(document.querySelector('table.raw-meat-fit td[data-column=품목명]')).textAlign")=="left"
            layout("raw-meat-fit")
        # Existing stock row shortcuts must select exact stock and never save on open/cancel.
        if mobile:
            main.locator("#mobileStockList .stock-mobile-item").first.locator("summary").click()
        work=main.locator("[data-stock-work]:visible").first
        key=work.get_attribute("data-stock-work")
        work.click()
        expect(frame.locator("#stockWorkDialog")).to_be_visible()
        frame.locator('[data-swa-action="out"]').click()
        expect(frame.locator("#editor")).to_be_visible()
        expect(frame.locator("#coreStockQuery")).not_to_be_visible()
        assert app.evaluate("(k)=>{const vals=Object.fromEntries(new FormData($('editorform')));return swaKey(swaSourceRecord('출고입력',vals))===k&&$('coreStockPick').swaCheck()===''}",key)
        expect(frame.locator('#fields [name="수량"]')).to_have_value("")
        frame.locator(".qe-full").click()
        assert app.evaluate("(k)=>Number(qeField('수량').value)===Number(qtyOf(swaFind(inventory(),k)))",key)
        close_editor()
        work.click()
        frame.locator('[data-swa-action="move"]').click()
        expect(frame.locator("#editor")).to_be_visible()
        expect(frame.locator('#fields [name="구분"]')).to_have_value("")
        assert app.evaluate("(k)=>swaKey(swaSourceRecord('이동입력',Object.fromEntries(new FormData($('editorform')))))===k",key)
        close_editor()
        work.click()
        frame.locator('[data-swa-action="adjust"]').click()
        expect(frame.locator("#stockAdjustmentDialog")).to_be_visible()
        assert app.evaluate("(k)=>{const i=$('adjustLot').value;return i!==''&&swaKey(adjustmentCandidates()[Number(i)])===k}",key)
        adjust=frame.locator("#stockAdjustmentDialog")
        adjust.locator('[name="actual"]').fill(str(app.evaluate('()=>Number(qtyOf(adjustmentCandidates()[Number($("adjustLot").value)]))+1')))
        adjust.locator('[name="reason"]').fill('격리 저장 실패 검증')
        page.evaluate('testReject=true')
        try:
            adjust.locator('button[type=submit]').click()
            expect(adjust.locator('.erp-form-save-error')).to_be_visible()
            expect(adjust.locator('[name="reason"]')).to_have_value('격리 저장 실패 검증')
        finally:
            page.evaluate('testReject=false')
        close=adjust.get_by_role('button',name='닫기')
        hit=close.bounding_box()
        assert hit and hit["width"]>=(44 if mobile else 38) and hit["height"]>=(44 if mobile else 38),hit
        close.click()
        assert page.evaluate("JSON.stringify(window.testState)")==saved_before
        app.evaluate("go('재고현황',{category:'',warehouse:''})")
        expect(main.locator("table.raw-meat-fit")).to_have_count(0)
        if not mobile:
            expect(main.locator('th[data-sort="품목명"]')).to_have_text("품목명")
        assert page.evaluate("JSON.stringify(window.testState)")==saved_before
        nav("재고관리","입출고내역")
        if mobile:
            expect(main.locator(".mobile-record").first).to_contain_text("테스트업체")
            assert main.locator("#mobileSort option").count()<=7
        else:
            expect(main.locator('th[data-sort="단위"]')).to_have_count(0)
            expect(main.locator('th[data-sort="업체명"]')).to_have_text("거래처")
            assert main.locator('td[data-column="수량"]').first.inner_text().endswith(" kg")
        layout("transactions")
        # Synthetic long strings, mixed units, zero vs missing, and visual-only state.
        polish=app.evaluate("""()=>{const old=data,previous=page;try{data=structuredClone(data);const base=rows('입고입력')[0],name='아주긴품목명'.repeat(8),supplier='아주긴공급거래처명'.repeat(6),brand='LONG-BRAND-'.repeat(10);for(const [i,u,q] of [[1,'kg',12345.678],[2,'kg',1.2],[3,'개',12]]){const r={...base,'품목명':name,'업체명':supplier,'브랜드':brand,'LOT':'POLISH-'+i,'수량':q,'단위':u,'날짜':'2026-11-25'};if(!saveEvent('입고입력',r))throw Error('fixture saveEvent')}go('재고현황',{category:'원료육',warehouse:''});query=name;refresh();const checks={format:displayNumber(12345.678)==='12,345.678'&&displayNumber(0)==='0'&&displayNumber(null)==='—',single:stockInlineTotals([inventory().find(x=>x['LOT']==='POLISH-1')]).size===0,total:document.querySelectorAll('.diet-stock-total,.stock-inline-total').length===1,units:document.querySelector('#main').textContent.includes('12,345.678')&&document.querySelector('#main').textContent.includes('12 개'),label:device()==='mobile'||document.querySelector('th[data-sort=수량]').textContent==='수량',width:document.documentElement.scrollWidth<=innerWidth+2};if(device()==='pc'){checks.cells=[...document.querySelectorAll('table.raw-meat-fit th,table.raw-meat-fit td')].every(c=>c.scrollWidth<=c.clientWidth+2);sortCol='수량';sortDir=-1;const rr=filtered();checks.sort=rr.filter(x=>unitOf(x)==='kg').map(qtyOf).join(',')==='12345.678,1.2'}return checks}finally{data=old;go(previous)}}""")
        assert all(polish.values()),polish
        assert page.evaluate("JSON.stringify(window.testState)")==saved_before
        main.locator("#filterbtn").click()
        frame.locator('[data-addfield="업체명"]').click()
        expect(frame.locator('#conditionrows select')).to_have_value("업체명")
        expect(frame.locator('#conditionrows select option:checked')).to_have_text("거래처")
        frame.locator("#closefilter").click()
        app.evaluate("go('일정관리')")
        main.locator("#workNew").click()
        expect(frame.locator("#workScope")).not_to_be_visible()
        assert app.evaluate("document.getElementById('workScope').value")== "개인"
        frame.locator("#workCancel").click()
        # Price module tests run when that feature exists, not on the pre-feature baseline.
        if app.evaluate("typeof parsePrice === 'function'"):
            price=app.evaluate("""()=>({missing:parsePrice('')===null,zero:parsePrice('0')===0,bad:Number.isNaN(parsePrice('-1')),free:priceAmount({'단가':0,'수량':3})===0,unknown:priceAmount({'단가':null,'수량':3})===null,vat:priceAmount({'단가':100,'수량':3,'세금구분':'과세(별도)'})===330})""")
            assert all(price.values()),price
            # Retained finance calculations are still tested using the real save path on
            # the isolated host. The shipping form must not expose the hidden fields.
            assert app.evaluate("!allPages().includes('단가관리')&&!allPages().includes('매입관리')")
            def receipt(day, lot, qty, price_value):
                assert app.evaluate("""([day,lot,qty,value])=>{
                    const exemplar=rows('입고입력')[0],r={...exemplar,'날짜':day,'LOT':'',
                      '제조사 LOT':lot,'수량':Number(qty),'거래유형':'매입',
                      '세금구분':'면세','단가':value===''?null:Number(value),
                      '정산금액':null,_autoLot:true};
                    delete r._tradeId;delete r._seq;
                    return saveEvent('입고입력',r)&&persist()
                }""",[day,lot,qty,price_value])
            receipt("2026-11-23","TEST-2","5","100")
            receipt("2026-11-24","TEST-3","2","")
            receipt("2026-11-25","TEST-4","2","0")
            actual=page.evaluate("window.testState['입고입력'].slice(-3).map(r=>r['단가'])")
            assert actual==[100,None,0],actual
            # Purchase price is intentionally hidden from the default navigation.
            nav("보존 기능","단가관리")
            expect(main.locator("h1")).to_have_text("매입단가")
            if mobile:
                expect(main.locator(".price-mobile-metrics").first).to_contain_text("최근 매입단가")
            else:
                expect(main.locator('th[data-sort="최근 단가"]')).to_have_text("최근 매입단가")
            paid_key=app.evaluate("()=>priceGroups(filtered(),'item').find(g=>priceStats(g.rows).avg===100)?.key")
            assert paid_key, "the positive-price fixture must be visible in its purchase group"
            paid_button=next(el for el in main.locator('[data-price-detail]').all() if el.get_attribute('data-price-detail')==paid_key)
            paid_button.click()
            expect(main.locator(".price-detail")).to_be_visible()
            expect(main.locator(".price-detail")).to_contain_text("가중평균 단가")
            main.locator(".price-weighted summary").click()
            expect(main.locator(".price-weighted")).to_contain_text("100원")
            main.locator('[data-price-graph]').click()
            expect(main.locator(".price-chart svg").first).to_be_visible()
            if mobile:
                history=main.locator('[data-price-sort-open="history"]')
                party=main.locator('[data-price-sort-open="party"]')
                dialog=frame.locator("#priceSortDialog")
                expect(history).to_be_visible()
                expect(party).to_have_count(0)
                expect(main.locator('[data-price-detail-select],[data-price-detail-direction]')).to_have_count(0)
                history.click()
                expect(dialog).to_be_visible()
                expect(dialog.locator(".price-sort-option")).to_have_count(2)
                expect(dialog.locator(".price-sort-arrow")).to_have_count(1)
                dates_button=dialog.locator('[data-price-sort-column="날짜"]')
                expect(dates_button).to_have_attribute("aria-label","날짜 내림차순")
                dates_button.click()
                expect(dates_button).to_have_attribute("aria-label","날짜 오름차순")
                dates=main.locator(".price-history-mobile .price-history-sub").all_text_contents()
                assert dates==sorted(dates),dates
                dates_button.click()
                expect(dates_button).to_have_attribute("aria-label","날짜 내림차순")
                dates=main.locator(".price-history-mobile .price-history-sub").all_text_contents()
                assert dates==sorted(dates,reverse=True),dates
                price_button=dialog.locator('[data-price-sort-column="단가"]')
                price_button.click()
                expect(price_button).to_have_attribute("aria-label","단가 오름차순")
                expect(dialog.locator(".price-sort-arrow")).to_have_count(1)
                expect(dates_button).to_have_attribute("aria-pressed","false")
                prices=main.locator(".price-history-mobile .stock-mobile-bottom strong").all_text_contents()
                assert prices[-1]=="—" and prices[0]=="0원",prices
                price_button.click()
                prices=main.locator(".price-history-mobile .stock-mobile-bottom strong").all_text_contents()
                assert prices[-1]=="—" and prices[0]=="100원",prices
                page.screenshot(path=str(ART/(label+"-sort-dialog.png")))
                frame.locator("#priceSortClose").click()
                expect(dialog).not_to_be_visible()
                expect(history).to_contain_text("단가")
                assert app.evaluate("priceDetailSort.party.col")== "최근 단가"
                expect(main.locator(".price-chart svg").first).to_be_visible()
            else:
                expect(main.locator('[data-price-sort-open]')).to_have_count(0)
                header=main.locator('[data-price-detail-sort="history"][data-price-column="날짜"]')
                expect(header).to_have_attribute("aria-sort","descending")
                header.click()
                expect(header).to_have_attribute("aria-sort","ascending")
                header.click()
                expect(header).to_have_attribute("aria-sort","descending")
            # Real touch input on a dense, isolated 101-point graph; no real data changes.
            if mobile:
                app.evaluate("""()=>{const el=document.querySelector('.price-chart');priceGraphView=null;el.outerHTML=priceGraph(Array.from({length:101},(_,i)=>({label:new Date(Date.UTC(2026,6,i+1)).toISOString().slice(0,10)+' · TEST',v:1000+i*100})),'TEST','test-touch');priceGraphMount()}""")
                main.locator('[data-price-zoom="in"]').click()
                graph=main.locator(".price-graph-scroll")
                graph.scroll_into_view_if_needed()
                box=graph.bounding_box()
                assert box,box
                x=box["x"]+box["width"]*.72
                y=box["y"]+box["height"]*.42
                before=app.evaluate("priceGraphView.start")
                cdp=context.new_cdp_session(page)
                def touch(kind,x=0,y=0):
                    cdp.send("Input.dispatchTouchEvent",{"type":kind,"touchPoints":[] if kind=="touchEnd" else [{"x":x,"y":y,"id":1}]})
                touch("touchStart",x,y)
                touch("touchMove",x-20,y)
                first=app.evaluate("priceGraphView.start")
                touch("touchMove",x-60,y)
                second=app.evaluate("priceGraphView.start")
                touch("touchEnd")
                assert before<first<second,(before,first,second)
                touch("touchStart",x,y)
                touch("touchMove",x+25,y)
                touch("touchEnd")
                assert app.evaluate("priceGraphView.start")<second
                touch("touchStart",x,y)
                touch("touchEnd")
                assert app.evaluate("priceGraphView.selected") is not None
                before=app.evaluate("priceGraphView.start")
                touch("touchStart",x,y)
                touch("touchMove",x,y-45)
                touch("touchEnd")
                assert app.evaluate("priceGraphView.start")==before
                cdp.detach()
                app.evaluate("()=>{priceGraphView=null;refresh()}")
            layout("price-analysis")
            # Keep purchase accounting, snapshot and missing-price regression coverage.
            checks=app.evaluate("""()=>{const rr=priceHistory(),old=rows('입고입력').find(x=>x['제조사 LOT']==='TEST-2');const snapshot=old['단가']===100;old['정산금액']=200;const due=financeRows('미지급금');const row=due.find(r=>r['제조사 LOT']==='TEST-2');return {snapshot,partial:row?.['잔액']===300,unknown:due.some(r=>r['제조사 LOT']==='TEST-3'&&r['잔액']===null),freeExcluded:!due.some(r=>r['제조사 LOT']==='TEST-4'),weighted:priceStats(rr.filter(r=>r['거래유형']==='매입')).avg===100}}""")
            assert all(checks.values()),checks
            # Retained finance rows: an outbound record does not replace the original supplier.
            assert app.evaluate("""()=>{
                 const src=inventory().find(x=>x.LOT===rows('입고입력').find(r=>r['제조사 LOT']==='TEST-2').LOT);
                 const r={...src,'날짜':'2026-11-26','구분':'출고','수량':1,'거래유형':'매출',
                    '판매처':'테스트판매처','단가':200,'세금구분':'면세','정산금액':50};
                 delete r._tradeId;delete r._seq;
                 return saveEvent('출고입력',r)&&persist()
            }""")
            sales=app.evaluate("""()=>({sales:financeRows('매출관리').filter(x=>x._pricePage).map(x=>[x['업체명'],x['금액']]),receivable:financeRows('미수금').find(x=>x._pricePage)?.['잔액'],supplier:rows('출고입력').at(-1)['업체명'],stock:inventory().find(x=>x['제조사 LOT']==='TEST-2')?.['수량']})""")
            assert sales=={"sales":[["테스트판매처",200]],"receivable":150,"supplier":"테스트업체","stock":4},sales
            nav("회계관리","미지급금")
            expect(main.locator("#resultcount")).to_contain_text("2")
            layout("payables")
            print(label+": price UI and accounting regression passed",flush=True)
        # New identifiers, split thaw lineage, production trace, finance-first and
        # receipt-first linking are exercised in an isolated copy of actual app state.
        core=app.evaluate("""()=>{const original=data,copy=JSON.stringify(data);try{
          data=structuredClone(data);data['품목관리']=[...rows('품목관리'),{'분류':'완제품','품목명':'핵심검증완제품'},{'분류':'완제품','품목명':'핵심검증변경제품'}];const base={'날짜':'2026-11-20','분류':'원료육','하위분류':'우육','품목명':'핵심검증원료','원산지':'미국','업체명':'핵심검증업체','브랜드':'CORE','보관상태':'냉동','창고':'냉동고','소비기한':'2027-11-20','수량':20,'단위':'kg','거래유형':'비거래'};
          const a={...base,_autoLot:true},b={...base,_autoLot:true,'소비기한':'2027-12-20'};
          const receipts=saveEvent('입고입력',a)&&saveEvent('입고입력',b)&&a.LOT!==b.LOT;
          const h1={...base,LOT:a.LOT,'날짜':'2026-11-21','구분':'해동','출발상태':'냉동','도착상태':'해동','출발창고':'냉동고','도착창고':'냉장고','수량':5,'생산품목':'핵심검증완제품',_trackThaw:true};
          const h2={...h1,'날짜':'2026-11-22',_trackThaw:true};const moved=saveEvent('이동입력',h1)&&saveEvent('이동입력',h2)&&h1._toLot!==h2._toLot;
          const separate=inventory().filter(r=>[h1._toLot,h2._toLot].includes(r.LOT)).length===2;
          const beforeMemo=JSON.stringify(replayStock()),beforeFinance=JSON.stringify(financeRows('매입관리'));const memo=!setProductionMemo(h1._toLot,'등록되지 않은 제품')&&setProductionMemo(h2._toLot,'핵심검증변경제품')&&inventory().find(r=>r.LOT===h2._toLot)?.['생산품목']==='핵심검증변경제품'&&JSON.stringify(replayStock())===beforeMemo&&JSON.stringify(financeRows('매입관리'))===beforeFinance&&rows('변경이력').at(-1)['비고'].includes('핵심검증변경제품');
          const issue={...inventory().find(r=>r.LOT===h1._toLot),'날짜':'2026-11-23','구분':'생산 투입','거래유형':'비거래','수량':3};const issued=saveEvent('출고입력',issue)&&issue['생산품목']==='핵심검증완제품';
          const finished={...base,'날짜':'2026-11-23','분류':'완제품','하위분류':'자체생산','품목명':'핵심검증완제품','업체명':'','원산지':'','브랜드':'','수량':2,'보관상태':'냉장','창고':'냉장고','입고구분':'자체생산',_autoLot:true};
          const rawBefore=JSON.stringify(replayStock().items.filter(r=>r['분류']==='원료육'));const made=saveEvent('입고입력',finished)&&finished.LOT.startsWith('P-')&&!finished._productionIssues&&!finished._noRaw&&traceReceipt(issue.LOT)?.LOT===a.LOT;
          const another={...finished,_autoLot:true,_productionIssues:[issue._seq]};const independent=saveEvent('입고입력',another)&&another.LOT!==finished.LOT&&!another._productionIssues&&JSON.stringify(replayStock().items.filter(r=>r['분류']==='원료육'))===rawBefore&&inventory().find(r=>r.LOT===h1._toLot)?.['수량']===2;
          const t={kind:'매입','날짜':'2026-11-24','거래처':'핵심검증업체','품목명':'핵심검증원료','수량':10,'단위':'kg','단가':100,'세금구분':'면세','정산금액':300};
          const oldQty=inventory().reduce((n,r)=>n+kg(qtyOf(r)),0);const created=createTrade(t)&&inventory().reduce((n,r)=>n+kg(qtyOf(r)),0)===oldQty;
          const part={...base,_autoLot:true,_tradeId:t.id,'거래유형':'매입','수량':4,'날짜':'2026-11-24'};
          const linked=saveEvent('입고입력',part)&&tradeQuantity(t)===4&&financeRows('미지급금').find(r=>r._tradeRecord===t.id)?.['잔액']===700;
          const excess=!saveEvent('입고입력',{...part,_autoLot:true,'수량':7});
          const counted=financeRows('매입관리').filter(r=>r._tradeRecord===t.id||r._tradeId===t.id).length===1;
          const direct={...base,_autoLot:true,_autoTrade:true,'거래유형':'매입','수량':3,'단가':200,'세금구분':'면세','정산금액':100,'날짜':'2026-11-25'};
          const directOK=saveEvent('입고입력',direct);
          const t2={kind:'매입','날짜':'2026-11-25','거래처':'핵심검증업체','품목명':'핵심검증원료','수량':3,'단위':'kg','단가':200,'세금구분':'면세','정산금액':100};
          const linkedExisting=createTrade(t2)&&attachTrade(t2,[direct._seq])&&tradeQuantity(t2)===3&&financeRows('매입관리').filter(r=>r._tradeRecord===t2.id||r._tradeId===t2.id).length===1;
          const noDuplicate=!attachTrade(t2,[direct._seq]);const paid=settleBatch('매입','핵심검증업체','2026-11-26',[{key:'T:'+t.id,amount:200},{key:'T:'+t2.id,amount:500}]);const settled=paid&&financeRows('미지급금').find(r=>r._tradeRecord===t.id)?.['잔액']===500&&!financeRows('미지급금').some(r=>r._tradeRecord===t2.id)&&settlementBatches().at(-1).allocations.length===2;
          const tooMuch=!settleBatch('매입','핵심검증업체','2026-11-26',[{key:'T:'+t.id,amount:501}]);
          const batch=settlementBatches().at(-1),stockBefore=JSON.stringify(inventory()),rev=cancelSettlement(batch.id,'검증 취소')&&!cancelSettlement(batch.id,'중복')&&financeRows('미지급금').find(r=>r._tradeRecord===t.id)?.['잔액']===700&&financeRows('미지급금').find(r=>r._tradeRecord===t2.id)?.['잔액']===500&&JSON.stringify(inventory())===stockBefore&&settlementBatches().at(-1).id===batch.id;
          const pending={...t,id:undefined,'정산금액':0};const voidTrade=createTrade(pending)&&cancelPendingTrade(pending.id,'가상 취소')&&!tradeOf(pending.id)&&!cancelPendingTrade(t.id,'실물 연결')&&allTradeOrders().some(x=>x.id===pending.id);
          const item=inventory().find(r=>r.LOT===b.LOT),key=stockKey(item,item['보관상태'],item['창고']),financeBefore=JSON.stringify(financeRows('매입관리'));
          const adjust=adjustStock(key,'18.5','실사 차이')&&inventory().find(r=>r.LOT===b.LOT)?.['수량']===18.5&&adjustStock(key,'21','재실사')&&inventory().find(r=>r.LOT===b.LOT)?.['수량']===21&&!adjustStock(key,'-1','오류')&&!adjustStock(key,'22','')&&JSON.stringify(financeRows('매입관리'))===financeBefore&&stockAdjustments().length>=2;
          const zero=adjustStock(key,'0','실사 0')&&!inventory().some(r=>r.LOT===b.LOT)&&adjustStock(key,'2','실사 복원')&&inventory().find(r=>r.LOT===b.LOT)?.['수량']===2;
          const directCancel=cancelDirectSettlement('T:'+t.id,'300','기존 지급 취소')&&!cancelDirectSettlement('T:'+t.id,'1','초과')&&financeRows('미지급금').find(r=>r._tradeRecord===t.id)?.['잔액']===1000;
          const prior=nextSeq(),oldQC=qcEvents;let canceled=false;try{
          const q={id:'qc-local-check',kind:'inspection',payload:{status:'draft',receipts:[{seq:String(part._seq)}]}};
          qcEvents=[q];const blocked=cancelPhysical('입고입력',part._seq,'공급처 QC 차단')===false;
          qcEvents=[q,{id:'qc-local-void',previous_id:q.id,kind:'inspection',payload:{...q.payload,status:'void'}}];
          canceled=blocked&&physicalCancelReason('출고입력',issue._seq)===''&&cancelPhysical('입고입력',part._seq,'검수 정정 후 입고 취소')&&physicalCancellations().at(-1).original._seq===part._seq&&tradeQuantity(tradeOf(t.id))===0;
          }finally{qcEvents=oldQC}
          const out={...inventory().find(r=>r.LOT===a.LOT),'날짜':'2026-11-27','구분':'출고','거래유형':'비거래','수량':1};const outOK=saveEvent('출고입력',out),qty=inventory().find(r=>r.LOT===a.LOT)?.['수량'];const physical=outOK&&cancelPhysical('출고입력',out._seq,'가상 출고 취소')&&!cancelPhysical('출고입력',out._seq,'중복')&&inventory().find(r=>r.LOT===a.LOT)?.['수량']===qty+1&&nextSeq()>out._seq&&nextSeq()>prior&&physicalCancellations().at(-1).original._seq===out._seq;
          return {zero,directCancel,canceled,physical,rev,voidTrade,adjust,settled,tooMuch,receipts,moved,separate,memo,issued,made,independent,created,linked,excess,counted,directOK,linkedExisting,noDuplicate,clean:replayStock().errors.length===0};
        }finally{data=original;if(JSON.stringify(data)!==copy)throw Error('core fixture changed original state')}}""")
        assert all(core.values()),core
        # Check finance registration dialog in each viewport without persisting test edits.
        assert app.evaluate("!allPages().includes('매입관리')")
        app.evaluate("openCoreTrade('매입')")
        expect(frame.locator("#coreTradeDialog")).to_be_visible()
        assert app.evaluate("()=>{const r=$('coreTradeDialog').getBoundingClientRect();return r.left>=-2&&r.right<=innerWidth+2&&r.top>=-2&&r.bottom<=innerHeight+2}")
        frame.locator("#coreTradeDialog .iconbtn").click()
        app.evaluate("go('해동관리')")
        trace_button=main.locator('[data-core-trace-search]')
        if not trace_button.is_visible():
            main.locator('.erp-more summary').click()
        trace_button.click()
        expect(frame.locator("#coreTraceSearch")).to_be_visible()
        frame.locator("#coreTraceSearch [data-core-trace]").first.click()
        expect(frame.locator("#coreTraceDialog")).to_be_visible()
        frame.locator("#coreTraceDialog .iconbtn").click()
        main.locator('[data-thaw="해동"]').click()
        expect(frame.locator('#thawProductField')).to_be_visible()
        expect(frame.locator('#thawProduct')).to_have_attribute('required','')
        frame.locator('#closeThaw').click()
        issue_action=main.locator('[data-thaw="생산 투입"]')
        if not issue_action.is_visible():main.locator('.erp-more summary').click()
        issue_action.click()
        expect(frame.locator('#thawProductField')).not_to_be_visible()
        frame.locator('#closeThaw').click()
        app.evaluate("go('입고입력')")
        main.locator('[data-new="입고입력"]').click()
        expect(frame.locator('#coreIssues')).to_have_count(0)
        expect(frame.locator('#coreNoRaw')).to_have_count(0)
        frame.locator('#closeEditor').click()
        assert app.evaluate("!allPages().includes('미지급금')")
        app.evaluate("openCoreSettlement('매입')")
        expect(frame.locator("#coreSettlementDialog")).to_be_visible()
        frame.locator("#coreSettlementDialog .iconbtn").click()
        app.evaluate("go('재고조정')")
        main.locator('[data-stock-adjust]').click()
        expect(frame.locator("#stockAdjustmentDialog")).to_be_visible()
        frame.locator("#stockAdjustmentDialog .iconbtn").click()
        print(label+": LOT lineage, bidirectional finance and settlement checks passed",flush=True)
        # Profit indicators use isolated physical records, actual LOT provenance and VAT-exclusive prices.
        original_profit=app.evaluate("""()=>{const original=data;const before=JSON.stringify(data);try{
          data={};
          const base={'날짜':'2026-11-01','분류':'원료육','하위분류':'우육','품목명':'검증육','원산지':'미국','업체명':'공급처','브랜드':'TEST','보관상태':'냉동','창고':'냉동고','소비기한':'2027-11-01','단위':'kg','거래유형':'매입','입고구분':'일반 입고','세금구분':'면세','단가':5000,'수량':100,LOT:'R-TEST',_newLot:true,_seq:1};
          const h={...base,'날짜':'2026-11-02','구분':'해동','수량':80,_toLot:'H-TEST',_seq:2,'출발상태':'냉동','도착상태':'해동','출발창고':'냉동고','도착창고':'냉장고','생산품목':'검증완제품'};
          const issue={...base,'날짜':'2026-11-03','구분':'생산 투입','거래유형':'비거래','수량':80,LOT:'H-TEST','보관상태':'해동','창고':'냉장고','생산품목':'검증완제품',_seq:3};
          const made={...base,'날짜':'2026-11-03','분류':'완제품','하위분류':'자체생산','품목명':'검증완제품','원산지':'','업체명':'','브랜드':'','거래유형':'비거래','입고구분':'자체생산','단가':null,'보관상태':'냉장','창고':'냉장고','수량':50,LOT:'P-TEST',_seq:4,_productionIssues:[3]};
          const a={...made,'날짜':'2026-11-04','거래유형':'매출','구분':'출고','판매처':'A업체','수량':20,'단가':11000,'세금구분':'과세(포함)',_seq:5};
          const b={...a,'판매처':'B업체','수량':10,'단가':7000,'세금구분':'과세(별도)',_seq:6};
          const material={...base,'분류':'부재료','하위분류':'소스','품목명':'검증소스','원산지':'','브랜드':'','보관상태':'냉장','창고':'냉장고','수량':10,'단가':2200,'세금구분':'과세(포함)',LOT:'I-MAT',_seq:7};
          const pack={...material,'분류':'부자재','하위분류':'박스','품목명':'검증박스','단위':'개','수량':100,'단가':100,'세금구분':'면세',LOT:'I-PACK',_seq:8};
          const use={...material,'날짜':'2026-11-04','거래유형':'비거래','구분':'생산 투입','수량':3,_seq:9};
          const usepack={...pack,'날짜':'2026-11-04','거래유형':'비거래','구분':'생산 투입','수량':20,_seq:10};
          const zero={...material,'품목명':'무상재료','단가':0,'세금구분':'',LOT:'I-ZERO',_seq:11};
          const usezero={...zero,'날짜':'2026-11-04','거래유형':'비거래','구분':'생산 투입','수량':1,_seq:12};
          data['입고입력']=[base,made,material,pack,zero];data['이동입력']=[h];data['출고입력']=[issue,a,b,use,usepack,usezero];
          const snapshot=JSON.stringify(data),s=profitSnapshot('2026-11-01','2026-11-30'),aa=s.saleRows.find(r=>r.party==='A업체'),bb=s.saleRows.find(r=>r.party==='B업체');
          const correct=aa.averagePrice===10000&&aa.rawUnit===8000&&aa.margin===40000&&aa.rate===20&&bb.averagePrice===7000&&bb.margin===-10000;
          const totals=s.sales.amount===270000&&s.soldCost.amount===240000&&s.rawInput.amount===400000&&s.materials.amount===6000&&s.packing.amount===2000&&s.estimated===22000;
          const readonly=JSON.stringify(data)===snapshot,valid=replayStock().errors.length===0;
          const day=profitSnapshot('2026-11-04','2026-11-04'),date=day.rawInput.known===0&&day.soldCost.amount===240000&&day.estimated===22000;
          base['단가']=null;const missing=profitSnapshot('2026-11-01','2026-11-30');const unknown=missing.saleRows.every(r=>r.margin===null)&&missing.estimated===null&&missing.soldCost.missing===2;
          base['단가']=0;const free=profitSnapshot('2026-11-01','2026-11-30');const zeroOK=free.soldCost.amount===0&&free.soldCost.missing===0&&free.saleRows.every(r=>r.rawUnit===0);
          base['단가']=5000;data['입고입력'].push({...base,_seq:20});const ambiguous=profitSnapshot('2026-11-01','2026-11-30').saleRows.every(r=>r.margin===null);data['입고입력'].pop();
          material['단가']=null;const unknownMaterial=profitSnapshot('2026-11-01','2026-11-30');const missingMaterial=unknownMaterial.materials.missing===1&&unknownMaterial.estimated===null;material['단가']=2200;
          const unknownUse={...material,'날짜':'2026-11-04','거래유형':'비거래','구분':'출고','수량':1,_seq:13};data['출고입력'].push(unknownUse);
          const purpose=profitSnapshot('2026-11-01','2026-11-30');const noPurpose=purpose.unclassified.materials===1&&purpose.estimated===null;data['출고입력'].pop();
          data.__tradeOrders=[{id:'S-TEST',kind:'매출','거래처':'A업체','품목명':'검증완제품','수량':25,'단위':'kg','단가':12000,'세금구분':'면세','날짜':'2026-11-04'}];a._tradeId='S-TEST';const linked=profitSnapshot('2026-11-01','2026-11-30');const linkedOK=linked.sales.amount===310000&&linked.saleRows.find(r=>r.party==='A업체').averagePrice===12000;
          return {correct,totals,readonly,valid,date,unknown,zeroOK,ambiguous,missingMaterial,noPurpose,linkedOK};
        }finally{data=original;if(JSON.stringify(data)!==before)throw Error('profit fixture changed original')}}""")
        assert all(original_profit.values()),original_profit
        for p in ("수익성","재료비 현황"):
            nav("보존 기능",p)
            expect(main.locator("h1")).to_have_text(p)
            expect(main.locator(".profit-note").first).to_be_visible()
            expect(main.locator("[data-period='month']")).to_have_attribute("aria-pressed","true")
            main.locator("[data-period='all']").click()
            expect(main.locator("[data-period='all']")).to_have_attribute("aria-pressed","true")
            layout("profit-"+("raw" if p=="수익성" else "materials"))
        print(label+": raw-meat contribution, material-use estimate, missing/zero/ambiguous cost, VAT, linked trade and period checks passed",flush=True)
        # QC uses its own authenticated mock store, not the company snapshot.
        original_qc_state=page.evaluate("JSON.stringify(window.testState)")
        original_qc_calc=app.evaluate("()=>JSON.stringify([inventory(),financeRows('매입관리'),financeRows('매출관리'),profitSnapshot('2026-11-01','2026-11-30')])")
        app.evaluate("()=>{page='품질현황';[from,to]=periodPreset('today');qcRender();return qcLoad()}")
        expect(main.locator(".qc-metrics")).to_be_visible()
        expect(main.locator(".qc-metrics")).to_contain_text("기준·기록 확인 필요")
        expect(main.locator(".qc-alerts")).to_contain_text("관리기준 미설정")
        layout("qc-dashboard")
        qc_logic=app.evaluate("""()=>{const t=qcTransport('2026-11-29 23:55, -20.5\\n2026-11-30 00:05, -17.1','2026-11-30'),bad=qcTransport('09:30, -20\\n08:30, -18\\nbad','2026-11-30');const p={date:'2026-11-30',time:'08:00',value:'-18',unit:'℃',rule:{payload:{active:true,lower:'',upper:'-18',unit:'℃'}}};return {points:t.points.length===2&&t.min===-20.5&&t.max===-17.1,errors:bad.errors.length===2,unknown:!qcAssessment({},'temperature').pass,within:qcAssessment(p,'temperature').pass,exceeded:qcAssessment({...p,value:'-17.9'},'temperature').state==='한계기준 이탈',unit:!qcAssessment({...p,unit:'kg'},'temperature').pass,untimed:!qcAssessment({...p,time:''},'temperature').pass}}""")
        assert all(qc_logic.values()),qc_logic
        app.evaluate("()=>{page='온도관리';[from,to]=periodPreset('month');qcRender();return qcLoad()}")
        expect(main.locator("#qcList")).to_be_visible()
        qc_rules=main.locator('[data-qc="rules"]')
        if not qc_rules.is_visible():main.locator('.erp-more summary').click()
        qc_rules.click()
        frame.locator('#qcRuleDialog [data-qc="ruleNew"]').click()
        editor=frame.locator("#qcEditor")
        expect(editor).to_be_visible()
        for key,value in {"name":"냉동고 테스트","reference":"격리 테스트 기준서","unit":"℃","upper":"-18","note":"테스트 수치, 실제 기준 아님"}.items():
            editor.locator('[name="'+key+'"]').fill(value)
        editor.locator('[name="frequency"]').select_option("day")
        editor.locator('[name="confirm"]').check()
        editor.locator('button[type="submit"]').click()
        expect(editor).not_to_be_visible()
        expect(main.locator("#qcList")).to_be_visible()
        main.locator('[data-qc="new"]').click()
        expect(editor).to_be_visible()
        for key,value in {"time":"08:00","target":"냉동고 테스트 기록","value":"-20","unit":"℃","note":"가상 측정"}.items():
            editor.locator('[name="'+key+'"]').fill(value)
        editor.locator('[name="rule"]').select_option(index=1)
        editor.locator('input[type=file]#qcEvidence').set_input_files({"name":"test-evidence.png","mimeType":"image/png","buffer":bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000a49444154789c6360000000020001e221bc330000000049454e44ae426082")})
        b=editor.bounding_box()
        assert b and b["x"]>=-2 and b["x"]+b["width"]<=width+2 and b["y"]>=-2 and b["y"]+b["height"]<=height+2,(label,b)
        layout("qc-editor")
        editor.locator('button[type="submit"]').click()
        expect(editor).not_to_be_visible()
        expect(main.locator("#qcList")).to_contain_text("냉동고 테스트 기록")
        main.locator('[data-qc="review"]').first.click()
        editor.locator('[name="decision"]').select_option("적합")
        editor.locator('[name="reviewNote"]').fill("가상 확인")
        editor.locator('button[type="submit"]').click()
        expect(editor).not_to_be_visible()
        expect(main.locator("#qcList")).to_contain_text("적합")
        main.locator('[data-qc="detail"]').first.click()
        expect(frame.locator("#qcDetail #qcHistory")).to_contain_text("최초 등록")
        expect(frame.locator("#qcDetail #qcHistory")).to_contain_text("담당자 확인")
        frame.locator("#qcDetail [data-qc-close]").click()
        app.evaluate("()=>{page='입고검수';[from,to]=periodPreset('month');qcRender();return qcLoad()}")
        expect(main.locator("#qcList")).to_be_visible()
        main.locator('[data-period="all"]').click()
        expect(main.locator(".qc-pending-row").first).to_be_visible()
        main.locator('[data-qc="receipt"]').first.click()
        expect(editor).to_be_visible()
        editor.locator('[name="target"]').fill("테스트 입고 차량")
        editor.locator('[name="time"]').fill("09:00")
        editor.locator('[name="transport"]').fill("07:00, -20.5\n08:00, -19")
        editor.locator("#qcAnalyze").click()
        expect(editor.locator("#qcAnalysis")).to_contain_text("최저 -20.5℃")
        editor.locator('button[type="submit"]').click()
        expect(editor).not_to_be_visible()
        expect(main.locator("#qcList")).to_contain_text("테스트 입고 차량")
        main.locator('[data-qc="review"]').first.click()
        assert editor.locator('[name="decision"] option[value="적합"]').count()==0
        editor.locator('[name="reviewNote"]').fill("기준 미설정 확인")
        editor.locator('button[type="submit"]').click()
        expect(editor).not_to_be_visible()
        main.locator('[data-qc="void"]').first.click()
        editor.locator('[name="reason"]').fill("가상 취소 검증")
        editor.locator('button[type="submit"]').click()
        expect(editor).not_to_be_visible()
        expect(main.locator("#qcList")).to_contain_text("정정 취소")
        assert page.evaluate("JSON.stringify(window.testState)")==original_qc_state
        assert app.evaluate("()=>JSON.stringify([inventory(),financeRows('매입관리'),financeRows('매출관리'),profitSnapshot('2026-11-01','2026-11-30')])")==original_qc_calc
        assert page.evaluate("window.testQc.length")==6
        assert page.evaluate("window.testQcFiles.size")==1
        print(label+": QC independent records, rule/temperature, receipt linkage, evidence, confirmation, cancellation and unchanged stock/finance passed",flush=True)
        # Audit every active screen using the same local helper modules and injected
        # mobile UI styles as the operating shell, with network and production writes blocked.
        shell_source=(ROOT / "erp" / "index.html").read_text(encoding="utf-8")
        for style_id in ("erp-mobile-popup-fixed","erp-mobile-sort-ui","erp-mobile-edit-unified"):
            css=re.search(r'<style id="'+style_id+r'">(.*?)</style>',shell_source,re.S)
            assert css,style_id
            app.add_style_tag(content=css.group(1))
        modules_for_audit=("mobile-bottom-nav-v2.js","input-autocomplete.js","flexible-date.js","mobile-stock-compact.js")
        for module in modules_for_audit:
            app.add_script_tag(content=(ROOT / "erp" / module).read_text(encoding="utf-8"))
        if mobile:
            expect(frame.locator("#erpBottomNav")).to_be_visible()
            app.evaluate("go('재고현황')")
            app.evaluate("""()=>{query='';render()}""")
            expect(main.locator("#mobileStockList .erp-stock-compact-item").first).to_be_visible()
            expect(main.locator("#mobileStockList .diet-stock-total").first).to_be_visible()
            # Same sorting UI as inventory; default history remains date-descending.
            stock_sort=main.locator("#erpStockSortControls")
            expect(stock_sort.locator("select")).to_have_value("품목명")
            expect(stock_sort.locator("button")).to_be_enabled()
            styles="""(root)=>[root.querySelector('select'),root.querySelector('button')].map(el=>{const s=getComputedStyle(el);return [s.borderStyle,s.borderWidth,s.borderRadius,s.backgroundColor,s.height,s.color]})"""
            stock_style=stock_sort.evaluate(styles)
            stock_sort.locator("button").tap()
            expect(stock_sort.locator("button")).to_have_attribute("aria-label","내림차순")
            stock_sort.locator("button").tap()
            app.evaluate("go('입출고내역')")
            sort=main.locator(".mobile-list-sort")
            expect(sort.locator("select")).to_have_value("날짜")
            expect(sort.locator("button")).to_have_attribute("aria-label","내림차순")
            expect(sort.locator("button")).to_be_enabled()
            assert sort.evaluate(styles)==stock_style
            assert app.evaluate("""()=>!sortCol&&filtered().every((r,i,a)=>!i||newestWorkDate(a[i-1],r)<=0)""")
            sort.locator("button").tap()
            expect(sort.locator("button")).to_have_attribute("aria-label","오름차순")
            assert app.evaluate("""()=>sortCol==='날짜'&&filtered().every((r,i,a)=>!i||String(a[i-1]['날짜']||'')<=String(r['날짜']||''))""")
            sort.locator("button").tap()
            expect(sort.locator("button")).to_have_attribute("aria-label","내림차순")
            assert app.evaluate("""()=>filtered().every((r,i,a)=>!i||newestWorkDate(a[i-1],r)<=0)""")
            for route,field in [("품목관리","품목명"),("거래처관리","업체명"),("소비기한관리","소비기한")]:
                app.evaluate("(p)=>go(p)",route)
                sort.locator("select").select_option(field)
                expect(sort.locator("button")).to_be_enabled()
                expect(sort.locator("button")).to_have_attribute("aria-label","오름차순")
                assert sort.evaluate(styles)==stock_style
                assert app.evaluate("document.documentElement.scrollWidth<=innerWidth+2")
            app.evaluate("go('재고현황')")
            # The current mobile layout has three top actions and a separate bottom menu.
            frame.locator('#hamb').click()
            menu=frame.locator('#erpMobileCardMenu')
            expect(menu).to_be_visible()
            expect(menu.locator(".erp-card-menu-head")).to_have_css("background-color","rgb(38, 51, 69)")
            expect(menu.get_by_role("heading",name="전체 메뉴",exact=True)).to_be_visible()
            assert menu.locator('.erp-menu-label').all_text_contents()==["대시보드","재고","입출고 입력","입출고 내역","품목","거래처","일정관리","업무전달","설정"]
            assert menu.locator('.erp-menu-section h3').all_text_contents()==["바로가기","기초정보","업무"]
            assert menu.locator('.erp-menu-row').evaluate_all("(rows)=>rows.every(e=>e.offsetHeight===48)")
            assert menu.evaluate("(e)=>e.getBoundingClientRect().height===innerHeight && e.getBoundingClientRect().width===innerWidth")
            page.screenshot(path=str(ART / (label+"-approved-mobile-menu.png")))
            menu.get_by_role("button",name=re.compile("입출고 내역")).click()
            expect(menu).not_to_be_visible()
            expect(main.locator("h1")).to_have_text("입출고 내역")
            def card_current(expected):
                current=menu.locator('[aria-current="page"]')
                expect(current).to_have_count(1)
                expect(current).to_contain_text(expected)
                if expected!="대시보드":
                    expect(menu.locator('[data-sheet-target="대시보드"]')).not_to_have_attribute("aria-current","page")
            # All visible destinations open directly; child controls are not lost.
            for target,control in [("대시보드",".ws-dash-heading"),("재고현황","#stockCategoryFilter"),
                ("품목관리",'#bulkItems'),("거래처관리",'.erp-page-actions [data-new="거래처관리"]'),
                ("일정관리",".erp-work-cta #workNew"),("업무공유",".erp-work-cta #deliveryNew"),
                ("환경설정","[data-menu-bottom-edit]")]:
                frame.locator("#hamb").click()
                link=menu.locator('.erp-menu-row[data-sheet-target="'+target+'"]')
                assert link.count()==1
                link.tap()
                expect(menu).not_to_be_visible()
                expect(main.locator(control).first).to_be_visible()
                expect(main.locator(".erp-page-heading h1,.ws-dash-heading h1")).to_have_css("font-size","26px")
                assert app.evaluate("page")==target
                if target=="품목관리":
                    expect(main.locator('.logistics-tabs [data-page="브랜드관리"]')).to_be_visible()
                    expect(main.locator('.logistics-tabs [data-page="품목분류관리"]')).to_be_visible()
                if target=="업무공유":
                    expect(main.locator('.delivery-tabs [aria-pressed="true"]')).to_have_count(1)
            frame.locator("#hamb").click()
            menu.locator('.erp-menu-row[data-sheet-action="input"]').tap()
            expect(menu).not_to_be_visible()
            expect(frame.locator("#editor")).to_be_visible()
            assert app.evaluate("txEntryActive() && editPage==='입고입력'")
            close_editor()
            for route,expected in [("출고입력","입출고 내역"),("소비기한관리","재고"),("품목관리","품목"),("거래처관리","거래처"),("환경설정","설정"),("일정관리","일정관리"),("업무공유","업무전달"),("대시보드","대시보드"),("입출고내역","입출고 내역")]:
                app.evaluate("(p)=>go(p)",route)
                before=app.evaluate("page")
                assert before==route,(route,before)
                frame.locator("#hamb").click()
                expect(menu).to_be_visible()
                card_current(expected)
                menu.get_by_role("button",name="메뉴 닫기").click()
                expect(menu).not_to_be_visible()
                assert app.evaluate("page")==before
            main.locator('[data-new="입고입력"]').click()
            expect(frame.locator("#editor")).to_be_visible()
            assert app.evaluate("txEntryActive()")
            # The full-page editor may cover the header; exercise its menu handler directly.
            frame.locator("#hamb").dispatch_event("click")
            expect(menu).to_be_visible()
            card_current("입출고 입력")
            menu.get_by_role("button",name="메뉴 닫기").click()
            expect(menu).not_to_be_visible()
            expect(frame.locator("#editor")).to_be_visible()
            close_editor()
            frame.locator('#erpBottomNav [data-bottom-key="menu"]').click()
            expect(menu).to_be_visible()
            card_current("입출고 내역")
            menu.get_by_role("button",name="메뉴 닫기").click()
            expect(menu).not_to_be_visible()
            assert app.evaluate("""()=>{const n=document.getElementById('erpBottomNav').getBoundingClientRect();const buttons=[...document.querySelectorAll('.logistics-register-group [data-new]')];return buttons.length===3&&buttons.every(e=>{const b=e.getBoundingClientRect();return b.bottom<=n.top&&b.top>=0&&b.height>=36})}""")
            app.evaluate("go('재고현황')")
            expect(main.locator("#erpStockSortField option")).to_have_count(6)
            expect(main.locator('#erpStockSortField option[value="업체명"]')).to_have_text("거래처")
        persisted=page.evaluate("JSON.stringify(window.testState)")
        audited=app.evaluate("allPages()")
        for i,target in enumerate(audited):
            app.evaluate("(p)=>go(p)",target)
            expect(main.locator("h1")).to_be_visible()
            if mobile:
                gutter="11px" if width<=350 else "14px"
                expect(main).to_have_css("padding-left",gutter)
                expect(main).to_have_css("padding-right",gutter)
                for band in main.locator(".erp-query-panel:visible").all():
                    expect(band).to_have_css("padding-left","10px" if width<=350 else "12px")
                    expect(band).to_have_css("border-bottom-color","rgb(231, 237, 244)")
            layout("audit-"+str(i).zfill(2))
            alignment=app.evaluate("""()=>[...document.querySelectorAll('#main .heading h1,#main .heading>button,#main .searchrow,#main .searchrow>button,#main .countrow>.mobile-list-sort')].filter(e=>e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden').map(e=>{const r=e.getBoundingClientRect();return {label:(e.textContent||e.id||e.className).trim().slice(0,80),left:r.left,right:r.right,width:innerWidth}}).filter(x=>x.left<-2||x.right>x.width+2)""")
            assert not alignment,(label,target,alignment)
            if main.locator('[data-new]').count():
                main.locator('[data-new]').first.click()
                expect(frame.locator("#editor")).to_be_visible()
                b=frame.locator("#editor").bounding_box()
                assert b and b["x"]>=-2 and b["x"]+b["width"]<=width+2 and b["y"]>=-2 and b["y"]<height,(label,target,b)
                if app.evaluate("txEntryActive()"):
                    # A full-page editor can scroll vertically. Verify that the real
                    # save control is reachable rather than treating it as a short modal.
                    save=frame.locator('#editorform button[type="submit"]')
                    save.scroll_into_view_if_needed()
                    assert app.evaluate("""()=>{const e=$('editorform').querySelector('button[type=submit]'),r=e.getBoundingClientRect();return r.top>=-1&&r.bottom<=innerHeight+1&&r.height>=32}"""),(label,target)
                else:
                    assert b["y"]+b["height"]<=height+2,(label,target,b)
                close_editor()
                expect(frame.locator("#editor")).not_to_be_visible()
        assert page.evaluate("JSON.stringify(window.testState)")==persisted,"Layout audit changed stored fixture"
        print(label+": all "+str(len(audited))+" active screens passed viewport and popup checks with operating modules",flush=True)
        assert not errors, errors
        print(label+": browser regression passed", flush=True)
    except Exception:
        page.screenshot(path=str(ART/(label+"-failure.png")))
        print("Browser errors:",errors,flush=True)
        raise
    finally:
        context.close()

if __name__=="__main__":
    with sync_playwright() as p:
        executable=os.environ.get("CHROMIUM_EXECUTABLE")
        browser=p.chromium.launch(headless=True, **({"executable_path":executable} if executable else {}))
        try:
            for args in [("pc",1440,900,False),("pc-1280",1280,800,False),("mobile",390,844,True),("small-mobile",360,800,True)]:
                run(browser,*args)
        finally:
            browser.close()
