const $ = id => document.getElementById(id);
const NS = "http://www.w3.org/2000/svg";
let period = "1M", filter = "All", last = null, series = [], year = [], weekEnd, picked, convertRun = 0, historyRun = 0, yearRun = 0, cardRun = 0, timer;
let compareChoice = null;

// localStorage can be blocked (private windows), so never rely on it
const load = (key, fallback) => { try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; } };
const store = (key, value) => { try { localStorage.setItem(key, JSON.stringify(value)); } catch {} };
const list = (key, fallback) => { const v = load(key, fallback); return Array.isArray(v) ? v : fallback; };
let saved = list("saved", [["GBP", "USD"], ["GBP", "EUR"], ["GBP", "INR"]]);
let log = list("log", []);
let watches = list("watches", []);

function money(n) {
  if (n !== 0 && Math.abs(n) < 1) return n.toLocaleString("en-GB", { maximumSignificantDigits: 4 });
  return n.toLocaleString("en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
const rateText = n => n.toLocaleString("en-GB", { maximumSignificantDigits: 6 });
const niceDate = d => new Date(d + "T00:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });

async function api(path, params) {
  let response;
  try { response = await fetch(path + (params ? "?" + new URLSearchParams(params) : "")); }
  catch { throw new Error("Can't reach the server. Check your connection."); }
  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) throw new Error(data?.error || "Something went wrong. Try again.");
  return data;
}

function el(tag, text, parent) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  parent?.append(node);
  return node;
}

async function convert(record = false) {
  const run = ++convertRun, from = $("from").value, to = $("to").value, amount = $("amount").value;
  if (!from) return;
  try {
    const [data, others] = await Promise.all([
      api("/api/convert", { amount, from, to }), api("/api/overview", { amount, from })]);
    if (run !== convertRun) return;          // a newer request has replaced this one
    last = data;
    $("result").textContent = money(data.result);
    $("rate").className = "";
    $("rate").textContent = `1 ${from} = ${rateText(data.rate)} ${to}. ` +
      (data.stale ? `Service unreachable, showing older rates from ${data.updated}.` : `Rates dated ${data.updated}.`);
    $("overview-title").textContent = `${money(data.amount)} ${from} in other currencies`;
    $("overview").replaceChildren();
    for (const row of others) {
      const li = el("li", undefined, $("overview"));
      el("span", nameOf(row.to), li);
      el("b", `${money(row.result)} ${row.to}`, li);
    }
    if (record) {
      log = [{ time: Date.now(), amount: data.amount, from, to, rate: data.rate, result: data.result }, ...log].slice(0, 100);
      store("log", log);
      drawLog();
    }
  } catch (error) {
    if (run !== convertRun) return;
    last = null;
    $("result").textContent = "–";
    $("rate").className = "error";
    $("rate").textContent = error.message;
    $("overview").replaceChildren();
  }
}

function usePair(from, to, amount) {
  if (!currencyNames[from] || !currencyNames[to]) return;
  $("from").value = from;
  $("to").value = to;
  if (amount !== undefined) $("amount").value = amount;
  update();
}

const when = t => new Date(t).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

function visibleLog() {
  const midnight = new Date().setHours(0, 0, 0, 0);
  const since = filter === "Today" ? midnight : filter === "Last 7 days" ? midnight - 6 * 864e5 : 0;
  return log.filter(r => r.time >= since);
}

function drawLog() {
  $("log").replaceChildren();
  const rows = visibleLog();
  for (const r of rows) {
    const tr = el("tr", undefined, $("log"));
    const first = el("td", undefined, tr);
    el("button", `${r.from} to ${r.to}`, first).onclick = () => usePair(r.from, r.to, r.amount);
    el("td", money(r.amount), tr);
    el("td", rateText(r.rate), tr);
    el("td", `${money(r.result)} ${r.to}`, tr);
    el("td", when(r.time), tr);
    const remove = el("button", "Remove", el("td", undefined, tr));
    remove.onclick = () => { log.splice(log.indexOf(r), 1); store("log", log); drawLog(); };
  }
  $("log-empty").textContent = rows.length ? "" : "No conversions here yet. Press “Convert and record” to add one.";
  $("export").disabled = !rows.length;
  $("clear").disabled = !log.length;
}

function drawSaved() {
  $("saved").replaceChildren();
  saved.forEach(([from, to], i) => {
    const li = el("li", undefined, $("saved"));
    el("button", `${from} to ${to}`, li).onclick = () => usePair(from, to);
    const remove = el("button", "Remove", li);
    remove.setAttribute("aria-label", `Remove ${from} to ${to}`);
    remove.onclick = () => { saved.splice(i, 1); store("saved", saved); drawSaved(); drawCards(); };
  });
  if (!saved.length) el("p", "Save a pair to reach it in one click.", $("saved")).className = "empty";
}

// ---- the three rate cards: your first saved pairs, topped up with popular ones
function markCards() {
  for (const card of $("cards").children) card.setAttribute("aria-pressed", card.dataset.pair === `${$("from").value},${$("to").value}`);
}

async function drawCards() {
  const run = ++cardRun;
  const pairs = [...saved, ["GBP", "USD"], ["GBP", "EUR"], ["GBP", "INR"]]
    .filter((p, i, all) => currencyNames[p[0]] && currencyNames[p[1]] && all.findIndex(q => q.join() === p.join()) === i).slice(0, 3);
  $("cards").replaceChildren();
  for (const [from, to] of pairs) {
    const card = el("button", undefined, $("cards"));
    card.className = "card";
    card.dataset.pair = `${from},${to}`;
    card.onclick = () => usePair(from, to);
    el("strong", `${from} to ${to}`, card);
    const value = el("b", "…", card);
    const spark = shape("svg", { viewBox: "0 0 100 34", preserveAspectRatio: "none", "aria-hidden": "true" }, card);
    const note = el("small", "Last month", card);
    api("/api/convert", { amount: 1, from, to })
      .then(d => { if (run === cardRun) value.textContent = `1 : ${rateText(d.rate)}`; })
      .catch(() => { value.textContent = "Unavailable"; });
    api("/api/history", { from, to, range: "1M" }).then(points => {
      if (run !== cardRun || points.length < 2) { note.textContent = "No chart for this pair"; return; }
      const rates = points.map(p => p.rate), low = Math.min(...rates), span = Math.max(...rates) - low || 1;
      const xy = rates.map((r, i) => [i / (rates.length - 1) * 100, 31 - (r - low) / span * 28]);
      shape("path", { d: curve(xy), "vector-effect": "non-scaling-stroke" }, spark);
      const change = (rates.at(-1) / rates[0] - 1) * 100;
      note.textContent = `${change >= 0 ? "▲" : "▼"} ${Math.abs(change).toFixed(2)}% in a month`;
    }).catch(() => { note.textContent = "No chart right now"; });
  }
  markCards();
}

// ---- rate by date: a one week strip over the past year
const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const shift = (d, days) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + days, 12);

