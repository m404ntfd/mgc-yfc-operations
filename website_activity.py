"""Permission-scoped access to anonymous website activity; no operational writes."""
from urllib.request import HTTPRedirectHandler, build_opener

WEBSITE_ACTIVITY_URL='https://coastyfc.com/api/website-activity/report'
WEBSITE_ACTIVITY_GRANTS={}
WEBSITE_ACTIVITY_SITES={'coast':'Coast YFC','thrift':'Thrift Mart','binopoly':'Binopoly'}


def website_activity_query(query):
    allowed={'start','end','site','page','form','offset'}
    if set(query)-allowed or any(len(v)!=1 for v in query.values()):
        raise Problem('Invalid website report filters.')
    result={key:query.get(key,[''])[0] for key in allowed}
    try:
        start=dt.date.fromisoformat(result['start']);end=dt.date.fromisoformat(result['end'])
        if start.isoformat()!=result['start'] or end.isoformat()!=result['end'] or not 0<=(end-start).days<=365:raise ValueError()
        offset=int(result['offset'] or '0')
        if offset<0 or offset>1000000 or offset%50:raise ValueError()
    except (ValueError,TypeError):raise Problem('Choose a valid date range of up to 366 days.')
    if result['site'] and result['site'] not in WEBSITE_ACTIVITY_SITES:raise Problem('Choose a listed website.')
    if len(result['page'])>100 or (result['page'] and not re.fullmatch(r'/[a-z0-9/-]*',result['page'])):raise Problem('Choose a listed page.')
    if result['form'] and result['form'] not in ('pickup','speaker','contact','print','employment'):raise Problem('Choose a listed form.')
    result['offset']=offset
    return result


def website_activity_issue(u,query):
    if not has_permission(u,'view_website_activity'):raise Problem('Website activity permission is required.',403)
    now=time.time()
    for key,value in list(WEBSITE_ACTIVITY_GRANTS.items()):
        if value['expires']<=now:WEBSITE_ACTIVITY_GRANTS.pop(key,None)
    if len(WEBSITE_ACTIVITY_GRANTS)>=200:raise Problem('Website reports are busy. Please try again shortly.',429)
    token=secrets.token_urlsafe(32)
    WEBSITE_ACTIVITY_GRANTS[hashlib.sha256(token.encode()).hexdigest()]={'name':u['name'],'query':query,'expires':now+45}
    return token


def website_activity_redeem(c,data):
    token=data.get('token')
    if set(data)!={'token'} or not isinstance(token,str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}',token):raise Problem('Invalid website report authorization.',403)
    grant=WEBSITE_ACTIVITY_GRANTS.pop(hashlib.sha256(token.encode()).hexdigest(),None)
    if not grant or grant['expires']<=time.time():raise Problem('Website report authorization expired.',403)
    # Check the current account/role, including revocations since the report began.
    person=c.execute('SELECT admin FROM users WHERE name=?',(grant['name'],)).fetchone()
    role=c.execute('SELECT r.body FROM permission_roles r JOIN user_roles a ON a.role_id=r.id WHERE a.name=?',(grant['name'],)).fetchone()
    individual=c.execute('SELECT body FROM user_grants WHERE name=?',(grant['name'],)).fetchone()
    permissions=json.loads((role or individual)['body']) if role or individual else {}
    if not person or not (person['admin'] or permissions.get('view_website_activity')):raise Problem('Website activity permission is required.',403)
    return {'allowed':True,'audience':'coastyfc-website-activity','query':grant['query']}


class WebsiteActivityNoRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):return None


def website_activity_fetch(token):
    request=Request(WEBSITE_ACTIVITY_URL,headers={'Authorization':'Bearer '+token,'Accept':'application/json','User-Agent':'CoastYouth-Operations-Website-Reports'})
    with build_opener(WebsiteActivityNoRedirect()).open(request,timeout=15) as response:
        raw=response.read(1000001)
        if len(raw)>1000000:raise ValueError('Website report exceeds the response limit')
        return json.loads(raw)


def website_activity_clean(result):
    """Enforce the metadata-only contract even if the website adds other fields."""
    def number(value):
        if type(value) is not int or value<0:raise ValueError('Invalid count')
        return value
    def short(value):
        if not isinstance(value,str) or len(value)>150:raise ValueError('Invalid label')
        return value
    def rows(key,columns,limit=10000):
        values=result[key]
        if not isinstance(values,list) or len(values)>limit:raise ValueError('Invalid rows')
        return [{name:convert(row[name]) for name,convert in columns.items()} for row in values]
    return dict(tracking_since=number(result['tracking_since']) if result['tracking_since'] is not None else None,
        totals={key:number(result['totals'][key]) for key in ('views','submissions','pages')},
        sites=rows('sites',dict(site=short,views=number,submissions=number),3),
        pages=rows('pages',dict(site=short,page=short,views=number,submissions=number)),
        forms=rows('forms',dict(site=short,page=short,form=short,submissions=number)),
        daily=rows('daily',dict(day=short,views=number,submissions=number),366),
        submissions=rows('submissions',dict(site=short,page=short,form=short,created=number,reference=short),50),
        submission_count=number(result['submission_count']),
        catalog=dict(pages=[{k:short(row[k]) for k in ('site','path','label')} for row in result['catalog']['pages']],forms=[short(value) for value in result['catalog']['forms']]))


def website_activity_report(u,query):
    filters=website_activity_query(query)
    with LOCK:token=website_activity_issue(u,filters)
    try:
        result=website_activity_fetch(token)
        if not isinstance(result,dict) or result.get('service')!='coastyfc-website-activity':raise ValueError('Unexpected website report')
        # Return only the reporting contract, never provider error text or extra fields.
        report=website_activity_clean(result)
        report.update(filters=filters,page_size=50,timezone='America/Chicago')
        return report
    except Exception:
        raise Problem('Website reporting is not available yet. Check the website connection and try again. Your other OFFICE tools remain available.',503)
    finally:
        with LOCK:WEBSITE_ACTIVITY_GRANTS.pop(hashlib.sha256(token.encode()).hexdigest(),None)
