// Optional Google sign-in and shared reviews via Firebase. Anyone signed in with Google can read and post.
// Runs only when firebase-config.js holds a config. If Google can't be reached,
// the site keeps working with saves stored in this browser.
const A = window.APP, cfg = window.FIREBASE_CONFIG;
const V = '13.4.0', B = `https://www.gstatic.com/firebasejs/${V}/`;
const enc = id => encodeURIComponent(id);

async function start() {
  if (!A || !cfg || !cfg.apiKey) return;
  let app, au, fs;
  try {
    const [m1, m2, m3] = await Promise.all([
      import(B + 'firebase-app.js'), import(B + 'firebase-auth.js'), import(B + 'firebase-firestore.js')
    ]);
    app = m1.initializeApp(cfg); au = m2; fs = m3;
  } catch (e) { A.cloudUnavailable(e); return; }

  const auth = au.getAuth(app), db = fs.getFirestore(app);
  A.cloudReady({
    async signIn() {
      const p = new au.GoogleAuthProvider();
      p.setCustomParameters({ prompt: 'select_account' });
      try { await au.signInWithPopup(auth, p); }
      catch (e) {
        if (e.code === 'auth/popup-blocked' || e.code === 'auth/operation-not-supported-in-this-environment') await au.signInWithRedirect(auth, p);
        else throw e;
      }
    },
    signOut: () => au.signOut(auth)
  });
  au.getRedirectResult(auth).catch(() => {});

  let unsubs = [];
  au.onAuthStateChanged(auth, async u => {
    unsubs.forEach(f => f()); unsubs = [];
    if (!u) { A.signedOut(); return; }
    // Owner check: emails listed in config/admins may remove anyone's review.
    let admin = false;
    try { const a = await fs.getDoc(fs.doc(db, 'config', 'admins')); admin = !!(a.exists() && (a.data().emails || []).includes(u.email)); }
    catch (e) { admin = false; }
    const favCol = fs.collection(db, 'users', u.uid, 'favs');
    const revCol = fs.collection(db, 'reviews');
    const pack = o => { const { x, st, ...rest } = o; return { ...rest, xj: JSON.stringify(st ? { ...x, _st: st } : x) }; };
    const unpack = d => { const o = d.data(); o._id = d.id; try { o.x = JSON.parse(o.xj || '{}'); } catch (e) { o.x = {}; } delete o.xj; if (o.x && o.x._st) { o.st = o.x._st; delete o.x._st; } return o; };
    // 匿名評價放在 anon 集合，裡面沒有作者的 uid 和名字；作者和它的對應只記在 users/{uid}/anon，只有本人讀得到。
    const anonCol = fs.collection(db, 'anon'), refCol = fs.collection(db, 'users', u.uid, 'anon');
    const body = (id, r) => ({ k: r.k, x: r.x, r: r.r || 0, w: r.w || '', s: r.s || 0, t: r.t || '', d: r.d || '', e: r.e || '', tid: id, ts: r.mts || Date.now() });
    const named = (id, r) => ({ ...body(id, r), uid: u.uid, name: u.displayName || '', v: r.v === 'priv' ? 'priv' : 'pub' });
    const cloud = {
      addFav: f => fs.setDoc(fs.doc(favCol, enc(f.id)), pack({ ...f, ts: f.ts || Date.now() })),
      delFav: id => fs.deleteDoc(fs.doc(favCol, enc(id))),
      newRid: () => fs.doc(anonCol).id,
      // old：這則評價之前存在雲端的樣子（用來刪掉換了公開或匿名後留下的舊文件）
      saveRev: (id, r, old) => {
        const b = fs.writeBatch(db);
        if (r.v === 'anon' && r.rid) {
          b.set(fs.doc(refCol, r.rid), { tid: id, ts: Date.now() });
          b.set(fs.doc(anonCol, r.rid), pack({ ...body(id, r), v: 'anon' }));
          if (old && old.v !== 'anon' && old._id) b.delete(fs.doc(revCol, u.uid + '__' + enc(id)));
        } else {
          b.set(fs.doc(revCol, u.uid + '__' + enc(id)), pack(named(id, r)));
          if (old && old.rid && old.v === 'anon') { b.delete(fs.doc(anonCol, old.rid)); b.delete(fs.doc(refCol, old.rid)); }
        }
        return b.commit();
      },
      delRev: (id, r) => {
        if (r && r.v === 'anon' && r.rid) { const b = fs.writeBatch(db); b.delete(fs.doc(anonCol, r.rid)); b.delete(fs.doc(refCol, r.rid)); return b.commit(); }
        return fs.deleteDoc(fs.doc(revCol, u.uid + '__' + enc(id)));
      },
      modDel: (rid, isAnon) => fs.deleteDoc(fs.doc(isAnon ? anonCol : revCol, rid)),
      admin
    };
    A.signedIn(u, cloud);
    const fail = e => A.cloudError(e);
    let f1 = true, f2 = true;
    unsubs.push(fs.onSnapshot(favCol, s => { A.setFavs(s.docs.map(unpack), f1); f1 = false; }, fail));
    // 評價分幾個查詢讀：公開的、自己的、匿名的。Firestore 規則只放行這些，私人評價別人讀不到。
    const parts = { pub: null, mine: null, anon: null }; let mineRids = null;
    const push = () => {
      if (!parts.mine || !mineRids) return;
      const all = new Map();
      for (const k in parts) (parts[k] || []).forEach(d => all.set((k === 'anon' ? 'a:' : '') + d._id, k === 'anon' ? { ...d, anon: true, uid: '', name: '' } : d));
      A.setShared([...all.values()], f2, u.uid, mineRids); f2 = false;
    };
    const watch = (k, q) => unsubs.push(fs.onSnapshot(q, s => { parts[k] = s.docs.map(unpack); push(); }, e => { parts[k] = []; if (k === 'mine') fail(e); else push(); }));
    watch('pub', fs.query(revCol, fs.where('v', '==', 'pub')));
    watch('mine', fs.query(revCol, fs.where('uid', '==', u.uid)));
    watch('anon', anonCol);
    unsubs.push(fs.onSnapshot(refCol, s => { mineRids = new Set(s.docs.map(d => d.id)); push(); }, () => { mineRids = new Set(); push(); }));
  });
}
start();
