// node tests/web_logic_test.js — 不依赖浏览器、真实时钟或外部库
const assert = require('node:assert/strict');
const { DIFFICULTIES, MinesweeperGame, MinesweeperUI } = require('../scanmines.js');

function state(game) {
    return JSON.stringify(game, (_, value) => value instanceof Set ? [...value] : value);
}

function unchanged(game, action) {
    const before = state(game);
    action();
    assert.equal(state(game), before);
}

function expectHint(game, expected) {
    unchanged(game, () => assert.deepEqual(game.hint(), expected));
}

function fixed(rows, cols, positions) {
    const game = new MinesweeperGame(rows, cols, 1, 42);
    game.setMines(positions);
    return game;
}

assert.equal(typeof MinesweeperUI, 'function');
assert.deepEqual(DIFFICULTIES, {
    Easy: { rows: 9, cols: 9, mines: 10 },
    Medium: { rows: 16, cols: 16, mines: 40 },
    Hard: { rows: 16, cols: 30, mines: 99 },
});

// 同种子、同首击可复现，包含 0、负数和超过 uint32 的输入
for (const { rows, cols, mines } of Object.values(DIFFICULTIES)) {
    for (const seed of [0, 1, -1, 2 ** 32 + 5]) {
        const g = new MinesweeperGame(rows, cols, mines, seed);
        assert.equal(g.seed, seed >>> 0);
        const other = new MinesweeperGame(rows, cols, mines, seed >>> 0);
        for (const game of [g, other]) {
            game.toggleFlag(0, 0);
            game.reveal(4, 4);
            assert.ok(game.minesPlaced && !game.gameOver);
            assert.equal(game.board[4][4], 0);
            assert.equal(game.board.flat().filter(n => n === -1).length, mines);
            for (const [r, c] of game.neighbors(4, 4)) assert.notEqual(game.board[r][c], -1);
        }
        assert.deepEqual(g.board, other.board);
        const after = g.rngState;
        assert.ok(g.undo());
        assert.equal(g.rngState, g.seed);
        assert.equal(g.startTime, null);
        assert.equal(g.minesPlaced, false);
        assert.equal(g.minePositions.size, 0);
        assert.equal(g.flaggedCount, 1);
        g.reveal(4, 4);
        assert.deepEqual(g.board, other.board);
        assert.deepEqual(g.revealed, other.revealed);
        assert.equal(g.rngState, after);
        g.reset();
        assert.ok(g.seed > 0 && g.seed === (g.seed >>> 0));
        assert.notEqual(g.seed, other.seed);
        assert.ok(!g.canUndo());
    }
}

// 安全区占满或接近占满棋盘
{
    const g = new MinesweeperGame(2, 2, 99);
    assert.equal(g.mines, 3);
    const before = state(g);
    g.reveal(0, 0);
    assert.ok(g.gameWon);
    assert.equal(g.mines, 0);
    assert.equal(g.revealedCount, 4);
    assert.ok(g.undo());
    assert.equal(state(g), before);
    g.reset(3, 4, 99, 0);
    g.reveal(1, 1);
    assert.equal(g.mines, 3);
    assert.equal(g.revealedCount + g.mines, 12);
    assert.ok(g.gameWon);
}

// 指定布雷重算数字、有效雷数和历史，保留既有标记与翻开结果
{
    const g = fixed(5, 5, [[0, 0]]);
    g.toggleFlag(2, 3);
    g.reveal(4, 4);
    assert.ok(!g.revealed[2][3] && !g.gameOver);
    g.setMines([[0, 0], [0, 0], [-1, 0], [0, 5], [5, 1], [0.1, 2], null]);
    assert.equal(g.mines, 1);
    assert.equal(g.minesLeft(), 0);
    assert.ok(g.revealed[4][4] && g.flagged[2][3]);
    assert.ok(!g.canUndo() && g.minesPlaced);
    g.setMines([]);
    assert.equal(g.minesLeft(), -1);
    assert.ok(g.board.flat().every(n => n === 0));
}

