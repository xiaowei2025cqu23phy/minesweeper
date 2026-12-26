// Real-browser smoke test for the static Web app.
// Requires Node.js 22+ (global WebSocket/fetch) and Edge, Chrome or Chromium.
// The browser is driven over the Chrome DevTools Protocol; no npm dependency.
'use strict';

const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

const ROOT = path.resolve(__dirname, '..');
const url = pathToFileURL(path.join(ROOT, 'scanmines.html')).href;
const shotsDir = process.env.SCANMINES_WEB_SHOTS
    ? path.resolve(process.env.SCANMINES_WEB_SHOTS) : null;
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

function findOnPath(names) {
    for (const name of names) {
        for (const dir of (process.env.PATH || '').split(path.delimiter)) {
            const candidate = path.join(dir, name);
            if (dir && fs.existsSync(candidate)) return candidate;
        }
    }
    return null;
}

function findBrowser() {
    if (process.env.SCANMINES_BROWSER) return process.env.SCANMINES_BROWSER;
    const candidates = process.platform === 'win32'
        ? [
            'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
            'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
            'C:/Program Files/Google/Chrome/Application/chrome.exe',
            'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
        ]
        : process.platform === 'darwin'
            ? [
                '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
                '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
                '/Applications/Chromium.app/Contents/MacOS/Chromium',
            ]
            : ['/usr/bin/google-chrome', '/usr/bin/google-chrome-stable',
               '/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/microsoft-edge'];
    return candidates.find(candidate => fs.existsSync(candidate))
        || findOnPath(process.platform === 'win32'
            ? ['msedge.exe', 'chrome.exe'] : ['google-chrome', 'chromium', 'chromium-browser']);
}

if (typeof WebSocket === 'undefined') {
    console.log('SKIP WEB UI TESTS: Node.js 22 or newer is required.');
    process.exit(0);
}
const browserPath = findBrowser();
if (!browserPath) {
    console.log('SKIP WEB UI TESTS: Edge, Chrome or Chromium was not found.');
    process.exit(0);
}

const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'scanmines-browser-'));
const args = [
    '--headless=new', '--disable-gpu', '--hide-scrollbars', '--no-first-run',
    '--no-default-browser-check', '--disable-dev-shm-usage', '--disable-extensions',
    '--window-size=1440,1000', '--remote-debugging-port=0',
    '--user-data-dir=' + profile,
];
if (process.platform === 'linux' && process.getuid?.() === 0) args.push('--no-sandbox');
args.push('about:blank');
const browser = spawn(browserPath, args, { windowsHide: true, stdio: 'ignore' });

let send = null;
let ws = null;

