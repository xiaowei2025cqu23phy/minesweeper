"""MinesweeperCore 单元测试。"""

import time
import unittest

from minesweeper_core import DIFFICULTIES, MinesweeperCore


class FirstClickSafetyTests(unittest.TestCase):
    def test_first_click_excludes_neighborhood(self):
        core = MinesweeperCore(9, 9, 10)
        core.reveal(4, 4)
        self.assertTrue(core.mines_placed)
        for r in range(3, 6):
            for c in range(3, 6):
                self.assertNotIn((r, c), core.mine_positions)
        self.assertFalse(core.game_over)

    def test_first_click_corner(self):
        core = MinesweeperCore(9, 9, 10)
        core.reveal(0, 0)
        for r in range(0, 2):
            for c in range(0, 2):
                self.assertNotIn((r, c), core.mine_positions)

    def test_mine_count_matches_preset(self):
        for name, preset in DIFFICULTIES.items():
            core = MinesweeperCore(preset["rows"], preset["cols"], preset["mines"])
            core.reveal(0, 0)
            self.assertEqual(len(core.mine_positions), preset["mines"], name)


class FlagBehaviorTests(unittest.TestCase):
    def test_flagged_cell_not_revealed_by_flood(self):
        core = MinesweeperCore(5, 5, 1)
        core.set_mines([(0, 0)])
        core.toggle_flag(2, 3)
        core.reveal(4, 4)
        self.assertTrue(core.flagged[2][3])
        self.assertFalse(core.revealed[2][3])

    def test_flag_toggle_updates_counts_and_steps(self):
        core = MinesweeperCore(5, 5, 1)
        core.set_mines([(0, 0)])
        core.toggle_flag(2, 3)
        self.assertEqual(core.steps, 1)
        self.assertEqual(core.flagged_count, 1)
        self.assertEqual(core.mines_left(), 0)
        core.toggle_flag(2, 3)
        self.assertEqual(core.steps, 2)
        self.assertEqual(core.flagged_count, 0)

    def test_flag_on_revealed_cell_rejected(self):
        core = MinesweeperCore(5, 5, 1)
        core.set_mines([(0, 0)])
        core.reveal(4, 4)
        steps = core.steps
        core.toggle_flag(4, 4)
        self.assertEqual(core.steps, steps)
        self.assertFalse(core.flagged[4][4])


class WinLossTests(unittest.TestCase):
    def test_win_flags_all_mines(self):
        core = MinesweeperCore(3, 3, 1)
        core.set_mines([(2, 2)])
        core.reveal(0, 0)
        self.assertTrue(core.game_won)
        self.assertTrue(core.game_over)
        self.assertTrue(core.flagged[2][2])
        self.assertEqual(core.mines_left(), 0)

    def test_loss_reveals_all_mines(self):
        core = MinesweeperCore(5, 5, 2)
        core.set_mines([(0, 0), (0, 1)])
        core.reveal(0, 0)
        self.assertTrue(core.game_over)
        self.assertFalse(core.game_won)
        self.assertEqual(core.exploded_mine, (0, 0))
        self.assertTrue(core.revealed[0][1])

    def test_input_blocked_after_game_over(self):
        core = MinesweeperCore(5, 5, 2)
        core.set_mines([(0, 0), (0, 1)])
        core.reveal(0, 0)
        steps = core.steps
        core.reveal(4, 4)
        core.toggle_flag(4, 4)
        core.chord(4, 4)
        self.assertEqual(core.steps, steps)
        self.assertFalse(core.revealed[4][4])
        self.assertFalse(core.flagged[4][4])


class ChordTests(unittest.TestCase):
    def setUp(self):
        self.core = MinesweeperCore(5, 5, 2)
        self.core.set_mines([(0, 0), (0, 1)])
        self.core.reveal(1, 1)  # 数字 2

    def test_chord_with_matching_flags(self):
        self.core.toggle_flag(0, 0)
        self.core.toggle_flag(0, 1)
        steps = self.core.steps
        self.core.chord(1, 1)
        self.assertEqual(self.core.steps, steps + 1)
        self.assertTrue(self.core.revealed[2][0])
        # 已插旗的雷保持隐藏
        self.assertFalse(self.core.revealed[0][0])

    def test_chord_with_wrong_flag_count_does_nothing(self):
        self.core.toggle_flag(0, 0)
        steps = self.core.steps
        self.core.chord(1, 1)
        self.assertEqual(self.core.steps, steps)
        self.assertFalse(self.core.revealed[2][0])

    def test_chord_on_hidden_cell_does_nothing(self):
        steps = self.core.steps
        self.core.chord(4, 4)
        self.assertEqual(self.core.steps, steps)


class TimerTests(unittest.TestCase):
    def test_timer_starts_on_first_reveal(self):
        core = MinesweeperCore(9, 9, 10)
        self.assertEqual(core.elapsed(), 0)
        core.reveal(4, 4)
        self.assertGreaterEqual(core.elapsed(), 0)

    def test_timer_freezes_after_game_over(self):
        core = MinesweeperCore(5, 5, 1)
        core.set_mines([(0, 0)])
        core.reveal(4, 4)
        core._start_time = time.monotonic() - 5
        core.reveal(0, 0)
        self.assertEqual(core.elapsed(), 5)
        time.sleep(0.05)
        self.assertEqual(core.elapsed(), 5)


class RobustnessTests(unittest.TestCase):
    def test_mine_count_capped(self):
        core = MinesweeperCore(2, 2, 99)
        self.assertEqual(core.mines, 3)

    def test_negative_mine_count_clamped(self):
        core = MinesweeperCore(9, 9, -5)
        self.assertEqual(core.mines, 0)

    def test_out_of_bounds_safe(self):
        core = MinesweeperCore(9, 9, 10)
        core.reveal(-1, 5)
        core.reveal(5, 99)
        core.toggle_flag(-1, -1)
        core.chord(99, 99)
        self.assertEqual(core.steps, 0)
        self.assertFalse(core.game_over)

    def test_flood_fill_large_board_no_recursion_error(self):
        # 无雷大棋盘：一次点击应扩散整个棋盘而不触发递归深度限制
        core = MinesweeperCore(60, 60, 0)
        core.set_mines([])
        core.reveal(30, 30)
        self.assertEqual(core.revealed_count, 60 * 60)
        self.assertTrue(core.game_won)


if __name__ == "__main__":
    unittest.main()
