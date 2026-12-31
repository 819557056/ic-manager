<p align="center">
  <img src="static/logo.svg" width="96" alt="HME Manager logo">
</p>

<h1 align="center">HME Manager</h1>

<p align="center">零相依、自架的 iCloud「隱藏我的電子郵件」管理後台與 HTTP API。</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-blue.svg" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/deploy-Docker-2496ED.svg" alt="Docker">
</p>

## 功能

- 管理「隱藏我的電子郵件」信箱：建立、列出、停用、啟用、刪除與 CSV 匯出。
- **收件匣讀信**：用同一份 Session 直接讀 iCloud 網頁郵件（資料夾、清單、內容），自動偵測並一鍵複製驗證碼——用別名註冊服務後，驗證信不用離開工作台。
- **雙區域支援**：全球（icloud.com）與中國大陸（icloud.com.cn）帳號皆可匯入，區域依主機自動判定，Origin/Referer/langCode 一併處理。
- 固定格式的 HTTP API；所有 `/v1/*` 皆以 `X-API-Key` 驗證。
- Session 只透過 iCloud 網頁請求的 **Copy as cURL (bash)** 或 HAR 匯入，不接收 Apple ID、密碼或 2FA。
- **自動刷新**預設啟用，每 10 分鐘使用現有 Session 保活；失效時自動停用。
- 響應式工作台：**信箱清單**、**收件匣**、**API Builder**、**Session & 自動刷新**，支援亮／暗主題、手機版與 toast 操作回饋。
- 純 Python 標準庫、**零第三方相依**；多執行緒 HTTP 服務；支援本機、Docker 與 Render。

## 快速開始

### 1. 取得專案

```bash
git clone https://github.com/banana2556/hme-manager.git
cd hme-manager
```

### 2. 環境變數

| 變數 | 必填 | 說明 |
| --- | --- | --- |
| `HME_API_KEY` | ✅ | API 與後台共用的金鑰；未設定時拒絕所有請求 |
| `ICLOUD_HME_CONFIG` | | 匯入後的 Session 設定路徑；預設 `hme-config.json`，Docker 為 `/data/hme-config.json` |
| `HME_STATE_DIR` | | Session 檢查與自動刷新狀態目錄；預設 `state`，Docker 為 `/data/state` |

macOS / Linux：

```bash
export HME_API_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
```

Windows PowerShell：

```powershell
$env:HME_API_KEY = (python -c "import secrets; print(secrets.token_urlsafe(32))")
```

### 3. 啟動前後端服務

本專案目前採用單體服務架構。`static/` 目錄中的 `index.html`、`app.css` 和 `app.js` 是前端資源，由 `web_app.py` 同時提供頁面、靜態檔案與 `/v1/*` API。啟動一次 Python 服務後，前端和後端就會一起運行，沒有額外的 `npm install` 或前端建置步驟。

#### 本地開發（Python 3.10+）

專案只使用 Python 標準庫，不需要安裝第三方套件。若要隔離 Python 環境，可以先建立並啟用虛擬環境：

macOS / Linux：

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Windows PowerShell：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

設定 API 金鑰後啟動服務。`web_app.py` 也會自動讀取專案根目錄的 `.env` 文件，因此可以把 `HME_API_KEY` 寫入 `.env` 再啟動。

macOS / Linux：

```bash
export HME_API_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
python3 web_app.py --host 127.0.0.1 --port 8000
```

Windows PowerShell：

```powershell
$env:HME_API_KEY = (python -c "import secrets; print(secrets.token_urlsafe(32))")
python web_app.py --host 127.0.0.1 --port 8000
```

服務啟動後：

- 前端工作台：<http://127.0.0.1:8000>
- 後端健康檢查：<http://127.0.0.1:8000/health>
- 後端 API：`http://127.0.0.1:8000/v1/*`

Linux / macOS 可用以下命令檢查後端：

```bash
curl http://127.0.0.1:8000/health
curl -H "X-API-Key: $HME_API_KEY" \
  http://127.0.0.1:8000/v1/aliases
```

Windows PowerShell 可用以下命令檢查後端：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/v1/aliases `
  -Headers @{"X-API-Key" = $env:HME_API_KEY}
```

修改 `static/` 下的前端文件後，重新啟動 `web_app.py` 即可載入最新內容。

#### Docker

macOS / Linux：

```bash
cp .env.example .env
# 編輯 .env，將 HME_API_KEY 改成隨機金鑰
docker compose up -d --build
docker compose logs -f hme-api
```

Windows PowerShell：

```powershell
Copy-Item .env.example .env
# 編輯 .env，將 HME_API_KEY 改成隨機金鑰
docker compose up -d --build
docker compose logs -f hme-api
```

