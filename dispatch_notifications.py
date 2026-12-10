"""Transactional dispatch SMS outbox. No customer messages are sent by migrations.

The transport stays unavailable until the organization's Mobiz credentials are
verified. Opening a phone's compose window never counts as a successful send.
"""

DISPATCH_SMS_DEFAULTS = {
    'scheduled_enabled': False, 'on_way_enabled': False, 'completed_enabled': False, 'canceled_enabled': False,
    'scheduled_message': 'Hi {customer}, your Thrift Mart {type} is confirmed for {date}, {time}–{end_time} at {address}. Thank you!',
    'on_way_message': 'Hi {customer}, this is Thrift Mart. Our team is on the way for your scheduled {type}. Please let us know if anything has changed. Thank you!',
    'completed_message': 'Hi {customer}, thank you for choosing Thrift Mart! Your {type} is complete. Thank you for supporting the ministry of Youth for Christ.',
    'canceled_customer_message': 'Hi {customer}, as you requested, your Thrift Mart {type} appointment has been canceled. Please call the store if you would like to schedule again.',
    'canceled_store_message': 'Hi {customer}, we are sorry, but Thrift Mart has canceled your {type} appointment. Please call the store to discuss another appointment. We apologize for the inconvenience.',
}
DISPATCH_CANCELLATION_REASONS = {'customer': 'Customer Requested Cancel', 'store': 'Canceled by Store'}
DISPATCH_SMS_ACTIVE = ('queued', 'sending', 'accepted', 'delivered', 'unknown')
DISPATCH_SMS_CONTACT_NOTE = 'To contact your driver, please call the store. Drivers cannot see replies to this text.'


def dispatch_sms_init(c):
    mobiz_init(c)
    survey_init(c)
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
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='dispatch_sms_first_canceled'").fetchone():
        c.execute('''CREATE TABLE dispatch_sms_first_canceled(
            job_id TEXT PRIMARY KEY, reason TEXT NOT NULL, actor TEXT NOT NULL, at REAL NOT NULL)''')
        # Old cancellations never trigger new texts or change their saved records.
        for row in c.execute('SELECT id,body FROM jobs').fetchall():
            if json.loads(row['body']).get('status') == 'Canceled':
                c.execute("INSERT INTO dispatch_sms_first_canceled VALUES(?,'legacy','',0)", (row['id'],))
    c.execute('''CREATE TABLE IF NOT EXISTS dispatch_sms_confirmation_context(
        message_id TEXT PRIMARY KEY, start TEXT NOT NULL, end TEXT NOT NULL)''')
    # Keep the original context table compatible with older server versions.
    c.execute('''CREATE TABLE IF NOT EXISTS dispatch_sms_confirmation_addresses(
        message_id TEXT PRIMARY KEY, address TEXT NOT NULL)''')
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='dispatch_sms_first_scheduled'").fetchone():
        c.execute('''CREATE TABLE dispatch_sms_first_scheduled(
            job_id TEXT PRIMARY KEY, at REAL NOT NULL)''')
        # Existing appointments must never receive a retroactive confirmation
        # after an upgrade or a later status toggle. Leave their records intact.
        for row in c.execute('SELECT id,body FROM jobs').fetchall():
            job = json.loads(row['body'])
            if not job.get('request') and job.get('status') != 'Requested':
                c.execute('INSERT INTO dispatch_sms_first_scheduled VALUES(?,0)', (row['id'],))
    c.execute('''CREATE TABLE IF NOT EXISTS dispatch_sms_presets(
        id TEXT PRIMARY KEY, revision INTEGER NOT NULL, name TEXT NOT NULL,
        message TEXT NOT NULL, deleted INTEGER NOT NULL DEFAULT 0)''')


def dispatch_sms_service(c):
    return mobiz_service(c)


def dispatch_sms_settings(c):
    row = c.execute('SELECT * FROM dispatch_sms_settings WHERE id=1').fetchone()
    settings = dict(DISPATCH_SMS_DEFAULTS)
    if row:
        saved = json.loads(row['body'])
        settings.update(saved)
        # Join the store's existing automatic-text workflow on upgrade. A new
        # installation stays off; an explicit OFFICE choice is always retained.
        if 'canceled_enabled' not in saved:
            settings['canceled_enabled'] = any(saved.get(event+'_enabled') is True for event in ('scheduled','on_way','completed'))
    return dict(settings, revision=row['revision'] if row else 0)


