import os
"""Run the real STORE OPS WebView2 window against synthetic server data only."""
import tempfile, time, traceback
from pathlib import Path
import webview
from store_ops_desktop import ops_window
from test_native_window_helpers import check_fullscreen_window
from test_update_coordination import CoordinatorFixture
from test_request_photos_ui import seed_photos
from unittest.mock import patch

def run():
    import faulthandler
    faulthandler.dump_traceback_later(240, exit=True)
    f = CoordinatorFixture(); tmp = tempfile.TemporaryDirectory(); errors = []
    seed_photos(f)
    os.environ['APPDATA']=tmp.name
    w = ops_window(f"http://127.0.0.1:{f.port}", hidden=True)
    def wait(js):
        for _ in range(200):
            try:
                if w.evaluate_js(js): return
            except Exception: pass
            time.sleep(.1)
        raise AssertionError("Timed out: " + js)
    def test():
        try:
            assert w.events.loaded.wait(90), 'WebView2 did not initialize within 90 seconds'
            wait('typeof hasUnfinishedWork === "function" && document.querySelector("#login")')
            check_fullscreen_window(w)
            wait("document.querySelector('#opsExitButton')")
            # The exit button must be usable before signing in.
            w.evaluate_js("document.querySelector('#opsExitButton').click()")
            wait("document.querySelector('#opsExitDialog').open")
            w.evaluate_js("document.querySelector('#opsExitCancel').click()")
            wait("!document.querySelector('#opsExitDialog').open")
            assert not w.evaluate_js('!!document.querySelector(".posNativeToolbar")')
            w.evaluate_js("document.querySelector('#login [name=name]').value='Admin';document.querySelector('#login [name=password]').value='testpassword';document.querySelector('#login').requestSubmit()")
            wait('typeof user !== "undefined" && user && user.admin')
            assert w.evaluate_js('!!document.querySelector("#work") || !!document.querySelector("#paging")')
            wait("document.querySelector('#nativeTerminalForm')")
            w.evaluate_js("document.querySelector('#nativeTerminalForm').requestSubmit()")
            wait("document.querySelector('#nativeTerminalStatus').textContent.includes('Registered') && !document.querySelector('#nativeTerminalSetup').open")
            # Protected attachments must use this WebView's cookies, never the default browser.
            with patch('webbrowser.open') as external:
                w.evaluate_js("document.querySelector('#sectionChooser').close();storeSection('dispatch');document.querySelector('#requestsList').hidden=false")
                wait("document.querySelector('#requestsList .photoLink')")
                w.evaluate_js("document.querySelector('#requestsList .photoLink').click()")
                wait("document.querySelector('#photoPreviewDialog').open && document.querySelector('#largePhoto').naturalWidth===240")
                assert w.get_current_url() == f'http://127.0.0.1:{f.port}/'
                assert not external.called
                w.evaluate_js("document.querySelector('#closePhotoPreview').click()")
                wait("!document.querySelector('#photoPreviewDialog').open && !document.querySelector('#largePhoto').getAttribute('src')")
            # Exercise the shared unsaved-work guard without creating business records.
            w.evaluate_js("let f=document.createElement('form');f.id='opsTestForm';f.innerHTML='<input name=test>';document.body.append(f);changedForms.set(f,'test')")
            w.destroy()
            wait("document.querySelector('#opsExitDialog').open")
            assert not w._ops_guard.exiting
            w.evaluate_js("document.querySelector('#opsExitConfirm').click()")
            wait('document.querySelector("#opsExitError").textContent.includes("before closing STORE OPS")')
            assert not w._ops_guard.exiting
            w.evaluate_js("document.querySelector('#opsExitCancel').click()")
            w.evaluate_js("document.querySelector('#opsTestForm').remove();changedForms.clear()")
            wait('!hasUnfinishedWork()')
            # Disconnection cannot hide the only way to close the native app.
            w.evaluate_js("window.ConnectionStatus.fail('Synthetic offline check')")
            wait("document.querySelector('#serverConnectionDialog [data-desktop-exit]')")
            w.evaluate_js("document.querySelector('#serverConnectionDialog [data-desktop-exit]').click()")
            wait("document.querySelector('#opsExitDialog').open")
            w.evaluate_js("document.querySelector('#opsExitConfirm').click()")
        except Exception:
            errors.append(traceback.format_exc());print(errors[-1],flush=True);w._ops_guard.exiting=True;w.destroy()
    try:
        webview.start(test, gui='edgechromium', debug=False, private_mode=True, storage_path=str(Path(tmp.name)/'webview'))
        if errors: raise AssertionError(errors[0])
        print('PASS STORE OPS entire display, no frame/minimize, in-app exit at login/offline, authenticated photo preview and unsaved-work protection')
    finally:
        f.close()
        for _ in range(30):
            try: tmp.cleanup(); break
            except PermissionError: time.sleep(.2)
if __name__ == '__main__': run()
