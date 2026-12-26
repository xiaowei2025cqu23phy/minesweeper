// Qt Widgets 离屏交互回归。可传入截图输出目录。
#include <QApplication>
#include <QDir>
#include <QTemporaryDir>
#include <cstdio>

#include "minesweeper_widget.h"

#define CHECK(expr) do { if (!(expr)) { \
    std::fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #expr); \
    return 1; \
} } while (false)

int main(int argc, char** argv)
{
    QApplication app(argc, argv);
    QTemporaryDir storage(QDir::current().filePath("qt-settings-XXXXXX"));
    CHECK(storage.isValid());
    app.setOrganizationName("ScanminesTests");
    app.setApplicationName("Widgets");
    QSettings::setDefaultFormat(QSettings::IniFormat);
    QSettings::setPath(QSettings::IniFormat, QSettings::UserScope, storage.path());

    console::MinesweeperWidget window;
    window.show();
    window.activateWindow();
    app.processEvents();
    auto* board = static_cast<console::BoardView*>(window.findChild<QWidget*>("board"));
    auto* undo = window.findChild<QAbstractButton*>("undo");
    auto* replay = window.findChild<QAbstractButton*>("replay");
    auto* hint = window.findChild<QAbstractButton*>("hint");
    const auto& g = window.state();
    CHECK(board && undo && replay && hint && board->hasFocus());
    const auto key = [&](int code, Qt::KeyboardModifiers modifiers = Qt::NoModifier) {
        QKeyEvent down(QEvent::KeyPress, code, modifiers);
        QKeyEvent up(QEvent::KeyRelease, code, modifiers);
        QApplication::sendEvent(board, &down);
        QApplication::sendEvent(board, &up);
    };
    const auto click = [&](int r, int c, Qt::MouseButton button = Qt::LeftButton) {
        const auto area = board->grid();
        const QPointF pos = area.topLeft() + QPointF(c + .5, r + .5) * (area.width() / g.cols);
        QMouseEvent press(QEvent::MouseButtonPress, pos, board->mapToGlobal(pos),
                          button, button, Qt::NoModifier);
        QApplication::sendEvent(board, &press);
    };
    const auto capture = [&](const char* name) {
        app.processEvents();
        return argc < 2 || window.grab().save(QDir(argv[1]).filePath(name));
    };
    CHECK(!undo->isEnabled() && g.cols == 9 && capture("easy.png"));
    key(Qt::Key_2);
    CHECK(g.rows == 16 && g.cols == 16);
    key(Qt::Key_H);
    CHECK(board->suggestion && capture("hint.png"));
    key(Qt::Key_3);
    CHECK(g.cols == 30 && !board->suggestion);
    CHECK(QRectF(board->rect()).contains(board->grid()));
    CHECK(board->grid().width() / 30 >= 24);
    key(Qt::Key_Left);
    key(Qt::Key_F);
    CHECK(g.flagged[8][14] && undo->isEnabled());
    key(Qt::Key_Z, Qt::ControlModifier);
    CHECK(!g.canUndo() && !g.flagged[8][14]);
    key(Qt::Key_Return);
    CHECK(g.timerStarted && g.revealed[8][14] && capture("hard.png"));
    const auto mines = g.board;
    const auto seed = g.seed;
    replay->click();
    CHECK(!g.timerStarted && !g.canUndo() && g.seed == seed);
    click(8, 14);
    CHECK(g.board == mines);
    window.resize(640, 510);
    CHECK(capture("compact.png"));
    CHECK(QRectF(board->rect()).contains(board->grid()));
    click(0, 29, Qt::RightButton);
    if (!g.revealed[0][29]) CHECK(g.flagged[0][29]);
    window.resize(1024, 720);
    int r = 0, c = 0;
    while (r < g.rows && g.board[r][c] != -1) {
        if (++c == g.cols) { c = 0; ++r; }
    }
    CHECK(r < g.rows);
    if (g.flagged[r][c]) click(r, c, Qt::RightButton);
    click(r, c);
    CHECK(g.gameOver && !g.gameWon && !hint->isEnabled() && capture("loss.png"));
    const auto steps = g.steps;
    key(Qt::Key_F);
    key(Qt::Key_Space);
    click(0, 0);
    CHECK(g.steps == steps);
    key(Qt::Key_U);
    CHECK(!g.gameOver && hint->isEnabled());
    key(Qt::Key_R);
    CHECK(!g.canUndo() && g.seed != seed);

    key(Qt::Key_1);
    key(Qt::Key_Space);
    for (int row = 0; row < g.rows; ++row)
        for (int col = 0; col < g.cols; ++col)
            if (!g.revealed[row][col] && g.board[row][col] != -1) click(row, col);
    CHECK(g.gameWon && undo->isEnabled() && capture("win.png"));
    QSettings records;
    CHECK(records.value("best/Easy", -1).toLongLong() == g.elapsedSeconds());
    CHECK(!records.contains("best/Hard"));
    undo->click();
    CHECK(!g.gameOver && !g.gameWon);
    return 0;
}
