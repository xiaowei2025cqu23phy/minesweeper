#include <QApplication>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QLabel>
#include <QMessageBox>
#include <QMouseEvent>
#include <QPushButton>
#include <QTimerEvent>
#include <QVBoxLayout>

#include "game_logic.h"

using namespace std;

struct Difficulty {
    const char* name;
    int rows;
    int cols;
    int mines;
};

static const Difficulty DIFFICULTIES[] = {
    {"Easy", 9, 9, 10},
    {"Medium", 16, 16, 40},
    {"Hard", 16, 30, 99},
};

class MinesweeperWidget : public QWidget {
public:
    MinesweeperWidget(QWidget* parent = nullptr)
        : QWidget(parent)
    {
        QVBoxLayout* vl = new QVBoxLayout(this);

        // 顶部信息行：雷数 / 步数 / 时间 + Restart
        QHBoxLayout* top = new QHBoxLayout();
        minesLabel = new QLabel("Mines: 10");
        stepsLabel = new QLabel("Steps: 0");
        timeLabel = new QLabel("Time: 0s");
        top->addWidget(minesLabel);
        top->addSpacing(16);
        top->addWidget(stepsLabel);
        top->addSpacing(16);
        top->addWidget(timeLabel);
        top->addStretch();
        restartBtn = new QPushButton("Restart");
        connect(restartBtn, &QPushButton::clicked, this, [this]() {
            newGame(difficultyIndex);
        });
        top->addWidget(restartBtn);
        vl->addLayout(top);

        // 难度按钮行
        QHBoxLayout* diffRow = new QHBoxLayout();
        diffRow->addStretch();
        for (int i = 0; i < 3; ++i) {
            QPushButton* btn = new QPushButton(DIFFICULTIES[i].name);
            btn->setFocusPolicy(Qt::NoFocus);
            difficultyButtons.push_back(btn);
            connect(btn, &QPushButton::clicked, this, [this, i]() {
                newGame(i);
            });
            diffRow->addWidget(btn);
        }
        diffRow->addStretch();
        vl->addLayout(diffRow);

        grid = new QGridLayout();
        grid->setSpacing(2);
        vl->addLayout(grid);

        startTimer(500);  // 计时器刷新
        newGame(0);
    }

protected:
    void timerEvent(QTimerEvent*) override
    {
        timeLabel->setText(QString("Time: %1s").arg((long long)logic.elapsedSeconds()));
    }

    bool eventFilter(QObject* obj, QEvent* ev) override
    {
        QPushButton* btn = qobject_cast<QPushButton*>(obj);
        if (btn && ev->type() == QEvent::MouseButtonPress) {
            QMouseEvent* me = static_cast<QMouseEvent*>(ev);
            int r = btn->property("row").toInt();
            int c = btn->property("col").toInt();

            if (me->button() == Qt::RightButton) {
                logic.toggleFlag(r, c);
                refresh();
                return true;
            }
            if (me->button() == Qt::LeftButton) {
                if (logic.revealed[r][c]) {
                    logic.chord(r, c);
                } else {
                    logic.reveal(r, c);
                }
                refresh();
                showResultOnce();
                return true;
            }
        }
        return QWidget::eventFilter(obj, ev);
    }

private:
    GameLogic logic;
    QGridLayout* grid = nullptr;
    vector<vector<QPushButton*>> buttons;
    vector<vector<int>> lastStates;
    QLabel *minesLabel = nullptr;
    QLabel *stepsLabel = nullptr;
    QLabel *timeLabel = nullptr;
    QPushButton* restartBtn = nullptr;
    vector<QPushButton*> difficultyButtons;
    int difficultyIndex = 0;
    bool resultShown = false;

