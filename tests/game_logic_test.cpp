// GameLogic 单元测试（不依赖 Qt，可直接用 g++ 编译运行）
#include "../cpp-minesweeper/qt-minesweeper/game_logic.h"

#include <cstdio>
#include <vector>

static int failures = 0;

#define CHECK(cond)                                                       \
    do {                                                                  \
        if (!(cond)) {                                                    \
            ++failures;                                                   \
            std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);   \
        }                                                                 \
    } while (0)

static int countMines(const GameLogic& g)
{
    int n = 0;
    for (int r = 0; r < g.rows; ++r)
        for (int c = 0; c < g.cols; ++c)
            if (g.board[r][c] == -1) ++n;
    return n;
}

static void testFirstClickSafety()
{
    GameLogic g;
    g.reset(9, 9, 10);
    g.reveal(4, 4);
    CHECK(g.minesPlaced);
    CHECK(!g.gameOver);
    for (int r = 3; r <= 5; ++r)
        for (int c = 3; c <= 5; ++c)
            CHECK(g.board[r][c] != -1);
    CHECK(countMines(g) == g.mines);

    GameLogic corner;
    corner.reset(9, 9, 10);
    corner.reveal(0, 0);
    for (int r = 0; r <= 1; ++r)
        for (int c = 0; c <= 1; ++c)
            CHECK(corner.board[r][c] != -1);
}

static void testFlagNotRevealedByFlood()
{
    GameLogic g;
    g.reset(5, 5, 1);
    g.setMines({{0, 0}});
    g.toggleFlag(2, 3);
    g.reveal(4, 4);
    CHECK(g.flagged[2][3]);
    CHECK(!g.revealed[2][3]);
}

static void testWin()
{
    GameLogic g;
    g.reset(3, 3, 1);
    g.setMines({{2, 2}});
    g.reveal(0, 0);
    CHECK(g.gameWon);
    CHECK(g.gameOver);
    CHECK(g.flagged[2][2]);
    CHECK(g.minesLeft() == 0);
}

static void testLoss()
{
    GameLogic g;
    g.reset(5, 5, 2);
    g.setMines({{0, 0}, {0, 1}});
    g.reveal(0, 0);
    CHECK(g.gameOver);
    CHECK(!g.gameWon);
    CHECK(g.explodedRow == 0 && g.explodedCol == 0);
    CHECK(g.revealed[0][1]);

    int before = g.steps;
    g.toggleFlag(4, 4);
    g.reveal(4, 4);
    g.chord(4, 4);
    CHECK(g.steps == before);
    CHECK(!g.revealed[4][4]);
}

static void testChord()
{
    GameLogic g;
    g.reset(5, 5, 2);
    g.setMines({{0, 0}, {0, 1}});
    g.reveal(1, 1);  // 数字 2
    g.toggleFlag(0, 0);
    g.toggleFlag(0, 1);
    int before = g.steps;
    g.chord(1, 1);
    CHECK(g.steps == before + 1);
    CHECK(g.revealed[2][0]);
    CHECK(!g.revealed[0][0]);  // 已插旗的雷保持隐藏

    // 旗帜数不匹配时无动作
    GameLogic g2;
    g2.reset(5, 5, 2);
    g2.setMines({{0, 0}, {0, 1}});
    g2.reveal(1, 1);
    g2.toggleFlag(0, 0);
    before = g2.steps;
    g2.chord(1, 1);
    CHECK(g2.steps == before);
    CHECK(!g2.revealed[2][0]);
}

static void testTimerFreezes()
{
    GameLogic g;
    g.reset(5, 5, 1);
    g.setMines({{0, 0}});
    g.toggleFlag(0, 0);
    CHECK(!g.timerStarted && g.elapsedSeconds() == 0);
    g.reveal(1, 1);
    CHECK(g.timerStarted && !g.gameOver);
    g.startTime -= std::chrono::seconds(42);
    const auto start = g.startTime;
    const auto end = g.endTime;
    g.chord(1, 1);
    CHECK(g.gameWon && g.elapsedSeconds() >= 42);
    const auto frozen = g.elapsedSeconds();
    g.endTime -= std::chrono::seconds(10);
    CHECK(g.elapsedSeconds() == frozen - 10);
    CHECK(g.undo());
    CHECK(g.timerStarted && g.startTime == start && g.endTime == end);
    CHECK(!g.gameOver && !g.gameWon && g.revealedCount == 1);
    CHECK(g.undo() && !g.timerStarted && g.elapsedSeconds() == 0);
    CHECK(g.steps == 1 && g.flaggedCount == 1);
    CHECK(g.undo() && !g.canUndo() && !g.flaggedCount);
}

