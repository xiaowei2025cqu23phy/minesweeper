"""MinesweeperCore 单元测试。"""

import random
import unittest
from copy import deepcopy
from unittest.mock import patch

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


@patch("minesweeper_core.time.monotonic")
class TimerTests(unittest.TestCase):
    def test_timer_starts_on_first_reveal(self, clock):
        core = MinesweeperCore(9, 9, 10)
        core.toggle_flag(0, 0)
        core.reveal(0, 0)
        clock.assert_not_called()
        self.assertEqual(core.elapsed(), 0)
        clock.return_value = 0
        core.reveal(4, 4)
        clock.return_value = 4.8
        self.assertEqual(core.elapsed(), 4)
        core.undo()
        self.assertEqual(core.elapsed(), 0)

    def test_timer_freezes_after_game_over(self, clock):
        core = MinesweeperCore(5, 5, 1)
        core.set_mines([(0, 0)])
        clock.return_value = 10
        core.reveal(1, 1)
        clock.return_value = 15
        core.reveal(0, 0)
        self.assertEqual(core.elapsed(), 5)
        clock.return_value = 20
        self.assertEqual(core.elapsed(), 5)
        core.undo()
        self.assertEqual(core.elapsed(), 10)
        core.reveal(4, 4)
        clock.return_value = 30
        self.assertTrue(core.game_won)
        self.assertEqual(core.elapsed(), 10)
        core.undo()
        self.assertEqual(core.elapsed(), 20)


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


def snapshot(core):
    """独立比较全部游戏字段，包含随机源状态和历史内容。"""
    state = vars(core).copy()
    state["_rng"] = core._rng.getstate()
    return deepcopy(state)


class PlacementTests(unittest.TestCase):
    def test_generated_seed_can_be_replayed_and_reset_refreshes_it(self):
        core = MinesweeperCore()
        seed = core.seed
        self.assertIsNotNone(seed)
        core.reveal(0, 1)
        board = core.board
        core.reset()
        self.assertNotEqual(core.seed, seed)
        self.assertFalse(core.can_undo())
        core.reset(seed=seed)
        core.reveal(0, 1)
        self.assertEqual(core.board, board)

    def test_seed_zero_is_valid_and_independent_of_global_random(self):
        before = random.getstate()
        for preset in DIFFICULTIES.values():
            a = MinesweeperCore(**preset, seed=0)
            b = MinesweeperCore(**preset, seed=0)
            self.assertEqual(a.seed, 0)
            for core in (a, b):
                core.toggle_flag(0, 0)
                core.reveal(3, 4)
            self.assertEqual(a.mine_positions, b.mine_positions)
            self.assertEqual(a.revealed, b.revealed)
        self.assertEqual(random.getstate(), before)

    def test_tiny_board_reconciles_count_and_undo_restores_cap(self):
        for size, click, actual in [(1, 0, 0), (2, 0, 0), (3, 1, 0), (3, 0, 5)]:
            with self.subTest(size=size, click=click):
                core = MinesweeperCore(size, size, 99)
                core.reveal(click, click)
                self.assertEqual(core.mines, actual)
                self.assertEqual(len(core.mine_positions), actual)
                self.assertEqual(core.revealed_count + core.mines, size**2)
                self.assertTrue(core.game_won)
                self.assertEqual(core.mines_left(), 0)
                self.assertTrue(core.undo())
                self.assertEqual(core.mines, size**2 - 1)

    def test_custom_mines_filter_count_numbers_and_victory(self):
        core = MinesweeperCore(3, 3, 8)
        core.set_mines([(2, 2), (2, 2), (-1, 1), (0, 3), (3, 0), (1, -1), (1, 0.5)])
        self.assertEqual(core.mine_positions, {(2, 2)})
        self.assertEqual(core.mines_left(), 1)
        self.assertTrue(core.mines_placed)
        self.assertEqual(core.board, [[0, 0, 0], [0, 1, 1], [0, 1, -1]])
        core.reveal(0, 0)
        self.assertTrue(core.game_won)

    def test_replacement_keeps_flags_and_open_cells_but_clears_history(self):
        core = MinesweeperCore()
        core.set_mines([(0, 0)])
        core.reveal(1, 1)
        core.toggle_flag(0, 0)
        core.set_mines([])
        self.assertTrue(core.revealed[1][1])
        self.assertTrue(core.flagged[0][0])
        self.assertEqual(core.board[0][0], 0)
        self.assertEqual((core.revealed_count, core.flagged_count, core.steps), (1, 1, 2))
        self.assertEqual(core.mines_left(), -1)
        self.assertFalse(core.undo())


