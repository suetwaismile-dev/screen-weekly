# 影窗 ScreenWeekly

每週更新全球評分最高的電影、劇集和音樂劇各十部，繁中／英文對照。可以安裝成 App。用任何 Google 帳號登入後，收藏和評價會同步到帳號，所有登入的人都看得到彼此的評價。

網址：https://suetwaismile-dev.github.io/screen-weekly/

## 檔案

- `index.html`：網站本體，本週榜單資料也在裡面。
- `firebase-config.js`：登入用的設定，要從 Firebase 複製貼上（見下面第 6 步）。
- `cloud.js`：Google 登入、同步收藏和共享評價。
- `firestore.rules`：資料庫的權限規則：登入的人都能看評價，每個人只能改自己的收藏和評價，站主可以刪除任何評價。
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
