"""OFFICE terminal update choices against an isolated server, without installing."""
import json,os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from test_computer_updates import ComputerTests


def run():
 f=ComputerTests();f.setUp()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'))
   page=browser.new_page(viewport={'width':1440,'height':1000});errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
   info=dict(app='office',device='6'*32,version='1.22.0',computer=dict(id='6'*32,hostname='TEST-OFFICE',macs=[],os='Windows fixture'))
   page.add_init_script('window.fixtureInfo='+json.dumps(info)+''';
window.checks=0;window.installAttempts=0;window.releaseResult={available:false,current:'1.22.0'};
window.pywebview={api:{terminal_info:async()=>fixtureInfo,
office_check_update:async()=>{window.checks++;return window.releaseResult},
office_restart_update:async version=>{
 window.installAttempts++;window.approvedVersion=version;
 if(!window.officeUpdateFreeze())return {error:'Unsaved work'};
 return new Promise(resolve=>window.finishUpdate=resolve);
}}};''')
   page.goto(f'http://127.0.0.1:{f.f.port}/office')
   page.locator('#login [name=name]').fill('Admin');page.locator('#login [name=password]').fill('testpassword');page.locator('#login button').click()
   expect(page.locator('#nativeTerminalForm')).to_be_visible();page.locator('#nativeTerminalForm button').click()
   expect(page.locator('#nativeTerminalSetup')).not_to_be_visible();page.locator('#nativeTerminalStatus').click()
   check=page.locator('#nativeOfficeCheckUpdate');restart=page.locator('#nativeOfficeRestartUpdate');status=page.locator('#nativeOfficeUpdateStatus')
   expect(check).to_be_visible()
   page.wait_for_function('window.checks === 1',timeout=10000)
   check.click();expect(status).to_contain_text('up to date');expect(restart).to_be_hidden()
   assert page.evaluate('checks')==2,'First manual check must run even after a login check'
   check.click();assert page.evaluate('checks')==3,'Manual checks must not wait for the hourly notice'
   page.evaluate("releaseResult={available:true,current:'1.22.0',version:'99.0.0'}")
   check.click();expect(restart).to_be_visible();expect(status).to_contain_text('99.0.0')
   assert page.evaluate('installAttempts')==0,'Checking must never install automatically'
   for theme,mode in [('classic-gray','light'),('midnight','dark')]:
    page.evaluate('([theme,mode])=>{document.body.dataset.retailTheme=theme;document.documentElement.dataset.theme=mode}',[theme,mode])
    out=Path('output/preview');out.mkdir(parents=True,exist_ok=True)
    page.locator('#nativeTerminalSetup').screenshot(path=str(out/('OFFICE-Check-for-Update-'+theme+'.png')))
   # Unsaved registration changes remain in place and block any native handoff.
   page.locator('#nativeTerminalForm [name=name]').fill('KEEP THIS UNSAVED NAME')
   restart.click();expect(status).to_contain_text('including terminal registration changes')
   assert page.evaluate('installAttempts')==0
   expect(page.locator('#nativeTerminalForm [name=name]')).to_have_value('KEEP THIS UNSAVED NAME')
   page.evaluate("document.querySelector('#nativeTerminalForm').reset()")
   restart.click();expect(status).to_contain_text('Downloading and verifying')
   assert page.evaluate('document.body.inert && document.querySelector("#nativeTerminalSetup").inert && posUpdateInstalling')
   assert page.evaluate('approvedVersion')=='99.0.0'
   expect(check).to_be_disabled();expect(restart).to_be_disabled()
   page.keyboard.press('Escape');expect(page.locator('#nativeTerminalSetup')).to_be_visible()
   page.evaluate("finishUpdate({error:'Download interrupted. Nothing was installed.'})")
   expect(status).to_contain_text('OFFICE was kept open');expect(check).to_be_enabled();expect(restart).to_be_enabled()
   assert page.evaluate('!document.body.inert && !posUpdateInstalling')
   expect(page.locator('#nativeTerminalClose')).to_be_enabled()
   page.evaluate("releaseResult={error:'Update service is unavailable'}")
   check.click();expect(status).to_contain_text('Unable to check');expect(restart).to_be_hidden()
   # An older installed OFFICE still has a clear restart-based recovery path.
   page.locator('#nativeTerminalClose').click();page.evaluate('delete pywebview.api.office_check_update')
   page.locator('#nativeTerminalStatus').click();check.click();expect(status).to_contain_text('Restart OFFICE to check')
   assert not errors,errors;browser.close()
  print('PASS OFFICE fresh checks, explicit version consent, dirty-work guard, download lock, error recovery and older-client guidance')
 finally:f.tearDown()


if __name__=='__main__':run()