def dispatch_sms_config(c, u, data=None):
    if not has_permission(u, 'manage_dispatch_notifications'):
        raise Problem('Dispatch notification settings permission required.', 403)
    current = dispatch_sms_settings(c)
    if data is not None:
        if type(data.get('revision')) is not int or data['revision'] != current['revision']:
            raise Problem('Notification settings changed. Refresh before saving.', 409)
        settings = {}
        for event in ('scheduled', 'on_way', 'completed', 'canceled_customer', 'canceled_store'):
            # Older OFFICE clients do not know about confirmation messages.
            enabled_key = 'canceled_enabled' if event.startswith('canceled_') else event+'_enabled'
            source = current if not any(k in data for k in (enabled_key,event+'_message')) else data
            enabled = source.get(enabled_key)
            if type(enabled) is not bool:
                raise Problem('Choose whether automatic messages are enabled.')
            message = source.get(event + '_message')
            if not isinstance(message, str) or not 1 <= len(message.strip()) <= 1000:
                raise Problem('Enter a message between 1 and 1,000 characters.')
            message = message.strip()
            # Only explicit, supported placeholders; never evaluate template code.
            remaining = message
            for token in ('customer', 'type', 'date', 'time', 'end_time', 'address'):
                remaining = remaining.replace('{'+token+'}', '')
            if '{' in remaining or '}' in remaining:
                raise Problem('Use only {customer}, {type}, {date}, {time}, {end_time} and {address} as message placeholders.')
            if enabled and dispatch_sms_service(c) is None:
                raise Problem('Connect the texting service before turning on automatic texts. You can save the message wording now.')
            settings[enabled_key] = enabled
            settings[event + '_message'] = message
        c.execute('INSERT INTO dispatch_sms_settings VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET revision=excluded.revision,body=excluded.body',
                  (current['revision'] + 1, json.dumps(settings)))
        dispatch_sms_audit(c, u['name'], 'Dispatch text settings saved', '')
        current = dispatch_sms_settings(c)
    return dict(settings=current, contact_note=DISPATCH_SMS_CONTACT_NOTE, service_ready=dispatch_sms_service(c) is not None, connection=mobiz_public(c),
                service_message='Texting service connected.' if dispatch_sms_service(c) is not None else 'Texting service not connected. Message wording can be saved; automatic sending stays off.')


def dispatch_sms_audit(c, actor, action, job_id):
    c.execute('INSERT INTO audit VALUES(?,?,?,?)',
              (dt.datetime.now().astimezone().isoformat(timespec='seconds'), actor, action, job_id))


def dispatch_sms_presets(c, u, data=None):
    if not has_permission(u, 'manage_dispatch_notifications'):
        raise Problem('Dispatch notification settings permission required.', 403)
    if data is not None:
        action, ident = data.get('action'), data.get('id', '')
        if action not in ('add', 'edit', 'delete'):
            raise Problem('Choose Add, Edit or Delete.')
        if action == 'add':
            ident = ''
        if action != 'add':
            row = c.execute('SELECT * FROM dispatch_sms_presets WHERE id=? AND deleted=0', (str(ident),)).fetchone()
            if not row or type(data.get('revision')) is not int or data['revision'] != row['revision']:
                raise Problem('This preset changed. Reopen settings before editing it.', 409)
        if action == 'delete':
            # Retain IDs so deleting/recreating a preset cannot reuse its history.
            c.execute('UPDATE dispatch_sms_presets SET deleted=1,revision=revision+1 WHERE id=?', (ident,))
        else:
            name, message = data.get('name'), data.get('message')
            if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
                raise Problem('Enter a preset name between 1 and 80 characters.')
            message = dispatch_sms_validate_text(message, template=True)
            name = name.strip()
            if any(x['name'].casefold() == name.casefold() and x['id'] != ident for x in c.execute('SELECT id,name FROM dispatch_sms_presets WHERE deleted=0')):
                raise Problem('A preset with this name already exists. Choose another name.')
            if action == 'add':
                if c.execute('SELECT COUNT(*) FROM dispatch_sms_presets WHERE deleted=0').fetchone()[0] >= 50:
                    raise Problem('You can have up to 50 active message presets.')
                ident = secrets.token_hex(16)
                c.execute('INSERT INTO dispatch_sms_presets VALUES(?,1,?,?,0)', (ident, name, message))
            else:
                c.execute('UPDATE dispatch_sms_presets SET name=?,message=?,revision=revision+1 WHERE id=?', (name, message, ident))
        dispatch_sms_audit(c, u['name'], 'Dispatch message preset '+action, ident)
    return dict(contact_note=DISPATCH_SMS_CONTACT_NOTE, presets=[dict(x) for x in c.execute('SELECT id,revision,name,message FROM dispatch_sms_presets WHERE deleted=0 ORDER BY name COLLATE NOCASE,id')])