    void newGame(int diffIndex)
    {
        difficultyIndex = diffIndex;
        const Difficulty& d = DIFFICULTIES[diffIndex];
        logic.reset(d.rows, d.cols, d.mines);
        resultShown = false;

        for (size_t i = 0; i < difficultyButtons.size(); ++i) {
            bool active = static_cast<int>(i) == diffIndex;
            difficultyButtons[i]->setStyleSheet(
                active ? "background: #2c3e50; color: white; font-weight: bold;"
                       : "");
        }

        rebuildBoard();
        refresh();
    }

    void rebuildBoard()
    {
        while (QLayoutItem* item = grid->takeAt(0)) {
            if (QWidget* w = item->widget()) {
                grid->removeWidget(w);
                w->deleteLater();
            }
            delete item;
        }
        buttons.assign(logic.rows, vector<QPushButton*>(logic.cols, nullptr));
        lastStates.assign(logic.rows, vector<int>(logic.cols, -1));

        for (int r = 0; r < logic.rows; ++r) {
            for (int c = 0; c < logic.cols; ++c) {
                QPushButton* b = new QPushButton(this);
                b->setFixedSize(30, 30);
                b->setFocusPolicy(Qt::NoFocus);
                b->setProperty("row", r);
                b->setProperty("col", c);
                b->installEventFilter(this);
                buttons[r][c] = b;
                grid->addWidget(b, r, c);
            }
        }
    }

    // 状态编码：-1 初始；0 隐藏；1 插旗；2 已翻开空白；
    // 3..10 已翻开数字；100 已翻开地雷
    static int cellState(const GameLogic& g, int r, int c)
    {
        if (g.revealed[r][c]) {
            return g.board[r][c] == -1 ? 100 : 2 + g.board[r][c];
        }
        return g.flagged[r][c] ? 1 : 0;
    }

    static QString numberColor(int n)
    {
        switch (n) {
        case 1: return "blue";
        case 2: return "green";
        case 3: return "red";
        case 4: return "#000080";
        case 5: return "brown";
        case 6: return "teal";
        case 7: return "black";
        default: return "gray";
        }
    }

    void refresh()
    {
        minesLabel->setText(QString("Mines: %1").arg(logic.minesLeft()));
        stepsLabel->setText(QString("Steps: %1").arg(logic.steps));
        timeLabel->setText(QString("Time: %1s").arg((long long)logic.elapsedSeconds()));

        for (int r = 0; r < logic.rows; ++r) {
            for (int c = 0; c < logic.cols; ++c) {
                int state = cellState(logic, r, c);
                if (state == lastStates[r][c]) continue;  // 未变化不重刷样式
                lastStates[r][c] = state;

                QPushButton* b = buttons[r][c];
                if (state == 0) {
                    b->setText("");
                    b->setStyleSheet("");
                } else if (state == 1) {
                    b->setText("F");
                    b->setStyleSheet("background: #f0e68c; font-weight: bold;");
                } else if (state == 100) {
                    bool exploded = r == logic.explodedRow && c == logic.explodedCol;
                    b->setText("*");
                    b->setStyleSheet(
                        exploded ? "background: #e53935; color: white; font-weight: bold;"
                                 : "background: #ffb3b3; color: black; font-weight: bold;");
                } else if (state == 2) {
                    b->setText("");
                    b->setStyleSheet("background: #d9d9d9;");
                } else {
                    b->setText(QString::number(state - 2));
                    b->setStyleSheet(
                        QString("background: #d9d9d9; color: %1; font-weight: bold;")
                            .arg(numberColor(state - 2)));
                }
            }
        }
    }

    void showResultOnce()
    {
        if (logic.gameOver && !resultShown) {
            resultShown = true;
            QMessageBox::information(
                this, "Result", logic.gameWon ? "You Win!" : "Game Over!");
        }
    }
};

int main(int argc, char** argv)
{
    QApplication app(argc, argv);
    MinesweeperWidget w;
    w.setWindowTitle("Minesweeper (Qt)");
    w.resize(560, 420);
    w.show();
    return app.exec();
}