function drawDays() {
  const today = shift(new Date(), 0), oldest = shift(today, -364);
  $("month").textContent = weekEnd.toLocaleDateString("en-GB", { month: "long", year: "numeric" });
  $("days").replaceChildren();
  for (let i = -6; i <= 0; i++) {
    const day = shift(weekEnd, i), key = iso(day);
    const button = el("button", day.toLocaleDateString("en-GB", { weekday: "short" }), $("days"));
    el("b", String(day.getDate()), button);
    button.setAttribute("aria-pressed", key === picked);
    button.setAttribute("aria-label", niceDate(key));
    button.disabled = day < oldest;
    button.onclick = () => { picked = key; drawDays(); };
  }
  $("prev").disabled = shift(weekEnd, -7) < oldest;
  $("next").disabled = iso(weekEnd) >= iso(today);
  const point = year.filter(p => p.date <= picked).at(-1);
  $("day-rate").textContent = point
    ? `1 ${$("from").value} = ${rateText(point.rate)} ${$("to").value} on ${niceDate(point.date)}`
    : `No rate available for ${niceDate(picked)}.`;
}

async function loadYear() {
  const run = ++yearRun;
  year = [];
  drawDays();
  try {
    const data = await api("/api/history", { from: $("from").value, to: $("to").value, range: "1Y" });
    if (run === yearRun) { year = data; drawDays(); }
  } catch (error) { if (run === yearRun) $("day-rate").textContent = error.message; }
}

// ---- rate watch
function drawWatches() {
  $("watches").replaceChildren();
  watches.forEach((w, i) => {
    const li = el("li", undefined, $("watches"));
    el("span", `${w.from} to ${w.to} ${w.direction} ${rateText(w.target)}`, li);
    el("span", w.reached ? "Reached" : "Waiting", li).className = w.reached ? "badge hit" : "badge";
    const remove = el("button", "✕", li);
    remove.setAttribute("aria-label", "Remove watch");
    remove.onclick = () => { watches.splice(i, 1); store("watches", watches); drawWatches(); };
  });
}

