// Site de DJSync : comportements communs (accueil et guide). Rien n'est enregistré ni envoyé.
// La langue et le thème sont posés plus tôt, par le petit script dans <head> de chaque page.
function setLang(fr) {
  var d = document.documentElement;
  d.classList.toggle("is-fr", fr); d.lang = fr ? "fr" : "en";
  history.replaceState(null, "", fr ? "#fr" : "#en");
}
function toggleLang() { setLang(!document.documentElement.classList.contains("is-fr")); }
function toggleTheme() { var d = document.documentElement; d.dataset.theme = d.dataset.theme === "light" ? "dark" : "light"; }

(function () {
  var $ = function (id) { return document.getElementById(id); };
  var reduce = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---- Logo en haut à gauche : renvoie en haut de l'accueil (sur l'accueil, défilement jusqu'en haut)
  var brand = document.querySelector(".brand");
  if (brand && document.getElementById("features")) brand.addEventListener("click", function (e) {
    e.preventDefault(); window.scrollTo({ top: 0, behavior: reduce ? "auto" : "smooth" });
    history.replaceState(null, "", location.pathname + (document.documentElement.classList.contains("is-fr") ? "#fr" : ""));
  });
  else if (brand) brand.addEventListener("click", function () {      // depuis le guide : garder la langue choisie
    brand.href = "index.html" + (document.documentElement.classList.contains("is-fr") ? "#fr" : "#en");
  });

  // ---- Menu téléphone : se ferme après un choix
  var menu = document.querySelector(".menu");
  if (menu) menu.querySelectorAll("nav a").forEach(function (a) { a.addEventListener("click", function () { menu.open = false; }); });

  // ---- Système de l'ordinateur : bon fichier sur le bouton principal, carte mise en avant
  var ua = navigator.userAgent || "", plat = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || "";
  var mobile = /Android|iPhone|iPad|iPod|Mobile/i.test(ua) || (/Mac/i.test(plat) && navigator.maxTouchPoints > 1);
  var os = mobile ? null : /Win/i.test(plat) ? "win" : /Mac/i.test(plat) ? "mac" : /Linux|X11/i.test(plat) ? "linux" : null;
  var base = "https://github.com/Pikkol0/djsync/releases/latest/download/";
  var files = { win: ["DJSync.exe", "Windows"], mac: ["DJSync-macOS.dmg", "macOS"], linux: ["DJSync-Linux-x86_64.tar.gz", "Linux"] };
  var main = $("dl-main");
  if (main && os) {
    main.href = base + files[os][0];
    main.querySelector(".label").innerHTML = '<span class="en">Download for ' + files[os][1] + '</span><span class="fr" lang="fr">Télécharger pour ' + files[os][1] + "</span>";
    if ($("dl-last")) $("dl-last").href = base + files[os][0];
  }
  // ---- Téléphone : DJSync ne s'y installe pas ; le bouton principal envoie le lien vers l'ordinateur (partage du
  //      téléphone, sinon copie du lien). Rien n'est envoyé par le site lui-même.
  if (mobile) {
    document.documentElement.classList.add("is-mobile");
  }
  document.querySelectorAll("[data-send]").forEach(function (b) {
    b.addEventListener("click", function () {
      var fr = document.documentElement.classList.contains("is-fr"), url = "https://pikkol0.github.io/djsync/#" + (fr ? "installation" : "install"), was = b.innerHTML;
      function said(en, f) { b.innerHTML = '<span class="label">' + (fr ? f : en) + "</span>"; setTimeout(function () { b.innerHTML = was; }, 2600); }
      function copy() {
        if (navigator.clipboard) navigator.clipboard.writeText(url).then(function () { said("Link copied", "Lien copié"); }, function () { said("pikkol0.github.io/djsync", "pikkol0.github.io/djsync"); });
        else said("pikkol0.github.io/djsync", "pikkol0.github.io/djsync");
      }
      if (navigator.share) navigator.share({ title: "DJSync", text: fr ? "DJSync, à ouvrir sur l'ordinateur" : "DJSync, to open on the computer", url: url })
        .catch(function (e) { if (!e || e.name !== "AbortError") copy(); });
      else copy();
    });
  });

  // ---- La vidéo de l'en-tête s'ouvre en grand
  var vbox = $("vbox");
  if (vbox && vbox.showModal) {
    var vv = vbox.querySelector("video");
    document.querySelectorAll("[data-video]").forEach(function (b) {
      b.addEventListener("click", function () {
        vv.poster = "videos/" + b.dataset.video + ".jpg"; vv.src = "videos/" + b.dataset.video + ".mp4";
        vbox.showModal(); vv.play().catch(function () {});
      });
    });
    vbox.querySelector("[data-close]").addEventListener("click", function () { vbox.close(); });
    vbox.addEventListener("click", function (e) { if (e.target === vbox) vbox.close(); });
    vbox.addEventListener("close", function () { vv.pause(); vv.removeAttribute("src"); vv.load(); });
  }
  // ---- Captures : ouvertes en grand (#zbox). Pincer, molette, double appui ou boutons pour zoomer ; glisser pour se
  //      déplacer ; sans zoom, glisser de côté change d'image. Flèches et Échap au clavier.
  var zbox = $("zbox");
  if (zbox && zbox.showModal) (function () {
    var stage = zbox.querySelector(".z-stage"), im = stage.querySelector("img"), cap = zbox.querySelector(".z-cap b"), MAX = 5;
    var list = [], at = 0, k = 1, x = 0, y = 0, pts = {}, start = null, moved = false, lastTap = 0;
    function put() {
      var mx = Math.max(0, (im.offsetWidth * k - stage.clientWidth) / 2), my = Math.max(0, (im.offsetHeight * k - stage.clientHeight) / 2);
      x = Math.min(mx, Math.max(-mx, x)); y = Math.min(my, Math.max(-my, y));
      im.style.transform = "translate(" + x + "px," + y + "px) scale(" + k + ")"; zbox.classList.toggle("zoomed", k > 1.01);
    }
    function zoom(to, cx, cy) {                     // le point visé (cx, cy) reste sous le doigt ou la souris
      var r = stage.getBoundingClientRect(), px = (cx === undefined ? 0 : cx - r.left - r.width / 2), py = (cy === undefined ? 0 : cy - r.top - r.height / 2);
      to = Math.min(MAX, Math.max(1, to)); x = px - (px - x) * to / k; y = py - (py - y) * to / k; k = to; put();
    }
    function open(i) {
      at = (i + list.length) % list.length; var b = list[at], src = [].slice.call(b.querySelectorAll("img")).filter(function (m) { return getComputedStyle(m).display !== "none"; })[0];
      k = 1; x = y = 0; im.src = src.dataset.full; im.alt = src.alt;
      var c = b.querySelector(".cap"), tab = b.closest("[role=tabpanel]");
      cap.textContent = (c || $(tab.getAttribute("aria-labelledby"))).innerText.trim(); put();
    }
    document.querySelectorAll("[data-zoom]").forEach(function (b, i) { list.push(b); b.addEventListener("click", function () { zbox.showModal(); open(i); }); });
    zbox.addEventListener("click", function (e) {
      var b = e.target.closest("[data-z]"); if (!b) return;
      var z = b.dataset.z;
      if (z === "close") zbox.close(); else if (z === "prev") open(at - 1); else if (z === "next") open(at + 1); else zoom(k * (z === "in" ? 1.6 : 1 / 1.6));
    });
    zbox.addEventListener("keydown", function (e) {
      if (e.key === "ArrowLeft") open(at - 1); else if (e.key === "ArrowRight") open(at + 1);
      else if (e.key === "+" || e.key === "=") zoom(k * 1.4); else if (e.key === "-") zoom(k / 1.4); else return;
      e.preventDefault();
    });
    stage.addEventListener("wheel", function (e) { e.preventDefault(); zoom(k * Math.exp(-e.deltaY * .0022), e.clientX, e.clientY); }, { passive: false });
    function two() { var v = Object.keys(pts).map(function (i) { return pts[i]; }); return { d: Math.hypot(v[0].x - v[1].x, v[0].y - v[1].y), x: (v[0].x + v[1].x) / 2, y: (v[0].y + v[1].y) / 2 }; }
    function begin() { var n = Object.keys(pts).length; if (n === 2) { var t = two(); start = { d: t.d, k: k, cx: t.x, cy: t.y }; } else if (n === 1) { var o = pts[Object.keys(pts)[0]]; start = { px: o.x, py: o.y, x: x, y: y }; } else start = null; }
    stage.addEventListener("pointerdown", function (e) { stage.setPointerCapture(e.pointerId); if (!Object.keys(pts).length) moved = false; pts[e.pointerId] = { x: e.clientX, y: e.clientY }; begin(); });
    stage.addEventListener("pointermove", function (e) {
      if (!pts[e.pointerId] || !start) return;
      pts[e.pointerId] = { x: e.clientX, y: e.clientY };
      if (start.d) { var t = two(); moved = true; x += t.x - start.cx; y += t.y - start.cy; start.cx = t.x; start.cy = t.y; zoom(start.k * t.d / start.d, t.x, t.y); return; }
      if (Math.hypot(e.clientX - start.px, e.clientY - start.py) > 8) moved = true;
      if (k > 1.01) { x = start.x + e.clientX - start.px; y = start.y + e.clientY - start.py; put(); }
    });
    ["pointerup", "pointercancel"].forEach(function (tp) { stage.addEventListener(tp, function (e) {
      if (!pts[e.pointerId]) return;
      var one = start && !start.d, dx = one ? e.clientX - start.px : 0, dy = one ? e.clientY - start.py : 0;
      delete pts[e.pointerId];
      if (tp === "pointerup" && one && k <= 1.01 && Math.abs(dx) > 50 && Math.abs(dx) > 2 * Math.abs(dy)) open(at + (dx < 0 ? 1 : -1));
      else if (tp === "pointerup" && !moved) { var now = Date.now(); if (now - lastTap < 320) { zoom(k > 1.01 ? 1 : 2.5, e.clientX, e.clientY); lastTap = 0; } else lastTap = now; }
      begin();
    }); });
    im.addEventListener("load", put); window.addEventListener("resize", put);
    zbox.addEventListener("close", function () { im.removeAttribute("src"); pts = {}; });
  })();

  var card = os && document.querySelector('.os article[data-os="' + os + '"]');
  if (card) { card.classList.add("you"); card.parentNode.insertBefore(card, card.parentNode.firstChild); }

  function whenVisible(el, on, off) {
    if (!("IntersectionObserver" in window)) { on(); return; }
    new IntersectionObserver(function (es) { es.forEach(function (e) { e.isIntersecting ? on() : off(); }); }, { threshold: .25 }).observe(el);
  }

  // ---- Onglets (captures, vidéos) : une pastille glisse sous l'onglet choisi, le panneau entre du bon côté ;
  //      une vidéo cachée s'arrête
  document.querySelectorAll("[role=tablist]").forEach(function (list) {
    var tabs = [].slice.call(list.querySelectorAll("[role=tab]")), ind = document.createElement("span"), curTab = 0;
    ind.className = "ind"; list.appendChild(ind);
    function place() { var t = tabs[curTab]; ind.style.width = t.offsetWidth + "px"; ind.style.height = t.offsetHeight + "px"; ind.style.transform = "translate(" + t.offsetLeft + "px," + t.offsetTop + "px)"; }
    function show(t) {
      var i = tabs.indexOf(t), dir = i > curTab ? "from-right" : "from-left";
      tabs.forEach(function (x, j) {
        var on = j === i, panel = $(x.getAttribute("aria-controls"));
        x.setAttribute("aria-selected", on ? "true" : "false"); x.tabIndex = on ? 0 : -1;
        panel.hidden = !on;
        if (on && i !== curTab && !reduce) { panel.classList.remove("from-left", "from-right"); void panel.offsetWidth; panel.classList.add(dir); }
        if (!on) panel.querySelectorAll("video").forEach(function (v) { v.pause(); });
      });
      if (i !== curTab) { ind.classList.remove("drop"); void ind.offsetWidth; ind.classList.add("drop"); }
      curTab = i; place();
    }
    tabs.forEach(function (t, i) {
      t.addEventListener("click", function () { show(t); });
      t.addEventListener("keydown", function (e) {
        var k = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
        if (k) { var n = tabs[(i + k + tabs.length) % tabs.length]; show(n); n.focus(); }
      });
    });
    if ("ResizeObserver" in window) { var ro = new ResizeObserver(place); tabs.forEach(function (t) { ro.observe(t); }); }
    window.addEventListener("resize", place); place();
    list.classList.add("has-ind");
  });

  // ---- Sommaire du guide : la rubrique lue est marquée
  var toc = document.querySelector(".toc");
  if (toc && "IntersectionObserver" in window) {
    var links = [].slice.call(toc.querySelectorAll("a"));
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (!e.isIntersecting) return;
        links.forEach(function (a) { a.classList.toggle("on", a.getAttribute("href") === "#" + e.target.id); });
      });
    }, { rootMargin: "-30% 0px -60% 0px" });
    links.forEach(function (a) { var s = document.querySelector(a.getAttribute("href")); if (s) io.observe(s); });
  }

  // ---- Apparition au défilement : les blocs marqués .rise montent et apparaissent, l'un après l'autre
  //      dans une même rangée. Sans IntersectionObserver ou avec « réduire les animations » : tout est visible.
  if (!reduce && "IntersectionObserver" in window) {
    document.querySelectorAll("section .kicker, section h2, section .intro").forEach(function (x) { x.classList.add("rise"); });
    var items = [].slice.call(document.querySelectorAll(".rise"));
    document.documentElement.classList.add("anim");
    var ob = new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (!e.isIntersecting) return;
        var sib = [].slice.call(e.target.parentNode.children).filter(function (x) { return x.classList.contains("rise"); });
        e.target.style.transitionDelay = Math.min(4, sib.indexOf(e.target)) * 90 + "ms";
        e.target.classList.add("in"); ob.unobserve(e.target);
      });
    }, { rootMargin: "0px 0px -8% 0px", threshold: .12 });
    items.forEach(function (x) { ob.observe(x); });
  }

  // ---- La platine : une piste de 88 mesures (125 BPM, 8A), 8 parties = 8 hot cues = 8 fonctions.
  //      Une horloge mène tout : la tête de lecture, la boucle vidéo de la partie et, si le son est mis, l'audio.
  var svg = $("deck-svg");
  if (!svg) return;
  var WF = {"o":[85,85,83,70,80,85,83,74,75,85,84,77,71,85,84,79,69,85,84,81,72,92,91,92,76,93,91,92,81,89,91,92,84,84,91,91,87,81,92,94,91,83,94,94,93,80,95,94,94,79,95,93,95,83,91,94,94,87,87,94,94,90,84,94,94,92,86,97,97,96,84,98,97,97,83,98,97,97,87,95,97,98,90,91,96,97,93,88,97,97,95,86,97,96,96,83,99,79,44,43,45,44,42,44,43,44,42,44,45,43,43,43,44,43,43,41,42,36,36,42,42,37,69,92,77,93,92,92,81,89,92,92,85,86,92,93,89,85,95,96,94,85,97,96,95,82,98,96,96,82,98,97,97,87,94,96,97,89,91,96,97,92,87,96,97,94,86,97,96,96,76,85,82,78,61,76,76,70,58,65,67,63,54,55,57,56,47,43,49,46,41,32,41,35,33,23,29,26,23,17],"c":[23,23,20,20,24,23,18,22,21,23,18,23,20,24,19,23,20,25,18,24,27,39,29,40,34,39,36,33,36,38,38,30,37,36,38,28,38,35,42,55,60,56,62,55,60,39,61,55,62,52,61,59,58,46,53,61,56,56,59,62,57,56,42,61,57,60,57,62,57,63,39,64,58,63,54,65,62,59,49,55,62,58,58,59,61,57,60,45,64,57,63,57,62,58,63,41,63,46,19,19,20,18,15,19,18,19,12,18,19,19,14,18,19,19,14,18,18,16,11,18,19,16,22,40,32,40,38,34,35,40,38,31,36,38,43,39,48,51,62,62,70,56,63,55,62,39,64,57,62,54,64,61,61,48,54,59,58,58,61,62,58,59,42,63,58,61,57,63,57,63,29,24,17,21,17,19,18,15,14,15,15,11,11,12,11,9,9,7,9,6,6,5,6,4,4,3,3,2,2,1]};
  var BARS = 88, BAR = 60 / 125 * 4, LEN = BARS * BAR, NS = "http://www.w3.org/2000/svg";
  var STARTS = [0, 9, 17, 29, 43, 51, 62, 75], POS = STARTS.map(function (b) { return b / BARS; });
  var COLORS = ["#3ee06d", "#ff4d6d", "#ff9a3c", "#ffd84a", "#34d6e0", "#6b8cff", "#b79cff", "#ff5fd2"];   // --A à --H de style.css
  var CUES = ["A", "B", "C", "D", "E", "F", "G", "H"];
  function el(name, attrs) { var e = document.createElementNS(NS, name); for (var k in attrs) e.setAttribute(k, attrs[k]); return e; }
  function wave(arr) {
    var d = "", n = arr.length, w = 1000 / n;
    for (var i = 0; i < n; i++) { var a = arr[i] / 99 * 48; d += "M" + (i * w).toFixed(2) + " " + (50 - a).toFixed(2) + "h" + (w * .62).toFixed(2) + "v" + (2 * a).toFixed(2) + "h-" + (w * .62).toFixed(2) + "z"; }
    return d;
  }
  // ---- Forme d'onde agrandie (C350 ; 1.5.1 : au-dessus des pads) : la même piste défile sous une tête fixe ; se tire
  //      à la souris ou au doigt. lane(t) la place à l'instant t.
  var lane = (function () {
    var cv = $("lane-cv"), box = cv.parentNode, ctx = cv.getContext("2d"), STEP = 64, N = BARS * STEP, low = [], mids = [], high = [];
    for (var i = 0; i < N; i++) {
      var at = i / N * WF.o.length, k = Math.floor(at), o = WF.o[k] / 99, c = WF.c[k] / 99, beat = (i % 16) / 16;
      var n = Math.abs(Math.sin(i * 12.9898) * 43758.5453) % 1, kick = Math.exp(-beat * 4.2), off = Math.exp(-Math.abs(beat - .5) * 9);
      low.push(o * (.3 + .68 * kick)); mids.push(Math.min(o, c * 1.1) * (.34 + .34 * kick + .3 * off) * (.7 + .5 * n)); high.push(c * (.12 + .5 * off + .3 * kick) * (.5 + .6 * n));
    }
    var W = 0, H = 0, pos = 0, drag = null;
    function band(arr, color, from, to, x0, px) {
      ctx.beginPath();
      for (var i = from; i <= to; i++) ctx.lineTo(x0 + i * px, H / 2 - arr[(i % N + N) % N] * H * .44);
      for (i = to; i >= from; i--) ctx.lineTo(x0 + i * px, H / 2 + arr[(i % N + N) % N] * H * .44);
      ctx.fillStyle = color; ctx.fill();
    }
    function paint() {
      var bar = W < 560 ? 110 : 168, px = bar / STEP, x0 = W / 2 - pos / BAR * bar, from = Math.floor(-x0 / px) - 1, to = Math.ceil((W - x0) / px) + 1;
      ctx.clearRect(0, 0, W, H);
      band(low, "#7c5ce0", from, to, x0, px); band(mids, "#f0962e", from, to, x0, px); band(high, "#f7ecd8", from, to, x0, px);
      ctx.font = "600 10px Archivo, sans-serif"; ctx.textBaseline = "top";
      for (var b = Math.floor(from / 16); b <= to / 16; b++) {                  // grille : un trait par temps, rouge au premier temps
        var x = x0 + b * bar / 4, first = b % 4 === 0;
        ctx.fillStyle = first ? "rgba(255,77,94,.9)" : "rgba(255,255,255,.45)";
        ctx.fillRect(x - .5, 0, 1, first ? 9 : 5); ctx.fillRect(x - .5, H - (first ? 9 : 5), 1, first ? 9 : 5);
      }
      for (var lap = -1; lap <= 1; lap++) STARTS.forEach(function (s, i) {
        var x = x0 + (s + lap * BARS) * bar; if (x < -20 || x > W + 20) return;
        ctx.fillStyle = COLORS[i]; ctx.fillRect(x - 1, 0, 2, H); ctx.fillRect(x - 1, 0, 16, 16);
        ctx.fillStyle = "#0b0c0e"; ctx.font = "800 11px Archivo, sans-serif"; ctx.fillText(CUES[i], x + 3, 3);
      });
    }
    function size() { var d = Math.min(2, window.devicePixelRatio || 1); W = box.clientWidth; H = box.clientHeight; cv.width = W * d; cv.height = H * d; ctx.setTransform(d, 0, 0, d, 0, 0); paint(); }
    box.addEventListener("pointerdown", function (e) { drag = { x: e.clientX, pos: pos }; grab(true); box.classList.add("dragging"); box.setPointerCapture(e.pointerId); });
    box.addEventListener("pointermove", function (e) { if (drag) seek(((drag.pos - (e.clientX - drag.x) / (W < 560 ? 110 : 168) * BAR) % LEN + LEN) % LEN); });
    ["pointerup", "pointercancel"].forEach(function (tp) { box.addEventListener(tp, function () { if (!drag) return; drag = null; box.classList.remove("dragging"); grab(false); }); });
    if ("ResizeObserver" in window) new ResizeObserver(size).observe(box); else window.addEventListener("resize", size);
    size();
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(paint);
    return function (x) { pos = x; paint(); };
  })();
  // Fin de page : la piste entière, en bas du dernier panneau
  if ($("last-wave")) [[WF.o, "#7c5ce0"], [WF.c, "#f0962e"], [WF.c.map(function (v) { return v * .45; }), "#f7ecd8"]].forEach(function (l) {
    $("last-wave").appendChild(el("path", { d: wave(l[0]), fill: l[1] }));
  });
  var defs = el("defs", {}), clipPath = el("clipPath", { id: "played" }), rect = el("rect", { x: 0, y: 0, width: 0, height: 100 });
  clipPath.appendChild(rect); defs.appendChild(clipPath); svg.appendChild(defs);
  for (var b = 0; b <= BARS; b += 4) svg.appendChild(el("rect", { x: b / BARS * 1000, y: 0, width: b % 16 ? .6 : 1.2, height: 100, fill: b % 16 ? "#26292e" : "#4a4f58" }));
  // Trois bandes : graves violets, médiums orange, aigus blancs ; la partie déjà jouée est assombrie
  var mid = WF.o.map(function (v, i) { return WF.c[i] + (v - WF.c[i]) * .5; });
  svg.appendChild(el("path", { d: wave(WF.o), fill: "#7c5ce0" }));
  svg.appendChild(el("path", { d: wave(mid), fill: "#f0962e" }));
  svg.appendChild(el("path", { d: wave(WF.c.map(function (v) { return v * .6; })), fill: "#f7ecd8" }));
  svg.appendChild(el("rect", { x: 0, y: 0, width: 1000, height: 100, fill: "#101114", "fill-opacity": .62, "clip-path": "url(#played)" }));
  var flagEls = [];
  CUES.forEach(function (c, i) {
    var f = document.createElement("span"); f.className = "flag"; f.textContent = c;
    f.style.left = POS[i] * 100 + "%"; f.style.background = "var(--" + c + ")"; $("deck-flags").appendChild(f); flagEls.push(f);
  });

  var head = $("deck-head"), time = $("deck-time"), track = $("deck-track"), box = $("deckbox"), playBtn = $("deck-play");
  var panels = [].slice.call(document.querySelectorAll("#info .panel")), pads = [].slice.call(document.querySelectorAll("#pads .pad"));
  var audio = $("deck-audio"), sndBtn = $("deck-sound");
  var t = 0, cur = -1, inView = false, userPaused = !!reduce, sound = false, last = null, dragging = false;
  var hold = false;                                   // pad choisi sans le son : la partie tourne en boucle, le temps de lire
  function partAt(x) { var i = 0; for (var k = 0; k < 8; k++) if (x >= STARTS[k] * BAR) i = k; return i; }
  function endOf(i) { return i < 7 ? STARTS[i + 1] * BAR : LEN; }
  function running() { return inView && !userPaused && !dragging; }
  function draw() {
    var p = t / LEN; rect.setAttribute("width", p * 1000); head.style.left = p * 100 + "%"; lane(t);
    var r = Math.round(LEN - t); time.textContent = "-" + Math.floor(r / 60) + ":" + ("0" + r % 60).slice(-2);
  }
  function select(i) {
    if (i === cur) return;
    cur = i;
    panels.forEach(function (x, j) { x.classList.toggle("on", j === i); });
    pads.forEach(function (x, j) { x.setAttribute("aria-pressed", j === i ? "true" : "false"); });
    flagEls.forEach(function (x, j) { x.classList.toggle("on", j === i); });
    box.style.setProperty("--c", "var(--" + CUES[i] + ")");
  }
  function seek(x) {
    t = Math.min(LEN - .01, Math.max(0, x)); select(partAt(t)); draw();
    if (sound && audio.readyState) audio.currentTime = t;
  }
  function frame(ts) {
    if (last !== null && running()) {
      t += Math.min(.1, (ts - last) / 1000);
      if (hold && t >= endOf(cur)) seek(STARTS[cur] * BAR);
      else if (t >= LEN) seek(0);
      var i = partAt(t); if (i !== cur) select(i);
      draw();
      if (sound && !audio.paused && !audio.seeking && Math.abs(audio.currentTime - t) > .3) audio.currentTime = t;
    }
    last = ts; requestAnimationFrame(frame);
  }
  function setPlaying() {
    playBtn.setAttribute("aria-pressed", userPaused ? "false" : "true");
    if (running() && sound) audio.play().catch(function () {}); else audio.pause();
  }
  function grab(on) { dragging = on; if (on) hold = false; else userPaused = false; setPlaying(); }
  playBtn.addEventListener("click", function () { userPaused = !userPaused; setPlaying(); });
  pads.forEach(function (pad, i) {
    pad.addEventListener("click", function () { userPaused = false; hold = !sound; seek(STARTS[i] * BAR); setPlaying(); });
  });
  sndBtn.addEventListener("click", function () {
    sound = !sound; sndBtn.setAttribute("aria-pressed", sound ? "true" : "false");
    if (sound) {
      if (!audio.getAttribute("src")) audio.src = audio.dataset.src;
      userPaused = false; hold = false;
      var go = function () { audio.currentTime = t; setPlaying(); };
      if (audio.readyState) go(); else { audio.addEventListener("loadedmetadata", go, { once: true }); audio.load(); }
    } else audio.pause();
  });
  function seekAt(x) { var r = track.getBoundingClientRect(); seek((x - r.left) / r.width * LEN); }
  track.addEventListener("pointerdown", function (e) { track.classList.add("dragging"); track.setPointerCapture(e.pointerId); grab(true); seekAt(e.clientX); });
  track.addEventListener("pointermove", function (e) { if (track.classList.contains("dragging")) seekAt(e.clientX); });
  ["pointerup", "pointercancel"].forEach(function (tp) {
    track.addEventListener(tp, function () { if (!track.classList.contains("dragging")) return; track.classList.remove("dragging"); grab(false); });
  });
  select(0); draw();
  whenVisible(box, function () {
    inView = true; setPlaying();
  }, function () {
    inView = false; setPlaying();
  });
  requestAnimationFrame(frame);
})();

