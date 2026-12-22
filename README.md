# 影窗 ScreenWeekly

每週更新全球評分最高的電影、劇集和音樂劇各十部，繁中、简中、英文和中英對照。可以安裝成 App。用任何 Google 帳號登入後，收藏和評價會同步到帳號。評價可以選公開（顯示名字）、匿名（別人看不到是誰寫的）或私人（只有自己看得到）。

網址：https://suetwaismile-dev.github.io/screen-weekly/

## 檔案

- `index.html`：網站本體，本週榜單資料也在裡面。
- `firebase-config.js`：登入用的設定，要從 Firebase 複製貼上（見下面第 6 步）。
- `tmdb-config.js`：搜尋電影和劇集用的 TMDB 金鑰（v3 API Key），由站主自己在 GitHub 上貼入。留空或 TMDB 連不上時，電影和劇集只會從 Wikidata 找（音樂劇一律用 Wikidata，不用金鑰）。兩邊找到同一部作品時，靠 Wikidata 上的 TMDB 編號合併成一筆。
- `zh-chars.js`：搜尋用的簡體／繁體單字對照表（取自 OpenCC，Apache License 2.0），用簡體、繁體或英文搜尋都會得到同樣的結果；選「简中」時也用它把頁面逐字轉成簡體。不用改。
- `cloud.js`：Google 登入、同步收藏和共享評價。
- `firestore.rules`：資料庫的權限規則：登入的人能看公開和匿名評價，私人評價只有作者看得到；每個人只能改自己的收藏和評價，站主可以刪除任何評價。匿名評價存在 `anon` 集合裡，裡面沒有作者的帳號、名字或電子郵件，作者和評價的對應只存在作者自己才讀得到的 `users/<uid>/anon`；站主在 Firebase 主控台仍然看得到是誰寫的。
- `manifest.webmanifest`、`sw.js`、`icons/`：讓網站可以安裝成 App、離線也能打開。

## 開啟 Google 登入（Firebase，免費，不用綁卡）

1. 用你的 Google 帳號打開 Firebase 主控台 console.firebase.google.com，點「建立專案」，名稱填 `screen-weekly`。Google Analytics 可以關掉。
2. 左邊選「Build → Authentication」，點「開始使用」，在「Sign-in method」裡開啟 **Google**，選一個支援電子郵件，儲存。
3. 同一頁的「Settings → 授權網域（Authorized domains）」，新增 `suetwaismile-dev.github.io`。
4. 左邊選「Build → Firestore Database」，點「建立資料庫」，選「正式版模式（production mode）」，位置可選 `asia-east1`（台灣）。
5. 在 Firestore 的「規則（Rules）」分頁，把這個倉庫裡 `firestore.rules` 的全部內容貼上，按「發布」。
6. （選做，建議）讓自己成為站主、可以刪除別人的評價：在 Firestore 的「資料（Data）」分頁新增集合 `config` → 文件 ID 填 `admins` → 欄位名稱 `emails`、類型選 **array**，加入你自己的 Google 電子郵件。不做這步，網站照樣能用，只是你只能刪自己的評價。
7. 點左上齒輪「專案設定」→「一般」→ 下面「你的應用程式」點 `</>`（網頁）圖示，暱稱填 `screen-weekly`，註冊後會看到一段 `firebaseConfig`。
8. 回到 GitHub，打開這個倉庫的 `firebase-config.js`，點鉛筆圖示編輯，把 `window.FIREBASE_CONFIG = null;` 的 `null` 換成那一段 `{ ... }`，按「Commit changes」。

這段設定不是密碼，任何訪客的瀏覽器都看得到；保護資料的是第 5 步的規則。

## 注意

- 任何有 Google 帳號、拿到網址的人都能登入並留下評價，評價旁會顯示他的 Google 名字。
- Google 和 Firebase 在中國大陸被封鎖，在大陸要開 VPN 才能登入和看朋友的評價。沒登入時，收藏和評價存在各自的瀏覽器裡。
- 免費額度（Spark 方案）：每天 5 萬次讀取、2 萬次寫入、1 GB 儲存，小圈子用綽綽有餘。
- 海報圖片連結到 Metacritic 和 Broadway Scorecard 頁面上的官方海報，版權歸各片方和劇方所有。

