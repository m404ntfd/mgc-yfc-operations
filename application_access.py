"""Clock-in policy for staff applications; no automatic punches or data migration."""

OFFICE_ACCESS_PERMISSIONS = ('view_customer_surveys','view_website_activity','view_all_receipts','view_cash_advances','manage_pos','manage_store_credit',
    'view_pos_sales','manage_users','manage_roles','manage_hr','review_staff_communications','unlock_users',
    'reset_passwords','rename_users','approve_pos_adjustments','transfer_pos_sales','refund_pos_sales',
    'remove_time_cards','approve_time_cards','edit_time_cards','add_time_cards','export_payroll','manage_work_sites','review_requests',
    'manage_staff_schedule','backup_settings','create_backups','check_updates','configure_updates',
    'install_updates','view_audit','manage_vehicles')


def staff_application(handler,u=None):
    value=handler.headers.get('X-Dispatch-Application','')
    if value and value not in ('ops','pos','office'):raise Problem('Invalid application.',400)
    connection=(u or {}).get('connections',{}).get(connection_key(handler),{})
    return value or connection.get('application') or (u or {}).get('application','ops')


def application_work_access(c,u,app):
    period,pause=work_open(c,u.get('receipt_owner'))
    exemption=app=='office' or has_permission(u,'use_'+app+'_without_clocking_in')
    if app=='office' and not any(has_permission(u,key) for key in OFFICE_ACCESS_PERMISSIONS):
        raise Problem('OFFICE access permission is required.',403)
    assignment=work_assignment(c,u['receipt_owner']) if u.get('receipt_owner') else {}
    return dict(application=app,name=u['name'],allowed=bool(exemption or period),
        clocked_in=bool(period),on_break=bool(pause),exempt=bool(exemption),
        require_location=bool(assignment.get('require_location')),clock_required=not bool(exemption or period))


def application_clock_guard(handler,c,u):
    path=urlsplit(handler.path).path
    # A revoked application permission must never trap an authenticated user.
    # Authentication and the request-origin check still run before this guard.
    if path=='/api/logout':return
    app=staff_application(handler,u)
    access=application_work_access(c,u,app)
    # Remember the authenticated surface so dropping the header cannot remove
    # the policy. Claiming OFFICE still requires actual OFFICE permissions.
    u.setdefault('application',app)
    record_connection(handler,u)['application']=app
    safe={'/api/session','/api/account/work-access','/api/workforce/punch',
          '/api/account/connection','/api/account/activity','/api/account/appearance','/api/account/retail-theme',
          '/api/activity-settings','/api/connection-settings','/api/pos/kiosk-approval','/api/computers/self'}
    if access['allowed'] or path in safe or path.startswith(('/api/update-flow','/api/pos-update/','/api/ops-update/','/api/office-update/')):
        return access
    raise Problem('Clock in before using '+('DESK' if app=='pos' else 'STORE OPS')+'.',403,
                  clock_required=True,work_access=access)
