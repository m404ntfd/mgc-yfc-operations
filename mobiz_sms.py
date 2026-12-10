"""Mobiz direct SMS adapter. Contract: mobz.ly/external-api/client-specs.

Only fixed vendor HTTPS endpoints are used. Checking credentials requests an
OAuth token, never sends an SMS or subscribes/imports a customer.
"""
import urllib.error
import urllib.request
from cryptography.fernet import Fernet, InvalidToken

MOBIZ_AUTH_URL = 'https://auth.mobiz.co/oauth/token'
MOBIZ_SEND_URL = 'https://mobz.ly/external-api/v1/direct-message'
MOBIZ_TOKEN_CACHE = {}
MOBIZ_TOKEN_LOCK = threading.Lock()
MOBIZ_FAILURES = {
    'credentials': 'Mobiz credentials were not accepted. An administrator should check the connection in OFFICE.',
    'auth_network': 'Mobiz authorization could not be reached. No text was submitted. Check the server internet connection.',
    'connection_changed': 'The Mobiz connection changed before sending. Review the connection before sending again.',
    'credits': 'Mobiz did not accept this text because the account has insufficient credits.',
    'permission': 'Mobiz did not authorize sending. Check the account API permissions.',
    'invalid': 'Mobiz rejected the recipient or message. Check the phone number, messaging eligibility and message in Mobiz before resending.',
    'rate_limit': 'Mobiz declined this request because its rate limit was reached. Review before resending.',
}


def mobiz_init(c):
    c.execute('''CREATE TABLE IF NOT EXISTS dispatch_mobiz_connection(
        id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL,
        credentials BLOB NOT NULL, verified_at REAL NOT NULL)''')


def mobiz_cipher(c, create=False):
    path = DATA / 'dispatch-sms-encryption.key'
    if not path.exists():
        row = c.execute('SELECT credentials FROM dispatch_mobiz_connection WHERE id=1').fetchone()
        if not create or (row and row['credentials']):
            raise Problem('The dispatch texting key is missing. Restore the matching key from the server backup.', 503)
        try:
            with path.open('xb') as stream:
                stream.write(Fernet.generate_key())
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
        except FileExistsError:
            pass
    try:
        return Fernet(path.read_bytes())
    except (ValueError, OSError):
        raise Problem('The dispatch texting key could not be opened. Restore the matching key from the server backup.', 503)


def mobiz_credentials(c):
    row = c.execute('SELECT * FROM dispatch_mobiz_connection WHERE id=1').fetchone()
    if not row or not row['credentials']:
        return None
    try:
        value = json.loads(mobiz_cipher(c).decrypt(row['credentials']))
        return dict(value, revision=row['revision'], verified_at=row['verified_at'])
    except (InvalidToken, ValueError, TypeError):
        raise Problem('Mobiz credentials could not be opened with this server key. Restore the matching backup key.', 503)


def mobiz_public(c):
    row = c.execute('SELECT revision,verified_at,length(credentials) AS size FROM dispatch_mobiz_connection WHERE id=1').fetchone()
    status = dict(revision=row['revision'] if row else 0, configured=bool(row and row['size']),
                  verified_at=row['verified_at'] if row else 0, ready=False,
                  message='Mobiz is not connected. Save and check your API credentials below. No text will be sent by this check.')
    if status['configured']:
        try:
            credentials = mobiz_credentials(c)
            status.update(ready=bool(credentials and status['verified_at']),
                          message='Mobiz credentials verified. No test text has been sent. Automatic messages can be enabled after setup is reviewed.')
        except Problem as error:
            status['message'] = error.message
    return status


class MobizNoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward an Authorization header or client secret to a redirect.
        return None


