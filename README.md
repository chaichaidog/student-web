# 拾光札記 · 個人校園生活與多元探索部落格

以 **溫潤文青手帳風** 打造的個人數位花園，結合 **Python Flask + SQLite** 後端，專為「記錄成長、培養輸出習慣」設計。

## 核心功能

- **輸出習慣儀表板**：即時統計連續輸出天數 (Streak)、歷史最長連勝、本週輸出目標進度條、累積字數與「今日三句靈感快速打卡」。
- **20 週寫作打卡熱力圖**：視覺化呈現每一天的輸出密度；滑鼠懸停可查看當日字數與摘要，點擊方塊可直接補記該日打卡。
- **Markdown 札記撰寫與閱讀器**：支援雙欄即時預覽、自動計算中英字數與閱讀時間、草稿箱、分類篩選、全文搜尋、封面主題切換與本機圖片上傳。
- **多元探索清單 (Campus Bucket List)**：追蹤社團、跨領域課程、旅行與個人挑戰，支援一鍵切換狀態、拖拉進度條與連結反思文章。
- **成長時間軸 & 個人化設定**：記錄各學期里程碑，並可直接在介面上自訂部落格名稱、作者介紹與每週輸出目標。

## 啟動方式

直接雙擊專案資料夾中的 `start.bat`，或在終端機執行：

```powershell
cd d:\web
.\.venv\Scripts\python.exe app.py
```

接著在瀏覽器開啟：<http://127.0.0.1:5000>

所有文章、打卡紀錄、探索清單與個人設定都會自動儲存於專案資料夾的 `blog.db`（SQLite 資料庫）。

## 部署至 Render

專案已包含 `render.yaml` 與 `gunicorn` 生產設定：

1. 前往 [Render Dashboard](https://dashboard.render.com/)，點選 **New +** → **Blueprint**（或 **Web Service**）。
2. 連接 GitHub 儲存庫 `chaichaidog/student-web`。
3. 若使用 **Blueprint**，Render 會自動讀取 `render.yaml` 的設定並部署；若使用 **Web Service**，請確認以下欄位：
   - **Runtime**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 4`
   - **Health Check Path**: `/healthz`

> 注意：Render 免費方案（Free）的本機檔案系統為暫時性（Ephemeral），服務休眠重啟或重新部署時 SQLite 資料庫會重置為初始狀態。若需永久雲端保存，可升級加掛 Render Persistent Disk（並設環境變數 `DATA_DIR=/var/data`）或改接外部免費 PostgreSQL 資料庫（如 Neon / Supabase）。
