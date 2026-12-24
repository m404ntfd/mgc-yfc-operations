"""Print Shop studio. Embedded by prepare_web_assets for the seven-file updater."""
import io as studio_io, zipfile as studio_zip, zlib as studio_zlib

STUDIO_KINDS=('category','collection','product','package','service','modifier','banner','page')
STUDIO_SALES=('product','package','service')
STUDIO_PROPOSED={'starter','crew','contractor','bring-your-own','custom-1'}
STUDIO_LIMIT=256*1024*1024
# Called under the server lock. Keep private uploads out of the catalog and backups.
studio_uploads={}

def studio_drop(owner,key):
    with LOCK:
        item=studio_uploads.get(owner)
        if item and item['key']==key:
            studio_uploads.pop(owner)
            item['timer'].cancel()
            item['file'].close()

def studio_transfer(owner,d):
    item=studio_uploads.get(owner)
    key=d.get('upload')
    writing=d.get('op')=='chunk'
    if writing:
        size=d.get('size')
        studio_check(type(size)==int and 0<size<=STUDIO_LIMIT,'Choose a ZIP up to 256 MB.')
        data=d.get('data')
        studio_check(isinstance(data,str) and 0<len(data)<=4194304,'Invalid ZIP part.')
        try:part=base64.b64decode(data,validate=True)
        except ValueError:raise Problem('Invalid ZIP part.')
        if key is None:
            studio_check(d.get('offset')==0 and len(part)<=size,'Invalid first ZIP part.')
            if item:studio_drop(owner,item['key'])
            studio_check(len(studio_uploads)<4,'Other catalog uploads are in progress. Try again shortly.')
            key=secrets.token_hex(24)
            item=studio_uploads[owner]=dict(key=key,file=tempfile.TemporaryFile(),size=size,n=0,hash=hashlib.sha256())
    studio_check(item and item['key']==key,'ZIP upload expired. Validate and preview again.')
    if 'timer' in item:item['timer'].cancel()
    def expire():
        with LOCK:
            if item['timer'] is timer:studio_drop(owner,key)
    timer=item['timer']=threading.Timer(900,expire)
    timer.daemon=True
    timer.start()
    if writing:
        studio_check(size==item['size'] and d.get('offset')==item['n'] and item['n']+len(part)<=size,'Invalid ZIP part order or size.')
        try:
            item['file'].write(part)
            item['file'].flush()
        except OSError:
            studio_drop(owner,key)
            raise Problem('Could not store ZIP. Check server disk space.')
        item['hash'].update(part)
        item['n']+=len(part)
        return dict(upload=key,offset=item['n'])
    studio_check(item['n']==item['size'],'Incomplete ZIP. Validate and preview again.')
    return item

