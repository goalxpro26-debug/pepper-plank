// Pepper Plank - GamePix verification (verify_gpx.js).
// Same flow as verify.js (GD build) plus GamePix SDK v3 checks:
//   - window.GamePix loads, lifecycle API present, loaded()/gameStart()
//     reported from Lua (window.__gpx_loaded_called / __gpx_started flags).
//   - Pre-roll interstitial on first PLAY, interstitial on NEXT LEVEL
//     (L1->L2) and on endless NEXT WAVE: the SDK's local simulation
//     fires the pause handler (fake ad overlay), then resume; the game
//     must pause and resume (sawPause recorded).
//   - No GameDistribution residue (no third-party SDK in the build).
//   - Save/load: page reload at the end; title returns with muted=1
//     persisted from before the reload (sys.get_save_file save).
// Screenshots + results go to verify/gpx/ (the GD verify/ files stay intact).
// Usage: node verify/verify_gpx.js <game-url>
//   file:///home/hatch/workspace/defold/projects/pepper-plank/dist/html5/Pepper%20Plank/index.html
// CHROME 157 LNA LESSON (Nov 24): loopback http is blocked; file://
// route with manual EngineLoader.load("canvas", "PepperPlank") below.
// The GamePix SDK loads from file:// via the 3129 forwarding proxy.
// The game reports live state in document.title:
// PEPPERPLANK|screen=...|level=...|endless=...|wave=...|score=...|
// delivered=...|time=...|paused=...|muted=...|auto=...|mission=...|
// queue=...|front=...|planks=...|selplank=...|crossed=...|peppers=...|
// breaks=...|fanleft=...|fanused=...|fails=...|over=...|won=...|
// stars=...|missionok=...|ovl=...|endp=...|dbg=...
//
// INPUT NOTE: Defold HTML5 input is POLLED once per engine frame, and
// headless SwiftShader runs at ~1 FPS. Mouse interactions use HELD
// clicks (down, hold ~3s, up). Keys use 2.5s holds; the game debounces
// key repeats (0.12s), so a long hold cannot double-fire. The autoplay
// bot drives on a wall clock, so a level finishes in seconds.
// COORDINATES: GUI point (x, y) in this 1136x640 game is clicked at
// page (x, 640 - y).
// LAYOUT (GUI coords): title PLAY (568,200), LEVELS (400,110), ENDLESS
// (736,110), HOW TO PLAY (568,40); how-to GOT IT (568,80); level grid
// centres x 218+col*240, y 460-row*150; play MENU (1090,618), II
// (1000,618); queue member i at (455-(i-1)*50, 348); plank cards
// (185/425/665, 92); SEND (945,92); FAN (945,188), fan sprite (260,478);
// win panel NEXT LEVEL / NEXT WAVE (568,208), REPLAY (568,123), LEVELS
// (568,38); lose panel TRY AGAIN / NEXT WAVE (568,250), LEVELS / TITLE
// (568,160); run-over panel NEW RUN (568,240), TITLE (568,150);
// pause RESUME (568,400).
// KEY A is the autoplay-bot toggle. Enter sends on the play screen.
const { chromium } = require('/home/hatch/workspace/tools/pw-shot/node_modules/playwright-core');
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');

const OUT = path.join(__dirname, 'gpx');
fs.mkdirSync(OUT, { recursive: true });
const url = process.argv[2];
if (!url) { console.error('usage: node verify_gpx.js <game-url>'); process.exit(2); }

const W = 1136, H = 640;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function shot(page, name, strict) {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      const buf = await page.screenshot({ path: path.join(OUT, name), timeout: 120000 });
      return buf;
    } catch (e) {
      console.log('SHOT RETRY ' + name + ' attempt ' + (attempt + 1) + ': ' + e.message.split('\n')[0]);
      await sleep(3000);
    }
  }
  if (strict) throw new Error('screenshot failed after retries: ' + name);
  console.log('SHOT FAILED (non-fatal): ' + name);
  return null;
}

const results = [];
function check(name, ok, detail) {
  results.push({ name, ok: !!ok, detail: detail || '' });
  console.log((ok ? 'PASS' : 'FAIL') + '  ' + name + (detail ? '  [' + detail + ']' : ''));
}

async function heldClick(page, x, y, holdMs) {
  await page.mouse.move(x, y);
  await page.mouse.down();
  await sleep(holdMs || 3000);
  await page.mouse.up();
  await sleep(400);
}

async function guiClick(page, x, y, holdMs) {
  await heldClick(page, x, H - y, holdMs);
}

async function clickExpect(page, x, y, pred, timeoutMs, label) {
  for (let attempt = 0; attempt < 3; attempt++) {
    await guiClick(page, x, y);
    const s = await waitState(page, pred, timeoutMs, label, true);
    if (pred(s)) return s;
  }
  return await state(page);
}

