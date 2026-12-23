/* Home Fix: a small single-page app with no build step.
 *
 *   data.js      all hand-written guides (plain objects)
 *   learned.json what the AI agent has learned (written by agent/AGENT.md runs)
 *   app.js       this file: routing, search, network status, pages
 *   sw.js        offline cache, so the site still opens when the internet is down
 *   ../monitor/home_monitor.py   optional program on a home computer that
 *                watches the router and devices and serves /api/status
 *
 * Pages (all in the URL hash, so they work on GitHub Pages):
 *   #/            home: network status, search, categories
 *   #/network     full network check
 *   #/c/<cat>     one category
 *   #/p/<id>      one fix guide
 *   #/agent       everything the AI agent has learned
 *   #/house       my house notes (saved on this device only)
 *   #/how         how this site works
 */
(() => {
  "use strict";

  const $ = (sel, el = document) => el.querySelector(sel);
  const main = $("#main");
  let GUIDE = {};
  const CAT = Object.fromEntries(CATEGORIES.map((c) => [c.id, c]));
  const store = {
    get: (k, d) => { try { return JSON.parse(localStorage.getItem("homefix:" + k)) ?? d; } catch { return d; } },
    set: (k, v) => { try { localStorage.setItem("homefix:" + k, JSON.stringify(v)); } catch {} },
    remove: (k) => { try { localStorage.removeItem("homefix:" + k); } catch {} },
  };

  /* Everything shown from the monitor (device names, Wi-Fi names) goes through esc(). */
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const enc = encodeURIComponent;

  /* ------------------------------------------------------------------ */
  /* Search: score each guide by how many words match, titles weigh most */
  /* ------------------------------------------------------------------ */
  const norm = (s) => s.toLowerCase().replace(/[^a-z0-9.\s-]/g, " ").replace(/wi-?fi/g, "wifi");
  let index = [];
  function buildIndex() {
    GUIDE = Object.fromEntries(GUIDES.map((g) => [g.id, g]));
    index = GUIDES.map((g) => ({
      g,
      title: norm(g.title),
      alias: norm(g.aliases.join(" | ")),
      body: norm([g.summary, ...g.steps.map((s) => s.join(" "))].join(" ")),
    }));
  }
  buildIndex();

  function search(q) {
    const words = norm(q).split(/\s+/).filter((w) => w.length > 1);
    if (!words.length) return [];
    const full = norm(q).trim();
    return index
      .map((r) => {
        let score = 0;
        if (r.alias.includes(full) || r.title.includes(full)) score += 10;
        for (const w of words) {
          if (r.title.includes(w)) score += 4;
          if (r.alias.includes(w)) score += 3;
          if (r.body.includes(w)) score += 1;
        }
        return { g: r.g, score };
      })
      .filter((r) => r.score >= Math.min(3, words.length + 1))
      .sort((a, b) => b.score - a.score)
      .map((r) => r.g);
  }

  /* ------------------------------------------------------------------ */
  /* Network status: from the home monitor if it's running, otherwise a  */
  /* quick check this browser can do on its own.                         */
  /* ------------------------------------------------------------------ */
  /* A monitor address must be plain http on this computer or a home network.
     Returns the tidy address ("http://192.168.1.23:8765"), or null if it isn't allowed.
     new URL() does the reading, so odd spellings of an address can't slip past. */
  const HOME_HOST = /^(?:localhost|127\.0\.0\.1|10(?:\.\d+){3}|172\.(?:1[6-9]|2\d|3[01])(?:\.\d+){2}|192\.168(?:\.\d+){2})$/;
  function monitorAddress(text) {
    let u;
    try { u = new URL(text); } catch { return null; }
    if (u.protocol !== "http:" || u.username || u.password || !HOME_HOST.test(u.hostname)) return null;
    return u.origin;
  }

  function savedMonitor() {
    const saved = store.get("monitor");
    if (saved == null) return null;
    const ok = monitorAddress(saved);
    if (!ok) store.remove("monitor");
    return ok;
  }

  const NOT_HOME = "Only addresses on this computer or your home network work here, like http://192.168.1.23:8765.";

  /* A message above the page. With onYes it asks a question; without, it just tells. */
  function notice(title, text, address, onYes) {
    $("#notice")?.remove();
    const box = document.createElement("section");
    box.id = "notice";
    box.className = "wrap";
    box.setAttribute("role", "status");
    box.innerHTML = `
      <div class="panel">
        <h3>${esc(title)}</h3>
        ${address ? `<p><code>${esc(address)}</code></p>` : ""}
        <p>${esc(text)}</p>
        <div class="actions">${onYes
          ? `<button class="btn small" data-yes>Connect</button> <button class="btn ghost small" data-no>No thanks</button>`
          : `<button class="btn ghost small" data-no>OK</button>`}</div>
      </div>`;
    box.addEventListener("click", (e) => {
      const yes = e.target.closest("[data-yes]");
      if (!yes && !e.target.closest("[data-no]")) return;
      box.remove();
      if (yes) onYes();
    });
    main.before(box);
  }

  function useMonitor(address) {
    store.set("monitor", address);
    refreshNetwork();
  }

  /* A link can suggest a monitor (?monitor=...), but it's only used after you say yes. */
  function monitorFromLink() {
    const url = new URL(location.href);
    const asked = url.searchParams.get("monitor");
    if (!asked) return;
    url.searchParams.delete("monitor");
    history.replaceState(null, "", url.pathname + url.search + url.hash);
    const address = monitorAddress(asked);
    if (!address) notice("That home monitor link wasn't used", NOT_HOME);
    else if (address !== savedMonitor()) {
      notice("Connect to this home monitor?", "The link you opened wants this page to read its network status from the address above. Only connect if it's the address your own monitor printed.", address, () => useMonitor(address));
    }
  }

  function monitorCandidates() {
    const list = [];
    // Served by the monitor itself (e.g. http://192.168.1.23:8765): same origin.
    if (location.protocol === "http:") list.push(location.origin + location.pathname.replace(/\/[^/]*$/, ""));
    const saved = savedMonitor();
    if (saved) list.push(saved);
    // A public https page doesn't probe this computer unless asked to (Enter its address / ?monitor=).
    if (location.protocol === "http:" || ["localhost", "127.0.0.1"].includes(location.hostname)) list.push("http://localhost:8765");
    return [...new Set(list)];
  }

  const net = { source: null, report: null, quick: null, monitorUrl: null, checking: false, at: 0 };

  async function fetchTimeout(url, ms, opts = {}) {
    const ctl = new AbortController();
    const t = setTimeout(() => ctl.abort(), ms);
    try { return await fetch(url, { ...opts, signal: ctl.signal, cache: "no-store" }); }
    finally { clearTimeout(t); }
  }

  /* Whatever a monitor sends is tidied here before the page uses it: only known words for
     level and state, real numbers for numbers, real lists for lists. Text is escaped with
     esc() where it's shown. */
  const has = (o, k) => typeof k === "string" && Object.hasOwn(o, k);
  const word = (v, allowed, fallback) => (allowed.includes(v) ? v : fallback);
  const list = (v) => (Array.isArray(v) ? v.filter((x) => x && typeof x === "object") : []);
  const number = (v) => { const n = Number(v); return Number.isFinite(n) ? n : 0; };
  const LEVELS = ["ok", "warn", "down"];
  const STATES = [...LEVELS, "skip"];

  function cleanReport(d) {
    const ev = d.evidence && typeof d.evidence === "object" ? d.evidence : null;
    const probe = (x) => ({ ...x, ok: x.ok === true, ms: number(x.ms) });
    return {
      level: word(d.level, LEVELS, "warn"),
      headline: d.headline,
      checked_at: number(d.checked_at),
      interval: number(d.interval) || 30,
      problems: list(d.problems).map((p) => ({ ...p, level: word(p.level, LEVELS, "warn") })),
      checks: list(d.checks).map((c) => ({ ...c, state: word(c.state, STATES, "skip") })),
      evidence: ev && {
        simulated: ev.simulated, gateway: ev.gateway,
        router: ev.router && typeof ev.router === "object" ? probe(ev.router) : null,
        devices: list(ev.devices).map(probe),
        discovered: list(ev.discovered),
      },
      history: Array.isArray(d.history)
        ? list(d.history).map((i) => ({ ...i, level: word(i.level, LEVELS, "warn"), start: number(i.start), end: i.end == null ? null : number(i.end) }))
        : null,
    };
  }

  async function tryMonitor(fresh) {
    for (const base of monitorCandidates()) {
      try {
        const res = await fetchTimeout(base + (fresh ? "/api/check" : "/api/status"), fresh ? 12000 : 3000, { redirect: "error" });
        if (!res.ok) continue;
        const data = await res.json();
        if (data && Array.isArray(data.checks)) { net.monitorUrl = base; return cleanReport(data); }
      } catch { /* not running here */ }
    }
    return null;
  }

  /* What a browser can find out by itself:
       1. Is this device on a network at all?          navigator.onLine
       2. Can it reach the internet by number (no DNS)? https://1.1.1.1
       3. Can it reach the internet by name (DNS)?      https://cloudflare.com
     It can't see the router or other devices: browsers aren't allowed to. */
  async function quickCheck() {
    const ping = async (url) => {
      const t0 = performance.now();
      try { await fetchTimeout(url, 6000, { mode: "no-cors" }); return Math.round(performance.now() - t0); }
      catch { return null; }
    };
    const online = navigator.onLine;
    const [byIp, byName, byName2] = online
      ? await Promise.all([ping("https://1.1.1.1/cdn-cgi/trace"), ping("https://cloudflare.com/cdn-cgi/trace"), ping("https://www.google.com/generate_204")])
      : [null, null, null];
    const name = byName ?? byName2;
    const checks = [
      { name: "This device", state: online ? "ok" : "down", detail: online ? "Connected to a network" : "Not connected to Wi-Fi or a network" },
      { name: "Internet", state: byIp != null || name != null ? "ok" : online ? "down" : "skip", detail: byIp != null || name != null ? `Reachable, ${Math.min(...[byIp, name].filter((x) => x != null))} ms` : online ? "Not reachable" : "Skipped" },
      { name: "DNS (website names)", state: name != null ? "ok" : byIp != null ? "down" : "skip", detail: name != null ? "Working" : byIp != null ? "Names aren't resolving" : "Skipped" },
      { name: "Router & devices", state: "skip", detail: "Needs the home monitor to check" },
    ];
    const problems = [];
    if (!online) {
      problems.push({ level: "down", guide: "router-down", title: "This device isn't connected to a network", explain: "Your phone or computer isn't on Wi-Fi or a cable right now. Either its Wi-Fi is off, or the router has gone down. Check the router's lights first: if other devices are also offline, it's the router.", evidence: "The browser reports no network connection." });
    } else if (byIp == null && name == null) {
      problems.push({ level: "down", guide: "router-down", alt: "internet-down", title: "No internet from this device", explain: "This device is on a network, but nothing on the internet answers. Either the router is frozen, or the modem or your provider is down. Look at the router and modem lights: no lights or red lights on the router means start with the router; a red or blinking internet light on the modem means the internet line.", evidence: "Cloudflare and Google didn't answer, by name or by number." });
    } else if (name == null) {
      problems.push({ level: "down", guide: "dns-problem", title: "The internet is up, but website names aren't working (DNS)", explain: "This device reaches the internet by number, but looking up names fails, so most websites won't load. Restarting the router, or setting its DNS to 1.1.1.1 and 8.8.8.8, usually fixes it.", evidence: "1.1.1.1 answered, but cloudflare.com and google.com didn't." });
    } else if (Math.min(name, byIp ?? name) > 1500) {
      problems.push({ level: "warn", guide: "unstable-connection", title: "Your connection is very slow right now", explain: "The internet answers, but it's taking a long time. Something may be using all the bandwidth, the Wi-Fi signal may be weak where you are, or the provider is congested.", evidence: `Replies took over ${Math.min(name, byIp ?? name)} ms.` });
    }
    const level = problems.some((p) => p.level === "down") ? "down" : problems.length ? "warn" : "ok";
    return {
      level, problems, checks, checked_at: Date.now() / 1000, quick: true,
      headline: level === "ok" ? "No major problems found from this device." : problems[0].title,
    };
  }

  async function refreshNetwork(fresh = false) {
    if (net.checking) return;
    net.checking = true;
    renderNetPanels();
    const r = await tryMonitor(fresh);
    if (r) { net.source = "monitor"; net.report = r; }
    else { net.source = "browser"; net.report = await quickCheck(); }
    net.at = Date.now();
    net.checking = false;
    renderNetPanels();
  }

  /* ------------------------------------------------------------------ */
  /* Small pieces of HTML                                                */
  /* ------------------------------------------------------------------ */
  const URG = { now: ["Act now", "u-now"], soon: ["Fix today", "u-soon"], whenever: ["When you can", "u-low"] };
  const STATE = { ok: "✓", warn: "!", down: "✕", skip: "–" };

  const card = (g) => `
    <a class="card" href="#/p/${g.id}">
      <span class="card-ico" aria-hidden="true">${esc(g.icon)}</span>
      <span class="card-txt"><strong>${esc(g.title)}${g.agent ? ` <em class="ai-tag">AI-learned</em>` : ""}</strong><span>${esc(g.summary)}</span></span>
      <span class="badge ${URG[g.urgency][1]}">${URG[g.urgency][0]}</span>
    </a>`;

  const redditUrl = (sub, q) => `https://www.reddit.com/r/${sub}/search/?q=${enc(q)}&restrict_sr=1&sort=top`;
  const ytUrl = (q) => `https://www.youtube.com/results?search_query=${enc(q)}`;

  function peopleBlock(g, n = 3) {
    if (!g.tips.length) return "";
    return `
      <div class="people">
        <h4>What people who had this say worked</h4>
        <ul>${g.tips.slice(0, n).map((t) => `<li>${esc(t)}</li>`).join("")}</ul>
        ${g.subs.length ? `<p class="people-more">Read their stories: ${g.subs.map((s) => `<a href="${esc(redditUrl(s, g.q))}" target="_blank" rel="noopener">r/${esc(s)}</a>`).join(" · ")}</p>` : ""}
      </div>`;
  }

  function ago(sec) {
    const s = Math.max(0, Math.round(Date.now() / 1000 - sec));
    if (s < 10) return "just now";
    if (s < 90) return `${s} seconds ago`;
    if (s < 5400) return `${Math.round(s / 60)} minutes ago`;
    return `${Math.round(s / 3600)} hours ago`;
  }
  const clock = (sec) => new Date(sec * 1000).toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });

  /* The big status card on the home and network pages. */
  function statusHTML(full, compact) {
    const r = net.report;
    if (!r) {
      return `<section class="status s-wait" aria-live="polite"><div class="status-head"><span class="dot"></span><div><h2>Checking your network…</h2><p>This takes a few seconds.</p></div></div></section>`;
    }
    const src = net.source === "monitor"
      ? `Home monitor${r.evidence && r.evidence.simulated ? ` <span class="badge u-soon">demo: ${esc(r.evidence.simulated)}</span>` : ""} · checked ${ago(r.checked_at)}`
      : `Quick check from this device · ${ago(r.checked_at)}`;
    const okText = net.source === "monitor"
      ? "Your router, internet connection, DNS and devices are all answering normally."
      : "This device can reach the internet and look up websites. For the router and your other devices, run the home monitor.";
    const problems = compact ? "" : r.problems.map((p) => {
      const g = has(GUIDE, p.guide) ? GUIDE[p.guide] : GUIDE["device-offline"];
      const alt = has(GUIDE, p.alt) && GUIDE[p.alt];
      return `
        <article class="problem p-${esc(p.level)}">
          ${r.problems.length > 1 ? `<h3>${esc(p.title)}</h3>` : ""}
          <p>${esc(p.explain)}</p>
          ${p.evidence ? `<p class="evidence"><strong>What we saw:</strong> ${esc(p.evidence)}</p>` : ""}
          ${peopleBlock(g)}
          <div class="actions">
            <a class="btn" href="#/p/${g.id}">Show me how to fix it</a>
            ${alt ? `<a class="btn ghost" href="#/p/${alt.id}">${esc(alt.title)}</a>` : ""}
          </div>
        </article>`;
    }).join("");
    const checks = `<ul class="checks">${r.checks.map((c) => `<li class="c-${esc(c.state)}"><span class="ci" aria-label="${esc(c.state)}">${STATE[c.state]}</span><span class="cn">${esc(c.name)}</span><span class="cd">${esc(c.detail)}</span></li>`).join("")}</ul>`;
    return `
      <section class="status s-${esc(r.level)}" aria-live="polite">
        <div class="status-head">
          <span class="dot"></span>
          <div>
            <h2>${esc(r.headline)}</h2>
            <p>${compact && r.level !== "ok" ? "The steps below walk you through it." : r.level === "ok" ? okText : r.problems.length > 1 ? `${r.problems.length} things need attention.` : "Here's what's going on and how to fix it."}</p>
          </div>
        </div>
        ${problems}
        ${!compact && (full || r.level !== "ok") ? checks : ""}
        <div class="status-foot">
          <span class="muted">${src}</span>
          <span>
            ${full ? "" : `<a href="#/network">${compact ? "See the full check" : "Details"}</a> · `}
            <button class="link" data-act="recheck" ${net.checking ? "disabled" : ""}>${net.checking ? "Checking…" : "Check again"}</button>
          </span>
        </div>
      </section>`;
  }

  function devicesHTML() {
    const ev = net.report && net.report.evidence;
    if (!ev) return "";
    const named = ev.devices;
    const found = ev.discovered;
    const rows = named.map((d) => `<tr><td>${esc(d.name || d.ip)}</td><td>${esc(d.type || "")}</td><td>${esc(d.ip)}</td><td class="${d.ok ? "t-ok" : "t-down"}">${d.ok ? `Online · ${Number(d.ms)} ms` : "Offline"}</td></tr>`).join("");
    return `
      <section class="panel">
        <h3>Devices on your network</h3>
        ${named.length ? `<div class="scroll"><table><thead><tr><th>Name</th><th>Type</th><th>Address</th><th>Status</th></tr></thead><tbody>
          <tr><td>Router</td><td>router</td><td>${esc(ev.gateway || "?")}</td><td class="${ev.router && ev.router.ok ? "t-ok" : "t-down"}">${ev.router && ev.router.ok ? `Online · ${Number(ev.router.ms)} ms` : "No reply"}</td></tr>
          ${rows}</tbody></table></div>` : `<p>No devices named yet. Add them to <code>netdoctor.json</code> next to the monitor so it watches them and tells you when one drops off.</p>`}
        ${found.length ? `<details><summary>${found.length} other device${found.length > 1 ? "s" : ""} seen recently</summary><ul class="plain">${found.map((d) => `<li><code>${esc(d.ip)}</code> <span class="muted">${esc(d.mac)}</span></li>`).join("")}</ul><p class="muted small">Phones and laptops come and go, so these aren't reported as problems. Name the ones you care about in netdoctor.json.</p></details>` : ""}
      </section>`;
  }

  function historyHTML() {
    const h = net.report && net.report.history;
    if (!h) return "";
    return `
      <section class="panel">
        <h3>Recent problems</h3>
        ${h.length ? `<ul class="plain hist">${h.map((i) => `<li><span class="badge ${i.end ? "u-low" : i.level === "down" ? "u-now" : "u-soon"}">${i.end ? "Fixed" : "Ongoing"}</span> <a href="#/p/${esc(i.guide)}">${esc(i.title)}</a> <span class="muted">${clock(i.start)}${i.end ? ` → ${clock(i.end)} (${Math.max(1, Math.round((i.end - i.start) / 60))} min)` : ""}</span></li>`).join("")}</ul>` : `<p>No problems since the monitor started. 🎉</p>`}
      </section>`;
  }

  function setupHTML() {
    const connected = net.source === "monitor";
    return `
      <section class="panel" id="setup">
        <h3>${connected ? "Home monitor is connected" : "Watch your whole network with the home monitor"}</h3>
        ${connected ? `<p>Reading live status from <code>${esc(net.monitorUrl)}</code>. It checks every ${Number(net.report.interval)} seconds.</p>` : `
        <p>A web page can only test the device it's open on. To check the router, the modem, and every device in the house (mesh points, printer, cameras, TV), run the small home monitor on any computer that stays on at home. It needs Python, nothing else.</p>
        <ol class="setup">
          <li>Download <a href="https://github.com/gagagaaaaga/gagagaaaaga.github.io/archive/refs/heads/main.zip">the site and monitor (zip)</a> and unzip it.</li>
          <li>Open a terminal in the <code>monitor</code> folder and run <code>python3 home_monitor.py --phones</code> (on Windows: <code>py home_monitor.py --phones</code>). Leave out <code>--phones</code> to use it on that computer only.</li>
          <li>Open the address it prints, like <code>http://192.168.1.23:8765</code>, on any phone or laptop on your Wi-Fi. Bookmark it.</li>
        </ol>
        <p class="muted small">Already running it somewhere else? <button class="link" data-act="set-monitor">Enter its address</button></p>`}
      </section>`;
  }

  function renderNetPanels() {
    const s = $("#net-status");
    if (s) s.innerHTML = statusHTML(s.dataset.full === "1", s.dataset.compact === "1");
    const extra = $("#net-extra");
    if (extra) extra.innerHTML = (net.source === "monitor" ? devicesHTML() + historyHTML() : "") + setupHTML();
  }

  /* ------------------------------------------------------------------ */
  /* Fixer: a small home-made AI that studies real fixes in a loop on    */
  /* the home PC. The home monitor passes its progress on at /api/agent. */
  /* ------------------------------------------------------------------ */
  let fixer = null;

  async function refreshFixer() {
    if (!$("#fixer-part")) return;
    let found = null;
    const bases = net.monitorUrl ? [net.monitorUrl] : monitorCandidates();
    for (const base of bases) {
      try {
        const res = await fetchTimeout(base + "/api/agent", 3000, { redirect: "error" });
        const data = res.ok ? await res.json() : null;
        if (data && data.available) { found = { ...data, history: list(data.history) }; break; }
      } catch { /* not running here */ }
    }
    fixer = found;
    const el = $("#fixer-part"); // the page may have changed while we waited
    if (!el) return;
    const open = el.querySelector("details")?.open;
    el.innerHTML = fixerHTML(el.dataset.report !== "0");
    if (open && el.querySelector("details")) el.querySelector("details").open = true;
  }

  const FIXER_STATE = { studying: ["Studying now", "u-low"], resting: ["Resting", "u-soon"], waiting: ["Waiting", "u-soon"], stopped: ["Stopped", "u-now"] };
  const num = (n) => Number(n || 0).toLocaleString();

  /* The research agent grades 3 of Fixer's homework answers each morning (fix/learned.json "checks").
     Only the grades and the right fix are shown: never Fixer's own answer. */
  const MARK = { right: ["Right", "u-low"], partly: ["Partly right", "u-soon"], wrong: ["Wrong", "u-now"], unsafe: ["Unsafe", "u-now"] };
  const checks = () => (agent.data && Array.isArray(agent.data.checks) ? agent.data.checks.filter((c) => c && Array.isArray(c.grades)) : []);

  function reportCardHTML(c) {
    const right = c.grades.filter((g) => g && g.mark === "right").length;
    return `
      <div class="report">
        <h4>Report card from the research agent <span class="muted small">${fmtDate(c.date)} · lap ${num(c.lap)}</span></h4>
        <p><strong>${right} of ${c.grades.length}</strong> homework answers right. ${esc(c.summary)}</p>
        <ul class="grades">${c.grades.filter(Boolean).map((g) => {
          const [label, cls] = MARK[g.mark] || ["Not graded", "u-soon"];
          const u = safeUrl(g.url);
          return `<li><span class="badge ${cls}">${label}</span> <strong>${esc(g.question)}</strong><span class="grade-note">${esc(g.note)}${u ? ` <a href="${esc(u)}" target="_blank" rel="noopener">Real answer</a>` : ""}</span></li>`;
        }).join("")}</ul>
      </div>`;
  }

  function latestReportHTML() {
    if (agent.status === "loading") return "";
    const all = checks();
    if (all.length) return reportCardHTML(all[all.length - 1]);
    return `<p class="muted small">Every morning the research agent grades 3 of Fixer's homework answers against trusted sources. The first report card is coming up.</p>`;
  }

  function fixerHTML(withReport = true) {
    const a = fixer;
    const report = withReport ? latestReportHTML() : "";
    const head = (badge) => `<div class="part-head"><h3>Fixer: studying real fixes on a loop</h3>${badge}</div>`;
    if (!a) {
      return `${head("")}<p>Fixer is a small home-made AI that studies real problems and the fixes that worked, over and over, on the home PC. Open this site from the home monitor to watch it live.</p>${report}`;
    }
    const [label, cls] = has(FIXER_STATE, a.state) ? FIXER_STATE[a.state] : FIXER_STATE.stopped;
    const mins = a.next_at ? Math.max(1, Math.round((a.next_at - Date.now() / 1000) / 60)) : 0;
    const now = a.state === "resting" ? `Resting. Next lap${a.next_topic ? `: ${esc(a.next_topic)}` : ""} in about ${mins} min.`
      : a.state === "stopped" ? `Not running right now. It was last active ${ago(a.beat)}.`
      : `${esc(a.now)}${a.state === "studying" && a.topic ? `: <strong>${esc(a.topic)}</strong>` : ""}`;
    const better = a.start_score && a.score ? (1 - a.score / a.start_score) * 100 : 0;
    const e = a.example;
    return `
      ${head(`<span class="badge ${cls}">${label}</span>`)}
      <p>${now}</p>
      ${a.state === "studying" && a.lap_progress != null ? `<progress max="1" value="${Number(a.lap_progress) || 0}" aria-label="This lap"></progress>` : ""}
      <ul class="agent-nums">
        <li><strong>${num(a.laps)}</strong> laps done</li>
        <li><strong>${num(a.studied)}</strong> real fixes studied</li>
        <li><strong>${better >= 0.005 ? better.toFixed(2) + "%" : "Not yet"}</strong> better on its exam</li>
      </ul>
      ${e ? `<div class="people"><h4>From its reading: a real problem and a real answer</h4><p><strong>Problem:</strong> ${esc(e.question)}</p><p><strong>Answer:</strong> ${esc(e.fix)}</p><p class="people-more">By ${esc(e.author)} on <a href="${esc(safeUrl(e.url) || "#")}" target="_blank" rel="noopener">${esc(e.site)}</a> (CC BY-SA). One person's answer, not checked for your home.</p></div>` : ""}
      <details><summary>How Fixer learns</summary>
        <p>Each lap it reads a batch of real answers it has never read before, then takes an exam of ${num(a.exam_questions)} real answers kept out of its reading. Only a version that beats its best exam score is saved. Then it rests and starts the next lap.</p>
        ${a.history.length ? `<ul class="plain hist">${a.history.map((h) => `<li><span class="badge ${h.kept ? "u-low" : "u-soon"}">${h.kept ? "New best" : "No gain"}</span> Lap ${num(h.lap)}: ${esc(h.topic)} <span class="muted">${clock(h.time)}</span></li>`).join("")}</ul>` : ""}
        <p class="muted small">It's a small home-made AI, so this box never shows its own advice. The guides on this site are written separately.</p>
      </details>
      ${report}`;
  }

  /* ------------------------------------------------------------------ */
  /* Pages                                                               */
  /* ------------------------------------------------------------------ */
  const emergencies = () => `
    <section class="sos" aria-label="Emergencies">
      <strong>Emergency?</strong>
      <a href="#/p/gas-smell">Smell gas</a>
      <a href="#/p/water-leak">Water leaking</a>
      <a href="#/p/power-out">Power out</a>
      <span>Fire, sparks or CO alarm: get out and call 911.</span>
    </section>`;

  function pageHome() {
    const popular = ["router-down", "internet-down", "breaker-tripped", "no-hot-water", "clogged-drain", "ac-not-cooling"];
    return `
      ${emergencies()}
      <div id="net-status"></div>
      <h2 class="h">What's broken?</h2>
      <div class="cats">${CATEGORIES.map((c) => `<a class="cat" href="#/c/${c.id}"><span aria-hidden="true">${c.icon}</span>${c.name}<small>${GUIDES.filter((g) => g.cat === c.id).length} guides</small></a>`).join("")}</div>
      ${agentBoxHTML()}
      <h2 class="h">Most common</h2>
      <div class="list">${popular.map((id) => card(GUIDE[id])).join("")}</div>`;
  }

  function pageNetwork() {
    return `
      <p class="crumb"><a href="#/">Home</a> › Network</p>
      <h1>Home network check</h1>
      <div id="net-status" data-full="1"></div>
      <div id="net-extra"></div>
      <h2 class="h">All network guides</h2>
      <div class="list">${GUIDES.filter((g) => g.cat === "net").map(card).join("")}</div>`;
  }

  function pageCategory(id) {
    const c = CAT[id];
    if (!c) return notFound();
    return `
      <p class="crumb"><a href="#/">Home</a> › ${c.name}</p>
      <h1><span aria-hidden="true">${c.icon}</span> ${c.name}</h1>
      ${id === "net" ? `<div id="net-status"></div>` : ""}
      <div class="list">${GUIDES.filter((g) => g.cat === id).map(card).join("")}</div>`;
  }

  function pageGuide(id) {
    const g = GUIDE[id];
    if (!g) return notFound();
    const done = store.get("steps:" + id, []);
    const c = CAT[g.cat];
    const q = g.q || g.title;
    const updates = g.agentUpdates || [];
    const newTips = updates.flatMap((u) => strs(u.tips).map((t) => `<li>${esc(t)} <em class="ai-tag">AI-learned ${fmtDate(u.date)}</em></li>`));
    return `
      <p class="crumb"><a href="#/">Home</a> › <a href="#/c/${c.id}">${c.name}</a></p>
      <article class="guide">
        <header class="g-head">
          <span class="g-ico" aria-hidden="true">${esc(g.icon)}</span>
          <div>
            <h1>${esc(g.title)}</h1>
            <p class="lead">${esc(g.summary)}</p>
            <p class="meta"><span class="badge ${URG[g.urgency][1]}">${URG[g.urgency][0]}</span> <span>Difficulty: ${esc(g.difficulty)}</span>${g.time ? ` <span>Time: ${esc(g.time)}</span>` : ""}${g.agent ? ` <a class="ai-tag" href="#/agent">AI-learned</a>` : ""}</p>
          </div>
        </header>
        ${g.cat === "net" ? `<div id="net-status" data-compact="1"></div>` : ""}
        ${g.safety.length ? `<section class="safety"><h2>⚠️ Safety first</h2><ul>${g.safety.map((s) => `<li>${esc(s)}</li>`).join("")}</ul></section>` : ""}
        ${g.checks.length ? `<section><h2>Quick checks</h2><ul class="quick">${g.checks.map((s) => `<li>${esc(s)}</li>`).join("")}</ul></section>` : ""}
        <section>
          <h2>Step by step</h2>
          <p class="muted small">Tick each step as you go. Stop when it's fixed.</p>
          <ol class="steps">${g.steps.map(([t, d], i) => `
            <li class="${done.includes(i) ? "done" : ""}">
              <label><input type="checkbox" data-step="${i}" ${done.includes(i) ? "checked" : ""}><span class="st">${esc(t)}</span></label>
              <p>${esc(d)}</p>
            </li>`).join("")}</ol>
          <div class="fixed" id="fixed">
            <span>Did that fix it?</span>
            <button class="btn small" data-act="fixed-yes">Yes 🎉</button>
            <button class="btn ghost small" data-act="fixed-no">Not yet</button>
          </div>
        </section>
        ${g.tips.length || newTips.length ? `<section class="people big"><h2>💬 What people who had this say worked</h2><p class="muted small">${g.agent ? "The fixes people report most often, gathered by the AI agent from the sources below." : "Common fixes homeowners report again and again on forums and repair channels."}</p><ul>${g.tips.map((t) => `<li>${esc(t)}</li>`).join("")}${newTips.join("")}</ul></section>` : ""}
        ${g.pro.length ? `<section class="pro"><h2>📞 Call a pro if…</h2><ul>${g.pro.map((s) => `<li>${esc(s)}</li>`).join("")}</ul></section>` : ""}
        ${g.agent ? `<section class="provenance"><h2>🤖 Learned by the AI agent</h2><p>Researched and written on ${fmtDate(g.added)} from the sources below. Double-check any step that involves electricity, gas or water, and call a pro if you're unsure.</p>${sourceList(g.sources)}</section>` : ""}
        ${updates.length ? `<section class="provenance"><h2>🤖 Where the AI agent's new tips came from</h2>${sourceList(updates.flatMap((u) => (Array.isArray(u.sources) ? u.sources : [])))}</section>` : ""}
        ${g.q ? `<section class="more"><h2>Hear from more real people</h2>
          <div class="links">
            ${g.subs.map((s) => `<a class="ext" href="${esc(redditUrl(s, q))}" target="_blank" rel="noopener"><strong>r/${esc(s)}</strong><span>Real threads about this problem</span></a>`).join("")}
            <a class="ext" href="${esc(ytUrl(q))}" target="_blank" rel="noopener"><strong>YouTube</strong><span>Watch someone fix it</span></a>
          </div>
          <p class="muted small">Tip: add your model number to the search for a video of your exact unit.</p></section>` : ""}
      </article>
      <h2 class="h">Related</h2>
      <div class="list">${GUIDES.filter((x) => x.cat === g.cat && x.id !== g.id).slice(0, 4).map(card).join("")}</div>`;
  }

  function pageSearch(q) {
    const res = search(q);
    return `
      <h1 class="h1s">Results for “${esc(q)}”</h1>
      ${res.length ? `<div class="list">${res.map(card).join("")}</div>` : `
        <p>No guide for that yet. Try fewer words, or pick a category below.</p>
        <p><a class="btn ghost" href="https://www.reddit.com/r/HomeImprovement/search/?q=${enc(q)}" target="_blank" rel="noopener">Search r/HomeImprovement for “${esc(q)}”</a></p>
        <div class="cats">${CATEGORIES.map((c) => `<a class="cat" href="#/c/${c.id}"><span aria-hidden="true">${c.icon}</span>${c.name}</a>`).join("")}</div>`}`;
  }

  function pageHouse() {
    const notes = store.get("house", {});
    return `
      <p class="crumb"><a href="#/">Home</a> › My house</p>
      <h1>My house</h1>
      <p class="lead">Write down where things are <em>before</em> something breaks. These notes stay on this device only.</p>
      <form class="house" id="house">
        ${HOUSE_BASICS.map((b) => `
          <label><span><span aria-hidden="true">${b.icon}</span> ${b.label}</span>
          <textarea name="${b.id}" rows="2" placeholder="${esc(b.hint)}">${esc(notes[b.id] || "")}</textarea></label>`).join("")}
      </form>
      <p class="muted small" id="saved" aria-live="polite"></p>`;
  }

  function pageHow() {
    return `
      <p class="crumb"><a href="#/">Home</a> › How it works</p>
      <article class="guide how">
        <h1>How Home Fix works</h1>
        <p class="lead">Two parts: this website, and an optional home monitor that watches your network.</p>
        <h2>1. The website</h2>
        <p>Plain HTML, CSS and JavaScript hosted free on GitHub Pages. No server, no accounts, no tracking. All ${GUIDES.length} guides live in one file, <code>data.js</code>, so adding a new problem is just adding a new entry. Search scores each guide by how many of your words match its title, nicknames and steps.</p>
        <p>The site saves itself on your phone the first time you open it (a “service worker”), so it still opens when your internet is down. You can also add it to your home screen.</p>
        <h2>2. The quick check (in your browser)</h2>
        <p>On its own, a web page is only allowed to test the device it's open on. It asks three questions: is this device on a network, can it reach the internet by number (1.1.1.1), and can it reach the internet by name (cloudflare.com)? If numbers work but names don't, that's a DNS problem. If nothing works, it's the router or the internet line.</p>
        <h2>3. The home monitor (sees the whole network)</h2>
        <p>Browsers are not allowed to look at your router or other devices, for security. So <code>home_monitor.py</code> is a small Python program you run on a computer at home. Every 30 seconds it walks down the chain and stops at the first broken link:</p>
        <ol class="chain">
          <li><strong>This computer</strong>: does it have a network address and know where the router is?</li>
          <li><strong>Wi-Fi signal</strong>: how strong is it here?</li>
          <li><strong>Router</strong>: does it answer?</li>
          <li><strong>Internet</strong>: do Cloudflare (1.1.1.1) and Google (8.8.8.8) answer? Two, so one having a bad day isn't blamed on you.</li>
          <li><strong>DNS</strong>: do names like google.com turn into addresses?</li>
          <li><strong>Websites</strong>: does a tiny test page load normally? (Catches sign-in pages and filters.)</li>
          <li><strong>Your devices</strong>: do the mesh points, printer, cameras and TV you named answer?</li>
        </ol>
        <p>The first broken link explains everything after it. Router silent and internet silent? Then the router is the problem, not the internet. Router answers but the internet doesn't? Then it's the modem or provider. If everything answers, the page says there are no major problems.</p>
        <p>The monitor also keeps a history of every problem with when it started and ended, which is exactly what your internet provider asks for.</p>
        <h2>“What people say worked”</h2>
        <p>Each guide has the fixes homeowners report most often in communities like r/HomeNetworking, r/Plumbing and r/hvacadvice, written in plain language, with links straight to real threads and videos about the same problem.</p>
        <h2>The AI agents</h2>
        <p>The “${AGENT_TITLE}” box shows two agents. <strong>Fixer</strong> is a small home-made AI on the home PC that studies real problems and the answers that fixed them in a loop: each lap it reads new answers, takes an exam, and keeps the new version only if it scores better. The home monitor passes its progress to the box, which never shows Fixer's own advice. Every morning the PC uploads 3 of Fixer's homework answers, and the research agent grades them against trusted sources. The box shows the grades and the right fix, never Fixer's answer. Each morning Fixer also tells the research agent which real fixes it learned from, and the research agent checks them against trusted sources and passes on the ones that hold up. Fixer also helps the research agent: it searches the real answers it has studied for fixes on the research agent's next topics and passes along the links, and the study log says when Fixer found some of the sources.</p>
        <p>The <strong>research agent</strong> is a scheduled AI agent. Once a day it takes the next problem on its study list, home network and tech problems first, reads the manufacturer's help pages, safety sources and real people's forum threads, and writes a new guide (or adds tips to an existing one) into <code>learned.json</code>. A checker script blocks anything malformed or unsafe, such as telling people to open the electrical panel, before it's published. Every guide it writes lists the sources it read and is labelled <span class="ai-tag">AI-learned</span>.</p>
        <h2>Try the demo</h2>
        <p>Run the monitor with a pretend problem to see what each one looks like:</p>
        <pre><code>python3 home_monitor.py --simulate router-down
python3 home_monitor.py --simulate internet-down
python3 home_monitor.py --simulate device-offline
python3 home_monitor.py --once      # one real check, printed</code></pre>
      </article>`;
  }

  /* ------------------------------------------------------------------ */
  /* AI agent: a scheduled study session adds what it learns to          */
  /* learned.json. Its guides join the others, marked "AI-learned".      */
  /* ------------------------------------------------------------------ */
  const LIVE_LEARNED = "https://gagagaaaaga.github.io/fix/learned.json";
  const agent = { status: "loading", data: null };
  const AGENT_TITLE = "AI agent training about errors and fixes";
  const ID_OK = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
  const SUB_OK = /^[A-Za-z0-9_]{2,21}$/;
  const strs = (v) => (Array.isArray(v) ? v.filter((x) => typeof x === "string") : []);

  async function loadAgent() {
    // Served by the home monitor? Ask the live site first so the box is never stale.
    const urls = location.origin === new URL(LIVE_LEARNED).origin ? ["learned.json"] : [LIVE_LEARNED, "learned.json"];
    for (const u of urls) {
      try {
        const res = await fetchTimeout(u, 6000);
        if (!res.ok) continue;
        const d = await res.json();
        if (d && Array.isArray(d.guides) && Array.isArray(d.log)) return d;
      } catch { /* try the next copy */ }
    }
    return null;
  }

  /* Add learned guides with safe defaults, so one odd entry can't break the site. */
  function mergeAgent(d) {
    const known = new Set(GUIDES.map((g) => g.id));
    for (const g of d.guides) {
      if (!g || !ID_OK.test(g.id) || known.has(g.id) || !CAT[g.cat] || !Array.isArray(g.steps)) continue;
      GUIDES.push({
        id: g.id, cat: g.cat, agent: true,
        icon: typeof g.icon === "string" ? g.icon : "🤖",
        title: String(g.title || g.id), summary: String(g.summary || ""),
        urgency: URG[g.urgency] ? g.urgency : "whenever",
        difficulty: String(g.difficulty || "Easy"), time: String(g.time || ""),
        aliases: strs(g.aliases), safety: strs(g.safety), checks: strs(g.checks), tips: strs(g.tips), pro: strs(g.pro),
        steps: g.steps.filter((x) => Array.isArray(x) && x.length === 2).map(([t, d2]) => [String(t), String(d2)]),
        subs: strs(g.subs).filter((x) => SUB_OK.test(x)), q: String(g.q || ""),
        added: String(g.added || ""), sources: Array.isArray(g.sources) ? g.sources : [],
      });
      known.add(g.id);
    }
    for (const u of d.updates || []) {
      const g = GUIDES.find((x) => x.id === (u && u.guide));
      if (g && Array.isArray(u.tips)) (g.agentUpdates ||= []).push(u);
    }
    buildIndex();
  }

  const safeUrl = (u) => (typeof u === "string" && /^https:\/\/[^\s"'<>]+$/.test(u) ? u : null);
  const sourceList = (list) => `<ul class="sources">${(Array.isArray(list) ? list : []).map((s) => {
    const u = safeUrl(s && s.url);
    return u ? `<li><a href="${esc(u)}" target="_blank" rel="noopener">${esc(s.title || u)}</a></li>` : "";
  }).join("")}</ul>`;

  function fmtDate(s) {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(s || ""));
    if (!m) return esc(s);
    return new Date(+m[1], +m[2] - 1, +m[3]).toLocaleDateString([], { month: "short", day: "numeric", year: "numeric" });
  }

  function lessonHTML(e) {
    const g = e.guide && GUIDE[e.guide];
    const label = { added: "New guide", updated: "Updated guide", skipped: "Still studying" }[e.result] || "";
    const helped = Number.isInteger(e.fixer_leads) && e.fixer_leads > 0 ? e.fixer_leads : 0;
    return `
      <li>
        <span class="lesson-meta"><span class="badge ${e.result === "skipped" ? "u-soon" : "u-ai"}">${label}</span> ${fmtDate(e.date)}</span>
        <strong>${esc(e.topic)}</strong>
        ${e.summary ? `<span class="lesson-sum">${esc(e.summary)}</span>` : ""}
        ${helped ? `<span class="lesson-help">🤖 Fixer found ${helped} of the sources</span>` : ""}
        ${g ? `<a href="#/p/${g.id}">${e.result === "updated" ? "See what it added" : "Read the guide"} →</a>` : ""}
      </li>`;
  }

  function researchHTML() {
    const head = `<div class="part-head"><h3>Research agent: one checked guide a day</h3></div>`;
    if (agent.status === "loading") return `${head}<p class="muted">Loading what it has learned…</p>`;
    const d = agent.data;
    if (!d) return `${head}<p class="muted">Couldn't load its notes right now. Check again when you're online.</p>`;
    const log = d.log.slice().reverse();
    const learned = GUIDES.filter((g) => g.agent).length;
    const next = (Array.isArray(d.queue) ? d.queue : []).slice(0, 3);
    return `
      ${head}
      <p>${esc(d.agent && d.agent.schedule)}. Each session it researches one problem in trusted sources and real people's threads, then adds a guide here with its sources.</p>
      <div class="agent-stats">
        <span><strong>${learned}</strong> guide${learned === 1 ? "" : "s"} learned</span>
        <span><strong>${log.length}</strong> study session${log.length === 1 ? "" : "s"}</span>
        <span>Last session: <strong>${log.length ? fmtDate(log[0].date) : "coming up"}</strong></span>
      </div>
      ${log.length ? `<h4>Latest lessons</h4><ul class="lessons">${log.slice(0, 3).map(lessonHTML).join("")}</ul>` : `<p class="muted">No lessons yet. Its first study session is coming up.</p>`}
      ${next.length ? `<h4>Studying next</h4><ol class="next">${next.map((q) => `<li>${esc(q.topic)}</li>`).join("")}</ol>` : ""}`;
  }

  /* Fixer tells the research agent what it learned; the research agent checks each lesson
     against trusted sources and passes on the ones that hold up (fix/learned.json "fixer_lessons"). */
  const fixerLessons = () => (agent.data && Array.isArray(agent.data.fixer_lessons) ? agent.data.fixer_lessons.filter((l) => l && l.tip) : []);
  function taughtHTML(limit, withHead = true) {
    if (agent.status === "loading") return "";
    const head = withHead ? `<div class="part-head"><h3>What Fixer taught the research agent</h3></div>` : "";
    const all = fixerLessons().slice().reverse();
    const list = limit ? all.slice(0, limit) : all;
    if (!list.length) return `${head}<p class="muted">Each morning Fixer sends the real fixes it learned from. The research agent checks them against trusted sources, and the ones that hold up appear here.</p>`;
    return `${head}
      <ul class="lessons taught">${list.map((l) => {
        const g = l.guide && GUIDE[l.guide];
        return `<li>
          <span class="lesson-meta"><span class="badge u-ai">${esc(l.topic)}</span> Lap ${num(l.lap)} · ${fmtDate(l.date)}</span>
          <span class="taught-tip">${esc(l.tip)}</span>
          <span class="taught-links"><a href="${esc(safeUrl(l.url) || "#")}" target="_blank" rel="noopener">Real answer</a>${g ? ` · <a href="#/p/${g.id}">${esc(g.title)} →</a>` : ""}</span>
        </li>`;
      }).join("")}</ul>
      ${limit && all.length > limit ? `<p class="small"><a href="#/agent">All ${all.length} lessons from Fixer →</a></p>` : ""}
      <p class="muted small">Real fixes Fixer learned from, checked by the research agent. Fixer's own answers never appear here.</p>`;
  }

  function agentBoxHTML() {
    return `
      <section class="agent" aria-labelledby="agent-h">
        <div class="agent-head"><span class="agent-ico" aria-hidden="true">🤖</span><div><h2 id="agent-h">${AGENT_TITLE}</h2><p>Fixer and the research agent work as one team. Fixer learns from real fixes on the home PC and tells the research agent what it learned. The research agent checks it and publishes it here.</p></div></div>
        <div class="agent-part" id="fixer-part">${fixerHTML()}</div>
        <div class="agent-part">${taughtHTML(3)}</div>
        <div class="agent-part">${researchHTML()}</div>
        <p class="agent-more"><a href="#/agent">See everything they've learned →</a></p>
      </section>`;
  }

  function pageAgent() {
    const d = agent.data;
    const learned = GUIDES.filter((g) => g.agent);
    return `
      <p class="crumb"><a href="#/">Home</a> › AI agent</p>
      <h1>🤖 ${AGENT_TITLE}</h1>
      <p class="lead">Fixer and the research agent work as one team, though they're still two separate programs. <strong>Fixer</strong>, a small home-made AI, studies real problems and the answers that fixed them, lap after lap, on the home PC, and tells the research agent what it learned. The <strong>research agent</strong> checks those lessons and Fixer's homework against trusted sources, studies one problem a day in manufacturers' help pages, safety sources and real people's threads, and writes a guide in plain language with its sources listed.</p>
      <section class="agent"><div class="agent-part first" id="fixer-part" data-report="0">${fixerHTML(false)}</div></section>
      <p class="caution">AI-researched guides are labelled <span class="ai-tag">AI-learned</span>. They follow strict safety rules and are checked automatically before they appear, but always read the safety notes, and call a pro if a step involves electricity, gas or anything you're unsure about.</p>
      ${agent.status === "loading" ? `<p class="muted">Loading…</p>` : !d ? `<p class="muted">Couldn't load the agent's notes right now.</p>` : `
        <h2 class="h">What Fixer taught the research agent</h2>
        <section class="agent"><div class="agent-part first">${taughtHTML(0, false)}</div></section>
        <h2 class="h">Fixer's report cards</h2>
        ${checks().length ? checks().slice().reverse().map((c) => `<section class="agent">${reportCardHTML(c)}</section>`).join("") : `<p class="muted">None yet. The research agent grades Fixer's homework every morning.</p>`}
        <h2 class="h">Guides the research agent has learned</h2>
        ${learned.length ? `<div class="list">${learned.slice().reverse().map(card).join("")}</div>` : `<p class="muted">None yet. Its first study session is coming up.</p>`}
        <h2 class="h">Research agent's study log</h2>
        ${d.log.length ? `<ul class="lessons full">${d.log.slice().reverse().map(lessonHTML).join("")}</ul>` : `<p class="muted">Nothing logged yet.</p>`}
        <h2 class="h">Topics the research agent will study next</h2>
        ${d.queue && d.queue.length ? `<ol class="next">${d.queue.map((q) => `<li>${esc(q.topic)} <span class="muted small">${esc((CAT[q.cat] || {}).name || "")}</span></li>`).join("")}</ol>` : `<p class="muted">It will pick new topics on its own.</p>`}`}`;
  }

  const notFound = () => `<h1>Not found</h1><p><a href="#/">Back to home</a></p>`;

  /* ------------------------------------------------------------------ */
  /* Router                                                              */
  /* ------------------------------------------------------------------ */
  const qInput = $("#q");
  let pollTimer = null, agentTimer = null;

  /* fresh = false re-draws the page in place (used when the agent's notes arrive). */
  function route(fresh = true) {
    const h = location.hash.replace(/^#\/?/, "");
    const [page, arg] = h.split("/");
    let html;
    if (page === "" || page === undefined) html = pageHome();
    else if (page === "network") html = pageNetwork();
    else if (page === "c") html = pageCategory(arg);
    else if (page === "p") html = pageGuide(arg);
    else if (page === "s") html = pageSearch(decodeURIComponent(arg || ""));
    else if (page === "house") html = pageHouse();
    else if (page === "how") html = pageHow();
    else if (page === "agent") html = pageAgent();
    else html = notFound();
    main.innerHTML = html;
    if (page !== "s" && fresh) qInput.value = "";
    document.querySelectorAll(".nav a").forEach((a) => a.toggleAttribute("aria-current", a.getAttribute("href") === "#/" + (page || "")));
    const t = main.querySelector("h1");
    document.title = (t ? t.textContent.trim() + " · " : "") + "Home Fix";
    if (page !== "s" && fresh) window.scrollTo(0, 0);

    clearInterval(pollTimer);
    clearInterval(agentTimer);
    if ($("#fixer-part")) {
      refreshFixer();
      agentTimer = setInterval(() => !document.hidden && refreshFixer(), 10000);
    }
    if ($("#net-status")) {
      renderNetPanels();
      if (!net.report || Date.now() - net.at > 15000) refreshNetwork();
      pollTimer = setInterval(() => !document.hidden && refreshNetwork(), net.source === "monitor" ? 15000 : 60000);
    }
  }

  let searchTimer;
  qInput.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      const v = qInput.value.trim();
      if (v) history.replaceState(null, "", "#/s/" + enc(v)), route();
      else if (location.hash.startsWith("#/s/")) location.hash = "#/";
    }, 150);
  });
  qInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") { const first = main.querySelector(".card"); if (first) first.click(); }
  });

  main.addEventListener("click", (e) => {
    const b = e.target.closest("[data-act]");
    if (!b) return;
    const act = b.dataset.act;
    if (act === "recheck") refreshNetwork(true);
    if (act === "set-monitor") {
      const v = (window.prompt ? prompt("Home monitor address (like http://192.168.1.23:8765)", savedMonitor() || "") : null);
      if (v && v.trim()) {
        const typed = v.trim();
        const address = monitorAddress(typed.includes("://") ? typed : "http://" + typed);
        if (address) useMonitor(address);
        else notice("That address wasn't saved", NOT_HOME);
      }
    }
    if (act === "fixed-yes" || act === "fixed-no") {
      const box = $("#fixed");
      box.innerHTML = act === "fixed-yes"
        ? `<span>Great! Glad it's working. 🎉</span>`
        : `<span>Keep going with the next unticked step. If you've tried them all, use the forum links below or check “Call a pro”.</span>`;
    }
  });

  main.addEventListener("change", (e) => {
    const cb = e.target.closest("[data-step]");
    if (!cb) return;
    const id = location.hash.split("/")[2];
    const done = new Set(store.get("steps:" + id, []));
    const i = +cb.dataset.step;
    cb.checked ? done.add(i) : done.delete(i);
    store.set("steps:" + id, [...done]);
    cb.closest("li").classList.toggle("done", cb.checked);
  });

  let saveTimer;
  main.addEventListener("input", (e) => {
    const form = e.target.closest("#house");
    if (!form) return;
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
      store.set("house", Object.fromEntries(new FormData(form)));
      $("#saved").textContent = "Saved on this device.";
    }, 300);
  });

  window.addEventListener("hashchange", () => route());
  window.addEventListener("online", () => $("#net-status") && refreshNetwork());
  window.addEventListener("offline", () => $("#net-status") && refreshNetwork());
  savedMonitor(); // forget a saved address that isn't allowed
  monitorFromLink();
  route();
  loadAgent().then((d) => {
    agent.data = d;
    agent.status = d ? "ok" : "error";
    if (d) mergeAgent(d);
    route(false);
  });

  if ("serviceWorker" in navigator && location.protocol === "https:") {
    navigator.serviceWorker.register("sw.js").then(() => {
      $("#offline-note").textContent = "Saved for offline use: this site still opens when your internet is down.";
    }).catch(() => {});
  }
})();
