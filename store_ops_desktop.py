"""STORE OPS desktop: the complete existing web app, no local business database."""
import json
import os
import threading
from pathlib import Path
from urllib.parse import urlsplit

TITLE = "CoastYouth Retail STORE OPS"
VERSION = "1.10.0"
DEFAULT_SERVER = "https://operations.coastyfc.com"

from desktop_connection import server_url, connect_before_open
from desktop_window import desktop_window

class CloseGuard:
    def __init__(self, window, address=None):
        self.exiting, self.checking = False, False
        self._window=window;self._address=address
        self._manual_update_lock=threading.Lock();self._manual_offer=None;self._manual_installing=False
        self._connection_lock=threading.RLock()
    @property
    def _exiting(self): return self.exiting
    @_exiting.setter
    def _exiting(self, value): self.exiting=value
    def _trusted(self):
        if not self._window or not self._address:return False
        current=urlsplit(self._window.get_current_url());expected=urlsplit(self._address)
        return (current.scheme,current.netloc)==(expected.scheme,expected.netloc) and current.path=='/'
    def terminal_info(self):
        if not self._trusted():return {'error':'Open the configured STORE OPS server.'}
        from pos_kiosk import KioskStore
        from computer_identity import computer_info
        from pos_updater import PosUpdater
        if not hasattr(self,'_store'):
            self._store=KioskStore(Path(os.environ.get('APPDATA',str(Path.home())))/'CoastYouthRetailStoreOps'/'settings.json')
            self._updates=PosUpdater(self,app='ops',current=VERSION)
        return {'computer':computer_info(self._address),'device':self._store.data['device'],'version':VERSION,'app':'ops'}
    def desktop_update_status(self):
        # STORE OPS owns its login/update dialog, including server compatibility.
        return {'available':False,'current':VERSION}
    def ops_check_update(self):
        from store_ops_updates import check_update
        return check_update(self,VERSION)
    def ops_restart_update(self,version):
        from store_ops_updates import restart_update
        return restart_update(self,version)
    def connection_preferences(self,value=None):
        from connection_preferences import bridge_preferences
        return bridge_preferences(self,'ops',value)
    def desktop_reconnect(self,address,exit_code=''):
        from desktop_connection import reconnect_desktop
        if not hasattr(self,'_connection_lock'): self._connection_lock=threading.RLock()
        with self._connection_lock:return reconnect_desktop(self,'ops',address)
    def ops_update_status(self, ident=None):
        if self.terminal_info().get('error'):return {'error':'Open the configured server.'}
        return self._updates.observe(ident)
    def ops_install_update(self):
        if self.terminal_info().get('error'):return {'error':'Open the configured server.'}
        try:return self._updates.install()
        except Exception as exc:return {'error':str(exc)}
    def closing(self):
        if self.exiting: return True
        if self._manual_installing:return False
        if not self.checking:
            self.checking = True
            threading.Thread(target=self.check, daemon=True).start()
        return False
    def check(self):
        locked=self._connection_lock.acquire(False)
        try:
            if not locked or self._manual_installing:return
            busy = self._window.evaluate_js('typeof hasUnfinishedWork === "function" && hasUnfinishedWork()')
            if busy:
                self._window.evaluate_js('typeof toast === "function" ? toast("Save or discard your unfinished work before closing STORE OPS.") : alert("Save your work before closing STORE OPS.")')
                return
            self.exiting = True
            self._window.destroy()
        except Exception:
            # Never interpret an unsuccessful work-state check as permission to close.
            pass
        finally:
            if locked:self._connection_lock.release()
            self.checking = False

def ops_window(address, hidden=False):
    guard = CloseGuard(None,server_url(address))
    window = desktop_window(TITLE, server_url(address) + "/", js_api=guard, hidden=hidden)
    guard._window=window
    window.events.closing += guard.closing
    window._ops_guard = guard
    return window

def save_connection(directory, address):
    address = server_url(address)
    config = directory / 'connection.json'
    existing = json.loads(config.read_text(encoding='utf-8')) if config.exists() else {}
    if not isinstance(existing, dict):
        raise ValueError('Connection settings cannot be read. Contact your administrator.')
    existing['server'] = address
    directory.mkdir(parents=True, exist_ok=True)
    temp = directory / 'connection.tmp'
    with temp.open('w', encoding='utf-8') as out:
        json.dump(existing, out); out.flush(); os.fsync(out.fileno())
    os.replace(temp, config)
    return address


def configure(directory, address):
    return connect_before_open('ops', address, lambda candidate: save_connection(directory, candidate), configure=True)


def main():
    import sys
    import webview
    if "--apply-pos-update" in sys.argv:
        from pos_updater import apply_update
        apply_update(sys.argv[sys.argv.index("--apply-pos-update")+1]);return
    if "--smoke-test" in sys.argv:
        from desktop_update_security import update_ssl_context
        update_ssl_context()
        errors = []
        window = desktop_window(TITLE, html="<html><body>STORE OPS</body></html>", hidden=True)
        def check():
            try:
                if not window.events.loaded.wait(20): raise RuntimeError("STORE OPS did not load")
                assert window.evaluate_js("1+1") == 2
                assert window._desktop_layout.ready and window.maximized and not window.resizable
            except Exception as exc: errors.append(str(exc))
            finally: window.destroy()
        webview.start(check, gui="edgechromium", private_mode=True)
        raise SystemExit(1 if errors else 0)
    from desktop_startup import claim_instance
    if not claim_instance("ops"):return
    directory = Path(os.environ.get("APPDATA", str(Path.home()))) / "CoastYouthRetailStoreOps"
    # Check after successful login so the connected server can be checked first.
    config = directory / "connection.json"
    address = DEFAULT_SERVER
    try: address = server_url(json.loads(config.read_text(encoding="utf-8"))["server"])
    except (OSError, ValueError, KeyError): pass
    address = connect_before_open('ops', address, lambda candidate: save_connection(directory, candidate),
                                  configure=not config.exists() or '--configure' in sys.argv)
    if not address: return
    directory.mkdir(parents=True, exist_ok=True)
    ops_window(address)
    webview.settings["ALLOW_DOWNLOADS"] = True
    webview.settings["OPEN_DEVTOOLS_IN_DEBUG"] = False
    webview.start(gui="edgechromium", debug=False, private_mode=False, storage_path=str(directory / "webview"))

if __name__ == "__main__": main()
