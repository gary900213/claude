const { chromium } = require('playwright');
const assert = require('assert');
// 用法：先在 docs/ledger 開本機伺服器（python3 -m http.server 8765），再執行
//   node tools/render_ledger_intro.cjs <輸出資料夾> frames
//   ffmpeg -framerate 30 -i <輸出資料夾>/frames/f%04d.png -c:v libx264 -pix_fmt yuv420p -crf 20 -movflags +faststart docs/ledger/media/intro.mp4
const [S, mode] = process.argv.slice(2);
const BASE = 'http://127.0.0.1:8765/';
// mode = "check"：抽幾個時間點截圖檢查；mode = "frames"：每秒 30 格輸出成圖片，給 ffmpeg 合成影片
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 420, height: 860 }, deviceScaleFactor: mode === 'frames' ? 3 : 2, colorScheme: 'light' });
  const p = await ctx.newPage();
  const errors = [];
  p.on('pageerror', (e) => errors.push(e.message));
  await p.goto(BASE + '#intro');
  await p.waitForSelector('[data-stage]');
  await p.waitForTimeout(1500);
  assert.notEqual(await p.inputValue('[data-iv=seek]'), '0', '會自動播放');
  await p.click('[data-iv=play]'); // 暫停，改由我們控制時間
  const stage = p.locator('[data-stage]');
  await p.evaluate(() => { document.querySelector('.iv-stage').style.borderRadius = '0'; });
  const at = (t) => p.evaluate(async (t) => {
    const m = await import('/js/views/intro.js');
    m.renderAt(document.querySelector('[data-stage]'), t);
  }, t);
  if (mode === 'frames') {
    const fps = 30;
    const total = 31 * fps;
    for (let i = 0; i <= total; i++) {
      await at(i / fps);
      await stage.screenshot({ path: `${S}/frames/f${String(i).padStart(4, '0')}.png`, animations: 'disabled' });
    }
  } else {
    for (const t of [1.9, 6.4, 9.2, 15.2, 20.6, 25, 30.5]) {
      await at(t);
      await stage.screenshot({ path: `${S}/iv-${t}.png` });
    }
    // 拖動進度條
    await p.fill('[data-iv=seek]', '20');
    await p.dispatchEvent('[data-iv=seek]', 'input');
    assert.match(await p.textContent('[data-iv=time]'), /0:20/);
  }
  assert.deepEqual(errors, []);
  console.log('INTRO OK');
  await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
