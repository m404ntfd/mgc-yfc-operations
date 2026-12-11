"""Embedded into server.py by prepare_web_assets.py for legacy update compatibility."""
import smtplib, ssl
from email.message import EmailMessage
from email.utils import formataddr

CUSTOMER_DEFAULTS={
 'receipt':{'address':'','phone':'','footer':'Thank you for shopping with us!','policy':'','logo':''},
 'email':{'enabled':False,'sender':'','sender_name':'CoastYouth Retail','reminder_hours':24,
          'scheduled_enabled':True,'on_way_enabled':True,'canceled_enabled':True,'completed_enabled':True,
          'confirmation_subject':'Your reservation at {store}',
          'confirmation_body':'Hello {customer},\n\nYour {type} reservation is confirmed for {start}.\n{address}\n\n{store}',
          'reminder_subject':'Reminder: your reservation at {store}',
          'reminder_body':'Hello {customer},\n\nThis is a reminder of your {type} reservation on {start}.\n{address}\n\nWe look forward to seeing you.\n{store}'},
 'display':{'enabled':False,'welcome':'Welcome to CoastYouth Retail','thanks':'Thank you! Have a wonderful day.'}}

def customer_init(c):
    c.executescript('''
CREATE TABLE IF NOT EXISTS office_user_details(account TEXT PRIMARY KEY,revision INTEGER NOT NULL,body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS customer_settings(kind TEXT PRIMARY KEY,revision INTEGER NOT NULL,body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS customer_email_connection(id INTEGER PRIMARY KEY CHECK(id=1),revision INTEGER NOT NULL,credentials BLOB NOT NULL,verified_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS reservation_contacts(job TEXT PRIMARY KEY,email TEXT NOT NULL,confirmations INTEGER NOT NULL,reminders INTEGER NOT NULL,revision INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS customer_delivery(id INTEGER PRIMARY KEY,job TEXT NOT NULL,kind TEXT NOT NULL,fingerprint TEXT NOT NULL,recipient TEXT NOT NULL,due REAL NOT NULL,status TEXT NOT NULL,body TEXT NOT NULL,error TEXT NOT NULL DEFAULT '',updated REAL NOT NULL,UNIQUE(job,kind,fingerprint));
CREATE TABLE IF NOT EXISTS reservation_message_versions(job TEXT PRIMARY KEY,signature TEXT NOT NULL,generation INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS customer_displays(token_hash TEXT PRIMARY KEY,owner TEXT NOT NULL,connection TEXT NOT NULL,expires REAL NOT NULL,heartbeat REAL NOT NULL,cart TEXT,sale INTEGER);
CREATE TABLE IF NOT EXISTS customer_checkout_prompts(token_hash TEXT PRIMARY KEY,cart TEXT NOT NULL,revision INTEGER NOT NULL,expires REAL NOT NULL,body TEXT NOT NULL);
''')
    customer_status_email_init(c)


CUSTOMER_STATUS_EMAILS = {
    'scheduled': 'Appointment confirmed', 'on_way': 'Our driver is on the way',
    'canceled': 'Appointment canceled', 'completed': 'Thank you for your support',
}


def customer_status_email_init(c):
    """Add milestones without rewriting appointments or sending historical mail."""
    if c.execute("SELECT 1 FROM sqlite_master WHERE name='reservation_status_emails'").fetchone():
        return
    # Keep table creation and its historical markers atomic on an interrupted upgrade.
    c.execute('SAVEPOINT appointment_email_migration')
    try:
        customer_status_email_seed(c)
    except BaseException:
        c.execute('ROLLBACK TO appointment_email_migration')
        raise
    finally:
        c.execute('RELEASE appointment_email_migration')