// ---- 1.4.5 (C265) : étoile GitHub ; (C266 B) : clics comptés par GoatCounter s'il est chargé
(function () {
  // Compteur écrit au build par pages.yml (aucun appel extérieur ici) ; sans build : masqué
  document.querySelectorAll("[data-stars]").forEach(function (n) {
    var v = parseInt(n.textContent, 10);
    if (isNaN(v) || v < 1) n.classList.add("none"); else n.textContent = v >= 1000 ? (v / 1000).toFixed(1).replace(/\.0$/, "") + "k" : String(v);
  });
  function count(name) {
    try { if (window.goatcounter && window.goatcounter.count) window.goatcounter.count({ path: name, title: name, event: true }); } catch (e) {}
  }
  var toast = document.getElementById("star-toast"), shown = false;
  function showToast() {
    if (!toast || shown) return;
    shown = true;                                       // une fois par visite ; rien n'est enregistré
    setTimeout(function () { toast.hidden = false; }, 1200);
  }
  if (toast) toast.querySelector("[data-close]").addEventListener("click", function () { toast.hidden = true; });
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-send], [data-video], [data-zoom]");
    if (b) { count(b.dataset.send || (b.dataset.video ? "video-" + b.dataset.video : "capture")); return; }
    var a = e.target.closest && e.target.closest("a");
    if (!a) return;
    var href = a.getAttribute("href") || "";
    if (a.dataset.ev) { count(a.dataset.ev); if (toast && toast.contains(a)) toast.hidden = true; return; }
    var m = href.match(/releases\/latest\/download\/(.+)$/);
    if (m) { count("download-" + m[1]); showToast(); }
    else if (/\/releases\/latest$/.test(href)) { count("download-releases"); showToast(); }
  });
})();