def dispatch_sms_validate_text(message, template=False):
    if not isinstance(message, str) or not 1 <= len(message.strip()) <= 1000:
        raise Problem('Enter a message between 1 and 1,000 characters.')
    message = message.strip()
    if any(ord(ch) < 32 and ch not in '\n\r\t' for ch in message):
        raise Problem('Remove control characters from the message.')
    if template:
        remaining = message.replace('{customer}', '').replace('{type}', '')
        if '{' in remaining or '}' in remaining:
            raise Problem('Use only {customer} and {type} as message placeholders.')
    return message


def dispatch_sms_phone(raw):
    value = re.sub(r'[\s().-]', '', str(raw or ''))
    if re.fullmatch(r'[2-9][0-9]{9}', value):
        value = '+1' + value
    elif re.fullmatch(r'1[2-9][0-9]{9}', value):
        value = '+' + value
    return value if re.fullmatch(r'\+[1-9][0-9]{7,14}', value) else ''


def dispatch_sms_with_contact_note(message):
    message = message.strip()
    return message if message.endswith(DISPATCH_SMS_CONTACT_NOTE) else message+'\n\n'+DISPATCH_SMS_CONTACT_NOTE


def dispatch_sms_text(settings, event, job, c=None, job_id=None):
    if event == 'completed' and c is not None and job_id and survey_settings(c)['enabled'] and job.get('status') == 'Completed':
        return survey_thank_you(c, job_id, job)
    values = {'customer': str(job.get('customer', ''))[:120], 'type': str(job.get('type', '')).lower()}
    start, end = dispatch_sms_schedule(job)
    values.update(date=start.strftime('%m/%d/%Y') if start else '',
                  time=start.strftime('%I:%M %p').lstrip('0') if start else '',
                  end_time=end.strftime('%I:%M %p').lstrip('0') if end else '',
                  address=', '.join(line.strip() for line in str(job.get('address', '')).splitlines() if line.strip()))
    template = settings[event + '_message']
    message = re.sub(r'\{(customer|type|date|time|end_time|address)\}', lambda match: values[match[1]], template)
    if event == 'scheduled':
        # Preserve saved wording while ensuring older templates still include
        # the actual appointment details required for every confirmation.
        details = []
        if '{date}' not in template:
            details.append('Date: '+values['date'])
        if '{time}' not in template or '{end_time}' not in template:
            details.append('Time: '+values['time']+'–'+values['end_time'])
        if '{address}' not in template:
            details.append('Address: '+values['address'])
        if details:
            message = message.strip()+'\n'+ '\n'.join(details)
    return dispatch_sms_with_contact_note(message)


def dispatch_sms_schedule(job):
    try:
        start, end = (dt.datetime.strptime(job.get(key, ''), '%Y-%m-%dT%H:%M') for key in ('start', 'end'))
        return (start, end) if end > start else (None, None)
    except (ValueError, TypeError):
        return None, None


def dispatch_sms_confirmation_available(job):
    return not job.get('request') and job.get('status') in ('Scheduled', 'Confirmed') and dispatch_sms_schedule(job)[0] is not None


def dispatch_sms_history(c, job_id, event='on_way'):
    return [dict(row) for row in c.execute('SELECT * FROM dispatch_sms_messages WHERE job_id=? AND event=? ORDER BY created_at DESC,id DESC', (job_id, event))]


def dispatch_sms_summaries(c):
    result = {}
    for row in c.execute('SELECT job_id,event,status,detail,updated_at FROM dispatch_sms_messages WHERE rowid IN (SELECT MAX(rowid) FROM dispatch_sms_messages GROUP BY job_id,event)'):
        result.setdefault(row['job_id'], {})[row['event']] = dict(row)
    return result


def dispatch_sms_job(c, u, job_id, event=None):
    allowed = has_permission(u, 'text_contacts') or (event == 'scheduled' and (
        has_permission(u, 'create_appointments') or has_permission(u, 'review_requests')))
    if not allowed or not has_permission(u, 'view_schedule'):
        raise Problem('Schedule access and permission to text customers or send appointment confirmations required.', 403)
    row = c.execute('SELECT * FROM jobs WHERE id=?', (job_id,)).fetchone()
    if not row:
        raise Problem('Appointment not found. Refresh the schedule.', 404)
    job = json.loads(row['body'])
    if job.get('request') and not (u.get('see_requests') or has_permission(u, 'review_requests')):
        raise Problem('Request access required.', 403)
    return row, job


