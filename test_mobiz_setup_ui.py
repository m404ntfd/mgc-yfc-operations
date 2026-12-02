"""Isolated OFFICE setup check. Mocked Mobiz authorization only; no real SMS."""
import os
import time
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import sync_playwright, expect
import server
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import office_setting


def run():
    fixture = CoordinatorFixture()
    out = Path('output/preview/dispatch-messages')
    out.mkdir(parents=True, exist_ok=True)
    server.POS_UPDATE_RELEASE = server.OFFICE_UPDATE_RELEASE = {'version':'0.0.0','checked':time.time(),'attempted':time.time(),'checking':False}
    calls = []
    def authorize(url, payload, token=None):
        assert url == server.MOBIZ_AUTH_URL, 'A setup check must never submit an SMS'
        calls.append(payload)
        if payload['client_secret'] == 'invalid-test-secret':
            return 401, None
        return 200, dict(access_token='synthetic-ui-token', token_type='Bearer', expires_in=86400)
    try:
        with patch.object(server, 'mobiz_http', side_effect=authorize), sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'))
            page = browser.new_page(viewport={'width':1440,'height':1100}, reduced_motion='reduce')
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(f'http://127.0.0.1:{fixture.port}/office')
            page.locator('#login [name=name]').fill('Admin')
            page.locator('#login [name=password]').fill('testpassword')
            page.locator('#login button').click()
            expect(page.locator('#officeTiles')).to_be_visible()
            office_setting(page, 'ops-notifications').click()
            credentials = page.locator('#officeMobizCredentials')
            messages = page.locator('#officeDispatchMessages')
            state = page.locator('[data-mobiz-state]')
            expect(credentials).to_be_visible()
            expect(messages.locator('[name=on_way_enabled]')).to_be_disabled()
            def fill(secret='synthetic-ui-client-secret'):
                credentials.locator('[name=client_id]').fill('synthetic-ui-client-id')
                credentials.locator('[name=client_secret]').fill(secret)
            fill('invalid-test-secret')
            credentials.locator('[data-ops-save]').click()
            expect(credentials.locator('[data-ops-status]')).to_contain_text('Not saved.')
            assert not fixture.call('dispatch-notifications/settings')[1]['connection']['configured']
            fill()
            credentials.locator('[data-ops-save]').click()
            expect(credentials.locator('[data-ops-status]')).to_contain_text('saved and verified. No text was sent.')
            expect(credentials.locator('[name=client_id]')).to_have_value('')
            expect(credentials.locator('[name=client_secret]')).to_have_value('')
            expect(messages.locator('[name=on_way_enabled]')).to_be_enabled()
            expect(messages.locator('[name=on_way_enabled]')).not_to_be_checked()
            expect(messages.locator('[data-ops-save]')).to_be_disabled()
            public = fixture.call('dispatch-notifications/settings')[1]
            assert 'synthetic-ui' not in str(public) and public['service_ready']
            page.locator('[data-mobiz-check]').click()
            expect(state).to_contain_text('credentials verified')
            expect(page.locator('[data-mobiz-check]')).to_be_enabled()
            assert len(calls) == 3
            # Protect message edits while changing the connection.
            messages.locator('[name=on_way_message]').fill('A draft to discard')
            fill()
            credentials.locator('[data-ops-save]').click()
            expect(credentials.locator('[data-ops-status]')).to_contain_text('Save or discard your message changes')
            assert len(calls) == 3
            credentials.locator('[data-ops-discard]').click()
            messages.locator('[data-ops-discard]').click()
            messages.locator('[name=on_way_enabled]').check()
            messages.locator('[data-ops-save]').click()
            expect(messages.locator('[data-ops-status]')).to_have_text('Dispatch text settings saved.')
            page.once('dialog', lambda dialog: dialog.accept())
            page.locator('[data-mobiz-disconnect]').click()
            expect(state).to_contain_text('not connected')
            expect(messages.locator('[name=on_way_enabled]')).not_to_be_checked()
            expect(messages.locator('[name=on_way_enabled]')).to_be_disabled()
            expect(messages.locator('[data-ops-save]')).to_be_disabled()
            assert not fixture.call('dispatch-notifications/settings')[1]['settings']['on_way_enabled']
            # A failed refresh after a successful save must not claim "not saved".
            page.route('**/api/dispatch-notifications/settings', lambda route: route.abort() if route.request.method == 'GET' else route.continue_())
            fill()
            credentials.locator('[data-ops-save]').click()
            expect(credentials.locator('[data-ops-status]')).to_contain_text('saved and verified')
            expect(state).to_contain_text('Reopen this page')
            expect(messages.locator('[name=on_way_message]')).to_be_disabled()
            assert fixture.call('dispatch-notifications/settings')[1]['connection']['configured']
            page.unroute('**/api/dispatch-notifications/settings')
            page.locator('#officeBack').click()
            office_setting(page, 'ops-notifications').click()
            expect(messages.locator('[name=on_way_message]')).to_be_enabled()
            page.evaluate("document.body.dataset.retailTheme='coastyouth-red';document.documentElement.dataset.theme='light'")
            page.locator('#officeMobizConnection').scroll_into_view_if_needed()
            page.screenshot(path=str(out/'mobiz-connection-settings.png'), full_page=True)
            page.set_viewport_size({'width':390,'height':844})
            page.screenshot(path=str(out/'mobiz-connection-mobile.png'), full_page=True)
            assert page.locator('#officeMobizConnection').evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
            assert not errors, errors
            assert all(item['grant_type'] == 'client_credentials' for item in calls)
            browser.close()
    finally:
        fixture.close()
    print('PASS private credential setup, no-send authorization, error recovery, dirty protection, disconnect and mobile layout; no real texts')


if __name__ == '__main__':
    run()
