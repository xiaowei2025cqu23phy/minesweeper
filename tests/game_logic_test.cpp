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
    g.reveal(4, 4);
    g.reveal(0, 0);
    long long frozen = g.elapsedSeconds();
    CHECK(g.elapsedSeconds() == frozen);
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

    if (failures > 0) {
        std::printf("%d FAILURES\n", failures);
        return 1;
    }
    std::printf("ALL C++ LOGIC TESTS PASSED\n");
    return 0;
}
