# -*- coding: utf-8 -*-
"""换电脑后先跑这个。它会探测并写回 config.json。

用法：
    python setup_check.py

检查项：
  1. Chrome 里有没有开着 BOSS直聘（找不到窗口就去打开，别用无痕）
  2. 屏幕分辨率（后面所有坐标都是按这个尺度的绝对坐标）
  3. Chrome 默认下载目录（简历 PDF 会落在这里）
  4. 依赖库是否装齐
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config


def main():
    print('=' * 60)
    print('BOSS 招聘自动化 · 环境检查')
    print('=' * 60)

    ok = True

    # 1. 依赖
    missing = []
    for mod in ('uiautomation', 'PIL', 'pymupdf'):
        try:
            __import__(mod)
        except ImportError:
            missing.append(mod)
    if missing:
        ok = False
        print('[X] 缺依赖:', ', '.join(missing))
        print('    装一下: pip install uiautomation pillow pymupdf')
    else:
        print('[OK] 依赖齐全 (uiautomation / pillow / pymupdf)')

    if sys.platform != 'win32':
        print()
        print('[!] 当前不是 Windows。uiautomation 只能在 Windows 上用（它读的是')
        print('    Windows UI Automation 的控件树）。macOS 需要改用 pyobjc +')
        print('    Accessibility API，scripts/ 里的代码不能直接跑，')
        print('    详见 README.md 的「macOS 怎么办」一节。')
        return

    # 2. 窗口
    h = config.detect_hwnd()
    if h:
        print(f'[OK] 找到 BOSS直聘 窗口, hwnd = {h}')
    else:
        ok = False
        print('[X] 没找到标题含「BOSS直聘」的窗口')
        print('    先在 Chrome 里打开并登录 BOSS直聘，让它保持在前台再跑一次')

    # 3. 屏幕
    w, hh = config.detect_screen()
    print(f'[OK] 屏幕分辨率 {w}x{hh}')
    if (w, hh) != (1920, 1080):
        print('    [!] 脚本里的坐标是按 1920x1080 + Chrome 最大化实测的。')
        print('        非这个分辨率时，坐标要重新标定（见 references/平台机制与坐标.md）')
        print('        最省事的办法：把系统缩放设成 100%，浏览器最大化。')

    # 4. 下载目录
    d = config.detect_download_dir()
    if d:
        print(f'[OK] Chrome 下载目录: {d}')
        print('     简历 PDF 会先落在这里，再被搬到 候选人/<日期>/<姓名>/')
    else:
        ok = False
        print('[X] 读不到 Chrome 下载目录，简历下载后无法自动归位')
        print('    在 Chrome 设置里把「下载内容」的保存位置改成一个固定目录')

    cfg = config.refresh()
    print()
    print('已写入 config.json:')
    for k, v in cfg.items():
        print(f'  {k}: {v}')
    print()
    print('结论:', '可以开始用了' if ok else '上面标 [X] 的先解决')


if __name__ == '__main__':
    main()