def dispatch_sms_snapshot(c, u, job_id, choice=None):
    choice = choice or {}
    row, job = dispatch_sms_job(c, u, job_id, choice.get('event'))
    settings = dispatch_sms_settings(c)
    event = choice.get('event') or ('completed' if job.get('status') == 'Completed' else 'on_way')
    if not isinstance(event, str):
        raise Problem('Choose a message to send.')
    if event in ('scheduled', 'on_way', 'completed', 'canceled'):
        if event == 'scheduled' and not dispatch_sms_confirmation_available(job):
            raise Problem('Confirm and schedule this request before sending an appointment confirmation.', 409)
        template = event
        if event == 'canceled':
            cancellation = c.execute('SELECT reason FROM dispatch_sms_first_canceled WHERE job_id=?', (job_id,)).fetchone()
            if job.get('status') != 'Canceled' or not cancellation or cancellation['reason'] not in DISPATCH_CANCELLATION_REASONS:
                raise Problem('No current cancellation message is available. Choose a configured preset instead.',409)
            template = 'canceled_'+cancellation['reason']
        message = dispatch_sms_text(settings, template, job, c, job_id)
        title = {'scheduled': 'Text Appointment Confirmation', 'completed': 'Text Thank You', 'on_way': 'Text On Our Way', 'canceled': 'Text Cancellation'}[event]
    elif event == 'custom':
        raise Problem('Custom texting is unavailable. Choose a preset message configured in OFFICE.')
    elif event.startswith('preset:'):
        preset = c.execute('SELECT * FROM dispatch_sms_presets WHERE id=? AND deleted=0', (event[7:],)).fetchone()
        if not preset:
            raise Problem('This message preset is no longer available. Reopen the message list.', 409)
        message = dispatch_sms_with_contact_note(preset['message'].replace('{customer}', str(job.get('customer', ''))[:120]).replace('{type}', str(job.get('type', '')).lower()))
        title = preset['name']
    else:
        raise Problem('Choose a message to send.')
    history = dispatch_sms_history(c, job_id, event)
    relevant = [x for x in history if x['status'] in DISPATCH_SMS_ACTIVE]
    pending = any(x['status'] in ('queued', 'sending') for x in relevant)
    latest = relevant[0] if relevant else None
    # A receipt of provider acceptance is not a delivery confirmation.
    return dict(job_id=job_id, revision=row['revision'], customer=job['customer'],
                phone=job.get('phone', ''), message=message, event=event, title=title,
                message_version=hashlib.sha256((event+'\0'+message).encode()).hexdigest(),
                presets=[dict(x) for x in c.execute('SELECT id,name FROM dispatch_sms_presets WHERE deleted=0 ORDER BY name COLLATE NOCASE,id')] if has_permission(u, 'text_contacts') else [],
                confirmation_available=dispatch_sms_confirmation_available(job),
                service_ready=dispatch_sms_service(c) is not None,
                automatic_enabled=settings.get(event+'_enabled', False), pending=pending,
                confirmation_required=bool(latest and not pending),
                confirm_id=latest['id'] if latest else '', latest=latest,
                history=history[:10])


def dispatch_sms_enqueue(c, u, job_id, revision, job, event, mode, request_key, message=None):
    settings = dispatch_sms_settings(c)
    phone = dispatch_sms_phone(job.get('phone'))
    status, detail = 'queued', ''
    if not phone:
        status, detail = 'failed', 'No valid customer phone number. Update the appointment before sending a text.'
    elif dispatch_sms_service(c) is None:
        status, detail = 'failed', 'Texting service is not connected. No message was sent.'
    now = time.time()
    ident = secrets.token_hex(16)
    c.execute('INSERT INTO dispatch_sms_messages(id,job_id,event,mode,request_key,source_revision,phone,message,status,created_at,updated_at,actor,detail) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
              (ident, job_id, event, mode, request_key, revision, phone,
               dispatch_sms_text(settings, event, job, c, job_id) if message is None else message, status, now, now, u['name'], detail))
    if event == 'scheduled':
        c.execute('INSERT INTO dispatch_sms_confirmation_context VALUES(?,?,?)', (ident, job['start'], job['end']))
        c.execute('INSERT INTO dispatch_sms_confirmation_addresses VALUES(?,?)', (ident, job.get('address', '')))
    dispatch_sms_audit(c, u['name'], 'Dispatch '+event.replace('_', ' ')+' text '+status+' ('+mode+')', job_id)
    return dict(c.execute('SELECT * FROM dispatch_sms_messages WHERE id=?', (ident,)).fetchone())


