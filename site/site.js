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

  // ---- Onglets (captures, vidéos) : un seul panneau visible ; une vidéo cachée s'arrête
  document.querySelectorAll("[role=tablist]").forEach(function (list) {
    var tabs = [].slice.call(list.querySelectorAll("[role=tab]"));
    function show(t) {
      tabs.forEach(function (x) {
        var on = x === t, panel = $(x.getAttribute("aria-controls"));
        x.setAttribute("aria-selected", on ? "true" : "false"); x.tabIndex = on ? 0 : -1;
        panel.hidden = !on;
        if (!on) panel.querySelectorAll("video").forEach(function (v) { v.pause(); });
      });
    }
    tabs.forEach(function (t, i) {
      t.addEventListener("click", function () { show(t); });
      t.addEventListener("keydown", function (e) {
        var k = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
        if (k) { var n = tabs[(i + k + tabs.length) % tabs.length]; show(n); n.focus(); }
      });
    });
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

  // ---- La platine : 8 hot cues = 8 fonctions ; la tête de lecture suit la boucle de la fonction
  var svg = $("deck-svg");
  if (!svg) return;
  var N = 200, BARS = 128, NS = "http://www.w3.org/2000/svg";
  var CUES = ["A", "B", "C", "D", "E", "F", "G", "H"], POS = [.02, .14, .27, .39, .52, .64, .76, .88];
  function env(t) {
    if (t < .12) return .34; if (t < .25) return .34 + (t - .12) / .13 * .4; if (t < .5) return .94;
    if (t < .62) return .3; if (t < .68) return .3 + (t - .62) / .06 * .5; if (t < .92) return 1; return 1 - (t - .92) / .08 * .7;
  }
  function wave(scale) {
    var d = "", w = 1000 / N;
    for (var i = 0; i < N; i++) {
      var n = Math.abs(Math.sin(i * 12.9898) * 43758.5453 % 1);
      var a = env(i / N) * (.62 + .38 * n) * (i % 4 === 0 ? 1 : .86) * scale * 48;
      d += "M" + (i * w).toFixed(2) + " " + (50 - a).toFixed(2) + "h" + (w * .62).toFixed(2) + "v" + (2 * a).toFixed(2) + "h-" + (w * .62).toFixed(2) + "z";
    }
    return d;
  }
  function el(name, attrs) { var e = document.createElementNS(NS, name); for (var k in attrs) e.setAttribute(k, attrs[k]); return e; }
  var defs = el("defs", {}), clipPath = el("clipPath", { id: "played" }), rect = el("rect", { x: 0, y: 0, width: 0, height: 100 });
  clipPath.appendChild(rect); defs.appendChild(clipPath); svg.appendChild(defs);
  for (var b = 0; b <= BARS; b += 4) svg.appendChild(el("rect", { x: b / BARS * 1000, y: 0, width: b % 16 ? .6 : 1.2, height: 100, fill: b % 16 ? "#231e2f" : "#3a3348" }));
  var outer = wave(1), core = wave(.5);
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

  var head = $("deck-head"), time = $("deck-time"), track = $("deck-track"), LEN = 312, box = $("deckbox");
  var video = $("clip"), stage = $("stage"), panels = [].slice.call(document.querySelectorAll("#info .panel"));
  var pads = [].slice.call(document.querySelectorAll("#pads .pad")), cur = -1, p = POS[0], inView = false, dragging = false;
  function draw() {
    rect.setAttribute("width", p * 1000); head.style.left = p * 100 + "%";
    var r = Math.round(LEN * (1 - p)); time.textContent = "-0" + Math.floor(r / 60) + ":" + ("0" + r % 60).slice(-2);
  }
  function segEnd(i) { return i < 7 ? POS[i + 1] : 1; }
  function select(i, fromScrub) {
    if (i === cur) return;
    cur = i;
    var c = CUES[i];
    panels.forEach(function (x, j) { x.classList.toggle("on", j === i); });
    pads.forEach(function (x, j) { x.setAttribute("aria-pressed", j === i ? "true" : "false"); });
    flagEls.forEach(function (x, j) { x.classList.toggle("on", j === i); });
    box.style.setProperty("--c", "var(--" + c + ")");
    $("stage-letter").textContent = c;
    var name = panels[i].dataset.clip;
    video.poster = "clips/" + name + ".jpg";
    video.src = "clips/" + name + ".mp4";
    if (!fromScrub) { p = POS[i]; draw(); }
    if (!reduce && inView) video.play().catch(function () {});
    else stage.classList.add("paused");
  }
  video.addEventListener("play", function () { stage.classList.remove("paused"); });
  video.addEventListener("pause", function () { if (!video.ended) stage.classList.add("paused"); });
  video.addEventListener("timeupdate", function () {
    if (dragging || !video.duration) return;
    p = POS[cur] + (segEnd(cur) - POS[cur]) * Math.min(1, video.currentTime / video.duration); draw();
  });
  video.addEventListener("ended", function () { select((cur + 1) % 8); });
  $("stage-play").addEventListener("click", function () { video.play().catch(function () {}); });
  video.addEventListener("click", function () { if (!video.paused) video.pause(); });
  pads.forEach(function (pad, i) {
    pad.addEventListener("click", function () { cur = -1; select(i); video.play().catch(function () {}); });
  });
  function seekAt(x) {
    var r = track.getBoundingClientRect(); p = Math.min(.999, Math.max(0, (x - r.left) / r.width)); draw();
    var i = 0; for (var k = 0; k < 8; k++) if (p >= POS[k]) i = k;
    select(i, true);
    var go = function () { video.currentTime = Math.max(0, Math.min(.98, (p - POS[i]) / (segEnd(i) - POS[i]))) * video.duration; };
    if (video.duration) go(); else video.addEventListener("loadedmetadata", go, { once: true });
  }
  track.addEventListener("pointerdown", function (e) { dragging = true; track.classList.add("dragging"); track.setPointerCapture(e.pointerId); seekAt(e.clientX); });
  track.addEventListener("pointermove", function (e) { if (dragging) seekAt(e.clientX); });
  ["pointerup", "pointercancel"].forEach(function (t) {
    track.addEventListener(t, function () { if (!dragging) return; dragging = false; track.classList.remove("dragging"); video.play().catch(function () {}); });
  });
  select(0);
  whenVisible(box, function () { inView = true; if (!reduce) video.play().catch(function () {}); }, function () { inView = false; video.pause(); });
})();
