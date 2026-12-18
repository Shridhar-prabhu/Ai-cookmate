"use strict";
let place = {}, people = null;           // the search and the servings, as they are in the address
let lastSearch = null, latest = 0, latestRecipe = 0, saving = Promise.resolve();

async function find(method, describe) {
  const mine = ++latest;
  place = {...(method === "pantry" ? {from: "pantry"} : {q: $("query").value}), diet: $("diet").value, minutes: $("minutes").value};
  lastSearch = () => find(method, describe);
  remember();
  say("Looking through 1.7 million recipes…");
  try {
    const {diet, minutes, q} = place;
    const data = await api(`${q === undefined ? "recommend" : "search"}?` + new URLSearchParams({...(q !== undefined && {q}), diet, minutes}));
    if (mine !== latest) return;
    say(data.recipes.length ? "" : describe(data));
    $("kitchen").hidden = !data.recipes.length;
    $("found").textContent = describe(data);
    $("dishes").replaceChildren(...data.recipes.map(dish => dishCard(dish)));
    if (data.recipes.length) {
      people = null;
      await openRecipe(data.recipes[0].id);
      $("found").focus({preventScroll: true});
      scrollToward($("kitchen"));
    } else { recipe = null; $("recipe").hidden = true; }
  } catch (error) {
    if (mine === latest) say(error.message);
  }
}

const suggest = () => find("pantry", data => data.recipes.length
  ? `${count(data.recipes.length, "dish", "dishes")} for your ingredients. Water and salt are assumed.`
  : `Nothing matches these ingredients${filtered()} yet. Add a few more, or check the spelling.`);
$("recommend").onclick = suggest;

const search = () => find("dish", data => [
    data.recipes.length ? count(data.recipes.length, "dish", "dishes") + " found." : `No matching recipe${filtered()}. Try another name or a main ingredient.`,
    ...Object.entries(data.corrections).map(([from, to]) => `Read “${from}” as “${to}”.`),
    data.unknown.length && `Not in any recipe: ${data.unknown.join(", ")}.`,
    data.excluded.length && `Left out recipes with: ${data.excluded.slice(0, 8).join(", ")}${data.excluded.length > 8 ? " and more" : ""}.`,
  ].filter(Boolean).join(" "));
$("ask").onsubmit = event => { event.preventDefault(); search(); };

const filtered = () => place.diet || place.minutes ? " with this diet and cooking time" : "";
$("diet").onchange = $("minutes").onchange = () => lastSearch?.();
$("dishes").onclick = event => {
  const card = event.target.closest("a");
  if (!card || event.ctrlKey || event.metaKey || event.shiftKey) return;   // those open a new tab
  event.preventDefault();
  people = null;
  attempt(() => openRecipe(+card.dataset.id, true));
};
// The address always leads back to what is on the page, after a reload or from a bookmark.
function remember() {
  const parts = Object.entries({...place, recipe: recipe?.id, servings: people}).filter(([, value]) => value !== undefined && value !== null && value !== "");
  history.replaceState(null, "", "/cook" + (parts.length ? "?" + new URLSearchParams(parts) : ""));
}

