"""Shared desktop window layout: maximized, with minimize and guarded close."""
import ctypes
import sys


def desktop_window(title, url=None, **options):
    """Keep Windows controls while preventing a smaller, resizable app window.

    The Windows work area respects the current monitor, scaling and taskbar.
    Existing closing handlers remain responsible for unsaved work/POS approval.
    """
    import webview
    options.update(maximized=True, resizable=False, fullscreen=False,
                   frameless=False, easy_drag=False)
    window = webview.create_window(title, url, **options)
    if sys.platform == 'win32':
        layout = DesktopWindowLayout(window)
        window._desktop_layout = layout
        window.events.before_show += layout.attach
    return window


class DesktopWindowLayout:
    def __init__(self, window):
        self.window = window
        self.ready = False
        self._adjusting = False

    def attach(self):
        # before_show runs on the WinForms UI thread, before the first display.
        from System import Action
        from System.Drawing import Rectangle
        from System.Windows.Forms import FormWindowState, FormStartPosition, Screen
        form = self.window.native
        form.MinimizeBox = True
        form.MaximizeBox = False
        # Windows can size a fixed-border maximized form to the whole monitor
        # unless its work area and initial placement are supplied explicitly.
        def desktop_bounds():
            screen = Screen.FromControl(form)
            area = screen.WorkingArea
            # MaximizedBounds supplies WM_GETMINMAXINFO's monitor-relative
            # position, including a taskbar along the top or left edge.
            return Rectangle(area.X-screen.Bounds.X, area.Y-screen.Bounds.Y,
                             area.Width, area.Height)

        area = Screen.FromControl(form).WorkingArea
        form.WindowState = FormWindowState.Normal
        form.StartPosition = FormStartPosition.Manual
        form.Location = area.Location
        form.MaximizedBounds = desktop_bounds()
        form.WindowState = FormWindowState.Maximized

        def keep_maximized(sender, event):
            if form.IsDisposed or self._adjusting or form.WindowState == FormWindowState.Minimized:
                return
            # Minimize is intentional. Returning from the taskbar or attempting
            # Restore must return to the desktop-sized view, never a small one.
            if form.WindowState == FormWindowState.Normal or form.MaximizedBounds != desktop_bounds():
                self._adjusting = True
                def maximize():
                    try:
                        if not form.IsDisposed and form.WindowState != FormWindowState.Minimized:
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
            menu = user32.GetSystemMenu(form.Handle.ToInt64(), False)
            if menu:
                # SC_SIZE, SC_MOVE, SC_MAXIMIZE, SC_RESTORE. Preserve minimize,
                # close and their normal accessibility/keyboard behavior.
                for command in (0xF000, 0xF010, 0xF030, 0xF120):
                    user32.DeleteMenu(menu, command, 0)

        # Queue the correction after Windows finishes its restore message.
        # It rechecks the state so it cannot undo an intentional Minimize.
        form.Resize += keep_maximized
        form.Move += keep_maximized
        form.HandleCreated += trim_menu
        self._resize_handler = keep_maximized
        self._handle_handler = trim_menu
        trim_menu()
        keep_maximized(None, None)
        self.ready = True
