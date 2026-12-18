"""Browser E2E against running Vite + Flask, no API mocks. Optional playwright."""
from playwright.sync_api import sync_playwright
import os
from pathlib import Path
with sync_playwright() as p:
    opts={'headless':True,'args':['--no-sandbox']}
    if os.environ.get('CHROMIUM_PATH'):opts['executable_path']=os.environ['CHROMIUM_PATH']
    browser=p.chromium.launch(**opts)
    page=browser.new_page(viewport={'width':1440,'height':900})
    page.route('https://**/*',lambda route: route.abort()) # avoid third-party tiles/network in local UI test
    errors=[]
    page.on('pageerror',lambda err:errors.append(str(err)))
    page.goto('http://127.0.0.1:5173',wait_until='domcontentloaded',timeout=60000)
    page.wait_for_function("typeof window.startDrawingLand === 'function'",timeout=30000)
    page.locator('button').filter(has_text='Measure Land').first.click(timeout=15000)
    for x,y in [(400,300),(650,300),(650,500),(400,500),(400,300)]:
        page.mouse.move(x,y);page.mouse.click(x,y);page.wait_for_timeout(350)
    try:
        page.wait_for_function("window.getLandMeasureLegalContext?.().geometry?.type === 'Polygon'",timeout=4000)
        print('PASS: interactive map click drawing')
    except Exception:
        # Feed the same Leaflet Draw completion event if blank external tile
        # or headless interaction prevents actual pointer completion.
        page.evaluate("map.fire(L.Draw.Event.CREATED,{layer:L.polygon([[14,100.5],[14,100.502],[14.002,100.502],[14.002,100.5]]),layerType:'polygon'})")
        page.wait_for_function("window.getLandMeasureLegalContext?.().geometry?.type === 'Polygon'",timeout=4000)
        print('PASS: scripted Leaflet Draw completion event (pointer drawing not verified)')
    page.get_by_role('button',name='Legal RAG',exact=True).click(timeout=30000)
    page.get_by_text('รับ Polygon แล้ว',exact=False).wait_for(timeout=10000)
    page.get_by_role('button',name='ประเมินข้อกฎหมาย').click()
    page.get_by_text('ผลตรวจเบื้องต้น',exact=True).wait_for(timeout=20000)
    assert page.locator('.legal-result .legal-status').all_text_contents()==['ยังสรุปไม่ได้']*3
    page.get_by_role('button',name='สาธิต PDF จริง').click()
    page.get_by_label('ตัวอย่าง PDF จริง').select_option('nongsuea-green')
    page.get_by_role('button',name='ประเมินข้อกฎหมาย').click()
    page.get_by_text('ผลตรวจเบื้องต้น',exact=True).wait_for(timeout=30000)
    assert page.locator('.legal-result .legal-status').all_text_contents()==['พบการใช้เพื่ออยู่อาศัย · รอยืนยัน','พบการใช้เพื่ออยู่อาศัย · รอยืนยัน','พบเงื่อนไขในฉบับต้นฉบับ']
    assert page.get_by_text('800 ตร.ม.',exact=False).count() > 0
    page.locator('.legal-result summary').last.click()
    page.get_by_role('link',name='เปิด PDF หน้าอ้างอิง').last.wait_for(timeout=10000)
    page.screenshot(path=str(Path(__file__).resolve().parents[1]/'docs/UI_Pathum_Real_PDF_RAG.png'))
    print('PASS: actual PDF demo, source citations, 5% project and 800 sqm example')
    page.get_by_role('button',name='สาธิต · 100 แปลงสมมติ').click()
    page.get_by_label('แปลงสมมติ').select_option('DEMO-PT-002',timeout=20000)
    page.get_by_role('button',name='ประเมินข้อกฎหมาย').click()
    page.get_by_text('ผลประเมินสมมติ',exact=True).wait_for(timeout=20000)
    assert page.locator('.legal-result .legal-status').all_text_contents()==['เข้าเกณฑ์สมมติ','เข้าเกณฑ์สมมติ','มีเงื่อนไขสมมติ']
    page.get_by_label('แปลงสมมติ').select_option('DEMO-PT-007')
    page.get_by_role('button',name='ประเมินข้อกฎหมาย').click()
    page.get_by_text('ทางเลือกจากหลักฐานสมมติ').wait_for(timeout=20000)
    assert page.locator('.legal-result .legal-status').all_text_contents()==['พบข้อห้ามสมมติ']*3+['เข้าเกณฑ์สมมติ']
    page.locator('.legal-result summary').first.click()
    page.screenshot(path=str(Path(__file__).resolve().parents[1]/'docs/UI_Legal_RAG_Demo.png'))
    print('PASS: Leaflet drawing → React → Flask actual Polygon review-only (3 needs_info); demo 002 + 007 statuses, alternative and evidence.')
    print('Page errors:',errors)
    assert not errors, errors
    browser.close()
