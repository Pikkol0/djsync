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
  } else if (main && mobile) {
    main.href = "#install";
    main.querySelector(".label").innerHTML = '<span class="en">Get it for your computer</span><span class="fr" lang="fr">L\'avoir sur votre ordinateur</span>';
    if ($("dl-note")) $("dl-note").innerHTML = '<span class="en">DJSync runs on Windows, macOS and Linux, from your USB drive. Open this page on your computer to download it.</span>' +
      '<span class="fr" lang="fr">DJSync tourne sous Windows, macOS et Linux, depuis votre clé USB. Ouvrez cette page sur votre ordinateur pour le télécharger.</span>';
  }
  var card = os && document.querySelector('.os article[data-os="' + os + '"]');
  if (card) { card.classList.add("you"); card.parentNode.insertBefore(card, card.parentNode.firstChild); }

  function whenVisible(el, on, off) {
    if (!("IntersectionObserver" in window)) { on(); return; }
    new IntersectionObserver(function (es) { es.forEach(function (e) { e.isIntersecting ? on() : off(); }); }, { threshold: .25 }).observe(el);
  }

  // ---- Lecteurs avec couverture (la visite dans l'en-tête) : un clic lance la vidéo avec le son
  document.querySelectorAll(".player").forEach(function (pl) {
    var v = pl.querySelector("video"), cover = pl.querySelector(".cover");
    cover.addEventListener("click", function () { pl.classList.add("playing"); v.controls = true; v.play().catch(function () {}); });
    v.addEventListener("play", function () { pl.classList.add("playing"); v.controls = true; });
  });

  // ---- En-tête : la visite complète par défaut ; le bouton à côté passe à la version courte (cadre en portrait), et retour
  var alt = $("hero-alt"), hp = $("hero-player");
  var SRC = { tour: ["videos/djsync-tour.mp4", "clips/tour-poster.jpg"], short: ["videos/djsync-short.mp4", "videos/djsync-short.jpg"] };
  if (alt && hp) alt.addEventListener("click", function () {
    var to = alt.dataset.v, v = hp.querySelector("video"), wasPlaying = !v.paused;
    v.pause(); v.src = SRC[to][0]; v.poster = SRC[to][1]; hp.dataset.v = to;
    $("hero-window").classList.toggle("portrait", to === "short");
    alt.dataset.v = to === "short" ? "tour" : "short";
    if (wasPlaying) v.play().catch(function () {}); else { hp.classList.remove("playing"); v.controls = false; }
  });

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

  // ---- En-tête : la fenêtre de la visite bouge un peu avec le défilement (se redresse, monte légèrement),
  //      sans jamais passer devant le reste. Rien si « réduire les animations ».
  var shot = document.querySelector(".hero-shot");
  if (shot && !reduce) {
    var win = shot.querySelector(".window"), wide = window.matchMedia("(min-width: 1040px)"), ticking = false;
    var move = function () {
      ticking = false;
      var r = shot.getBoundingClientRect(), vh = window.innerHeight;
      var k = Math.min(1, Math.max(0, (vh - r.top) / (vh + r.height)));   // 0 en bas de l'écran, 1 en haut
      var e = Math.min(1, Math.max(0, (k - .35) / .45));
      win.style.transform = wide.matches
        ? "rotateY(" + (-12 * (1 - e)) + "deg) rotateX(" + (4 * (1 - e)) + "deg) translateY(" + (-24 * e) + "px)"
        : "rotateX(" + (10 * (1 - Math.min(1, k * 2))) + "deg) scale(" + (.94 + .06 * Math.min(1, k * 2)) + ")";
    };
    window.addEventListener("scroll", function () { if (!ticking) { ticking = true; requestAnimationFrame(move); } }, { passive: true });
    window.addEventListener("resize", move);
    move();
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
  //      La page prend la couleur du cue joué tant que la platine est à l'écran.
  var svg = $("deck-svg");
  if (!svg) return;
  var WF = {"o":[85,85,83,70,80,85,83,74,75,85,84,77,71,85,84,79,69,85,84,81,72,92,91,92,76,93,91,92,81,89,91,92,84,84,91,91,87,81,92,94,91,83,94,94,93,80,95,94,94,79,95,93,95,83,91,94,94,87,87,94,94,90,84,94,94,92,86,97,97,96,84,98,97,97,83,98,97,97,87,95,97,98,90,91,96,97,93,88,97,97,95,86,97,96,96,83,99,79,44,43,45,44,42,44,43,44,42,44,45,43,43,43,44,43,43,41,42,36,36,42,42,37,69,92,77,93,92,92,81,89,92,92,85,86,92,93,89,85,95,96,94,85,97,96,95,82,98,96,96,82,98,97,97,87,94,96,97,89,91,96,97,92,87,96,97,94,86,97,96,96,76,85,82,78,61,76,76,70,58,65,67,63,54,55,57,56,47,43,49,46,41,32,41,35,33,23,29,26,23,17],"c":[23,23,20,20,24,23,18,22,21,23,18,23,20,24,19,23,20,25,18,24,27,39,29,40,34,39,36,33,36,38,38,30,37,36,38,28,38,35,42,55,60,56,62,55,60,39,61,55,62,52,61,59,58,46,53,61,56,56,59,62,57,56,42,61,57,60,57,62,57,63,39,64,58,63,54,65,62,59,49,55,62,58,58,59,61,57,60,45,64,57,63,57,62,58,63,41,63,46,19,19,20,18,15,19,18,19,12,18,19,19,14,18,19,19,14,18,18,16,11,18,19,16,22,40,32,40,38,34,35,40,38,31,36,38,43,39,48,51,62,62,70,56,63,55,62,39,64,57,62,54,64,61,61,48,54,59,58,58,61,62,58,59,42,63,58,61,57,63,57,63,29,24,17,21,17,19,18,15,14,15,15,11,11,12,11,9,9,7,9,6,6,5,6,4,4,3,3,2,2,1]};
  var BARS = 88, BAR = 60 / 125 * 4, LEN = BARS * BAR, NS = "http://www.w3.org/2000/svg";
  var STARTS = [0, 9, 17, 29, 43, 51, 62, 75], POS = STARTS.map(function (b) { return b / BARS; });
  var CUES = ["A", "B", "C", "D", "E", "F", "G", "H"];
  var COLORS = ["#3ee06d", "#ff4d6d", "#ff9a3c", "#ffd84a", "#34d6e0", "#6b8cff", "#b79cff", "#ff5fd2"];
  function el(name, attrs) { var e = document.createElementNS(NS, name); for (var k in attrs) e.setAttribute(k, attrs[k]); return e; }
  function wave(arr) {
    var d = "", n = arr.length, w = 1000 / n;
    for (var i = 0; i < n; i++) { var a = arr[i] / 99 * 48; d += "M" + (i * w).toFixed(2) + " " + (50 - a).toFixed(2) + "h" + (w * .62).toFixed(2) + "v" + (2 * a).toFixed(2) + "h-" + (w * .62).toFixed(2) + "z"; }
    return d;
  }
  var defs = el("defs", {}), clipPath = el("clipPath", { id: "played" }), rect = el("rect", { x: 0, y: 0, width: 0, height: 100 });
  clipPath.appendChild(rect); defs.appendChild(clipPath); svg.appendChild(defs);
  for (var b = 0; b <= BARS; b += 4) svg.appendChild(el("rect", { x: b / BARS * 1000, y: 0, width: b % 16 ? .6 : 1.2, height: 100, fill: b % 16 ? "#231e2f" : "#3a3348" }));
  var outer = wave(WF.o), core = wave(WF.c);
  svg.appendChild(el("path", { d: outer, fill: "#3e3360" }));
  svg.appendChild(el("path", { d: core, fill: "#6f6390" }));
  var lit = el("g", { "clip-path": "url(#played)" });
  lit.appendChild(el("path", { d: outer, fill: "#b79cff" }));
  lit.appendChild(el("path", { d: core, fill: "#f4efff" }));
  svg.appendChild(lit);
  var flagEls = [];
  CUES.forEach(function (c, i) {
    var f = document.createElement("span"); f.className = "flag"; f.textContent = c;
    f.style.left = POS[i] * 100 + "%"; f.style.background = "var(--" + c + ")"; $("deck-flags").appendChild(f); flagEls.push(f);
  });
  for (var m = 0; m < BARS; m += 16) { var s = document.createElement("span"); s.textContent = m + 1; s.style.left = m / BARS * 100 + "%"; $("deck-bars").appendChild(s); }

  var root = document.documentElement, head = $("deck-head"), time = $("deck-time"), track = $("deck-track"), box = $("deckbox");
  var video = $("clip"), stage = $("stage"), panels = [].slice.call(document.querySelectorAll("#info .panel"));
  var pads = [].slice.call(document.querySelectorAll("#pads .pad")), audio = $("deck-audio"), sndBtn = $("deck-sound");
  var t = 0, cur = -1, inView = false, userPaused = !!reduce, sound = false, last = null, dragging = false;
  function partAt(x) { var i = 0; for (var k = 0; k < 8; k++) if (x >= STARTS[k] * BAR) i = k; return i; }
  function running() { return inView && !userPaused && !dragging; }
  function draw() {
    var p = t / LEN; rect.setAttribute("width", p * 1000); head.style.left = p * 100 + "%";
    var r = Math.round(LEN - t); time.textContent = "-" + Math.floor(r / 60) + ":" + ("0" + r % 60).slice(-2);
  }
  function syncVideo(force) {
    var want = t - STARTS[cur] * BAR;
    if (!video.duration) return;
    want = Math.min(want, video.duration - .05);
    if (force || (!video.seeking && Math.abs(video.currentTime - want) > .4)) video.currentTime = Math.max(0, want);
    if (running() && video.paused) video.play().catch(function () {});
  }
  function select(i) {
    if (i === cur) return;
    cur = i;
    panels.forEach(function (x, j) { x.classList.toggle("on", j === i); });
    pads.forEach(function (x, j) { x.setAttribute("aria-pressed", j === i ? "true" : "false"); });
    flagEls.forEach(function (x, j) { x.classList.toggle("on", j === i); });
    box.style.setProperty("--c", "var(--" + CUES[i] + ")");
    $("stage-letter").textContent = CUES[i];
    if (inView) { root.style.setProperty("--brand", COLORS[i]); root.style.setProperty("--on-brand", "#120d1a"); }
    var name = panels[i].dataset.clip;
    video.poster = "clips/" + name + ".jpg";
    video.src = "clips/" + name + ".mp4";
    video.addEventListener("loadedmetadata", function () { syncVideo(true); }, { once: true });
  }
  function seek(x) {
    t = Math.min(LEN - .01, Math.max(0, x)); select(partAt(t)); syncVideo(true); draw();
    if (sound && audio.readyState) audio.currentTime = t;
  }
  function frame(ts) {
    if (last !== null && running()) {
      t += Math.min(.1, (ts - last) / 1000);
      if (t >= LEN) seek(0);
      var i = partAt(t); if (i !== cur) select(i);
      draw(); syncVideo(false);
      if (sound && !audio.paused && !audio.seeking && Math.abs(audio.currentTime - t) > .3) audio.currentTime = t;
    }
    last = ts; requestAnimationFrame(frame);
  }
  function setPlaying() {
    stage.classList.toggle("paused", !running());
    if (running()) { video.play().catch(function () {}); if (sound) audio.play().catch(function () {}); }
    else { video.pause(); audio.pause(); }
  }
  $("stage-play").addEventListener("click", function () { userPaused = false; setPlaying(); });
  video.addEventListener("click", function () { userPaused = true; setPlaying(); });
  pads.forEach(function (pad, i) {
    pad.addEventListener("click", function () { userPaused = false; seek(STARTS[i] * BAR); setPlaying(); });
  });
  sndBtn.addEventListener("click", function () {
    sound = !sound; sndBtn.setAttribute("aria-pressed", sound ? "true" : "false");
    if (sound) {
      if (!audio.getAttribute("src")) audio.src = audio.dataset.src;
      userPaused = false;
      var go = function () { audio.currentTime = t; setPlaying(); };
      if (audio.readyState) go(); else { audio.addEventListener("loadedmetadata", go, { once: true }); audio.load(); }
    } else audio.pause();
  });
  function seekAt(x) { var r = track.getBoundingClientRect(); seek((x - r.left) / r.width * LEN); }
  track.addEventListener("pointerdown", function (e) { dragging = true; track.classList.add("dragging"); track.setPointerCapture(e.pointerId); seekAt(e.clientX); setPlaying(); });
  track.addEventListener("pointermove", function (e) { if (dragging) seekAt(e.clientX); });
  ["pointerup", "pointercancel"].forEach(function (tp) {
    track.addEventListener(tp, function () { if (!dragging) return; dragging = false; track.classList.remove("dragging"); userPaused = false; setPlaying(); });
  });
  select(0); draw();
  whenVisible(box, function () {
    inView = true; root.style.setProperty("--brand", COLORS[cur]); root.style.setProperty("--on-brand", "#120d1a"); setPlaying();
  }, function () {
    inView = false; root.style.removeProperty("--brand"); root.style.removeProperty("--on-brand"); setPlaying();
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
    var a = e.target.closest && e.target.closest("a");
    if (!a) return;
    var href = a.getAttribute("href") || "";
    if (a.dataset.ev) { count(a.dataset.ev); if (toast && toast.contains(a)) toast.hidden = true; return; }
    var m = href.match(/releases\/latest\/download\/(.+)$/);
    if (m) { count("download-" + m[1]); showToast(); }
    else if (/\/releases\/latest$/.test(href)) { count("download-releases"); showToast(); }
  });
})();
