"""Store separation and optional programs. Embedded for legacy server updates.

Legacy records have an implicit thrift-mart scope; no historical row is rewritten.
Currency is integer cents and entered pounds are integer thousandths.
"""
def stores_init(c):
    c.executescript('''
CREATE TABLE IF NOT EXISTS studio_catalog(id INTEGER PRIMARY KEY,revision INTEGER NOT NULL,body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS studio_assets(path TEXT PRIMARY KEY,body BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS studio_requests(id INTEGER PRIMARY KEY REFERENCES web_print_requests(id),intent TEXT,email TEXT,status TEXT DEFAULT 'New',note TEXT DEFAULT '',revision INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS web_print_requests(id INTEGER PRIMARY KEY,request_key TEXT UNIQUE NOT NULL,digest TEXT NOT NULL,created TEXT NOT NULL,items TEXT NOT NULL,contact TEXT NOT NULL,stage INTEGER NOT NULL DEFAULT 0,revision INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS web_print_art(id INTEGER PRIMARY KEY,request INTEGER NOT NULL REFERENCES web_print_requests(id),design INTEGER NOT NULL,format TEXT NOT NULL,content BLOB NOT NULL);
CREATE INDEX IF NOT EXISTS web_print_art_request ON web_print_art(request);
CREATE TABLE IF NOT EXISTS print_tickets(sale INTEGER PRIMARY KEY REFERENCES pos_sales(id),created TEXT NOT NULL,items TEXT NOT NULL,stage INTEGER NOT NULL DEFAULT 0,revision INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS print_ticket_stage ON print_tickets(stage,sale);
CREATE TABLE IF NOT EXISTS retail_stores(id TEXT PRIMARY KEY,revision INTEGER NOT NULL,body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS retail_terminal_stores(terminal TEXT PRIMARY KEY,store TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS retail_programs(id INTEGER PRIMARY KEY CHECK(id=1),revision INTEGER NOT NULL,body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS retail_point_allocations(point INTEGER NOT NULL,store TEXT NOT NULL,amount INTEGER NOT NULL,PRIMARY KEY(point,store));
CREATE TABLE IF NOT EXISTS retail_reward_sources(sale INTEGER NOT NULL,store TEXT NOT NULL,earned INTEGER NOT NULL,redeemed INTEGER NOT NULL,PRIMARY KEY(sale,store));
CREATE TRIGGER IF NOT EXISTS retail_point_allocations_no_update BEFORE UPDATE ON retail_point_allocations BEGIN SELECT RAISE(ABORT,'Reward allocations are immutable'); END;
CREATE TRIGGER IF NOT EXISTS retail_point_allocations_no_delete BEFORE DELETE ON retail_point_allocations BEGIN SELECT RAISE(ABORT,'Reward allocations are immutable'); END;
CREATE TRIGGER IF NOT EXISTS retail_reward_sources_no_update BEFORE UPDATE ON retail_reward_sources BEGIN SELECT RAISE(ABORT,'Reward sources are immutable'); END;
CREATE TRIGGER IF NOT EXISTS retail_reward_sources_no_delete BEFORE DELETE ON retail_reward_sources BEGIN SELECT RAISE(ABORT,'Reward sources are immutable'); END;
CREATE TABLE IF NOT EXISTS retail_members(customer INTEGER PRIMARY KEY,card TEXT UNIQUE,birthday TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS retail_birthdays(customer INTEGER NOT NULL,store TEXT NOT NULL,year INTEGER NOT NULL,sale INTEGER NOT NULL,PRIMARY KEY(customer,store,year));
CREATE TABLE IF NOT EXISTS retail_gifts(account INTEGER PRIMARY KEY,code TEXT NOT NULL UNIQUE,store TEXT NOT NULL,sale INTEGER NOT NULL,amount INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS retail_cash_advances(id INTEGER PRIMARY KEY AUTOINCREMENT,request TEXT NOT NULL UNIQUE,employee TEXT NOT NULL,employee_name TEXT NOT NULL,actor TEXT NOT NULL,actor_name TEXT NOT NULL,store TEXT NOT NULL,store_name TEXT NOT NULL,terminal TEXT NOT NULL,terminal_name TEXT NOT NULL,drawer INTEGER,drawer_event INTEGER UNIQUE,at TEXT NOT NULL,amount INTEGER NOT NULL CHECK(amount>0),reason TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS retail_cash_advance_store ON retail_cash_advances(store,at);
CREATE INDEX IF NOT EXISTS retail_cash_advance_employee ON retail_cash_advances(employee,at);
CREATE TRIGGER IF NOT EXISTS retail_cash_advances_no_update BEFORE UPDATE ON retail_cash_advances BEGIN SELECT RAISE(ABORT,'Employee cash advance history is immutable'); END;
CREATE TRIGGER IF NOT EXISTS retail_cash_advances_no_delete BEFORE DELETE ON retail_cash_advances BEGIN SELECT RAISE(ABORT,'Employee cash advance history is immutable'); END;
CREATE TABLE IF NOT EXISTS retail_drawers(id INTEGER PRIMARY KEY,terminal TEXT NOT NULL,store TEXT NOT NULL,opened TEXT NOT NULL,actor TEXT NOT NULL,opening INTEGER NOT NULL,closed TEXT,body TEXT NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS retail_drawer_open ON retail_drawers(terminal) WHERE closed IS NULL;
CREATE TABLE IF NOT EXISTS retail_drawer_events(id INTEGER PRIMARY KEY,drawer INTEGER NOT NULL,at TEXT NOT NULL,actor TEXT NOT NULL,amount INTEGER NOT NULL,reason TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS retail_drawer_events_no_update BEFORE UPDATE ON retail_drawer_events BEGIN SELECT RAISE(ABORT,'Cash history is immutable'); END;
CREATE TRIGGER IF NOT EXISTS retail_drawer_events_no_delete BEFORE DELETE ON retail_drawer_events BEGIN SELECT RAISE(ABORT,'Cash history is immutable'); END;
CREATE TRIGGER IF NOT EXISTS retail_drawer_closed_update BEFORE UPDATE ON retail_drawers WHEN OLD.closed IS NOT NULL BEGIN SELECT RAISE(ABORT,'Closed cash counts are immutable'); END;
CREATE TRIGGER IF NOT EXISTS retail_drawer_no_delete BEFORE DELETE ON retail_drawers BEGIN SELECT RAISE(ABORT,'Cash counts are immutable'); END;
''')

