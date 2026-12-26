// Cross-language contract runner. See tests/contract_runner.js for the protocol.
#include "../cpp-minesweeper/qt-minesweeper/game_logic.h"

#include <iostream>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

static std::string stateLine(const GameLogic& g)
{
    std::string mineLayout;
    std::string board;
    std::string revealedGrid;
    std::string flaggedGrid;
    for (int r = 0; r < g.rows; ++r) {
        for (int c = 0; c < g.cols; ++c) {
            const bool mine = g.board[r][c] == -1;
            mineLayout += mine ? '1' : '0';
            if (!board.empty()) board += ',';
            board += std::to_string(g.board[r][c]);
            revealedGrid += g.revealed[r][c] ? '1' : '0';
            flaggedGrid += g.flagged[r][c] ? '1' : '0';
        }
    }
    const auto hint = g.hint();
    const std::string hintText = hint ? hint->action + "@" + std::to_string(hint->row) + "," + std::to_string(hint->col) : "-";
    const std::string exploded = g.explodedRow >= 0 ? std::to_string(g.explodedRow) + "," + std::to_string(g.explodedCol) : "-";
    std::ostringstream out;
    out << "STATE"
        << " rows=" << g.rows
        << " cols=" << g.cols
        << " mines=" << g.mines
        << " placed=" << (g.minesPlaced ? 1 : 0)
        << " minesLeft=" << g.minesLeft()
        << " steps=" << g.steps
        << " revealedCount=" << g.revealedCount
        << " flaggedCount=" << g.flaggedCount
        << " over=" << (g.gameOver ? 1 : 0)
        << " won=" << (g.gameWon ? 1 : 0)
        << " exploded=" << exploded
        << " mineLayout=" << mineLayout
        << " board=" << board
        << " revealedGrid=" << revealedGrid
        << " flaggedGrid=" << flaggedGrid
        << " undo=" << (g.canUndo() ? 1 : 0)
        << " hint=" << hintText;
    return out.str();
}

int main()
{
    GameLogic game;
    std::string line;
    while (std::getline(std::cin, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.empty() || line[0] == '#') continue;
        std::istringstream in(line);
        std::string command;
        in >> command;
        std::vector<int> nums;
        int value = 0;
        while (in >> value) nums.push_back(value);
        if (command == "NEW" && nums.size() >= 3) {
            game.reset(nums[0], nums[1], nums[2]);
        } else if (command == "MINES" && !nums.empty()) {
            std::vector<std::pair<int, int>> positions;
            for (std::size_t i = 1; i + 1 < nums.size(); i += 2) {
                positions.emplace_back(nums[i], nums[i + 1]);
            }
            game.setMines(positions);
        } else if (command == "REVEAL" && nums.size() >= 2) {
            game.reveal(nums[0], nums[1]);
        } else if (command == "FLAG" && nums.size() >= 2) {
            game.toggleFlag(nums[0], nums[1]);
        } else if (command == "CHORD" && nums.size() >= 2) {
            game.chord(nums[0], nums[1]);
        } else if (command == "HINT") {
            const auto hint = game.hint();
            if (hint) {
                std::cout << "HINT " << hint->action << ' ' << hint->row << ' ' << hint->col << '\n';
            } else {
                std::cout << "HINT -\n";
            }
        } else if (command == "UNDO") {
            std::cout << "UNDO " << (game.undo() ? "true" : "false") << '\n';
        } else if (command == "STATE") {
            std::cout << stateLine(game) << '\n';
        } else {
            std::cerr << line << ": invalid command or arguments\n";
            return 2;
        }
    }
    return 0;
}
