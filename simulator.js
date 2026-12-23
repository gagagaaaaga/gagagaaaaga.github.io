const DATA = [{"key":"single","name":"1 big server","availability":0.71892,"downtime_s":354.75,"failed_requests":25296.85,"failures":{"server error":2535.8,"no healthy server":13761.0,"load balancer down":9000.0},"saved_by_retry":0.0,"auto_replaced":0.0,"timeline":[1.0,1.0,1.0,1.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.8,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,0.7883,0.4167,0.385,0.415,0.405,0.385,0.3933,0.4183,0.4017,0.4,0.4233,0.3967,0.395,0.12,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.4,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,0.9,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.8,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,0.4,0.3833,0.4117,0.445,0.4367,0.4317,0.4183,0.385,0.4067,0.3983,0.385,0.38,0.4267,0.4117,0.41,1.0],"servers_timeline":[1,1,1,1,0,0,0,0,0,0,0,0,0,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,0,0,0,0,0,0,0,0,0,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],"events":[[40,"crash"],[276,"gray failure"],[403,"zone down"],[553,"zone up"],[769,"crash"],[1040,"gray failure"]]},{"key":"one_zone","name":"6 servers, 1 zone","availability":0.8099,"downtime_s":436.55,"failed_requests":17108.8,"failures":{"server error":4813.3,"load balancer down":9000.0,"no healthy server":180.0,"overloaded":3115.5},"saved_by_retry":0.0,"auto_replaced":0.0,"timeline":[0.8133,1.0,1.0,0.9517,0.8917,0.8867,0.87,0.885,0.8067,0.705,0.8817,0.875,0.8767,0.8367,0.75,0.7683,0.77,0.7567,0.84,0.9117,0.8917,0.8967,0.8933,0.6367,0.8767,0.8883,0.8717,0.89,0.9217,1.0,1.0,1.0,1.0,1.0,1.0,0.705,1.0,1.0,1.0,1.0,0.3,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.4,1.0,1.0,0.8033,1.0,1.0,1.0,0.8,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,0.725,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,0.8333,1.0,0.9006,0.6678,0.8333,0.8333,0.8333,0.8333,0.8333,0.8333,0.8333,0.8333,0.9667,1.0,1.0,0.935,0.895,0.875,0.8067,0.825,0.8033,0.7717,0.815,0.7983,0.7933,0.815,0.7983,0.8,0.8133,0.7983,0.8733,0.8883,0.9033,1.0,1.0,1.0,1.0,1.0,1.0,1.0],"servers_timeline":[5,5,5,5,5,5,5,5,4,5,5,5,5,5,5,5,5,6,6,6,6,6,6,5,5,5,5,5,5,5,5,5,6,6,6,5,5,5,5,5,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,6,6,6,5,5,5,5,4,4,4,4,4,5,5,5,5,5,5,5,5,5,5,5,5,5,6,6,5,5,5,5,5,5,5,5,5,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6],"events":[[6,"crash"],[35,"gray failure"],[89,"crash"],[136,"gray failure"],[237,"crash"],[353,"crash"],[403,"zone down"],[553,"zone up"],[582,"crash"],[622,"crash"],[717,"crash"],[829,"crash"],[954,"gray failure"],[978,"gray failure"]]},{"key":"multi_zone","name":"6 servers across 3 zones","availability":0.81931,"downtime_s":435.6,"failed_requests":16261.7,"failures":{"server error":4740.2,"load balancer down":9000.0,"overloaded":2521.5},"saved_by_retry":0.0,"auto_replaced":0.0,"timeline":[0.8133,1.0,1.0,0.9517,0.8917,0.8867,0.87,0.885,0.8067,0.705,0.8817,0.875,0.8767,0.8367,0.75,0.7683,0.77,0.7567,0.84,0.9117,0.8917,0.8967,0.8933,0.6367,0.8767,0.8883,0.8717,0.89,0.9217,1.0,1.0,1.0,1.0,1.0,1.0,0.705,1.0,1.0,1.0,1.0,0.3,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.7,1.0,1.0,1.0,1.0,1.0,0.725,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,0.9017,0.8033,1.0,1.0,1.0,1.0,1.0,1.0,0.8333,0.8333,0.9667,1.0,1.0,0.9372,0.9,0.8883,0.795,0.805,0.8039,0.7989,0.7933,0.81,0.79,0.8017,0.7933,0.805,0.82,0.7967,0.8683,0.9083,0.935,1.0,1.0,1.0,1.0,1.0,1.0,1.0,0.985,0.9067,0.915,0.9017,0.9083,0.9133,0.8917,0.9017,0.91,0.9117],"servers_timeline":[5,5,5,5,5,5,5,5,4,5,5,5,5,5,5,5,5,6,6,6,6,6,6,5,5,5,5,5,5,5,5,5,6,6,6,5,5,5,5,5,4,4,4,4,3,3,3,3,3,3,3,2,2,3,3,5,5,5,5,5,6,5,5,5,5,5,5,5,5,5,6,6,5,5,5,5,5,5,5,5,5,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6],"events":[[6,"crash"],[35,"gray failure"],[89,"crash"],[136,"gray failure"],[237,"crash"],[353,"crash"],[403,"zone down"],[446,"crash"],[512,"crash"],[553,"zone up"],[617,"crash"],[729,"crash"],[854,"gray failure"],[878,"gray failure"],[1109,"gray failure"]]},{"key":"multi_lb","name":"+ load balancer in every zone","availability":0.9166,"downtime_s":343.0,"failed_requests":7506.05,"failures":{"server error":4944.6,"load balancer down":40.0,"overloaded":2521.5},"saved_by_retry":0.0,"auto_replaced":0.0,"timeline":[0.9333,1.0,1.0,0.9133,0.8167,0.7967,0.815,0.8067,0.7583,0.7583,0.8933,0.9,0.8983,0.8617,0.82,0.79,0.805,0.805,0.8433,0.895,0.895,0.9033,0.91,0.79,0.895,0.9133,0.8983,0.8883,0.94,1.0,1.0,1.0,1.0,1.0,1.0,0.905,1.0,1.0,1.0,1.0,0.9333,1.0,1.0,1.0,0.9033,1.0,1.0,1.0,1.0,1.0,1.0,0.9033,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,0.905,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,0.9683,0.9367,1.0,1.0,1.0,1.0,1.0,1.0,0.8333,0.8333,0.9667,1.0,1.0,0.9378,0.9111,0.8744,0.8011,0.8017,0.8078,0.8,0.7967,0.8044,0.7906,0.7933,0.805,0.82,0.7967,0.8167,0.8717,0.905,0.9317,1.0,1.0,1.0,1.0,1.0,1.0,1.0,0.9933,0.9017,0.9083,0.9133,0.8917,0.9017,0.91,0.9117,0.9067,0.905],"servers_timeline":[5,5,5,5,5,5,5,5,4,5,5,5,5,5,5,5,5,6,6,6,6,6,6,5,5,5,5,5,5,5,5,5,6,6,6,5,5,5,5,5,4,4,4,4,3,3,3,3,3,3,3,2,2,3,3,5,5,5,5,5,6,5,5,5,5,5,5,5,5,5,6,6,5,5,5,5,5,5,5,5,5,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6],"events":[[6,"crash"],[35,"gray failure"],[89,"crash"],[136,"gray failure"],[237,"crash"],[353,"crash"],[403,"zone down"],[446,"crash"],[512,"crash"],[553,"zone up"],[617,"crash"],[729,"crash"],[854,"gray failure"],[878,"gray failure"],[1109,"gray failure"]]},{"key":"breakers","name":"+ retries & circuit breakers","availability":0.95011,"downtime_s":107.45,"failed_requests":4489.8,"failures":{"load balancer down":40.0,"overloaded":4449.8},"saved_by_retry":205.6,"auto_replaced":0.0,"timeline":[1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,0.9333,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,0.8333,0.8333,0.9667,1.0,1.0,0.9067,0.8372,0.8078,0.6706,0.6733,0.6678,0.6756,0.67,0.6706,0.6772,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0],"servers_timeline":[5,5,5,5,5,5,5,5,4,5,5,5,5,5,5,5,5,6,6,6,6,6,6,5,5,5,5,5,5,5,5,5,6,6,6,5,5,5,5,5,4,4,4,4,3,3,3,3,3,3,3,2,2,3,3,5,5,5,5,5,6,5,5,5,5,5,5,5,5,5,6,6,5,5,5,5,5,5,5,5,5,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6],"events":[[6,"crash"],[35,"gray failure"],[89,"crash"],[136,"gray failure"],[237,"crash"],[353,"crash"],[403,"zone down"],[446,"crash"],[512,"crash"],[553,"zone up"],[617,"crash"],[729,"crash"],[854,"gray failure"],[878,"gray failure"],[1109,"gray failure"]]},{"key":"autoscale","name":"+ self-healing autoscaler","availability":0.99887,"downtime_s":4.05,"failed_requests":101.5,"failures":{"load balancer down":40.0,"overloaded":61.4,"server error":0.1},"saved_by_retry":56.9,"auto_replaced":17.0,"timeline":[1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,0.9333,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0],"servers_timeline":[5,6,6,5,6,6,6,6,6,6,5,6,6,6,6,6,6,5,6,6,6,6,6,6,6,6,5,6,6,6,6,6,6,5,6,6,6,5,6,6,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,6,6,6,6,5,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,10,10,10,10,10,10,10,10,10,10,10,10,10,9,10,10,9,9,9,7,7,6,6,6,6,5,6,6,5,4,6,6,6,6,6,6,6,6,6],"events":[[6,"crash"],[33,"gray failure"],[70,"crash"],[102,"gray failure"],[172,"crash"],[266,"crash"],[339,"crash"],[374,"crash"],[403,"zone down"],[470,"crash"],[553,"zone up"],[595,"crash"],[707,"gray failure"],[729,"gray failure"],[875,"gray failure"],[944,"crash"],[1004,"gray failure"],[1024,"crash"],[1026,"gray failure"],[1068,"crash"],[1095,"crash"],[1102,"gray failure"],[1106,"crash"]]}];
const DAY = 1200, BUCKET = 10;
const BANDS = [[403, 553, "zone-a down"], [800, 950, "3× traffic"]];
const byKey = Object.fromEntries(DATA.map(d => [d.key, d]));
const fmtInt = n => Math.round(n).toLocaleString("en-US");
const fmtPct = (a, d) => (a * 100).toFixed(d) + "%";
const STATUS = a => a >= 0.995 ? ["good", "Operational"] : a >= 0.9 ? ["warn", "Partial outage"] : ["crit", "Major outage"];
const CAUSE = { "no healthy server": "No healthy server", "load balancer down": "Load balancer down", "server error": "Server errors", "overloaded": "Overload" };
const topCause = d => { const e = Object.entries(d.failures); return e.length ? CAUSE[e.sort((a, b) => b[1] - a[1])[0][0]] : "None"; };