async function checkWatches() {
  await Promise.all(watches.map(async w => {
    try {
      const { rate } = await api("/api/convert", { amount: 1, from: w.from, to: w.to });
      w.reached = w.direction === "above" ? rate >= w.target : rate <= w.target;
    } catch {}
  }));
  store("watches", watches);
  drawWatches();
}

// ---- main chart
async function loadHistory() {
  const run = ++historyRun, from = $("from").value, to = $("to").value;
  let other = compareChoice ?? ["EUR", "USD", "JPY"].find(c => c !== from && c !== to);
  if (other === from || other === to || !currencyNames[other]) other = "";
  $("compare").value = other;
  $("chart-title").textContent = `${from} exchange rate overview`;
  series = [];
  $("change").textContent = "";
  $("legend").replaceChildren();
  $("table-wrap").hidden = true;
  $("chart").replaceChildren(el("p", "Loading…"));
  let message = "", main = [], extra = [];
  try {
    [main, extra] = await Promise.all([
      api("/api/history", { from, to, range: period }),
      other ? api("/api/history", { from, to: other, range: period }).catch(() => []) : []]);
    if (main.length < 2) message = from === to ? "Choose two different currencies to see a chart." : "There's no history for this pair and range.";
  } catch (error) { message = error.message; }
  if (run !== historyRun) return;
  if (message) { $("chart").replaceChildren(el("p", message)); $("chart").firstChild.className = "empty"; return; }
  series = [{ name: `${from} to ${to}`, colour: "#4a4ad9", points: main }];
  if (extra.length > 1) series.push({ name: `${from} to ${other}`, colour: "#0f93d6", points: extra });
  const change = (main.at(-1).rate / main[0].rate - 1) * 100;
  $("change").textContent = `${from} to ${to}: ${change >= 0 ? "▲ up" : "▼ down"} ${Math.abs(change).toFixed(2)}% since ${niceDate(main[0].date)}` +
    (series.length > 1 ? ". Lines show % change." : other ? `. No history for ${other}.` : "");
  if (series.length > 1) for (const s of series) el("span", s.name, $("legend")).style.setProperty("--c", s.colour);
  $("table-wrap").hidden = false;
  $("rows").replaceChildren();
  for (const p of [...main].reverse()) {
    const tr = el("tr", undefined, $("rows"));
    el("td", niceDate(p.date), tr);
    el("td", rateText(p.rate), tr);
  }
  drawChart();
}

function shape(tag, attrs, parent) {
  const node = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  parent.append(node);
  return node;
}

// smooth line that never overshoots the real values
function curve(p) {
  const slope = p.slice(1).map((q, i) => (q[1] - p[i][1]) / (q[0] - p[i][0] || 1));
  const m = p.map((_, i) => {
    const a = slope[i - 1], b = slope[i];
    if (a === undefined) return b;
    if (b === undefined) return a;
    return a * b <= 0 ? 0 : 2 * a * b / (a + b);
  });
  return p.slice(1).reduce((d, q, i) => {
    const h = (q[0] - p[i][0]) / 3;
    return `${d}C${p[i][0] + h} ${p[i][1] + m[i] * h} ${q[0] - h} ${q[1] - m[i + 1] * h} ${q[0]} ${q[1]}`;
  }, `M${p[0][0]} ${p[0][1]}`);
}

