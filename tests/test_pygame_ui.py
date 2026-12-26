"""用 SDL 虚拟设备测试 Pygame 事件、布局与绘制，无需进入主循环。"""

import os
import unittest
from unittest.mock import patch

try:
    import pygame
except ImportError:
    pygame = None
else:
    from scanmines import MinesweeperApp


@unittest.skipIf(pygame is None, "pygame 未安装")
class PygameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        drivers = patch.dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
        drivers.start()
        cls.addClassCleanup(drivers.stop)
        cls.addClassCleanup(pygame.quit)

    def setUp(self):
        self.app = MinesweeperApp()
        self.app.draw()
        pygame.event.clear()

    def send(self, kind, **attrs):
        pygame.event.post(pygame.event.Event(kind, **attrs))
        self.assertTrue(self.app.handle_events())
        self.app.draw()

    def key(self, key, mod=0):
        self.send(pygame.KEYDOWN, key=key, mod=mod)

    def click(self, pos, button=1):
        self.send(pygame.MOUSEBUTTONDOWN, pos=pos, button=button)
        self.send(pygame.MOUSEBUTTONUP, pos=pos, button=button)

    def test_hint_highlight_then_reveal_and_undo(self):
        app = self.app
        cell = app._cell_rect(4, 4)
        sample = (cell.centerx, cell.top + 5)
        original = app.screen.get_at(sample)
        self.assertFalse(app._enabled("undo"))
        self.key(pygame.K_h)
        self.assertNotEqual(app.screen.get_at(sample), original)
        self.assertEqual(app.hint, {"action": "reveal", "row": 4, "col": 4})
        self.assertFalse(app.core.can_undo())
        self.click(cell.center)
        self.assertTrue(app.core.revealed[4][4])
        self.assertIsNone(app.hint)
        self.assertTrue(app._enabled("undo"))
        self.key(pygame.K_z)
        self.assertEqual(app.core.steps, 1)
        self.key(pygame.K_z, pygame.KMOD_CTRL)
        self.assertFalse(app.core.mines_placed)
        self.assertFalse(app._enabled("undo"))

    def test_no_hint_then_flag_hint_is_advisory(self):
        app = self.app
        app.core.set_mines([(0, 1), (1, 0)])
        self.click(app._cell_rect(0, 0).center)
        self.click(app.buttons["hint"].center)
        self.assertEqual(app._feedback()[0],
                         app.tr("暂无可确定的下一步", "No certain move available"))
        self.click(app._cell_rect(1, 1).center)
        self.key(pygame.K_h)
        self.assertEqual(app.hint, {"action": "flag", "row": 0, "col": 1})
        self.assertEqual((app.core.flagged_count, app.core.steps), (0, 2))
        self.click(app._cell_rect(0, 1).center, 3)
        self.assertTrue(app.core.flagged[0][1])
        self.assertIsNone(app.hint)
        self.key(pygame.K_u)
        self.assertFalse(app.core.flagged[0][1])

    def test_chord_win_undo_loss_then_new_game(self):
        app = self.app
        core = app.core
        core.set_mines([(0, 0)])
        mine = app._cell_rect(0, 0).center
        number = app._cell_rect(1, 1).center
        self.click(number)
        self.click(mine, 3)
        self.click(number)
        self.assertTrue(core.game_won)
        self.assertFalse(app._enabled("hint"))
        self.click(app.buttons["undo"].center)
        self.assertFalse(core.game_over)
        self.key(pygame.K_u)
        self.click(mine)
        self.assertEqual(core.exploded_mine, (0, 0))
        self.click(app.buttons["undo"].center)
        self.assertFalse(core.game_over)
        self.click(mine)
        old_seed = core.seed
        self.click(app.buttons["new"].center)
        self.assertNotEqual(core.seed, old_seed)
        self.assertEqual(core.mines, 10)
        self.assertFalse(core.can_undo())

    def test_difficulty_and_grid_after_resize(self):
        app = self.app
        app.desktop = (1366, 768)
        for key, name in [(pygame.K_3, "Hard"), (pygame.K_2, "Medium"), (pygame.K_1, "Easy")]:
            self.key(key)
            self.assertEqual(app.difficulty, name)
            self.assertLessEqual(app.window_width, 1366)
            self.assertLessEqual(app.window_height, 668)
            self.assertGreaterEqual(app.cell_size, 30)
            for size in [(620, 720), (1024, 580), (320, 240), (1600, 900)]:
                with self.subTest(name=name, size=size):
                    self.send(pygame.VIDEORESIZE, size=size, w=size[0], h=size[1])
                    screen = app.screen.get_rect()
                    self.assertEqual(screen.size, size)
                    self.assertTrue(screen.contains(app.frame))
                    self.assertTrue(app.frame.contains(app.grid))
                    for rect in app.buttons.values():
                        self.assertTrue(screen.contains(rect))
                        self.assertFalse(rect.colliderect(app.frame))
                        self.assertEqual(len(rect.collidedictall(app.buttons, True)), 1)
                    self.assertIsNone(app._cell_at(app.grid.bottomright))
                    self.assertEqual(app._cell_at(app.grid.topleft), (0, 0))
                    r, c = app.core.rows - 1, app.core.cols - 1
                    self.click(app._cell_rect(r, c).center, 3)
                    self.assertTrue(app.core.flagged[r][c])
                    self.click(app.buttons["undo"].center)
                    self.assertFalse(app.core.flagged[r][c])

    def test_button_press_cancel_focus_and_shortcuts(self):
        app = self.app
        self.click(app.buttons["Hard"].center)
        self.assertEqual(app.difficulty, "Hard")
        seed = app.core.seed
        new = app.buttons["new"].center
        self.click(new, 3)
        self.send(pygame.MOUSEBUTTONDOWN, pos=new, button=1)
        self.assertEqual(app.pressed, "new")
        self.send(pygame.MOUSEBUTTONUP, pos=(0, 0), button=1)
        self.click(app.buttons["Hard"].center)
        self.assertEqual(app.core.seed, seed)
        self.key(pygame.K_r)
        self.assertNotEqual(app.core.seed, seed)
        self.key(pygame.K_TAB)
        self.assertEqual(app.focus, "Easy")
        self.key(pygame.K_RETURN)
        self.assertEqual(app.difficulty, "Easy")

    def test_builtin_font_fallback_and_exit(self):
        with patch("scanmines.font_path", return_value=None):
            self.app = MinesweeperApp()
            self.key(pygame.K_h)
            self.assertIn("Reveal", self.app._feedback()[0])
        pygame.event.post(pygame.event.Event(pygame.QUIT))
        self.assertFalse(self.app.handle_events())

    def test_progress_ignores_revealed_mines_after_loss(self):
        app = self.app
        app.core.set_mines([(0, 0), (0, 1)])
        app.core.reveal(0, 0)
        self.assertTrue(app.core.game_over)
        self.assertFalse(app.core.game_won)
        # revealed_count 只统计 open 过的格子（含踩中的雷）；其余雷只标记 revealed。
        self.assertEqual(app.core.revealed_count, 1)
        self.assertEqual(sum(app.core.revealed[0][:2]), 2)
        self.assertEqual(app._cleared_safe_count(), 0)
        app.draw()


if __name__ == "__main__":
    unittest.main()
