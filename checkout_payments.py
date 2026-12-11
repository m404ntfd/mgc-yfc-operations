"""Durable split tender and customer-facing receipt amounts. Embedded in server."""

def checkout_payments_init(c):
    c.executescript('''
    CREATE TABLE IF NOT EXISTS retail_checkout_payments(
        id TEXT PRIMARY KEY,cart TEXT NOT NULL REFERENCES pos_carts(id),
        ledger INTEGER REFERENCES pos_credit_ledger(id),body TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS retail_checkout_payment_cart ON retail_checkout_payments(cart);
    CREATE TRIGGER IF NOT EXISTS retail_checkout_payment_no_update BEFORE UPDATE ON retail_checkout_payments
        BEGIN SELECT RAISE(ABORT,'Payment history is immutable'); END;
    CREATE TRIGGER IF NOT EXISTS retail_checkout_payment_no_delete BEFORE DELETE ON retail_checkout_payments
        BEGIN SELECT RAISE(ABORT,'Payment history is immutable'); END;
    CREATE TABLE IF NOT EXISTS retail_roundup_choices(cart TEXT NOT NULL,revision INTEGER NOT NULL,
        choice INTEGER NOT NULL,PRIMARY KEY(cart,revision));
    CREATE TABLE IF NOT EXISTS retail_checkout_views(token_hash TEXT PRIMARY KEY,cart TEXT NOT NULL,
        revision INTEGER NOT NULL,method TEXT NOT NULL,expires REAL NOT NULL);
    ''')


def checkout_paid(cart):
    return sum(p['amount'] for p in cart.get('payments',[]))


def checkout_unpaid(cart):
    return max(0,cart['total']-checkout_paid(cart))


def checkout_edit_guard(cart):
    if cart.get('payments'):
        raise Problem('Payments have already been recorded. Finish paying this sale before making a return; items, discounts and cancellation are locked.',409)


def checkout_payment_drawer(c,cart):
    if not stores_programs(c)['drawers']:return
    row=c.execute('SELECT id FROM retail_drawers WHERE terminal=? AND closed IS NULL',(cart.get('terminal_id'),)).fetchone()
    if not row:raise Problem('Open this register’s cash drawer before taking payment.')
    cart['drawer_id']=row[0]


def checkout_reservations(c,cart):
    """A deposit reserves one-off stock and any reward already committed to it."""
    held=[pos_cart(r) for r in c.execute("SELECT * FROM pos_carts WHERE status='open' AND id<>?",(cart['id'],))]
    held=[p for p in held if p.get('payments') and not p.get('training')]
    reserved={l['intake'] for p in held for l in p['lines'] if l.get('intake')}
    if any(l.get('intake') in reserved for l in cart['lines']):raise Problem('An item is reserved by a partly paid sale. Complete that sale first.',409)
    reward=cart.get('reward',{})
    if reward and cart.get('customer'):
        same=[p for p in held if p.get('customer')==cart['customer']]
        if reward.get('birthday') and any(p.get('reward',{}).get('birthday') for p in same):raise Problem('Birthday reward is reserved by a partly paid sale.',409)
        points=sum(p.get('reward',{}).get('points',0) for p in same)
        if points+reward.get('points',0)>thrift_customer(c,cart['customer'],stores_id(cart))['points']:raise Problem('Reward points are reserved by another partly paid sale.',409)


def checkout_amounts(cart):
    """Describe discounts without changing accounting's historical net subtotals."""
    lines=[];gross=discount=surcharge=0
    originals=cart.get('original_lines') or cart.get('reward_original') or cart['lines']
    for i,line in enumerate(cart['lines']):
        original=originals[i] if i<len(originals) else line
        raw=original.get('tag_original',original)
        base=raw.get('regular_subtotal',raw['subtotal'])
        saved=max(0,base-line['subtotal']);extra=max(0,line['subtotal']-base)
        # Preserve tag savings separately when a surcharge is also applied.
        tag=original.get('tag',{}).get('discount',0)
        adjustment=line['subtotal']-original['subtotal']
        if adjustment>0:saved=max(0,base-original['subtotal']);extra=adjustment
        details=[]
        if raw.get('regular_subtotal',raw['subtotal'])>raw['subtotal']:details.append(dict(label='Promotion',amount=raw['regular_subtotal']-raw['subtotal']))
        if tag:details.append(dict(label=original['tag']['name']+' tag',amount=tag))
        if adjustment<0:details.append(dict(label=('Transaction discount' if cart.get('adjustment',{}).get('index') is None else 'Item discount') if cart.get('adjustment') else 'Loyalty reward',amount=-adjustment))
        # Existing tag-only lines are their own originals.
        item={k:line.get(k) for k in ('name','quantity','subtotal','weight_milli','price_per_lb')}
        item.update(original_subtotal=base,discount=saved,surcharge=extra,discounts=details)
        lines.append(item);gross+=base;discount+=saved;surcharge+=extra
    paid=checkout_paid(cart);remaining=max(0,cart['total']-paid)
    rounded=retail_cash_due(cart['settings'],remaining)
    rounding=cart.get('cash_rounding',0) if cart.get('method') else rounded-remaining
    return dict(lines=lines,subtotal=gross,discount=discount,surcharge=surcharge,tax=cart['tax'],
        calculated_total=cart['total'],total=cart['total']+rounding,
        cash_rounding=rounding,paid=paid,balance=0 if cart.get('method') else remaining,cash_due=0 if cart.get('method') else rounded,
        payments=[{k:p.get(k) for k in ('method','amount','at','change')} for p in cart.get('payments',[])])


