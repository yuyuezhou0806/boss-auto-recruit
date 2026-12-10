# -*- coding: utf-8 -*-
"""把指定牛人加入「推荐牛人」分组。

关键教训：坐标一律用 UIA 读控件矩形，不要从截图换算——
Chrome 窗口含阴影边框，截图坐标和屏幕坐标差 8px，
弹窗里的小标签只有 30px 高，差一点就点到空白处，表现为"点了没反应"。
"""
import ctypes
import os
import time

import uiautomation as auto
from ctypes import wintypes

import boss_click as B

# 目标分组名。换同事/换账号时只改这一处，或设环境变量 BOSS_GROUP。
GROUP = os.environ.get('BOSS_GROUP', '推荐牛人')

u = ctypes.windll.user32
k32 = ctypes.windll.kernel32

k32.GlobalAlloc.restype = ctypes.c_void_p
k32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
k32.GlobalLock.restype = ctypes.c_void_p
k32.GlobalLock.argtypes = [ctypes.c_void_p]
k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
u.OpenClipboard.argtypes = [wintypes.HWND]
u.SetClipboardData.restype = ctypes.c_void_p
u.SetClipboardData.argtypes = [wintypes.UINT, ctypes.c_void_p]


def setclip(text):
    for _ in range(8):
        if u.OpenClipboard(None):
            break
        time.sleep(0.2)
    u.EmptyClipboard()
    data = text.encode('utf-16-le') + b'\x00\x00'
    h = k32.GlobalAlloc(2, len(data))
    p = k32.GlobalLock(h)
    ctypes.memmove(p, data, len(data))
    k32.GlobalUnlock(h)
    u.SetClipboardData(13, h)
    u.CloseClipboard()


def key(vk, up=False):
    u.keybd_event(vk, 0, 2 if up else 0, 0)


def chord(mod, k):
    key(mod)
    time.sleep(0.05)
    key(k)
    time.sleep(0.05)
    key(k, True)
    key(mod, True)


def walk():
    root = auto.ControlFromHandle(B.HWND)
    stack = [root]
    while stack:
        c = stack.pop()
        try:
            for ch in c.GetChildren():
                stack.append(ch)
                yield ch
        except Exception:
            continue


def find(name, ctype=None, top_min=0, top_max=9999):
    for ch in walk():
        try:
            if (ch.Name or '').strip() != name:
                continue
            if ctype and ch.ControlTypeName != ctype:
                continue
            r = ch.BoundingRectangle
            if not (top_min <= r.top <= top_max):
                continue
            if r.width() < 5:
                continue
            return ch
        except Exception:
            continue
    return None


def center(ch):
    r = ch.BoundingRectangle
    return (r.left + r.right) // 2, (r.top + r.bottom) // 2


def click(x, y, gap=1.0, hover=0.4):
    u.SetCursorPos(x, y)
    time.sleep(hover)
    u.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.15)
    u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(gap)


def search(name):
    box = find('搜索牛人姓名', 'EditControl')
    if not box:
        return False
    x, y = center(box)
    click(x, y, 0.6)
    chord(0x11, 0x41)
    key(0x2E); key(0x2E, True)
    time.sleep(0.2)
    setclip(name)
    time.sleep(0.2)
    chord(0x11, 0x56)
    time.sleep(0.4)
    key(0x0D); time.sleep(0.1); key(0x0D, True)
    time.sleep(2.2)
    return True


def clear_search():
    box = find('搜索牛人姓名', 'EditControl')
    if not box:
        return
    x, y = center(box)
    click(x, y, 0.5)
    chord(0x11, 0x41)
    key(0x2E); key(0x2E, True)
    time.sleep(0.3)
    key(0x0D); time.sleep(0.1); key(0x0D, True)
    time.sleep(1.8)


def add_to_group(row_top_min=300, row_top_max=500):
    """对当前搜索结果第一行执行：··· → 添加到分组 → 推荐牛人 → 确定。"""
    dots = find('···', 'TextControl', row_top_min, row_top_max)
    if not dots:
        return 'no_dots'
    dx, dy = center(dots)
    click(dx, dy, 1.1)

    item = None
    for _ in range(12):
        item = find('添加到分组', None, dy, dy + 260)
        if item:
            break
        time.sleep(0.25)
    if not item:
        return 'no_menu'
    ix, iy = center(item)
    click(ix, iy, 1.6)

    title = None
    for _ in range(12):
        title = find('选择分组（仅自己可见）', 'TextControl')
        if title:
            break
        time.sleep(0.25)
    if not title:
        return 'no_dialog'

    # 等弹窗稳定再读标签位置
    time.sleep(0.8)
    tag = None
    for ch in walk():
        try:
            r = ch.BoundingRectangle
            if (ch.Name or '').strip() == GROUP and ch.ControlTypeName == 'ListItemControl' \
                    and r.left < 900 and r.width() < 200:
                tag = ch
                break
        except Exception:
            continue
    if tag:
        tx, ty = center(tag)
        click(tx, ty, 0.7)

    ok = None
    for ch in walk():
        try:
            if (ch.Name or '').strip() == '确定' and ch.ControlTypeName == 'TextControl':
                ok = ch
                break
        except Exception:
            continue
    if not ok:
        return 'no_ok'
    ox, oy = center(ok)
    click(ox, oy, 1.8)
    return 'done'


def verify(name):
    """重新打开弹窗看标签是否已选中（浅蓝）。"""
    from PIL import ImageGrab
    dots = find('···', 'TextControl', 300, 500)
    if not dots:
        return None
    dx, dy = center(dots)
    click(dx, dy, 1.1)
    item = None
    for _ in range(10):
        item = find('添加到分组', None, dy, dy + 260)
        if item:
            break
        time.sleep(0.25)
    if not item:
        return None
    click(center(item)[0], center(item)[1], 1.5)

    tag = None
    for ch in walk():
        try:
            r = ch.BoundingRectangle
            if (ch.Name or '').strip() == GROUP and ch.ControlTypeName == 'ListItemControl' \
                    and r.left < 900 and r.width() < 200:
                tag = ch
                break
        except Exception:
            continue
    if not tag:
        return None
    tx, ty = center(tag)
    im = ImageGrab.grab(bbox=(tx - 20, ty - 8, tx + 20, ty + 8))
    px = im.getpixel((20, 8))
    sel = not (px[0] > 245 and px[1] > 245 and px[2] > 245)
    # 关掉弹窗
    cancel = find('取消', 'TextControl')
    if cancel:
        click(center(cancel)[0], center(cancel)[1], 0.8)
    return sel, px
