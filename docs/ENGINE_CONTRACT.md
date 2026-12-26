# Scanmines 引擎契约（2.0）

三端逻辑必须保持规则一致：Python `MinesweeperCore`、JavaScript `MinesweeperGame`、C++ `GameLogic`。本文件定义 2.0 的共同行为和 API。界面层只能通过这些 API 驱动游戏状态。

## 1. 兼容的既有行为

- 预设保持原名和数值：`Easy = 9×9/10`、`Medium = 16×16/40`、`Hard = 16×30/99`。
- 保留既有类名、字段名、公开方法名及原有返回值习惯。
- 首次翻开永远安全：首次点击格及其 8 邻域不放雷。翻开、插旗、连开、计时、胜负结算、游戏结束后锁定输入等规则不变。
- `reveal` / `toggle_flag` / `chord` 的越界、重复、已翻开、已插旗、已结束等无效调用不得改变任何状态，也不得进入撤销历史。
- 计时从第一次成功翻开开始，胜负结算后冻结。
- 连开仅在“已翻开且数字大于 0，周围旗数正好等于数字，并且至少有一个未翻开、未插旗的邻格”时执行并计一步；其余情况（含已经完全展开的已解决数字格）无动作。

## 2. 可复现随机性（seed）

- Python：`MinesweeperCore(rows=9, cols=9, mines=10, seed=None)`，`reset(rows=None, cols=None, mines=None, seed=None)`，公开 `seed` 属性。
- JavaScript：`new MinesweeperGame(rows=9, cols=9, mines=10, seed=null)`，`reset(rows=..., cols=..., mines=..., seed=null)`，公开 `seed` 属性。
- C++：保留 `reset(int r, int c, int m)`（随机新局），新增 `resetSeeded(int r, int c, int m, uint64_t seed)`，公开 `uint64_t seed`。
- 未提供 seed 时，每次 `reset` 都必须生成并保存一个新的非空种子；有内置确定性 PRNG，不用 `Math.random` 直接布雷。相同规格、相同 seed、相同操作序列必须得到相同棋盘。Python 用 `random.Random(seed)`；JS 用显式状态的 32 位 PRNG；C++ 用 `std::mt19937_64(seed)`。
- 随机源状态属于可撤销状态：撤销首次翻开后，以同一点击重来必须得到同一布雷结果。
- 极端小棋盘上，首次点击的 3×3 安全区可能使候选格少于配置雷数。此时按候选格数量布雷，并立即把公开的 `mines` 同步为实际布雷数，保证“安全格数 + 实际雷数 = 总格数”和胜负判定始终成立。现有“2×2 配置 99 雷在首次翻开前被钳制为 3”的旧行为保留；翻开后再按实际可放雷数同步。

## 3. 确定性布雷（setMines）的一致性修复

`setMines` / `set_mines` 只接受界内的**去重后**坐标，并将当前 `mines` 设为实际有效雷数。随后重算数字、令 `mines_placed = true`、清空撤销历史。它不会自动清空已翻开格或旗标（调用方通常先 `reset`）。该修复让派生计数、`mines_left()` 与胜负条件不再互相矛盾。

## 4. 提示 hint

提示是只读推导：不改变棋盘、标记、步数、计时、随机源或撤销栈。

- Python 返回 `None` 或 `{"action": "reveal" | "flag", "row": int, "col": int}`。
- JavaScript 返回 `null` 或 `{ action: 'reveal' | 'flag', row, col }`。
- C++ 返回 `std::optional<Hint>`，其中 `struct Hint { std::string action; int row; int col; };`。
- 游戏已结束时返回空。
- 尚未布雷时：优先建议棋盘中心格 `(rows / 2, cols / 2)`；若该格不可用，按行优先选第一个未翻开、未插旗的格子，动作为 `reveal`。
- 已布雷后只使用当前可见信息：把旗标视为玩家断言。按行优先扫描已翻开且数字大于 0 的格子，令 `hidden` 为周围未翻开且未插旗的格子，`remaining = number - 周围旗数`。
  1. 第一遍找安全翻格：`remaining == 0` 且 `hidden` 非空，返回行优先的第一个 `hidden` 格，动作 `reveal`。
  2. 第二遍找确定雷：`remaining == hidden.size()` 且 `remaining > 0`，返回行优先的第一个 `hidden` 格，动作 `flag`。
  3. 无确定推导时返回空，绝不猜。
- 邻域顺序固定为从左上到右下（行优先）。

## 5. 撤销 undo

- Python：`can_undo()`、`undo()`；JavaScript 与 C++：`canUndo()`、`undo()`。`undo()` 返回 bool，成功恢复一次状态并弹栈，空栈返回 false。
- 每次**成功**的 `reveal`、`toggle_flag`、`chord` 在变更前压入完整快照。无效调用不压栈；提示、计时刷新不压栈。
- 快照至少覆盖：棋盘与布雷、翻开/旗标矩阵、数字、计数、步数、首雷、胜负、计时起止、随机源状态、`mines_placed`。
- 支持连续多次撤销，也支持在胜负结算后撤销并继续游戏；撤销不计步。
- `reset` 和 `setMines` 清空历史。

## 6. 界面层共同要求

- 三端都必须接入新提示与撤销能力，并清楚反馈“无可确定提示”、胜负、当前难度和禁用状态。
- 三端统一使用现代、克制的“探测仪/扫雷控制台”视觉语言：深色底、清晰层级、有限强调色、可读数字与足够点击目标。Web 为旗舰体验，另须完整响应式、键盘/触屏可用和可访问。
- 不引入需要联网才能游玩的运行时依赖。Web 保持双击 `scanmines.html` 即可离线运行；Qt 保持仅依赖 Qt6 Widgets；Pygame 保持只依赖 pygame。
