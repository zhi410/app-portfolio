[← 回作品集](../README.md)

<!-- lovebank-synced: 1.20.0 -->
<!-- 已同步到 LoveBank 的哪一版：由 love_bank/tool/release.py 檢查，更新完本作品集所有 LoveBank 內容後改成新版號 -->

# LoveBank 情侶專屬虛擬網銀｜技術說明

> 雙人即時同步的情侶互動 App。一個人獨立完成產品規劃、Flutter 前端、Supabase 後端、內購、推播、上架與營運。

| | |
|---|---|
| 上架狀態 | [App Store](https://apps.apple.com/tw/app/id6835877857)（上架首日 2026/11/24 登上生活風格排行榜第一名）・[Google Play](https://play.google.com/store/apps/details?id=com.lovebank.couple.app)（2026/12/10 正式上架） |
| 規模 | 9,700+ 位使用者（截至 2027/01/01）、3,400+ 對已配對情侶；<!--s:reldays-->47<!--/s--> 天上架 <!--s:releases-->34<!--/s--> 個 App Store 版本 |
| 技術 | Flutter（Dart）・Riverpod 3・Supabase（PostgreSQL、RLS、Realtime、pg_cron、pg_net、Edge Functions / Deno）・RevenueCat・APNs / FCM・SwiftUI WidgetKit |
| 程式量 | App 275 個 Dart 檔、約 10.3 萬行；173 個資料庫 migration；14 個 Edge Functions |
| 測試 | 983 項 Flutter 單元／畫面測試＋每個伺服器模組的 SQL 回滾測試 |
| 其他 | [完整功能與 90+ 張畫面截圖](FEATURES.md)・[隱私權政策](https://zhi410.github.io/lovebank-legal/privacy.html)・本頁為作品展示，不含原始碼 |

**目錄**：[一、專案背景與系統架構](#一專案背景與系統架構) ・ [二、資料庫設計](#二資料庫設計) ・ [三、API 設計與安全機制](#三api-設計與安全機制) ・ [四、測試、部署與維運](#四測試部署與維運) ・ [五、開發難點與效能優化](#五開發難點與效能優化)

---

## 一、專案背景與系統架構

### 1.1 要解決的問題

情侶之間常為「誰做比較多家事」「說好的約定有沒有兌現」起摩擦，異地情侶還有時差與匯率問題。LoveBank 把這些變成一套有儀式感的遊戲：做家務賺點數、另一半審核後入帳，伴侶互相核發信用卡額度兌換願望；另有每日一問、心情日記、愛情小法庭、寵物與小家、共同記帳等互動功能。

**這個題目在技術上的核心挑戰**：

1. **兩個人共用一本帳**：任何一方的操作都要即時出現在對方手機上。
2. **不能信任 App**：點數、勝負、VIP 都有價值，必須假設有人會改 App 或直接打 API。
3. **舊版 App 長期在線**：使用者不會立刻更新，伺服器改版時舊版必須照常運作（例：爆量後一週，八成以上使用者仍停在舊版）。

### 1.2 系統架構

```mermaid
flowchart LR
  subgraph Client["📱 App（Flutter，iOS／Android）"]
    UI["畫面 features/*"] --> State["Riverpod Providers"]
    State --> Repo["Repository<br/>（所有寫入都呼叫 RPC）"]
    Widget["iOS WidgetKit 小工具"]
  end

  subgraph Supabase["☁️ Supabase"]
    Auth["Auth<br/>Email／Sign in with Apple"]
    PostgREST["PostgREST<br/>RPC"]
    RT["Realtime<br/>WAL → WebSocket"]
    PG[("PostgreSQL<br/>151 張表・RLS・60 個觸發器")]
    Cron["pg_cron<br/>33 個排程"]
    Net["pg_net<br/>非同步 HTTP"]
    Edge["Edge Functions × 14<br/>（Deno / TypeScript）"]
    Storage["Storage<br/>照片／塗鴉"]
  end

  subgraph External["🌐 外部服務"]
    APNs["Apple APNs"]
    FCM["Firebase FCM"]
    RC["RevenueCat"]
    Store["App Store／Google Play"]
    Discord["Discord 營運頻道"]
  end

  Repo -- "HTTPS + JWT" --> PostgREST --> PG
  State -- "訂閱資料表變化" --> RT
  PG -- "WAL" --> RT
  Repo --> Storage
  PG -- "觸發器" --> Net --> Edge
  Cron --> PG
  Cron --> Net
  Edge --> APNs & FCM & Discord
  Store --> RC -- "Webhook" --> Edge
  Edge -- "向 RevenueCat 查詢後寫 VIP" --> PG
  Widget -- "widget token" --> Edge
```

### 1.3 一次操作的完整資料流（以「做家務 → 另一半核准」為例）

```mermaid
sequenceDiagram
  participant A as 小美的 App
  participant DB as PostgreSQL（RPC）
  participant RT as Realtime
  participant FN as Edge Function
  participant B as 阿明的手機

  A->>DB: submit_transaction(洗碗)
  Note over DB: require_couple() 驗證身分<br/>寫入 pending 交易
  DB-->>RT: WAL 變化
  RT-->>B: 審核中心出現新卡片
  DB->>FN: 觸發器 notify_push → pg_net
  FN->>B: APNs 推播（依收件人時區，深夜改靜音）
  B->>DB: decide_transaction(核准)
  Note over DB: 依固定順序鎖定雙方帳戶<br/>入帳、照片加點、成就判斷
  DB-->>RT: 交易與餘額變化
  RT-->>A: 餘額即時更新
```

### 1.4 App 端架構

| 層 | 做法 |
|---|---|
| 狀態管理 | Riverpod 3；讀取一律訂閱 Realtime stream（`providers.dart`），伴侶的操作會自動反映 |
| 寫入 | 集中在 `repository.dart`，全部呼叫伺服器 RPC；畫面不做任何金額計算 |
| 樂觀更新 | 審核卡片按下立即從清單隱藏、失敗再放回（`decidingApprovalsProvider`），避免使用者以為沒按到而重複送出 |
| 繪圖 | 寵物、小家家具、刮刮樂、彩帶、世界足跡地圖全部 `CustomPainter` 自繪，App 內沒有任何圖片或動畫檔；地圖國界是 Natural Earth（公有領域）簡化後產生的 Dart 常數，不接地圖 SDK、不要定位權限 |
| 雙語 | 每位使用者各自選語言；伺服器產生的文字（判決書、推播）依操作者或收件人語言輸出 |
| 原生 | SwiftUI WidgetKit 四款小工具（餘額與倒數、塗鴉、在一起天數、待審核件數；含鎖定畫面）：App Group 共享資料、App 沒開時以 token 自行向 Edge Function 取資料、天數由小工具每天自己計算；Android 端 Kotlin 實作與 iOS 相同的推播 MethodChannel，並有塗鴉便利貼與待審核桌面小工具（`HomeWidgetProvider`＋RemoteViews，和 iOS 共用資料 key 與 Edge Function，底色表由測試比對三方一致） |

---

## 二、資料庫設計

### 2.1 設計原則

- **以「金庫（couple）」為租戶**：幾乎每張表都有 `couple_id`，RLS 一律以 `couple_id = my_couple_id()` 隔離，兩人共用、其他人完全看不到。
- **表只讀、寫入走函式**：資料表只對 `authenticated` 開放 `select`；所有寫入都是 `SECURITY DEFINER` 的 RPC，在函式內驗證身分與規則。
- **用 migration 管理所有變更**：173 個依時間戳命名的 SQL，從不修改已推送的 migration；每次改版先上資料庫、再發 App。
- **為舊版相容而設計**：新欄位一律有預設值、不改舊欄位語意；需要新行為時新增欄位（例如節日倒數另加 `days_to_day`，原本的 `days_left` 語意不變）。

### 2.2 核心資料模型（節錄）

```mermaid
erDiagram
  COUPLES ||--o{ PROFILES : "兩位成員"
  COUPLES ||--o{ ACCOUNTS : "每人一個帳戶"
  COUPLES ||--o{ TRANSACTIONS : ""
  COUPLES ||--o{ MENU_ITEMS : "價目表"
  COUPLES ||--o{ USER_VOUCHERS : "票券"
  COUPLES ||--o{ EXPENSE_PROJECTS : "記帳專案"
  EXPENSE_PROJECTS ||--o{ REAL_EXPENSES : ""
  COUPLES ||--o{ REAL_EXPENSES : "日常帳（project_id = null）"
  COUPLES ||--o{ DIARY_ENTRIES : "心情日記"
  COUPLES ||--o{ LOVE_COURT_CASES : "愛情小法庭"
  COUPLES ||--|| COUPLE_PETS : "共同寵物"
  PROFILES ||--o{ SUBSCRIPTIONS : "訂閱"
  TRANSACTIONS ||--o| USER_VOUCHERS : "兌換願望產生票券"

  COUPLES {
    uuid id PK
    text invite_code
    bool is_pro "任一方訂閱 → 兩人共享"
    text base_currency "日常帳結算幣別"
    timestamptz ended_at "結束配對＝封存"
  }
  PROFILES {
    uuid id PK "＝ auth.users.id"
    uuid couple_id FK
    text timezone "推播、每日重置依各自時區"
    text app_version "版本回報，群發可排除新版"
  }
  ACCOUNTS {
    uuid id PK
    int debit_balance "活期"
    int credit_limit "另一半核發的額度"
    int credit_used
    int credit_score
  }
  TRANSACTIONS {
    uuid id PK
    text kind "earn／spend／transfer／bonus…"
    text status "pending／approved／rejected"
    int points
    text proof_path "照片佐證（30 天後清除）"
  }
  REAL_EXPENSES {
    uuid id PK
    uuid project_id FK "null ＝ 日常帳"
    numeric original_amount "原幣"
    numeric exchange_rate
    int amount "換算成帳本幣別"
    int partner_owe_amount
    bool is_settled
  }
  EXPENSE_PROJECTS {
    uuid id PK
    text base_currency "每個專案獨立幣別"
  }
  DIARY_ENTRIES {
    uuid id PK
    uuid author_id FK
    timestamptz shared_at "null ＝ 只有作者看得到"
    timestamptz reveal_at "VIP 指定時間公開"
  }
  LOVE_COURT_CASES {
    uuid id PK
    uuid winner_id
    text status
    uuid first_winner_id "上訴時保存一審"
    timestamptz verdict_accepted_at
  }
```

### 2.3 值得一提的設計

| 主題 | 設計 |
|---|---|
| 隱私由資料庫保證 | 心情日記的 RLS 是 `作者本人 or shared_at is not null`；另一半連列都讀不到，只能經 definer 函式取得「還有幾篇沒公開」的數字。每日一問的答案同理：自己答了才讀得到對方的答案（policy 內查同一張表會遞迴，改用 definer 函式 `_i_answered()` 判斷） |
| 多幣別記帳 | 每筆保存原幣金額與匯率，並換算成「帳本幣別」；`_expense_base(couple, project)` 決定帳本幣別，新增、結清、部分還款的觸發器都依它計算；帳目不能搬到幣別不同的帳本 |
| 狀態不擴張 | 法庭上訴不新增狀態：一審結果存到 `first_*` 欄位、案件退回原本的「等待宣判」，舊版 App 看得懂也不會壞 |
| 健康資料更嚴格一級 | 生理期紀錄的三張表對 App 完全不開放讀取、不進 Realtime，本人也只能走 RPC；「沒分享」與「沒在用」對另一半回傳相同的空值，看不出差別；只分享提醒時日期不離開伺服器；配對改變時觸發器自動停止分享；測試掃描推播文字，禁止出現敏感字眼 |
| 封存而非刪除 | 結束配對只清空兩人的 `couple_id` 並標記 `ended_at`；RLS 自然看不到，30 天內重新配對彼此即可還原，之後由排程連同 Storage 檔案一併清除 |
| 去重與冪等 | `UNIQUE(couple_id, achievement_key)`＋`on conflict do nothing` 防重複解鎖；推播提醒以去重表確保同一則只發一次；migration 皆可重複執行 |
| 固定卡兩種做法 | 盲盒的卡就是之後兌現的那張票，固定卡抽中後「補一張相同的」；每日刮刮樂抽中時已把內容複製進當天紀錄，固定卡直接「不下架＋3 天冷卻」。判斷依據是後續流程依賴原始列還是快照 |
| 成就擴充靠數據決定 | 擴充前先查正式資料：中位數只解 2 個、沒有人解完，因此選擇擴充目錄＋延伸成系列（20 → 44 個），而不是「解完才開新一季」；只算需要另一半參與或有每日上限的行為（票券要對方確認、塗鴉以不同日子計）；測試直接讀 migration 檔，確保 App 與伺服器目錄一致 |
| 不改伺服器的回饋修正 | 「扣分後看不到罰單」與「票券夾太多重複券」資料其實都在：罰單扣分交易沒存罰單 id，但扣分和 `resolved_at` 在同一個交易寫入，App 以「同一人、同分數、時間最接近」對回罰單；票券在資料庫仍逐張存放，畫面以來源＋標題＋說明＋留言分組成一疊，使用時最快到期優先。伺服器與舊版 App 完全不受影響 |
| 開發者小站投票 | 一人一票靠 `dev_votes` 主鍵 `(post_id, user_id)` 保證、只公開票數；提案改成「已上線」時 `pg_net` 呼叫既有推播 Edge Function 的 broadcast 模式（每批 100 人）通知投票者，`shipped_notified_at` 確保只推一次；新表不加進 Realtime（資料庫負載主要來自 Realtime 解讀 WAL），紅點用本機「上次打開時間」計算；不做留言區，避開 UGC 審查要求 |
| 橡皮擦與自訂顏色不改伺服器 | 橡皮擦是一種筆畫：有橡皮擦時先 `saveLayer`，筆跡畫在獨立圖層、橡皮擦用 `BlendMode.clear` 只挖空這層，紙色與合照不受影響；自訂底色存 `#RRGGBB`，沿用原本 16 字上限的 `paper` 欄位，舊版讀不懂就退回預設色；Swift 小工具與 App 用同一張色表和亮度公式，測試直接讀 Swift 原始碼比對 |
| 使用者回饋驅動的防呆 | 塗鴉「圖不見」追到三個原因（邊緣左滑返回、清空不確認、沒有草稿）：本機自動草稿（讀完舊草稿才開始寫，避免空白蓋掉）、`PopScope` 停用左滑並在返回時詢問、`Listener` 自己追蹤手指——只有第一指畫、雙指縮放、300ms 內的第二指取消誤畫；10 項回歸測試 |
| 贈送 VIP 走同一條計算 | 邀請獎勵不另設「贈送旗標」：`couples.promo_vip_until`（贈送到期）與 `promo_bank_days`（VIP 存摺）交給唯一的 `refresh_couple_pro()`，和訂閱一起算出原本的 `is_pro`／`pro_expires_at`，所以幾十個 `couple_has_vip` 檢查與舊版 App 都不用改。有付費時獎勵存進存摺、付費結束才換成贈送期；贈送期間開始付費則把剩下天數存回存摺。獎勵在 `profiles.couple_id` 觸發器看到「金庫兩人都在」才發，同時擋掉另一半的碼與重複領取；每小時排程補做沒收到 webhook 的到期 |
| 真錢買的虛擬幣 | 星願幣是消耗型商品，不綁 VIP 權益、不放付費牆方案組合；App 買完呼叫 `sync-subscription`、RevenueCat 也會打 webhook，兩條路都呼叫 `credit_star_purchase()`，以商店交易編號加 advisory lock 去重，誰先到都只入帳一次。餘額是 `star_ledger` 收支帳的結果（見面禮、儲值、首儲加送、退款、消費）；退款連首儲加送一起扣回，花掉了就讓餘額變負數。買到的主題與卡面只有自己能用（1.3.4 起），寫進 profile 前由 `set_my_app_theme()` 與觸發器 `profiles_card_theme_guard` 檢查「有權使用」，所以 App 冷啟動時可以先樂觀假設已擁有、避免閃一下預設主題。購買紀錄用 `star_*` 事件名，避免續訂漏斗把儲值當成訂閱。餘額不夠時由純函式 `packForShortfall()` 挑出最便宜又夠用的方案（1.3.8 起，首儲加送算進去），入帳後自動回到結帳，並記下是為了哪個商品儲值 |
| 共用改成個人，又不影響買過的人 | `couple_shop_items.shared` 預設 true，既有購買與舊版 App 的購買維持兩人共用，新版帶 `p_personal` 才是個人的；主鍵改 `id`，用兩個部分唯一索引分別限制。RLS 只讓人看到「共用的或自己買的」，舊版 App 直接讀表也不會誤判已擁有。`profiles.app_theme` 的 null（還沒選過，沿用以前共用的主題）與 `glacier`（選了預設）分開存 |
| 批次複製只推播一次 | 行事曆「也加到其他日期」由 `copy_couple_event` 在同一個交易複製最多 31 天，複製完才送一則推播（帶天數與最早日期）；新增時一起複製，先用 `p_notify => false` 建原本那筆，另一半不會收到兩則 |
| 同步主題關掉就還原 | 兩人同步的主題存在 `couples.synced_theme`，個人的 `profiles.app_theme` 全程不動，關掉時清成 null 就各自還原。提出後要另一半同意才生效；RLS 只在同步期間讓兩人看到彼此買的主題；結束配對與退款收回由觸發器收尾 |
| 重複行程只存規則 | 每週／每月／每年的行程只存第一次與 `repeat_rule`，App 依日期推算是第幾次，每次都從第一次的日期算起，1/31 → 2/28 → 3/31 不會跑掉；舊版 App 編輯時不帶新參數，伺服器會保留原規則 |
| 一隻變很多隻，不動舊資料 | 原本的寵物一對情侶一筆，等級、餵食、利息、排程與舊版 App 都依賴它；商城的寵物夥伴另放 `couple_extra_pets`（每種一隻、只走 RPC），原本那隻完全不變。`buy_shop_pet()` 先鎖情侶那一列再檢查與扣款，兩人同時按只會扣一次；收支明細記 `pet.<品種>`，儲值退款時整隻收回；App 讀到不認得的新品種會略過不畫 |
| 限定商品要連舊版一起擋 | 節日限定商品過了就絕版：開賣期間存在 `shop_limited`，不寫在 App 裡；三張「擁有清單」表各掛一個 `BEFORE INSERT` 觸發器，期間外直接丟自訂錯誤 LB037（hint 區分還沒開賣／已結束），所以不管新舊版 App、走哪個購買 RPC 都買不到，整筆交易回滾、星願幣不會扣。改日期只要新 migration，App 讀 `shop_limited_items()`，讀不到才用內建預設值（測試比對兩邊一致） |
| 合作資料放伺服器 | 送花的店名、LINE 帳號、三種花束的價格與折抵、情境花語都存在資料表，`flower_offer()` 依開關回傳：關閉時只說「還沒開放」、預告時給款式與價格但不給 LINE 帳號、開放時才給完整資料，所以預告、改價、開放都不用送審。實體商品不走 App 內購，也不能用虛擬幣買；App 只帶預填訊息到花店的 LINE 下單，伺服器只記點擊次數（每人每天上限 30 次），和花店的訂單紀錄對帳 |
| 退款不能白拿 | 儲值退款時 `refund_star_purchase()` 找出儲值之後用星願幣買的東西，逐筆收回（刪商品、清小家擺設、主題改回預設），以 `revoke:<消費 id>` 去重；開幕見面禮以登入身分（Apple／Google sub、小寫 email）的雜湊去重，刪帳號重註冊不能再領 |
| 禮包先發券、再選內容 | 商店通知只有商品 ID，不知道使用者要哪一套；所以入帳時在同一筆交易裡寫一張兌換券（`star_packs`，以商店交易編號唯一），之後由 `redeem_star_pack()` 鎖住金庫、檢查每一類剛好一件且還沒擁有才發放。斷線不會漏發，退款時照券上的紀錄收回 |
| 對自己保密的資料 | 秘密心願的認領紀錄另外一張表，兩張表都不開放直接讀取、不進 Realtime，只透過 `my_secret_wishes()`／`partner_secret_wishes()` 回傳；許願者那邊不回傳認領資訊，另一半那邊依提示等級遮掉說明與連結 |
| 公開內容只有一個出口 | 情侶星空由 `_sky_content()` 統一組出對外內容，不含暱稱、頭貼與真實編號，回滾測試會檢查輸出；兩人都在 `agreed` 才可見，收回立即消失。沒有自由輸入文字，祝福與星球名稱都是固定詞庫；檢舉、雙向封鎖、3 件自動隱藏都在伺服器 |
| 一格變三格，舊版照常畫 | 寵物裝扮從一件改成三個位置：新欄位 `outfit`（jsonb）是正本，舊欄位 `accessory` 只放舊版認得的 8 件；舊版的「不戴」只脫那 8 件，不會把新裝扮脫光；退款時由觸發器從每一隻寵物身上脫下 |
| 套裝折扣不影響退款 | `buy_avatar_set()` 鎖住情侶那一列、只算還沒有的幾件並打 8 折，再把折扣依比例分攤，每件各記一筆收支。退款時沿用單件的收回流程，不必另外處理「整套」 |
| 免費抽獎的公平與保底 | 抽獎券不存張數，由「兩人都互動的天數－已抽次數」算出，不會漏發或重複發；抽之前鎖住情侶那一列並排除已有的商品，最後一張保證是商品；亂數由外層傳入，測試可以驗證每一種結果。App 與 migration 的獎池、機率、價格由測試比對，畫面寫的機率就是實際機率。開放時間由伺服器日期決定，先上架、時間到自動開放 |
| 免費用但不算擁有 | VIP 專區的商品不寫進任何擁有的表，由 `_vip_zone_use()` 即時判斷（上架過＋現在是 VIP），所以到期不必排程收回；「能不能用」和「有沒有買過」分開檢查，VIP 仍可買下永久保留。到期後小家只是不顯示那幾件，擺設資料不動，續訂原樣回來 |
| 第二個付費級別 | VIP PRO 仍給原本的 `pro` 權益、另加 `vip_pro`，所以舊版 App 與既有的 VIP 檢查完全不用改。整間商城沿用「免費用但不算擁有」的即時判斷；只有寵物會真的住進小家，另外標記來源，到期收起、續訂帶著名字和裝扮回來。換方案的試算是純函式，Apple（先扣全額再退）與 Google（補差額或換成天數）各有測試 |
| 用資料修正任務設計 | 首週任務原本指定記帳與日記；上線前查 215 對首次訂閱的情侶，第一週兩件都完成的是 0 對，改成 10 選 3、一人用過就算。進度由資料庫從既有資料表推算，十個功能都不用加程式；發獎先用條件式更新搶到那一列，排程與開 App 同時觸發也只發一次 |
| 不用登入的網頁怎麼保護 | 默契挑戰的網頁只能呼叫一個 Edge Function（`quiz`，5 種動作），再由它以 `service_role` 呼叫資料庫；未登入能直接呼叫的資料庫函式沒有增加。答案要先送出鎖定才回傳，打開題目時不會附上；次數上限依來源計算，只存加鹽雜湊、不存 IP |
| 記點卡另開一張表 | 放進原本的集點卡，舊版 App 會把處罰畫成獎勵。獨立的 `penalty_cards` 舊版看不到，也就不會看錯；每一點存在同一列的 jsonb，改一次只推一列 Realtime |
| 活動投票先測速度 | 「最好笑的判決」每件作品自己累加出場與勝場次數，算名次不用掃投票表；出題只從出場最少的 20 件裡挑。回滾測試先塞 20,100 票再量：活動頁 0.49 ms、出題 1.09 ms、投票 0.79 ms |
| 投稿改成 App 內完成 | 原本要先發 Threads 文再貼連結，推播帶回約 13 人卻只有 1 件投稿。1.17.0 起挑一件宣判過的案子就能送出，連結改成選填；`event_submit()` 的新參數都有預設值，舊版 App 照常投稿 |
| 簽名後還能改期，但條件不能偷換 | 約會申請書核准後，兩人都能改時間、地點、支付方式與附加服務；約會內容、違約金與注意事項伺服器不收。每次更改記下前後的值，對方可一鍵改回；行事曆同步更新，手動寫的備註保留。新的值寫在舊版 App 本來就讀的欄位，舊版也看得到改後的時間 |
| 確認鍵不會被鍵盤蓋住 | 使用者回報定存送不出去：面板不能捲動，小螢幕或大字體時按鈕被擠到鍵盤後面。改用共用的 `SheetForm`（內容可捲動、確認鍵固定在鍵盤上方），五個面板一起換；測試用小螢幕與大字體實際畫，並掃描原始碼擋下舊寫法 |
| 一起完成的事，兩人都有獎勵 | 賓果連線獎勵原本只給最後蓋章的人，1.17.1 起兩人各拿全額。`complete_bingo_cell()` 先依 `user_id` 順序鎖住兩個帳戶再入帳，避免和其他轉帳互相卡住；參數不變、只多回傳 `partner_bonus`，舊版 App 照常使用 |
| 介紹其他 App 也不打擾人 | 1.17.2 在「我的」加一列其他 App，沒有紅點、彈窗和推播。`visibleMoreApps()` 依商店、語言和地區過濾，不會列出點了打不開的；找功能搜尋「記帳」時，LoveBank 自己的功能固定排前面。Google Play 把自家 App 的橫幅也算廣告，所以只做選單入口。1.17.3 改成照人生階段排的故事線：每列用 `CustomPainter` 畫自己那段正弦波，列高隨字體改變也接得平順 |
| 提醒有上限，十件只響一次 | 數據顯示戳一下後 24 小時內有七成會核准，1.18.0 起首頁就能戳。`approve_chores()` 依 id 順序鎖列，再逐筆沿用 `decide_transaction()`，入帳規則只有一份；交易內的設定值讓觸發器不逐筆推播，最後合併成一則。自動提醒 `run_pending_reminders()` 只找當地晚上 7 點的人，最多兩次，對方審過東西才重新計算 |
| 評分只在開心時刻請 | 用系統的評分視窗，時機集中在一個服務檔，測試會掃描原始碼，擋下其他地方呼叫；不放在按鈕上、不給獎勵、不先篩選，符合兩個商店的規定 |
| 收入不影響舊版的帳 | 收入與起始金額放在獨立的 `expense_incomes`／`expense_openings`，不混進 `real_expenses`；舊版 App 的分攤、結清與預算計算完全不變 |
| 免費看一部分由伺服器決定 | 情侶月報 `monthly_report()` 對免費情侶只回封面與最甜的一天，其餘欄位不送出；即時計算不存檔，生理期完全不列入 |
| 回函不再互相覆蓋 | 回饋只有一組回函欄位，再寫一封就蓋掉上一封。改由 `user_feedback` 的觸發器把每一封寫進 `feedback_replies`（RLS 只讓管理員讀、不進 Realtime），使用者端與舊版 App 完全不變 |
| 格式升級不弄壞舊版 | 捏人的新零件放在 `look.v2`，舊欄位同時存最接近的款式給舊版 App 畫；舊版只換衣服時，`save_avatar()` 會保留原本的 v2，不會把新臉洗掉 |
| 導覽可以回上一步 | 找不到目標的步驟會自動略過，所以不能只把編號減一：播放時記下播過的步驟與捲動位置，目標被清單回收時先捲回原位再框；換步驟的動畫中不接受點擊，避免連跳兩步 |
| 常用功能排序只存手機 | 順序只影響自己的畫面，存在本機並依帳號分開，不加資料表、不影響舊版；讀取完成前就改的設定不會被舊資料蓋掉 |
| App Store 活動連結相容舊版 | 新的深層連結舊版 App 不認得，只會開到首頁，所以活動能比新版 App 先送審 |
| 導覽漏播用測試擋住 | 1.4.0 忘了更新導覽標記，舊使用者看不到新功能；1.5.0 起導覽版本必須和更新公告一致，否則測試失敗、無法發版 |
| 不能作弊的投票 | 最佳情侶由伺服器出題、優先排出場最少的作品，沒選完的題目會重複回傳同一組，無法重抽或拉票；名次用平滑後的勝率 `(wins+1)/(shows+2)`。管理員截止前看不到名次，也沒有改票的函式，只能附原因排除違規與按公布 |
| 對外公開的統計 | 作品集網站以 anon key 呼叫 `public_stats()`：排程每小時把註冊總數寫進單列快取表（RLS 全擋），函式只回總數與更新時間，是唯一開給 anon 的 RPC |
| 索引與 Realtime | 只有 App 真的訂閱的表才加入 Realtime publication（<!--s:realtime-->48<!--/s--> 張），沒訂閱的表移出以降低 WAL 解讀成本 |

---

## 三、API 設計與安全機制

### 3.1 API 型態

| 類型 | 數量 | 用途 |
|---|---|---|
| PostgreSQL RPC（`SECURITY DEFINER`） | 320 個開放給已登入使用者 | 所有業務寫入：交易、審核、法庭、記帳、日記、寵物… |
| Realtime 訂閱 | 48 張表 | 讀取；伴侶的變動即時推送 |
| Edge Functions | <!--s:edge-->14<!--/s--> 個 | 推播（APNs／FCM）、RevenueCat Webhook、訂閱驗證、刪除帳號、塗鴉與待審核小工具、照片清理、訂閱日報、收款與營收監控、負載告警、意見回饋與取消原因轉 Discord |

**RPC 的固定寫法**：

```sql
create or replace function public.share_diary_entry(p_id uuid)
returns public.diary_entries language plpgsql security definer set search_path = public as $$
declare e public.diary_entries;
begin
  update public.diary_entries set shared_at = now()
   where id = p_id and couple_id = public.my_couple_id()   -- 只能動自己金庫的資料
     and author_id = auth.uid() and shared_at is null        -- 只有作者、且尚未公開
  returning * into e;
  if not found then raise exception '%', public._tr('這篇日記已經公開，或不是你寫的', 'Already shared, or not yours'); end if;
  perform public._push('diary_shared', jsonb_build_object('couple_id', e.couple_id, 'recipient_id', public.my_partner_id()));
  return e;
end $$;
revoke all on function public.share_diary_entry(uuid) from public, anon;
grant execute on function public.share_diary_entry(uuid) to authenticated;
```

- 開頭以 `require_couple()`／`require_partner()`／`my_couple_id()` 取得身分；`set search_path` 防止 search_path 劫持。
- **錯誤碼設計**：自訂 SQLSTATE `LB001`～`LB027`（避開 PostgreSQL 內建的 `P0004 assert_failure`），App 依代碼對應中英文；新加的限制訊息本身就是雙語，舊版 App 直接顯示也看得懂。
- **舊版相容**：新參數一律給預設值；改函式簽名時先 `drop` 再建立，避免多載讓舊版呼叫時「無法判斷要用哪一個」。

### 3.2 安全機制

| 威脅 | 防護 |
|---|---|
| 改 App 或直接打 API 改餘額 | 資料表只開 `select`；63 條 RLS policy；寫入全走 RPC 並在函式內驗證。回滾測試以 `set local role authenticated` 直接 `update` 資料表，確認會被擋下 |
| 自己指定勝負、自己開通 VIP、自己加星願幣 | 法庭勝負由伺服器隨機；VIP 與星願幣儲值只能由 RevenueCat Webhook 與「伺服器自行向 RevenueCat 查詢」寫入，App 傳來的資料一律不採信；沒買的主題與卡面寫不進 profile |
| 點數被刷 | 獎勵上限、每日次數、冷卻時間都在伺服器（例：賓果每天 3 格、連線獎勵上限 300、陪玩每天 3 次、成就由伺服器依真實數據判斷） |
| 併發造成重複扣款或死結 | 轉帳類操作以 `for update` 依固定順序鎖定雙方帳戶；「執行判決」重複點擊不會重複扣款 |
| 看到不該看的內容 | 時光膠囊內文存在 App 無權限的表，到時間才寫回；心情日記未公開前 RLS 擋住；推播內容去除私密欄位 |
| Webhook 與排程被冒用 | Webhook 驗證 Authorization；Edge Function 之間以存在資料庫的共享密鑰驗證；機密只存在 Supabase secrets，不進 Git（commit 前檢查暫存檔） |
| 退款後繼續使用 | 權益失效立即清本機 VIP 快取（監聽、回到前景重查、伺服器撤銷時同步三條路徑）；App Store 伺服器通知 V2 即時告知 RevenueCat |
| 個資 | 儲存於 Supabase（AWS 新加坡）；刪除帳號一併撤銷 Sign in with Apple 授權並刪除 Storage 檔案 |

---

## 四、測試、部署與維運

### 4.1 測試策略

| 層 | 做法 |
|---|---|
| **資料庫回滾測試** | 每個伺服器模組一份 SQL：在 `do $$ … $$` 內建立假的使用者與情侶、用 `set_config('request.jwt.claims', …)` 切換身分走完整流程，最後一定 `raise exception 'ALL_TESTS_PASSED'` 讓所有變更回滾——**直接在正式資料庫驗證、不留痕跡**。涵蓋權限（另一半讀不到未公開日記）、金流（轉帳、賠償、部分還款）、規則（每日上限、冷卻、上訴期）與舊版相容 |
| **Flutter 測試（983 項）** | 純函式（匯率換算、倒數、版本比較）、畫面測試（覆寫 provider 餵假資料）、回歸測試（修 bug 先寫會失敗的測試）。也有「掃描原始碼」的測試：所有底部面板都要 `useSafeArea`、每個付費牆入口都要標來源，漏寫就失敗並指出檔名行號 |
| **模擬器截圖檢查** | 預覽 harness 覆寫資料來源，在模擬器批次截圖中英文、免費／VIP 各版本，並掃描執行紀錄確認沒有例外或版面溢位 |
| **假商店** | 內購走真的 SDK，只把 Apple／Google 換成假的；推播模擬手機系統的回應。取消、斷線、重複扣款、退款、拒絕通知、伺服器失敗重試都有測試 |
| **雲端自動測試** | 每次推上 GitHub，GitHub Actions 自動跑 analyze、App 測試與 Edge Function 測試（假設定，不連正式資料庫） |
| **實機** | 付款視窗、真實推播、Sign in with Apple、桌面小工具以 TestFlight 確認 |

### 4.2 部署流程

```mermaid
flowchart LR
  M["寫 migration＋回滾測試"] --> T["正式資料庫跑回滾測試<br/>ALL_TESTS_PASSED"]
  T --> P["supabase db push"]
  P --> F["deno check → 部署 Edge Function<br/>→ 實際呼叫新事件確認回 200"]
  F --> R["寫更新公告、架構手冊、作品集"]
  R --> C["release.py 事前檢查<br/>工作區乾淨・migration 已上線<br/>審核中擋 iOS・版號不重複"]
  C --> V["算 build 號（商店已上傳最大值＋1）<br/>產生 iOS 新功能／Play 版本資訊"]
  V --> A["flutter analyze／test<br/>統計數字同步到手冊與作品集"]
  A --> I["build ipa／appbundle<br/>→ Fastlane 上傳送審／Play 正式版"]
  I --> G["commit＋tag vX.Y.Z+N＋push<br/>作品集 commit → GitHub Pages"]
```

- **一鍵發版**：`tool/release.py` 把上圖從「事前檢查」到「push」串成一個指令，任何一步失敗就停下；重跑不會重複升版號，iOS 已上傳、Android 失敗時可只重跑 Android。手冊版本表或作品集同步標記沒寫到這一版也會停下，避免文件落後。之後抽成所有 Flutter 專案共用的版本，專案差異寫在 `release.json`。

- **先上資料庫、再發 App**：伺服器向下相容，新舊 App 同時在線不出錯。
- **送審自動化**：Fastlane＋App Store Connect API——建立版本、掛 build、填中英文「新功能」、送審；審核中要換 build 時撤回、換上、重新送出。新的內購商品和 App 放進同一張送審單；有商品還沒核准又放不進去時，打包前就停下（曾經 App 先上架、訂閱還在審，使用者看得到卻買不了）。商店描述、促銷優惠、留客優惠（175 個地區價格）也都用 API 建立。
- **應用內更新**：版本更新提示以 iTunes Lookup 的「已上架版本」為準（審核中的 build 不會誤跳），可設最低版本強制更新；更新公告列出使用者錯過的每一個版本。

### 4.3 維運與監控

| 項目 | 做法 |
|---|---|
| 排程 | 16 個 `pg_cron` 任務：VIP 到期提醒、公開統計（作品集即時註冊人數）、信用卡結帳、寵物狀態、膠囊解鎖、定存到期、固定支出、節日／每日一問提醒、盲盒補卡、日記定時公開、照片清理、營運日報、負載檢查 |
| 營運日報 | 每天 23:59 統計新訂閱、續訂、取消、退款與預估實收，加上**到期續訂漏斗**（昨天到期的人續訂／關閉／扣款失敗／退款與續訂率、之後 7 天到期人數、App 取消原因問卷），送 Discord |
| 營收監控 | 每 6 小時用 RevenueCat 帳號層級唯讀金鑰加總所有 App 的計費週期營收（MTR），達 US$2,200 發 Discord 警戒，以「週期開始日」當主鍵確保每期只發一次、發送失敗自動重試 |
| 負載告警 | 每 5 分鐘檢查連線數、快取命中率、慢查詢，超過門檻告警、恢復時通知（30 分鐘冷卻） |
| 購買診斷 | 每一步寫入 `purchase_logs`（版本、裝置、商店地區、失敗時附 StoreKit 原生日誌、付費牆來源），用資料定位問題而不是猜 |
| 意見回饋 | App 內回饋即時轉 Discord；開發者管理台以 16 款範本回信到使用者的 App 信箱；🗳️ 開發者小站讓使用者投票決定下一個功能，上線時通知投票者 |
| 群發推播 | 依回報版本只發給舊版使用者、每批 100 台、先試算再發；APNs JWT 存在資料庫讓所有執行個體共用 |
| 數據分析 | 定期以 SQL 分析留存（依註冊群組）、購買漏斗、功能使用排行，決定下一步做什麼 |

---

## 五、開發難點與效能優化

### 5.1 效能優化

| 問題 | 分析 | 解法與結果 |
|---|---|---|
| **上線爆量後資料庫磁碟 I/O 用盡** | 查 `pg_stat_statements` 與 Realtime 統計：不是查詢慢，而是網路不穩時 Riverpod 預設的密集重試讓 Realtime 頻道反覆重建 | 自訂重試策略（3 秒起跳、指數退避＋抖動、最多 8 次）；首頁先顯示本機快取（stale-while-revalidate）；加上每 5 分鐘負載告警 |
| **資料庫時間約 90% 花在 Realtime 解讀 WAL** | 每一筆在 publication 內的寫入都有成本；寵物飢餓度每小時更新所有情侶，幾張 App 沒訂閱的表也在 publication 裡 | 沒訂閱的表移出 publication；寵物遞減改每 4 小時一次（總量不變，寫入量降為 1/4）；profile 只在時區或語言真的改變時才更新。App 端查詢都在 35ms 以內 |
| **桌面小工具圖片空白** | 1080px 塗鴉縮圖時用了 3 倍螢幕倍率，實際做出 1800×1800，超過 WidgetKit 圖片像素上限 | 改用 ImageIO 直接解碼成 500px、倍率 1 的縮圖；資料庫顯示 96 張塗鴉有 95 張帶圖，幾乎所有人都受惠 |
| **群發推播只送到一半** | 多個 Edge Function 執行個體各自簽 APNs JWT，Apple 回 `429 TooManyProviderTokenUpdates` | JWT 存在資料庫共用；群發回傳失敗的裝置以便補發，補發後全數送達 |
| **群發時查不到使用者語言** | `.in()` 帶太多 ID 讓網址過長 | 依 token 分批、每批 ≤ 100 |

### 5.2 開發難點

| 難點 | 解法 |
|---|---|
| **兩個人共用一本帳，怎麼防作弊** | 見第三章：表只讀、寫入走 RPC、勝負與 VIP 由伺服器決定；每個模組都有「以使用者身分直接改表必須失敗」的測試 |
| **舊版 App 永遠在線** | 新參數有預設值、不改舊欄位語意、改簽名先 drop；限制訊息本身是雙語；舊版的「解除綁定」在伺服器端導向新的封存流程，沒更新的人一樣受到保護 |
| **異地情侶的「今天」不一樣** | 每日重置、提醒、生日都依「使用者自己的時區」；收件人當地 23:00–07:00 推播改靜音 |
| **使用者回報「判決莫名其妙還不能上訴」** | 查案件時間軸：勝訴方宣判後 30 秒就執行，上訴只能在執行前提出。改成一審後 12 小時上訴期（伺服器擋下勝訴方，舊版也生效）、敗訴方可「接受判決」；判決理由用觸發器附加，觸發器名稱排在附帶處罰之前以控制順序 |
| **推播悄悄失效了 10 天** | 一段組訊息的程式在修改時被誤貼進「判斷收件人」的函式，多種事件回 500。重建後把「部署前 `deno check`、對每個事件實際呼叫一次」寫進流程 |
| **一次 migration 順序出錯** | 合併「migration＋回滾測試」時測試檔不存在，只剩 migration 被直接套用。立即把 migration 改成可重複執行、補跑回滾測試、正常推送；之後執行前一律先確認檔案內確實含有測試 |
| **使用者回報「續訂優惠一直跳掉」** | `purchase_logs` 顯示按下後 0.2 秒就記錄 `already_active`：購買前檢查看到「已是 VIP」就不開付款視窗（防重複扣款），但續訂優惠的對象本來就還在 VIP 期間。先寫會失敗的回歸測試，再讓續訂優惠略過這道檢查，當天發版送審 |
| **小工具的天數不能等 App 打開才更新** | App 只寫交往日期，Swift 每天 00:00 自己算第幾天；同一套規則有 Dart 與 Swift 兩份，Swift 邏輯抽出用 `swiftc` 跑和 Dart 相同的測試案例，版面用 `ImageRenderer` 渲染各尺寸與中英文檢查 |
| **固定卡補回時不能觸發「塞了新卡片」推播** | 盲盒固定卡抽中後要補一張回獎池，但新增卡片的觸發器會推播給另一半。補卡時先以系統卡（建立者為空）插入、再改回原建立者，推播觸發器只在「使用者新增」時通知；回滾測試直接檢查推播佇列沒有多出通知 |
| **年訂只佔 22%、月訂每月流失** | 對還會續訂的月訂閱者顯示「改成年訂閱，一年省 NT$130」；對關閉續訂的人在到期前 2～4 天、當地晚上 8 點推播「這個月你們一起做了什麼」＋續訂優惠；分享圖加上 App Store QR code 帶回新使用者 |
| **「最近一堆人取消自動續訂」** | 先查而不是猜：45 天內 61 人關閉續訂、53 人還在 VIP 期間，約一半在購買 3 天內就關（怕忘記被扣款）；挽留彈窗 25 人看了 81 次只成交 1 筆，舊版 App 按優惠還會被防呆擋下。對舊版群發更新提醒、到期推播依版本改文字；訂閱成功說明「續訂前會先通知」並用排程兌現（`vip_renewing`）；彈窗改成「取消時問一次原因＋到期前一次」，原因寫進購買日誌再分析；問卷多數填「怕忘記」，於是把通知承諾提前到付費牆的年訂方案卡（1.2.26） |
| **「付費牆開很多次卻很少人買」** | 營運分析把付費牆依來源拆開：首頁 14 天開 3,323 次只成交 30 筆、今日一問點主題 438 次只成交 3 筆——使用者還沒看到付費內容就被要求付錢。改成先預覽、主動才開（本週任務用自己的家務做預覽卡），今日一問讓免費版每週實際試換 1 次主題（伺服器 `question_theme_trials` 控額度、舊版 App 不受影響）；來源拆細、說明文字不變，才能比較改版前後。同時發現 RevenueCat 事件是上線一週後才開始記，續訂漏斗改用「事件＋App 購買紀錄＋訂閱表」三者聯集 |
| **「新增一筆記帳沒辦法按儲存」** | 按鈕其實有反應，但提示訊息顯示在彈出面板後面，看起來像壞掉。必填欄位的錯誤改標在欄位上，項目名稱改成選填；共用的 `showToast()` 在面板開著時改浮在畫面上方，其他頁面同樣的問題一起解決（1.16.0） |
| **程式碼看起來有鎖，正式資料庫卻沒有** | 從攻擊者的角度檢查權限，第一輪只讀 migration，沒發現問題；改用 `has_function_privilege` 查正式資料庫，找到 4 個內部判斷函式登入後就能呼叫。收回權限、記帳規則改用不收參數的 `my_couple_has_vip()`，並加進回滾測試（1.16.0） |
| **VIP 天燈 218 人看過付費牆，0 人購買** | 依付費牆來源比較，天燈、寵物、斷線保護幾乎沒有成交，共同點是一點就跳到價格。改成先畫出套用後的樣子（`showVipTeaser()`），想要再開付費牆，付費牆最上面放剛才點的那一項；每次預覽記一筆 `vip_teaser`，才能和改版前比較。另外查到 232 位訂閱者有 141 位在註冊當天就訂，但新使用者只有 32% 第一天看過付費牆，所以在兩人第一次一起完成一件事後介紹一次 VIP（1.15.0） |
| **塗鴉付費牆開了 499 次只成交 1 筆** | 用 `purchase_logs` 的來源與說明文字算各入口轉換率：「畫筆粗細」一項就開了 247 次，是探索時誤觸而不是想付費。改成「先試再買」——細／中粗細免費、VIP 工具先跳預覽小卡、VIP 房型先試住；說明文字維持不變，改版前後直接比較。順手查明 14 次購買錯誤全來自沙盒測試帳號，不需修改 |
| **使用者三次回報「申請單對方看不到」** | 前一次以為是對方版本太舊，重查資料庫才發現申請書根本沒寄出，停在預覽頁。按鈕改成「下一步：預覽」、預覽頁標明還沒寄出、離開時可存草稿；之後這類回報一律先查資料是否存在，再看版本 |
| **提醒排程讓資料庫出現 9 秒慢查詢** | 原本逐人重算節日，改成一次查出要通知的人、每分鐘最多送 500 則並去重；8 個日期新舊結果逐筆比對一致，每批降到 0.6 秒以內 |
| **部分 iPhone 粗體中文個別字字型不同** | 字元正確，是 Flutter 在 iOS 逐字挑後備字型；全域指定中文優先使用蘋方繁中 |
| **程式繪製的角色要能換裝** | 7 種寵物的頭都是自繪路徑，沒有現成座標；為每種寵物定義頭頂、眼睛、脖子的比例錨點，8 件裝扮依錨點對齊，排成 7 × 8 總覽圖逐一檢查 |
| **Threads 爆紅帶來 6,000 人** | 兩天內新增 6,000+ 使用者；用 SQL 比較這批人與原本使用者的配對率、一週留存與付費轉換，三項相當，確認不是一次性流量，再以模擬器截圖自動合成宣傳圖接續曝光 |

---

## 使用技術

Flutter · Dart · Riverpod · Kotlin · Swift（WidgetKit）· Supabase（PostgreSQL、RLS、Realtime、pg_cron、pg_net、Edge Functions / Deno）· RevenueCat · StoreKit 2 · Google Play Billing · APNs · Firebase Cloud Messaging · Sign in with Apple · App Store Connect API · Google Play Developer API · Python · Discord Webhook · GitHub Pages

※ LoveBank 為情侶互動娛樂工具，並非銀行或任何金融機構。App 內的寵愛幣、金融卡、信用卡與額度皆為虛擬點數，不具任何現金價值。