/* Tooltip ---------------------------------------------------------------- */
const tip = document.getElementById("tip");
function showTip(x, y, title, rows) {
  tip.replaceChildren();
  const t = document.createElement("div"); t.className = "t-title"; t.textContent = title; tip.append(t);
  for (const [val, lab, key] of rows) {
    const r = document.createElement("div"); r.className = "t-row";
    if (key) { const i = document.createElement("i"); r.append(i); }
    const b = document.createElement("b"); b.textContent = val;
    const s = document.createElement("span"); s.textContent = lab;
    r.append(b, s); tip.append(r);
  }
  tip.hidden = false;
  const w = tip.offsetWidth, h = tip.offsetHeight;
  let left = x + 14, top = y - h - 12;
  if (left + w > window.innerWidth - 8) left = x - w - 14;
  if (left < 8) left = 8;
  if (top < 8) top = y + 16;
  tip.style.left = left + "px"; tip.style.top = top + "px";
}
const hideTip = () => { tip.hidden = true; };

/* Status pills, stats, table, bars --------------------------------------- */
function pill(el, d) {
  const [s, label] = STATUS(d.availability);
  el.dataset.s = s;
  el.replaceChildren();
  const i = document.createElement("i"); el.append(i, document.createTextNode(label));
}

const tbody = document.getElementById("results-body");
DATA.forEach(d => {
  const tr = document.createElement("tr");
  const cells = [d.name, null, fmtPct(d.availability, 2), fmtInt(d.downtime_s) + " s", fmtInt(d.failed_requests), topCause(d)];
  cells.forEach((c, i) => {
    const td = document.createElement("td");
    if (i >= 2 && i <= 4) td.className = "num";
    if (i === 1) { const p = document.createElement("span"); p.className = "pill"; pill(p, d); td.append(p); }
    else td.textContent = c;
    tr.append(td);
  });
  tbody.append(tr);
});