def stores_programs(c):
    row=c.execute('SELECT * FROM retail_programs WHERE id=1').fetchone()
    defaults=dict(drawers=False,gifts=False,membership=False,birthdays=False,birthday_cents=500,loyalty_scope='shared')
    return dict(defaults,**(json.loads(row['body']) if row else {}),revision=row['revision'] if row else 0)

def stores_id(body):return body.get('store_id','thrift-mart')

def stores_profile(c,ident='thrift-mart'):
    row=c.execute('SELECT * FROM retail_stores WHERE id=?',(ident,)).fetchone()
    if row:
        profile=dict(json.loads(row['body']),id=ident,revision=row['revision'])
        # Receipt-only legacy profiles may predate the confirmed shared tax setup.
        if ident=='thrift-mart' and profile.get('tax_bps') is None:
            profile['tax_bps']=pos_settings(c)['tax_bps']
        return profile
    if ident not in ('thrift-mart','binopoly','print-shop'):raise Problem('Store not found.',404)
    legacy=pos_settings(c)
    return dict(id=ident,revision=0,name=(legacy.get('store') or 'Thrift Mart') if ident=='thrift-mart' else ('The Print Shop' if ident=='print-shop' else 'Binopoly'),tax_bps=legacy['tax_bps'] if ident=='thrift-mart' else None,receipt=customer_settings(c,'receipt') if ident=='thrift-mart' else dict(CUSTOMER_DEFAULTS['receipt']))

def stores_list(c):
    ids=['thrift-mart','binopoly','print-shop']+[r[0] for r in c.execute("SELECT id FROM retail_stores WHERE id NOT IN ('thrift-mart','binopoly','print-shop') ORDER BY id")]
    return [stores_profile(c,i) for i in ids]

def stores_terminal(c,device):
    r=c.execute('SELECT t.*,s.store AS store_id FROM retail_terminals t LEFT JOIN retail_terminal_stores s ON s.terminal=t.id WHERE t.device=?',(device or '',)).fetchone()
    return dict(r,store_id=r['store_id'] or 'thrift-mart') if r else None

def stores_terminal_details(c,terminal):
    if not terminal:return None
    terminal=dict(terminal)
    assignment=c.execute('SELECT store FROM retail_terminal_stores WHERE terminal=?',(terminal['id'],)).fetchone()
    profile=stores_profile(c,assignment[0] if assignment else 'thrift-mart')
    return dict(terminal,store_id=profile['id'],store_name=profile['name'])

def stores_assign_terminal(c,terminal,store,previous=None,check_previous=False):
    if devices_removed(c,terminal['id']):raise Problem('This terminal was removed. Restore it in OFFICE before changing its store.',409)
    profile=stores_profile(c,store)
    current=stores_terminal_details(c,terminal)['store_id']
    if check_previous and previous!=current:raise Problem('Assignment changed. Reopen before saving.',409)
    if current==store:return False
    if c.execute('SELECT 1 FROM retail_drawers WHERE terminal=? AND closed IS NULL',(terminal['id'],)).fetchone():raise Problem('Close this terminal’s cash drawer before reassigning it.')
    for row in c.execute("SELECT body FROM pos_carts WHERE status='open'"):
        cart=json.loads(row[0])
        if cart.get('terminal_id')==terminal['id'] or (not cart.get('terminal_id') and cart.get('terminal')==terminal['name']):
            raise Problem('Complete or cancel this terminal’s saved sales before reassigning it.')
    c.execute('INSERT INTO retail_terminal_stores VALUES(?,?) ON CONFLICT(terminal) DO UPDATE SET store=excluded.store',(terminal['id'],profile['id']))
    return True

def stores_context(c,u,d):
    terminal=stores_terminal(c,d.get('device'))
    if terminal:
        if devices_removed(c,terminal['id']):raise Problem('This terminal was removed. Ask an administrator to restore it in OFFICE.',403)
        if not terminal['enabled']:raise Problem('This terminal is disabled.',403)
        return terminal['store_id'],terminal
    ident=d.get('store_id') or 'thrift-mart'
    stores_profile(c,ident)
    if ident!='thrift-mart' and not has_permission(u,'manage_pos'):raise Problem('Register this computer to a store in OFFICE first.',403)
    return ident,None

def stores_settings(c,ident):
    p=stores_profile(c,ident)
    return dict(pos_settings(c),store=p['name'],tax_bps=p['tax_bps'],store_id=ident)

def stores_point_balance(c,customer,store,exclude=None):
    total=0
    for r in c.execute('SELECT p.id,p.amount,s.body FROM thrift_points p LEFT JOIN pos_sales s ON s.id=p.sale WHERE p.customer=?',(customer,)):
        if r['id']==exclude:continue
        parts=c.execute('SELECT store,amount FROM retail_point_allocations WHERE point=?',(r['id'],)).fetchall()
        if parts:total+=sum(p['amount'] for p in parts if p['store']==store)
        elif stores_id(json.loads(r['body']) if r['body'] else {})==store:total+=r['amount']
    return total

def stores_points(c,customer,store):
    if stores_programs(c)['loyalty_scope']=='shared':return c.execute('SELECT COALESCE(SUM(amount),0) FROM thrift_points WHERE customer=?',(customer,)).fetchone()[0]
    return stores_point_balance(c,customer,store)

def stores_reward_allocate(c,sale,ident):
    point=c.execute('SELECT id FROM thrift_points WHERE sale=? AND refund IS NULL',(ident,)).fetchone()
    if not point:return
    store=stores_id(sale);earned=sale.get('loyalty_earned',0);redeemed=sale.get('reward',{}).get('points',0)
    sources={store:[earned,0]};remaining=redeemed
    candidates=[store]+[s['id'] for s in stores_list(c) if s['id']!=store] if stores_programs(c)['loyalty_scope']=='shared' else [store]
    for sid in candidates:
        take=min(remaining,max(0,stores_point_balance(c,sale['customer'],sid,point[0])))
        if take:sources.setdefault(sid,[0,0])[1]+=take;remaining-=take
    if remaining:raise Problem('Reward sources changed. Remove and reapply the reward.',409)
    for sid,(earn,spend) in sources.items():
        c.execute('INSERT INTO retail_reward_sources VALUES(?,?,?,?)',(ident,sid,earn,spend))
        c.execute('INSERT INTO retail_point_allocations VALUES(?,?,?)',(point[0],sid,earn-spend))

