"""Transactional dispatch SMS outbox. No customer messages are sent by migrations.

The transport is intentionally unavailable until the organization's existing
marketing-text provider is connected. It must return an acceptance/reference,
never treat opening a phone's compose window as a successful send.
"""

DISPATCH_SMS_DEFAULTS = {
    'on_way_enabled': False, 'completed_enabled': False,
    'on_way_message': 'Hi {customer}, this is Thrift Mart. Our team is on the way for your scheduled {type}. Please let us know if anything has changed. Thank you!',
    'completed_message': 'Hi {customer}, thank you for choosing Thrift Mart! Your {type} is complete. Thank you for supporting the ministry of Youth for Christ.',
}
DISPATCH_SMS_ACTIVE = ('queued', 'sending', 'accepted', 'delivered', 'unknown')


def dispatch_sms_init(c):
    c.execute('''CREATE TABLE IF NOT EXISTS dispatch_sms_settings(
        id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL, body TEXT NOT NULL)''')
    c.execute('''CREATE TABLE IF NOT EXISTS dispatch_sms_messages(
        id TEXT PRIMARY KEY, job_id TEXT NOT NULL, event TEXT NOT NULL, mode TEXT NOT NULL,
        request_key TEXT NOT NULL UNIQUE, source_revision INTEGER NOT NULL,
        phone TEXT NOT NULL, message TEXT NOT NULL, status TEXT NOT NULL,
        created_at REAL NOT NULL, updated_at REAL NOT NULL, actor TEXT NOT NULL,
        provider_reference TEXT NOT NULL DEFAULT '', detail TEXT NOT NULL DEFAULT '')''')
    c.execute('CREATE INDEX IF NOT EXISTS dispatch_sms_job ON dispatch_sms_messages(job_id,event,created_at)')
    c.execute('CREATE INDEX IF NOT EXISTS dispatch_sms_queue ON dispatch_sms_messages(status,created_at)')


def dispatch_sms_service():
    # Replaced by the confirmed provider adapter; credentials stay on the server.
    return None


def dispatch_sms_settings(c):
    row = c.execute('SELECT * FROM dispatch_sms_settings WHERE id=1').fetchone()
    settings = dict(DISPATCH_SMS_DEFAULTS)
    if row:
        settings.update(json.loads(row['body']))
    return dict(settings, revision=row['revision'] if row else 0)


def dispatch_sms_config(c, u, data=None):
    if not has_permission(u, 'manage_dispatch_notifications'):
        raise Problem('Dispatch notification settings permission required.', 403)
    current = dispatch_sms_settings(c)
    if data is not None:
        if type(data.get('revision')) is not int or data['revision'] != current['revision']:
            raise Problem('Notification settings changed. Refresh before saving.', 409)
        settings = {}
        for event in ('on_way', 'completed'):
            enabled = data.get(event + '_enabled')
            if type(enabled) is not bool:
                raise Problem('Choose whether automatic messages are enabled.')
            message = data.get(event + '_message')
            if not isinstance(message, str) or not 1 <= len(message.strip()) <= 1000:
                raise Problem('Enter a message between 1 and 1,000 characters.')
            message = message.strip()
            # Only explicit, supported placeholders; never evaluate template code.
            remaining = message.replace('{customer}', '').replace('{type}', '')
            if '{' in remaining or '}' in remaining:
                raise Problem('Use only {customer} and {type} as message placeholders.')
            if enabled and dispatch_sms_service() is None:
                raise Problem('Connect the texting service before turning on automatic texts. You can save the message wording now.')
            settings[event + '_enabled'] = enabled
            settings[event + '_message'] = message
        c.execute('INSERT INTO dispatch_sms_settings VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET revision=excluded.revision,body=excluded.body',
                  (current['revision'] + 1, json.dumps(settings)))
        dispatch_sms_audit(c, u['name'], 'Dispatch text settings saved', '')
        current = dispatch_sms_settings(c)
    return dict(settings=current, service_ready=dispatch_sms_service() is not None,
                service_message='Texting service connected.' if dispatch_sms_service() is not None else 'Texting service not connected. Message wording can be saved; automatic sending stays off.')


def dispatch_sms_audit(c, actor, action, job_id):
    c.execute('INSERT INTO audit VALUES(?,?,?,?)',
              (dt.datetime.now().astimezone().isoformat(timespec='seconds'), actor, action, job_id))


def dispatch_sms_phone(raw):
    value = re.sub(r'[\s().-]', '', str(raw or ''))
    if re.fullmatch(r'[2-9][0-9]{9}', value):
        value = '+1' + value
    elif re.fullmatch(r'1[2-9][0-9]{9}', value):
        value = '+' + value
    return value if re.fullmatch(r'\+[1-9][0-9]{7,14}', value) else ''


