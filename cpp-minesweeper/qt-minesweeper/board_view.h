#pragma once

#include "game_logic.h"
#include "console_style.h"

#include <QKeyEvent>
#include <QMouseEvent>
#include <functional>

namespace console {
class BoardView final : public QWidget {
public:
    explicit BoardView(const GameLogic& game) : g(game)
    {
        setAccessibleName("扫雷棋盘");
        setFocusPolicy(Qt::StrongFocus);
        setMouseTracking(true);
        resetSelection();
    }

    std::function<void(int, int, bool)> play;
    std::optional<Hint> suggestion;

    void resetSelection()
    {
        selected = {g.cols / 2, g.rows / 2};
        hover = {-1, -1};
        suggestion.reset();
    }

    void selectHint()
    {
        suggestion = g.hint();
        if (suggestion) selected = {suggestion->col, suggestion->row};
    }

    QRectF grid() const
    {
        const qreal pitch = std::min((width() - 28.0) / g.cols, (height() - 28.0) / g.rows);
        const QSizeF size(pitch * g.cols, pitch * g.rows);
        return {(width() - size.width()) / 2, (height() - size.height()) / 2,
                size.width(), size.height()};
    }

protected:
    void mouseMoveEvent(QMouseEvent* event) override
    {
        const auto cell = cellAt(event->position());
        if (cell == hover) return;
        hover = cell;
        update();
    }

    void leaveEvent(QEvent*) override
    {
        hover = {-1, -1};
        update();
    }

    void mousePressEvent(QMouseEvent* event) override
    {
        const auto cell = cellAt(event->position());
        if (g.gameOver || cell.x() < 0 ||
            (event->button() != Qt::LeftButton && event->button() != Qt::RightButton)) return;
        selected = cell;
        setFocus(Qt::MouseFocusReason);
        update();
        play(cell.y(), cell.x(), event->button() == Qt::RightButton);
    }

    void keyPressEvent(QKeyEvent* event) override
    {
        if (g.gameOver) return;
        switch (event->key()) {
        case Qt::Key_Left:  selected.rx() = std::max(0, selected.x() - 1); break;
        case Qt::Key_Right: selected.rx() = std::min(g.cols - 1, selected.x() + 1); break;
        case Qt::Key_Up:    selected.ry() = std::max(0, selected.y() - 1); break;
        case Qt::Key_Down:  selected.ry() = std::min(g.rows - 1, selected.y() + 1); break;
        case Qt::Key_F:
        case Qt::Key_Enter:
        case Qt::Key_Return:
        case Qt::Key_Space:
            if (!event->isAutoRepeat()) play(selected.y(), selected.x(), event->key() == Qt::Key_F);
            return;
        default: QWidget::keyPressEvent(event); return;
        }
        update();
    }

    void paintEvent(QPaintEvent*) override
    {
        QPainter p(this);
        p.setRenderHint(QPainter::Antialiasing);
        const auto area = grid();
        const qreal pitch = area.width() / g.cols;
        const qreal gap = std::clamp(pitch * .048, .65, 2.3);

        // 棋盘外的定位点和四角刻线
        p.setPen(Qt::NoPen);
        p.setBrush(QColor("#213348"));
        for (int x = width() / 2 % 22; x < width(); x += 22)
            for (int y = height() / 2 % 22; y < height(); y += 22)
                if (!area.adjusted(-10, -10, 10, 10).contains(x, y))
                    p.drawEllipse(QPointF(x, y), .9, .9);
        p.setPen(QPen(QColor("#398680"), 1.6));
        for (int sx : {-1, 1}) {
            for (int sy : {-1, 1}) {
                const QPointF corner = area.center() + QPointF(sx * (area.width()/2 + 7),
                                                                 sy * (area.height()/2 + 7));
                p.drawLine(corner, corner - QPointF(sx * 12, 0));
                p.drawLine(corner, corner - QPointF(0, sy * 12));
            }
        }
        box(p, area.adjusted(-2, -2, 2, 2), 5, QColor("#091522"));
        p.setFont(type(qRound(pitch * .61), QFont::Bold, true));
        for (int r = 0; r < g.rows; ++r) {
            for (int c = 0; c < g.cols; ++c) {
                const QRectF cell(area.x() + c * pitch, area.y() + r * pitch, pitch, pitch);
                paintCell(p, cell, gap, r, c);
            }
        }
    }

private:
    const GameLogic& g;
    QPoint selected, hover;

    QPoint cellAt(QPointF pos) const
    {
        const auto area = grid();
        if (!area.contains(pos)) return {-1, -1};
        const auto delta = (pos - area.topLeft()) / (area.width() / g.cols);
        const int r = int(delta.y()), c = int(delta.x());
        return g.inBounds(r, c) ? QPoint(c, r) : QPoint(-1, -1);
    }

    void paintCell(QPainter& p, QRectF cell, qreal gap, int r, int c) const
    {
        static const QColor numbers[] = {
            Qt::transparent, "#79baff", "#52e4c4", "#ff858a", "#ba9aff",
            "#ffc36a", "#65e6fa", "#f794d4", "#edf3ff"
        };
        const bool open = g.revealed[r][c];
        const bool flagged = g.flagged[r][c];
        const bool exploded = r == g.explodedRow && c == g.explodedCol;
        const bool hinted = suggestion && suggestion->row == r && suggestion->col == c;
        const bool focus = hasFocus() && selected == QPoint(c, r) && !g.gameOver;
        const bool hot = hover == QPoint(c, r) && !g.gameOver;
        const qreal size = cell.width();
        const QRectF tile = cell.adjusted(gap, gap, -gap, -gap);
        const qreal radius = std::min(7.0, size * .15);

        if (open) {
            p.fillRect(cell.adjusted(.45, .45, -.45, -.45),
                       exploded ? QColor("#d34555") : hot ? QColor("#1e394c") : QColor("#122335"));
        } else {
            QLinearGradient face(tile.topLeft(), tile.bottomLeft());
            face.setColorAt(0, hot ? "#466681" : "#324a63");
            face.setColorAt(1, hot ? "#36566e" : "#23384f");
            p.setPen(Qt::NoPen);
            p.setBrush(QColor("#15283c"));
            p.drawRoundedRect(tile, radius, radius);
            p.setBrush(face);
            p.setPen(QPen(QColor("#3c5670"), .85));
            p.drawRoundedRect(tile.adjusted(.45, .45, -.45, -gap), radius, radius);
            if (hinted) box(p, tile, radius, QColor(255, 195, 106, 94), amber, 2);
        }

        if (flagged) {
            const bool wrong = g.gameOver && !g.gameWon && g.board[r][c] != -1;
            symbol(p, Symbol::Flag, cell.center(), size * .68, wrong ? red : amber);
            if (wrong) {
                p.setPen(QPen(white, 2));
                p.drawLine(tile.bottomLeft(), tile.topRight());
            }
        } else if (open && g.board[r][c] == -1) {
            symbol(p, Symbol::Mine, cell.center(), size * .78, exploded ? white : red);
        } else if (open && g.board[r][c] > 0) {
            p.setPen(numbers[g.board[r][c]]);
            p.drawText(cell, Qt::AlignCenter, QString::number(g.board[r][c]));
        }

        if (focus) {
            const auto ring = hinted ? tile.adjusted(3, 3, -3, -3) : tile;
            box(p, ring, radius, Qt::transparent, hinted ? white : accent, hinted ? 1 : 2);
        }
    }
};
} // namespace console
