// Help tab content - "the bible of the tracker" (user, 2026-12-11: "make the tracker like a bible of the tracker so that
// everything that they want to know is there"). Written for the whole team. One entry per topic:
//   [id, group, title, html]. Pictures live in webapp/help/img (served at /help/img/...); your name/email are masked in them.
// When a tracker feature changes, change its topic here too. This is the only guide (Settings > How to use was removed 2026-12-11).
window.HELP_UPDATED="2026-12-15";
window.HELP=[

// ───────────────────────── GETTING STARTED ─────────────────────────
["start","Getting started","What the tracker is",`
<p>The <b>Web Dev Tracker</b> is a page in your browser that follows the pages assigned to you on monday (Final MLPs, city pages, blogs, SEO work) and lets <b>Claude</b> build and revise them for you.</p>
<div class="hcols"><div><h4>🤖 Claude does</h4><ul><li>Reads the brief, Figma and content doc on monday</li><li>Builds the page, or fixes a QA revision</li><li>Runs the QA check and the phone check</li><li>Makes the <b>upload pack</b>: page files, images, monday note</li></ul></div>
<div><h4>👤 You do</h4><ul><li>Look at the <b>Preview</b></li><li>Upload the images and paste the page in the CMS</li><li>Post the update on monday and set the status</li><li>Keep an eye on the <b>Whose turn</b> label</li></ul></div></div>
<div class="hwarn"><b>The tracker only reads monday.</b> It never posts an update, changes a status or contacts anyone. Status changes on monday are always yours.</div>
<p>Everything in your tracker is yours alone: your monday account, your pages, your notes. Nothing is shared with the person who sent you the folder.</p>`],

["journey","Getting started","A page's journey (whose turn is it?)",`
<div class="hflow"><span>🤖 Claude builds</span>→<span>👤 You check &amp; post</span>→<span>👤 monday: Waiting for Review</span>→<span>🔍 QA checks</span>→<span>✅ Approved</span>→<span>🌐 Site Live</span></div>
<p>If QA asks for changes, the page goes back to <b>🤖 Claude's turn</b> as a revision, then to <b>👤 Your turn</b> to post again. Every page row shows one <b>Whose turn</b> label:</p>
<table><tr><th>Label</th><th>Means</th><th>What you do</th></tr>
<tr><td>👤 Your turn · post it</td><td>Claude finished; the files are ready</td><td>Upload, paste, Mark as posted, set Waiting for Review</td></tr>
<tr><td>👤 Your turn · needs you</td><td>Claude stopped and needs something (a question, images, a link) - see the BLOCKER note</td><td>Give Claude what it needs, then Start now / Fix it now</td></tr>
<tr><td>👤 Your turn · set monday to Waiting for Review</td><td>You marked it posted but monday still says Assigned / Working on it</td><td>Change the status on monday</td></tr>
<tr><td>🤖 Claude's turn · not started / fix the QA revision</td><td>In Claude's queue</td><td>Press Start (or wait - Claude gets to it)</td></tr>
<tr><td>🤖 Claude's turn · working now</td><td>Claude is on it</td><td>Nothing - the NOW card shows the step</td></tr>
<tr><td>🤖 Claude's turn · waiting for a monday status</td><td>The Final MLP has no status on monday yet</td><td>Nothing - Claude waits until it is Assigned</td></tr>
<tr><td>🔍 With QA · nothing to do</td><td>Waiting for Review</td><td>Nothing</td></tr>
<tr><td>⏸ On hold</td><td>On-Hold on monday</td><td>Nothing until monday changes</td></tr></table>`],

["setup","Getting started","First-time setup (about 15 minutes)",`
<ol><li><b>Get the folder:</b> from GitHub (<i>Code › Download ZIP</i>) or the zip you were sent. Unzip it, e.g. to <code>D:\\WORK FOLDER\\MLP Automation</code>.</li>
<li><b>Double-click SETUP</b> (<code>SETUP.cmd</code> on Windows, <code>SETUP.command</code> on Mac - first time on Mac: right-click › Open › Open). It installs what is missing (Python, Node.js, VS Code, Claude Code), puts a <b>Web Dev Tracker</b> shortcut on the desktop, makes the tracker start with your computer and opens it. If a line says FIX, do what it says and run SETUP again.</li>
<li><b>Sign in</b> to Claude Code in VS Code with your company Claude account.</li>
<li><b>Connect</b> in claude.ai › Settings › Connectors (same account): <b>monday.com</b>, <b>Figma</b>, <b>Google Drive</b>.</li>
<li>The tracker opens a short <b>setup form</b> (about 3 minutes, once): connect your monday account, your project folders, your shift, then a check of the tools. Your name and monday ID fill in by themselves.</li>
<li><b>Your build rules:</b> Settings › <b>My build memory</b> › <i>Find my Claude memory</i> › <i>Save my choice</i>. Claude follows YOUR rules for every build.</li>
<li>Optional but useful: <b>Figma connection</b> key, <b>CMS logins backup</b>, and the <b>Copy image links</b> bookmark (see those topics).</li></ol>
<div class="htip">The 5 "Start here" cards open by themselves the first time. Open them again any time with the <b>?</b> button in the top bar.</div>
<figure><img src="/help/img/guide.webp" style="max-width:640px"><figcaption>The "Start here" cards (? button).</figcaption></figure>`],

["shift","Getting started","Your shift in 5 steps",`
<ol><li><b>Open the tracker</b> (desktop shortcut). It is already up to date - it reads monday by itself.</li>
<li><b>Since your last shift</b> - the UPDATES line in the Now/Next card: what changed on monday while you were away. <i>Show</i> to read it, <i>Got it</i> to clear it.</li>
<li><b>Revisions first.</b> A page QA sent back shows red. Open it and press <b>Fix it now</b>, or press <b>Start</b> and Claude works the whole queue (revisions first, then new pages).</li>
<li><b>Post what is ready</b> from <b>Your turn · post</b>: copy the fields, upload the images, <b>Mark as posted</b>, then set the page to <i>Waiting for Review</i> on monday yourself.</li>
<li><b>End of shift:</b> the shift report is made for you - saved, copied to the clipboard and shown in a pop-up. It is also under <b>Activity</b>.</li></ol>
<div class="htip">Start every shift on the <b>Dashboard</b>: <b>Do this next</b> is your to-do list in the right order.</div>`],

// ───────────────────────── THE SCREEN ─────────────────────────
["topbar","The screen","The top bar",`
<figure><img src="/help/img/topbar.webp"><figcaption>The top bar.</figcaption></figure>
<table><tr><th>Item</th><th>What it is</th></tr>
<tr><td><b>WD Web Dev Tracker</b></td><td>The tab title also shows your name.</td></tr>
<tr><td>Your initials + name</td><td>Your monday account (read-only).</td></tr>
<tr><td><b>IDLE</b> / <b>CLAUDE WORKING</b> / <b>REFRESHING</b></td><td>What is happening right now.</td></tr>
<tr><td>Grey pill</td><td>The page Claude is on (click to open it), or what Claude is doing in a VS Code chat ("Claude (VS Code): ...").</td></tr>
<tr><td><b>?</b></td><td>The 5 "Start here" cards.</td></tr>
<tr><td><b>⋯</b></td><td>More: monday check, last Claude run (click for the log), Claude usage, <b>Refresh from monday</b>, theme. An orange dot = something there needs a look.</td></tr>
<tr><td><b>Refreshing from monday…</b> pill</td><td>Shows under the top bar while a Refresh you started is reading monday (about a minute), then "Up to date with monday ✓". You can keep working meanwhile.</td></tr>
<tr><td>Thin blue line at the very top</td><td>The tracker is busy: loading, saving, or a monday check (the automatic checks show only this line, no pill).</td></tr>
<tr><td><b>Ask Claude</b></td><td>The tracker-wide chat (see <a href="#" data-h="chat">Chat with Claude</a>).</td></tr>
<tr><td><b>Start</b></td><td>Claude works your whole queue (greyed out while a run is going).</td></tr>
<tr><td><b>Stop</b></td><td>Stops any Claude run right away.</td></tr>
<tr><td><b>New version</b> (yellow, only sometimes)</td><td>A newer tracker exists - see <a href="#" data-h="update">Updating</a>.</td></tr></table>
<figure><img src="/help/img/moremenu.webp" style="max-width:260px"><figcaption>The ⋯ menu.</figcaption></figure>
<p><b>Claude usage</b> shows how much of your Claude limits is used: the 5-hour window and the week. Orange from 70%, red from 90%. Hover for when each resets.</p>`],

["menu","The screen","The left menu and search",`
<figure class="hside"><img src="/help/img/menu.webp" style="max-width:230px"></figure>
<p><b>Search</b> (top): finds a dealer, page or note. Typing jumps to the <b>All</b> list.</p>
<p><b>Dashboard</b> - the whole picture.</p>
<p><b>Work</b> - the page lists by stage: All, Your turn · post, Claude's turn, With QA, Revisions · Final MLP, Revisions · Mobile, On hold. The numbers are counts. Lists with nothing in them fold away into one green line ("nothing else to post or fix ✓") - click it to show them. A list that fills up again gets a <b>NEW</b> tag.</p>
<p><b>Views</b> - Assigned, Go live, Blogs, SEO review, SEO audits, Team revisions.</p>
<p><b>Reports</b> - Reports (QA report + Calendar) and Activity.</p>
<p>At the bottom: <b>Help</b> (this page) and <b>Settings</b>.</p>
<p>On a small screen the menu becomes one row of tabs at the top - same items.</p><div style="clear:both"></div>`],

["nownext","The screen","The Now / Next card",`
<figure><img src="/help/img/nowcard.webp"><figcaption>NOW during a revision run: each finished step gets a ✓.</figcaption></figure>
<table><tr><th>Line</th><th>Means</th></tr>
<tr><td><b>NOW</b></td><td>The page Claude is on, the run type (Start run / Fix it now), minutes so far and its steps: Picked up → Reading QA / brief → Building or Fixing revision → SEO auto-fix → QA check → Final mobile check → Before/after → Upload pack → Done.</td></tr>
<tr><td><b>NEXT</b></td><td>What Claude does after this page. "Nothing else in Claude's queue" = the run ends after it.</td></tr>
<tr><td><b>LATE</b> (red)</td><td>How many pages are past their due date and whose turn they are. Click <i>calendar</i> for dates.</td></tr>
<tr><td><b>UPDATES</b></td><td>Since your last shift: what changed on monday (new pages, QA comments, approvals). <i>Show</i> / <i>Got it</i>.</td></tr></table>`],

["banners","The screen","Coloured lines and pop-ups",`
<table><tr><th>You see</th><th>Means</th></tr>
<tr><td><b>Red bar</b> at the top</td><td>The monday update is failing, so what you see may be out of date. The tracker keeps trying every few minutes; the bar goes away when it works. Check <a href="#" data-h="s-monday">your token</a> if it stays.</td></tr>
<tr><td>Amber: "N assigned tasks on monday the tracker couldn't place"</td><td>monday gave you a task the tracker doesn't treat as a page. Open it and check on monday; <i>Got it</i> hides it.</td></tr>
<tr><td>Amber/red Figma line</td><td>Your Figma key expires within 7 days (amber) or Figma refused it (red). Make a new key - see <a href="#" data-h="s-figma">Figma connection</a>.</td></tr>
<tr><td>Windows / Mac pop-ups</td><td>QA revision, new page, approval, due date, page waiting more than a day to be posted, Claude run finished. Each can be turned off in Settings. They come only while the tracker is open in a browser (a background tab counts) unless you untick that.</td></tr>
<tr><td><b>Fix it now</b> on a revision pop-up</td><td>Starts Claude on that revision (it always asks first).</td></tr></table>`],

// ───────────────────────── EVERY TAB ─────────────────────────
["dash","Every tab","Dashboard",`
<figure><img src="/help/img/dash.webp"></figure>
<ul><li><b>Good evening, …</b> + the date and when monday was last read.</li>
<li><b>Do this next</b>: your next steps in order (late ones marked). <i>+N more on your turn</i> opens the list. The last line tells you when to press Start.</li>
<li><b>Five numbers</b>: Your turn · post, Claude's turn, With QA, Overdue (or Due in 7 days when nothing is late), Approved this week. Click one to open that list.</li>
<li><b>Due next</b> (click a page to open it), <b>Dealers with open work</b> (click a bar for the dealer), <b>QA this week</b> (points by type vs last week), <b>Claude this week</b>, and a <b>Last days</b> chart (built/fixed, QA comments, approved per day - point at a day).</li>
<li><b>Open the work list</b> → the All list.</li></ul>`],

["all","Every tab","All and the stages",`
<figure><img src="/help/img/all.webp"></figure>
<p><b>All</b> shows every page, grouped by what has to happen next:</p>
<table><tr><th>Stage</th><th>Means</th></tr>
<tr><td>Your turn · post fixed revisions</td><td>Claude fixed them, QA is waiting - post these first.</td></tr>
<tr><td>Your turn · post new pages</td><td>Claude built them; upload, paste, then Waiting for Review.</td></tr>
<tr><td>Claude is working on it</td><td>Leave it; NOW shows the step.</td></tr>
<tr><td>Needs you</td><td>Something only you can do.</td></tr>
<tr><td>Not started yet</td><td>In Claude's queue. Green <b>Start now</b> builds that one page. While Start is running the button hides ("nothing to press").</td></tr>
<tr><td>With QA / On hold</td><td>Nothing to do; folded to keep the list short.</td></tr></table>
<p>Click a stage title to fold it. <b>Fold all</b> / <b>Show all</b> do every stage. Many pages of one dealer fold under <b>Show N pages</b>.</p>
<p>The columns: <b>MLP / Page</b> (dealer, page, tags), <b>Whose turn</b>, <b>Your next step</b> (with the buttons), <b>Due</b>, <b>Claude's notes</b> (newest line).</p>
<p><b>City pages only</b> filters to city pages. <b>Color key</b> explains the monday colours. Click a <b>dealer name</b> for the <a href="#" data-h="dealer">dealer card</a>.</p>`],

["post","Every tab","Your turn · post",`
<figure><img src="/help/img/post.webp"></figure>
<p>Only the pages you must post, fixed revisions first, then new pages by due date (soonest dealer first). Each row's blue box says exactly what to upload and paste and which monday subitem to post on ("on Final MLP" / "on Final Mobile Check"). The full how-to is in <a href="#" data-h="posting">Posting a page</a>.</p>`],

["claudeturn","Every tab","Claude's turn",`
<figure><img src="/help/img/notstarted.webp"></figure>
<p>Everything Claude has not started yet: revisions QA sent back, new pages (also ones with no monday status yet) and blogs that are your turn but have no folder. Use <b>Start now</b> on one page or <b>Start the queue</b> for all.</p>
<p><b>Other open monday tasks</b> (folded, at the bottom) are steps Claude does not do - Metatags, SEO Review, Mobile Check, Site Live. You do those on monday; point at a line for every step.</p>`],

["review","Every tab","With QA, Revisions and On hold",`
<p><b>With QA</b>: pages that are <i>Waiting for Review</i> on monday. Nothing to do; a new QA comment moves a page out of here by itself.</p>
<p><b>Revisions · Final MLP</b> and <b>Revisions · Mobile</b>: pages QA sent back on the Final MLP subitem or on the Final Mobile Check subitem. They show only when something is in them. See <a href="#" data-h="revisions">Revisions from QA</a>.</p>
<p><b>On hold</b>: pages that are <i>On-Hold</i> on monday.</p>`],

["assigned","Every tab","Assigned",`
<figure><img src="/help/img/assigned.webp"></figure>
<p>Every monday project with a step assigned to you, one line per project: the status that matters most and which steps it covers (MLP, Mobile, Metatags, SEO, Site Live) and the soonest due date. Point at a line to see every step. Steps marked <i>Done</i> count as finished. A Claude tag shows where Claude is on that page (click it to open the page).</p>
<ul><li><b>No developer yet</b> (folded, top): MLPs in your dealerships whose Final MLP has nobody on monday, with the Page Design and Content status. <i>ready to build</i> = both approved. Not in Claude's queue.</li>
<li><b>Waiting to go live</b>: only Site Live is left, with no status yet - see <a href="#" data-h="golive">Go live</a>.</li>
<li><b>Done</b>: every step approved or done. The link at the bottom opens every <b>Approved</b> page (with live links).</li></ul>`],

["golive","Every tab","Go live",`
<figure><img src="/help/img/golive.webp"></figure>
<p>Your <b>Site Live</b> tasks on monday - the step where an approved page is put live on the dealer's site.</p>
<table><tr><th>Group</th><th>Means</th></tr>
<tr><td><b>Ready to make live</b></td><td>Your Final MLP and your other steps on that project are all approved or done. Put the page live, then set Site Live to <i>Done</i> on monday. The menu number counts these.</td></tr>
<tr><td><b>Check first - not your page</b></td><td>The Final MLP is someone else's - check on monday that the page is approved before making it live.</td></tr>
<tr><td><b>Waiting on the page</b></td><td>Your other steps are still open.</td></tr>
<tr><td><b>Marked Done</b></td><td>You set Site Live to Done - waiting for approval.</td></tr>
<tr><td><b>Approved</b></td><td>Live and approved.</td></tr></table>
<p>Each row has <b>monday ↗</b> and, when known, <b>live page ↗</b>.</p>`],

["blogs","Every tab","Blogs",`
<figure><img src="/help/img/blogs.webp"></figure>
<p>Blogs on monday for your blog dealerships, one card per dealer, grouped by CMS platform.</p>
<ul><li>Filters: <b>Your turn</b> (monday status For Web Posting / For SEO Review), <b>Built</b>, <b>⏸ On hold</b>, <b>All</b>. The red line lists the dealers with blogs on your turn.</li>
<li><b>Build it</b> - Claude builds the blog from its Google Doc: folder, images (WebP), preview.html, cms.html, then the blog check. <b>Start (N)</b> on a platform group builds all of that group's waiting blogs.</li>
<li>On a built blog: <b>monday</b>, <b>VS Code</b>, <b>Preview</b>, <b>Copy HTML</b> (paste into the CMS), <b>Check</b> (images load, alt text, links, bold, no H1, no placeholders), <b>Image links</b> (see <a href="#" data-h="imagelinks">Image links</a>), and links to the <b>Doc</b>, <b>Live</b> page and <b>Folder</b>.</li>
<li><b>Login</b> next to the dealer: the CMS login from your encrypted backup. <b>Refresh</b> reads the folder and monday again.</li></ul>
<p>Your blog dealers are listed in <code>blog_dealers.json</code> (tracker folder).</p>`],

["seo","Every tab","SEO review",`
<figure><img src="/help/img/seo.webp"></figure>
<p>Pages that got a QA revision get an automatic SEO check (headings, alt text, title/meta).</p>
<ul><li><b>QA's SEO revisions</b>: what QA asked about SEO and whether it's on the page now (<b>DONE ✓</b>).</li>
<li>A red card = the page needs an SEO fix. <b>FIX</b> lines say what (e.g. headings typed in ALL CAPS). <i>What's on the page</i> shows the headings found.</li>
<li><b>Auto-fix</b> fixes headings and alt text in the page files. <b>Mark reviewed</b> when it's OK (undo is there too).</li>
<li><b>N pages done</b> (folded): no SEO fix needed.</li></ul>`],

["seoaudit","Every tab","SEO audits",`
<figure><img src="/help/img/seoaudit.webp"></figure>
<p>One item at a time. The tracker reads the audit and keeps only what <b>you</b> change in the CMS.</p>
<ol><li><b>New audit</b> (top right): paste the Google Sheets link and click <b>Start</b>. It can be a <b>Technical SEO Audit</b> (a "Suggested Action" column) or an <b>SEO handover workbook</b> (tabs like Meta &amp; H1, Page Copy, FAQs, Redirects with Status / Assigned to columns). (A private sheet is downloaded by Claude through Google Drive, which uses tokens.)</li>
<li>Click <b>Login</b> for the CMS username and password.</li>
<li>Do the item in the <b>Now</b> box: <b>Open page ↗</b>, follow the steps, <b>Copy</b> the text and paste it in the CMS. The 📊 link opens the spreadsheet in Excel at that item's row. If the change is inside the page content, <b>Fix the code</b> gives you the fixed content block.</li>
<li>Click <b>Done - next item</b>. The date goes into the spreadsheet (even while it is open in Excel) and the next item shows. <b>Skip for now</b> leaves it for later.</li>
<li>When everything is done, click <b>Verify live pages</b>. If the site blocks the check, <b>Check N by hand</b>: each page opens and you click <b>✓ Matches</b> or <b>✗ Not yet</b>.</li></ol>
<p><b>All items</b> (under the Now box) lists every item - click one to work on it, or tick/untick it there. <b>More</b> has the Worklist (every item on one page), <b>Copy vendor ticket</b> (what the website vendor must do), <b>Confirm first</b> (what to ask the dealership), the folder and <b>Remove audit</b> (takes it off the tracker - its folder moves to <code>SEO\\_removed</code>, nothing is deleted; move the folder back to bring it back). <b>How it works</b> shows the 4 steps. A red <b>need a decision</b> label means some rows fit no rule - <b>Let Claude sort them</b> (uses tokens).</p>
<p><b>Only what you can do yourself</b>: the CMS list keeps only work you can finish in the CMS without asking anyone. Jobs the sheet says the platform template does (for example "add H1 via SRP template") go to the vendor ticket. Jobs that need a decision first (a "[REPLACE: …]" value, "if posts are intended to rank") go to Confirm first. Jobs for the content or SEO team go to Other teams. When an item still needs a check, it shows a <b>Check first</b> note (no copy given yet, or an H1 on an inventory page that may come from the template).</p>
<p><b>Handover workbooks</b>: each page becomes one item with its new title, meta, H1, copy and FAQ block ready to copy. The sheet's <b>Assigned to</b> and <b>Status</b> decide who does each row: the website vendor (ticket), the dealership (Confirm first), another team such as SEO, marketing or Google Business Profile (listed under <b>Other teams</b> in Confirm first), or you. Rows the sheet already marks <b>Done</b> start ticked. <b>Done - next item</b> writes the date in <b>Date done</b> and sets <b>Status</b> to Done; unticking puts back what the sheet had.</p>`],

["teamrev","Every tab","Team revisions",`
<figure><img src="/help/img/teamrev.webp"></figure>
<p>Revisions on pages built by other team members.</p>
<ol><li>Copy the page code from the CMS into <code>Downloads\\Revision.txt</code>.</li>
<li>Tell Claude <b>Start</b> with what to change (or paste a screenshot of the request) - in VS Code or the chat.</li>
<li>Claude edits only what was asked, in that same file, and adds the page here: who asked, what changed, anything still left (like metatags).</li>
<li>Copy the file back into the CMS and press <b>Posted</b>. Posted pages fold away (<b>undo</b> if needed).</li></ol>
<p>Pages from the developers in <code>team_devs</code> (tracker_config.json) are found on monday by themselves: when QA last wrote to them, or they last replied, the page leaves your lists and Claude's queue and shows here. If QA writes to you next, it comes back.</p>`],

["reports","Every tab","Reports: QA report and Calendar",`
<figure><img src="/help/img/qareport.webp"></figure>
<p><b>QA report</b>: what QA sent back in a week - QA points, comments, dealers, % on mobile; <b>What QA sent back</b> by type (click a type for its points; solid bar = this week, light = week before); <b>Came back after QA first raised it</b> (rules that need tightening); <b>By dealer</b>; <b>Pages with the most points</b>. <b>‹ Previous week</b> / <b>Next week ›</b>. <b>Copy report</b> copies it to share. It is also made for you after your last shift of the week (day in Settings).</p>
<figure><img src="/help/img/calendar.webp"></figure>
<p><b>Calendar</b>: due dates by day. Click a page to open it.</p>`],

["activity","Every tab","Activity and the shift summary",`
<figure><img src="/help/img/activity.webp"></figure>
<ul><li><b>Shift summary</b>: <b>This shift</b> or pick a date and <b>Show that shift</b>. Same list as the "summary" command. When a shift ends it is saved, copied and a pop-up tells you. Saved reports are linked by date.</li>
<li><b>Needs you</b>: anything waiting only on you.</li>
<li><b>Work per week</b>: MLP builds, revisions, city pages, approved, other work.</li>
<li><b>Finished by shift</b>: every event with its time. Tick <i>show monday refresh lines</i> to see the background checks too.</li></ul>`],

["dealer","Every tab","The dealer card",`
<p>Click any <b>dealer name</b> (lists, Assigned, Blogs). The card shows the dealer's platform, fonts, colours, CTA links, CDN, every page of that dealer and their status, plus <b>Chat</b> (a chat that knows this dealer), <b>Dealer in VS Code</b>, <b>MLP folder</b> / <b>City pages</b> in VS Code, and <b>CMS</b> / <b>Credentials</b> / <b>Login</b>.</p>
<p>Several city pages under one monday item? The dealer row offers <b>Build N as a batch</b>: Claude builds the first as a sample; check it, then <b>Copy sample to the other N</b>. If one is already built: <b>Copy &lt;that page&gt; to the other N</b>.</p>`],

// ───────────────────────── DOING THE WORK ─────────────────────────
["posting","Doing the work","Posting a page, step by step",`
<figure><img src="/help/img/postrow.webp"><figcaption>One page ready to post.</figcaption></figure>
<ol><li><b>Preview</b> - open the page as built and look at desktop and phone. <b>QA clean</b> = Claude's automatic check passed (QA can still find things - use your eyes). <b>QA: re-check</b> = the check should run again.</li>
<li><b>Upload pack</b> - opens the project folder. Upload the images from <code>assets</code> (up to 8 at a time). If an image fails, delete the half-made entry first, then upload it alone. <i>Images · More files</i> (under the buttons) lists them, and you can tick each image batch as you upload it.</li>
<li><b>Image links</b> - after uploading, puts the CMS links into the code and checks every image loads. See <a href="#" data-h="imagelinks">Image links</a>.</li>
<li><b>Copy HTML</b> (and CSS / JS when the CMS has separate fields) - paste each into the CMS field with the same name. On a revision, changed fields have a <b>•</b>; faded ones didn't change - no need to paste them. The row says e.g. "paste HTML (Meta description, Meta title no change)".</li>
<li><b>View code</b> - read the code with line numbers and <i>Find in code</i>. On a revision it opens on <b>Changes only</b> (green added, red removed since QA's last review).</li>
<li><b>Login</b> / <b>CMS</b> / <b>Credentials</b> - the dealer's backend and login.</li>
<li>Post the monday note (<code>ready-for-review.txt</code>, or the copy button) on the subitem the row names.</li>
<li>Press <b>Mark as posted</b>, then set the status to <b>Waiting for Review</b> on monday. (<b>Undo posted</b> if you clicked by mistake.)</li></ol>
<div class="hwarn"><b>Mark as posted</b> is only a tick in the tracker. Always post your "ready for review" update on monday - a QA comment after your update is how the tracker knows it's a new revision.</div>
<p>View code, Image links, Chat and Login open one side panel with tabs - click another tab to switch. Esc closes it.</p>`],

["imagelinks","Doing the work","Image links (copy all at once)",`
<p>After you upload a page's (or blog's) images, <b>Image links</b> puts the CMS links into the code and checks every image loads. Free - no Claude.</p>
<table><tr><th>CMS</th><th>How</th></tr>
<tr><td>Dealer Inspire / WordPress</td><td>Paste one link of an image you uploaded and press <b>Match links</b>. The tracker tries that folder (e.g. uploads/2026/12/) for every image, also WordPress's -1 / -2 / -scaled names.</td></tr>
<tr><td>Dealer.com (DDC)</td><td>Renames every image: import all links with the <b>Copy image links</b> bookmark - each is matched to its image by picture.</td></tr>
<tr><td>Apollo</td><td>On Image Manager › Manage Images the bookmark reads every <b>Image ID</b> and builds the links (GetLibraryImage?fileNameOrId=…). Links by file name show "Photo Not Available" - always use the Image ID.</td></tr></table>
<p><b>Check links</b> opens every image link in the code and lists the ones that don't load (not uploaded, wrong month, renamed). Nothing is changed. Every link is compared with the page's own picture first - same name but a different picture is listed, never used.</p>
<h4>Set up the Copy image links bookmark (once per browser)</h4>
<ol><li>Show the bookmarks bar: <kbd>Ctrl+Shift+B</kbd>.</li>
<li>Open <b>Image links</b> on any page › <i>First time?</i> › drag the purple <b>Copy image links</b> button onto the bar.</li>
<li>If dragging doesn't work: <b>Copy the bookmark code</b>, <kbd>Ctrl+Shift+O</kbd>, ⋮ › Add new bookmark, name it, paste the code as the URL. Don't paste the code in the address bar - the browser removes the javascript: part.</li></ol>
<h4>Use it</h4>
<ol><li>Upload the images. Open the Media Library in <b>grid view</b>, show everything on one page and scroll to the bottom once so all thumbnails load.</li>
<li>Click <b>Copy image links</b>. A popup says how many were copied.</li>
<li>In the tracker: <b>Image links</b> › <b>Import from clipboard</b>. Then View code and paste as usual.</li></ol>
<p><b>"No CMS image links found"</b>: list view or thumbnails not loaded - grid view, scroll, click again. <b>Nothing happens (Brave)</b>: turn Shields off for that site. <b>Clipboard blocked</b>: click in the box, Ctrl+V, then <b>Match links</b>.</p>`],

["panel","Doing the work","The page panel (click any page)",`
<figure><img src="/help/img/panel.webp"></figure>
<ul><li><b>Top</b>: dealer, platform, <b>CMS</b> / <b>Credentials</b> / <b>Login</b>; the monday status and the Claude status; <b>one main button</b> for what to do next (Open upload pack, Mark as posted, Start now, Fix it now, Finish it…); small links - Preview, Chat, Open folder, Open in VS Code, Dealer in VS Code, Live page, monday.</li>
<li><b>Your next step</b> and <b>Due</b> (days left).</li>
<li><b>Your notes</b> - only you write here; Claude never touches it. <b>Save notes</b>.</li>
<li><b>Claude's notes</b> - newest first. <i>Decided:</i> a choice Claude made using the QA rules · <i>Revision #N done</i> what changed · <i>BLOCKER</i> Claude needs something from you. Older notes fold.</li>
<li>On a revision: QA's points as a <b>checklist</b> with their screenshots, and <b>Compare before/after</b> (changes, checks, code diff and both versions side by side).</li></ul>
<p><b>CMS</b> opens the dealer's backend. <b>Credentials</b> opens the dealer on monday's Dealer Login and Setup board. <b>Login</b> shows the username and password from the encrypted backup on this PC (works when monday is down). <b>Login</b> shows next to the dealer everywhere a dealer is listed (All, Your turn, Not started, Assigned, Go live, SEO review, SEO audits, Team revisions, Blogs and the dealer card). A greyed <b>No login</b> = the dealer isn't on monday's Dealer Login and Setup board yet - add it there and it shows after the next sync.</p>`],

["runs","Doing the work","Starting and stopping Claude",`
<table><tr><th>Button</th><th>What it does</th></tr>
<tr><td><b>Start</b> (top bar) / <b>Start the queue</b></td><td>Claude works the queue in the background, <b>one page per run</b>: revisions first, then new pages. After each page it checks monday (a new revision goes next) and starts the next by itself, until the queue is empty. City pages of one dealer go together (sample first). Empty queue = Claude isn't started.</td></tr>
<tr><td><b>Start now</b> (green, on a page)</td><td>Builds just that page, then stops.</td></tr>
<tr><td><b>Fix it now</b> (red, on a revision)</td><td>Fixes just that revision: every QA point, QA check, Final mobile check, before/after images, upload pack and note.</td></tr>
<tr><td><b>Finish it</b></td><td>The run stopped before the end. Claude finishes from the files already there (no rebuild): checks, upload pack, note.</td></tr>
<tr><td><b>Stop</b></td><td>Stops any run at once.</td></tr>
<tr><td><b>&gt;_</b> icon / <b>Open in VS Code</b></td><td>Opens that page's own folder in VS Code so you can tell Claude yourself. A page not built yet has no folder.</td></tr></table>
<ul><li><b>One Claude run at a time.</b> A page takes about 10-40 minutes.</li>
<li>Runs use your Claude plan. Near 90% the tracker asks before starting; at the limit Claude pauses until it resets.</li>
<li>Claude never posts to monday, so Stop is always safe.</li></ul>
<h4>What a build does</h4>
<p>Reads the brief, Figma and content doc → builds the page from your build memory and the dealer's last page (fonts, links, colours) → SEO auto-fix → <b>QA check</b> (the known QA points) → <b>Final mobile check</b> on phones 390/375/430 (sideways scroll, cut-off text, images, tiny text, tap targets) → before/after images → <b>upload pack</b> → note in Claude's notes.</p>`],

["revisions","Doing the work","Revisions from QA",`
<ul><li>A new QA comment on monday (after your last update) gives a pop-up and puts the page in <b>Revisions · Final MLP</b> or <b>Revisions · Mobile</b>, depending on the subitem.</li>
<li>QA comments that tag someone else (SEO, content team) are not revisions - the tracker skips them.</li>
<li>The page panel shows QA's points as a numbered checklist with their screenshots.</li>
<li><b>Fix it now</b> (or Start): Claude fixes every point, runs the QA check and the Final mobile check, makes before/after images and rebuilds the upload pack.</li>
<li>Claude's notes say <b>Revision #N done</b>, what changed, which CMS fields to paste ("CMS: paste CSS (HTML, JS no change)") and <b>Lessons saved</b>.</li>
<li>Every QA point becomes a rule in the QA rules, so the same mistake isn't repeated on the next page.</li>
<li>Then it's your turn: post the fixed fields and set Waiting for Review again.</li></ul>`],

["chat","Doing the work","Chat with Claude",`
<figure><img src="/help/img/chat.webp"></figure>
<ul><li><b>Ask Claude</b> (top bar): the tracker-wide chat. Ask about any page, dealer, blog or SEO audit - e.g. "Which pages are late?", "What did QA ask for on the Corsair?".</li>
<li><b>Chat</b> on a page row, the page panel or a dealer card: the chat already knows that page - status, QA's newest comment, Claude's notes.</li>
<li><b>Ask</b> = read-only; works while a Start run is going. <b>Do</b> = Claude may change that page's files, then runs the page checks and rebuilds the upload pack (like a Fix run). Do waits for a running Start/Fix, and Start waits for a running Do.</li>
<li>Follow-ups continue the same conversation. Old chats are in the list at the top (<b>+ New chat</b>, 🗑 to delete). Paste a screenshot with <kbd>Ctrl+V</kbd>. <kbd>Enter</kbd> sends, <kbd>Shift+Enter</kbd> new line.</li>
<li>Each reply shows the steps Claude took and the tokens used. Claude never changes monday, contacts anyone or posts anything. It never sees your CMS passwords.</li></ul>`],

["vscode","Doing the work","Working from VS Code",`
<p>Open the <b>MLP Automation</b> folder in VS Code and open Claude Code. Type:</p>
<ul><li><b>start</b> - Claude works the queue (same as the Start button).</li>
<li><b>stop</b> - stops it.</li>
<li><b>summary</b> - your shift's monday work.</li>
<li>or just ask, e.g. "fix the Canyon revision".</li></ul>
<p>Use VS Code for big or unusual jobs; the <b>&gt;_</b> icon opens a single page's folder.</p>`],

// ───────────────────────── SETTINGS ─────────────────────────
["settings","Settings","Settings: every section",`
<figure><img src="/help/img/settings.webp"></figure>
<p>The menu on the left of Settings jumps to each section. What every section is for:</p>`],
["s-monday","Settings","monday connection",`<p>Your own monday API token (monday: profile picture › Developers › My access tokens). Stored only on your PC. <b>Test connection</b> checks it. <b>Check monday now</b> reads monday right away. The monday dot in ⋯ is green when it works.</p>`],
["s-creds","Settings","CMS logins backup",`<p>An encrypted copy of the dealer logins from monday's Dealer Login and Setup board, kept on your PC (outside the tracker folder, never in plain text). It powers every <b>Login</b> button, so logins work even when monday is down. <b>No login</b> = that dealer has none on the board.</p>`],
["s-figma","Settings","Figma connection",`<p>Your own Figma key (Figma: profile picture › Settings › Security › Personal access tokens, read-only). With it the QA check compares each page's spacing with its Figma design, without Claude tokens. Keys expire: put the date under <b>Key expires on</b> (<b>Save date</b>). From 7 days before, an amber line shows, with pop-ups at 7 days and 1 day left; a red line if Figma refuses the key. Make a new key and <b>Save key</b>.</p>`],
["s-popups","Settings","Auto-update and pop-ups",`<p>During your shift the tracker checks monday every few minutes; outside it, every 30 minutes (while the PC is on). Turn each pop-up on or off: QA revisions, new pages, approvals, due dates, not posted after a day, Claude run finished, <b>Fix it now</b> on revision pop-ups. <i>Only send pop-ups while the tracker is open</i> (ticked by default). <b>Send a test pop-up</b> to try it.</p>`],
["s-boards","Settings","You and your boards",`<p>Whose MLPs and city pages the tracker follows (your monday name, person ID and workspace ID - filled from your token) and which monday boards it skips: any board whose name contains one of the listed words (Admin, Content, SEO, Dealer Login…), separated with commas.</p>`],
["s-shift","Settings","Your shift",`<p>Your start hour and length. Auto-update, pop-ups and the shift report follow it, and the weekly QA report is made after the shift on the day you choose.</p>`],
["s-memory","Settings","My build memory",`<p>This folder doesn't tell Claude <i>how</i> to build a page - it uses YOUR build memory. <b>Find my Claude memory</b> › pick it › <b>Save my choice</b> (or <b>Save pasted memory</b>). <b>Check what Claude will follow</b> sums up the rules (about a minute, a little Claude usage). Details: <code>my build rules\\HOW TO ADD YOUR BUILD MEMORY.md</code>.</p>`],
["s-folders","Settings","Folders",`<p>Where the project folders and the QA toolkit live on this PC: MLP projects, City pages, MLP toolkit (QA scripts, QA rules), and the <b>Updates folder</b> - the shared folder with the team zips (the tracker shows "New version" when there is one).</p>`],
["s-platforms","Settings","Dealer platforms",`<p>Which CMS each dealer uses. Normally read from monday's Dealer Login and Setup board; pick one here when it's missing or wrong (<i>Automatic (from monday)</i> undoes it), then <b>Save platforms</b>. Dealer Inspire = 3 CMS fields (HTML, CSS, JS), anything else = 1 paste file. It also decides the Image links method.</p>`],
["s-backups","Settings","Backups",`<p>Every day the tracker saves a copy of your notes, history, settings and QA rules, and keeps the last 14 days. <b>Back up now</b> makes one any time. <b>Restore</b> puts a copy back - what you have now is saved first ("Before a restore"), so a restore can be undone.</p>`],
["s-qarules","Settings","QA rules",`<p>What QA keeps sending back and how to avoid it (<code>toolkit\\qa_feedback.md</code>). Claude reads them before every build and revision and adds every new QA point. You can edit and <b>Save QA rules</b>. Learned something worth sharing? Tell the team lead.</p>`],

// ───────────────────────── REFERENCE ─────────────────────────
["statuses","Reference","monday statuses and Claude statuses",`
<h4>monday status (the coloured bar on each row)</h4>
<table><tr><th>Status</th><th>Means for you</th></tr>
<tr><td>Assigned</td><td>The page is yours; Claude can build it.</td></tr>
<tr><td>Working on it</td><td>In progress.</td></tr>
<tr><td>Waiting for Review</td><td>You posted; QA's turn.</td></tr>
<tr><td>Needs Revision</td><td>QA sent it back.</td></tr>
<tr><td>On-Hold</td><td>Paused by the team - nothing to do.</td></tr>
<tr><td>Stuck</td><td>Blocked - look at monday.</td></tr>
<tr><td>Approved</td><td>Done. Next: Site Live (see Go live).</td></tr>
<tr><td>(no status)</td><td>Not set yet - Claude waits for it.</td></tr></table>
<h4>Claude status</h4>
<table><tr><th>Status</th><th>Means</th></tr>
<tr><td>Not started</td><td>In the queue.</td></tr>
<tr><td>Claude working on it</td><td>A run is on it now.</td></tr>
<tr><td>Claude is done</td><td>Files ready - your turn.</td></tr>
<tr><td>Revision needed</td><td>QA sent new points - Claude's turn.</td></tr></table>
<h4>Tags on a row</h4>
<table><tr><td><b>NEW</b></td><td>A new page (not a revision).</td></tr>
<tr><td><b>REVISION #N</b></td><td>The Nth QA revision.</td></tr>
<tr><td><b>QA clean</b></td><td>The automatic QA check passed.</td></tr>
<tr><td><b>QA: re-check</b></td><td>The page changed since the check - it runs again by itself.</td></tr>
<tr><td><b>waiting N days</b></td><td>Ready but not posted for N days.</td></tr>
<tr><td><b>N days late</b> / <b>today</b></td><td>Due date passed / due today.</td></tr>
<tr><td><b>City page</b></td><td>A city page (under "City Pages" on monday).</td></tr></table>`],

["files","Reference","Files and folders",`
<p>Each page has its own <b>project folder</b> (<i>Open folder</i> / <i>Upload pack</i>): <code>MLP\\&lt;Dealer&gt;\\&lt;Page&gt;</code>, or <code>CITY PAGES\\&lt;Dealer&gt;\\&lt;City&gt;</code>.</p>
<table><tr><th>In the project folder</th><th>What it is</th></tr>
<tr><td><code>preview.html</code></td><td>The page as built - what Preview opens.</td></tr>
<tr><td><code>cms-fields\\</code></td><td>The paste files for the CMS (one per field).</td></tr>
<tr><td><code>assets\\webp\\</code></td><td>The images to upload.</td></tr>
<tr><td><code>to-upload.txt</code></td><td>Only the NEW image file names to upload this time.</td></tr>
<tr><td><code>ready-for-review.txt</code></td><td>The monday note to post.</td></tr>
<tr><td><code>qa\\upload-pack.txt</code></td><td>The upload steps; <code>qa\\final-mobile\\</code> phone screenshots; <code>qa\\cms-baseline\\</code> what QA last reviewed.</td></tr>
<tr><td><code>before-after\\</code></td><td>Before/after images for each fixed QA point.</td></tr>
<tr><td><code>revisions\\</code></td><td>Each QA revision: <code>checklist.md</code> with QA's points.</td></tr>
<tr><td><code>brief.json</code>, <code>figma\\</code></td><td>The brief from monday and the Figma frames.</td></tr></table>
<table><tr><th>In MLP Automation</th><th>What it is</th></tr>
<tr><td><code>tracker\\</code></td><td>The tracker itself (settings in <code>tracker_config.json</code>, <code>VERSION.txt</code>).</td></tr>
<tr><td><code>toolkit\\qa_feedback.md</code></td><td>The QA rules.</td></tr>
<tr><td><code>my build rules\\</code></td><td>How to link your build memory.</td></tr>
<tr><td><code>backups\\</code></td><td>Copies saved before each update.</td></tr></table>`],

["privacy","Reference","What Claude never does / privacy",`
<ul><li>Never changes anything on monday - no updates, statuses or comments.</li>
<li>Never contacts anyone or posts anything anywhere.</li>
<li>Never sees your CMS passwords (the Login backup is encrypted and stays on your PC).</li>
<li>Your monday token and Figma key are stored only on your PC; they're never in the team package or on GitHub.</li>
<li>Updates never touch your settings, pages, notes or QA lessons.</li></ul>`],

["update","Reference","Updating to a new version",`
<p>When a yellow <b>New version</b> chip shows (or the team lead says so):</p>
<ol><li>Download the ZIP again from GitHub (<i>Code › Download ZIP</i>) or the shared folder - or run <code>git pull</code> in your folder.</li>
<li>Unzip it anywhere (or over your old folder) and double-click <b>SETUP</b>.</li></ol>
<p>SETUP finds your tracker, updates the program files and keeps everything that is yours: settings, tokens, pages, notes, history, <code>my build rules</code> and your QA lessons (new team lessons are added, nothing is removed). Replaced files are saved first in <code>backups\\before-update-&lt;date&gt;</code>. If Claude is working, SETUP asks you to stop it first. Your version is in <code>tracker\\VERSION.txt</code>.</p>`],

["glossary","Reference","Glossary A-Z",`
<table>
<tr><td><b>Approved</b></td><td>QA accepted the page on monday.</td></tr>
<tr><td><b>Before/after</b></td><td>Images showing each fixed QA point, made after a revision.</td></tr>
<tr><td><b>BLOCKER</b></td><td>A note: Claude needs something from you.</td></tr>
<tr><td><b>Build memory</b></td><td>Your Claude memory with your build rules; every build follows it.</td></tr>
<tr><td><b>City page</b></td><td>A local landing page for one city, listed under "City Pages" on monday.</td></tr>
<tr><td><b>CMS</b></td><td>The dealer's website backend (Dealer Inspire/WordPress, Dealer.com, Apollo, Elementor…).</td></tr>
<tr><td><b>cms-fields</b></td><td>The paste files, one per CMS field.</td></tr>
<tr><td><b>Decided:</b></td><td>A choice Claude made by the QA rules when something was unclear.</td></tr>
<tr><td><b>Final MLP</b></td><td>The monday subitem for building the page.</td></tr>
<tr><td><b>Final Mobile Check</b> / <b>Final mobile check</b></td><td>The monday subitem where QA checks phones / Claude's automatic phone check (390, 375, 430 px).</td></tr>
<tr><td><b>Fix it now</b></td><td>Claude fixes one revision.</td></tr>
<tr><td><b>Image ID</b></td><td>Apollo's number for an uploaded image; links must use it.</td></tr>
<tr><td><b>MLP</b></td><td>Model landing page - a vehicle or service page for a dealer.</td></tr>
<tr><td><b>Mark as posted</b></td><td>A tick in the tracker that you pasted the page; not a monday change.</td></tr>
<tr><td><b>QA check / QA sweep</b></td><td>Claude's automatic check for the points QA keeps sending back.</td></tr>
<tr><td><b>QA rules</b></td><td>qa_feedback.md - every QA lesson, read before every build.</td></tr>
<tr><td><b>Queue</b></td><td>Claude's work order: revisions first, then new pages by due date.</td></tr>
<tr><td><b>Revision</b></td><td>QA's request for changes after you posted.</td></tr>
<tr><td><b>Run</b></td><td>One Claude job (Start, Start now, Fix it now, Finish it, Do chat).</td></tr>
<tr><td><b>Site Live</b></td><td>The monday step to put the approved page live (Go live tab).</td></tr>
<tr><td><b>Team revision</b></td><td>A revision on another developer's page.</td></tr>
<tr><td><b>Upload pack</b></td><td>Everything to post: images, paste files, monday note, steps.</td></tr>
<tr><td><b>Waiting for Review</b></td><td>The monday status you set after posting - QA's turn.</td></tr>
<tr><td><b>Whose turn</b></td><td>The label saying who must act next: You, Claude, QA or On hold.</td></tr></table>`],

// ───────────────────────── PROBLEMS ─────────────────────────
["trouble","Problems","If something looks wrong",`
<table><tr><th>What you see</th><th>What to do</th></tr>
<tr><td>The tracker page won't open</td><td>Wait a minute (it restarts by itself), then use the desktop shortcut again.</td></tr>
<tr><td>Red bar / monday dot red</td><td>Settings › monday connection › <b>Test connection</b>. Make a new token if it fails.</td></tr>
<tr><td>Tracker looks behind monday</td><td>⋯ › <b>Refresh from monday</b> (about a minute). The "Refreshing from monday…" pill shows until it's done.</td></tr>
<tr><td>"Loading the tracker…" never ends, or "Can't reach the tracker"</td><td>The tracker server isn't running. Double-click <b>start_tracker.cmd</b> (Mac: start_tracker.command); the page reconnects by itself, or click <i>try again</i>.</td></tr>
<tr><td>A new page is missing</td><td>Check the amber "couldn't place" line; check the subitem is assigned to you on monday; Refresh.</td></tr>
<tr><td>Start is greyed out</td><td>A run is already going (only one at a time), or the queue is empty.</td></tr>
<tr><td>Claude % is red</td><td>Near your Claude limit - hover to see when it resets.</td></tr>
<tr><td>Claude is doing the wrong thing</td><td>Press <b>Stop</b>. Then Chat (Do) or VS Code to tell it what you want.</td></tr>
<tr><td>A run stopped half-way</td><td>Press <b>Finish it</b> on the page.</td></tr>
<tr><td>Image shows "Photo Not Available"</td><td>Apollo: use the Image ID links (bookmark on Manage Images). Then <b>Check links</b>.</td></tr>
<tr><td>Image links didn't match</td><td>Grid view, scroll to load all thumbnails, copy again; or paste one link and Match links.</td></tr>
<tr><td>Greyed "No login" next to a dealer</td><td>The dealer isn't on the Dealer Login and Setup board (or is under a different name), or the backup needs refreshing (Settings › CMS logins backup).</td></tr>
<tr><td>No pop-ups</td><td>The tracker must be open in a browser tab; check Settings › Auto-update and pop-ups; Send a test pop-up.</td></tr>
<tr><td>Figma line amber/red</td><td>Make a new Figma key and save it with its expiry date.</td></tr>
<tr><td>Data looks wrong</td><td>Settings › Backups › Restore yesterday's.</td></tr></table>`],

["faq","Problems","Questions people ask",`
<h4>Do I still change statuses on monday?</h4><p>Yes - always. The tracker and Claude only read monday.</p>
<h4>Why isn't Claude building my new page?</h4><p>It needs a monday status (Assigned) and a Start. Check <b>Claude's turn</b>: "waiting for a monday status" means monday has none yet.</p>
<h4>Can I run two pages at once?</h4><p>No - one Claude run at a time. Start works through the queue one page after another by itself.</p>
<h4>Can I close the browser while Claude works?</h4><p>Yes. The run continues on your PC. You only miss the pop-ups while it's closed.</p>
<h4>How do I tell Claude something specific about a page?</h4><p>Chat on that page (Do mode), or the &gt;_ icon to open it in VS Code. For notes to yourself use <b>Your notes</b>.</p>
<h4>QA commented but no revision showed up.</h4><p>A comment that tags someone else (SEO, content) isn't a revision. A comment before your last update isn't new. Otherwise wait for the next check or Refresh.</p>
<h4>What do I paste on a revision?</h4><p>Only the fields with a • on their Copy button; the row and the note say which.</p>
<h4>Where are my old shift reports?</h4><p>Activity › Shift summary › the dated links.</p>
<h4>Does an update delete my work?</h4><p>No. SETUP keeps your settings, pages, notes and QA lessons, and backs up what it replaces.</p>
<h4>Something isn't in this Help.</h4><p>Ask Claude in the tracker chat, then tell the team lead so it gets added here.</p>`]
];
