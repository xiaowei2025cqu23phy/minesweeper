# 💣 扫雷游戏 Minesweeper

一个跨平台、多语言实现的扫雷游戏集合，包含 **Python (Pygame)**、**C++ (Qt6 图形界面)** 和 **HTML/CSS/JS (网页版)** 三种版本。

三个版本共享同一套游戏规则，逻辑核心均已从界面中独立出来，并配有单元测试。

---

## ✨ 功能特性

- 三种难度：初级 9×9/10 雷、中级 16×16/40 雷、高级 16×30/99 雷
- **首击安全**：第一次点击的格子及其周围 3×3 绝不会布雷
- **连开（chord）**：点击已翻开的数字格，若周围旗帜数与数字一致，自动翻开周围未插旗格子
- **插旗保护**：空白区域扩散时不会翻开已插旗的格子
- 计时器：从第一次点击开始计时，游戏结束自动冻结
- 步数统计：翻开、插旗、连开均计入；获胜时自动为剩余地雷插旗
- 失败时揭示所有地雷，并高亮踩中的那颗
- 游戏结束后禁止任何操作

---

## 📦 项目结构

```
scanmines/
├── scanmines.py                 # Python Pygame 版（界面层）
├── minesweeper_core.py          # Python 纯逻辑核心（共享规则）
├── scanmines.html               # 网页版入口（双击浏览器打开）
├── scanmines.js                 # 网页版逻辑与界面
├── cpp-minesweeper/
│   └── qt-minesweeper/
│       ├── game_logic.h         # C++ 纯逻辑核心
│       ├── main.cpp             # C++ Qt6 图形界面版
│       └── CMakeLists.txt       # Qt 版 CMake 构建
├── tests/
│   ├── test_minesweeper_core.py # Python 逻辑单元测试
│   ├── game_logic_test.cpp      # C++ 逻辑单元测试
│   └── web_logic_test.js        # 网页版逻辑单元测试（Node）
├── LICENSE
└── README.md
```

---

## 🎮 版本说明与运行方式

### 1. Python Pygame 版（`scanmines.py`）

依赖：`pygame`（`pip install pygame`）

```powershell
python scanmines.py
```

操作：左键翻开/连开，右键插旗，`R` 重新开始，`1/2/3` 或界面按钮切换难度。

### 2. 网页版（`scanmines.html`）

无需安装，双击 `scanmines.html` 用浏览器打开即可游玩。脚本已拆分为独立的 `scanmines.js`。

### 3. C++ Qt6 图形界面版（`cpp-minesweeper/qt-minesweeper/`）

基于 Qt6 Widgets，支持鼠标左右键操作、计时器、步数、难度切换、重启按钮。

**编译运行（MSYS2 + MinGW + Qt6）：**

```powershell
cd cpp-minesweeper/qt-minesweeper
C:\msys64\mingw64\bin\g++ -std=c++17 ^
  -I"C:\msys64\mingw64\include\Qt6" -I"C:\msys64\mingw64\include" ^
  -I"C:\msys64\mingw64\include\Qt6\QtCore" -I"C:\msys64\mingw64\include\Qt6\QtGui" ^
  -I"C:\msys64\mingw64\include\Qt6\QtWidgets" ^
  -o qt_minesweeper.exe main.cpp ^
  -L"C:\msys64\mingw64\lib" -lQt6Core -lQt6Gui -lQt6Widgets -lglu32 -lopengl32 ^
  -Wl,-subsystem,windows -Wl,--allow-multiple-definition
.\qt_minesweeper.exe
```

> 需要先通过 MSYS2 安装 Qt6：`pacman -S mingw-w64-x86_64-qt6-base mingw-w64-x86_64-qt6-tools`

**其他构建方式（任选其一）：**

1. **Qt Creator**：直接用 Qt Creator 打开 `cpp-minesweeper/qt-minesweeper/` 目录，配置好 Qt6 Kit 后构建运行。

2. **CMake（MSYS2 + MinGW）**：

```powershell
cd cpp-minesweeper/qt-minesweeper
mkdir build && cd build
cmake -S .. -B . -G "MinGW Makefiles" -DCMAKE_PREFIX_PATH="C:/msys64/mingw64"
mingw32-make
./qt_minesweeper.exe
```

---

## 🧪 运行测试

三套逻辑核心（`minesweeper_core.py`、`game_logic.h`、`scanmines.js` 中的 `MinesweeperGame`）行为完全一致，均有独立单元测试：

```powershell
# Python（仓库根目录）
python -m unittest discover -s tests -t .

# 网页版逻辑（Node.js）
node tests\web_logic_test.js

# C++ 逻辑（MinGW g++）
C:\msys64\mingw64\bin\g++ -std=c++17 tests\game_logic_test.cpp -o tests\game_logic_test.exe
tests\game_logic_test.exe
```

---

## 🛠 技术栈

| 版本 | 语言 | 框架/库 | 平台 |
|------|------|---------|------|
| Pygame 版 | Python | Pygame 2.x | 跨平台 |
| 网页版 | HTML/CSS/JS | — | 浏览器 |
| Qt 版 | C++17 | Qt6 Widgets | Windows（需 Qt6 环境） |

---

## 📄 许可

本项目采用 MIT 许可证，详见 [LICENSE](./LICENSE)。