def dispatch_sms_text(settings, event, job):
    return settings[event + '_message'].replace('{customer}', str(job.get('customer', ''))[:120]).replace('{type}', str(job.get('type', '')).lower())


def dispatch_sms_history(c, job_id, event='on_way'):
    return [dict(row) for row in c.execute('SELECT * FROM dispatch_sms_messages WHERE job_id=? AND event=? ORDER BY created_at DESC,id DESC', (job_id, event))]


def dispatch_sms_summaries(c):
    result = {}
    for row in c.execute('SELECT job_id,event,status,detail,updated_at FROM dispatch_sms_messages WHERE rowid IN (SELECT MAX(rowid) FROM dispatch_sms_messages GROUP BY job_id,event)'):
        result.setdefault(row['job_id'], {})[row['event']] = dict(row)
    return result


def dispatch_sms_snapshot(c, u, job_id):
    if not has_permission(u, 'text_contacts') or not has_permission(u, 'view_schedule'):
        raise Problem('Schedule and customer texting permissions required.', 403)
    row = c.execute('SELECT * FROM jobs WHERE id=?', (job_id,)).fetchone()
    if not row:
        raise Problem('Appointment not found. Refresh the schedule.', 404)
    job = json.loads(row['body'])
    if job.get('request') and not (u.get('see_requests') or has_permission(u, 'review_requests')):
        raise Problem('Request access required.', 403)
    settings = dispatch_sms_settings(c)
    history = dispatch_sms_history(c, job_id)
    relevant = [x for x in history if x['status'] in DISPATCH_SMS_ACTIVE]
    pending = any(x['status'] in ('queued', 'sending') for x in relevant)
    latest = relevant[0] if relevant else None
    # A receipt of provider acceptance is not a delivery confirmation.
    return dict(job_id=job_id, revision=row['revision'], customer=job['customer'],
                phone=job.get('phone', ''), message=dispatch_sms_text(settings, 'on_way', job),
                service_ready=dispatch_sms_service() is not None,
                automatic_enabled=settings['on_way_enabled'], pending=pending,
                confirmation_required=bool(latest and not pending),
                confirm_id=latest['id'] if latest else '', latest=latest,
                history=history[:10])


def dispatch_sms_enqueue(c, u, job_id, revision, job, event, mode, request_key):
    settings = dispatch_sms_settings(c)
    phone = dispatch_sms_phone(job.get('phone'))
    status, detail = 'queued', ''
    if not phone:
        status, detail = 'failed', 'No valid customer phone number. Update the appointment before sending a text.'
    elif dispatch_sms_service() is None:
        status, detail = 'failed', 'Texting service is not connected. No message was sent.'
    now = time.time()
    ident = secrets.token_hex(16)
    c.execute('INSERT INTO dispatch_sms_messages(id,job_id,event,mode,request_key,source_revision,phone,message,status,created_at,updated_at,actor,detail) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
              (ident, job_id, event, mode, request_key, revision, phone,
               dispatch_sms_text(settings, event, job), status, now, now, u['name'], detail))
    dispatch_sms_audit(c, u['name'], 'Dispatch '+event.replace('_', ' ')+' text '+status+' ('+mode+')', job_id)
    return dict(c.execute('SELECT * FROM dispatch_sms_messages WHERE id=?', (ident,)).fetchone())


def dispatch_sms_transition(c, u, job_id, revision, previous, job):
    event = {'In Route / In Progress': 'on_way', 'Completed': 'completed'}.get(job.get('status'))
    if not event or previous == job.get('status') or job.get('request'):
        return
    if not dispatch_sms_settings(c)[event + '_enabled']:
        return
    # One automatic message per milestone. Repeated saves/status toggles and
    # concurrent staff updates cannot duplicate it. A manual on-way text counts.
    key = 'auto:' + job_id + ':' + event
    if c.execute('SELECT 1 FROM dispatch_sms_messages WHERE request_key=?', (key,)).fetchone():
        return
    if any(x['status'] in DISPATCH_SMS_ACTIVE for x in dispatch_sms_history(c, job_id, event)):
        return
    dispatch_sms_enqueue(c, u, job_id, revision, job, event, 'automatic', key)


