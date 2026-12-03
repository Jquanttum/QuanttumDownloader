/* Quanttum Remote: a small page that talks to Quanttum Downloader on your computer. No libraries. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const KEY = "qd_token";
  let token = "";
  let timer = null;
  let busy = false;
  let lastOk = true;

  // The pairing link carries the token once (?t=...). Keep it, then clean the address bar.
  try {
    const u = new URL(location.href);
    const t = u.searchParams.get("t");
    if (t) {
      localStorage.setItem(KEY, t);
      u.searchParams.delete("t");
      history.replaceState(null, "", u.pathname + (u.search || ""));
    }
    token = localStorage.getItem(KEY) || "";
  } catch (e) { /* storage blocked: the page then only works from the pairing link */ }

  function h(tag, attrs, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k === "class") el.className = v;
      else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else if (v !== false && v != null) el.setAttribute(k, v === true ? "" : v);
    }
    for (const kid of kids.flat()) if (kid != null) el.append(kid.nodeType ? kid : document.createTextNode(kid));
    return el;
  }

  const size = (n) => {
    if (n == null) return "";
    const u = ["B", "KB", "MB", "GB"]; let i = 0;
    while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
    return (i ? n.toFixed(n >= 100 ? 0 : 1) : n.toFixed(0)) + " " + u[i];
  };
  const eta = (s) => {
    if (s == null) return "";
    if (s < 60) return s + "s";
    if (s < 3600) return Math.floor(s / 60) + "m " + (s % 60) + "s";
    return Math.floor(s / 3600) + "h " + Math.floor((s % 3600) / 60) + "m";
  };

  async function api(path, opts = {}) {
    const resp = await fetch(path, { ...opts, headers: { "X-Token": token, "Content-Type": "application/json", ...(opts.headers || {}) } });
    let data = {};
    try { data = await resp.json(); } catch (e) { /* no body */ }
    return { ok: resp.ok, status: resp.status, data };
  }

  function banner(text) {
    const b = $("banner");
    b.hidden = !text;
    b.textContent = text || "";
  }

  function statusText(j) {
    switch (j.state) {
      case "active": {
        const bits = [j.phase || ("Downloading " + Math.round(j.percent) + "%")];
        if (!j.phase && j.speed) bits.push(size(j.speed) + "/s");
        if (!j.phase && j.eta != null) bits.push(eta(j.eta) + " left");
        if (j.items > 1) bits.push("item " + j.item + " of " + j.items);
        return bits.join(" · ");
      }
      case "queued": return "Waiting in the queue";
      case "paused": return "Paused at " + Math.round(j.percent) + "%";
      case "completed": return "Finished" + (j.size ? " · " + size(j.size) : "");
      case "cancelled": return "Cancelled";
      case "failed": return (j.error || "Download failed");
      default: return j.state;
    }
  }

  function act(id, name) {
    return () => api("/api/job/" + id + "/" + name, { method: "POST", body: "{}" }).then(refresh);
  }

  function buttons(j) {
    const b = [];
    const btn = (label, name, cls) => b.push(h("button", { type: "button", class: cls || "", onclick: act(j.id, name) }, label));
    if (j.state === "active") { btn("Pause", "pause"); btn("Cancel", "cancel", "danger"); }
    if (j.state === "queued") btn("Cancel", "cancel", "danger");
    if (j.state === "paused") { btn("Resume", "resume", "primary"); btn("Cancel", "cancel", "danger"); }
    if (j.state === "failed" || j.state === "cancelled") btn(j.state === "failed" ? "Retry (fresh link)" : "Retry", "retry", "primary");
    if (j.can_recover) btn("Recover what was saved", "recover");
    const files = j.files.map((f) => {
      const dl = "/api/file/" + j.id + "/" + f.i + "?t=" + encodeURIComponent(token);
      const label = j.files.length > 1 ? " " + (f.i + 1) : "";
      return [
        h("a", { href: dl + "&dl=1", download: f.name }, "Save" + label),
        h("a", { class: "plain", href: dl, target: "_blank", rel: "noopener" }, "Play" + label),
      ];
    });
    if (j.state === "completed" || j.recovered) b.unshift(...files.flat());
    if (j.state !== "active") btn("Remove", "remove", "danger");
    return b;
  }

  const shown = new Map();   // id -> {el, sig}

  function render(jobs) {
    const list = $("list");
    const seen = new Set();
    jobs.forEach((j, index) => {
      seen.add(j.id);
      const sig = [j.state, j.error, j.can_recover, j.recovered, j.files.map((f) => f.name).join("|"), j.title].join("§");
      let entry = shown.get(j.id);
      if (!entry || entry.sig !== sig) {
        const el = h("article", { class: "job", "data-state": j.state },
          h("h3", {}, j.title),
          h("div", { class: "meta" }, [j.site, j.quality, j.format].filter(Boolean).join(" · ")),
          h("div", { class: "bar" }, h("i", {})),
          h("div", { class: "status" + (j.state === "failed" ? " bad" : "") }),
          h("div", { class: "actions" }, buttons(j)));
        if (entry) entry.el.replaceWith(el);
        entry = { el, sig };
        shown.set(j.id, entry);
      }
      const bar = entry.el.querySelector(".bar");
      bar.hidden = j.state === "failed" || j.state === "cancelled";
      bar.firstChild.style.width = (j.state === "completed" ? 100 : j.percent) + "%";
      entry.el.querySelector(".status").textContent = statusText(j) + (j.notes.length && j.state !== "completed" ? " · " + j.notes.join(" · ") : "");
      if (list.children[index] !== entry.el) list.insertBefore(entry.el, list.children[index] || null);
    });
    for (const [id, entry] of shown) {
      if (!seen.has(id)) { entry.el.remove(); shown.delete(id); }
    }
    $("empty").hidden = jobs.length > 0;
  }

  function setPaired(paired) {
    $("pair").hidden = paired;
    $("add").hidden = !paired;
  }

  async function refresh() {
    if (!token) { setPaired(false); return; }
    if (busy) return;
    busy = true;
    try {
      const r = await api("/api/state");
      if (r.status === 401) {
        setPaired(false); localStorage.removeItem(KEY); token = "";
        banner("This phone is no longer connected. Scan the code on your computer again.");
        stop();
        return;
      }
      if (!r.ok) throw new Error("bad status");
      lastOk = true;
      banner("");
      setPaired(true);
      $("dot").className = "dot on";
      $("computer").textContent = r.data.computer || "Remote";
      render(r.data.jobs);
    } catch (e) {
      lastOk = false;
      $("dot").className = "dot off";
      banner("Can't reach your computer. Is Quanttum Downloader open, and are you on the same network?");
    } finally {
      busy = false;
    }
  }

  function start() { stop(); refresh(); timer = setInterval(refresh, 1500); }
  function stop() { if (timer) clearInterval(timer); timer = null; }
  document.addEventListener("visibilitychange", () => (document.hidden ? stop() : start()));

  $("addForm").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const url = $("url").value.trim();
    const mode = document.querySelector("input[name=mode]:checked").value;
    const msg = $("addMsg");
    const btn = $("addBtn");
    msg.hidden = false; msg.className = "msg"; msg.textContent = "Reading the link… this can take a few seconds.";
    btn.disabled = true;
    try {
      const r = await api("/api/add", { method: "POST", body: JSON.stringify({ url, mode }) });
      if (r.ok) {
        msg.className = "msg ok"; msg.textContent = "Added: " + r.data.title;
        $("url").value = "";
        refresh();
      } else {
        msg.className = "msg bad"; msg.textContent = r.data.error || "Couldn't add that link.";
      }
    } catch (e) {
      msg.className = "msg bad"; msg.textContent = "Can't reach your computer.";
    } finally {
      btn.disabled = false;
    }
  });

  $("paste").addEventListener("click", async () => {
    try { $("url").value = (await navigator.clipboard.readText()).trim(); $("url").focus(); }
    catch (e) { $("url").focus(); }      // clipboard access denied: the user can paste by hand
  });

  // Install button (only offered by browsers on secure addresses) and the iPhone hint
  let deferred = null;
  window.addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); deferred = e; $("install").hidden = false; });
  $("install").addEventListener("click", async () => { if (deferred) { deferred.prompt(); deferred = null; $("install").hidden = true; } });
  const standalone = window.matchMedia("(display-mode: standalone)").matches || navigator.standalone;
  if (/iphone|ipad|ipod/i.test(navigator.userAgent) && !standalone) $("iosHint").hidden = false;

  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => { /* needs a secure address */ });
  if (token) start(); else setPaired(false);
})();
