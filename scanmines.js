// 扫雷游戏：纯逻辑（MinesweeperGame）与 DOM 绑定（MinesweeperUI）分离。
// 逻辑部分不依赖 DOM，可在 Node 中直接单元测试。

const DIFFICULTIES = {
    Easy: { rows: 9, cols: 9, mines: 10 },
    Medium: { rows: 16, cols: 16, mines: 40 },
    Hard: { rows: 16, cols: 30, mines: 99 },
};

class MinesweeperGame {
    constructor(rows = 9, cols = 9, mines = 10) {
        this.reset(rows, cols, mines);
    }

    reset(rows = this.rows, cols = this.cols, mines = this.mines) {
        this.rows = rows;
        this.cols = cols;
        this.mines = Math.max(0, Math.min(mines, rows * cols - 1));

        this.board = Array.from({ length: rows }, () => Array(cols).fill(0));
        this.revealed = Array.from({ length: rows }, () => Array(cols).fill(false));
        this.flagged = Array.from({ length: rows }, () => Array(cols).fill(false));
        this.minePositions = new Set();
        this.minesPlaced = false;

        this.revealedCount = 0;
        this.flaggedCount = 0;
        this.steps = 0;
        this.gameOver = false;
        this.gameWon = false;
        this.explodedMine = null;

        this.startTime = null;
        this.endTime = null;
    }

    inBounds(r, c) {
        return r >= 0 && r < this.rows && c >= 0 && c < this.cols;
    }

    neighbors(r, c) {
        const out = [];
        for (let dr = -1; dr <= 1; dr++) {
            for (let dc = -1; dc <= 1; dc++) {
                if (dr === 0 && dc === 0) continue;
                const nr = r + dr;
                const nc = c + dc;
                if (this.inBounds(nr, nc)) out.push([nr, nc]);
            }
        }
        return out;
    }

    elapsed() {
        if (this.startTime === null) return 0;
        const end = this.endTime !== null ? this.endTime : Date.now();
        return Math.floor((end - this.startTime) / 1000);
    }

    minesLeft() {
        return this.mines - this.flaggedCount;
    }

    // 首次点击后布雷：Fisher-Yates 洗牌，排除点击格周围 3x3
    placeMines(safeR, safeC) {
        const forbidden = new Set();
        forbidden.add(safeR * this.cols + safeC);
        for (const [nr, nc] of this.neighbors(safeR, safeC)) {
            forbidden.add(nr * this.cols + nc);
        }
        const candidates = [];
        for (let r = 0; r < this.rows; r++) {
            for (let c = 0; c < this.cols; c++) {
                if (!forbidden.has(r * this.cols + c)) candidates.push([r, c]);
            }
        }
        for (let i = candidates.length - 1; i > 0; i--) {
            const j = Math.floor(Math.random() * (i + 1));
            [candidates[i], candidates[j]] = [candidates[j], candidates[i]];
        }
        const count = Math.min(this.mines, candidates.length);
        this.minePositions = new Set(
            candidates.slice(0, count).map(([r, c]) => r * this.cols + c)
        );
        this.computeNumbers();
        this.minesPlaced = true;
    }

    // 确定性布雷（测试与自定义关卡用）
    setMines(positions) {
        this.minePositions = new Set();
        for (const [r, c] of positions) {
            if (this.inBounds(r, c)) this.minePositions.add(r * this.cols + c);
        }
        this.computeNumbers();
        this.minesPlaced = true;
    }

    computeNumbers() {
        for (let r = 0; r < this.rows; r++) {
            for (let c = 0; c < this.cols; c++) {
                if (this.minePositions.has(r * this.cols + c)) {
                    this.board[r][c] = -1;
                    continue;
                }
                let n = 0;
                for (const [nr, nc] of this.neighbors(r, c)) {
                    if (this.minePositions.has(nr * this.cols + nc)) n++;
                }
                this.board[r][c] = n;
            }
        }
    }

