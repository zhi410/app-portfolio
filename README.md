# App 作品集

個人獨立開發的 Flutter App。每個作品都從需求訪談、法規或規則查證、設計、開發、測試一路做到上架與上線後的監控。

本 repo 是作品集展示用，**不包含原始碼**。

---

## 暖薪 Warmwage

> 你的薪水，真的算對了嗎？——依台灣《勞動基準法》幫勞工試算實領薪資、加班費與請假扣款。

| | |
|---|---|
| ![暖薪](warmwage/screenshots/01_dashboard.jpg) | **類型**：薪資試算工具（iOS／Android／網頁）・**已上架 App Store**<br><br>**重點**：月薪、時薪、按件計酬與公務人員四種計薪制度；即時計數器與鎖定畫面小工具；自訂計薪週期與公司加班費率；跨日班引擎；勞健保、二代健保、所得稅依官方費率；資料只加密存在使用者手機<br><br>**技術**：Flutter · 純 Dart 計算核心 · WidgetKit · AES-256-GCM 加密備份 · RevenueCat · Supabase 營運監控 · GitHub Actions<br><br>**測試**：1,330 項以上單元與畫面測試、golden test 逐像素比對<br><br>📲 [App Store 下載](https://apps.apple.com/tw/app/id6833072790)　👉 [看完整介紹](warmwage/README.md) |

---

## LoveBank 情侶專屬虛擬網銀

> 做家務賺寵愛幣、刷情侶信用卡兌換願望——把伴侶之間的分工與約定，做成一間只屬於兩個人的虛擬銀行。

| | |
|---|---|
| ![LoveBank](lovebank/screenshots/69_home_dashboard.jpg) | **類型**：雙人即時同步的情侶互動 App（iOS＋Android，中英雙語）・**已上架 App Store**<br><br>**重點**：上線後因 Threads 分享兩天新增 6,000 多位使用者；情侶雙卡與信用評分、💌 心情日記（準備好再給對方看）、💬 每日情侶一問（400 題）、🎁 年度回顧故事卡、🐷 小豬撲滿、👒 寵物換裝與陪玩、🏆 成就獎盃牆、💎 留客優惠與退款即時鎖定（VIP 黑金傳說級）、🎄 節日限定任務（點數雙倍、全破解鎖小家節日家具）、雙人共享行事曆、和寵物一起佈置的溫馨小家、約會申請書（蠟封拆信＋手寫簽名蓋章）、每週任務表、伴侶發券、愛情足跡、塗鴉便利貼小工具、結束配對（回憶保留 30 天、可復合、匯出回憶）、開發者回信信箱與回饋管理台、愛情小法庭（可自訂處罰、可上訴二審）、約會賓果（九宮格照片分享）、定存生利息、心情天氣 2x 照顧加倍、時光膠囊、異地時差、多國幣別、旅行記帳專案與部分還款、桌面小工具<br><br>**技術**：Flutter · Riverpod · Supabase（RLS、Realtime、pg_cron、Edge Functions）· APNs／FCM · RevenueCat · WidgetKit<br><br>**測試**：資料庫回滾測試（不留痕跡地驗證權限與金流）、模擬器中英文截圖檢查、上線後 Discord 營運監控（訂閱通知、每日日報、負載告警、使用者回饋）<br><br>👉 [看完整介紹](lovebank/README.md)　📱 [App Store](https://apps.apple.com/tw/app/id6835877857) |

---

## ClearPath 輕帳

> 看清歸零的那一天——把信用卡、信貸、分期與朋友間的借款放在一起，算出無債日期與總利息。

| | |
|---|---|
| ![ClearPath 輕帳](clearpath/screenshots/01_payoff_date.jpg) | **類型**：債務與還款管理工具（iPhone／iPad）・**已上架 App Store**<br><br>**重點**：雪崩法、雪球法與自訂排序的還款計畫；「每月多還」滑桿即時試算提早幾個月上岸；誠實階梯式還款圖；一句話離線記帳（借入、借出、分期、多幣別）；表單記帳、每月收支摘要與預算，Pro 版有收支統計、分類預算、固定收支與「結餘拿去還債」試算；結清紀念卡；資料只存在使用者手機<br><br>**技術**：Flutter · Riverpod · Drift（SQLite）· 整數「分」與基點計算 · fl_chart · RevenueCat · Supabase 營運監控與每日日報 · App Store Connect API 上架腳本<br><br>**測試**：102 項單元與畫面測試，涵蓋還款引擎不變量、記帳語意解析、帳本統計、固定收支排程、資料庫升級遷移與 CSV 公式注入<br><br>📲 [App Store 下載](https://apps.apple.com/tw/app/id6839629868)　👉 [看完整介紹](clearpath/README.md) |

---

## FamilyBank 家庭虛擬銀行

> 做家務、存點數、換獎勵——小孩完成家務賺點數，爸媽一鍵審核，點數再換成全家約好的獎勵。

| | |
|---|---|
| ![FamilyBank](familybank/screenshots/01_store_chores.jpg) | **類型**：多家長＋多小孩即時同步的親子家務 App（iOS＋Android，中英雙語）・**App Store 審核中**<br><br>**重點**：小孩不用註冊（匿名登入＋6 位數一次性綁定碼，一位小孩可綁多台裝置）、家務審核中心與一鍵全部核准、兌換先保留點數（退回自動退還與補庫存）、限量獎勵與存錢目標、存錢筒定存生利息、18 個伺服器判定的成就徽章、每週目標自動發獎勵、一人訂閱全家共享<br><br>**技術**：Flutter · Riverpod 3 · Supabase（RLS、SECURITY DEFINER RPC、deferred trigger、Realtime、pg_cron、pg_net、Edge Functions）· APNs／FCM · RevenueCat · App Store Connect API · Playwright<br><br>**測試**：72 項 Flutter 測試、3 組資料庫回滾測試（PGlite 本機＋雲端，皆經突變測試驗證）、雲端端到端冒煙測試、自動示範錄製 App 預覽影片<br><br>👉 [看完整介紹](familybank/README.md) |

---

## 四個作品的對照

| | 暖薪 | LoveBank | ClearPath 輕帳 | FamilyBank |
|---|---|---|---|---|
| 資料存放 | 只在使用者手機（後端只接收匿名訂閱事件做營運監控） | Supabase 雲端，兩人即時同步 | 只在使用者手機（Drift／SQLite；後端只接收匿名訂閱事件） | Supabase 雲端，全家多裝置即時同步 |
| 最大挑戰 | 法規正確性、絕不遺失或覆蓋使用者資料 | 雙人權限與防作弊、點數經濟、時區與即時推播 | 金額精度（整數計算）、還款模擬的邊界情況、記帳與還債不重複計算 | 家長／小孩角色權限、沒有帳號的小孩裝置、伺服器判定徽章 |
| 內購 | RevenueCat（匿名、免註冊） | RevenueCat（一人訂閱、兩人共享，伺服器驗證） | RevenueCat（匿名、免註冊，只有自動續期訂閱） | RevenueCat（一位家長訂閱、全家共享，小孩看不到付費） |
| 測試重心 | 計算特性測試、golden test | 資料庫交易回滾測試、權限測試 | 還款引擎不變量、帳本統計、資料庫升級遷移 | PGlite 本機回滾測試＋突變測試、雲端冒煙測試 |

---

## 聯絡

歡迎透過 Instagram [@warmwage.app](https://www.instagram.com/warmwage.app/) 與我聯絡。
