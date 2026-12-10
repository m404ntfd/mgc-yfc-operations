"""Appointment-linked customer feedback. New installations are disabled.

Embedded into server.py by prepare_web_assets.py. Schema creation never sends
mail or messages, and never changes an existing appointment or contact record.
"""
from html import escape as survey_escape
from zoneinfo import ZoneInfo as SurveyZoneInfo

SURVEY_RECIPIENTS = ('office@coastyfc.com', 'director@coastyfc.com')
SURVEY_ORIGIN = 'https://thriftmart.coastyfc.com'
SURVEY_LINK_BASE = SURVEY_ORIGIN + '/s/#'
SURVEY_CONTACT_NOTE = "Call 228-864-0788; drivers don't see replies."
SURVEY_DEFAULTS = dict(enabled=False, days=90,
    message='Thrift Mart thanks you! Survey: {survey_link}')
SURVEY_PUBLIC_PATHS = ('/api/customer-survey/info', '/api/customer-survey/submit')
SURVEY_LIMITS = {}


def survey_init(c):
    c.executescript('''
CREATE TABLE IF NOT EXISTS appointment_survey_settings(
 id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS appointment_surveys(
 id TEXT PRIMARY KEY, job_id TEXT NOT NULL UNIQUE, token TEXT NOT NULL UNIQUE,
 created REAL NOT NULL, expires REAL NOT NULL, snapshot TEXT NOT NULL,
 submitted REAL, response TEXT, response_digest TEXT);
CREATE TABLE IF NOT EXISTS appointment_survey_mail(
 id INTEGER PRIMARY KEY AUTOINCREMENT, survey_id TEXT NOT NULL,
 recipient TEXT NOT NULL, status TEXT NOT NULL, updated REAL NOT NULL,
 detail TEXT NOT NULL DEFAULT '', UNIQUE(survey_id,recipient));
CREATE INDEX IF NOT EXISTS appointment_surveys_submitted ON appointment_surveys(submitted);
''')


def survey_summary(c, start, end, store_id='', service_type=''):
    """Read-only dashboard totals. This survey belongs to Thrift Mart dispatch.

    Count each submitted response once, regardless of email delivery or retries.
    The caller enforces dashboard/report access before calling this function.
    """
    if service_type not in ('', 'Pickup', 'Delivery'):
        raise Problem('Choose all surveys, pickups only, or deliveries only.')
    ratings = [dict(key=key, label=label, scale=scale, average=None, count=0, excluded=0)
               for key,label,scale in (
                   ('overall','Overall experience',5), ('booking','Ease of scheduling',5),
                   ('courtesy','Courtesy & professionalism',5), ('care','Care of items & property',5),
                   ('recommend','Likelihood to recommend',10))]
    result = dict(in_scope=store_id in ('','thrift-mart'), service_type=service_type, total=0, pickups=0, deliveries=0,
                  ratings=ratings, arrival=dict(on_time=0, late=0, excluded=0, count=0, percent=None),
                  followup=dict(yes=0, no=0, count=0, percent=None), comments=0)
    if not result['in_scope']:
        return result
    totals = {metric['key']: 0 for metric in ratings}
    for row in c.execute('SELECT response,snapshot FROM appointment_surveys WHERE submitted>=? AND submitted<? AND response IS NOT NULL', (start,end)):
        answers, snapshot = json.loads(row['response']), json.loads(row['snapshot'])
        if service_type and snapshot.get('type') != service_type:
            continue
        result['total'] += 1
        if snapshot.get('type') == 'Pickup': result['pickups'] += 1
        if snapshot.get('type') == 'Delivery': result['deliveries'] += 1
        for metric in ratings:
            value = answers.get(metric['key'])
            minimum = 0 if metric['key'] == 'recommend' else 1
            if value in tuple(str(i) for i in range(minimum, metric['scale']+1)):
                totals[metric['key']] += int(value)
                metric['count'] += 1
            else:
                metric['excluded'] += 1
        arrival = result['arrival']
        key = {'yes':'on_time','no':'late'}.get(answers.get('arrival'),'excluded')
        arrival[key] += 1
        if answers.get('followup') in ('yes','no'):
            result['followup'][answers['followup']] += 1
        if str(answers.get('comments') or '').strip(): result['comments'] += 1
    for metric in ratings:
        if metric['count']: metric['average'] = round(totals[metric['key']]/metric['count'], 2)
    arrival = result['arrival']; arrival['count'] = arrival['on_time']+arrival['late']
    if arrival['count']: arrival['percent'] = round(arrival['on_time']/arrival['count']*100, 1)
    followup = result['followup']; followup['count'] = followup['yes']+followup['no']
    if followup['count']: followup['percent'] = round(followup['yes']/followup['count']*100, 1)
    return result


