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
    const pack = o => { const { x, ...rest } = o; return { ...rest, xj: JSON.stringify(x) }; };
    const unpack = d => { const o = d.data(); o._id = d.id; try { o.x = JSON.parse(o.xj || '{}'); } catch (e) { o.x = {}; } delete o.xj; return o; };
    const cloud = {
      addFav: f => fs.setDoc(fs.doc(favCol, enc(f.id)), pack({ ...f, ts: f.ts || Date.now() })),
      delFav: id => fs.deleteDoc(fs.doc(favCol, enc(id))),
      saveRev: (id, r) => fs.setDoc(fs.doc(revCol, u.uid + '__' + enc(id)), pack({
        k: r.k, x: r.x, r: r.r || 0, w: r.w || '', s: r.s || 0, t: r.t || '', d: r.d || '', e: r.e || '',
        tid: id, uid: u.uid, name: u.displayName || '', ts: r.mts || Date.now()
      })),
      delRev: id => fs.deleteDoc(fs.doc(revCol, u.uid + '__' + enc(id))),
      modDel: rid => fs.deleteDoc(fs.doc(revCol, rid)),
      admin
    };
    A.signedIn(u, cloud);
    const fail = e => A.cloudError(e);
    let f1 = true, f2 = true;
    unsubs.push(fs.onSnapshot(favCol, s => { A.setFavs(s.docs.map(unpack), f1); f1 = false; }, fail));
    unsubs.push(fs.onSnapshot(revCol, s => { A.setShared(s.docs.map(unpack), f2, u.uid); f2 = false; }, fail));
  });
}
start();
