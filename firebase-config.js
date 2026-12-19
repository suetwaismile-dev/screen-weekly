// 登入和共享評價的設定。
// 在 Firebase 主控台「專案設定 → 一般 → 你的應用程式」找到 firebaseConfig，
// 把 null 換成那一段，例如：
// window.FIREBASE_CONFIG = { apiKey: "...", authDomain: "...", projectId: "...", appId: "..." };
// 這段設定不是密碼，任何訪客的瀏覽器都看得到；真正的保護在 firestore.rules 和名單。
window.FIREBASE_CONFIG = null;