def survey_settings(c):
    row = c.execute('SELECT * FROM appointment_survey_settings WHERE id=1').fetchone()
    settings = dict(SURVEY_DEFAULTS)
    if row:
        settings.update(json.loads(row['body']))
    return dict(settings, revision=row['revision'] if row else 0)


def survey_results(c, u, query, ident=None):
    """Read saved responses without exposing invitation tokens or sending mail."""
    if not has_permission(u, 'view_customer_surveys'):
        raise Problem('Customer survey results permission is required.', 403)
    if ident is not None:
        row = c.execute('SELECT id,job_id,submitted,snapshot,response FROM appointment_surveys WHERE id=? AND submitted IS NOT NULL AND response IS NOT NULL', (ident,)).fetchone()
        if not row:
            raise Problem('Survey response not found.', 404)
        context, answers, note = survey_display(row)
        deliveries = [dict(r) for r in c.execute('SELECT recipient,status,updated,detail FROM appointment_survey_mail WHERE survey_id=? ORDER BY id', (ident,))]
        return dict(id=row['id'], job_id=row['job_id'], submitted=row['submitted'],
                    context=context, answers=answers, note=note, deliveries=deliveries)
    allowed = {'start','end','type','search','offset'}
    if set(query)-allowed or any(len(values)!=1 for values in query.values()):
        raise Problem('Invalid survey filters.')
    filters = {key: query.get(key, [''])[0] for key in allowed}
    try:
        start = dt.date.fromisoformat(filters['start'])
        end = dt.date.fromisoformat(filters['end'])
        if start.isoformat()!=filters['start'] or end.isoformat()!=filters['end'] or not 0<=(end-start).days<=365:
            raise ValueError()
        offset = int(filters['offset'] or '0')
        if offset<0 or offset>1000000 or offset%50:
            raise ValueError()
        zone = SurveyZoneInfo('America/Chicago')
        values = [dt.datetime.combine(start, dt.time(), zone).timestamp(),
                  dt.datetime.combine(end+dt.timedelta(days=1), dt.time(), zone).timestamp()]
    except (ValueError, TypeError, OverflowError):
        raise Problem('Choose a valid date range of up to 366 days.')
    if filters['type'] not in ('','Pickup','Delivery'):
        raise Problem('Choose all surveys, pickups only, or deliveries only.')
    search = filters['search'].strip()
    if len(search)>120:
        raise Problem('Use up to 120 characters for the survey search.')
    clauses = ['submitted>=?', 'submitted<?', 'response IS NOT NULL']
    if filters['type']:
        clauses.append("json_extract(snapshot,'$.type')=?")
        values.append(filters['type'])
    if search:
        clauses.append("(instr(lower(json_extract(snapshot,'$.customer')),lower(?))>0 OR instr(lower(job_id),lower(?))>0)")
        values.extend([search, search])
    where = ' AND '.join(clauses)
    total = c.execute('SELECT count(*) FROM appointment_surveys WHERE '+where, values).fetchone()[0]
    rows = [dict(r) for r in c.execute('''SELECT id,job_id,submitted,
        json_extract(snapshot,'$.customer') AS customer,
        json_extract(snapshot,'$.type') AS type,
        json_extract(snapshot,'$.drivers') AS drivers,
        json_extract(response,'$.overall') AS overall,
        json_extract(response,'$.followup') AS followup
        FROM appointment_surveys WHERE '''+where+' ORDER BY submitted DESC,id DESC LIMIT 50 OFFSET ?', values+[offset])]
    for row in rows:
        row['drivers'] = json.loads(row['drivers'] or '[]')
    return dict(rows=rows,total=total,page_size=50,timezone='America/Chicago',
                filters=dict(filters,search=search,offset=offset))


