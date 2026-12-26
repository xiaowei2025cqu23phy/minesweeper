#pragma once

#include "board_view.h"

#include <QHBoxLayout>
#include <QSettings>
#include <QShortcut>
#include <QTimer>
#include <QVBoxLayout>
#include <array>

namespace console {
struct Difficulty {
    const char* name;
    const char* label;
    int rows, cols, mines;
};

inline constexpr Difficulty levels[] = {
    {"Easy",   "初级  Easy",    9,  9, 10},
    {"Medium", "中级  Medium", 16, 16, 40},
    {"Hard",   "高级  Hard",   16, 30, 99}
};

inline QString duration(qint64 seconds)
{
    if (seconds < 0) return "--:--";
    return QString("%1:%2").arg(seconds / 60, 2, 10, QChar('0'))
                           .arg(seconds % 60, 2, 10, QChar('0'));
}

class MinesweeperWidget final : public QWidget {
public:
    MinesweeperWidget()
    {
        setWindowTitle("SCANMINES  /  扫雷");
        setMinimumSize(640, 510);
        resize(1024, 720);
        QPixmap logo(64, 64);
        logo.fill(Qt::transparent);
        QPainter painter(&logo);
        painter.setRenderHint(QPainter::Antialiasing);
        symbol(painter, Symbol::Radar, {32, 32}, 64, accent);
        painter.end();
        setWindowIcon(QIcon(logo));

        auto* layout = new QVBoxLayout(this);
        layout->setContentsMargins(24, 18, 24, 20);
        layout->setSpacing(0);
        auto* header = new QHBoxLayout;
        layout->addLayout(header);
        header->addStretch();
        header->setSpacing(6);
        for (int i = 0; i < int(modes.size()); ++i) {
            auto* mode = new Control(levels[i].label, Symbol::Radar);
            modes[i] = mode;
            mode->setObjectName(levels[i].name);
            mode->setCheckable(true);
            mode->setToolTip(QString("%1 × %2 · %3 雷   [%4]").arg(levels[i].rows)
                              .arg(levels[i].cols).arg(levels[i].mines).arg(i + 1));
            header->addWidget(mode);
            auto choose = [this, i] {
                if (i != level) start(i);
                modes[i]->setChecked(true);
                board->setFocus();
            };
            connect(mode, &QAbstractButton::clicked, this, choose);
            shortcut(Qt::Key_1 + i, choose);
        }

        layout->addSpacing(16 + hudHeight + 14 + statusHeight);
        board = new BoardView(game);
        board->setObjectName("board");
        board->play = [this](int r, int c, bool flag) {
            const int steps = game.steps;
            if (flag) game.toggleFlag(r, c);
            else if (game.revealed[r][c]) game.chord(r, c);
            else game.reveal(r, c);
            if (steps == game.steps) return;

            if (game.gameWon && (best < 0 || game.elapsedSeconds() < best)) {
                best = game.elapsedSeconds();
                settings.setValue(bestKey(), best);
                record = true;
            }
            refresh();
        };
        layout->addWidget(board, 1);
        layout->addSpacing(14);
        auto* actions = new QHBoxLayout;
        layout->addLayout(actions);
        actions->setSpacing(8);
        undoButton = new Control("撤销", Symbol::Undo, "U");
        undoButton->setObjectName("undo");
        undoButton->setToolTip("撤销上一步  U / Ctrl+Z");
        hintButton = new Control("提示", Symbol::Hint, "H");
        hintButton->setObjectName("hint");
        auto* replay = new Control("重开同局", Symbol::Replay);
        replay->setObjectName("replay");
        replay->setToolTip("保留种子，首击同一格可复现雷区");
        auto* fresh = new Control("新局", Symbol::Plus, "R");
        fresh->setObjectName("new");
        actions->addWidget(undoButton);
        actions->addWidget(hintButton);
        actions->addStretch();
        actions->addWidget(replay);
        actions->addWidget(fresh);

        auto undo = [this] {
            if (game.undo()) refresh();
        };
        auto hint = [this] {
            if (game.gameOver) return;
            board->selectHint();
            asked = true;
            board->setFocus();
            board->update();
            update();
        };
        auto newGame = [this] { start(level); };
        connect(undoButton, &QAbstractButton::clicked, this, undo);
        connect(hintButton, &QAbstractButton::clicked, this, hint);
        connect(replay, &QAbstractButton::clicked, this, [this] { start(level, true); });
        connect(fresh, &QAbstractButton::clicked, this, newGame);
        shortcut(Qt::Key_R, newGame);
        shortcut(Qt::Key_U, undo);
        shortcut(Qt::CTRL | Qt::Key_Z, undo);
        shortcut(Qt::Key_H, hint);

        connect(&clock, &QTimer::timeout, this, [this] {
            const auto seconds = game.elapsedSeconds();
            if (seconds == elapsed) return;
            elapsed = seconds;
            update(hudRect());
        });
        start(0);
    }

