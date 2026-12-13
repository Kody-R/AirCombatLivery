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
            page.locator('#camoBtn').click();page.wait_for_function("document.getElementById('previewStatus').textContent.includes('Refined')");assert page.locator('#gallery button').count()==9;page.locator('#gallery button').nth(1).click();page.wait_for_function("document.getElementById('previewStatus').textContent.includes('Refined')");page.locator('#commitCamo').click();assert not page.locator('#designer').is_visible()
            path=os.environ.get('F22_TEST_GLB')
            if path:
                page.locator('#glbFile').set_input_files(path);page.wait_for_selector('#designer[open]',timeout=90000);page.locator('#commitCamo').click();page.locator('#applyDesign').click();page.wait_for_function("document.getElementById('status').textContent.includes('structurally validated')",timeout=120000);page.locator('#exportBtn').click();page.wait_for_selector('#jobList button',timeout=30000);assert page.get_by_text('Save GLB',exact=True).count()==1
            assert not errors,errors
            browser.close();print('Mobile browser smoke passed')
    finally:server.shutdown();server.server_close()
