#pragma once

#include <QAbstractButton>
#include <QPainter>
#include <QPainterPath>

namespace console {
inline const QColor accent("#52e4c4"), amber("#ffc36a"), red("#ff7883");
inline const QColor white("#eaf3fa"), muted("#a0b5c8"), ink("#08141f");
inline const QColor panel("#101f30"), edge("#263b50");

inline QFont type(int pixels, QFont::Weight weight = QFont::Normal, bool digits = false)
{
    QFont font(digits ? "Consolas" : "Segoe UI");
    font.setPixelSize(pixels);
    font.setWeight(weight);
    return font;
}

inline void box(QPainter& p, QRectF rect, qreal radius, QColor fill,
                QColor border = Qt::transparent, qreal width = 1)
{
    p.setBrush(fill);
    p.setPen(QPen(border, width));
    p.drawRoundedRect(rect, radius, radius);
}

enum class Symbol { Radar, Mine, Steps, Clock, Trophy, Undo, Hint, Replay, Plus, Flag };

inline void symbol(QPainter& p, Symbol icon, QPointF center, qreal size, QColor color)
{
    p.save();
    p.translate(center);
    p.scale(size / 24, size / 24);
    p.setPen(QPen(color, 1.8, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
    p.setBrush(Qt::NoBrush);
    const QPointF origin(0, 0);
    switch (icon) {
    case Symbol::Radar:
        p.setPen(QPen(color, 1.25));
        p.drawEllipse(origin, 10, 10);
        p.drawEllipse(origin, 6, 6);
        p.drawLine(0, 0, 7, -7);
        p.setPen(Qt::NoPen);
        p.setBrush(QColor(82, 228, 196, 65));
        p.drawPie(QRectF(-10, -10, 20, 20), 45 * 16, 55 * 16);
        p.setBrush(color);
        p.drawEllipse(origin, 1.6, 1.6);
        p.drawEllipse(QPointF(-6, 4), 1.5, 1.5);
        p.drawEllipse(QPointF(2, -7), 1.2, 1.2);
        break;
    case Symbol::Mine:
        for (int i = 0; i < 8; ++i) {
            p.drawLine(0, -7, 0, -10);
            p.rotate(45);
        }
        p.drawEllipse(origin, 7, 7);
        p.setBrush(color);
        p.drawEllipse(QPointF(-2, -2), 1, 1);
        break;
    case Symbol::Steps:
        p.drawEllipse(QPointF(-7, 6), 2.5, 2.5);
        p.drawEllipse(QPointF(7, -6), 2.5, 2.5);
        p.drawLine(-7, 3, -7, -3);
        p.drawArc(-7, -6, 7, 7, 180 * 16, -180 * 16);
        p.drawLine(0, -3, 0, 3);
        p.drawArc(0, -1, 7, 7, 180 * 16, 180 * 16);
        p.drawLine(7, 3, 7, -3);
        break;
    case Symbol::Clock:
        p.drawEllipse(QPointF(0, 1), 8.5, 8.5);
        p.drawLine(-3, -10, 3, -10);
        p.drawLine(0, -4, 0, 1);
        p.drawLine(0, 1, 4, 3);
        break;
    case Symbol::Trophy:
        p.drawLine(-6, -9, 6, -9);
        for (int side : {-1, 1}) {
            p.drawLine(6 * side, -9, 6 * side, -3);
            p.drawPolyline(QPolygonF{{6.0 * side, -7}, {10.0 * side, -7},
                                     {9.0 * side, -3}, {5.0 * side, 0}});
        }
        p.drawArc(-6, -9, 12, 12, 180 * 16, 180 * 16);
        p.drawLine(0, 3, 0, 8);
        p.drawLine(-5, 9, 5, 9);
        break;
    case Symbol::Undo: {
        QPainterPath path(QPointF(-9, -3));
        path.lineTo(3, -3);
        path.cubicTo(11, -3, 11, 8, 3, 8);
        path.lineTo(-3, 8);
        p.drawPath(path);
        p.drawPolyline(QPolygonF{{-4, -8}, {-9, -3}, {-4, 2}});
        break;
    }
    case Symbol::Hint:
        p.drawArc(-7, -10, 14, 14, -55 * 16, 290 * 16);
        p.drawLine(-4, 3, -3, 6);
        p.drawLine(4, 3, 3, 6);
        p.drawLine(-3, 6, 3, 6);
        p.drawLine(-2, 9, 2, 9);
        break;
    case Symbol::Replay:
        p.drawArc(-8, -8, 16, 16, 175 * 16, 315 * 16);
        p.drawPolyline(QPolygonF{{-9, -9}, {-9, -2}, {-2, -2}});
        break;
    case Symbol::Plus:
        p.drawLine(-8, 0, 8, 0);
        p.drawLine(0, -8, 0, 8);
        break;
    case Symbol::Flag:
        p.drawLine(-5, -9, -5, 9);
        p.drawLine(-9, 9, 1, 9);
        p.setBrush(color);
        p.drawPolygon(QPolygonF{{-5, -9}, {9, -5}, {-5, 0}});
        break;
    }
    p.restore();
}

// 由 QAbstractButton 保留 Tab、空格、禁用状态和可访问名称。
class Control final : public QAbstractButton {
public:
    Control(QString label, Symbol icon, QString hotkey = {})
        : glyph(icon), key(hotkey)
    {
        setText(label);
        setFocusPolicy(Qt::StrongFocus);
        setCursor(Qt::PointingHandCursor);
        setSizePolicy(QSizePolicy::Preferred, QSizePolicy::Fixed);
    }

    QSize sizeHint() const override
    {
        if (isCheckable()) return {112, 38};
        return {glyph == Symbol::Plus ? 150 : 122, 44};
    }

    QSize minimumSizeHint() const override { return {isCheckable() ? 92 : 104, sizeHint().height()}; }

protected:
    void paintEvent(QPaintEvent*) override
    {
        QPainter p(this);
        p.setRenderHint(QPainter::Antialiasing);
        const bool primary = glyph == Symbol::Plus;
        const bool hover = underMouse() && isEnabled();
        if (!isEnabled()) p.setOpacity(0.43);
        QColor bg = primary ? accent : panel;
        QColor fg = primary ? ink : white;
        QColor outline = primary ? accent : edge;
        if (isCheckable()) {
            bg = isChecked() ? QColor("#153c40") : QColor("#0e1b2a");
            fg = isChecked() ? accent : muted;
            outline = isChecked() ? QColor("#2c8279") : edge;
        }
        if (hover) bg = bg.lighter(120);
        if (isDown()) bg = bg.darker(125);
        box(p, QRectF(rect()).adjusted(1, 1, -1, -1), 9, bg, hasFocus() ? white : outline,
            hasFocus() ? 2 : 1);
        p.setFont(type(14, QFont::DemiBold));
        p.setPen(fg);
        if (isCheckable()) {
            p.drawText(rect(), Qt::AlignCenter, text());
            return;
        }
        const int y = height() / 2;
        const int offset = (width() - (key.isEmpty() ? 84 : 88)) / 2;
        symbol(p, glyph, QPointF(offset + 10, y), 20, primary ? ink : accent);
        p.drawText(QRect(offset + 26, 0, 62, height()), Qt::AlignVCenter, text());
        if (!key.isEmpty()) {
            box(p, QRectF(offset + 66, y - 10, 22, 20), 5,
                primary ? QColor(0, 40, 40, 30) : QColor("#20354a"));
            p.setFont(type(13, QFont::Bold, true));
            p.setPen(primary ? ink : muted);
            p.drawText(QRect(offset + 66, y - 10, 22, 20), Qt::AlignCenter, key);
        }
    }

private:
    Symbol glyph;
    QString key;
};
} // namespace console