## 每週更新 / Weekly update

每週六更新一次榜單。只改 `index.html` 裡的資料和週次文字；**不要動** `firebase-config.js`、`tmdb-config.js`、`firestore.rules`、`cloud.js`、`manifest.webmanifest`、`icons/`。

### 排名方法（每週照做）

- **電影：** 過去 6 個月在北美上映的新片（含紀錄片），按 Metacritic 的 Metascore 由高到低；至少 15 篇影評才入選；同分時影評多的排前。
- **劇集：** 過去 6 個月內首播的新劇或新一季，按 Metascore；至少 8 篇劇評；同分時劇評多的排前。
- **音樂劇：** 過去 12 個月在百老匯或倫敦西區（含國家劇院）開演的製作，按 Broadway Scorecard 的 CriticScore；同一部戲多個製作只取最高分；已閉幕的保留並註明。
- **中國音樂劇：** 過去 12 個月在中國首演的新製作，按首演日期由新到舊，不排分數；上海的排期每週從掃劇上海頁更新（見下方第 7、8 點）。
- 分數、評論數、日期都要從來源頁面實際讀到，寫明讀取日期；讀不到就照實寫，不要猜。
- 影評要點用自己的話概括，不要引用原文。中文一律用**繁體**。沒有通行中文譯名的標「（暫譯）」。

### 資料在哪裡（都在 `index.html` 的主程式 `<script>` 裡）

1. **`const D={movies:{lead,items:[…]},tv:{…},musicals:{…}}`**：每類 10 部，按名次排列。每部的欄位：
   - `t` 原文片名（也是收藏和評價的識別碼，見下方）
   - `z` 中文片名、`m` 中文資訊行（年份、國家、類型、導演、片長或劇院、開演日期）
   - `s` 分數陣列，例如 `[['97','Metascore · 53 篇影評'],['8.1','Metacritic 用戶分']]`。格式要照抄：標籤開頭用 `Metascore`、`Metacritic 用戶分`、`CriticScore` 或 `用戶分人數不足`（分數寫 `—`），評論數放在「 · 」後面並寫成「N 篇影評」（劇集和音樂劇寫「N 篇劇評」）。手機版靠這個格式把評論數移到「閱讀全部影評」旁邊，分數徽章也靠標籤開頭判斷要連到哪個網站。
   - `pz` 中文劇情、`pe` 英文劇情、`r` 中文影評要點、`n` 中文動態（上映日、播出狀態、閉幕日）
   - `u` 來源頁網址（保留即可）
2. **`const X={movies:[…],tv:[…],musicals:[…]}`**：和 `D` 同順序，每部一列 `[圖片網址, 官方頁面網址, 官方頁面按鈕文字, 全部影評網址]`。
   - 圖片：電影和劇集用 Metacritic 頁面的 og:image；音樂劇用 Broadway Scorecard 頁面的海報。找不到就填 `''`（會顯示片名色塊）。
   - 官方頁面按鈕文字若是新的，要在 `OLEN` 加上英文對照。
   - 評分徽章會自動連到分數來源：Metacritic 分數連到這部作品的 Metacritic 頁（由「全部影評網址」推出，電影寫成 `MC+'movie/<名稱>/critic-reviews/'`，劇集寫成 `MC+'tv/<名稱>/season-<季>/'`）；音樂劇 CriticScore 連到 `BS+'<名稱>'` 的 Broadway Scorecard 頁。所以這一欄一定要填作品自己的頁面，不要填榜單或分類頁。
