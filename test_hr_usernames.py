"""Invitation account names, with isolated users and no outgoing messages."""
from concurrent.futures import ThreadPoolExecutor
import unittest
import uuid

import server
from test_update_coordination import CoordinatorFixture


class OnboardingUsernameTests(unittest.TestCase):
    def setUp(self):
        self.f=CoordinatorFixture()
        self.addCleanup(self.f.close)

    def details(self,**changes):
        data=dict(request=uuid.uuid4().hex,first='Matthew',middle='Sample',last='Shackelford',
                  phone='228-555-0100',email='sample@example.test',employer=server.HR_EMPLOYERS[0])
        data.update(changes)
        return data

    def invite(self,data,client=None):
        status,result=self.f.call('hr/invite',data,client)
        self.assertEqual(status,200,result)
        return result

    def test_generated_login_matches_invitation_and_duplicate_request_keeps_one_account(self):
        with server.connect() as c:
            existing=[tuple(row) for row in c.execute('SELECT * FROM users ORDER BY name')]
        data=self.details(username='Admin') # Older clients cannot override the generated login.
        result=self.invite(data)
        self.assertEqual(result['username'],'MShackelford')
        self.assertTrue(self.invite(data)['already_created'])
        with server.connect() as c:
            self.assertEqual([tuple(row) for row in c.execute('SELECT * FROM users WHERE name<>? ORDER BY name',(result['username'],))],existing)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM hr_enrollments').fetchone()[0],1)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM hr_mail').fetchone()[0],1)
            message=server.hr_unpack(c.execute('SELECT body FROM hr_mail WHERE enrollment=?',(result['id'],)).fetchone()[0])
            self.assertIn('Username: MShackelford\n',message['text'])
            self.assertEqual(c.execute('SELECT admin FROM users WHERE name=?',(result['username'],)).fetchone()[0],0)
        employee=self.f.client('h')
        status,body=self.f.call('hr/login',dict(token=result['link'].split('#')[1],username=result['username'],password=result['temporary_password']),employee)
        self.assertEqual(status,200,body)
        self.assertEqual(self.f.call('hr/state',client=employee)[1]['profile']['password_changed'],False)

    def test_case_insensitive_aliases_and_simultaneous_invitations_get_distinct_logins(self):
        self.assertEqual(self.f.call('user',dict(name='mshackelford',password='testpassword'))[0],200)
        with server.connect() as c:
            account=c.execute("SELECT profile_id FROM receipt_profiles WHERE name='Employee'").fetchone()[0]
            c.execute('INSERT INTO user_identity VALUES(?,?,?,?,?)',(account,'MSHACKELFORD2','Existing','','Employee'))
            existing_identity=tuple(c.execute('SELECT * FROM user_identity WHERE account=?',(account,)).fetchone())
        clients=[self.f.client('b'),self.f.client('c')]
        for client in clients:self.assertEqual(self.f.call('login',dict(name='Admin',password='testpassword'),client)[0],200)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda client:self.invite(self.details(),client),clients))
        self.assertEqual({r['username'] for r in results},{'MShackelford3','MShackelford4'})
        with server.connect() as c:
            self.assertEqual(tuple(c.execute('SELECT * FROM user_identity WHERE account=?',(account,)).fetchone()),existing_identity)
        result=results[0]
        status,reinvited=self.f.call('hr/reinvite',dict(id=result['id'],revision=0))
        self.assertEqual(status,200,reinvited)
        self.assertEqual(reinvited['username'],result['username'])

    def test_name_cleanup_limits_and_invalid_names(self):
        data=self.details();data.update(first='Élodie',last="O’Neill-Smith")
        self.assertEqual(self.invite(data)['username'],'ÉONeillSmith')
        data=self.details();data.update(first='Ana',last='S'*80)
        first=self.invite(data)['username']
        data['request']=uuid.uuid4().hex
        second=self.invite(data)['username']
        self.assertEqual(first,'A'+'S'*79)
        self.assertEqual(second,'A'+'S'*78+'2')
        for first,last in [('--','Smith'),('Alice','123'),('','Smith')]:
            data=self.details();data.update(first=first,last=last)
            self.assertEqual(self.f.call('hr/invite',data)[0],400)
        with server.connect() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM hr_enrollments').fetchone()[0],3)


if __name__=='__main__':unittest.main()
