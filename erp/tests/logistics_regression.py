"""Current logistics UI regression; all records and sessions are isolated from production."""
import io, sys, datetime, os, re
from pathlib import Path
from openpyxl import Workbook
from playwright.sync_api import sync_playwright, expect
sys.path.insert(0,'erp/tests')
from browser_regression import HOST, SOURCE, ROOT, ART
JS=Path(os.environ.get('ERP_SHEETJS_PATH','/tmp/erp-sheetjs.js')).read_bytes()
ORIGIN='http://localhost'
def excel(headers,rows):
    book=Workbook(); ws=book.active
    ws.append(headers)
    for row in rows: ws.append(row)
    stream=io.BytesIO(); book.save(stream)
    return {'name':'검증.xlsx','mimeType':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','buffer':stream.getvalue()}
def run(browser,label,width,height,mobile):
    ctx=browser.new_context(viewport={'width':width,'height':height},is_mobile=mobile,has_touch=mobile,device_scale_factor=1)
    pg=ctx.new_page(); errors=[]
    pg.on('pageerror',lambda e:errors.append(str(e)))
    pg.on('dialog',lambda d:d.accept())
    def route(req):
        url=req.request.url
        if url==ORIGIN+'/': req.fulfill(status=200,content_type='text/html; charset=utf-8',body=HOST)
        elif url==ORIGIN+'/erp-next/operating.html': req.fulfill(status=200,content_type='text/html; charset=utf-8',body=SOURCE)
        elif url=='https://cdn.sheetjs.com/xlsx-0.20.3/package/dist/xlsx.full.min.js': req.fulfill(status=200,content_type='application/javascript',body=JS)
        else: req.abort()
    ctx.route('**/*',route)
    try:
        pg.goto(ORIGIN+'/',wait_until='domcontentloaded')
        f=pg.frame_locator('iframe'); a=pg.frames[1]
        expect(f.locator('#main h1')).to_be_visible()
        assert a.evaluate('logisticsOnly'), 'Current operations suite must use unmodified production source'
        # Exercise the currently exposed navigation, not retired finance/QC categories.
        if mobile: f.locator('#hamb').click()
        expect(f.locator('#sidebar [data-page="입출고내역"]')).to_be_visible()
        f.locator('#sidebar [data-page="입출고내역"]').click()
        expect(f.locator('.logistics-register')).to_have_count(3)
        assert a.evaluate("page==='입출고내역'")
        assert a.evaluate("()=>['매입관리','매출관리','품질현황','생산계획'].every(p=>!logisticsAllowed(p))")
        assert a.evaluate("()=>!document.querySelector('#sidebar [data-group=재고관리]')")
        a.evaluate("""()=>{data={'품목관리':[{'분류':'원료육','하위분류':'우육','품목명':'검증꽃갈비','원산지':'호주','브랜드':'TEST','단위':'kg','보관조건':'냉동'},{'분류':'원료육','하위분류':'돈육','품목명':'검증돈후지','원산지':'국내산','브랜드':'TEST','단위':'kg','보관조건':'냉동'}],'거래처관리':[{'업체명':'검증업체','사업자번호':'1234567890'}],'입고입력':[],'출고입력':[],'이동입력':[],'변경이력':[]};committedState=cloneState(data);window.parent.testState=cloneState(data);go('재고현황')}""")
        expect(f.locator('#searchsubmit')).to_have_count(0)
        expect(f.locator('#search')).to_be_visible(); expect(f.locator('#filterbtn')).to_be_visible(); expect(f.locator('#reset')).to_be_visible()
        f.locator('#filterbtn').click(); expect(f.locator('#applyfilter')).to_be_visible(); f.locator('#applyfilter').click()
        a.evaluate("go('입고입력')")
        f.locator('[data-new="입고입력"]').first.click()
        f.locator('#fields [name="업체명"]').fill('검증업체')
        f.locator('#qeReceiptQuery').fill('검증꽃갈비'); f.locator('.qe-choice').first.click()
        f.locator('#fields [name="수량"]').fill('10')
        f.locator('#multiAdd').click()
        expect(f.locator('#multiEntryList')).to_contain_text('검증꽃갈비')
        expect(f.locator('#fields [name="업체명"]')).to_have_value('검증업체')
        assert pg.evaluate("window.testSaves") == 0
        f.locator('#qeReceiptQuery').fill('검증돈후지'); f.locator('.qe-choice').first.click()
        f.locator('#fields [name="수량"]').fill('20')
        f.locator('#editorform button[type=submit].primary').click()
        expect(f.locator('#editor')).not_to_be_visible()
        state=pg.evaluate("window.testState"); assert len(state['입고입력'])==2 and pg.evaluate("window.testSaves")==1
        assert state['입고입력'][0]['LOT']!=state['입고입력'][1]['LOT']
        print(label,'search and two-item receipt: PASS',flush=True)
        a.evaluate("go('출고입력')")
        f.locator('[data-new="출고입력"]').first.click()
        f.locator('#coreStockQuery').fill('검증꽃갈비'); f.locator('.qe-choice').first.click()
        f.locator('#fields [name="수량"]').fill('6'); f.locator('#multiAdd').click()
        expect(f.locator('#multiEntryList')).to_contain_text('검증꽃갈비')
        f.locator('#coreStockQuery').fill('검증꽃갈비'); f.locator('.qe-choice').first.click()
        f.locator('#fields [name="수량"]').fill('6'); f.locator('#editorform button[type=submit].primary').click()
        expect(f.locator('#editor')).to_be_visible(); assert len(pg.evaluate("window.testState")['출고입력'])==0
        f.locator('#fields [name="수량"]').fill('4'); f.locator('#editorform button[type=submit].primary').click()
        expect(f.locator('#editor')).not_to_be_visible()
        assert len(pg.evaluate("window.testState")['출고입력'])==2 and pg.evaluate("window.testSaves")==2
        print(label,'two-item issue and cumulative shortage rollback: PASS',flush=True)
        a.evaluate("go('품목관리')")
        f.locator('.erp-more summary').click(); f.locator('#bulkItems').click()
        expect(f.locator('#bulkFile')).to_have_attribute('accept','.xlsx,.xls')
        expect(f.locator('#bulkCsvTemplate')).to_have_count(0)
        f.locator('#bulkFile').set_input_files(excel(['분류','하위분류','품목명','원산지','브랜드','단위','보관방법'],[['원료육','우육','엑셀검증품목','호주','TEST','kg','냉동']]))
        expect(f.locator('#bulkCommit')).to_be_enabled(timeout=20000)
        f.locator('#bulkCommit').click()
        assert any(x['품목명']=='엑셀검증품목' for x in pg.evaluate('window.testState')['품목관리'])
        f.locator('#bulkCancel').click()
        a.evaluate("go('거래처관리')")
        f.locator('.erp-more summary').click(); f.locator('[data-excel-bulk="거래처관리"]').click()
        expect(f.locator('#excelBulkFile')).to_have_attribute('accept','.xlsx,.xls')
        f.locator('#excelBulkFile').set_input_files(excel(['업체명','사업자번호'],[['엑셀검증업체','9876543210']]))
        expect(f.locator('#excelBulkCommit')).to_be_enabled(timeout=20000)
        f.locator('#excelBulkCommit').click(); expect(f.locator('#excelBulkDialog')).not_to_be_visible()
        assert any(x['업체명']=='엑셀검증업체' for x in pg.evaluate('window.testState')['거래처관리'])
        a.evaluate("go('입고입력')")
        f.locator('.erp-more summary').click(); f.locator('[data-excel-bulk="입고입력"]').click()
        day=datetime.date.today()
        payload=excel(['날짜','입고구분','업체명','분류','하위분류','품목명','원산지','브랜드','수량','단위'],[[day,'일반 입고','엑셀검증업체','원료육','우육','엑셀검증품목','호주','TEST',5,'kg']])
        f.locator('#excelBulkFile').set_input_files(payload)
        expect(f.locator('#excelBulkCommit')).to_be_enabled(timeout=20000)
        f.locator('#excelBulkCommit').click(); expect(f.locator('#excelBulkDialog')).not_to_be_visible()
        assert len(pg.evaluate('window.testState')['입고입력'])==3
        f.locator('.erp-more summary').click(); f.locator('[data-excel-bulk="입고입력"]').click()
        f.locator('#excelBulkFile').set_input_files(payload)
        expect(f.locator('#excelBulkStatus')).to_contain_text('이미 등록된 동일 엑셀 파일',timeout=20000)
        expect(f.locator('#excelBulkCommit')).to_be_disabled()
        f.locator('#excelBulkCancel').click()
        # Mount the actual mobile integration modules and inspect every active route.
        shell=(ROOT/'erp'/'index.html').read_text(encoding='utf-8')
        for style_id in ('erp-mobile-popup-fixed','erp-mobile-sort-ui','erp-mobile-edit-unified'):
            css=re.search(r'<style id="'+style_id+r'">(.*?)</style>',shell,re.S)
            assert css,style_id
            a.add_style_tag(content=css.group(1))
        for module in ('mobile-bottom-nav-v2.js','input-autocomplete.js','flexible-date.js','mobile-stock-compact.js'):
            a.add_script_tag(content=(ROOT/'erp'/module).read_text(encoding='utf-8'))
        if mobile: expect(f.locator('#erpBottomNav')).to_be_visible()
        persisted=pg.evaluate('JSON.stringify(window.testState)')
        active=a.evaluate("()=>[...new Set(['대시보드',...logisticsTransactions,...logisticsStock,...logisticsMaster,...logisticsWork,...logisticsSettings])]")
        for target in active:
            # go() can intentionally restore the previous subpage for a shared PC workspace.
            # Audit the requested renderer explicitly; real sidebar click was tested above.
            a.evaluate('(p)=>goBase(p)',target)
            expect(f.locator('#main h1')).to_be_visible()
            assert a.evaluate('(p)=>page===p',target),(label,target)
            bounds=a.evaluate("""()=>({width:innerWidth,scroll:document.documentElement.scrollWidth,buttons:[...document.querySelectorAll('#main .logistics-register,#main .erp-page-actions>.primary,#main #filterbtn,#main #reset')].filter(e=>e.getClientRects().length).map(e=>{const r=e.getBoundingClientRect();return {left:r.left,right:r.right,top:r.top,bottom:r.bottom}})})""")
            assert bounds['scroll']<=bounds['width']+2,(label,target,bounds)
            assert all(b['left']>=-2 and b['right']<=bounds['width']+2 for b in bounds['buttons']),(label,target,bounds)
            if target in ('입출고내역','재고현황','품목관리','거래처관리'):
                pg.screenshot(path=str(ART/(label+'-'+target+'.png')))
        assert pg.evaluate('JSON.stringify(window.testState)')==persisted,'Read-only layout inspection changed persisted data'
        print(label,'active logistics screens:',len(active),flush=True)
        assert not errors,errors
        print(label,'real XLSX upload for item/vendor/receipt, date parsing, and duplicate receipt file blocking: PASS',flush=True)
    except Exception:
        pg.screenshot(path=str(ART/(label+'-failure.png')))
        raise
    finally:
        print(label,'browser errors:',errors,flush=True)
        ctx.close()
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    run(browser,'PC-1440',1440,900,False)
    run(browser,'PC-1280',1280,800,False)
    run(browser,'mobile-390',390,844,True)
    run(browser,'mobile-360',360,800,True)
    browser.close()
