// QA sweep (user, 2026-11-13: "1 and 2 is a great idea") - checks a page for the points QA keeps sending back,
// so they are fixed BEFORE QA reviews. List of points + history: _mlp-toolkit/qa_feedback.md ("Recurring QA points").
// Usage: node qa_sweep.js "<project folder>" ["<project folder>" ...]     (one Edge at a time, PC-friendly)
// Prints one block per project: OK lines and FIX lines. Exit code 0 always (it is a report).
const { chromium } = require(require('path').join(__dirname, '..', '..', 'node_modules', 'playwright-core'));
const fs = require('fs'); const path = require('path');
let dealerChecks = null; try { ({ dealerChecks } = require('./dealer_checks.js')); } catch (e) { /* the sweep still runs without them */ }

async function sweep(b, dir) {
  const file = path.join(dir, 'preview.html');
  if (!fs.existsSync(file)) return [`SKIP no preview.html`];
  const css = fs.readFileSync(file, 'utf8');
  const out = [];
  // Figma design measurements: saved once per page with the user's Figma key (Settings > Figma connection)
  const lay = path.join(dir, 'figma', 'layout.json'), fkey = path.join(process.env.APPDATA || '', 'MLP Tracker', 'figma_token.txt');
  // re-save once when an older layout.json has no "fonts" list (Figma-font check, 2026-11-25)
  if ((!fs.existsSync(lay) || !/"fonts"\s*:/.test(fs.readFileSync(lay, 'utf8'))) && (process.env.FIGMA_TOKEN || fs.existsSync(fkey))) {
    const r = require('child_process').spawnSync('python', ['-I', path.join(__dirname, '..', 'figma_layout.py'), dir].concat(fs.existsSync(lay) ? ['--force'] : []), { encoding: 'utf8', timeout: 120000, windowsHide: true });
    const msg = ((r.stdout || '') + (r.stderr || '')).trim().split(/\r?\n/).pop();
    if (msg && !msg.startsWith('OK')) out.push('INFO Figma measurements: ' + msg.replace(/^SKIP\s*/, ''));
  }
  let FIG = null; try { FIG = JSON.parse(fs.readFileSync(lay, 'utf8')); } catch (e) { /* no Figma measurements */ }
  // WordPress (3 CMS fields): the JS lives ONLY in the JS field; HTML + CSS may be merged (user, 2026-11-16:
  // "make sure that the js is separated form the HTML but you can merge HTML and css"). One-file pages have no .js field.
  const cf = path.join(dir, 'cms-fields');
  if (fs.existsSync(cf)) { const fl = fs.readdirSync(cf); const hf = fl.filter((f) => f.endsWith('.html'));
    // City pages (user, 2026-11-16: "lets put back the JS just include it on the HTML"): the JS rides in the HTML field and the
    // JS field holds only the inert placeholder - fine. FIX only when real JS sits in BOTH fields (it would run twice).
    const jf = fl.filter((f) => f.endsWith('.js'));
    if (jf.length && hf.length) { const real = jf.some((f) => fs.readFileSync(path.join(cf, f), 'utf8').replace(/\s/g, '') !== '(function(){return;})();');
      const bad = hf.filter((f) => /<script/i.test(fs.readFileSync(path.join(cf, f), 'utf8')));
      out.push(bad.length && real ? `FIX WordPress JS in both the HTML field (${bad.join(', ')}) and the JS field - keep it in one place` : 'OK  WordPress JS in one field only'); } }
  // Dealer Inspire inventory links must filter the model year (QA Singing River CDJR Ram 2500, 2026-12-17: "the current link
  // does not include the 2027 model year"). Year = the first 20xx in the <h1>.
  // Only links that filter a MODEL need the year (G-Class 2026-12-29: the brief's body-style lineup links - Coupes, SUVs ... -
  // have no model facet and must keep every new model year).
  { const inv = [...css.matchAll(/href="([^"]*\/new-vehicles\/\?[^"]*_dFR[^"]*)"/g)].map((m) => m[1]).filter((u) => /_dFR(%5B|\[)model(%5D|\])/.test(u));
    const yr = ((css.match(/<h1[^>]*>[\s\S]*?<\/h1>/i) || [''])[0].match(/20\d\d/) || [])[0];
    if (inv.length && yr) { const noy = inv.filter((u) => !new RegExp('_dFR(%5B|\\[)year(%5D|\\])(%5B|\\[)0(%5D|\\])=' + yr).test(u));
      out.push(noy.length ? `FIX ${noy.length} of ${inv.length} inventory link(s) without the ${yr} model year - add &_dFR%5Byear%5D%5B0%5D=${yr} (QA Ram 2500 2026-12-17)` : `OK  inventory links filter the ${yr} model year`); } }
  // 3. flat edge-colour strip under phone photos (QA "fix the gradient effect here", Ram 2500 / Pacifica / Gladiator / Durango)
  out.push(/linear-gradient\(180deg,\s*var\(--edge/.test(css) ? 'FIX mobile gradient: text panels start with a flat edge-colour strip (fade the photo into the panel instead, as on Gladiator)' : 'OK  mobile gradient');
  for (const w of [1920, 1024, 390]) {
    const ctx = await b.newContext({ viewport: { width: w, height: 900 } }); const p = await ctx.newPage();
    await p.goto('file:///' + file.split(path.sep).join('/'), { waitUntil: 'load' });
    await p.evaluate(async () => { document.querySelectorAll('img[loading="lazy"]').forEach((i) => { i.loading = 'eager'; }); await Promise.all([...document.images].map((i) => i.complete ? 0 : new Promise((r) => { i.onload = i.onerror = r; }))); await document.fonts.ready; });
    const r = await p.evaluate((w) => {
      const wrap = document.querySelector('[class$="-wrap"]'); if (!wrap) return { err: 'no wrapper' };
      const pre = wrap.className.split(' ').find((c) => c.endsWith('-wrap')).replace(/-wrap$/, '');
      const q = (s) => document.querySelector(s); const R = (e) => e.getBoundingClientRect(); const res = { pre };
      // (R)/TM = the size on Mercedes-Benz of Alexandria's live GLS page (user 2026-11-25: "gets the size of the trademark symbol
      // here and implement it ... use it for the future pages"): drawn symbol width = about HALF the text size (GLS: 11.9px on 24px
      // text, 7.9px on 16px, 18.7px on 40px headings = 0.47-0.50). OK 0.42-0.58. Every symbol, wrapped in a span or typed in the text.
      { res.tm = { n: 0, bad: [], loose: 0 };
        const tw = document.createTreeWalker(wrap, NodeFilter.SHOW_TEXT); let tn;
        while ((tn = tw.nextNode())) { const v = tn.nodeValue || ''; const el = tn.parentElement;
          if (!/[®™℠]/.test(v) || !el || !el.offsetParent || el.closest('script,style')) continue;
          const host = v.trim().length === 1 ? el.parentElement : el, pf = parseFloat(getComputedStyle(host).fontSize);
          for (let k = 0; k < v.length; k++) { if (v[k] !== '®') continue; res.tm.n++;   // (R) only - a TM is wider by design
            const ecs = getComputedStyle(el); const cv = (window.__tmcv = window.__tmcv || document.createElement('canvas').getContext('2d'));
            cv.font = `${ecs.fontStyle} ${ecs.fontWeight} ${ecs.fontSize} ${ecs.fontFamily}`;   // the symbol alone: kerning ("iPhone®") must not count
            const gw = cv.measureText('®').width, ratio = gw / pf;
            if (ratio < 0.42 || ratio > 0.58) res.tm.bad.push(`${(host.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 28)}… ${gw.toFixed(1)}px on ${Math.round(pf)}px text = ${ratio.toFixed(2)} (${ratio < 0.42 ? 'too small' : 'too big'})`); } } }
      const seo = q(`.${pre}-seo`);
      if (seo) {
        const first = seo.firstElementChild; const prev = seo.previousElementSibling;
        res.seoGap = prev ? Math.round(R(first).top - R(prev).bottom) : null; res.seoLeft = Math.round(R(first).left);
        res.title = !!q(`.${pre}-seo__t`);
        const body = q(`.${pre}-seo__p`) || seo.querySelector('p'); const legal = q(`.${pre}-legal p`) || q(`.${pre}-disc p`);
        if (body && legal) { res.bodyFont = getComputedStyle(body).fontFamily.split(',')[0]; res.legalFont = getComputedStyle(legal).fontFamily.split(',')[0]; res.bodyW = getComputedStyle(body).fontWeight; res.legalW = getComputedStyle(legal).fontWeight; res.legalSize = getComputedStyle(legal).fontSize; res.seoSizes = [...seo.querySelectorAll('h2,h3,p')].map((e) => getComputedStyle(e).fontSize).filter((v, i, a) => a.indexOf(v) === i); }
      }
      if (w === 1920) {
        const nm = q(`.${pre}-hero__nm`), tx = q(`.${pre}-hero__tx`);
        if (nm && tx) res.heroSame = Math.abs(R(nm).width - R(tx).width) < 2;
        if (nm) { const rg = document.createRange(); rg.selectNodeContents(nm); res.ruleShort = Math.round(Math.max(...[...rg.getClientRects()].map((x) => x.right)) - R(nm).right); }
        // blurry: stretched over 1.1x its file at 1920 (region files made at the frame size are 1.0 = sharp), counting crop overflow and cover scale
        // a texture under a near-opaque overlay (parent ::before/::after alpha >= 0.85, e.g. Blazer safety bg at 0.9) can't look blurry - skipped
        const veiled = (i) => ['::before', '::after'].some((ps) => { const m = (getComputedStyle(i.parentElement, ps).backgroundColor || '').match(/rgba\([^)]*,\s*([\d.]+)\)/); return !!m && Number(m[1]) >= 0.85; });
        res.blurry = [...document.images].filter((i) => { const r = R(i); if (r.width < 120 || !i.naturalWidth || i.closest('[data-clone]') || veiled(i) || (i.hasAttribute('data-texture') && i.getAttribute('alt') === '')) return false;
          const cs = getComputedStyle(i); let dw = r.width;
          if (cs.objectFit === 'cover') dw = Math.max(r.width, r.height * i.naturalWidth / i.naturalHeight);
          return dw / i.naturalWidth > 1.1; }).map((i) => (i.currentSrc || i.src).split('/').pop()).filter((v, k, arr) => arr.indexOf(v) === k);
        // a photo block touching a coloured band (Gladiator "Steadily Connected")
        const bg = (e) => { const c = getComputedStyle(e).backgroundColor; return c !== 'rgba(0, 0, 0, 0)' && c !== 'rgb(255, 255, 255)' && c !== 'transparent'; };
        res.touch = [];
        const walk = (el, d) => { const kids = [...el.children].filter((k) => R(k).height > 8 && getComputedStyle(k).display !== 'none');
          for (let k = 1; k < kids.length; k++) { const a = R(kids[k - 1]), c = R(kids[k]); const g = c.top - a.bottom;
            if (g >= -1 && g < 4 && kids[k - 1].querySelector('img') && bg(kids[k]) && parseFloat(getComputedStyle(kids[k]).borderTopLeftRadius) > 0 && !kids[k - 1].contains(kids[k]) && !kids[k].hasAttribute('data-joined'))
              res.touch.push(`${kids[k - 1].className.split(' ')[0]} -> ${kids[k].className.split(' ')[0]}`); }
          if (d < 3) kids.forEach((k) => walk(k, d + 1)); };
        walk(wrap, 0);
        // DISCLAIMERS vs ASTERISKS (user 2026-11-25 "go ahead with 1": known lessons QA still sent back - qa_feedback.md
        // "Asterisk only where a disclaimer backs it" + "Duplicate disclaimers"; QA 2026-11-24 Columbus GLB 250 / CPO:
        // "Please remove these disclaimers", "Add this disclaimer. *EPA estimated fuel economy ...")
        const box = q(`.${pre}-legal`) || q(`.${pre}-disc`);
        const discs = box ? [...box.querySelectorAll('p,li')].filter((e) => !e.querySelector('p,li')).map((e) => (e.innerText || '').replace(/\s+/g, ' ').trim()).filter(Boolean) : [];
        const hide = [box, ...wrap.querySelectorAll('[data-clone]')].filter(Boolean).map((e) => [e, e.style.display]);
        hide.forEach(([e]) => { e.style.display = 'none'; });
        const bodyTxt = wrap.innerText || '';
        hide.forEach(([e, d]) => { e.style.display = d; });
        const isLegal = box && (box.matches(`.${pre}-legal`) || discs.some((d) => /^[*†‡¹²³]/.test(d)));   // '-disc' can be a Discover/services section (Eagle Service Hub)
        if (isLegal) res.disc = { n: discs.length,
          // numbered footnotes (<sup>1</sup> in the copy and on the disclaimer) count like the * - Audi's Figma style, QA approved it on the RS Q8 (2026-12-10; false FIX on the A3, 2026-12-21)
          nums: [...box.querySelectorAll('sup')].filter((e) => /^\d{1,2}$/.test(e.textContent.trim()) && e.parentElement.textContent.trim().startsWith(e.textContent.trim())).map((e) => e.textContent.trim()),
          marks: [...wrap.querySelectorAll('sup')].filter((e) => !box.contains(e)).flatMap((e) => e.textContent.trim().split(/\s*,\s*/)), stars: (bodyTxt.match(/\*/g) || []).length,
          dup: discs.filter((d, i) => discs.findIndex((x) => x.toLowerCase() === d.toLowerCase()) !== i).map((d) => d.slice(0, 50)),
          mpg: /\bmpg\b|miles per gallon/i.test(bodyTxt), epa: discs.some((d) => /\bEPA\b/.test(d)) };
        // Mercedes-Benz: text in MB Corpo S Text (headings corpoacond), never Roboto (QA 2026-11-24 Columbus GLB 250 / CPO)
        res.roboto = [...wrap.querySelectorAll('h1,h2,h3,h4,h5,p,li,a,span,button,td,th,label')].filter((e) => e.offsetParent && (e.innerText || '').trim() && /roboto/i.test(getComputedStyle(e).fontFamily.split(',')[0])).length;
        // Mercedes-Benz of Alexandria E-Class 2026-11-25: (R) on every 4MATIC / PRE-SAFE / DISTRONIC, no colon in "Starting MSRP at", no numbered footnotes ("*1."); GLC SUV 2026-11-25: Apple CarPlay / Android Auto too; GLE Coupe 2026-11-25: Burmester / Dolby Atmos too
        const allTxt = wrap.innerText || '';
        res.mbr = [...new Set((allTxt.match(/\b(4MATIC|PRE-SAFE|DISTRONIC|Apple CarPlay|Android Auto|Burmester|Dolby Atmos)\b(?![\s\u00a0]*\u00ae)/g) || []))];
        // CDJR pages (QA Sierra CDJR Grand Wagoneer 2026-12-17, North Knox CDJR Brake and Rotor Service 2026-12-23; Uconnect: North Knox CDJR Electrical System Repair 2026-12-23): (R) on every Jeep / Mopar / Uconnect in text
        res.cdjrR = [...new Set((allTxt.match(/\b(Jeep|Mopar|Uconnect)\b(?![\s ]*®)/g) || []))];
        res.msrpColon = (allTxt.match(/MSRP at\s*:/gi) || []).length;
        // One Legacy Motors city pages 2026-12-08 (QA: "Change this to Mercedes-AMG"): never a bare "AMG" (text or alt)
        res.amg = ((allTxt + ' ' + [...wrap.querySelectorAll('img[alt]')].map((i) => i.alt).join(' ')).match(/(?<!Mercedes-)\bAMG\b(?![\s ]*®?[\s ]*(?:Line|Night|wheel|design|body|twin|styling|Performance|Track|Dynamic|\d{2}s\b))/gi) || []).length; // OEM package/part names (AMG 22s = AMG 22-inch wheels, GLS FWB 2026-12-10) (AMG Line, AMG Night Package, AMG wheels) stay - passed QA on the FWB GLC page
        // Mercedes-Benz of Fort Walton Beach 2027 GLA SUV Final MLP 2026-12-15 (QA: "Please remove this word" on "Mercedes-AMG GLA 35 SUV"): this dealer's trim-card names drop "Mercedes-" - bare AMG allowed there
        res.amgTrim = [...wrap.querySelectorAll('[class$="-trim__h"]')].reduce((n, e) => n + ((e.textContent || '').match(/(?<!Mercedes-)\bAMG\b/gi) || []).length, 0);
        res.fnum = discs.filter((d) => /^\*\s*\d+\.\s/.test(d)).map((d) => d.slice(0, 40));
      }
      // MOBILE QA points (user 2026-11-13: "specially in mobile preview since we always have a revision in that part")
      if (w === 390) {
        const R2 = (e) => e.getBoundingClientRect();
        // wide feature photos shown small on phones (Pacifica "Please zoom-in this image"): content photo wider than 2.5:1 that is not already a -m crop (Gladiator rule 2026-11-11)
        // data-whole = vehicle photo kept whole on purpose (Corvette mobile 2026-11-13 "Please zoom out this image": a crop cut the cars)
        // decorative texture (alt="") under a sibling scrim whose gradient never drops below 0.85 alpha (Mercedes-Benz of Columbus city pages
        // 2026-11-17: shortcut-panel texture behind a 0.855-0.95 scrim) is not a photo anyone reads - same idea as veiled() above
        const scrimmed = (i) => i.getAttribute('alt') === '' && [...i.parentElement.children].some((e) => { if (e === i) return false; const a = [...(getComputedStyle(e).backgroundImage || '').matchAll(/rgba\([^)]*,\s*([\d.]+)\)/g)].map((m) => Number(m[1])); return a.length > 0 && Math.min(...a) >= 0.85; });
        res.wide = [...document.querySelectorAll(`.${pre}-wrap img`)].filter((i) => { const r = R2(i); if (r.width < 250 || i.hasAttribute('data-whole') || scrimmed(i) || i.closest('[data-clone]') || i.closest(`.${pre}-hero__media`) || /gal/.test(i.className + (i.closest('[class*="gal"]') ? 'gal' : ''))) return false;
          const fr = (i.parentElement.tagName === 'PICTURE' ? i.parentElement.parentElement : i.parentElement).getBoundingClientRect(); return fr.height > 20 && fr.width / fr.height > 2.5 && !/-m\.webp/.test(i.currentSrc || i.src); })
          .map((i) => (i.currentSrc || i.src).split('/').pop()).filter((v, k, a) => a.indexOf(v) === k);
        // hero photo -> title gap (Ram 2500 "Please slightly reduce the spacing here"): about 20px
        const media = document.querySelector(`.${pre}-hero__media`), nm = document.querySelector(`.${pre}-hero__nm`);
        if (media && nm) { const rg = document.createRange(); rg.selectNodeContents(nm); const top = Math.min(...[...rg.getClientRects()].map((x) => x.top)); res.heroGap = Math.round(top - R2(media).bottom); }
        // blocks touching a coloured band on phones (Gladiator mobile "Kindly add some space here")
        const bg2 = (e) => { const c = getComputedStyle(e).backgroundColor; return c !== 'rgba(0, 0, 0, 0)' && c !== 'rgb(255, 255, 255)' && c !== 'transparent'; };
        res.mtouch = [];
        const walk2 = (el, d) => { const kids = [...el.children].filter((k) => R2(k).height > 8 && getComputedStyle(k).display !== 'none');
          for (let k = 1; k < kids.length; k++) { const a = R2(kids[k - 1]), c = R2(kids[k]); const g = c.top - a.bottom;
            if (g >= -1 && g < 8 && bg2(kids[k]) && !bg2(kids[k - 1]) && parseFloat(getComputedStyle(kids[k]).borderTopLeftRadius) > 0 && !kids[k - 1].contains(kids[k]) && !kids[k].hasAttribute('data-joined'))   // joined card (Figma 0 gap), same as the desktop check
              res.mtouch.push(`${kids[k - 1].className.split(' ')[0]} -> ${kids[k].className.split(' ')[0]}`); }
          if (d < 4) kids.forEach((k) => walk2(k, d + 1)); };
        walk2(wrap, 0);
        // collapsed cards on phones (BRZ Koeppel 2026-12-07 "Please reduce spacing here"): desktop flex:1 1 0 items in a phone column shrink to 0px - empty block, content gone
        res.mcollapsed = [...wrap.querySelectorAll('*')].filter((e) => { if (e.closest('[data-clone]') || e.children.length < 2) return false; const r = R2(e); if (r.height < 8) return false; const vis = [...e.children].filter((k) => getComputedStyle(k).display !== 'none' && getComputedStyle(k).position !== 'absolute'); return vis.length >= 2 && vis.every((k) => R2(k).height < 1 && k.textContent.trim()); })
          .map((e) => '.' + String(e.className).split(' ')[0]).filter((v, k, a) => a.indexOf(v) === k);
        // photo -> its card title on phones (Toyota CH-R FWB 2026-12-10 "Please add some space here": 8 white cards at 0px): under 8px = FIX
        res.mphototitle = [];
        wrap.querySelectorAll('img').forEach((im) => { if (im.closest('[data-clone]') || im.closest('[aria-hidden="true"]')) return;
          const nx = im.nextElementSibling; if (!nx || nx.tagName === 'IMG') return; const t = nx.querySelector('h2,h3,h4,p'); if (!t || !t.textContent.trim()) return;
          const a = R2(im), c = R2(t); if (a.height < 20 || c.height < 2 || a.width < 100) return; const g = c.top - a.bottom;
          if (g > -3 && g < 8) res.mphototitle.push(`"${t.textContent.trim().slice(0, 30)}" ${Math.round(g)}px`); });
        // button / link text spilling out of its box on phones (RAV4 FWB 2026-12-20 "make sure the space is the same in both sides": carousel NEXT -> ended 10px from the edge, its 44px button 20px): over 3px = FIX
        res.moverflow = [];
        { const rg = document.createRange(); wrap.querySelectorAll('button, a').forEach((e) => { if (e.closest('[data-clone]') || e.closest('[aria-hidden="true"]') || !e.textContent.trim()) return;
          const b = R2(e); if (b.width < 1) return; rg.selectNodeContents(e); const c = rg.getBoundingClientRect(); const o = Math.max(b.left - c.left, c.right - b.right);
          if (o > 3) res.moverflow.push(`"${e.textContent.trim().slice(0, 20)}" ${Math.round(o)}px`); }); }
        // heading -> content gap on phones (Blazer mobile 2026-11-13 "Reduce spacing here" on 8 heading gaps of 20-42px): keep about 12-16px
        res.hgap = [];
        wrap.querySelectorAll('h2').forEach((h) => { if (h.closest(`.${pre}-seo`) || h.closest(`.${pre}-hero`)) return;
          let g = /-head\b/.test(h.parentElement.className) ? h.parentElement : h; if (g === h && g.nextElementSibling && g.nextElementSibling.tagName === 'P') g = g.nextElementSibling;
          let n = g.nextElementSibling; while (n && getComputedStyle(n).display === 'contents') n = n.firstElementChild; // Trax gallery 2026-11-16: wrapper is display:contents on phones
          if (!n || R2(n).height < 8) return; const gap = Math.round(R2(n).top - R2(g).bottom);
          if (gap > 22) res.hgap.push(`"${h.innerText.trim().slice(0, 30)}" ${gap}px`); });
      }
      // hairline seam (user 2026-11-13, Durango): a photo box stacked edge-to-edge on a filled panel shows a 1px light line on
      // fractional-DPR phones unless the shared parent is filled with the panel colour (or the panel overlaps the photo by 1px).
      res.seams = [];
      if (w < 1025) document.querySelectorAll(`.${pre}-wrap img`).forEach((img) => {
        let m = img.parentElement.tagName === 'PICTURE' ? img.parentElement : img; while (m.parentElement && !m.nextElementSibling && !m.previousElementSibling) m = m.parentElement;
        const par = m.parentElement; if (!par || getComputedStyle(par).flexDirection !== 'column') return;
        [...par.children].forEach((n) => { if (n === m) return; const a = R(m), c = R(n), cs = getComputedStyle(n);
          if (cs.backgroundColor === 'rgba(0, 0, 0, 0)' || Math.abs(a.left - c.left) > 2) return;
          if (Math.abs(c.top - a.bottom) > 0.5) return;
          if (getComputedStyle(par).backgroundColor === 'rgba(0, 0, 0, 0)' && parseFloat(cs.marginTop) >= 0) res.seams.push(n.className.split(' ')[0] + ' / ' + (n.className.split(' ')[1] || '')); });
      });
      // missing space in a heading (user 2026-11-13, Huston CDJR: H2 "Why Davenport Drivers ChooseHuston CDJR" -> "Choose Huston").
      // innerText (not textContent) so a <br> counts as a break. Brand camel-case words are allowed: anything followed by
      // (R)/TM, my* apps (myBuick, myChevrolet), and the list below (add a brand word here if it shows up as a false FIX).
      const okCamel = /^(my[A-Z]\w*|CarPlay|ConnectedDrive|PreRunner|TrailSport|HondaLink|SofTex|OnStar|SiriusXM|eTorque|MyLink|LaneSense|ParkSense|ParkView|IntelliBeam|QuietTuning|WildPeak|BlueCruise|SmartWay|AutoStick|TowMax|MultiPro|PowerShift|DuraMax|EcoBoost|SelecTerrain|ProGrade|SafetySense|SmartSense|HondaSense|MaxCare|iPhone|YouTube|WiFi|McKinney|McAllen|DeSoto|LaGrange|DeKalb|SmartKey|ExpertSOLUTIONS|EyeSight|StarTex|DriverFocus|MySubaru|SubaruConnect|VinFast|ProPILOT|NissanConnect|TailorFit|FrontLoader)$/;
      res.glued = []; res.caps = [];
      if (w === 1920) wrap.querySelectorAll('h1,h2,h3,h4').forEach((h) => {
        const t = h.innerText.replace(/\s+/g, ' ').trim();
        const bad = [...t.matchAll(/[A-Za-z]*[a-z]{2}[A-Z][A-Za-z]*(?![A-Za-z])(.?)/g)].filter((m) => !/[®™℠]/.test(m[1]) && !okCamel.test(m[0].replace(/[^A-Za-z]$/, ''))).map((m) => m[0].replace(/[^A-Za-z]$/, ''))
          .concat(t.replace(/\b[A-Za-z0-9-]+\.(?:com|net|org|gov)\b/gi, '').match(/[a-z][.,!?:;][A-Za-z]/g) || []);   // a domain name (Cars.com, fueleconomy.gov) is not a missing space (2027 VW Tiguan, Bayside VW, 2026-12-29)
        // block spans joined with no space in the source (QA Durango 2026-11-14: H1 "2027 DODGE DURANGOAvon Park, FL"):
        // innerText shows them on two lines, so also read the source text with <br> as a space and compare word joins.
        const cl = h.cloneNode(true); cl.querySelectorAll('br').forEach((b) => b.replaceWith(' '));
        const src = cl.textContent.replace(/\s+/g, ' ').trim();
        [...h.querySelectorAll('span,b,strong,em,a')].filter((el) => !/(^|\s)\w+-lc(\s|$)/.test(el.className)).forEach((el) => { const nx = el.nextSibling, pv = el.previousSibling;   // <p>-lc = case-keeping span inside one brand word (eTrunk, myGMC under CSS uppercase; Hummer EV 2026-12-22)
          const glue = (a, b) => /[A-Za-z0-9.,]$/.test(a) && /^[A-Za-z0-9]/.test(b);
          if (nx && glue(el.textContent, nx.textContent)) bad.push(`${el.textContent.trim().split(' ').pop()}|${nx.textContent.trim().split(' ')[0]}`);
          if (pv && pv.nodeType === 3 && glue(pv.textContent, el.textContent)) bad.push(`${pv.textContent.trim().split(' ').pop()}|${el.textContent.trim().split(' ')[0]}`); });
        if (bad.length) res.glued.push(`${h.tagName} "${src}" (${[...new Set(bad)].join(', ')})`);
        // ALL-CAPS heading text in the source (user 2026-11-14, Durango: "use normal text styling for headings, then just use
        // CSS to make it uppercase"). Reads textContent, so CSS text-transform does not hide it. Acronyms/brand caps allowed below.
        const okCaps = /^(IQL|AKG|GR|HPD|NISMO|FLEX|PRO|SPORT|PHEV|NACS|RAV|ACTIV|HEMI|AWD|FWD|RWD|SRT|LED|SUV|SUVS|MSRP|CDJR|GMC|RAM|USB|GPS|EPA|MPG|BMW|AMG|SRX|XLT|LTZ|RST|ZR2|TRX|EV|AT4|HD|LB|CPO|VIN|APR|ADAS|RV|SXT|GTS|TPMS|NHTSA|IIHS|II|III|IV|VI|HP|DOHC|SOHC|CVT|GLC|GLE|GLS|GLA|GLB|CLA|CLE|EQS|EQE|EQB|MBUX|HVAC|SEL|XRT|SLE|SLT|DRW|SRW|CGI|CARE|TFT|HDMI|CMBS|RDM|ACC|LKAS|TSR|BSI|TRONIC|DISTRONIC|DYNAMIC|SELECT|ECO|STX|SYNC|BLIS|FX4|XL|AEB|FLEXBED|DIY|MODE|BOXER|SUBARU|BRZ|STI|DNA|WRX|ZC15|TORSEN|IONIQ|KONA|HTRAC|OTA|XSE|XLE|JBL|DRL|SOS|AESA|RAEB|ALCA|ESA|RTL|MOLLE|TRD|TNGA|AUX|FORCE|MAX|SR5|PCS|DRCC|LDA|LTA|RSA|AHB|PDA|BSM|RCTA|MTS|SDM|MTM|TSS|HUD|MMI|TFSI|TDI|OEM|ACE|PRO|SKYACTIV|SCCA|SVRA|BBS|KPC)$/;  // SCCA, SVRA (racing bodies), BBS (wheel brand), KPC (Kinematic Posture Control) 2026-12-30, 2027 Mazda MX-5 Miata; SKYACTIV 2026-12-30 (Mazda engine-tech brand, written in caps by Mazda: SKYACTIV®-G, 2027 Mazda3 Sedan); PRO 2026-12-28 (Nissan trim code PRO-4X / PRO-X, 2027 Nissan Frontier - trim codes keep caps); OEM added 2026-12-22 (North Knox OEM Recall Service: acronym, not shouting); ACE 2026-12-28 (Honda Advanced Compatibility Engineering, 2027 Honda Pilot)
        // "(FCA)" = an acronym in brackets after its full name keeps its caps (Santa Fe 2026-11-20); "(HDA 2)" with a version number too, IONIQ = Hyundai model spelling (Ioniq 5, 2026-11-26)
        const caps = (src.replace(/\([A-Z][A-Z0-9]{1,6}(?: \d)?\)/g, '').replace(/\bIQ\.DRIVE\b/g, '').match(/\b[A-Z][A-Z'’]{2,}\b/g) || []).filter((x) => !okCaps.test(x.replace(/['’]/g, '')));
        if (caps.length) res.caps.push(`${h.tagName} "${src.slice(0, 60)}" (${caps.slice(0, 4).join(', ')})`); });
      // same gap above every section label (QA Encore GX 2026-11-16: "make sure the spacing here is aligned with other" -
      // Exterior/Safety sat 40 under a CTA bar, the other sections 60). Unfilled sections only (bands have their own padding).
      if (w >= 1024) { const filled = (e) => { for (let a = e; a && a !== wrap; a = a.parentElement) { if (getComputedStyle(a).backgroundColor !== 'rgba(0, 0, 0, 0)') return true; } return false; };
        res.kgap = [...wrap.querySelectorAll(`.${pre}-kicker`)].map((k) => { let s = k; while (s.parentElement && s.parentElement !== wrap && !s.previousElementSibling) s = s.parentElement;
          const pv = s.previousElementSibling; if (!pv || filled(s) || R(pv).height < 8 || getComputedStyle(pv).position === 'absolute') return null;
          const gap = Math.round(R(k).top - R(pv).bottom); if (gap < 0) return null;
          return [k.textContent.trim().slice(0, 20), gap, pv.classList.contains(`${pre}-cta`)]; }).filter(Boolean);
        // a lone last card in a 2+ column grid sits centred (QA Encore GX 2026-11-16: "Center this" on the 7th feature card)
        res.lone = [];
        wrap.querySelectorAll('*').forEach((g) => { const cs = getComputedStyle(g); if (!(cs.display === 'grid' || (cs.display === 'flex' && cs.flexWrap === 'wrap'))) return;
          const kids = [...g.children].filter((k) => getComputedStyle(k).display !== 'none' && R(k).height > 8); if (kids.length < 3) return;
          // also a SHORT last row (2 cards under rows of 3 - QA Hummer EV Pickup 2026-12-22: "Please center this two" on the spec cards)
          const L = R(kids[kids.length - 1]), G = R(g); if (L.width > G.width * 0.8) return;
          const row = kids.filter((k) => Math.abs(R(k).top - L.top) < 3), top0 = R(kids[0]).top, row0 = kids.filter((k) => Math.abs(R(k).top - top0) < 3);
          if (row0.length < 2 || row.length >= row0.length || Math.abs(L.top - top0) < 3) return;
          const l = R(row[0]).left - G.left, r = G.right - R(row[row.length - 1]).right; if (Math.abs(l - r) > 8) res.lone.push(`${g.className.split(' ')[0]} (last row of ${row.length}: ${Math.round(l)}px from the left, ${Math.round(r)}px from the right)`); }); }
      // "&" left at the end (or start) of a heading line (QA 2026-11-16, Encore GX + Envision + Trax mobile: "Put the Build & down" /
      // "Add this word below" - '2026 Buick Envision Build &' / 'Price'). A phrase like "Build & Price" must stay on one line.
      if (w === 390 || w === 1024) {
        res.amp = [...wrap.querySelectorAll('h1,h2,h3,h4')].filter((h) => h.getClientRects().length && !h.closest('[data-clone]')).map((h) => {
          const tw = document.createTreeWalker(h, NodeFilter.SHOW_TEXT); const toks = []; let n;
          while ((n = tw.nextNode())) { const re = /\S+/g; let m; while ((m = re.exec(n.data))) { const rg = document.createRange(); rg.setStart(n, m.index); rg.setEnd(n, m.index + m[0].length); const b = rg.getClientRects()[0]; if (b) toks.push({ t: m[0], top: Math.round(b.top) }); } }
          for (let k = 0; k < toks.length; k++) { if (toks[k].t !== '&') continue; const a = toks[k - 1], c = toks[k + 1];
            // short = 2 words or fewer on one side ("Build & Price") -> FIX; a break around "&" in a long title -> CHECK only
            if ((a && Math.abs(a.top - toks[k].top) > 3) || (c && Math.abs(c.top - toks[k].top) > 3)) return { t: h.textContent.trim().replace(/\s+/g, ' ').slice(0, 60), s: k <= 2 || toks.length - 1 - k <= 2 }; }
          return null; }).filter(Boolean);
      }
      // ---- spacing checks (user 2026-11-20: "fewer pages sent back by QA" - QA Auburn / Columbus city pages 2026-11-17:
      // "Kindly move this content downward to center it", "Add spacing here", "Kindly reduce the spacing here"; Trax / Encore GX:
      // "Shift this downward so it will be centered", "Center the image"). CHECK lines only until they prove themselves.
      const visE = (e) => { const cs = getComputedStyle(e); if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity === 0) return false; const r = R(e); return r.width > 2 && r.height > 2; };
      const solid = (e) => { const cs = getComputedStyle(e); const c = cs.backgroundColor;
        return (c !== 'rgba(0, 0, 0, 0)' && c !== 'transparent' && c !== 'rgb(255, 255, 255)') || cs.backgroundImage !== 'none' || /^(IMG|PICTURE|VIDEO|svg|IFRAME|CANVAS)$/i.test(e.tagName) || parseFloat(cs.borderTopWidth) + parseFloat(cs.borderBottomWidth) > 0 && cs.borderTopStyle !== 'none'; };
      // the visible "ink" of an element: its own box when it is filled (photo, band, button), else the union of what is inside it
      const ink = (e, d = 0) => { if (!visE(e)) return null; if (solid(e) || d > 12) { const r = R(e); return { top: r.top, bottom: r.bottom }; }
        let top = Infinity, bottom = -Infinity; const layered = [];
        for (const n of e.childNodes) { let b = null;
          if (n.nodeType === 1 && ['absolute', 'fixed'].includes(getComputedStyle(n).position)) { layered.push(n); if (!n.matches('img,picture,video')) continue; }
          if (n.nodeType === 3 && n.data.trim()) { const rg = document.createRange(); rg.selectNodeContents(n); const rs = [...rg.getClientRects()].filter((x) => x.height > 0); if (rs.length) b = { top: Math.min(...rs.map((x) => x.top)), bottom: Math.max(...rs.map((x) => x.bottom)) }; }
          else if (n.nodeType === 1) b = ink(n, d + 1);
          if (b) { top = Math.min(top, b.top); bottom = Math.max(bottom, b.bottom); } }
        if (top === Infinity) layered.forEach((n) => { const b = ink(n, d + 1); if (b) { top = Math.min(top, b.top); bottom = Math.max(bottom, b.bottom); } });
        return top === Infinity ? null : { top, bottom }; };
      const label = (e) => { const h = e.querySelector('h1,h2,h3,h4,p'); return ((h ? h.innerText : e.innerText) || e.className.split(' ')[0] || e.tagName).replace(/\s+/g, ' ').trim().slice(0, 34); };
      // 1. text beside a photo not centred (the shorter one should sit in the middle of the taller one)
      res.offc = [];
      if (w === 1920) wrap.querySelectorAll('*').forEach((g) => { const cs = getComputedStyle(g);
        if (!((cs.display.includes('flex') && !cs.flexDirection.startsWith('column')) || cs.display.includes('grid'))) return;
        const kids = [...g.children].filter(visE); if (kids.length < 2 || kids.length > 4) return;
        const media = (e) => { const im = e.matches('img,picture,video') ? e : e.querySelector('img,video'); if (!im || !visE(im)) return false; const ri = R(im), re = R(e); return ri.width * ri.height > re.width * re.height * 0.5; };
        const texty = (e) => !media(e) && (e.innerText || '').trim().length > 30;
        for (let k = 1; k < kids.length; k++) { const A = kids[k - 1], B = kids[k], ra = R(A), rb = R(B);
          if (rb.left < ra.right - 2) continue;   // wrapped onto a new line, not side by side
          if (Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top) < Math.min(ra.height, rb.height) * 0.5) continue;
          let M, T; if (media(A) && texty(B)) { M = A; T = B; } else if (media(B) && texty(A)) { M = B; T = A; } else continue;
          const m = ink(M), t = ink(T); if (!m || !t) continue;
          const big = m.bottom - m.top >= t.bottom - t.top ? m : t, sm = big === m ? t : m, diff = (big.bottom - big.top) - (sm.bottom - sm.top);
          if (diff < 40) continue;
          const tg = Math.round(sm.top - big.top), bg_ = Math.round(big.bottom - sm.bottom);
          if (big === m && tg <= 6 && bg_ >= 40) res.offc.push(`"${label(T)}" text ${Math.max(0, tg)}px from the top, ${bg_}px from the bottom`); } });
      return res; }, w);
    if (r.err) { out.push('SKIP ' + r.err); await ctx.close(); break; }
      // (R)/TM size (user 2026-11-25: "slightly increase the size so that it will be visible dont make it too large but dont make
      // it too small"): wrapped symbol = about 0.7 of the text around it (OK from 0.6 / 12px, max 22px needed, up to 0.75)
      if (r.tm && r.tm.bad.length) out.push(`FIX ${r.tm.bad.length} of ${r.tm.n} ®/™ symbol(s) the wrong size @${w} - run python -I "<toolkit>/tools/tm_fix.py" "<project folder>" (sizes the (R) like the live Mercedes-Benz of Alexandria GLS page, in every copy incl. the CSS inside the HTML field): ${r.tm.bad.slice(0, 4).join('; ')}`);
      else if (r.tm && r.tm.n) out.push(`OK  ®/™ size @${w} (${r.tm.n})`);
    // dealer preferences: label / headline gaps, price wording, (R) words, font (user, 2026-12-21) - values in _mlp-toolkit/dealer_prefs.json
    if (w === 1920) { if (dealerChecks) { try { out.push(...await dealerChecks(p, dir)); } catch (e) { out.push('CHECK dealer checks did not run: ' + e.message.split('\n')[0]); } } else out.push('CHECK dealer checks did not run: tools/qa/dealer_checks.js missing or broken'); }
    const fr = FIG && (w === 1920 ? FIG.desktop : w === 390 ? FIG.mobile : null);
    if (fr) { const c = await figCompare(p, fr, w);
      if (c && c.n) out.push(c.off.length ? `CHECK spacing vs Figma @${w} (${c.off.length} of ${c.n} spots off - match the Figma unless QA asked otherwise): ${c.off.slice(0, 5).map((x) => `above "${x.t}" ${x.pg}px, Figma ${x.fg}px`).join('; ')}${c.off.length > 5 ? ' (+' + (c.off.length - 5) + ' more)' : ''}` : `OK  spacing matches the Figma @${w} (${c.n} spots compared)`); }
    if (r.amp) { const fx = r.amp.filter((x) => x.s), ck = r.amp.filter((x) => !x.s);
      out.push(fx.length ? `FIX "&" splits a short phrase across lines @${w} (QA: "Put the Build & down") - keep it together (e.g. wrap "Build & Price" in a nowrap span or break before it): ${fx.slice(0, 4).map((x) => x.t).join('; ')}` : `OK  no short "&" phrase split in headings @${w}`);
      if (ck.length) out.push(`CHECK "&" at a line break in a long heading @${w} (fine if it reads well): ${ck.slice(0, 4).map((x) => x.t).join('; ')}`); }
    // Wrapped label with a text underline = one underline per line (QA Sentra FMC 2026-12-08: "Please fix this") - labels use border-bottom
    if (w < 1025) { const ul = await p.evaluate(() => [...document.querySelectorAll('body *')].filter((e) => { if (e.closest('a')) return false; const t = (e.textContent || '').trim(); if (!t || t.length > 90) return false; const cs = getComputedStyle(e); if (!/underline/.test(cs.textDecorationLine) || cs.display === 'none') return false; const rg = document.createRange(); rg.selectNodeContents(e); return new Set([...rg.getClientRects()].filter((x) => x.width > 1).map((x) => Math.round(x.top))).size > 1; }).map((e) => (e.textContent || '').trim().slice(0, 50))).catch(() => []);
      out.push(ul.length ? `FIX wrapped label with one underline per line @${w} (QA Sentra: "Please fix this") - use border-bottom on an inline-block box + a phone <br class="x-mbr"> at the break: ${ul.slice(0, 4).join('; ')}` : `OK  no wrapped text-underline labels @${w}`); }
    // A button resting in another colour than its siblings = the Figma's HOVER state copied as a rest style (user rule
    // Drive Philly Kia 2026-10-28, MB Fort Walton Beach 2026-11-24; CAME BACK 2027 Toyota C-HR, Toyota of FWB 2026-12-09:
    // "why you keep on copying it? and not making it into hover effect?"). All rest in the siblings' colour; the odd colour is the shared hover.
    if (w === 1920) { await p.mouse.move(0, 0); const odd = await p.evaluate(() => { const res = []; const grp = new Map();
      document.querySelectorAll('a[class*="btn"], a[class*="cta"], button[class*="btn"]').forEach((a) => { if (!a.offsetWidth) return; const k = a.parentElement; if (!grp.has(k)) grp.set(k, []); grp.get(k).push(a); });
      grp.forEach((list) => { if (list.length < 2) return; const bg = list.map((a) => getComputedStyle(a).backgroundColor); const cnt = {}; bg.forEach((c) => { cnt[c] = (cnt[c] || 0) + 1; }); const main = Object.keys(cnt).sort((x, y) => cnt[y] - cnt[x])[0];
        if (cnt[main] === list.length || (list.length === 2 && Object.keys(cnt).length === 2)) { if (list.length === 2 && Object.keys(cnt).length === 2) res.push('CHECK2 ' + list.map((a, i) => a.textContent.trim() + ' ' + bg[i]).join(' / ')); return; }
        list.forEach((a, i) => { if (bg[i] !== main) res.push(`"${a.textContent.trim().slice(0, 30)}" ${bg[i]} vs ${main}`); }); });
      return res; }).catch(() => []);
      const fx = odd.filter((x) => !x.startsWith('CHECK2')), ck = odd.filter((x) => x.startsWith('CHECK2')).map((x) => x.slice(7));
      out.push(fx.length ? `FIX button rests in a different colour from its siblings (that is the Figma HOVER - every button rests in the main colour, the odd colour becomes the hover for all; user 2026-10-28/11-24/12-09): ${fx.slice(0, 6).join('; ')}` : 'OK  sibling buttons share one rest colour');
      if (ck.length) out.push(`CHECK pair of buttons in two colours - hover state copied from the Figma? ${ck.slice(0, 3).join('; ')}`); }
    // project.json "mlp_top_gap" (design px at 1920, desktop only) = a gap QA asked for on that page (Wray Ford Maverick
    // 2026-11-26: "Please slightly reduce the spacing here" above the MLP content -> 40); tablet/phone keep the left-margin rule.
    let qaGap = null; try { const v = JSON.parse(fs.readFileSync(path.join(dir, 'project.json'), 'utf8')).mlp_top_gap; if (v && w > 1024) qaGap = Math.round(v * w / 1920); } catch (e) { /* none */ }
    if (r.seoGap !== undefined && r.seoGap !== null) out.push(qaGap !== null ? (Math.abs(r.seoGap - qaGap) <= 3 ? `OK  MLP top margin = QA's ${qaGap}px at ${w} (project.json mlp_top_gap)` : `FIX MLP top margin at ${w}: ${r.seoGap}px but QA asked for ${qaGap}px (project.json mlp_top_gap)`) : Math.abs(r.seoGap - r.seoLeft) <= 3 ? `OK  MLP top margin = left margin at ${w} (${r.seoGap}px)` : `FIX MLP top margin at ${w}: ${r.seoGap}px but left margin ${r.seoLeft}px`);
    if (r.legalSize) out.push(r.seoSizes.length === 1 && r.seoSizes[0] === r.legalSize ? `OK  MLP content font size = disclaimer (${r.legalSize}) @${w}` : `FIX MLP content font size ${r.seoSizes.join('/')} vs disclaimer ${r.legalSize} @${w} (user 2026-11-13: always the same size)`);
    if (w === 390) {
      if (r.wide) out.push(r.wide.length ? `FIX mobile zoom: wide photos shown small on phones (>2.5:1) - add a 2.15:1 to 3:2 -m crop around the subject: ${r.wide.slice(0, 6).join(', ')}` : 'OK  no wide photos shown small on phones');
      // Phone hero box shape copied from a sibling page (MB FWB GLS 2026-12-15: box 1625/871 from the GLC, photo 1364x647 -> car nose cut)
      const hc = await p.evaluate(() => { const im = [...document.querySelectorAll('[class*="hero"] img')].find((i) => i.offsetWidth > 200 && i.naturalWidth); if (!im) return null; const cs = getComputedStyle(im); if (cs.objectFit !== 'cover') return null; const b = im.getBoundingClientRect(), box = b.width / b.height, nat = im.naturalWidth / im.naturalHeight; return { box: box.toFixed(3), nat: nat.toFixed(3), lost: Math.round(Math.abs(1 - Math.min(box, nat) / Math.max(box, nat)) * 100), src: (im.currentSrc || '').split('/').pop() }; }).catch(() => null);
      if (hc) out.push(hc.lost > 6 ? `CHECK mobile hero photo cropped ${hc.lost}% by its box (box ${hc.box}:1, ${hc.src} ${hc.nat}:1) - a box ratio copied from a sibling page cuts the car; set the phone box to this photo's width/height` : `OK  mobile hero photo shown whole (${hc.lost}% crop)`);
      if (r.heroGap !== undefined) out.push(r.heroGap > 26 ? `FIX mobile hero: photo to title is ${r.heroGap}px (keep about 20px)` : `OK  mobile hero photo to title ${r.heroGap}px`);
      if (r.hgap) out.push(r.hgap.length ? `CHECK mobile heading-to-content gap over 22px (QA Blazer: "Reduce spacing here"; keep 12-16px): ${r.hgap.slice(0, 6).join('; ')}` : 'OK  mobile heading-to-content gaps');
      if (r.moverflow) out.push(r.moverflow.length ? `FIX mobile: button/link text spills out of its box (QA RAV4: "make sure the space is the same in both sides") - width:auto / flex on phones: ${r.moverflow.slice(0, 6).join('; ')}` : 'OK  no button text spilling out of its box on phones');
      if (r.mphototitle) out.push(r.mphototitle.length ? `FIX mobile: card title touching its photo (QA CH-R: "Please add some space here") - padding-top 20px on the text box on phones: ${r.mphototitle.slice(0, 6).join('; ')}` : 'OK  photo -> card title space on phones');
      if (r.mcollapsed) out.push(r.mcollapsed.length ? `FIX mobile: cards collapsed to 0px height (empty gap, content missing) - give the items flex:0 0 auto on phones: ${r.mcollapsed.slice(0, 4).join(', ')}` : 'OK  no collapsed cards on phones');
      if (r.mtouch) out.push(r.mtouch.length ? `FIX mobile spacing: block touching a coloured band (add 20px): ${[...new Set(r.mtouch)].slice(0, 4).join('; ')}` : 'OK  no block touching a band on phones');
    }
    if (r.kgap && r.kgap.some((x) => x[2]) && r.kgap.some((x) => !x[2])) { const v = r.kgap.filter((x) => !x[2]).map((x) => x[1]); const mode = v.sort((a, c) => v.filter((y) => y === c).length - v.filter((y) => y === a).length)[0];
      const off = r.kgap.filter((x) => x[2] && Math.abs(x[1] - mode) > 4); out.push(off.length ? `CHECK section label after a CTA bar @${w}: ${off.map((x) => x[0] + ' ' + x[1] + 'px').join(', ')} vs ${mode}px above the other labels (QA Encore GX / Trax: "make sure the spacing here is aligned with other", "shift this downward")` : `OK  labels after CTA bars have the usual gap @${w} (${mode}px)`); }
    if (r.lone) out.push(r.lone.length ? `CHECK lone last card not centred @${w} (QA Encore GX: "Center this"): ${r.lone.slice(0, 4).join('; ')}` : `OK  lone last cards centred @${w}`);
    if (r.offc) out.push(r.offc.length ? `CHECK not centred beside its photo @${w} (QA Auburn: "move this content downward to center it" - centre it unless the Figma has it at the top): ${[...new Set(r.offc)].slice(0, 4).join('; ')}${r.offc.length > 4 ? ' (+' + (r.offc.length - 4) + ' more)' : ''}` : `OK  text and photos centred side by side @${w}`);
    if (r.seams && w < 1025) out.push(r.seams.length ? `FIX hairline seam risk @${w} (photo stacked on a panel with an unfilled parent): ${[...new Set(r.seams)].join('; ')} - give the parent the panel colour + overflow:hidden + radius, panel margin-top:-1px` : `OK  no photo/panel hairline seam @${w}`);
    if (w === 1920) {
      if (r.title !== undefined) out.push(r.title ? 'OK  MLP content title' : 'CHECK MLP content title missing (add it if the content doc has a title)');
      if (r.bodyFont) out.push(r.bodyFont === r.legalFont ? 'OK  disclaimer font = MLP content font' : `CHECK disclaimer font ${r.legalFont} vs MLP content ${r.bodyFont} (QA asked for the same font on Durango)`);
      // QA 2026-11-13 (Pacifica, Ram 2500, Cherokee, Gladiator): "change the font style of the disclaimers to match the MLP content" = weight too (Light 300 vs Regular 400)
      if (r.bodyW) out.push(r.bodyW === r.legalW ? 'OK  disclaimer weight = MLP content weight' : `FIX disclaimer font weight ${r.legalW} vs MLP content ${r.bodyW} (QA: same font style)`);
      if (r.ruleShort !== undefined) out.push(r.ruleShort > 2 ? `FIX hero rule ends ${r.ruleShort}px before the end of the title (QA Ram 2500: the line must match the full title)` : 'OK  hero rule reaches the end of the title');
      if (r.heroSame !== undefined) out.push(r.heroSame ? 'CHECK hero: the name rule spans the whole text box (template value) - compare the hero with the Figma' : 'OK  hero name box narrower than the text box');
      out.push(r.blurry.length ? `FIX blurry (stretched >1.1x) at 1920 (${r.blurry.length}): ${r.blurry.slice(0, 8).join(', ')}${r.blurry.length > 8 ? ' ...' : ''}` : 'OK  no blurry images at 1920');
      out.push(r.touch.length ? `FIX no space between photo and band: ${[...new Set(r.touch)].join('; ')}` : 'OK  no photo touching a band');
      out.push(r.glued.length ? `FIX missing space in heading (QA Huston CDJR: "ChooseHuston" -> "Choose Huston"): ${r.glued.slice(0, 6).join('; ')}` : 'OK  no missing spaces in headings');
      if (r.disc) { const d = r.disc;
        const lost = d.nums.filter((x) => !d.marks.includes(x));
        if (d.n && d.nums.length === d.n) out.push(lost.length ? `FIX numbered disclaimer(s) ${lost.join(', ')} with no matching number in the copy - add the number to the claim or remove the disclaimer` : `OK  ${d.n} numbered disclaimers, each with its number in the copy`);
        else if (d.n && !d.stars) out.push(`FIX ${d.n} disclaimer(s) but no * anywhere in the copy - QA removes disclaimers nothing points to (Columbus GLB 250 / CPO 2026-11-24): put the * on each claim the disclaimer backs, or remove the disclaimer`);
        else if (d.stars && !d.n) out.push('FIX * in the copy but no disclaimer list - add the disclaimer for each * or remove the *');
        else if (d.n > d.stars) out.push(`CHECK ${d.n} disclaimers but only ${d.stars} * in the copy - each disclaimer needs a claim with a * on the page, remove the others (QA Columbus 2026-11-24: "Please remove these disclaimers")`);
        else if (d.n) out.push(`OK  ${d.n} disclaimers, ${d.stars} * in the copy`);
        if (d.n) out.push(d.dup.length ? `FIX duplicate disclaimer(s): ${d.dup.join('; ')}` : 'OK  no duplicate disclaimers');
        if (d.mpg) out.push(d.epa ? 'OK  MPG shown + EPA disclaimer' : 'FIX MPG shown but no EPA disclaimer - add "*EPA estimated fuel economy. Compare the estimated mpg to the estimated mpg of other vehicles. You may get different mileage depending on how fast you drive, weather conditions and trip length. Your actual highway mileage will probably be less than the highway estimate." and a * on the MPG (QA Columbus GLB 250, 2026-11-24)'); }
      if (/mercedes/i.test(dir) && r.mbr) out.push(r.mbr.length ? `FIX Mercedes-Benz page: registered mark missing on ${r.mbr.join(', ')} - add ® to every instance in text (headings, copy, disclaimers; not alt) (QA Alexandria E-Class 2026-11-25)` : 'OK  ® on every 4MATIC / PRE-SAFE / DISTRONIC / Apple CarPlay / Android Auto / Burmester / Dolby Atmos');
      if (/[\\/]MLP[\\/]/i.test(dir) && /cdjr|chrysler|dodge|jeep|\bram\b/i.test(dir) && r.cdjrR) out.push(r.cdjrR.length ? `FIX CDJR page: registered mark missing on ${r.cdjrR.join(', ')} - add ® to every instance in text (headings, copy, disclaimers; not alt/aria/URLs) (QA North Knox CDJR Brake and Rotor Service 2026-12-23: "add a registered trademark symbol to all instances of Jeep")` : 'OK  ® on every Jeep / Mopar / Uconnect');
      if (r.msrpColon !== undefined) out.push(r.msrpColon ? `FIX ${r.msrpColon} price label(s) "Starting MSRP at:" - remove the colon (QA Alexandria E-Class 2026-11-25: "Remove the colon in the trim prices")` : 'OK  no colon after "MSRP at"');
      if (r.amg && /Fort Walton Beach/i.test(dir) && /mercedes/i.test(dir)) r.amg -= (r.amgTrim || 0);
      if (r.amg) out.push(`FIX ${r.amg} bare "AMG" in text/alt - write "Mercedes-AMG" (QA One Legacy Motors city pages 2026-12-08: "Change this to Mercedes-AMG")`);
      if (r.fnum && r.fnum.length) out.push(`FIX numbered footnote in the disclaimers - drop the number after the * (QA Alexandria E-Class 2026-11-25: "Remove this number"): ${r.fnum.join('; ')}`);
      // ANY page: fonts come from the Figma (user 2026-11-25: "the AI ... kept on using Roboto font ... always use the font that
      // the figma design uses"). Figma fonts = figma/layout.json "fonts" (or figma/node.json). Roboto on the page while the
      // Figma has no Roboto = FIX, unless project.json "font_subs" names Roboto as the noted stand-in for a proprietary font.
      { let ff = (FIG && FIG.fonts) || null;
        if (!ff) { try { ff = [...new Set([...fs.readFileSync(path.join(dir, 'figma', 'node.json'), 'utf8').matchAll(/"fontFamily"\s*:\s*"([^"]+)"/g)].map((m) => m[1]))]; } catch (e) { ff = null; } }
        let subs = ''; try { subs = JSON.stringify(JSON.parse(fs.readFileSync(path.join(dir, 'project.json'), 'utf8')).font_subs || ''); } catch (e) { /* none */ }
        if (/SET-FIGMA-FONT/.test(css)) out.push('FIX page font is still the SET-FIGMA-FONT placeholder - use the Figma font (project.json "font")');
        if (ff && ff.length && r.roboto !== undefined && !/mercedes/i.test(dir)) {
          if (r.roboto && !ff.some((f) => /roboto/i.test(f)) && !/roboto/i.test(subs)) out.push(`FIX ${r.roboto} text element(s) in Roboto but the Figma uses ${ff.join(', ')} - use the Figma font (a proprietary one gets the closest web font, noted in project.json "font_subs" + the tracker note)`);
          else out.push(`OK  fonts per Figma (${ff.join(', ')})`); } }
      if (/mercedes/i.test(dir) && r.roboto !== undefined) out.push(r.roboto ? `FIX Mercedes-Benz page: ${r.roboto} text element(s) in Roboto - use MB Corpo S Text for body text (headings corpoacond), never Roboto (QA Columbus GLB 250 / CPO 2026-11-24)` : 'OK  no Roboto on this Mercedes-Benz page');
      // ANY page: arrows are drawn, not typed (user 2026-11-25, Mercedes-Benz of Alexandria Battery Replacement: "the arrow from figma and the
      // arrow in our page is not the same"). Brand fonts (MB Corpo S Text, ...) have no U+2192, so a typed arrow falls back to Arial's
      // long thin arrow while Figma draws its own fallback. Use an inline SVG measured from the Figma render (stroke = currentColor).
      { let src = ''; try { src = fs.readFileSync(path.join(dir, 'preview.html'), 'utf8'); } catch (e) { /* none */ }
        const txt = src.replace(/<style[\s\S]*?<\/style>/gi, ' ').replace(/<script[\s\S]*?<\/script>/gi, ' ').replace(/<[^>]+>/g, ' ');
        const hits = (txt.match(/&(rarr|larr|raquo|rsaquo|laquo|lsaquo);|&#(8594|8592|187|8250|10132|10140);|[←-⇿➔-➿»›]/g) || []);
        if (src) out.push(hits.length ? `FIX ${hits.length} arrow character(s) typed as text (${[...new Set(hits)].join(' ')}) - draw the Figma arrow as an inline SVG (measure it from the Figma render: width, height, stroke), the page font has no arrow glyph so it falls back to a different-looking one` : 'OK  no typed arrow characters');
        // full-width JS fit: margin-left from getBoundingClientRect().left must add pageXOffset, or a resize while the (DDC 960px
        // desktop) site is scrolled sideways pushes the page off-screen = blank phone view (QA Parks Lincoln Nautilus 2026-12-15)
        const js = (src.match(/<script[\s\S]*?<\/script>/gi) || []).join('\n');
        if (/getBoundingClientRect\(\)\.left/.test(js) && /margin-left/.test(js)) out.push(/pageXOffset|scrollX/.test(js) ? 'OK  full-width fit adds the sideways scroll (pageXOffset)' : 'FIX full-width JS fit reads getBoundingClientRect().left without pageXOffset - add (pageXOffset > 0 ? pageXOffset : 0), clamp 0 > left to 0 and skip when 200 > clientWidth (a resize while scrolled sideways blanks the phone view)');
        // footnote digits glued to a word ("BlueCruise127 allows") - QA "Please remove these numbers" (Parks Lincoln Nautilus 2026-12-15)
        const fn = (txt.match(/[A-Za-z][a-z]{2,}(?:&reg;|&trade;|®|™)?[0-9]{1,3}(?=[ ,.;:])/g) || []).filter((m) => !/^(?:Model|Series|Class|Gen|Level|Stage|Type|Version|Wave|Gold|Silver|Platinum)[0-9]/.test(m));
        if (src) out.push(fn.length ? `FIX ${fn.length} footnote number(s) glued to a word (${[...new Set(fn)].slice(0, 6).join(', ')}) - OEM footnote digits copied as text: remove them (or "*" when a disclaimer backs it)` : 'OK  no footnote digits glued to words'); }
      out.push(r.caps.length ? `FIX ALL-CAPS heading text (${r.caps.length}) - write Title Case in the HTML, uppercase via CSS text-transform (user 2026-11-14): ${r.caps.slice(0, 6).join('; ')}` : 'OK  heading text is not typed in ALL CAPS');
    }
    await ctx.close();
  }
  return out;
}

// ---- spacing vs Figma (user 2026-11-20: "lets proceed with figma key"). figma/layout.json is saved by tools/figma_layout.py with the
// user's own Figma key (no Claude tokens). Each text that appears exactly once on the page and once in the Figma is matched, and the
// space above it (to the nearest thing above that is not its own background) is compared, scaled to the page width.
async function figCompare(p, frame, w) {
  return p.evaluate(({ frame, w }) => {
    const wrap = document.querySelector('[class$="-wrap"]'); if (!wrap) return null;
    const R = (e) => e.getBoundingClientRect();
    const key = (s) => (s || '').toLowerCase().replace(/[^a-z0-9]+/g, '').slice(0, 60);
    const visE = (e) => { const cs = getComputedStyle(e); return cs.display !== 'none' && cs.visibility !== 'hidden' && +cs.opacity > 0.02 && R(e).width > 1 && R(e).height > 1; };
    const filled = (e) => { const cs = getComputedStyle(e), c = cs.backgroundColor;
      return (c !== 'rgba(0, 0, 0, 0)' && c !== 'transparent' && c !== 'rgb(255, 255, 255)') || cs.backgroundImage !== 'none' || /^(IMG|VIDEO|svg|IFRAME|CANVAS)$/i.test(e.tagName); };
    // page texts: elements that hold their own text; boxes: those texts + photos + filled boxes
    const texts = [], boxes = [];
    wrap.querySelectorAll('*').forEach((e) => { if (!visE(e) || e.closest('[data-clone]')) return;
      const own = [...e.childNodes].filter((n) => n.nodeType === 3 && n.data.trim()).length > 0;
      const r = R(e);
      if (own) { const rg = document.createRange(); rg.selectNodeContents(e); const rs = [...rg.getClientRects()].filter((x) => x.width > 0);
        const x1 = rs.length ? Math.min(...rs.map((x) => x.left)) : r.left, x2 = rs.length ? Math.max(...rs.map((x) => x.right)) : r.right;
        const b = { el: e, x: x1, w: x2 - x1, y: r.top + scrollY, h: r.height };
        if (!['inline', 'inline-block'].includes(getComputedStyle(e).display) || /^H[1-6]$/.test(e.tagName)) texts.push({ ...b, k: key(e.innerText) });
        boxes.push(b); }
      else if (filled(e)) boxes.push({ el: e, x: r.left, w: r.width, y: r.top + scrollY, h: r.height }); });
    const gapAbove = (t) => { let best = null;
      for (const b of boxes) { if (b.el === t.el || b.el.contains(t.el) || t.el.contains(b.el)) continue;
        if (b.y + b.h > t.y + 2 || Math.min(t.x + t.w, b.x + b.w) - Math.max(t.x, b.x) <= 0) continue;
        if (b.x <= t.x && b.y <= t.y && b.x + b.w >= t.x + t.w && b.y + b.h >= t.y + t.h) continue;
        best = best === null ? b.y + b.h : Math.max(best, b.y + b.h); }
      return best === null ? null : t.y - best; };
    const cnt = (arr) => arr.reduce((m, k) => (m[k] = (m[k] || 0) + 1, m), {});
    const pc = cnt(texts.map((t) => t.k)), fc = cnt(frame.texts.map((t) => key(t.t)));
    const scale = R(wrap).width / frame.w;
    const rows = [];
    // left out on purpose (2026-11-20 test on 38 pages): the dealer vehicle carousel / sliders / galleries (standard blocks, not
    // drawn per page), disclaimers, and gaps QA's own 20px rhythm sets tighter than the Figma (QA-approved pages do that)
    const skipBlock = (e) => { for (let a = e; a && a !== wrap; a = a.parentElement) { const c = typeof a.className === 'string' ? a.className : '';
      if (/carousel|slider|swiper|(^|[-_\s])gal(lery)?($|[-_\s])|-legal|-disc/.test(c)) return true;
      // the dealer vehicle carousel ("<pre>-car" with arrows/dots); a "-car" block without them is the page's own cards (Helms rh-car)
      if (/-car($|\s)/.test(c) && a.querySelector('[class*="__dot"],[class*="__arrow"],[class*="__nav"]')) return true; } return false; };
    const wrapW = R(wrap).width;
    const cardTop = (e) => { for (let a = e.parentElement; a && a !== wrap; a = a.parentElement) { const cs = getComputedStyle(a), c = cs.backgroundColor;
      if (((c !== 'rgba(0, 0, 0, 0)' && c !== 'transparent') || cs.boxShadow !== 'none') && R(a).width < wrapW * 0.8) return R(a).top + scrollY; } return null; };
    for (const t of texts) { if (t.k.length < 6 || pc[t.k] !== 1 || fc[t.k] !== 1) continue;
      if (skipBlock(t.el) || /^[*†‡¹²³]/.test((t.el.innerText || '').trim())) continue;
      const f = frame.texts.find((x) => key(x.t) === t.k); if (f.gap === null || f.gap < 0) continue;
      const pg = gapAbove(t); if (pg === null || pg < 0) continue;
      const fg = f.gap * scale; if (fg > 400 || pg > 600) continue;   // very tall gaps = layout changes (sliders, galleries), not spacing
      if (pg >= 14 && pg <= 26 && fg > pg) continue;   // QA's 20px rhythm ("tighten spacing") beats the Figma
      // rulebook D1/D2 (user, 2026-12-09): gaps over 60 design-px are tightened on purpose (40 after a CTA bar) - not a finding
      if (fg > 60 && pg >= 14 && pg <= 62 && pg < fg) continue;
      // a title inside a coloured card (narrower than the section): its space is the card padding, and the Figma side measures
      // to a node outside the card - comparing them gave false alarms (Civic Hatchback rulebook trial, 2026-12-10)
      const ct = cardTop(t.el); if (ct !== null && pg > t.y - ct + 1) continue;
      const diff = pg - fg; rows.push({ t: (t.el.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 34), pg: Math.round(pg), fg: Math.round(fg), off: Math.abs(diff) >= Math.max(16, fg * 0.35) }); }
    return { n: rows.length, off: rows.filter((r) => r.off) };
  }, { frame, w });
}

// Every sweep leaves its result in <project>/qa/qa-sweep.json, so the tracker's QA badge also counts the check Claude ran
// during the build (user, 2026-12-18: "I thought its already got qa when being built"). preview_mtime / rules say which
// page file and which rules it checked (seconds, same as the tracker's own record).
function saveResult(dir, lines) {
  try {
    const file = path.join(dir, 'preview.html');
    if (!fs.existsSync(file) || lines.some((l) => /^(ERROR|SKIP)/.test(l))) return;
    const res = lines.filter((l) => /^(OK|FIX)/.test(l));
    if (!res.length) return;
    const rules = Math.max(...['qa_sweep.js', 'final_mobile_check.js'].map((n) => path.join(__dirname, n))
      .filter((f) => fs.existsSync(f)).map((f) => Math.floor(fs.statSync(f).mtimeMs / 1000)));
    const d = new Date(), z = (x) => String(x).padStart(2, '0');
    const out = { at: `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())} ${z(d.getHours())}:${z(d.getMinutes())}:${z(d.getSeconds())}`,
      mtime: Math.floor(fs.statSync(file).mtimeMs / 1000), rules, checked: res.length,
      fixes: res.filter((l) => l.startsWith('FIX')).map((l) => l.slice(3).trim()) };
    fs.mkdirSync(path.join(dir, 'qa'), { recursive: true });
    fs.writeFileSync(path.join(dir, 'qa', 'qa-sweep.json'), JSON.stringify(out, null, 1));
  } catch (e) { /* the result file is a convenience - never fail the sweep over it */ }
}

(async () => {
  const b = await chromium.launch({ channel: 'msedge' });
  for (const dir of process.argv.slice(2)) {
    let lines; try { lines = await sweep(b, dir); } catch (e) { lines = ['ERROR ' + e.message.split('\n')[0]]; }
    console.log(`== ${path.basename(path.dirname(dir))} / ${path.basename(dir)}`); lines.forEach((l) => console.log('   ' + l));
    saveResult(dir, lines);
  }
  await b.close();
})();