def survey_admin(c, u, data=None):
    if not has_permission(u, 'manage_dispatch_notifications'):
        raise Problem('Dispatch notification settings permission required.', 403)
    current = survey_settings(c)
    if data is not None:
        if type(data.get('revision')) is not int or data['revision'] != current['revision']:
            raise Problem('Survey settings changed. Refresh before saving.', 409)
        if type(data.get('enabled')) is not bool or type(data.get('days')) is not int or not 7 <= data['days'] <= 365:
            raise Problem('Choose whether to include surveys and a link lifetime from 7 to 365 days.')
        message = data.get('message')
        if not isinstance(message, str) or not 1 <= len(message.strip()) <= 1000 or '{survey_link}' not in message:
            raise Problem('Enter survey thank-you wording containing {survey_link}.')
        remaining = message
        for name in ('customer', 'type', 'survey_link'):
            remaining = remaining.replace('{'+name+'}', '')
        if '{' in remaining or '}' in remaining or any(ord(ch) < 32 and ch not in '\r\n\t' for ch in message):
            raise Problem('Use only {customer}, {type} and {survey_link} in survey messages.')
        if data['enabled'] and not customer_ready(c):
            raise Problem('Configure the outgoing Gmail account before enabling surveys. Both leadership addresses need to receive responses.')
        settings = dict(enabled=data['enabled'], days=data['days'], message=message.strip())
        c.execute('INSERT INTO appointment_survey_settings VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET revision=excluded.revision,body=excluded.body',
                  (current['revision']+1, json.dumps(settings)))
        dispatch_sms_audit(c, u['name'], 'Customer survey settings saved', '')
        current = survey_settings(c)
    deliveries = [dict(row) for row in c.execute('''SELECT m.id,m.recipient,m.status,m.updated,m.detail,
        s.job_id,s.submitted,json_extract(s.snapshot,'$.customer') AS customer
        FROM appointment_survey_mail m JOIN appointment_surveys s ON s.id=m.survey_id
        ORDER BY s.submitted DESC,m.id DESC LIMIT 30''')]
    return dict(settings=current, recipients=list(SURVEY_RECIPIENTS), email_ready=customer_ready(c),
                email_connection=customer_email_public(c),can_connect_email=bool(u['admin']),
                contact_note=SURVEY_CONTACT_NOTE, sample_link=SURVEY_LINK_BASE+'Ab7kP2mQ8xV4nR9tY3wZ6g', deliveries=deliveries)


def survey_invitation(c, job_id, job):
    row = c.execute('SELECT * FROM appointment_surveys WHERE job_id=?', (job_id,)).fetchone()
    if row:
        return dict(row)
    if not survey_settings(c)['enabled'] or job.get('request') or job.get('status') != 'Completed':
        raise Problem('Surveys are available only for completed appointments when enabled.', 409)
    names = job.get('staffNames')
    if not isinstance(names, list):
        names = [job['staff']] if job.get('staff') else []
    snapshot = {key: str(job.get(key, '')) for key in ('customer', 'address', 'phone', 'type', 'start', 'end')}
    snapshot.update(email=customer_reservation_email(c,job_id,job),
                    drivers=list(dict.fromkeys(str(name) for name in names if name)), job_id=job_id)
    now = time.time()
    c.execute('INSERT INTO appointment_surveys(id,job_id,token,created,expires,snapshot) VALUES(?,?,?,?,?,?)',
              (secrets.token_hex(12), job_id, secrets.token_urlsafe(16), now,
               now+survey_settings(c)['days']*86400, json.dumps(snapshot)))
    return dict(c.execute('SELECT * FROM appointment_surveys WHERE job_id=?', (job_id,)).fetchone())


def survey_thank_you(c, job_id, job):
    invitation = survey_invitation(c, job_id, job)
    values = dict(customer=str(job.get('customer', ''))[:120], type=str(job.get('type', '')).lower(),
                  survey_link=SURVEY_LINK_BASE+invitation['token'])
    message = re.sub(r'\{(customer|type|survey_link)\}', lambda m: values[m[1]], survey_settings(c)['message'])
    return message.strip()+' '+SURVEY_CONTACT_NOTE


def survey_lookup(c, token):
    if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_-]{22}', token):
        raise Problem('This survey link is unavailable or has expired. Please contact the store.', 404)
    row = c.execute('SELECT * FROM appointment_surveys WHERE token=?', (token,)).fetchone()
    if not row or row['expires'] < time.time():
        raise Problem('This survey link is unavailable or has expired. Please contact the store.', 404)
    return dict(row)


