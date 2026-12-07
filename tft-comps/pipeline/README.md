# TFT 陣容攻略：每日更新流程

- `fetch.js`：用 Playwright 開 MetaTFT、tactics.tools（繁中）、TFT Academy、台服官方新聞頁，存原始資料到 `.cache/`。
- `build.py`：解析資料、換成台服譯名、計算前期過渡強度分數、合成圖示，輸出 `../index.html` 與 `../icons.webp`。
- `template.html`：網頁樣板；`tips_zh.json`：Academy 第二階段打法的中文翻譯（新陣容沒有翻譯時不顯示）。

執行：`bash tft-comps/pipeline/run.sh`，之後把 `index.html`、`icons.webp` 發佈到網站。
需要網路允許：tactics.tools、ap.tft.tools、www.metatft.com、data/api/api-hc/cdn.metatft.com、tftacademy.com、teamfighttactics.leagueoflegends.com。
