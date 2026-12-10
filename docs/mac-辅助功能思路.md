# Mac 上操作 BOSS 的参考思路（未实测）

> **本文不是可直接跑的成品脚本。** 片段在撰写时未经任何一台 Mac 实机验证，必须先在你自己电脑上逐条试通，再用于实际招聘。
> 只给思路，给的是系统级真实点击，**禁止**改用 Playwright、Puppeteer、CDP 或页面里的 JS 点击去操作 BOSS。
> 本仓库只讲「手怎么动」。判断标准、话术、频率红线不在本仓库范围内，请与你自己的招聘 SOP 对齐（参考频率：相邻两次写操作间隔 20–60 秒，每平台每天主动打招呼不超过 30 人）。

---

## 适用与不适用

- 适用：在 Mac 上用真实鼠标点 BOSS 招聘端（UIA 脚本在这里跑不了）。
- 不适用：`scripts/` 根目录里那些 Windows 脚本；也不要把 Windows 的 1920×1080 坐标拿来用。
- 51job 的页面读取仍走 `playwright-51job` 连通器。但「不合适」的原因弹窗仍需系统级真实点击，可以复用下面的点击函数，不要用连通器的普通 click 去点这一下。

---

## 授权

1. 「系统设置 → 隐私与安全性 → 辅助功能」：勾选实际执行的程序（Terminal、iTerm 或 WorkBuddy）。
2. 若要截图或识屏：同一页的「屏幕录制」也要勾上同一个程序。
3. 首次运行的系统弹窗必须人点。没授权时，下面的点击往往会静默失败。

依赖：

```bash
# 在仓库根目录执行
pip3 install -r requirements-mac.txt
# 可选：brew install cliclick
```

---

## 先处理 Retina：像素 ÷ scale = 点击用的点

截图、很多录屏工具给出的是像素；`CGEvent`、`cliclick`、AX 的坐标是点（point）。不除以 backing scale（常见为 2）就会点偏。

```python
# 未实测。用来取得主屏的 backing scale。
import Quartz

def backing_scale():
    did = Quartz.CGMainDisplayID()
    mode = Quartz.CGDisplayCopyDisplayMode(did)
    px = Quartz.CGDisplayModeGetPixelWidth(mode)
    pts = Quartz.CGDisplayModeGetWidth(mode)
    Quartz.CGDisplayModeRelease(mode)
    return (px / float(pts)) if pts else 1.0

def pixels_to_points(x_px, y_px, scale=None):
    s = scale or backing_scale()
    return x_px / s, y_px / s
```

换显示器或改缩放后重新取一次 scale，并重标坐标。建议在本机记一份「分辨率 / scale / 可行坐标」的小抄，换设备后重标。

---

## 系统级点击（CGEvent）

坐标必须是**点**，不是截图像素。

```python
# 未实测。在已授权辅助功能的前提下，向主屏发送一次左键单击。
import time
import Quartz

def click_point(x, y, delay=0.05):
    pos = (float(x), float(y))
    down = Quartz.CGEventCreateMouseEvent(
        None, Quartz.kCGEventLeftMouseDown, pos, Quartz.kCGMouseButtonLeft)
    up = Quartz.CGEventCreateMouseEvent(
        None, Quartz.kCGEventLeftMouseUp, pos, Quartz.kCGMouseButtonLeft)
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, down)
    time.sleep(delay)
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, up)

# 若截图上读到的是像素 (px, py)：
# x, y = pixels_to_points(px, py)
# click_point(x, y)
```

也可用 `cliclick`（同样按点计，不要把像素值直接塞进去）：

```bash
cliclick c:100,200
```

两次写操作之间仍要间隔 20–60 秒，不要把点击写成连发。

---

## 用 AX 找控件再点（现读现点）

不要用「固定起点 + 行高」推位置。每次动作前先在辅助功能树里找到目标，读它的位置和尺寸，再点中心。下面只演示「按 PID 拿到应用，往下走一层属性」，完整的树遍历要在本机对着 Chrome 的 BOSS 窗口自己摸，网页层级会很深。

```python
# 未实测。查找前请先确认 Chrome 已打开 BOSS 招聘端，且本进程已获辅助功能授权。
import Quartz
from ApplicationServices import (
    AXUIElementCreateApplication,
    AXUIElementCopyAttributeValue,
    kAXWindowsAttribute,
    kAXRoleAttribute,
    kAXTitleAttribute,
    kAXPositionAttribute,
    kAXSizeAttribute,
    kAXChildrenAttribute,
    kAXErrorSuccess,
)

def ax_value(elem, attr):
    err, val = AXUIElementCopyAttributeValue(elem, attr, None)
    if err != kAXErrorSuccess:
        return None
    return val

def iter_children(elem, depth=0, limit=25):
    if elem is None or depth > limit:
        return
    kids = ax_value(elem, kAXChildrenAttribute) or []
    for child in kids:
        yield child, depth
        yield from iter_children(child, depth + 1, limit)

# 使用前用本机方式拿到 Chrome 的 PID（例如通过 pgrep），不要写死别人机器上的数字。
# app = AXUIElementCreateApplication(pid)
# for win in (ax_value(app, kAXWindowsAttribute) or []):
#     title = ax_value(win, kAXTitleAttribute) or ''
#     ... 再按角色 / 标题查找目标，读 kAXPositionAttribute、kAXSizeAttribute，
#     取中点后调用 click_point(x, y)
```

AX 给出的位置一般已经是点，不要再除一次 scale；只有从截图量出来的像素才需要除。

---

## 建议的验证顺序（在同事的 Mac 上）

1. 确认辅助功能（及如需截图时的屏幕录制）已授权给正在跑的程序。
2. 打印 `backing_scale()`，看是不是 2（或其他值）。
3. 用 `click_point` 点一个无风险的位置（例如桌面空白或记事本），确认鼠标真的动了。
4. 打开最大化的 Chrome，进 BOSS，尝试用 AX 读到窗口标题和一两个按钮。
5. 把可行做法和失败现象记在本机小抄里，写明分辨率和 scale。
6. 再考虑用于读列表、打招呼、下载简历。遇到安全验证立刻停，交给同事。