    reveal(r, c) {
        if (this.gameOver || !this.inBounds(r, c)) return;
        if (this.revealed[r][c] || this.flagged[r][c]) return;
        if (!this.minesPlaced) {
            this.placeMines(r, c);
            this.startTime = Date.now();
        }
        this.steps++;
        this.open(r, c);
        this.checkWin();
    }

    // 翻开单个格子（不计步数），供 reveal 与 chord 共用
    open(r, c) {
        this.revealed[r][c] = true;
        this.revealedCount++;
        if (this.minePositions.has(r * this.cols + c)) {
            this.gameOver = true;
            this.explodedMine = [r, c];
            this.endTime = Date.now();
            this.revealAllMines();
            return;
        }
        if (this.board[r][c] === 0) this.floodFill(r, c);
    }

    // 迭代式空白格扩散，避免大棋盘递归过深
    floodFill(r, c) {
        const stack = [[r, c]];
        while (stack.length > 0) {
            const [cr, cc] = stack.pop();
            for (const [nr, nc] of this.neighbors(cr, cc)) {
                if (this.revealed[nr][nc] || this.flagged[nr][nc]) continue;
                if (this.minePositions.has(nr * this.cols + nc)) continue;
                this.revealed[nr][nc] = true;
                this.revealedCount++;
                if (this.board[nr][nc] === 0) stack.push([nr, nc]);
            }
        }
    }

    toggleFlag(r, c) {
        if (this.gameOver || !this.inBounds(r, c)) return;
        if (this.revealed[r][c]) return;
        if (this.flagged[r][c]) {
            this.flagged[r][c] = false;
            this.flaggedCount--;
        } else {
            this.flagged[r][c] = true;
            this.flaggedCount++;
        }
        this.steps++;
    }

    // 连开：周围旗帜数等于数字时翻开周围未插旗的格子
    chord(r, c) {
        if (this.gameOver || !this.inBounds(r, c)) return;
        if (!this.revealed[r][c] || this.board[r][c] <= 0) return;
        let flags = 0;
        for (const [nr, nc] of this.neighbors(r, c)) {
            if (this.flagged[nr][nc]) flags++;
        }
        if (flags !== this.board[r][c]) return;

        this.steps++;
        for (const [nr, nc] of this.neighbors(r, c)) {
            if (this.gameOver) break;
            if (!this.revealed[nr][nc] && !this.flagged[nr][nc]) {
                this.open(nr, nc);
            }
        }
        this.checkWin();
    }

    checkWin() {
        if (this.gameOver) return;
        if (this.revealedCount === this.rows * this.cols - this.mines) {
            this.gameWon = true;
            this.gameOver = true;
            this.endTime = Date.now();
            this.autoFlagMines();
        }
    }

    autoFlagMines() {
        for (let r = 0; r < this.rows; r++) {
            for (let c = 0; c < this.cols; c++) {
                if (this.minePositions.has(r * this.cols + c) && !this.flagged[r][c]) {
                    this.flagged[r][c] = true;
                    this.flaggedCount++;
                }
            }
        }
    }

    revealAllMines() {
        for (let r = 0; r < this.rows; r++) {
            for (let c = 0; c < this.cols; c++) {
                if (this.minePositions.has(r * this.cols + c)) {
                    this.revealed[r][c] = true;
                }
            }
        }
    }
}

class MinesweeperUI {
    constructor() {
        this.difficultyName = 'Easy';
        this.game = new MinesweeperGame(
            DIFFICULTIES[this.difficultyName].rows,
            DIFFICULTIES[this.difficultyName].cols,
            DIFFICULTIES[this.difficultyName].mines
        );
        this.cells = [];

        this.boardEl = document.getElementById('gameBoard');
        this.minesEl = document.getElementById('minesLeft');
        this.stepsEl = document.getElementById('steps');
        this.timeEl = document.getElementById('time');
        this.statusEl = document.getElementById('gameStatus');
        this.difficultyButtons = {
            Easy: document.getElementById('difficultyEasy'),
            Medium: document.getElementById('difficultyMedium'),
            Hard: document.getElementById('difficultyHard'),
        };

        this.createBoard();
        this.bindControls();
        this.updateFontSize();
        window.addEventListener('resize', () => this.updateFontSize());
        setInterval(() => {
            this.timeEl.textContent = this.game.elapsed();
        }, 500);
        this.render();
    }

