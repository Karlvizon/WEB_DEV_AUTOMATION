(function () {
  var CP = { features: [] };
  CP.ready = function (fn) {
    if (document.readyState == 'loading') { document.addEventListener('DOMContentLoaded', fn); } else { fn(); }
  };
  CP.later = function (fn, ms) {
    var job = { live: true, start: 0 };
    job.cancel = function () { job.live = false; };
    function tick(now) {
      if (!job.live) { return; }
      if (!job.start) { job.start = now; }
      if (now - job.start >= ms) { job.live = false; fn(); } else { requestAnimationFrame(tick); }
    }
    requestAnimationFrame(tick);
    return job;
  };
  CP.feature = function (name, rootSelector, init) {
    CP.features.push({ name: name, root: rootSelector, init: init });
  };
  CP.start = function (tries) {
    var page = document.getElementById('{{ID}}');
    if (!page) {
      if (tries > 0) { CP.later(function () { CP.start(tries - 1); }, 250); }
      return;
    }
    if (page.getAttribute('data-cp-ready')) { return; }
    page.setAttribute('data-cp-ready', 'yes');
    for (var i = 0; CP.features.length > i; i++) {
      var f = CP.features[i];
      var root = f.root ? page.querySelector(f.root) : page;
      if (root) {
        try { f.init(root, page); } catch (err) { f.failed = true; }
      }
    }
  };
  CP.feature('carousel', '.{{P}}-car', function (car, page) {
    var cards = car.querySelectorAll('.{{P}}-dc');
    var dotBox = page.querySelector('.{{P}}-dots');
    var dots = dotBox ? dotBox.querySelectorAll('span') : [];
    var prev = page.querySelector('.{{P}}-arw-prev');
    var next = page.querySelector('.{{P}}-arw-next');
    car.classList.add('{{P}}-live');
    if (dotBox) { dotBox.classList.add('{{P}}-live'); }
    function maxScroll() { return Math.max(0, car.scrollWidth - car.clientWidth); }
    function snaps() {
      var out = [0], base = cards.length ? cards[0].offsetLeft : 0, m = maxScroll(), i, v;
      for (i = 1; cards.length > i; i++) {
        v = Math.min(m, Math.max(0, cards[i].offsetLeft - base));
        if (v - out[out.length - 1] > 2) { out.push(v); }
      }
      return out;
    }
    function nearest(x) {
      var s = snaps(), best = 0, i;
      for (i = 1; s.length > i; i++) {
        if (Math.abs(s[best] - x) > Math.abs(s[i] - x)) { best = i; }
      }
      return best;
    }
    var glide = { id: 0 };
    function go(x) {
      var from = car.scrollLeft, dist = x - from, t0 = 0, id = glide.id + 1;
      glide.id = id;
      if (home) { home.on = false; }
      if (Math.abs(dist) > 1) { car.classList.add('{{P}}-free'); } else { car.scrollLeft = x; return; }
      function frame(now) {
        if (glide.id != id) { return; }
        if (!t0) { t0 = now; }
        var p = Math.min(1, (now - t0) / 350), e = 1 - Math.pow(1 - p, 3);
        car.scrollLeft = from + dist * e;
        if (1 > p) { requestAnimationFrame(frame); } else { car.classList.remove('{{P}}-free'); }
      }
      requestAnimationFrame(frame);
    }
    function step(dir) {
      var s = snaps(), i = nearest(car.scrollLeft) + dir;
      go(s[Math.max(0, Math.min(s.length - 1, i))]);
    }
    function paint() {
      var m = maxScroll(), x = car.scrollLeft, n = dots.length, k = 0, i;
      if (m > 0) { k = Math.round((x / m) * (n - 1)); }
      for (i = 0; n > i; i++) {
        if (i === k) { dots[i].classList.add('on'); } else { dots[i].classList.remove('on'); }
      }
      if (prev) { prev.disabled = 2 >= x; }
      if (next) { next.disabled = x >= m - 2; }
    }
    var ticking = false;
    car.addEventListener('scroll', function () {
      if (ticking) { return; }
      ticking = true;
      requestAnimationFrame(function () { ticking = false; paint(); });
    });
    addEventListener('resize', paint);
    if (prev) { prev.addEventListener('click', function () { step(-1); }); }
    if (next) { next.addEventListener('click', function () { step(1); }); }
    var x0 = 0, s0 = 0, dx = 0, down = false, dragged = false, block = false, snapJob = null;
    function move(e) {
      if (!down) { return; }
      dx = e.clientX - x0;
      if (!dragged) {
        if (Math.abs(dx) > 5) { dragged = true; car.classList.add('{{P}}-drag'); }
      }
      if (dragged) { car.scrollLeft = s0 - dx; e.preventDefault(); }
    }
    function up() {
      if (!down) { return; }
      down = false;
      document.removeEventListener('mousemove', move);
      document.removeEventListener('mouseup', up);
      if (!dragged) { return; }
      block = true;
      CP.later(function () { block = false; }, 60);
      var s = snaps(), i = nearest(s0);
      if (0 - 40 >= dx) {
        while (s.length - 1 > i) { if (s[i] > car.scrollLeft + 1) { break; } i += 1; }
      } else if (dx >= 40) {
        while (i > 0) { if (car.scrollLeft - 1 > s[i]) { break; } i -= 1; }
      }
      car.classList.remove('{{P}}-drag');
      car.classList.add('{{P}}-free');
      go(s[i]);
      if (snapJob) { snapJob.cancel(); }
      snapJob = CP.later(function () { car.classList.remove('{{P}}-free'); }, 600);
    }
    car.addEventListener('mousedown', function (e) {
      if (e.button !== 0) { return; }
      e.preventDefault();
      glide.id += 1;
      if (home) { home.on = false; }
      down = true; dragged = false; dx = 0; x0 = e.clientX; s0 = car.scrollLeft;
      document.addEventListener('mousemove', move);
      document.addEventListener('mouseup', up);
    });
    car.addEventListener('click', function (e) {
      if (block) { e.preventDefault(); e.stopPropagation(); }
    }, true);
    car.addEventListener('dragstart', function (e) { e.preventDefault(); });
    var home = { on: false };
    function figmaStart() {
      if (1025 > car.clientWidth) { return; }
      var pic = cards.length > 2 ? cards[2].querySelector('.{{P}}-dc__img') : null;
      if (!pic) { return; }
      var left = pic.getBoundingClientRect().left - car.getBoundingClientRect().left + car.scrollLeft;
      var want = left + 131 * car.clientWidth / 1920;
      home.on = true;
      car.classList.add('{{P}}-free');
      car.scrollLeft = Math.max(0, Math.min(maxScroll(), Math.round(want)));
    }
    function leaveHome() {
      if (!home.on) { return; }
      home.on = false;
      car.classList.remove('{{P}}-free');
    }
    car.addEventListener('wheel', leaveHome);
    car.addEventListener('touchstart', leaveHome);
    car.addEventListener('keydown', leaveHome);
    car.addEventListener('keydown', function (e) {
      if (e.key == 'ArrowRight') { e.preventDefault(); step(1); }
      if (e.key == 'ArrowLeft') { e.preventDefault(); step(-1); }
    });
    addEventListener('resize', function () { if (home.on) { figmaStart(); } });
    figmaStart();
    paint();
  });
  CP.feature('gallery-zoom', '.{{P}}-gal', function (gal) {
    var cells = gal.querySelectorAll('.{{P}}-pic');
    function toggle(cell) {
      var was = cell.classList.contains('{{P}}-zin');
      Array.prototype.forEach.call(cells, function (c) { c.classList.remove('{{P}}-zin'); });
      if (!was) { cell.classList.add('{{P}}-zin'); }
    }
    Array.prototype.forEach.call(cells, function (cell) {
      cell.addEventListener('click', function () { toggle(cell); });
      cell.addEventListener('keydown', function (e) {
        if (e.key == 'Enter') { e.preventDefault(); toggle(cell); }
        if (e.keyCode == 32) { e.preventDefault(); toggle(cell); }
      });
    });
  });
  CP.ready(function () { CP.start(40); });
})();
