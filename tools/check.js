// 每週更新後執行：node tools/check.js
// 檢查 index.html 的榜單資料是否完整，並確認語法正確。
const fs = require('fs');
const path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
const m = html.match(/<script>\n(\{[\s\S]*?)\n<\/script>/);
if (!m) { console.error('找不到主程式區塊'); process.exit(1); }
const js = m[1];
try { new Function(js); } catch (e) { console.error('語法錯誤：', e.message); process.exit(1); }
// 在假的瀏覽器環境裡跑一次，取出 D
const el = () => ({ textContent: '', innerHTML: '', hidden: false, dataset: {}, options: [], setAttribute() {}, addEventListener() {}, scrollIntoView() {}, blur() {}, removeAttribute() {}, classList: { toggle() {}, add() {}, remove() {}, contains() { return false } }, querySelector() { return null } });
const sandbox = {
  document: { documentElement: { dataset: {} }, title: '', getElementById: () => el(), querySelector: () => el(), querySelectorAll: () => [] },
  location: { hash: '', protocol: 'file:', hostname: '' }, navigator: { userAgent: '' },
  localStorage: { getItem: () => null, setItem() {} }, matchMedia: () => ({ matches: false }),
  addEventListener() {}, window: {}
};
const run = new Function(...Object.keys(sandbox), js.replace(/^\{/, '{').replace(/\}\s*$/, ';return D;}'));
let D;
try { D = run(...Object.values(sandbox)); } catch (e) { console.error('執行錯誤：', e.message); process.exit(1); }
const need = ['t', 'z', 'm', 's', 'pz', 'pe', 'r', 'n', 'me', 're', 'ne', 'o', 'ol', 'rv'];
let bad = 0;
for (const k of ['movies', 'tv', 'musicals']) {
  const c = D[k];
  if (!c || !c.lead || !c.leadEn) { console.error(k, '缺少 lead 或 leadEn'); bad++; }
  if (!c || c.items.length !== 10) { console.error(k, '不是 10 部：', c && c.items.length); bad++; continue; }
  const seen = new Set();
  c.items.forEach((x, i) => {
    for (const f of need) if (x[f] === undefined || x[f] === '') { console.error(`${k} 第 ${i + 1} 名缺少 ${f}`); bad++; }
    if (!Array.isArray(x.s) || !x.s.length) { console.error(`${k} 第 ${i + 1} 名缺少分數 s`); bad++; }
    if (seen.has(x.t)) { console.error(`${k} 有重複片名：${x.t}`); bad++; }
    seen.add(x.t);
  });
}
// 平台篩選用的劇集
const PLS = ['netflix', 'apple', 'disney', 'paramount'];
(D.tv.extra || []).forEach((x, i) => {
  for (const f of ['t', 's', 'pz', 'pe', 'm', 'me', 'rv', 'p']) if (x[f] === undefined || x[f] === '') { console.error(`tv.extra 第 ${i + 1} 筆缺少 ${f}`); bad++; }
  if (!Array.isArray(x.p) || !x.p.every(p => PLS.includes(p))) { console.error(`tv.extra 第 ${i + 1} 筆平台代碼不對：${x.p}`); bad++; }
  if (D.tv.items.some(y => y.t === x.t)) { console.error(`tv.extra 和主榜重複：${x.t}`); bad++; }
});
D.tv.items.forEach((x, i) => { if (!Array.isArray(x.p)) { console.error(`tv 第 ${i + 1} 名缺少平台 p`); bad++; } });
if (bad) { console.error(`共 ${bad} 個問題`); process.exit(1); }
console.log('OK：三類各 10 部，欄位齊全。');