def survey_answers(data):
    if not isinstance(data, dict):
        raise Problem('Please check your survey answers.')
    result = {}
    for name in ('overall', 'booking', 'courtesy', 'care'):
        value = data.get(name)
        allowed = ('1', '2', '3', '4', '5') + (('na',) if name in ('booking', 'care') else ())
        if value not in allowed:
            raise Problem('Please answer each required survey question.')
        result[name] = value
    if data.get('arrival') not in ('yes', 'no', 'unsure') or data.get('recommend') not in tuple(str(i) for i in range(11)) or data.get('followup') not in ('yes', 'no'):
        raise Problem('Please answer each required survey question.')
    result.update({key: data[key] for key in ('arrival', 'recommend', 'followup')})
    for key, maximum in (('comments', 1500), ('name', 100), ('phone', 30), ('email', 254)):
        value = data.get(key, '')
        if not isinstance(value, str) or len(value) > maximum or any(ord(ch) < 32 and ch not in '\r\n\t' for ch in value):
            raise Problem('Please check the length and format of your comments or contact information.')
        result[key] = value.strip() if key == 'comments' or result['followup'] == 'yes' else ''
    if result['email']:
        customer_email(result['email'])
    return result


def survey_public(c, action, data):
    row = survey_lookup(c, data.get('token'))
    if action == 'info':
        # The link identifies a record, but never discloses the customer's identity,
        # address, contact information, driver names, or previous answers publicly.
        return dict(service='coastyouth-customer-survey', type=json.loads(row['snapshot'])['type'],
                    submitted=row['submitted'] is not None)
    answers = survey_answers(data.get('answers'))
    encoded = json.dumps(answers, sort_keys=True)
    digest = hashlib.sha256(encoded.encode()).hexdigest()
    if row['submitted'] is not None:
        if not hmac.compare_digest(row['response_digest'], digest):
            raise Problem('A response has already been received for this appointment. Please call the store if you need to add something.', 409)
        return dict(ok=True, already_received=True)
    now = time.time()
    c.execute('UPDATE appointment_surveys SET submitted=?,response=?,response_digest=? WHERE id=?',
              (now, encoded, digest, row['id']))
    for recipient in SURVEY_RECIPIENTS:
        c.execute('INSERT INTO appointment_survey_mail(survey_id,recipient,status,updated) VALUES(?,?,?,?)',
                  (row['id'], recipient, 'queued', now))
    dispatch_sms_audit(c, 'Customer survey', 'Survey response received', row['job_id'])
    return dict(ok=True, already_received=False)


def survey_display(row):
    snapshot, answers = json.loads(row['snapshot']), json.loads(row['response'])
    service = snapshot['type'] or 'Appointment'
    context = [('Customer', snapshot['customer'] or 'Not recorded'),
               ('Address', snapshot['address'] or 'Not recorded'),
               ('Phone', snapshot['phone'] or 'Not recorded'),
               ('Email', snapshot['email'] or 'Not recorded'),
               ('Assigned driver(s)', ', '.join(snapshot['drivers']) or 'No drivers recorded'),
               ('Appointment', snapshot['job_id']), ('Service', service),
               ('Scheduled start', snapshot['start'].replace('T', ' ') or 'Not recorded'),
               ('Scheduled end', snapshot['end'].replace('T', ' ') or 'Not recorded'),
               ('Survey received', dt.datetime.fromtimestamp(row['submitted'], SurveyZoneInfo('America/Chicago')).strftime('%B %d, %Y at %I:%M %p %Z'))]
    ratings = ('Very poor', 'Poor', 'Okay', 'Good', 'Excellent')
    booking = ('Very difficult', 'Difficult', 'Okay', 'Easy', 'Very easy')
    def rating(key):
        return 'Not applicable' if answers[key] == 'na' else answers[key]+'/5 — '+(booking if key == 'booking' else ratings)[int(answers[key])-1]
    survey = [('How was your overall experience?', rating('overall')),
              ('How easy was it to arrange your '+service.lower()+'?', rating('booking')),
              ('Did our team arrive within the agreed time window?', {'yes':'Yes','no':'No','unsure':'Not sure / no time window'}[answers['arrival']]),
              ("How would you rate our team's courtesy and professionalism?", rating('courtesy')),
              ('How would you rate the care taken with your items and property?', rating('care')),
              ('How likely are you to recommend our '+service.lower()+' service?', answers['recommend']+'/10'),
              ('What went well, or what could we improve?', answers['comments'] or 'No comments provided'),
              ('Would you like our team to contact you?', 'Yes' if answers['followup'] == 'yes' else 'No')]
    if answers['followup'] == 'yes':
        for key in ('name','phone','email'):
            if answers.get(key):
                survey.append(('Alternate contact '+key+' supplied with feedback', answers[key]))
    note = 'Customer and driver details are from the appointment when its survey invitation was created. Later edits do not change this record.'
    return context, survey, note


