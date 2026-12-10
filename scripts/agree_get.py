# -*- coding: utf-8 -*-
"""在 BOSS 沟通页一次性处理一批人：点同意接收附件简历 → 下载 → 归位到候选人文件夹。

几个必须记住的坑（都是踩出来的）：
1. 点「点击预览附件简历」不会跳安全验证，可以放心用；反而是点顶部「附件简历」按钮会跳验证页。
2. 简历弹窗必须「点弹窗外空白处」关闭，Esc 无效。弹窗开着时所有点击都被它吃掉，
   看起来像坐标错了，其实是遮罩挡住了。
3. 下载走 Chrome Preferences 里的默认目录（由 setup_check / config.json 读取），文件名带职位前缀，要重命名。
4. 每行高 78px，第一行中点 y=383；姓名在标题栏 x≈834, y≈250。
"""
import ctypes
import os
import shutil
import sys
import time

import uiautomation as u

import boss_click as B
import chat_nav as C

try:
    import config as _cfg
    DL_DIR = _cfg.download_dir()
    ROOT = _cfg.candidates_dir()
except Exception:
    _cfg = None
    raise RuntimeError('读不到 config.py / config.json，请先在本机跑 python setup_check.py，不要写死下载目录')
DL_ICON = (1261, 146)      # 简历弹窗顶部「下载」图标
CLOSE_ICON = (1368, 146)   # 简历弹窗右上圆形 X
u32 = ctypes.windll.user32


def texts(left_min, left_max, top_min, top_max, types=('TextControl',)):
    w = u.ControlFromHandle(B.HWND)
    out = []
    def walk(n, d=0):
        if d > 24:
            return
        try:
            r = n.BoundingRectangle
            ct = n.ControlTypeName
            nm = n.Name
        except Exception:
            return
        if ct in types and nm and nm.strip():
            if left_min < r.left < left_max and top_min < r.top < top_max:
                out.append((int(r.top), int(r.left), nm.strip()))
        for c in n.GetChildren():
            walk(c, d + 1)
    walk(w)
    out.sort()
    return out


def find_all(word, top_min=400, top_max=1010):
    return [x for x in texts(560, 1900, top_min, top_max) if x[2] == word]


def click_text(item, gap=1.4):
    """texts() 返回 (top, left, 文字)，只有 left 没有 right，
    链接宽度约 100px，所以往右推 50 落到中点，推 20 容易落在文字左侧空白。"""
    ty, tx, _ = item
    return B.click(tx + 50, ty + 8, gap)


def agree_pending():
    """点「同意」。优先点消息卡片里的（结构稳定），卡片里没有就点底部浮条。"""
    got = find_all('同意')
    if not got:
        return False
    click_text(got[0], 2.0)
    time.sleep(1.6)
    return '点击预览附件简历' in ' '.join(x[2] for x in texts(560, 1900, 600, 1010))


def find_toolbar_icons():
    """在弹窗顶部条里找图标按钮：暗色像素聚类成 3 组，最右边那个是下载。"""
    from PIL import ImageGrab
    box = (1080, 125, 1360, 180)
    im = ImageGrab.grab(bbox=box).convert('L')
    px = im.load()
    w, h = im.size
    cols = []
    for x in range(w):
        c = sum(1 for y in range(h) if px[x, y] < 150)
        cols.append(c)
    groups = []
    s = None
    for x, c in enumerate(cols):
        if c >= 2 and s is None:
            s = x
        elif c < 2 and s is not None:
            if x - s >= 4:
                groups.append((s, x))
            s = None
    if s is not None and w - s >= 4:
        groups.append((s, w))
    return [(box[0] + (a + b) // 2, box[1] + h // 2) for a, b in groups]


def latest_download(since):
    if not os.path.isdir(DL_DIR):
        return None
    cand = []
    for f in os.listdir(DL_DIR):
        p = os.path.join(DL_DIR, f)
        try:
            m = os.path.getmtime(p)
        except OSError:
            continue
        if m >= since and os.path.isfile(p):
            cand.append((m, p))
    cand.sort()
    return cand[-1][1] if cand else None


def save_resume(name):
    """打开预览 → 下载 → 关弹窗 → 归位。返回 (ok, msg)。"""
    preview = [x for x in texts(560, 1900, 600, 1010) if '预览附件简历' in x[2]]
    if not preview:
        return False, 'no_preview_link'
    t0 = time.time()
    click_text(preview[0], 2.0)
    time.sleep(2.2)
    # 弹窗顶部三个图标的下载键固定在 (1261,146)。别用「取最右边那个」——
    # 最右边是关闭 X，点下去弹窗直接关掉，白跑一趟。
    B.click(DL_ICON[0], DL_ICON[1], 1.4)
    time.sleep(3.2)
    C.close_modal()
    src = latest_download(t0 - 5)
    if not src:
        return False, 'no_file'
    d = os.path.join(ROOT, time.strftime('%Y-%m-%d'), name)   # 按处理日期归档，别写死日期
    os.makedirs(d, exist_ok=True)
    ext = os.path.splitext(src)[1] or '.pdf'
    dst = os.path.join(d, f'{name}-简历{ext}')
    shutil.move(src, dst)
    return True, dst


def process(targets, log_path=None):
    """按列表顺序走一遍，遇到 targets 里的人就处理。返回处理结果。"""
    res = {}
    C.B.activate()
    time.sleep(0.4)
    # 回到列表顶部
    u.SetCursorPos(600, 700)
    C.wheel(-30)
    time.sleep(0.6)
    for scr in range(9):
        print(f'-- screen {scr} --', flush=True)
        for i in range(C.ROW_N):
            y = C.row_y(i)
            if y > C.LIST_BOT:
                break
            if not B.click(600, y, 1.0):
                continue
            time.sleep(0.6)
            nm = C.header()
            hit = next((t for t in targets if C.matches(nm, t)), None)
            if not hit or hit in res:
                continue
            nm = hit
            print(f'  [{nm}] 命中 -> {C.header()}', flush=True)
            if C.modal_open():
                C.close_modal()
            ok_agree = agree_pending()
            print(f'    同意: {ok_agree}', flush=True)
            ok, info = save_resume(nm)
            print(f'    简历: {ok} {info}', flush=True)
            res[nm] = {'agree': ok_agree, 'resume': ok, 'info': info}
            if len(res) == len(targets):
                return res
        C.B.activate()
        u.SetCursorPos(600, 700)
        C.wheel(5)
        time.sleep(0.5)
    return res


if __name__ == '__main__':
    names = sys.argv[1:]
    out = process(names)
    print('RESULT', out)
