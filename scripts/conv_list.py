# -*- coding: utf-8 -*-
"""读取 BOSS 沟通页左侧会话列表，解析 未读数 / 时间 / 姓名 / 职位 / 预览。
列表是普通滚动容器，需要滚动多次才能拿全。"""
import re, time, json
import uiautomation as u
import boss_click as B

HWND = B.HWND
LIST_X0, LIST_X1 = 250, 470
LIST_Y0, LIST_Y1 = 390, 1032
ITEM_H = 78

# 会话列表里的职位名。**按自己在招的岗位改这里**，长名放前面（先匹配先赢）。
# 名字要和平台上的职位名对得上，否则解析出来的 job 是空串，
# 后面按岗位分组统计就全乱了。
JOBS = ('大客户经理（存量客户维护）', '大客户经理', '销售经理', '采购经理',
        '招聘专员', '销售工程师', '客户经理')

def rows():
    w = u.ControlFromHandle(HWND)
    out = []
    seen = set()
    def walk(n, d=0):
        if d > 22: return
        try:
            r = n.BoundingRectangle; nm = n.Name; ct = n.ControlTypeName
        except Exception: return
        if ct == 'ListItemControl' and nm and LIST_X0 < r.left < LIST_X1 and LIST_Y0 - 5 < r.top < LIST_Y1:
            k = int(r.top)
            if k not in seen:
                seen.add(k)
                out.append((k, nm))
        for c in n.GetChildren():
            walk(c, d + 1)
    walk(w)
    out.sort()
    return out

TIME = re.compile(r'^(\d*?)(\d{1,2}:\d{2})(.+)$')

def parse(nm):
    m = TIME.match(nm)
    if not m:
        return None
    unread = int(m.group(1)) if m.group(1) else 0
    t = m.group(2)
    rest = m.group(3)
    name, job, prev = None, '', rest
    for j in JOBS:
        i = rest.find(j)
        if i > 0:
            name = rest[:i]; job = j; prev = rest[i + len(j):]
            break
    if not name:
        name, prev = rest[:3], rest[3:]
    return {'unread': unread, 'time': t, 'name': name, 'job': job, 'preview': prev}

def dump(scrolls=3):
    all_rows = {}
    for i in range(scrolls + 1):
        for top, nm in rows():
            p = parse(nm)
            if p: all_rows[(p['time'], p['name'])] = p
        if i < scrolls:
            B.activate()
            u.SetCursorPos(360, 700)
            u.mouse_event(0x0800, 0, 0, -3 * 120, 0)   # wheel up? no: negative = down
            time.sleep(0.7)
    return list(all_rows.values())

if __name__ == '__main__':
    d = dump(0)
    for x in d:
        print(f"{x['time']}  unread={x['unread']}  {x['name']}  [{x['job']}]  | {x['preview'][:50]}")