def mobiz_http(url, payload, token=None):
    if url not in (MOBIZ_AUTH_URL, MOBIZ_SEND_URL):
        raise ValueError('Unexpected Mobiz endpoint')
    headers = {'Content-Type': 'application/json', 'Accept': 'application/json', 'User-Agent': 'CoastYouth-Dispatch-SMS'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    request = urllib.request.Request(url, data=json.dumps(payload).encode('utf-8'), headers=headers, method='POST')
    opener = urllib.request.build_opener(MobizNoRedirect())
    try:
        with opener.open(request, timeout=10) as response:
            raw = response.read(65537)
            if len(raw) > 65536:
                raise ValueError('Oversized Mobiz response')
            try:
                body = json.loads(raw)
            except ValueError:
                body = None
            return response.status, body
    except urllib.error.HTTPError as error:
        # Provider errors can contain credentials or recipient data. Do not echo
        # raw responses, exception strings, headers or token values to the UI/log.
        code = error.code
        error.close()
        return code, None


class MobizNotSent(Exception):
    def __init__(self, reason):
        self.reason = reason


def mobiz_access_token(credentials, fresh=False):
    key = hashlib.sha256((str(DB.resolve()) + '\0' + credentials['client_id'] + '\0' + credentials['client_secret']).encode()).hexdigest()
    with MOBIZ_TOKEN_LOCK:
        cached = MOBIZ_TOKEN_CACHE.get(key)
        if not fresh and cached and cached['until'] > time.time() + 60:
            return cached['token']
        try:
            status, body = mobiz_http(MOBIZ_AUTH_URL, dict(client_id=credentials['client_id'], client_secret=credentials['client_secret'],
                                                       audience='api-mobiz-smart', grant_type='client_credentials'))
        except Exception:
            raise MobizNotSent('auth_network') from None
        if status != 200 or not isinstance(body, dict):
            raise MobizNotSent('credentials' if status in (400,401,403) else 'auth_network')
        token = body.get('access_token');expires = body.get('expires_in')
        if not isinstance(token,str) or not token or len(token)>16000 or any(ch.isspace() for ch in token) or str(body.get('token_type','')).lower()!='bearer' or type(expires) not in (int,float) or not 0 < expires <= 366*86400:
            raise MobizNotSent('credentials')
        # Tokens stay in memory only and are generated/renewed as documented.
        MOBIZ_TOKEN_CACHE.clear()
        MOBIZ_TOKEN_CACHE[key] = dict(token=token, until=time.time()+expires)
        return token


class MobizSender:
    def __init__(self, credentials):
        self.credentials = credentials

    def send(self, entry):
        try:
            token = mobiz_access_token(self.credentials)
        except MobizNotSent as error:
            return dict(accepted=False, reason=error.reason)
        with LOCK, connect() as c:
            row = c.execute('SELECT revision,verified_at,length(credentials) AS size FROM dispatch_mobiz_connection WHERE id=1').fetchone()
            if not row or row['revision'] != self.credentials['revision'] or not row['verified_at'] or not row['size']:
                return dict(accepted=False, reason='connection_changed')
        status, body = mobiz_http(MOBIZ_SEND_URL, {'data': {'type': 'directMessages', 'attributes': {'phone': entry['phone'], 'message': entry['message']}}}, token)
        if status == 202:
            # Mobiz documents acceptance but no message ID on this response.
            # Keep our own outbox ID; do not invent a provider tracking number.
            return dict(accepted=True, reference='')
        reason = {400:'invalid',401:'credentials',403:'permission',404:'permission',412:'credits',422:'invalid',429:'rate_limit'}.get(status)
        if reason:
            if status == 401:
                with MOBIZ_TOKEN_LOCK:
                    MOBIZ_TOKEN_CACHE.clear()
            return dict(accepted=False, reason=reason)
        # A 5xx or unexpected response may follow a successful submission.
        # There is no documented idempotency key for direct SMS: never replay.
        return dict(accepted=None)


def mobiz_service(c):
    try:
        credentials = mobiz_credentials(c)
    except Problem:
        return None
    return MobizSender(credentials) if credentials and credentials['verified_at'] else None


def mobiz_require_admin(handler):
    u = handler.user()
    if not u['admin']:
        raise Problem('Administrator access is required to connect the Mobiz account.', 403)
    local = handler.client_address[0] in ('127.0.0.1','::1') and not any(handler.headers.get(h) for h in ('X-Forwarded-For','X-Forwarded-Proto','CF-Connecting-IP'))
    if handler.external_scheme() != 'https' and not local:
        raise Problem('Open OFFICE through https://operations.coastyfc.com or directly on the server computer to enter Mobiz credentials securely.', 403)
    if RESTART or STOPPING or MAINTENANCE_APPLYING:
        raise Problem('Wait for the server update to finish before changing the connection.', 503)
    flow_guard(handler)
    return u


def mobiz_connection_post(handler, data):
    with LOCK, connect() as c:
        u = mobiz_require_admin(handler)
        current = mobiz_public(c)
        revision = data.get('revision')
        if type(revision) is not int or revision != current['revision']:
            raise Problem('Mobiz connection settings changed. Refresh before continuing.', 409)
        action = data.get('action')
        if action == 'disconnect':
            c.execute("INSERT INTO dispatch_mobiz_connection VALUES(1,?,X'',0) ON CONFLICT(id) DO UPDATE SET revision=excluded.revision,credentials=excluded.credentials,verified_at=0", (revision+1,))
            mobiz_connection_reset(c,u)
            return handler.send(mobiz_public(c))
        if action == 'check':
            credentials = mobiz_credentials(c)
            if not credentials:
                raise Problem('Save Mobiz credentials first.')
        elif action == 'save-check':
            credentials = {name:str(data.get(name, '')).strip() for name in ('client_id','client_secret')}
            if any(not 8<=len(value)<=4096 or any(ch.isspace() for ch in value) for value in credentials.values()):
                raise Problem('Enter the Client ID and Client Secret generated by Mobiz.')
        else:
            raise Problem('Choose save and check, check, or disconnect.')
    # Authorization only; no SMS and no network call under the shared lock.
    try:
        mobiz_access_token(credentials, fresh=True)
    except MobizNotSent as error:
        raise Problem(MOBIZ_FAILURES[error.reason], 400 if error.reason=='credentials' else 503) from None
    with LOCK, connect() as c:
        u = mobiz_require_admin(handler)
        if mobiz_public(c)['revision'] != revision:
            raise Problem('Connection changed during the check. Refresh before saving.', 409)
        if action == 'save-check':
            packed = mobiz_cipher(c, create=True).encrypt(json.dumps(credentials).encode())
            c.execute('INSERT INTO dispatch_mobiz_connection VALUES(1,?,?,?) ON CONFLICT(id) DO UPDATE SET revision=excluded.revision,credentials=excluded.credentials,verified_at=excluded.verified_at',
                      (revision+1, packed, time.time()))
            mobiz_connection_reset(c,u)
        else:
            c.execute('UPDATE dispatch_mobiz_connection SET verified_at=? WHERE id=1', (time.time(),))
        dispatch_sms_audit(c,u['name'],'Mobiz credentials verified; no text sent','')
        return handler.send(mobiz_public(c))


def mobiz_connection_reset(c,u):
    settings = dispatch_sms_settings(c)
    revision = settings.pop('revision')
    settings.update(scheduled_enabled=False,on_way_enabled=False,completed_enabled=False,canceled_enabled=False)
    c.execute('INSERT INTO dispatch_sms_settings VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET revision=excluded.revision,body=excluded.body', (revision+1,json.dumps(settings)))
    c.execute("UPDATE dispatch_sms_messages SET status='failed',detail='Mobiz connection changed before sending. Review before sending again.',updated_at=? WHERE status='queued'", (time.time(),))
    dispatch_sms_audit(c,u['name'],'Mobiz connection changed; automatic texts turned off','')
