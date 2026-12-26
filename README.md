# SCANMINES 2.0 · 扫雷探测仪

三种实现，一套可验证的游戏规则。**Web 旗舰版**、**Python + Pygame** 与 **C++17 + Qt6** 共同接入可复现引擎、确定性提示和完整撤销，并用同一套契约测试保持一致。

![Scanmines Web 桌面版](docs/screenshots/web-desktop.png)

## ✨ 2.0 革新

### 统一、可验证的引擎

- **可复现种子**：相同规格、种子、首击与操作序列会生成同一雷区；随机源状态也随撤销恢复。
- **确定性提示**：只根据已翻开数字与旗标推导，先找安全翻格，再找确定雷，绝不猜测、不偷看真实雷区，也不改变步数、计时或撤销栈。
- **多步撤销**：翻开、插旗、连开都可逐步回退；结算后也能撤销并继续，首次翻开撤销后重按同一点击仍得到同一盘。
- **一致的布雷修复**：`setMines` 会过滤越界坐标、去重并同步实际雷数；极端小棋盘在首击安全区确定后也会与实际雷数对齐，胜负判定始终成立。
- **计时统一**：首次成功翻开即开始计时，包括通过 `setMines` 设置的测试/自定义棋盘。

完整 API 和行为见 [引擎契约](docs/ENGINE_CONTRACT.md)。跨语言测试会用相同操作序列逐项比对三端的棋盘、计数、提示、撤销和胜负状态。

### Web 旗舰体验

- 全新深色“雷区探测仪”界面，含完整浅色主题、响应式手机布局和动态扫描进度雷达。
- 初级 / 中级 / 高级、**自定义**（5–24 行、5–30 列、带上下限校验）和**每日挑战**（本地日期种子，12×12 / 24 雷）。
- 每模式持久化统计：完成局数、胜场、胜率、当前/最佳连胜、最佳用时；结算后撤销会同步回退记录。
- 鼠标、触屏长按插旗、键盘棋盘导航、提示高亮、撤销、新局与保留种子的“重开本局”。
- 原生对话框、清晰焦点样式、`aria-live` 状态、减少动态效果偏好、Web Audio 合成音效与本地主题记忆。
- 纯 HTML/CSS/JS，零构建、零外部请求；双击 [scanmines.html](scanmines.html) 即可离线游玩。

### Pygame 与 Qt6

- **Pygame**：可缩放的自绘探测台，深浅一致的深色主题、矢量数字与图标、HUD、难度切换、提示/撤销/新局、完整快捷键和中文字体回退。
- **Qt6 Widgets**：用 `QWidget + QPainter` 重写为自绘棋盘，让 30 列高级盘也能完整显示；支持鼠标、键盘选格、提示、撤销、同种子重开、分难度最佳时间（QSettings）和内联胜负反馈。

<table>
  <tr>
    <td align="center"><img src="docs/screenshots/web-mobile.png" alt="Web 手机版" width="220"><br>Web · 手机</td>
    <td align="center"><img src="docs/screenshots/pygame-desktop.png" alt="Pygame 版" width="420"><br>Pygame</td>
    <td align="center"><img src="docs/screenshots/qt-desktop.png" alt="Qt6 版" width="420"><br>Qt6</td>
  </tr>
</table>

## 🚀 快速开始

### 1. Web 版

直接双击 [scanmines.html](scanmines.html)，或把该目录用任意静态文件服务器打开。页面所需 CSS、JS 和图标都在本地，离线可用。

### 2. Python · Pygame 版

需要 Python 3.10+。逻辑核心与测试只需标准库；运行图形界面需要 pygame：

```powershell
python -m pip install -r requirements.txt
python scanmines.py
```

### 3. C++17 · Qt6 版

需要 CMake 3.16+、支持 C++17 的编译器以及 Qt6 Widgets。MSYS2 + MinGW 示例：

```powershell
cd cpp-minesweeper/qt-minesweeper
cmake -S . -B build -G "MinGW Makefiles" `
  -DCMAKE_PREFIX_PATH=C:/msys64/mingw64 -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel 4