const bars = document.getElementById("bars");
const BAR_MAX = 30000;
DATA.forEach(d => {
  const row = document.createElement("div"); row.className = "bar-row"; row.tabIndex = 0;
  row.setAttribute("aria-label", `${d.name}: ${fmtInt(d.failed_requests)} failed requests, ${fmtPct(d.availability, 2)} served`);
  const name = document.createElement("span"); name.className = "bar-name"; name.textContent = d.name;
  const track = document.createElement("div"); track.className = "bar-track";
  const w = d.failed_requests / BAR_MAX * 100;
  const bar = document.createElement("div"); bar.className = "bar"; bar.style.width = w + "%";
  const val = document.createElement("span"); val.className = "bar-val"; val.style.left = `calc(${w}% + 6px)`; val.textContent = fmtInt(d.failed_requests);
  track.append(bar, val); row.append(name, track); bars.append(row);
  const rows = () => [[fmtInt(d.failed_requests), "failed requests", true], [fmtPct(d.availability, 2), "served"], [fmtInt(d.downtime_s) + " s", "downtime"]];
  row.addEventListener("pointermove", e => showTip(e.clientX, e.clientY, d.name, rows()));
  row.addEventListener("pointerleave", hideTip);
  row.addEventListener("focus", () => { const r = bar.getBoundingClientRect(); showTip(r.right, r.top, d.name, rows()); });
  row.addEventListener("blur", hideTip);
});