// ---- Verre liquide : reflet qui suit la souris, barre qui se resserre au défilement, et fond déformé près des bords.
//      La déformation passe par un filtre SVG dans backdrop-filter : Chromium sur ordinateur seulement ; ailleurs, le CSS garde un léger flou.
(function () {
  var root = document.documentElement, els = [].slice.call(document.querySelectorAll(".glass"));
  function onScroll() { var y = window.scrollY; if (y > 60) root.classList.add("scrolled"); else if (y < 20) root.classList.remove("scrolled"); }
  window.addEventListener("scroll", onScroll, { passive: true }); onScroll();
  els.forEach(function (g) {
    (g.classList.contains("bar-glass") ? g.parentNode : g).addEventListener("pointermove", function (e) {
      var r = g.getBoundingClientRect(); g.style.setProperty("--gx", ((e.clientX - r.left) / r.width * 100).toFixed(1) + "%");
    });
  });
  if (!navigator.userAgentData || !("ResizeObserver" in window) || !matchMedia("(hover: hover) and (pointer: fine)").matches) return;   // téléphones : flou seul, plus léger
  var NS = "http://www.w3.org/2000/svg", holder = document.createElementNS(NS, "svg");
  holder.setAttribute("width", 0); holder.setAttribute("height", 0); holder.setAttribute("aria-hidden", "true"); holder.style.position = "absolute";
  document.body.appendChild(holder);
  function make(name, at, parent) { var e = document.createElementNS(NS, name); for (var k in at) e.setAttribute(k, at[k]); parent.appendChild(e); return e; }
  // Carte de déplacement : neutre au centre, vers l'intérieur sur une bande le long du bord arrondi (forme d'une lentille)
  function map(w, h, rad, band) {
    var c = document.createElement("canvas"); c.width = w; c.height = h;
    var x = c.getContext("2d"), im = x.createImageData(w, h), d = im.data, cx = w / 2, cy = h / 2;
    for (var j = 0; j < h; j++) for (var i = 0; i < w; i++) {
      var px = i + .5 - cx, py = j + .5 - cy, qx = Math.abs(px) - (cx - rad), qy = Math.abs(py) - (cy - rad);
      var ox = Math.max(qx, 0), oy = Math.max(qy, 0), l = Math.hypot(ox, oy), depth = rad - l - Math.min(Math.max(qx, qy), 0), nx = 0, ny = 0;
      if (l > 0) { nx = ox / l; ny = oy / l; } else if (qx > qy) nx = 1; else ny = 1;
      var f = depth < band ? Math.pow(1 - Math.max(0, depth) / band, 2) : 0, o = (j * w + i) * 4;
      d[o] = 128 - Math.sign(px) * nx * f * 127; d[o + 1] = 128 - Math.sign(py) * ny * f * 127; d[o + 2] = 128; d[o + 3] = 255;
    }
    x.putImageData(im, 0, 0); return c.toDataURL();
  }
  els.forEach(function (g, n) {
    var f = make("filter", { id: "lens" + n, x: 0, y: 0, filterUnits: "userSpaceOnUse", primitiveUnits: "userSpaceOnUse", "color-interpolation-filters": "sRGB" }, holder);
    var img = make("feImage", { x: 0, y: 0, result: "m", preserveAspectRatio: "none" }, f), timer = 0, was = "";
    make("feDisplacementMap", { "in": "SourceGraphic", in2: "m", scale: 70, xChannelSelector: "R", yChannelSelector: "G" }, f);
    function size() {
      var w = g.offsetWidth, h = g.offsetHeight; if (!w || !h || was === w + "x" + h) return;
      was = w + "x" + h;
      var rad = Math.min(parseFloat(getComputedStyle(g).borderRadius) || 0, w / 2, h / 2);
      if (/%/.test(getComputedStyle(g).borderRadius)) rad = Math.min(w, h) / 2;
      [f, img].forEach(function (e) { e.setAttribute("width", w); e.setAttribute("height", h); });
      img.setAttribute("href", map(w, h, rad, Math.min(22, h * .4)));
      g.style.setProperty("--lens", "url(#lens" + n + ")");
    }
    new ResizeObserver(function () { clearTimeout(timer); timer = setTimeout(size, 120); }).observe(g); size();
  });
})();
