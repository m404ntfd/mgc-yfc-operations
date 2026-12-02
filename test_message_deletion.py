"""Personal deletion must never remove another participant's message or retained record."""
import base64
from contextlib import closing
import sqlite3
import unittest

import server
from test_update_coordination import CoordinatorFixture


class MessageDeletionTests(unittest.TestCase):
    def test_direct_and_group_deletions_preserve_other_users_and_admin_history(self):
        f = CoordinatorFixture()
        self.addCleanup(f.close)
        clients = {}
        for name in ('Employee', 'Second'):
            client = f.client(name)
            self.assertEqual(f.call('login', dict(name=name, password='testpassword'), client)[0], 200)
            clients[name] = client
        outsider = f.client('outsider')
        f.call('user', dict(name='Outsider', password='testpassword'))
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
