// MinesweeperGame 逻辑单元测试（Node 环境，不依赖 DOM）
const assert = require('assert');
const { DIFFICULTIES, MinesweeperGame } = require('../scanmines.js');

function countMines(game) {
    let n = 0;
    for (let r = 0; r < game.rows; r++) {
        for (let c = 0; c < game.cols; c++) {
            if (game.board[r][c] === -1) n++;
        }
    }
    return n;
}

// 首击安全
let g = new MinesweeperGame(9, 9, 10);
g.reveal(4, 4);
assert.ok(g.minesPlaced);
assert.ok(!g.gameOver);
for (let r = 3; r <= 5; r++) {
    for (let c = 3; c <= 5; c++) {
        assert.notStrictEqual(g.board[r][c], -1, `mine in safe zone ${r},${c}`);
    }
}
assert.strictEqual(countMines(g), 10);

// 难度预设
assert.strictEqual(DIFFICULTIES.Hard.mines, 99);

// 插旗不被扩散翻开
g = new MinesweeperGame(5, 5, 1);
g.setMines([[0, 0]]);
g.toggleFlag(2, 3);
g.reveal(4, 4);
assert.strictEqual(g.flagged[2][3], true);
assert.strictEqual(g.revealed[2][3], false);

// 胜利自动插旗
g = new MinesweeperGame(3, 3, 1);
g.setMines([[2, 2]]);
g.reveal(0, 0);
assert.ok(g.gameWon);
assert.ok(g.gameOver);
assert.strictEqual(g.flagged[2][2], true);
assert.strictEqual(g.minesLeft(), 0);

// 失败揭示全部雷并高亮踩中的雷
g = new MinesweeperGame(5, 5, 2);
g.setMines([[0, 0], [0, 1]]);
g.reveal(0, 0);
assert.ok(g.gameOver);
assert.ok(!g.gameWon);
assert.deepStrictEqual(g.explodedMine, [0, 0]);
assert.strictEqual(g.revealed[0][1], true);

// 结束后禁止操作
const stepsBefore = g.steps;
g.toggleFlag(4, 4);
g.reveal(4, 4);
g.chord(4, 4);
assert.strictEqual(g.steps, stepsBefore);
assert.strictEqual(g.revealed[4][4], false);
assert.strictEqual(g.flagged[4][4], false);

// 连开
g = new MinesweeperGame(5, 5, 2);
g.setMines([[0, 0], [0, 1]]);
g.reveal(1, 1); // 数字 2
g.toggleFlag(0, 0);
g.toggleFlag(0, 1);
const s1 = g.steps;
g.chord(1, 1);
assert.strictEqual(g.steps, s1 + 1);
assert.strictEqual(g.revealed[2][0], true);
assert.strictEqual(g.revealed[0][0], false);

// 旗帜数不匹配时连开无动作
g = new MinesweeperGame(5, 5, 2);
g.setMines([[0, 0], [0, 1]]);
g.reveal(1, 1);
g.toggleFlag(0, 0);
const s2 = g.steps;
g.chord(1, 1);
assert.strictEqual(g.steps, s2);
assert.strictEqual(g.revealed[2][0], false);

// 计时冻结
g = new MinesweeperGame(5, 5, 1);
g.setMines([[0, 0]]);
g.reveal(4, 4);
g.reveal(0, 0);
const frozen = g.elapsed();
assert.strictEqual(g.elapsed(), frozen);

// 边界：雷数限制、越界安全
g = new MinesweeperGame(2, 2, 99);
assert.ok(g.mines <= 3);
g.reveal(-1, 5);
g.toggleFlag(99, 99);
g.chord(-1, -1);
assert.strictEqual(g.steps, 0);
assert.ok(!g.gameOver);

console.log('ALL WEB LOGIC TESTS PASSED');