def customer_status_email_seed(c):
    c.execute('''CREATE TABLE reservation_status_emails(
        job TEXT NOT NULL,event TEXT NOT NULL,created REAL NOT NULL,delivery INTEGER,
        PRIMARY KEY(job,event))''')
    for row in c.execute('SELECT id,body FROM jobs').fetchall():
        job=json.loads(row['body']);status=job.get('status');events=set()
        if not job.get('request') and status not in (None,'Requested'):
            events.add('scheduled')
        if status in ('In Route / In Progress','Completed'):events.add('on_way')
        if status=='Completed':events.add('completed')
        if status=='Canceled':events.add('canceled')
        for event in events:
            c.execute('INSERT OR IGNORE INTO reservation_status_emails VALUES(?,?,0,NULL)',(row['id'],event))
    # A status that has already been reached stays consumed after a later toggle.
    tables={row[0] for row in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for table,event in (('dispatch_sms_first_scheduled','scheduled'),('dispatch_sms_first_canceled','canceled')):
        if table in tables:
            c.execute('INSERT OR IGNORE INTO reservation_status_emails SELECT job_id,?,0,NULL FROM '+table,(event,))
    if 'dispatch_sms_messages' in tables:
        c.execute("INSERT OR IGNORE INTO reservation_status_emails SELECT job_id,event,0,NULL FROM dispatch_sms_messages WHERE event IN ('scheduled','on_way','canceled','completed')")
    c.execute("INSERT OR IGNORE INTO reservation_status_emails SELECT job,substr(kind,13),0,id FROM customer_delivery WHERE kind IN ('appointment_scheduled','appointment_on_way','appointment_canceled','appointment_completed')")


def customer_reservation_email(c,job_id,job):
    """Prefer explicitly saved contact details; recognize the existing website form."""
    contact=c.execute('SELECT email FROM reservation_contacts WHERE job=?',(job_id,)).fetchone()
    if contact:return str(contact['email']).strip()
    if 'email' in job:return str(job.get('email') or '').strip()
    # Older public forms put their validated email immediately after the reference.
    # Do not scrape arbitrary notes or guess an address from a customer's name.
    match=re.match(r'\AWebsite reference: [A-Za-z0-9-]{8,80}\r?\nEmail: ([^\r\n]*)\r?(?:\n|$)',str(job.get('notes') or ''))
    return match[1].strip() if match else ''


def customer_job_with_email(c,row):
    job=json.loads(row['body'])
    contact=c.execute('SELECT revision FROM reservation_contacts WHERE job=?',(row['id'],)).fetchone()
    return dict(job,id=row['id'],revision=row['revision'],email=customer_reservation_email(c,row['id'],job),
                email_contact_revision=contact['revision'] if contact else 0)


def customer_status_email_message(c,job_id,job,event,preview=False):
    template=event
    if event=='canceled':
        row=c.execute('SELECT reason FROM dispatch_sms_first_canceled WHERE job_id=?',(job_id,)).fetchone()
        reason=job.get('cancellation_reason','customer') if preview else (row['reason'] if row else 'store')
        template='canceled_'+('customer' if reason=='customer' else 'store')
    text=dispatch_sms_text(dispatch_sms_settings(c),template,job)
    if text.endswith(DISPATCH_SMS_CONTACT_NOTE):text=text[:-len(DISPATCH_SMS_CONTACT_NOTE)].rstrip()
    start,end=dispatch_sms_schedule(job)
    details=['Appointment: '+str(job.get('type','')).lower(),
             'Customer: '+str(job.get('customer','')),
             'Date: '+(start.strftime('%m/%d/%Y') if start else 'Not scheduled'),
             'Time: '+(start.strftime('%I:%M %p').lstrip('0')+'–'+end.strftime('%I:%M %p').lstrip('0') if start else 'Not scheduled'),
             'Address: '+str(job.get('address',''))]
    if event=='completed' and survey_settings(c)['enabled']:
        token='Ab7kP2mQ8xV4nR9tY3wZ6g' if preview else survey_invitation(c,job_id,job)['token']
        text+='\n\nTell us about your experience: '+SURVEY_LINK_BASE+token
    text+='\n\n'+'\n'.join(details)+'\n\nPlease call the store to contact your driver. This email address does not accept replies.'
    store=pos_settings(c)['store']
    subject=CUSTOMER_STATUS_EMAILS[event]+' — '+store
    return dict(subject=subject.replace('\r',' ').replace('\n',' '),text=text)


def customer_status_email_transition(c,u,job_id,previous,job):
    previous=previous if isinstance(previous,dict) else {'status':previous}
    status=job.get('status')
    event={'In Route / In Progress':'on_way','Canceled':'canceled','Completed':'completed'}.get(status)
    if dispatch_sms_confirmation_available(job):event='scheduled'
    if not event or (job.get('request') and event!='canceled'):return
    if previous.get('status')==status and not (previous.get('request') and not job.get('request')):return
    first=c.execute('INSERT OR IGNORE INTO reservation_status_emails VALUES(?,?,?,NULL)',(job_id,event,time.time())).rowcount
    if not first:return
    settings=customer_settings(c,'email')
    if not settings['enabled'] or not settings[event+'_enabled']:return
    recipient=customer_reservation_email(c,job_id,job)
    state,detail='pending',''
    try:recipient=customer_email(recipient)
    except Problem:state,detail='skipped','No valid customer email address. No automatic email was sent.'
    # Do not send a second confirmation already accepted or queued by the older workflow.
    if event=='scheduled' and c.execute("SELECT 1 FROM customer_delivery WHERE job=? AND kind='confirmation' AND status IN ('pending','sending','sent','uncertain')",(job_id,)).fetchone():return
    payload=customer_status_email_message(c,job_id,job,event) if state=='pending' else dict(subject=CUSTOMER_STATUS_EMAILS[event],text='')
    payload['appointment']={key:job.get(key,'') for key in ('customer','type','start','end','address')}
    fingerprint=hashlib.sha256(('appointment:'+job_id+':'+event).encode()).hexdigest()
    now=time.time()
    delivery=c.execute('''INSERT INTO customer_delivery(job,kind,fingerprint,recipient,due,status,body,error,updated)
        VALUES(?,?,?,?,?,?,?,?,?)''',(job_id,'appointment_'+event,fingerprint,recipient,now,state,json.dumps(payload),detail,now)).lastrowid
    c.execute('UPDATE reservation_status_emails SET delivery=? WHERE job=? AND event=?',(delivery,job_id,event))
    dispatch_sms_audit(c,u['name'],'Appointment '+event+' email '+('queued' if state=='pending' else 'skipped: no valid email'),job_id)


def customer_status_email_problem(c,row):
    if not row['kind'].startswith('appointment_'):return ''
    event=row['kind'][len('appointment_'):]
    if event not in CUSTOMER_STATUS_EMAILS:return 'Unsupported appointment email.'
    saved=c.execute('SELECT body FROM jobs WHERE id=?',(row['job'],)).fetchone()
    if not saved:return 'Appointment was removed before this email was sent.'
    job=json.loads(saved['body']);payload=json.loads(row['body'])
    if not customer_settings(c,'email')[event+'_enabled']:return 'Automatic emails for this status were turned off.'
    expected={'on_way':'In Route / In Progress','completed':'Completed','canceled':'Canceled'}.get(event)
    if (event=='scheduled' and not dispatch_sms_confirmation_available(job)) or (expected and job.get('status')!=expected) or (job.get('request') and event!='canceled'):
        return 'Appointment status changed before this email was sent.'
    if payload.get('appointment')!={key:job.get(key,'') for key in ('customer','type','start','end','address')}:
        return 'Appointment details changed before this email was sent.'
    if row['recipient'].casefold()!=customer_reservation_email(c,row['job'],job).casefold():
        return 'Customer email changed before this message was sent.'
    return ''

def customer_roundup_amount(cart):
    if cart.get('payments') or not cart.get('lines') or cart.get('held') or cart.get('total',0)<=0 or any(l.get('donation') for l in cart['lines']):return 0
    return (-cart['total'])%100

def customer_prompt_state(c,token,cart_id,d):
    # Called only after the display's staff/terminal ownership checks succeed.
    key=hashlib.sha256(str(token).encode()).hexdigest()
    c.execute('DELETE FROM customer_checkout_prompts WHERE expires<?',(time.time(),))
    if cart_id:
        current=c.execute("SELECT revision FROM pos_carts WHERE id=? AND status='open'",(cart_id,)).fetchone()
        if current:c.execute('INSERT INTO retail_checkout_views VALUES(?,?,?,?,?) ON CONFLICT(token_hash) DO UPDATE SET cart=excluded.cart,revision=excluded.revision,method=excluded.method,expires=excluded.expires',(key,cart_id,current[0],'credit' if d.get('payment_method')=='credit' else 'cash',time.time()+8))
    prompt=d.get('roundup')
    if not prompt or not cart_id or d.get('sale'):
        c.execute('DELETE FROM customer_checkout_prompts WHERE token_hash=?',(key,));return
    if not isinstance(prompt,dict):raise Problem('Invalid checkout prompt.')
    row=c.execute("SELECT * FROM pos_carts WHERE id=? AND status='open'",(cart_id,)).fetchone()
    if not row:return
    cart=pos_cart(row);amount=customer_roundup_amount(cart)
    if prompt.get('revision')!=cart['revision'] or not amount or not thrift_settings(c)['donations']:
        c.execute('DELETE FROM customer_checkout_prompts WHERE token_hash=?',(key,));return
    theme={};supplied_theme=prompt.get('theme') or {}
    if not isinstance(supplied_theme,dict):raise Problem('Invalid checkout colors.')
    for name,value in supplied_theme.items():
        if name in ('surface','text','muted','accent','on-accent','border') and isinstance(value,str) and re.fullmatch(r'#[0-9a-fA-F]{6}|rgb\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}\s*\)',value):theme[name]=value
    body=dict(cart=cart_id,revision=cart['revision'],amount=amount,total=cart['total']+amount,theme=theme)
    c.execute('INSERT INTO customer_checkout_prompts VALUES(?,?,?,?,?) ON CONFLICT(token_hash) DO UPDATE SET cart=excluded.cart,revision=excluded.revision,expires=excluded.expires,body=excluded.body',(key,cart_id,cart['revision'],time.time()+8,json.dumps(body)))

def customer_prompt(c,token,cart):
    key=hashlib.sha256(str(token).encode()).hexdigest()
    row=c.execute('SELECT * FROM customer_checkout_prompts WHERE token_hash=? AND cart=? AND revision=? AND expires>?',(key,cart['id'],cart['revision'],time.time())).fetchone()
    if row and customer_roundup_amount(cart) and thrift_settings(c)['donations']:
        body=json.loads(row['body']);choice=c.execute('SELECT choice FROM retail_roundup_choices WHERE cart=? AND revision=?',(cart['id'],cart['revision'])).fetchone()
        if choice:body['choice']=bool(choice[0])
        return body
    return None

def customer_settings(c,kind):
    row=c.execute('SELECT * FROM customer_settings WHERE kind=?',(kind,)).fetchone()
    settings=dict(CUSTOMER_DEFAULTS[kind])
    if row:settings.update(json.loads(row['body']))
    settings['revision']=row['revision'] if row else 0
    return settings

def customer_email(value):
    if not isinstance(value,str) or len(value)>254 or not re.fullmatch(r'[^\s<>@,;]+@[^\s<>@,;]+\.[^\s<>@,;]+',value):raise Problem('Enter one valid email address.')
    return value.strip()

def customer_email_cipher(c,create=False):
    path=DATA/'customer-email-encryption.key'
    if not path.exists():
        row=c.execute('SELECT credentials FROM customer_email_connection WHERE id=1').fetchone()
        if not create or (row and row['credentials']):
            raise Problem('The outgoing email encryption key is missing. Restore the matching key from the server backup.',503)
        try:
            with path.open('xb') as stream:stream.write(Fernet.generate_key())
            try:os.chmod(path,0o600)
            except OSError:pass
        except FileExistsError:pass
    try:return Fernet(path.read_bytes())
    except (ValueError,TypeError):raise Problem('The outgoing email key is invalid. Restore the matching server backup.',503) from None

def customer_email_credential(c):
    row=c.execute('SELECT credentials FROM customer_email_connection WHERE id=1').fetchone()
    if not row or not row['credentials']:return None
    try:return json.loads(customer_email_cipher(c).decrypt(row['credentials']))
    except (InvalidToken,ValueError,UnicodeError):raise Problem('The outgoing email credential cannot be opened. Restore its matching server backup.',503) from None

def customer_password(c=None):
    # A saved credential takes precedence over the legacy server environment.
    # Neither form is ever returned by an API or included in an audit entry.
    if c is None:
        with connect() as connection:return customer_password(connection)
    credential=customer_email_credential(c)
    if credential:
        if credential['sender'].lower()!=customer_settings(c,'email')['sender'].lower():raise Problem('The sending address changed. Save and verify its Google app password in the survey email connection.',400)
        return credential['app_password']
    return os.environ.get('COASTYOUTH_GMAIL_APP_PASSWORD','').replace(' ','')

def customer_ready(c):
    s=customer_settings(c,'email')
    try:return bool(s['sender'] and customer_password(c))
    except Problem:return False

def customer_email_public(c):
    row=c.execute('SELECT revision,verified_at FROM customer_email_connection WHERE id=1').fetchone()
    settings=customer_settings(c,'email')
    return dict(revision=row['revision'] if row else 0,settings_revision=settings['revision'],
        sender=settings['sender'],sender_name=settings['sender_name'],ready=customer_ready(c),
        verified_at=row['verified_at'] if row else 0)

def customer_email_require_admin(handler):
    u=handler.user()
    if not u['admin']:raise Problem('Administrator access is required to connect the outgoing email account.',403)
    local=handler.client_address[0] in ('127.0.0.1','::1') and not any(handler.headers.get(h) for h in ('X-Forwarded-For','X-Forwarded-Proto','CF-Connecting-IP'))
    if handler.external_scheme()!='https' and not local:
        raise Problem('Open OFFICE through https://operations.coastyfc.com or directly on the server to enter the email credential securely.',403)
    if RESTART or STOPPING or MAINTENANCE_APPLYING:raise Problem('Wait for the server update to finish before changing email settings.',503)
    flow_guard(handler)
    return u

def customer_email_verify(sender,secret):
    # Authentication only: this check never sends a message.
    with smtplib.SMTP('smtp.gmail.com',587,timeout=15) as smtp:
        smtp.ehlo();smtp.starttls(context=ssl.create_default_context());smtp.ehlo();smtp.login(sender,secret)

def customer_email_connection_post(handler,data):
    with LOCK,connect() as c:
        customer_email_require_admin(handler)
        current=customer_email_public(c)
        for key in ('revision','settings_revision'):
            if type(data.get(key)) is not int or data[key]!=current[key]:raise Problem('Outgoing email settings changed. Refresh before saving.',409)
        sender=customer_email(data.get('sender',''))
        name=customer_text(data.get('sender_name',''),'sender name',160)
        if not name or any(ch in name for ch in '\r\n'):raise Problem('Enter a sender name on one line.')
        supplied=data.get('app_password','')
        if not isinstance(supplied,str):raise Problem('Enter the 16-letter Google app password.')
        secret=supplied.replace(' ','')
        if secret and not re.fullmatch('[A-Za-z]{16}',secret):raise Problem('Enter the 16-letter Google app password, not your normal account password.')
        if not secret:
            if sender.lower()!=current['sender'].lower():raise Problem('Enter an app password for the new sending address.')
            secret=customer_password(c)
        if not secret:raise Problem('Enter the 16-letter Google app password.')
    try:customer_email_verify(sender,secret)
    except smtplib.SMTPAuthenticationError:raise Problem('Gmail did not accept this address and app password. Check them and try again.',400) from None
    except Exception:raise Problem('Could not verify the Gmail connection. Settings were not changed. Try again shortly.',503) from None
    with LOCK,connect() as c:
        u=customer_email_require_admin(handler)
        latest=customer_email_public(c)
        if any(latest[key]!=current[key] for key in ('revision','settings_revision')):raise Problem('Outgoing email settings changed during verification. Refresh and try again.',409)
        packed=customer_email_cipher(c,create=True).encrypt(json.dumps(dict(sender=sender,app_password=secret)).encode())
        c.execute('INSERT INTO customer_email_connection VALUES(1,?,?,?) ON CONFLICT(id) DO UPDATE SET revision=excluded.revision,credentials=excluded.credentials,verified_at=excluded.verified_at',(current['revision']+1,packed,time.time()))
        settings=customer_settings(c,'email');settings.pop('revision',None)
        settings.update(sender=sender,sender_name=name)
        c.execute('INSERT INTO customer_settings VALUES(?,?,?) ON CONFLICT(kind) DO UPDATE SET revision=excluded.revision,body=excluded.body',('email',current['settings_revision']+1,json.dumps(settings)))
        dispatch_sms_audit(c,u['name'],'Outgoing Gmail connection verified; no email sent','')
        return handler.send(customer_email_public(c))

def customer_text(value,label,limit=2000):
    if not isinstance(value,str) or len(value)>limit:raise Problem('Invalid '+label+'.')
    return value.strip()

def customer_fingerprint(job,contact):
    fields={k:job.get(k,'') for k in ('customer','type','start','end','address','status')}
    return hashlib.sha256(json.dumps([fields,contact['email']],sort_keys=True).encode()).hexdigest()

def customer_message(c,job,kind):
    settings=customer_settings(c,'email')
    fields={k:str(job.get(k,'')) for k in ('customer','type','start','end','address')}
    fields['store']=pos_settings(c)['store']
    def render(template):
        return re.sub(r'\{(customer|type|start|end|address|store)\}',lambda m:fields[m[1]],template)
    return {'subject':render(settings[kind+'_subject']).replace('\r',' ').replace('\n',' '),'text':render(settings[kind+'_body'])}

def customer_schedule(c,now=None):
    now=time.time() if now is None else now
    settings=customer_settings(c,'email')
    for contact in c.execute('SELECT * FROM reservation_contacts').fetchall():
        row=c.execute('SELECT body FROM jobs WHERE id=?',(contact['job'],)).fetchone()
        job=json.loads(row[0]) if row else None
        valid=job and not job.get('request') and job.get('status')=='Scheduled'
        try:start=dt.datetime.fromisoformat(job['start']).timestamp() if valid else 0
        except (ValueError,KeyError,TypeError):start=0
        try:customer_email(contact['email'])
        except Problem:start=0
        signature=customer_fingerprint(job,contact) if valid else 'inactive'
        signature+=f":{contact['confirmations']}:{contact['reminders']}"
        version=c.execute('SELECT * FROM reservation_message_versions WHERE job=?',(contact['job'],)).fetchone()
        generation=version['generation'] if version else 0
        if not version or version['signature']!=signature:
            generation+=1
            c.execute('INSERT INTO reservation_message_versions VALUES(?,?,?) ON CONFLICT(job) DO UPDATE SET signature=excluded.signature,generation=excluded.generation',(contact['job'],signature,generation))
        fingerprint=hashlib.sha256(f'{signature}:{generation}'.encode()).hexdigest() if valid else ''
        c.execute("UPDATE customer_delivery SET status='canceled',error='Reservation or communication preference changed',updated=? WHERE job=? AND kind IN ('confirmation','reminder') AND status IN ('pending','failed','blocked','uncertain') AND (fingerprint<>? OR due>=? OR ?=0)",(now,contact['job'],fingerprint,start,int(start>now)))
        for kind,enabled in [('confirmation',contact['confirmations']),('reminder',contact['reminders'])]:
            if not enabled or start<=now:
                c.execute("UPDATE customer_delivery SET status='canceled',updated=? WHERE job=? AND kind=? AND status IN ('pending','failed','blocked','uncertain')",(now,contact['job'],kind));continue
            # Once-per-appointment status confirmations replace new legacy
            # confirmation enrollment. Keep existing delivery history and reminders.
            if kind=='confirmation' and settings['scheduled_enabled']:continue
            due=now if kind=='confirmation' else start-settings['reminder_hours']*3600
            c.execute("INSERT OR IGNORE INTO customer_delivery(job,kind,fingerprint,recipient,due,status,body,updated) VALUES(?,?,?,?,?,'pending',?,?)",(contact['job'],kind,fingerprint,contact['email'],due,json.dumps(customer_message(c,job,kind)),now))
            c.execute("UPDATE customer_delivery SET body=? WHERE job=? AND kind=? AND fingerprint=? AND status='pending'",(json.dumps(customer_message(c,job,kind)),contact['job'],kind,fingerprint))
            if kind=='reminder':c.execute("UPDATE customer_delivery SET due=? WHERE job=? AND kind='reminder' AND fingerprint=? AND status='pending'",(due,contact['job'],fingerprint))

def customer_smtp(sender,password,recipient,subject,body,message_id,sender_name=""):
    message=EmailMessage();message['From']=formataddr((sender_name,sender));message['To']=recipient;message['Subject']=subject;message['Message-ID']=message_id;message.set_content(body)
    with smtplib.SMTP('smtp.gmail.com',587,timeout=20) as smtp:
        smtp.ehlo();smtp.starttls(context=ssl.create_default_context());smtp.ehlo();smtp.login(sender,password)
        smtp.send_message(message)

def customer_delivery_tick():
    # Claim under the shared lock, then send outside it so checkout stays responsive.
    with LOCK,connect() as c:
        if STOPPING or (UPDATE_FLOW and UPDATE_FLOW.get('phase') in ('installing','restarting')):return
        customer_schedule(c)
        settings=customer_settings(c,'email')
        if not settings['enabled'] or not customer_ready(c):return
        row=c.execute("SELECT * FROM customer_delivery WHERE status='pending' AND due<=? ORDER BY due,id LIMIT 1",(time.time(),)).fetchone()
        if not row:return
        problem=customer_status_email_problem(c,row)
        if problem:
            c.execute("UPDATE customer_delivery SET status='canceled',error=?,updated=? WHERE id=?",(problem,time.time(),row['id']))
            return
        sending_password=customer_password(c)
        ident=row['id'];payload=json.loads(row['body'])
        c.execute("UPDATE customer_delivery SET status='sending',updated=? WHERE id=?",(time.time(),ident))
    try:
        customer_smtp(settings['sender'],sending_password,row['recipient'],payload['subject'],payload['text'],f'<coastyouth-reservation-{ident}-{row["fingerprint"][:16]}@{settings["sender"].split("@")[1]}>',settings['sender_name'])
        status,error='sent','Accepted by Gmail; inbox delivery is not guaranteed.'
    except smtplib.SMTPAuthenticationError:status,error='failed','Gmail authentication failed. Check the server app password and account policy.'
    except smtplib.SMTPRecipientsRefused:status,error='failed','Gmail refused the recipient address.'
    except Exception:status,error='uncertain','Delivery could not be confirmed. Check Gmail Sent before retrying to avoid duplicate mail.'
    with LOCK,connect() as c:c.execute('UPDATE customer_delivery SET status=?,error=?,updated=? WHERE id=?',(status,error,time.time(),ident))

def customer_worker():
    with LOCK,connect() as c:c.execute("UPDATE customer_delivery SET status='uncertain',error='Server restarted during delivery. Check Gmail Sent before retrying.' WHERE status='sending'")
    with LOCK,connect() as c:c.execute("UPDATE hr_mail SET status='uncertain',error='Server restarted during delivery. Check Gmail Sent before replacing the invitation.' WHERE status='sending'")
    with LOCK,connect() as c:c.execute("UPDATE appointment_survey_mail SET status='uncertain',detail='Server restarted during delivery. Check Gmail Sent before retrying.',updated=? WHERE status='sending'",(time.time(),))
    while not STOPPING:
        try:
            customer_delivery_tick()
            hr_mail_tick()
            survey_delivery_tick()
        except Exception:pass
        time.sleep(10)

def customer_get(c,u,path,query):
    if path=='customer-settings':
        if not has_permission(u,'manage_pos'):raise Problem('Manage POS permission required.',403)
        profile=stores_profile(c,query['store_id'][0]) if query.get('store_id') else None
        sample=dict(customer='Sample customer',type='Pickup',start='2099-06-01T09:00',end='2099-06-01T10:00',address='123 Sample Street',status='Completed')
        previews={event:customer_status_email_message(c,'',sample,event,preview=True) for event in CUSTOMER_STATUS_EMAILS}
        previews['canceled_store']=customer_status_email_message(c,'',dict(sample,cancellation_reason='store'),'canceled',preview=True)
        return dict(receipt=dict(profile['receipt'],revision=profile['revision']) if profile else customer_settings(c,'receipt'),email=customer_settings(c,'email'),display=customer_settings(c,'display'),gmail_ready=customer_ready(c),appointment_previews=previews,server_time=dt.datetime.now().astimezone().isoformat())
    if path=='reservation-messages':
        if not has_permission(u,'manage_pos') or not has_permission(u,'view_schedule'):raise Problem('POS settings and schedule permissions required.',403)
        customer_schedule(c)
        jobs=[]
        for r in c.execute('SELECT * FROM jobs ORDER BY id'):
            j=json.loads(r['body']);contact=c.execute('SELECT * FROM reservation_contacts WHERE job=?',(r['id'],)).fetchone()
            jobs.append(dict(id=r['id'],customer=j.get('customer',''),start=j.get('start',''),status=j.get('status',''),email=customer_reservation_email(c,r['id'],j),contact=dict(contact) if contact else None))
        return dict(jobs=jobs,deliveries=[dict(r,body=json.loads(r['body'])) for r in c.execute("SELECT * FROM customer_delivery WHERE kind<>'receipt' ORDER BY id DESC LIMIT 100")],enabled=customer_settings(c,'email')['enabled'],scheduled_enabled=customer_settings(c,'email')['scheduled_enabled'],gmail_ready=customer_ready(c))
    return None

def customer_post(handler,c,u,path,d,finish):
    if path=='customer-settings-save':
        if not has_permission(u,'manage_pos'):raise Problem('Manage POS permission required.',403)
        kind=d.get('kind')
        if kind not in CUSTOMER_DEFAULTS:raise Problem('Choose receipt, email or display settings.')
        if kind=='email' and not u['admin']:raise Problem('Administrator access required for email delivery settings.',403)
        profile=stores_profile(c,d['store_id']) if kind=='receipt' and d.get('store_id') else None
        old=dict(profile['receipt'],revision=profile['revision']) if profile else customer_settings(c,kind)
        if d.get('revision')!=old['revision']:raise Problem('Settings changed. Reopen this screen before saving.',409)
        body={}
        for key,default in CUSTOMER_DEFAULTS[kind].items():
            value=d.get(key,old.get(key,default))
            if type(default) is bool:
                if type(value) is not bool:raise Problem('Choose '+key+'.')
                body[key]=value
            elif type(default) is int:body[key]=pos_int(value,key,1,168)
            else:body[key]=customer_text(value,key,280000 if key=='logo' else 2000)
        if kind=='receipt' and body['logo']:
            if not re.fullmatch(r'data:image/(png|jpeg);base64,[A-Za-z0-9+/=]+',body['logo']):raise Problem('Choose a PNG or JPEG logo smaller than 200 KB.')
            raw=base64.b64decode(body['logo'].split(',')[1],validate=True)
            if len(raw)>200000 or not (raw.startswith(b'\x89PNG\r\n\x1a\n') or raw.startswith(b'\xff\xd8\xff')):raise Problem('Invalid receipt logo.')
        if kind=='email':
            if body['sender']:body['sender']=customer_email(body['sender'])
            for key in ('confirmation_subject','reminder_subject','sender_name'):
                if '\n' in body[key] or '\r' in body[key] or len(body[key])>160:raise Problem('Use a single line for email names and subjects.')
            for key in ('confirmation_subject','confirmation_body','reminder_subject','reminder_body'):
                if not body[key]:raise Problem('Email templates cannot be blank.')
                if re.search(r'\{(?!customer\}|type\}|start\}|end\}|address\}|store\})[^}]*\}',body[key]):raise Problem('Use only the listed template fields.')
            if body['enabled'] and not (body['sender'] and customer_password()):raise Problem('Configure the Gmail app password on the server before enabling delivery.')
        if kind=='display' and (not body['welcome'] or not body['thanks']):raise Problem('Enter welcome and thank-you messages.')
        if profile:
            record={k:v for k,v in profile.items() if k not in ('id','revision')};record['receipt']=body
            c.execute('INSERT INTO retail_stores VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET revision=excluded.revision,body=excluded.body',(profile['id'],profile['revision']+1,json.dumps(record)))
            return finish(dict(settings=dict(body,revision=profile['revision']+1)),'Changed store receipt branding')
        c.execute('INSERT INTO customer_settings VALUES(?,?,?) ON CONFLICT(kind) DO UPDATE SET revision=excluded.revision,body=excluded.body',(kind,old['revision']+1,json.dumps(body)))
        if kind=='display' and not body['enabled']:c.execute('DELETE FROM customer_displays')
        return finish(dict(settings=customer_settings(c,kind)),'Changed customer '+kind+' settings')
    if path in ('reservation-contact','reservation-preview','delivery-retry'):
        if not has_permission(u,'manage_pos') or not has_permission(u,'view_schedule'):raise Problem('POS settings and schedule permissions required.',403)
        if path=='delivery-retry':
            row=c.execute('SELECT * FROM customer_delivery WHERE id=?',(pos_int(d.get('id'),'message',1),)).fetchone()
            if not row or row['kind']=='receipt' or row['status'] not in ('failed','uncertain'):raise Problem('Only failed or uncertain messages may be retried.',409)
            if d.get('checked_sent') is not True:raise Problem('Check Gmail Sent before confirming a retry.')
            customer_schedule(c)
            current=c.execute('SELECT status FROM customer_delivery WHERE id=?',(row['id'],)).fetchone()[0]
            if current not in ('failed','uncertain'):raise Problem('The reservation changed; this message is no longer current.',409)
            problem=customer_status_email_problem(c,row)
            if problem:raise Problem(problem+' This message cannot be retried.',409)
            c.execute("UPDATE customer_delivery SET status='pending',error='',updated=? WHERE id=?",(time.time(),row['id']))
            return finish({'ok':True},'Authorized reservation message retry')
        jid=pos_text(d.get('job'),'a reservation',64);row=c.execute('SELECT * FROM jobs WHERE id=?',(jid,)).fetchone()
        if not row:raise Problem('Reservation no longer exists.',404)
        job=json.loads(row['body'])
        if path=='reservation-preview':
            kind=d.get('kind')
            if kind=='scheduled':return finish(customer_status_email_message(c,jid,job,'scheduled',preview=True),'Previewed reservation message')
            if kind not in ('confirmation','reminder'):raise Problem('Choose a message type.')
            return finish(customer_message(c,job,kind),'Previewed reservation message')
        old=c.execute('SELECT * FROM reservation_contacts WHERE job=?',(jid,)).fetchone()
        if d.get('revision')!=(old['revision'] if old else 0):raise Problem('Communication preferences changed. Refresh first.',409)
        email=customer_email(d.get('email'))
        if any(type(d.get(k)) is not bool for k in ('confirmations','reminders')):raise Problem('Choose confirmation and reminder preferences.')
        c.execute('INSERT INTO reservation_contacts VALUES(?,?,?,?,?) ON CONFLICT(job) DO UPDATE SET email=excluded.email,confirmations=excluded.confirmations,reminders=excluded.reminders,revision=excluded.revision',(jid,email,int(d['confirmations']),int(d['reminders']),(old['revision'] if old else 0)+1))
        customer_schedule(c)
        return finish({'ok':True},'Changed reservation communication preferences '+jid)
    if path=='display-pair':
        if not customer_settings(c,'display')['enabled']:raise Problem('Enable the customer display in OFFICE first.')
        token=secrets.token_urlsafe(32);key=hashlib.sha256(token.encode()).hexdigest();connection=connection_key(handler)
        c.execute('DELETE FROM customer_displays WHERE owner=? AND connection=?',(u['receipt_owner'],connection))
        c.execute('INSERT INTO customer_displays VALUES(?,?,?,?,?,NULL,NULL)',(key,u['receipt_owner'],connection,time.time()+43200,time.time()))
        return finish({'token':token,'path':'/customer-display#'+token},'Paired customer checkout display')
    if path=='display-state':
        token=d.get('token','');key=hashlib.sha256(str(token).encode()).hexdigest();row=c.execute('SELECT * FROM customer_displays WHERE token_hash=? AND owner=? AND connection=?',(key,u['receipt_owner'],connection_key(handler))).fetchone()
        if not row or row['expires']<time.time():raise Problem('Customer display pairing expired. Pair again.',404)
        cart=d.get('cart');sale=d.get('sale')
        if cart and not c.execute('SELECT 1 FROM pos_carts WHERE id=? AND owner=?',(cart,u['receipt_owner'])).fetchone():raise Problem('Sale not available.',403)
        if sale and not c.execute('SELECT 1 FROM pos_sales WHERE id=? AND owner=?',(sale,u['receipt_owner'])).fetchone():raise Problem('Receipt not available.',403)
        customer_prompt_state(c,token,cart,d)
        c.execute('UPDATE customer_displays SET cart=?,sale=?,heartbeat=? WHERE token_hash=?',(cart,sale,time.time(),key))
        choice=checkout_display_choice(c,token,cart);c.commit()
        return handler.send({'ok':True,'roundup_choice':choice})
    return None

def customer_display(c,token):
    configured=devices_display(c,token)
    if configured is not None:return configured
    key=hashlib.sha256(token.encode()).hexdigest();row=c.execute('SELECT * FROM customer_displays WHERE token_hash=?',(key,)).fetchone()
    if not row or row['expires']<time.time() or not customer_settings(c,'display')['enabled']:raise Problem('Display pairing expired or disabled.',404)
    settings=customer_settings(c,'display');result={'state':'idle','welcome':settings['welcome'],'thanks':settings['thanks'],'store':pos_settings(c)['store']}
    if time.time()-row['heartbeat']>30:return result
    if row['sale']:
        sale=c.execute('SELECT body FROM pos_sales WHERE id=?',(row['sale'],)).fetchone()
        if sale:
            data=json.loads(sale[0]);at=dt.datetime.fromisoformat(data['at']).timestamp()
            if time.time()-at<20:result.update(checkout_amounts(data),state='paid',change=data.get('change',0))
        return result
    cart=c.execute("SELECT * FROM pos_carts WHERE id=? AND status='open'",(row['cart'],)).fetchone()
    if cart:
        data=pos_cart(cart)
        if not data.get('held'):
            result.update(state='sale',**checkout_display_view(c,token,data))
            result['donation_prompt']='Would you like to round up or add a donation? Please tell your cashier.' if thrift_settings(c)['donations'] and not any(l.get('donation') for l in data['lines']) else ''
            result['roundup']=customer_prompt(c,token,data)
            if data.get('adjustment'):result['adjustment']={k:data['adjustment'][k] for k in ('mode','amount')}
    return result
