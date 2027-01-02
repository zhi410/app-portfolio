[← 回作品集](../README.md)

# CoupleBudget 雙人預算

> 今天還能花多少？——情侶共用一個月預算，App 每天算出兩人今天還能花的錢，月底一鍵拆帳。

本頁是作品集展示用，**不包含原始碼**。

| 平台 | 連結 |
|---|---|
| App Store | [https://apps.apple.com/tw/app/id6843980100](https://apps.apple.com/tw/app/id6843980100)（iPhone）；2026 年 12 月上架，目前版本 <!--v:version-couplebudget-->1.2.0<!--/v--> |
| Google Play | 封閉測試中（正式上架前需 12 位測試人員連續測試 14 天） |
| 隱私權政策 | https://zhi410.github.io/couplebudget-legal/privacy.html |
| 服務條款 | https://zhi410.github.io/couplebudget-legal/terms.html |

<!-- couplebudget-synced: 1.2.1 -->

| | | |
|---|---|---|
| ![今天還能花多少](screenshots/01_store_home.jpg) | ![月底一鍵拆帳](screenshots/02_store_settlement.jpg) | ![刷完卡自動記帳](screenshots/03_store_automation.jpg) |

**完整功能與截圖**：[FEATURES.md](FEATURES.md)

**目錄**：[一、專案背景與系統架構](#一專案背景與系統架構) ・ [二、資料庫設計](#二資料庫設計) ・ [三、API 設計與安全機制](#三api-設計與安全機制) ・ [四、測試、部署與維運](#四測試部署與維運) ・ [五、開發難點與效能優化](#五開發難點與效能優化)

---

## 一、專案背景與系統架構

### 1.1 要解決的問題

情侶一起生活，最常卡住的不是「花了多少」，而是「今天還能花多少」：月初花太兇、月底才發現超支；誰先付了晚餐、誰幫誰代墊，到月底已經算不清楚；各自的私人花費也不想攤在對方面前。

CoupleBudget 讓兩人共用一個「空間」，設定月預算與固定支出（房租、訂閱），App 每天算出**今天還能花多少**。昨天省下或超支的錢，會自動平均分到這個月剩下的每一天。

- **三種花費歸屬**：共同公費（扣每日額度、依比例拆帳，單筆可改平分或自訂負擔金額）、幫對方代墊（月底對方全額還）、私房錢（另一半完全看不到）
- **自動記帳**：iPhone「捷徑」在行動支付付款後自動記一筆；掃描電子發票左右兩個 QR Code 自動入帳
- **每日 Check-in**：晚上 21:00 提醒兩人確認今天的花費，兩人都確認就連勝 +1
- **繁中／英文雙語**，iOS 與 Android 同一套程式碼

本作品沿用我在 [LoveBank](../lovebank/README.md) 建立的架構規範（讀走 Realtime、寫走 RPC、RLS、推播與營運監控），**資料模型與所有功能都重新設計**：從「情侶點數」變成「真實金額的預算與拆帳」。

### 1.2 系統架構

```mermaid
flowchart LR
  subgraph Phone["iPhone／Android"]
    APP["Flutter App<br/>Riverpod 3"]
    INTENT["App Intent<br/>捷徑自動記帳"]
    Q[("App Group 本機佇列")]
    W["WidgetKit／Glance<br/>今日剩餘小工具"]
  end
  subgraph SB["Supabase"]
    DB[("PostgreSQL＋RLS<br/>資料表只開 select")]
    RPC["SECURITY DEFINER RPC<br/>所有寫入・每日額度計算"]
    EF["Edge Functions<br/>推播・Webhook・發票去重合併"]
    CRON["pg_cron<br/>每日結算・Check-in 提醒"]
  end
  APP -- "Realtime stream（讀）" --> DB
  APP -- "RPC（寫）" --> RPC --> DB
  INTENT --> Q -- "裝置 token＋冪等 client_ref" --> RPC
  APP --> W
  DB -- "觸發器＋pg_net" --> EF --> PUSH["APNs／FCM"]
  CRON --> DB
  RC["RevenueCat"] -- Webhook --> EF --> DC["Discord"]
```

### 1.3 前端架構（Flutter ＋ Riverpod）
- Feature-first 目錄：`budget_engine`、`transaction`、`automation`、`settlement`、`subscription`、`widgets_sync` 各自獨立；Riverpod 3 codegen＋Freezed 模型
- **每日額度公式是純函式**（`budget_math.dart`），與畫面、資料來源完全分開；伺服器端 `compute_daily_budget` 用同一套公式，推播、小工具與 App 顯示的數字一致
- 首頁「今日動態」以 Realtime stream 訂閱，另一半記一筆，自己的畫面 1 秒內更新
- 3 秒記帳：Bottom Sheet＋算式鍵盤（可以直接打 `120+85`），分類與歸屬一次選完

---

## 二、資料庫設計

```mermaid
erDiagram
  spaces ||--o{ space_members : "兩位成員"
  spaces ||--o{ transactions : "有"
  spaces ||--o{ recurring_and_goals : "固定支出／存錢目標"
  spaces ||--o{ daily_checkins : "每日結算"
  users ||--o| wallets : "我的錢包（只有本人看得到）"
  users ||--o{ incomes : "收入（只有本人看得到）"
  spaces {
    uuid id
    int monthly_budget
    text timezone "預設 Asia/Taipei"
    bool is_premium
  }
  space_members {
    uuid user_id
    numeric share_ratio "公費分攤比例"
  }
  transactions {
    int amount "整數新台幣，退款為負"
    enum split_type "shared / advance / private"
    uuid payer_id
    date local_date "依空間時區切日"
  }
```

- **金額一律整數**（新台幣元），除法用 `floor`，每月最後一天把餘數全部給當天，整個月加總剛好等於可支配預算
- **用空間時區切日，不用裝置時區**：`transactions.local_date` 由觸發器依 `spaces.timezone` 寫入，兩人人在不同時區、手機時間錯誤，都不會讓「今天」錯位
- **退款就是負數的公費**：淨支出＝支出－退款，額度自動加回
- <!--v:tables-couplebudget-->13<!--/v--> 張表、<!--v:migrations-couplebudget-->10<!--/v--> 個 migration；新功能一律新 migration、新參數都有預設值

---

## 三、API 設計與安全機制

- **讀寫分離**：資料表對使用者只開 `select`；所有寫入走 `SECURITY DEFINER` RPC，開頭 `require_space()` 驗證成員身分，`revoke` 掉 `public`／`anon` 的執行權
- **私房錢用 RLS 隔離，不是用畫面隱藏**：`transactions` 的 select policy 是 `split_type <> 'private' or payer_id = auth.uid()`，另一半連 API 都查不到；Realtime 套用同一條 policy，推播、小工具、拆帳與月度洞察也全部排除對方的私房錢
- **捷徑自動記帳不需要登入**：App 發給每台裝置一組可撤銷的記帳 token；捷徑在背景用 anon key＋token 呼叫 `auto_log_expense`，伺服器只接受這組 token 對應的成員與空間
- **錢包與收入只有本人看得到**：`wallets`、`incomes` 的 policy 是 `user_id = auth.uid()`，連同一空間的另一半都讀不到；餘額要扣掉「自己付出去的所有花費」，但手機只載入最近 600 筆交易，所以這個總額由 RPC `my_wallet_spent` 在伺服器加總，交易一有變動就重查
- **冪等**：每一筆自動記帳都帶 `client_ref`，網路斷掉重送也不會重複扣款。手動記帳與收入（1.2.1 起）也一樣：伺服器已存好、但回應斷線時，使用者再按一次會帶同一個編號，伺服器回傳原本那筆；內容改過就換新編號，避免拿回舊資料
- **錯誤碼**：自訂 `CB001`～`CB005`（未加入空間、金額無效、非成員、VIP 限定、重複發票），App 對應中英文訊息

### 3.1 App 內購買（RevenueCat）
- **一人付費、兩人開通**：Webhook 呼叫 `apply_space_premium` 更新付費者所在空間的 `is_premium`；付費者到期時，若另一半也有有效訂閱就自動轉給他
- **通知亂序不影響 VIP**：Webhook 失敗會重送，舊的到期通知可能比新的續訂晚到。伺服器收到通知後先向 RevenueCat 查現在的狀態再寫入；查不到時，比已處理事件還舊的通知只記錄、不改狀態
- 付費功能以伺服器的 `spaces.is_premium` 為準；購買前先檢查是否已是 VIP，避免重複付款

---

## 四、測試、部署與維運

### 4.1 測試

- **Flutter**：<!--v:tests-app-couplebudget-->84<!--/v--> 項——每日額度公式（只有公費扣額度、省下與超支平均攤到剩餘天數、最後一天拿餘數、跨月與跨年重算、閏年 2 月、赤字保護、自訂預算起始日的週期與跨期）、月底拆帳（50/50 與 60/40 比例、代墊與公費淨額化、退款、奇數金額兩邊加總仍等於總額、單筆平分／自訂負擔、固定支出由誰付與各自負擔、沒有自訂時與舊算法結果完全相同）、電子發票 QR 解析（左右 QR 順序顛倒也能合併、重複掃描不重複加）、錢包餘額（起始日前的收入不算、退款加回）、兩人分開看分類（比例與自訂分攤、代墊歸屬、退款扣回）、意見回饋信件內容與必填檢查、算式鍵盤、捷徑關鍵字分類、VIP 權益判斷；邀請碼輸入（英數鍵盤、只收 0-9 A-F）、使用教學能一路走完；原始碼掃描測試確保付費頁與畫面不再宣傳已移除的載具同步、每個全高 Bottom Sheet 都有 `useSafeArea`、「記一筆」不再蓋住分頁
- **Edge Functions**：<!--v:tests-server-couplebudget-->41<!--/v--> 項 Deno 測試——推播文案（私房錢絕不推播）、電子發票與行動支付紀錄的合併判斷（只合併自動記帳、兩張同額發票不會併到同一筆）、RevenueCat 事件（續訂、到期、帳號轉移、別名去重）、Discord 卡片格式與「只通知正式訂閱」
- **資料庫回滾測試**：建立兩位假使用者、切換身分，驗證另一半讀不到私房錢與錢包收入、直接改表會被擋、刪除帳號會清乾淨，最後拋例外讓一切回滾

### 4.2 上架自動化
- **一條龍腳本**：App Store Connect API 註冊 Bundle ID 與能力、App Group、訂閱群組與月／年訂閱（台灣定價自動換算全區）；Google Play Developer API 建立訂閱與基本方案；RevenueCat v2 API 建立 App、商品、權益、offering 與 Webhook。每一步都可重複執行，已存在就略過
- **Playwright**：沒有 API 的網頁步驟（Play 商店資料與各項聲明、App 隱私權問卷、第一個訂閱與版本一起送審）用可視瀏覽器操作，登入與兩步驟驗證由我本人輸入
- **宣傳截圖**：模擬器以 `--dart-define` 指定分頁、語言與付費頁拍原始畫面，再用 Python（Pillow）合成品牌漸層、重點字標題與手機外框
- **審查用示範資料**：在正式環境建立一對示範情侶與一週的真實感帳目，商店截圖與審查人員看到的都是同一組資料；截圖模式以 `--dart-define` 指定分頁與語言，只在非 release 版生效

### 4.3 營運監控（Discord）
- 和 LoveBank 同一套卡片格式：訂閱事件即時通知（事件、方案、金額、平台、環境、地區、原因）
- 每晚台灣時間 23:59 營運日報：今日實收（扣稅與商店手續費估算）、新訂閱、續訂／取消／退款、到期續訂率、有效訂閱與 MRR；版面直接沿用 LoveBank 的日報模組，只換名稱與品牌色

---

## 五、開發難點與效能優化

- **「今天還能花多少」要算得公平。** 不存「每日額度」，而是每次都用「（可支配預算－到昨天為止的共同淨支出）÷ 本月剩餘天數」重新計算：昨天省下的錢自然平均分到剩下的日子，超支也一樣，不需要另外記滾動金額。額度歸零時進入「赤字保護模式」，首頁轉紅並顯示本月超支總額，而不是顯示負數讓人放棄。
- **同一筆消費被記兩次。** 行動支付付款時捷徑記了一筆，晚上掃描電子發票又進來一筆。發票入帳時先找同一天、同金額、還沒對應發票的行動支付紀錄，有的話把品項併進備註，不新增；判斷邏輯獨立成純函式並寫測試。
- **電子發票 QR Code 的品項分在兩個 QR。** 左 QR 前 77 碼是固定欄位（字軌、民國日期、16 進位金額），品項可能接在左 QR 後面，也可能在以 `**` 開頭的右 QR；中文編碼還分 Big5／UTF-8／Base64。掃描頁兩個都讀到才算完整，先掃哪一個都可以。
- **捷徑在背景執行，網路不一定在。** App Intent 先把消費寫進 App Group 的本機佇列（帶 `client_ref`），送出成功才移出佇列，同時更新小工具的剩餘額度、跳出可以直接改歸屬的通知；沒送出的下次記帳或打開 App 時補送。
- **上傳成功，App Store Connect 卻看不到 build。** 用 `altool --build-status` 查出 Apple 處理時退件：App Intent 的說明文字不能出現「Apple」（ITMS-90626）。改寫文字後重新上傳，確認 build 處理完成（VALID）才送審。
- **做不到的功能就拿掉。** 原本規劃「綁定手機條碼載具，每 6 小時自動同步發票」，程式與排程都完成了，但確認財政部電子發票 API 只開放有統一編號的營業人申請，個人開發者拿不到金鑰。與其讓付費頁宣傳一個不會動的功能，就把它移除：App、付費頁、商店說明、訂閱說明與隱私權政策一起更新，資料庫清掉已存的載具與驗證碼，並保留舊版 App 呼叫的函式讓它不會出錯；保留不需要財政部 API 的「掃描發票 QR Code」。
- **薪水不是 1 號發的。** 使用者回報想從領薪日開始算。在空間加上「預算起始日」（1～28 號，避開 2 月沒有 29～31 日），App 的純函式 `budgetPeriod()` 與資料庫的 `_budget_period()` 用同一套規則，再用同一組數字分別寫 Dart 單元測試和資料庫回滾測試，確保手機和伺服器每晚結算算出一樣的額度。寫回滾測試時還抓到舊的設定函式用 `greatest(null, 0)`，只改其他欄位時會把月預算清成 0，一起修掉。
- **房租照自己的比例、電費平分。** 使用者回報全空間只有一個分攤比例不夠用。在交易與固定支出各加一個 `payer_share`（付款人自己負擔多少，空值＝照預設比例），拆帳時依比例的部分仍在總額上四捨五入，自訂的逐筆照金額算，所以舊資料的結果一分不差。舊版 App 會用舊參數呼叫同一個 RPC，所以新參數都給預設值，並用 `p_set_split` 旗標區分「沒帶」與「改成不拆帳」，避免舊版一存檔就把新設定清掉；改成代墊或私房錢時由觸發器自動清除分攤。
- **使用者回饋：收入、錢包、兩人各花多少。** 整理約 12 則記帳相關回饋後，補上功能表沒有的兩項。收入與錢包不放進 `transactions`（那張表的每一筆都會影響每日額度與拆帳），而是另開兩張只有本人讀得到的表；兩人分開看分類時算的是「誰負擔多少」而不是「誰付錢」：公費照單筆分攤或比例拆、代墊算在被代墊的人身上，和月底拆帳用同一套規則，所以兩人加總剛好等於畫面上的金額。看對方時因為讀不到對方的私房錢，畫面直接寫明「不含私房錢」。
- **回報問題要附截圖，但不想架郵件伺服器。** 用系統的寄信畫面（iOS `MFMailComposeViewController`、Android Intent）帶入收件人、App 版本、手機型號、系統版本與截圖／錄影，使用者自己的信箱寄出，伺服器不經手；iPhone 沒設定「郵件」帳號時會退回 `mailto:`（帶不了附件），先提醒使用者手動加入。
- **第一個訂閱不能用 API 送審。** 第一次上架的訂閱必須和 App 版本同一份提交（API 回 `FIRST_SUBSCRIPTION_MUST_BE_SUBMITTED_ON_VERSION`），改用網頁把兩個訂閱與訂閱群組加進同一份草稿再送出。

---

## 使用技術

Flutter · Dart · Riverpod 3 · Freezed · GoRouter · Supabase（PostgreSQL、RLS、Realtime、pg_cron、pg_net、Edge Functions／Deno）· App Intents · WidgetKit · Jetpack Glance · APNs · Firebase Cloud Messaging · RevenueCat · Sign in with Apple · mobile_scanner · App Store Connect API · Google Play Developer API · Playwright · Python
