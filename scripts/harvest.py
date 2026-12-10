# -*- coding: utf-8 -*-
"""在沟通页扫一遍会话列表，把所有「对方想发送附件简历给您」的请求自动同意并下载简历。

这个列表的 BoundingRectangle 有两种状态：在顶部时是屏幕绝对坐标，
一旦滚动过就变成「内容相对坐标」，同一行能差出一千多像素。
所以不能写死行位置，改用「点一行、读标题、反推偏移」的标定法：

    点 (600, 430) → 读到人名 X → 在有序行表里找到 X 的 rel_top
    → 偏移 K = 430 - rel_top
    → 任意行的屏幕中点 = rel_top + K

每屏重新标定一次，误差不会累积。
"""
import os
import sys
import time

import uiautomation as u

import agree_get as A
import boss_click as B
import chat_nav as C
import conv_list

HINT = ('想发送附件简历', '想发送加密附件简历')
PROBE_Y = 430          # 标定用：第一行中点
TOP_LIMIT = 380
BOT_LIMIT = 1015


def raw_rows():
    """返回按 DOM 顺序排列的 [(name, rel_top, rel_bottom, preview)]。"""
    w = u.ControlFromHandle(B.HWND)
    out = []
    def walk(n, d=0):
        if d > 22:
            return
        try:
            r = n.BoundingRectangle
            ct = n.ControlTypeName
            nm = n.Name
        except Exception:
            return
        if ct == 'ListItemControl' and nm and 250 < r.left < 900:
            p = conv_list.parse(nm)
            if p:
                out.append((p['name'], int(r.top), int(r.bottom), p['preview']))
        try:
            kids = n.GetChildren()
        except Exception:
            return
        for c in kids:
            walk(c, d + 1)
    walk(w)
    out.sort(key=lambda z: z[1])
    return out


def locate():
    """标定后返回可见行 [(name, screen_center_y, preview)]。"""
    rows = raw_rows()
    if not rows:
        return []
    B.click(600, PROBE_Y, 1.0)
    time.sleep(0.8)
    nm = C.header()
    probe = None
    if nm:
        for name, t, b, p in rows:
            if C.matches(nm, name):
                probe = (name, t, b, p)
                break
    if not probe:
        return []
    name, t, b, p = probe
    k = PROBE_Y - (t + b) // 2          # 屏幕中点 = rel_center + k
    out = []
    for nm2, t2, b2, p2 in rows:
        cy = (t2 + b2) // 2 + k
        if TOP_LIMIT <= cy <= BOT_LIMIT:
            out.append((nm2, cy, p2))
    return out


def harvest(extra_targets=(), max_screens=6, dry=False):
    done = {}
    # 必须先回顶再扫。上一次跑完列表停在底部，不回顶的话 6 屏滚动全是空的，
    # 表现成「什么都没找到」，很容易误判成没有待同意的简历。
    B.activate()
    time.sleep(0.6)
    u.SetCursorPos(600, 700)
    time.sleep(0.3)
    C.wheel(-40)
    time.sleep(1.2)
    for scr in range(max_screens):
        for _ in range(12):
            rows = locate()
            pick = None
            for name, cy, prev in rows:
                if name in done:
                    continue
                if name in extra_targets or any(h in prev for h in HINT):
                    pick = (name, cy, prev)
                    break
            if not pick:
                break
            name, cy, prev = pick
            print(f'  -> {name} @y={cy} | {prev[:24]}', flush=True)
            if dry:
                done[name] = ('dry', False, '')
                continue
            B.click(600, cy, 1.2)
            time.sleep(0.9)
            got = C.header()
            if not C.matches(got, name):
                print(f'     校验失败 got={got!r}', flush=True)
                done[name] = ('mismatch', False, got)
                time.sleep(1.2)
                continue
            if C.modal_open():
                C.close_modal()
            agreed = A.agree_pending()
            ok, info = A.save_resume(name)
            print(f'     同意={agreed} 简历={ok} {info}', flush=True)
            done[name] = (agreed, ok, info)
            time.sleep(1.3)
        B.activate()
        u.SetCursorPos(600, 700)
        C.wheel(4)
        time.sleep(0.7)
    return done


if __name__ == '__main__':
    dry = '--dry' in sys.argv
    names = [x for x in sys.argv[1:] if not x.startswith('-')]
    res = harvest(names, dry=dry)
    print('==== 结果 ====')
    for k, v in res.items():
        print(k, v)
