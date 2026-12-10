"""Native window assertions shared by the three isolated desktop smoke tests."""
import ctypes
import time
from ctypes import wintypes


def native_state(window):
    from System import Action
    from System.Windows.Forms import Screen
    result = []
    def read():
        form = window.native
        screen = Screen.FromHandle(form.Handle)
        area = screen.WorkingArea
        bounds = form.Bounds
        result.append(dict(state=str(form.WindowState), minimize=bool(form.MinimizeBox),
                           maximize=bool(form.MaximizeBox), border=str(form.FormBorderStyle),
                           bounds=(bounds.X, bounds.Y, bounds.Width, bounds.Height),
                           area=(area.X, area.Y, area.Width, area.Height),
                           display=(screen.Bounds.X,screen.Bounds.Y,screen.Bounds.Width,screen.Bounds.Height),
                           client=(form.ClientSize.Width,form.ClientSize.Height),
                           controls=bool(form.ControlBox),
                           handle=form.Handle.ToInt64()))
    window.native.Invoke(Action(read))
    return result[0]


def wait_native_state(window, state):
    for _ in range(60):
        actual = native_state(window)
        if actual['state'] == state:
            return actual
        time.sleep(.05)
    raise AssertionError((state, actual))


def show_invisible(window):
    from System import Action
    # A hidden WinForms window suppresses some Resize events. Exercise a shown
    # window with zero opacity, so this covers real desktop behavior invisibly.
    def show():
        window.native.Opacity = 0
        window.native.Show()
    window.native.Invoke(Action(show))


def check_minimize_lock(window):
    print('Checking locked window controls',flush=True)
    show_invisible(window)
    actual = wait_native_state(window, 'Maximized')
    assert not actual['minimize'] and not actual['maximize'], actual
    user32 = ctypes.WinDLL('user32', use_last_error=True)
    user32.GetSystemMenu.argtypes = [wintypes.HWND, wintypes.BOOL]
    user32.GetSystemMenu.restype = wintypes.HMENU
    user32.GetMenuState.argtypes = [wintypes.HMENU, wintypes.UINT, wintypes.UINT]
    user32.GetMenuState.restype = wintypes.UINT
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.SendMessageW.restype = ctypes.c_ssize_t
    menu = user32.GetSystemMenu(actual['handle'], False)
    for command in (0xF000, 0xF010, 0xF020, 0xF030, 0xF120):
        assert user32.GetMenuState(menu, command, 0) == 0xFFFFFFFF, hex(command)
    assert user32.GetMenuState(menu, 0xF060, 0) != 0xFFFFFFFF
    print('Checking locked native Minimize command',flush=True)
    user32.SendMessageW(actual['handle'], 0x112, 0xF020, 0)
    wait_native_state(window, 'Maximized')
    print('Checking locked programmatic Minimize',flush=True)
    window.minimize();wait_native_state(window, 'Maximized')
    assert native_state(window)['bounds'] == actual['bounds']


def check_desktop_window(window):
    show_invisible(window)
    assert window._desktop_layout.ready
    assert window.maximized and not window.resizable and not window.frameless and not window.fullscreen
    initial = wait_native_state(window, 'Maximized')
    assert initial['minimize'] and not initial['maximize']
    assert initial['border'] == 'FixedSingle'
    assert abs(initial['bounds'][0]-initial['area'][0]) <= 16, initial
    assert abs(initial['bounds'][1]-initial['area'][1]) <= 16, initial
    assert abs(initial['bounds'][2]-initial['area'][2]) <= 32, initial
    assert abs(initial['bounds'][3]-initial['area'][3]) <= 32, initial
    user32 = ctypes.WinDLL('user32', use_last_error=True)
    user32.GetSystemMenu.argtypes = [wintypes.HWND, wintypes.BOOL]
    user32.GetSystemMenu.restype = wintypes.HMENU
    user32.GetMenuState.argtypes = [wintypes.HMENU, wintypes.UINT, wintypes.UINT]
    user32.GetMenuState.restype = wintypes.UINT
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.SendMessageW.restype = ctypes.c_ssize_t
    menu = user32.GetSystemMenu(initial['handle'], False)
    for command in (0xF000, 0xF010, 0xF030, 0xF120):
        assert user32.GetMenuState(menu, command, 0) == 0xFFFFFFFF, hex(command)
    for command in (0xF020, 0xF060):
        assert user32.GetMenuState(menu, command, 0) != 0xFFFFFFFF, hex(command)
    # Use the same native restore command as Windows, and a title-bar double click.
    user32.SendMessageW(initial['handle'], 0x112, 0xF120, 0)
    wait_native_state(window, 'Maximized')
    user32.SendMessageW(initial['handle'], 0xA3, 2, 0)
    wait_native_state(window, 'Maximized')
    window.minimize();wait_native_state(window, 'Minimized')
    time.sleep(.15)
    assert native_state(window)['state'] == 'Minimized'
    user32.SendMessageW(initial['handle'], 0x112, 0xF120, 0)
    wait_native_state(window, 'Maximized')
    window.minimize();wait_native_state(window, 'Minimized')
    window.restore();wait_native_state(window, 'Maximized')
    assert native_state(window)['bounds'] == initial['bounds']


def check_fullscreen_window(window):
    """Exercise real Windows sizing; neither the frame nor work area may remain."""
    show_invisible(window)
    assert window._desktop_layout.ready and window._desktop_layout.fullscreen
    assert window.fullscreen and window.frameless and not window.resizable
    initial = wait_native_state(window, 'Maximized')
    assert initial['border'] == 'None' and not initial['controls'], initial
    assert not initial['minimize'] and not initial['maximize'], initial
    assert initial['bounds'] == initial['display'], initial
    assert initial['client'] == initial['display'][2:], initial
    user32 = ctypes.WinDLL('user32', use_last_error=True)
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.SendMessageW.restype = ctypes.c_ssize_t
    for command in (0xF020,0xF120):
        user32.SendMessageW(initial['handle'],0x112,command,0)
        wait_native_state(window,'Maximized')
        assert native_state(window)['bounds'] == initial['display']
    window.minimize();wait_native_state(window,'Maximized')
    window.restore();wait_native_state(window,'Maximized')
    assert native_state(window)['bounds'] == initial['display']