def dispatch_sms_transition(c, u, job_id, revision, previous, job, cancellation_reason=None):
    previous_job = previous if isinstance(previous, dict) else {'status': previous}
    previous_status = previous_job.get('status')
    event = {'In Route / In Progress': 'on_way', 'Completed': 'completed'}.get(job.get('status'))
    message = None
    if job.get('status') == 'Canceled':
        if c.execute('SELECT 1 FROM dispatch_sms_first_canceled WHERE job_id=?', (job_id,)).fetchone():
            return
        if not isinstance(cancellation_reason,str) or cancellation_reason not in DISPATCH_CANCELLATION_REASONS:
            settings = dispatch_sms_settings(c)
            raise Problem('Choose why this appointment is being canceled before saving.', 409,
                          cancellation_reason_required=True, automatic_enabled=settings['canceled_enabled'],
                          cancellation_options=[dict(value=value,label=label,message=dispatch_sms_text(settings,'canceled_'+value,job))
                                                for value,label in DISPATCH_CANCELLATION_REASONS.items()])
        c.execute('INSERT INTO dispatch_sms_first_canceled VALUES(?,?,?,?)', (job_id,cancellation_reason,u['name'],time.time()))
        dispatch_sms_audit(c,u['name'],'Appointment canceled: '+DISPATCH_CANCELLATION_REASONS[cancellation_reason],job_id)
        event = 'canceled'
        message = dispatch_sms_text(dispatch_sms_settings(c),'canceled_'+cancellation_reason,job)
    if dispatch_sms_confirmation_available(job):
        first = c.execute('INSERT OR IGNORE INTO dispatch_sms_first_scheduled VALUES(?,?)', (job_id, time.time())).rowcount == 1
        if first and (previous_job.get('request') or previous_status not in ('Scheduled', 'Confirmed')):
            event = 'scheduled'
    if not event or (event not in ('scheduled','canceled') and previous_status == job.get('status')) or (job.get('request') and event != 'canceled'):
        return
    if not dispatch_sms_settings(c)[event + '_enabled']:
        return
    # One automatic message per milestone. Repeated saves/status toggles and
    # concurrent staff updates cannot duplicate it. A manual milestone text counts.
    # Failed/uncertain automatic attempts are also consumed; only staff may retry.
    key = 'auto:' + job_id + ':' + event
    if c.execute("SELECT 1 FROM dispatch_sms_messages WHERE request_key=? OR (job_id=? AND event=? AND mode='automatic')", (key, job_id, event)).fetchone():
        return
    if any(x['status'] in DISPATCH_SMS_ACTIVE for x in dispatch_sms_history(c, job_id, event)):
        return
    dispatch_sms_enqueue(c, u, job_id, revision, job, event, 'automatic', key, message)


def dispatch_sms_manual(c, u, data):
    job_id = str(data.get('job_id', ''))
    _, job = dispatch_sms_job(c, u, job_id, data.get('event'))
    if data.get('event') == 'custom':
        raise Problem('Custom texting is unavailable. Choose a preset message configured in OFFICE.')
    key = data.get('request_id')
    if not isinstance(key, str) or not re.fullmatch(r'[a-zA-Z0-9-]{16,80}', key):
        raise Problem('Reopen the text message and try again.')
    key = 'manual:' + key
    old = c.execute('SELECT * FROM dispatch_sms_messages WHERE request_key=?', (key,)).fetchone()
    if old:
        if (old['job_id'] != job_id or old['actor'] != u['name']
                or (data.get('event') and old['event'] != data['event'])):
            raise Problem('This send request was already used.', 409)
        return dict(message=dict(old), already_queued=True)
    snapshot = dispatch_sms_snapshot(c, u, job_id, data)
    if type(data.get('revision')) is not int or data['revision'] != snapshot['revision']:
        raise Problem('Appointment changed. Reopen the text to check the recipient.', 409)
    if data.get('event') and data.get('message_version') != snapshot['message_version']:
        raise Problem('Message wording changed. Review the message again before sending.', 409)
    event = snapshot['event']
    if (event == 'on_way' and job.get('status') in ('Completed', 'Canceled')) or (event == 'completed' and job.get('status') != 'Completed') or (event == 'canceled' and job.get('status') != 'Canceled'):
        raise Problem('The appointment status does not match this message. Reopen the reservation to choose the correct text.', 409)
    if snapshot['pending']:
        raise Problem('This text is already waiting to be sent. Please wait; no second message was queued.', 409)
    if snapshot['confirmation_required'] and (data.get('resend') is not True or data.get('confirm_id') != snapshot['confirm_id']):
        raise Problem('This text has already been sent or may have been sent. Reopen the message and choose whether to resend.', 409)
    if not snapshot['service_ready']:
        raise Problem('Texting service is not connected. Use your phone to send the message instead.', 409)
    if not dispatch_sms_phone(snapshot['phone']):
        raise Problem('Enter a valid customer phone number on the appointment before texting.')
    return dict(message=dispatch_sms_enqueue(c, u, job_id, snapshot['revision'], job, event, 'manual', key, snapshot['message']))


