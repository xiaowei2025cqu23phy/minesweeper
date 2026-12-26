"""扫雷游戏纯逻辑核心（不依赖任何图形库，可独立单元测试）。

规则约定（三个语言版本保持一致）：
- 首次点击永远安全：首次点击格及其周围 3x3 不会布雷；
- 已插旗的格子不会被翻开（包括空白格扩散时）；
- 踩雷后揭示所有地雷，并记录踩中的那颗用于高亮；
- 获胜后自动为剩余地雷插旗；
- 计时器从首次点击开始，游戏结束时冻结；
- 连开（chord）：点击已翻开、且周围旗帜数等于其数字的格子，
  会翻开周围未插旗的格子；旗帜数不匹配则无动作。
"""

import random
import time


DIFFICULTIES = {
    "Easy": {"rows": 9, "cols": 9, "mines": 10},
    "Medium": {"rows": 16, "cols": 16, "mines": 40},
    "Hard": {"rows": 16, "cols": 30, "mines": 99},
}


class MinesweeperCore:
    """扫雷核心逻辑。"""

    def __init__(self, rows=9, cols=9, mines=10, seed=None):
        self.reset(rows, cols, mines, seed)

    def reset(self, rows=None, cols=None, mines=None, seed=None):
        """沿用未指定的规格。默认生成新种子，传入旧种子可重玩。"""
        if rows is not None:
            self.rows = rows
        if cols is not None:
            self.cols = cols
        if mines is None:
            mines = self.mines
        self.mines = max(0, min(mines, self.rows * self.cols - 1))

        self._rng = random.Random(seed)
        if seed is None:
            seed = self._rng.getrandbits(64)
            self._rng.seed(seed)
        self.seed = seed
        self._history = []

        self.board = [[0] * self.cols for _ in range(self.rows)]
        self.revealed = [[False] * self.cols for _ in range(self.rows)]
        self.flagged = [[False] * self.cols for _ in range(self.rows)]
        self.mine_positions = set()
        self.mines_placed = False

        self.revealed_count = 0
        self.flagged_count = 0
        self.steps = 0
        self.game_over = False
        self.game_won = False
        self.exploded_mine = None

        self._start_time = None
        self._end_time = None

    # ---------- 基本查询 ----------

    def in_bounds(self, row, col):
        return (isinstance(row, int) and isinstance(col, int)
                and 0 <= row < self.rows and 0 <= col < self.cols)

    def elapsed(self):
        """当前用时（秒）。未开始返回 0，结束后返回冻结值。"""
        if self._start_time is None:
            return 0
        end = self._end_time if self._end_time is not None else time.monotonic()
        return int(end - self._start_time)

    def mines_left(self):
        return self.mines - self.flagged_count

    def _neighbors(self, row, col):
        for r in range(max(0, row - 1), min(self.rows, row + 2)):
            for c in range(max(0, col - 1), min(self.cols, col + 2)):
                if (r, c) != (row, col):
                    yield r, c

    # ---------- 撤销 ----------

    def _save(self):
        # 除三个矩阵和雷坐标集合外，游戏字段都是值类型。
        # 随机源单独保存内部状态，避免把历史本身拷进快照。
        state = {
            key: value for key, value in vars(self).items()
            if key not in ("_history", "_rng")
        }
        for name in ("board", "revealed", "flagged"):
            state[name] = [row.copy() for row in state[name]]
        state["mine_positions"] = self.mine_positions.copy()
        self._history.append((state, self._rng.getstate()))

    def can_undo(self):
        return bool(self._history)

    def undo(self):
        """恢复上一步之前的完整状态，包括计时起止点。"""
        if not self._history:
            return False
        state, rng_state = self._history.pop()
        vars(self).update(state)
        self._rng.setstate(rng_state)
        return True

    # ---------- 提示 ----------

    def _hidden(self, row, col):
        return not self.revealed[row][col] and not self.flagged[row][col]

    def _frontier(self, row, col):
        """按行优先收集未知邻格，并用旗数抵扣可见数字。"""
        remaining = self.board[row][col]
        hidden = []
        for r, c in self._neighbors(row, col):
            if self.flagged[r][c]:
                remaining -= 1
            elif not self.revealed[r][c]:
                hidden.append((r, c))
        return remaining, hidden

    def hint(self):
        """仅依据可见数字与玩家旗标推导。安全格优先于确定雷。"""
        if self.game_over:
            return None
        if not self.mines_placed:
            r, c = self.rows // 2, self.cols // 2
            if self.in_bounds(r, c) and self._hidden(r, c):
                return {"action": "reveal", "row": r, "col": c}
            for r in range(self.rows):
                for c in range(self.cols):
                    if self._hidden(r, c):
                        return {"action": "reveal", "row": r, "col": c}
            return None

        for action in ("reveal", "flag"):
            for row in range(self.rows):
                for col in range(self.cols):
                    if not self.revealed[row][col] or self.board[row][col] <= 0:
                        continue
                    remaining, hidden = self._frontier(row, col)
                    expected = 0 if action == "reveal" else len(hidden)
                    if hidden and remaining == expected:
                        r, c = hidden[0]
                        return {"action": action, "row": r, "col": c}
        return None

    # ---------- 布雷 ----------

    def _place_mines(self, safe_row, safe_col):
        """首次点击后布雷，排除点击格周围 3x3。"""
        forbidden = {(safe_row, safe_col)}
        forbidden.update(self._neighbors(safe_row, safe_col))

        candidates = [
            (r, c)
            for r in range(self.rows)
            for c in range(self.cols)
            if (r, c) not in forbidden
        ]
        self.mines = min(self.mines, len(candidates))
        self.mine_positions = set(self._rng.sample(candidates, self.mines))
        self._compute_numbers()
        self.mines_placed = True

    def set_mines(self, positions):
        """确定性布雷，保留翻开与旗标状态，清除旧棋盘的撤销历史。"""
        self.mine_positions = {
            (r, c) for r, c in positions if self.in_bounds(r, c)
        }
        self.mines = len(self.mine_positions)
        self._compute_numbers()
        self.mines_placed = True
        self._history.clear()

    def _compute_numbers(self):
        for r in range(self.rows):
            for c in range(self.cols):
                if (r, c) in self.mine_positions:
                    self.board[r][c] = -1
                else:
                    self.board[r][c] = sum(
                        1
                        for nr, nc in self._neighbors(r, c)
                        if (nr, nc) in self.mine_positions
                    )

    # ---------- 翻开 ----------

    def reveal(self, row, col):
        if self.game_over or not self.in_bounds(row, col):
            return
        if self.revealed[row][col] or self.flagged[row][col]:
            return

        self._save()
        if not self.mines_placed:
            self._place_mines(row, col)
        if self._start_time is None:
            self._start_time = time.monotonic()

        self.steps += 1
        self._open(row, col)
        self._check_win()

    def _open(self, row, col):
        """翻开单个格子（不计步数），供 reveal 与 chord 共用。"""
        self.revealed[row][col] = True
        self.revealed_count += 1

        if (row, col) in self.mine_positions:
            self.game_over = True
            self.exploded_mine = (row, col)
            self._end_time = time.monotonic()
            self._reveal_all_mines()
            return

        if self.board[row][col] == 0:
            self._flood_fill(row, col)

    def _flood_fill(self, row, col):
        """迭代式空白格扩散，避免大棋盘递归过深。"""
        stack = [(row, col)]
        while stack:
            r, c = stack.pop()
            for nr, nc in self._neighbors(r, c):
                if self.revealed[nr][nc] or self.flagged[nr][nc]:
                    continue
                if (nr, nc) in self.mine_positions:
                    continue
                self.revealed[nr][nc] = True
                self.revealed_count += 1
                if self.board[nr][nc] == 0:
                    stack.append((nr, nc))

    # ---------- 插旗 ----------

    def toggle_flag(self, row, col):
        if self.game_over or not self.in_bounds(row, col):
            return
        if self.revealed[row][col]:
            return
        self._save()
        if self.flagged[row][col]:
            self.flagged[row][col] = False
            self.flagged_count -= 1
        else:
            self.flagged[row][col] = True
            self.flagged_count += 1
        self.steps += 1

    # ---------- 连开 ----------

    def chord(self, row, col):
        if self.game_over or not self.in_bounds(row, col):
            return
        if not self.revealed[row][col] or self.board[row][col] <= 0:
            return

        remaining, hidden = self._frontier(row, col)
        if remaining != 0 or not hidden:
            return

        self._save()
        self.steps += 1
        for nr, nc in hidden:
            # 前面的空白格扩散可能已经翻开了后面的邻格。
            if not self.revealed[nr][nc]:
                self._open(nr, nc)
                if self.game_over:
                    break
        self._check_win()

    # ---------- 胜负判定 ----------

    def _check_win(self):
        if self.game_over:
            return
        if self.revealed_count == self.rows * self.cols - self.mines:
            self.game_won = True
            self.game_over = True
            self._end_time = time.monotonic()
            self._auto_flag_mines()

    def _auto_flag_mines(self):
        for r in range(self.rows):
            for c in range(self.cols):
                if (r, c) in self.mine_positions and not self.flagged[r][c]:
                    self.flagged[r][c] = True
                    self.flagged_count += 1

    def _reveal_all_mines(self):
        for r in range(self.rows):
            for c in range(self.cols):
                if (r, c) in self.mine_positions:
                    self.revealed[r][c] = True
