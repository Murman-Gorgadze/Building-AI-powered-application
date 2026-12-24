// FanReserve's page. Everything from the server is put in with textContent, never as HTML.
const $ = id => document.getElementById(id);
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text != null) e.textContent = text; if (cls) e.className = cls; return e; };
const HEADERS = { "X-FanReserve": "1", "Content-Type": "application/json" };
const DOWN = "FanReserve's server did not answer. Is it still running?";
let session = sessionStorage.getItem("session");
if (!session) sessionStorage.setItem("session", session = crypto.randomUUID());   // one conversation per tab

async function call(method, path, body) {
  let r;
  try { r = await fetch(path, { method, headers: HEADERS, body: body && JSON.stringify(body) }); }
  catch { throw new Error(DOWN); }
  const data = await r.json();
  if (!r.ok) throw new Error(data.error);
  return data;
}

async function loadEvents() {
  try {
    const d = await call("GET", "/events");
    $("who").textContent = `Signed in as ${d.operator} (a stand-in, there is no real sign-in yet)`;
    $("asof").textContent = `Made-up events, with sales as of ${d.as_of}.`;
    $("events").replaceChildren(...d.events.map(e => {
      const tr = el("tr"), name = el("td", e.event_id), why = el("td");
      name.append(el("small", `${e.category}, tier ${e.tier}`));
      why.append(el("span", e.action, e.action), el("small", `score ${e.score}: ${e.reasons.join(", ")}`));
      tr.append(name, el("td", e.day), el("td", `${e.sold_pct}%`, "n"), why,
        el("td", e.seats ? e.seats.toLocaleString("en") : "0", "n"), el("td", e.held ? `${e.held.toLocaleString("en")} held` : "none", e.held ? "ok" : "quiet"));
      return tr;
    }));
  } catch (err) { $("asof").textContent = err.message; }
}

async function loadMemory() {
  try {
    const m = await call("GET", "/me/memory");
    const list = el("ul");
    list.append(el("li", m.watching.length ? `Watching ${m.watching.join(", ")}. Kept for ${m.watching_kept_days} days.` : "No watched events."),
      el("li", m.turns.length ? `${m.turns.length} messages from your conversations. Kept for ${m.turns_kept_hours} hours.` : "No conversation."));
    $("memory").replaceChildren(list);
  } catch (err) { $("memory").replaceChildren(el("p", err.message, "bad")); }
}

$("plan-form").onsubmit = async ev => {
  ev.preventDefault();
  const button = ev.submitter || ev.target.querySelector("button");
  button.disabled = true;
  $("plan").replaceChildren(el("p", "Checking the events. This can take a minute or more.", "quiet"));
  try { showPlan(await call("POST", "/plan", { goal: $("goal").value })); }
  catch (err) { $("plan").replaceChildren(el("p", err.message, "bad")); }
  button.disabled = false;
};

function showPlan(plan) {
  const text = el("p", plan.text, "a");
  if (!plan.proposed.length) return $("plan").replaceChildren(text);
  const card = el("form", null, "waiting");
  card.append(el("h3", "Nothing is held yet. Your decision:"));
  for (const a of plan.proposed) {
    const label = el("label"), box = el("input");
    box.type = "checkbox"; box.value = a.id;                    // not ticked: a yes is something you do
    label.append(box, el("span", a.summary)); card.append(label);
  }
  const yes = el("button", "Tick a hold to place it");
  yes.disabled = true;
  const ids = () => [...card.querySelectorAll("input:checked")].map(b => b.value);
  card.onchange = () => { const n = ids().length; yes.disabled = !n; yes.textContent = n ? `Place ${n} hold${n === 1 ? "" : "s"}` : "Tick a hold to place it"; };
  card.append(yes, el("p", `The plan is good for ${plan.minutes} minutes and can be used once.`, "quiet"));
  card.onsubmit = async ev => {
    ev.preventDefault(); yes.disabled = true;
    let lines;
    try {
      const d = await call("POST", "/plan/confirm", { approve: ids() });
      lines = d.results.map(r => el("p", r.ok ? `Held: ${r.seats.toLocaleString("en")} seats for ${r.event_id}.` : `Not held: ${r.error}`, r.ok ? "ok" : "bad"));
    } catch (err) { lines = [el("p", err.message, "bad")]; }
    card.replaceWith(...lines); loadEvents();
  };
  $("plan").replaceChildren(card, text);
}

$("ask-form").onsubmit = async ev => {
  ev.preventDefault();
  const button = ev.target.querySelector("button"), question = $("question").value, chat = $("chat");
  button.disabled = true; $("question").value = "";
  const answer = el("p", "Thinking…", "a quiet");
  chat.append(el("p", question, "q"), answer);
  const down = () => { chat.scrollTop = chat.scrollHeight; };
  down();
  let done = false, first = true;
  try {
    const r = await fetch("/ask", { method: "POST", headers: HEADERS, body: JSON.stringify({ question, session }) });
    if (!r.ok) throw new Error((await r.json()).error);
    const reader = r.body.getReader(), decoder = new TextDecoder();
    let buffer = "";
    for (;;) {
      const { value, done: end } = await reader.read();
      if (end) break;
      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split("\n\n"); buffer = events.pop();
      for (const e of events) {
        const [kind, data] = e.split("\n"), d = JSON.parse(data.slice(6));
        if (kind === "event: token") {
          if (first) { answer.textContent = ""; answer.className = "a"; first = false; }
          answer.textContent += d.text;
        } else {
          done = true; answer.className = d.status === "answered" ? "a" : "a bad"; answer.textContent = d.text;
          const used = d.tools.filter(t => t.ok).map(t => t.tool);
          if (used.length) answer.after(el("p", `Checked with ${[...new Set(used)].join(", ")}`, "quiet"));
        }
        down();
      }
    }
    if (!done) throw new Error("The answer was cut off. Ask again.");
  } catch (err) { answer.className = "a bad"; answer.textContent = err instanceof TypeError ? DOWN : err.message; }
  button.disabled = false; $("question").focus(); loadMemory();
};

$("forget").onclick = async () => {
  try {
    const { deleted } = await call("DELETE", "/me/memory");
    $("forgot").textContent = `Deleted. Watched events: ${deleted.watching}, messages: ${deleted.turns}.`;
    $("chat").replaceChildren();
  } catch (err) { $("forgot").textContent = err.message; }
  loadMemory();
};

loadEvents(); loadMemory();
