#pragma once

#include <algorithm>
#include <chrono>
#include <numeric>
#include <random>
#include <utility>
#include <vector>

// ---------- 纯游戏逻辑（不依赖 Qt，便于单元测试） ----------
// 规则与 Python / 网页版保持一致：
// - 首次点击格及其 3x3 邻域不会布雷；
// - 已插旗的格子不会被翻开（包括扩散）；
// - 踩雷后揭示所有地雷；获胜后自动为剩余地雷插旗；
// - 计时器从首次点击开始，结束时冻结；
// - 连开（chord）：点击已翻开且周围旗帜数等于数字的格子，翻开周围未插旗格。
struct GameLogic {
    int rows = 9;
    int cols = 9;
    int mines = 10;
    std::vector<std::vector<int>> board;      // -1 为地雷，>=0 为数字
    std::vector<std::vector<bool>> revealed;
    std::vector<std::vector<bool>> flagged;

    int revealedCount = 0;
    int flaggedCount = 0;
    int steps = 0;
    bool minesPlaced = false;
    bool gameOver = false;
    bool gameWon = false;
    int explodedRow = -1;
    int explodedCol = -1;

    bool timerStarted = false;
    std::chrono::steady_clock::time_point startTime;
    std::chrono::steady_clock::time_point endTime;

    GameLogic() { reset(9, 9, 10); }

    void reset(int r, int c, int m) {
        rows = r;
        cols = c;
        mines = std::max(0, std::min(m, rows * cols - 1));
        board.assign(rows, std::vector<int>(cols, 0));
        revealed.assign(rows, std::vector<bool>(cols, false));
        flagged.assign(rows, std::vector<bool>(cols, false));
        revealedCount = 0;
        flaggedCount = 0;
        steps = 0;
        minesPlaced = false;
        gameOver = false;
        gameWon = false;
        explodedRow = explodedCol = -1;
        timerStarted = false;
        startTime = endTime = std::chrono::steady_clock::now();
    }

    bool inBounds(int r, int c) const {
        return r >= 0 && r < rows && c >= 0 && c < cols;
    }

    long long elapsedSeconds() const {
        if (!timerStarted) return 0;
        auto end = gameOver ? endTime : std::chrono::steady_clock::now();
        return std::chrono::duration_cast<std::chrono::seconds>(end - startTime).count();
    }

    int minesLeft() const { return mines - flaggedCount; }

    // 首次点击后布雷，排除点击格周围 3x3
    void placeMines(int safeRow, int safeCol) {
        std::vector<std::pair<int, int>> candidates;
        for (int r = 0; r < rows; ++r) {
            for (int c = 0; c < cols; ++c) {
                bool near = r >= safeRow - 1 && r <= safeRow + 1 &&
                            c >= safeCol - 1 && c <= safeCol + 1;
                if (!near) candidates.emplace_back(r, c);
            }
        }
        std::random_device rd;
        std::mt19937 g(rd());
        std::shuffle(candidates.begin(), candidates.end(), g);
        int count = std::min(mines, static_cast<int>(candidates.size()));
        for (int i = 0; i < count; ++i) {
            board[candidates[i].first][candidates[i].second] = -1;
        }
        minesPlaced = true;
        calcNumbers();
    }

    // 确定性布雷（测试与自定义关卡用）
    void setMines(const std::vector<std::pair<int, int>>& positions) {
        board.assign(rows, std::vector<int>(cols, 0));
        for (auto [r, c] : positions) {
            if (inBounds(r, c)) board[r][c] = -1;
        }
        minesPlaced = true;
        calcNumbers();
    }

    void calcNumbers() {
        for (int r = 0; r < rows; ++r) {
            for (int c = 0; c < cols; ++c) {
                if (board[r][c] == -1) continue;
                int cnt = 0;
                forEachNeighbor(r, c, [&](int nr, int nc) {
                    if (board[nr][nc] == -1) ++cnt;
                });
                board[r][c] = cnt;
            }
        }
    }

    void reveal(int r, int c) {
        if (gameOver || !inBounds(r, c) || revealed[r][c] || flagged[r][c]) return;
        if (!minesPlaced) {
            placeMines(r, c);
            startTime = std::chrono::steady_clock::now();
            timerStarted = true;
        }
        ++steps;
        open(r, c);
        checkWin();
    }

    // 翻开单个格子（不计步数），供 reveal 与 chord 共用
    void open(int r, int c) {
        revealed[r][c] = true;
        ++revealedCount;
        if (board[r][c] == -1) {
            gameOver = true;
            explodedRow = r;
            explodedCol = c;
            endTime = std::chrono::steady_clock::now();
            revealAllMines();
            return;
        }
        if (board[r][c] == 0) floodFill(r, c);
    }

    // 迭代式空白格扩散，避免大棋盘递归过深
    void floodFill(int r, int c) {
        std::vector<std::pair<int, int>> stack{{r, c}};
        while (!stack.empty()) {
            auto [cr, cc] = stack.back();
            stack.pop_back();
            forEachNeighbor(cr, cc, [&](int nr, int nc) {
                if (revealed[nr][nc] || flagged[nr][nc]) return;
                if (board[nr][nc] == -1) return;
                revealed[nr][nc] = true;
                ++revealedCount;
                if (board[nr][nc] == 0) stack.emplace_back(nr, nc);
            });
        }
    }

    void toggleFlag(int r, int c) {
        if (gameOver || !inBounds(r, c) || revealed[r][c]) return;
        flagged[r][c] = !flagged[r][c];
        flaggedCount += flagged[r][c] ? 1 : -1;
        ++steps;
    }

    // 连开：周围旗帜数等于数字时翻开周围未插旗的格子
    void chord(int r, int c) {
        if (gameOver || !inBounds(r, c) || !revealed[r][c] || board[r][c] <= 0) return;
        int flags = 0;
        forEachNeighbor(r, c, [&](int nr, int nc) {
            if (flagged[nr][nc]) ++flags;
        });
        if (flags != board[r][c]) return;

        ++steps;
        forEachNeighbor(r, c, [&](int nr, int nc) {
            if (gameOver) return;
            if (!revealed[nr][nc] && !flagged[nr][nc]) {
                open(nr, nc);
            }
        });
        checkWin();
    }

    void checkWin() {
        if (gameOver) return;
        if (revealedCount == rows * cols - mines) {
            gameWon = true;
            gameOver = true;
            endTime = std::chrono::steady_clock::now();
            autoFlagMines();
        }
    }

    void autoFlagMines() {
        for (int r = 0; r < rows; ++r) {
            for (int c = 0; c < cols; ++c) {
                if (board[r][c] == -1 && !flagged[r][c]) {
                    flagged[r][c] = true;
                    ++flaggedCount;
                }
            }
        }
    }

    void revealAllMines() {
        for (int r = 0; r < rows; ++r) {
            for (int c = 0; c < cols; ++c) {
                if (board[r][c] == -1) revealed[r][c] = true;
            }
        }
    }

private:
    template <typename Fn>
    void forEachNeighbor(int r, int c, Fn&& fn) const {
        for (int dr = -1; dr <= 1; ++dr) {
            for (int dc = -1; dc <= 1; ++dc) {
                if (dr == 0 && dc == 0) continue;
                int nr = r + dr;
                int nc = c + dc;
                if (inBounds(nr, nc)) fn(nr, nc);
            }
        }
    }
};
