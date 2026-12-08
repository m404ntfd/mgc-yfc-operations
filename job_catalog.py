"""Managed employee jobs. Aliases preserve existing assignment/shift names."""

def work_jobs_init(c):
    c.executescript('''
CREATE TABLE IF NOT EXISTS work_job_catalog(
 id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
 active INTEGER NOT NULL DEFAULT 1, revision INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS work_job_aliases(
 name TEXT PRIMARY KEY COLLATE NOCASE, job INTEGER NOT NULL REFERENCES work_job_catalog(id));
''')
    for row in c.execute('SELECT name FROM work_job_definitions').fetchall():
        work_job_ensure(c,row['name'])


def work_job_record(c,name):
    return c.execute('SELECT j.* FROM work_job_catalog j JOIN work_job_aliases a ON a.job=j.id WHERE a.name=?',(name,)).fetchone()


def work_job_name(value):
    if not isinstance(value,str) or not 1<=len(value.strip())<=80 or not value.strip().isprintable():
        raise Problem('Enter a job name with 1 to 80 characters.')
    return value.strip()


def work_job_ensure(c,name):
    row=work_job_record(c,name)
    if row:return row
    ident=c.execute('INSERT INTO work_job_catalog(name) VALUES(?)',(name,)).lastrowid
    c.execute('INSERT INTO work_job_aliases VALUES(?,?)',(name,ident))
    c.execute('INSERT OR IGNORE INTO work_job_definitions VALUES(?)',(name,))
    return work_job_record(c,name)


def work_job_current(c,name):
    row=work_job_record(c,name)
    return row['name'] if row else name


def work_jobs_active(c):
    return [r['name'] for r in c.execute('SELECT name FROM work_job_catalog WHERE active=1 ORDER BY name COLLATE NOCASE')]


def work_job_aliases(c):
    return {r['alias']:r['name'] for r in c.execute('SELECT a.name AS alias,j.name FROM work_job_aliases a JOIN work_job_catalog j ON j.id=a.job')}


def work_jobs_data(c):
    aliases={r['name'].casefold():r['job'] for r in c.execute('SELECT * FROM work_job_aliases')}
    assigned={};shifts={}
    for row in c.execute('SELECT body FROM work_assignments'):
        for ident in {aliases.get(n.casefold()) for n in json.loads(row['body']).get('jobs',[])}:
            if ident:assigned[ident]=assigned.get(ident,0)+1
    for row in c.execute('SELECT job,count(*) AS total FROM work_shifts GROUP BY job'):
        ident=aliases.get(row['job'].casefold())
        if ident:shifts[ident]=shifts.get(ident,0)+row['total']
    return dict(jobs=work_jobs_active(c),catalog=[dict(r,active=bool(r['active']),assigned=assigned.get(r['id'],0),
        shifts=shifts.get(r['id'],0)) for r in c.execute('SELECT * FROM work_job_catalog ORDER BY active DESC,name COLLATE NOCASE')])


def work_job_options(c,assignment):
    retained=set(assignment['jobs'])
    return [dict(name=r['name'],active=bool(r['active'])) for r in c.execute('SELECT name,active FROM work_job_catalog ORDER BY name COLLATE NOCASE')
            if r['active'] or r['name'] in retained]


def work_jobs_edit(c,u,data):
    # Serialize the revision check and update so two editors cannot overwrite.
    c.execute('BEGIN IMMEDIATE')
    action=data.get('action')
    if action not in ('add','edit','remove','restore'):raise Problem('Choose a valid job action.')
    before=None
    if action=='add':
        name=work_job_name(data.get('name'))
        if work_job_record(c,name):raise Problem('This job name already exists, including removed jobs. Edit or restore that job instead.',409)
        if len(work_jobs_active(c))>=200:raise Problem('Use up to 200 active jobs.')
        row=work_job_ensure(c,name)
    else:
        if type(data.get('id')) is not int or type(data.get('revision')) is not int:raise Problem('Choose a current job.')
        row=c.execute('SELECT * FROM work_job_catalog WHERE id=?',(data['id'],)).fetchone()
        if not row or row['revision']!=data['revision']:raise Problem('This job changed. Refresh the job list and try again.',409)
        before=dict(row)
        if action=='edit':
            name=work_job_name(data.get('name'));collision=work_job_record(c,name)
            if collision and collision['id']!=row['id']:raise Problem('This job name is already in use.',409)
            c.execute('UPDATE work_job_catalog SET name=?,revision=revision+1 WHERE id=?',(name,row['id']))
            c.execute('INSERT OR IGNORE INTO work_job_aliases VALUES(?,?)',(name,row['id']))
            c.execute('INSERT OR IGNORE INTO work_job_definitions VALUES(?)',(name,))
        else:
            if action=='restore' and not row['active'] and len(work_jobs_active(c))>=200:raise Problem('Use up to 200 active jobs.')
            c.execute('UPDATE work_job_catalog SET active=?,revision=revision+1 WHERE id=?',(int(action=='restore'),row['id']))
    after=dict(c.execute('SELECT * FROM work_job_catalog WHERE id=?',(row['id'],)).fetchone())
    c.execute('INSERT INTO audit VALUES(?,?,?,?)',(dt.datetime.now().isoformat(timespec='seconds'),u['name'],
        'Employee job '+{'add':'created','edit':'edited','remove':'removed','restore':'restored'}[action],json.dumps(dict(before=before,after=after))))
    return work_jobs_data(c)


def work_jobs_legacy_save(c,u,data):
    """Compatibility for older clients' list editor; never erase linked names."""
    jobs=data.get('jobs')
    if not isinstance(jobs,list) or len(jobs)>200:raise Problem('Enter up to 200 job names.')
    names=list(dict.fromkeys(work_job_name(n) for n in jobs))
    active=set(work_jobs_active(c))
    used={work_job_current(c,n) for r in c.execute('SELECT body FROM work_assignments') for n in json.loads(r['body'])['jobs']}
    used.update(work_job_current(c,r['job']) for r in c.execute("SELECT DISTINCT job FROM work_shifts WHERE job!=''"))
    selected={work_job_current(c,n) for n in names}
    if not used.intersection(active)<=selected:raise Problem('Jobs used by an employee or saved shift cannot be removed in this older editor. Use Jobs in OFFICE.',409)
    for name in names:
        row=work_job_ensure(c,name)
        if not row['active']:raise Problem('Restore this removed job in OFFICE before selecting it.',409)
    for name in active-selected:
        c.execute('UPDATE work_job_catalog SET active=0,revision=revision+1 WHERE name=?',(name,))
    c.execute('INSERT INTO audit VALUES(?,?,?,?)',(dt.datetime.now().isoformat(timespec='seconds'),u['name'],'Employee job list saved',json.dumps(names)))


def work_jobs_validate_assignment(c,account,jobs,primary,strict=False):
    retained=set(work_assignment(c,account)['jobs']);result=[]
    for name in jobs:
        row=work_job_record(c,name)
        if not row and strict:raise Problem('Choose jobs from the configured job list. Add new jobs in OFFICE first.')
        if not row:row=work_job_ensure(c,name)  # Authorized older client compatibility.
        if not row['active'] and row['name'] not in retained:raise Problem('This job was removed. Choose an active job.',409)
        if row['name'] not in result:result.append(row['name'])
    return result,work_job_current(c,primary) if isinstance(primary,str) else primary


def work_job_check_shift(c,job,old=None):
    row=work_job_record(c,job)
    if row and not row['active'] and not (old and work_job_current(c,old['job'])==row['name']):
        raise Problem('This job was removed. Choose an active job for a new shift.',409)
