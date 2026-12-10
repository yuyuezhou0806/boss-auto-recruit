# -*- coding: utf-8 -*-
"""在 BOSS 沟通页打开指定姓名的会话。

教训：这个会话列表滚动后，UIA 返回的 BoundingRectangle 会从「绝对坐标」变成
「相对坐标」，两种状态下数值都能差出几百像素，靠坐标换算定位行必然失败。
所以不换算坐标——就按固定行距逐行点，点完读聊天标题，读到的名字就是这一行的人。
滚轮也一样不可信，改为「点一行→读一次标题」的线性扫描，靠名字判断进度。
"""
import ctypes
import time

import uiautomation as u

import boss_click as B

u32 = ctypes.windll.user32

# 列表列：x 固定取 600（会话行 444~797 的中段）
COL_X = 600
ROW_Y0 = 383          # 第一行中点（scroll=0 时实测）
ROW_STEP = 78
ROW_N = 8
LIST_TOP = 330
LIST_BOT = 1012


def header():
    """当前聊天标题栏里的人名。

    名字会被拆成多个 TextControl（「钟」+「婧」+「昱」），必须按 x 拼回去；
    而且刚点完会话时可能只渲染出第一个片段，所以重试几次取最长的那个，
    否则会得到「钟」这种半个名字，去重和校验全部失效。
    """
    best = None
    for _ in range(4):
        got = _header_once()
        if got and (best is None or len(got) > len(best)):
            best = got
        if best and len(best) >= 2:
            # 2 个字以上且下一次读到的一样长，就认为渲染完了
            if len(best) >= 2 and len(got or '') == len(best):
                break
        time.sleep(0.22)
    return best


def _header_once():
    w = u.ControlFromHandle(B.HWND)
    cand = []
    def walk(n, d=0):
        if d > 28:   # 名字片段嵌得很深，卡 20 层只能拿到第一个字
            
            return
        try:
            r = n.BoundingRectangle
            ct = n.ControlTypeName
            nm = n.Name
        except Exception:
            return
        # 名字固定在 x≈834、y≈250。左边必须卡到 805 以上：会话列表右边缘在 797，
        # 卡片预览文字会延伸到 ~790，框太宽就会读到「您好，可以看看我的简历」这种消息文本。
        # 右边卡 900：902 起是「刚刚活跃/40岁」标签列。也别对长度设下限，「王俊」只有两个字。
        if ct == 'TextControl' and nm and nm.strip() and 805 < r.left < 900 and 244 < r.top < 258:
            cand.append((int(r.left), int(r.top), nm.strip()))
        try:
            kids = n.GetChildren()
        except Exception:
            return
        for c in kids:
            walk(c, d + 1)
    walk(w)
    if not cand:
        return None
    cand.sort()
    parts = [t for _, _, t in cand]
    return ''.join(parts).strip() or None


def wheel(n):
    """n>0 向下滚，n<0 向上滚。

    注意：滚轮 delta 必须按**有符号 c_int** 传。之前写成
    ctypes.c_uint(step & 0xFFFFFFFF).value（转成 4294967176 这种大正数）时，
    向下滚正常、向上滚完全不生效——排查了很久才发现，表现是「明明发了滚轮事件，
    列表纹丝不动」，会让人误以为是找不到元素。
    """
    val = ctypes.c_int(120 if n > 0 else -120)
    for _ in range(abs(n)):
        u32.mouse_event(0x0800, 0, 0, val, 0)
        time.sleep(0.14)
    time.sleep(0.7)


def row_y(i):
    return ROW_Y0 + ROW_STEP * i


def close_modal():
    """关简历预览弹窗。弹窗右上角有圆形 X（屏幕 1368,146），先点它；
    点不到就点弹窗外遮罩。别用 Esc——实测按十次也不关，
    而弹窗盖住整个页面时所有点击都会落在弹窗上，表现为「点了没反应」，
    特别容易被误判成坐标错了。"""
    B.activate()
    time.sleep(0.3)
    B.click(1368, 146, 1.0)
    time.sleep(0.7)
    if modal_open():
        B.click(1450, 520, 1.0)
        time.sleep(0.8)


def modal_open():
    """弹窗是否还开着。不同人的简历标题不一样（有人叫「个人简历」，有人直接是姓名），
    所以不能认标题文字。改判：弹窗容器在 (600,600) 处是一个覆盖整页的 GroupControl，
    且名字是一大段简历正文（>25 字）。"""
    c = u.ControlFromPoint(600, 600)
    try:
        nm = c.Name or ''
        return c.ControlTypeName == 'GroupControl' and len(nm) > 25
    except Exception:
        return False


def matches(nm, target):
    """标题栏读到的字符串可能带着消息预览尾巴（'张伟您好，可以看看我的简历'），
    所以一律用前缀匹配判断，别用相等。"""
    if not nm:
        return False
    return nm == target or nm.startswith(target)


def open_by_name(target, max_screens=10, seen=None):
    """逐行点击直到标题 == target。返回 True/False。
    seen 传入 set 可跨调用复用，避免重复扫描同一批行。"""
    seen = seen if seen is not None else set()
    for scr in range(max_screens):
        for i in range(ROW_N):
            y = row_y(i)
            if y > LIST_BOT:
                break
            if not B.click(COL_X, y, 1.0):
                continue
            time.sleep(0.55)
            nm = header()
            if matches(nm, target):
                return True
            if nm:
                seen.add(nm)
        # 这一屏扫完了，往下推一屏（多滚一点，覆盖重叠）
        B.activate()
        u.SetCursorPos(COL_X, 700)
        wheel(5)
    return False


if __name__ == '__main__':
    import sys
    t = sys.argv[1]
    print('header now:', header())
    ok = open_by_name(t)
    print('open', t, ok, '->', header())