// 提示按行优先，仅依据玩家可见的数字和旗帜
{
    const g = new MinesweeperGame(2, 4);
    expectHint(g, { action: 'reveal', row: 1, col: 2 });
    g.toggleFlag(1, 2);
    expectHint(g, { action: 'reveal', row: 0, col: 0 });
    g.toggleFlag(0, 0);
    expectHint(g, { action: 'reveal', row: 0, col: 1 });
    g.reset(1, 1, 0);
    g.toggleFlag(0, 0);
    expectHint(g, null);

    const h = fixed(2, 5, [[0, 1], [0, 4]]);
    expectHint(h, null);
    h.reveal(0, 0);
    expectHint(h, null);
    h.reveal(1, 0);
    h.reveal(1, 1);
    expectHint(h, { action: 'flag', row: 0, col: 1 });
    h.reveal(0, 3);
    h.toggleFlag(0, 4);
    expectHint(h, { action: 'reveal', row: 0, col: 2 });
    h.toggleFlag(0, 4);
    h.toggleFlag(0, 2); // 错误断言也不应触发读雷作弊
    expectHint(h, { action: 'reveal', row: 0, col: 4 });
    const all = fixed(2, 2, [[0, 1], [1, 0], [1, 1]]);
    all.setMines([[0, 1], [1, 0], [1, 1], [0, 2]]);
    assert.equal(all.mines, 3);
    all.reveal(0, 0);
    expectHint(all, null);
}

// 越界、重复、旗数不匹配、无目标、结算锁定均不改变状态
{
    const g = fixed(5, 5, [[0, 0], [0, 1], [4, 4]]);
    unchanged(g, () => {
        assert.equal(g.undo(), false);
        for (const n of [-1, 5, 1.1, NaN, '0']) {
            g.reveal(n, 0);
            g.toggleFlag(0, n);
            g.chord(n, n);
        }
        g.chord(0, 0);
    });
    g.reveal(1, 1);
    assert.equal(g.board[1][1], 2);
    g.toggleFlag(0, 0);
    unchanged(g, () => {
        g.chord(1, 1);
        g.toggleFlag(1, 1);
        g.reveal(1, 1);
        g.reveal(0, 0);
        g.elapsed();
    });
    g.toggleFlag(0, 1);
    const before = state(g);
    g.chord(1, 1);
    assert.equal(g.steps, 4);
    assert.ok(g.revealed[2][0] && !g.revealed[0][0]);
    unchanged(g, () => g.chord(1, 1));
    assert.ok(g.undo());
    assert.equal(state(g), before);
    g.toggleFlag(0, 1);
    g.toggleFlag(1, 0);
    g.chord(1, 1);
    assert.ok(g.gameOver && !g.gameWon);
    assert.deepEqual(g.explodedMine, [0, 1]);
    assert.ok(g.revealed[0][0] && g.revealed[4][4]);
    unchanged(g, () => {
        g.toggleFlag(3, 3);
        g.reveal(3, 3);
        g.chord(1, 1);
    });
    expectHint(g, null);
    assert.ok(g.undo());
    assert.equal(g.explodedMine, null);
    assert.ok(!g.gameOver && !g.revealed[4][4]);
}

// 连续回退、独立快照与胜负计时
{
    const realNow = Date.now;
    let now = 100;
    Date.now = () => now;
    try {
        const g = fixed(3, 3, [[2, 2]]);
        const initial = state(g);
        g.toggleFlag(0, 1);
        assert.equal(g.startTime, null);
        g.reveal(0, 0);
        assert.equal(g.startTime, 100);
        now += 2999;
        assert.equal(g.elapsed(), 2);
        g.toggleFlag(0, 1);
        const before = state(g);
        g.reveal(0, 1);
        assert.ok(g.gameWon && g.gameOver && g.flagged[2][2]);
        assert.equal(g.minesLeft(), 0);
        now += 5000;
        assert.equal(g.elapsed(), 2);
        assert.ok(g.undo());
        assert.equal(state(g), before);
        assert.equal(g.elapsed(), 7);
        g.reveal(2, 2);
        assert.ok(g.gameOver && !g.gameWon);
        now += 5000;
        assert.equal(g.elapsed(), 7);
        g.board[2][2] = 0;
        g.minePositions.clear();
        assert.ok(g.undo());
        assert.equal(state(g), before);
        for (let i = 0; i < 3; i++) assert.ok(g.undo());
        assert.equal(state(g), initial);
    } finally {
        Date.now = realNow;
    }
}

console.log('ALL WEB LOGIC TESTS PASSED');
