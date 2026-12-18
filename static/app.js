"use strict";
const $ = id => document.getElementById(id);
// Recipe and chatbot text comes from outside, so it is only ever inserted as text, never as HTML.
const el = (tag, text, className) => {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (className) e.className = className;
  return e;
};
const button = (text, className, action) => { const b = el("button", text, className); b.type = "button"; b.onclick = action; return b; };

let recipe = null, step = 0;             // the open recipe, on the Cook page
let inPot = null;
let afterChange = async () => {};        // what a page does when the pantry or equipment changes
const talk = [];
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const scrollToward = (target, block = "start") => target.scrollIntoView({block, behavior: calm.matches ? "auto" : "smooth"});

async function api(path, method = "GET", data) {
  let reply, answer;
  try {
    reply = await fetch("/api/" + path, data === undefined ? {method}
      : {method, headers: {"Content-Type": "application/json"}, body: JSON.stringify(data)});
    answer = await reply.json();
  } catch {
    throw Error(reply ? "The chef could not do that." : "The chef did not answer. Check that app.py is running.");
  }
  if (!reply.ok) throw Error(answer.error);
  return answer;
}
const say = text => { $("message").textContent = text; };
const count = (n, one, many) => n === 1 ? `1 ${one}` : `${n} ${many}`;
const duration = (minutes, estimated) => (estimated ? "about " : "")
  + [minutes >= 60 && `${Math.floor(minutes / 60)} h`, minutes % 60 && `${minutes % 60} min`].filter(Boolean).join(" ");
const attempt = action => (say(""), action()).catch(error => say(error.message));

// ---- dishes with their photo ----
function dishPhoto(photo) {
  const frame = el("span", undefined, "photo");
  if (!photo) {                          // better no photo than one of another dish
    frame.classList.add("none");
    frame.append(el("span", "No photo yet"));
    return frame;
  }
  const image = el("img");
  image.alt = photo.similar ? `A similar dish: ${photo.kind}` : `A typical ${photo.kind}`; image.loading = "lazy"; image.src = photo.image.replace("/960px-", "/500px-");
  image.onerror = () => frame.replaceWith(dishPhoto(null));
  frame.append(image);
  if (photo.similar) frame.append(el("em", `Similar dish: ${photo.kind}`));
  return frame;
}
function dishCard(dish, {servings} = {}) {  // an object, because map(dishCard) also passes the position
  const item = el("li"), link = el("a");
  link.href = `/cook?recipe=${dish.id}${servings ? `&servings=${servings}` : ""}`;
  link.dataset.id = dish.id;
  const facts = [duration(dish.minutes, dish.estimated), dish.diet, dish.need_count && `you have ${dish.have_count} of ${dish.need_count}`,
    dish.missing_equipment?.length && `needs ${dish.missing_equipment.join(", ")}`].filter(Boolean).join(", ");
  link.append(dishPhoto(dish.photo), el("strong", dish.title), el("small", facts[0].toUpperCase() + facts.slice(1)));
  item.append(link);
  return item;
}

// ---- the saved kitchen ----
const COLOURS = {red: /tomato|chil+i|pepper|beet|apple|strawberr|meat|beef|mutton|prawn/,
  green: /spinach|palak|pea|bean|coriander|cilantro|mint|cabbage|okra|lettuce|basil|cucumber|lime|broccoli|avocado/,
  pink: /onion|shallot|brinjal|eggplant|aubergine|grape|plum|radish|salmon/};
