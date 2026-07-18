/* ATLAS dashboard UI — shared interaction + QA layer.
 * Purely client-side (no backend). Makes every button/link in the preview
 * dashboards respond: active-state toggles for segmented/nav/tab/pagination
 * controls, a toast acknowledgement for action buttons, and zero dead clicks.
 * Uses capture-phase event delegation on `document`, so it also works for the
 * React-rendered Design Studio themes (Mission Control / Daylight Ops /
 * Command Deck) without interfering with their own handlers (never calls
 * preventDefault / stopPropagation). */
(function () {
  "use strict";
  if (window.__atlasQA) return;            // idempotent — never double-bind
  window.__atlasQA = true;

  /* ---- toast system ---- */
  var host = document.createElement("div");
  host.setAttribute("data-atlas-toasts", "");
  host.style.cssText =
    "position:fixed;right:18px;bottom:18px;z-index:99999;display:flex;" +
    "flex-direction:column;gap:8px;pointer-events:none;font-family:Inter," +
    "system-ui,-apple-system,'Segoe UI',sans-serif";
  function mountHost() {
    if (document.body && !host.isConnected) document.body.appendChild(host);
  }
  if (document.readyState === "loading")
    document.addEventListener("DOMContentLoaded", mountHost);
  else mountHost();

  var last = { msg: "", t: 0 };
  function toast(msg, kind) {
    mountHost();
    var now = Date.now();
    if (msg === last.msg && now - last.t < 500) return;   // de-dupe rapid repeats
    last = { msg: msg, t: now };
    if (host.childElementCount > 3 && host.firstChild) host.removeChild(host.firstChild);
    var accent = kind === "on" ? "#22C55E" : kind === "off" ? "#94A3B8" : "#00D4FF";
    var el = document.createElement("div");
    el.style.cssText =
      "pointer-events:auto;min-width:150px;max-width:320px;padding:11px 14px;" +
      "border-radius:11px;background:rgba(17,24,39,.96);color:#fff;font-size:13px;" +
      "font-weight:500;box-shadow:0 10px 30px -8px rgba(0,0,0,.6);" +
      "border:1px solid rgba(255,255,255,.1);border-left:3px solid " + accent + ";" +
      "display:flex;align-items:center;gap:9px;transform:translateY(8px);opacity:0;" +
      "transition:transform .18s ease,opacity .18s ease;backdrop-filter:blur(6px)";
    el.innerHTML =
      '<span style="color:' + accent + ';font-weight:700">›</span>' +
      '<span>' + msg.replace(/[<>&]/g, "") + '</span>';
    host.appendChild(el);
    requestAnimationFrame(function () { el.style.transform = "translateY(0)"; el.style.opacity = "1"; });
    setTimeout(function () {
      el.style.transform = "translateY(8px)"; el.style.opacity = "0";
      setTimeout(function () { el.remove(); }, 220);
    }, 1900);
  }
  window.atlasToast = toast;

  /* ---- helpers ---- */
  function label(el) {
    var t = (el.getAttribute("aria-label") || el.getAttribute("title") ||
      el.getAttribute("data-label") || el.textContent || "").trim().replace(/\s+/g, " ");
    // Material Symbols icon-only buttons expose the ligature (e.g. "refresh")
    if (t.length > 46) t = t.slice(0, 46) + "…";
    return t || "Action";
  }
  function siblings(el, sel, root) {
    (root || el.parentElement).querySelectorAll(sel).forEach(function (s) {
      s.classList.remove("on", "active", "sel");
    });
  }

  /* ---- one delegated, capture-phase click handler ---- */
  document.addEventListener("click", function (e) {
    var el = e.target.closest(
      'a,button,[role="button"],.nl,.pg,.tchip,.seg button,.pgs .pg,th,.cmd-i,.prow,.thumb'
    );
    if (!el) {
      /* Design Studio themes (Mission Control / Daylight Ops / Command Deck) are
       * React-rendered and use clickable <div>s styled cursor:pointer instead of
       * <button>. Walk up a few levels; if a small pointer element is found, give
       * it a toast acknowledgement so there are no dead clicks. Never blocks the
       * design's own React handler (no preventDefault / stopPropagation). */
      var p = e.target, hop = 0;
      while (p && p !== document.body && hop < 5) {
        if (!host.contains(p)) {
          var cur = "";
          try { cur = getComputedStyle(p).cursor; } catch (_) {}
          if (cur === "pointer") {
            var lab = (p.getAttribute("aria-label") || p.getAttribute("title") || "").trim();
            var txt = (p.textContent || "").trim().replace(/\s+/g, " ");
            if (!lab && txt && txt.length <= 60) lab = txt;      // ignore giant cards
            if (lab) toast(lab.length > 46 ? lab.slice(0, 46) + "…" : lab);
            return;
          }
        }
        p = p.parentElement; hop++;
      }
      return;
    }
    if (el.hasAttribute("disabled")) return;

    /* pure UI toggles already handled by each page's own script — stay quiet */
    if (el.id === "sbToggle" || el.id === "theme" ||
        el.closest(".search") || el === host || host.contains(el)) return;

    /* segmented control (Today / 15d / 30d) */
    var seg = el.closest(".seg");
    if (seg && el.tagName === "BUTTON") {
      siblings(el, "button", seg); el.classList.add("on");
      toast(label(el) + " view"); return;
    }
    /* sidebar navigation */
    if (el.classList.contains("nl")) {
      var sb = el.closest(".sb");
      if (sb) { siblings(el, ".nl", sb); el.classList.add("on"); }
      toast("Open · " + label(el)); return;
    }
    /* data-grid sort header */
    if (el.tagName === "TH" && el.closest("thead")) {
      var head = el.closest("thead");
      head.querySelectorAll("th").forEach(function (h) { h.classList.remove("act"); });
      el.classList.add("act");
      var cr = el.querySelector(".cr");
      if (cr) cr.textContent = cr.textContent.trim() === "▾" ? "▴" : "▾";
      toast("Sorted by " + label(el).replace(/[▾▴]/g, "").trim()); return;
    }
    /* pagination */
    if (el.classList.contains("pg")) {
      var pgs = el.closest(".pgs");
      if (pgs) { pgs.querySelectorAll(".pg").forEach(function (p) { p.classList.remove("on"); }); }
      if (!/[‹›…]/.test(el.textContent)) el.classList.add("on");
      toast("Page " + label(el)); return;
    }
    /* filter / toolbar chip — toggle */
    if (el.classList.contains("tchip")) {
      el.classList.toggle("acc");
      toast(label(el) + (el.classList.contains("acc") ? " ✓" : " off"),
            el.classList.contains("acc") ? "on" : "off"); return;
    }
    /* command-palette item */
    if (el.classList.contains("cmd-i")) {
      var cmdk = document.getElementById("cmdk");
      if (cmdk) cmdk.classList.remove("open");
      toast("Jump to · " + label(el)); return;
    }
    /* table row / imagery tile — open (preview) */
    if (el.classList.contains("prow") || el.classList.contains("thumb")) {
      toast("Details · " + label(el)); return;
    }

    /* generic button / link — acknowledge the action */
    toast(label(el));
  }, true);
})();