    const GameLogic& state() const { return game; }

protected:
    void paintEvent(QPaintEvent*) override
    {
        QPainter p(this);
        p.setRenderHint(QPainter::Antialiasing);
        p.fillRect(rect(), ink);
        symbol(p, Symbol::Radar, {44, 37}, 43, accent);
        const bool compact = modes.front()->x() < 320;
        QFont title = type(compact ? 18 : 23, QFont::Bold);
        title.setLetterSpacing(QFont::AbsoluteSpacing, compact ? .7 : 1.4);
        p.setFont(title);
        p.setPen(white);
        const int nameWidth = p.fontMetrics().horizontalAdvance("SCANMINES");
        p.drawText(QRect(76, 17, nameWidth + 4, 38), Qt::AlignVCenter, "SCANMINES");
        p.setFont(type(compact ? 14 : 16, QFont::DemiBold));
        p.setPen(muted);
        p.drawText(QRect(76 + nameWidth + (compact ? 10 : 20), 17, 64, 38),
                   Qt::AlignVCenter, "/   扫雷");

        const auto hud = hudRect();
        box(p, hud, 14, panel, edge);
        const int part = hud.width() / 4;
        auto metric = [&](int i, Symbol glyph, QString label, QString value, QColor tint) {
            const int x = hud.x() + i * part;
            const int cy = hud.y() + hudHeight / 2;
            if (i) {
                p.setPen(edge);
                p.drawLine(x, cy - 18, x, cy + 18);
            }
            const int pad = std::max(10, (part - 140) / 2);
            box(p, QRectF(x + pad, cy - 18, 36, 36), 10,
                QColor(tint.red(), tint.green(), tint.blue(), 24));
            symbol(p, glyph, QPointF(x + pad + 18, cy), 22, tint);
            const int tx = x + pad + 47;
            p.setPen(muted);
            p.setFont(type(13));
            p.drawText(QRect(tx, cy - 24, part - 50, 20), Qt::AlignVCenter, label);
            p.setFont(type(part < 180 ? 22 : 26, QFont::Bold, true));
            p.setPen(white);
            p.drawText(QRect(tx, cy - 4, part - 50, 32), Qt::AlignVCenter, value);
        };
        metric(0, Symbol::Mine, "剩余雷数", QString::number(game.minesLeft()), amber);
        metric(1, Symbol::Steps, "操作步数", QString::number(game.steps), QColor("#87baff"));
        metric(2, Symbol::Clock, "本局用时", duration(elapsed), accent);
        metric(3, Symbol::Trophy, "最佳时间", duration(best), amber);
        paintStatus(p);

        if (width() >= 900) {
            p.setFont(type(13));
            p.setPen(muted);
            p.drawText(QRect(0, height() - 64, width() - 26, 44), Qt::AlignCenter,
                       "方向键移动    空格翻开 / 连开    F 插旗");
        }
    }

private:
    static constexpr int hudHeight = 72, statusHeight = 42;
    GameLogic game;
    QSettings settings;
    QTimer clock;
    int level = 0;
    qint64 best = -1, elapsed = 0;
    bool asked = false, record = false;
    BoardView* board;
    Control *undoButton, *hintButton;
    std::array<Control*, 3> modes{};