Docker 啟動後同樣使用 <http://127.0.0.1:8000> 開啟前端，停止服務可執行：

```bash
docker compose down
```

#### Render（一鍵）

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/banana2556/hme-manager)

### 4. 匯入 Session

1. 前往 [iCloud+](https://www.icloud.com/icloudplus/)（大陸帳號改用 [icloud.com.cn](https://www.icloud.com.cn/icloudplus/)），開啟 **Hide My Email（隱藏我的電子郵件）**。
2. 按 **F12** 開啟 DevTools → Network，找到包含 `list?clientBuildNumber` 的請求。
3. 對該請求選擇 **Copy as cURL (bash)**；也可匯出包含 request cookies 的 HAR。
4. 到後台的 **Session & 自動刷新** → **手動匯入 Session** 貼上並送出。區域（全球／中國大陸）依主機自動判定。
5. 若要在**收件匣**讀信，匯入前請先在 iCloud 網頁開啟過一次「郵件」，確保 cookie 帶有郵件授權（`X-APPLE-WEBAUTH-PCS-Mail`）。

## API

所有 `/v1/*` 需帶 `X-API-Key: <你的金鑰>`；`/health` 免驗證。

完整的请求参数、响应字段、错误码和 curl 示例请参阅 [API.md](API.md)。

| 方法 | 路徑 | 說明 |
| --- | --- | --- |
| GET | `/health` | 健康檢查 |
| GET | `/v1/session/status` | 目前 Session 狀態（含 `region`） |
| POST | `/v1/session/refresh` | 用現有 Session 做一次低風險檢查 |
| POST | `/v1/session/import` | 匯入 Session（body：`{"curl_text": "..."}`；支援 icloud.com / icloud.com.cn） |
| GET | `/v1/aliases` | 列出信箱 |
| POST | `/v1/aliases` | 建立信箱（body：`{"label": "...", "note": "..."}`） |
| POST | `/v1/aliases/{id}/disable` · `/enable` · `/delete` | 停用 / 啟用 / 刪除 |
| GET | `/v1/aliases/export.csv` | 匯出 CSV |
| GET | `/v1/mail/folders` | 郵件資料夾清單 |
| GET | `/v1/mail/messages?folder=&limit=&offset=&to=` | 郵件清單（`folder` 省略時自動用收件匣；`to` 可依收件地址過濾，例如單一 HME 別名） |
| GET | `/v1/mail/messages/{guid}` | 讀取單封郵件（text/html/附件中繼資料） |
| GET · POST | `/v1/auto-refresh` | 讀取或更新自動刷新設定 |
| POST | `/v1/auto-refresh/run` | 立即執行一次刷新 |

回應一律是固定信封：

```json
{ "ok": true, "data": {}, "error": null, "meta": { "service": "hme-manager", "version": "1", "requestId": null } }
```

## 收件匣讀信

「收件匣」分頁會用同一份 Session 讀取 iCloud 網頁郵件（JSON-RPC over `pNN-mailws.icloud.com`）。郵件服務的分區（`pNN`）與 HME 分區不一定相同，因此會先向 iCloud `setup` 服務查詢正確的郵件主機，查詢失敗才退回推導值。開啟一封郵件時會自動掃描主旨／內文，偵測到 4–8 位數的驗證碼即可一鍵複製；HTML 內文會放在 `sandbox` 的 iframe 中顯示，避免遠端內容存取工作台。

收件匣可依 **HME 別名** 過濾：用工具列的信箱下拉選單，或在「信箱清單」點某列的 **收件** 直接跳轉。工作台會把資料夾最近的郵件索引**快取在前端**（一次 100 封，可按「載入更早的郵件」續抓），切換別名時直接在本地過濾、不重新請求；「重新整理」才會重抓。郵件內文以原始 RFC822 來源解析（`GET /wm/message?guid=`），並在開啟後快取。

API 消費者也可用 `/v1/mail/messages?to=` 做伺服器端過濾：會掃描該資料夾最近 300 封的收件人欄位（Apple 私有 API 沒有伺服器端收件人搜尋），回應帶 `matchedCount` / `scannedCount` / `scanComplete` 說明掃描範圍。

若收件匣回報 `SESSION_MISSING` 或郵件授權不足，請在 iCloud 網頁先開啟一次「郵件」再重新匯入 Session（cookie 需包含郵件授權）。

範例：

```bash
curl -X POST "http://127.0.0.1:8000/v1/aliases" \
  -H "X-API-Key: $HME_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{"label":"GPT","note":"memo"}'
```

## 測試

```bash
python -m unittest discover -s tests -v
```

## 授權

[MIT](LICENSE) © [banana2556](https://github.com/banana2556) · [專案首頁](https://github.com/banana2556/hme-manager)
