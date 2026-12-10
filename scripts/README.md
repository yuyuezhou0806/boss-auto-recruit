# scripts/ 说明

这里的 Python 文件是 BOSS 招聘端的 **Windows UI Automation** 参考实现。

## 运行前提

- **只支持 Windows。** 依赖 `uiautomation` 和 Win32 API，macOS / Linux 跑不了，也不要改装后硬跑。Mac 看 `../docs/mac-辅助功能思路.md`。
- 所有命令都在**本目录下**执行，脚本之间有同目录 import，换目录会导入失败。
- 第一次跑先 `python setup_check.py`，生成 `config.json`。

## 建议的验证顺序

别一上来就跑批量脚本。按这个顺序逐个确认，出问题好定位：

1. `python setup_check.py` —— 四项全打勾，`config.json` 生成
2. `python boss_shot.py` —— 能截到 BOSS 页面（不是别的窗口）
3. `python conv_list.py` —— 能读出会话列表，姓名 / 职位 / 时间解析正确
4. `python chat_nav.py 张三` —— 能打开指定人的会话，读到的标题就是这个人
5. `python grab_one.py 张三` —— 单人完整走通「同意附件 → 下载 → 归位」
6. `python harvest.py` —— 再跑批量，先看它的 dry 参数
7. `python greet_filtered.py 3` —— 小批量打招呼，先打 3 个看效果

前 5 步不通，不要跑 6、7。批量脚本点错的代价比慢一点大得多。

## 改哪里

| 想改什么 | 改哪个文件 |
|---|---|
| 筛选关键词（行业 / 职能 / 否决） | `greet_filtered.py` 顶部 `IND` / `FUNC` / `BAD` / `EDU_OK` |
| 年龄过滤（默认关闭，不建议打开） | `greet_filtered.py` 的 `AGE_MIN` / `AGE_MAX` |
| 会话列表里的职位名 | `conv_list.py` 的 `JOBS` |
| 目标分组名 | `group_add.py` 的 `GROUP`，或环境变量 `BOSS_GROUP` |
| 候选人档案目录 | `config.json` 的 `candidates_dir`，或环境变量 `BOSS_CANDIDATES` |
| 卡片可视区上下界 | `greet_filtered.py` 的 `TOP_MIN` / `TOP_MAX` |

## 注意事项

1. 坐标和点击位置按 **1920×1080、缩放 100%、浏览器最大化** 标定。换尺度不要直接套数字，改成现读控件再点。
2. 换电脑必须重跑 `setup_check.py`。**不要沿用仓库里或别人机器上的句柄、路径。**
3. 读不到 `config.json` 时脚本会直接抛错，这是设计如此——宁可报错，也不要点到错误的窗口。
4. `boss_shot.py` 会调用同目录下的 `pc.py` 截图，那个文件**不在仓库里**。缺它时截图会失败，可自行替换为系统截图。
5. 脚本不替你登录，不绕过安全验证。遇到验证页立刻停。
6. 部分示例参数（例如一轮招呼 50 人）大于实践建议上限。频率红线以 README 为准。
7. 即使在 Windows 上，也**不要**改用 Playwright / Puppeteer / CDP / JS 注入去点 BOSS。
8. 改了判断逻辑，记得回来改这页表格。
