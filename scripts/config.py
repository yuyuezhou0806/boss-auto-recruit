# -*- coding: utf-8 -*-
"""本机相关的三个参数：窗口句柄、屏幕分辨率、Chrome 下载目录。

换电脑、换分辨率、换 Chrome 用户配置后，只要重跑 setup_check.py 重新生成
config.json 就行，不用去改各个脚本里的常量。

原来的脚本是把某一台机器的窗口句柄、分辨率和下载目录写死在代码里的，换台机器必然全错，
而且报错方式是「点了完全没反应」，很难查。
"""
import glob
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
CONF_PATH = os.path.join(HERE, 'config.json')


BROWSERS = ('chrome.exe', 'msedge.exe', 'brave.exe', 'chromium.exe')


def _proc_name(hwnd):
    """窗口所属进程的可执行文件名（小写）。取不到返回空串。"""
    import ctypes
    from ctypes import wintypes
    u32 = ctypes.windll.user32
    k32 = ctypes.windll.kernel32
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    pid = wintypes.DWORD()
    u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = k32.OpenProcess(0x1000, False, pid.value)   # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ''
    try:
        buf = ctypes.create_unicode_buffer(1024)
        n = wintypes.DWORD(1024)
        if not k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
            return ''
        return os.path.basename(buf.value).lower()
    finally:
        k32.CloseHandle(h)


def _chrome_windows():
    """所有可见的浏览器顶层窗口 [(hwnd, title)]。

    WorkBuddy 自己是 Electron，窗口类名同样是 Chrome_WidgetWin_1，
    只按类名筛会把 WorkBuddy 主窗口也收进来（实测就选中了它），所以必须再看进程名。
    """
    import ctypes
    from ctypes import wintypes
    u32 = ctypes.windll.user32
    out = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        if not u32.IsWindowVisible(hwnd):
            return True
        n = u32.GetWindowTextLengthW(hwnd)
        if n <= 0:
            return True
        cls = ctypes.create_unicode_buffer(64)
        u32.GetClassNameW(hwnd, cls, 64)
        if cls.value != 'Chrome_WidgetWin_1':
            return True
        if _proc_name(hwnd) not in BROWSERS:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        u32.GetWindowTextW(hwnd, buf, n + 1)
        out.append((hwnd, buf.value))
        return True

    u32.EnumWindows(cb, 0)
    return out


BOSS_MARKS = ('牛人管理', '推荐牛人', '职位管理', '意向沟通')


def _looks_like_boss(hwnd):
    """往 UIA 树里探一层，看有没有 BOSS 招聘端左侧导航那几项。

    不能拿 Document 的名字判断——BOSS 一有新消息就把 document.title 改成
    「有新消息啦！」，标题和 Document 名都跟着变，按名字找会在跑到一半时失效。
    左侧导航（牛人管理/推荐牛人/职位管理）是常驻的，稳定得多。
    """
    import uiautomation as u
    try:
        root = u.ControlFromHandle(hwnd)
    except Exception:
        return False
    hits = []
    def walk(n, d=0):
        if d > 22 or len(hits) >= 2:   # 左侧导航嵌到 14~18 层，卡太浅探不到
            return
        try:
            nm = n.Name or ''
        except Exception:
            return
        if nm in BOSS_MARKS:
            hits.append(nm)
            return
        try:
            kids = n.GetChildren()
        except Exception:
            return
        for c in kids:
            walk(c, d + 1)
    walk(root)
    return len(hits) >= 2


def detect_hwnd(keyword=None):
    wins = _chrome_windows()
    if not wins:
        return None

    for hwnd, _title in wins:
        if _looks_like_boss(hwnd):
            return hwnd

    # 探不出来时退回上次成功用过的窗口（只要它还活着且还是浏览器窗口）
    cached = load().get('hwnd')
    if cached and any(h == cached for h, _ in wins):
        return cached

    if len(wins) == 1:
        return wins[0][0]
    return None


def detect_screen():
    import ctypes
    u32 = ctypes.windll.user32
    try:
        u32.SetProcessDPIAware()
    except Exception:
        pass
    return [u32.GetSystemMetrics(0), u32.GetSystemMetrics(1)]


def detect_download_dir():
    """Chrome 的默认下载目录写在 Preferences 里，不是系统「下载」文件夹。"""
    import os
    home = os.path.expanduser('~')
    pats = [
        os.path.join(home, 'AppData/Local/Google/Chrome/User Data/*/Preferences'),
        os.path.join(home, 'AppData/Local/Google/Chrome/User Data/Default/Preferences'),
    ]
    for pat in pats:
        for p in glob.glob(pat):
            try:
                d = json.load(open(p, encoding='utf-8'))
            except Exception:
                continue
            dd = (d.get('download') or {}).get('default_directory')
            if dd and os.path.isdir(dd):
                return dd
    # 兜底
    dl = os.path.join(home, 'Downloads')
    return dl if os.path.isdir(dl) else None


def load():
    if os.path.exists(CONF_PATH):
        try:
            return json.load(open(CONF_PATH, encoding='utf-8'))
        except Exception:
            pass
    return {}


def save(cfg):
    json.dump(cfg, open(CONF_PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def refresh():
    """重新探测并写回 config.json。"""
    cfg = {
        'hwnd': detect_hwnd(),
        'screen': detect_screen(),
        'download_dir': detect_download_dir(),
    }
    save(cfg)
    return cfg


def hwnd():
    cfg = load()
    h = cfg.get('hwnd')
    if h and _alive(h):
        return h
    return refresh().get('hwnd')


def _alive(h):
    import ctypes
    return bool(ctypes.windll.user32.IsWindow(h))


def screen():
    return load().get('screen') or detect_screen()


def download_dir():
    return load().get('download_dir') or detect_download_dir()


def candidates_dir():
    """候选人档案根目录。优先级：config.json > 环境变量 > 脚本同级的「候选人」 > 上一级的「候选人」。

    原来这个路径是写死在代码里的绝对路径，脚本一旦搬到别的目录就会往错误的
    地方建文件夹，而且不报错——文件静默落到别处，很难发现。
    """
    cfg = load().get('candidates_dir')
    if cfg:
        return cfg
    env = os.environ.get('BOSS_CANDIDATES')
    if env:
        return env
    here = os.path.join(HERE, '候选人')
    if os.path.isdir(here):
        return here
    up = os.path.abspath(os.path.join(HERE, '..', '候选人'))
    if os.path.isdir(up):
        return up
    # 两个都还没建：脚本放在 scripts/ 子目录时，档案放包根目录更顺手
    return up if os.path.basename(HERE) == 'scripts' else here
