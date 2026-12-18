"""Optional real browser test: start Flask and Vite first, then run this file.
No live DPT or map tiles are requested. PDF scenario uses actual included PDFs.
"""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect

out=Path(os.getenv('SUMMARY_TEST_OUTPUT','output/summary_ui'))
out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as p:
    opts={'headless':True,'args':['--no-sandbox','--disable-dev-shm-usage']}
    if os.getenv('CHROMIUM_PATH'):opts['executable_path']=os.environ['CHROMIUM_PATH']
    browser=p.chromium.launch(**opts)
    page=browser.new_page(viewport={'width':1440,'height':1000},accept_downloads=True)
    page.route('https://**/*',lambda route:route.abort())
    errors=[]
    page.on('pageerror',lambda err:errors.append(str(err)))
    page.goto('http://127.0.0.1:5173',wait_until='domcontentloaded',timeout=60000)
    page.wait_for_function("typeof window.getLandMeasureLegalContext === 'function'",timeout=30000)
    # Drive the same local Leaflet Draw completion event as a user-drawn polygon;
    # not a live map or DPT test.
    page.evaluate("map.fire(L.Draw.Event.CREATED,{layer:L.polygon([[13.972,100.615],[13.972,100.617],[13.974,100.617],[13.974,100.615]]),layerType:'polygon'})")
    page.get_by_role('button',name='Legal RAG',exact=True).click()
    page.get_by_role('button',name='ประเมินข้อกฎหมาย').click()
    summary=page.locator('.ds-report')
    expect(summary).to_be_visible(timeout=30000)
    expect(summary).to_contain_text('13.973000, 100.616000')
    expect(summary).to_contain_text('48,101.38')
    expect(summary).to_contain_text('ยังไม่ยืนยันสีและหมายเลข')
    expect(summary.locator('canvas')).to_be_visible()
    # Select PDF demo and fill facts. Blank/unknown values never become invented facts.
    page.get_by_role('button',name='สาธิต PDF จริง').click()
    page.get_by_label('ตัวอย่าง PDF จริง').select_option('nongsuea-green')
    page.get_by_label('ชื่อถนนหน้าแปลง').fill('ถนนสมมติ A')
    page.get_by_label('ความกว้างเขตทาง (ม.)').fill('8')
    page.get_by_label('แหล่งข้อมูลถนน/เขตทาง').fill('ข้อมูลทดสอบเท่านั้น')
    page.get_by_label('ชื่อสถานีรถไฟฟ้า').fill('สถานีสมมติ A')
    page.get_by_label('ระยะถึงสถานี (ม.)').fill('3000')
    page.get_by_label('วิธีวัดระยะถึงสถานี').select_option('straight_line')
    page.get_by_label('ขนาดแปลงย่อยที่วางแผน (ตร.ว.)').fill('60')
    page.get_by_label('หน้ากว้างแปลงย่อย (ม.)').fill('12')
    page.get_by_label('ความลึกแปลงย่อย (ม.)').fill('20')
    page.get_by_role('button',name='ประเมินข้อกฎหมาย').click()
    expect(summary).to_be_visible(timeout=30000)
    for text in ('ถนนสมมติ A','สถานีสมมติ A','11,428.57','71.43 %','47 หลัง','ยังไม่ยืนยัน','ข้อ 34'):
        expect(summary).to_contain_text(text)
    page.locator('.ds-title').scroll_into_view_if_needed()
    page.screenshot(path=str(out/'summary_screen.png'))
    with page.expect_download(timeout=90000) as download:
        page.get_by_role('button',name='Export Summary PDF').click()
    download.value.save_as(out/'Development_Summary_demo.pdf')
    assert (out/'Development_Summary_demo.pdf').stat().st_size>10000
    # Change a field: selected output must disappear to avoid stale data.
    page.get_by_label('ความกว้างเขตทาง (ม.)').fill('4')
    expect(summary).to_have_count(0)
    page.get_by_role('button',name='ประเมินข้อกฎหมาย').click()
    expect(summary).to_contain_text('ต่ำกว่าเกณฑ์คัดกรองฉบับ 2552',timeout=30000)
    assert not errors, errors
    print('PASS: drawn polygon -> React form -> Flask/PDF RAG -> report + PDF download + stale input invalidation')
    browser.close()