function drawChart() {
  if (!series.length) return;
  const box = $("chart");
  box.replaceChildren();
  const W = box.clientWidth, H = 290, left = 56, right = 10, top = 30, bottom = 28;
  const percent = series.length > 1;
  const lines = series.map(s => ({ ...s, values: s.points.map(p => percent ? (p.rate / s.points[0].rate - 1) * 100 : p.rate), times: s.points.map(p => Date.parse(p.date)) }));
  const all = lines.flatMap(l => l.values), times = lines.flatMap(l => l.times);
  let low = Math.min(...all), high = Math.max(...all);
  const pad = (high - low) * .1 || Math.abs(high) * .01 || 1;
  low -= pad; high += pad;
  const start = Math.min(...times), end = Math.max(...times);
  const x = t => left + (t - start) / (end - start || 1) * (W - left - right);
  const y = v => top + (high - v) / (high - low) * (H - top - bottom);
  const label = v => percent ? `${v >= .005 ? "+" : ""}${(Math.abs(v) < .005 ? 0 : v).toFixed(2)}%` : rateText(v);
  const svg = shape("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", tabindex: 0,
    "aria-label": `${$("chart-title").textContent}. Use left and right arrow keys to read values.` }, box);
  for (let i = 0; i < 5; i++) {
    const v = low + (high - low) * i / 4;
    shape("line", { x1: left, x2: W - right, y1: y(v), y2: y(v), stroke: "#e8e8f2" }, svg);
    shape("text", { x: 0, y: y(v) + 4 }, svg).textContent = percent ? label(v) : v.toLocaleString("en-GB", { maximumSignificantDigits: 4 });
  }
  for (const l of lines) {
    l.xy = l.values.map((v, i) => [x(l.times[i]), y(v)]);
    const d = curve(l.xy);
    shape("path", { d: `${d}L${l.xy.at(-1)[0]} ${H - bottom}L${l.xy[0][0]} ${H - bottom}Z`, fill: l.colour, opacity: .09 }, svg);
    shape("path", { d, fill: "none", stroke: l.colour, "stroke-width": 2 }, svg);
  }
  shape("text", { x: left, y: H - 6 }, svg).textContent = niceDate(iso(new Date(start)));
  shape("text", { x: W - right, y: H - 6, "text-anchor": "end" }, svg).textContent = niceDate(iso(new Date(end)));
  const cross = shape("line", { y1: top, y2: H - bottom, stroke: "#191953", opacity: 0 }, svg);
  const dots = lines.map(l => shape("circle", { r: 5, fill: l.colour, stroke: "#fff", "stroke-width": 2, opacity: 0 }, svg));
  const tip = el("div", "", box);
  tip.className = "tip"; tip.hidden = true;
  const main = lines[0];
  const nearest = (values, target) => values.reduce((best, v, i) => Math.abs(v - target) < Math.abs(values[best] - target) ? i : best, 0);
  let at = main.xy.length - 1;
  const show = i => {
    at = Math.max(0, Math.min(main.xy.length - 1, i));
    const px = main.xy[at][0];
    cross.setAttribute("x1", px); cross.setAttribute("x2", px); cross.setAttribute("opacity", .3);
    const text = [niceDate(main.points[at].date)];
    lines.forEach((l, n) => {
      const j = nearest(l.times, main.times[at]);
      dots[n].setAttribute("cx", l.xy[j][0]); dots[n].setAttribute("cy", l.xy[j][1]); dots[n].setAttribute("opacity", 1);
      text.push(`${l.name}: ${rateText(l.points[j].rate)}${percent ? ` (${label(l.values[j])})` : ""}`);
    });
    tip.textContent = text.join("\n");
    tip.hidden = false;
    tip.style.left = Math.max(0, Math.min(W - tip.offsetWidth, px - tip.offsetWidth / 2)) + "px";
  };
  const hide = () => { tip.hidden = true; cross.setAttribute("opacity", 0); dots.forEach(d => d.setAttribute("opacity", 0)); };
  svg.onpointermove = svg.onpointerdown = e => show(nearest(main.xy.map(p => p[0]), e.clientX - svg.getBoundingClientRect().left));
  svg.onpointerleave = svg.onblur = hide;
  svg.onfocus = () => show(at);
  svg.onkeydown = e => {
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); show(at + (e.key === "ArrowLeft" ? -1 : 1)); }
  };
}

let currencyNames = {};
let intlNames;
try { intlNames = new Intl.DisplayNames(["en-GB"], { type: "currency" }); } catch {}
function nameOf(code) {
  try { return intlNames?.of(code) || currencyNames[code] || code; } catch { return code; }
}

function update() {
  const query = new URLSearchParams({ from: $("from").value, to: $("to").value });
  history.replaceState(null, "", "?" + query + location.hash);      // makes the page link shareable
  picked = iso(new Date());
  weekEnd = shift(new Date(), 0);
  markCards();
  convert();
  loadHistory();
  loadYear();
}

function tabs(box, names, current, choose) {
  box.replaceChildren();
  for (const name of names) {
    const button = el("button", name, box);
    button.type = "button";
    button.setAttribute("aria-pressed", name === current);
    button.onclick = () => {
      for (const b of box.children) b.setAttribute("aria-pressed", b === button);
      choose(name);
    };
  }
}

