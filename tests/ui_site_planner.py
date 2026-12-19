"""Browser integration: drawn test polygon -> actual local Flask/RAG -> planner.
No external tile access or live DPT lookup. Legal data unknown remains unknown.
Run after starting the local Flask and Vite servers.
"""
import os,json
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
out=Path(os.getenv('PLANNER_TEST_OUTPUT','output/site_planner_ui'));out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as p:
    opts={'headless':True,'args':['--no-sandbox','--disable-dev-shm-usage']}
    if os.getenv('CHROMIUM_PATH'):opts['executable_path']=os.environ['CHROMIUM_PATH']
    browser=p.chromium.launch(**opts)
    page=browser.new_page(viewport={'width':1440,'height':900},accept_downloads=True)
    page.route('https://**/*',lambda route:route.abort())
    errors=[];page.on('pageerror',lambda err:errors.append(str(err)))
    page.goto('http://127.0.0.1:5173',wait_until='domcontentloaded',timeout=60000)
    page.wait_for_function("typeof window.getLandMeasureLegalContext === 'function'",timeout=30000)
    page.evaluate("map.fire(L.Draw.Event.CREATED,{layer:L.polygon([[14,100.6],[14,100.6015],[14.001,100.6015],[14.001,100.6]]),layerType:'polygon'})")
    page.get_by_role('button',name='Legal RAG',exact=True).click()
    page.get_by_role('button',name='คำนวณและแสดงสรุปศักยภาพที่ดิน').click()
    launch=page.get_by_role('button',name='ทดลองจัดผังบ้านจัดสรร 2D / 3D')
    expect(launch).to_be_enabled(timeout=60000);launch.click()
    planner=page.get_by_role('dialog',name='Interactive Site Planner')
    expect(planner).to_be_visible(timeout=20000)
    expect(planner).to_contain_text('ผลกฎหมายยังไม่ยืนยัน')
    expect(planner.locator('[data-lot]').first).to_be_visible()
    def units(): return int(planner.locator('.sp-metric strong').first.inner_text().split()[0].replace(',',''))
    original=units();assert original>0
    # Click a saleable parcel -> park, verify quantity updates.
    lot=planner.locator('[data-lot][aria-label^="แปลงขาย"]').first;lot.click()
    assert units()==original-1
    # Save scenario, change controls, and restore scenario.
    planner.get_by_role('button',name='เก็บทางเลือก').click()
    width=planner.get_by_role('slider',name='หน้ากว้างแปลงย่อย');width.focus();width.press('ArrowRight');width.press('ArrowRight');width.press('ArrowRight')
    assert units()!=original-1
    planner.get_by_role('button',name='ทางเลือก 1').click();assert units()==original-1
    page.screenshot(path=str(out/'planner-2d.png'))
    planner.get_by_role('button',name='มวลอาคาร 3D').click()
    expect(planner.get_by_role('img',name='มุมมองมวลบ้านสามมิติเชิงสาธิต')).to_be_visible()
    planner.get_by_role('slider',name='หมุนมุมมองสามมิติ').press('ArrowRight')
    page.screenshot(path=str(out/'planner-3d.png'))
    with page.expect_download() as download:planner.get_by_role('button',name='Export GeoJSON').click()
    download.value.save_as(out/'concept-site-plan.geojson')
    data=json.loads((out/'concept-site-plan.geojson').read_text());assert data['properties']['units']==original-1;assert data['properties']['illustrative']
    planner.get_by_role('button',name='ปิดการจัดผัง').click();expect(planner).not_to_be_visible();launch.click();assert units()==original-1
    assert not errors,errors
    print(f'PASS local RAG → planner: initial {original} lots; interactive edit {original-1}; scenario restore; 3D; GeoJSON; reopen')
    browser.close()