def dispatch_sms_process_one():
    with LOCK, connect() as c:
        row = c.execute("SELECT * FROM dispatch_sms_messages WHERE status='queued' ORDER BY created_at,id LIMIT 1").fetchone()
        if not row:
            return False
        entry = dict(row)
        job_row = c.execute('SELECT body FROM jobs WHERE id=?', (entry['job_id'],)).fetchone()
        job = json.loads(job_row['body']) if job_row else None
        desired = {'on_way': 'In Route / In Progress', 'completed': 'Completed', 'canceled': 'Canceled'}.get(entry['event'])
        context = c.execute('SELECT start,end FROM dispatch_sms_confirmation_context WHERE message_id=?', (entry['id'],)).fetchone() if entry['event'] == 'scheduled' else None
        address = c.execute('SELECT address FROM dispatch_sms_confirmation_addresses WHERE message_id=?', (entry['id'],)).fetchone() if entry['event'] == 'scheduled' else None
        reason = ''
        if entry['event'] not in ('scheduled', 'on_way', 'completed', 'canceled') and not entry['event'].startswith('preset:'):
            reason = 'Custom texting is unavailable. Choose an OFFICE preset instead. No message was sent.'
        elif not entry['message'].endswith((DISPATCH_SMS_CONTACT_NOTE, SURVEY_CONTACT_NOTE)):
            # Retain the reviewed/stored content; never silently rewrite it at send time.
            reason = 'Message wording now includes store contact instructions. Review the text and send it again.'
        elif not job or (entry['event'] in ('on_way','completed') and job.get('status') == 'Canceled') or (entry['event'] == 'on_way' and job.get('status') == 'Completed'):
            reason = 'Appointment was removed, canceled or completed before this text was sent.'
        elif entry['event'] == 'completed' and job.get('status') != 'Completed':
            reason = 'Appointment is no longer completed. Check it before sending a thank-you text.'
        elif entry['event'] == 'canceled' and job.get('status') != 'Canceled':
            reason = 'Appointment is no longer canceled. No cancellation text was sent.'
        elif entry['event'] == 'scheduled' and (not dispatch_sms_confirmation_available(job) or not context or any(job.get(key) != context[key] for key in ('start', 'end'))):
            reason = 'Appointment schedule changed before sending. Review it and send a new confirmation manually.'
        elif entry['event'] == 'scheduled' and (not address or job.get('address', '') != address['address']):
            reason = 'Appointment address changed or was not recorded with this text. Review it and send a new confirmation manually.'
        elif entry['mode'] == 'automatic' and desired and job.get('status') != desired:
            reason = 'Appointment status changed before this automatic text was sent.'
        elif dispatch_sms_phone(job.get('phone')) != entry['phone']:
            reason = 'Customer phone number changed before sending. Check the appointment and send again.'
        elif entry['mode'] == 'automatic' and not dispatch_sms_settings(c)[entry['event'] + '_enabled']:
            reason = 'Automatic texts were turned off before sending.'
        elif time.time() - entry['created_at'] > 15 * 60:
            reason = 'This message expired after waiting 15 minutes. Check the appointment before sending again.'
        service = dispatch_sms_service(c)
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
        if result.get('accepted') is True:
            status, reference, detail = 'accepted', str(result.get('reference',''))[:160], 'Accepted by texting service; delivery is not yet confirmed.'
        elif result.get('accepted') is False:
            status, reference, detail = 'failed', '', MOBIZ_FAILURES.get(result.get('reason'),'Texting service rejected the message. Check the service before resending.')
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