async function suite() {
    for (let i = 0; i < 150 && !fs.existsSync(path.join(profile, 'DevToolsActivePort')); i++) {
        await sleep(200);
    }
    const portFile = path.join(profile, 'DevToolsActivePort');
    assert.ok(fs.existsSync(portFile), 'browser DevTools port did not appear');
    const port = Number(fs.readFileSync(portFile, 'utf8').split('\n')[0]);
    const targets = await (await fetch('http://127.0.0.1:' + port + '/json/list')).json();
    const tab = targets.find(target => target.type === 'page');
    assert.ok(tab, 'no browser page target');

    ws = new WebSocket(tab.webSocketDebuggerUrl);
    await new Promise((resolve, reject) => {
        ws.onopen = resolve;
        ws.onerror = reject;
    });

    let id = 0;
    const callbacks = new Map();
    ws.onmessage = event => {
        const message = JSON.parse(event.data);
        if (message.id) {
            const callback = callbacks.get(message.id);
            if (!callback) return;
            callbacks.delete(message.id);
            callback(message);
        }
        if (message.method === 'Runtime.exceptionThrown') {
            console.error('Page exception:', message.params.exceptionDetails);
        }
    };
    send = (method, params = {}) => new Promise((resolve, reject) => {
        const callId = ++id;
        const timeout = setTimeout(() => {
            callbacks.delete(callId);
            reject(new Error('CDP timeout: ' + method));
        }, 15000);
        callbacks.set(callId, message => {
            clearTimeout(timeout);
            if (message.error) reject(new Error(message.error.message));
            else resolve(message.result);
        });
        ws.send(JSON.stringify({ id: callId, method, params }));
    });

    const ev = async expression => {
        const result = await send('Runtime.evaluate', {
            expression, returnByValue: true, awaitPromise: true, userGesture: true,
        });
        if (result.exceptionDetails) {
            throw new Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text);
        }
        return result.result.value;
    };
    const waitFor = async (expression, label) => {
        for (let i = 0; i < 120; i++) {
            try {
                if (await ev(expression)) return;
            } catch { /* navigation may still be settling */ }
            await sleep(100);
        }
        throw new Error('timed out waiting for ' + label);
    };
    const shot = async name => {
        if (!shotsDir) return;
        fs.mkdirSync(shotsDir, { recursive: true });
        await sleep(150);
        const { data } = await send('Page.captureScreenshot');
        fs.writeFileSync(path.join(shotsDir, name + '.png'), Buffer.from(data, 'base64'));
    };
    const resize = async (width, height, mobile) => {
        await send('Emulation.setDeviceMetricsOverride', {
            width, height, deviceScaleFactor: 1, mobile,
        });
        await sleep(100);
        const info = await ev("[innerWidth,document.documentElement.scrollWidth,"
            + "document.documentElement.scrollHeight,$('viewport').clientWidth,$('viewport').scrollWidth]");
        assert.equal(info[0], info[1], `page overflow at ${width}px: ${info}`);
    };

    await send('Page.enable');
    await send('Runtime.enable');
    await send('Emulation.setEmulatedMedia', {
        features: [{ name: 'prefers-color-scheme', value: 'dark' }],
    });
    await send('Page.navigate', { url });
    await waitFor("document.readyState === 'complete' && document.querySelectorAll('.cell').length === 81",
        'initial Easy board');
    await ev("window.$=id=>document.getElementById(id);"
        + "window.cell=(r,c)=>document.querySelector('.cell[data-row=\"'+r+'\"][data-col=\"'+c+'\"]');"
        + "window.key=k=>document.activeElement.dispatchEvent(new KeyboardEvent('keydown',{key:k,bubbles:true}))");

    // Start each run with clean local state even if a shared browser profile is ever used.
    await ev("localStorage.clear(); $('showStats').click(); $('statsDialog').close()");

    await resize(390, 844, true);
    await shot('phone-mobile');
    assert.equal(await ev("document.querySelectorAll('#gameBoard .cell').length"), 81);
    assert.equal(await ev("document.querySelectorAll('#gameBoard .cell').length !== 0 && getComputedStyle($('gameBoard')).display"), 'grid');
    assert.equal(await ev("$('undo').disabled"), true);
    assert.equal(await ev("$('hint').disabled"), false);

    await ev("window.original=cell(0,0); $('hint').click()");
    assert.ok(await ev("document.activeElement===cell(4,4)&&cell(4,4).classList.contains('suggest')"));
    await ev("key('ArrowRight'); key('f'); key('Enter')");
    assert.equal(await ev("$('steps').textContent"), '01');
    await ev("key(' '); key('F'); key('Enter')");
    await shot('playing-mobile');
    await ev("$('undo').click(); $('retryGame').click()");
    assert.ok(await ev("original===cell(0,0)&&$('undo').disabled"));

    // Real touch input: hold to flag, then cancel a second hold with touchCancel.
    await send('Emulation.setTouchEmulationEnabled', { enabled: true });
    const touch = async (type, points) => send('Input.dispatchTouchEvent', { type, touchPoints: points });
    const xy = await ev("(()=>{let b=cell(4,4).getBoundingClientRect();return {x:b.x+10,y:b.y+10}})()");
    await touch('touchStart', [xy]);
    await sleep(600);
    await touch('touchEnd', []);
    await sleep(180);
    assert.ok(await ev("cell(4,4).classList.contains('flagged')&&$('steps').textContent==='01'"));
    await touch('touchStart', [xy]);
    await touch('touchCancel', []);
    await sleep(520);
    assert.equal(await ev("$('steps').textContent"), '01');
    await send('Emulation.setTouchEmulationEnabled', { enabled: false });

    await ev("$('difficultyHard').click()");
    await resize(390, 844, true);
    await shot('hard-mobile');
    await ev("$('hint').click()");
    assert.ok(await ev("$('viewport').scrollLeft>0&&document.activeElement===cell(8,15)"));
    await ev("$('daily').click(); $('theme').click(); localStorage.removeItem('scanmines.v2.stats')");

    // A 5x5 board with 16 mines has exactly nine safe cells around a center first click.
    // Opening (2,2) therefore wins immediately, giving a deterministic stats scenario.
    await ev("$('custom').click(); $('rows').value=0; $('settings').requestSubmit()");
    assert.ok(await ev("$('error').textContent.length>0&&$('customDialog').open"));
    await ev("$('rows').value=5; $('cols').value=5; $('mines').value=16; $('settings').requestSubmit(); cell(2,2).click()");
    const stats = () => ev("JSON.parse(localStorage.getItem('scanmines.v2.stats')).Custom");
    assert.equal(await ev("$('gameStatus').textContent"), '扫描完成');
    assert.equal((await stats()).wins, 1);
    await ev("cell(2,2).click(); $('undo').click()");
    assert.equal((await stats()).played, 0);
    await ev("cell(2,2).click(); $('showStats').click()");
    assert.equal(await ev("$('records').children.length"), 6);
    assert.equal((await stats()).played, 1);
    await ev("$('clearStats').click(); $('confirmReset').click(); $('statsDialog').close(); $('undo').click()");
    assert.equal((await stats()).played, 0);

    await ev("$('difficultyEasy').click()");
    for (const width of [320, 375, 412, 768, 925, 926, 1024, 1280, 1440]) {
        await resize(width, 1000, width < 926);
    }
    await shot('light-desktop');
    await ev("$('theme').click(); $('difficultyHard').click()");
    await resize(1440, 1000, false);
    await shot('hard-desktop');
    await ev("$('difficultyEasy').click(); cell(4,4).click()");
    await shot('playing-desktop');
    await ev("document.querySelectorAll('.cell:not(.revealed)').forEach(el=>el.click())");
    await shot('lost-desktop');
    assert.equal(await ev("JSON.parse(localStorage.getItem('scanmines.v2.stats')).Easy.played"), 1);
    await ev("$('undo').click()");
    assert.equal(await ev("JSON.parse(localStorage.getItem('scanmines.v2.stats')).Easy.played"), 0);

    // Broken storage data is replaced by a fresh record; blocked storage degrades in-memory.
    await ev("$('retryGame').click(); cell(0,0).dispatchEvent(new MouseEvent('contextmenu',{bubbles:true}));"
        + "$('theme').click(); localStorage.setItem('scanmines.v2.stats','{bad')");
    assert.equal(await ev("$('steps').textContent"), '01');
    await send('Page.reload');
    await waitFor("document.readyState === 'complete' && document.querySelectorAll('.cell').length === 81", 'reload');
    await ev("window.$=id=>document.getElementById(id);"
        + "window.cell=(r,c)=>document.querySelector('.cell[data-row=\"'+r+'\"][data-col=\"'+c+'\"]')");
    assert.equal(await ev("document.documentElement.dataset.theme"), 'light');
    assert.equal(await ev("document.querySelectorAll('.cell').length"), 81);
    await ev("$('theme').click(); Object.defineProperty(window,'localStorage',"
        + "{get(){throw new Error('blocked')}});"
        + "$('custom').click(); $('rows').value=5; $('cols').value=5; $('mines').value=16;"
        + "$('settings').requestSubmit(); cell(2,2).click(); $('showStats').click()");
    assert.ok(await ev("$('statNote').textContent.includes('无法写入')"));
    console.log('ALL WEB UI TESTS PASSED');
}

suite()
    .catch(error => {
        console.error(error);
        process.exitCode = 1;
    })
    .finally(async () => {
        if (send) {
            try { await send('Browser.close'); } catch { /* browser may already be gone */ }
        } else {
            try { browser.kill(); } catch { /* ignore */ }
        }
        try { ws?.close(); } catch { /* ignore */ }
        await sleep(300);
        if (browser.exitCode === null) {
            try { browser.kill(); } catch { /* ignore */ }
        }
        try { fs.rmSync(profile, { recursive: true, force: true, maxRetries: 3, retryDelay: 100 }); }
        catch { /* temporary browser profile */ }
        process.exit(process.exitCode || 0);
    });
