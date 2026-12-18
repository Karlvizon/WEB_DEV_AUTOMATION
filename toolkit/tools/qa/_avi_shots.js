const { chromium } = require('playwright-core');
const URL = process.argv[2]; const OUT = process.argv[3];
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: false, args: ['--disable-blink-features=AutomationControlled'] });
  const cases = [
    ['android363', { viewport: { width: 363, height: 800 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2, userAgent: 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36' }],
    ['desktopUA363', { viewport: { width: 363, height: 800 } }],
  ];
  for (const [name, opt] of cases) {
    const ctx = await b.newContext(opt); const p = await ctx.newPage();
    await p.goto(URL, { waitUntil: 'domcontentloaded', timeout: 90000 }).catch(() => {});
    await p.waitForTimeout(9000);
    await p.screenshot({ path: `${OUT}/live-${name}-top.png` });
    const y = await p.evaluate(() => { const e = document.getElementById('pl-2027-aviator'); return e ? e.getBoundingClientRect().top + scrollY + 3000 : 3000; });
    await p.evaluate((y) => scrollTo(0, y), y); await p.waitForTimeout(2500);
    await p.screenshot({ path: `${OUT}/live-${name}-mid.png` });
    await ctx.close();
  }
  await b.close();
})();