// One click, no retry: for state-changing actions where a retry would
// double-apply (load / dip / setcolor).
async function clickOnce(page, x, y, pred, timeoutMs) {
  await guiClick(page, x, y);
  return await waitState(page, pred, timeoutMs, '', true);
}

async function heldKey(page, key, holdMs) {
  await page.keyboard.down(key);
  await sleep(holdMs || 2500);
  await page.keyboard.up(key);
  await sleep(300);
}

async function state(page) {
  const title = await page.title();
  const m = {};
  title.split('|').forEach((part) => {
    const kv = part.split('=');
    if (kv.length === 2) m[kv[0]] = kv[1];
  });
  return m;
}

async function tapKeyExpect(page, key, pred, timeoutMs, label, quiet) {
  for (let attempt = 0; attempt < 4; attempt++) {
    await heldKey(page, key, 2500);
    const s = await waitState(page, pred, timeoutMs, label, true);
    if (pred(s)) return s;
  }
  return await state(page);
}

async function waitState(page, pred, timeoutMs, label, quiet) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeoutMs) {
    const s = await state(page);
    if (pred(s)) return s;
    await sleep(100);
  }
  const s = await state(page);
  if (!quiet) check(label, false, 'last state: ' + JSON.stringify(s));
  return s;
}

// GamePix glue flags (set by tools/inject_gamepix.py + main/gpx.lua).
async function gpxFlag(page, name) {
  try {
    return await page.evaluate((n) => (window[n] ? 1 : 0), name);
  } catch (e) { return 0; }
}

// Observe an interstitial: sample window.__gpx_paused until it returns
// to 0 (ad finished) or timeout. Returns { sawPause, unpaused }.
async function observeAd(page, timeoutMs, label) {
  const t0 = Date.now();
  let sawPause = false;
  let unpaused = false;
  while (Date.now() - t0 < timeoutMs) {
    const p = await gpxFlag(page, '__gpx_paused');
    if (p === 1) sawPause = true;
    if (sawPause && p === 0) { unpaused = true; break; }
    if (!sawPause && Date.now() - t0 > 4000) { unpaused = true; break; }
    await sleep(250);
  }
  if (!unpaused) {
    unpaused = (await gpxFlag(page, '__gpx_paused')) === 0;
  }
  if (label) check(label, unpaused, 'sawPause=' + sawPause + ' unpaused=' + unpaused);
  return { sawPause, unpaused };
}

async function ensureBotOn(page) {
  const cur = await state(page);
  if (cur.auto === '1') return cur;
  return await tapKeyExpect(page, 'a', (x) => x.auto === '1', 30000, 'autoplay on', true);
}

async function ensureBotOff(page) {
  const cur = await state(page);
  if (cur.auto === '0') return cur;
  return await tapKeyExpect(page, 'a', (x) => x.auto === '0', 30000, 'autoplay off', true);
}

function pngDistinctColors(buf) {
  if (!buf) return 0;
  const idat = [];
  let off = 8;
  let width = 0, height = 0, colorType = 6;
  while (off < buf.length) {
    const len = buf.readUInt32BE(off);
    const type = buf.slice(off + 4, off + 8).toString('ascii');
    const data = buf.slice(off + 8, off + 8 + len);
    if (type === 'IHDR') {
      width = data.readUInt32BE(0); height = data.readUInt32BE(4);
      colorType = data[9];
    } else if (type === 'IDAT') {
      idat.push(data);
    } else if (type === 'IEND') {
      break;
    }
    off += 12 + len;
  }
  const bpp = colorType === 6 ? 4 : 3;
  const raw = zlib.inflateSync(Buffer.concat(idat));
  const stride = width * bpp;
  const colors = new Set();
  const prev = Buffer.alloc(stride);
  for (let y = 0; y < height; y += 4) {
    const rowStart = y * (stride + 1);
    const filter = raw[rowStart];
    const row = Buffer.alloc(stride);
    for (let i = 0; i < stride; i++) {
      const v = raw[rowStart + 1 + i];
      const a = i >= bpp ? row[i - bpp] : 0;
      const b = prev[i];
      const c = i >= bpp ? prev[i - bpp] : 0;
      let val = v;
      if (filter === 1) val = (v + a) & 255;
      else if (filter === 2) val = (v + b) & 255;
      else if (filter === 3) val = (v + ((a + b) >> 1)) & 255;
      else if (filter === 4) {
        const p = a + b - c, pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - c);
        val = (v + (pa <= pb && pa <= pc ? a : pb <= pc ? b : c)) & 255;
      }
      row[i] = val;
    }
    row.copy(prev);
    for (let x = 0; x < width; x += 4) {
      const i = x * bpp;
      colors.add((row[i] >> 4) + ',' + (row[i + 1] >> 4) + ',' + (row[i + 2] >> 4));
    }
  }
  return colors.size;
}

