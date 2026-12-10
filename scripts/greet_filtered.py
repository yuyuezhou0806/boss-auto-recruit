# -*- coding: utf-8 -*-
"""推荐牛人页「先筛选再打招呼」。

这是一份**示例实现**，里面的关键词按「工业品贸易公司的大客户经理」写的，
换行业、换岗位必须改 IND / FUNC / BAD / JOBS 这几组词，否则筛出来的
是别人的岗位画像，不是你的。

示例口径（客户维护型销售）：
  学历：大专及以上（见 EDU_OK）
  行业分：同类物料 / 同圈行业关键词，见 IND
  职能分：客户维护、业务跟单、对账回款、商务、销售工程师、客户经理，见 FUNC
  一票否决：纯采购（且无销售字样）、人事、纯技术/设计岗、期望岗位明显无关，见 BAD
  年龄：默认不筛（见 AGE_MIN / AGE_MAX 的说明）

用法: python greet_filtered.py [本轮最多打几个] [扫描轮数]
产出: _screens/greet_log.json
"""
import ctypes
import json
import os
import re
import sys
import time

import uiautomation as auto

import boss_shot

u = ctypes.windll.user32
HWND = boss_shot.HWND      # 由 boss_shot/config 统一探测，找不到窗口会在导入时报错

# 列表可视区（物理像素）。上边界避开顶部筛选条，下边界避开窗口底部
TOP_MIN = 200
TOP_MAX = 1026

# ---------- 以下关键词全部是示例，按自己的行业和岗位改 ----------
# 同圈行业关键词：出现在简历卡片上就加分。宁可宽一点，漏词比多词更贵。
IND = ('半导体', '芯片', '元器件', '电子', '工控', '电源', '连接器', 'PCB', 'PCBA',
       'EMS', 'SMT', '集成电路', 'IC', '被动件', '代理', '分销', '继电器', 'MOS',
       'MCU', '功率器件', '模组', '传感器', '线束', '液晶')
# 职能关键词：能证明他站过客户那边、碰过订单对账回款的词
FUNC = ('客户维护', '客户经理', '销售工程师', '销售经理', '大客户', '商务', '跟单',
        '订单', '对账', '回款', '客户开发', '渠道', 'KA')
# 一票否决词：出现且没有任何 FUNC 词时直接跳过
BAD = ('采购经理', '采购专员', '采购主管', '招聘专员', '人事', '行政', '幼师',
       '教师', '设计', '美工')
EDU_OK = ('本科', '大专', '硕士')

# 年龄：默认不筛。
# 年龄与岗位能力无关，按年龄筛在多地区属就业歧视，写进自动流程会被批量执行并留痕。
# 如果确有岗位相关的合法硬性要求（例如特种作业持证），请先与法务确认，
# 再把 AGE_MIN / AGE_MAX 填成数字；留 None 表示不按年龄过滤。
AGE_MIN = None
AGE_MAX = None


def walk(c, d=0):
    for ch in c.GetChildren():
        yield ch, d
        if d < 26:
            yield from walk(ch, d + 1)


def click_xy(x, y, gap=0.35):
    u.SetCursorPos(x, y)
    time.sleep(0.12)
    u.mouse_event(0x0002, 0, 0, 0, 0)
    u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(gap)


def cards():
    """当前视口的卡片：[(top, name, 解析结果, rect)]

    BOSS 的列表不是虚拟滚动，UIA 会把滚出屏幕的卡片也列出来（top 能到 2000+），
    不过滤的话脚本会对着看不见的卡片判断半天，点击坐标还落在列表外。"""
    out = []
    for ch, d in walk(auto.ControlFromHandle(HWND)):
        try:
            if ch.ControlTypeName != 'ListItemControl':
                continue
            r = ch.BoundingRectangle
            if r.width() < 900:
                continue
            if not (TOP_MIN <= r.top <= TOP_MAX):
                continue
            nm = (ch.Name or '').strip()
            if len(nm) < 40:
                continue
            out.append((r.top, nm, parse(nm), r))
        except Exception:
            continue
    out.sort(key=lambda x: x[0])
    return out