function showKitchen(state) {
  $("pantry")?.replaceChildren(...state.pantry.map(name => {
    const colour = Object.keys(COLOURS).find(key => COLOURS[key].test(name)) ?? "";
    const item = el("li", name, colour + (inPot && !inPot.has(name) ? " dropped" : ""));
    const remove = button("×", "", () => changeFood("pantry", "DELETE", {name}));
    remove.setAttribute("aria-label", `Remove ${name}`);
    item.append(remove);
    return item;
  }));
  inPot = new Set(state.pantry);
  if ($("recommend")) $("recommend").disabled = !state.pantry.length;
  if ($("pantry-count")) $("pantry-count").textContent = state.pantry.length
    ? `You have ${count(state.pantry.length, "ingredient", "ingredients")}.` : "Nothing here yet. Add what is in your kitchen.";

  $("shopping-count").textContent = state.shopping.length ? `(${state.shopping.length})` : "";
  $("shopping").replaceChildren(...state.shopping.map(({id, name, amount, dish}) => {
    const item = el("li"), text = el("div", [amount, name].filter(Boolean).join(" "));
    if (dish) text.append(el("small", `for ${dish}`));
    const remove = button("×", "link", () => changeFood(`shopping/${id}`, "DELETE"));
    remove.setAttribute("aria-label", `Remove ${name}`);
    item.append(text, button("Bought", "plain small", () => changeFood(`shopping/${id}/bought`, "POST", {})), remove);
    return item;
  }));
  if (!state.shopping.length) $("shopping").append(el("li", "Nothing to buy. Open a recipe to add what is missing."));

  $("equipment").replaceChildren(...state.equipment.map(({name, have}) => {
    const box = el("input"), label = el("label");
    box.type = "checkbox"; box.checked = have;
    box.onchange = () => changeFood("equipment", "POST", {name, have: box.checked});
    label.append(box, el("span", name));
    return label;
  }));

  if (!$("cooking")) return;
  $("cooking").hidden = !state.cooking.length;
  $("cooking").replaceChildren(el("span", "Continue cooking"), ...state.cooking.map(dish => {
    const link = el("a", `${dish.title}, step ${dish.step + 1} of ${dish.total}`, "plain small");
    link.href = `/cook?recipe=${dish.recipe_id}`;
    return link;
  }));
}
// Pantry and equipment changes also change what the open recipe is missing.
const changeFood = (path, method, data) => attempt(async () => {
  showKitchen(await api(path, method, data));
  await afterChange();
});

if ($("add-pantry")) $("add-pantry").onsubmit = async event => {
  event.preventDefault();
  const items = $("pantry-input").value;
  $("pantry-input").value = "";
  await changeFood("pantry", "POST", {items});
  $("pantry-input").focus();
};
// On the other pages this button leads to the suggestions on the Cook page.
if ($("recommend")) $("recommend").onclick = () => { location.href = "/cook?from=pantry"; };
$("add-shopping").onsubmit = event => {
  event.preventDefault();
  attempt(async () => {
    showKitchen(await api("shopping", "POST", {items: [{name: $("shopping-input").value}]}));
    $("shopping-input").value = "";
  });
};

// ---- side panel ----
const PANELS = {shopping: "Shopping list", equipment: "Equipment", chat: "Ask CookMate"};
let openedBy = null;
function showPanel(name) {
  if ($("panel").hidden) openedBy = document.activeElement;
  $("panel").hidden = false;
  $("panel-title").textContent = PANELS[name];
  if (name === "chat") api("chat/wake", "POST", {}).catch(() => {});   // loading the language model takes a while
  for (const key in PANELS) $("panel-" + key).hidden = key !== name;
  (name === "chat" ? $("chat-input") : $("panel-title")).focus();
}
function closePanel() { $("panel").hidden = true; openedBy?.focus(); }
document.querySelectorAll("[data-panel]").forEach(b => b.onclick = () => showPanel(b.dataset.panel));
$("close-panel").onclick = closePanel;
document.onkeydown = event => { if (event.key === "Escape" && !$("panel").hidden) closePanel(); };

// ---- chatbot ----
function bubble(text, className) {
  const b = el("div", text, className);
  $("chat").append(b);
  b.scrollIntoView({block: "nearest"});
  return b;
}
async function sendChat(message) {
  const send = $("send").querySelector("button");
  if (send.disabled) return;
  send.disabled = true;
  bubble(message, "me");
  const wait = bubble("Thinking…");
  try {
    const answer = await api("chat", "POST", {message, history: talk.slice(-10), recipe_id: recipe?.id ?? null, step});
    wait.textContent = answer.reply;
    talk.push({who: "Person", text: message}, {who: "Chef", text: answer.reply});
    const extras = el("span");
    extras.append(...answer.dishes.map(dish => button(`Find ${dish}`, "plain small", () => { location.href = "/cook?q=" + encodeURIComponent(dish); })));
    if (answer.shopping.length) extras.append(button(`Add to shopping list: ${answer.shopping.join(", ")}`, "plain small", () =>
      attempt(async () => { showKitchen(await api("shopping", "POST", {items: answer.shopping.map(name => ({name}))})); showPanel("shopping"); })));
    if (extras.children.length) wait.append(el("br"), extras);
  } catch (error) {
    wait.textContent = error.message;
    wait.className = "problem";
  }
  wait.scrollIntoView({block: "nearest"});
  send.disabled = false;
}
$("send").onsubmit = event => {
  event.preventDefault();
  const message = $("chat-input").value.trim();
  if (!message || $("send").querySelector("button").disabled) return;
  $("chat-input").value = "";
  sendChat(message);
};

