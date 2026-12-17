"""Read-only reporting, embedded in the legacy server update."""

def retail_report_document(c,u,q):
    result=retail_reports(c,u,q)
    ident=q.get('store_id',[''])[0]
    shared=q.get('kind',['dashboard'])[0] in ('labor','time-entries','schedule')
    profile=stores_profile(c,ident) if ident and not shared else None
    result['document']=dict(store=profile['name'] if profile else 'CoastYouth Retail',
        scope='Shared staff directory' if shared else profile['name'] if profile else 'All stores',
        logo=profile['receipt'].get('logo','') if profile else '',
        start=q.get('start',[''])[0][:10],end=(dt.datetime.fromisoformat(q['end'][0])-dt.timedelta(days=1)).date().isoformat(),
        generated=dt.datetime.now().astimezone().isoformat(timespec='seconds'),kind=q.get('kind',['dashboard'])[0])
    return result
def retail_reports(c,u,q):
    kind=q.get('kind',['dashboard'])[0]
    def local_epoch(value):
        try:return dt.datetime.fromisoformat(value).timestamp()
        except (TypeError,ValueError):raise Problem('Choose valid report dates.')
    start=local_epoch(q.get('start',[''])[0]);end=local_epoch(q.get('end',[''])[0])
    q=dict(q,start=[dt.datetime.fromtimestamp(start).astimezone().isoformat()],end=[dt.datetime.fromtimestamp(end).astimezone().isoformat()])
    if start is None or end is None or not 0<end-start<=366*86400:raise Problem('Choose a date range of up to 366 days.')
    labor=any(has_permission(u,p) for p in ('edit_time_cards','add_time_cards','export_payroll'))
    if kind in ('labor','time-entries','schedule'):
        if kind=='schedule':
            if not has_permission(u,'manage_staff_schedule'):raise Problem('Scheduling permission required.',403)
            rows=[dict(r) for r in c.execute('SELECT s.*,p.name FROM work_shifts s LEFT JOIN receipt_profiles p ON p.profile_id=s.account WHERE s.start<? AND s.end>? ORDER BY s.start,p.name',(end,start))]
            return {'title':'Employee schedule','columns':['Employee','Start','End','Job','Location','Notes'],'rows':[[r['name'],work_local(r['start']),work_local(r['end']),r['job'],r['location'],r['notes']] for r in rows]}
        if not labor:raise Problem('Time card or payroll permission required.',403)
        if kind=='time-entries':
            rows=[dict(r) for r in c.execute('SELECT w.*,p.name FROM work_live_periods w LEFT JOIN receipt_profiles p ON p.profile_id=w.account WHERE w.start<? AND (w.end IS NULL OR w.end>?) ORDER BY w.start',(end,start))]
            return {'title':'Time entries','columns':['Employee','Clock in','Clock out','Break minutes in range','Status'],'rows':[[r['name'],work_local(r['start']),work_local(r['end']) if r['end'] else '',round(sum(max(0,min(end,time.time(),b['end'] or time.time())-max(start,b['start'])) for b in c.execute('SELECT * FROM work_breaks WHERE period=?',(r['id'],)))/60,2),'Open' if r['end'] is None else 'Closed'] for r in rows]}
        rows=[]
        for r in c.execute('SELECT profile_id,name FROM receipt_profiles ORDER BY name'):
            gross,worked=work_hours(c,r['profile_id'],(start,end),int(time.time()))
            if gross:rows.append([r['name'],round(gross/3600,2),round((gross-worked)/3600,2),round(worked/3600,2)])
        return {'title':'Labor hours','columns':['Employee','Gross hours','Break hours','Worked hours'],'rows':rows,'note':'Actual recorded breaks are deducted. Open entries are calculated through now. Wage cost and labor percentage are unavailable until wage history is recorded.'}
    if kind=='cash-advances':
        thrift_require(u,'view_cash_advances')
        store=q.get('store_id',[''])[0];name=stores_profile(c,store)['name'] if store else 'All stores'
        entries=stores_advance_rows(c,start,end,store,q.get('employee',[''])[0].strip())
        return dict(title='Employee cash advances · '+name,columns=['Advance','Date / time','Employee receiving cash','Issued by','Store','Terminal','Drawer','Amount','Reason / reference'],rows=[[r['id'],r['at'],r['employee_name'],r['actor_name'],r['store_name'],r['terminal_name'],r['drawer'] or 'Not tracked',f"{r['amount']/100:.2f}",r['reason']] for r in entries],summary=[['Advances',str(len(entries))],['Total cash paid out',f"${sum(r['amount'] for r in entries)/100:,.2f}"]],note='Cash paid to employees, recorded separately from sales and store credit. Names and store details reflect the payment date. Payroll recovery is handled separately.')
    if not has_permission(u,'view_pos_sales'):raise Problem('Sales report permission required.',403)
    report=retail_workflow_get(c,u,'sale-report',q);sales=report['sales'];refunds=report['refunds']
    def money(n):return f'{n/100:.2f}'
    def stamp(v):return dt.datetime.fromtimestamp(retail_epoch(v,'date'))
    def table(title,columns,rows,note=''):return dict(title=title+' · '+(stores_profile(c,q['store_id'][0])['name'] if q.get('store_id',[''])[0] else 'All stores'),columns=columns,rows=rows,note=note)
    def merchandise(s):return sum(l['subtotal'] for l in s['lines'] if not l.get('donation') and not l.get('gift_certificate'))
    if kind=='cash-reconciliation':
        thrift_require(u,'manage_pos');rows=[]
        for row in c.execute('SELECT id FROM retail_drawers ORDER BY id DESC'):
            d=stores_drawer(c,row[0])
            if q.get('store_id',[''])[0] and d['store']!=q['store_id'][0]:continue
            if not start<=retail_epoch(d['closed'] or d['opened'],'drawer date')<end:continue
            rows.append([d['id'],d['store'],d['terminal_name'],d['opened'],d['closed'] or 'Open',money(d['opening']),money(d.get('advances',0)),money(d['expected']),money(d['counted']) if d['closed'] else '',money(d['variance']) if d['closed'] else '',d.get('note','')])
        return table('Cash-drawer reconciliation',['Session','Store','Terminal','Opened','Closed','Opening','Employee advances','Expected','Counted','Over / short','Note'],rows,'Closed sessions use their closing date; open sessions use their opening date. Employee advances reduce expected cash through recorded cash movements. Closed counts are immutable.')
    if kind in ('donations','donations-employee'):
        groups={}
        if kind=='donations':groups={'All selected sales':sales}
        else:
            for sale in sales:groups.setdefault(sale['cashier'],[]).append(sale)
        rows=[]
        for label,items in groups.items():
            d=stores_donations(items);rows.append([label,d['transactions'],d['donors'],str(d['participation'])+'%' if d['participation'] is not None else 'N/A',money(d['total']),money(d['average']) if d['average'] is not None else 'N/A',money(d['per_thousand']) if d['per_thousand'] is not None else 'N/A'])
        return table('Donation performance'+(' by employee' if kind=='donations-employee' else ''),['Group','Merchandise transactions','Donating transactions','Participation','Donations','Average donation','Donations per 1,000 transactions'],rows,'Completed merchandise transactions form the denominator. Gift-only sales are excluded. Donations are separate from merchandise revenue; merchandise returns do not reverse voluntary donations.')
    if kind=='dashboard':
        items={};categories={};employees={};buckets={}
        def add(group,key,value):group[key]=group.get(key,0)+value
        for s in sales:
            add(employees,s['cashier'],merchandise(s));add(buckets,stamp(s['at']).strftime('%Y-%m-%d' if end-start>172800 else '%Y-%m-%d %H:00'),merchandise(s))
            for l in s['lines']:
                if not l.get('donation') and not l.get('gift_certificate'):add(items,l['name'],l['subtotal']);add(categories,l.get('reporting',{}).get('sub_department',l['category']),l['subtotal'])
        for r in refunds:
            original=c.execute('SELECT body FROM pos_sales WHERE id=?',(r['sale'],)).fetchone();name=json.loads(original[0])['cashier'] if original else 'Unknown'
            add(employees,name,-r['subtotal']);add(buckets,stamp(r['at']).strftime('%Y-%m-%d' if end-start>172800 else '%Y-%m-%d %H:00'),-r['subtotal'])
            for l in r['lines']:add(items,l['name'],-l['subtotal']);add(categories,l.get('reporting',{}).get('sub_department',l['category']),-l['subtotal'])
        gross=sum(l.get('tag_original',l)['subtotal'] for s in sales for l in (s.get('reward_original') or s.get('original_lines') or s['lines']) if not l.get('donation') and not l.get('gift_certificate'))
        net=sum(merchandise(s) for s in sales)-sum(r['subtotal'] for r in refunds)
        working=[r[0] for r in c.execute('SELECT p.name FROM work_live_periods w LEFT JOIN receipt_profiles p ON p.profile_id=w.account WHERE w.end IS NULL')] if labor else None
        previous=dict(q,start=[dt.datetime.fromtimestamp(start-(end-start)).astimezone().isoformat()],end=[dt.datetime.fromtimestamp(start).astimezone().isoformat()])
        prev=retail_workflow_get(c,u,'sale-report',previous)
        prior_net=sum(merchandise(s) for s in prev['sales'])-sum(r['subtotal'] for r in prev['refunds'])
        return dict(survey_summary=survey_summary(c,start,end,q.get('store_id',[''])[0],q.get('survey_type',[''])[0]),donations=stores_donations(sales),store=stores_profile(c,q['store_id'][0])['name'] if q.get('store_id',[''])[0] else 'All stores',gross=gross,net=net,transactions=len(sales),average=round(net/len(sales)) if sales else None,prior_net=prior_net,items=items,categories=categories,employees=employees,buckets=buckets,working=working,labor_percent=None,note='Net sales exclude gift certificate issuance, tax and voluntary donations and deduct refunds posted in this period. Comparison is the preceding equal-length period. Employee returns are attributed to the original cashier.')
    if kind=='pricing' or kind=='tax-assignment' or kind=='hierarchy':
        rows=[retail_product(c,r) for r in c.execute('SELECT * FROM pos_products ORDER BY rowid') if not q.get('store_id',[''])[0] or retail_rule(c,r['id']).get('store_id','thrift-mart')==q['store_id'][0]]
        if kind=='hierarchy':return table('Reporting hierarchy',['Product','Store','Sub Department','Department','Revenue Center'],[[r['name'],stores_profile(c,r['rules'].get('store_id','thrift-mart'))['name'],r['reporting']['sub_department'],r['reporting']['department'],r['reporting']['revenue_center']] for r in rows],'Current product assignments. Unassigned Sub Departments can be linked to a Department in OFFICE; existing receipts are unchanged.')
        return table({'pricing':'Pricing','tax-assignment':'Tax assignment'}[kind],['Product','Sub Department','Price','Taxable','Active'],[[r['name'],r['reporting']['sub_department'],'Open price' if r.get('rules',{}).get('open_priced') else money(r['price']),r['taxable'],r.get('rules',{}).get('active',True)] for r in rows],'Current catalog configuration; not a reconstruction of historical prices.')
    if kind in ('sub-departments','departments','revenue-centers'):
        grouped={}
        fields={'sub-departments':['revenue_center','department','sub_department'],'departments':['revenue_center','department'],'revenue-centers':['revenue_center']}[kind]
        for sign,records in ((1,sales),(-1,refunds)):
            for sale in records:
                for line in sale['lines']:
                    if line.get('donation') or line.get('gift_certificate'):continue
                    snapshot=line.get('reporting')
                    labels=tuple(snapshot.get(field,'Unassigned') if snapshot else (line.get('category','Unassigned') if field=='sub_department' else 'Not recorded (historical sales)') for field in fields)
                    identities=tuple(snapshot.get(field+'_id','') if snapshot else '' for field in fields)
                    values=grouped.setdefault((identities,labels),[0,0]);values[0]+=sign*line['quantity'];values[1]+=sign*line['subtotal']
        columns=[{'revenue_center':'Revenue Center','department':'Department','sub_department':'Sub Department'}[field] for field in fields]
        return table({'sub-departments':'Sales by Sub Department','departments':'Sales by Department','revenue-centers':'Sales by Revenue Center'}[kind],columns+['Net quantity','Net sales'],[[*labels,values[0],money(values[1])] for (ids,labels),values in sorted(grouped.items(),key=lambda item:item[0][1])],'Uses the reporting assignment saved when each item was added to the sale. Returns retain the original assignment and use their posting date. Historical sales without a recorded hierarchy are shown separately; tax, donations and gift-certificate issuance are excluded.')
    if kind=='modifiers':
        rows=[]
        for sale in sales:
            for line in sale['lines']:
                for m in line.get('modifiers',[]):rows.append([sale['id'],line['name'],m['group'],m['name'],line['quantity'],money(m['price'])])
        return table('Products and modifiers',['Receipt','Product','Choice group','Choice','Sold quantity','Unit add-on price'],rows,'Completed sales before returns. Add-on prices are already included in product sales, not additional revenue.')
    if kind=='accounts':
        if not has_permission(u,'manage_store_credit'):raise Problem('Store-credit management permission required.',403)
        return table('Account information',['Account','Name','Type','Current balance'],[[a['code'],a['name'],a['kind'],money(a['balance'])] for a in (pos_credit_account(c,r[0]) for r in c.execute('SELECT id FROM pos_credit_accounts')) if not q.get('store_id',[''])[0] or (c.execute('SELECT store FROM retail_gifts WHERE account=?',(a['id'],)).fetchone() or ['thrift-mart'])[0]==q['store_id'][0]],'Balances are current; the date range does not change current balances.')
    if kind=='reservations':
        if not has_permission(u,'view_schedule'):raise Problem('Reservation permission required.',403)
        rows=[]
        for r in c.execute('SELECT id,body FROM jobs'):
            if q.get('store_id',[''])[0] not in ('','thrift-mart'):continue
            j=json.loads(r['body'])
            try:at=local_epoch(j.get('start',''))
            except Problem:continue
            if at and start<=at<end:rows.append([r['id'],j.get('customer'),j.get('type'),j.get('start'),j.get('status')])
        return table('Reservation schedule',['ID','Customer','Type','Start','Status'],rows,'Reservation appointments; merchandise orders are not linked to reservations.')
    if kind=='tabs':
        return table('Open and held sales',['Sale','Employee','Updated','Total','Held'],[[r['id'],r['name'],dt.datetime.fromtimestamp(r['updated']).isoformat(),money(json.loads(r['body'])['total']),json.loads(r['body']).get('held',False)] for r in c.execute("SELECT a.*,p.name FROM pos_carts a LEFT JOIN receipt_profiles p ON p.profile_id=a.owner WHERE a.status='open'") if not q.get('store_id',[''])[0] or stores_id(json.loads(r['body']))==q['store_id'][0]],'Current open sales, regardless of selected date range.')
    if kind in ('transactions','sales','tax-audit'):
        return table({'transactions':'Transaction log','sales':'Sales report','tax-audit':'Tax audit'}[kind],['Type','Receipt','Time','Employee','Subtotal','Tax','Total'],[['Sale',s['id'],s['at'],s['cashier'],money(s['subtotal']),money(s['tax']),money(s['total'])] for s in sales]+[['Refund',r['sale'],r['at'],r['cashier'],money(-r['subtotal']),money(-r['tax']),money(-r['total'])] for r in refunds])
    if kind=='adjustments' or kind=='journal':
        rows=[]
        for r in c.execute('SELECT * FROM retail_sale_events ORDER BY id'):
            if kind=='adjustments' and not r['action'].startswith('adjustment-'):continue
            cart=c.execute('SELECT body FROM pos_carts WHERE id=?',(r['cart'],)).fetchone()
            if q.get('store_id',[''])[0] and stores_id(json.loads(cart[0]) if cart else {})!=q['store_id'][0]:continue
            if start<=retail_epoch(r['at'],'event time')<end:rows.append([r['at'],r['actor'],r['cart'],r['action'],r['body']])
        return table('Sales journal' if kind=='journal' else 'Adjustments log',['Time','Employee','Sale','Action','Detail'],rows,'Recorded sale events; historical events not captured by earlier versions cannot be reconstructed.')
    groups={}
    for sign,records in ((1,sales),(-1,refunds)):
        for s in records:
            original=s if sign==1 else json.loads(c.execute('SELECT body FROM pos_sales WHERE id=?',(s['sale'],)).fetchone()[0])
            if kind in ('cash','drawer','shift'):
                key=(original.get('terminal') or 'Not recorded',s['cashier']);v=groups.setdefault(key,[0,0]);v[0]+=sign*(s['tender']-s['change'] if sign==1 else s['cash']);v[1]+=sign*s.get('store_credit',0)
            else:
                for l in s['lines']:
                    if l.get('donation') or l.get('gift_certificate'):continue
                    key=(s['cashier'],stamp(s['at']).strftime('%Y-%m-%d' if end-start>172800 else '%Y-%m-%d %H:00')) if kind=='employee-time' else (l['name'],stamp(s['at']).strftime('%H:00')) if kind=='products-hour' else (stamp(s['at']).strftime('%Y-%m-%d'),stamp(s['at']).strftime('%H:00')) if kind=='seven-day' else (l['name'],l.get('reporting',{}).get('sub_department',l['category']))
                    v=groups.setdefault(key,[0,0]);v[0]+=sign*l['quantity'];v[1]+=sign*l['subtotal']
    if kind in ('cash','drawer','shift'):
        advances={}
        for r in stores_advance_rows(c,start,end,q.get('store_id',[''])[0]):
            key=(r['terminal_name'],r['actor_name']);groups.setdefault(key,[0,0]);advances[key]=advances.get(key,0)+r['amount']
        return table({'cash':'Cash summary','drawer':'Drawer summary','shift':'Shift summary'}[kind],['Terminal','Issuing / sales employee','Net cash from sales','Employee advances','Net cash after advances','Net store credit'],[[*k,money(v[0]),money(advances.get(k,0)),money(v[0]-advances.get(k,0)),money(v[1])] for k,v in sorted(groups.items())],'Cash from payments and refunds less employee cash advances issued in this period. Advances are cash paid out, not reduced sales revenue. Opening floats, other cash movements, physical counts and over / short appear in Cash-drawer reconciliation when enabled.')
    if kind not in ('employee-time','products-hour','seven-day','products'):raise Problem('Report not available.',404)
    columns={'employee-time':['Employee','Hour'],'products-hour':['Product','Hour'],'seven-day':['Day','Hour'],'products':['Product','Sub Department']}[kind]
    return table({'employee-time':'Employee sales by time','products-hour':'Products sold by hour','seven-day':'Revenue by day and hour','products':'Products sold'}[kind],columns+['Net quantity','Net sales'],[[*k,v[0],money(v[1])] for k,v in sorted(groups.items())],'Refunds use their posting date; totals exclude tax. Product names reflect saved receipts.')