3. **`const EN={movies:[…],tv:[…],musicals:[…]}`**：和 `D` 同順序，每部一列 `[英文資訊行, 英文影評要點, 英文動態]`。下面三行 `leadEn` 是各類的英文說明。
4. **觀看平台（只有劇集，只用於平台篩選，卡片上不顯示）：** 主榜每部劇集的平台寫在 `D.tv.items` 後面那一行陣列（例如 `['disney'],['netflix'],…`，和名次同順序；不在這四個平台就寫 `[]`）。`D.tv.extra` 是平台篩選用的其他劇集，欄位同上，另外必須有 `p`（平台代碼陣列）、`rv`（Metacritic 劇季頁），`img` 可空，不需要 `o` 和 `n`。平台代碼：`netflix`、`apple`、`disney`、`paramount`。
   - 來源：Metacritic 的「在哪看」清單（美國），網址 `https://www.metacritic.com/browse/tv/<平台>/all/current-year/metascore/`，平台填 `netflix`、`apple-tv-plus`、`disney-plus`、`paramount-plus`。每個平台取前 10 名（不足 10 就全取），再補上主榜裡屬於該平台、但清單漏掉的劇集（例如 CBS 的劇算 Paramount+）。
   - 主榜已有的劇集不要再放進 `extra`。新年度開始時，平台清單改成新年份的首播劇集。
5. **週次：** `WEEK='2026 年第 51 週'` 常數，以及頁首 `<span class="week" data-en="…">` 的中英文字。中間的點要包成 `<span class="wsep"> · </span>`（中文和 `data-en` 都一樣），手機上會變成換行。例如 `2027 年第 1 週<span class="wsep"> · </span>1 月 2 日更新`。
7. **中國音樂劇 `D.musicals.cn`（地區選單的「中國」「上海」）：** 寫在 `musicals` 的 `items` 後面。收過去 12 個月在中國首演的新製作，按首演日期由新到舊排，不排分數（多數新戲在豆瓣上評分人數不夠）。來源是掃劇 https://y.saoju.net/yyj/musical/ （「首演日期」欄）。每週：加上新首演的，刪掉首演超過 12 個月的。每部的欄位：
   - `t` 劇名（繁體）、`z` 留空 `''`
   - `m` 中文資訊行，格式照抄：`新創 · 2026-12-12 首演`；引進的寫 `版權引進（韓國原版） · 2026-11-20 首演`；沉浸式寫 `新創 · 沉浸式 · …`。今年有上海場次但目前沒有排期的，最後加 ` · 今年有上海場次`
   - `me` 英文資訊行，對應 `New production · premiered 2026-12-12`、`Licensed import of a Korean musical · premiered …`、` · played in Shanghai this year`
   - `rg`：今年在上海有演出寫 `'sh'`，其他寫 `'cn'`（看掃劇的城市頁 https://y.saoju.net/yyj/year/2026/city ，上海那一欄）
   - `lg` 語言，每部一個：`zh` 中文、`en` 英文、`other` 其他（粵語、韓語等）。掃劇收的國內製作寫 `'zh'`；確定是粵語或其他語言演出才寫 `'other'`
   - `pr` 製作，每部一個：`new` 新創（這部戲第一次正式上演）、`rev` 復排、`lic` 版權引進（買國外版權來演）、`tour` 原版巡演。掃劇的「原創」新戲寫 `'new'`，「引進」的寫 `'lic'`
   - `fm`（選填）演出形式，每部一個：`full` 全製作、`semi` 半舞台版、`concert` 音樂會版、`gala` Gala/演唱會、`imm` 環境式/沉浸式。來源寫明才填，不知道就不寫（只在「全部形式」下出現）
   - `tg`（選填）卡片上的標籤，可以多個，點一下就篩出同標籤的戲，見第 9 點
   - `o` 掃劇的劇目頁 `https://y.saoju.net/yyj/musical/<編號>/`，`ol` 固定寫 `'演出資訊（掃劇）'`
   - `sh`（選填）上海演出資訊，見第 8 點