static void testBoundsAndCap()
{
    GameLogic g;
    g.reset(2, 2, 99);
    CHECK(g.mines == 3);
    g.reveal(-1, 5);
    g.toggleFlag(99, 99);
    g.chord(-1, -1);
    CHECK(g.steps == 0);
    CHECK(!g.gameOver);
    CHECK(!g.canUndo());
    g.reveal(0, 0);
    CHECK(g.mines == 0 && countMines(g) == 0);
    CHECK(g.gameWon && g.revealedCount == 4);
    CHECK(g.undo() && g.mines == 3 && !g.minesPlaced && !g.gameWon);
    g.reset(3, 4, 99);
    g.reveal(1, 1);
    CHECK(g.mines == 3 && countMines(g) == 3);
    CHECK(g.revealedCount == 9 && g.gameWon && g.flaggedCount == 3);
    g.reset(-3, 0, -1);
    CHECK(g.rows == 1 && g.cols == 1 && g.mines == 0);
    g.reveal(0, 0);
    CHECK(g.gameWon);
}

static void testSeedAndReplay()
{
    GameLogic g, other;
    const auto initial = g.seed;
    g.reset(9, 9, 10);
    CHECK(initial && g.seed && initial != g.seed);
    for (std::uint64_t seed : {0ULL, 0xfedcba9876543210ULL}) {
        g.resetSeeded(16, 30, 99, seed);
        other.resetSeeded(16, 30, 99, seed);
        CHECK(!g.canUndo() && g.seed == seed);
        g.toggleFlag(0, 1);
        const auto before = g.startTime;
        CHECK(g.hint().has_value());
        g.reveal(7, 4);
        other.toggleFlag(0, 1);
        other.reveal(7, 4);
        CHECK(g.board == other.board && g.revealed == other.revealed);
        CHECK(g.undo());
        CHECK(g.steps == 1 && g.flagged[0][1] && g.flaggedCount == 1);
        CHECK(!g.minesPlaced && countMines(g) == 0 && g.revealedCount == 0);
        CHECK(g.seed == seed && !g.timerStarted && g.startTime == before);
        g.reveal(7, 4);
        CHECK(g.board == other.board && g.revealed == other.revealed);
        CHECK(g.undo() && g.undo() && !g.undo());
        CHECK(g.steps == 0 && !g.flagged[0][1]);
    }
    other.reset(9, 9, 10);
    CHECK(!other.canUndo());
}

static void testSetMines()
{
    GameLogic g;
    g.setMines({{0, 0}});
    g.reveal(1, 1);
    g.toggleFlag(0, 0);
    g.setMines({{0, 0}, {0, 0}, {2, 2}, {-1, 0}, {9, 0}, {0, -1}, {0, 9}});
    CHECK(g.minesPlaced && g.mines == 2 && countMines(g) == 2);
    CHECK(g.minesLeft() == 1 && g.board[1][1] == 2);
    CHECK(g.revealed[1][1] && g.flagged[0][0] && g.steps == 2);
    CHECK(!g.canUndo() && !g.undo());
    g.reset(3, 3, 7);
    g.setMines({{4, 4}});
    g.reveal(1, 1);
    CHECK(g.gameWon && g.mines == 0 && g.revealedCount == 9);
}

static bool suggests(const GameLogic& g, const char* action, int row, int col)
{
    const auto h = g.hint();
    return h && h->action == action && h->row == row && h->col == col;
}