/* Security ---------------------------------------------------------------- */
const SECURITY = {"wordlist_size":130,"guesses_per_second":10,"setups":[{"key":"weak_open","name":"Same weak password everywhere, no lockout","servers":[{"name":"srv-0","zone":"zone-a","broken_at":0},{"name":"srv-1","zone":"zone-b","broken_at":0},{"name":"srv-2","zone":"zone-c","broken_at":0},{"name":"srv-3","zone":"zone-a","broken_at":0},{"name":"srv-4","zone":"zone-b","broken_at":0},{"name":"srv-5","zone":"zone-c","broken_at":0}],"broken":6,"guesses":48,"lockouts":0},{"key":"weak_locked","name":"Same weak password everywhere, lockout","servers":[{"name":"srv-0","zone":"zone-a","broken_at":300},{"name":"srv-1","zone":"zone-b","broken_at":300},{"name":"srv-2","zone":"zone-c","broken_at":300},{"name":"srv-3","zone":"zone-a","broken_at":300},{"name":"srv-4","zone":"zone-b","broken_at":300},{"name":"srv-5","zone":"zone-c","broken_at":300}],"broken":6,"guesses":48,"lockouts":6},{"key":"strong","name":"Unique random passwords + policy + lockout","servers":[{"name":"srv-0","zone":"zone-a","broken_at":null},{"name":"srv-1","zone":"zone-b","broken_at":null},{"name":"srv-2","zone":"zone-c","broken_at":null},{"name":"srv-3","zone":"zone-a","broken_at":null},{"name":"srv-4","zone":"zone-b","broken_at":null},{"name":"srv-5","zone":"zone-c","broken_at":null}],"broken":0,"guesses":360,"lockouts":72}]};
(function renderSecurity() {
  const section = document.getElementById("security");
  if (!SECURITY) { section.hidden = true; return; }
  document.getElementById("sec-sub").textContent =
    `The attacker tries ${SECURITY.wordlist_size} likely passwords at ${SECURITY.guesses_per_second} guesses per second against each server, for up to an hour. Every setup faces the same attack.`;
  const body = document.getElementById("sec-body");
  const when = r => {
    if (!r.broken) return "Held for the full hour";
    const t = Math.max(...r.servers.filter(x => x.broken_at !== null).map(x => x.broken_at));
    return t < 1 ? "Under 1 second" : t < 60 ? `${t} seconds` : `${Math.round(t / 60)} minutes`;
  };
  for (const r of SECURITY.setups) {
    const tr = document.createElement("tr");
    const name = document.createElement("td"); name.textContent = r.name;
    const chips = document.createElement("td");
    const wrap = document.createElement("div"); wrap.className = "sec-chips";
    for (const srv of r.servers) {
      const chip = document.createElement("span");
      const broken = srv.broken_at !== null;
      chip.className = "srv " + (broken ? "broken" : "held");
      chip.title = broken ? `${srv.name} broken into at ${srv.broken_at} s` : `${srv.name} held`;
      const mark = document.createElement("b"); mark.textContent = broken ? "✕" : "✓";
      chip.append(mark, document.createTextNode(srv.name));
      wrap.append(chip);
    }
    chips.append(wrap);
    const result = document.createElement("td");
    const p = document.createElement("span"); p.className = "pill"; p.dataset.s = r.broken ? "crit" : "good";
    p.append(document.createElement("i"), document.createTextNode(`${r.broken} of ${r.servers.length} broken into`));
    result.append(p);
    const t = document.createElement("td"); t.textContent = when(r);
    const g = document.createElement("td"); g.className = "num"; g.textContent = fmtInt(r.guesses);
    const l = document.createElement("td"); l.className = "num"; l.textContent = fmtInt(r.lockouts);
    tr.append(name, chips, result, t, g, l);
    body.append(tr);
  }
})();

