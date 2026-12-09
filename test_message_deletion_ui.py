from test_ui_helpers import clock_in_test_user
"""Exercise personal message deletion on desktop/mobile and across concurrent logins."""
from test_ui_helpers import password_login_page
import base64
import os
from pathlib import Path

from playwright.sync_api import sync_playwright, expect
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import office_setting


def run():
    f = CoordinatorFixture()
    clock_in_test_user(f.call,'Employee')
    output = Path('output/preview')
    output.mkdir(parents=True, exist_ok=True)
    try:
        employee = next(p['id'] for p in f.call('comms/inbox')[1]['team'] if p['name'] == 'Employee')
        thread = f.call('comms/create', dict(kind='group', title='Sample dispatch team', members=[employee]))[1]['id']
        def send(text, file=False):
            body = dict(thread=thread, text=text)
            if file:
                body.update(filename='sample-notes.txt', file=base64.b64encode(b'Sample meeting notes').decode())
            return f.call('comms/send', body)[1]['id']
        first = send('Sample: Please review the afternoon pickup schedule.', True)
        second = send('Sample: The truck is ready for tomorrow.')
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'))
            base = f'http://127.0.0.1:{f.port}'
            errors = []
            landing_chosen = set()
            def login(width, name='Employee', route='/'):
                page = browser.new_page(viewport={'width': width, 'height': 900}, reduced_motion='reduce')
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(base + route)
                password_login_page(page).locator('#login [name=name]').fill(name)
                page.locator('#login [name=password]').fill('testpassword')
                page.locator('#login button').click()
                if route == '/':
                    expect(page.locator('#login')).to_be_hidden()
                    if name not in landing_chosen:
                        expect(page.locator('#sectionChooser')).to_be_visible()
                        page.locator('#sectionChooserForm [value=workforce]').check()
                        page.locator('#sectionChooserForm button').click()
                        expect(page.locator('#sectionChooser')).to_be_hidden()
                        landing_chosen.add(name)
                    if page.locator('#profileWelcomeSkip').is_visible():
                        page.locator('#profileWelcomeSkip').click()
                    if width < 720:
                        page.locator('#workforceSection').click()
                        page.locator('#workDock [data-work-message]').click()
                    else:
                        page.locator('#commsSection').click()
                    page.locator(f'[data-comm-thread="{thread}"]').click()
                    expect(page.locator(f'[data-comm-message="{first}"]')).to_be_visible()
                return page
            desktop = login(1440)
            mobile = login(390)
            first_message = mobile.locator(f'[data-comm-message="{first}"]')
            expect(first_message.get_by_role('button', name='Delete message')).to_be_visible()
            expect(mobile.get_by_role('button', name='Delete conversation', exact=True)).to_be_visible()
            expect(desktop.get_by_role('button', name='Delete conversation with Sample dispatch team')).to_be_visible()
            desktop.screenshot(path=str(output / 'Communications-Delete-Desktop.png'))
            mobile.screenshot(path=str(output / 'Communications-Delete-Mobile.png'))
            assert mobile.evaluate('document.documentElement.scrollWidth <= innerWidth')
            first_message.get_by_role('button', name='Save', exact=True).click()
            expect(first_message.get_by_role('button', name='Unsave')).to_be_visible()
            # Cancel keeps the message and composer draft exactly as they were.
            mobile.locator('#commText').fill('Unsent sample reply')
            mobile.once('dialog', lambda dialog: dialog.dismiss())
            first_message.get_by_role('button', name='Delete message').click()
            expect(first_message).to_be_visible()
            mobile.once('dialog', lambda dialog: dialog.accept())
            first_message.get_by_role('button', name='Delete message').click()
            expect(first_message).to_have_count(0)
            expect(mobile.locator('#commText')).to_have_value('Unsent sample reply')
            expect(desktop.locator(f'[data-comm-message="{first}"]')).to_have_count(0, timeout=15000)
            assert first in [m['id'] for m in f.call(f'comms/messages?thread={thread}')[1]['messages']]
            mobile.locator('#commBack').click()
            mobile.get_by_role('button', name='Saved messages', exact=True).click()
            expect(mobile.locator(f'[data-comm-message="{first}"]')).to_have_count(0)
            mobile.locator('#commBack').click()
            mobile.get_by_role('button', name='Files', exact=True).click()
            expect(mobile.locator('#commContent')).not_to_contain_text('sample-notes.txt')
            # Deletion of an old, already-loaded page also synchronizes.
            for index in range(103):
                send(f'Sample history message {index + 1}')
            desktop.locator(f'[data-comm-thread="{thread}"]').click()
            desktop.locator('#commOlder').click()
            expect(desktop.locator(f'[data-comm-message="{second}"]')).to_have_count(1)
            response = mobile.request.post(base + '/api/comms/delete-message', headers={'X-Dispatch': '1'}, data={'id': second})
            assert response.ok, response.text()
            expect(desktop.locator(f'[data-comm-message="{second}"]')).to_have_count(0, timeout=15000)
            # Retained history is reachable through the actual OFFICE review screen.
            office = login(1440, 'Admin', '/office')
            office_setting(office, 'review-communications').click()
            office.locator(f'dialog [data-thread="{thread}"]').click()
            office.locator('dialog [data-before]').click()
            expect(office.locator('dialog [data-content]')).to_contain_text('Sample: Please review')
            expect(office.locator('dialog [data-content]')).to_contain_text('Deleted from own view by: Employee')
            expect(office.get_by_role('link', name='sample-notes.txt')).to_be_visible()
            office.screenshot(path=str(output / 'Communications-Admin-Retained.png'))
            # A regular employee can cancel/delete a whole group without leaving it.
            mobile.locator('#commBack').click()
            mobile.locator(f'[data-comm-thread="{thread}"]').click()
            mobile.locator('#commText').fill('Keep this draft if canceled')
            mobile.once('dialog', lambda dialog: dialog.dismiss())
            mobile.get_by_role('button', name='Delete conversation', exact=True).click()
            expect(mobile.locator('#commText')).to_have_value('Keep this draft if canceled')
            desktop.locator('#commText').fill('Keep this draft on my other device')
            mobile.once('dialog', lambda dialog: dialog.accept())
            mobile.get_by_role('button', name='Delete conversation', exact=True).click()
            expect(mobile.locator(f'[data-comm-thread="{thread}"]')).to_have_count(0)
            expect(mobile.locator('#commError')).to_contain_text('Conversation deleted from your view')
            expect(mobile.locator('#commText')).to_have_value('')
            expect(desktop.locator(f'[data-comm-message]')).to_have_count(0, timeout=15000)
            expect(desktop.locator(f'[data-comm-thread="{thread}"]')).to_have_count(0)
            expect(desktop.locator('#commText')).to_have_value('Keep this draft on my other device')
            expect(desktop.locator('#commError')).to_contain_text('unsent message is still here')
            assert len(f.call(f'comms/review-messages?thread={thread}')[1]['messages']) == 100
            newer = send('Sample: New message brings the conversation back.')
            expect(mobile.locator(f'[data-comm-thread="{thread}"]')).to_be_visible(timeout=15000)
            mobile.locator(f'[data-comm-thread="{thread}"]').click()
            expect(mobile.locator('[data-comm-message]')).to_have_count(1)
            expect(mobile.locator(f'[data-comm-message="{newer}"]')).to_be_visible()
            # The employee navigation entry uses these same visible actions.
            mobile.evaluate("document.documentElement.dataset.theme='dark'")
            expect(mobile.get_by_role('button', name='Delete message', exact=True)).to_be_visible()
            mobile.screenshot(path=str(output / 'Communications-Delete-Mobile-Dark.png'))
            assert mobile.evaluate('document.documentElement.scrollWidth <= innerWidth')
            # Sidebar deletion is available even for an empty direct conversation.
            admin_id = next(p['id'] for p in mobile.request.get(base + '/api/comms/inbox').json()['team'] if p['name'] == 'Admin')
            direct = mobile.request.post(base + '/api/comms/create', headers={'X-Dispatch': '1'},
                data={'kind': 'dm', 'members': [admin_id]}).json()['id']
            desktop.locator('#commText').fill('')
            desktop.locator('#commsSection').click()
            delete_direct = desktop.locator(f'[data-comm-delete-conversation="{direct}"]')
            expect(delete_direct).to_be_visible()
            desktop.once('dialog', lambda dialog: dialog.accept())
            delete_direct.click()
            expect(desktop.locator(f'[data-comm-thread="{direct}"]')).to_have_count(0)
            # A new message already read elsewhere still revives the list on this device.
            new_direct = f.call('comms/send', dict(thread=direct, text='Already read on another device'))[1]['id']
            response = mobile.request.post(base + '/api/comms/read', headers={'X-Dispatch': '1'},
                data={'thread': direct, 'id': new_direct})
            assert response.ok, response.text()
            expect(desktop.locator(f'[data-comm-thread="{direct}"]')).to_be_visible(timeout=15000)
            desktop.locator(f'[data-comm-thread="{direct}"]').click()
            expect(desktop.locator(f'[data-comm-message="{new_direct}"]')).to_be_visible()
            assert not errors, errors
            browser.close()
        print('PASS: mobile/desktop message and conversation deletion, cancel, drafts, new messages, cross-device history and retained admin review')
    finally:
        f.close()


if __name__ == '__main__':
    run()