async function start() {
  tabs($("filters"), ["All", "Today", "Last 7 days"], filter, name => { filter = name; drawLog(); });
  drawSaved();
  drawLog();
  drawWatches();
  let currencies;
  try { currencies = await api("/api/currencies"); }
  catch (error) {
    $("rate").className = "error";
    $("rate").textContent = error.message + " Retrying in a minute.";
    $("result").textContent = "–";
    $("chart").replaceChildren();
    setTimeout(start, 61000);
    return;
  }
  const query = new URLSearchParams(location.search);
  for (const c of currencies) currencyNames[c.code] = c.name;
  const options = () => currencies.map(c => new Option(`${c.code}  ${nameOf(c.code)}`, c.code));
  for (const [id, fallback] of [["from", "GBP"], ["to", "USD"]]) {
    $(id).replaceChildren(...options());
    const wanted = (query.get(id) || "").toUpperCase();
    $(id).value = currencyNames[wanted] ? wanted : fallback;
  }
  $("compare").replaceChildren(new Option("Nothing", ""), ...options());
  $("codes").replaceChildren(...currencies.map(c => new Option(nameOf(c.code), c.code)));
  tabs($("ranges"), ["1W", "1M", "3M", "1Y", "5Y"], period, name => { period = name; loadHistory(); });
  drawCards();
  update();
  checkWatches();
  setInterval(checkWatches, 10 * 60 * 1000);
}

$("form").onsubmit = e => { e.preventDefault(); clearTimeout(timer); convert(true); };
$("amount").oninput = () => { clearTimeout(timer); last = null; timer = setTimeout(convert, 350); };
$("from").onchange = $("to").onchange = update;
$("compare").onchange = () => { compareChoice = $("compare").value; loadHistory(); };
$("swap").onclick = () => usePair($("to").value, $("from").value);
$("save").onclick = () => {
  const pair = [$("from").value, $("to").value];
  if (!pair[0]) return;
  saved = [pair, ...saved.filter(p => p.join() !== pair.join())].slice(0, 10);
  store("saved", saved);
  drawSaved();
  drawCards();
};
$("copy").onclick = async () => {
  if (!last) return;
  try {
    await navigator.clipboard.writeText(`${money(last.amount)} ${last.from} = ${money(last.result)} ${last.to}`);
    $("copy").textContent = "Copied";
  } catch { $("copy").textContent = "Couldn't copy"; }
  setTimeout(() => $("copy").textContent = "Copy result", 1500);
};
$("search-form").onsubmit = e => {
  e.preventDefault();
  const text = $("search").value.trim().toLowerCase();
  if (!text) return;
  const code = Object.keys(currencyNames).find(c => c.toLowerCase() === text) ||
               Object.keys(currencyNames).find(c => nameOf(c).toLowerCase().includes(text));
  $("search").setCustomValidity(code ? "" : "No currency matches that");
  if (!code) return $("search").reportValidity();
  usePair($("from").value, code);
  $("converter").scrollIntoView();
};
$("search").oninput = () => $("search").setCustomValidity("");
$("prev").onclick = () => { weekEnd = shift(weekEnd, -7); picked = iso(weekEnd); drawDays(); };
$("next").onclick = () => { weekEnd = shift(weekEnd, 7); if (weekEnd > shift(new Date(), 0)) weekEnd = shift(new Date(), 0); picked = iso(weekEnd); drawDays(); };
$("export").onclick = () => {
  const rows = [["When", "From", "To", "Amount", "Exchange rate", "Total"],
    ...visibleLog().map(r => [new Date(r.time).toISOString(), r.from, r.to, r.amount, r.rate, r.result])];
  const link = el("a");
  link.href = URL.createObjectURL(new Blob([rows.map(r => r.map(v => `"${String(v).replaceAll('"', '""')}"`).join(",")).join("\r\n")], { type: "text/csv" }));
  link.download = "rateshift-history.csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};
$("clear").onclick = () => { if (confirm("Clear your whole conversion history?")) { log = []; store("log", log); drawLog(); } };
$("watch-form").onsubmit = e => {
  e.preventDefault();
  const target = Number($("target").value.replaceAll(",", ""));
  const from = $("from").value, to = $("to").value;
  const problem = !from ? "Rates are still loading." : from === to ? "Choose two different currencies." :
    !(target > 0 && Number.isFinite(target)) ? "Enter a target rate above zero." : watches.length >= 10 ? "Remove a watch first (10 maximum)." : "";
  $("watch-error").textContent = problem;
  if (problem) return;
  watches.push({ from, to, direction: $("direction").value, target, reached: false });
  $("target").value = "";
  checkWatches();
};
let resize;
window.onresize = () => { clearTimeout(resize); resize = setTimeout(drawChart, 150); };
start();
