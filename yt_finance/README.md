# 龜爺財經小學堂（全自動、全免費）

三位原創卡通角色用對話的方式，帶觀眾看盤勢、經濟數據和理財觀念：

| 角色 | 個性 | 聲音 |
|---|---|---|
| 🐂 **多多**（多多牛） | 樂觀、看多，數字往上時由他報告 | 台灣男聲，失敗時改用中國男聲 |
| 🐻 **空空**（空空熊） | 謹慎、看空，提醒風險 | 台灣女聲 |
| 🐢 **龜爺** | 長期投資的老前輩，負責開場、解說和結尾 | 低沉男聲 |

角色都是原創設計，**沒有使用任何真實人物的肖像**。財經頻道如果用名人的臉，很容易被當成假冒名人的投資詐騙而遭到檢舉或停權。

## 三種影片

| 類型 | 格式 | 內容 | 排程（台灣時間） |
|---|---|---|---|
| `daily` 每日盤勢 | 16:9，約 2～3 分鐘 | 台股、三大法人、台積電、美股四大指數、美債殖利率、美元與台幣、比特幣、趨勢燈號、多空辯論 | 週二～週六 06:41 |
| `lesson` 賺錢心經 | 9:16 Shorts，約 30～60 秒 | 複利、預備金、追高殺低、分散、定期定額、防詐騙…（題庫 `lessons/`） | 每天 12:13 |
| `macro` 經濟數據 | 16:9，約 1.5 分鐘 | 美國 CPI、核心 CPI、非農就業、失業率，白話解讀＋多空看法 | 每週六 09:27，有新月份的數據才會做 |

**腳本不是 AI 亂寫的**：所有數字都來自真實資料，台詞用固定句型組成，例如「台股大漲 X 點」。所以不會出現編造的數字，也不會預測明天會漲還是跌，只整理客觀的趨勢燈號（收盤價相對 20 日、60 日均線）。每支影片結尾和說明欄都有「不構成投資建議」的聲明。

## 資料來源（都免費、不需要 API key）

- **Yahoo Finance**：各種指數、個股、殖利率、匯率、比特幣
- **臺灣證券交易所**：三大法人買賣超
- **美國勞工統計局（BLS）公開 API**：CPI、就業。沒有 key 的情況下每天有次數限制，GitHub Actions 每次執行的 IP 不同，通常不會碰到。

## 本機試做

```bash
sudo apt-get install ffmpeg fonts-noto-cjk
pip install -r yt_finance/requirements.txt
python -m yt_finance.make daily
python -m yt_finance.make lesson --id 009_scam
python -m yt_finance.make macro
```

成品放在 `out/yt_finance/<id>/`。已經發布過的影片會被跳過，加上 `--force` 可以強制重做。

## 設定自動上傳

步驟和 [`yt_calm/README.md`](../yt_calm/README.md#設定自動上傳只需要做一次) 一樣，只差兩點：

1. 如果是**另一個 YouTube 頻道**，執行 `get_token.py` 時要選那個頻道的帳號。
2. Secrets 的名稱改用 `YTF_` 開頭：
   - `YTF_CLIENT_ID`
   - `YTF_CLIENT_SECRET`
   - `YTF_REFRESH_TOKEN`

   如果和心情頻道共用同一個 Google Cloud 專案，前兩個的值可以一樣。

公開程度用 Variable `YTF_PRIVACY` 設定，預設是 `private`。

### 額度提醒

YouTube API 每個 Google Cloud 專案每天有 10,000 點額度，上傳一支影片約 1,600 點。財經頻道每天最多 2 支、心情頻道 1 支，合計約 5,000 點，夠用。

## 其他檔案

- **角色圖**：`characters/png/`，每個角色有閉嘴和張嘴兩張。要修改就編輯 `characters/draw.py`，再執行 `python -m yt_finance.characters.draw`（需要 Playwright）。
- **頻道頭像與橫幅**：`branding/`，用 `python -m yt_finance.branding` 重新產生。
- **新增賺錢心經**：在 `lessons/` 新增 JSON 檔，格式參考現有的檔案。`lines` 裡每一句寫成 `["說話的角色", "台詞"]`，角色可以填 `duoduo`、`kongkong` 或 `guiye`。

## 注意事項

- 金融內容在 YouTube 屬於需要特別謹慎的類別。建議先用 `private` 觀察一陣子，確認數字和語句都正確後再公開。
- 這是資訊整理，不是投顧服務。不要在影片或留言區推薦個股、報明牌，也不要經營付費群組，否則在台灣可能觸法（違反證券投資信託及顧問法）。
- edge-tts 是非官方的免費服務，台灣男聲有時候會失敗，程式會自動改用備用聲音。