def studio_seed(s):
    rows=[]
    def add(kind,key,name,**kw):
        rows.append(dict(id=key,name=name,kind=kind,visible=False,sort_order=len(rows),**kw))
    for x in s['categories']:add('category',x['id'],x['name'])
    for key,g in zip(('location','method','design'),s['modifier_groups']):
        add('modifier',key,g['name'],options=[dict(label=n,extra=0) for n in g['options']])
    for key,name,labels in [('color','Color',['White', 'Black', 'Natural', 'Soft Cream', 'Tan', 'Peach', 'Dust', 'Vintage Brown', 'Chestnut', 'Burnt Orange', 'Yellow', 'Military Green', 'Evergreen', 'Bright Green', 'Sage', 'Navy', 'True Royal', 'Teal', 'Team Purple', 'Maroon', 'Charity Pink', 'Red', 'Storm', 'Asphalt', 'Heather Gray']),('size','Size',['S','M','L','XL','2XL','3XL']),('brand','Brand',[]),('style','Style',['Short sleeve','Long sleeve','Hoodie','Sweatshirt'])]:
        add('modifier',key,name,options=[dict(label=n,extra=0) for n in labels])
    add('modifier','tee-size','Shirt size',options=[dict(label=n,extra=p) for n,p in [('Youth S',0),('Youth M',0),('Youth L',0),('Youth XL',0),('XS',250),('S',250),('M',250),('L',250),('XL',450),('2XL',650),('3XL',650)]])
    add('modifier','tee-placement','Print placement',options=[dict(label='Front only',extra=0),dict(label='Back only',extra=100),dict(label='Front and back',extra=500)])
    for x in s['packages']:
        add('package',x['name'].split()[0].lower(),x['name'],categories=['category-3','category-4'],quantity=x['quantity'],price=x['proposed_price_cents'],components=[],groups=['color','size','location','method'],verification_required=True)
    x=s['services'][0]
    add('service','bring-your-own',x['name'],categories=['category-5'],price=x['price_per_print_cents'],minimum=x['minimum_order_cents'],groups=['location','method','design'],verification_required=True)
    for i,x in enumerate(s['merchandise']):
        add('product','yfc-'+str(i+1),x['name'],categories=['category-9'],color=x['color'],groups=['size'],price=None)
    for num,title in [(1,'Custom T-Shirts'),(2,'Custom Hoodies & Sweatshirts'),(3,'Workwear'),(6,'Ministry Shirts'),(7,'Team Shirts'),(8,'Seasonal Shirts')]:
        add('product','custom-'+str(num),title,categories=['category-'+str(num)],groups=['color','size','style','location','method','design'],price=None)
    add('banner','home',s['tagline'],description='Custom apparel for your crew, school or ministry.',target='category-1')
    add('collection','faith','Wear your faith',description='Youth for Christ merchandise')
    for x in rows:
        if x['id'].startswith('yfc-'):x['categories'].append('faith')
    add('page','purpose','Our purpose',description='Every purchase supports Mississippi Gulf Coast Youth for Christ and helps local teens build friendships and explore faith.')
    add('page','contact','Contact us',description='The Print Shop · 321 Pass Road, Gulfport, MS 39507 · 228-864-0788 · office@coastyfc.com')
    add('page','pickup','Pickup & payment',description='We confirm your design and price before printing. Pay in store at pickup.')
    for x in rows:
        if x['id'].startswith('custom-'):
            x.update(upload=True,description='Send your design and quantities for a custom print quote.')
        if x['id']=='custom-1':
            x.update(name='Custom T-Shirt',description='Pick a shirt color, choose sizes for your group and add your artwork.',groups=['color','tee-placement','tee-size'],price=1350,verification_required=True)
        if x['kind']=='package':x['description']='A workwear package for your crew. Contact us for available garment combinations.'
        if x['kind']=='service':x['description']='Bring your own garments. Select your printing preferences and enter the number of prints.'
        if x['kind']=='product' and x['id'].startswith('yfc-'):x['description']='Youth for Christ merchandise · '+x['color']
    return rows

def studio_check(ok,msg):
    if not ok:raise Problem(msg)

