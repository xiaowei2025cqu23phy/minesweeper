// Cross-language contract runner. Reads a small line protocol on stdin and
// prints normalized states so Python, JavaScript and C++ can be compared.
// This file is tooling; assertions live in scripts/check_contract_parity.py.
'use strict';

const fs = require('fs');
const { MinesweeperGame } = require('../scanmines.js');

let game = null;

function stateLine() {
    const g = game;
    const mineLayout = [];
    let board = [];
    let revealedGrid = [];
    let flaggedGrid = [];
    for (let r = 0; r < g.rows; r++) {
        for (let c = 0; c < g.cols; c++) {
            mineLayout.push(g.minePositions.has(r * g.cols + c) ? '1' : '0');
            board.push(String(g.board[r][c]));
            revealedGrid.push(g.revealed[r][c] ? '1' : '0');
            flaggedGrid.push(g.flagged[r][c] ? '1' : '0');
        }
    }
    const hint = g.hint();
    const hintText = hint ? `${hint.action}@${hint.row},${hint.col}` : '-';
    const exploded = g.explodedMine ? `${g.explodedMine[0]},${g.explodedMine[1]}` : '-';
    return [
        'STATE',
        `rows=${g.rows}`,
        `cols=${g.cols}`,
        `mines=${g.mines}`,
        `placed=${g.minesPlaced ? 1 : 0}`,
        `minesLeft=${g.minesLeft()}`,
        `steps=${g.steps}`,
        `revealedCount=${g.revealedCount}`,
        `flaggedCount=${g.flaggedCount}`,
        `over=${g.gameOver ? 1 : 0}`,
        `won=${g.gameWon ? 1 : 0}`,
        `exploded=${exploded}`,
        `mineLayout=${mineLayout.join('')}`,
        `board=${board.join(',')}`,
        `revealedGrid=${revealedGrid.join('')}`,
        `flaggedGrid=${flaggedGrid.join('')}`,
        `undo=${g.canUndo() ? 1 : 0}`,
        `hint=${hintText}`,
    ].join(' ');
}

for (const rawLine of fs.readFileSync(0, 'utf8').split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith('#')) continue;
    const parts = line.split(/\s+/);
    const command = parts[0];
    const nums = parts.slice(1).map(Number);
    try {
        if (command === 'NEW') {
            game = new MinesweeperGame(nums[0], nums[1], nums[2]);
        } else if (command === 'MINES') {
            const positions = [];
            for (let i = 1; i < nums.length; i += 2) positions.push([nums[i], nums[i + 1]]);
            game.setMines(positions);
        } else if (command === 'REVEAL') {
            game.reveal(nums[0], nums[1]);
        } else if (command === 'FLAG') {
            game.toggleFlag(nums[0], nums[1]);
        } else if (command === 'CHORD') {
            game.chord(nums[0], nums[1]);
        } else if (command === 'HINT') {
            const hint = game.hint();
            process.stdout.write(hint ? `HINT ${hint.action} ${hint.row} ${hint.col}\n` : 'HINT -\n');
        } else if (command === 'UNDO') {
            process.stdout.write(`UNDO ${game.undo() ? 'true' : 'false'}\n`);
        } else if (command === 'STATE') {
            process.stdout.write(`${stateLine()}\n`);
        } else {
            throw new Error(`unknown command: ${command}`);
        }
    } catch (error) {
        process.stderr.write(`${line}: ${error.message}\n`);
        process.exit(2);
    }
}