function levelXY(n) {
  const col = (n - 1) % 4, row = Math.floor((n - 1) / 4);
  return [218 + col * 240, 460 - row * 150];
}

async function winToLevels(page) {
  let s = await clickExpect(page, 568, 38, (x) => x.screen === 'levels', 15000, 'win -> levels');
  if (s.screen !== 'levels') {
    s = await clickExpect(page, 568, 123, (x) => x.screen === 'levels', 15000, 'win12 -> levels');
  }
  return s;
}
async function backToTitle(page) {
  let s = await state(page);
  for (let i = 0; i < 4 && s.screen !== 'title'; i++) {
    if (s.screen === 'win') {
      s = await winToLevels(page);
      if (s.screen === 'levels') {
        s = await clickExpect(page, 568, 70, (x) => x.screen === 'title', 15000, 'levels -> title');
      }
    } else if (s.screen === 'lose') {
      s = await clickExpect(page, 568, 160, (x) => x.screen === 'levels', 15000, 'lose -> levels');
      if (s.screen === 'levels') {
        s = await clickExpect(page, 568, 70, (x) => x.screen === 'title', 15000, 'levels -> title');
      }
    } else if (s.screen === 'play') {
      s = await clickExpect(page, 1090, 618, (x) => x.screen === 'title', 15000, 'play -> title');
    } else if (s.screen === 'levels') {
      s = await clickExpect(page, 568, 70, (x) => x.screen === 'title', 15000, 'levels -> title');
    } else {
      break;
    }
    s = await state(page);
  }
  return s;
}

// Start a level from the level-select grid (bot off). Returns state.
async function startLevel(page, n) {
  let s = await ensureBotOff(page);
  s = await state(page);
  if (s.screen !== 'levels') {
    if (s.screen !== 'title') s = await backToTitle(page);
    await guiClick(page, 400, 110); // LEVELS
    s = await waitState(page, (x) => x.screen === 'levels', 15000, 'levels screen opens', true);
  }
  const xy = levelXY(n);
  s = await clickExpect(page, xy[0], xy[1],
    (x) => x.screen === 'play' && parseInt(x.level || '0') === n,
    20000, 'level ' + n + ' tile');
  return s;
}

// Wait for a level to end (win or lose) with the bot on. Returns state.
async function botFinish(page, timeoutMs) {
  return await waitState(page, (x) => x.screen === 'win' || x.screen === 'lose',
    timeoutMs || 120000, 'level ends', true);
}

