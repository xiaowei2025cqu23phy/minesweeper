// 扫雷游戏：纯逻辑（MinesweeperGame）与 DOM 绑定（MinesweeperUI）分离。
// 逻辑部分不依赖 DOM，可在 Node 中直接单元测试。

const DIFFICULTIES = {
    Easy: { rows: 9, cols: 9, mines: 10 },
    Medium: { rows: 16, cols: 16, mines: 40 },
    Hard: { rows: 16, cols: 30, mines: 99 },
};

function freshSeed(previous) {
    const value = globalThis.crypto?.getRandomValues
        ? globalThis.crypto.getRandomValues(new Uint32Array(1))[0]
        : Math.floor(Math.random() * 0x100000000);
    return value && value !== previous ? value : ((previous + 1) >>> 0) || 1;
}

class MinesweeperGame {
    constructor(rows = 9, cols = 9, mines = 10, seed = null) {
        this.reset(rows, cols, mines, seed);
    }

    reset(rows = this.rows, cols = this.cols, mines = this.mines, seed = null) {
        this.seed = seed == null ? freshSeed(this.seed) : seed >>> 0;
        this.rngState = this.seed;
        this.history = [];
        this.rows = rows;
        this.cols = cols;
        this.mines = Math.max(0, Math.min(Math.trunc(mines), rows * cols - 1));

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
        return Number.isInteger(r) && Number.isInteger(c)
            && r >= 0 && r < this.rows && c >= 0 && c < this.cols;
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

    // Mulberry32，零种子同样可用。
    random() {
        this.rngState = (this.rngState + 0x6D2B79F5) >>> 0;
        let t = this.rngState;
        t = Math.imul(t ^ (t >>> 15), t | 1);
        t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
        return ((t ^ (t >>> 14)) >>> 0) / 0x100000000;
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
            const j = Math.floor(this.random() * (i + 1));
            [candidates[i], candidates[j]] = [candidates[j], candidates[i]];
        }
        const count = Math.min(this.mines, candidates.length);
        this.minePositions = new Set(
            candidates.slice(0, count).map(([r, c]) => r * this.cols + c)
        );
        this.mines = count;
        this.computeNumbers();
        this.minesPlaced = true;
    }

