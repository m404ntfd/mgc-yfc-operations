"""Exercise the real Tk dashboard with sample data and no live store connection."""
import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageTk
from remote.server_dashboard import ServerDashboard, PagedNotes


class SampleClient:
    address = 'http://127.0.0.1:8080'
    def __init__(self):
        self.calls = []; self.signed_in = False; self.last_active = time.time()
        self.minutes = 60; self.revision = 0

    def request(self, path, data=None, activity=True):
        self.calls.append((path, data, activity))
        if activity: self.last_active = time.time()
        if path=='admin/controller-session':
            if data: self.minutes = data['timeout_minutes']; self.revision += 1
            return dict(user='Preview administrator', timeout_minutes=self.minutes, revision=self.revision,
                        last_active=self.last_active, expires_at=self.last_active+self.minutes*60)
        if path=='admin/status': return dict(name='MGC YFC Operations Server', version='0.68.0', uptime_minutes=145,
                                           time='2026-12-01T17:00:00', jobs=20, vehicles=4, users=32)
        if path=='admin/update-connections':
            return dict(inactive_connections=2, inactive_minutes=5,
                        connections=[dict(name=f'Sample terminal {i+1}', kind='DESK' if i%2 else 'OFFICE',
                                          status='active' if i<12 else 'inactive', last_active=time.time()-i*10) for i in range(14)])
        if path=='update-flow': return dict(active=False)
        if path=='update-check': return dict(current='0.68.0', latest='0.68.0', available=False,
            notes='The currently published release is v0.68.0.\n\n'+('\nSample release note: existing sales, reservations, timecards and attachments are retained. '*40))
        if path=='admin/backup-settings': return dict(config=dict(enabled=True, folder=r'C:\Example\Operations Backups'),status={})
        if path=='logout': self.signed_in=False; return dict(ok=True)
        raise AssertionError('Unexpected sample request: '+path)

    def login(self, name, password):
        assert password=='preview'; self.signed_in=True
        return self.request('admin/status')

    def restore_local_session(self):
        return self.request('admin/status',activity=False) if self.signed_in else None


def wait(root, condition, timeout=4):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        root.update()
        if condition(): return
        time.sleep(.02)
    raise AssertionError('Dashboard did not finish its action')


def widgets(parent):
    yield parent
    for child in parent.winfo_children(): yield from widgets(child)


def build(root, folder):
    root.title('Operations Server — Design preview (sample data)')
    root.geometry('1120x740'); root.minsize(980,640)
    image=ImageTk.PhotoImage(Image.open(Path(__file__).parent/'assets/approved-icons/server.png').resize((52,52)))
    sample=SampleClient()
    def hide(): dashboard.hidden(); root.withdraw()
    dashboard=ServerDashboard(root,address=sample.address,local_control='sample-only',
        session_path=Path(folder)/'sample-session.bin',image=image,
        open_page=lambda _:dashboard.status.set('Preview only — no live application was opened.'),
        open_log=lambda:dashboard.status.set('Preview only — no production log was opened.'),
        hide=hide,exit_server=lambda:dashboard.status.set('Preview only — no server process was stopped.'),
        addresses=[('This computer','http://127.0.0.1:8080'),('Computer name','http://SAMPLE-SERVER:8080'),('Staff network','http://192.168.2.2:8080')])
    dashboard.new_client=lambda:sample
    dashboard.server_status.set('●  Operations is running')
    return dashboard,sample