/* Step cards -------------------------------------------------------------- */
document.querySelectorAll(".step").forEach((step, idx) => {
  const d = byKey[step.dataset.scn];
  pill(step.querySelector(".pill"), d);
  const prev = idx > 0 ? DATA[idx - 1] : null;
  const stats = step.querySelector(".stats");
  const items = [
    [fmtPct(d.availability, d.availability > 0.99 ? 2 : 1), "requests served", prev ? (d.availability - prev.availability) * 100 : null, " pts", 1],
    [fmtInt(d.downtime_s) + " s", "downtime", prev ? d.downtime_s - prev.downtime_s : null, " s", 0],
    [fmtInt(d.failed_requests), "failed requests", prev ? d.failed_requests - prev.failed_requests : null, "", 0],
  ];
  for (const [v, lab, delta, unit, dp] of items) {
    const box = document.createElement("div");
    const b = document.createElement("b"); b.textContent = v;
    const s = document.createElement("span"); s.textContent = lab;
    box.append(b, s);
    if (delta !== null) {
      const em = document.createElement("em");
      const n = dp ? Math.abs(delta).toFixed(dp) : fmtInt(Math.abs(delta));
      em.textContent = (delta >= 0 ? "+" : "−") + n + unit + " vs step " + idx;
      box.append(em);
    }
    stats.append(box);
  }
  step.querySelectorAll(".chart").forEach(el => lineChart(el, d, el.dataset.series));
});