    QRect hudRect() const { return {24, 72, width() - 48, hudHeight}; }
    QString bestKey() const { return QString("best/") + levels[level].name; }

    void shortcut(QKeySequence sequence, const std::function<void()>& action)
    {
        auto* key = new QShortcut(sequence, this);
        key->setAutoRepeat(false);
        connect(key, &QShortcut::activated, this, action);
    }

    void start(int index, bool replay = false)
    {
        level = index;
        const auto& d = levels[level];
        if (replay) game.resetSeeded(d.rows, d.cols, d.mines, game.seed);
        else game.reset(d.rows, d.cols, d.mines);
        for (int i = 0; i < int(modes.size()); ++i) modes[i]->setChecked(i == level);
        best = settings.value(bestKey(), -1).toLongLong();
        board->resetSelection();
        refresh();
    }

    void refresh()
    {
        asked = false;
        if (!game.gameOver) record = false;
        board->suggestion.reset();
        board->setCursor(game.gameOver ? Qt::ArrowCursor : Qt::PointingHandCursor);
        undoButton->setEnabled(game.canUndo());
        hintButton->setEnabled(!game.gameOver);
        elapsed = game.elapsedSeconds();
        if (game.gameOver || !game.timerStarted) clock.stop();
        else if (!clock.isActive()) clock.start(150);
        board->setFocus();
        board->update();
        update();
    }

    void paintStatus(QPainter& p) const
    {
        const auto& hint = board->suggestion;
        QColor tint = accent;
        QString status = game.timerStarted ? "探测中" : "就绪";
        QString note = game.timerStarted ? "左键翻开或连开，右键插旗" : "首击及周围八格安全，右键可插旗";
        if (game.gameOver) {
            tint = game.gameWon ? accent : red;
            status = game.gameWon ? "扫雷成功" : "触雷";
            note = game.gameWon ? (record ? "刷新最佳时间" : "已排除全部地雷") : "已标出引爆位置";
            note += "    U 撤销  /  R 新局";
        } else if (asked) {
            status = "提示";
            tint = amber;
            note = hint ? QString("建议%1第 %2 行、第 %3 列  ·  %4")
                              .arg(hint->action == "flag" ? "标记" : "翻开")
                              .arg(hint->row + 1).arg(hint->col + 1)
                              .arg(hint->action == "flag" ? "按 F 插旗" : "按空格翻开")
                        : "暂无可确定的提示";
        }
        const QRect area = board->geometry().adjusted(0, -statusHeight, 0, 0);
        box(p, area, 14, QColor("#0d1a29"), edge);
        if (game.gameOver || asked) {
            p.save();
            p.setClipRect(area.x(), area.y(), area.width(), statusHeight);
            box(p, area, 14, QColor(tint.red(), tint.green(), tint.blue(), 23));
            p.restore();
        }
        const int y = area.top() + statusHeight / 2;
        p.setPen(edge);
        p.drawLine(area.left(), board->y(), area.right(), board->y());
        p.setPen(Qt::NoPen);
        p.setBrush(tint);
        p.drawEllipse(QPointF(44, y), 4, 4);
        p.setPen(tint);
        p.setFont(type(14, QFont::DemiBold));
        const int textWidth = p.fontMetrics().horizontalAdvance(status);
        p.drawText(QRect(57, y - 14, textWidth + 5, 28), Qt::AlignVCenter, status);
        p.setPen(white);
        p.setFont(type(14));
        p.drawText(QRect(72 + textWidth, y - 14, width() - 250, 28), Qt::AlignVCenter, note);
        p.setPen(muted);
        p.setFont(type(14, QFont::DemiBold, true));
        p.drawText(QRect(width() - 205, y - 14, 163, 28), Qt::AlignRight | Qt::AlignVCenter,
                   QString("%1 × %2   /   %3 雷").arg(game.rows).arg(game.cols).arg(game.mines));
    }
};
} // namespace console