    // 确定性布雷（测试与自定义关卡用）
    setMines(positions) {
        this.minePositions = new Set();
        for (const position of positions) {
            if (!Array.isArray(position)) continue;
            const [r, c] = position;
            if (this.inBounds(r, c)) this.minePositions.add(r * this.cols + c);
        }
        this.mines = this.minePositions.size;
        this.computeNumbers();
        this.minesPlaced = true;
        this.history = [];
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

    saveState() {
        const { history, ...state } = this;
        history.push({
            ...state,
            board: this.board.map(row => row.slice()),
            revealed: this.revealed.map(row => row.slice()),
            flagged: this.flagged.map(row => row.slice()),
            minePositions: new Set(this.minePositions),
            explodedMine: this.explodedMine && this.explodedMine.slice(),
        });
    }

    canUndo() {
        return this.history.length > 0;
    }

    undo() {
        if (!this.canUndo()) return false;
        Object.assign(this, this.history.pop());
        return true;
    }

    // 连开和提示共用可见信息，邻格保留行优先顺序。
    frontier(r, c) {
        let remaining = this.board[r][c];
        const targets = [];
        for (const [i, j] of this.neighbors(r, c)) {
            if (this.flagged[i][j]) remaining--;
            else if (!this.revealed[i][j]) targets.push([i, j]);
        }
        return { remaining, targets };
    }

    hint() {
        if (this.gameOver) return null;
        const hidden = (r, c) => !this.revealed[r][c] && !this.flagged[r][c];
        if (!this.minesPlaced) {
            const row = Math.floor(this.rows / 2);
            const col = Math.floor(this.cols / 2);
            if (hidden(row, col)) return { action: 'reveal', row, col };
            for (let r = 0; r < this.rows; r++) {
                for (let c = 0; c < this.cols; c++) {
                    if (hidden(r, c)) return { action: 'reveal', row: r, col: c };
                }
            }
            return null;
        }
        for (const action of ['reveal', 'flag']) {
            for (let r = 0; r < this.rows; r++) {
                for (let c = 0; c < this.cols; c++) {
                    if (!this.revealed[r][c] || this.board[r][c] <= 0) continue;
                    const { remaining, targets } = this.frontier(r, c);
                    if (!targets.length) continue;
                    if (remaining === (action === 'reveal' ? 0 : targets.length)) {
                        const [row, col] = targets[0];
                        return { action, row, col };
                    }
                }
            }
        }
        return null;
    }

    reveal(r, c) {
        if (this.gameOver || !this.inBounds(r, c)) return;
        if (this.revealed[r][c] || this.flagged[r][c]) return;
        this.saveState();
        if (!this.minesPlaced) this.placeMines(r, c);
        if (this.startTime === null) this.startTime = Date.now();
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
        this.saveState();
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
        const { remaining, targets } = this.frontier(r, c);
        if (remaining !== 0 || !targets.length) return;

        this.saveState();
        this.steps++;
        for (const [nr, nc] of targets) {
            if (this.gameOver) break;
            if (!this.revealed[nr][nc]) this.open(nr, nc);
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

const MODES = { Easy: '初级', Medium: '中级', Hard: '高级', Custom: '自定义', Daily: '每日挑战' };
const DAILY = { rows: 12, cols: 12, mines: 24 };
const byId = id => document.getElementById(id);
const pad = value => String(value).padStart(2, '0');
const duration = seconds => pad(Math.floor(seconds / 60)) + ':' + pad(seconds % 60);

function setText(element, value) {
    if (element.textContent !== String(value)) element.textContent = value;
}

function storageRead(key) {
    try {
        return localStorage.getItem('scanmines.v2.' + key);
    } catch {
        return null;
    }
}

function storageWrite(key, value) {
    try {
        localStorage.setItem('scanmines.v2.' + key, value);
        return true;
    } catch {
        return false;
    }
}

function emptyStats() {
    return { played: 0, wins: 0, streak: 0, best: 0, time: null };
}

function loadStats() {
    let saved;
    try {
        saved = JSON.parse(storageRead('stats'));
    } catch {
        saved = null;
    }
    const result = {};
    const count = n => Number.isSafeInteger(n) && n >= 0;
    for (const mode of Object.keys(MODES)) {
        const s = saved?.[mode];
        result[mode] = s && [s.played, s.wins, s.streak, s.best].every(count)
            && s.streak <= s.best && s.best <= s.wins && s.wins <= s.played
            && (s.wins ? count(s.time) : s.time === null)
            ? s : emptyStats();
    }
    return result;
}

class MinesweeperUI {
    constructor() {
        this.difficultyName = 'Easy';
        this.spec = DIFFICULTIES.Easy;
        this.game = new MinesweeperGame();
        this.cells = [];
        this.boardEl = byId('gameBoard');
        this.minesEl = byId('minesLeft');
        this.stepsEl = byId('steps');
        this.timeEl = byId('time');
        this.statusEl = byId('gameStatus');
        this.difficultyButtons = {
            Easy: byId('difficultyEasy'), Medium: byId('difficultyMedium'), Hard: byId('difficultyHard'),
            Custom: byId('custom'), Daily: byId('daily'),
        };
        this.stats = loadStats();
        this.recorded = false;
        this.sound = false;
        const theme = storageRead('theme');
        this.applyTheme(theme === 'light' || theme === 'dark' ? theme :
            (window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'));
        this.bindControls();
        this.bindBoard();
        this.createBoard();
        this.render();
    }

    createBoard() {
        const { rows, cols } = this.game;
        if (this.cells.length === rows && this.cells[0]?.length === cols) return;
        this.boardEl.style.setProperty('--cols', cols);
        this.updateFontSize();
        const fragment = document.createDocumentFragment();
        this.cells = Array.from({ length: rows }, (_, r) =>
            Array.from({ length: cols }, (_, c) => {
                const cell = document.createElement('button');
                cell.dataset.row = r;
                cell.dataset.col = c;
                cell.tabIndex = -1;
                fragment.append(cell);
                return cell;
            })
        );
        this.boardEl.replaceChildren(fragment);
        this.cursor = this.cells[0][0];
        this.cursor.tabIndex = 0;
    }

    updateFontSize() {
        const side = Math.max(this.game.rows, this.game.cols);
        this.boardEl.classList.toggle('compact', side > 9);
        this.boardEl.classList.toggle('large', side > 16);
        document.querySelector('main').classList.toggle('wide', this.game.cols > 16);
    }

    setCursor(cell, focus = false) {
        if (cell !== this.cursor) {
            this.cursor.tabIndex = -1;
            this.cursor = cell;
            cell.tabIndex = 0;
        }
        if (focus) {
            cell.focus({ preventScroll: true });
            cell.scrollIntoView({ block: 'nearest', inline: 'nearest' });
        }
    }

    play(cell, flag = false) {
        const r = Number(cell.dataset.row);
        const c = Number(cell.dataset.col);
        const game = this.game;
        if (game.gameOver) return;
        this.setCursor(cell);
        const steps = game.steps;
        if (flag) game.toggleFlag(r, c);
        else if (game.revealed[r][c]) game.chord(r, c);
        else game.reveal(r, c);
        if (steps === game.steps) return;
        this.suggestion = null;
        this.render();
        this.beep(game.gameOver ? (game.gameWon ? 880 : 110) : flag ? 520 : 360);
    }

    bindBoard() {
        const board = this.boardEl;
        const cellOf = e => e.target.closest('.cell');
        let press = null;
        let suppress = false;
        let lastTouch = -Infinity;
        const cancel = () => {
            if (!press) return;
            clearTimeout(press.timer);
            press = null;
            suppress = true;
        };
        this.resetPress = () => {
            cancel();
            suppress = false;
        };
        board.addEventListener('pointerdown', e => {
            cancel();
            if (!e.isPrimary) return;
            suppress = false;
            if (e.pointerType === 'mouse') {
                lastTouch = -Infinity;
                return;
            }
            const cell = cellOf(e);
            if (!cell || e.button !== 0) return;
            lastTouch = performance.now();
            press = { id: e.pointerId, x: e.clientX, y: e.clientY };
            press.timer = setTimeout(() => {
                cancel();
                this.play(cell, true);
            }, 450);
        });
        board.addEventListener('pointermove', e => {
            if (press?.id === e.pointerId && Math.hypot(e.clientX - press.x, e.clientY - press.y) > 10) cancel();
        });
        board.addEventListener('pointerup', e => {
            if (press?.id !== e.pointerId) return;
            clearTimeout(press.timer);
            press = null;
        });
        for (const event of ['pointercancel', 'lostpointercapture']) board.addEventListener(event, cancel);
        byId('viewport').addEventListener('scroll', cancel);
        window.addEventListener('blur', cancel);
        document.addEventListener('visibilitychange', cancel);
        board.addEventListener('click', e => {
            const cell = cellOf(e);
            if (!cell || suppress) return;
            this.play(cell);
        });
        board.addEventListener('contextmenu', e => {
            e.preventDefault();
            const cell = cellOf(e);
            if (cell && e.pointerType !== 'touch' && performance.now() - lastTouch > 1200) this.play(cell, true);
        });
        board.addEventListener('keydown', e => {
            const cell = cellOf(e);
            if (!cell || e.ctrlKey || e.altKey || e.metaKey) return;
            suppress = false;
            const moves = { ArrowLeft: [0,-1], ArrowRight: [0,1], ArrowUp: [-1,0], ArrowDown: [1,0] };
            const move = moves[e.key];
            if (move) {
                e.preventDefault();
                const next = this.cells[Number(cell.dataset.row) + move[0]]?.[Number(cell.dataset.col) + move[1]];
                if (next) this.setCursor(next, true);
            } else if (['f', 'F', 'Enter', ' '].includes(e.key)) {
                e.preventDefault();
                if (!e.repeat) this.play(cell, e.key.toLowerCase() === 'f');
            }
        });
    }

    bindControls() {
        byId('restart').onclick = () => this.restartGame();
        byId('retryGame').onclick = () => this.restartGame(true);
        for (const [mode, button] of Object.entries(this.difficultyButtons)) {
            button.onclick = () => this.setDifficulty(mode);
            byId('statMode').add(new Option(MODES[mode], mode));
        }
        byId('custom').onclick = () => {
            this.validateSettings(false);
            byId('customDialog').showModal();
        };
        byId('settings').oninput = () => this.validateSettings(true);
        byId('settings').onsubmit = e => {
            e.preventDefault();
            const spec = this.validateSettings(true);
            if (!spec) {
                byId('settings').querySelector('[aria-invalid="true"]').focus();
                return;
            }
            byId('customDialog').close();
            this.setDifficulty('Custom', spec);
        };
        byId('hint').onclick = () => {
            this.suggestion = this.game.hint();
            this.render();
            if (this.suggestion) {
                const { row, col } = this.suggestion;
                this.setCursor(this.cells[row][col], true);
            } else {
                this.message('无可确定提示，请检查旗标或尝试其他区域', 'bulb', true);
            }
        };
        byId('undo').onclick = () => {
            if (!this.game.undo()) return;
            if (this.recorded) {
                if (this.previousStats) {
                    this.stats[this.difficultyName] = this.previousStats;
                    this.persistStats();
                }
                this.recorded = false;
                this.previousStats = null;
            }
            this.suggestion = null;
            this.render();
            this.message('已撤销上一步', 'undoIcon');
        };
        byId('showHelp').onclick = () => byId('helpDialog').showModal();
        byId('showStats').onclick = () => {
            byId('statMode').value = this.difficultyName;
            this.showStats();
            byId('statsDialog').showModal();
        };
        byId('statMode').onchange = () => this.showStats();
        byId('clearStats').onclick = () => byId('confirmDialog').showModal();
        byId('confirmReset').onclick = () => {
            for (const mode in this.stats) {
                this.stats[mode] = emptyStats();
            }
            this.previousStats = null;
            this.persistStats();
            this.showStats();
            byId('confirmDialog').close();
        };
        for (const btn of document.querySelectorAll('dialog .close')) {
            btn.onclick = () => btn.closest('dialog').close();
        }
        byId('theme').onclick = () => {
            const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
            this.applyTheme(next);
            storageWrite('theme', next);
        };
        byId('sound').onclick = () => {
            this.sound = !this.sound;
            if (this.sound) this.beep(640);
            const btn = byId('sound');
            btn.setAttribute('aria-pressed', this.sound);
            btn.title = this.sound ? '关闭音效' : '开启音效';
            btn.querySelector('use').setAttribute('href', this.sound ? '#volume' : '#mute');
        };
    }

    validateSettings(report) {
        const [rows, cols, mines] = ['rows', 'cols', 'mines'].map(id => byId(id).valueAsNumber);
        const valid = (value, min, max) => Number.isInteger(value) && value >= min && value <= max;
        const dimensions = valid(rows, 5, 24) && valid(cols, 5, 30);
        const max = dimensions ? rows * cols - 9 : 711;
        byId('mines').max = max;
        setText(byId('limit'), dimensions ? '当前最多可放 ' + max + ' 颗雷。' : '请先输入有效的行列数。');
        const errors = {
            rows: valid(rows, 5, 24) ? '' : '行数应为 5–24 的整数',
            cols: valid(cols, 5, 30) ? '' : '列数应为 5–30 的整数',
            mines: valid(mines, 1, max) ? '' : '雷数应为 1–' + max + ' 的整数',
        };
        for (const id in errors) byId(id).setAttribute('aria-invalid', report && !!errors[id]);
        const error = Object.values(errors).find(Boolean);
        setText(byId('error'), report && error ? error : '');
        return error ? null : { rows, cols, mines };
    }

    setDifficulty(name, custom) {
        this.difficultyName = name;
        this.spec = custom || (name === 'Daily' ? DAILY : DIFFICULTIES[name]);
        this.restartGame();
    }

    restartGame(replay = false) {
        this.resetPress();
        const { rows, cols, mines } = this.spec;
        let seed = replay ? this.game.seed : null;
        if (!replay && this.difficultyName === 'Daily') {
            const date = new Date();
            seed = date.getFullYear() * 10000 + (date.getMonth() + 1) * 100 + date.getDate();
        }
        this.game.reset(rows, cols, mines, seed);
        this.recorded = false;
        this.previousStats = null;
        this.suggestion = null;
        this.createBoard();
        this.setCursor(this.cells[0][0]);
        byId('viewport').scrollTo(0, 0);
        this.render();
    }

    applyTheme(theme) {
        document.documentElement.dataset.theme = theme;
        const light = theme === 'light';
        const btn = byId('theme');
        btn.title = light ? '切换至深色主题' : '切换至浅色主题';
        btn.setAttribute('aria-label', btn.title);
        btn.querySelector('use').setAttribute('href', light ? '#moon' : '#sun');
        document.querySelector('[name="theme-color"]').content = light ? '#ecf2f5' : '#090e13';
    }

    beep(frequency) {
        if (!this.sound) return;
        try {
            this.audio ??= new (window.AudioContext || window.webkitAudioContext)();
            const ctx = this.audio;
            if (ctx.state === 'suspended') ctx.resume().catch(() => {});
            const tone = ctx.createOscillator();
            const level = ctx.createGain();
            tone.frequency.value = frequency;
            level.gain.setValueAtTime(.055, ctx.currentTime);
            level.gain.exponentialRampToValueAtTime(.001, ctx.currentTime + .14);
            tone.connect(level).connect(ctx.destination);
            tone.start();
            tone.stop(ctx.currentTime + .15);
        } catch {
            this.sound = false;
            this.message('当前浏览器无法播放音效', 'mute');
        }
    }

    persistStats() {
        this.storageFailed = !storageWrite('stats', JSON.stringify(this.stats));
    }

    recordResult() {
        if (this.recorded) return;
        this.recorded = true;
        const s = this.stats[this.difficultyName];
        this.previousStats = { ...s };
        s.played++;
        if (this.game.gameWon) {
            s.wins++;
            s.streak++;
            s.best = Math.max(s.best, s.streak);
            s.time = Math.min(s.time ?? Infinity, this.game.elapsed());
        } else {
            s.streak = 0;
        }
        this.persistStats();
    }

    showStats() {
        const s = this.stats[byId('statMode').value];
        const records = {
            完成局数: s.played, 胜场: s.wins, 胜率: s.played ? Math.round(100 * s.wins / s.played) + '%' : '—',
            当前连胜: s.streak, 最佳连胜: s.best, 最佳用时: s.time === null ? '—' : duration(s.time),
        };
        byId('records').replaceChildren(...Object.entries(records).map(([name, value]) => {
            const item = document.createElement('div');
            const label = document.createElement('dt');
            label.textContent = name;
            const data = document.createElement('dd');
            data.textContent = value;
            item.append(label, data);
            return item;
        }));
        setText(byId('statNote'), this.storageFailed ? '无法写入本地存储，变更仅在本页有效。'
            : s.played ? '本机记录，撤销结算时同步回退。' : '此模式尚未完成对局。');
        byId('clearStats').disabled = !Object.values(this.stats).some(record => record.played);
    }

    message(text, icon = 'target', hint = false) {
        const bar = byId('message');
        bar.classList.toggle('hint', hint);
        const use = bar.querySelector('use');
        if (use.getAttribute('href') !== '#' + icon) use.setAttribute('href', '#' + icon);
        setText(bar.querySelector('span'), text);
    }

    renderCell(cell, r, c) {
        const g = this.game;
        let style = 'cell';
        let label = '未翻开';
        let icon = '';
        let text = '';
        if (g.revealed[r][c]) {
            style += ' revealed';
            const n = g.board[r][c];
            if (n === -1) {
                const hit = g.explodedMine?.[0] === r && g.explodedMine[1] === c;
                style += hit ? ' mine exploded' : ' mine';
                label = hit ? '踩中的地雷' : '地雷';
                icon = 'mine';
            } else if (n) {
                style += ' number-' + n;
                label = '周围有 ' + n + ' 颗雷';
                text = String(n);
            } else {
                label = '空白';
            }
        } else if (g.flagged[r][c]) {
            const wrong = g.gameOver && !g.gameWon;
            style += wrong ? ' wrong' : ' flagged';
            icon = wrong ? 'close' : 'flag';
            label = wrong ? '错误标记' : '已插旗';
        }
        if (this.suggestion?.row === r && this.suggestion.col === c) {
            style += ' suggest';
            label += this.suggestion.action === 'flag' ? '，建议插旗' : '，建议翻开';
        }
        const description = '第 ' + (r + 1) + ' 行第 ' + (c + 1) + ' 列，' + label;
        if (cell.getAttribute('aria-label') !== description) {
            cell.className = style;
            cell.setAttribute('aria-label', description);
            if (icon) cell.innerHTML = '<svg aria-hidden="true"><use href="#' + icon + '"/></svg>';
            else cell.textContent = text;
        }
        if (cell.getAttribute('aria-disabled') !== String(g.gameOver)) {
            cell.setAttribute('aria-disabled', g.gameOver);
        }
    }

    render() {
        const g = this.game;
        const mode = this.difficultyName;
        const running = g.startTime !== null && !g.gameOver;
        this.cells.forEach((row, r) => row.forEach((cell, c) => this.renderCell(cell, r, c)));
        setText(this.minesEl, pad(g.minesLeft()));
        setText(this.stepsEl, pad(g.steps));
        const tick = () => setText(this.timeEl, duration(g.elapsed()));
        tick();
        if (running && !this.timer) this.timer = setInterval(tick, 250);
        if (!running && this.timer) {
            clearInterval(this.timer);
            this.timer = null;
        }
        const safe = g.rows * g.cols - g.mines;
        const progress = Math.floor(100 * (g.revealedCount - Number(!!g.explodedMine)) / safe);
        setText(byId('percent'), progress);
        byId('fill').style.width = progress + '%';
        document.querySelector('.telemetry').classList.toggle('running', running);
        for (const [name, btn] of Object.entries(this.difficultyButtons)) {
            if (btn.getAttribute('aria-pressed') !== String(name === mode)) btn.setAttribute('aria-pressed', name === mode);
        }
        const disableUndo = !g.canUndo();
        if (byId('undo').disabled !== disableUndo) byId('undo').disabled = disableUndo;
        if (byId('hint').disabled !== g.gameOver) byId('hint').disabled = g.gameOver;
        const field = this.boardEl.closest('.field');
        field.classList.toggle('win', g.gameWon);
        field.classList.toggle('lose', g.gameOver && !g.gameWon);
        setText(this.statusEl, g.gameWon ? '扫描完成' : g.gameOver ? '触雷失败' : running ? '扫描中' : '准备就绪');
        setText(byId('spec'), MODES[mode] + '  ·  ' + g.rows + ' × ' + g.cols);
        const date = String(g.seed).replace(/^(\d{4})(\d{2})(\d{2})$/, '$1-$2-$3');
        setText(byId('seed'), mode === 'Daily' ? date : 'SEED ' + g.seed);
        if (g.gameOver) {
            this.recordResult();
            this.message(g.gameWon ? '扫雷成功！用时 ' + duration(g.elapsed()) + '，共 ' + g.steps + ' 步'
                : '踩到地雷！可撤销上一步继续挑战', g.gameWon ? 'check' : 'mine');
        } else if (this.suggestion) {
            const { action, row, col } = this.suggestion;
            this.message('建议' + (action === 'flag' ? '插旗' : '翻开') + ' · 第 ' + (row + 1) + ' 行，第 ' + (col + 1) + ' 列', 'bulb', true);
        } else if (mode === 'Daily') {
            this.message('每日挑战 · 种子 ' + g.seed + (running ? '' : ' · 首击安全'), 'calendar');
        } else if (running) {
            this.message('已翻开 ' + g.revealedCount + ' / ' + safe + ' 个安全格');
        } else {
            this.message('点击任意格开始扫描，首次翻开安全');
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