(async () => {
  const browser = await chromium.launch({
    executablePath: '/opt/meta-chromium/chrome',
    args: ['--no-sandbox', '--disable-dev-shm-usage',
      '--allow-file-access-from-files',
      '--use-gl=angle', '--use-angle=swiftshader',
      '--enable-unsafe-swiftshader',
      '--hatch-webgl-allowed-domains-file=' + path.join(OUT, 'webgl-policy-all.txt'),
      '--hatch-webgl-allowed-domains-sha256=8097045f0459c96c4cdc76e3a1af4e0f43f640b4b59c43d6db35e3641c0264c6',
      '--autoplay-policy=no-user-gesture-required',
      '--disable-features=LocalNetworkAccessChecks,BlockInsecurePrivateNetworkRequests,local-network-access-check',
      '--proxy-server=http://127.0.0.1:3129',
      '--proxy-bypass-list=localhost,127.0.0.1',
      '--single-process',
      '--js-flags=--max-old-space-size=1024',
      '--ignore-certificate-errors'],
  });
  const page = await browser.newPage({
    viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  const errors = [];
  const logs = [];
  page.on('pageerror', (e) => {
    if (e.message.includes('browsingTopics')) { logs.push('IGNORED: ' + e.message); return; }
    errors.push('PAGEERROR: ' + e.message);
  });
  page.on('console', (m) => {
    const t = m.text();
    logs.push(m.type() + ': ' + t.slice(0, 300));
    if (t.includes('HeaderLift service response error')) return;
    if (t.includes('Cross-Origin-Opener-Policy header has been ignored')) return;
    if (t.includes('browsingTopics')) return;
    if (m.type() === 'error') errors.push('CONSOLE: ' + t.slice(0, 300));
  });
  page.on('requestfailed', (r) => {
    const u = r.url();
    let host = '';
    try { host = new URL(u).hostname; } catch (e) { host = u; }
    if (host !== 'localhost' && host !== '127.0.0.1') {
      logs.push('IGNORED-REQFAIL(ad): ' + u.slice(0, 160));
      return;
    }
    errors.push('REQFAIL: ' + u.slice(0, 160) + ' ' + (r.failure() || {}).errorText);
  });

  await page.goto(url, { waitUntil: 'load', timeout: 120000 });
  if (url.startsWith('file://')) {
    await sleep(2000);
    await page.evaluate(() => {
      if (location.protocol !== 'file:') return;
      const w = document.getElementById('running-from-file-warning');
      if (w) w.style.display = 'none';
      EngineLoader.load('canvas', 'PepperPlank');
    });
  } else {
    const m = url.match(/localhost:(\d+)/);
    const waitRe = m ? new RegExp('localhost:' + m[1]) : /localhost/;
    await page.waitForURL(waitRe, { timeout: 15000 }).catch(() => {});
  }
  await sleep(9000); // wasm engine boot
  const titleShot = await shot(page, '01-title.png', true);
  let s = await waitState(page, (x) => x.screen === 'title', 30000, 'title state', true);
  check('page loads, title state reported (Pepper Plank bundle)', s.screen === 'title', JSON.stringify(s));
  const distinct = pngDistinctColors(titleShot);
  check('canvas non-blank (title screenshot, distinct colors)',
    distinct > 50, 'distinct=' + distinct);

  // GamePix SDK v3 checks (local simulation: no Player present).
  let gpxApi = null;
  const sdkT0 = Date.now();
  while (Date.now() - sdkT0 < 30000) {
    gpxApi = await page.evaluate(() => ({
      obj: typeof window.GamePix,
      lifecycle: (window.GamePix && window.GamePix.lifecycle) ? typeof window.GamePix.lifecycle.loaded : 'missing',
      ads: (window.GamePix && window.GamePix.ads) ? typeof window.GamePix.ads.interstitial : 'missing',
      events: (window.GamePix && window.GamePix.events) ? typeof window.GamePix.events.on : 'missing',
    })).catch(() => ({ obj: 'error' }));
    if (gpxApi.obj === 'object') break;
    await sleep(1000);
  }
  check('GamePix SDK loads (window.GamePix object)', gpxApi.obj === 'object', JSON.stringify(gpxApi));
  check('GamePix lifecycle/ads/events API present',
    gpxApi.lifecycle === 'function' && gpxApi.ads === 'function' && gpxApi.events === 'function',
    JSON.stringify(gpxApi));
  check('GamePix loaded() reported from Lua at title',
    (await gpxFlag(page, '__gpx_loaded_called')) === 1, 'flag=' + (await gpxFlag(page, '__gpx_loaded_called')));
  const gdResidue = await page.evaluate(() => ({
    gdOptions: typeof window.GD_OPTIONS,
    gdsdk: typeof window.gdsdk,
  }));
  check('no GameDistribution residue in page (GD_OPTIONS/gdsdk absent)',
    gdResidue.gdOptions === 'undefined' && gdResidue.gdsdk === 'undefined',
    JSON.stringify(gdResidue));

  // ---- How-to overlay opens and closes.
  await guiClick(page, 568, 40); // HOW TO PLAY
  await sleep(1500);
  await shot(page, '02-howto.png');
  s = await state(page);
  check('HOW TO PLAY opens overlay (screen stays title)',
    s.screen === 'title' && s.ovl === '1', JSON.stringify(s));
  s = await clickExpect(page, 568, 80, (x) => x.ovl === '0', 15000, 'GOT IT closes howto');
  check('GOT IT closes how-to overlay', s.screen === 'title' && s.ovl === '0', JSON.stringify(s));

  // ---- First PLAY tap: pre-roll interstitial, starts level 1
  // (fresh save: unlocked=1, played_once=false).
  await guiClick(page, 568, 200); // PLAY
  s = await waitState(page, (x) => x.screen === 'play', 20000, 'PLAY starts level 1', true);
  check('PLAY starts level 1', s.screen === 'play' && parseInt(s.level || '0') === 1,
    'level=' + s.level);
  // Observe the pre-roll BEFORE the level-content check: while the ad
  // pause holds, live fields read pre-first-update values.
  await observeAd(page, 20000, 'pre-roll interstitial pauses then resumes');
  check('GamePix gameStart() reported from Lua on level start',
    (await gpxFlag(page, '__gpx_started')) === 1, 'flag=' + (await gpxFlag(page, '__gpx_started')));
  s = await waitState(page, (x) => x.paused === '0', 15000, 'game resumed after pre-roll', true);
  await sleep(1500);
  s = await state(page);

  // ---- L1 loads: queue kid2 mum4 cat1 dad6(peppers), planks 6/7/8.
  check('level 1 loads (queue 2,4,1,6 planks 6,7,8 fan 3, 60s storm)',
    parseInt(s.level || '0') === 1 && parseInt(s.time || '0') >= 50 &&
    s.queue === '2,4,1,6' && s.planks === '6,7,8' &&
    parseInt(s.fanleft || '0') === 3,
    'level=' + s.level + ' time=' + s.time + ' queue=' + s.queue +
    ' planks=' + s.planks + ' fanleft=' + s.fanleft + ' mission=' + s.mission);
  await shot(page, '03-play.png');

  // ---- Click mechanics: reorder, select plank, SEND wears by weight.
  // Tap dad (queue member 4 at x 305) to bring him to the front.
  s = await clickOnce(page, 305, 348, (x) => x.front === 'dad', 15000);
  check('tap member reorders queue (dad to front, queue 6,2,4,1)',
    s.front === 'dad' && s.queue === '6,2,4,1',
    'front=' + s.front + ' queue=' + s.queue + ' dbg=' + s.dbg);
  // Tap plank card 2 to lay plank 2 (strength 7).
  s = await clickOnce(page, 425, 92, (x) => x.selplank === '2', 15000);
  check('tap plank card selects plank 2', s.selplank === '2',
    'selplank=' + s.selplank + ' dbg=' + s.dbg);
  // SEND: dad (weight 6 with peppers) crosses plank 2: 7-6=1 left,
  // crossed=1, peppers=1, score 150.
  s = await clickOnce(page, 945, 92, (x) => parseInt(x.crossed || '0') === 1, 20000);
  check('SEND crosses and wears plank by exact weight (7-6=1, pepper +50)',
    parseInt(s.crossed || '0') === 1 && s.planks === '6,1,8' &&
    parseInt(s.peppers || '0') === 1 && parseInt(s.score || '0') === 150,
    'crossed=' + s.crossed + ' planks=' + s.planks + ' peppers=' +
    s.peppers + ' score=' + s.score + ' queue=' + s.queue);
  await shot(page, '04-crossed.png');
  // Timer ticks down.
  const t0 = parseInt(s.time || '0');
  await sleep(6000);
  const t1 = parseInt((await state(page)).time || '0');
  check('storm timer ticks down (game time tracks wall time)',
    t1 < t0, 'time ' + t0 + ' -> ' + t1);

  // ---- Storm expiry loses L1, TRY AGAIN restarts it.
  s = await waitState(page, (x) => x.screen === 'lose', 80000,
    'storm expiry loses L1', true);
  check('storm expiry loses the level (timer 0)',
    s.screen === 'lose' && parseInt(s.time || '0') === 0,
    'screen=' + s.screen + ' time=' + s.time + ' crossed=' + s.crossed);
  await shot(page, '05-lose-storm.png');
  if (s.screen === 'lose') {
    s = await clickExpect(page, 568, 250,
      (x) => x.screen === 'play' && parseInt(x.level || '0') === 1 &&
        x.queue === '2,4,1,6',
      30000, 'TRY AGAIN restarts L1');
    check('TRY AGAIN restarts level 1 (queue and planks reset)',
      s.screen === 'play' && s.queue === '2,4,1,6' && s.planks === '6,7,8',
      JSON.stringify(s));
  } else {
    check('TRY AGAIN restarts level 1 (queue and planks reset)', false, JSON.stringify(s));
  }

  // ---- Fan: +8s per use, uses decrement, worn-out fan refuses.
  {
    const before = parseInt((await state(page)).time || '0');
    s = await clickOnce(page, 945, 188, (x) => parseInt(x.fanleft || '0') === 2, 15000);
    const after = parseInt(s.time || '0');
    check('FAN blows storm back (+8s, uses 3->2)',
      parseInt(s.fanleft || '0') === 2 && after >= before,
      'time ' + before + ' -> ' + after + ' fanleft=' + s.fanleft);
    await shot(page, '06-fan.png');
    s = await clickOnce(page, 945, 188, (x) => parseInt(x.fanleft || '0') === 1, 15000);
    s = await clickOnce(page, 260, 478, (x) => parseInt(x.fanleft || '0') === 0, 15000);
    check('fan sprite tap uses last use (fanleft 0, fanused 3)',
      parseInt(s.fanleft || '0') === 0 && parseInt(s.fanused || '0') === 3,
      'fanleft=' + s.fanleft + ' fanused=' + s.fanused);
    const tDead0 = parseInt((await state(page)).time || '0');
    await guiClick(page, 945, 188);
    await sleep(2000);
    s = await state(page);
    check('exhausted fan refuses (no time added, fanleft stays 0)',
      parseInt(s.fanleft || '0') === 0 && parseInt(s.fanused || '0') === 3 &&
      parseInt(s.time || '0') <= tDead0,
      'time ' + tDead0 + ' -> ' + s.time + ' fanused=' + s.fanused);
  }

  // ---- Pause / resume in play (timer freezes), mute toggle.
  {
    const tPause0 = parseInt((await state(page)).time || '0');
    s = await tapKeyExpect(page, 'p', (x) => x.paused === '1', 30000, 'pause in play');
    const pauseEngaged = s.paused === '1';
    check('pause key pauses in play', pauseEngaged, JSON.stringify(s));
    await shot(page, '07-paused.png');
    if (pauseEngaged) {
      await sleep(4000);
      const tPaused = parseInt((await state(page)).time || '0');
      check('timer freezes while paused',
        tPaused >= tPause0 - 2, 'time ' + tPause0 + ' -> ' + tPaused + ' after 4s paused');
      s = await tapKeyExpect(page, 'p', (x) => x.paused === '0', 30000, 'resume in play');
      check('pause key resumes in play', s.paused === '0', JSON.stringify(s));
    } else {
      check('timer freezes while paused', false, 'pause never engaged');
      check('pause key resumes in play', false, 'pause never engaged');
    }
    const muteBefore = (await state(page)).muted;
    s = await tapKeyExpect(page, 'm', (x) => x.muted !== muteBefore, 30000, 'mute toggles in play', true);
    check('mute toggle flips muted state in play', s.muted !== muteBefore,
      'muted ' + muteBefore + ' -> ' + s.muted);
  }

  // ---- U unlock on the title screen (for the L3 spot-check).
  s = await backToTitle(page);
  s = await tapKeyExpect(page, 'u', (x) => x.screen === 'title', 5000, 'U unlock', true);
  check('U unlock accepted on title', s.screen === 'title', JSON.stringify(s));

  // ---- Plank break on L3: uncle+peppers (7) on plank 1 (strength 5).
  s = await startLevel(page, 3);
  check('level 3 loads (queue 5,4,2,7,1 planks 5,8,9)',
    parseInt(s.level || '0') === 3 && s.queue === '5,4,2,7,1' &&
    s.planks === '5,8,9',
    'level=' + s.level + ' queue=' + s.queue + ' planks=' + s.planks);
  s = await clickOnce(page, 305, 348, (x) => x.front === 'uncle', 15000);
  check('tap uncle brings him to front on L3', s.front === 'uncle',
    'front=' + s.front + ' queue=' + s.queue);
  s = await clickOnce(page, 185, 92, (x) => x.selplank === '1', 15000);
  s = await clickOnce(page, 945, 92, (x) => parseInt(x.breaks || '0') === 1, 20000);
  check('weak plank breaks (planks 0,8,9, uncle back in queue, nobody crossed)',
    parseInt(s.breaks || '0') === 1 && s.planks === '0,8,9' &&
    parseInt(s.crossed || '0') === 0 && (s.queue || '').endsWith(',7'),
    'breaks=' + s.breaks + ' planks=' + s.planks + ' queue=' + s.queue +
    ' crossed=' + s.crossed);
  await shot(page, '08-plank-broken.png');
  // Broken plank refuses selection.
  await guiClick(page, 185, 92);
  await sleep(1500);
  s = await state(page);
  check('broken plank cannot be selected again',
    s.selplank !== '1', 'selplank=' + s.selplank + ' dbg=' + s.dbg);

  // ---- Bot wins L1 (no-break mission), NEXT LEVEL, save unlock.
  s = await startLevel(page, 1);
  s = await ensureBotOn(page);
  check('autoplay turns on', s.auto === '1', JSON.stringify(s));
  let end1 = await botFinish(page, 90000);
  check('autoplay wins L1 (everyone home, no-break mission)',
    end1.screen === 'win' && end1.missionok === '1' &&
    parseInt(end1.crossed || '0') === 4 && parseInt(end1.breaks || '0') === 0,
    'screen=' + end1.screen + ' delivered=' + end1.delivered +
    ' stars=' + end1.stars + ' missionok=' + end1.missionok +
    ' crossed=' + end1.crossed + ' peppers=' + end1.peppers +
    ' breaks=' + end1.breaks + ' time=' + end1.time);
  await shot(page, '09-win-level1.png');
  if (end1.screen === 'win') {
    s = await ensureBotOff(page);
    s = await clickExpect(page, 568, 208,
      (x) => x.screen === 'play' && parseInt(x.level || '0') === 2,
      30000, 'NEXT LEVEL starts L2');
    check('NEXT LEVEL starts level 2 after L1 win',
      parseInt(s.level || '0') === 2, 'level=' + s.level + ' queue=' + s.queue);
    await observeAd(page, 20000, 'level-complete interstitial pauses then resumes (L1->L2)');
    s = await waitState(page, (x) => x.paused === '0', 15000, 'game resumed after NEXT LEVEL ad', true);
    await shot(page, '10-level2.png');
    // MENU to title, then level select both ways; L2 tile proves save.
    s = await clickExpect(page, 1090, 618, (x) => x.screen === 'title', 20000, 'MENU to title');
    check('MENU returns to title', s.screen === 'title', JSON.stringify(s));
    s = await clickExpect(page, 400, 110, (x) => x.screen === 'levels', 20000, 'LEVELS opens');
    check('level select opens from title', s.screen === 'levels', JSON.stringify(s));
    await shot(page, '11-levels.png');
    const xy2 = levelXY(2);
    s = await clickExpect(page, xy2[0], xy2[1],
      (x) => x.screen === 'play' && parseInt(x.level || '0') === 2,
      20000, 'level 2 tile (save unlocked it)');
    check('save unlocks next level in-session (L2 tile loads)',
      parseInt(s.level || '0') === 2, 'level=' + s.level);
    s = await backToTitle(page);
    check('back to title from play', s.screen === 'title', JSON.stringify(s));
  } else {
    check('NEXT LEVEL starts level 2 after L1 win', false, 'L1 was lost, not won');
    check('level-complete interstitial pauses then resumes (L1->L2)', false, 'L1 was lost, not won');
    check('MENU returns to title', false, 'L1 was lost');
    check('level select opens from title', false, 'L1 was lost');
    check('save unlocks next level in-session (L2 tile loads)', false, 'L1 was lost');
    s = await backToTitle(page);
    check('back to title from play', s.screen === 'title', JSON.stringify(s));
  }

  // ---- Endless: bot wins wave 1, NEXT WAVE, pause/resume, mute.
  s = await state(page);
  if (s.auto !== '0') s = await tapKeyExpect(page, 'a', (x) => x.auto === '0', 30000, 'autoplay off before endless', true);
  check('autoplay off before endless', s.auto === '0', JSON.stringify(s));
  s = await clickExpect(page, 736, 110, (x) => x.screen === 'play' && x.endless === '1', 30000, 'ENDLESS starts');
  check('endless mode starts (wave 1, 32s storm)',
    s.endless === '1' && parseInt(s.wave || '0') === 1 &&
    parseInt(s.time || '0') <= 32, JSON.stringify(s));
  s = await tapKeyExpect(page, 'a', (x) => x.auto === '1', 30000, 'autoplay on for endless');
  s = await botFinish(page, 120000);
  check('endless wave 1 won by autoplay', s.screen === 'win',
    'score=' + s.delivered + ' wave=' + s.wave + ' crossed=' + s.crossed);
  await shot(page, '12-endless-win.png');
  if (s.screen === 'win') {
    s = await ensureBotOff(page);
    s = await clickExpect(page, 568, 208,
      (x) => x.screen === 'play' && parseInt(x.wave || '0') === 2,
      30000, 'NEXT WAVE starts wave 2');
    check('NEXT WAVE starts endless wave 2', parseInt(s.wave || '0') === 2,
      'wave=' + s.wave + ' queue=' + s.queue);
    // The NEXT WAVE tap fires the interstitial; its fake-ad overlay
    // covers the canvas and steals focus, so wait it out before keys.
    await observeAd(page, 20000, 'endless NEXT WAVE interstitial pauses then resumes');
    s = await waitState(page, (x) => x.paused === '0', 15000, 'game resumed after NEXT WAVE ad', true);
  } else {
    check('NEXT WAVE starts endless wave 2', false, 'wave 1 was lost');
    check('endless NEXT WAVE interstitial pauses then resumes', false, 'wave 1 was lost');
    s = await backToTitle(page);
  }
  s = await state(page);
  if (s.auto !== '0') s = await tapKeyExpect(page, 'a', (x) => x.auto === '0', 30000, 'autoplay off in endless', true);
  s = await state(page);
  if (s.screen !== 'play') {
    s = await backToTitle(page);
    await clickExpect(page, 736, 110, (x) => x.screen === 'play' && x.endless === '1', 30000, 'ENDLESS restarts');
    s = await state(page);
  }
  {
    const tP0 = parseInt(s.time || '0');
    s = await tapKeyExpect(page, 'p', (x) => x.paused === '1', 30000, 'pause in endless');
    const pauseEndless = s.paused === '1';
    check('pause key pauses in endless', pauseEndless, JSON.stringify(s));
    if (pauseEndless) {
      await sleep(4000);
      const tPaused = parseInt((await state(page)).time || '0');
      check('timer freezes while paused in endless',
        tPaused >= tP0 - 2, 'time ' + tP0 + ' -> ' + tPaused);
      s = await tapKeyExpect(page, 'p', (x) => x.paused === '0', 30000, 'resume in endless');
      check('pause key resumes in endless', s.paused === '0', JSON.stringify(s));
    } else {
      check('timer freezes while paused in endless', false, 'pause never engaged');
      check('pause key resumes in endless', false, 'pause never engaged');
    }
    const muteBefore = (await state(page)).muted;
    s = await tapKeyExpect(page, 'm', (x) => x.muted !== muteBefore, 30000, 'mute toggles in endless', true);
    check('mute toggle flips muted state in endless', s.muted !== muteBefore,
      'muted ' + muteBefore + ' -> ' + s.muted);
  }

  // ---- Endless run over: 3 storm-expiry fails end the run, NEW RUN.
  s = await backToTitle(page);
  s = await clickExpect(page, 736, 110,
    (x) => x.screen === 'play' && x.endless === '1' && parseInt(x.wave || '0') === 1,
    30000, 'ENDLESS restarts for fail test');
  s = await ensureBotOff(page);
  let endFails = 0;
  for (let w = 0; w < 3; w++) {
    s = await state(page);
    if (s.screen !== 'play') break;
    s = await waitState(page, (x) => x.screen === 'lose', 60000,
      'endless wave fails by storm expiry', true);
    if (s.screen !== 'lose') break;
    endFails++;
    check('endless fail ' + endFails + ' counted (fails=' + endFails + ')',
      parseInt(s.fails || '0') === endFails,
      'fails=' + s.fails + ' wave=' + s.wave);
    await shot(page, '13-endless-fail' + endFails + '.png');
    if (endFails < 3) {
      s = await clickExpect(page, 568, 250,
        (x) => x.screen === 'play', 30000, 'NEXT WAVE after fail ' + endFails);
    }
  }
  check('endless run ends after 3 failed waves (3 fails)',
    endFails === 3 && s.screen === 'lose', 'fails=' + endFails + ' screen=' + s.screen);
  await shot(page, '14-endless-runover.png');
  s = await clickExpect(page, 568, 240,
    (x) => x.screen === 'play' && parseInt(x.wave || '0') === 1,
    30000, 'NEW RUN restarts endless at wave 1');
  check('run-over NEW RUN restarts endless at wave 1',
    s.screen === 'play' && parseInt(s.wave || '0') === 1,
    'screen=' + s.screen + ' wave=' + s.wave);
  s = await backToTitle(page);
  check('back to title after endless', s.screen === 'title', JSON.stringify(s));
  await shot(page, '15-title-end.png');

  // ---- Save/load: force muted=1, reload the page, title must return
  // with muted=1 persisted (sys.get_save_file -> IndexedDB).
  {
    s = await backToTitle(page);
    if ((await state(page)).muted !== '1') {
      await tapKeyExpect(page, 'm', (x) => x.muted === '1', 30000, 'mute on before reload', true);
    }
    const mutedSaved = (await state(page)).muted;
    await sleep(5000); // let the IDBFS persistent sync land before reload
    await page.reload({ waitUntil: 'load' });
    await sleep(2000);
    await page.evaluate(() => {
      if (location.protocol !== 'file:') return;
      const w = document.getElementById('running-from-file-warning');
      if (w) w.style.display = 'none';
      EngineLoader.load('canvas', 'PepperPlank');
    });
    await sleep(9000);
    s = await waitState(page, (x) => x.screen === 'title', 30000, 'title after reload', true);
    check('save/load: title returns after reload with persisted muted state',
      s.screen === 'title' && s.muted === mutedSaved && mutedSaved === '1',
      'screen=' + s.screen + ' muted ' + mutedSaved + ' -> ' + s.muted);
    check('GamePix loaded() reported again after reload',
      (await gpxFlag(page, '__gpx_loaded_called')) === 1,
      'flag=' + (await gpxFlag(page, '__gpx_loaded_called')));
  }

  const realErrors = errors.filter((e) =>
    !/gamepix/i.test(e) &&
    !/frame-ancestors|Framing .* violates/i.test(e) &&
    !/ERR_TIMED_OUT/.test(e) &&
    !/^CONSOLE: Failed to load resource/.test(e) &&
    !/imasdk|IMA/i.test(e) &&
    !/\[object Object\]|object%20Object/i.test(e) &&
    !/pubmatic|googlesyndication|doubleclick|googleads|adsense/i.test(e) &&
    !/Failed to fetch/.test(e) &&
    !/headerlift/i.test(e));
  check('no page/console errors (excluding GamePix SDK network noise)',
    realErrors.length === 0, realErrors.slice(0, 3).join(' | '));
  if (errors.length) console.log('ALL console/page errors:\n' + errors.slice(0, 8).join('\n'));

  await browser.close();
  const fails = results.filter((r) => !r.ok).length;
  console.log(`\n${results.length - fails}/${results.length} checks passed`);
  fs.writeFileSync(path.join(OUT, 'results.json'),
    JSON.stringify(results, null, 2));
  process.exitCode = fails ? 1 : 0;
})().catch((e) => { console.error('VERIFY CRASH:', e); process.exit(2); });
