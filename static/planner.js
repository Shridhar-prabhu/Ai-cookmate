"use strict";
const diet = $("plan-diet"), servings = [...document.querySelectorAll("[data-meal]")];

function showPlan({plan}) {
  $("week-area").hidden = !plan;
  if (!plan) return;
  diet.value = plan.diet;
  servings.forEach(input => { input.value = plan.servings[input.dataset.meal]; });
  $("plan-about").textContent = `${diet.selectedOptions[0].text}. Open a meal to cook it, with the amounts changed for your servings.`;
  const today = (new Date().getDay() + 6) % 7;        // the plan starts on Monday
  $("week").replaceChildren(...plan.days.map(({day, meals}, i) => {
    const row = el("li", undefined, i === today ? "today" : ""), list = el("ul", undefined, "cards");
    list.append(...servings.map(({dataset: {meal}}) => {
      const dish = meals[meal], people = plan.servings[meal], item = dish ? dishCard(dish, {servings: people}) : el("li", "No dish fits. Try another diet or tick more equipment.");
      item.prepend(el("h3", `${meal[0].toUpperCase()}${meal.slice(1)} for ${people}`));
      return item;
    }));
    row.append(el("h2", day), list);
    return row;
  }));
}

$("plan-form").onsubmit = event => {
  event.preventDefault();
  const go = event.target.querySelector("button");
  go.disabled = true;
  attempt(async () => {
    showPlan(await api("plan", "POST", {diet: diet.value, servings: Object.fromEntries(servings.map(i => [i.dataset.meal, +i.value]))}));
    $("plan-about").focus({preventScroll: true});
    scrollToward($("week-area"));
  }).finally(() => { go.disabled = false; });
};
attempt(async () => showPlan(await api("plan")));