def run(preview=False):
    with tempfile.TemporaryDirectory() as folder:
        root=tk.Tk(); dashboard,sample=build(root,folder); errors=[]
        root.report_callback_exception=lambda kind,value,trace:errors.append(str(value))
        dashboard.activate()
        wait(root,lambda:dashboard.login_dialog is not None)
        assert not dashboard.client and dashboard.login_dialog.grab_current()==dashboard.login_dialog
        dashboard.username.set('Preview administrator'); dashboard.password.set('preview'); dashboard.login()
        wait(root,lambda:dashboard.client is sample and dashboard.login_dialog is None and not dashboard.busy)
        for dimensions in ('1120x740','980x640','1280x680'):
            root.geometry(dimensions); root.update()
            for page in dashboard.pages:
                dashboard.select_page(page); root.update()
                if page=='Backups':wait(root,lambda:not dashboard.busy)
                visible=[dashboard.sidebar,dashboard.heading,dashboard.sign_button,dashboard.footer,*widgets(dashboard.pages[page])]
                clipped=[]
                for widget in visible:
                    if not widget.winfo_ismapped():continue
                    x=widget.winfo_rootx()-root.winfo_rootx();y=widget.winfo_rooty()-root.winfo_rooty()
                    if x<0 or y<0 or x+widget.winfo_width()>root.winfo_width()+1 or y+widget.winfo_height()>root.winfo_height()+1:
                        clipped.append((str(widget),widget.winfo_class(),x,y,widget.winfo_width(),widget.winfo_height()))
                    if widget.master is not root and widget.master.winfo_ismapped():
                        parent=widget.master
                        px=widget.winfo_rootx()-parent.winfo_rootx();py=widget.winfo_rooty()-parent.winfo_rooty()
                        if px<0 or py<0 or px+widget.winfo_width()>parent.winfo_width()+1 or py+widget.winfo_height()>parent.winfo_height()+1:
                            clipped.append(('outside parent',str(widget),px,py,widget.winfo_width(),widget.winfo_height()))
                assert not clipped,(dimensions,page,clipped)
                assert not any('Scrollbar' in widget.winfo_class() for widget in widgets(root))
        dashboard.render_connections(sample.request('admin/update-connections',activity=False));root.update()
        assert len(dashboard.connection_list.get_children())<=dashboard.connection_page_size
        first=dashboard.connection_list.item(dashboard.connection_list.get_children()[0])['values'][0]
        dashboard.turn_connections(1)
        second=dashboard.connection_list.item(dashboard.connection_list.get_children()[0])['values'][0]
        assert first!=second
        dashboard.select_page('Updates');dashboard.check();wait(root,lambda:not dashboard.busy)
        root.update();assert len(dashboard.notes.pages)>1
        dashboard.notes.turn(1);assert dashboard.notes.page==1
        assert dashboard.install.instate(['disabled'])
        dashboard.hidden();root.withdraw();root.deiconify();dashboard.activate();wait(root,lambda:not dashboard.busy)
        assert dashboard.client is sample and dashboard.login_dialog is None
        dashboard.timeout.set('90');dashboard.save_timeout();wait(root,lambda:not dashboard.busy)
        assert dashboard.session_info['timeout_minutes']==90
        dashboard.timeout.set('45');dashboard.refresh_session();wait(root,lambda:not dashboard.busy)
        assert dashboard.timeout.get()=='45', 'Background status must not replace an edited timeout'
        dashboard.last_input=time.time()-5401;dashboard.tick()
        assert dashboard.client is None and dashboard.login_dialog is not None
        assert dashboard.server_status.get()=='●  Operations is running'
        assert not dashboard.connection_list.get_children()
        # A late response from before sign-out must not restore the signed-in UI.
        dashboard.results.put((dashboard.generation-1,True,None,lambda _:errors.append('stale result applied')))
        root.update();assert not errors,errors
        dashboard.username.set('Preview administrator');dashboard.password.set('preview');dashboard.login()
        wait(root,lambda:dashboard.client is sample and not dashboard.busy)
        dashboard.select_page('Overview');dashboard.refresh();wait(root,lambda:not dashboard.busy)
        dashboard.render_connections(sample.request('admin/update-connections',activity=False))
        root.geometry('1120x740');root.update()
        print('Dashboard: login, remembered session, expiry, pagination, timeout settings and 3 window sizes passed.',flush=True)
        if preview:
            sample.minutes=60;sample.revision+=1
            dashboard.apply_session(sample.request('admin/controller-session',activity=False))
            dashboard.status.set('DESIGN PREVIEW · Sample data only · Published version 0.68.0 is unchanged.')
            root.mainloop()
        else:
            for timer in root.tk.call('after','info'):root.after_cancel(timer)
            root.destroy()


def check_real_server():
    import os
    import server
    from remote.client import Client
    from test_update_coordination import CoordinatorFixture
    with patch.dict(os.environ,{'DISPATCH_CONTROL_TOKEN':'isolated-ui-controller'}):
        fixture=CoordinatorFixture()
        try:
            root=tk.Tk();dashboard,_=build(root,fixture.tmp.name);errors=[]
            root.report_callback_exception=lambda kind,value,trace:errors.append(str(value))
            dashboard.new_client=lambda:Client(f'http://127.0.0.1:{fixture.port}',local_control='isolated-ui-controller',session_path=Path(fixture.tmp.name)/'native-session.bin')
            dashboard.username.set('Admin');dashboard.password.set('testpassword');dashboard.login()
            wait(root,lambda:dashboard.client is not None and not dashboard.busy)
            dashboard.select_page('Backups');wait(root,lambda:not dashboard.busy)
            assert 'not configured' in dashboard.backup_summary.get(),dashboard.status.get()
            dashboard.refresh_flow();wait(root,lambda:not dashboard.busy)
            assert dashboard.session_info['timeout_minutes']==60
            dashboard.hidden();root.withdraw();root.deiconify();dashboard.activate();wait(root,lambda:not dashboard.busy)
            assert dashboard.login_dialog is None
            dashboard.disconnect();root.update()
            assert fixture.call('admin/status')[0]==200 and not fixture.done.is_set()
            assert not server.RESTART and not server.STOPPING
            dashboard.close_login()
            for timer in root.tk.call('after','info'):root.after_cancel(timer)
            root.destroy();assert not errors,errors
            print('Real isolated server: native login, protected session, backups page, tray return and sign-out passed.',flush=True)
        finally:fixture.close()


if __name__=='__main__':
    run('--preview' in sys.argv)
    if '--preview' not in sys.argv:check_real_server()