// ---- the open recipe ----
async function openRecipe(id, jump) {
  const mine = ++latestRecipe;
  await saving;
  stopReading();
  const found = await api(`recipe/${id}${people ? `?servings=${people}` : ""}`);
  if (mine !== latestRecipe) return;
  recipe = found;
  step = recipe.step;
  $("kitchen").hidden = $("recipe").hidden = false;
  remember();
  document.querySelectorAll("#dishes a").forEach(a => a.setAttribute("aria-current", a.dataset.id === String(id)));
  $("title").textContent = recipe.title;

  const {cuisine, course, servings, url} = recipe.info;
  $("facts").textContent = [`Takes ${duration(recipe.minutes, recipe.estimated)}`, recipe.diet, course, cuisine].filter(Boolean).join(", ");
  $("serves").hidden = !servings;        // without it there is no way to change the amounts
  $("servings").value = servings ?? "";
  if (/^https?:\/\//.test(url)) {
    const link = el("a", "original recipe"); link.href = url; link.rel = "noopener"; link.target = "_blank";
    $("facts").append(" (", link, ")");
  }
  const credit = el("figcaption");
  if (recipe.photo) {
    const source = el("a", recipe.photo.credit || "Wikimedia Commons"); source.href = recipe.photo.page; source.rel = "noopener"; source.target = "_blank";
    credit.append(recipe.photo.similar ? `No photo of exactly this dish. This is a similar one: ${recipe.photo.kind}. Photo: ` : `A typical ${recipe.photo.kind}. Photo: `, source);
  } else credit.textContent = "There is no matching photo of this dish yet.";
  $("photo").replaceChildren(dishPhoto(recipe.photo), credit);
  const lacking = recipe.missing_equipment;
  $("tools").textContent = recipe.equipment.length ? `Equipment: ${recipe.equipment.join(", ")}. ` : "";
  if (lacking.length) $("tools").append(el("span", `You do not have: ${lacking.join(", ")}. `, "lacking"),
    button("Ask for another way", "link", () => {
      showPanel("chat");
      sendChat(`How can I make ${recipe.title} without ${lacking.join(" or ")}?`);
    }));

  $("ingredients").replaceChildren(...recipe.ingredients.map(ingredient => {
    const item = el("li", undefined, ingredient.have ? "have" : "");
    item.append(el("span", ingredient.text));
    if (!ingredient.have && ingredient.name) {
      const have = button("I have this", "link", () => changeFood("pantry", "POST", {items: ingredient.name}));
      have.setAttribute("aria-label", `I have ${ingredient.name}`);
      item.append(have);
    }
    return item;
  }));
  const missing = recipe.ingredients.filter(i => !i.have && !i.optional && i.name);
  $("buy-missing").disabled = !missing.length;
  $("buy-missing").textContent = missing.length ? `Add ${missing.length} missing to shopping list` : "You have everything";
  $("buy-missing").onclick = () => attempt(async () => {
    const items = missing.map(i => ({name: i.name, amount: `${i.quantity} ${i.unit}`}));
    showKitchen(await api("shopping", "POST", {items, dish: found.title}));
    showPanel("shopping");
  });

  $("take-out").replaceChildren(...recipe.prepare.tools.map(tool => el("li", tool)));
  $("jobs").hidden = !recipe.prepare.jobs.length;
  $("jobs").querySelector("ul").replaceChildren(...recipe.prepare.jobs.map(({name, how}) => {
    const item = el("li"), label = el("label"), box = el("input"), text = el("span");
    box.type = "checkbox"; text.append(el("strong", name), `: ${how}`); label.append(box, text); item.append(label); return item;
  }));

  $("steps").replaceChildren(...recipe.guide.map(({lines, uses, tips, original, timers}, i) => {
    const item = el("li"), tools = el("div", undefined, "tools");
    if ("speechSynthesis" in window) tools.append(readButton([...lines, ...(uses.length ? [`You need: ${uses.join(", ")}.`] : []), ...tips].join(" ")));
    const label = `Step ${i + 1}, ${found.title}`;
    tools.append(...timers.map(seconds => button(`Start ${seconds % 60 ? clock(seconds) : duration(seconds / 60)} timer`, "plain small", () => startTimer(label, seconds))));
    if (!timers.length) {
      const own = el("form"), minutes = el("input");
      minutes.type = "number"; minutes.min = 1; minutes.max = 600; minutes.required = true; minutes.placeholder = "min";
      minutes.setAttribute("aria-label", "Timer in minutes");
      const start = el("button", "Start timer", "plain small");
      own.onsubmit = event => { event.preventDefault(); startTimer(label, minutes.value * 60); own.reset(); };
      own.append(minutes, start); tools.append(own);
    }
    const body = el("div");
    body.append(...lines.map(line => el("p", line)));
    if (uses.length) body.append(el("p", `You need: ${uses.join(", ")}`, "uses"));
    body.append(...tips.map(tip => {
      const [word, meaning] = tip.split(/(?<=^[^.]{3,32}[:?]) (.*)/s), line = el("p", undefined, "tip");
      line.append(...(meaning ? [el("strong", word), ` ${meaning}`] : [tip])); return line;
    }));
    if (lines.join(" ") !== original) {
      const before = el("details"); before.append(el("summary", "Original wording"), el("p", original)); tools.append(before);
    }
    item.append(el("b", i + 1), body, tools); return item;
  }));
  // Standard recipe data for search engines and recipe apps.
  document.querySelector("script[type='application/ld+json']")?.remove();
  const data = el("script", JSON.stringify(recipe.schema_org)); data.type = "application/ld+json";
  document.head.append(data);
  showStep();
  if (jump) { $("title").focus({preventScroll: true}); scrollToward($("recipe")); }
}

function showStep() {
  const items = [...$("steps").children], finished = step === items.length;
  items.forEach((item, i) => {
    item.className = i < step ? "done" : "";
    item.querySelector("b").textContent = i < step ? "✓" : i + 1;
    i === step ? item.setAttribute("aria-current", "step") : item.removeAttribute("aria-current");
  });
  $("back").disabled = step === 0;
  $("next").disabled = finished;
  $("next").textContent = step >= items.length - 1 ? "Finish" : "Next step";
  $("progress").textContent = finished ? "Done. Enjoy your meal!" : `Step ${step + 1} of ${items.length}`;
}
function move(by) {
  stopReading();
  step += by;
  showStep();
  if ($("steps").children[step]) scrollToward($("steps").children[step], "center");
  const id = recipe.id, now = step;
  // One save after another, so fast clicks cannot arrive out of order.
  saving = saving.then(() => attempt(async () => showKitchen(await api(`progress/${id}`, "POST", {step: now}))));
}
$("next").onclick = () => move(1);
$("back").onclick = () => move(-1);
$("servings").onchange = () => {
  if (!$("servings").reportValidity() || !$("servings").value) return;
  people = +$("servings").value;
  attempt(() => openRecipe(recipe.id));
};
afterChange = async () => { if (recipe) await openRecipe(recipe.id); };

// ---- what the address asks for ----
const asked = new URLSearchParams(location.search);
$("diet").value = asked.get("diet") ?? ""; $("minutes").value = asked.get("minutes") ?? "";
for (const list of [$("diet"), $("minutes")]) if (list.selectedIndex < 0) list.value = "";
$("query").value = asked.get("q") ?? "";
attempt(async () => {
  await kitchenShown;                    // it moves the rest of the page
  const id = asked.get("recipe"), servings = asked.get("servings");
  if (asked.get("from") === "pantry") await suggest(); else if (asked.get("q")) await search();
  if (/^\d+$/.test(id ?? "")) {
    people = /^\d+$/.test(servings ?? "") ? +servings : null;
    await openRecipe(+id);
    $("title").focus({preventScroll: true});
    $("recipe").scrollIntoView();        // at once: a slow scroll on a page that is still loading can get lost
  } else if (!location.search) document.querySelector(location.hash || null)?.focus();
});