def studio_validate(rows):
    check=studio_check
    check(type(rows)==list and len(rows)<=1500 and len(json.dumps(rows))<3500000,'Catalog limit is 1,500 records or 3.5 MB of text.')
    ids={};names=set()
    for x in rows:
        check(isinstance(x,dict),'Expected a catalog record.')
        key=x.get('id');kind=x.get('kind')
        check(isinstance(key,str) and re.fullmatch('[a-z0-9][a-z0-9_-]{0,63}',key) and kind in STUDIO_KINDS,'Check ID and record type.')
        check(key!='shop','The ID shop is reserved.')
        check(key not in ids,'Duplicate ID: '+key)
        ids[key]=x
        def string(v,maxlen=120):
            check(isinstance(v,str) and len(v)<=maxlen and not re.search(r'[\x00-\x08\ud800-\udfff]',v),'Check text in '+key)
        def number(v,low=0,high=99999999):
            check(type(v)==int and low<=v<=high,'Check price, quantity or order in '+key)
        check(not set(x)-set('kind name id visible archived sort_order description image artwork target seo_title seo_description minimum price quantity tiers categories groups options components mockups color verification_required upload'.split()),'Unknown field in '+key)
        for k in ['visible','archived','verification_required','upload']:check(type(x.get(k,False))==bool,'Expected true or false in '+key)
        for k in ['name','color','target','seo_title','description','seo_description']:
            string(x.get(k,''),3000 if k=='description' else 250 if k=='seo_description' else 120)
        check(x.get('name','').strip(),'Name required for '+key)
        pair=kind,' '.join(x['name'].casefold().split())
        check(pair not in names,'Duplicate '+kind+' name: '+x['name'])
        names.add(pair)
        number(x.get('sort_order',0))
        if x.get('price') is not None:number(x['price'])
        number(x.get('minimum',0));number(x.get('quantity',1),1,100000)
        for k in ['categories','groups','options','components','tiers','mockups']:
            values=x.get(k,[])
            check(type(values)==list and len(values)<=150,'Invalid '+k+' in '+key)
            seen=set()
            for v in values:
                if k in ('categories','groups'):string(v);label=v
                else:
                    fields={'tiers':{'qty','price'},'components':{'label','qty','substitution','extra'},'options':{'label','extra'},'mockups':{'label','image'}}[k]
                    check(isinstance(v,dict) and not set(v)-fields,'Check '+k+' in '+key)
                    if k=='tiers':number(v.get('price'));label=str(v.get('qty'))
                    else:
                        string(v.get('label'));label=v['label'].strip().casefold()
                    if k in ('tiers','components'):number(v.get('qty'),1,100000)
                    if k=='components':string(v.get('substitution',''))
                    if k=='mockups':check(v.get('image'),'Choose a mockup picture.')
                    number(v.get('extra',0))
                check(label and label not in seen,'Missing or duplicate '+k+' in '+key);seen.add(label)
        for path,private in studio_paths([x]):
            check(isinstance(path,str) and re.fullmatch(r'(artwork|images)/[A-Za-z0-9_-][A-Za-z0-9_.-]{0,125}',path) and path.startswith('artwork/' if private else 'images/'),'Invalid media path for '+key)
    for x in rows:
        for field,allowed in [('categories',('category','collection')),('groups',('modifier',)),('target',('category','collection','product','package','service','page'))]:
            for key in ([x[field]] if field=='target' and x.get(field) else [] if field=='target' else x.get(field,[])):
                check(key in ids and ids[key]['kind'] in allowed,'Missing '+field+' reference '+key+' in '+x['name'])
    return ids

def studio_paths(rows):
    for x in rows:
        if x.get('image'):yield x['image'],False
        if x.get('artwork'):yield x['artwork'],True
        for m in x.get('mockups',[]):yield m['image'],False

def studio_blob(path,raw):
    studio_check(0<len(raw)<=8*1024*1024,'Use files up to 8 MB each.')
    if path.startswith('artwork/'):
        studio_check(path.lower().endswith(('.pdf','.png','.jpg','.jpeg','.svg','.ai','.eps','.psd','.tif','.tiff')),'Unsupported production file.')
        return
    from PIL import Image
    try:
        with Image.open(studio_io.BytesIO(raw),formats=['PNG','JPEG','WEBP']) as im:
            studio_check(im.width*im.height<=16000000 and not getattr(im,'is_animated',False),'Use a still image up to 16 megapixels.')
            im.load()
            studio_check(path.lower().split('.')[-1] in {'JPEG':['jpg','jpeg'],'PNG':['png'],'WEBP':['webp']}[im.format],'Check the picture extension.')
    except (OSError,ValueError,Image.DecompressionBombError) as exc:raise Problem('Invalid website picture.') from exc

def studio_unpack(encoded,source=None):
    try:
        if source is None:
            raw=base64.b64decode(encoded,validate=True)
            studio_check(len(raw)<=STUDIO_LIMIT,'ZIP exceeds 256 MB.')
            source=studio_io.BytesIO(raw)
        with studio_zip.ZipFile(source) as z:
            files={};total=0
            studio_check(len(z.infolist())<=501,'Too many files.')
            for f in z.infolist():
                if f.filename in ('artwork/','images/'):continue
                total+=f.file_size
                studio_check(total<=STUDIO_LIMIT,'Expanded ZIP exceeds 256 MB.')
                studio_check(f.filename not in files and f.file_size<=8388608 and f.compress_type in (0,8) and not f.flag_bits&1,'Duplicate, encrypted or oversized ZIP entry.')
                files[f.filename]=z.read(f)
            manifest=json.loads(files.pop('catalog.json').decode('utf-8-sig'))
            studio_check(isinstance(manifest,dict) and manifest.get('schema_version')==1,'Expected catalog.json schema 1.')
            rows=manifest['records']
            studio_validate(rows)
            studio_check(not set(files)-{p for p,_ in studio_paths(rows)},'ZIP contains unreferenced files.')
            return rows,files
    except (ValueError,TypeError,OSError,KeyError,EOFError,RecursionError,studio_zip.BadZipFile,RuntimeError,studio_zlib.error) as e:raise Problem('Check the ZIP and catalog.json.') from e