def checkout_partial_payment(c,u,cart,path,d,finish):
    """Each application is atomic with its request, credit debit and shift entry."""
    if d.get('partial') is not True and not cart.get('payments'):return None
    if not cart['lines'] or cart['total']<0:raise Problem('Add an item before checkout.')
    practice=bool(cart.get('training'));remaining=checkout_unpaid(cart)
    now=dt.datetime.now().astimezone().isoformat(timespec='seconds')
    payment=dict(id=d['request'],method='cash' if path=='cash' else 'store_credit',at=now,
                 cashier=u['name'],drawer_id=cart.get('drawer_id'),training=practice)
    ledger=None;account=None
    if path=='credit':
        if not has_permission(u,'use_store_credit'):raise Problem('Redeem store credit permission required.',403)
        account=pos_credit_account(c,pos_int(d.get('account'),'account',1))
        if not account['active']:raise Problem('Account is inactive.',409)
        if d.get('account_revision')!=account['revision']:raise Problem('Balance changed. Refresh the account before paying.',409)
        simulated=sum(p['amount'] for p in cart.get('payments',[]) if p.get('account')==account['id']) if practice else 0
        amount=pos_int(d.get('amount'),'store credit',1,min(account['balance']-simulated,remaining))
        if d.get('tender',0)!=0:raise Problem('Apply store credit first, then choose Cash for the remaining balance.')
        stores_credit_check(c,account,cart);thrift_voucher_check(c,account,cart,amount)
        payment.update(amount=amount,tender=0,change=0,cash_rounding=0,account=account['id'],
                       account_code=account['code'],account_name=account['name'],balance=account['balance']-simulated-amount)
        if not practice:
            ledger=c.execute('INSERT INTO pos_credit_ledger(account,amount,balance,at,actor,reason,sale) VALUES(?,?,?,?,?,?,NULL)',
                (account['id'],-amount,payment['balance'],now,u['name'],'Payment for saved transaction '+cart['id'])).lastrowid
    else:
        tender=pos_int(d.get('tender'),'cash received',0,20000000)
        due=retail_cash_due(cart['settings'],remaining)
        complete=tender>=due
        if not complete and tender<=0:raise Problem('Enter the cash amount received.')
        change=retail_cash_change(cart['settings'],tender,remaining) if complete else dict(change=0,cash_rounding=0,cash_paid=tender)
        payment.update(amount=change['cash_paid'],tender=tender,change=change['change'],cash_rounding=change['cash_rounding'])
    payments=cart.get('payments',[])+[payment]
    complete=(payment['amount']>=remaining if path=='credit' else complete)
    cart['payments']=payments
    c.execute('INSERT INTO retail_checkout_payments VALUES(?,?,?,?)',(payment['id'],cart['id'],ledger,json.dumps(payment)))
    shifts_cart_event(c,cart,'payment',payment['id'],dict(cashier=u['name'],payment=payment))
    retail_event(c,cart['id'],u['name'],'payment-applied',payment)
    if not complete:
        retail_save_cart(c,cart)
        return finish({'cart':cart,'payment':payment,'remaining':checkout_unpaid(cart)},'Partial payment recorded for '+cart['id']) or True
    sale={k:v for k,v in cart.items() if k not in ('id','revision','status')}
    cash=[p for p in payments if p['method']=='cash'];credit=[p for p in payments if p['method']=='store_credit']
    sale.update(at=now,cashier=u['name'],method='store_credit_cash' if cash and credit else 'store_credit' if credit else 'cash',
        tender=sum(p['tender'] for p in cash),change=sum(p['change'] for p in cash),cash_paid=sum(p['amount'] for p in cash),
        cash_rounding=sum(p['cash_rounding'] for p in cash),store_credit=sum(p['amount'] for p in credit),
        receipt_design=stores_profile(c,stores_id(cart))['receipt'])
    if credit:sale.update(credit_account=credit[-1]['account_code'],credit_name=credit[-1]['account_name'],credit_balance=credit[-1]['balance'])
    # Same earn policy as legacy mixed store-credit/cash checkout, once per sale.
    if credit:sale['loyalty_earned']=0
    if practice:
        sale=training_record(c,u,sale,'sale',cart['id']);ident=sale['id']
    else:
        ident=c.execute('INSERT INTO pos_sales(cart,owner,body) VALUES(?,?,?)',(cart['id'],u['receipt_owner'],json.dumps(sale))).lastrowid
        thrift_sale_saved(c,sale,ident);stores_sale_saved(c,sale,ident)
        shifts_cart_event(c,cart,'sale',ident,dict(cashier=u['name'],sale=dict(sale,id=ident)))
        fulfillment_saved(c,sale,ident)
    c.execute('UPDATE pos_carts SET status=?,revision=revision+1,body=? WHERE id=?',('training-paid' if practice else 'paid',json.dumps({k:v for k,v in sale.items() if k not in ('id','revision','status')}),cart['id']))
    return finish({'sale':dict(sale,id=ident)},'Split payment completed #'+str(ident)) or True


