"""Personal deletion must never remove another participant's message or retained record."""
import base64
from contextlib import closing
import sqlite3
import unittest

import server
from test_update_coordination import CoordinatorFixture
from test_ui_helpers import clock_in_test_user


class MessageDeletionTests(unittest.TestCase):
    def test_conversation_deletion_is_personal_durable_and_preserves_new_messages(self):
        f = CoordinatorFixture()
        self.addCleanup(f.close)
        for name in ('Employee','Second'): clock_in_test_user(f.call,name)
        employee, second = f.client('employee'), f.client('second')
        f.call('login', dict(name='Employee', password='testpassword'), employee)
        f.call('login', dict(name='Second', password='testpassword'), second)
        people = {p['name']: p['id'] for p in f.call('comms/inbox')[1]['team']}
        for kind in ('dm', 'group'):
            with self.subTest(kind=kind):
                thread = f.call('comms/create', dict(kind=kind, title='Dispatch team', members=[people['Employee']]))[1]['id']
                first = f.call('comms/send', dict(thread=thread, text='Retain this message', filename='sample.txt',
                    file=base64.b64encode(b'Retain this attachment').decode()))[1]['id']
                last = f.call('comms/send', dict(thread=thread, text='Last message before confirmation'))[1]['id']
                f.call('comms/save', dict(id=first, save=True), employee)
                with server.connect() as c:
                    snapshots = {table: [tuple(r) for r in c.execute('SELECT * FROM ' + table)]
                                 for table in ('comm_threads', 'comm_members', 'comm_messages', 'comm_files', 'comm_saved')}
                before = f.call('comms/status', client=employee)[1]['conversation_revision']
                data = dict(thread=thread, through=last)
                self.assertEqual(f.call('comms/delete-conversation', data, second)[0], 404)
                self.assertEqual(f.call('comms/delete-conversation', data, employee)[0], 200)
                self.assertEqual(f.call('comms/delete-conversation', data, employee)[0], 200)
                self.assertEqual(f.call('comms/status', client=employee)[1]['conversation_revision'], before + 1)
                inbox = f.call('comms/inbox', client=employee)[1]['threads']
                self.assertTrue(next(t for t in inbox if t['id'] == thread)['deleted'])
                self.assertEqual(f.call('comms/status', client=employee)[1]['unread'], [])
                self.assertEqual(f.call(f'comms/messages?thread={thread}', client=employee)[1]['messages'], [])
                for view in ('files', 'saved'):
                    self.assertNotIn(first, [m['id'] for m in f.call('comms/' + view, client=employee)[1]['messages']])
                self.assertEqual(f.call(f'comms/file/{first}', client=employee)[0], 404)
                self.assertEqual(len(f.call(f'comms/messages?thread={thread}')[1]['messages']), 2)
                history = f.call(f'comms/review-messages?thread={thread}')[1]['messages']
                self.assertEqual(len(history), 2)
                self.assertTrue(all(m['hidden_by'] == ['Employee'] for m in history))
                self.assertEqual(f.call(f'comms/review-messages?thread={thread}', client=employee)[0], 403)
                with server.connect() as c:
                    for table, rows in snapshots.items():
                        self.assertEqual([tuple(r) for r in c.execute('SELECT * FROM ' + table)], rows, table)
                    self.assertEqual(c.execute("SELECT COUNT(*) FROM audit WHERE action='Conversation deleted from own view' AND job LIKE ?",
                                               (f'Thread {thread};%',)).fetchone()[0], 1)
                    server.init_comms(c)  # Re-running upgrade/initialization preserves personal deletion.
                    c.commit()
                device = f.client('newdevice')
                f.call('login', dict(name='Employee', password='testpassword'), device)
                self.assertTrue(next(t for t in f.call('comms/inbox', client=device)[1]['threads'] if t['id'] == thread)['deleted'])
                new = f.call('comms/send', dict(thread=thread, text='New message after deletion'))[1]['id']
                # Retrying an old delete never removes messages that arrived after confirmation.
                self.assertEqual(f.call('comms/delete-conversation', data, employee)[0], 200)
                self.assertFalse(next(t for t in f.call('comms/inbox', client=device)[1]['threads'] if t['id'] == thread)['deleted'])
                self.assertEqual([m['id'] for m in f.call(f'comms/messages?thread={thread}', client=device)[1]['messages']], [new])
                self.assertEqual(f.call('comms/status', client=employee)[1]['unread'], [dict(id=thread, unread=1, latest=new)])
                f.call('comms/read', dict(thread=thread, id=new), employee)

    def test_empty_conversation_reopening_invalid_cutoffs_and_upgrade_backup(self):
        f = CoordinatorFixture()
        self.addCleanup(f.close)
        for name in ('Employee','Second'): clock_in_test_user(f.call,name)
        employee = f.client('employee')
        f.call('login', dict(name='Employee', password='testpassword'), employee)
        people = {p['name']: p['id'] for p in f.call('comms/inbox')[1]['team']}
        thread = f.call('comms/create', dict(kind='dm', members=[people['Employee']]))[1]['id']
        for through in (None, True, -1, '0', 2**63, 99999):
            self.assertEqual(f.call('comms/delete-conversation', dict(thread=thread, through=through), employee)[0], 400)
        self.assertEqual(f.call('comms/delete-conversation', dict(thread=99999, through=0), employee)[0], 404)
        self.assertEqual(f.call('comms/delete-conversation', dict(thread=thread, through=0), employee)[0], 200)
        self.assertTrue(f.call('comms/inbox', client=employee)[1]['threads'][0]['deleted'])
        admin = next(p['id'] for p in f.call('comms/inbox', client=employee)[1]['team'] if p['name'] == 'Admin')
        reopened = f.call('comms/create', dict(kind='dm', members=[admin]), employee)
        self.assertEqual(reopened[1]['id'], thread)
        self.assertFalse(f.call('comms/inbox', client=employee)[1]['threads'][0]['deleted'])
        self.assertEqual(f.call('comms/status', client=employee)[1]['conversation_revision'], 2)
        f.call('comms/delete-conversation', dict(thread=thread, through=0), employee)
        with server.connect() as c, closing(sqlite3.connect(':memory:')) as backup:
            c.backup(backup)
            before = backup.execute('SELECT * FROM comm_conversation_deletions').fetchall()
            server.init_comms(backup)
            self.assertEqual(backup.execute('SELECT * FROM comm_conversation_deletions').fetchall(), before)
            # Existing server schemas and two-column hide inserts still work after rollback.
            backup.execute("INSERT INTO comm_hidden_messages VALUES('legacy-user',123)")
            self.assertEqual(backup.execute('SELECT COUNT(*) FROM comm_threads').fetchone()[0], 1)

    def test_direct_and_group_deletions_preserve_other_users_and_admin_history(self):
        f = CoordinatorFixture()
        self.addCleanup(f.close)
        for name in ('Employee','Second'): clock_in_test_user(f.call,name)
        clients = {}
        for name in ('Employee', 'Second'):
            client = f.client(name)
            self.assertEqual(f.call('login', dict(name=name, password='testpassword'), client)[0], 200)
            clients[name] = client
        outsider = f.client('outsider')
        f.call('user', dict(name='Outsider', password='testpassword'))
        clock_in_test_user(f.call,'Outsider')
        f.call('login', dict(name='Outsider', password='testpassword'), outsider)
        people = {p['name']: p['id'] for p in f.call('comms/inbox')[1]['team']}
        employee = clients['Employee']
        for kind in ('dm', 'group'):
            with self.subTest(kind=kind):
                members = [people['Employee']] + ([people['Second']] if kind == 'group' else [])
                thread = f.call('comms/create', dict(kind=kind, title='Sample team', members=members))[1]['id']
                ident = f.call('comms/send', dict(thread=thread, text='Retained message', filename='sample.txt',
                    file=base64.b64encode(b'Retained attachment').decode()))[1]['id']
                f.call('comms/save', dict(id=ident, save=True), employee)
                with server.connect() as c:
                    original = tuple(c.execute('SELECT * FROM comm_messages WHERE id=?', (ident,)).fetchone())
                self.assertEqual(f.call('comms/delete-message', dict(id=ident), outsider)[0], 404)
                before = f.call('comms/status', client=employee)[1]['hidden_messages']
                self.assertEqual(f.call('comms/delete-message', dict(id=ident), employee)[0], 200)
                self.assertEqual(f.call('comms/delete-message', dict(id=ident), employee)[0], 200)
                self.assertEqual(f.call('comms/status', client=employee)[1]['hidden_messages'], before + 1)
                self.assertEqual(f.call('comms/status', client=employee)[1]['unread'], [])
                hidden = f.call(f'comms/messages?thread={thread}&loaded_from={ident}', client=employee)[1]
                self.assertEqual(hidden['messages'], [])
                self.assertEqual(hidden['hidden'], [ident])
                for view in ('saved', 'files'):
                    self.assertNotIn(ident, [m['id'] for m in f.call('comms/' + view, client=employee)[1]['messages']])
                self.assertEqual(f.call(f'comms/file/{ident}', client=employee)[0], 404)
                self.assertEqual(f.call(f'comms/review-messages?thread={thread}', client=employee)[0], 403)
                self.assertEqual(f.call(f'comms/review-file/{ident}', client=employee)[0], 403)
                self.assertEqual(f.call(f'comms/messages?thread={thread}')[1]['messages'][0]['id'], ident)
                if kind == 'group':
                    self.assertEqual(f.call(f'comms/messages?thread={thread}', client=clients['Second'])[1]['messages'][0]['id'], ident)
                # The same account's separate login inherits personal deletions.
                second_device = f.client('second-device')
                f.call('login', dict(name='Employee', password='testpassword'), second_device)
                self.assertEqual(f.call(f'comms/messages?thread={thread}', client=second_device)[1]['messages'], [])
                review = f.call(f'comms/review-messages?thread={thread}')[1]['messages'][0]
                self.assertEqual(review['text'], 'Retained message')
                self.assertEqual(review['hidden_by'], ['Employee'])
                self.assertEqual(review['saved_by'], ['Employee'])
                self.assertGreater(review['hidden_details'][0]['at'], 0)
                with f.admin[0].open(f'http://127.0.0.1:{f.port}/api/comms/review-file/{ident}') as response:
                    self.assertEqual(response.read(), b'Retained attachment')
                # Sender can delete their own copy without affecting remaining group participants.
                self.assertEqual(f.call('comms/delete-message', dict(id=ident))[0], 200)
                with server.connect() as c:
                    self.assertEqual(tuple(c.execute('SELECT * FROM comm_messages WHERE id=?', (ident,)).fetchone()), original)
                    self.assertEqual(c.execute('SELECT data FROM comm_files WHERE id=?', (ident,)).fetchone()[0], b'Retained attachment')
                    audits = c.execute("SELECT COUNT(*) FROM audit WHERE action='Communication deleted from own view' AND job LIKE ?", (f'Thread {thread}; message {ident};%',)).fetchone()[0]
                    self.assertEqual(audits, 2)
                self.assertEqual(len(f.call(f'comms/review-messages?thread={thread}')[1]['messages']), 1)
        for bad in (0, True, None, 99999999):
            self.assertEqual(f.call('comms/delete-message', dict(id=bad), employee)[0], 404)

    def test_additive_upgrade_preserves_legacy_hidden_records_and_backup(self):
        with closing(sqlite3.connect(':memory:')) as c, closing(sqlite3.connect(':memory:')) as backup:
            c.execute('CREATE TABLE comm_hidden_messages(account TEXT NOT NULL,message INTEGER NOT NULL,PRIMARY KEY(account,message))')
            c.execute("INSERT INTO comm_hidden_messages VALUES('old-account',27)")
            c.commit()
            server.init_comms(c)
            server.init_comms(c)
            self.assertEqual(c.execute('SELECT * FROM comm_hidden_messages').fetchall(), [('old-account', 27)])
            # An older server's two-column insert must still work after rollback.
            c.execute("INSERT INTO comm_hidden_messages VALUES('old-account',28)")
            c.execute("INSERT INTO comm_message_deletions VALUES('old-account',28,123456.0)")
            c.commit()
            c.backup(backup)
            self.assertEqual(backup.execute('SELECT * FROM comm_hidden_messages').fetchall(), [('old-account', 27), ('old-account', 28)])
            self.assertEqual(backup.execute('SELECT * FROM comm_message_deletions').fetchall(), [('old-account', 28, 123456.0)])


if __name__ == '__main__':
    unittest.main()
