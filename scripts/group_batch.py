# -*- coding: utf-8 -*-
"""批量把牛人加入「推荐牛人」分组。

关键：弹窗每次出现的位置会偏 15-20px，固定坐标必然点空。
所以每次都用「青色实心块」定位『确定』按钮，再按弹窗内的固定相对位置算标签坐标。
相对偏移实测：标签 = 确定 + (-367, -89)
"""
import ctypes
import time

from PIL import ImageGrab

import boss_click as B
import group_add as G

u = ctypes.windll.user32

TEAL = (19, 173, 174)
TEAL_TOL = 25
# 弹窗内相对偏移（实测）
TAG_OFF = (-367, -89)


def find_teal_btn():
    """在右下角区域找青色实心按钮，返回屏幕坐标中心。"""
    bbox = (1000, 560, 1350, 800)
    im = ImageGrab.grab(bbox=bbox)
    px = im.load()
    w, h = im.size
    xs = []
    ys = []
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            r, g, b = px[x, y][:3]
            if abs(r - TEAL[0]) < TEAL_TOL and abs(g - TEAL[1]) < TEAL_TOL and abs(b - TEAL[2]) < TEAL_TOL:
                xs.append(x)
                ys.append(y)
    if len(xs) < 60:      # 太小说明不是按钮
        return None
    return (bbox[0] + sum(xs) // len(xs), bbox[1] + sum(ys) // len(ys), len(xs))


def raw(x, y, gap=1.0, hover=0.4):
    u.SetCursorPos(x, y)
    time.sleep(hover)
    u.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.14)
    u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(gap)


def tag_selected(btn):
    """采样标签底色：浅蓝=已选，白=未选。"""
    bx, by, _ = btn
    tx, ty = bx + TAG_OFF[0], by + TAG_OFF[1]
    im = ImageGrab.grab(bbox=(tx - 3, ty - 3, tx + 4, ty + 4))
    p = im.getpixel((3, 3))
    return not (p[0] > 245 and p[1] > 245 and p[2] > 245), p


def add_one(name):
    if not G.search(name):
        return 'search_fail'
    time.sleep(0.5)
    dots = G.find('···', 'TextControl', 300, 500)
    if not dots:
        return 'no_dots'
    dx, dy = G.center(dots)
    raw(dx, dy, 1.0)

    item = None
    for _ in range(12):
        item = G.find('添加到分组', None, dy, dy + 260)
        if item:
            break
        time.sleep(0.25)
    if not item:
        return 'no_menu'
    raw(*G.center(item), 1.5)

    btn = None
    for _ in range(10):
        btn = find_teal_btn()
        if btn:
            break
        time.sleep(0.3)
    if not btn:
        return 'no_dialog'

    sel, p = tag_selected(btn)
    if not sel:
        raw(btn[0] + TAG_OFF[0], btn[1] + TAG_OFF[1], 0.8)
        time.sleep(0.4)
        btn2 = find_teal_btn()
        if btn2:
            btn = btn2
        sel, p = tag_selected(btn)

    raw(btn[0], btn[1], 1.8)
    return 'ok' if sel else 'ok_nosel'


if __name__ == '__main__':
    import sys
    import json
    import io
    names = [x.strip() for x in sys.argv[1:]] if len(sys.argv) > 1 else []
    if not names:
        print('用法: python group_batch.py 姓名1 姓名2 ...')
        raise SystemExit
    B.activate()
    time.sleep(0.6)
    res = {}
    for i, n in enumerate(names, 1):
        r = add_one(n)
        res[n] = r
        print('[%d/%d] %-10s %s' % (i, len(names), n, r), flush=True)
        time.sleep(0.6)
    print('已处理', len(names), res)
