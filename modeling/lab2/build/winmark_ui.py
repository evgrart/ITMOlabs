import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import time

u = c.WinDLL('user32', use_last_error=True)
u.SendMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
u.SendMessageW.restype = w.LPARAM
u.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
u.GetMenu.restype = w.HMENU
u.GetSubMenu.restype = w.HMENU
u.GetMenuItemID.restype = w.UINT
cb = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
PID = 9372
ROOT = Path(__file__).parent


def windows(parent=0):
    result = []
    @cb
    def collect(h, _):
        result.append(h)
        return 1
    if parent:
        u.EnumChildWindows(parent, collect, 0)
    else:
        u.EnumWindows(collect, 0)
    return result


def pid(h):
    p = w.DWORD()
    u.GetWindowThreadProcessId(h, c.byref(p))
    return p.value


def title(h):
    s = c.create_unicode_buffer(2048)
    u.GetWindowTextW(h, s, len(s))
    return s.value


def cls(h):
    s = c.create_unicode_buffer(128)
    u.GetClassNameW(h, s, len(s))
    return s.value


def rect(h):
    r = w.RECT()
    u.GetWindowRect(h, c.byref(r))
    return r.left, r.top, r.right, r.bottom


def describe(h):
    return h, cls(h), title(h), u.GetDlgCtrlID(h), rect(h), u.IsWindowVisible(h), u.IsWindowEnabled(h)


def app_windows():
    return [h for h in windows() if pid(h) == PID and u.IsWindowVisible(h)]


def main():
    return next(h for h in app_windows() if title(h) == 'WinMark' and cls(h).startswith('Afx:'))


def dump(h=None):
    for top in [h] if h else app_windows():
        print(describe(top))
        for ch in windows(top):
            print(' ', describe(ch))


def menus(h, depth=0):
    m = u.GetMenu(h) if not depth else h
    for i in range(u.GetMenuItemCount(m)):
        s = c.create_unicode_buffer(300)
        u.GetMenuStringW(m, i, s, len(s), 0x400)
        print('  '*depth, i, u.GetMenuItemID(m,i), s.value, u.GetMenuState(m,i,0x400))
        sub = u.GetSubMenu(m,i)
        if sub:
            menus(sub,depth+1)


def post(h, msg, wp=0, lp=0):
    if not u.PostMessageW(h,msg,wp,lp):
        raise OSError(c.get_last_error())


def command(n, h=None):
    post(h or main(), 0x111, n)
    time.sleep(.22)


def settext(h, text):
    b = c.create_unicode_buffer(str(text))
    u.SendMessageW(h, 0xc, 0, c.cast(b,c.c_void_p).value)


def gettext(h):
    b = c.create_unicode_buffer(8192)
    u.SendMessageW(h,0xd,len(b),c.cast(b,c.c_void_p).value)
    return b.value


def control(h, n):
    wnd = u.GetDlgItem(h,n)
    if not wnd:
        raise ValueError((h,n))
    return wnd


def button(h,n=1):
    btn=control(h,n)
    post(btn,0xf5)
    time.sleep(.3)


def wait_for(predicate, timeout=8):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        value = predicate()
        if value:
            return value
        time.sleep(.09)
    dump()
    raise TimeoutError('WinMark control did not appear')


def dialog(n):
    return wait_for(lambda: next((h for h in app_windows() if u.GetDlgItem(h,n)), None))


def filename(path):
    d=dialog(1152)
    settext(control(d,1152),path)
    button(d)
    wait_for(lambda: not u.IsWindow(d))


def openfile(path):
    command(32771)
    filename(path)


def savefile(path):
    command(32772)
    filename(path)
    wait_for(lambda: Path(path).exists())


def graph_select(d,name):
    selector=control(d,1016)
    s=c.create_unicode_buffer(name)
    selection=u.SendMessageW(selector,0x158,-1,c.cast(s,c.c_void_p).value)
    if selection < 0:
        raise ValueError(f'Graph series unavailable: {name}')
    u.SendMessageW(selector,0x14e,selection,0)
    button(d)


