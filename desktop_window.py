"""Desktop layout: fixed OFFICE work area or full-display DESK / STORE OPS."""
import ctypes
import sys


def desktop_window(title, url=None, *, minimize_locked=False, fullscreen=False, **options):
    """Use the monitor for full-screen apps, or its work area for OFFICE.

    The Windows work area respects the current monitor, scaling and taskbar.
    Existing closing handlers remain responsible for unsaved work/POS approval.
    """
    import webview
    options.update(maximized=not fullscreen, resizable=False, fullscreen=fullscreen,
                   frameless=fullscreen, easy_drag=False)
    window = webview.create_window(title, url, **options)
    if sys.platform == 'win32':
        layout = DesktopWindowLayout(window, minimize_locked, fullscreen)
        window._desktop_layout = layout
        window.events.before_show += layout.attach
    return window


class DesktopWindowLayout:
    def __init__(self, window, minimize_locked=False, fullscreen=False):
        self.window = window
        self.minimize_locked = bool(minimize_locked)
        self.fullscreen = bool(fullscreen)
        self.ready = False
        self._adjusting = False

    def attach(self):
        # before_show runs on the WinForms UI thread, before the first display.
        from System import Action
        from System.Drawing import Rectangle
        from System.Windows.Forms import FormWindowState, FormStartPosition, FormBorderStyle, Screen
        form = self.window.native
        form.MinimizeBox = not (self.fullscreen or self.minimize_locked)
        form.MaximizeBox = False
        if self.fullscreen:
            form.ControlBox = False
            form.FormBorderStyle = getattr(FormBorderStyle, 'None')
        # Windows can size a fixed-border maximized form to the whole monitor
        # unless its work area and initial placement are supplied explicitly.
        def desktop_bounds():
            screen = Screen.FromControl(form)
            area = screen.Bounds if self.fullscreen else screen.WorkingArea
            # MaximizedBounds supplies WM_GETMINMAXINFO's monitor-relative
            # position, including a taskbar along the top or left edge.
            return Rectangle(area.X-screen.Bounds.X, area.Y-screen.Bounds.Y,
                             area.Width, area.Height)

        screen = Screen.FromControl(form)
        area = screen.Bounds if self.fullscreen else screen.WorkingArea
        form.WindowState = FormWindowState.Normal
        form.StartPosition = FormStartPosition.Manual
        form.Location = area.Location
        form.MaximizedBounds = desktop_bounds()
        form.WindowState = FormWindowState.Maximized

        def keep_maximized(sender, event):
            locked = self.fullscreen or self.minimize_locked
            if form.IsDisposed or self._adjusting or (form.WindowState == FormWindowState.Minimized and not locked):
                return
            # An unlocked Minimize is intentional. Any other restore or size
            # change must return to the desktop-sized view, never a small one.
            if form.WindowState != FormWindowState.Maximized or form.MaximizedBounds != desktop_bounds():
                self._adjusting = True
                def maximize():
                    try:
                        if not form.IsDisposed and (form.WindowState != FormWindowState.Minimized or self.fullscreen or self.minimize_locked):
                            form.MaximizedBounds = desktop_bounds()
                            form.WindowState = FormWindowState.Normal
                            form.WindowState = FormWindowState.Maximized
                    finally:
                        self._adjusting = False
                form.BeginInvoke(Action(maximize))

        def trim_menu(sender=None, event=None):
            if form.IsDisposed:
                return
            from ctypes import wintypes
            user32 = ctypes.WinDLL('user32', use_last_error=True)
            user32.GetSystemMenu.argtypes = [wintypes.HWND, wintypes.BOOL]
            user32.GetSystemMenu.restype = wintypes.HMENU
            user32.DeleteMenu.argtypes = [wintypes.HMENU, wintypes.UINT, wintypes.UINT]
            user32.DeleteMenu.restype = wintypes.BOOL
            handle = form.Handle.ToInt64()
            # Rebuild when the lock changes, restoring Minimize only if allowed.
            user32.GetSystemMenu(handle, True)
            menu = user32.GetSystemMenu(handle, False)
            if menu:
                # Remove resizing/restoring commands. OFFICE retains Close and
                # permitted Minimize; full-screen apps use their own buttons.
                commands = (0xF000, 0xF010, 0xF030, 0xF120)
                if self.fullscreen or self.minimize_locked: commands += (0xF020,)
                if self.fullscreen: commands += (0xF060,)
                for command in commands:
                    user32.DeleteMenu(menu, command, 0)

        # Queue the correction after Windows finishes its restore message.
        # Recheck the lock so an allowed Minimize remains minimized.
        form.Resize += keep_maximized
        form.Move += keep_maximized
        form.HandleCreated += trim_menu
        self._resize_handler = keep_maximized
        self._handle_handler = trim_menu
        trim_menu()
        keep_maximized(None, None)
        if self.fullscreen:
            # A borderless Restore can change WindowState without changing its
            # size, so WinForms emits no Resize. Also handle monitor/work-area
            # changes while the app is idle. This timer touches only this form.
            from System.Windows.Forms import Timer
            timer = Timer()
            timer.Interval = 250
            timer.Tick += keep_maximized
            def dispose_timer(sender, event):
                timer.Stop()
                timer.Dispose()
            form.Disposed += dispose_timer
            self._fullscreen_timer = timer
            self._dispose_handler = dispose_timer
            timer.Start()
        self.ready = True

    def set_minimize_locked(self, enabled):
        """Called only after DESK redeems a server-issued permission approval."""
        if type(enabled) is not bool or not self.ready:
            raise ValueError('The DESK window is not ready to change its minimize lock.')
        from System import Action
        form = self.window.native
        def apply():
            self.minimize_locked = enabled
            form.MinimizeBox = not (self.fullscreen or enabled)
            self._handle_handler()
            self._resize_handler(None, None)
        form.Invoke(Action(apply))
