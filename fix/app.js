/* Home Fix: a small single-page app with no build step.
 *
 *   data.js      all guides (plain objects)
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
 *   #/house       my house notes (saved on this device only)
 *   #/how         how this site works
 */
(() => {
  "use strict";

  const $ = (sel, el = document) => el.querySelector(sel);
  const main = $("#main");
  const GUIDE = Object.fromEntries(GUIDES.map((g) => [g.id, g]));
  const CAT = Object.fromEntries(CATEGORIES.map((c) => [c.id, c]));
  const store = {
    get: (k, d) => { try { return JSON.parse(localStorage.getItem("homefix:" + k)) ?? d; } catch { return d; } },
    set: (k, v) => { try { localStorage.setItem("homefix:" + k, JSON.stringify(v)); } catch {} },
  };

  /* Everything shown from the monitor (device names, Wi-Fi names) goes through esc(). */
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const enc = encodeURIComponent;

  /* ------------------------------------------------------------------ */
  /* Search: score each guide by how many words match, titles weigh most */
  /* ------------------------------------------------------------------ */
  const norm = (s) => s.toLowerCase().replace(/[^a-z0-9.\s-]/g, " ").replace(/wi-?fi/g, "wifi");
  const index = GUIDES.map((g) => ({
    g,
    title: norm(g.title),
    alias: norm(g.aliases.join(" | ")),
    body: norm([g.summary, ...g.steps.map((s) => s.join(" "))].join(" ")),
  }));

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
  const params = new URLSearchParams(location.search);
  if (params.get("monitor")) store.set("monitor", params.get("monitor").replace(/\/$/, ""));

  function monitorCandidates() {
    const list = [];
    // Served by the monitor itself (e.g. http://192.168.1.23:8765): same origin.
    if (location.protocol === "http:") list.push(location.origin + location.pathname.replace(/\/[^/]*$/, ""));
    const saved = store.get("monitor");
    if (saved) list.push(saved);
    list.push("http://localhost:8765");
    return [...new Set(list)];
  }

  const net = { source: null, report: null, quick: null, monitorUrl: null, checking: false, at: 0 };

  async function fetchTimeout(url, ms, opts = {}) {
    const ctl = new AbortController();
    const t = setTimeout(() => ctl.abort(), ms);
    try { return await fetch(url, { ...opts, signal: ctl.signal, cache: "no-store" }); }
    finally { clearTimeout(t); }
  }

  async function tryMonitor(fresh) {
    for (const base of monitorCandidates()) {
      try {
        const res = await fetchTimeout(base + (fresh ? "/api/check" : "/api/status"), fresh ? 12000 : 3000);
        if (!res.ok) continue;
        const data = await res.json();
        if (data && data.checks) { net.monitorUrl = base; return data; }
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
      <span class="card-ico" aria-hidden="true">${g.icon}</span>
      <span class="card-txt"><strong>${esc(g.title)}</strong><span>${esc(g.summary)}</span></span>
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
        ${g.subs.length ? `<p class="people-more">Read their stories: ${g.subs.map((s) => `<a href="${redditUrl(s, g.q)}" target="_blank" rel="noopener">r/${s}</a>`).join(" · ")}</p>` : ""}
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
      const g = GUIDE[p.guide] || GUIDE["device-offline"];
      const alt = p.alt && GUIDE[p.alt];
      return `
        <article class="problem p-${p.level}">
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
    const checks = `<ul class="checks">${r.checks.map((c) => `<li class="c-${c.state}"><span class="ci" aria-label="${c.state}">${STATE[c.state]}</span><span class="cn">${esc(c.name)}</span><span class="cd">${esc(c.detail)}</span></li>`).join("")}</ul>`;
    return `
      <section class="status s-${r.level}" aria-live="polite">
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
    const named = ev.devices || [];
    const found = ev.discovered || [];
    const rows = named.map((d) => `<tr><td>${esc(d.name || d.ip)}</td><td>${esc(d.type || "")}</td><td>${esc(d.ip)}</td><td class="${d.ok ? "t-ok" : "t-down"}">${d.ok ? `Online · ${d.ms} ms` : "Offline"}</td></tr>`).join("");
    return `
      <section class="panel">
        <h3>Devices on your network</h3>
        ${named.length ? `<div class="scroll"><table><thead><tr><th>Name</th><th>Type</th><th>Address</th><th>Status</th></tr></thead><tbody>
          <tr><td>Router</td><td>router</td><td>${esc(ev.gateway || "?")}</td><td class="${ev.router && ev.router.ok ? "t-ok" : "t-down"}">${ev.router && ev.router.ok ? `Online · ${ev.router.ms} ms` : "No reply"}</td></tr>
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
        ${connected ? `<p>Reading live status from <code>${esc(net.monitorUrl)}</code>. It checks every ${net.report.interval || 30} seconds.</p>` : `
        <p>A web page can only test the device it's open on. To check the router, the modem, and every device in the house (mesh points, printer, cameras, TV), run the small home monitor on any computer that stays on at home. It needs Python, nothing else.</p>
        <ol class="setup">
          <li>Download <a href="https://github.com/gagagaaaaga/gagagaaaaga.github.io/archive/refs/heads/main.zip">the site and monitor (zip)</a> and unzip it.</li>
          <li>Open a terminal in the <code>monitor</code> folder and run <code>python3 home_monitor.py</code> (on Windows: <code>py home_monitor.py</code>).</li>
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
  /* The AI agent box: live progress of Fixer, the agent that studies    */
  /* errors and fixes on the home PC (the monitor passes it on).         */
  /* ------------------------------------------------------------------ */
  let agent = null;

  async function refreshAgent() {
    const el = $("#agent-box");
    if (!el) return;
    let found = null;
    for (const base of net.monitorUrl ? [net.monitorUrl] : monitorCandidates()) {
      try {
        const res = await fetchTimeout(base + "/api/agent", 3000);
        const data = res.ok ? await res.json() : null;
        if (data && data.available) { found = data; break; }
      } catch { /* not running here */ }
    }
    agent = found;
    const open = el.querySelector("details")?.open;
    el.innerHTML = agentHTML();
    if (open && el.querySelector("details")) el.querySelector("details").open = true;
  }

  const AGENT_STATE = { studying: ["Studying now", "u-low"], resting: ["Resting", "u-soon"], waiting: ["Waiting", "u-soon"], stopped: ["Stopped", "u-now"] };
  const num = (n) => Number(n || 0).toLocaleString();
  const safeUrl = (u) => (/^https:\/\//.test(u || "") ? u : "#");

  function agentHTML() {
    const a = agent;
    const title = "AI agent training about errors and fixes";
    if (!a) {
      return `<section class="panel agent"><h2>🤖 ${title}</h2><p>An AI agent named Fixer studies real problems and the fixes that worked, over and over, on the home PC. Open this site from your home monitor to watch it live.</p></section>`;
    }
    const [label, cls] = AGENT_STATE[a.state] || AGENT_STATE.stopped;
    const mins = a.next_at ? Math.max(1, Math.round((a.next_at - Date.now() / 1000) / 60)) : 0;
    const now = a.state === "resting" ? `Resting. Next lap${a.next_topic ? `: ${esc(a.next_topic)}` : ""} in about ${mins} min.`
      : a.state === "stopped" ? `Not running right now. It was last active ${ago(a.beat)}.`
      : `${esc(a.now)}${a.state === "studying" && a.topic ? `: <strong>${esc(a.topic)}</strong>` : ""}`;
    const better = a.start_score && a.score ? (1 - a.score / a.start_score) * 100 : 0;
    const e = a.example;
    return `
      <section class="panel agent">
        <div class="agent-head"><h2>🤖 ${title}</h2><span class="badge ${cls}">${label}</span></div>
        <p>${now}</p>
        ${a.state === "studying" && a.lap_progress != null ? `<progress max="1" value="${Number(a.lap_progress) || 0}" aria-label="This lap"></progress>` : ""}
        <ul class="agent-nums">
          <li><strong>${num(a.laps)}</strong> laps done</li>
          <li><strong>${num(a.studied)}</strong> real fixes studied</li>
          <li><strong>${better >= 0.005 ? better.toFixed(2) + "%" : "Not yet"}</strong> better on its exam</li>
        </ul>
        ${e ? `<div class="people"><h3>From its reading: a real problem and a real answer</h3><p><strong>Problem:</strong> ${esc(e.question)}</p><p><strong>Answer:</strong> ${esc(e.fix)}</p><p class="people-more">By ${esc(e.author)} on <a href="${esc(safeUrl(e.url))}" target="_blank" rel="noopener">${esc(e.site)}</a> (CC BY-SA). One person's answer, not checked for your home.</p></div>` : ""}
        <details><summary>How it learns</summary>
          <p>Each lap it reads a batch of real answers it has never read before, then takes an exam of ${num(a.exam_questions)} real answers kept out of its reading. Only a version that beats its best exam score is saved. Then it rests and starts the next lap.</p>
          ${(a.history || []).length ? `<ul class="plain hist">${a.history.map((h) => `<li><span class="badge ${h.kept ? "u-low" : "u-soon"}">${h.kept ? "New best" : "No gain"}</span> Lap ${num(h.lap)}: ${esc(h.topic)} <span class="muted">${clock(h.time)}</span></li>`).join("")}</ul>` : ""}
          <p class="muted small">It's a small home-made AI, so this box never shows its own advice. The guides on this site are written separately.</p>
        </details>
      </section>`;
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
      <div id="agent-box">${agentHTML()}</div>
      <h2 class="h">What's broken?</h2>
      <div class="cats">${CATEGORIES.map((c) => `<a class="cat" href="#/c/${c.id}"><span aria-hidden="true">${c.icon}</span>${c.name}<small>${GUIDES.filter((g) => g.cat === c.id).length} guides</small></a>`).join("")}</div>
      <h2 class="h">Most common</h2>
      <div class="list">${popular.map((id) => card(GUIDE[id])).join("")}</div>`;
  }

  function pageNetwork() {
    return `
      <p class="crumb"><a href="#/">Home</a> › Network</p>
      <h1>Home network check</h1>
      <div id="net-status" data-full="1"></div>
      <div id="net-extra"></div>
      <div id="agent-box">${agentHTML()}</div>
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
    return `
      <p class="crumb"><a href="#/">Home</a> › <a href="#/c/${c.id}">${c.name}</a></p>
      <article class="guide">
        <header class="g-head">
          <span class="g-ico" aria-hidden="true">${g.icon}</span>
          <div>
            <h1>${esc(g.title)}</h1>
            <p class="lead">${esc(g.summary)}</p>
            <p class="meta"><span class="badge ${URG[g.urgency][1]}">${URG[g.urgency][0]}</span> <span>Difficulty: ${g.difficulty}</span> <span>Time: ${g.time}</span></p>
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
        ${g.tips.length ? `<section class="people big"><h2>💬 What people who had this say worked</h2><p class="muted small">Common fixes homeowners report again and again on forums and repair channels.</p><ul>${g.tips.map((t) => `<li>${esc(t)}</li>`).join("")}</ul></section>` : ""}
        ${g.pro.length ? `<section class="pro"><h2>📞 Call a pro if…</h2><ul>${g.pro.map((s) => `<li>${esc(s)}</li>`).join("")}</ul></section>` : ""}
        ${g.q ? `<section class="more"><h2>Hear from more real people</h2>
          <div class="links">
            ${g.subs.map((s) => `<a class="ext" href="${redditUrl(s, q)}" target="_blank" rel="noopener"><strong>r/${s}</strong><span>Real threads about this problem</span></a>`).join("")}
            <a class="ext" href="${ytUrl(q)}" target="_blank" rel="noopener"><strong>YouTube</strong><span>Watch someone fix it</span></a>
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
        <h2>Try the demo</h2>
        <p>Run the monitor with a pretend problem to see what each one looks like:</p>
        <pre><code>python3 home_monitor.py --simulate router-down
python3 home_monitor.py --simulate internet-down
python3 home_monitor.py --simulate device-offline
python3 home_monitor.py --once      # one real check, printed</code></pre>
      </article>`;
  }

  const notFound = () => `<h1>Not found</h1><p><a href="#/">Back to home</a></p>`;

  /* ------------------------------------------------------------------ */
  /* Router                                                              */
  /* ------------------------------------------------------------------ */
  const qInput = $("#q");
  let pollTimer = null, agentTimer = null;

  function route() {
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
    else html = notFound();
    main.innerHTML = html;
    if (page !== "s") qInput.value = "";
    document.querySelectorAll(".nav a").forEach((a) => a.toggleAttribute("aria-current", a.getAttribute("href") === "#/" + (page || "")));
    const t = main.querySelector("h1");
    document.title = (t ? t.textContent.trim() + " · " : "") + "Home Fix";
    if (page !== "s") window.scrollTo(0, 0);

    clearInterval(pollTimer);
    clearInterval(agentTimer);
    if ($("#agent-box")) {
      refreshAgent();
      agentTimer = setInterval(() => !document.hidden && refreshAgent(), 10000);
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
      const v = (window.prompt ? prompt("Home monitor address (like http://192.168.1.23:8765)", store.get("monitor", "")) : null);
      if (v) { store.set("monitor", v.trim().replace(/\/$/, "")); refreshNetwork(); }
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

  window.addEventListener("hashchange", route);
  window.addEventListener("online", () => $("#net-status") && refreshNetwork());
  window.addEventListener("offline", () => $("#net-status") && refreshNetwork());
  route();

  if ("serviceWorker" in navigator && location.protocol === "https:") {
    navigator.serviceWorker.register("sw.js").then(() => {
      $("#offline-note").textContent = "Saved for offline use: this site still opens when your internet is down.";
    }).catch(() => {});
  }
})();
