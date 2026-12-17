"""STORE OPS desktop: the complete existing web app, no local business database."""
import json
import os
import threading
from pathlib import Path
from urllib.parse import urlsplit

TITLE = "CoastYouth Retail STORE OPS"
VERSION = "1.12.0"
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
    def _loaded(self):
        if not self._trusted():return
        from desktop_exit import OPS_EXIT_SCRIPT, RECOVERY_EXIT_SCRIPT
        self._window.run_js(OPS_EXIT_SCRIPT + RECOVERY_EXIT_SCRIPT)
    def closing(self):
        if self.exiting: return True
        if self._manual_installing:return False
        if not self.checking:
            self.checking = True
            threading.Thread(target=self._prompt_exit, daemon=True).start()
        return False
    def _prompt_exit(self):
        try:self._window.run_js('window.showStoreOpsExit && window.showStoreOpsExit()')
        except Exception:pass
        finally:self.checking=False
    def ops_request_exit(self):
        locked=self._connection_lock.acquire(False)
        try:
            if not locked or self._manual_installing:
                return {'error':'Wait for the connection check or update to finish before exiting.'}
            if not self._trusted():return {'error':'Return to the configured STORE OPS application before exiting.'}
            busy = self._window.evaluate_js('typeof hasUnfinishedWork === "function" ? hasUnfinishedWork() : null')
            if busy is not False:
                return {'error':'Save or discard your unfinished work before closing STORE OPS.'}
            self.exiting = True
            self._window.destroy()
            return {'ok':True}
        except Exception:
            # Never interpret an unsuccessful work-state check as permission to close.
            self.exiting=False
            return {'error':'Unable to check unfinished work. Keep working, then try exiting again.'}
        finally:
            if locked:self._connection_lock.release()

def ops_window(address, hidden=False):
    guard = CloseGuard(None,server_url(address))
    window = desktop_window(TITLE, server_url(address) + "/", js_api=guard, hidden=hidden, fullscreen=True)
    guard._window=window
    window.events.closing += guard.closing
    window.events.loaded += guard._loaded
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


class OrderDisplay:
    def __init__(self,address):
        self._address=server_url(address)
        self._connection_lock=threading.Lock()
        self._manual_update_lock=threading.Lock()
        self._manual_installing=self._exiting=False
        self._manual_offer=None

    def _trusted(self):
        return self._window.get_current_url()==self._address+'/print-order-manager'

    def orders_check_update(self):
        from store_ops_updates import check_update
        return check_update(self,VERSION)

    def orders_restart_update(self,target):
        from store_ops_updates import restart_update
        return restart_update(self,target)


    def exit_manager(self):
        if not self._manual_installing:
            self._exiting=True
            self._window.destroy()


def order_window(address, hidden=False):
    import sys
    bridge = OrderDisplay(address)
    window = desktop_window("Print Shop Order Manager", server_url(address) + "/print-order-manager",
                            js_api=bridge, hidden=hidden, fullscreen=True)
    bridge._window = window

    def set_icon():
        if sys.platform == 'win32':
            from System.Drawing import Icon
            folder = Path(sys.executable).parent if getattr(sys, 'frozen', False) else Path(__file__).parent / 'assets'
            icon = folder / 'print-order-manager.ico'
            if icon.exists():
                window.native.Icon = Icon(str(icon))

    window.events.before_show += set_icon
    return window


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
        window = desktop_window(TITLE, html="<html><body>STORE OPS</body></html>", hidden=True, fullscreen=True)
        def check():
            try:
                if not window.events.loaded.wait(20): raise RuntimeError("STORE OPS did not load")
                assert window.evaluate_js("1+1") == 2
                assert window._desktop_layout.ready and window.fullscreen and window.frameless and not window.resizable
            except Exception as exc: errors.append(str(exc))
            finally: window.destroy()
        webview.start(check, gui="edgechromium", private_mode=True)
        raise SystemExit(1 if errors else 0)
    from desktop_startup import claim_instance
    orders = "--print-orders" in sys.argv
    if not claim_instance("print-orders" if orders else "ops"):return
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
    if orders:
        order_window(address)
    else:
        ops_window(address)
    webview.settings["ALLOW_DOWNLOADS"] = True
    webview.settings["OPEN_DEVTOOLS_IN_DEBUG"] = False
    if orders:
        # The WebView profile and session cookie belong only to this launch.
        import tempfile
        with tempfile.TemporaryDirectory(prefix="CoastYouthOrders-", ignore_cleanup_errors=True) as profile:
            webview.start(gui="edgechromium", debug=False, private_mode=True, storage_path=profile)
    else:
        webview.start(gui="edgechromium", debug=False, private_mode=False, storage_path=str(directory / "webview"))

if __name__ == "__main__": main()