def survey_email(row):
    snapshot, answers = json.loads(row['snapshot']), json.loads(row['response'])
    service = snapshot['type'] or 'Appointment'
    subject = f'Thrift Mart {service.lower()} survey — {answers["overall"]}/5 — {snapshot["customer"]}'
    if answers['followup'] == 'yes':
        subject += ' — Follow-up requested'
    subject = re.sub(r'[\r\n]', ' ', subject)[:240]
    context, survey, note = survey_display(row)
    text = 'CUSTOMER & APPOINTMENT\n\n'+'\n'.join(label+': '+str(value) for label,value in context)+'\n\n'+note+'\n\nCOMPLETED SURVEY\n\n'+'\n\n'.join(label+'\n'+value for label,value in survey)
    def table(rows):
        return '<table role="presentation" style="width:100%;border-collapse:collapse">'+''.join('<tr><th style="padding:10px;text-align:left;vertical-align:top;border-bottom:1px solid #d4dce8">'+survey_escape(label)+'</th><td style="padding:10px;white-space:pre-wrap;border-bottom:1px solid #d4dce8">'+survey_escape(str(value))+'</td></tr>' for label,value in rows)+'</table>'
    html = '<!doctype html><html><body style="font:16px/1.5 Arial,sans-serif;color:#172b45"><main style="max-width:760px;margin:auto"><h1>Thrift Mart survey response</h1><h2>Customer &amp; appointment</h2>'+table(context)+'<p>'+survey_escape(note)+'</p><h2>Completed survey</h2>'+table(survey)+'</main></body></html>'
    return dict(subject=subject, text=text, html=html)


def survey_smtp(settings, recipient, content, message_id, *, password=None):
    message = EmailMessage()
    message['From'] = formataddr((settings['sender_name'], settings['sender']))
    message['To'] = recipient
    message['Subject'] = content['subject']
    message['Message-ID'] = message_id
    message.set_content(content['text'])
    message.add_alternative(content['html'], subtype='html')
    with smtplib.SMTP('smtp.gmail.com', 587, timeout=20) as smtp:
        smtp.ehlo(); smtp.starttls(context=ssl.create_default_context()); smtp.ehlo()
        smtp.login(settings['sender'], password if password is not None else customer_password()); smtp.send_message(message)


def survey_delivery_tick():
    with LOCK, connect() as c:
        if STOPPING or (UPDATE_FLOW and UPDATE_FLOW.get('phase') in ('installing','restarting')):
            return False
        row = c.execute("SELECT * FROM appointment_survey_mail WHERE status IN ('queued','blocked') ORDER BY id LIMIT 1").fetchone()
        if not row:
            return False
        if not customer_ready(c):
            c.execute("UPDATE appointment_survey_mail SET status='blocked',detail='Outgoing Gmail is not configured. The survey response is saved.',updated=? WHERE id=?", (time.time(), row['id']))
            return False
        entry = dict(row)
        survey = dict(c.execute('SELECT * FROM appointment_surveys WHERE id=?', (entry['survey_id'],)).fetchone())
        content = survey_email(survey)
        settings = customer_settings(c, 'email')
        sending_password = customer_password(c)
        c.execute("UPDATE appointment_survey_mail SET status='sending',updated=? WHERE id=?", (time.time(), entry['id']))
    try:
        survey_smtp(settings, entry['recipient'], content, '<coastyouth-survey-'+survey['id']+'-'+str(entry['id'])+'@'+settings['sender'].split('@')[1]+'>', password=sending_password)
        status, detail = 'sent', 'Accepted by Gmail; inbox delivery is not guaranteed.'
    except smtplib.SMTPAuthenticationError:
        status, detail = 'failed', 'Gmail authentication failed. Check the outgoing email account before retrying.'
    except smtplib.SMTPRecipientsRefused:
        status, detail = 'failed', 'Gmail refused this recipient. Review before retrying.'
    except Exception:
        status, detail = 'uncertain', 'Delivery could not be confirmed. Check Gmail Sent before retrying.'
    with LOCK, connect() as c:
        c.execute('UPDATE appointment_survey_mail SET status=?,detail=?,updated=? WHERE id=?', (status, detail, time.time(), entry['id']))
    return True


