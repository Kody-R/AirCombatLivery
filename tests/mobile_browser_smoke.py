"""Optional real Chromium touch-sized smoke test, with authenticated loopback cookie."""
import os,sys,tempfile,threading,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'app/src/main/python'))
from mobile_server import MobileServer
from playwright.sync_api import sync_playwright
with tempfile.TemporaryDirectory() as tmp:
    server=MobileServer(tmp,ROOT/'app/src/main/assets/web',4096,2000);threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN') or None,headless=True,args=['--no-sandbox'])
            context=browser.new_context(viewport={'width':393,'height':852},has_touch=True,is_mobile=True)
            context.add_cookies([{'name':'rebel_session','value':server.token,'url':server.url,'httpOnly':True,'sameSite':'Strict'}]);page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(server.url);page.wait_for_function("document.getElementById('status').textContent.includes('Ready')")
            page.locator('#camoBtn').click();page.wait_for_function("document.getElementById('previewStatus').textContent.includes('Refined')");assert page.locator('#gallery button').count()==9;page.locator('#gallery button').nth(1).click();page.wait_for_function("document.getElementById('previewStatus').textContent.includes('Refined')");page.locator('#favPattern').click();page.locator('[data-tab=library]').click();page.locator('#presetName').fill('Smoke preset');page.locator('#savePreset').click();page.get_by_text('Smoke preset',exact=True).wait_for();page.locator('#commitCamo').click();assert not page.locator('#designer').is_visible()
            path=os.environ.get('F22_TEST_GLB')
            if path:
                page.locator('#glbFile').set_input_files(path);page.wait_for_selector('#designer[open]',timeout=90000);page.locator('#commitCamo').click();page.locator('#applyDesign').click();page.wait_for_function("document.getElementById('status').textContent.includes('512px draft')",timeout=120000);page.locator('#layerOpen').click();page.locator('#layerCards').get_by_text('Copy',exact=True).first.click();page.wait_for_function("document.getElementById('layerStatus').textContent.includes('saved')");page.locator('#layerUndo').click();page.locator('#layerFinal').click();page.wait_for_function("document.getElementById('status').textContent.includes('structurally validated')",timeout=120000);page.wait_for_selector('#jobList button',timeout=30000);assert page.get_by_text('Save GLB',exact=True).count()==1
                page.locator('[data-close=exports]').click();page.locator('#markingsOpen').click();page.wait_for_selector('#markGallery img[src]');page.locator('#markCategory').select_option('Nose art');page.wait_for_function("document.querySelectorAll('#markGallery button').length===2");page.locator('#markGallery button').first.click();page.locator('#markAnchor').select_option('upper-left-wing');page.locator('#suggestPlacement').click();page.wait_for_function("!document.getElementById('markCommit').disabled",timeout=60000);page.locator('#markCommit').click();page.wait_for_selector('#markingStudio:not([open])');page.locator('#weatherOpen').click();page.wait_for_selector('#weatherGallery img[src]');page.locator('#wearCommit').click();page.wait_for_selector('#weatherStudio:not([open])');page.locator('#photoOpen').click();page.locator('#photoSource').select_option('original');page.locator('#quickPhoto').click();page.wait_for_selector('#photoPreview[src]:visible',timeout=120000);page.locator('[data-close=photoStudio]').click();page.locator('#materialOpen').click();page.locator('#materialRoughnessOn').check();page.locator('#materialCommit').click();page.wait_for_selector('#materialStudio:not([open])')
            assert not errors,errors
            browser.close();print('Mobile browser smoke passed')
    finally:server.shutdown();server.server_close()
