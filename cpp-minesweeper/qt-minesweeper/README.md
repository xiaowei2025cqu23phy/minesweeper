# C++ Qt6 扫雷

基于 Qt6 Widgets 的图形界面扫雷游戏，支持鼠标左右键操作、计时器、步数、难度切换、重启。

## 文件说明

- `game_logic.h`：纯游戏逻辑（不依赖 Qt），与 Python / 网页版规则一致
- `main.cpp`：Qt6 界面层
- `CMakeLists.txt`：CMake 构建配置

## 功能

- 三种难度（初级 9×9/10 雷、中级 16×16/40 雷、高级 16×30/99 雷）
- 首次点击安全（点击格周围 3×3 不布雷）
- 连开：左键点击已翻开的数字格，旗帜数匹配时自动翻开周围格子
- 插旗保护：扩散时不会翻开已插旗的格子
- 踩雷揭示所有地雷并高亮；获胜自动为剩余地雷插旗
- 计时器从首次点击开始，结束时冻结；游戏结束后不再弹窗/响应操作

## 逻辑单元测试（不依赖 Qt）

```powershell
g++ -std=c++17 tests\game_logic_test.cpp -o tests\game_logic_test.exe
tests\game_logic_test.exe
```

## 编译运行

### 方法一：使用 Qt Creator
直接用 Qt Creator 打开本文件夹，配置好 Qt6 Kit 后构建运行。

### 方法二：MSYS2 + MinGW 命令行

```powershell
mkdir build && cd build
cmake -S .. -B . -G "MinGW Makefiles" -DCMAKE_PREFIX_PATH="C:/msys64/mingw64"
mingw32-make
./qt_minesweeper.exe
```

> 前提：已通过 MSYS2 安装 Qt6：`pacman -S mingw-w64-x86_64-qt6-base mingw-w64-x86_64-qt6-tools`

### 方法三：直接 g++ 编译

```powershell
g++ -std=c++17 ^
  -I"C:\msys64\mingw64\include\Qt6" -I"C:\msys64\mingw64\include" ^
  -I"C:\msys64\mingw64\include\Qt6\QtCore" -I"C:\msys64\mingw64\include\Qt6\QtGui" ^
  -I"C:\msys64\mingw64\include\Qt6\QtWidgets" ^
  -o qt_minesweeper.exe main.cpp ^
  -L"C:\msys64\mingw64\lib" -lQt6Core -lQt6Gui -lQt6Widgets -lglu32 -lopengl32 ^
  -Wl,-subsystem,windows -Wl,--allow-multiple-definition
```

## 操作

- **左键**：揭示格子
- **右键**：插旗/取消插旗
- **Restart 按钮**：重新开始
