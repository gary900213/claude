// Fetch raw data from the three strategy sites and the official TW news page.
// Usage: node fetch.js <cacheDir>
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const out = process.argv[2] || path.join(__dirname, '.cache');
fs.mkdirSync(out, { recursive: true });
const save = (n, t) => fs.writeFileSync(path.join(out, n), t);

const CAPTURE = [
  [/data\.metatft\.com\/lookups\/TFTSet\d+_latest_en_us\.json/, 'mt_lookup.json'],
  [/tft-comps-api\/comps_data/, 'mt_comps_data.json'],
  [/tft-comps-api\/unit_items_processed/, 'mt_unit_items.json'],
  [/tft-stat-api\/units\?/, 'mt_units.json'],
  [/tft-stat-api\/traits\?/, 'mt_traits.json'],
  [/d3\.tft\.tools\/stats2\/general\//, 'tt_stats.json'],
];

async function visit(browser, url, textFile, htmlFile) {
  const page = await browser.newPage({ viewport: { width: 1400, height: 1000 } });
  const got = [];
  page.on('response', async r => {
    const u = r.url();
    const m = u.match(/ap\.tft\.tools\/static\/s(\d+)\/tc\.js/);
    if (m) { try { const b = await r.body(); save(`tt_tc_s${m[1]}.js`, b); } catch (e) {} return; }
    for (const [re, name] of CAPTURE) if (re.test(u)) {
      // keep the highest set number for tc.js / lookup files
      try { const b = await r.body(); if (b.length > 100) { save(name, b); got.push(name); } } catch (e) {}
    }
  });
  let resp = null;
  try { resp = await page.goto(url, { waitUntil: 'networkidle', timeout: 90000 }); }
  catch (e) { console.log('warn: slow load', url); }
  await page.waitForTimeout(4000);
  for (let i = 0; i < 15; i++) { await page.mouse.wheel(0, 3000); await page.waitForTimeout(400); }
  if (textFile) save(textFile, await page.innerText('body'));
  if (htmlFile) save(htmlFile, resp ? await resp.text() : await page.content());
  await page.close();
  console.log('ok', url, got.join(' '));
}

(async () => {
  const browser = await chromium.launch();
  await visit(browser, 'https://www.metatft.com/comps', 'mt_comps.txt');
  await visit(browser, 'https://www.metatft.com/units');
  await visit(browser, 'https://www.metatft.com/traits');
  await visit(browser, 'https://tactics.tools/tc/team-compositions', 'tt_comps.txt', 'tt_comps.html');
  await visit(browser, 'https://tactics.tools/tc/items', null, 'tt_items.html');
  await visit(browser, 'https://tftacademy.com/tierlist/comps', null, 'academy.html');
  await visit(browser, 'https://teamfighttactics.leagueoflegends.com/zh-tw/news/', 'tw_news.txt');
  await browser.close();
  const need = ['mt_lookup.json', 'mt_comps_data.json', 'mt_unit_items.json', 'mt_units.json', 'mt_traits.json',
    'mt_comps.txt', 'tt_comps.html', 'tt_comps.txt', 'academy.html', 'tw_news.txt'];
  const miss = need.filter(n => !fs.existsSync(path.join(out, n)));
  if (miss.length) { console.error('MISSING', miss.join(' ')); process.exit(1); }
})();
