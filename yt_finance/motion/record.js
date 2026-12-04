// 用 Chromium 逐格錄下動畫：node record.js <spec.json> <輸出資料夾> <fps> <秒數>
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");
(async () => {
  const [specPath, outDir, fps, seconds] = process.argv.slice(2);
  const spec = JSON.parse(fs.readFileSync(specPath, "utf8"));
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: spec.w, height: spec.h }, deviceScaleFactor: 1 });
  await page.goto("file://" + path.join(__dirname, "stage.html"));
  await page.evaluate(s => window.setup(s), spec);
  await page.evaluate(() => document.fonts.ready);
  const n = Math.round(Number(fps) * Number(seconds));
  const stage = page.locator("#stage");
  for (let i = 0; i < n; i++) {
    await page.evaluate(t => window.renderAt(t), i / Number(fps));
    await stage.screenshot({ path: path.join(outDir, String(i).padStart(4, "0") + ".png") });
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
