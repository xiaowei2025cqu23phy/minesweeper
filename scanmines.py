"""Scanmines 2.0 探测台。R 随机新局，U / Ctrl+Z 撤销，H 提示，1/2/3 切换难度。"""

import os
from functools import lru_cache
from pathlib import Path

import pygame

from minesweeper_core import DIFFICULTIES, MinesweeperCore


BG = "#0a111d"
PANEL = "#121f30"
LINE = "#27394e"
WHITE = "#e9f4ff"
MUTED = "#9cb1c9"
TEAL = "#49e4c1"
AMBER = "#ffbf60"
RED = "#ff7076"
INK = "#062624"

# 棋盘数字用矢量笔画绘制，不受系统字体影响。坐标范围为 0..32。
DIGITS = {
    1: [(10, 10), (17, 5), (17, 27), (10, 27), (24, 27)],
    2: [(9, 10), (10, 7), (13, 5), (19, 5), (23, 8), (23, 13),
        (9, 26), (9, 27), (24, 27)],
    3: [(9, 5), (23, 5), (15, 15), (20, 15), (23, 18), (23, 23),
        (19, 27), (12, 27), (9, 24)],
    4: [(21, 27), (21, 5), (18, 5), (7, 20), (25, 20)],
    5: [(23, 5), (10, 5), (9, 15), (19, 15), (23, 18), (23, 23),
        (19, 27), (12, 27), (9, 24)],
    6: [(21, 5), (16, 5), (11, 9), (9, 15), (9, 23), (13, 27),
        (19, 27), (23, 23), (23, 18), (19, 14), (14, 14), (9, 18)],
    7: [(8, 5), (24, 5), (13, 27)],
    8: [(12, 16), (9, 13), (9, 8), (12, 5), (20, 5), (23, 8),
        (23, 13), (20, 16), (12, 16), (9, 19), (9, 24), (12, 27),
        (20, 27), (23, 24), (23, 19), (20, 16)],
}
NUMBER_COLORS = (None, "#69baff", TEAL, "#ff907b", "#bb9cff",
                 AMBER, "#61dfef", "#f794d6", WHITE)


@lru_cache(maxsize=160)
def icon(name, color, size):
    """以统一的 32 单位网格绘制图标，再抗锯齿缩放。"""
    image = pygame.Surface((128, 128), pygame.SRCALPHA)

    def stroke(*points, width=2):
        points = [(x * 4, y * 4) for x, y in points]
        pygame.draw.lines(image, color, False, points, width * 4)
        for p in points:
            pygame.draw.circle(image, color, p, width * 2)

    def ring(x, y, radius, width=0):
        pygame.draw.circle(image, color, (4*x, 4*y), 4*radius, 4*width)

    if name in DIGITS:
        stroke(*DIGITS[name], width=4)
    elif name == "radar":
        ring(16, 16, 15, 2)
        ring(16, 16, 9, 1)
        ring(16, 16, 2)
        stroke((16, 16), (26, 6))
        ring(10, 22, 2)
        ring(23, 19, 2)
    elif name == "mine":
        ring(16, 16, 10)
        for start, end in [((2, 16), (30, 16)), ((16, 2), (16, 30)),
                           ((6, 6), (26, 26)), ((6, 26), (26, 6))]:
            stroke(start, end, width=3)
        pygame.draw.circle(image, "#101a29", (51, 50), 10)
    elif name in ("flag", "flag_hint"):
        stroke((9, 27), (9, 4), width=3)
        stroke((4, 28), (19, 28), width=3)
        if name == "flag":
            pygame.draw.polygon(image, color, [(36, 12), (116, 42), (36, 74)])
        else:
            stroke((9, 4), (28, 11), (9, 18))
    elif name == "time":
        ring(16, 16, 13, 3)
        stroke((16, 8), (16, 16), (22, 19))
    elif name == "steps":
        stroke((3, 23), (11, 15), (17, 21), (29, 8), width=3)
        stroke((20, 8), (29, 8), (29, 17), width=3)
    elif name == "hint":
        ring(16, 13, 10, 3)
        stroke((12, 25), (20, 25))
        stroke((14, 29), (18, 29))
    elif name == "undo":
        stroke((11, 5), (3, 13), (11, 21), width=3)
        stroke((3, 13), (19, 13), (25, 16), (28, 21), (28, 26), width=3)
    elif name == "new":
        stroke((4, 16), (28, 16), width=3)
        stroke((16, 4), (16, 28), width=3)
    elif name == "target":
        ring(16, 16, 10, 2)
        ring(16, 16, 2)
        for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            stroke((16+8*x, 16+8*y), (16+14*x, 16+14*y))
    return pygame.transform.smoothscale(image, (size, size))


