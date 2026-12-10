# -*- coding: utf-8 -*-
"""强制激活 BOSS 窗口后截图，避免被 WorkBuddy 盖住。"""
import ctypes
import subprocess
import os
import sys
import time

import uiautomation as auto

try:
    import config as _cfg
    HWND = _cfg.hwnd()
except Exception:
    _cfg = None
    HWND = None      # 必须来自 setup_check 写入的 config.json，禁止沿用他人机器的句柄

if not HWND:
    raise RuntimeError(
        '没找到 BOSS直聘 窗口。请依次确认：\n'
        '  1. 用 Chrome / Edge 打开 zhipin.com 并已登录\n'
        '  2. 进到「推荐牛人」或「沟通」页面，窗口不要最小化\n'
        '  3. 再跑一次 python setup_check.py')


def force_fg(hwnd):
    """AttachThreadInput 强抢前台，绕过 SetForegroundWindow 的限制。"""
    u = ctypes.windll.user32
    k = ctypes.windll.kernel32
    fg = u.GetForegroundWindow()
    if fg == hwnd:
        return True
    tid_fg = u.GetWindowThreadProcessId(fg, 0)
    tid_me = k.GetCurrentThreadId()
    try:
        u.AttachThreadInput(tid_fg, tid_me, True)
        u.BringWindowToTop(hwnd)
        u.SetForegroundWindow(hwnd)
        u.SetActiveWindow(hwnd)
        u.AttachThreadInput(tid_fg, tid_me, False)
    except Exception:
        pass
    return u.GetForegroundWindow() == hwnd


def is_maximized(hwnd):
    GWL_STYLE = -16
    WS_MAXIMIZE = 0x01000000
    return bool(ctypes.windll.user32.GetWindowLongW(hwnd, GWL_STYLE) & WS_MAXIMIZE)


def activate(hwnd=HWND, tries=3):
    """确保 BOSS 在最前且最大化。

    注意：不要无条件 ShowWindow(SW_RESTORE)，那会把已最大化的窗口还原成小窗，
    每次都闪一下，用户看到的就是"网页老缩放"。只在最小化时恢复，否则不动尺寸。
    """
    u = ctypes.windll.user32
    for _ in range(tries):
        if u.IsIconic(hwnd):
            u.ShowWindow(hwnd, 9)          # 仅从最小化恢复
            time.sleep(0.45)
        elif not is_maximized(hwnd):
            u.ShowWindow(hwnd, 3)          # 直接最大化，不经过还原
            time.sleep(0.45)
        u.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002)   # HWND_TOPMOST
        if force_fg(hwnd):
            time.sleep(0.25)
            if u.GetForegroundWindow() == hwnd:
                return True
        time.sleep(0.4)
    return False


def untop(hwnd=HWND):
    u = ctypes.windll.user32
    u.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 0x0001 | 0x0002)


def shot(path='shot.png', hwnd=HWND):
    activate(hwnd)
    time.sleep(0.3)
    out = subprocess.run(
        [sys.executable, 'pc.py', 'shot', '--hwnd', str(hwnd), '--out', path],
        capture_output=True, text=True, cwd=os.path.dirname(os.path.abspath(__file__)))
    line = (out.stdout or '').strip().splitlines()
    print(line[-1] if line else out.stderr[:200])
    return path


if __name__ == '__main__':
    p = sys.argv[1] if len(sys.argv) > 1 else 'shot.png'
    print('fg_ok', activate())
    shot(p)
    if '--unpin' in sys.argv:
        untop()
