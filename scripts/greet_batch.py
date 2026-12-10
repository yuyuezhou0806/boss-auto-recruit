# -*- coding: utf-8 -*-
"""推荐牛人页批量打招呼。

用法: python greet_batch.py [目标数] [每批上限]
产出: _screens/greet_log.json（打了谁、时间）
"""
import ctypes
import json
import os
import sys
import time

import uiautomation as auto

import boss_shot

u = ctypes.windll.user32
try:
    import config as _cfg
    HWND = _cfg.hwnd()
except Exception:
    HWND = None
if not HWND:
    raise RuntimeError('读不到本机 BOSS 窗口句柄，请先跑 python setup_check.py')


def walk(c, d=0):
    for ch in c.GetChildren():
        yield ch, d
        if d < 26:
            yield from walk(ch, d + 1)


def find(root, name, ctype=None, min_w=0, max_w=99999):
    for ch, d in walk(root):
        try:
            if (ch.Name or '').strip() != name:
                continue
            if ctype and ch.ControlTypeName != ctype:
                continue
            r = ch.BoundingRectangle
            if min_w <= r.width() <= max_w:
                return r
        except Exception:
            continue
    return None


def click_xy(x, y, gap=0.35):
    u.SetCursorPos(x, y)
    time.sleep(0.12)
    u.mouse_event(0x0002, 0, 0, 0, 0)
    u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(gap)


def card_names():
    """当前视口里所有卡片（含姓名），按 top 排序。"""
    out = []
    for ch, d in walk(auto.ControlFromHandle(HWND)):
        try:
            if ch.ControlTypeName != 'ListItemControl':
                continue
            r = ch.BoundingRectangle
            if r.width() < 900:
                continue
            nm = (ch.Name or '').strip()
            if len(nm) < 40:
                continue
            out.append((r.top, nm, r))
        except Exception:
            continue
    out.sort(key=lambda x: x[0])
    return out


def greet_buttons():
    """当前视口里所有「打招呼」按钮（打过的会变成「继续沟通」，自然被排除）。"""
    out = []
    for ch, d in walk(auto.ControlFromHandle(HWND)):
        try:
            if ch.ControlTypeName != 'ButtonControl':
                continue
            if (ch.Name or '').strip() != '打招呼':
                continue
            r = ch.BoundingRectangle
            if r.width() < 30:
                continue
            out.append((r.top, r))
        except Exception:
            continue
    out.sort(key=lambda x: x[0])
    return out


def close_tip():
    """关掉「已向牛人发送招呼」浮层。"""
    for label in ('知道了', '确定'):
        r = find(auto.ControlFromHandle(HWND), label, 'ButtonControl')
        if r:
            click_xy((r.left + r.right) // 2, (r.top + r.bottom) // 2, 0.5)
            return True
    return False


def load_log():
    p = '_screens/greet_log.json'
    if os.path.exists(p):
        try:
            return json.load(open(p, encoding='utf-8'))
        except Exception:
            return []
    return []


def save_log(log):
    json.dump(log, open('_screens/greet_log.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)


def main():
    target = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    per_round = int(sys.argv[2]) if len(sys.argv) > 2 else 5

    boss_shot.activate(HWND)
    time.sleep(0.8)
    log = load_log()
    done = 0

    while done < per_round:
        btns = greet_buttons()
        if not btns:
            # 下滚一屏
            u.SetCursorPos(1000, 700)
            time.sleep(0.15)
            for _ in range(3):
                u.mouse_event(0x0800, 0, 0, ctypes.c_int(-120).value & 0xFFFFFFFF, 0)
                time.sleep(0.25)
            time.sleep(1.2)
            if not greet_buttons():
                print('没有更多可打招呼的人了')
                break
            continue

        # 取最靠上、且在视口内的按钮
        r = None
        for top, rr in btns:
            if 150 < rr.top < 950:
                r = rr
                break
        if r is None:
            u.SetCursorPos(1000, 700)
            time.sleep(0.15)
            for _ in range(2):
                u.mouse_event(0x0800, 0, 0, ctypes.c_int(-120).value & 0xFFFFFFFF, 0)
                time.sleep(0.25)
            time.sleep(1.0)
            continue

        # 找这个按钮对应的卡片姓名
        name = ''
        for top, nm, rr in card_names():
            if abs(rr.top - r.top) < 90:
                name = nm[:20]
                break

        click_xy((r.left + r.right) // 2, (r.top + r.bottom) // 2, 1.4)
        closed = close_tip()
        done += 1
        log.append({'name': name, 'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'tip_closed': closed})
        save_log(log)
        print('%d/%d  %s  tip=%s' % (done, per_round, name, closed))
        time.sleep(0.6)

    print('本轮完成 %d 个，累计记录 %d 条' % (done, len(log)))


if __name__ == '__main__':
    main()
