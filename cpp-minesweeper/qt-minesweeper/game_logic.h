#pragma once

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <limits>
#include <optional>
#include <random>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

// ---------- 纯游戏逻辑（不依赖 Qt，便于单元测试） ----------
// 规则与 Python / 网页版保持一致：
// - 首次点击格及其 3x3 邻域不会布雷；
// - 已插旗的格子不会被翻开（包括扩散）；
// - 踩雷后揭示所有地雷；获胜后自动为剩余地雷插旗；
// - 计时器从首次点击开始，结束时冻结；
// - 连开（chord）：点击已翻开且周围旗帜数等于数字的格子，翻开周围未插旗格。
struct Hint {
    std::string action;
    int row;
    int col;
};

// 快照只包含一局的状态，历史栈本身不参与快照。
struct GameState {
    std::uint64_t seed = 0;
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

protected:
    std::mt19937_64 rng;
};

struct GameLogic : GameState {
    using Hint = ::Hint;

    GameLogic() { reset(9, 9, 10); }

    void reset(int r, int c, int m) {
        std::random_device entropy;
        auto next = (std::uint64_t{entropy()} << 32) | entropy();
        if (!next || next == seed) next = seed + 1;
        resetSeeded(r, c, m, next ? next : 1);
    }

    void resetSeeded(int r, int c, int m, std::uint64_t value) {
        r = std::max(1, r);
        c = std::max(1, c);
        if (r > std::numeric_limits<int>::max() / c)
            throw std::length_error("Board exceeds cell counter range");
        history.clear();
        seed = value;
        rng.seed(seed);
        rows = r;
        cols = c;
        mines = std::clamp(m, 0, rows * cols - 1);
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

    bool canUndo() const { return !history.empty(); }

    bool undo() {
        if (!canUndo()) return false;
        static_cast<GameState&>(*this) = std::move(history.back());
        history.pop_back();
        return true;
    }

    std::optional<Hint> hint() const {
        if (gameOver) return std::nullopt;
        if (!minesPlaced) {
            const int midRow = rows / 2, midCol = cols / 2;
            if (!revealed[midRow][midCol] && !flagged[midRow][midCol])
                return Hint{"reveal", midRow, midCol};
            for (int r = 0; r < rows; ++r)
                for (int c = 0; c < cols; ++c)
                    if (!revealed[r][c] && !flagged[r][c]) return Hint{"reveal", r, c};
            return std::nullopt;
        }

        // 安全格在整个棋盘上优先于确定雷。只读取已翻开的数字。
        for (bool findMine : {false, true}) {
            for (int r = 0; r < rows; ++r) {
                for (int c = 0; c < cols; ++c) {
                    if (!revealed[r][c] || board[r][c] <= 0) continue;
                    const auto near = neighbors(r, c);
                    const int remaining = board[r][c] - near.flags;
                    if (near.hidden && remaining == (findMine ? near.hidden : 0))
                        return Hint{findMine ? "flag" : "reveal", near.row, near.col};
                }
            }
        }
        return std::nullopt;
    }

    // 首次点击后布雷，排除点击格周围 3x3
    void placeMines(int safeRow, int safeCol) {
        if (!inBounds(safeRow, safeCol)) return;
        board.assign(rows, std::vector<int>(cols, 0));
        std::vector<std::pair<int, int>> candidates;
        for (int r = 0; r < rows; ++r) {
            for (int c = 0; c < cols; ++c) {
                bool near = r >= safeRow - 1 && r <= safeRow + 1 &&
                            c >= safeCol - 1 && c <= safeCol + 1;
                if (!near) candidates.emplace_back(r, c);
            }
        }
        std::shuffle(candidates.begin(), candidates.end(), rng);
        mines = std::min(mines, static_cast<int>(candidates.size()));
        for (int i = 0; i < mines; ++i) {
            board[candidates[i].first][candidates[i].second] = -1;
        }
        minesPlaced = true;
        calcNumbers();
    }

    // 确定性布雷（测试与自定义关卡用）
    void setMines(const std::vector<std::pair<int, int>>& positions) {
        history.clear();
        mines = 0;
        board.assign(rows, std::vector<int>(cols, 0));
        for (auto [r, c] : positions) {
            if (!inBounds(r, c) || board[r][c] == -1) continue;
            board[r][c] = -1;
            ++mines;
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
        history.push_back(*this);
        if (!minesPlaced) placeMines(r, c);
        if (!timerStarted) {
            startTime = std::chrono::steady_clock::now();
            timerStarted = true;
        }
        ++steps;
        open(r, c);
        checkWin();
    }

    // 翻开单个格子（不计步数），供 reveal 与 chord 共用
    void open(int r, int c) {
        if (gameOver || !inBounds(r, c) || revealed[r][c] || flagged[r][c]) return;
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
        if (gameOver || !inBounds(r, c)) return;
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
        history.push_back(*this);
        flagged[r][c] = !flagged[r][c];
        flaggedCount += flagged[r][c] ? 1 : -1;
        ++steps;
    }

    // 连开：周围旗帜数等于数字时翻开周围未插旗的格子
    void chord(int r, int c) {
        if (gameOver || !inBounds(r, c) || !revealed[r][c] || board[r][c] <= 0) return;
        const auto near = neighbors(r, c);
        if (near.flags != board[r][c] || !near.hidden) return;

        history.push_back(*this);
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
    std::vector<GameState> history;

    struct Neighborhood {
        int flags = 0, hidden = 0;
        int row = -1, col = -1; // 行优先的第一个未标记暗格
    };

    Neighborhood neighbors(int r, int c) const {
        Neighborhood near;
        forEachNeighbor(r, c, [&](int nr, int nc) {
            if (flagged[nr][nc]) {
                ++near.flags;
            } else if (!revealed[nr][nc]) {
                if (!near.hidden) {
                    near.row = nr;
                    near.col = nc;
                }
                ++near.hidden;
            }
        });
        return near;
    }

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
