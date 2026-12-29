/* New look - dark glass (user, 2026-12-16: "include all of them and apply it").
   Loaded after the tracker's own script. It keeps every screen, button and rule of the tracker and only changes the
   frame: a glass top bar (Home / Pages / Pipeline / Blogs / More), group pills under it, a new Home, glass styling.
   The only look since 2026-12-17 (user: "lets remove the classic look") - no switch any more.
   The 7 points the user approved: 1 Pipeline + More hold every other screen; 2 the Claude card shows the queue (Build
   first on top) and the running page's % + step + extra pages; 3 Your turn grouped by dealer; 4 QA revisions on Home and
   Ready to post split revisions / new; 5 rows keep their buttons (the tracker's own screens and page panel are used);
   6 smaller clock; 7 Classic / New look switch. */
(function () {
  const KEY = "mlpLook";
  const isGlass = window.isGlass = () => true;   // Classic removed 2026-12-17
  const P = {
    home: '<path d="M3 11 12 4l9 7"/><path d="M5 10v10h14V10"/>',
    pages: '<rect x="4" y="3" width="16" height="18" rx="2.5"/><path d="M8 8h8M8 12h8M8 16h5"/>',
    pipe: '<rect x="3" y="4" width="5" height="16" rx="1.5"/><rect x="10" y="4" width="5" height="10" rx="1.5"/><rect x="17" y="4" width="4" height="13" rx="1.5"/>',
    pen: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
    dots: '<circle cx="5" cy="12" r="1.3" fill="currentColor"/><circle cx="12" cy="12" r="1.3" fill="currentColor"/><circle cx="19" cy="12" r="1.3" fill="currentColor"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>', right: '<path d="m9 6 6 6-6 6"/>',
    moon: '<path d="M21 13A9 9 0 1 1 11 3a7 7 0 0 0 10 10Z"/>', check: '<path d="m5 12 5 5L20 7"/>',
    play: '<path d="M7 4v16l13-8Z" fill="currentColor" stroke="none"/>', swap: '<path d="M4 7h13l-3-3M20 17H7l3 3"/>',
  };
  const ic = (n, st) => `<svg viewBox="0 0 24 24" style="width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round;flex:none;${st || ""}">${P[n]}</svg>`;
  const SIDE = ["approved", "assigned", "golive", "blogs", "seo", "seoaudit", "teamrev", "qareport", "calendar", "activity", "help", "settings"];
  const GROUP = { pipe: ["assigned", "approved", "golive", "teamrev"], blogs: ["blogs", "seo"], more: ["seoaudit", "qareport", "calendar", "activity", "help", "settings"] };
  const work = () => TABS.filter(t => t[0] !== "dash" && !SIDE.includes(t[0])).map(t => t[0]);
  const groupOf = k => k === "dash" ? "home" : work().includes(k) ? "pages" : Object.keys(GROUP).find(g => GROUP[g].includes(k)) || "home";
  const LAST = { pages: "all", pipe: "assigned", blogs: "blogs", more: "settings" };
  const label = k => { const t = TABS.find(x => x[0] === k); return t ? String(t[1]).replace(/^[^A-Za-z0-9]+/, "") : k; };
  const items = () => ((D && D.state && D.state.items) || []);
  function count(k) {
    try {
      const st = (D && D.state) || {}, t = TABS.find(x => x[0] === k);
      if (k === "notstarted") return nsCount();
      if (t && t[2]) return tabCount(k);
      if (k === "approved") return (st.approved || []).length;
      if (k === "assigned" && ASG) return asgCount();
      if (k === "golive" && ASG) return liveCount() || "";
      if (k === "blogs" && BLOGS) return BLOGS.your_turn || "";
      if (k === "seo" && typeof SEO !== "undefined" && SEO) return SEO.to_review || "";
      if (k === "teamrev" && typeof TREV !== "undefined") return (TREV ? trevOpen().length : 0) + teamOpen().length || "";
    } catch (e) { }
    return "";
  }
  const youN = () => items().filter(i => ["post", "postrev", "you"].includes(stageOf(i))).length;
  const revN = () => items().filter(i => i.claude === "Revision needed").length;

  // ---- top bar
  let MORE = false;
  function dock() {
    const e = document.getElementById("gdock"); if (!e) return;
    const g = groupOf(tab), bl = BLOGS && BLOGS.your_turn, y = youN();
    const B = (k, i, l, badge, cls) => `<button class="${g === k ? "on" : ""}" title="${l}" onclick="glassGo('${k}')">${ic(i, "width:17px;height:17px")}<span class="lb">${l}</span>${badge ? `<span class="b ${cls || ""}">${badge}</span>` : ""}</button>`;
    e.innerHTML = B("home", "home", "Home") + B("pages", "pages", "Pages", y, "y") + B("pipe", "pipe", "Pipeline", count("assigned")) + B("blogs", "pen", "Blogs", bl) +
      `<button class="${g === "more" ? "on" : ""}" title="More" onclick="event.stopPropagation();glassMore()">${ic("dots", "width:17px;height:17px")}<span class="lb">More</span></button>
       <div id="gmore" class="gl${MORE ? " on" : ""}" onclick="event.stopPropagation()">${GROUP.more.map(k => `<button class="${tab === k ? "on" : ""}" onclick="glassMore(0);go('${k}')">${label(k)}${count(k) !== "" ? ` <span style="margin-left:auto;font-size:11.5px;opacity:.6">${count(k)}</span>` : ""}</button>`).join("")}</div>`;
  }
  window.glassMore = v => { MORE = v === undefined ? !MORE : !!v; dock(); };
  window.glassGo = g => { MORE = false; if (g === "home") return go("dash"); if (g === "more") { MORE = true; return dock(); } go(LAST[g] || (g === "pages" ? "all" : GROUP[g][0])); };
  addEventListener("click", () => { if (MORE) { MORE = false; dock(); } });

  // ---- group pills + search under the bar
  function sub() {
    const e = document.getElementById("gsub"); if (!e) return;
    const g = groupOf(tab);
    if (g === "home") { e.innerHTML = ""; return; }
    LAST[g] = tab;
    let ks = g === "pages" ? work() : GROUP[g];
    if (g === "pages") ks = ks.filter(k => k === tab || !FOLD.includes(k) || count(k));   // empty fold-away tabs stay hidden, like the Classic look
    const pill = k => { const n = count(k), hot = (k === "notstarted" && revN()) || (k === "post" && n); return `<button class="${tab === k ? "on" : ""}${n === 0 ? " zero" : ""}" onclick="go('${k}')">${label(k)}${n !== "" ? `<span class="n${hot ? " hot" : ""}">${n}</span>` : ""}</button>`; };
    const keep = document.activeElement && document.activeElement.id === "gq", pos = keep ? document.activeElement.selectionStart : 0;
    e.innerHTML = `<div class="gseg gl">${ks.map(pill).join("")}</div>` + (g === "more" && ["help", "settings"].includes(tab) ? "" :
      `<label class="gfind gl" for="gq">${ic("search")}<input id="gq" placeholder="Search dealer, MLP, notes..." value="${esc(q)}" autocomplete="off" oninput="searchIn(this)"></label>`);
    if (keep) { const n = document.getElementById("gq"); if (n) { n.focus(); n.setSelectionRange(pos, pos); } }
  }

  // ---- Home
  const HUES = [[262, 60], [320, 55], [20, 62], [200, 45], [150, 40], [45, 65], [290, 45], [350, 55], [180, 40], [230, 50]];
  const hsh = s => [...String(s)].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7);
  const ini = d => String(d || "?").replace(/[^A-Za-z0-9 ]/g, " ").split(/\s+/).filter(w => w && !/^(of|the|and)$/i.test(w)).slice(0, 2).map(w => w[0].toUpperCase()).join("") || "?";
  const av = d => { const [h, c] = HUES[hsh(d) % HUES.length]; return `<span class="av" style="background:linear-gradient(140deg,hsla(${h},${c}%,62%,.55),hsla(${h},${c}%,40%,.25))" title="${esc(d)}">${esc(ini(d))}</span>`; };
  const lateDays = i => i.days_left != null && i.days_left < 0 && !WAITING.includes(i.status) ? -i.days_left : 0;
  const duePill = i => { const l = lateDays(i); if (l) return `<span class="pill p-late d">${l}d late</span>`; if (i.days_left === 0) return `<span class="pill p-you d">today</span>`; return i.due ? `<span class="pill">${esc(fmtDate(i.due))}</span>` : ""; };
  const shortName = p => String(p || "").replace(/^.*? - /, "");
  window.glassDealer = d => { q = d; go("all"); };

  function claudeCard() {
    const j = JOBST || {}, run = j.proc_running && j.claude, pr = j.pct || null, lanes = ((j.lane2 && j.lane2.lanes) || []);
    const Q = (typeof claudeQueue === "function" ? claudeQueue() : []);
    const cur = run ? Q.find(i => (j.page && j.page === i.dealer + " - " + i.mlp) || String(i.subitem_id) === String(j.sid)) : null;
    const rest = Q.filter(i => i !== cur && !lanes.some(l => String(l.sid) === String(i.subitem_id))).slice(0, 5);
    const fl = typeof firstList === "function" ? firstList() : [];
    const isRev = i => i.claude === "Revision needed" || (i.revisions && i.status === "Needs Revision");
    const qi = i => `<li onclick="openItem(${+i.subitem_id})">${fl.length && firstRank(i.dealer) < fl.length ? "⭐" : ""}<span class="k${isRev(i) ? " rev" : ""}">${isRev(i) ? "Revision" : i.type === "City Page" ? "City" : "New"}</span><span class="el" style="flex:1">${esc(i.dealer)} – ${esc(i.mlp)}</span>${duePill(i)}</li>`;
    const left = run
      ? `<div class="ring" style="--p:${pr ? pr.pct : 0}"><b>${pr ? pr.pct : 0}<span style="font-size:14px;opacity:.6">%</span></b></div>
         <div style="flex:1;min-width:0"><div class="wh" style="margin-bottom:8px"><span class="pill p-ok d">Claude is working</span>${j.queue ? `<span class="xs">page ${j.queue.pos} of ${j.queue.total}</span>` : ""}</div>
          <div class="cl2" style="font:400 21px/1.3 var(--g-d)">${esc(cur ? cur.mlp : shortName(j.page) || (typeof blogQ === "function" && blogQ() ? blogQ().cms + " blogs" : "Starting"))}</div>
          <div class="s el" style="margin-top:4px">${esc(cur ? cur.dealer : String(j.page || "").split(" - ")[0])}${j.unit === "blog" ? " · blog" : j.unit === "fix" ? " · revision" : ""}</div>
          <div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:12px"><span class="pill p-cl d">${esc(pr ? pr.label : "Starting")}</span>${lanes.map(l => `<span class="pill${l.paused ? " p-you" : ""}" title="Extra page building at the same time">${l.paused ? "⏸ " : ""}${esc(shortName(l.page))}${l.pct ? " " + l.pct.pct + "%" : ""}</span>`).join("")}</div>
          <div class="xs" style="margin-top:10px;display:flex;gap:10px;align-items:center">${typeof mins === "function" ? esc(mins(j.started)) : ""}${j.tokens && typeof fmtTok === "function" ? " · " + fmtTok((j.tokens.input || 0) + (j.tokens.output || 0) + (j.tokens.cache_write || 0)) + " tokens" : ""}<button class="go" onclick="toggleLog()" title="What Claude is doing, step by step">Log${ic("right", "width:12px;height:12px")}</button></div></div>`
      : `<div class="ring" style="--p:0;--c:rgba(255,255,255,.3)"><b style="color:var(--g-m)">${ic("moon", "width:26px;height:26px")}</b></div>
         <div style="flex:1;min-width:0"><div style="font:300 23px var(--g-d)">Claude is resting</div>
          <div class="s" style="margin-top:6px">${Q.length ? `${Q.length} page${Q.length === 1 ? "" : "s"} in the queue.` : "The queue is empty."}</div>
          ${Q.length ? `<div style="display:flex;gap:8px;margin-top:14px"><button class="gbtn" onclick="run('start')">${ic("play", "width:13px;height:13px")}Start the queue</button><button class="gbtn alt" onclick="go('notstarted')" title="Pick which dealers Claude builds first">⭐ Build first</button></div>` : ""}</div>`;
    return `<section class="w gl wide" style="grid-column:span 2;display:flex;gap:26px;align-items:center;flex-wrap:wrap">
      <div style="display:flex;gap:24px;align-items:center;flex:1 1 360px;min-width:0">${left}</div>
      <div style="flex:1 1 300px;min-width:0;border-left:1px solid var(--g-bd2);padding-left:22px">
       <div class="wh" style="margin-bottom:6px">Next up${fl.length ? `<span class="xs">⭐ first: ${esc(fl.join(", "))}</span>` : ""}<button class="go" onclick="go('notstarted')">Queue${ic("right", "width:13px;height:13px")}</button></div>
       ${rest.length ? `<ul class="q">${rest.map(qi).join("")}</ul>` : `<div class="xs" style="padding:8px 0">Nothing else in Claude's queue ✓</div>`}</div></section>`;
  }

  function glassHome() {
    const it = items(), st = (D && D.state) || {}, now = new Date(), hr = now.getHours();
    const first = (st.owner || "").split(/\s+/)[0], late = it.filter(i => lateDays(i));
    const you = it.filter(i => ["post", "postrev", "you"].includes(stageOf(i)));
    const postRev = it.filter(i => stageOf(i) === "postrev").length, postNew = it.filter(i => stageOf(i) === "post").length;
    // 3: your turn grouped by dealer
    const g = {}; you.forEach(i => (g[i.dealer] = g[i.dealer] || []).push(i));
    const dealers = Object.entries(g).map(([d, ps]) => ({ d, ps, late: Math.max(0, ...ps.map(lateDays)), city: ps.filter(i => i.type === "City Page").length }))
      .sort((a, b) => b.late - a.late || b.ps.length - a.ps.length || a.d.localeCompare(b.d));
    const drow = x => { const mlp = x.ps.length - x.city, parts = [x.city ? `${x.city} city page${x.city > 1 ? "s" : ""}` : "", mlp ? `${mlp} MLP${mlp > 1 ? "s" : ""}` : ""].filter(Boolean).join(" · ");
      return `<div class="it" onclick='glassDealer(${JSON.stringify(x.d).replace(/'/g, "&#39;")})'>${av(x.d)}<div class="x"><div class="t el">${esc(x.d)}</div><div class="xs el">${parts}</div></div>${x.late ? `<span class="pill p-late d">${x.late}d late</span>` : ""}</div>`; };
    // 4: QA revisions
    const revs = it.filter(i => i.claude === "Revision needed"), working = it.filter(i => i.claude === "Claude working on it" && (i.revisions || i.status === "Needs Revision"));
    const rrow = i => `<div class="it" onclick="openItem(${+i.subitem_id})">${av(i.dealer)}<div class="x"><div class="t el">${esc(i.mlp)}</div><div class="xs el">${esc(i.dealer)}</div></div>${duePill(i)}</div>`;
    // blogs
    const bl = []; ((BLOGS && BLOGS.dealers) || []).forEach(d => { (d.blogs || []).filter(b => b.turn && !b.hold).forEach(b => bl.push({ t: b.title || b.name, d: d.name, pub: b.pub, built: 1 }));
      (d.upcoming || []).filter(x => x.turn && !x.hold).forEach(x => bl.push({ t: x.name, d: d.name, pub: x.date, built: 0 })); });
    bl.sort((a, b) => String(a.pub || "9").localeCompare(String(b.pub || "9")));
    const today = ymd(new Date());
    // system
    const u = (LIVE && LIVE.claude_usage) || (D && D.claude_usage) || {}, ram = Math.round(LIVE && LIVE.ram != null ? LIVE.ram : ((JOBST || {}).lane2 || {}).ram || 0);
    const col = v => v >= 85 ? "var(--g-late)" : v >= 65 ? "var(--g-you)" : "var(--g-ok)";
    const gauge = (v, l, k) => `<div style="text-align:center"><div class="ring sm" data-live="${k}" style="--p:${v};--c:${col(v)}"><b>${v}%</b></div><div class="xs" style="margin-top:6px">${l}</div></div>`;
    const wk = ymd(weekStart()), ap = st.approved || [], apW = ap.filter(a => String(a.first_seen_approved || "") >= wk).length;
    const withQa = it.filter(i => stageOf(i) === "qa").length;
    const h = `<div class="gh">
     <section class="w gl" style="display:flex;flex-direction:column;gap:14px">
      <div style="display:flex;align-items:baseline;gap:10px"><span style="font:200 46px/1 var(--g-d);letter-spacing:-.03em">${now.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" }).replace(/ ?[AP]M/, "")}</span><span class="s">${hr < 12 ? "AM" : "PM"} · ${now.toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric" })}</span></div>
      <div><div style="font:300 19px/1.3 var(--g-d)">${hr < 12 && hr >= 5 ? "Good morning" : hr < 18 && hr >= 12 ? "Good afternoon" : "Good evening"}${first ? ", " + esc(first) : ""}.</div>
       <div class="s" style="margin-top:4px">${you.length ? `<b style="color:var(--g-you);font-weight:500">${you.length} page${you.length > 1 ? "s" : ""}</b> wait for you${late.length ? `, <b style="color:var(--g-late);font-weight:500">${late.length} late</b>` : ""}.` : "Nothing waits for you ✓"}</div></div>
      <div style="display:flex;justify-content:${u.five_hour ? "space-between" : "space-evenly"};gap:6px;border-top:1px solid var(--g-bd2);padding-top:14px">${u.five_hour ? gauge(Math.round(u.five_hour.used || 0), "Claude 5-hour", "u5") : ""}${gauge(Math.round((u.seven_day || {}).used || 0), "Claude weekly", "u7")}${gauge(ram, "PC memory", "ram")}</div>
     </section>
     ${claudeCard()}
     <section class="w gl"><div class="wh">Your turn<button class="go" onclick="go('post')">See all${ic("right", "width:13px;height:13px")}</button></div>
      <div class="split"><div onclick="go('post')" title="Claude fixed them - QA is waiting, post these first"><b style="color:var(--g-late)">${postRev}</b><span class="xs">revisions to post</span></div><div onclick="go('post')" title="New pages, first time to post"><b style="color:var(--g-you)">${postNew}</b><span class="xs">new pages to post</span></div></div>
      ${dealers.slice(0, 4).map(drow).join("") || `<div class="empty">${ic("check")}All clear</div>`}${dealers.length > 4 ? `<div class="xs" style="margin-top:6px">+ ${dealers.length - 4} more dealer${dealers.length - 4 > 1 ? "s" : ""}</div>` : ""}</section>
     <section class="w gl"><div class="wh">QA revisions<button class="go" onclick="go('revision')">See all${ic("right", "width:13px;height:13px")}</button></div>
      <div class="mid" style="color:${revs.length ? "var(--g-late)" : "var(--g-ok)"}">${revs.length}</div><div class="xs" style="margin:6px 0 12px">${revs.length ? "waiting for Claude" : "none waiting for Claude"}${working.length ? ` · ${working.length} being fixed now` : ""}${postRev ? ` · ${postRev} fixed, to post` : ""}</div>
      ${revs.slice(0, 3).map(rrow).join("") || `<div class="empty">${ic("check")}No QA revisions</div>`}</section>
     <section class="w gl"><div class="wh">Blogs to post<button class="go" onclick="go('blogs')">See all${ic("right", "width:13px;height:13px")}</button></div>
      <div class="mid">${BLOGS ? bl.length : "…"}</div><div class="xs" style="margin:6px 0 12px">${BLOGS ? `${bl.filter(x => x.built).length} built and ready · ${bl.filter(x => !x.built).length} not built` : "Reading the blogs folder and monday..."}</div>
      ${bl.slice(0, 3).map(x => `<div class="it" onclick="go('blogs')">${av(x.d)}<div class="x"><div class="t el">${esc(x.t)}</div><div class="xs el">${esc(x.d)}${x.built ? " · built" : ""}</div></div>${x.pub ? `<span class="pill${x.pub < today ? " p-late" : ""}">${esc(fmtDate(x.pub))}</span>` : ""}</div>`).join("") || (BLOGS ? `<div class="empty">${ic("check")}No blogs waiting</div>` : "")}
      <div style="display:flex;gap:18px;border-top:1px solid var(--g-bd2);padding-top:12px;margin-top:10px"><div><span style="font:300 22px var(--g-d);color:var(--g-ok)">${apW}</span> <span class="xs">approved this week</span></div><div><span style="font:300 22px var(--g-d);color:var(--g-qa)">${withQa}</span> <span class="xs">with QA</span></div></div></section>
    </div>`;
    const v = document.getElementById("view"); if (v && v.dataset.gh !== h) { v.innerHTML = h; v.dataset.gh = h; }
  }

  // ---- hooks into the tracker's own functions
  // ===== light glass (user 2026-12-19): Settings > Look = Dark / Light / Auto (Auto follows Windows / Mac), saved per browser
  const LOOKK = "mlpGlass";
  const lookPick = () => { try { const v = localStorage.getItem(LOOKK); return v === "light" || v === "auto" ? v : "dark"; } catch (e) { return "dark"; } };
  const isLight = window.glassLight = () => { const v = lookPick(); return v === "light" || (v === "auto" && !matchMedia("(prefers-color-scheme: dark)").matches); };
  function apply() {
    const on = isGlass(), r = document.documentElement, lt = on && isLight();
    r.classList.toggle("glass", on);
    r.classList.toggle("glight", lt);
    if (on) r.dataset.theme = lt ? "light" : "dark";
    turnColours();
  }
  window.setGlassLook = function (v) {
    try { localStorage.setItem(LOOKK, v); } catch (e) { }
    apply(); const vw = document.getElementById("view"); if (vw) delete vw.dataset.gh;
    if (tab === "settings") lookBox(); else if (D) render();
  };
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { if (lookPick() === "auto") setGlassLook("auto"); });
  function lookBox() {
    const st = document.getElementById("settings"); if (!st) return;
    let b = document.getElementById("glookbox");
    if (!b) { b = document.createElement("div"); b.className = "sbox"; b.id = "glookbox"; st.prepend(b); }
    const v = lookPick(), bt = (k, l) => `<button type="button" class="${v === k ? "on" : ""}" onclick="setGlassLook('${k}')">${l}</button>`;
    b.innerHTML = `<h2>Look</h2><p class="hint">Dark or light glass. Auto follows your Windows / Mac setting. Saved in this browser only.</p>
      <div class="glook">${bt("dark", "☾ Dark")}${bt("light", "☀ Light")}${bt("auto", "◐ Auto")}</div>`;
  }

  const _applyTheme = window.applyTheme;
  if (_applyTheme) window.applyTheme = applyTheme = function () { _applyTheme(); apply(); };
  const _dash = dashView;
  dashView = function () { if (isGlass()) { const n = document.getElementById("nownext"); if (n) n.style.display = "none"; return glassHome(); } const v = document.getElementById("view"); if (v) delete v.dataset.gh; return _dash(); };
  const _render = render;
  // the top bar fits the window: add gf1..gf5 one at a time until nothing sticks out (any monitor, any zoom)
  // steps, tried in order; the first that fits wins. gf1 = no title text, gfa = Ask Claude as an icon + tighter buttons,
  // gfd = menu groups as icons, gf4 = controls on a 2nd row (labels come back if they fit), gf5 = controls may wrap
  const FIT = ["gf1", "gfa", "gfd", "gf4", "gf5"];
  const STEPS = [[], ["gf1"], ["gf1", "gfa"], ["gf1", "gfa", "gfd"], ["gf1", "gf4"], ["gf1", "gfa", "gf4"], ["gf1", "gfa", "gfd", "gf4"], ["gf1", "gfa", "gfd", "gf4", "gf5"]];
  function wrapLabels() {
    const h1 = document.querySelector("body>header h1");
    if (h1 && !h1.querySelector(".htxt")) [...h1.childNodes].forEach(n => { if (n.nodeType === 3 && n.textContent.trim()) { const s = document.createElement("span"); s.className = "htxt"; s.textContent = n.textContent; n.replaceWith(s); } });
    const a = document.getElementById("bAsk");
    if (a && !a.querySelector(".alb")) [...a.childNodes].forEach(n => { if (n.nodeType === 3 && n.textContent.trim()) { const s = document.createElement("span"); s.className = "alb"; s.textContent = n.textContent; n.replaceWith(s); } });
  }
  let fitting = false;
  function fit() {
    const r = document.documentElement, hd = document.querySelector("body>header");
    if (!hd || fitting) return; fitting = true;
    FIT.forEach(c => r.classList.remove(c));
    if (isGlass()) { wrapLabels();
      const over = () => hd.scrollWidth > hd.clientWidth + 1 || [...hd.children].some(e => e.offsetWidth && e.getBoundingClientRect().right > hd.clientWidth + 1);
      for (const st of STEPS) { FIT.forEach(c => r.classList.toggle(c, st.includes(c))); if (!over()) break; }
      r.style.setProperty("--g-hh", hd.offsetHeight + "px"); }
    fitting = false;
  }
  window.glassFit = fit;
  let fitT = 0; const fitSoon = () => { cancelAnimationFrame(fitT); fitT = requestAnimationFrame(fit); };
  window.addEventListener("resize", fitSoon);
  if (window.ResizeObserver) { const ro = new ResizeObserver(fitSoon); const watchHd = () => { const c = document.querySelector("body>header .ctl"); if (c) ro.observe(c); }; watchHd(); }
  render = function () { _render(); if (isGlass()) { dock(); sub(); } fit(); };
  const _showJob = showJob;
  showJob = function (j) { _showJob(j); if (isGlass()) { dock(); if (tab === "dash" && D && !document.body.classList.contains("dopen")) glassHome(); } };
  const _nn = showNowNext;   // the Claude card replaces the NOW / NEXT line on Home
  showNowNext = function () { _nn(); const n = document.getElementById("nownext"); if (!n || !isGlass()) return; if (tab === "dash" || !n.querySelector(".lab.upd")) n.style.display = "none"; };
  const _settings = settingsView;
  // (the Classic look switch was removed 2026-12-17; Settings › Look is back 2026-12-19 for dark / light glass)
  settingsView = async function () { const r = await _settings.apply(this, arguments); lookBox(); return r; };

  // ===== less on screen (user 2026-12-16: "include all of them and apply it" - my 6 suggestions after the calm colours)
  // 1 one main button per row (the rest behind ⋯) · 2 blogs: published folded, open on Your turn · 3 one row per batch
  // dealer + "Check & mark all posted" · 4 no Color key / NOW / LATE on Pages (Home has them) · 5 Claude's notes only
  // in the page panel · 6 colour only when it means something. 
  const TURN0 = {}; try { Object.keys(TURN).forEach(k => TURN0[k] = TURN[k].slice()); } catch (e) { }
  const TURNG = { you: "#FFC979", claude: "#C8B6FF", qa: "#AEB4C8", hold: "#AEB4C8" };
  const TURNL = { you: "#B87400", claude: "#6A4FD0", qa: "#6B7085", hold: "#6B7085" };   // the same meaning, dark enough for light glass
  function turnColours() { try { const g = isLight() ? TURNL : TURNG; Object.keys(TURN0).forEach(k => { TURN[k][2] = isGlass() && g[k] ? g[k] : TURN0[k][2]; }); } catch (e) { } }
  const moreBtn = () => { const b = document.createElement("button"); b.className = "gdots"; b.type = "button"; b.title = "Show the other buttons for this page";
    b.onclick = e => { e.stopPropagation(); e.preventDefault(); const p = b.parentElement; const on = p.classList.toggle("gopen"); b.textContent = on ? "Less ▴" : b.dataset.lb;
      const k = rowKey(p); if (k) { if (on) OPENROWS.add(k); else OPENROWS.delete(k); } }; return b; };
  // opened rows stay open when the tracker redraws the list (user 2026-12-17: "there is nothing showing when being click" -
  // a redraw right after the click closed it again)
  const OPENROWS = new Set();
  const rowKey = box => { const r = box.closest(".brow,.bline,tr"); if (!r) return ""; const t = r.querySelector(".btl,.bln,td"); return (box.closest(".bcard") ? "b:" : "p:") + (t ? t.textContent.trim().slice(0, 120) : ""); };
  function oneMain(box, keep) {   // keep = the elements that stay visible; the others get .gmorex (not .gx - that is the Start here close button) and a More (N) button
    if (box.dataset.g1) return; box.dataset.g1 = 1;
    const all = [...box.children].filter(e => /^(BUTTON|A)$/.test(e.tagName) && !e.classList.contains("gdots"));
    const hide = all.filter(e => !keep.includes(e)); if (hide.length < 2) return;
    hide.forEach(e => e.classList.add("gmorex")); const mb = moreBtn(); mb.dataset.lb = mb.textContent = `More (${hide.length}) ▾`; box.appendChild(mb);
    if (OPENROWS.has(rowKey(box))) { box.classList.add("gopen"); mb.textContent = "Less ▴"; }
  }
  function blogTone(chipEl) { const t = chipEl.textContent.trim();   // decided once, before "Your turn · " is taken off the text
    if (!chipEl.dataset.tone) chipEl.dataset.tone = /^Your turn/.test(t) ? "you" : /^(Published|Done)/i.test(t) ? "ok" : "other";
    const c = isLight() ? { you: "#B87400", ok: "#18805A", other: "#6B7085" } : { you: "#FFC979", ok: "#7FE0B0", other: "#AEB4C8" };
    chipEl.style.setProperty("--mc", c[chipEl.dataset.tone] || c.other); }
  function enhance() {
    if (!isGlass()) return; const v = document.getElementById("view"); if (!v) return;
    // 1 pages: copy buttons stay, Preview / View code / Image links / Chat / Upload pack go behind ⋯
    v.querySelectorAll(".pc > .cps").forEach(c => { const cp = [...c.querySelectorAll(":scope > .cpb, :scope > .pmon")];   /* monday stays visible (user, 2026-12-17) */ oneMain(c, cp.length ? cp : [c.querySelector("button")]); });
    // 1 blogs: Build it, or Copy HTML, or the first button stays
    v.querySelectorAll(".bcard .bm").forEach(m => { const bs = [...m.children]; const k = m.querySelector(".bbuild") || bs.find(e => e.textContent.trim() === "Copy HTML") || bs.find(e => /^(BUTTON|A)$/.test(e.tagName)); oneMain(m, k ? [k] : []); });
    // 6 blog status chips: gold = your turn, green = published, grey = the rest
    v.querySelectorAll(".mst.bchip").forEach(c => { blogTone(c); if (c.dataset.g6) return; c.dataset.g6 = 1;
      // the section title and the gold colour already say "your turn"; "can publish" joins the chip (less crowded, 2026-12-17)
      if (c.firstChild && c.firstChild.nodeType === 3 && c.firstChild.nodeValue.startsWith("Your turn · ")) c.firstChild.nodeValue = c.firstChild.nodeValue.slice(12);
      const cp = c.nextElementSibling; if (cp && cp.classList.contains("bcanpub") && !cp.classList.contains("bdone")) { c.append(" · can publish"); c.title = cp.title || c.title; cp.style.display = "none"; } });
    // 2 blogs: published blogs in Built fold into one line per dealer
    v.querySelectorAll(".bcard").forEach(c => { if (c.dataset.g2) return; c.dataset.g2 = 1;
      const pub = [...c.querySelectorAll(":scope > .brow")].filter(r => { const m = r.querySelector(".mst"); return m && /^Published/.test(m.textContent.trim()); });
      if (pub.length < 2) return; const d = document.createElement("details"); d.className = "bmore gpub";
      const sm = document.createElement("summary"); sm.textContent = `Published (${pub.length})`; d.appendChild(sm);
      pub[0].before(d); pub.forEach(r => d.appendChild(r)); });
    // 5 Claude's notes column -> page panel only
    v.querySelectorAll("table").forEach(t => { if (t.dataset.nn) return; const ths = [...t.querySelectorAll("tr:first-child > th, thead th")]; const k = ths.findIndex(h => /claude.s notes/i.test(h.textContent)); t.dataset.nn = k >= 0 ? k + 1 : "0"; });
    // 3 a dealer with many pages to post: one row + "Check & mark all posted"
    v.querySelectorAll("tr.dealer").forEach(r => { if (r.dataset.g3) return; r.dataset.g3 = 1; const tg = r.querySelector(".grp-tg"), dl = r.querySelector(".dlink"); if (!tg || !dl) return;
      const name = dl.textContent.trim(), n = items().filter(i => i.dealer === name && stageOf(i) === "post").length; if (n < 2) return;
      const b = document.createElement("button"); b.className = "gmarkall"; b.textContent = `Check & mark all ${n} posted`; b.title = "After you pasted every page in the CMS: the tracker runs the QA check on each page, then asks once before marking them posted";
      b.onclick = e => { e.stopPropagation(); glassMarkAll(name, b); }; tg.after(b); });
  }
  // 3 mark a whole dealer posted: the same QA check as one page, one question at the end
  window.glassMarkAll = async function (dealer, btn) {
    const its = items().filter(i => i.dealer === dealer && stageOf(i) === "post"); if (!its.length) return;
    if (!confirm(`Check and mark all ${its.length} pages of ${dealer} as posted?\n\nUse this only after you uploaded the images and pasted EVERY page in the CMS.\n\nThe tracker first runs the QA check on each page (about 30-60 seconds each, so about ${Math.max(1, Math.round(its.length * 0.75))} minutes). Then it shows what it found and asks once before it marks anything.`)) return;
    const ok = [], bad = []; const t0 = btn ? btn.textContent : ""; if (btn) btn.disabled = true;
    for (let k = 0; k < its.length; k++) { const i = its[k]; if (btn) btn.textContent = `Checking ${k + 1} of ${its.length}…`;
      try { const c = await (await fetch("/api/precheck", { method: "POST", body: JSON.stringify({ sid: i.subitem_id }) })).json();
        if (c.error) bad.push(`${i.mlp}: the check could not run (${c.error})`); else if (c.skipped) bad.push(`${i.mlp}: check skipped (${c.skipped})`);
        else if (!c.checked) bad.push(`${i.mlp}: the check ran 0 checks`);
        else if (c.fixes && c.fixes.length) bad.push(`${i.mlp}: ${c.fixes.length} problem${c.fixes.length > 1 ? "s" : ""} - ${String(c.fixes[0]).slice(0, 90)}`); else ok.push(i); }
      catch (e) { bad.push(`${i.mlp}: the check could not run`); } }
    if (btn) { btn.textContent = t0; btn.disabled = false; }
    if (!ok.length) { alert(`None of the ${its.length} pages passed the QA check, so nothing was marked:\n\n- ` + bad.slice(0, 12).join("\n- ") + (bad.length > 12 ? "\n- ..." : "")); return; }
    if (!confirm(`${ok.length} of ${its.length} pages passed the QA check.` + (bad.length ? `\n\nThese ${bad.length} stay on your turn (fix or mark them one by one):\n- ` + bad.slice(0, 10).join("\n- ") + (bad.length > 10 ? "\n- ..." : "") : "") + `\n\nMark the ${ok.length} that passed as posted?`)) return;
    const done = [];
    for (const i of ok) { try { const j = await (await fetch("/api/edit", { method: "POST", body: JSON.stringify({ sid: i.subitem_id, field: "posted", value: true }) })).json(); if (j.ok) done.push(i.subitem_id); } catch (e) { } }
    if (done.length && typeof remind === "function") { remind(done); setTimeout(load, 1500); return; }   // remind shows the monday check
    toast(`${done.length} page${done.length === 1 ? "" : "s"} marked as posted - now set them to Waiting for Review on monday`, 5000); setTimeout(load, 1500);
  };
  // 2 the Blogs tab opens on "Your turn" unless you picked another filter yourself
  try { if (isGlass() && !localStorage.getItem("bfilt")) BFILT = "turn"; } catch (e) { }
  turnColours();
  const mo = new MutationObserver(() => { cancelAnimationFrame(mo.t); mo.t = requestAnimationFrame(enhance); });
  const vw0 = document.getElementById("view"); if (vw0) mo.observe(vw0, { childList: true, subtree: true });

  // ===== live rings on Home (user 2026-12-16: "cant you make this live?"): /api/live every 5 s while Home is open and
  // the tab is visible; the rings move smoothly to the new value (no full redraw of Home).
  let LIVE = null;
  async function liveTick() {
    if (!isGlass() || tab !== "dash" || document.hidden) return;
    try { LIVE = await (await fetch("/api/live")).json(); } catch (e) { return; }
    const u = LIVE.claude_usage || {}, col = v => v >= 85 ? "var(--g-late)" : v >= 65 ? "var(--g-you)" : "var(--g-ok)";
    const val = { u5: (u.five_hour || {}).used, u7: (u.seven_day || {}).used, ram: LIVE.ram };
    document.querySelectorAll("#view .ring[data-live]").forEach(r => { const v = val[r.dataset.live]; if (v == null) return; const n = Math.round(v);
      r.style.setProperty("--p", n); r.style.setProperty("--c", col(n)); const b = r.querySelector("b"); if (b && b.textContent !== n + "%") b.textContent = n + "%";
      r.title = r.dataset.live === "ram" ? "PC memory in use - live" : `Claude limit used. Claude Code saves this number while it works${u.age_min != null ? ` - last saved ${u.age_min < 1 ? "just now" : u.age_min < 60 ? u.age_min + " min ago" : Math.round(u.age_min / 60) + " h ago"}` : ""}`; });
    const v = document.getElementById("view"); if (v) delete v.dataset.gh;   // next full redraw uses the live numbers too
  }
  setInterval(liveTick, 5000); document.addEventListener("visibilitychange", liveTick); setTimeout(liveTick, 800);

  // ===== shift summary opens at once (user 2026-12-17: "Why shift summary taking so long to show?"): the summary is
  // made by a separate Python program on every click (slower while the PC is busy with Claude). When the Activity tab
  // opens, the tracker already asks for it; "This shift" then uses that answer (if it is less than 90 s old).
  let SUMC = null, SUMAT = 0;
  const _fetch = window.fetch.bind(window);
  window.fetch = (u, o) => {
    if (u === "/api/summary" && SUMC && Date.now() - SUMC.at < 90000) { const c = SUMC; SUMC = null; return c.p.then(t => new Response(t, { headers: { "Content-Type": "application/json" } }), () => _fetch(u, o)); }   // prefetch failed -> ask again
    return _fetch(u, o);
  };
  function prefetchSummary() {
    if (tab !== "activity" || SUMC || Date.now() - SUMAT < 60000) return; SUMAT = Date.now();
    const p = _fetch("/api/summary").then(r => { if (!r.ok) throw new Error("HTTP " + r.status); return r.text(); }); SUMC = { at: Date.now(), p }; p.catch(() => { SUMC = null; });
  }
  const _render2 = render; render = function () { _render2(); try { prefetchSummary(); } catch (e) { } };
  apply();
  if (D) render();
})();