def survey_retry(c, u, data):
    if not has_permission(u, 'manage_dispatch_notifications'):
        raise Problem('Dispatch notification settings permission required.', 403)
    ident = data.get('id')
    if type(ident) is not int:
        raise Problem('Choose an email delivery to retry.')
    row = c.execute('SELECT * FROM appointment_survey_mail WHERE id=?', (ident,)).fetchone()
    if not row or row['status'] not in ('failed','uncertain') or data.get('status') != row['status'] or data.get('updated') != row['updated']:
        raise Problem('Delivery status changed. Refresh before retrying.', 409)
    if data.get('confirm') is not True:
        raise Problem('Check Gmail Sent, then confirm that this email should be sent again.', 409)
    c.execute("UPDATE appointment_survey_mail SET status='queued',detail='',updated=? WHERE id=?", (time.time(), ident))
    dispatch_sms_audit(c, u['name'], 'Survey email retry requested', str(ident))
    return dict(ok=True)


def survey_public_request(handler):
    """Dedicated unauthenticated token endpoint; never changes staff CORS rules."""
    origin = handler.headers.get('Origin', '')
    same_origin = handler.external_scheme()+'://'+handler.headers.get('Host', '')
    allowed = origin in (SURVEY_ORIGIN, same_origin)
    def respond(value, status=200):
        raw = json.dumps(value).encode()
        handler.send_response(status)
        handler.send_header('Content-Type','application/json')
        handler.send_header('Content-Length',str(len(raw)))
        handler.send_header('Cache-Control','no-store')
        handler.send_header('X-Content-Type-Options','nosniff')
        handler.send_header('Vary','Origin')
        if allowed:
            handler.send_header('Access-Control-Allow-Origin',origin)
        handler.end_headers(); handler.wfile.write(raw)
    if not allowed:
        respond({'error':'This survey request is not allowed.'},403); return
    if handler.command == 'OPTIONS':
        handler.send_response(204)
        handler.send_header('Access-Control-Allow-Origin',origin)
        handler.send_header('Access-Control-Allow-Methods','POST, OPTIONS')
        handler.send_header('Access-Control-Allow-Headers','Content-Type')
        handler.send_header('Access-Control-Max-Age','600')
        handler.send_header('Vary','Origin')
        handler.send_header('Content-Length','0'); handler.end_headers(); return
    try:
        if STOPPING or RESTART or MAINTENANCE_APPLYING:
            raise Problem('The server is updating. Your answers have not been cleared; please try again shortly.',503)
        length = int(handler.headers.get('Content-Length','0'))
        if not 0 < length <= 12000 or handler.headers.get('Content-Type','').split(';')[0] != 'application/json':
            raise Problem('Invalid survey request.',400)
        data = json.loads(handler.rfile.read(length))
        if not isinstance(data, dict):
            raise Problem('Invalid survey request.',400)
        now = time.time()
        # The opaque token and bounded IP bucket protect both valid and invalid
        # endpoints. Proxy headers from untrusted clients are never trusted.
        ip = handler.client_address[0]
        if ip in ('127.0.0.1','::1') and handler.headers.get('X-Forwarded-Proto') == 'https':
            ip = handler.headers.get('CF-Connecting-IP', ip)
        with LOCK, connect() as c:
            for key in list(SURVEY_LIMITS):
                if SURVEY_LIMITS[key][0] < now-60:
                    del SURVEY_LIMITS[key]
            if len(SURVEY_LIMITS) >= 10000 and ip not in SURVEY_LIMITS:
                raise Problem('Please wait a minute before trying again.',429)
            started, count = SURVEY_LIMITS.get(ip, (now, 0))
            if count >= 30:
                raise Problem('Please wait a minute before trying again.',429)
            SURVEY_LIMITS[ip] = (started, count+1)
            result = survey_public(c, handler.path.rsplit('/',1)[1], data)
        respond(result)
    except Problem as error:
        respond({'error':error.message},error.status)
    except (ValueError, TypeError, json.JSONDecodeError):
        respond({'error':'Invalid survey request.'},400)
