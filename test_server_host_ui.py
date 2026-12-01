"""Native host lifecycle with a fake server process; never starts/stops a live server."""
import ctypes
import os
import shutil
import tempfile
import tkinter as tk
from pathlib import Path
from unittest.mock import Mock, patch

import server_desktop as host
from test_server_dashboard_ui import SampleClient, wait


def run():
    with tempfile.TemporaryDirectory() as folder:
        base=Path(folder); assets=base/'assets';assets.mkdir()
        shutil.copyfile(Path(__file__).parent/'assets/approved-icons/server.png',assets/'dispatch.png')
        shutil.copyfile(Path(__file__).parent/'assets/office.ico',assets/'dispatch.ico')
        process=Mock();process.poll.return_value=None
        icon=Mock();icon.run.side_effect=lambda setup:setup(icon)
        def start(window):window.process=process
        with patch.object(host,'ASSETS',assets),patch.object(host,'ROOT',base),patch.object(host,'DATA',base/'data'),\
             patch.object(host,'OPEN_EVENT_NAME','TestCoastYouthServerWindow'+str(os.getpid())),\
             patch.object(host.pystray,'Icon',return_value=icon),patch.object(host.ServerWindow,'start',autospec=True,side_effect=start) as startup,\
             patch.object(host.ServerWindow,'stop') as stop,patch.object(host,'request',side_effect=AssertionError('No live network calls in host test')):
            root=tk.Tk();window=host.ServerWindow(root);sample=SampleClient();window.admin_panel.new_client=lambda:sample
            wait(root,lambda:window.tray_ready and window.admin_panel.login_dialog is not None)
            window.hide();root.update();assert root.state()=='withdrawn'
            # A second launch uses the named event to reopen this instance.
            ctypes.windll.kernel32.SetEvent(ctypes.c_void_p(window.open_event))
            wait(root,lambda:root.state()=='normal' and window.admin_panel.login_dialog is not None)
            dashboard=window.admin_panel;dashboard.username.set('Sample');dashboard.password.set('preview');dashboard.login()
            wait(root,lambda:dashboard.client is sample and not dashboard.busy)
            window.hide();window.show();wait(root,lambda:not dashboard.busy)
            assert dashboard.login_dialog is None
            dashboard.disconnect();root.update()
            window.ask_exit();root.update() # A locked panel requires sign-in, not server shutdown.
            stop.assert_not_called();startup.assert_called_once();process.terminate.assert_not_called();process.kill.assert_not_called();process.wait.assert_not_called()
            assert not window.stopping and process.poll() is None
            for timer in root.tk.call('after','info'):root.after_cancel(timer)
            dashboard.close_login();window.finish()
    print('Server host: launch popup, second-launch restore, tray return, sign-out and guarded Exit preserve the server process.')


if __name__=='__main__':run()
