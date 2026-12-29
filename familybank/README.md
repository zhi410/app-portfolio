<!-- familybank-synced: 1.0.1 -->
[← 回作品集](../README.md)

# FamilyBank 家庭虛擬銀行

> 做家務、存點數、換獎勵——小孩完成家務賺點數，爸媽一鍵審核，點數再換成全家約好的獎勵。

本頁是作品集展示用，**不包含原始碼**。

| 平台 | 連結 |
|---|---|
| App Store | <!--v:link-familybank-->[https://apps.apple.com/tw/app/id6840323141](https://apps.apple.com/tw/app/id6840323141)<!--/v-->（iPhone／iPad） |
| Google Play | 準備中 |
| 隱私權政策 | https://zhi410.github.io/familybank-legal/privacy.html |
| 服務條款 | https://zhi410.github.io/familybank-legal/terms.html |

![App 預覽](screenshots/preview.gif)

**完整功能與截圖**：[FEATURES.md](FEATURES.md)

**目錄**：[一、專案背景與系統架構](#一專案背景與系統架構) ・ [二、資料庫設計](#二資料庫設計) ・ [三、API 設計與安全機制](#三api-設計與安全機制) ・ [四、測試、部署與維運](#四測試部署與維運) ・ [五、開發難點與效能優化](#五開發難點與效能優化)

---

## 一、專案背景與系統架構

### 1.1 要解決的問題

「做完功課才能看電視」「這週有幫忙就帶你去公園」——很多家庭都有這種口頭約定，但常常忘記、算不清楚，也很難讓小孩看見自己的努力累積到哪裡。

FamilyBank 把它做成一間家裡的小銀行：爸媽設定家務和獎勵，小孩做完按一下送出，爸媽收到推播一鍵核准，點數存進小孩的帳戶；點數可以兌換獎勵、存進「存錢筒」等著領利息，也會解鎖成就徽章。

- **多位家長＋多位小孩**：爸爸媽媽都能管理，兄弟姊妹各有自己的帳戶，所有裝置即時同步
- **小孩不需要帳號**：家長建立小孩檔案、產生 6 位數一次性綁定碼，小孩的手機或平板輸入就能開始；不收集小孩的 Email、電話或真實姓名
- **繁中／英文雙語**，iOS 與 Android 同一套程式碼
- 點數為虛擬點數、沒有現金價值；不放廣告、不做追蹤

本作品從我的另一個作品 [LoveBank 情侶專屬虛擬網銀](../lovebank/README.md) 轉型而來：保留登入、內購、推播、營運監控等基礎設施，**資料模型與所有功能頁全部重寫**成家庭版（從「固定兩人」變成「多家長、多小孩、有角色」）。

### 1.2 系統架構

```mermaid
flowchart LR
  subgraph Apps["Flutter App（iOS／iPad／Android）"]
    P["家長版<br/>Email／Sign in with Apple"]
    K["小孩版<br/>匿名登入＋綁定碼"]
  end
  subgraph SB["Supabase"]
    DB[("PostgreSQL＋RLS<br/>資料表只開 select")]
    RPC["SECURITY DEFINER RPC<br/>所有寫入"]
    TRG["deferred constraint trigger<br/>徽章・每週目標"]
    EF["Edge Functions<br/>推播・Webhook・日報"]
    CRON["pg_cron"]
  end
  P & K -- "Realtime stream（讀）" --> DB
  P & K -- "RPC（寫）" --> RPC --> DB
  DB --> TRG
  RPC -- "pg_net" --> EF
  CRON --> DB
  EF --> PUSH["APNs／FCM<br/>依裝置語言"]
  RC["RevenueCat"] -- Webhook --> EF
  EF --> DC["Discord"]
  P -. 訂閱（只有家長） .-> RC
```

### 1.3 前端架構（Flutter ＋ Riverpod）
- 一套 Flutter 程式碼跑 iOS（含 iPad）與 Android；Riverpod 3 以 Supabase Realtime stream 驅動畫面，家長核准的瞬間小孩畫面上的點數就跳動
- 啟動閘門依登入狀態與角色分流：未登入→選擇身分；匿名登入的小孩裝置→輸入綁定碼；家長沒有家庭→建立或加入；之後分別進入家長版、小孩版主畫面
- 小孩版與家長版是兩套不同的導覽與畫面，共用交易列、明細、存錢筒等元件
- 中英雙語：每台裝置各自選語言，推播依收件裝置的語言送出

---

## 二、資料庫設計

從 LoveBank「固定兩人」的模型，改成「一個家庭、多位家長與小孩、有角色、一人多裝置」。

```mermaid
erDiagram
  families ||--o{ family_members : "有"
  family_members ||--o{ member_logins : "可綁多台裝置"
  families {
    uuid id
    bool is_pro
  }
  family_members {
    uuid id
    uuid family_id
    text role "parent / child"
    int points "小孩的點數"
  }
  member_logins {
    uuid user_id "auth.users（小孩為匿名登入）"
    uuid member_id
  }
```

- **身分模型**：`families` → `family_members`（`parent`／`child`，小孩的點數也在這張表）→ `member_logins`（一個登入對應一位成員，小孩可以多台裝置）。小孩裝置用 Supabase 匿名登入，再用一次性綁定碼連到小孩檔案；猜碼每小時最多 10 次——錯誤代碼時函式**回傳 null 而不是丟例外**，才能把失敗次數寫進資料庫而不被交易回滾
- **兌換保留點數**：送出兌換就先扣點，退回或撤回時連同限量庫存一起退還，小孩看到的餘額永遠是「真的能用的」
- 目前 <!--v:tables-familybank-->18<!--/v--> 張表、<!--v:migrations-familybank-->5<!--/v--> 個 migration、<!--v:edge-familybank-->5<!--/v--> 個 Edge Function；結構變更一律新增 migration，不改已上線的檔案
- **徽章與每週目標由伺服器判斷**：用 deferred constraint trigger 在交易提交前檢查，此時餘額、交易、定存狀態都已更新完；徽章目錄伺服器與 App 各一份，用測試比對兩邊必須一致

---

## 三、API 設計與安全機制

- **讀寫分離**：資料表只開 `select`（RLS 限同一個家庭，邀請碼只有家長看得到）；所有寫入走 `SECURITY DEFINER` RPC。對小孩的操作一律先鎖定該小孩那一列，同一位小孩的操作依序執行，連點也不會重複入帳
- **推播**：RPC 直接組好中英文標題與內文、指定收件「成員」，經 `pg_net` 呼叫 Edge Function；Edge Function 找出該成員所有登入裝置，依裝置語言送 APNs 或 FCM，收件人當地深夜改為靜音送達
- **錯誤碼**：自訂 `FB001`～`FB018`，訊息是英文 key，App 對應中英文提示；新增錯誤碼時，測試會掃描 migration 確認 App 都有對應文字

**小孩裝置的身分安全**：小孩裝置用匿名登入取得真正的使用者身分，RLS 照常運作；綁定碼 15 分鐘失效、只能用一次、錯誤次數有上限。家長必須是正式帳號（匿名登入不能建立家庭或使用家長邀請碼）。

### 3.1 App 內購買（RevenueCat）
- 一位家長訂閱、全家共享：任一家長有效訂閱 → `families.is_pro`；寫入來源只有 RevenueCat Webhook 與「伺服器自己向 RevenueCat 查詢」的同步函式，App 傳來的資料一律不採信
- 只有家長帳號會初始化內購，小孩裝置完全沒有付費入口

---

## 四、測試、部署與維運

### 4.1 測試

- **Flutter**：<!--v:tests-app-familybank-->91<!--/v--> 項單元與畫面測試——家務「今天／本週」的時區邊界、利息算法與伺服器一致、徽章目錄兩端一致、錯誤碼都有中英文訊息、免費上限與伺服器一致；家長與小孩所有主要畫面在中英文、390pt 寬度下不溢位；審核按下立即隱藏、限量與點數不足的狀態；伺服器很慢時連按兌換只送出一次、請求逾時顯示「伺服器忙碌」；忘記密碼兩步驟流程、通知被關閉時家長總覽頁的提示
- **資料庫回滾測試**（4 組，本機 PGlite 與雲端都跑）：建立家庭、邀請與綁定（單次使用、猜碼上限、匿名裝置不能當家長）、RLS 隔離、家務重複限制、兌換保留與退還、限量庫存、定存到期與提前解約、VIP 開通與到期、離開家庭與刪除帳號；徽章（含「今天還沒做不算斷」的連續天數邊界）、每週目標只發一次；每日日報的統計正確且一般使用者呼叫不到；**每個外鍵都必須有索引**（掃描系統目錄，之後新增外鍵忘了建索引就失敗）、每日清理只刪過期資料與超過 30 天沒綁定的匿名帳號。每組都用突變測試確認有效
- **雲端端到端冒煙測試**：臨時建立家長與小孩，跑一輪註冊、建家庭、綁定、送出家務、核准、RLS 檢查，結束自動刪除測試帳號
- **憑證驗證**：用假的裝置 token 對 APNs／FCM 送測試，從回應碼（`BadDeviceToken`／`INVALID_ARGUMENT` vs `403`）確認金鑰設定正確；Sign in with Apple 撤銷授權也用假授權碼確認 client secret 被接受
- **截圖檢查**：所有新畫面都在模擬器中英文各截圖一次，檢查溢位與遮擋

### 4.2 上架自動化
- **App Store Connect API**：註冊 App ID 與能力、建立訂閱群組與月／年訂閱（175 個地區自動換算定價）、上傳中英文文案與截圖、年齡分級問卷、定價與上架地區、TestFlight 內部測試群組、送審
- **Playwright**：沒有 API 的網頁後台（RevenueCat 專案設定、App 隱私權問卷、訂閱與版本一起送審）用可視瀏覽器自動操作；登入與兩步驟驗證由我本人在視窗輸入，金鑰透過剪貼簿直接寫檔，不出現在任何輸出或截圖
- **商店截圖**：預覽 harness 以假資料在模擬器拍原始畫面，再用 Python 合成品牌漸層、重點字標題與手機外框，iPhone／iPad 中英文一次輸出 24 張
- **App 預覽影片**：以 `integration_test` 寫一段「會真的改變狀態」的自動示範（記憶體假資料庫），一邊 `simctl recordVideo` 錄影一邊印出每個段落的時間點，再用 ffmpeg 依時間點加上字幕帶、轉成 Apple 規格（886×1920、30fps、H.264＋立體聲音軌）
- 從零建立雲端環境：Supabase 專案、Firebase 專案與只有推播權限的服務帳戶、GitHub Pages 法律頁、App 圖示（Python 向量繪製，不使用 Emoji 圖片）

- **一鍵發版**：1.0.1 起改用多個作品共用的發版腳本，一次完成版號、更新說明、分析與測試、打包、上傳送審、commit 與 tag；雲端有還沒推送的 migration，或作品集沒跟上這一版，就會擋下來

### 4.3 上架後的負載排查
App 上架後，針對「大量使用者同時湧入」做了一次全面排查，從資料庫顧問報告、正式環境的請求紀錄、每個寫入按鈕逐一檢查：

| 發現 | 湧入時的後果 | 處理 |
|---|---|---|
| 兌換、替小孩記錄家務的按鈕沒有防連點 | 伺服器一慢，小孩連按就重複扣點、重複扣庫存（測試重現：連按 3 次送出 3 筆） | 會扣／給點的動作帶 `lockKey`，同一動作執行中再按直接忽略 |
| 31 個寫入請求沒有逾時 | 伺服器卡住時按鈕永遠轉圈 | 自訂 HTTP client 包住所有 Supabase 請求，30 秒逾時；逾時不自動重送寫入，避免重複執行 |
| 12 個外鍵沒有索引 | 刪除成員時 `on delete set null` 要整張交易表掃 3～5 次，資料越多越慢 | 補 partial index（多數欄位是 null，索引很小）；顧問報告 12 → 0 |
| 正式環境家長帳號都沒有推播 token | 小孩送出家務，家長收不到通知也不知道為什麼 | App 回報權限狀態（允許／拒絕／註冊失敗）到資料庫；家長關閉通知時總覽頁提醒並一鍵開啟設定 |
| 匿名帳號、錯誤紀錄只增不減 | 小孩裝置每次安裝都建一個匿名登入，資料無限累積 | `pg_cron` 每日清理（只刪 30 天以上、沒綁定家庭的） |

另外，Auth 連線池改成按比例分配；防連點、請求逾時、忘記密碼與通知提醒隨 App 1.0.1 版提供，索引與每日清理直接在伺服器上線，1.0 的使用者也受惠。

**忘記密碼要真的收得到信**：1.0.1 加入 Email 驗證碼重設（不用信中連結）。但 Supabase 內建寄信只寄給專案成員、每小時 2 封，功能做好了使用者也收不到，所以同時設定自訂 SMTP，寄信上限調到每小時 100 封。寄件密碼是這個 App 專用、可以單獨撤銷的應用程式密碼，只存在後台。

### 4.4 營運監控（Discord）
- 和 LoveBank 同一套：訂閱事件寫入資料庫並發繁中卡片（只通知正式環境，沙盒與贈送只記錄）；每天台灣時間 23:59 的營運日報改成家庭版指標（新家長、新家庭、新小孩、有效訂閱、MRR、實收估算）

---

## 五、開發難點與效能優化

- **小孩沒有帳號，權限怎麼做？** 小孩裝置用匿名登入取得一個真正的使用者身分，RLS 照常運作；綁定碼 15 分鐘失效、只能用一次、錯誤次數有上限，避免被猜中。家長則必須是正式帳號（匿名登入不能建立家庭或使用家長邀請碼）。
- **不能影響另一個線上 App。** 這個作品和 LoveBank 在同一個 Apple 開發者團隊。APNs 推播金鑰技術上可以共用，但兩邊各自簽 token 可能讓 Apple 以 `429 TooManyProviderTokenUpdates` 限流、害到 LoveBank 的推播，所以另外建立專用金鑰；Supabase、Firebase、RevenueCat 也都是獨立專案。
- **沒有 Docker 也能測資料庫。** 本機用 PGlite（WebAssembly 版 Postgres）建立 Supabase 的最小替身（`auth.users`、`auth.uid()`、角色、`pg_net` 佇列），每次改 SQL 都在本機跑完回滾測試才推送；同一份測試也能直接在雲端執行。後來發現替身的 `auth.users.created_at` 有預設值、正式環境沒有，就把替身改成和正式環境一致。
- **測試本身也要被測試。** 輔助函式 `expect_error` 一開始有漏洞（預期失敗卻成功時，錯誤訊息本身就含有預期的字串而被誤判通過），用「故意改壞程式、確認測試會失敗」的突變測試抓出來；之後每個新模組都做同樣檢查。
- **deferred trigger 的時機。** 徽章判斷要在提交前才執行；測試時若用 `set constraints all immediate`，會在函式內每個 INSERT 後就觸發（那時餘額還沒更新），所以改成在每次檢查前手動「模擬提交」。
- **Riverpod 3 會暫停沒人訂閱的 provider。** 「替小孩記錄家務」的選單用 `ref.read` 讀家務清單，第一次打開是空的——因為那個 provider 沒有畫面在 watch。用 widget 測試重現後修正。
- **錄預覽影片時抓到的 bug。** 兌換第一個獎勵後，清單上方多出「等待中的獎勵」區塊，下面的卡片被重建；兌換面板收合時還在讀已移除卡片的 `ref` 而報錯。改成打開面板前先取好需要的物件。
- **時區造成日期少一天。** 在 RevenueCat 後台輸入「小型企業計畫」加入日期，存進去少一天（瀏覽器在 UTC+8）；用 CDP 把頁面時區切成 UTC 重新輸入，再用兩種時區各讀一次確認。
- **上架後才看得到的問題。** 本機測試全過，但正式環境的請求紀錄顯示新家長註冊後完全沒有呼叫推播註冊；簽署權限和原生程式碼都正確，無法從程式碼判斷是使用者拒絕還是註冊失敗——所以先讓 App 把權限狀態回報到資料庫，用資料而不是猜測找原因，同時讓家長自己看得到通知沒開。
- **送審被擋。** 上架地區包含中國大陸時，Apple 要求安全性評估與 AI 生成內容聲明（還需要 ICP 備案），改為不在中國大陸上架；第一次上架的訂閱必須和版本同一份提交，API 做不到，改用網頁把訂閱與訂閱群組加進同一份草稿再送出。

---

## 使用技術

Flutter · Dart · Riverpod 3 · Supabase（PostgreSQL、RLS、Realtime、pg_cron、pg_net、Edge Functions／Deno、匿名登入）· PGlite · APNs · Firebase Cloud Messaging · RevenueCat · Sign in with Apple · App Store Connect API · Playwright · integration_test · ffmpeg · Python（Pillow）· GitHub Pages