def dispatch_sms_manual(c, u, data):
    job_id = str(data.get('job_id', ''))
    snapshot = dispatch_sms_snapshot(c, u, job_id)
    key = data.get('request_id')
    if not isinstance(key, str) or not re.fullmatch(r'[a-zA-Z0-9-]{16,80}', key):
        raise Problem('Reopen the text message and try again.')
    key = 'manual:' + key
    old = c.execute('SELECT * FROM dispatch_sms_messages WHERE request_key=?', (key,)).fetchone()
    if old:
        if old['job_id'] != job_id or old['actor'] != u['name']:
            raise Problem('This send request was already used.', 409)
        return dict(message=dict(old), already_queued=True)
    if type(data.get('revision')) is not int or data['revision'] != snapshot['revision']:
        raise Problem('Appointment changed. Reopen the text to check the recipient.', 409)
    if snapshot['pending']:
        raise Problem('An on-our-way text is already waiting to be sent. Please wait; no second message was queued.', 409)
    if snapshot['confirmation_required'] and (data.get('resend') is not True or data.get('confirm_id') != snapshot['confirm_id']):
        raise Problem('A text has already been sent or may have been sent. Reopen Text: On Our Way and choose whether to resend.', 409)
    if not snapshot['service_ready']:
        raise Problem('Texting service is not connected. Use your phone to send the message instead.', 409)
    if not dispatch_sms_phone(snapshot['phone']):
        raise Problem('Enter a valid customer phone number on the appointment before texting.')
    job = json.loads(c.execute('SELECT body FROM jobs WHERE id=?', (job_id,)).fetchone()['body'])
    return dict(message=dispatch_sms_enqueue(c, u, job_id, snapshot['revision'], job, 'on_way', 'manual', key))


def dispatch_sms_process_one():
    with LOCK, connect() as c:
        row = c.execute("SELECT * FROM dispatch_sms_messages WHERE status='queued' ORDER BY created_at,id LIMIT 1").fetchone()
        if not row:
            return False
        entry = dict(row)
        job_row = c.execute('SELECT body FROM jobs WHERE id=?', (entry['job_id'],)).fetchone()
        job = json.loads(job_row['body']) if job_row else None
        desired = 'In Route / In Progress' if entry['event'] == 'on_way' else 'Completed'
        reason = ''
        if not job or job.get('status') == 'Canceled' or (entry['event'] == 'on_way' and job.get('status') == 'Completed'):
            reason = 'Appointment was removed, canceled or completed before this text was sent.'
        elif entry['mode'] == 'automatic' and job.get('status') != desired:
            reason = 'Appointment status changed before this automatic text was sent.'
        elif dispatch_sms_phone(job.get('phone')) != entry['phone']:
            reason = 'Customer phone number changed before sending. Check the appointment and send again.'
        elif entry['mode'] == 'automatic' and not dispatch_sms_settings(c)[entry['event'] + '_enabled']:
            reason = 'Automatic texts were turned off before sending.'
        elif time.time() - entry['created_at'] > 15 * 60:
            reason = 'This message expired after waiting 15 minutes. Check the appointment before sending again.'
        service = dispatch_sms_service()
        if reason or service is None:
            c.execute("UPDATE dispatch_sms_messages SET status='failed',detail=?,updated_at=? WHERE id=?",
                      (reason or 'Texting service is unavailable. No message was sent.', time.time(), entry['id']))
            dispatch_sms_audit(c, entry['actor'], 'Dispatch text not sent: '+(reason or 'service unavailable'), entry['job_id'])
            return True
        c.execute("UPDATE dispatch_sms_messages SET status='sending',updated_at=? WHERE id=?", (time.time(), entry['id']))
    # Network work must never hold the shared database or dispatch lock. An
    # ambiguous timeout is NOT retried automatically: it might duplicate a text.
    try:
        result = service.send(entry)
        if result.get('accepted') is True and result.get('reference'):
            status, reference, detail = 'accepted', str(result['reference'])[:160], 'Accepted by texting service; delivery is not yet confirmed.'
        elif result.get('accepted') is False:
            status, reference, detail = 'failed', '', 'Texting service rejected the message. Check the service before resending.'
        else:
            raise ValueError('Unknown provider response')
    except Exception:
        status, reference, detail = 'unknown', '', 'Sending could not be confirmed. The customer may have received this text; check before resending.'
    with LOCK, connect() as c:
        c.execute('UPDATE dispatch_sms_messages SET status=?,provider_reference=?,detail=?,updated_at=? WHERE id=?',
                  (status, reference, detail, time.time(), entry['id']))
        dispatch_sms_audit(c, entry['actor'], 'Dispatch text '+status, entry['job_id'])
    return True


def dispatch_sms_worker():
    # Only at server startup; never in a schema migration or a second UI client.
    with LOCK, connect() as c:
        c.execute("UPDATE dispatch_sms_messages SET status='unknown',detail='The server restarted during sending. Check before resending.',updated_at=? WHERE status='sending'", (time.time(),))
    while not STOPPING:
        try:
            if dispatch_sms_process_one():
                continue
        except Exception:
            pass  # Database failures leave the durable entry available for review.
        time.sleep(2)
