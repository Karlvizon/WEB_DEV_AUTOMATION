// Dealer checks (user, 2026-12-21: "yes, add the four checks and the dealer preferences file"), part of qa_sweep.js:
//   1 label -> headline gap   2 headline -> content gap   3 price wording   4 (R) on the names a dealer wants marked
// (+ the dealer's font when dealer_prefs.json names one). Values: _mlp-toolkit/dealer_prefs.json.
// FIX on pages started after NEW_FROM; CHECK on older pages - finished pages change only what QA asks (user, 2026-12-09).
// By hand: node dealer_checks.js "<project folder>" [...]   (prints only, saves nothing, 4 pages at a time)
const fs = require('fs'), path = require('path');
const PREFS = '<toolkit>/dealer_prefs.json';   // always the shared file - new projects carry a copy of tools/qa
const NEW_FROM = new Date('2026-12-21T00:00:00').getTime();
const MB_DONE = ['4MATIC', 'PRE-SAFE', 'DISTRONIC', 'Apple CarPlay', 'Android Auto', 'Burmester', 'Dolby Atmos'];   // qa_sweep.js has its own Mercedes line for these
const norm = (s) => String(s || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();

function prefsFor(dir) {
  const all = JSON.parse(fs.readFileSync(PREFS, 'utf8'));
  let pj = {}; try { pj = JSON.parse(fs.readFileSync(path.join(dir, 'project.json'), 'utf8')); } catch (e) { /* city pages have none */ }
  const names = Object.keys(all.dealers), parts = path.resolve(dir).split(path.sep).map(norm);
  const dealer = names.find((n) => norm(n) === norm(pj.dealer)) || names.find((n) => parts.includes(norm(n))) || null;
  const words = ` ${norm(pj.title || path.basename(dir))} ${norm(pj.dealer)} `;
  const brand = Object.keys(all.brands).find((b) => all.brands[b].match.some((m) => words.includes(` ${m} `))) || null;
  const B = brand ? all.brands[brand] : {}, D = dealer ? all.dealers[dealer] : {};
  let isNew = false; try { const s = fs.statSync(path.join(dir, 'project.json')); isNew = Math.min(s.birthtimeMs, s.mtimeMs) >= NEW_FROM; } catch (e) { /* no project.json = not from the new flow */ }
  return { ...all.defaults, ...B, ...D, marks: [...new Set([...(B.marks || []), ...(D.marks || [])])], dealer: dealer || pj.dealer || '', brand, isNew };
}

function measure(pf) {   // runs in the page at 1920
  const wrap = document.querySelector('[class$="-wrap"]'); if (!wrap) return null;
  const pre = wrap.className.split(' ').find((c) => c.endsWith('-wrap')).replace(/-wrap$/, '');
  const R = (e) => e.getBoundingClientRect(), fsz = (e) => parseFloat(getComputedStyle(e).fontSize);
  const vis = (e) => { const cs = getComputedStyle(e), r = R(e); return cs.display !== 'none' && cs.visibility !== 'hidden' && +cs.opacity > 0.02 && r.width > 2 && r.height > 2; };
  const flow = (e) => !['absolute', 'fixed'].includes(getComputedStyle(e).position);
  const off = (e) => e.closest(`.${pre}-seo,.${pre}-legal,.${pre}-disc,[data-clone]`);
  const sib = (h, dir) => { let n = h; while (n && n !== wrap) { let s = n[dir]; while (s && (!vis(s) || !flow(s))) s = s[dir]; if (s) return { box: n, el: s }; n = n.parentElement; } return null; };
  const txt = (e) => (e.innerText || '').replace(/\s+/g, ' ').trim();
  const res = { label: [], head: [], price: [], marks: [], font: [] };
  wrap.querySelectorAll('h2').forEach((h) => {
    if (off(h) || h.closest(`.${pre}-hero`) || !vis(h)) return;
    const t = txt(h).slice(0, 28), a = sib(h, 'previousElementSibling');
    if (a) { const l = a.el, s = txt(l); let d = l; while (d.children.length === 1 && txt(d.firstElementChild) === s) d = d.firstElementChild;
      if (s && s.length <= 70 && d.children.length < 2 && R(h).top - R(l).bottom <= 80 && !/[$\d]{3,}/.test(s.replace(/20\d\d/, '')) && !l.querySelector('img,a,button,h1,h2,h3') && !l.matches('a,button,h1,h2,h3') && fsz(d) < fsz(h) && R(l).bottom <= R(h).top + 3)
        res.label.push({ t: s.slice(0, 28), g: Math.round(R(h).top - R(l).bottom) }); }
    let b = sib(h, 'nextElementSibling');
    if (b && b.el.tagName === 'P') { const c = sib(b.el, 'nextElementSibling'); if (c) b = c; }   // one subtitle line
    if (b) { let c = b.el; while (getComputedStyle(c).display === 'contents' && c.firstElementChild) c = c.firstElementChild;
      const g = Math.round(R(c).top - R(b.box).bottom); const std = g <= 62 && /^(explore the (new|.*lineup)|discover your next)/i.test(t);   // the dealer lineup blocks sit at 60 on QA-approved pages
      // a headline inside a photo banner that is its own section: what follows is the section gap (Impreza tag banner, 2026-12-21)
      const banner = b.box !== h && b.box.parentElement === wrap && (b.box.querySelector('img,picture,video') || getComputedStyle(b.box).backgroundImage !== 'none');
      if (g >= 0 && g < 200 && !std && !banner) res.head.push({ t, g, c: String(c.className || c.tagName).slice(0, 30) }); }
  });
  // price lines: the smallest element holding "MSRP" and a $ figure, short (hero, trim cards - not sentences, content or disclaimers)
  wrap.querySelectorAll('*').forEach((e) => { if (off(e) || !vis(e)) return; const s = txt(e);
    if (s.length > 60 || !/MSRP/i.test(s) || !/\$\s?\d/.test(s) || /accessor/i.test(e.className) || [...e.children].some((c) => /MSRP/i.test(c.innerText || '') && /\$\s?\d/.test(c.innerText || ''))) return;
    res.price.push(s); });
  const body = wrap.innerText || '';
  pf.marks.forEach((m) => { const re = new RegExp(`(?<![A-Za-z0-9])${m.replace(/[-/\\^$*+?.()|[\]{}]/g, '\\$&')}(?![A-Za-z0-9])([\\s\\u00a0]*)(.)?`, 'gi'); let k, n = 0, tm = 0;
    while ((k = re.exec(body))) { if (k[2] === '®') continue; if (/^jeep$/i.test(m) && /dodge,?\s*$/i.test(body.slice(Math.max(0, k.index - 8), k.index))) continue; if (k[2] === '™') tm++; else n++; }
    if (n) res.marks.push(`${m} ${n}x`); if (tm) res.marks.push(`${m}™ ${tm}x (use ®)`); });
  if (pf.font) { const seen = {}; wrap.querySelectorAll('h1,h2,h3,h4,p,li,a,button').forEach((e) => { if (!vis(e) || !txt(e)) return; const f = getComputedStyle(e).fontFamily.split(',')[0].replace(/["']/g, '').trim(); if (!f.toLowerCase().startsWith(pf.font.toLowerCase())) seen[f] = (seen[f] || 0) + 1; }); res.font = Object.entries(seen).map(([f, n]) => `${n} in ${f}`); }
  return res;
}

async function dealerChecks(p, dir) {   // p = the page open at 1920 wide
  let pf; try { pf = prefsFor(dir); } catch (e) { return [`CHECK dealer_prefs.json cannot be read (${e.message.split('\n')[0]}) - dealer checks skipped`]; }
  const marks = pf.brand === 'Mercedes-Benz' ? pf.marks.filter((m) => !MB_DONE.includes(m)) : pf.marks;
  const r = await p.evaluate(measure, { marks, font: pf.font || '' }); if (!r) return [];
  const bad = pf.isNew ? 'FIX' : 'CHECK', who = pf.dealer || 'this dealer', out = [];
  const list = (a, n = 5) => a.slice(0, n).join('; ') + (a.length > n ? ` (+${a.length - n} more)` : '');
  // 5px of slack; a label gap up to 20 passed QA at dealers whose own value is lower (Wray Ford Maverick)
  const lim = Math.max(pf.label_to_headline, 15) + 5, L = r.label.filter((x) => x.g > lim);
  if (r.label.length) out.push(L.length ? `${bad} label -> headline gap wider than ${pf.label_to_headline}px @1920 (dealer_prefs.json; QA: "reduce the space here"): ${list(L.map((x) => `"${x.t}" ${x.g}px`))}` : `OK  label -> headline gaps (${r.label.length})`);
  const hl = pf.headline_to_content + 5, H = r.head.filter((x) => x.g > hl);
  if (r.head.length) out.push(H.length ? `${bad} headline -> content gap wider than ${pf.headline_to_content}px @1920 (dealer_prefs.json; QA: "reduce spacing here"): ${list(H.map((x) => `"${x.t}" ${x.g}px`))}` : `OK  headline -> content gaps (${r.head.length})`);
  if (r.price.length) {
    const shape = (s) => { const m = s.match(/((?:[A-Za-z]+ ){0,2}MSRP(?: at)?)\s*(\*?)\s*(?:at)?\s*(:?)\s*\$\s?[\d,]+\s*(\*?)/i) || []; return m[0] ? { w: /MSRP\s*\*?\s*at/i.test(m[0]) && !/at$/i.test(m[1]) ? m[1] + ' at' : m[1], star: m[2] ? 'label' : m[4] ? 'price' : 'none', colon: !!m[3] } : null; };
    const P = r.price.map((s) => ({ s, k: shape(s) }));
    if (pf.price) { const B = P.filter((x) => !x.k || !norm(x.k.w).endsWith(norm(pf.price)) || x.k.colon || (pf.star && x.k.star !== pf.star));
      out.push(B.length ? `${bad} price wording: ${who} uses "${pf.price} $X${pf.star === 'price' ? '*' : ''}" in the hero and every trim card: ${list([...new Set(B.map((x) => `"${x.s}"`))], 4)}` : `OK  price wording "${pf.price}" (${P.length})`); }
    else { const kinds = [...new Set(P.filter((x) => x.k && /start|base/i.test(x.k.w)).map((x) => `${norm(x.k.w.replace(/^.*?(start|base)/i, '$1'))} (* after ${x.k.star})`))];
      out.push(kinds.length > 1 ? `CHECK price wording differs between hero and trim cards: ${kinds.join(' / ')}` : 'OK  one price wording on the page'); } }
  if (marks.length) out.push(r.marks.length ? `${bad} ® missing (${who}: every instance in text, not alt): ${list(r.marks, 8)}` : `OK  ® on ${marks.join(', ')}`);
  if (pf.font) out.push(r.font.length ? `${bad} ${who} uses ${pf.font} for all text: ${list(r.font)}` : `OK  all text in ${pf.font}`);
  return out;
}
module.exports = { dealerChecks, prefsFor };

if (require.main === module) (async () => {
  const { chromium } = require('<toolkit>/node_modules/playwright-core');
  const b = await chromium.launch({ channel: 'msedge' }), todo = process.argv.slice(2);
  await Promise.all([0, 1, 2, 3].map(async () => { let dir;
    while ((dir = todo.shift())) { const c = await b.newContext({ viewport: { width: 1920, height: 900 } }); let lines;
      try { const p = await c.newPage(); await p.goto('file:///' + path.resolve(dir, 'preview.html').split(path.sep).join('/'), { waitUntil: 'load', timeout: 30000 });
        await p.evaluate(() => Promise.race([document.fonts.ready, new Promise((r) => setTimeout(r, 4000))])); lines = await dealerChecks(p, dir); } catch (e) { lines = ['ERROR ' + e.message.split('\n')[0]]; }
      console.log(`== ${path.basename(dir)}\n   ${lines.join('\n   ')}`); await c.close(); } }));
  await b.close();
})();
