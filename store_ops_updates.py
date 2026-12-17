"""Current-device STORE OPS and DESK updates with server compatibility and work guards."""
import json
import os
import sys
from pathlib import Path
from urllib.request import Request, urlopen
from desktop_update_security import update_ssl_context, update_error_message
from pos_updater import version
MINIMUM_SERVER='0.71.0'

def server_version(bridge):
    request=Request(bridge._address.rstrip('/')+'/api/session',headers={'Accept':'application/json','User-Agent':'CoastYouth-STORE-OPS'})
    with urlopen(request,timeout=10,context=update_ssl_context()) as response:
        raw=response.read(100001)
    if len(raw)>100000:raise ValueError('Unable to verify the Operations server version.')
    data=json.loads(raw)
    if data.get('application')!='thrift-mart-dispatch':raise ValueError('Connect to the Operations server before updating.')
    version(data['version'])
    return data['version']

def ready(bridge):
    return bridge._trusted() and not bridge._exiting and bridge._window.evaluate_js('window.opsUpdateSessionReady?.() === true') is True

def compatible(bridge,offer):
    current=server_version(bridge)
    return current,version(current)>=version(offer['minimum_server'])

def check_update(bridge,current,app='ops'):
    from desktop_startup import check_release
    if not bridge._manual_update_lock.acquire(False):return {'error':'An application update check or download is already in progress.'}
    try:
        bridge._manual_offer=None
        if not ready(bridge):raise ValueError('Sign in to the configured Operations server first.')
        offer=check_release(app,current)
        if not ready(bridge):raise ValueError('Your session changed. Sign in and check again.')
        if app=='pos':
            bridge._manual_offer=offer
            return dict(available=bool(offer),current=current,version=offer['version'] if offer else current)
        if not offer:
            server,allowed=compatible(bridge,{'minimum_server':MINIMUM_SERVER})
            return {'available':False,'current':current,'version':current,'server':server,'minimum_server':MINIMUM_SERVER,'blocked':not allowed}
        server,allowed=compatible(bridge,offer)
        if allowed:bridge._manual_offer=offer
        return {'available':True,'current':current,'version':offer['version'],'server':server,'minimum_server':offer['minimum_server'],'blocked':not allowed}
    except Exception as error:return {'error':update_error_message(error)}
    finally:bridge._manual_update_lock.release()

def restart_update(bridge,target,app='ops'):
    from desktop_startup import stage_installer,launch_installer
    if not bridge._manual_update_lock.acquire(False):return {'error':'An application update check or download is already in progress.'}
    connected=False;frozen=False;launched=False;helper=None
    try:
        connected=bridge._connection_lock.acquire(False)
        if not connected:raise ValueError('Wait for the current connection operation to finish.')
        if not ready(bridge):raise ValueError('Sign in to the configured Operations server first.')
        offer=bridge._manual_offer
        if not offer or offer['app']!=app or target!=offer['version']:raise ValueError('Check for an update again.')
        if not getattr(sys,'frozen',False):raise ValueError('Updating requires the installed Windows application.')
        if app=='ops' and not compatible(bridge,offer)[1]:raise ValueError('Ask an administrator to update the Operations server first.')
        bridge._manual_installing=True
        frozen=bridge._window.evaluate_js('window.opsUpdateFreeze?.() === true') is True
        if not frozen:raise ValueError('Save or finish your current work before updating the app.')
        settings=Path(os.environ.get('APPDATA',str(Path.home())))/'CoastYouthRetailStoreOps'/'settings.json'
        if app=='pos':settings=bridge._store.path
        path,digest=stage_installer(offer,settings)
        if not ready(bridge) or (app=='ops' and not compatible(bridge,offer)[1]) or bridge._window.evaluate_js('window.opsUpdateCanRestart?.() === true') is not True:
            raise ValueError('The app cannot restart safely. Save your work and check again.')
        helper=launch_installer(offer,settings,path,digest)
        bridge._exiting=True;bridge._window.destroy();launched=True
        return {'ok':True}
    except Exception as error:
        if helper is not None:
            try:helper.terminate()
            except Exception:pass
        bridge._exiting=False
        return {'error':update_error_message(error)}
    finally:
        if not launched:
            bridge._manual_installing=False
            if frozen:
                try:bridge._window.evaluate_js('window.opsUpdateUnfreeze?.()')
                except Exception:pass
        if connected:bridge._connection_lock.release()
        bridge._manual_update_lock.release()
