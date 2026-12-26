"""Embed supplied GIF and home-screen icons in server.py for legacy in-app updates."""
import base64,json,re
from pathlib import Path
def prepare(root=None):
 root=Path(root or Path(__file__).parent)
 inventory=root/'static/office-expansion.js'
 survey_editor=root/'static/office-ops-settings.js'
 survey_content=re.sub(r'\n*// BEGIN APPOINTMENT SURVEY EDITOR.*?// END APPOINTMENT SURVEY EDITOR\n*','\n',survey_editor.read_text(encoding='utf-8'),flags=re.S)
 survey_editor.write_text(survey_content.rstrip()+'\n// BEGIN APPOINTMENT SURVEY EDITOR\n'+(root/'static/appointment-surveys.js').read_text(encoding='utf-8')+'\n// END APPOINTMENT SURVEY EDITOR\n',encoding='utf-8')
 content=inventory.read_text(encoding='utf-8')
 content=re.sub(r'// BEGIN COMPUTER INVENTORY.*?// END COMPUTER INVENTORY',lambda _: '// BEGIN COMPUTER INVENTORY\n'+(root/'static/computer-inventory.js').read_text(encoding='utf-8')+'\n// END COMPUTER INVENTORY',content,flags=re.S)
 inventory.write_text(content,encoding='utf-8')
 assets=json.loads((root/'assets/home-icons.json').read_text(encoding='ascii'))
 assets.update({'receipt-pdf/'+name:value for name,value in json.loads((root/'assets/receipt-pdf.json').read_text(encoding='utf-8'))['files'].items()})
 assets.update(json.loads((root/'assets/mobile-icons.json').read_text(encoding='ascii')))
 for filename in ('mobile-apps.css','mobile-apps.js','mobile-worker.js'):
  assets[filename]=base64.b64encode((root/'static'/filename).read_bytes()).decode('ascii')
 assets['gif']=''.join(part.read_text(encoding='ascii') for part in sorted((root/'assets').glob('plug-*.b64')))
 if not base64.b64decode(assets['gif'],validate=True).startswith((b'GIF87a',b'GIF89a')):raise ValueError('Invalid supplied offline GIF')
 path=root/'server.py';source=path.read_text(encoding='utf-8')
 source,count=re.subn(r'^WEB_ASSETS=.* # prepared by prepare_web_assets.py$',lambda _: 'WEB_ASSETS='+repr(assets)+' # prepared by prepare_web_assets.py',source,flags=re.M)
 if count!=1:raise ValueError('Web asset marker missing')
 js=root/'static/pos.js';text=js.read_text(encoding='utf-8');text=re.sub(r'// BEGIN CUSTOMER OFFICE.*?// END CUSTOMER OFFICE',lambda _: '// BEGIN CUSTOMER OFFICE\n'+(root/'static/customer-office.js').read_text(encoding='utf-8')+'\n// END CUSTOMER OFFICE',text,flags=re.S);js.write_text(text,encoding='utf-8')
 for filename in ('app.js','pos.js'):
  file=root/'static'/filename;content=file.read_text(encoding='utf-8')
  content=re.sub(r'// BEGIN CONNECTION STATUS.*?// END CONNECTION STATUS\n*','',content,flags=re.S)
  content=re.sub(r"^(?:'use strict';\s*)+","",content)
  content="'use strict';\n// BEGIN CONNECTION STATUS\n"+(root/'static/connection-status.js').read_text(encoding='utf-8')+'\n// END CONNECTION STATUS\n'+content
  content=re.sub(r'// BEGIN FULFILLMENT PRINT.*?// END FULFILLMENT PRINT',lambda _: '// BEGIN FULFILLMENT PRINT\n'+(root/'static/fulfillment-print.js').read_text(encoding='utf-8')+'\n// END FULFILLMENT PRINT',content,flags=re.S)
  if filename=='pos.js':content=re.sub(r'// BEGIN PICKUP FOLLOWUP.*?// END PICKUP FOLLOWUP',lambda _: '// BEGIN PICKUP FOLLOWUP\n'+(root/'static/pickup-followup.js').read_text(encoding='utf-8')+'\n// END PICKUP FOLLOWUP',content,flags=re.S)
  if filename=='app.js':content=re.sub(r'// BEGIN DELIVERY WORKSPACE.*?// END DELIVERY WORKSPACE',lambda _: '// BEGIN DELIVERY WORKSPACE\n'+(root/'static/delivery-workspace.js').read_text(encoding='utf-8')+'\n// END DELIVERY WORKSPACE',content,flags=re.S)
  if filename=='app.js':content=re.sub(r'// BEGIN OFFICE SECURITY.*?// END OFFICE SECURITY',lambda _: '// BEGIN OFFICE SECURITY\n'+(root/'static/office-security.js').read_text(encoding='utf-8')+'\n// END OFFICE SECURITY',content,flags=re.S)
  content=re.sub(r'// BEGIN REPORT CENTER.*?// END REPORT CENTER',lambda _: '// BEGIN REPORT CENTER\n'+(root/'static/report-center.js').read_text(encoding='utf-8')+'\n// END REPORT CENTER',content,flags=re.S)
  content=re.sub(r'\n*// BEGIN JOB ASSIGNMENTS.*?// END JOB ASSIGNMENTS\n*','\n',content,flags=re.S).rstrip()+'\n// BEGIN JOB ASSIGNMENTS\n'+(root/'static/job-assignment.js').read_text(encoding='utf-8')+'\n// END JOB ASSIGNMENTS\n'
  if filename=='pos.js':content=re.sub(r'// BEGIN STORE UI.*?// END STORE UI',lambda _: '// BEGIN STORE UI\n'+(root/'static/retail-stores.js').read_text(encoding='utf-8')+'\n// END STORE UI',content,flags=re.S)
  if filename=='pos.js':content=re.sub(r'// BEGIN THRIFT UI.*?// END THRIFT UI',lambda _: '// BEGIN THRIFT UI\n'+(root/'static/thrift-retail.js').read_text(encoding='utf-8')+'\n// END THRIFT UI',content,flags=re.S)
  if filename=='pos.js':content=re.sub(r'// BEGIN OFFICE EXPANSION.*?// END OFFICE EXPANSION',lambda _: '// BEGIN OFFICE EXPANSION\n'+(root/'static/office-expansion.js').read_text(encoding='utf-8')+'\n// END OFFICE EXPANSION',content,flags=re.S)
  if filename=='pos.js':content=re.sub(r'// BEGIN CATALOG EDITOR.*?// END CATALOG EDITOR',lambda _: '// BEGIN CATALOG EDITOR\n'+(root/'static/catalog-editor.js').read_text(encoding='utf-8')+'\n// END CATALOG EDITOR',content,flags=re.S)
  if filename=='pos.js':content=re.sub(r'\n*// BEGIN CASH ADVANCES.*?// END CASH ADVANCES\n*','\n',content,flags=re.S).rstrip()+'\n// BEGIN CASH ADVANCES\n'+(root/'static/cash-advances.js').read_text(encoding='utf-8')+'\n// END CASH ADVANCES\n'
  if filename=='pos.js':content=re.sub(r'\n*// BEGIN OFFICE UPDATES.*?// END OFFICE UPDATES\n*','\n',content,flags=re.S).rstrip()+'\n// BEGIN OFFICE UPDATES\n'+(root/'static/office-updates.js').read_text(encoding='utf-8')+'\n// END OFFICE UPDATES\n'
  if filename=='pos.js':content=re.sub(r'\n*// BEGIN GIVING UI.*?// END GIVING UI\n*','\n',content,flags=re.S).rstrip()+'\n// BEGIN GIVING UI\n'+(root/'static/giving-office.js').read_text(encoding='utf-8')+'\n// END GIVING UI\n'
  if filename=='pos.js':content=re.sub(r'\n*// BEGIN OFFICE STATUS BAR.*?// END OFFICE STATUS BAR\n*','\n',content,flags=re.S).rstrip()+'\n// BEGIN OFFICE STATUS BAR\n'+(root/'static/office-status.js').read_text(encoding='utf-8').replace('__OFFICE_WEB_VERSION__',(root/'VERSION').read_text(encoding='utf-8').strip())+'\n// END OFFICE STATUS BAR\n'
  if filename=='pos.js':content=re.sub(r'\n*// BEGIN OFFICE RECEIPTS.*?// END OFFICE RECEIPTS\n*','\n',content,flags=re.S).rstrip()+'\n// BEGIN OFFICE RECEIPTS\n'+(root/'static/office-receipts.js').read_text(encoding='utf-8')+'\n// END OFFICE RECEIPTS\n'
  if filename=='pos.js':content=re.sub(r'\n*// BEGIN OFFICE NAVIGATION.*?// END OFFICE NAVIGATION\n*','\n',content,flags=re.S).rstrip()+'\n// BEGIN OFFICE NAVIGATION\n'+(root/'static/office-navigation.js').read_text(encoding='utf-8')+'\n// END OFFICE NAVIGATION\n'
  if filename=='pos.js':content=re.sub(r'\n*// BEGIN OFFICE OPS SETTINGS.*?// END OFFICE OPS SETTINGS\n*','\n',content,flags=re.S).rstrip()+'\n// BEGIN OFFICE OPS SETTINGS\n'+(root/'static/office-ops-settings.js').read_text(encoding='utf-8')+'\n// END OFFICE OPS SETTINGS\n'
  if filename=='pos.js':content=re.sub(r'\n*// BEGIN OFFICE SEARCH.*?// END OFFICE SEARCH\n*','\n',content,flags=re.S).rstrip()+'\n// BEGIN OFFICE SEARCH\n'+(root/'static/office-search.js').read_text(encoding='utf-8')+'\n// END OFFICE SEARCH\n'
  if filename=='pos.js':content=re.sub(r'\n*// BEGIN DESK TOUCH.*?// END DESK TOUCH\n*','\n',content,flags=re.S).rstrip()+'\n// BEGIN DESK TOUCH\n'+(root/'static/desk-touch.js').read_text(encoding='utf-8-sig')+'\n// END DESK TOUCH\n'
  if filename=='pos.js':content=re.sub(r'\n*// BEGIN CHECKOUT UI.*?// END CHECKOUT UI\n*','\n',content,flags=re.S).rstrip()+'\n// BEGIN CHECKOUT UI\n'+(root/'static/desk-checkout.js').read_text(encoding='utf-8')+'\n// END CHECKOUT UI\n'
  content=re.sub(r'// BEGIN TERMINAL REGISTRATION.*?// END TERMINAL REGISTRATION','',content,flags=re.S).rstrip()+'\n// BEGIN TERMINAL REGISTRATION\n'+(root/'static/terminal-registration.js').read_text(encoding='utf-8')+'\n// END TERMINAL REGISTRATION\n'
  if filename=='pos.js':content=re.sub(r'// BEGIN DESK EXPERIENCE.*?// END DESK EXPERIENCE','',content,flags=re.S).rstrip()+'\n// BEGIN DESK EXPERIENCE\n'+(root/'static/desk-experience.js').read_text(encoding='utf-8')+'\n// END DESK EXPERIENCE\n'
  if filename=='pos.js':content=re.sub(r'// BEGIN TERMINAL DEVICES.*?// END TERMINAL DEVICES','',content,flags=re.S).rstrip()+'\n// BEGIN TERMINAL DEVICES\n'+(root/'static/terminal-devices.js').read_text(encoding='utf-8')+'\n// END TERMINAL DEVICES\n'
  content=re.sub(r'// BEGIN UPDATE NOTICES.*?// END UPDATE NOTICES','',content,flags=re.S).rstrip()+'\n// BEGIN UPDATE NOTICES\n'+(root/'static/update-notices.js').read_text(encoding='utf-8')+'\n// END UPDATE NOTICES\n'
  if filename=='pos.js':content=re.sub(r'\n*// BEGIN DESK CONNECTION.*?// END DESK CONNECTION\n*','\n',content,flags=re.S).rstrip()+'\n// BEGIN DESK CONNECTION\n'+(root/'static/desk-connection.js').read_text(encoding='utf-8')+'\n// END DESK CONNECTION\n'
  if filename=='pos.js':content=re.sub(r'\n*// BEGIN REGISTER SHIFTS.*?// END REGISTER SHIFTS\n*','\n',content,flags=re.S).rstrip()+'\n// BEGIN REGISTER SHIFTS\n'+(root/'static/register-shifts.js').read_text(encoding='utf-8')+'\n// END REGISTER SHIFTS\n'
  if filename=='pos.js':content=re.sub(r'\n*// BEGIN CLOVER PILOT.*?// END CLOVER PILOT\n*','\n',content,flags=re.S).rstrip()+'\n// BEGIN CLOVER PILOT\n'+(root/'static/clover-pilot.js').read_text(encoding='utf-8')+'\n// END CLOVER PILOT\n'
  if filename=='app.js':content=re.sub(r'\n*// BEGIN RECEIPT WORKSPACE.*?// END RECEIPT WORKSPACE\n*','\n',content,flags=re.S).rstrip()+'\n// BEGIN RECEIPT WORKSPACE\n'+(root/'static/receipt-workspace.js').read_text(encoding='utf-8')+'\n// END RECEIPT WORKSPACE\n'
  file.write_text(content,encoding='utf-8')
 for name in ('pos.css','style.css'):
  css=root/'static'/name;content=css.read_text(encoding='utf-8-sig');content=re.sub(r'\n*/\* BEGIN GLASS THEME \*/.*?/\* END GLASS THEME \*/\n*','\n',content,flags=re.S);css.write_text(content.rstrip()+'\n/* BEGIN GLASS THEME */\n'+(root/'static/glass-theme.css').read_text(encoding='utf-8')+'\n/* END GLASS THEME */\n',encoding='utf-8')
  css=root/'static'/name;content=css.read_text(encoding='utf-8-sig');content=re.sub(r'\n*/\* BEGIN TERMINAL REGISTRATION \*/.*?/\* END TERMINAL REGISTRATION \*/\n*','\n',content,flags=re.S);css.write_text(content.rstrip()+'\n/* BEGIN TERMINAL REGISTRATION */\n'+(root/'static/terminal-registration.css').read_text()+'\n/* END TERMINAL REGISTRATION */\n',encoding='utf-8')
  css=root/'static'/name;content=css.read_text(encoding='utf-8');content=re.sub(r'\n*/\* BEGIN JOB ASSIGNMENTS \*/.*?/\* END JOB ASSIGNMENTS \*/\n*','\n',content,flags=re.S);css.write_text(content.rstrip()+'\n/* BEGIN JOB ASSIGNMENTS */\n'+(root/'static/job-assignment.css').read_text(encoding='utf-8')+'\n/* END JOB ASSIGNMENTS */\n',encoding='utf-8')
  css=root/'static'/name;content=css.read_text(encoding='utf-8-sig');content=re.sub(r'\n*/\* BEGIN REPORT DOCUMENT \*/.*?/\* END REPORT DOCUMENT \*/\n*','\n',content,flags=re.S);css.write_text(content.rstrip()+'\n/* BEGIN REPORT DOCUMENT */\n'+(root/'static/report-document.css').read_text(encoding='utf-8')+'\n/* END REPORT DOCUMENT */\n',encoding='utf-8')
 css=root/'static/pos.css';content=css.read_text(encoding='utf-8');content=re.sub(r'\n*/\* BEGIN OFFICE NAVIGATION \*/.*?/\* END OFFICE NAVIGATION \*/\n*','\n',content,flags=re.S);css.write_text(content.rstrip()+'\n/* BEGIN OFFICE NAVIGATION */\n'+(root/'static/office-navigation.css').read_text(encoding='utf-8')+'\n/* END OFFICE NAVIGATION */\n',encoding='utf-8')
 css=root/'static/pos.css';content=css.read_text(encoding='utf-8');content=re.sub(r'\n*/\* BEGIN OFFICE OPS SETTINGS \*/.*?/\* END OFFICE OPS SETTINGS \*/\n*','\n',content,flags=re.S);css.write_text(content.rstrip()+'\n/* BEGIN OFFICE OPS SETTINGS */\n'+(root/'static/office-ops-settings.css').read_text(encoding='utf-8')+'\n/* END OFFICE OPS SETTINGS */\n',encoding='utf-8')
 css=root/'static/pos.css';content=css.read_text(encoding='utf-8');content=re.sub(r'\n*/\* BEGIN DESK TOUCH \*/.*?/\* END DESK TOUCH \*/\n*','\n',content,flags=re.S);css.write_text(content.rstrip()+'\n/* BEGIN DESK TOUCH */\n'+(root/'static/desk-touch.css').read_text(encoding='utf-8-sig')+'\n/* END DESK TOUCH */\n',encoding='utf-8')
 css=root/'static/pos.css';content=css.read_text(encoding='utf-8');content=re.sub(r'\n*/\* BEGIN CHECKOUT UI \*/.*?/\* END CHECKOUT UI \*/\n*','\n',content,flags=re.S);css.write_text(content.rstrip()+'\n/* BEGIN CHECKOUT UI */\n'+(root/'static/desk-checkout.css').read_text(encoding='utf-8')+'\n/* END CHECKOUT UI */\n',encoding='utf-8')
 css=root/'static/pos.css';content=css.read_text(encoding='utf-8');content=re.sub(r'/\* BEGIN DESK EXPERIENCE \*/.*?/\* END DESK EXPERIENCE \*/','',content,flags=re.S);css.write_text(content.rstrip()+'\n/* BEGIN DESK EXPERIENCE */\n'+(root/'static/desk-experience.css').read_text(encoding='utf-8')+'\n/* END DESK EXPERIENCE */\n',encoding='utf-8')
 css=root/'static/pos.css';content=css.read_text(encoding='utf-8');content=re.sub(r'\n*/\* BEGIN REGISTER SHIFTS \*/.*?/\* END REGISTER SHIFTS \*/\n*','\n',content,flags=re.S);css.write_text(content.rstrip()+'\n/* BEGIN REGISTER SHIFTS */\n'+(root/'static/register-shifts.css').read_text(encoding='utf-8')+'\n/* END REGISTER SHIFTS */\n',encoding='utf-8')
 hr=root/'static/hr.js';content=hr.read_text(encoding='utf-8');content=re.sub(r'// BEGIN HR BROWSER UI.*?// END HR BROWSER UI',lambda _: '// BEGIN HR BROWSER UI\n'+(root/'static/hr-browser.js').read_text(encoding='utf-8')+'\n// END HR BROWSER UI',content,flags=re.S);hr.write_text(content,encoding='utf-8')
 for name in ('pos.css','customer-display.css'):
  css=root/'static'/name;content=css.read_text(encoding='utf-8');content=re.sub(r'\n*/\* BEGIN CHECKOUT ROUNDUP \*/.*?/\* END CHECKOUT ROUNDUP \*/\n*','\n',content,flags=re.S)
  css.write_text(content.rstrip()+'\n/* BEGIN CHECKOUT ROUNDUP */\n'+(root/'static/checkout-roundup.css').read_text(encoding='utf-8')+'\n/* END CHECKOUT ROUNDUP */\n',encoding='utf-8')
 css=root/'static/pos.css';content=css.read_text(encoding='utf-8');content=re.sub(r'\n*/\* BEGIN CLOVER PILOT \*/.*?/\* END CLOVER PILOT \*/\n*','\n',content,flags=re.S);css.write_text(content.rstrip()+'\n/* BEGIN CLOVER PILOT */\n'+(root/'static/clover-pilot.css').read_text(encoding='utf-8')+'\n/* END CLOVER PILOT */\n',encoding='utf-8')
 css=root/'static/style.css';content=css.read_text(encoding='utf-8');content=re.sub(r'\n*/\* BEGIN RECEIPT WORKSPACE \*/.*?/\* END RECEIPT WORKSPACE \*/\n*','\n',content,flags=re.S);css.write_text(content.rstrip()+'\n/* BEGIN RECEIPT WORKSPACE */\n'+(root/'static/receipt-workspace.css').read_text(encoding='utf-8')+'\n/* END RECEIPT WORKSPACE */\n',encoding='utf-8')
 css=root/'static/pos.css';content=re.sub(r'\n*/\* BEGIN OPS MANAGEMENT \*/.*?/\* END OPS MANAGEMENT \*/\n*','\n',css.read_text(encoding='utf-8'),flags=re.S);css.write_text(content.rstrip()+'\n/* BEGIN OPS MANAGEMENT */\n'+(root/'static/ops-management.css').read_text(encoding='utf-8')+'\n/* END OPS MANAGEMENT */\n',encoding='utf-8')
 for filename in ('app.js','pos.js'):
  target=root/'static'/filename;content=target.read_text(encoding='utf-8')
  for module,marker in [('work-access.js','WORK ACCESS'),('pin-keypad.js','PIN KEYPAD')]:
   content=re.sub(r'\n*// BEGIN '+marker+r'.*?// END '+marker+r'\n*','\n',content,flags=re.S).rstrip()+'\n// BEGIN '+marker+'\n'+(root/'static'/module).read_text(encoding='utf-8')+'\n// END '+marker+'\n'
  target.write_text(content,encoding='utf-8')
 for filename,module,begin,end in [('app.js','shift-time-picker.js','// BEGIN SHIFT TIME PICKER','// END SHIFT TIME PICKER'),('style.css','shift-time-picker.css','/* BEGIN SHIFT TIME PICKER */','/* END SHIFT TIME PICKER */')]:
  target=root/'static'/filename;content=re.sub(r'\n*'+re.escape(begin)+'.*?'+re.escape(end)+r'\n*','\n',target.read_text(encoding='utf-8'),flags=re.S)
  target.write_text(content.rstrip()+'\n'+begin+'\n'+(root/'static'/module).read_text(encoding='utf-8')+'\n'+end+'\n',encoding='utf-8')
 for filename in ('style.css','pos.css'):
  target=root/'static'/filename;content=re.sub(r'\n*/\* BEGIN WORK ACCESS \*/.*?/\* END WORK ACCESS \*/\n*','\n',target.read_text(encoding='utf-8'),flags=re.S)
  target.write_text(content.rstrip()+'\n/* BEGIN WORK ACCESS */\n'+(root/'static/work-access.css').read_text(encoding='utf-8')+'\n/* END WORK ACCESS */\n',encoding='utf-8')
 source=re.sub(r'\n*# BEGIN APPLICATION ACCESS.*?# END APPLICATION ACCESS\n*','\n',source,flags=re.S)
 source=source.replace('def work_assignment(c,account):','# BEGIN APPLICATION ACCESS\n'+(root/'application_access.py').read_text(encoding='utf-8')+'\n# END APPLICATION ACCESS\n\ndef work_assignment(c,account):',1)
 for filename,module,begin,end in [('pos.js','website-activity.js','// BEGIN WEBSITE ACTIVITY','// END WEBSITE ACTIVITY'),('pos.css','website-activity.css','/* BEGIN WEBSITE ACTIVITY */','/* END WEBSITE ACTIVITY */'),('pos.js','survey-results.js','// BEGIN SURVEY RESULTS','// END SURVEY RESULTS'),('pos.css','survey-results.css','/* BEGIN SURVEY RESULTS */','/* END SURVEY RESULTS */')]:
  target=root/'static'/filename;content=re.sub(r'\n*'+re.escape(begin)+'.*?'+re.escape(end)+r'\n*','\n',target.read_text(encoding='utf-8'),flags=re.S)
  target.write_text(content.rstrip()+'\n'+begin+'\n'+(root/'static'/module).read_text(encoding='utf-8')+'\n'+end+'\n',encoding='utf-8')
 studio=root if (root/'print_studio.py').exists() else Path(__file__).parent
 web={key:(mime,(studio/'static'/filename).read_text(encoding='utf8')) for key,mime,filename in [
  ('/print-shop','text/html; charset=utf-8','print-shop.html'),('/print-shop.js','text/javascript; charset=utf-8','print-shop.js'),('/print-shop.css','text/css; charset=utf-8','print-shop.css')]}
 block='STUDIO_WEB='+repr(web)+'\nSTUDIO_SEED='+repr(json.loads((studio/'print_shop_catalog_seed.json').read_text(encoding='utf8')))+'\n'+(studio/'print_studio.py').read_text(encoding='utf8')
 source=re.sub(r'# BEGIN PRINT STUDIO.*?# END PRINT STUDIO',lambda _: '# BEGIN PRINT STUDIO\n'+block+'\n# END PRINT STUDIO',source,flags=re.S)
 for ext in ('js','css'):
  target=root/'static'/('pos.'+ext)
  text=re.sub(r'\n*/\* BEGIN PRINT STUDIO \*/.*?/\* END PRINT STUDIO \*/\n*','\n',target.read_text(encoding='utf8'),flags=re.S)
  target.write_text(text.rstrip()+'\n/* BEGIN PRINT STUDIO */\n'+(studio/'static'/('print-studio.'+ext)).read_text(encoding='utf8')+'\n/* END PRINT STUDIO */\n',encoding='utf8')
 # Generate manuals with the web bundle so installed and online OFFICE stay in sync.
 guide_root=root if (root/'APPLICATION-MANUALS.txt').exists() else Path(__file__).parent
 version=((root/'VERSION') if (root/'VERSION').exists() else guide_root/'VERSION').read_text().strip()
 guides=[g.splitlines() for g in (guide_root/'APPLICATION-MANUALS.txt').read_text('ascii').strip().split('\n\n')[1:]]
 if any(len(g)!=9 or any(not s.strip() for s in g) or len('\n'.join(g))>1250 for g in guides):
  raise ValueError('Check manual headings and one-page size in APPLICATION-MANUALS.txt')
 notes=(guide_root/'RELEASE-NOTES.md').read_text('utf8').split('\n---',1)[0]
 changes=[line[2:] for line in notes.splitlines() if line.startswith('- ')] if notes.startswith('# CoastYouth Retail v'+version+'\n') else []
 data=json.dumps(dict(version=version,guides=guides,changes=changes),ensure_ascii=True)
 for ext in ('js','css'):
  target=root/'static'/('pos.'+ext)
  text=re.sub(r'\n*/\* BEGIN SUITE MANUALS \*/.*?/\* END SUITE MANUALS \*/\n*','\n',target.read_text(encoding='utf8'),flags=re.S)
  code=(guide_root/'static'/('office-manuals.'+ext)).read_text('utf8').replace('__YFC_GUIDES__',data)
  target.write_text(text.rstrip()+'\n/* BEGIN SUITE MANUALS */\n'+code+'\n/* END SUITE MANUALS */\n',encoding='utf8')
 pos={name:(root/'static'/name).read_text(encoding='utf-8') for name in ('pos.html','pos.js','pos.css','customer-display.html','customer-display.js','customer-display.css','hr.html','hr.js','hr.css')}
 source,count=re.subn(r'^POS_ASSETS=.* # prepared POS application assets$',lambda _: 'POS_ASSETS='+repr(pos)+' # prepared POS application assets',source,flags=re.M)
 if count!=1:raise ValueError('POS asset marker missing')
 source=re.sub(r'# BEGIN RETAIL FULFILLMENT.*?# END RETAIL FULFILLMENT',lambda _: '# BEGIN RETAIL FULFILLMENT\n'+(root/'retail_fulfillment.py').read_text(encoding='utf-8')+'\n# END RETAIL FULFILLMENT',source,flags=re.S)
 source=re.sub(r'# BEGIN RETAIL STORES.*?# END RETAIL STORES',lambda _: '# BEGIN RETAIL STORES\n'+(root/'retail_stores.py').read_text(encoding='utf-8')+'\n# END RETAIL STORES',source,flags=re.S)
 source=re.sub(r'# BEGIN THRIFT RETAIL.*?# END THRIFT RETAIL',lambda _: '# BEGIN THRIFT RETAIL\n'+(root/'thrift_retail.py').read_text(encoding='utf-8')+'\n# END THRIFT RETAIL',source,flags=re.S)
 source=re.sub(r'# BEGIN CUSTOMER SERVICES.*?# END CUSTOMER SERVICES',lambda _: '# BEGIN CUSTOMER SERVICES\n'+(root/'customer_services.py').read_text(encoding='utf-8')+'\n# END CUSTOMER SERVICES',source,flags=re.S)
 source=re.sub(r'# BEGIN RETAIL REPORTS.*?# END RETAIL REPORTS',lambda _: '# BEGIN RETAIL REPORTS\n'+(root/'retail_reports.py').read_text(encoding='utf-8')+'\n# END RETAIL REPORTS',source,flags=re.S)
 source=re.sub(r'# BEGIN COMPUTER REGISTRY.*?# END COMPUTER REGISTRY',lambda _: '# BEGIN COMPUTER REGISTRY\n'+(root/'computer_registry.py').read_text(encoding='utf-8-sig')+'\n# END COMPUTER REGISTRY',source,flags=re.S)
 source=re.sub(r'# BEGIN CATALOG SETUP.*?# END CATALOG SETUP',lambda _: '# BEGIN CATALOG SETUP\n'+(root/'catalog_setup.py').read_text(encoding='utf-8')+'\n# END CATALOG SETUP',source,flags=re.S)
 source=re.sub(r'# BEGIN HR ONBOARDING.*?# END HR ONBOARDING',lambda _: '# BEGIN HR ONBOARDING\n'+(root/'hr_onboarding.py').read_text(encoding='utf-8')+'\n# END HR ONBOARDING',source,flags=re.S)
 source=re.sub(r'^HR_REFERENCE_FORMS=.* # prepared HR reference forms$',lambda _: 'HR_REFERENCE_FORMS='+repr([item for item in json.loads((root/'assets/hr-reference-forms.json').read_text(encoding='utf-8')) if item['kind']=='deposit'])+' # prepared HR reference forms',source,flags=re.M)
 source=re.sub(r'# BEGIN HR BROWSER.*?# END HR BROWSER',lambda _: '# BEGIN HR BROWSER\n'+(root/'hr_browser.py').read_text(encoding='utf-8')+'\n# END HR BROWSER',source,flags=re.S)
 source=re.sub(r'^HR_SOURCE_FORMS=.* # prepared HR source forms$',lambda _: 'HR_SOURCE_FORMS='+repr(json.loads((root/'assets/hr-source-forms.json').read_text(encoding='utf-8')))+' # prepared HR source forms',source,flags=re.M)
 source=re.sub(r'# BEGIN RETAIL DEVICES.*?# END RETAIL DEVICES',lambda _: '# BEGIN RETAIL DEVICES\n'+(root/'retail_devices.py').read_text(encoding='utf-8')+'\n# END RETAIL DEVICES',source,flags=re.S)
 source=re.sub(r'\n*# BEGIN CLOVER PILOT.*?# END CLOVER PILOT\n*','\n',source,flags=re.S)
 source=source.replace('# END RETAIL DEVICES','# END RETAIL DEVICES\n\n# BEGIN CLOVER PILOT\n'+(root/'retail_clover.py').read_text(encoding='utf-8')+'\n# END CLOVER PILOT',1)
 source=re.sub(r'# BEGIN SERVER MAINTENANCE.*?# END SERVER MAINTENANCE',lambda _: '# BEGIN SERVER MAINTENANCE\n'+(root/'server_maintenance.py').read_text(encoding='utf-8')+'\n# END SERVER MAINTENANCE',source,flags=re.S)
 source=re.sub(r'# BEGIN RETAIL TRAINING.*?# END RETAIL TRAINING',lambda _: '# BEGIN RETAIL TRAINING\n'+(root/'retail_training.py').read_text(encoding='utf-8')+'\n# END RETAIL TRAINING',source,flags=re.S)
 source=re.sub(r'# BEGIN CHECKOUT.*?# END CHECKOUT',lambda _: '# BEGIN CHECKOUT\n'+(root/'checkout.py').read_text(encoding='utf-8')+'\n'+(root/'checkout_payments.py').read_text(encoding='utf-8')+'\n# END CHECKOUT',source,flags=re.S)
 source=re.sub(r'# BEGIN GIVING.*?# END GIVING',lambda _: '# BEGIN GIVING\n'+(root/'giving.py').read_text(encoding='utf-8')+'\n# END GIVING',source,flags=re.S)
 source=re.sub(r'# BEGIN REGISTER SHIFTS.*?# END REGISTER SHIFTS',lambda _: '# BEGIN REGISTER SHIFTS\n'+(root/'retail_shifts.py').read_text(encoding='utf-8')+'\n# END REGISTER SHIFTS',source,flags=re.S)
 source=re.sub(r'# BEGIN ONLINE REQUESTS.*?# END ONLINE REQUESTS',lambda _: '# BEGIN ONLINE REQUESTS\n'+(root/'online_requests.py').read_text(encoding='utf-8')+'\n# END ONLINE REQUESTS',source,flags=re.S)
 source=re.sub(r'\n*# BEGIN WEBSITE ACTIVITY.*?# END WEBSITE ACTIVITY\n*','\n',source,flags=re.S)
 source=source.replace('# BEGIN ONLINE REQUESTS','# BEGIN WEBSITE ACTIVITY\n'+(root/'website_activity.py').read_text(encoding='utf-8')+'\n# END WEBSITE ACTIVITY\n\n# BEGIN ONLINE REQUESTS',1)
 for filename,module,begin,end in [('app.js','online-requests.js','// BEGIN ONLINE REQUESTS','// END ONLINE REQUESTS'),('style.css','online-requests.css','/* BEGIN ONLINE REQUESTS */','/* END ONLINE REQUESTS */')]:
  target=root/'static'/filename;content=target.read_text(encoding='utf-8')
  content=re.sub(re.escape(begin)+'.*?'+re.escape(end),'',content,flags=re.S)
  target.write_text(content.rstrip()+'\n'+begin+'\n'+(root/'static'/module).read_text(encoding='utf-8')+'\n'+end+'\n',encoding='utf-8')
 for filename,module,begin,end in [('app.js','ops-header.js','// BEGIN OPS HEADER','// END OPS HEADER'),('style.css','ops-header.css','/* BEGIN OPS HEADER */','/* END OPS HEADER */')]:
  target=root/'static'/filename;content=target.read_text(encoding='utf-8')
  content=re.sub(r'\n*'+re.escape(begin)+'.*?'+re.escape(end)+r'\n*','\n',content,flags=re.S)
  target.write_text(content.rstrip()+'\n'+begin+'\n'+(root/'static'/module).read_text(encoding='utf-8')+'\n'+end+'\n',encoding='utf-8')
 for filename,module,begin,end in [('app.js','ops-mobile.js','// BEGIN OPS MOBILE','// END OPS MOBILE'),('style.css','ops-mobile.css','/* BEGIN OPS MOBILE */','/* END OPS MOBILE */'),('app.js','ops-access.js','// BEGIN OPS ACCESS','// END OPS ACCESS'),('style.css','ops-access.css','/* BEGIN OPS ACCESS */','/* END OPS ACCESS */'),('app.js','ops-management.js','// BEGIN OPS MANAGEMENT','// END OPS MANAGEMENT'),('style.css','ops-management.css','/* BEGIN OPS MANAGEMENT */','/* END OPS MANAGEMENT */')]:
  target=root/'static'/filename;content=target.read_text(encoding='utf-8')
  content=re.sub(r'\n*'+re.escape(begin)+'.*?'+re.escape(end)+r'\n*','\n',content,flags=re.S)
  target.write_text(content.rstrip()+'\n'+begin+'\n'+(root/'static'/module).read_text(encoding='utf-8')+'\n'+end+'\n',encoding='utf-8')
 source=re.sub(r'\n*# BEGIN MOBIZ SMS.*?# END MOBIZ SMS\n*','\n',source,flags=re.S)
 source=source.replace('# END ONLINE REQUESTS','# END ONLINE REQUESTS\n\n# BEGIN MOBIZ SMS\n'+(root/'mobiz_sms.py').read_text(encoding='utf-8')+'\n# END MOBIZ SMS',1)
 source=re.sub(r'\n*# BEGIN DISPATCH NOTIFICATIONS.*?# END DISPATCH NOTIFICATIONS\n*','\n',source,flags=re.S)
 source=source.replace('# END ONLINE REQUESTS','# END ONLINE REQUESTS\n\n# BEGIN DISPATCH NOTIFICATIONS\n'+(root/'dispatch_notifications.py').read_text(encoding='utf-8')+'\n# END DISPATCH NOTIFICATIONS',1)
 source=re.sub(r'\n*# BEGIN APPOINTMENT SURVEYS.*?# END APPOINTMENT SURVEYS\n*','\n',source,flags=re.S)
 source=source.replace('# END ONLINE REQUESTS','# END ONLINE REQUESTS\n\n# BEGIN APPOINTMENT SURVEYS\n'+(root/'appointment_surveys.py').read_text(encoding='utf-8')+'\n# END APPOINTMENT SURVEYS',1)
 for filename,module,begin,end in [('app.js','dispatch-notifications.js','// BEGIN DISPATCH NOTIFICATIONS','// END DISPATCH NOTIFICATIONS'),('style.css','dispatch-notifications.css','/* BEGIN DISPATCH NOTIFICATIONS */','/* END DISPATCH NOTIFICATIONS */')]:
  target=root/'static'/filename;content=target.read_text(encoding='utf-8')
  content=re.sub(r'\n*'+re.escape(begin)+'.*?'+re.escape(end)+r'\n*','\n',content,flags=re.S)
  target.write_text(content.rstrip()+'\n'+begin+'\n'+(root/'static'/module).read_text(encoding='utf-8')+'\n'+end+'\n',encoding='utf-8')
 source=re.sub(r'\n*# BEGIN EMPLOYEE JOB CATALOG.*?# END EMPLOYEE JOB CATALOG\n*','\n',source,flags=re.S)
 source=source.replace('def work_assignment(c,account):','# BEGIN EMPLOYEE JOB CATALOG\n'+(root/'job_catalog.py').read_text(encoding='utf-8')+'\n# END EMPLOYEE JOB CATALOG\n\ndef work_assignment(c,account):',1)
 path.write_text(source,encoding='utf-8')
if __name__=='__main__':prepare()
