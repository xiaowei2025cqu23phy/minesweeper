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

    def __init__(self, rows=9, cols=9, mines=10):
        self.reset(rows, cols, mines)

    def reset(self, rows=None, cols=None, mines=None):
        """重置游戏。省略参数时沿用当前行列数与雷数。"""
        if rows is not None:
            self.rows = rows
        if cols is not None:
            self.cols = cols
        if mines is not None:
            # 雷数最多为格子数减一，保证总有一个安全格
            self.mines = max(0, min(mines, self.rows * self.cols - 1))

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
        return 0 <= row < self.rows and 0 <= col < self.cols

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
        count = min(self.mines, len(candidates))
        self.mine_positions = set(random.sample(candidates, count))
        self._compute_numbers()
        self.mines_placed = True

    def set_mines(self, positions):
        """确定性布雷（供测试与自定义关卡使用）。"""
        self.mine_positions = {
            (r, c) for r, c in positions if self.in_bounds(r, c)
        }
        self._compute_numbers()
        self.mines_placed = True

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

        if not self.mines_placed:
            self._place_mines(row, col)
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

        flags = sum(
            1 for r, c in self._neighbors(row, col) if self.flagged[r][c]
        )
        if flags != self.board[row][col]:
            return

        self.steps += 1
        for nr, nc in self._neighbors(row, col):
            if not self.revealed[nr][nc] and not self.flagged[nr][nc]:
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