class HintTests(unittest.TestCase):
    def check_hint(self, core, expected):
        before = snapshot(core)
        self.assertEqual(core.hint(), expected)
        self.assertEqual(snapshot(core), before)

    def test_opening_center_fallback_and_exhaustion(self):
        core = MinesweeperCore(2, 4, 2)
        self.check_hint(core, {"action": "reveal", "row": 1, "col": 2})
        core.toggle_flag(1, 2)
        core.toggle_flag(0, 0)
        self.check_hint(core, {"action": "reveal", "row": 0, "col": 1})
        for r in range(2):
            for c in range(4):
                if not core.flagged[r][c]:
                    core.toggle_flag(r, c)
        self.check_hint(core, None)

    def test_flag_first_hidden_in_row_order(self):
        core = MinesweeperCore(3, 3, 2)
        core.set_mines([(0, 1), (1, 0)])
        core.reveal(0, 0)
        core.reveal(1, 1)
        self.check_hint(core, {"action": "flag", "row": 0, "col": 1})

    def test_later_safe_move_beats_earlier_forced_mine(self):
        core = MinesweeperCore(1, 6, 2)
        core.set_mines([(0, 1), (0, 3)])
        core.reveal(0, 0)
        core.reveal(0, 4)
        core.toggle_flag(0, 3)
        self.check_hint(core, {"action": "reveal", "row": 0, "col": 5})

    def test_scan_clues_before_neighbors_in_row_order(self):
        core = MinesweeperCore(4, 5, 2)
        core.set_mines([(1, 4), (2, 1)])
        for pos in [(2, 1), (1, 4)]:
            core.toggle_flag(*pos)
        core.reveal(1, 0)
        core.reveal(0, 3)
        # (1, 0) 能推导出更靠左的 (0, 0)，但先扫描到的是 (0, 3)。
        self.check_hint(core, {"action": "reveal", "row": 0, "col": 2})

    def test_no_guess_or_peeking_even_with_a_wrong_flag(self):
        core = MinesweeperCore()
        core.set_mines([(0, 0)])
        self.check_hint(core, None)
        core.reveal(1, 1)
        self.check_hint(core, None)
        core.toggle_flag(2, 2)
        self.check_hint(core, {"action": "reveal", "row": 0, "col": 0})
        core.toggle_flag(0, 1)
        self.check_hint(core, None)
        core.reveal(0, 0)
        self.check_hint(core, None)


class UndoTests(unittest.TestCase):
    def test_first_click_restores_rng_and_preexisting_flag(self):
        core = MinesweeperCore(seed=123)
        initial = snapshot(core)
        core.toggle_flag(4, 5)
        before = snapshot(core)
        core.reveal(4, 4)
        board, opened = deepcopy((core.board, core.revealed))
        self.assertTrue(core.undo())
        self.assertEqual(snapshot(core), before)
        core.reveal(4, 4)
        self.assertEqual((core.board, core.revealed), (board, opened))
        self.assertTrue(core.undo())
        self.assertTrue(core.undo())
        self.assertFalse(core.undo())
        self.assertEqual(snapshot(core), initial)

    def test_chord_win_and_loss_each_undo_in_one_step(self):
        for flag in [(0, 0), (0, 1)]:
            with self.subTest(flag=flag):
                core = MinesweeperCore(4, 4, 1)
                core.set_mines([(0, 0)])
                core.reveal(1, 1)
                core.toggle_flag(*flag)
                before = snapshot(core)
                core.chord(1, 1)
                self.assertTrue(core.game_over)
                self.assertEqual(core.game_won, flag == (0, 0))
                self.assertIsNone(core.hint())
                finished = snapshot(core)
                core.toggle_flag(*flag)
                core.reveal(2, 2)
                core.chord(1, 1)
                self.assertEqual(snapshot(core), finished)
                self.assertTrue(core.undo())
                self.assertEqual(snapshot(core), before)

    def test_win_undo_removes_automatic_flags_and_loss_undo_hides_mines(self):
        core = MinesweeperCore(4, 4, 2)
        core.set_mines([(0, 0), (0, 1)])
        initial = snapshot(core)
        core.reveal(3, 3)
        self.assertTrue(core.game_won)
        self.assertTrue(core.undo())
        self.assertEqual(snapshot(core), initial)
        core.reveal(0, 1)
        self.assertEqual(core.exploded_mine, (0, 1))
        self.assertTrue(core.undo())
        self.assertEqual(snapshot(core), initial)

    def test_invalid_and_repeated_actions_have_no_side_effects(self):
        core = MinesweeperCore(1, 5, 2)
        core.set_mines([(0, 1), (0, 3)])
        core.reveal(0, 0)
        before = snapshot(core)
        core.chord(0, 0)  # 旗数不符
        core.chord(0, 4)
        core.reveal(0, 0)
        core.toggle_flag(0, 0)
        core.reveal(-1, 0)
        core.reveal(0, 1.5)
        core.toggle_flag(0, 5)
        core.chord(1, 0)
        core.elapsed()
        self.assertEqual(snapshot(core), before)
        core.toggle_flag(0, 1)
        before = snapshot(core)
        core.reveal(0, 1)
        core.chord(0, 0)  # 旗数相符但已没有可翻开的邻格
        self.assertEqual(snapshot(core), before)


if __name__ == "__main__":
    unittest.main()