8. **上海演出資訊 `sh`（「只看還在演的」和卡片上的上海那一行）：** 每週打開掃劇上海頁 https://y.saoju.net/yyj/city/1/ ，照「正在演出」「即將上演」「駐場演出」三張表更新。榜上（`cn` 或 `items`）的戲在表裡的就填，不在的就刪掉 `sh`：
   - 固定檔期：`sh:{th:'上海共舞台',from:'2026-12-24',to:'2027-01-03',res:false}`（「正在演出」只有結束日，`from` 留空 `''`）
   - 駐場：`sh:{th:'夭蛾劇場',from:'',to:'2027-01-30',res:true}`，`to` 寫表上的「最新排期」
   - 劇院名轉成繁體。`to` 過了的會自動不顯示，也不算還在演。
   - 百老匯、西區的戲有來上海巡演時，在那部的 `items` 裡加同樣格式的 `sh`。
   - 百老匯、西區的戲已閉幕要在 `n` 寫「已於 YYYY 年 M 月 D 日閉幕。」，網站靠這句判斷不算還在演。國內的戲只看上海的排期，其他城市的先不算。
9. **選單和標籤：** 音樂劇上方有四個選單，每部戲各一個值：地區、語言 `lg`、製作 `pr`、演出形式 `fm`。
   - `items`（百老匯、西區）不用另外填：語言自動算英文（演別的語言才加 `lg:'other'`）；製作從 `m` 的前三段判斷（「版權引進／原版授權」→ 版權引進、「原版巡演／巡演版」→ 原版巡演、「復排」→ 復排、「新創」→ 新創）；演出形式也從 `m` 判斷（「半舞台」→ 半舞台版、「音樂會」→ 音樂會版、「Gala／演唱會」→ Gala/演唱會、「沉浸／環境式」→ 環境式/沉浸式），都沒寫就算全製作。所以 `m` 要寫清楚，例如 `百老匯 … · 復排 · 音樂會版 · 2026-…開演`；也可以直接加 `pr:'rev',fm:'concert'`。
   - 標籤 `tg` 陣列，可以多個，例如 `tg:['rock','sung','big']`。代碼：風格 `jukebox` 點唱機、`sung` 全唱段、`rock` 搖滾、`comedy` 喜劇、`mystery` 懸疑；改編來源 `orig` 原創故事、`film` 改編電影、`novel` 改編小說、`true` 真人真事；劇場大小 `big` 大劇場（1000 座以上）、`mid` 中小劇場（300 到 999 座）、`small` 小劇場（300 座以下，例如上海星空間）。
   - 有來源寫明才標，不要猜，標不齊沒關係。要加新標籤時，在網頁的 `U.zh.tg` 和 `U.en.tg` 各加一個代碼和名稱。
6. **方法說明：** 頁面下方「本週因…未入選／落選」兩段（中文在標籤內，英文在 `data-en`），每週照實更新。

### 作品識別碼 `ek`：每部都要填

收藏和評價用作品識別碼辨認作品，搜尋到的同一部作品也會合併到同一份評價。每部作品開頭寫 `ek:'…'`：
- 電影：`tmdb:movie:<TMDB 編號>`；劇集：`tmdb:tv:<TMDB 編號>`（整部劇的編號，不分季）。編號是 `https://www.themoviedb.org/movie/<編號>` 或 `/tv/<編號>` 網址裡的數字。
- 音樂劇：`wd:<Wikidata 編號>`（例如 `wd:Q553890`）；如果那個 Wikidata 項目有 TMDB 編號（P4947 電影、P4983 劇集），改用 `tmdb:…`。
- 查不到就不寫 `ek`，網站會退回用 `類別|原文片名` 辨認。
- 已上過榜的作品，`ek` 和 `t` 都不要改，不然大家的收藏和評價會對不上。新作品照來源頁的原文片名寫 `t`。

### 檢查與上傳

1. 改完執行 `node tools/check.js`，看到「OK」才上傳；有錯就修好再跑。
2. 提交訊息寫「第 N 週榜單更新」，推到 `main`，GitHub Pages 約一兩分鐘後更新。
3. `sw.js` 是「先抓網路、離線才用快取」，資料更新**不用**改快取版本；只有改了 `sw.js` 裡的檔案清單時才把 `screen-weekly-vN` 加一。
