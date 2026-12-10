# -*- coding: utf-8 -*-
"""可靠的 BOSS 点击封装。

之前踩的坑：WorkBuddy 会抢前台，点击落到 WorkBuddy 窗口上，
看起来像"点了没生效"。所以每次点击前都强制激活并校验前台窗口。
"""
import ctypes
import time

from PIL import ImageGrab

try:
    import config as _cfg
    HWND = _cfg.hwnd()
except Exception:
    _cfg = None
    HWND = None      # 必须来自 setup_check 写入的 config.json，禁止沿用他人机器的句柄

if not HWND:
    # 静默失败最难查：点击全部落在空气里，却没有任何报错。宁可在导入时就炸。
    raise RuntimeError(
        '没找到 BOSS直聘 窗口。请依次确认：\n'
        '  1. 用 Chrome / Edge 打开 zhipin.com 并已登录\n'
        '  2. 进到「推荐牛人」或「沟通」页面，窗口不要最小化\n'
        '  3. 再跑一次 python setup_check.py')

u = ctypes.windll.user32
k32 = ctypes.windll.kernel32

GWL_STYLE = -16
WS_MAXIMIZE = 0x01000000


def is_maximized(hwnd=HWND):
    return bool(u.GetWindowLongW(hwnd, GWL_STYLE) & WS_MAXIMIZE)


def force_fg(hwnd=HWND):
    fg = u.GetForegroundWindow()
    if fg == hwnd:
        return True
    tid_fg = u.GetWindowThreadProcessId(fg, 0)
    tid_me = k32.GetCurrentThreadId()
    try:
        u.AttachThreadInput(tid_fg, tid_me, True)
        u.BringWindowToTop(hwnd)
        u.SetForegroundWindow(hwnd)
        u.SetActiveWindow(hwnd)
        u.AttachThreadInput(tid_fg, tid_me, False)
    except Exception:
        pass
    return u.GetForegroundWindow() == hwnd


def activate(hwnd=HWND, tries=4):
    for _ in range(tries):
        if u.IsIconic(hwnd):
            u.ShowWindow(hwnd, 9)
            time.sleep(0.45)
        elif not is_maximized(hwnd):
            u.ShowWindow(hwnd, 3)
            time.sleep(0.45)
        u.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002)
        if force_fg(hwnd):
            time.sleep(0.2)
            if u.GetForegroundWindow() == hwnd:
                return True
        time.sleep(0.35)
    return False


def fg_is_boss():
    return u.GetForegroundWindow() == HWND


def click(x, y, gap=0.8, retries=3):
    """激活 → 校验前台 → 点击。返回是否真的点上。"""
    for _ in range(retries):
        if not fg_is_boss():
            activate()
        if not fg_is_boss():
            time.sleep(0.5)
            continue
        u.SetCursorPos(x, y)
        time.sleep(0.22)
        if not fg_is_boss():
            continue
        u.mouse_event(0x0002, 0, 0, 0, 0)
        time.sleep(0.1)
        u.mouse_event(0x0004, 0, 0, 0, 0)
        time.sleep(gap)
        return True
    return False


def shot(path=None):
    activate()
    # 截图区域按本机分辨率算，不能写死 1920x1080。窗口有阴影边框，
    # 截图 bbox 起点是 (-8,-8)，而屏幕坐标从 (0,0) 起 → 屏幕坐标 = 截图坐标 - 8。
    if _cfg:
        sw, sh = _cfg.screen()
    else:
        sw, sh = (u.GetSystemMetrics(0), u.GetSystemMetrics(1))
    im = ImageGrab.grab(bbox=(-8, -8, sw + 8, sh + 8))
    if path:
        im.save(path)
    return im


def pixel(x, y):
    im = ImageGrab.grab(bbox=(x, y, x + 1, y + 1))
    return im.getpixel((0, 0))