def studio_read(c):
    row=c.execute('SELECT * FROM studio_catalog WHERE id=1').fetchone()
    if not row:return dict(revision=0,records=studio_seed(STUDIO_SEED),live=[],verified={})
    return dict(revision=row['revision'],**json.loads(row['body']))

def studio_hash(row):
    return hashlib.sha256(json.dumps(row,sort_keys=True).encode()).hexdigest()

def studio_signature(row,ids):
    return studio_hash([row]+[ids[k] for k in row.get('groups',[])])

def studio_guard(u):
    if not has_permission(u,'manage_pos'):raise Problem('Manage POS permission required.',403)

def studio_visible(rows,verified,preview=False):
    result=[];ids={x['id']:x for x in rows}
    for x in rows:
        if x.get('archived') or not(preview or x.get('visible')):continue
        if not preview:
            if x['kind']=='package':
                studio_check(x.get('components') and sum(i['qty'] for i in x['components'])==x.get('quantity'),'Check package quantities for '+x['name'])
            if x.get('verification_required') or x['id'] in STUDIO_PROPOSED or x['kind'] in ('package','service'):
                studio_check(x.get('price') and verified.get(x['id'])==studio_signature(x,ids),'Verify pricing in OFFICE for '+x['name'])
            if x['kind']=='modifier':studio_check(x.get('options'),'Add options for '+x['name'])
        result.append({k:v for k,v in x.items() if k not in ('artwork','verification_required','visible','archived')})
    if not preview:studio_validate(result)
    return sorted(result,key=lambda x:x.get('sort_order',0))

