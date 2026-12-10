"""Dashboard preview and browser checks against fictional local survey records."""
import os
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from test_survey_dashboard import SurveyDashboardTests
from test_ui_helpers import office_setting


out=Path('output/preview/appointment-surveys');out.mkdir(parents=True,exist_ok=True)
test=SurveyDashboardTests();test.setUp()
try:
    test.seed_mixed();origin=f'http://127.0.0.1:{test.f.port}'
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM') or None)
        context=browser.new_context(viewport={'width':1440,'height':1100})
        context.route('**/*',lambda route:route.continue_() if route.request.url.startswith(origin+'/') else route.abort())
        context.request.post(origin+'/api/login',data={'name':'Admin','password':'testpassword'},headers={'X-Dispatch':'1'})
        context.request.post(origin+'/api/account/landing',data={'section':'print'},headers={'X-Dispatch':'1'})
        page=context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(origin+'/office');office_setting(page,'report-center').click()
        form=page.locator('.rrFilters')
        def run(store='thrift-mart',day='2026-12-08',service=''):
            form.locator('[name=store_id]').select_option(store)
            form.locator('[name=survey_type]').select_option(service)
            form.locator('[name=start]').fill(day);form.locator('[name=end]').fill(day)
            form.get_by_role('button',name='Run report',exact=True).click()
            expect(page.locator('.rrStatus')).not_to_contain_text('Loading')
        run()
        assert form.evaluate('(el)=>el.scrollWidth<=el.clientWidth')
        summary=page.locator('.rrSurvey')
        expect(summary.locator('.rrSurveyHeading')).to_contain_text('3 responses')
        expect(summary.locator('[data-survey-metric=overall] strong')).to_have_text('4.00 / 5')
        expect(summary.locator('[data-survey-metric=booking]')).to_contain_text('2 ratings')
        expect(summary.locator('[data-survey-metric=arrival] strong')).to_have_text('50.0%')
        expect(summary.locator('[data-survey-metric=recommend] strong')).to_have_text('5.00 / 10')
        expect(summary.locator('[data-survey-metric=followup] strong')).to_have_text('33.3%')
        expect(summary.locator('[data-survey-metric=comments] strong')).to_have_text('2')
        # Print uses the generated report's results, not newly changed filters.
        page.evaluate("()=>{window.print=()=>{window.printedSurvey=document.querySelector('#retailPrintReport .rrSurvey').textContent}}")
        form.locator('[data-rr-print]').click();assert '3 responses' in page.evaluate('window.printedSurvey')
        run(service='Pickup')
        expect(summary.locator('.rrSurveyHeading')).to_contain_text('2 responses')
        expect(summary.locator('[data-survey-metric=overall] strong')).to_have_text('4.50 / 5')
        expect(summary).to_contain_text('Pickups only')
        expect(summary).to_contain_text('2026-12-08 through 2026-12-08')
        form.locator('[name=survey_type]').select_option('Delivery')
        form.locator('[data-rr-print]').click()
        printed=page.evaluate('window.printedSurvey')
        assert 'Pickups only' in printed and '2 responses' in printed and 'Deliveries only' not in printed
        run(service='Delivery')
        expect(summary.locator('.rrSurveyHeading')).to_contain_text('1 response')
        expect(summary.locator('[data-survey-metric=overall] strong')).to_have_text('3.00 / 5')
        expect(summary.locator('[data-survey-metric=recommend] strong')).to_have_text('0.00 / 10')
        run(day='2026-12-09',service='Delivery');expect(summary).to_contain_text('No survey responses received')
        run(day='2026-12-09',service='Pickup');expect(summary.locator('.rrSurveyHeading')).to_contain_text('1 response')
        form.locator('[name=kind]').select_option('sales')
        expect(form.locator('[data-rr-survey-type]')).to_be_hidden()
        form.locator('[name=kind]').select_option('dashboard')
        expect(form.locator('[data-rr-survey-type]')).to_be_visible()
        run('binopoly');expect(summary).to_contain_text('Select Thrift Mart or All stores')
        expect(summary.locator('[data-survey-metric]')).to_have_count(0)
        run('',day='2026-12-10');expect(summary).to_contain_text('No survey responses received')
        expect(summary.locator('[data-survey-metric=overall] strong')).to_have_text('—')
        run('');expect(summary.locator('.rrSurveyHeading')).to_contain_text('3 responses')
        # Export a self-contained, explicitly fictional preview of the actual
        # dashboard component and stylesheet; it has no server or send actions.
        fixtures={service:test.report(service=service)[1]['survey_summary'] for service in ('','Pickup','Delivery')}
        empty_fixtures={service:test.report(service=service,start='2026-12-10',end='2026-12-11')[1]['survey_summary'] for service in ('','Pickup','Delivery')}
        render=Path('static/report-center.js').read_text(encoding='utf-8').split('function retailReportCenter(')[0]
        preview_script=render+'\nconst fixtures='+json.dumps(fixtures)+';const emptyFixtures='+json.dumps(empty_fixtures)+''';
        const filters=document.querySelector('#previewFilters');
        filters.onsubmit=event=>{event.preventDefault();const start=filters.elements.start.value,end=filters.elements.end.value,type=filters.elements.survey_type.value;
        if(end<start){document.querySelector('#previewStatus').textContent='Choose an end date on or after the start date.';return;}
        const data=start<='2026-12-08'&&end>='2026-12-08'?fixtures:emptyFixtures;
        document.querySelector('.rrResult').innerHTML=retailSurveySummary(data[type],{start,end});
        document.querySelector('#previewStatus').textContent='Showing fictional responses received during the selected dates.';};
        filters.requestSubmit();'''
        controls='''<form id="previewFilters" class="previewFilters"><label>Responses received from<input type="date" name="start" value="2026-12-08" required></label><label>Through<input type="date" name="end" value="2026-12-08" required></label><label>Service<select name="survey_type"><option value="">All pickups &amp; deliveries</option><option value="Pickup">Pickups only</option><option value="Delivery">Deliveries only</option></select></label><button>Apply filters</button></form><p id="previewStatus" role="status"></p>'''
        css=Path('static/report-document.css').read_text(encoding='utf-8')
        preview='''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Customer survey dashboard preview</title><style>
        :root{font:16px/1.5 "Segoe UI",Arial,sans-serif;background:#e6edf4;color:#21384e}*{box-sizing:border-box}body{margin:0;padding:24px;--rt-surface:#fff;--rt-text:#21384e;--rt-border:#bdcddd}body[data-dark]{color-scheme:dark;background:#111923;color:#f1f5fa;--rt-surface:#223143;--rt-text:#f1f5fa;--rt-border:#52657c}main{max-width:1200px;margin:auto}h1{font-size:30px}p{line-height:1.6}button,input,select{font:inherit;border:1px solid var(--rt-border);background:var(--rt-surface);color:var(--rt-text);padding:12px 18px;border-radius:8px;min-height:44px}.previewBanner{border-left:5px solid #b18517;padding:14px 18px;background:var(--rt-surface);color:var(--rt-text)}.rrCard{border:1px solid var(--rt-border);border-radius:16px;padding:24px}body .rrSurvey>h2{color:inherit;background:transparent;padding:0;border:0;font-size:24px}.previewFilters{display:grid;grid-template-columns:repeat(3,minmax(0,1fr)) auto;gap:16px;align-items:end}.previewFilters label{display:grid;gap:6px;font-weight:600}.previewFilters input,.previewFilters select{min-width:0;width:100%;color:var(--rt-text);background:var(--rt-surface)}@media(max-width:800px){.previewFilters{grid-template-columns:1fr}}.previewControls{display:flex;gap:12px;flex-wrap:wrap;margin:18px 0}.rrSurveyHeading{margin-top:20px}@media(max-width:600px){body{padding:12px}.rrCard{padding:18px}}
        '''+css+'''</style></head><body><main><div class="previewBanner"><strong>Dashboard preview · fictional responses</strong><br>No customer data, texts or emails are used in this preview.</div><h1>Dashboard</h1><p>Thrift Mart · 3 fictional survey responses received December 8, 2026</p><div class="previewControls"><button type="button" onclick="document.body.removeAttribute('data-dark')">Light theme</button><button type="button" onclick="document.body.setAttribute('data-dark','')">Dark theme</button></div>'''+controls+'''<div class="rrResult"></div></main><script>'''+preview_script+'''</script></body></html>'''
        (out/'Survey-Dashboard-Preview.html').write_text(preview,encoding='utf-8')
        # The actual STORE OPS Dashboard uses this same component and report.
        ops=context.new_page();ops.on('pageerror',lambda error:errors.append(str(error)));ops.goto(origin+'/')
        expect(ops.locator('#printPurpose')).to_be_visible()
        ops.locator('.rrFilters [name=start]').fill('2026-12-08');ops.locator('.rrFilters [name=end]').fill('2026-12-08')
        ops.get_by_role('button',name='Run report',exact=True).click()
        expect(ops.locator('.rrSurveyHeading')).to_contain_text('3 responses')
        ops.locator('.rrFilters [name=survey_type]').select_option('Delivery')
        ops.get_by_role('button',name='Run report',exact=True).click()
        expect(ops.locator('.rrSurveyHeading')).to_contain_text('1 response')
        expect(ops.locator('[data-survey-metric=overall] strong')).to_have_text('3.00 / 5')
        ops.locator('.rrFilters [name=survey_type]').select_option('')
        ops.get_by_role('button',name='Run report',exact=True).click()
        expect(ops.locator('.rrSurveyHeading')).to_contain_text('3 responses')
        ops.set_viewport_size({'width':390,'height':844})
        assert ops.locator('.rrFilters').evaluate('(el)=>el.scrollWidth<=el.clientWidth')
        assert ops.locator('.rrSurvey').evaluate('(el)=>el.scrollWidth<=el.clientWidth')
        ops.evaluate("document.documentElement.dataset.theme='dark'")
        colors=ops.locator('.rrSurvey').evaluate('(el)=>({bg:getComputedStyle(el).backgroundColor,fg:getComputedStyle(el).color})')
        assert colors['bg']!=colors['fg'],colors
        expect(ops.locator('[data-survey-metric=care]')).to_contain_text('2 not applicable')
        # Use a standalone page for stable screenshots (native app header is
        # fixed while browser element screenshots can scroll its container).
        capture=context.new_page();capture.on('pageerror',lambda error:errors.append(str(error)));capture.set_content(preview)
        expect(capture.locator('.rrSurveyHeading')).to_contain_text('3 responses')
        capture.locator('[name=survey_type]').select_option('Pickup');capture.get_by_role('button',name='Apply filters').click()
        expect(capture.locator('.rrSurveyHeading')).to_contain_text('2 responses')
        capture.locator('[name=start]').fill('2026-12-09');capture.locator('[name=end]').fill('2026-12-09')
        capture.get_by_role('button',name='Apply filters').click();expect(capture.locator('.rrSurveyEmpty')).to_be_visible()
        capture.locator('[name=start]').fill('2026-12-08');capture.locator('[name=end]').fill('2026-12-08')
        capture.locator('[name=survey_type]').select_option('');capture.get_by_role('button',name='Apply filters').click()
        expect(capture.locator('.rrSurveyHeading')).to_contain_text('3 responses')
        capture.screenshot(path=str(out/'Survey-Dashboard-Desktop.png'),full_page=True)
        capture.set_viewport_size({'width':390,'height':844})
        capture.evaluate("document.body.setAttribute('data-dark','')")
        assert capture.evaluate('document.documentElement.scrollWidth<=innerWidth')
        capture.screenshot(path=str(out/'Survey-Dashboard-Mobile-Dark.png'),full_page=True)
        assert not errors,errors
        browser.close()
    print('PASS OFFICE and STORE OPS survey summaries, combined dates/service filters, permitted access, stores, empty state, printing, interactive preview, and mobile/dark layout')
finally:test.doCleanups()
