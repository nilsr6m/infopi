const regions = new Map();
const cards = new Map();
const posOf  = new Map();

function setupRegions() {
  document.querySelectorAll(".region").forEach(el => {
    const pos = el.dataset.pos;
    if (pos) regions.set(pos, el);
  });
}
setupRegions();

function ensureCard(id) {
  let el = cards.get(id);
  if (!el) {
    el = document.createElement("div");
    el.className = "card";
    el.dataset.id = id;
    cards.set(id, el);
  }
  return el;
}

function placeCard(id) {
  const pos = posOf.get(id) || "middle_center";
  if (pos === "fullscreen_below" || pos === "fullscreen_above") return;
  const region = regions.get(pos) || regions.get("middle_center");
  const el = cards.get(id);
  if (!el || !region) return;
  if (el.parentElement !== region) region.appendChild(el);
}

function setLayer(pos, html) {
  const target = document.getElementById(pos === "fullscreen_above" ? "fullscreen_above" : "fullscreen_below");
  if (target) target.innerHTML = html;
}

function updateCard(id, html) {
  const pos = posOf.get(id) || "middle_center";
  if (pos === "fullscreen_below" || pos === "fullscreen_above") {
    setLayer(pos, html);
    return;
  }
  const el = ensureCard(id);
  const tmp = document.createElement("div");
  tmp.innerHTML = html.trim();
  const incoming = tmp.firstElementChild;
  if (incoming) {
    incoming.dataset.id = id;
    el.replaceWith(incoming);
    cards.set(id, incoming);
    placeCard(id);
  }
}

function connect() {
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${scheme}://${location.host}/ws`);

  ws.addEventListener("message", ev => {
    try {
      const msg = JSON.parse(ev.data);
      if (msg.type === "init") {
        Object.entries(msg.positions || {}).forEach(([id, pos]) => posOf.set(id, pos));
        (msg.widgets || []).forEach(w => updateCard(w.widget, w.html));
      } else if (msg.type === "update") {
        updateCard(msg.widget, msg.html);
      }
    } catch (e) { console.error(e); }
  });

  ws.addEventListener("close", () => setTimeout(connect, 1500));
  ws.addEventListener("error", () => ws.close());
}
connect();