"""Shared pickup request availability. Existing dispatch records stay untouched."""

def online_requests_init(c):
    c.execute('''CREATE TABLE IF NOT EXISTS online_request_settings(
        id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL,
        paused_until REAL NOT NULL, changed_at REAL NOT NULL, actor TEXT NOT NULL)''')
    c.execute("INSERT OR IGNORE INTO online_request_settings VALUES(1,0,0,0,'')")
    c.execute('''CREATE TABLE IF NOT EXISTS online_request_blockouts(
        date TEXT PRIMARY KEY, created REAL NOT NULL, actor TEXT NOT NULL)''')


def online_requests_today():
    from zoneinfo import ZoneInfo
    return dt.datetime.fromtimestamp(time.time(),ZoneInfo('America/Chicago')).date().isoformat()


def online_requests_status(c):
    row=c.execute('SELECT * FROM online_request_settings WHERE id=1').fetchone()
    now=time.time();until=row['paused_until'] if row else 0
    paused=until>now
    return dict(service='coastyouth-online-requests',supported=True,paused=paused,
                status='paused' if paused else 'active',paused_until=until if paused else None,
                server_now=now,revision=row['revision'] if row else 0,
                blocked_dates=[r['date'] for r in c.execute(
                    'SELECT date FROM online_request_blockouts WHERE date>=? ORDER BY date',(online_requests_today(),))])


def online_requests_date(value):
    try:
        if not isinstance(value,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',value):raise ValueError()
        return dt.date.fromisoformat(value)
    except ValueError:raise Problem('Choose a valid calendar date.')


def online_requests_blockouts(c,u,d):
    if not has_permission(u,'review_requests'):
        raise Problem('Review and approve requests permission is required to manage blocked dates.',403)
    current=online_requests_status(c)
    if type(d.get('revision')) is not int or d['revision']!=current['revision']:
        raise Problem('Online request availability changed. Review the refreshed dates and try again.',409)
    action=d.get('action')
    if action=='add':
        first=online_requests_date(d.get('start'));last=online_requests_date(d.get('end') or d.get('start'))
        if first.isoformat()<online_requests_today():raise Problem('Choose today or a future date.')
        count=(last-first).days+1
        if not 1<=count<=366:raise Problem('Choose an end date on or after the start, up to 366 days at a time.')
        dates=[(first+dt.timedelta(days=i)).isoformat() for i in range(count)]
        if len(set(current['blocked_dates']).union(dates))>3660:raise Problem('Up to 3,660 upcoming dates can be blocked.')
        changed=[day for day in dates if day not in current['blocked_dates']]
        now=time.time()
        c.executemany('INSERT OR IGNORE INTO online_request_blockouts VALUES(?,?,?)',[(day,now,u['name']) for day in changed])
    elif action=='remove':
        day=online_requests_date(d.get('date')).isoformat()
        changed=[day] if c.execute('SELECT 1 FROM online_request_blockouts WHERE date=?',(day,)).fetchone() else []
        c.execute('DELETE FROM online_request_blockouts WHERE date=?',(day,))
    else:raise Problem('Choose add or remove for blocked dates.')
    if changed:
        c.execute('UPDATE online_request_settings SET revision=revision+1,changed_at=?,actor=? WHERE id=1',(time.time(),u['name']))
        c.execute('INSERT INTO audit VALUES(?,?,?,?)',(dt.datetime.now().astimezone().isoformat(timespec='seconds'),u['name'],
                  'Blocked online pickup dates' if action=='add' else 'Reopened online pickup date',json.dumps({'dates':changed})))
    return online_requests_status(c)


def online_requests_change(c,u,d):
    if not has_permission(u,'review_requests'):
        raise Problem('Review and approve requests permission is required to pause online requests.',403)
    current=online_requests_status(c)
    if type(d.get('revision')) is not int or d['revision']!=current['revision']:
        raise Problem('Online request availability changed. Refresh and try again.',409)
    resume=d.get('resume') is True
    hours=d.get('hours')
    if resume:
        if hours is not None:raise Problem('Choose either resume or a pause duration.')
    elif type(hours) is not int or hours not in (8,12,24) or 'resume' in d:
        raise Problem('Choose 8, 12, or 24 hours.')
    now=time.time();until=0 if resume else now+hours*3600
    c.execute('UPDATE online_request_settings SET revision=revision+1,paused_until=?,changed_at=?,actor=? WHERE id=1',
              (until,now,u['name']))
    details=json.dumps(dict(hours=None if resume else hours,paused_until=until,previous_until=current['paused_until']))
    c.execute('INSERT INTO audit VALUES(?,?,?,?)',(dt.datetime.now().astimezone().isoformat(timespec='seconds'),
              u['name'],'Resumed online requests' if resume else 'Paused online requests',details))
    return online_requests_status(c)


def online_requests_guard(c,u,d):
    # The website's existing integration account is deliberately submission-only.
    # Recognize it as well as the explicit marker, including older website builds.
    grants={key for key,value in u.get('grants',{}).items() if value}
    online=d.get('online_request') is True or (not u['admin'] and 'submit_requests' in grants and
            not grants-{'submit_requests','use_ops_without_clocking_in'})
    if d.get('id') or not online:return
    status=online_requests_status(c)
    if status['paused']:
        raise Problem('Online donation pickup requests are temporarily paused. Please try again when requests reopen.',
                      423,code='online_requests_paused',availability=status)
    if d.get('type')!='Pickup':return
    dates=[]
    if 'preferred_dates' in d:
        dates=d['preferred_dates']
        if not isinstance(dates,list) or len(dates)>3:raise Problem('Choose up to three preferred pickup dates.')
    else:
        # Older website builds stored alternate dates in this labelled notes line.
        # Recognize it during rollout as well as the primary requested start date.
        for line in str(d.get('notes','')).splitlines():
            if line.startswith('Preferred dates (NOT scheduled): '):
                value=line.partition(': ')[2]
                if value!='Flexible':dates.extend(value.split(', '))
    if d.get('start'):dates=[*dates,str(d['start'])[:10]]
    dates={online_requests_date(day).isoformat() for day in dates}
    blocked=sorted(dates.intersection(status['blocked_dates']))
    if blocked:
        raise Problem('One or more selected pickup dates are unavailable. Please choose another date or flexible dates.',
                      409,code='online_request_date_blocked',blocked_dates=blocked,availability=status)
