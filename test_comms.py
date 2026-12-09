from test_ui_helpers import clock_in_test_user
"""Exercise communication membership, unread state, and attachment privacy."""
import base64
import http.cookiejar
import unittest
import urllib.error
import urllib.request

import test_server



class CommunicationTests(unittest.TestCase):
    def test_private_conversations_and_preferences(self):
        Fixture = test_server.Tests
        Fixture.setUpClass()
        self.addCleanup(Fixture.tearDownClass)
        call = Fixture.call
        self.assertEqual(call('comms/status')[0], 401)
        password = 'testpassword'
        self.assertEqual(call('setup', dict(name='Admin', password=password))[0], 200)

        def login(name):
            client = urllib.request.build_opener(
                urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            self.assertEqual(call('login', dict(name=name, password=password), client)[0], 200)
            clock_in_test_user(call,name,password)
            return client

        for name in ('Alex', 'Blair', 'Casey'):
            self.assertEqual(call('user', dict(name=name, password=password))[0], 200)
        alex, blair, casey = map(login, ('Alex', 'Blair', 'Casey'))
        directory = call('comms/inbox', client=alex)[1]
        people = {p['name']: p['id'] for p in directory['team']}
        self.assertNotIn('Alex', people)
        dm = dict(kind='dm', members=[people['Blair']])
        thread = call('comms/create', dm, alex)[1]['id']
        self.assertEqual(call('comms/create', dm, alex)[1]['id'], thread)
        message = call('comms/send', dict(thread=thread, text='Volunteer schedule',
            filename='schedule.txt', file=base64.b64encode(b'Tuesday').decode()), alex)[1]['id']
        self.assertEqual(call('comms/status', client=alex)[1]['unread'], [])
        self.assertEqual(call('comms/status', client=blair)[1]['unread'],
                         [dict(id=thread, unread=1, latest=message)])
        self.assertEqual(call('comms/inbox', client=casey)[1]['threads'], [])
        self.assertEqual(call(f'comms/messages?thread={thread}', client=casey)[0], 404)
        self.assertEqual(call('comms/send', dict(thread=thread, text='Intrusion'), casey)[0], 404)
        self.assertEqual(call('comms/save', dict(id=message, save=True), casey)[0], 404)
        url = f'http://127.0.0.1:{Fixture.port}/api/comms/file/{message}'
        with blair.open(url) as response:
            self.assertEqual(response.read(), b'Tuesday')
            self.assertEqual(response.headers['Content-Disposition'], 'attachment')
        with self.assertRaises(urllib.error.HTTPError) as denied:
            casey.open(url)
        self.assertEqual(denied.exception.code, 404)
        denied.exception.close()
        self.assertEqual(call('comms/save', dict(id=message, save=True), blair)[0], 200)
        self.assertEqual(call('comms/saved', client=blair)[1]['messages'][0]['id'], message)
        self.assertEqual(call('comms/saved', client=alex)[1]['messages'], [])
        self.assertEqual(call('comms/files', client=casey)[1]['messages'], [])
        call('comms/read', dict(thread=thread, id=message), blair)
        self.assertEqual(call('comms/status', client=blair)[1]['unread'], [])
        prefs = dict(direct=False, order='unread', dm='all', group='all', alerts=False)
        self.assertEqual(call('comms/preferences', prefs, blair), (200, prefs))
        self.assertEqual(call('comms/send', dict(thread=thread, text='Blocked'), alex)[0], 403)
        group_data=dict(kind='group', title='Volunteers', members=[people['Blair'],people['Casey']])
        self.assertEqual(call('comms/create',group_data,alex)[0],403)
        groups_role=call('roles',dict(name='Group manager',grants={'manage_comms_groups':True}))[1]['id']
        self.assertEqual(call('admin/user-role',dict(name='Alex',role_id=groups_role))[0],200)
        group=call('comms/create',group_data,alex)[1]['id']
        group_message=call('comms/send',dict(thread=group,text='Group update'),alex)[1]['id']
        self.assertEqual(call('comms/delete-message',dict(id=group_message),blair)[0],200)
        self.assertEqual(call(f'comms/messages?thread={group}',client=blair)[1]['messages'],[])
        self.assertEqual(call(f'comms/messages?thread={group}',client=alex)[1]['messages'][0]['id'],group_message)
        self.assertEqual(call('comms/manage-group',dict(group_data,thread=group),blair)[0],403)
        self.assertEqual(call('comms/hide-group',dict(thread=group,hidden=True),casey)[0],200)
        casey_group=call('comms/inbox',client=casey)[1]['threads'][0]
        self.assertTrue(casey_group['hidden'])
        self.assertEqual(call('comms/status',client=casey)[1]['unread'],[])
        self.assertEqual(call('comms/hide-group',dict(thread=group,hidden=False),casey)[0],200)
        self.assertEqual(call(f'comms/messages?thread={group}',client=casey)[1]['messages'][0]['id'],group_message)
        self.assertEqual(call('comms/manage-group',dict(group_data,thread=group,title='Volunteer Team'),alex)[0],200)
        self.assertEqual(call('comms/inbox',client=casey)[1]['threads'][0]['title'],'Volunteer Team')
        self.assertEqual(call('comms/status', client=blair)[1]['alerts'], False)
        self.assertEqual(call('comms/status', client=casey)[1]['unread'][0]['id'], group)
        self.assertEqual(call(f'comms/messages?thread={group}')[0], 404)
        rename = dict(name='Blair', new_name='Blair Morgan')
        self.assertEqual(call('admin/rename-user', rename, alex)[0], 403)
        role = call('roles', dict(name='Name editor', grants={'rename_users': True}))[1]['id']
        self.assertEqual(call('admin/user-role', dict(name='Alex', role_id=role))[0], 200)
        self.assertEqual(call('admin/users', client=alex)[0], 200)
        self.assertEqual(call('admin/rename-user', dict(name='Admin', new_name='Admin 2'), alex)[0], 403)
        self.assertEqual(call('admin/rename-user', dict(name='Blair', new_name='Casey'), alex)[0], 409)
        self.assertEqual(call('admin/rename-user', rename, alex)[0], 200)
        self.assertEqual(call('session', client=blair)[1]['user']['name'], 'Blair Morgan')
        self.assertEqual(call('comms/inbox', client=login('Blair Morgan'))[1]['account'], people['Blair'])
        self.assertEqual(call('comms/saved', client=blair)[1]['messages'][0]['id'], message)
        self.assertEqual(call('comms/inbox', client=blair)[1]['preferences'], prefs)
        self.assertEqual(call('comms/delete-message',dict(id=message),casey)[0],404)
        self.assertEqual(call('comms/delete-message',dict(id=message),blair)[0],200)
        self.assertEqual(call(f'comms/messages?thread={thread}',client=blair)[1]['messages'],[])
        self.assertEqual(call('comms/saved',client=blair)[1]['messages'],[])
        self.assertEqual(call(f'comms/messages?thread={thread}',client=alex)[1]['messages'][0]['id'],message)
        raw=b'\xff\xd8\xff'+b'profile-test'+b'\xff\xd9'
        self.assertEqual(call('profile/upload',dict(image=base64.b64encode(raw).decode()),alex)[0],200)
        pending=call('profile/mine',client=alex)[1]
        profile_id,revision=pending['account'],pending['pending_revision']
        review_data=dict(account=profile_id,revision=revision,decision='approve')
        self.assertEqual(call('profile/review',review_data,casey)[0],403)
        base=f'http://127.0.0.1:{Fixture.port}/api/profile'
        url=f'{base}/pending/{profile_id}/{revision}'
        with self.assertRaises(urllib.error.HTTPError) as hidden_photo:
            casey.open(url)
        self.assertEqual(hidden_photo.exception.code,404)
        hidden_photo.exception.close()
        manager_role=call('roles',dict(name='Scheduler',grants={'manage_staff_schedule':True}))[1]['id']
        self.assertEqual(call('admin/user-role',dict(name='Casey',role_id=manager_role))[0],200)
        self.assertEqual(call('admin/user-role',dict(name='Blair Morgan',role_id=manager_role))[0],200)
        self.assertEqual(call('profile/upload',dict(image=base64.b64encode(raw).decode()),blair)[0],200)
        peer=call('profile/mine',client=blair)[1]
        peer_review=dict(account=peer['account'],revision=peer['pending_revision'],decision='approve')
        self.assertEqual(call('profile/review',peer_review,casey)[0],403)
        self.assertEqual(call('comms/status',client=casey)[1]['pending_photos'],1)
        self.assertEqual([row['account'] for row in call('profile/queue',client=casey)[1]['requests']],[profile_id])
        self.assertEqual(call('profile/review',review_data,casey)[0],200)
        self.assertEqual(call('profile/review',peer_review)[0],200)
        self.assertEqual(call('profile/upload',dict(image=base64.b64encode(raw).decode()),casey)[0],200)
        own=call('profile/queue',client=casey)[1]['requests'][0]
        self.assertEqual(call('profile/mine',client=casey)[1]['status'],'pending')
        self.assertEqual(call('comms/status',client=casey)[1]['pending_photos'],1)
        self.assertEqual(call('profile/review',dict(account=own['account'],revision=own['pending_revision'],decision='approve'),casey)[0],200)
        self.assertEqual(call('profile/mine',client=casey)[1]['status'],'approved')
        self.assertEqual(call('profile/review',review_data)[0],409)
        self.assertEqual(call('profile/upload',dict(image=base64.b64encode(raw).decode()))[0],200)
        admin_photo=call('profile/mine')[1]
        self.assertTrue(admin_photo['approved'])
        self.assertIsNone(admin_photo['pending_revision'])
        with blair.open(f"{base}/photo/{admin_photo['account']}") as photo:
            self.assertEqual(photo.read(),raw)
        with blair.open(f'{base}/photo/{profile_id}') as photo:
            self.assertEqual(photo.read(),raw)
        # A reused name does not inherit the old account's conversations.
        self.assertEqual(call('admin/remove-user', dict(name='Casey'))[0], 200)
        self.assertEqual(call('user', dict(name='Casey', password=password))[0], 200)
        self.assertEqual(call('comms/inbox', client=login('Casey'))[1]['threads'], [])


if __name__ == '__main__':
    unittest.main()