def studio_office(c,u,d):
    studio_guard(u)
    state=studio_read(c);rows=state['records'];op=d.get('op')
    def report():
        return dict(revision=state['revision'],records=rows,verified=list(state['verified']),published=len(state['live']))
    if op=='read':return report()
    if op=='artwork':
        key=d.get('id')
        path=next((x.get('artwork') for x in rows if x['id']==key),None)
        studio_check(path,'No production file for this item.')
        raw=c.execute('SELECT body FROM studio_assets WHERE path=?',(path,)).fetchone()[0]
        return dict(filename=path.split('/')[1],data=base64.b64encode(raw).decode())
    if op=='requests':
        return dict(requests=[dict(r) for r in c.execute('SELECT s.*,w.created,w.contact,w.items,w.stage FROM studio_requests s JOIN web_print_requests w ON s.id=w.id ORDER BY s.id DESC LIMIT 500')])
    if op=='review':
        status=d.get('status');note=d.get('note','')
        studio_check(status in ['New','Reviewing','Quoted','Accepted','Declined','Archived'] and isinstance(note,str) and len(note)<=2000,'Check review status and note.')
        if not c.execute('UPDATE studio_requests SET status=?,note=?,revision=revision+1 WHERE id=? AND revision=?',(status,note,pos_int(d.get('id'),'request',1),pos_int(d.get('revision'),'revision',0))).rowcount:raise Problem('Reload this request.',409)
        c.execute('INSERT INTO audit VALUES(?,?,?,?)',(dt.datetime.now().isoformat(),u['name'],'Print Shop review '+status,str(d['id'])))
        c.commit();return dict(ok=True)
    if op=='export':
        out=studio_io.BytesIO()
        with studio_zip.ZipFile(out,'w',studio_zip.ZIP_DEFLATED) as z:
            z.writestr('catalog.json',json.dumps(dict(schema_version=1,records=rows),indent=2))
            total=0
            for path in sorted(set(p for p,_ in studio_paths(rows))):
                blob=c.execute('SELECT body FROM studio_assets WHERE path=?',(path,)).fetchone()[0]
                total+=len(blob);studio_check(total<=STUDIO_LIMIT,'Catalog too large for a single export.')
                z.writestr(path,blob)
        return dict(zip=base64.b64encode(out.getvalue()).decode())
    if d.get('revision')!=state['revision']:raise Problem('Catalog changed. Reload before saving.',409)
    if op=='chunk':return studio_transfer(u['name'],d)
    files={};upload=None
    if op in ('preview','import'):
        if 'upload' in d:upload=studio_transfer(u['name'],d)
        batch,files=studio_unpack(d.get('zip'),upload['file'] if upload else None)
        current={x['id']:x for x in rows}
        changed=[];added=[]
        for x in batch:
            key=x['id']
            if key in current:
                studio_check(x['kind']==current[key]['kind'],'Cannot replace a different record type.')
                changed.append(key)
            else:added.append(key)
            x['visible']=False
            current[key]=x
        rows=list(current.values())
        token=upload['hash'].hexdigest() if upload else hashlib.sha256(d['zip'].encode()).hexdigest()
        if op=='import':
            studio_check(token==d.get('token') and (not changed or d.get('replace') is True),'Preview first and confirm matching IDs.')
    elif op=='save':
        previous={x['id']:x for x in rows}
        rows=d.get('records')
        updated=studio_validate(rows)
        studio_check(all(k in updated and updated[k]['kind']==v['kind'] for k,v in previous.items()),'Archive existing records instead of deleting or changing type.')
        studio_check(isinstance(d.get('files',[]),list),'Check upload list.')
        for item in d.get('files',[]):
            try:files[item['path']]=base64.b64decode(item['data'],validate=True)
            except (KeyError,TypeError,ValueError) as e:raise Problem('Check upload.') from e
    elif op not in ('publish','verify'):raise Problem('Unknown catalog action.')
    ids=studio_validate(rows)
    paths=set(p for p,_ in studio_paths(rows))
    studio_check(set(files)<=paths,'Unused upload.')
    existing=dict(c.execute('SELECT path,length(body) FROM studio_assets'))
    for path,blob in files.items():
        studio_blob(path,blob)
        if path in existing:studio_check(c.execute('SELECT body FROM studio_assets WHERE path=?',(path,)).fetchone()[0]==blob,'Use a new filename for changed artwork or pictures.')
        existing[path]=len(blob)
    studio_check(paths<=existing.keys(),'Missing referenced media.')
    studio_check(len(paths)<=500 and sum(existing[p] for p in paths)<=STUDIO_LIMIT,'Combined catalog exceeds 500 files or 256 MB of media.')
    if op=='preview':return dict(added=added,matching=changed,token=token,files=len(files),records=[dict(id=x['id'],name=x['name'],kind=x['kind'],price=x.get('price')) for x in batch])
    state['verified']={k:v for k,v in state['verified'].items() if k in ids and v==studio_signature(ids[k],ids)}
    if op=='verify':
        key=d.get('id')
        studio_check(isinstance(key,str) and key in ids and ids[key].get('price'),'Save a priced record first.')
        state['verified'][key]=studio_signature(ids[key],ids)
    if op=='publish':
        studio_check(d.get('confirm') is True,'Confirm publication.')
        state['live']=studio_visible(rows,state['verified'])
    state['records']=rows
    for path,blob in files.items():c.execute('INSERT OR IGNORE INTO studio_assets VALUES(?,?)',(path,blob))
    rev=state.pop('revision')+1
    c.execute('INSERT INTO studio_catalog VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET revision=excluded.revision,body=excluded.body',(rev,json.dumps(state)))
    c.execute('INSERT INTO audit VALUES(?,?,?,?)',(dt.datetime.now().isoformat(),u['name'],'Print Shop '+op,str(rev)+' '+str(d.get('id',''))[:64]))
    c.commit()
    if upload:studio_drop(u['name'],upload['key'])
    state['revision']=rev
    return report()

