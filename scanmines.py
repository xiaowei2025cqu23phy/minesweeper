"""扫雷游戏 Pygame 图形版。

界面与交互（渲染层）与游戏逻辑（minesweeper_core.py）分离。
操作：
- 左键：翻开格子；点击已翻开的数字格触发连开（chord）；
- 右键：插旗 / 取消插旗；
- 1/2/3 或难度按钮：切换初级/中级/高级；R 或 Restart：重新开始。
"""

import sys

import pygame

from minesweeper_core import DIFFICULTIES, MinesweeperCore


class MinesweeperApp:
    """Pygame 图形界面。"""

    # 不同难度使用不同格子尺寸，保证窗口大小适中
    CELL_SIZES = {"Easy": 50, "Medium": 36, "Hard": 28}
    MARGIN = 24
    INFO_HEIGHT = 100
    FPS = 60

    COLORS = {
        "background": (240, 240, 240),
        "cell_hidden": (180, 180, 180),
        "cell_revealed": (210, 210, 210),
        "border": (120, 120, 120),
        "text": (20, 20, 20),
        "info_bg": (50, 50, 50),
        "info_text": (255, 255, 255),
        "status_win": (120, 220, 120),
        "status_lose": (255, 120, 120),
        "mine": (20, 20, 20),
        "mine_exploded_bg": (220, 60, 60),
        "flag": (220, 40, 40),
        "button": (0, 130, 0),
        "button_hover": (0, 180, 0),
        "button_difficulty": (70, 90, 130),
        "button_difficulty_active": (35, 55, 95),
    }

    NUMBER_COLORS = {
        1: (0, 0, 200),
        2: (0, 130, 0),
        3: (200, 0, 0),
        4: (0, 0, 110),
        5: (120, 0, 0),
        6: (0, 110, 110),
        7: (10, 10, 10),
        8: (110, 110, 110),
    }

    def __init__(self):
        pygame.init()
        self.clock = pygame.time.Clock()
        self.buttons = []  # [(pygame.Rect, callback)]
        self._apply_difficulty("Easy")

    # ---------- 初始化 ----------

    def _apply_difficulty(self, name):
        """切换难度并重建窗口。"""
        preset = DIFFICULTIES[name]
        self.difficulty = name
        self.cell_size = self.CELL_SIZES[name]
        self.core = MinesweeperCore(preset["rows"], preset["cols"], preset["mines"])

        self.window_width = self.cell_size * self.core.cols + self.MARGIN * 2
        self.window_height = (
            self.cell_size * self.core.rows + self.MARGIN * 2 + self.INFO_HEIGHT
        )
        self.screen = pygame.display.set_mode((self.window_width, self.window_height))
        pygame.display.set_caption("Minesweeper")
        self._build_fonts()
        self._number_surfaces = {}

    def _new_game(self):
        self.core.reset()
        self._number_surfaces = {}

    def _build_fonts(self):
        """按格子尺寸构建字体；优先中文字体，失败回退默认字体。"""
        number_size = max(14, int(self.cell_size * 0.55))
        info_size = max(16, int(self.cell_size * 0.4))
        status_size = max(22, int(self.cell_size * 0.6))

        def make_font(size, names):
            """尝试指定字体，全部失败时使用 pygame 内置字体。"""
            for name in names:
                try:
                    return pygame.font.SysFont(name, size)
                except Exception:
                    continue
            return pygame.font.Font(None, size)

        chinese_names = ["SimHei", "MicrosoftYaHei", "SimSun", "microsoftyahei", "simsun"]
        latin_names = ["arial", "calibri", "verdana"]
        self.font = make_font(info_size, chinese_names)
        self.number_font = make_font(number_size, latin_names)
        self.status_font = make_font(status_size, latin_names)

    def _number_surface(self, value):
        """缓存数字渲染结果，避免每帧重复渲染。"""
        surface = self._number_surfaces.get(value)
        if surface is None:
            surface = self.number_font.render(
                str(value), True, self.NUMBER_COLORS[value]
            )
            self._number_surfaces[value] = surface
        return surface

    # ---------- 事件处理 ----------

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False

            if event.type == pygame.MOUSEBUTTONDOWN:
                if self._handle_button_click(event.pos):
                    continue
                cell = self._cell_at(event.pos)
                if cell is None:
                    continue
                row, col = cell
                if event.button == 1:
                    if self.core.revealed[row][col]:
                        self.core.chord(row, col)
                    else:
                        self.core.reveal(row, col)
                elif event.button == 3:
                    self.core.toggle_flag(row, col)

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    self._new_game()
                elif event.key == pygame.K_1:
                    self._apply_difficulty("Easy")
                elif event.key == pygame.K_2:
                    self._apply_difficulty("Medium")
                elif event.key == pygame.K_3:
                    self._apply_difficulty("Hard")

        return True

    def _handle_button_click(self, pos):
        for rect, callback in self.buttons:
            if rect.collidepoint(pos):
                callback()
                return True
        return False

    def _cell_at(self, pos):
        x, y = pos
        col = (x - self.MARGIN) // self.cell_size
        row = (y - self.MARGIN - self.INFO_HEIGHT) // self.cell_size
        if self.core.in_bounds(row, col):
            return row, col
        return None

    # ---------- 绘制 ----------

    def draw(self):
        self.screen.fill(self.COLORS["background"])
        self._draw_info_bar()
        self._draw_grid()

    def _draw_info_bar(self):
        pygame.draw.rect(
            self.screen, self.COLORS["info_bg"], (0, 0, self.window_width, self.INFO_HEIGHT)
        )
        self.buttons = []

        # 信息文本
        text = (
            f"Mines: {self.core.mines_left()}   Steps: {self.core.steps}"
            f"   Time: {self.core.elapsed()}s"
        )
        surface = self.font.render(text, True, self.COLORS["info_text"])
        self.screen.blit(surface, (14, 12))

        # 状态文本
        if self.core.game_over:
            if self.core.game_won:
                status = "You Win!"
                color = self.COLORS["status_win"]
            else:
                status = "Game Over!"
                color = self.COLORS["status_lose"]
            status_surface = self.status_font.render(status, True, color)
            self.screen.blit(
                status_surface,
                (
                    (self.window_width - status_surface.get_width()) // 2,
                    8,
                ),
            )

        # Restart 按钮
        restart = pygame.Rect(self.window_width - 110, 10, 96, 30)
        self._draw_button(restart, "Restart", self._new_game)

        # 难度按钮（第二行，居中）
        names = ["Easy", "Medium", "Hard"]
        btn_w, btn_h, gap = 76, 26, 10
        total = len(names) * btn_w + (len(names) - 1) * gap
        x0 = (self.window_width - total) // 2
        y0 = self.INFO_HEIGHT - btn_h - 10
        for name in names:
            rect = pygame.Rect(x0, y0, btn_w, btn_h)
            active = name == self.difficulty
            color = (
                self.COLORS["button_difficulty_active"]
                if active
                else self.COLORS["button_difficulty"]
            )
            self._draw_button(
                rect, name, lambda n=name: self._apply_difficulty(n), color=color
            )
            x0 += btn_w + gap

    def _draw_button(self, rect, label, callback, color=None):
        color = color or self.COLORS["button"]
        hovered = rect.collidepoint(pygame.mouse.get_pos())
        if hovered:
            color = tuple(min(255, c + 30) for c in color)
        pygame.draw.rect(self.screen, color, rect, border_radius=5)
        label_surface = self.font.render(label, True, (255, 255, 255))
        self.screen.blit(
            label_surface,
            (
                rect.centerx - label_surface.get_width() // 2,
                rect.centery - label_surface.get_height() // 2,
            ),
        )
        self.buttons.append((rect, callback))

    def _draw_grid(self):
        for row in range(self.core.rows):
            for col in range(self.core.cols):
                self._draw_cell(row, col)

    def _draw_cell(self, row, col):
        x = self.MARGIN + col * self.cell_size
        y = self.INFO_HEIGHT + self.MARGIN + row * self.cell_size
        rect = pygame.Rect(x, y, self.cell_size, self.cell_size)
        half = self.cell_size // 2

        revealed = self.core.revealed[row][col]
        is_mine = (row, col) in self.core.mine_positions

        # 背景：踩中的雷用红色高亮
        if revealed and self.core.exploded_mine == (row, col):
            bg = self.COLORS["mine_exploded_bg"]
        elif revealed:
            bg = self.COLORS["cell_revealed"]
        else:
            bg = self.COLORS["cell_hidden"]
        pygame.draw.rect(self.screen, bg, rect)
        pygame.draw.rect(self.screen, self.COLORS["border"], rect, 1)

        if revealed:
            if is_mine:
                pygame.draw.circle(self.screen, self.COLORS["mine"], rect.center, half // 2)
                pygame.draw.rect(
                    self.screen,
                    self.COLORS["mine"],
                    (x + half // 4, y + half // 2 - 1, half * 3 // 2, 2),
                )
            elif self.core.board[row][col] > 0:
                number = self._number_surface(self.core.board[row][col])
                self.screen.blit(
                    number,
                    (
                        x + half - number.get_width() // 2,
                        y + half - number.get_height() // 2,
                    ),
                )
        elif self.core.flagged[row][col]:
            pole = (x + half // 3, y + half // 4)
            flag = (x + half // 3, y + half - half // 4)
            pygame.draw.line(self.screen, self.COLORS["border"], pole, flag, 2)
            pygame.draw.polygon(
                self.screen,
                self.COLORS["flag"],
                [
                    (x + half // 3, y + half // 4),
                    (x + half * 3 // 4, y + half // 2),
                    (x + half // 3, y + half * 3 // 4),
                ],
            )

    # ---------- 主循环 ----------

    def run(self):
        running = True
        while running:
            running = self.handle_events()
            self.draw()
            pygame.display.flip()
            self.clock.tick(self.FPS)
        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    MinesweeperApp().run()