// ---- read aloud ----
let reading = null;                      // the button that is reading now
function stopReading() { if (reading) reading.textContent = "Read aloud"; reading = null; speechSynthesis.cancel(); }
function readButton(text) {
  return button("Read aloud", "plain small", event => {
    const mine = reading === event.target;
    stopReading();
    if (mine) return;
    const speech = new SpeechSynthesisUtterance(text), voices = speechSynthesis.getVoices().filter(v => v.lang.startsWith("en"));
    speech.voice = voices.find(v => v.localService) ?? voices[0] ?? null;   // a voice on this computer keeps the text here
    speech.rate = .95;
    reading = event.target; reading.textContent = "Stop reading";
    speech.onend = speech.onerror = () => { if (reading === event.target) stopReading(); };
    speechSynthesis.speak(speech);
  });
}

// ---- timers ---- kept in the browser, so they go on when you open another page
const clock = seconds => [seconds >= 3600 && Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60]
  .filter(n => n !== false).map((n, i) => i ? String(n).padStart(2, "0") : n).join(":");
let timers = [], sound = null, title = document.title;
try { timers = JSON.parse(localStorage.getItem("timers")) ?? []; } catch { /* storage is blocked: timers live as long as the page */ }
function keepTimers(next) {
  timers = next;
  try { localStorage.setItem("timers", JSON.stringify(timers)); } catch { /* same */ }
  showTimers();
}
function startTimer(label, seconds) {
  sound ??= new AudioContext();          // browsers allow sound only after a click, and this is one
  sound.resume();
  keepTimers([...timers, {id: Date.now(), label, end: Date.now() + seconds * 1000}]);
}
function beep() {
  sound ??= new AudioContext();
  if (sound.state !== "running") { sound.resume(); return; }
  for (const at of [0, .25, .5]) {
    const tone = sound.createOscillator(), volume = sound.createGain();
    tone.frequency.value = 880; volume.gain.value = .25;
    tone.connect(volume).connect(sound.destination);
    tone.start(sound.currentTime + at); tone.stop(sound.currentTime + at + .15);
  }
}
function showTimers() {
  let ringing = false;
  const rows = new Map([...$("timers").children].map(row => [+row.dataset.id, row]));
  for (const {id, label, end} of timers) {
    const left = Math.ceil((end - Date.now()) / 1000), done = left <= 0;
    let row = rows.get(id);
    if (!row) {
      row = el("li"); row.dataset.id = id;
      row.append(el("b"), el("span", label), button("+1 min", "plain small", () =>
        keepTimers(timers.map(t => t.id === id ? {...t, end: Math.max(t.end, Date.now()) + 60_000} : t))),
        button("Stop", "plain small", () => keepTimers(timers.filter(t => t.id !== id))));
      $("timers").append(row);
    }
    rows.delete(id);
    row.querySelector("b").textContent = done ? "Time is up" : clock(left);
    if (done && !row.classList.contains("done")) say(`Time is up: ${label}`);
    row.classList.toggle("done", done);
    ringing ||= done;
  }
  rows.forEach(row => { if (row.classList.contains("done")) say(""); row.remove(); });
  if (ringing) beep();
  document.title = ringing ? "Time is up!" : title;
}
setInterval(() => { if (timers.length) showTimers(); }, 1000);
addEventListener("storage", event => { if (event.key === "timers") { timers = JSON.parse(event.newValue) ?? []; showTimers(); } });
showTimers();

const kitchenShown = attempt(async () => showKitchen(await api("kitchen")));