def studio_order(c,data,cart,notes):
    live=studio_read(c)['live'];index={x['id']:x for x in live}
    check=studio_check
    check(live and data.get('version')==studio_hash(live),'The store changed. Reload and review pricing.')
    intent=data.get('intent')
    check(intent in ('Pickup','Quote','Price match'),'Choose a request type.')
    contact=data.get('email','')
    check(isinstance(contact,str) and len(contact)<=180 and (not contact or re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',contact)),'Check your email.')
    if intent!='Pickup':check(notes,'Please describe your project or price match.')
    expanded=[]
    for design,entry in enumerate(cart,1):
        if 'sizes' not in entry:
            expanded.append(entry);continue
        product=index.get(entry.get('id')) if isinstance(entry.get('id'),str) else None
        size_key=entry.get('size_key')
        check(product and size_key in product.get('groups',[]) and isinstance(entry.get('choices'),dict),'Invalid size choice.')
        check(isinstance(entry['sizes'],list) and 1<=len(entry['sizes'])<=40,'Use up to 40 size rows.')
        for line in entry['sizes']:
            check(isinstance(line,dict),'Check the size rows.')
            expanded.append(dict(entry,choices={**entry['choices'],size_key:line.get('size')},qty=line.get('qty'),cents=line.get('cents'),_design=design))
    cart=expanded
    items=[];counts={};totals={};last={}
    for entry in cart:
        key=entry.get('id')
        if isinstance(key,str):counts[key]=counts.get(key,0)+pos_int(entry.get('qty'),'quantity',1,999)
    for entry in cart:
        key=entry.get('id')
        qty=pos_int(entry.get('qty'),'quantity',1,999)
        if not key and intent!='Pickup':
            items.append(dict(name=intent+' · Custom project',quantity=qty,cents=0,quote_only=True));continue
        x=index.get(key) if isinstance(key,str) else None
        check(x and x['kind'] in STUDIO_SALES,'This item is no longer listed.')
        check(intent!='Pickup' or not x.get('upload') or entry.get('_attached'),'Attach the required design.')
        choices=entry.get('choices');subs=entry.get('substitutions')
        check(type(choices)==dict and set(choices)==set(x.get('groups',[])) and type(subs)==list and all(type(n)==int for n in subs),'Choose all options.')
        labels=['Design '+str(entry['_design']),x['name']] if 'sizes' in entry else [x['name']];extra=0
        if x.get('color') and 'color' not in choices:labels.append(x['color'])
        for g in x.get('groups',[]):
            group=index[g]
            opt=next((o for o in group['options'] if o['label']==choices[g]),None)
            check(opt,'Choose an available '+group['name'])
            labels.append(group['name']+': '+opt['label']);extra+=opt.get('extra',0)
        components=x.get('components',[])
        check(set(subs)<={i for i,v in enumerate(components) if v.get('substitution')},'Check substitutions.')
        for i,part in enumerate(components):
            label=part['label']
            if i in subs:label=part['substitution'];extra+=part.get('extra',0)
            labels.append(str(part['qty'])+' × '+label)
        unit=x.get('price')
        for tier in sorted(x.get('tiers',[]),key=lambda t:t['qty']):
            if counts[key]>=tier['qty']:unit=tier['price']
        check(unit is not None or intent!='Pickup','Request a quote for unpriced items.')
        amount=(unit+extra)*qty if unit is not None else 0
        if unit is not None:
            totals[key]=totals.get(key,0)+amount
            last[key]=len(items)
        items.append(dict(name=intent+' · '+' · '.join(labels),quantity=qty,cents=amount,product=key,quote_only=unit is None))
    for key,total in totals.items():
        items[last[key]]['cents']+=max(0,index[key].get('minimum',0)-total)
    for entry,item in zip(cart,items):
        if 'product' in item:check(entry.get('cents')==item['cents'],'Review the updated total.')
    return items,intent,contact

def studio_page(handler,request):
    key=request.path
    if key in STUDIO_WEB:
        mime,source=STUDIO_WEB[key]
        return handler.send(source.encode(),kind=mime)
    with LOCK,connect() as c:
        state=studio_read(c)
        draft=key.startswith('/api/print-shop/draft')
        if draft:studio_guard(handler.user())
        rows=state['records'] if draft else state['live']
        if key in ('/api/print-shop/store','/api/print-shop/draft'):
            public=studio_visible(rows,{},True) if draft else rows
            return handler.send(dict(records=public,version=studio_hash(public)))
        path='images/'+key.rsplit('/',1)[1]
        if path not in {p for p,private in studio_paths(rows) if not private}:raise Problem('Picture not found.',404)
        raw=c.execute('SELECT body FROM studio_assets WHERE path=?',(path,)).fetchone()[0]
        return handler.send(raw,kind='image/'+{'jpg':'jpeg','jpeg':'jpeg','png':'png','webp':'webp'}[path.split('.')[-1].lower()])