def stores_reward_refund(c,result,refund):
    point=c.execute('SELECT id,amount FROM thrift_points WHERE refund=?',(refund,)).fetchone()
    sources=c.execute('SELECT * FROM retail_reward_sources WHERE sale=? ORDER BY store',(result['sale'],)).fetchall()
    if not point or not sources:return
    sale=json.loads(c.execute('SELECT body FROM pos_sales WHERE id=?',(result['sale'],)).fetchone()[0])
    returned=sum(r['subtotal'] for r in retail_refund_state(c,result['sale']))
    merchandise=sum(l['subtotal'] for l in sale['lines'] if not l.get('donation') and not l.get('gift_certificate'))
    earned=sale.get('loyalty_earned',0);redeemed=sale.get('reward',{}).get('points',0)
    reversal=earned-min(earned,max(0,merchandise-returned)//sale.get('loyalty_earn_cents',100))
    restored=redeemed if returned>=merchandise else redeemed*returned//max(1,merchandise)
    shares=retail_allocate(restored,[s['redeemed'] for s in sources]) if restored else [0]*len(sources)
    total=0
    for source,share in zip(sources,shares):
        target=share-(reversal if source['store']==stores_id(sale) else 0)
        prior=c.execute('SELECT COALESCE(SUM(a.amount),0) FROM retail_point_allocations a JOIN thrift_points p ON p.id=a.point WHERE p.sale=? AND p.refund IS NOT NULL AND p.id<>? AND a.store=?',(result['sale'],point[0],source['store'])).fetchone()[0]
        amount=target-prior;total+=amount
        c.execute('INSERT INTO retail_point_allocations VALUES(?,?,?)',(point[0],source['store'],amount))
    if total!=point['amount']:raise Problem('Reward return allocations need review.',409)

def stores_weight(value):
    if not isinstance(value,str) or not re.fullmatch(r'(?:0|[1-9][0-9]{0,3})(?:\.[0-9]{1,3})?',value):raise Problem('Enter pounds with up to three decimal places.')
    whole,_,fraction=value.partition('.')
    return pos_int(int(whole)*1000+int((fraction+'000')[:3]),'weight in pounds',1,9999999)

def stores_weight_line(c,cart,d):
    ident=pos_text(d.get('product'),'an item identifier',32);row=c.execute('SELECT * FROM pos_products WHERE id=?',(ident,)).fetchone()
    if not row:raise Problem('Product not found.',404)
    p=retail_product(c,row);rule=p['rules']
    if rule.get('store_id','thrift-mart')!=stores_id(cart):
        if stores_id(cart)=='thrift-mart' and rule.get('store_id')=='print-shop' and rule.get('shirt'):return None
        raise Problem('This product belongs to another store.')
    if not rule.get('sold_by_weight'):return None
    if d.get('quantity')!=1 or d.get('choices') or d.get('open_price') is not None:raise Problem('Weighed items use one entered weight and their configured price per pound.')
    if not retail_available(rule):raise Problem('Product is not available.',409)
    weight=stores_weight(d.get('weight'));rate=p['display_price'];amount=(weight*rate+500)//1000
    if not 1<=amount<=10000000:raise Problem('The calculated price must be between $0.01 and $100,000.')
    line=dict(pickup_slip=rule.get('pickup_slip',False),product=ident,name=p['name'],category=p['category'],taxable=p['taxable'],price=amount,quantity=1,subtotal=amount,weight_milli=weight,weight_unit='lb',price_per_lb=rate,weight_source='manual',modifiers=[],print_category=rule.get('print_category',''))
    line['promotion']=rule.get('promo_price') is not None and retail_epoch(rule['promo_from'],'promotion')<=time.time()<retail_epoch(rule['promo_until'],'promotion')
    if line['promotion']:line['regular_subtotal']=(weight*p['price']+500)//1000
    return catalog_stamp(c,line,cart['settings']['tax_bps'])

def stores_drawer(c,ident):
    row=c.execute('SELECT * FROM retail_drawers WHERE id=?',(ident,)).fetchone()
    if not row:raise Problem('Cash drawer not found.',404)
    d=dict(row);d.update(json.loads(d.pop('body')))
    if d['closed']:return dict(d,advances=d.get('advances',0))
    sales=[json.loads(r[0]) for r in c.execute('SELECT body FROM pos_sales')]
    refunds=[json.loads(r[0]) for r in c.execute('SELECT body FROM retail_refunds')]
    d['cash_sales']=sum(s.get('cash_paid',s['tender']-s['change']) for s in sales if s.get('drawer_id')==ident and not s.get('payments'))
    payments=[json.loads(r[0]) for r in c.execute('SELECT body FROM retail_checkout_payments')]
    d['cash_sales']+=sum(p['amount'] for p in payments if p.get('drawer_id')==ident and p['method']=='cash' and not p.get('training'))
    d['cash_refunds']=sum(r['cash'] for r in refunds if r.get('drawer_id')==ident)
    d['movements']=sum(r[0] for r in c.execute('SELECT amount FROM retail_drawer_events WHERE drawer=?',(ident,)))
    d['advances']=c.execute('SELECT COALESCE(SUM(amount),0) FROM retail_cash_advances WHERE drawer=?',(ident,)).fetchone()[0]
    d['expected']=d['opening']+d['cash_sales']-d['cash_refunds']+d['movements']
    return d

def stores_donations(sales):
    eligible=[s for s in sales if any(not l.get('donation') and not l.get('gift_certificate') for l in s['lines'])]
    giving=[s for s in eligible if any(l.get('donation') and l['subtotal']>0 for l in s['lines'])]
    total=sum(l['subtotal'] for s in sales for l in s['lines'] if l.get('donation'))
    return dict(total=total,transactions=len(eligible),donors=len(giving),participation=round(100*len(giving)/len(eligible),1) if eligible else None,average=(total+len(giving)//2)//len(giving) if giving else None,per_thousand=(total*1000+len(eligible)//2)//len(eligible) if eligible else None)

def stores_get(c,u,path,q):
    if path=='cash-advance-status':
        request=q.get('request',[''])[0]
        if not re.fullmatch('[0-9a-f]{32}',request):raise Problem('Invalid cash advance reference.')
        row=c.execute('SELECT * FROM retail_cash_advances WHERE request=? AND actor=?',(request,u['receipt_owner'])).fetchone()
        if not row:
            saved=c.execute('SELECT payload,result FROM pos_operations WHERE id=? AND owner=?',(request,u['receipt_owner'])).fetchone()
            if saved and json.loads(saved['payload'])[0]=='cash-advance':
                advance=json.loads(saved['result']).get('advance')
                if advance and advance.get('training'):return dict(advance=advance)
        return dict(advance=dict(row) if row else None)
    if path=='cash-advance-setup':
        context=stores_advance_context(c,u,q.get('device',[''])[0])
        employees=[dict(id=r[0],name=r[1]) for r in c.execute('SELECT p.profile_id,p.name FROM receipt_profiles p JOIN active_users u ON u.name=p.name WHERE p.profile_id<>? ORDER BY p.name COLLATE NOCASE',(u['receipt_owner'],))]
        return dict(context=context,employees=employees)

    if path=='stores':return dict(stores=stores_list(c),programs=stores_programs(c),terminals=retail_config(c)['terminals'],assignments=dict(c.execute('SELECT terminal,store FROM retail_terminal_stores').fetchall()))
    if path=='programs':return dict(programs=stores_programs(c))
    if path=='membership-scan':
        if not stores_programs(c)['membership']:raise Problem('Membership cards are disabled in OFFICE.')
        r=c.execute('SELECT customer FROM retail_members WHERE card=?',(q.get('code',[''])[0].strip(),)).fetchone()
        if not r:raise Problem('Membership card not found.',404)
        return dict(customer=thrift_customer(c,r[0],q.get('store_id',['thrift-mart'])[0]))
    if path=='member':
        thrift_require(u,'manage_pos')
        ident=pos_int(int(q.get('id',['0'])[0]),'customer',1)
        thrift_customer(c,ident)
        r=c.execute('SELECT * FROM retail_members WHERE customer=?',(ident,)).fetchone()
        return dict(member=dict(r) if r else dict(customer=ident,card='',birthday=''),previous=dict(r) if r else None)
    if path=='drawers':
        thrift_require(u,'view_pos_sales')
        return dict(enabled=stores_programs(c)['drawers'],drawers=[stores_drawer(c,r[0]) for r in c.execute('SELECT id FROM retail_drawers ORDER BY id DESC LIMIT 200')])
    if path=='gifts':
        pos_credit_access(u,True)
        return dict(enabled=stores_programs(c)['gifts'],gifts=[dict(r,balance=pos_credit_account(c,r['account'])['balance']) for r in c.execute('SELECT * FROM retail_gifts ORDER BY account DESC')])
    return None

def stores_post(c,u,path,d,finish):
    if path=='cash-advance':return stores_advance_post(c,u,d,finish)
    if path=='store-save':
        thrift_require(u,'manage_pos');ident=pos_text(d.get('id'),'store ID',40);old=stores_profile(c,ident)
        if d.get('revision')!=old['revision']:raise Problem('Store settings changed. Reopen before saving.',409)
        tax=pos_int(d.get('tax_bps'),'tax rate',0,10000)
        if d.get('confirmed') is not True:raise Problem('Confirm this store’s tax rate.')
        receipt=d.get('receipt',{})
        clean={k:customer_text(receipt.get(k,''),k) for k in ('address','phone','footer','policy')}
        logo=receipt.get('logo','')
        if logo and (not isinstance(logo,str) or len(logo)>280000 or not re.fullmatch(r'data:image/(png|jpeg);base64,[A-Za-z0-9+/=]+',logo)):raise Problem('Use a PNG or JPEG logo up to 200 KB.')
        if logo:
            try:raw=base64.b64decode(logo.split(',')[1],validate=True)
            except (ValueError,TypeError):raise Problem('Invalid receipt logo.')
            if len(raw)>200000 or not (raw.startswith(b'\x89PNG\r\n\x1a\n') or raw.startswith(b'\xff\xd8\xff')):raise Problem('Invalid receipt logo.')
        clean['logo']=logo
        body=dict(name=pos_text(d.get('name'),'store name'),tax_bps=tax,receipt=clean)
        c.execute('INSERT INTO retail_stores VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET revision=excluded.revision,body=excluded.body',(ident,old['revision']+1,json.dumps(body)))
        return finish(dict(store=stores_profile(c,ident)),'Store profile saved: '+ident)
    if path=='store-terminal':
        thrift_require(u,'manage_pos');ident=pos_text(d.get('terminal'),'terminal');store=stores_profile(c,d.get('store_id'))['id']
        terminal=c.execute('SELECT * FROM retail_terminals WHERE id=?',(ident,)).fetchone()
        if not terminal:raise Problem('Register this terminal first.')
        if stores_assign_terminal(c,terminal,store,d.get('previous'),True):
            c.execute('UPDATE retail_terminals SET revision=revision+1 WHERE id=?',(ident,))
        return finish(dict(ok=True),'Terminal store assigned')
    if path=='programs-save':
        thrift_require(u,'manage_pos');old=stores_programs(c)
        if d.get('revision')!=old['revision']:raise Problem('Program settings changed. Reopen before saving.',409)
        body={}
        for k in ('drawers','gifts','membership','birthdays'):
            if type(d.get(k)) is not bool:raise Problem('Choose '+k+' status.')
            body[k]=d[k]
        if not body['drawers'] and c.execute('SELECT 1 FROM retail_drawers WHERE closed IS NULL').fetchone():raise Problem('Close open cash drawers before disabling reconciliation.')
        if d.get('loyalty_scope') not in ('shared','store'):raise Problem('Choose loyalty scope.')
        body.update(loyalty_scope=d['loyalty_scope'],birthday_cents=pos_int(d.get('birthday_cents'),'birthday reward',1,100000))
        if body['loyalty_scope']!=old['loyalty_scope'] and any(json.loads(r[0]).get('reward') for r in c.execute("SELECT body FROM pos_carts WHERE status='open'")):raise Problem('Complete or remove rewards on saved sales before changing loyalty scope.')
        c.execute('INSERT INTO retail_programs VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET revision=excluded.revision,body=excluded.body',(old['revision']+1,json.dumps(body)))
        return finish(dict(programs=stores_programs(c)),'Optional retail programs saved')
    if path=='member-save':
        thrift_require(u,'manage_pos');customer=pos_int(d.get('customer'),'customer',1);thrift_customer(c,customer)
        settings=stores_programs(c);card=d.get('card','').strip();birthday=d.get('birthday','')
        if card and (not settings['membership'] or not re.fullmatch(r'[0-9]{8,20}',card)):raise Problem('Enable membership cards and enter an 8–20 digit card number.')
        if birthday:
            if not settings['birthdays']:raise Problem('Birthday rewards are disabled.')
            try:dt.date.fromisoformat('2000-'+birthday)
            except (ValueError,TypeError):raise Problem('Enter birthday as MM-DD. No birth year is needed.')
        old=c.execute('SELECT * FROM retail_members WHERE customer=?',(customer,)).fetchone()
        if d.get('previous')!=(dict(old) if old else None):raise Problem('Member details changed. Reopen before saving.',409)
        if card and c.execute('SELECT 1 FROM retail_members WHERE card=? AND customer<>?',(card,customer)).fetchone():raise Problem('This card belongs to another customer.')
        c.execute('INSERT INTO retail_members VALUES(?,?,?) ON CONFLICT(customer) DO UPDATE SET card=excluded.card,birthday=excluded.birthday',(customer,card or None,birthday))
        return finish(dict(ok=True),'Membership details saved')
    if path in ('drawer-open','drawer-move','drawer-close'):
        thrift_require(u,'manage_pos')
        if not stores_programs(c)['drawers']:raise Problem('Cash-drawer reconciliation is disabled in OFFICE.')
        now=dt.datetime.now().astimezone().isoformat(timespec='seconds')
        if path=='drawer-open':
            t=c.execute('SELECT * FROM retail_terminals WHERE id=?',(d.get('terminal'),)).fetchone()
            if not t or not t['enabled']:raise Problem('Choose an enabled terminal.')
            if c.execute('SELECT 1 FROM retail_drawers WHERE terminal=? AND closed IS NULL',(t['id'],)).fetchone():raise Problem('This terminal already has an open drawer.',409)
            s=c.execute('SELECT store FROM retail_terminal_stores WHERE terminal=?',(t['id'],)).fetchone()
            ident=c.execute('INSERT INTO retail_drawers(terminal,store,opened,actor,opening,body) VALUES(?,?,?,?,?,?)',(t['id'],s[0] if s else 'thrift-mart',now,u['name'],pos_int(d.get('opening'),'opening cash'),json.dumps(dict(terminal_name=t['name'])))).lastrowid
        else:
            ident=pos_int(d.get('id'),'drawer',1);drawer=stores_drawer(c,ident)
            if drawer['closed']:raise Problem('This drawer is already closed.',409)
            reason=pos_text(d.get('reason'),'cash movement or count note',300)
            if path=='drawer-move':
                amount=pos_int(d.get('amount'),'cash movement',1)
                if d.get('direction') not in ('in','out'):raise Problem('Choose cash in or cash out.')
                amount*=1 if d['direction']=='in' else -1
                if drawer['expected']+amount<0:raise Problem('Cash out exceeds expected drawer cash.')
                c.execute('INSERT INTO retail_drawer_events(drawer,at,actor,amount,reason) VALUES(?,?,?,?,?)',(ident,now,u['name'],amount,reason))
            else:
                counted=pos_int(d.get('counted'),'counted cash')
                if d.get('expected')!=drawer['expected']:raise Problem('Drawer activity changed. Refresh before closing.',409)
                body={k:v for k,v in drawer.items() if k not in ('id','terminal','store','opened','actor','opening','closed')}
                body.update(counted=counted,variance=counted-drawer['expected'],closed_by=u['name'],note=reason)
                c.execute('UPDATE retail_drawers SET closed=?,body=? WHERE id=?',(now,json.dumps(body),ident))
        return finish(dict(drawer=stores_drawer(c,ident)),'Cash drawer '+path)
    raise Problem('Unknown store action.')

def stores_cart_action(c,u,cart,path,d,finish):
    settings=stores_programs(c)
    if cart.get('reward') or cart.get('adjustment'):raise Problem('Remove existing rewards or adjustments first.')
    if path=='gift-add':
        if not settings['gifts']:raise Problem('Gift certificate sales are disabled in OFFICE.')
        if len(cart['lines'])>=100:raise Problem('Maximum 100 lines per cart.')
        amount=pos_int(d.get('amount'),'gift certificate value',1,1000000)
        code='GC'+secrets.token_hex(8).upper()
        cart['lines'].append(dict(name='Gift certificate '+code,category='Gift certificates',quantity=1,price=amount,subtotal=amount,tax=0,taxable=False,gift_certificate=code))
    elif path=='birthday-reward':
        if not settings['birthdays'] or not cart.get('customer'):raise Problem('Enable birthday rewards and select a customer first.')
        today=dt.date.today();member=c.execute('SELECT birthday FROM retail_members WHERE customer=?',(cart['customer'],)).fetchone()
        if not member or member[0]!=today.strftime('%m-%d'):raise Problem('This reward is available on the customer’s birthday.')
        scope='shared' if settings['loyalty_scope']=='shared' else stores_id(cart)
        if c.execute("SELECT 1 FROM retail_birthdays WHERE customer=? AND year=? AND (?='shared' OR store=? OR store='shared')",(cart['customer'],today.year,scope,scope)).fetchone():raise Problem('This year’s birthday reward has already been used.')
        targets=[l for l in cart['lines'] if not l.get('donation') and not l.get('gift_certificate') and not l.get('components') and not l.get('tag',{}).get('discount') and not l.get('promotion')]
        amount=min(settings['birthday_cents'],sum(l['subtotal'] for l in targets))
        if amount<=0:raise Problem('Add eligible full-price merchandise before applying the birthday reward.')
        cart['reward_original']=json.loads(json.dumps(cart['lines']))
        for line,part in zip(targets,retail_allocate(amount,[l['subtotal'] for l in targets])):
            line['subtotal']-=part;line['tax']=catalog_tax(line,cart['settings']['tax_bps'])
        cart['reward']=dict(points=0,amount=amount,birthday=True,scope=scope,year=today.year,loyalty_scope=settings['loyalty_scope'])
    retail_save_cart(c,cart)
    retail_event(c,cart['id'],u['name'],path,{})
    return finish(dict(cart=cart),'Optional retail sale updated')

def stores_sale_prepare(c,cart,path):
    p=stores_programs(c)
    gifts=any(l.get('gift_certificate') for l in cart['lines'])
    if gifts and (not p['gifts'] or path!='cash'):raise Problem('Gift certificates require cash payment and must be enabled in OFFICE.')
    if gifts and (cart.get('reward') or cart.get('adjustment')):raise Problem('Gift certificates cannot be discounted.')
    reward=cart.get('reward',{})
    if reward and reward.get('loyalty_scope',p['loyalty_scope'])!=p['loyalty_scope']:raise Problem('Loyalty scope changed. Remove and reapply the reward.')
    if reward.get('birthday'):
        member=c.execute('SELECT birthday FROM retail_members WHERE customer=?',(cart['customer'],)).fetchone()
        today=dt.date.today()
        if not p['birthdays'] or not member or member[0]!=today.strftime('%m-%d') or reward['year']!=today.year:raise Problem('Birthday reward is no longer eligible. Remove it before payment.')
        if c.execute("SELECT 1 FROM retail_birthdays WHERE customer=? AND year=? AND (?='shared' OR store=? OR store='shared')",(cart['customer'],today.year,reward['scope'],reward['scope'])).fetchone():raise Problem('Birthday reward already redeemed.',409)
    if p['drawers']:
        terminal=cart.get('terminal_id')
        row=c.execute('SELECT id FROM retail_drawers WHERE terminal=? AND closed IS NULL',(terminal,)).fetchone()
        if not row:raise Problem('Open this register’s cash drawer before completing sales.')
        cart['drawer_id']=row[0]

PRINT_PICKUP_PATH='/api/print-shop/pickup'
PRINT_ORIGIN='https://yfcprintshop.coastyfc.com'
print_pickup_slots=threading.BoundedSemaphore(2)
print_pickup_rates={}

def receive_print_pickup(handler):
    if handler.headers.get('Origin') not in (PRINT_ORIGIN,handler.external_scheme()+'://'+handler.headers.get('Host','')):raise Problem('Invalid store origin.',403)
    if handler.command=='OPTIONS':return handler.send({})
    n=int(handler.headers.get('Content-Length','0'))
    if not 1<=n<=11500000 or handler.headers.get_content_type()!='application/json':
        raise Problem('Use PNG or JPG artwork totaling at most 8 MB.',413)
    if not print_pickup_slots.acquire(False):raise Problem('Please try again shortly.',429)
    try:
        now=time.monotonic()
        peer=handler.client_address[0]
        if peer in ('127.0.0.1','::1'):peer=handler.headers.get('CF-Connecting-IP',peer)
        with LOCK:
            for ip in list(print_pickup_rates):
                if now-print_pickup_rates[ip][-1]>600:del print_pickup_rates[ip]
            recent=[t for t in print_pickup_rates.get(peer,[]) if now-t<600]
            if len(recent)>=12 or sum(map(len,print_pickup_rates.values()))>=120:
                raise Problem('Too many requests. Please try again later.',429)
            print_pickup_rates[peer]=recent+[now]
        handler.connection.settimeout(45)
        raw=handler.rfile.read(n)
        data=json.loads(raw)
        if not isinstance(data,dict):raise Problem('Invalid request.')
        key=data.get('key')
        if not isinstance(key,str) or not re.fullmatch('[a-f0-9-]{36}',key):raise Problem('Invalid request key.')
        digest=hashlib.sha256(raw).hexdigest()
        cart=data.get('cart')
        if not isinstance(cart,list) or not 1<=len(cart)<=10:raise Problem('Submit up to ten designs.')
        name=pos_text(data.get('name'),'your name',100)
        phone=pos_text(data.get('phone'),'a phone number',30)
        if not re.fullmatch(r'[0-9 ().+-]+',phone) or len(re.sub(r'\D','',phone)) not in (10,11):raise Problem('Enter a valid phone number.')
        notes=str(data.get('notes','')).strip()
        if len(notes)>800:raise Problem('Use at most 800 characters for instructions.')
        import io
        from PIL import Image
        studio=data.get('storefront') is True
        images=[]
        size=0
        for group,entry in enumerate(cart,1):
            if not isinstance(entry,dict) or not isinstance(entry.get('art'),list) or (not studio and not entry['art']):raise Problem('Each design needs artwork.')
            if studio:entry['_attached']=bool(entry['art'])
            for encoded in entry.pop('art'):
                try:
                    blob=base64.b64decode(encoded,validate=True)
                    size+=len(blob)
                    if size>8388608 or len(images)>=5:raise Problem('Use up to five files totaling 8 MB.')
                    with Image.open(io.BytesIO(blob),formats=['PNG','JPEG']) as pic:
                        if pic.width*pic.height>24000000 or getattr(pic,'is_animated',False):raise ValueError()
                        pic.load()
                        images.append((group,pic.format.lower(),blob))
                except (ValueError,OSError,TypeError,Image.DecompressionBombError) as exc:
                    raise Problem('Use valid PNG or JPG files up to 24 megapixels.') from exc
        with LOCK,connect() as c:
            if RESTART or STOPPING or MAINTENANCE_APPLYING:raise Problem('Please try again shortly.',503)
            c.execute('BEGIN IMMEDIATE')
            old=c.execute('SELECT id,digest FROM web_print_requests WHERE request_key=?',(key,)).fetchone()
            if old:
                if digest!=old['digest']:raise Problem('Order changed. Check your previous request before resubmitting.',409)
                ident=old['id']
            else:
                if studio:
                    items,intent,email=studio_order(c,data,cart,notes)
                    notes=intent+' · '+email+'\n'+notes
                else:
                    catalog={p['id']:p for p in print_shop_catalog(c)['products'] if p['category']=='Custom'}
                    items=[]
                    for group,entry in enumerate(cart,1):
                        p=catalog.get(pos_text(entry.get('id'),'shirt'))
                        side=entry.get('side')
                        if not p or side not in ('front','back','both') or p['color']!=entry.get('color'):
                            raise Problem('Shirt options changed. Refresh the store before ordering.',409)
                        if not isinstance(entry.get('lines'),list) or not 1<=len(entry['lines'])<=40:raise Problem('Check shirt sizes.')
                        for line in entry['lines']:
                            if not isinstance(line,dict) or line.get('size') not in p['sizes']:raise Problem('Check the shirt size.')
                            qty=pos_int(line.get('qty'),'quantity',1,999)
                            cents=p['print_prices'][side]*qty
                            if cents!=line.get('cents'):raise Problem('Pricing changed. Please reload the store.',409)
                            placement={'front':'Front only','back':'Back only','both':'Front and back'}[side]
                            items.append(dict(name=f"Design {group} · {p['name']} · {p['color']} · {line['size']} · {placement}",quantity=qty,cents=cents))
                if c.execute('SELECT count(*) FROM web_print_requests WHERE stage=0').fetchone()[0]>=150:raise Problem('Please call the shop to order.',503)
                ident=c.execute('INSERT INTO web_print_requests(request_key,digest,created,items,contact) VALUES(?,?,?,?,?)',
                    (key,digest,dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),json.dumps(items),json.dumps(dict(name=name,phone=phone,notes=notes)))).lastrowid
                c.executemany('INSERT INTO web_print_art(request,design,format,content) VALUES(?,?,?,?)',[(ident,*a) for a in images])
                if studio:c.execute('INSERT INTO studio_requests(id,intent,email) VALUES(?,?,?)',(ident,intent,email))
                staff_alert_enqueue(c,'website','pickup:'+str(ident))
                c.commit()
        return handler.send(dict(reference='W'+str(ident)))
    finally:print_pickup_slots.release()

def print_web_detail(c,u,d):
    if not print_ticket_access(u):raise Problem('Print Shop order access required.',403)
    ident=pos_int(d.get('request'),'request',1)
    row=c.execute('SELECT contact FROM web_print_requests WHERE id=?',(ident,)).fetchone()
    if not row:raise Problem('Order not found.',404)
    if 'art' in d:
        art=c.execute('SELECT format,content FROM web_print_art WHERE id=? AND request=?',(pos_int(d['art'],'file',1),ident)).fetchone()
        if not art:raise Problem('Artwork not found.',404)
        return dict(format=art['format'],content=base64.b64encode(art['content']).decode())
    return dict(**json.loads(row['contact']),files=[dict(a) for a in c.execute('SELECT id,design,format FROM web_print_art WHERE request=?',(ident,))])

def change_print_web(c,u,d):
    ident=pos_int(d.get('request'),'request',1)
    stage=pos_int(d.get('stage'),'order stage',0,4)
    revision=pos_int(d.get('revision'),'revision')
    if not c.in_transaction:c.execute('BEGIN IMMEDIATE')
    row=c.execute('SELECT stage,revision FROM web_print_requests WHERE id=?',(ident,)).fetchone()
    if not row or revision!=row['revision']:raise Problem('Order changed. Refresh before continuing.',409)
    if (row['stage'],stage) not in ((0,1),(1,0),(1,2),(2,1),(2,3),(3,2),(0,4),(4,0)):raise Problem('Invalid review step.')
    c.execute('UPDATE web_print_requests SET stage=?,revision=revision+1 WHERE id=?',(stage,ident))
    c.execute('INSERT INTO audit VALUES(?,?,?,?)',(dt.datetime.now().isoformat(timespec='seconds'),u['name'],'Print Shop web request W'+str(ident)+' moved to '+('Review','Printing','Ready','Completed','Declined')[stage],''))
    c.commit()
    return dict(saved=True)

def print_ticket_save(c,sale,ident):
    if sale.get('training'):return
    items=[dict(index=i,name=line['name'],quantity=line['quantity']) for i,line in enumerate(sale['lines']) if line.get('shirt')]
    if items:
        c.execute("INSERT INTO print_tickets(sale,created,items) VALUES(?,?,?)",(ident,sale['at'],json.dumps(items)))
        staff_alert_enqueue(c,'counter',ident)

def print_board_access(u):
    return any(o['id']=='printorders' for o in section_options(u))

def print_ticket_access(u):
    return has_permission(u,'manage_print_orders') and print_board_access(u)

def print_board(c,u,history=False,desk=False):
    if desk:
        thrift_require(u,'use_pos')
    elif not print_board_access(u):raise Problem('Print Shop order access required.',403)
    query="SELECT * FROM print_tickets WHERE stage=3 ORDER BY sale DESC LIMIT 100" if history else "SELECT * FROM print_tickets WHERE stage<3 ORDER BY sale"
    orders=[]
    for row in c.execute(query):
        items=json.loads(row['items'])
        returns=retail_refund_state(c,row['sale'])
        for item in items:
            item['returned']=sum(l['quantity'] for r in returns for l in r['lines'] if l['index']==item['index'])
            item['quantity']-=item['returned']
        orders.append(dict(id=row['sale'],created=row['created'],source='In store',stage=row['stage'],revision=row['revision'],returns=len(returns),items=items))
    if not desk:
        query='SELECT id,created,items,stage,revision FROM web_print_requests WHERE '+('stage>=3 ORDER BY id DESC LIMIT 100' if history else 'stage<3 ORDER BY id')
        for row in c.execute(query):
            orders.append(dict(id='W'+str(row['id']),web=row['id'],created=row['created'],source='Online · Pickup',stage=min(3,row['stage']),declined=row['stage']==4,revision=row['revision'],items=json.loads(row['items'])))
    return dict(orders=orders,can_manage=not desk and print_ticket_access(u))

def print_ticket_change(c,u,d):
    if not print_ticket_access(u):raise Problem('Print Shop order access required.',403)
    if 'request' in d:return change_print_web(c,u,d)
    ident=pos_int(d.get('id'),'ticket',1)
    stage=pos_int(d.get('stage'),'order stage',0,3)
    revision=pos_int(d.get('revision'),'revision')
    if not c.in_transaction:c.execute('BEGIN IMMEDIATE')
    row=c.execute('SELECT * FROM print_tickets WHERE sale=?',(ident,)).fetchone()
    if not row or revision!=row['revision'] or d.get('returns')!=len(retail_refund_state(c,ident)):raise Problem('Order changed. Refresh before continuing.',409)
    returned=sum(l['quantity'] for r in retail_refund_state(c,ident) for l in r['lines'] if l.get('revenue_store')=='print-shop' and any(i['index']==l['index'] for i in json.loads(row['items'])))
    if returned>=sum(i['quantity'] for i in json.loads(row['items'])):
        if stage!=3 or row['stage']==3:raise Problem('This order was refunded.')
    elif abs(stage-row['stage'])!=1:raise Problem('Choose the next or previous stage.')
    c.execute('UPDATE print_tickets SET stage=?, revision=revision+1 WHERE sale=?',(stage,ident))
    c.execute('INSERT INTO audit VALUES(?,?,?,?)',(dt.datetime.now().isoformat(timespec='seconds'),u['name'],'Print Shop order #'+str(ident)+' moved to '+('New','Printing','Ready','Completed')[stage],''))
    c.commit()
    return dict(saved=True)

def revenue_scope(record,store,original=None):
    """Project a receipt for reporting only. The original tender and drawer remain intact."""
    if not store:return record
    home=stores_id(original or record)
    lines=record['lines']
    owners=[l.get('revenue_store',home) for l in lines]
    if not owners or all(k==home for k in owners):return record if home==store else None
    if store not in owners:return None
    out=dict(record,store_id=store)
    for key in ('lines','original_lines','reward_original'):
        if record.get(key):out[key]=[l for l,k in zip(record[key],owners) if k==store]
    for key in ('subtotal','tax'):out[key]=sum(l[key] for l in out['lines'])
    out['total']=out['subtotal']+out['tax']
    # Attribute shared tenders proportionally, with deterministic penny allocation.
    keys=sorted(set(owners))
    weights=[sum(l['subtotal']+l['tax'] for l,k in zip(lines,owners) if k==owner) for owner in keys]
    def share(value):return retail_allocate(value,weights)[keys.index(store)] if sum(weights) else 0
    out['store_credit']=share(record.get('store_credit',0))
    out['cash_rounding']=share(record.get('cash_rounding',0))
    cash=out['total']-out['store_credit']+out['cash_rounding']
    if original is None:out.update(tender=cash,change=0)
    else:out['cash']=cash
    return out

def stores_sale_saved(c,sale,ident):
    print_ticket_save(c,sale,ident)
    stores_reward_allocate(c,sale,ident)
    for line in sale['lines']:
        if not line.get('gift_certificate'):continue
        code=line['gift_certificate'];amount=line['subtotal']
        account=c.execute("INSERT INTO pos_credit_accounts(name,kind,contact) VALUES(?,'customer',?)",('Gift certificate '+code,code)).lastrowid
        c.execute('INSERT INTO retail_gifts VALUES(?,?,?,?,?)',(account,code,stores_id(sale),ident,amount))
        c.execute('INSERT INTO pos_credit_ledger(account,amount,balance,at,actor,reason,sale) VALUES(?,?,?,?,?,?,?)',(account,amount,amount,sale['at'],sale['cashier'],'Gift certificate purchased',ident))
    r=sale.get('reward',{})
    if r.get('birthday'):c.execute('INSERT INTO retail_birthdays VALUES(?,?,?,?)',(sale['customer'],r['scope'],r['year'],ident))

def stores_credit_check(c,account,cart):
    gift=c.execute('SELECT * FROM retail_gifts WHERE account=?',(account['id'],)).fetchone()
    if gift and gift['store']!=stores_id(cart):raise Problem('This gift certificate can only be redeemed at its issuing store.')
    if any(l.get('gift_certificate') for l in cart['lines']):raise Problem('Gift certificates cannot be purchased with store credit.')
    # Legacy account and assistance balances belong to Thrift Mart.
    if not gift and stores_id(cart)!='thrift-mart':raise Problem('This legacy store-credit account belongs to Thrift Mart.')

def stores_refund_drawer(c,result,d):
    if not result['cash'] or not stores_programs(c)['drawers']:return
    sale=json.loads(c.execute('SELECT body FROM pos_sales WHERE id=?',(result['sale'],)).fetchone()[0])
    rows=c.execute('SELECT id FROM retail_drawers WHERE store=? AND closed IS NULL',(stores_id(sale),)).fetchall()
    ident=d.get('drawer_id') or (rows[0][0] if len(rows)==1 else None)
    if ident not in [r[0] for r in rows]:raise Problem('Choose an open cash drawer in the original store for this refund.')
    result['drawer_id']=ident

def stores_advance_context(c,u,device):
    thrift_require(u,'issue_cash_advances')
    if not isinstance(device,str) or not re.fullmatch('[0-9a-f]{32}',device):raise Problem('Register this DESK terminal before issuing a cash advance.',409)
    terminal=stores_terminal(c,device)
    if not terminal:raise Problem('Register this DESK terminal in OFFICE before issuing an employee cash advance.',409)
    if not terminal['enabled']:raise Problem('This terminal is disabled.',403)
    store=stores_profile(c,terminal['store_id'])
    tracked=stores_programs(c)['drawers']
    row=c.execute('SELECT id FROM retail_drawers WHERE terminal=? AND closed IS NULL',(terminal['id'],)).fetchone() if tracked else None
    drawer=stores_drawer(c,row[0]) if row else None
    if drawer and drawer['store']!=store['id']:raise Problem('The open drawer belongs to another store.',409)
    return dict(terminal=terminal['id'],terminal_name=terminal['name'],store_id=store['id'],store_name=store['name'],drawer_id=drawer['id'] if drawer else None,drawers_enabled=tracked,expected=drawer['expected'] if drawer else None)

def stores_advance_post(c,u,d,finish):
    context=stores_advance_context(c,u,d.get('device'))
    if d.get('terminal')!=context['terminal'] or d.get('store_id')!=context['store_id'] or d.get('drawer_id')!=context['drawer_id']:
        raise Problem('The terminal, store or drawer changed. Reopen Cash Advance before proceeding.',409)
    if context['drawers_enabled'] and context['drawer_id'] is None:raise Problem('Open this terminal’s cash drawer before issuing an advance.',409)
    employee=pos_text(d.get('employee'),'an employee',80)
    person=c.execute('SELECT p.profile_id,p.name FROM receipt_profiles p JOIN active_users u ON u.name=p.name WHERE p.profile_id=?',(employee,)).fetchone()
    if not person:raise Problem('Choose a current employee from the shared user directory.')
    if employee==u['receipt_owner']:raise Problem('Another authorized employee must issue your own cash advance.',403)
    amount=pos_int(d.get('amount'),'cash advance amount',1)
    reason=pos_text(d.get('reason'),'a reason or reference',300)
    if d.get('confirmed') is not True:raise Problem('Confirm the employee and amount before recording the advance.')
    if context['expected'] is not None and amount>context['expected']:raise Problem('Cash advance exceeds expected drawer cash.',409)
    now=dt.datetime.now().astimezone().isoformat(timespec='seconds')
    event=None
    if context['drawer_id'] is not None:
        event=c.execute('INSERT INTO retail_drawer_events(drawer,at,actor,amount,reason) VALUES(?,?,?,?,?)',(context['drawer_id'],now,u['name'],-amount,'Employee cash advance: '+person['name']+' — '+reason)).lastrowid
    ident=c.execute('''INSERT INTO retail_cash_advances(request,employee,employee_name,actor,actor_name,store,store_name,terminal,terminal_name,drawer,drawer_event,at,amount,reason)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',(d['request'],employee,person['name'],u['receipt_owner'],u['name'],context['store_id'],context['store_name'],context['terminal'],context['terminal_name'],context['drawer_id'],event,now,amount,reason)).lastrowid
    advance=dict(c.execute('SELECT * FROM retail_cash_advances WHERE id=?',(ident,)).fetchone())
    shifts_terminal_event(c,d.get('device'),'advance',ident,dict(cashier=u['name'],advance=advance))
    return finish(dict(advance=advance),'Employee cash advance #'+str(ident)+' issued to '+person['name'])

def stores_advance_rows(c,start,end,store='',employee=''):
    return [dict(r) for r in c.execute('SELECT * FROM retail_cash_advances ORDER BY id DESC') if (not store or r['store']==store) and start<=retail_epoch(r['at'],'cash advance date')<end and (not employee or employee.casefold() in r['employee_name'].casefold())]
