"""Native server dashboard. Signing out locks controls, never the server host."""
import math
import sys
import queue
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox, font as tkfont
from pathlib import Path

from .remote_manager import App
from .client import ClientError


BG = '#1b2224'
SIDE = '#20292b'
CARD = '#293436'
BORDER = '#405254'
TEXT = '#edf5f3'
MUTED = '#afc1bc'
GREEN = '#2bd197'
INK = '#082b20'


class PagedNotes(tk.Frame):
    """Long release notes remain accessible without a scrolling text area."""
    def __init__(self, parent):
        super().__init__(parent, bg=CARD)
        self.text = ''; self.page = 0; self.pages = ['Check for updates to read the release notes.']
        self.body = tk.Label(self, bg=CARD, fg=TEXT, font=('Segoe UI', 10),
                             anchor='nw', justify='left')
        self.body.pack(fill='both', expand=True)
        row = tk.Frame(self, bg=CARD); row.pack(fill='x', pady=(6, 0))
        self.previous = ttk.Button(row, text='‹ Previous', command=lambda: self.turn(-1))
        self.previous.pack(side='left')
        self.label = tk.Label(row, bg=CARD, fg=MUTED, font=('Segoe UI', 10)); self.label.pack(side='left', padx=12)
        self.next = ttk.Button(row, text='Next ›', command=lambda: self.turn(1)); self.next.pack(side='right')
        self.body.bind('<Configure>', self.reflow)
        self.render()

    def set(self, text):
        self.text = text or 'No release notes were supplied.'; self.page = 0
        self.reflow()

    def reflow(self, event=None):
        font = tkfont.Font(font=self.body.cget('font'))
        width = max(180, self.body.winfo_width()-6)
        lines = max(2, self.body.winfo_height()//font.metrics('linespace'))
        wrapped = []
        for paragraph in self.text.split('\n'):
            line = ''
            for word in paragraph.split(' '):
                # Also split long URLs / unbroken words, so nothing extends off screen.
                for chunk in self.chunks(word, font, width):
                    candidate = (line+' '+chunk).strip()
                    if line and font.measure(candidate)>width:
                        wrapped.append(line); line = chunk
                    else: line = candidate
            wrapped.append(line)
        self.pages = ['\n'.join(wrapped[i:i+lines]) for i in range(0, len(wrapped), lines)] or ['']
        self.page = min(self.page, len(self.pages)-1); self.render()

    @staticmethod
    def chunks(word, font, width):
        chunk = ''
        for character in word:
            if chunk and font.measure(chunk+character)>width:
                yield chunk; chunk = ''
            chunk += character
        yield chunk

    def turn(self, delta):
        self.page = max(0, min(self.page+delta, len(self.pages)-1)); self.render()

    def render(self):
        self.body.configure(text=self.pages[self.page])
        self.label.configure(text=f'{self.page+1} / {len(self.pages)}')
        self.previous.configure(state='normal' if self.page else 'disabled')
        self.next.configure(state='normal' if self.page+1<len(self.pages) else 'disabled')


class ServerDashboard(App):
    def __init__(self, root, *, address, local_control, session_path, image,
                 open_page, open_log, hide, exit_server, addresses):
        # Keep the proven backup and coordinated-update actions; the local host has
        # its own bounded layout and session lifecycle instead of the legacy canvas.
        self.root = root; self.local = True; self.local_control = local_control
        self.session_path = session_path; self.client = None; self.release = None
        self.busy = False; self.results = queue.Queue(); self.startup_version = None
        self.update_receipt = None; self.flow = None; self.notice_id = None; self.monitor_client = None
        self.generation = 0; self.login_dialog = None; self.active_page = 'Overview'
        self.session_info = {}; self.last_input = 0; self.activity_sent = 0
        self.restore_attempted = False; self.connecting = False; self.visible = True
        self.on_hide = hide; self.open_page = open_page; self.open_log = open_log
        self.address = tk.StringVar(value=address); self.username = tk.StringVar(); self.password = tk.StringVar()
        self.status = tk.StringVar(value='Starting the server…')
        self.footer_message = tk.StringVar(value=self.status.get())
        self.details = tk.StringVar(); self.server_status = tk.StringVar(value='Starting server…')
        self.startup_update_status = tk.StringVar(value='Automatic server updates: 4:00 AM Central')
        self.connection_summary = tk.StringVar(value='Sign in to view connected users.')
        self.session_label = tk.StringVar(value='Control panel locked')
        self.version = tk.StringVar(value='—'); self.uptime = tk.StringVar(value='—')
        self.connected = tk.StringVar(value='—'); self.accounts = tk.StringVar(value='—')
        self.timeout = tk.StringVar(value='60'); self.connections = []; self.connection_page = 0
        self.connection_page_size = 6
        self.configure_style()
        root.configure(bg=BG)
        self.outer = tk.Frame(root, bg=BG); self.outer.pack(fill='both', expand=True)
        self.sidebar = tk.Frame(self.outer, bg=SIDE, width=206); self.sidebar.pack(side='left', fill='y'); self.sidebar.pack_propagate(False)
        tk.Label(self.sidebar, image=image, bg=SIDE).pack(anchor='w', padx=22, pady=(26, 12))
        self.image = image
        tk.Label(self.sidebar, text='CoastYouth Retail', bg=SIDE, fg=TEXT, font=('Segoe UI', 14, 'bold')).pack(anchor='w', padx=20)
        tk.Label(self.sidebar, text='OPERATIONS SERVER', bg=SIDE, fg=MUTED, font=('Segoe UI', 9)).pack(anchor='w', padx=20, pady=(5, 28))
        self.navigation = {}
        for name in ('Overview', 'Updates', 'Connections', 'Backups', 'Server settings'):
            button = tk.Button(self.sidebar, text=name, anchor='w', relief='flat', bd=0,
                               padx=16, pady=11, font=('Segoe UI', 11, 'bold'),
                               command=lambda page=name: self.select_page(page), cursor='hand2')
            button.pack(fill='x', padx=12, pady=4); self.navigation[name] = button
        ttk.Button(self.sidebar, text='Minimize to tray', command=hide).pack(side='bottom', fill='x', padx=16, pady=18)
        self.exit_button = ttk.Button(self.sidebar, text='Exit server', style='Danger.TButton', command=exit_server)
        self.exit_button.pack(side='bottom', fill='x', padx=16, pady=(12, 0))
        self.main = tk.Frame(self.outer, bg=BG); self.main.pack(side='left', fill='both', expand=True, padx=24, pady=20)
        header = tk.Frame(self.main, bg=BG); header.pack(fill='x', pady=(0, 16))
        self.heading = tk.Label(header, text='Overview', bg=BG, fg=TEXT, font=('Segoe UI', 23, 'bold')); self.heading.pack(side='left')
        self.sign_button = ttk.Button(header, text='Sign in', command=self.session_action); self.sign_button.pack(side='right')
        tk.Label(header, textvariable=self.session_label, bg=BG, fg=MUTED, font=('Segoe UI', 10)).pack(side='right', padx=12)
        self.footer = tk.Frame(self.main, bg=BG); self.footer.pack(side='bottom', fill='x', pady=(10, 0))
        self.status_label = tk.Label(self.footer, textvariable=self.footer_message, bg=BG, fg=MUTED,
                                    font=('Segoe UI', 10), anchor='w', justify='left', wraplength=740, height=2)
        self.status_label.pack(fill='x')
        self.status_label.bind('<Configure>', lambda e: self.status_label.configure(wraplength=e.width))
        self.status.trace_add('write', lambda *_: self.render_footer())
        self.content = tk.Frame(self.main, bg=BG); self.content.pack(fill='both', expand=True)
        self.content.rowconfigure(0, weight=1); self.content.columnconfigure(0, weight=1)
        self.pages = {}
        for name in self.navigation:
            frame = tk.Frame(self.content, bg=BG); frame.grid(row=0, column=0, sticky='nsew'); self.pages[name] = frame
        self.build_overview()
        self.build_updates()
        self.build_connections()
        self.build_backups()
        self.build_settings(addresses)
        self.select_page('Overview')
        root.bind_all('<KeyPress>', self.note_activity, add='+')
        root.bind_all('<ButtonPress>', self.note_activity, add='+')
        root.after(100, self.deliver); root.after(1000, self.tick); root.after(2000, self.poll_connections)

    def configure_style(self):
        style = ttk.Style(self.root); style.theme_use('clam')
        style.configure('.', background=BG, foreground=TEXT, font=('Segoe UI', 10))
        style.configure('TFrame', background=BG)
        style.configure('TLabel', background=BG, foreground=TEXT)
        style.configure('TButton', background=CARD, foreground=TEXT, bordercolor=BORDER, padding=(12, 9), font=('Segoe UI', 10, 'bold'))
        style.map('TButton', background=[('active', '#3b5050'), ('disabled', '#273032')], foreground=[('disabled', '#859994')])
        style.configure('Accent.TButton', background=GREEN, foreground=INK, bordercolor=GREEN)
        style.map('Accent.TButton', background=[('active', '#64e5b7'), ('disabled', '#36574c')], foreground=[('disabled', '#adcbc0')])
        style.configure('Danger.TButton', foreground='#ffb6b5')
        style.configure('TEntry', fieldbackground=BG, foreground=TEXT, bordercolor=BORDER, padding=8, insertcolor=TEXT)
        style.map('TEntry', fieldbackground=[('readonly', BG)], foreground=[('readonly', TEXT)])
        style.configure('TSpinbox', fieldbackground=BG, foreground=TEXT, arrowcolor=TEXT, padding=8)
        style.configure('Treeview', background=CARD, fieldbackground=CARD, foreground=TEXT, rowheight=34, borderwidth=0)
        style.configure('Treeview.Heading', background=SIDE, foreground=MUTED, padding=8)
        style.map('Treeview', background=[('selected', '#275e4b')], foreground=[('selected', TEXT)])

    @staticmethod
    def label(parent, text='', *, variable=None, size=10, muted=False, bold=False, **kwargs):
        return tk.Label(parent, text=text, textvariable=variable, bg=parent.cget('bg'),
                        fg=MUTED if muted else TEXT, font=('Segoe UI', size, 'bold' if bold else 'normal'),
                        anchor='w', justify='left', **kwargs)

    def card(self, parent, title):
        frame = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=14)
        self.label(frame, title, size=11, bold=True).pack(anchor='w', pady=(0, 12))
        return frame

    def build_overview(self):
        page = self.pages['Overview']; page.columnconfigure((0, 1), weight=1, uniform='cards')
        page.rowconfigure(1, weight=1); page.rowconfigure(2, weight=1)
        banner = self.card(page, 'SERVER STATUS'); banner.grid(row=0, column=0, columnspan=2, sticky='nsew', pady=(0, 14))
        self.label(banner, variable=self.server_status, size=16, bold=True).pack(anchor='w')
        self.label(banner, 'Closing this window or signing out keeps Operations running.', muted=True).pack(anchor='w', pady=(7, 0))
        for index, (title, value, caption) in enumerate([
            ('Installed version', self.version, 'Operations server & web application'),
            ('Server uptime', self.uptime, 'Independent of this control panel'),
            ('Active connections', self.connected, 'DESK, OFFICE, STORE OPS and browsers'),
            ('Staff accounts', self.accounts, 'Existing accounts on this server')]):
            card = self.card(page, title); card.grid(row=1+index//2, column=index%2, sticky='nsew', padx=(0, 7) if index%2==0 else (7, 0), pady=(0, 14))
            self.label(card, variable=value, size=27, bold=True).pack(anchor='w')
            self.label(card, caption, muted=True, wraplength=280).pack(anchor='w', pady=(6, 0))
        row = tk.Frame(page, bg=BG); row.grid(row=3, column=0, columnspan=2, sticky='ew')
        ttk.Button(row, text='Check for updates', style='Accent.TButton', command=self.go_check).pack(side='left')
        ttk.Button(row, text='Open Operations', command=lambda: self.open_page('#login')).pack(side='left', padx=8)
        ttk.Button(row, text='Retail OFFICE', command=lambda: self.open_page('office')).pack(side='left')

    def build_updates(self):
        page = self.pages['Updates']
        actions = self.card(page, 'Server & STORE OPS web application'); actions.pack(fill='x', pady=(0, 14))
        row = tk.Frame(actions, bg=CARD); row.pack(fill='x')
        ttk.Button(row, text='Check for updates', style='Accent.TButton', command=self.check).pack(side='left')
        self.install = ttk.Button(row, text='Install update & restart', command=self.install_update, state='disabled'); self.install.pack(side='left', padx=8)
        row = tk.Frame(actions, bg=CARD); row.pack(fill='x', pady=(8, 0))
        self.notify = ttk.Button(row, text='Notify users & update when ready', command=self.notify_update); self.notify.pack(side='left')
        self.cancel_pending = ttk.Button(row, text='Cancel pending update', command=self.cancel_update); self.cancel_pending.pack(side='left', padx=8)
        self.override = ttk.Button(row, text='Force update', style='Danger.TButton', command=self.force_update); self.override.pack(side='left')
        self.label(actions, variable=self.startup_update_status, muted=True, wraplength=690).pack(anchor='w', pady=(12, 0))
        bottom = tk.Frame(page, bg=BG); bottom.pack(side='bottom', fill='x', pady=(12, 0))
        ttk.Button(bottom, text='Installer downloads', command=self.installer_downloads).pack(side='left')
        self.label(bottom, 'Updates create a backup before changing program files.', muted=True).pack(side='left', padx=12)
        card = self.card(page, 'Release notes'); card.pack(fill='both', expand=True)
        self.notes = PagedNotes(card); self.notes.pack(fill='both', expand=True)

    def build_connections(self):
        page = self.pages['Connections']
        card = self.card(page, 'Connected staff & applications'); card.pack(fill='both', expand=True)
        self.label(card, variable=self.connection_summary, muted=True, wraplength=690).pack(anchor='w', pady=(0, 12))
        row = tk.Frame(card, bg=CARD); row.pack(side='bottom', fill='x', pady=(12, 0))
        self.connections_previous = ttk.Button(row, text='‹ Previous', command=lambda: self.turn_connections(-1)); self.connections_previous.pack(side='left')
        self.connection_page_label = self.label(row, muted=True); self.connection_page_label.pack(side='left', padx=12)
        self.connections_next = ttk.Button(row, text='Next ›', command=lambda: self.turn_connections(1)); self.connections_next.pack(side='left')
        ttk.Button(row, text='Refresh', command=self.refresh_connections).pack(side='right')
        self.connection_list = ttk.Treeview(card, columns=('name', 'state', 'activity'), show='headings', height=6)
        for key, title, width in [('name', 'User / application', 280), ('state', 'Status', 100), ('activity', 'Last interaction', 140)]:
            self.connection_list.heading(key, text=title); self.connection_list.column(key, width=width, minwidth=70, stretch=True)
        self.connection_list.pack(fill='both', expand=True)
        self.connection_list.bind('<Configure>', self.size_connections)
        self.paint_connections()

    def build_backups(self):
        page = self.pages['Backups']
        card = self.card(page, 'Protect existing store data'); card.pack(fill='x', pady=(0, 16))
        self.backup_summary = tk.StringVar(value='Sign in to view the configured backup destination.')
        self.label(card, variable=self.backup_summary, wraplength=680).pack(anchor='w', pady=(0, 18))
        row = tk.Frame(card, bg=CARD); row.pack(fill='x')
        ttk.Button(row, text='Create & verify backup', style='Accent.TButton', command=self.backup).pack(side='left')
        ttk.Button(row, text='Refresh backup status', command=self.load_backup_status).pack(side='left', padx=8)
        self.label(card, 'Backups include existing records and attachments. Check OneDrive separately to confirm cloud synchronization.', muted=True, wraplength=680).pack(anchor='w', pady=(16, 0))
        card = self.card(page, 'Server maintenance'); card.pack(fill='x')
        self.label(card, 'Signing out does not restart or stop the server. Restart only when staff have saved their work.', muted=True, wraplength=680).pack(anchor='w', pady=(0, 16))
        row = tk.Frame(card, bg=CARD); row.pack(fill='x')
        ttk.Button(row, text='Open server log', command=self.open_log).pack(side='left')
        ttk.Button(row, text='Restart server', style='Danger.TButton', command=self.restart).pack(side='left', padx=8)

    def build_settings(self, addresses):
        page = self.pages['Server settings']
        card = self.card(page, 'Control panel sign-in'); card.pack(fill='x', pady=(0, 14))
        self.label(card, 'Sign out after this many minutes without activity (default: 60).', muted=True).pack(anchor='w')
        row = tk.Frame(card, bg=CARD); row.pack(fill='x', pady=12)
        ttk.Spinbox(row, from_=1, to=1440, textvariable=self.timeout, width=7).pack(side='left')
        self.label(row, 'minutes').pack(side='left', padx=10)
        ttk.Button(row, text='Save timeout', style='Accent.TButton', command=self.save_timeout).pack(side='left', padx=8)
        self.label(card, 'Automatic status checks do not keep you signed in. The server stays running after sign-out.', muted=True, wraplength=680).pack(anchor='w')
        card = self.card(page, 'Server connection'); card.pack(fill='x')
        for label, value in addresses:
            self.label(card, label, muted=True).pack(anchor='w', pady=(0, 4))
            field = ttk.Entry(card); field.insert(0, value); field.configure(state='readonly'); field.pack(fill='x', pady=(0, 12))
        self.label(card, 'Use these addresses to connect DESK and OFFICE. Existing data and terminal registrations stay on this server.', muted=True, wraplength=680).pack(anchor='w')

    def select_page(self, page):
        self.active_page = page; self.pages[page].tkraise(); self.heading.configure(text=page)
        for name, button in self.navigation.items():
            button.configure(bg=GREEN if name==page else SIDE, fg=INK if name==page else MUTED,
                             activebackground='#64e5b7' if name==page else CARD, activeforeground=INK if name==page else TEXT)
        if page=='Backups' and self.client: self.load_backup_status()

    def installer_downloads(self):
        import webbrowser
        webbrowser.open('https://github.com/m404ntfd/mgc-yfc-operations/releases/latest')

    def go_check(self):
        self.select_page('Updates'); self.check()

    def run(self, work, done, quiet=False):
        if self.busy: return False
        self.busy = True; generation = self.generation
        if not quiet: self.status.set('Working…')
        def worker():
            try: self.results.put((generation, True, work(), done))
            except Exception as error: self.results.put((generation, False, error, done))
        threading.Thread(target=worker, daemon=True).start()
        return True

    def deliver(self):
        try:
            while True:
                generation, ok, value, done = self.results.get_nowait()
                if generation!=self.generation: continue
                self.busy = False
                if ok: done(value)
                elif isinstance(value, ClientError) and value.status==401 and self.client:
                    self.lock_session('Your control panel session expired. The server is still running.')
                else:
                    self.status.set(str(value))
                    if self.login_dialog and self.login_dialog.winfo_exists():
                        self.login_message.set(str(value)); self.login_submit.configure(state='normal')
                        self.password_entry.focus_set()
        except queue.Empty: pass
        self.root.after(100, self.deliver)

    def activate(self):
        self.visible = True
        if self.client:
            if self.session_expired(): self.lock_session('Your session expired. Sign in to manage the server.')
            elif not self.busy: self.refresh_session()
        elif not self.restore_attempted: self.restore()
        else: self.show_login()

    def hidden(self):
        self.visible = False
        if self.login_dialog and self.login_dialog.winfo_exists(): self.close_login()

    def restore(self):
        if self.busy: return
        client = self.new_client(); self.restore_attempted = True
        def work():
            try:
                result = client.restore_local_session()
                return (result, client.request('admin/controller-session', activity=False)) if result else (None, None)
            except ValueError: return None, None
        def done(result):
            status, session = result
            if status:
                self.client = client; self.apply_session(session); self.show_status(status)
            elif self.visible: self.show_login()
        self.run(work, done, quiet=True)

    def session_action(self):
        if self.client: self.disconnect()
        else: self.show_login()

    def show_login(self):
        if not self.visible: return
        if self.login_dialog and self.login_dialog.winfo_exists():
            self.login_dialog.lift(); return
        dialog = tk.Toplevel(self.root); self.login_dialog = dialog
        dialog.title('Sign in to Operations Server'); dialog.configure(bg=BG)
        dialog.transient(self.root); dialog.resizable(False, False); dialog.geometry('490x470')
        dialog.protocol('WM_DELETE_WINDOW', self.on_hide)
        frame = tk.Frame(dialog, bg=BG, padx=30, pady=24); frame.pack(fill='both', expand=True)
        self.label(frame, 'Server administration', size=21, bold=True).pack(anchor='w')
        self.label(frame, 'Sign in once to check updates and manage this server.\nClosing this popup keeps Operations running.', muted=True, wraplength=420).pack(anchor='w', pady=(10, 18))
        self.label(frame, 'Administrator name').pack(anchor='w')
        username_entry = ttk.Entry(frame, textvariable=self.username); username_entry.pack(fill='x', pady=(5, 12))
        self.label(frame, 'Password').pack(anchor='w')
        self.password_entry = ttk.Entry(frame, textvariable=self.password, show='•'); self.password_entry.pack(fill='x', pady=(5, 10))
        self.login_message = tk.StringVar(value='Default sign-in timeout: 60 minutes of inactivity.')
        self.label(frame, variable=self.login_message, muted=True, wraplength=420, height=3).pack(fill='x', pady=(0, 10))
        row = tk.Frame(frame, bg=BG); row.pack(fill='x')
        self.login_submit = ttk.Button(row, text='Sign in', style='Accent.TButton', command=self.login); self.login_submit.pack(side='left')
        ttk.Button(row, text='Keep running in tray', command=self.on_hide).pack(side='right')
        dialog.bind('<Return>', lambda e: self.login()); dialog.bind('<Escape>', lambda e: self.on_hide())
        self.root.update_idletasks()
        x = max(0, self.root.winfo_rootx()+(self.root.winfo_width()-490)//2)
        y = max(0, self.root.winfo_rooty()+(self.root.winfo_height()-470)//2)
        dialog.geometry(f'+{x}+{y}'); dialog.grab_set()
        (self.password_entry if self.username.get() else username_entry).focus_set()

    def close_login(self):
        if self.login_dialog and self.login_dialog.winfo_exists():
            self.login_dialog.grab_release(); self.login_dialog.destroy()
        self.login_dialog = None; self.password.set('')

    def login(self):
        if self.busy: return
        name, password = self.username.get().strip(), self.password.get()
        if not name or not password:
            if self.login_dialog: self.login_message.set('Enter an administrator name and password.')
            return
        self.password.set(''); client = self.new_client()
        if self.login_dialog: self.login_message.set('Connecting to server…'); self.login_submit.configure(state='disabled')
        def work():
            status = client.login(name, password)
            return status, client.request('admin/controller-session', activity=False)
        def done(result):
            self.client = client; self.apply_session(result[1]); self.close_login(); self.show_status(result[0])
            if getattr(sys,'frozen',False) and not self.startup_version:
                self.check(on_login=True)
            else:self.root.after(0,self.refresh_connections)
        self.run(work, done)

    def apply_session(self, session):
        self.session_info = session
        self.timeout.set(str(session['timeout_minutes']))
        self.last_input = session['last_active']; self.activity_sent = self.last_input
        self.username.set(session['user']); self.sign_button.configure(text='Sign out')
        self.session_label.set(session['user']+' · signed in')

    def session_expired(self):
        return bool(self.client and time.time()-self.last_input>=self.session_info.get('timeout_minutes',60)*60)

    def note_activity(self, event=None):
        if not self.client or not self.visible: return
        # Check expiry before refreshing activity, so input cannot revive a timed-out session.
        if self.session_expired(): self.lock_session('Your session expired. The server is still running.'); return
        self.last_input = time.time()

    def tick(self):
        self.render_footer()
        if self.client:
            if self.session_expired(): self.lock_session('Signed out after inactivity. Operations is still running.')
            elif not self.busy and self.last_input>self.activity_sent and time.time()-self.activity_sent>=10:
                self.refresh_session(activity=True)
        self.root.after(1000, self.tick)

    def render_footer(self):
        from desktop_updates import maintenance_banner_active, MAINTENANCE_MESSAGE
        maintenance = maintenance_banner_active()
        self.footer_message.set(MAINTENANCE_MESSAGE if maintenance else self.status.get())
        self.status_label.configure(fg='#ffe0a1' if maintenance else MUTED)

    def refresh_session(self, activity=False):
        if not self.client or self.busy: return
        client = self.client; sent_input = self.last_input
        def done(session):
            self.update_policy(session)
            if activity: self.activity_sent = sent_input
            self.last_input = max(self.last_input, session['last_active'])
        self.run(lambda: client.request('admin/controller-session', activity=activity), done, quiet=True)

    def update_policy(self, session):
        # A background refresh must not replace a timeout the administrator is editing.
        if self.timeout.get()==str(self.session_info.get('timeout_minutes',60)):
            self.timeout.set(str(session['timeout_minutes']))
        self.session_info = session

    def lock_session(self, reason, show=True):
        client = self.client; self.generation += 1; self.busy = False
        self.client = None; self.release = None; self.session_info = {}; self.startup_version = None
        self.install.configure(state='disabled'); self.sign_button.configure(text='Sign in')
        self.session_label.set('Control panel locked'); self.status.set(reason); self.details.set('')
        self.connections = []; self.paint_connections(); self.connected.set('—'); self.accounts.set('—')
        self.connection_summary.set('Sign in to view connected users.')
        self.backup_summary.set('Sign in to view the configured backup destination.')
        self.notes.set('Sign in and check for updates to view release notes.')
        # A backup/update already accepted by the server may finish independently.
        # Close its old UI so a stale callback cannot reveal data after sign-out.
        for child in self.root.winfo_children():
            if isinstance(child, tk.Toplevel) and child is not self.login_dialog:
                child.destroy()
        if self.session_path:
            try: Path(self.session_path).unlink(missing_ok=True)
            except OSError: pass  # Still revoke the server session and lock the UI.
        if client:
            def revoke():
                try: client.request('logout', {}, activity=False)
                except ValueError: pass
            threading.Thread(target=revoke, daemon=True).start()
        if show and self.visible: self.show_login()

    def disconnect(self):
        self.lock_session('Signed out of the control panel. Operations is still running.')

    def require(self):
        if self.session_expired(): self.lock_session('Your session expired. Sign in to continue.'); return False
        if not self.client:
            self.show_login(); return False
        return not self.busy

    def show_status(self, result):
        if not self.client: return
        self.version.set('v'+result['version']); self.uptime.set(str(result['uptime_minutes'])+' min')
        self.accounts.set(str(result['users'])); self.status.set('Connected. Your server continues running when this window is closed.')
        if self.startup_version: self.root.after(0, self.resume_startup_update)

    def refresh(self):
        if self.require():
            client = self.client; self.run(lambda: client.request('admin/status'), self.show_status)

    def refresh_flow(self):
        if not self.client or self.busy: return
        client = self.client
        def work():
            return (client.request('admin/controller-session', activity=False),
                    client.request('admin/update-connections', activity=False),
                    client.request('update-flow', activity=False), client.request('admin/status', activity=False))
        def done(result):
            session, connections, flow, status = result
            self.update_policy(session)
            self.render_connections(connections); self.flow = flow
            self.version.set('v'+status['version']); self.uptime.set(str(status['uptime_minutes'])+' min'); self.accounts.set(str(status['users']))
            if flow.get('active'):
                self.status.set(f"Update {flow['version']}: {flow['waiting']} active connection(s) still finishing.")
                if flow.get('receipt'): self.update_receipt = flow['receipt']; self.monitor_client = client
        self.run(work, done, quiet=True)

    def poll_connections(self):
        self.root.after(5000, self.poll_connections)
        if self.busy: return
        if self.update_receipt and self.monitor_client:
            client = self.monitor_client; receipt = self.update_receipt
            def done(result):
                phase = result['phase']
                if phase in ('complete', 'failed', 'canceled'):
                    self.update_receipt = None; self.flow = None; self.monitor_client = None
                    if phase=='complete':
                        self.lock_session('Update complete: '+result['version']+'. Sign in to continue.')
                    else: self.status.set(result.get('error') or 'Update request canceled.')
                else:
                    self.status.set('Update '+result['version']+' · '+phase+'. Operations remains under server control.')
            self.run(lambda: client.request('update-result?receipt='+receipt, activity=False), done, quiet=True)
        elif self.client: self.refresh_flow()

    def render_connections(self, data):
        self.connections = data['connections']
        count = sum(row['status']=='active' for row in self.connections); self.connected.set(str(count))
        self.connection_summary.set(f"{count} active · {data.get('inactive_connections',0)} inactive. The server control panel is excluded.")
        self.paint_connections()

    def size_connections(self, event):
        count = max(1, (event.height-40)//34)
        if count!=self.connection_page_size: self.connection_page_size = count; self.paint_connections()

    def turn_connections(self, delta):
        self.connection_page += delta; self.paint_connections()

    def paint_connections(self):
        pages = max(1, math.ceil(len(self.connections)/self.connection_page_size))
        self.connection_page = max(0, min(self.connection_page, pages-1))
        self.connection_list.delete(*self.connection_list.get_children())
        start = self.connection_page*self.connection_page_size
        for row in self.connections[start:start+self.connection_page_size]:
            stamp = row.get('last_active'); age = 'Just now' if stamp and time.time()-stamp<60 else f'{int((time.time()-stamp)/60)} min ago' if stamp else 'PIN task'
            self.connection_list.insert('', 'end', values=(row['name']+' · '+row['kind'], row['status'].title(), age))
        self.connection_page_label.configure(text=f'{self.connection_page+1} / {pages}')
        self.connections_previous.configure(state='normal' if self.connection_page else 'disabled')
        self.connections_next.configure(state='normal' if self.connection_page+1<pages else 'disabled')

    def check(self,on_login=False):
        if not self.require(): return
        client = self.client; self.install.configure(state='disabled'); self.release = None
        def done(result):
            self.release = result['latest'] if result['available'] else None
            self.status.set('Version '+result['latest']+' available.' if self.release else 'Server is up to date: '+result['current'])
            self.notes.set(result['notes']); self.install.configure(state='normal' if self.release else 'disabled')
            if on_login and self.client is client:
                if self.release and self.visible and not self.session_expired():
                    if messagebox.askyesno('Server update available','Operations server '+self.release+' is available. Open Updates to review it and coordinate a safe restart?',parent=self.root):
                        self.select_page('Updates')
                self.root.after(0,self.refresh_connections)
        self.run(lambda: client.request('update-check', {}), done)

    def load_backup_status(self):
        if not self.require(): return
        client = self.client
        def done(result):
            config = result['config']; status = result.get('status') or {}
            self.backup_summary.set(('Backups enabled\nDestination: '+config.get('folder','') if config.get('enabled') else 'Backups are not configured. Configure the backup destination in Operations.')+'\n'+('Last backup: '+str(status.get('at',status.get('time','Available in server log'))) if status else 'No backup result has been recorded yet.'))
        self.run(lambda: client.request('admin/backup-settings'), done)

    def save_timeout(self):
        if not self.require(): return
        try: minutes = int(self.timeout.get())
        except ValueError: self.status.set('Enter a whole number from 1 to 1440 minutes.'); return
        if not 1<=minutes<=1440: self.status.set('Choose 1 to 1440 minutes.'); return
        client = self.client; revision = self.session_info.get('revision',0)
        def done(result):
            self.apply_session(result); self.status.set(f'Sign-in timeout saved: {minutes} minutes. Signing out never stops the server.')
        self.run(lambda: client.request('admin/controller-session', {'timeout_minutes':minutes,'revision':revision}), done)

    def restarting(self, result):
        self.lock_session('Server restart requested. Wait a moment, then sign in again.')