/* Line chart -------------------------------------------------------------- */
function lineChart(host, d, series) {
  const values = d[series];
  const isServers = series === "servers_timeline";
  const yMax = isServers ? 12 : 1;
  const yTicks = isServers ? [0, 6, 12] : [0, 0.5, 1];
  const yFmt = v => isServers ? String(v) : Math.round(v * 100) + "%";
  const failures = isServers ? [] : d.events.filter(e => e[1] === "crash" || e[1] === "gray failure");
  const label = isServers
    ? `Servers serving traffic over the 20-minute test for ${d.name}, between ${Math.min(...values)} and ${Math.max(...values)}.`
    : `Share of requests served over the 20-minute test for ${d.name}. Lowest 10-second window: ${fmtPct(Math.min(...values), 0)}.`;
  let active = null;

  function draw() {
    const W = Math.max(260, host.clientWidth), H = +(host.dataset.h || 150);
    const m = { l: 38, r: 8, t: 26, b: 24 };
    const iw = W - m.l - m.r, ih = H - m.t - m.b;
    const x = t => m.l + t / DAY * iw;
    const y = v => m.t + ih - v / yMax * ih;
    const NS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("width", W); svg.setAttribute("height", H); svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.setAttribute("role", "img"); svg.setAttribute("aria-label", label + " Use left and right arrow keys to read values.");
    svg.setAttribute("tabindex", "0");
    const el = (tag, attrs, text) => {
      const n = document.createElementNS(NS, tag);
      for (const k in attrs) {
        const v = String(attrs[k]);
        if (v.startsWith("var(")) n.style.setProperty(k, v); else n.setAttribute(k, v);
      }
      if (text != null) n.textContent = text;
      svg.append(n); return n;
    };
    const txt = { fill: "var(--muted)", "font-size": 11, "font-family": "var(--mono)" };

    for (const [a, b, lab] of BANDS) {
      el("rect", { x: x(a), y: m.t, width: x(b) - x(a), height: ih, fill: "var(--band)" });
      el("text", { ...txt, x: x(a) + 2, y: m.t - 14 }, lab);
    }
    for (const v of yTicks) {
      el("line", { x1: m.l, x2: m.l + iw, y1: y(v), y2: y(v), stroke: v === 0 ? "var(--axis)" : "var(--rule)", "stroke-width": 1 });
      el("text", { ...txt, x: m.l - 6, y: y(v) + 4, "text-anchor": "end" }, yFmt(v));
    }
    [[0, "0"], [300, "5 min"], [600, "10 min"], [900, "15 min"], [1200, "20 min"]].forEach(([t, lab], i, arr) => {
      el("text", { ...txt, x: x(t), y: H - 6, "text-anchor": i === 0 ? "start" : i === arr.length - 1 ? "end" : "middle" }, lab);
    });
    for (const [t] of failures) {
      el("path", { d: `M${x(t) - 3.5},${m.t - 7} L${x(t) + 3.5},${m.t - 7} L${x(t)},${m.t - 1} Z`, fill: "var(--muted)" });
    }
    const pts = values.map((v, i) => [x(i * BUCKET + BUCKET / 2), y(v)]);
    const line = pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + "," + p[1].toFixed(1)).join("");
    el("path", { d: `${line}L${pts[pts.length - 1][0].toFixed(1)},${y(0)}L${pts[0][0].toFixed(1)},${y(0)}Z`, fill: "var(--series-wash)" });
    el("path", { d: line, fill: "none", stroke: "var(--series)", "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" });

    const cross = el("line", { y1: m.t, y2: m.t + ih, stroke: "var(--ink-2)", "stroke-width": 1, visibility: "hidden" });
    const dot = el("circle", { r: 4.5, fill: "var(--series)", stroke: "var(--surface)", "stroke-width": 2, visibility: "hidden" });
    const hit = el("rect", { x: m.l, y: 0, width: iw, height: H, fill: "transparent" });

    function set(i, cx, cy) {
      active = i;
      const [px, py] = pts[i];
      cross.setAttribute("x1", px); cross.setAttribute("x2", px); cross.setAttribute("visibility", "visible");
      dot.setAttribute("cx", px); dot.setAttribute("cy", py); dot.setAttribute("visibility", "visible");
      const v = values[i];
      const title = `${i * BUCKET}–${(i + 1) * BUCKET} s`;
      const rows = isServers
        ? [[String(v), "servers serving", true]]
        : [[fmtPct(v, 1), "of requests served", true], [String(d.servers_timeline[i]), "servers serving"]];
      if (cx == null) { const r = svg.getBoundingClientRect(); cx = r.left + px; cy = r.top + py; }
      showTip(cx, cy, title, rows);
    }
    function clear() { active = null; cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); hideTip(); }
    const idxAt = clientX => { const r = svg.getBoundingClientRect(); return Math.max(0, Math.min(values.length - 1, Math.floor((clientX - r.left - m.l) / iw * values.length))); };
    hit.addEventListener("pointermove", e => set(idxAt(e.clientX), e.clientX, e.clientY));
    hit.addEventListener("pointerleave", clear);
    svg.addEventListener("focus", () => set(active ?? values.indexOf(Math.min(...values))));
    svg.addEventListener("blur", clear);
    svg.addEventListener("keydown", e => {
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      e.preventDefault();
      set(Math.max(0, Math.min(values.length - 1, (active ?? 0) + (e.key === "ArrowRight" ? 1 : -1))));
    });
    host.replaceChildren(svg);
  }
  draw();
  let lastW = host.clientWidth;
  new ResizeObserver(() => { if (host.clientWidth !== lastW) { lastW = host.clientWidth; draw(); } }).observe(host);
}
