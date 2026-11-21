from pathlib import Path
from playwright.sync_api import sync_playwright
import json
R=Path(__file__).resolve().parents[1]
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
 page=b.new_page(viewport={'width':1560,'height':1120},device_scale_factor=1)
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.set_content((R/'BalloonTrack_Sender_Assembly_Viewer.html').read_text());page.wait_for_function('window.BALLOONTRACK_READY===true',timeout=60000)
 page.screenshot(path=str(R/'previews'/'Assembly_Default.png'))
 page.evaluate('window.setPose(35,20)');page.screenshot(path=str(R/'previews'/'Assembly_Posed.png'))
 page.evaluate('window.setPose(0,0,.7)');page.screenshot(path=str(R/'previews'/'Assembly_Exploded.png'))
 page.evaluate('window.setPose(0,0,0)');page.click('#side');page.screenshot(path=str(R/'previews'/'Assembly_Side.png'))
 info=page.evaluate('window.getModelInfo()');info['browser_errors']=errors
 (R/'docs'/'viewer_validation.json').write_text(json.dumps(info,indent=2));print(info)
 b.close()