    createBoard() {
        this.boardEl.innerHTML = '';
        this.boardEl.style.gridTemplateColumns = `repeat(${this.game.cols}, 1fr)`;
        this.cells = [];
        for (let r = 0; r < this.game.rows; r++) {
            this.cells[r] = [];
            for (let c = 0; c < this.game.cols; c++) {
                const cell = document.createElement('div');
                cell.className = 'cell';
                cell.dataset.row = r;
                cell.dataset.col = c;
                cell.addEventListener('click', () => {
                    if (this.game.revealed[r][c]) {
                        this.game.chord(r, c);
                    } else {
                        this.game.reveal(r, c);
                    }
                    this.render();
                });
                cell.addEventListener('contextmenu', (e) => {
                    e.preventDefault();
                    this.game.toggleFlag(r, c);
                    this.render();
                });
                this.cells[r][c] = cell;
                this.boardEl.appendChild(cell);
            }
        }
    }

    bindControls() {
        document.getElementById('restart').addEventListener('click', () => {
            this.restartGame();
        });
        for (const [name, btn] of Object.entries(this.difficultyButtons)) {
            btn.addEventListener('click', () => this.setDifficulty(name));
        }
    }

    setDifficulty(name) {
        const preset = DIFFICULTIES[name];
        this.difficultyName = name;
        this.game.reset(preset.rows, preset.cols, preset.mines);
        for (const [key, btn] of Object.entries(this.difficultyButtons)) {
            btn.classList.toggle('active', key === name);
        }
        this.createBoard();
        this.updateFontSize();
        this.render();
    }

    restartGame() {
        this.game.reset();
        this.render();
    }

    updateFontSize() {
        const cellPx = this.boardEl.clientWidth / this.game.cols;
        const fontSize = Math.max(10, Math.round(cellPx * 0.55));
        this.boardEl.style.setProperty('--cell-font', `${fontSize}px`);
    }

    render() {
        const game = this.game;
        for (let r = 0; r < game.rows; r++) {
            for (let c = 0; c < game.cols; c++) {
                const cell = this.cells[r][c];
                cell.className = 'cell';
                if (game.revealed[r][c]) {
                    cell.classList.add('revealed');
                    if (game.minePositions.has(r * game.cols + c)) {
                        cell.classList.add('mine');
                        cell.textContent = '💣';
                        if (
                            game.explodedMine &&
                            game.explodedMine[0] === r &&
                            game.explodedMine[1] === c
                        ) {
                            cell.classList.add('exploded');
                        }
                    } else if (game.board[r][c] > 0) {
                        cell.classList.add(`number-${game.board[r][c]}`);
                        cell.textContent = game.board[r][c];
                    } else {
                        cell.textContent = '';
                    }
                } else if (game.flagged[r][c]) {
                    cell.classList.add('flagged');
                    cell.textContent = '';
                } else {
                    cell.textContent = '';
                }
            }
        }

        this.minesEl.textContent = game.minesLeft();
        this.stepsEl.textContent = game.steps;
        this.timeEl.textContent = game.elapsed();

        if (game.gameOver) {
            if (game.gameWon) {
                this.statusEl.textContent = '恭喜！你赢了！';
                this.statusEl.className = 'game-status win';
            } else {
                this.statusEl.textContent = '游戏结束！踩到地雷了！';
                this.statusEl.className = 'game-status lose';
            }
        } else {
            this.statusEl.textContent = '游戏进行中...';
            this.statusEl.className = 'game-status';
        }
    }
}

if (typeof module !== 'undefined' && module.exports) {
    module.exports = { DIFFICULTIES, MinesweeperGame, MinesweeperUI };
}

if (typeof document !== 'undefined') {
    document.addEventListener('DOMContentLoaded', () => {
        new MinesweeperUI();
    });
}
