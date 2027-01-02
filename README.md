# App 作品集｜Flutter 全端獨立開發

一個人從需求訪談、法規或規則查證、設計、開發、測試，一路做到上架、營運監控與回應使用者回饋的<!--v:count-md-->六個 Flutter App。全部已上架 App Store。<!--/v-->

本 repo 是作品集展示用，**不包含原始碼**。本頁依五個面向橫向比較六個作品，每個作品的技術說明也依同樣的五章撰寫（完整功能與截圖另放在各作品的 FEATURES.md）：**一、專案背景與系統架構　二、資料庫設計　三、API 設計與安全機制　四、測試、部署與維運　五、開發難點與效能優化**。

**目錄**：[30 秒摘要](#30-秒摘要) ・ [一、專案背景與系統架構](#一專案背景與系統架構) ・ [二、資料庫設計](#二資料庫設計) ・ [三、API 設計與安全機制](#三api-設計與安全機制) ・ [四、測試、部署與維運](#四測試部署與維運) ・ [五、開發難點與效能優化](#五開發難點與效能優化) ・ [作品一覽](#作品一覽) ・ [技術能力](#技術能力)

---

## 30 秒摘要

| 作品 | 一句話 | 狀態與規模 | 架構類型 | 最能看出什麼 |
|---|---|---|---|---|
| **[LoveBank](lovebank/README.md)** 情侶虛擬網銀 | 做家務賺點數、伴侶核卡兌換願望的雙人即時 App | App Store 上架（首日 2026/11/24 生活風格第 1 名）・Google Play 正式版（2026/12/10）・**9,700+ 使用者（截至 2027/01/02）、3,400+ 對情侶**・<!--s:reldays-->47<!--/s--> 天上架 <!--s:releases-->34<!--/s--> 個版本 | 雲端即時同步（Supabase） | 後端權限設計、多人即時、爆量後的效能調校、線上營運 |
| **[暖薪 Warmwage](warmwage/README.md)** | 依《勞動基準法》試算實領薪資、加班費與請假扣款 | App Store 上架・iOS／網頁 | 本機優先、端對端加密 | 複雜規則建模、資料絕不遺失、<!--v:tests-app-warmwage-->1,370+<!--/v--> 項測試 |
| **[ClearPath 輕帳](clearpath/README.md)** | 債務還款試算＋記帳，算出無債日期與每日可花預算 | App Store 上架（iPhone／iPad） | 本機 SQLite（Drift） | 金額精度、純函式引擎與不變量測試、schema 遷移 |
| **[FamilyBank](familybank/README.md)** 家庭虛擬銀行 | 小孩做家務賺點數、家長一鍵審核 | <!--v:status-familybank-->App Store 上架<!--/v--> | 雲端即時同步（多角色） | 角色權限、匿名登入綁定、資料庫突變測試 |
| **[CoupleBudget](couplebudget/README.md)** 雙人預算 | 情侶共用月預算，每天算出「今天還能花多少」、月底一鍵拆帳 | App Store 上架・Google Play 封閉測試 | 雲端即時同步＋原生自動記帳 | 預算公式建模、RLS 隔離私房錢、捷徑與電子發票自動入帳 |
| **[好好租](haohaozu/README.md)** 租屋生存指南 | 房客用的租屋管家：電費健檢、屋況拍照、報修與退租對比 | <!--v:status-haohaozu-->App Store 上架<!--/v-->（iPhone／iPad） | 本機 SQLite（Drift）＋選用的雲端共享帳本 | 裝置端文字辨識、法規試算、加密備份、資料最小化 |

**我的角色**：六個作品都是獨立開發——產品規劃、UI、Flutter（Dart）、Supabase／PostgreSQL、Edge Functions（Deno）、iOS 原生小工具與 App Intents（Swift）、內購、推播、CI、上架自動化與上線後營運。

**建議閱讀順序**

- 後端／全端職缺：先看 [LoveBank 技術說明](lovebank/README.md)（含系統架構圖、ER 圖、安全威脅對照表、效能優化實例）
- 重視正確性與測試：看 [暖薪](warmwage/README.md) 的特性測試與舊資料相容、[ClearPath](clearpath/README.md) 的整數金額與還款引擎不變量
- 資料庫測試方法：看 [FamilyBank](familybank/README.md) 的 PGlite 本機回滾測試＋突變測試
- 原生整合與第三方資料：看 [CoupleBudget](couplebudget/README.md) 的 iPhone 捷徑離線佇列、電子發票 QR 解析與重複消費合併
- 裝置端處理與隱私：看 [好好租](haohaozu/README.md) 的電表辨識、分段加密備份與「只有共享帳本上雲」的設計

---

## 一、專案背景與系統架構

六個作品依「資料要不要離開使用者的手機」分成兩種架構，但共用同一套營運監控。好好租介於兩者之間：個人紀錄留在手機，只有室友共享帳本上雲端。

```mermaid
flowchart LR
  subgraph Local["本機優先：暖薪、ClearPath、好好租"]
    LA["Flutter App"] --> LD[("加密存檔／SQLite<br/>只在使用者手機")]
  end
  subgraph Cloud["雲端即時：LoveBank、FamilyBank、CoupleBudget、好好租共享帳本"]
    CA["Flutter App<br/>Riverpod"] -- "Realtime stream（讀）" --> PG[("PostgreSQL＋RLS")]
    CA -- "RPC（寫）" --> PG
    PG -- "觸發器＋pg_net" --> EF["Edge Functions"]
    EF --> PUSH["APNs／FCM"]
    CRON["pg_cron 排程"] --> PG
  end
  RC["RevenueCat"] -- "Webhook（匿名訂閱事件）" --> OPS["Supabase Edge Function"]
  LA -. 內購 .-> RC
  CA -. 內購 .-> RC
  OPS --> DC["Discord<br/>即時通知＋每日日報"]
```

| 作品 | 要解決的問題 | 架構重點 |
|---|---|---|
| LoveBank | 情侶間的家務分工與約定口說無憑，想要「兩人共用、即時同步」的記帳與獎勵 | 讀走 Realtime、寫一律走伺服器 RPC；推播由資料表觸發器發出；33 個排程處理每日結算、提醒與清理 |
| 暖薪 | 勞工看不懂薪資單、不確定加班費與請假扣款有沒有算對 | 純 Dart 計算核心與畫面分離；法規數字依年度集中成設定檔；一套程式碼出 iOS 與網頁版 |
| ClearPath | 多筆債務不知道哪天還得完、車貸分段月付很難自己算、記帳和還債容易重複計算 | 業務邏輯全在 `lib/domain/` 純函式；Drift（SQLite）本機資料庫；go_router 分頁各自保留狀態 |
| FamilyBank | 「做完家務就有獎勵」的家庭約定算不清楚 | 從 LoveBank 轉型：沿用登入、內購、推播、監控等基礎設施，資料模型改為「多家長、多小孩、有角色」並全部重寫 |
| CoupleBudget | 情侶月初花太兇、月底才發現超支；誰代墊、誰該補多少算不清楚 | 每日額度由純函式即時計算（App 與 SQL 同一套公式）；iPhone 捷徑經 App Intent 寫入本機佇列再送 RPC；電子發票掃描 QR Code 後由 Edge Function 去重與合併 |
| 好好租 | 租屋糾紛常因為沒有紀錄：屋況、報修、電費都說不清楚 | 電費、租約、分帳都是純函式；電表辨識、PDF、備份加密用 Apple 內建框架在手機上完成；只有室友共享帳本走 Supabase |

---

## 二、資料庫設計

| 作品 | 儲存方式 | 設計重點 |
|---|---|---|
| LoveBank | Supabase PostgreSQL：151 張表、173 個 migration | 每張表都以 `couple_id` 劃分並開 RLS；餘額只存在 `accounts`，所有異動留在 `transactions` 可追溯；新欄位一律有預設值、不改舊欄位語意，讓舊版 App 持續可用；只有 App 真的訂閱的表才放進 Realtime publication（[ER 圖](lovebank/README.md#二資料庫設計)） |
| FamilyBank | Supabase PostgreSQL | `families` → `family_members`（parent／child）→ `member_logins`（一位小孩可綁多台裝置）；兌換先扣點保留，退回連同限量庫存一起退還；徽章與每週目標用 deferred constraint trigger 在提交前判斷 |
| CoupleBudget | Supabase PostgreSQL：<!--v:tables-couplebudget-->13<!--/v--> 張表 | 金額存整數新台幣元、退款為負數；`local_date` 由觸發器依空間時區寫入，不看裝置時區；每日額度不存、每次重算，昨日省下或超支自然攤到剩餘天數 |
| 好好租 | 手機端 Drift（SQLite）17 張表；共享帳本用 Supabase PostgreSQL | 入住與退租屋況分開存、互不覆蓋；照片原檔不改寫並記錄 SHA-256 指紋；帳本餘額不落地，App 與 SQL 同一套公式 |
| ClearPath | Drift（SQLite） | **金額一律存整數「分」、利率存基點**，運算全程不經過 `double`；schema 逐版遷移（目前第 4 版），每版都用前一版真實建表 SQL 測試升級 |
| 暖薪 | 每月、每份工作分開加密存檔（Keychain／Keystore／WebCrypto） | 存檔有格式版本號、逐版升級；遇到比 App 新的格式就停止寫入；損毀資料不覆蓋、寫入中斷可復原 |

---

## 三、API 設計與安全機制

| 面向 | 做法 |
|---|---|
| **讀寫分離**（LoveBank、FamilyBank、CoupleBudget、好好租共享帳本） | 資料表對使用者只開 `select`；所有寫入是 `SECURITY DEFINER` RPC，函式開頭驗證身分與所屬情侶／家庭，`revoke` 掉 `public`／`anon` 的執行權。LoveBank 共 320 個對外 RPC |
| **防作弊** | 點數、勝負、VIP 一律由伺服器決定；轉帳依固定順序鎖定帳戶避免死結；同一位小孩的操作先鎖該列，連點也不會重複入帳；每天次數上限在伺服器端檢查 |
| **付費權限不信任 App** | VIP 只由 RevenueCat Webhook 與「伺服器自己向 RevenueCat 查詢」寫入；付費功能以伺服器判斷為準；退款即時撤銷 |
| **身分與暴力猜測** | FamilyBank 小孩用匿名登入＋6 位數一次性綁定碼（15 分鐘失效、每小時最多猜 10 次；錯誤時回傳 null 而非例外，失敗次數才不會被交易回滾） |
| **伺服器層級的隱私** | CoupleBudget 的私房錢由 RLS policy（`split_type <> 'private' or payer_id = auth.uid()`）隔離，另一半連 API 與 Realtime 都收不到；捷徑自動記帳用可撤銷的裝置 token＋冪等 `client_ref`，斷線重送不會重複扣款 |
| **服務間驗證** | Webhook、推播、排程呼叫都用共享密鑰，比對採固定時間比較；所有金鑰只放在 Supabase secrets／Vault |
| **錯誤碼** | 自訂 SQLSTATE（LoveBank `LB001`～`LB027`、FamilyBank `FB001`～`FB018`、CoupleBudget `CB001`～`CB005`），App 對應中英文訊息；測試掃描 migration 確認每個錯誤碼都有翻譯 |
| **本機資料安全**（暖薪、ClearPath、好好租） | 暖薪加密備份以 PBKDF2-HMAC-SHA256（31 萬次）＋AES-256-GCM，依 OWASP MASVS 自我審視；ClearPath 匯出 CSV 防公式注入，備份以 PBKDF2（60 萬次）＋AES-256-GCM 加密；錯誤紀錄不含金額或姓名；好好租備份以 PBKDF2（60 萬次）＋AES-256-GCM 分段加密，截斷或調換順序都會被發現 |

---

## 四、測試、部署與維運

| 作品 | 測試 | 部署與維運 |
|---|---|---|
| LoveBank | 983 項 Flutter 測試；每個伺服器模組都有 **SQL 回滾測試**（建立假使用者、切換身分、驗證直接改表會被擋，最後拋例外讓一切回滾）；原始碼掃描測試防止重複犯錯 | 「先上 migration、再發 App」；App Store Connect／Google Play API 腳本送審；Discord 即時訂閱通知、每日日報、每 5 分鐘負載告警、使用者回饋管理台 |
| 暖薪 | **<!--v:tests-app-warmwage-->1,370+<!--/v--> 項**、覆蓋率約 93%；30 組設定 112 筆特性測試、31 張 golden test（Mac／Linux 兩套）；Swift 小工具邏輯與 Edge Function 各自有測試 | GitHub Actions 跑分析、測試、golden，通過才部署網頁版；送審前 TestFlight 實機清單 |
| ClearPath | <!--v:tests-app-clearpath-->256<!--/v--> 項；還款引擎驗證「總還款＝本金＋利息」「餘額逐月不增加」等不變量 | App Store Connect API 腳本建立訂閱、定價、174 區上架與 `--release` 更新模式 |
| FamilyBank | <!--v:tests-app-familybank-->130<!--/v--> 項 Flutter 測試；5 組資料庫回滾測試在本機 PGlite 與雲端都跑（含「每個外鍵都要有索引」的掃描），並以**突變測試**證明測試有效；雲端端到端冒煙測試 | Playwright 自動操作沒有 API 的後台；`integration_test` 自動示範＋錄影產生 App 預覽影片 |
| CoupleBudget | <!--v:tests-app-couplebudget-->84<!--/v--> 項 Flutter 測試（預算公式跨月、閏年、赤字、自訂起始日；拆帳比例與餘數）＋<!--v:tests-server-couplebudget-->41<!--/v--> 項 Deno 測試（發票合併、私房錢不推播、訂閱事件）；SQL 回滾測試驗證另一半讀不到私房錢 | 一條龍腳本以 App Store Connect、Google Play、RevenueCat API 建立訂閱與商品；Playwright 補完沒有 API 的後台；iOS 與 Google Play 同日送審 |
| 好好租 | <!--v:tests-app-haohaozu-->186<!--/v--> 項 Flutter 測試（內政部官方例子、隨機 500 組分帳、舊版資料庫升級、備份還原失敗）＋<!--v:tests-server-haohaozu-->13<!--/v--> 項 Deno 測試；給房東的訊息不得指控違規，也有測試把關 | App Store Connect API 腳本建立商品、上傳文案與截圖；資料庫回滾測試可在本機 PGlite 執行；Discord 訂閱通知與每日日報 |

---

## 五、開發難點與效能優化

| 作品 | 問題 | 解法與結果 |
|---|---|---|
| LoveBank | Threads 分享兩天湧入 6,000+ 人，資料庫磁碟 I/O 用盡 | 用 `pg_stat_statements` 找出是 Realtime 頻道反覆重建；改指數退避重試、首頁先顯示本機快取 |
| LoveBank | 資料庫時間約 90% 花在 Realtime 解讀 WAL | 沒訂閱的表移出 publication、寵物狀態改每 4 小時更新（寫入量降為 1/4）；App 查詢都在 35ms 內 |
| LoveBank | 群發推播只送到一半（Apple 回 429） | 多個 Edge Function 執行個體共用存在資料庫的 APNs JWT，失敗裝置可補發 |
| LoveBank | 舊版 App 永遠在線 | 新參數有預設值、不改舊欄位語意；限制訊息本身雙語，舊版也看得懂 |
| 暖薪 | 每年更新法規數字，怕改壞其他計算 | 先建立特性測試基準，再把年度數字搬到單一設定檔；重構後每個金額逐欄相同 |
| 暖薪 | 讀取失敗被當成「沒有資料」，一存檔就覆蓋使用者紀錄 | 明確區分「沒有／損毀／格式太新／暫時讀不到」，後三者完全不寫入；以舊版真實存檔當固定樣本 |
| 暖薪 | 每次畫面重建都重算薪資 | 先量測比對成本只有重算的 1/4～1/80，才加快取；捲動 90% 的畫格在 4ms 內繪製完成 |
| ClearPath | 浮點誤差、預算付不起利息時模擬跑不完 | 整數分＋基點計算；引擎明確回傳「無法歸零」並設試算上限，不給假日期 |
| FamilyBank | 不能影響同團隊另一個線上 App 的推播 | 共用 APNs 金鑰會互相觸發 429 限流，因此各自獨立金鑰與專案 |
| FamilyBank | 伺服器一慢，小孩連按兌換就重複扣點 | 上架後的負載排查模擬慢速伺服器重現；同一動作執行中再按直接忽略，所有請求 30 秒逾時且不自動重送寫入 |
| FamilyBank | 測試輔助函式本身有漏洞，該失敗的測試卻通過 | 故意改壞程式做突變測試抓出問題，之後每個新模組都做同樣檢查 |
| CoupleBudget | 行動支付自動記一筆，掃描電子發票又進來一筆 | 同日同額且尚未對應發票的自動記帳只合併品項、不新增；判斷抽成純函式並測試 |
| CoupleBudget | 上傳成功，App Store Connect 卻看不到 build | `altool --build-status` 查出 App Intent 說明含「Apple」被退件（ITMS-90626），改文字重傳，確認處理完成才送審 |
| 好好租 | 機械電表數字一格一格分開，辨識結果被拆碎、讀錯 | 先把同一排的數字接回來，再用四種影像各辨識一輪比對；參考上期讀數排除不合理的結果，並請使用者核對 |
| 好好租 | 超過帳單上限不一定是多收，合約可能約定多退少補 | 只說「可能多收」並提醒先看合約；不適用新制的租約不判定 |

---

## 作品一覽

### LoveBank 情侶專屬虛擬網銀

> 做家務賺寵愛幣、刷情侶信用卡兌換願望——把伴侶之間的分工與約定，做成一間只屬於兩個人的虛擬銀行。

| | |
|---|---|
| ![LoveBank](lovebank/screenshots/69_home_dashboard.jpg) | **類型**：雙人即時同步的情侶互動 App（iOS＋Android，中英雙語）・**已上架 App Store 與 Google Play**<br><br>**規模**：9,700+ 位使用者（截至 2027/01/02）、3,400+ 對情侶；App 約 10.3 萬行 Dart、173 個 migration、14 個 Edge Functions<br><br>**代表功能**：情侶雙卡與審核、愛情小法庭（可上訴二審）、心情日記、每日一問（400 題不重複）、節日點燈祈福、招財寵物與溫馨小家、雙人行事曆與生理期小幫手（三段分享）、共同記帳（多專案多幣別）、待審核／塗鴉／在一起天數桌面小工具（含鎖定畫面）、商城與星願幣（120 款自繪主題與卡面、20 隻寵物夥伴、消耗型儲值）、情侶星空與捏人換裝（雙方同意才公開、檢舉與封鎖）、最佳情侶與「最好笑的判決」二選一盲投、默契挑戰（App 與免登入網頁都能玩）<br><br>**技術**：Flutter · Riverpod · Supabase（RLS、Realtime、pg_cron、pg_net、Edge Functions）· APNs／FCM · RevenueCat · WidgetKit<br><br>👉 [技術說明](lovebank/README.md)　🖼️ [完整功能與截圖](lovebank/FEATURES.md)　📱 [App Store](https://apps.apple.com/tw/app/id6835877857)　🤖 [Google Play](https://play.google.com/store/apps/details?id=com.lovebank.couple.app) |

### 暖薪 Warmwage

> 你的薪水，真的算對了嗎？——依台灣《勞動基準法》幫勞工試算實領薪資、加班費與請假扣款。

| | |
|---|---|
| ![暖薪](warmwage/screenshots/01_dashboard.jpg) | **類型**：薪資試算工具（iOS／網頁）・**已上架 App Store**<br><br>**代表功能**：月薪、時薪、按件計酬與公務人員四種計薪制度；跨日班引擎；勞健保、二代健保、所得稅依官方費率；鎖定畫面即時薪資小工具<br><br>**技術**：Flutter · 純 Dart 計算核心 · WidgetKit · AES-256-GCM 加密備份 · RevenueCat · Supabase 營運監控 · GitHub Actions<br><br>📲 [App Store](https://apps.apple.com/tw/app/id6833072790)　👉 [技術說明](warmwage/README.md)　🖼️ [完整功能與截圖](warmwage/FEATURES.md) |

### ClearPath 輕帳

> 看清歸零的那一天——把信用卡、信貸、分期與朋友間的借款放在一起，算出無債日期與總利息。

| | |
|---|---|
| ![ClearPath 輕帳](clearpath/screenshots/01_payoff_date.jpg) | **類型**：債務與還款管理工具（iPhone／iPad）・**已上架 App Store**<br><br>**代表功能**：毛玻璃介面（暖色漸層、半透明玻璃卡片）；雪崩法、雪球法與自訂排序；「每月多還」即時試算；每日預算（收入扣掉還債與必要開銷，算出今天還可以花多少）；貸款與分期期數（補登已繳期數，看清還了幾期、剩幾期）；一句話離線記帳；收支統計、分類預算與固定收支；1.5.0 新增車貸分段月付、房貸換利率重算、拍合約自動帶入（手機上辨識）、繳款提醒、主畫面小工具與 iCloud 備份<br><br>**技術**：Flutter · Riverpod · Drift（SQLite）· 整數「分」與基點計算 · RevenueCat · App Store Connect API<br><br>📲 [App Store](https://apps.apple.com/tw/app/id6839629868)　👉 [技術說明](clearpath/README.md)　🖼️ [完整功能與截圖](clearpath/FEATURES.md) |

### FamilyBank 家庭虛擬銀行

> 做家務、存點數、換獎勵——小孩完成家務賺點數，爸媽一鍵審核，點數再換成全家約好的獎勵。

| | |
|---|---|
| ![FamilyBank](familybank/screenshots/01_store_chores.jpg) | **類型**：多家長＋多小孩即時同步的親子家務 App（iOS＋Android，中英雙語）・**<!--v:statuslong-familybank-->已上架 App Store<!--/v-->**<br><br>**代表功能**：小孩免註冊綁定、家務審核中心、兌換保留點數、存錢筒定存、伺服器判定的成就徽章、一人訂閱全家共享<br><br>**技術**：Flutter · Riverpod 3 · Supabase（RLS、RPC、deferred trigger、Realtime、pg_cron、pg_net、Edge Functions）· PGlite · Playwright<br><br>👉 [技術說明](familybank/README.md)　🖼️ [完整功能與截圖](familybank/FEATURES.md) |

### CoupleBudget 雙人預算

> 今天還能花多少？——情侶共用一個月預算，App 每天算出兩人今天還能花的錢，月底一鍵拆帳。

| | |
|---|---|
| ![CoupleBudget](couplebudget/screenshots/01_store_home.jpg) | **類型**：情侶雙人即時同步的預算與拆帳 App（iOS＋Android，中英雙語）・**已上架 App Store**<br><br>**代表功能**：每日可花額度與自動滾動、共同公費／代墊／私房錢三種歸屬、iPhone 捷徑付款後自動記帳、電子發票掃描入帳、每晚 Check-in 連勝、一鍵拆帳、夢想存錢筒、桌面小工具、一人訂閱兩人開通<br><br>**技術**：Flutter · Riverpod 3 · Supabase（RLS、RPC、Realtime、pg_cron、pg_net、Edge Functions）· App Intents · WidgetKit · Jetpack Glance · RevenueCat<br><br>📲 [App Store](https://apps.apple.com/tw/app/id6843980100)　👉 [技術說明](couplebudget/README.md)　🖼️ [完整功能與截圖](couplebudget/FEATURES.md) |

### 好好租 Haohaozu

> 租屋生存指南——從入住到退租，該記的都幫房客記好。

| | |
|---|---|
| ![好好租](haohaozu/screenshots/01_store_home.jpg) | **類型**：房客用的租屋管家（iPhone／iPad，中英雙語）・**<!--v:statuslong-haohaozu-->已上架 App Store<!--/v-->**<br><br>**代表功能**：電費健檢（拍電表帶入讀數，對照帳單試算有沒有可能多收）、點亮房間的屋況拍照、報修時間軸、退租對比、累計繳費、室友分帳、提醒與小工具、加密備份<br><br>**技術**：Flutter · Riverpod 3 · Drift（SQLite）· Swift（Vision、CryptoKit、WidgetKit）· Supabase（RLS、RPC、Realtime、Edge Functions）· RevenueCat<br><br>👉 [技術說明](haohaozu/README.md)　🖼️ [完整功能與截圖](haohaozu/FEATURES.md) |

---

## 技術能力

| 領域 | 使用過的技術 |
|---|---|
| 前端 | Flutter／Dart、Riverpod、go_router、CustomPainter 自繪動畫、golden test、integration_test |
| 後端 | PostgreSQL（RLS、SECURITY DEFINER 函式、觸發器、deferred constraint）、Supabase Realtime、pg_cron、pg_net、Edge Functions（Deno／TypeScript） |
| 原生 | Swift（WidgetKit、App Intents、App Group、Vision、CryptoKit）、Kotlin（FCM 服務、Jetpack Glance 小工具） |
| 金流與推播 | RevenueCat、StoreKit 2、Google Play Billing、APNs（ES256 JWT）、FCM HTTP v1 |
| 資料與本機儲存 | Drift／SQLite、Keychain／Keystore、AES-GCM、PBKDF2 |
| 自動化與維運 | GitHub Actions、Fastlane（一鍵雙平台發版腳本）、App Store Connect API、Google Play Developer API、Playwright、Python、Discord Webhook 監控 |

---

## 聯絡

歡迎透過 Instagram [@warmwage.app](https://www.instagram.com/warmwage.app/) 與我聯絡。

<!-- lovebank-synced: 1.20.0 不用改：總覽只列代表功能，互動頁常用區寫在功能表 -->