static void testHints()
{
    GameLogic g;
    g.reset(2, 2, 1);
    CHECK(suggests(g, "reveal", 1, 1) && !g.canUndo());
    g.toggleFlag(1, 1);
    g.toggleFlag(0, 0);
    CHECK(suggests(g, "reveal", 0, 1));
    g.toggleFlag(0, 1);
    g.toggleFlag(1, 0);
    CHECK(!g.hint() && !g.timerStarted && g.steps == 4);

    g.reset(3, 3, 1);
    g.setMines({{0, 0}});
    CHECK(!g.hint());
    g.reveal(1, 1);
    CHECK(!g.hint()); // 不根据隐藏雷的位置猜测
    g.toggleFlag(2, 2);
    CHECK(suggests(g, "reveal", 0, 0)); // 信任玩家的旗，即使它插错了
    g.toggleFlag(0, 1);
    CHECK(!g.hint()); // 旗数过多

    g.reset(1, 7, 3);
    g.setMines({{0, 0}, {0, 3}, {0, 6}});
    g.reveal(0, 1);
    g.reveal(0, 2);
    CHECK(suggests(g, "flag", 0, 0));
    g.reveal(0, 4);
    g.toggleFlag(0, 3);
    const auto before = g;
    CHECK(suggests(g, "reveal", 0, 5)); // 后面的安全格优先于前面的雷
    CHECK(suggests(g, "reveal", 0, 5));
    CHECK(g.board == before.board && g.revealed == before.revealed && g.flagged == before.flagged);
    CHECK(g.startTime == before.startTime && g.endTime == before.endTime && g.steps == 4);
    CHECK(g.undo() && g.steps == 3 && g.flaggedCount == 0);
    g.reveal(0, 0);
    CHECK(!g.hint());
}

static void testUndoAndInvalidMoves()
{
    GameLogic g;
    g.reset(1, 7, 3);
    g.setMines({{0, 0}, {0, 3}, {0, 6}});
    g.chord(0, 0);
    g.toggleFlag(0, 0);
    g.reveal(0, 0);
    g.reveal(0, 1);
    g.toggleFlag(0, 1);
    g.reveal(0, 1);
    g.chord(0, 1);
    g.chord(0, 1); // 已无可翻开的邻格
    CHECK(g.steps == 3 && !g.gameOver);
    CHECK(g.undo() && !g.revealed[0][2] && g.steps == 2);
    CHECK(g.undo() && !g.timerStarted && g.steps == 1);
    CHECK(g.undo() && !g.undo());

    g.reveal(0, 1);
    g.chord(0, 1); // 旗数不符
    g.toggleFlag(0, 2);
    g.chord(0, 1); // 错旗引爆
    CHECK(g.gameOver && !g.gameWon && g.explodedCol == 0 && g.revealed[0][6]);
    g.reveal(0, 5);
    g.toggleFlag(0, 5);
    g.chord(0, 1);
    CHECK(g.undo() && !g.gameOver && g.explodedCol == -1 && g.explodedRow == -1);
    CHECK(g.revealedCount == 1 && !g.revealed[0][6] && g.flagged[0][2]);
    CHECK(g.undo() && g.undo() && !g.canUndo());

    g.reset(3, 3, 1);
    g.setMines({{0, 0}});
    g.reveal(2, 2);
    CHECK(g.gameWon && !g.hint());
    CHECK(g.undo() && !g.gameWon && !g.gameOver && g.minesPlaced);
    CHECK(g.flaggedCount == 0 && !g.flagged[0][0] && !g.revealedCount);
    g.reveal(0, 0);
    CHECK(g.gameOver && !g.gameWon && g.undo() && !g.canUndo());
}

int main()
{
    testFirstClickSafety();
    testFlagNotRevealedByFlood();
    testWin();
    testLoss();
    testChord();
    testTimerFreezes();
    testBoundsAndCap();
    testSeedAndReplay();
    testSetMines();
    testHints();
    testUndoAndInvalidMoves();

    if (failures > 0) {
        std::printf("%d FAILURES\n", failures);
        return 1;
    }
    std::printf("ALL C++ LOGIC TESTS PASSED\n");
    return 0;
}
