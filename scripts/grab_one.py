# -*- coding: utf-8 -*-
"""单人版：在沟通页把某个人的会话打开，同意附件简历并下载。

用法: python grab_one.py 姓名 [姓名2 ...]
每处理一个都重新回顶 + 重新标定，不做跨屏扫描——批量模式在列表重排时太容易点错人。
"""
import sys
import time

import uiautomation as u

import agree_get as A
import boss_click as B
import chat_nav as C
import harvest as H


def top():
    B.activate()
    time.sleep(0.5)
    u.SetCursorPos(600, 700)
    time.sleep(0.25)
    C.wheel(-40)
    time.sleep(1.0)


def find(name, screens=8):
    """回顶后逐屏找名字，返回屏幕中点 y 或 None。"""
    for scr in range(screens):
        rows = H.locate()
        for nm, cy, prev in rows:
            if C.matches(nm, name):
                return cy
        B.activate()
        time.sleep(0.3)
        u.SetCursorPos(600, 700)
        C.wheel(4)
        time.sleep(0.8)
    return None


def grab(name):
    top()
    y = find(name)
    if y is None:
        return 'not_found'
    B.click(600, y, 1.2)
    time.sleep(1.0)
    got = C.header()
    if not C.matches(got, name):
        return f'mismatch:{got}'
    if C.modal_open():
        C.close_modal()
    agreed = A.agree_pending()
    ok, info = A.save_resume(name)
    return f'agree={agreed} resume={ok} {info}'


if __name__ == '__main__':
    for n in sys.argv[1:]:
        print(n, '->', grab(n), flush=True)
        time.sleep(1.0)