def save_graph(path):
    graph=dialog(162)
    command(32800,graph)
    filename(path)
    wait_for(lambda: Path(path).exists())


def native_report(path, graphs):
    command(32801)
    d=dialog(1033)
    for i in range(1033,1038):
        assert u.IsWindowEnabled(control(d,i)), f'Report section {i} is not available'
        u.SendMessageW(control(d,i),0xf1,1,0)
    button(d,1038)
    settext(control(d,1007),graphs)
    u.SendMessageW(control(d,1039),0xf1,0,0)
    button(d)
    filename(path)
    done=wait_for(lambda: next((h for h in app_windows() if cls(h)=='#32770' and title(h)=='WinMark'), None))
    button(done,2)
    wait_for(lambda: not u.IsWindow(d))
    wait_for(lambda: Path(path).exists())


def make_top(h):
    u.ShowWindow(h,9)
    u.SetForegroundWindow(h)


def click(h,x,y,double=False):
    xy=x|(y<<16)
    post(h,0x201,1,xy)
    post(h,0x202,0,xy)
    if double:
        post(h,0x203,1,xy)
        post(h,0x202,0,xy)
    time.sleep(.15)


def grid_cell(h,x,y,value):
    click(h,x,y,True)
    edit=next(ch for ch in windows(h) if cls(ch) == 'Edit')
    settext(edit,value)
    post(edit,0x100,13)
    time.sleep(.1)


def screenshot(h, filename):
    from PIL import Image, ImageGrab
    import ctypes
    left, top, right, bottom = rect(h)
    width, height = right-left,bottom-top
    g = c.WinDLL('gdi32')
    g.CreateCompatibleDC.restype = w.HDC
    g.CreateCompatibleDC.argtypes = [w.HDC]
    g.CreateCompatibleBitmap.restype = w.HBITMAP
    g.CreateCompatibleBitmap.argtypes = [w.HDC,c.c_int,c.c_int]
    g.SelectObject.restype = w.HANDLE
    g.SelectObject.argtypes = [w.HDC,w.HANDLE]
    g.GetDIBits.argtypes = [w.HDC,w.HBITMAP,w.UINT,w.UINT,c.c_void_p,c.c_void_p,w.UINT]
    g.DeleteObject.argtypes = [w.HANDLE]
    g.DeleteDC.argtypes = [w.HDC]
    u.GetDC.restype=w.HDC
    u.PrintWindow.argtypes = [w.HWND,w.HDC,w.UINT]
    u.ReleaseDC.argtypes = [w.HWND,w.HDC]
    dc = u.GetDC(h)
    mem = g.CreateCompatibleDC(dc)
    bitmap = g.CreateCompatibleBitmap(dc,width,height)
    prev = g.SelectObject(mem,bitmap)
    try:
        if u.PrintWindow(h, mem, 0):
            class BI(c.Structure):
                _fields_ = [('size', w.DWORD),('width',w.LONG),('height',w.LONG),
                            ('planes',w.WORD),('bits',w.WORD),('compression',w.DWORD),
                            ('sizeimage',w.DWORD),('xppm',w.LONG),('yppm',w.LONG),('colors',w.DWORD),('important',w.DWORD)]
            bi=BI(40,width,-height,1,32,0,0,0,0,0,0)
            buf=c.create_string_buffer(width*height*4)
            g.GetDIBits(mem,bitmap,0,height,buf,c.byref(bi),0)
            Image.frombuffer('RGB',(width,height),buf,'raw','BGRX',0,1).save(filename)
        else:
            ImageGrab.grab((left,top,right,bottom),all_screens=True).save(filename)
    finally:
        g.SelectObject(mem,prev)
        g.DeleteObject(bitmap)
        g.DeleteDC(mem)
        u.ReleaseDC(h,dc)


if __name__ == '__main__':
    import sys
    exec(sys.argv[1])
