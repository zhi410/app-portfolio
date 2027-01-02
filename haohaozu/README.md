[← 回作品集](../README.md)

# 好好租 Haohaozu

> 租屋生存指南——站在房客這邊的租屋管家：電費健檢、屋況拍照、報修時間軸、退租對比。

本頁是作品集展示用，**不包含原始碼**。

| 平台 | 連結 |
|---|---|
| App Store | <!--v:link-haohaozu-->[https://apps.apple.com/tw/app/id6846433878](https://apps.apple.com/tw/app/id6846433878)<!--/v-->（iPhone／iPad），目前版本 <!--v:version-haohaozu-->1.1.0<!--/v--> |
| Google Play | 只做 iOS |
| 隱私權政策 | https://zhi410.github.io/haohaozu-legal/privacy.html |
| 支援網頁 | https://zhi410.github.io/haohaozu-legal/ |

<!-- haohaozu-synced: 1.1.1 -->

| | | |
|---|---|---|
| ![點亮你的房間](screenshots/01_store_home.jpg) | ![房東電費算對了嗎](screenshots/02_store_power.jpg) | ![入住退租左右對照](screenshots/03_store_compare.jpg) |

**完整功能與截圖**：[FEATURES.md](FEATURES.md)

**目錄**：[一、專案背景與系統架構](#一專案背景與系統架構) ・ [二、資料庫設計](#二資料庫設計) ・ [三、API 設計與安全機制](#三api-設計與安全機制) ・ [四、測試、部署與維運](#四測試部署與維運) ・ [五、開發難點與效能優化](#五開發難點與效能優化)

---

## 一、專案背景與系統架構

### 1.1 要解決的問題

租屋的糾紛常常不是誰對誰錯，而是沒有紀錄：搬進去時牆上本來就有的釘孔，退租時說不清楚；冷氣壞了什麼時候講的，雙方記得不一樣；房東收的電費合不合理，多數人不知道怎麼算。

好好租讓房客從入住到退租都留下紀錄，並把政府公布的電費規則變成「輸入帳單就有答案」的試算。

- **電費健檢**：拍電表帶入讀數，對照台電帳單的「當期每度平均電價」，試算這期有沒有可能多收
- **屋況存證**：八個分區各自拍照記錄，記好的房間會亮燈；首頁的房間剖面圖就是進度表
- **退租對比**：入住和退租的屋況、照片左右對照，可以做成 PDF
- **押金與合約**：記下押金退還與扣款、拍下合約並寫條款備忘；搬家時舊租屋的紀錄全部保留
- **室友分帳**：用邀請碼共用帳本，自動算出誰該給誰多少
- **不用註冊就能使用**，只有開啟室友共享時才需要登入
- **繁中／英文雙語**

### 1.2 系統架構

個人紀錄留在手機，只有使用者主動開啟的「室友共享帳本」才上雲端。

```mermaid
flowchart LR
  subgraph Phone["iPhone／iPad"]
    APP["Flutter App<br/>Riverpod 3"]
    DB[("Drift／SQLite<br/>租約・屋況・電費・報修")]
    FILES[("照片原檔<br/>存入後不改寫")]
    NATIVE["Swift 原生模組<br/>Vision 辨識・PDF・加密備份"]
    W["WidgetKit 小工具"]
  end
  subgraph SB["Supabase（只有共享帳本）"]
    RPC["SECURITY DEFINER RPC<br/>所有寫入"]
    PG[("PostgreSQL＋RLS")]
    EF["Edge Functions<br/>刪除帳號・室友推播・訂閱通知・日報"]
    CRON["pg_cron"]
  end
  APP --> DB
  APP --> FILES
  APP --> NATIVE
  APP -- "共用鑰匙圈" --> W
  APP -- "RPC（寫）" --> RPC --> PG
  PG -- "Realtime stream（讀）" --> APP
  CRON --> EF
  RC["RevenueCat"] -- Webhook --> EF --> DC["Discord"]
```

### 1.3 前端架構（Flutter ＋ Riverpod）

- `domain`（純函式，不依賴資料庫）、`data`（資料庫與 providers）、`features`（畫面）三層分開；電費、租約日期、分帳、提醒排程都能單獨測試
- 房間剖面圖以 `CustomPainter` 自繪，不用圖庫素材：記錄過的分區亮燈、故障閃紅燈，動畫會配合系統的「減少動態效果」
- 電表辨識、照片縮圖、PDF、備份加密都用 Apple 內建框架（Vision、WebKit、CryptoKit），在手機上完成，不需要連網

---

## 二、資料庫設計

**手機端（Drift／SQLite，17 張表）**

- 主鍵一律 UUID；金額存整數新台幣元；只有日期的欄位存 `YYYY-MM-DD` 純文字，不受時區影響
- **入住與退租的屋況分開存**，記錄退租現況不會蓋掉入住紀錄
- 照片原檔存入後不再改寫，資料庫記錄檔名、拍攝時間與 SHA-256 指紋；只收 App 內現場拍的照片，不開放相簿匯入
- 報修進度由時間軸推算，不另外存狀態，避免兩邊不一致

**雲端（PostgreSQL，共享帳本）**

```mermaid
erDiagram
  households ||--o{ household_members : "最多 4 人"
  households ||--o{ bills : "共同帳單"
  households ||--o{ settlements : "付清紀錄"
  bills {
    uuid id "由 App 產生，重送不重複"
    int amount "整數新台幣"
    jsonb shares "每人份數與金額"
    uuid paid_by
  }
  settlements {
    uuid from
    uuid to
    int amount
  }
```

- 餘額不落地，每次由帳單與付清紀錄算出；App（Dart）與伺服器（SQL）用同一套公式
- 分帳用「份數」，除不盡的零頭補給小數最大的人，每筆合計一定等於總額

---

## 三、API 設計與安全機制

- **只上傳必要的資料**：屋況照片、租約與電費紀錄不會因為開啟共享而上傳
- **讀寫分離**：資料表對使用者只開 `select`，由 RLS 限制在同一個住處；寫入一律走 `SECURITY DEFINER` RPC，伺服器會檢查分攤合計等於總額，只有記帳的人能修改或刪除
- **付費由伺服器確認（1.1.1）**：建立共享帳本改走 Edge Function，拿 App 的匿名購買編號向 RevenueCat 確認年費有效後才建立，編號不保存；只有伺服器能呼叫建立帳本的內部函式。正式版若漏放金鑰，付費功能會鎖住而不是全部開放
- **邀請碼防猜測**：每小時最多試 10 次。猜錯時回傳 null 而不是丟出例外，失敗次數才不會跟著交易一起被回滾
- **刪除帳號會撤銷 Apple 授權**：App 重新取得授權碼，由 Edge Function 向 Apple 撤銷後再刪除資料
- **加密備份**：PBKDF2（60 萬次）＋AES-256-GCM 分段加密；段號與「是否最後一段」都納入驗證，換順序、截斷或拼接都會被發現
- **小工具不顯示金額**：鎖定畫面任何人都看得到，所以只放名稱、日期與報修件數
- **存證的說法有界線**：手機時間與位置都可能被更改，所以 App 只說「存證輔助」，不宣稱防篡改或具法律效力

---

## 四、測試、部署與維運

- **Flutter**：<!--v:tests-app-haohaozu-->186<!--/v--> 項——電費試算用內政部問答的官方例子驗證、租約日期（跨年、小月、閏年）、分帳隨機 500 組（合計正確、付清後全部歸零）、資料庫從舊版逐版升級後資料還在、備份還原失敗時原本資料不變；小螢幕＋英文＋放大字體不溢位
- **文案也有測試**：給房東的訊息只陳述數字與事實，不指控違規；對比文件不寫責任或賠償
- **App 與伺服器的約定有測試**：比對 App 呼叫的每個 RPC 名稱與參數，確認跟 migration 一致
- **Edge Functions**：<!--v:tests-server-haohaozu-->13<!--/v--> 項 Deno 測試；資料庫以回滾測試驗證，並可在本機 PGlite 執行，不碰正式環境
- **上架自動化**：App Store Connect API 腳本建立商品、上傳商店文案與截圖，可重複執行；截圖由預覽程式拍攝、Python 合成
- **營運監控**：RevenueCat 訂閱事件即時送到 Discord，每晚 23:59 發出營運日報

---

## 五、開發難點與效能優化

- **電表第一次就讀錯。** 實機拍機械電表時，數字一格一格分開，文字辨識會把它拆成好幾段。改成先把同一排的數字接回來，再對整張照片與對準框內的原圖、高對比灰階、黑白反轉各辨識一輪，多輪都讀到的排前面；有上一期讀數時，排除比上期小或用量不合理的結果。即使如此仍一定請使用者核對，並列出其他可能的讀數。
- **「超過上限」不等於「房東違規」。** 合約可以約定先預收、之後多退少補，所以超過帳單算出的金額時，App 只說「可能多收」，並提醒先看合約。2024/7/15 前簽的約和房客自己繳台電的情況則不判定。
- **小數不能有誤差。** 度數以 0.1 度、單價以 0.0001 元為單位存成整數，輸入解析也不經過 `double`；不足 1 元的差額不算多收。
- **清空的欄位存不進去。** Drift 用資料類別做 upsert 時會略過 null，使用者清掉的平均電價仍留著舊值。改用明確寫入 null 的方式，並補上回歸測試。
- **備份還原到一半失敗怎麼辦。** 還原順序固定為「放好照片 → 資料庫一次換掉 → 清除舊照片」，任何一步失敗，原本的資料都還在；備份內的檔名若想跳出資料夾會直接拒絕。
- **付費牆不能擋住存證。** 入住當天漏拍的屋況之後補不回來，所以拍照免費且不限張數，只有正式報告、退租照片對比和建立共享帳本需要付費。

---

## 使用技術

Flutter · Dart · Riverpod 3 · Drift（SQLite）· CustomPainter · Swift（Vision、CryptoKit、WebKit、WidgetKit）· Supabase（PostgreSQL、RLS、Realtime、pg_cron、pg_net、Edge Functions／Deno）· Sign in with Apple · RevenueCat · PGlite · App Store Connect API · Python