def card_buttons():
    """当前视口所有卡片按钮：[(top, rect, 文字)]

    文字有三种：打招呼 / 继续沟通 / 已打招呼。
    按钮文字是判断"这人打没打过"最可靠的依据——比姓名去重准，
    因为打完招呼页面会把按钮改成"继续沟通"，而姓名可能重名或解析错。"""
    out = []
    for ch, d in walk(auto.ControlFromHandle(HWND)):
        try:
            if ch.ControlTypeName != 'ButtonControl':
                continue
            nm = (ch.Name or '').strip()
            if nm not in ('打招呼', '继续沟通', '已打招呼'):
                continue
            r = ch.BoundingRectangle
            if r.width() < 30:
                continue
            if not (TOP_MIN <= r.top <= TOP_MAX):
                continue
            out.append((r.top, r, nm))
        except Exception:
            continue
    out.sort(key=lambda x: x[0])
    return out


def parse(nm):
    d = {'raw': nm}
    m = re.match(r'^(面议|\d+-\d+K|\d+K)', nm)
    d['salary'] = m.group(1) if m else ''
    m2 = re.search(r'(\d{2})岁', nm)
    d['age'] = int(m2.group(1)) if m2 else 0
    d['name'] = nm[len(d['salary']):m2.start()].strip() if m2 else ''
    for k in ('刚刚活跃', '今日活跃', '3日内活跃', '本周活跃', '本月活跃'):
        d['name'] = d['name'].replace(k, '').strip()
    # 热搜推荐位、聚合条不是真人卡片
    d['valid'] = not any(k in d['name'] for k in ('热搜', '推荐查看', '加载更多', '查看更多'))
    d['edu'] = next((k for k in ('硕士', '本科', '大专', '高中', '中专') if k in nm), '')

    body = nm
    d['ind'] = [k for k in IND if k in body]
    d['fun'] = [k for k in FUNC if k in body]
    d['bad'] = [k for k in BAD if k in body]
    return d


def verdict(d):
    """返回 (是否通过, 原因)

    这里只是「列表卡片层的粗筛」，不是正式的门槛判断和打分。
    粗筛目的是少点开明显不对的人，通过之后仍要按规矩逐项判。
    行业词只作为加分记录、不作为淘汰依据——否则会漏掉「职能完全对口、
    行业略有差异」的人，这类人恰恰是最值得聊的。
    """
    if not d.get('valid', True):
        return False, '非候选人条目'
    if AGE_MIN is not None or AGE_MAX is not None:
        if not d['age']:
            return False, '年龄无法识别'
        lo = AGE_MIN if AGE_MIN is not None else 0
        hi = AGE_MAX if AGE_MAX is not None else 200
        if not (lo <= d['age'] <= hi):
            return False, '年龄%d' % d['age']
    if d['edu'] not in EDU_OK:
        return False, '学历%s' % (d['edu'] or '?')

    # 一票否决：纯采购/人事/技术岗，且正文没有销售职能词
    if d['bad'] and not d['fun']:
        return False, '职能:%s' % ','.join(d['bad'][:2])
    # 必须有 B 端销售/商务职能
    if not d['fun']:
        return False, '无销售/商务关键词'
    # 期望岗位是"销售助理"这类辅助岗，通常扛不了大客户，跳过
    if '销售助理' in d['raw'] and not any(k in d['raw'] for k in ('客户经理', '销售经理', '大客户')):
        return False, '期望辅助岗'

    tag = '行业%d+职能%d' % (len(d['ind']), len(d['fun'])) if d['ind'] else '无行业(职能%d)' % len(d['fun'])
    return True, tag