ctest --test-dir build --output-on-failure
.\build\qt_minesweeper.exe
```

如果命令行提示找不到 Qt DLL，请把 `C:\msys64\mingw64\bin` 加入当前终端的 `PATH`。Linux 下可用系统 Qt6 开发包并按常规 CMake 流程构建。

## 🎮 玩法与操作

翻开所有安全格即获胜；数字表示周围 8 格的地雷数。第一次翻开及其周围 8 格都安全；第一次点击开始计时。翻开、插旗、连开均计一步，游戏结束后操作锁定。

- **翻开 / 连开**：左键或轻触未翻开的格子；点击已翻开的数字格，当周围旗数等于数字时翻开周围未插旗格。
- **插旗**：右键；触屏长按约 450ms。旗标保护该格，错误旗标可能影响提示和连开。
- **提示**：只给出当前可见信息能够证明的下一步；没有确定推导时会明确提示。
- **撤销**：回退上一步，可用于胜负结算后的继续挑战。

| 操作 | Web（棋盘拥有焦点） | Pygame | Qt6 |
|---|---|---|---|
| 选择/移动 | 方向键 | `Tab` 切换按钮 | 方向键 |
| 翻开/连开 | `Enter` / `Space` | 按钮上 `Enter` / `Space` | `Enter` / `Space` |
| 插旗 | `F` | 右键 | `F` / 右键 |
| 新局 | “新局”按钮 | `R` | `R` / “新局” |
| 重开同局 | “重开本局” | — | “重开同局” |
| 撤销 | “撤销”按钮 | `U` / `Ctrl+Z` | `U` / `Ctrl+Z` |
| 提示 | “提示”按钮 | `H` | `H` |
| 难度 | 模式按钮 | `1` / `2` / `3` | `1` / `2` / `3` |

Web 的按钮与对话框均可用 `Tab` 访问，`Esc` 关闭对话框；页面会为每个格子生成位置与状态说明，并通过实时区域播报结果。移动端可在雷区面板内横向滑动宽棋盘。

## 🗺 项目结构

```text
scanmines/
├── scanmines.html / scanmines.css / scanmines.js   # Web 界面、逻辑与测试导出
├── minesweeper_core.py                            # Python 纯逻辑核心
├── scanmines.py                                   # Pygame 界面
├── cpp-minesweeper/qt-minesweeper/
│   ├── game_logic.h                               # C++ 纯逻辑核心
│   ├── board_view.h / console_style.h / minesweeper_widget.h
│   ├── main.cpp / CMakeLists.txt
├── tests/
│   ├── test_minesweeper_core.py / test_pygame_ui.py
│   ├── web_logic_test.js / web_ui_test.js
│   ├── game_logic_test.cpp / qt_widgets_test.cpp
│   └── contract_runner.cpp / contract_runner.js   # 跨语言协议运行器
├── scripts/
│   ├── test_all.py                                # 统一测试入口
│   └── check_contract_parity.py                   # 三端同场景逐字段比对
├── docs/ENGINE_CONTRACT.md / docs/screenshots/
├── .github/workflows/ci.yml
├── requirements.txt
└── LICENSE
```

逻辑层可以单独使用。例如在 Python 中：

```python
from minesweeper_core import MinesweeperCore

game = MinesweeperCore(9, 9, 10, seed=2026)
game.reveal(4, 4)
move = game.hint()      # None 或 {"action": "reveal" | "flag", "row": ..., "col": ...}
game.undo()
```

JavaScript 导出 `DIFFICULTIES`、`MinesweeperGame`、`MinesweeperUI`，在 Node 下可直接 `require('./scanmines.js')`。C++ 通过 [game_logic.h](cpp-minesweeper/qt-minesweeper/game_logic.h) 提供独立单头文件引擎。

## 🧪 测试与质量

统一入口会自动运行当前可用的套件：

```powershell
python scripts/test_all.py          # Python + Web 逻辑 + 真浏览器 Web UI + C++ 逻辑 + 跨语言契约
python scripts/test_all.py --qt     # 额外在临时目录配置、构建并运行 Qt6 CTest
```

当前测试覆盖：

- **Python 39 项 unittest**：首击安全、种子复现、布雷计数修复、提示推导与优先级、随机源回滚、连续/结算后撤销、计时，以及 Pygame 无头事件/布局/绘制回归。
- **Web 逻辑断言** + **真实浏览器端到端测试**：Edge/Chrome/Chromium 经 DevTools Protocol 驱动，覆盖提示、键盘/鼠标/触屏、长按取消、自定义校验、每日种子、主题持久化、统计与撤销回滚、存储异常和 320–1440px 布局。Node.js 22+ 且本机有浏览器时自动运行，否则输出 SKIP。
- **C++ 纯逻辑测试 + Qt 离屏交互测试**：由 CTest 统一执行；含 150% DPI、紧凑窗口、胜负撤销、重开同局和最佳时间。
- **跨语言契约测试**：9 组相同操作序列在 Python、JavaScript、C++ 三套引擎上逐字段比对；任何一端偏离都会显示差异。

GitHub Actions 在 Ubuntu 与 Windows 上运行逻辑测试，并在 Ubuntu 上安装 Qt6 后构建、执行 CTest。

单独执行某一套：

```powershell
python -m unittest discover -s tests -t . -v
node tests\web_logic_test.js
node tests\web_ui_test.js
C:\msys64\mingw64\bin\g++.exe -std=c++17 tests\game_logic_test.cpp -o tests\game_logic_test.exe
.\tests\game_logic_test.exe
```

## 📄 许可

本项目采用 MIT 许可证，详见 [LICENSE](LICENSE)。
