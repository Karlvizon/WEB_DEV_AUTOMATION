// Measures how big a page's font draws the (R) when it is set at the SAME size as the text (font-size 1em, own font).
// Used by tools/tm_fix.py (user, 2026-11-25: "gets the size of the trademark symbol here [live Mercedes-Benz of Alexandria
// GLS page] and implement it to our pages ... and use it for the future pages"). GLS standard: drawn (R) width = 0.5 x text.
// Usage: node tm_measure.js "<project folder>" <prefix> [page file, default preview.html]
//   -> prints JSON {id, n, r1: {font: ratio}, all: median ratio}
// 2026-12-02 (user: "fix the tm_fix.py looping too"): it hung for 6+ min on Subaru of Bend pages - waitUntil 'load' waits for
// every remote image, and a failed step left Edge open (holding tm_fix.py's pipe). Now: DOM + fonts only, a timeout on
// every step, Edge always closed, and a hard stop after 90 s.
const { chromium } = require(require('path').join(__dirname, '..', '..', 'node_modules', 'playwright-core'));
const path = require('path');
const HARD = setTimeout(() => { console.error('tm_measure: gave up after 90 s'); process.exit(3); }, 90000);
(async () => {
  const [dir, pre, file] = process.argv.slice(2);
  let b = null;
  try {
    b = await chromium.launch({ channel: 'msedge', timeout: 30000 });
    const p = await (await b.newContext({ viewport: { width: 1920, height: 900 } })).newPage();
    p.setDefaultTimeout(30000);
    await p.goto('file:///' + path.join(dir, file || 'preview.html').split(path.sep).join('/'), { waitUntil: 'domcontentloaded', timeout: 30000 });
    await Promise.race([p.evaluate(() => document.fonts.ready.then(() => true)), p.waitForTimeout(8000)]);
    await p.waitForTimeout(500);
    const res = await p.evaluate((pre) => {
      const wrap = document.querySelector(`.${pre}-wrap`);
      const id = wrap && wrap.closest('[id]') ? wrap.closest('[id]').id : '';
      const by = {}; const all = [];
      document.querySelectorAll(`.${pre}-r`).forEach((e) => {
        if (!/®/.test(e.textContent) || !e.offsetParent) return;
        e.style.setProperty('font-size', '1em', 'important'); e.style.setProperty('font-family', 'inherit', 'important');
        e.style.setProperty('vertical-align', 'baseline', 'important');
        const host = e.parentElement, hf = getComputedStyle(host); const rg = document.createRange(); rg.selectNodeContents(e);
        const r = rg.getBoundingClientRect().width / parseFloat(hf.fontSize);
        const fam = hf.fontFamily.split(',')[0].replace(/["']/g, '').trim();
        (by[fam] = by[fam] || []).push(r); all.push(r);
      });
      const med = (a) => { const s = [...a].sort((x, y) => x - y); return s.length ? s[Math.floor(s.length / 2)] : null; };
      const r1 = {}; Object.keys(by).forEach((k) => { r1[k] = Math.round(med(by[k]) * 1000) / 1000; });
      return { id, n: all.length, r1, all: all.length ? Math.round(med(all) * 1000) / 1000 : null };
    }, pre);
    console.log(JSON.stringify(res));
  } catch (e) {
    console.error('tm_measure: ' + (e && e.message ? e.message.split('\n')[0] : e));
    process.exitCode = 2;
  } finally {
    if (b) await Promise.race([b.close().catch(() => {}), new Promise((r) => setTimeout(r, 5000))]);
    clearTimeout(HARD);
    process.exit(process.exitCode || 0);
  }
})();