def font_path(files, families, sample):
    """先直读 Windows 字体。系统字体枚举异常或缺字时尝试下一个候选。"""
    root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    for file in files:
        path = root / file
        if path.is_file():
            try:
                if all(pygame.font.Font(str(path), 15).metrics(sample)):
                    return str(path)
            except (OSError, pygame.error):
                continue
    for family in families:
        try:
            path = pygame.font.match_font(family)
            if path and all(pygame.font.Font(path, 15).metrics(sample)):
                return path
        except (TypeError, OSError, pygame.error):
            continue
    return None


class MinesweeperApp:
    """可缩放的探测台。棋盘、按钮均以最终像素矩形绘制和命中。"""

    CELL_SIZES = {"Easy": 56, "Medium": 32, "Hard": 30}
    FPS = 60

    def __init__(self):
        pygame.display.init()
        pygame.font.init()
        pygame.display.set_caption("SCANMINES  2.0")
        self.clock = pygame.time.Clock()
        desktop_sizes = pygame.display.get_desktop_sizes()
        self.desktop = desktop_sizes[0] if desktop_sizes else (1366, 768)
        self.fonts = {
            "cn": font_path(["msyh.ttc", "simhei.ttf", "simsun.ttc"],
                            ["Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC",
                             "WenQuanYi Zen Hei"], "探测仪撤销提示暂无可确定的下一步"),
            "bold": font_path(["segoeuib.ttf", "arialbd.ttf"],
                              ["Helvetica Neue", "DejaVu Sans"], "SCANMINES"),
            "mono": font_path(["consolab.ttf", "consola.ttf"],
                              ["Menlo", "DejaVu Sans Mono"], "0123456789:"),
        }
        self._apply_difficulty("Easy")

    def tr(self, chinese, english):
        return chinese if self.fonts["cn"] else english

    def _apply_difficulty(self, name):
        self.difficulty = name
        self.core = MinesweeperCore(**DIFFICULTIES[name])
        self._clear_hint()
        self.focus = None
        cell = self.CELL_SIZES[name]
        w, h = cell * self.core.cols + 368, 664
        dw, dh = self.desktop
        scale = min(max(1, dh / 1050), max(1, dw-48) / w, max(1, dh-104) / h)
        self._resize((round(w * scale), round(h * scale)))

    def _resize(self, size):
        self.screen = pygame.display.set_mode(
            (max(1, size[0]), max(1, size[1])), pygame.RESIZABLE
        )
        self._layout()

    def _layout(self):
        w, h = self.screen.get_size()
        self.window_width, self.window_height = w, h
        self.mouse = pygame.mouse.get_pos()
        self.pressed = None
        self._text.cache_clear()
        self._font.cache_clear()
        self._tile.cache_clear()

        # 横向放不下控制栏时，改为棋盘下方两列控制区。
        cell = self.CELL_SIZES[self.difficulty]
        wide_width = cell * self.core.cols + 368
        stacked = w / h < wide_width / 800
        if stacked:
            cell = {"Easy": 56, "Medium": 32, "Hard": 21}[self.difficulty]
        grid_w, grid_h = self.core.cols * cell, self.core.rows * cell
        width = max(592, grid_w + 80) if stacked else wide_width
        height = grid_h + 446 if stacked else 664
        self.scale = min(w / width, h / height)
        self.origin = ((w - width*self.scale) / 2, (h - height*self.scale) / 2)
        self.width, self.height = width, height
        frame_h = grid_h + 32 if stacked else 536
        frame_x = (width - grid_w - 32) / 2 if stacked else 24
        self.frame = self.rect(frame_x, 80, grid_w + 32, frame_h)
        self.cell_size = max(1, int(cell * self.scale))
        self.grid = pygame.Rect(0, 0, self.core.cols*self.cell_size,
                                self.core.rows*self.cell_size)
        self.grid.center = self.frame.center
        if stacked:
            x, y = width/2 - 274, 80 + frame_h + 14
            self.stats = (width/2 + 6, y)
            action_y = y + 166
        else:
            x, y = width - 292, 80
            self.stats = (x, 210)
            action_y = 504
        self.mode = (x, y)
        self.buttons = {
            name: self.rect(x+14+81*i, y+54, 78, 44)
            for i, name in enumerate(DIFFICULTIES)
        }
        self.buttons.update({
            "undo": self.rect(x, action_y, 128, 50),
            "hint": self.rect(x+140, action_y, 128, 50),
            "new": self.rect(x, action_y+62, 268, 50),
        })

    def px(self, length):
        return max(1, round(length * self.scale))

    def point(self, x, y):
        return (round(self.origin[0] + x*self.scale),
                round(self.origin[1] + y*self.scale))

    def rect(self, x, y, w, h):
        return pygame.Rect(self.point(x, y), (self.px(w), self.px(h)))

    def _cell_at(self, pos):
        if self.grid.collidepoint(pos):
            return ((pos[1] - self.grid.top) // self.cell_size,
                    (pos[0] - self.grid.left) // self.cell_size)
        return None

    def _cell_rect(self, row, col):
        s = self.cell_size
        return pygame.Rect(self.grid.x + col*s, self.grid.y + row*s, s, s)

    # ---------- 操作 ----------

    def _enabled(self, name):
        if name == "undo":
            return self.core.can_undo()
        if name == "hint":
            return not self.core.game_over
        return name != self.difficulty

    def _button_at(self, pos):
        return next((name for name, rect in self.buttons.items()
                     if rect.collidepoint(pos) and self._enabled(name)), None)

    def _clear_hint(self):
        self.hint = None
        self.hint_requested = False

    def _new_game(self):
        self.core.reset(**DIFFICULTIES[self.difficulty])
        self._clear_hint()

    def _activate(self, name):
        if not self._enabled(name):
            return
        if name in DIFFICULTIES:
            self._apply_difficulty(name)
        elif name == "new":
            self._new_game()
        elif name == "undo":
            if self.core.undo():
                self._clear_hint()
        elif name == "hint":
            self.hint = self.core.hint()
            self.hint_requested = True
        if not self._enabled(self.focus):
            self.focus = None

    def _play(self, cell, button):
        r, c = cell
        steps = self.core.steps
        if button == 3:
            self.core.toggle_flag(r, c)
        elif self.core.revealed[r][c]:
            self.core.chord(r, c)
        else:
            self.core.reveal(r, c)
        if steps != self.core.steps:
            self._clear_hint()

    def _key(self, event):
        key = event.key
        mod = getattr(event, "mod", 0)
        shortcuts = {
            pygame.K_r: "new", pygame.K_u: "undo", pygame.K_h: "hint",
            pygame.K_1: "Easy", pygame.K_2: "Medium", pygame.K_3: "Hard",
        }
        if key == pygame.K_z and mod & pygame.KMOD_CTRL:
            self._activate("undo")
        elif key in shortcuts:
            self._activate(shortcuts[key])
        elif key == pygame.K_TAB:
            names = [n for n in self.buttons if self._enabled(n)]
            if mod & pygame.KMOD_SHIFT:
                names.reverse()
            i = names.index(self.focus) + 1 if self.focus in names else 0
            self.focus = names[i % len(names)]
        elif key in (pygame.K_RETURN, pygame.K_SPACE) and self.focus:
            self._activate(self.focus)
        elif key == pygame.K_ESCAPE:
            self.focus = None
            self._clear_hint()

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.VIDEORESIZE:
                if self.screen.get_size() != event.size:
                    self._resize(event.size)
                else:
                    self._layout()
            elif event.type == pygame.WINDOWSIZECHANGED:
                self._layout()
            elif event.type in (pygame.WINDOWFOCUSLOST, pygame.WINDOWLEAVE):
                self.pressed = None
                self.mouse = (-1, -1)
            elif event.type == pygame.KEYDOWN:
                self.pressed = None
                self._key(event)
            elif event.type == pygame.MOUSEMOTION:
                self.mouse = event.pos
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
                self.mouse = event.pos
                self.focus = None
                self.pressed = self._button_at(event.pos) if event.button == 1 else None
                cell = self._cell_at(event.pos)
                if cell is not None:
                    self._play(cell, event.button)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self.mouse = event.pos
                if self.pressed and self.pressed == self._button_at(event.pos):
                    self._activate(self.pressed)
                self.pressed = None
        return True

    # ---------- 文本与控件 ----------

    @lru_cache(maxsize=48)
    def _font(self, family, size):
        return pygame.font.Font(self.fonts[family], size)

    @lru_cache(maxsize=192)
    def _text(self, text, family, size, color):
        return self._font(family, size).render(text, True, color)

    def label(self, text, pos, size=16, color=WHITE, family="cn",
              align="center", limit=None):
        surface = self._text(text, family, self.px(size), color)
        if limit and surface.get_width() > self.px(limit):
            height = max(1, round(surface.get_height()*self.px(limit)/surface.get_width()))
            surface = pygame.transform.smoothscale(surface, (self.px(limit), height))
        self.screen.blit(surface, surface.get_rect(**{align: pos}))

    def symbol(self, name, center, size, color):
        surface = icon(name, color, self.px(size))
        self.screen.blit(surface, surface.get_rect(center=center))

    def box(self, rect, color, radius=12, border=None):
        pygame.draw.rect(self.screen, color, rect, border_radius=self.px(radius))
        if border:
            pygame.draw.rect(self.screen, border, rect, self.px(1), self.px(radius))

    def _status(self):
        if self.core.game_won:
            return self.tr("排雷成功", "CLEARED"), TEAL
        if self.core.game_over:
            return self.tr("触雷失败", "DETONATED"), RED
        if self.core.mines_placed:
            return self.tr("进行中", "SCANNING"), TEAL
        return self.tr("准备就绪", "READY"), TEAL

    def _draw_header(self):
        self.symbol("radar", self.point(44, 40), 40, TEAL)
        self.label("SCANMINES", self.point(78, 39), 29, WHITE, "bold", "midleft", 174)
        self.box(self.rect(261, 28, 44, 24), "#143b3e", 6)
        self.label("2.0", self.point(283, 41), 16, TEAL, "mono")
        status, color = self._status()
        x = self.width - 152
        self.box(self.rect(x, 22, 128, 36), PANEL, 18, LINE)
        pygame.draw.circle(self.screen, color, self.point(x+21, 40), self.px(4))
        self.label(status, self.point(x+72, 39), 15, color, limit=88)
        wave = [(0, 0), (18, 0), (23, -5), (29, 7), (36, -14), (43, 12),
                (48, -4), (51, 0), (70, 0)]
        pygame.draw.lines(self.screen, color, False,
                          [self.point(x-90+i, 40+j) for i, j in wave], self.px(2))

    def _draw_stats(self):
        x, y = self.stats
        self.box(self.rect(x, y, 268, 278), PANEL, 15, LINE)
        seconds = self.core.elapsed()
        metrics = (
            ("mine", self.tr("剩余雷数", "Mines"), f"{self.core.mines_left():02}", AMBER),
            ("steps", self.tr("操作步数", "Moves"), f"{self.core.steps:02}", WHITE),
            ("time", self.tr("用时", "Time"), f"{seconds//60:02}:{seconds%60:02}", WHITE),
        )
        for i, (name, title, value, color) in enumerate(metrics):
            cy = y + 38 + 65*i
            self.symbol(name, self.point(x+32, cy), 22, AMBER if i == 0 else MUTED)
            self.label(title, self.point(x+54, cy-1), 15, MUTED, align="midleft")
            self.label(value, self.point(x+246, cy+2), 31, color, "mono", "midright", 113)
            self.box(self.rect(x+20, cy+32, 226, 1), LINE, 0)

        total = self.core.rows*self.core.cols - self.core.mines
        cleared = self._cleared_safe_count()
        progress = min(1, cleared / max(1, total))
        self.label(self.tr("探测进度", "Progress"), self.point(x+20, y+228),
                   14, MUTED, align="midleft")
        self.label(f"{cleared} / {total}", self.point(x+246, y+230),
                   17, TEAL, "mono", "midright")
        self.box(self.rect(x+20, y+251, 226, 6), LINE, 3)
        if progress:
            self.box(self.rect(x+20, y+251, 226*progress, 6), TEAL, 3)

    def _cleared_safe_count(self):
        """只统计已翻开的安全格；失败时被揭示的地雷不计入进度。"""
        return sum(
            1
            for r in range(self.core.rows)
            for c in range(self.core.cols)
            if self.core.revealed[r][c] and self.core.board[r][c] != -1
        )

    def _draw_controls(self):
        x, y = self.mode
        self.box(self.rect(x, y, 268, 114), PANEL, 15, LINE)
        self.label(self.tr("难度选择", "Difficulty"), self.point(x+20, y+27),
                   15, MUTED, align="midleft")
        self.label(f"{self.core.rows} x {self.core.cols}",
                   self.point(x+248, y+29), 17, MUTED, "mono", "midright")
        for name, rect in self.buttons.items():
            active = name == self.difficulty
            enabled = self._enabled(name)
            hover = enabled and rect.collidepoint(self.mouse)
            down = hover and self.pressed == name
            if active:
                bg, fg, edge = "#174441", TEAL, TEAL
            elif not enabled:
                bg, fg, edge = "#101b29", "#596c80", "#1e2c3d"
            elif name == "new":
                bg = "#33bea4" if down else "#79f0d5" if hover else TEAL
                fg, edge = INK, None
            else:
                bg = "#132b39" if down else "#294258" if hover else "#1d3045"
                fg, edge = WHITE, TEAL if hover else "#31465e"
            self.box(rect, bg, 9, edge)
            if self.focus == name:
                pygame.draw.rect(self.screen, WHITE, rect.inflate(self.px(7), self.px(7)),
                                 self.px(2), self.px(12))
            cx, cy = rect.center
            if down:
                cy += self.px(2)
            if name in DIFFICULTIES:
                self.label(name, (cx, cy), 16, fg, "bold", limit=68)
                continue
            title, key = {
                "undo": (self.tr("撤销", "Undo"), "U"),
                "hint": (self.tr("提示", "Hint"), "H"),
                "new": (self.tr("随机新局", "New game"), "R"),
            }[name]
            main = name == "new"
            symbol_color = AMBER if name == "hint" and enabled else fg
            self.symbol(name, (cx-self.px(51 if main else 41), cy), 21, symbol_color)
            self.label(title, (cx+self.px(11) if main else cx-self.px(2), cy-self.px(1)),
                       17 if main else 16, fg, limit=90 if main else 47)
            cap = pygame.Rect(0, 0, self.px(22), self.px(23))
            cap.center = (rect.right-self.px(23), cy)
            self.box(cap, "#66efd0" if main else bg, 5, "#2cb598" if main else edge)
            self.label(key, cap.center, 15, fg, "mono")

    def _feedback(self):
        if self.core.game_over:
            return (self.tr("U 撤销上一步    /    R 随机新局", "U  Undo    /    R  New game"),
                    self._status()[1])
        if self.hint:
            reveal = self.hint["action"] == "reveal"
            verb = self.tr("建议翻开", "Reveal") if reveal else self.tr("建议插旗", "Flag")
            r, c = self.hint["row"] + 1, self.hint["col"] + 1
            return f"{verb}    {self.tr(f'第 {r} 行  第 {c} 列', f'Row {r}   Col {c}')}", AMBER
        if self.hint_requested:
            return self.tr("暂无可确定的下一步", "No certain move available"), AMBER
        return (self.tr("左键 翻开 / 连开      右键 插旗", "Left  Reveal / Chord     Right  Flag"),
                MUTED)

    def _draw_footer(self):
        message, color = self._feedback()
        y = self.height - 24
        self.symbol("target", self.point(36, y), 20, color)
        self.label(message, self.point(58, y-1), 15, color, align="midleft", limit=340)
        cell = self._cell_at(self.mouse)
        coords = "R --   C --" if cell is None else f"R {cell[0]+1:02}   C {cell[1]+1:02}"
        self.label(coords, self.point(self.width-24, y+1), 16,
                   TEAL if cell else MUTED, "mono", "midright")

    # ---------- 棋盘 ----------

    @lru_cache(maxsize=16)
    def _tile(self, revealed, hover, exploded, suggested):
        size = self.cell_size
        surface = pygame.Surface((size, size))
        surface.fill("#0a1421")
        gap = 4 if size >= 46 else 2 if size >= 24 else 1
        rect = surface.get_rect().inflate(-gap, -gap) if size > gap else surface.get_rect()
        radius = max(1, size // 7)
        fill, edge = ("#101e2d", "#192b3d") if revealed else ("#23394f", "#304b64")
        if hover:
            fill, edge = "#23505a", TEAL
        if exploded:
            fill, edge = "#912f41", RED
        if suggested:
            fill, edge = "#624b26", AMBER
        pygame.draw.rect(surface, fill, rect, border_radius=radius)
        pygame.draw.rect(surface, edge, rect, max(1, size//16) if suggested or hover else 1,
                         radius)
        if not (revealed or hover or suggested) and size >= 14:
            pygame.draw.line(surface, "#415d77", (rect.left+radius, rect.top),
                             (rect.right-radius-1, rect.top))
            pygame.draw.circle(surface, "#415c75", rect.center, max(1, size//24))
        return surface

    def _draw_grid(self):
        self.box(self.frame, "#0a1421", 16, LINE)
        # 扫描框四角随棋盘缩放。
        for dx, dy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            x = self.frame.left+self.px(8) if dx > 0 else self.frame.right-self.px(8)
            y = self.frame.top+self.px(8) if dy > 0 else self.frame.bottom-self.px(8)
            pygame.draw.lines(self.screen, "#408d8b", False,
                              [(x+dx*self.px(16), y), (x, y), (x, y+dy*self.px(16))],
                              self.px(2))
        hover = None if self.core.game_over else self._cell_at(self.mouse)
        suggestion = (self.hint["row"], self.hint["col"]) if self.hint else None
        size = max(1, round(self.cell_size * 0.65))
        for r in range(self.core.rows):
            for c in range(self.core.cols):
                pos = r, c
                rect = self._cell_rect(r, c)
                revealed = self.core.revealed[r][c]
                exploded = pos == self.core.exploded_mine
                tile = self._tile(revealed, pos == hover, exploded, pos == suggestion)
                self.screen.blit(tile, rect)
                if revealed:
                    value = self.core.board[r][c]
                    if value == -1:
                        glyph = icon("mine", WHITE if exploded else RED, size)
                    elif value > 0:
                        glyph = icon(value, NUMBER_COLORS[value], size)
                    else:
                        continue
                elif self.core.flagged[r][c]:
                    glyph = icon("flag", AMBER, size)
                elif pos == suggestion:
                    glyph = icon("target" if self.hint["action"] == "reveal" else "flag_hint",
                                 AMBER, size)
                else:
                    continue
                self.screen.blit(glyph, glyph.get_rect(center=rect.center))

    def draw(self):
        if self.screen.get_size() != (self.window_width, self.window_height):
            self._layout()
        self.screen.fill(BG)
        self._draw_header()
        self._draw_grid()
        self._draw_stats()
        self._draw_controls()
        self._draw_footer()

    def run(self):
        try:
            while self.handle_events():
                self.draw()
                pygame.display.flip()
                self.clock.tick(self.FPS)
        finally:
            pygame.quit()


if __name__ == "__main__":
    MinesweeperApp().run()
