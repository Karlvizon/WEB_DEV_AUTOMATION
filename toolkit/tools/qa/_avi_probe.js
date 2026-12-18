const { chromium } = require('playwright-core');
const URL = process.argv[2];
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: false, args: ['--disable-blink-features=AutomationControlled'] });
  const cases = [
    ['desktopUA-363', { viewport: { width: 363, height: 800 } }],
    ['desktopUA-363-mobileflag', { viewport: { width: 363, height: 800 }, isMobile: true, hasTouch: true }],
    ['iphoneUA-390', { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1' }],
    ['androidUA-363', { viewport: { width: 363, height: 800 }, isMobile: true, hasTouch: true, userAgent: 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36' }],
  ];
  for (const [name, opt] of cases) {
    const ctx = await b.newContext(opt); const p = await ctx.newPage(); const errs = [];
    p.on('pageerror', (e) => errs.push(e.message + ' @ ' + String(e.stack || '').split('\n').slice(0, 2).join(' | ').slice(0, 300)));
    await p.goto(URL, { waitUntil: 'domcontentloaded', timeout: 90000 }).catch((e) => errs.push('goto ' + e.message));
    await p.waitForTimeout(9000);
    const r = await p.evaluate(() => {
      const vm = [...document.querySelectorAll('meta[name=viewport]')].map((m) => m.content);
      const pg = document.getElementById('pl-2027-aviator');
      const bs = getComputedStyle(document.body); const hs = getComputedStyle(document.documentElement);
      const pr = pg ? pg.getBoundingClientRect() : null; const ps = pg ? getComputedStyle(pg) : null;
      const visible = [...document.body.querySelectorAll('*')].filter((e) => { const q = e.getBoundingClientRect(); return q.width > 0 && q.height > 0 && q.top < innerHeight && q.bottom > 0 && q.left < innerWidth && q.right > 0; }).length;
      const top = document.elementFromPoint(180, 300); 
      return { vm, inner: innerWidth, client: document.documentElement.clientWidth, scrollW: document.documentElement.scrollWidth, scrollH: document.documentElement.scrollHeight, scrollY,
        body: [bs.display, bs.visibility, bs.opacity, bs.overflow, bs.transform].join(' '), html: [hs.display, hs.visibility, hs.opacity, hs.overflow].join(' '),
        page: pr ? [Math.round(pr.left), Math.round(pr.top), Math.round(pr.width), Math.round(pr.height), ps.marginLeft, ps.width, ps.display].join(' ') : 'none',
        visibleInView: visible, atPoint: top ? top.tagName + '.' + String(top.className).slice(0, 60) : null, bodyClass: document.body.className.slice(0, 200) };
    }).catch((e) => ({ err: e.message }));
    console.log('== ' + name + ' url=' + p.url()); console.log(JSON.stringify(r)); errs.forEach((e) => console.log('  ERR ' + e));
    await ctx.close();
  }
  await b.close();
})();