def checkout_roundup_choice(c,cart,choice):
    if type(choice) is not bool:raise Problem('Choose Yes or No.')
    c.execute('INSERT OR IGNORE INTO retail_roundup_choices VALUES(?,?,?)',(cart['id'],cart['revision'],int(choice)))
    return bool(c.execute('SELECT choice FROM retail_roundup_choices WHERE cart=? AND revision=?',(cart['id'],cart['revision'])).fetchone()[0])


def checkout_customer_choice(c,token,d):
    display=customer_display(c,token);prompt=display.get('roundup')
    if display.get('state')!='sale' or not prompt or prompt.get('cart')!=d.get('cart') or prompt.get('revision')!=d.get('revision'):
        raise Problem('This choice is no longer available. Please ask your cashier.',409)
    choice=checkout_roundup_choice(c,dict(id=prompt['cart'],revision=prompt['revision']),d.get('yes'))
    c.commit();return dict(ok=True,yes=choice)


def checkout_display_choice(c,token,cart_id):
    if not cart_id:return None
    row=c.execute("SELECT * FROM pos_carts WHERE id=? AND status='open'",(cart_id,)).fetchone()
    if not row:return None
    cart=pos_cart(row);prompt=customer_prompt(c,token,cart)
    if prompt and 'choice' in prompt:return dict(cart=cart_id,revision=cart['revision'],yes=prompt['choice'])
    return None


def checkout_display_view(c,token,cart):
    amounts=checkout_amounts(cart)
    key=hashlib.sha256(str(token).encode()).hexdigest()
    row=c.execute('SELECT method FROM retail_checkout_views WHERE token_hash=? AND cart=? AND revision=? AND expires>?',(key,cart['id'],cart['revision'],time.time())).fetchone()
    amounts['payment_method']=row[0] if row else 'cash'
    if amounts['payment_method']=='credit':amounts.update(cash_rounding=0,total=cart['total'],cash_due=amounts['balance'])
    return amounts


def checkout_refund_accounts(c,sale,history,target):
    totals={}
    for p in sale.get('payments',[]):
        if p['method']=='store_credit':totals[p['account']]=totals.get(p['account'],0)+p['amount']
    remaining=target;result=[]
    for ident,paid in totals.items():
        cumulative=min(remaining,paid);remaining-=cumulative
        prior=sum(p['amount'] for r in history for p in r.get('credit_refunds',[]) if p['account']==ident)
        amount=cumulative-prior
        if amount<0:raise Problem('Return allocations need administrator review.',409)
        if amount:
            account=pos_credit_account(c,ident)
            if account['balance']+amount>10000000:raise Problem('Return would exceed the store-credit account limit.')
            result.append(dict(account=ident,code=account['code'],name=account['name'],amount=amount,balance=account['balance']+amount))
    return result


def checkout_roundup_answer(c,u,cart,d,finish):
    checkout_edit_guard(cart)
    if not customer_roundup_amount(cart) or not thrift_settings(c)['donations']:raise Problem('Round-up is no longer available. Reopen payment.',409)
    choice=checkout_roundup_choice(c,cart,d.get('yes'))
    if choice:
        return thrift_cart_action(c,u,cart,'thrift-donation',dict(amount=0,roundup=True),lambda result,action:finish(dict(result,roundup_yes=True),action))
    return finish(dict(cart=cart,roundup_yes=False),'Customer declined round-up')