def close_tip():
    """关掉「已向牛人发送招呼」浮层。多路兜底：按钮名匹配 → 回车 → Esc。"""
    root = auto.ControlFromHandle(HWND)
    # 1) 找"知道了/确定/我知道了"
    for ch, dd in walk(root):
        try:
            if ch.ControlTypeName not in ('ButtonControl', 'TextControl'):
                continue
            nm = (ch.Name or '').strip()
            if nm in ('知道了', '确定', '我知道了'):
                r = ch.BoundingRectangle
                if r.width() > 10:
                    click_xy((r.left + r.right) // 2, (r.top + r.bottom) // 2, 0.6)
                    return True
        except Exception:
            continue
    # 2) 回车
    try:
        auto.SendKeys('{Enter}', waitTime=0.1)
        time.sleep(0.4)
    except Exception:
        pass
    # 3) Esc
    try:
        auto.SendKeys('{Esc}', waitTime=0.1)
        time.sleep(0.4)
    except Exception:
        pass
    return False


def tip_visible():
    for ch, dd in walk(auto.ControlFromHandle(HWND)):
        try:
            nm = (ch.Name or '').strip()
            if '已向牛人发送招呼' in nm or '已发送招呼' in nm:
                return True
        except Exception:
            continue
    return False


def load_log():
    p = '_screens/greet_log.json'
    if os.path.exists(p):
        try:
            return json.load(open(p, encoding='utf-8'))
        except Exception:
            return []
    return []


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    rounds = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    target = int(sys.argv[3]) if len(sys.argv) > 3 else 200

    os.makedirs('_screens', exist_ok=True)   # 新机器上这个目录不存在，不加会在第一次落盘时崩

    boss_shot.activate(HWND)
    time.sleep(0.8)
    log = load_log()

    # 历史记录只用于统计，不参与"打不打"的决策。
    # 决策一律看按钮文字：已沟通的人按钮是"继续沟通"，天然被挡住；
    # 上次没打成功的（比如弹窗没关住）按钮还是"打招呼"，这次能补上。
    greeted_names = set(x.get('name', '') for x in log)
    total = sum(1 for x in log if x.get('mode', 'greeted') == 'greeted')

    greeted = 0          # 本轮打了几个
    done_names = set()   # 本轮打过的，防同屏重复点击
    idle = 0             # 连续没进展的轮数
    last_sig = None

    def save():
        json.dump(log, open('_screens/greet_log.json', 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)

    def scroll():
        u.SetCursorPos(1000, 700)
        time.sleep(0.15)
        for _ in range(4):
            u.mouse_event(0x0800, 0, 0, ctypes.c_int(-120).value & 0xFFFFFFFF, 0)
            time.sleep(0.20)
        time.sleep(1.2)

    for rd in range(rounds):
        if greeted >= limit or total >= target:
            break

        cs = cards()
        bs = card_buttons()
        if not cs:
            scroll()
            continue

        sig = tuple(t for t, _, _, _ in cs)
        acted = False

        for top, nm, d, rr in cs:
            if d['name'] in done_names:
                continue

            btn = None
            btxt = ''
            for bt, br, tx in bs:
                if abs(br.top - rr.top) < 90:
                    btn, btxt = br, tx
                    break

            # 已在这个职位下沟通过的，直接跳过，顺手记一笔
            if btxt in ('继续沟通', '已打招呼'):
                if d['name'] and d['name'] not in greeted_names:
                    greeted_names.add(d['name'])
                    log.append({'name': d['name'], 'mode': 'already',
                                'at': time.strftime('%Y-%m-%d %H:%M:%S')})
                    save()
                continue

            ok, why = verdict(d)
            if not ok:
                print('  skip  %-8s %2d %-4s %-7s %s' % (
                    d['name'][:8], d['age'], d['edu'], d['salary'], why))
                continue
            if btn is None:
                # 卡片在视口里但读不到按钮，通常是已沟通过或按钮被浮层挡住
                print('  --    %-8s %2d %-4s %-7s 无打招呼按钮' % (
                    d['name'][:8], d['age'], d['edu'], d['salary']))
                continue

            click_xy((btn.left + btn.right) // 2, (btn.top + btn.bottom) // 2, 1.8)
            closed = close_tip()
            time.sleep(0.8)
            greeted += 1
            total += 1
            done_names.add(d['name'])
            greeted_names.add(d['name'])
            log.append({'name': d['name'], 'mode': 'greeted',
                        'age': d['age'], 'edu': d['edu'],
                        'salary': d['salary'], 'why': why,
                        'ind': d['ind'][:5], 'fun': d['fun'][:5],
                        'at': time.strftime('%Y-%m-%d %H:%M:%S')})
            save()
            print('  >>> 已打招呼 本轮%d/%d 累计%d/%d  %s  tip=%s' % (
                greeted, limit, total, target, d['name'], closed))
            acted = True
            break   # 每次只打一个，然后重新取列表

        if not acted:
            # 本屏没有可打的人了，往下滚一屏
            idle = idle + 1 if sig == last_sig else 0
            last_sig = sig
            if idle >= 3:
                print('连续 3 轮无新增卡片，列表到底了')
                break
            scroll()

    print('本轮打招呼 %d 个，累计 %d 条记录' % (greeted, len(log)))


if __name__ == '__main__':
    main()
