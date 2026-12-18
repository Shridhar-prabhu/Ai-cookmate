"use strict";
// The picture behind the first screen: 48 rendered frames (see scene/render.html) that follow the scroll.
const FRAMES = 48, OPEN = .86;                 // OPEN: from here on the pot is open and its controls work
const stage = $("stage"), scene = $("scene"), pot = $("pot"), ink = pot.getContext("2d");
const sets = {};
let shown = -1, tall = null, drawn = null, running = false;

function frames(name) {
  // First and last frame first: they are the two you rest on.
  return sets[name] ??= [0, FRAMES - 1, ...Array.from({length: FRAMES - 2}, (_, i) => i + 1)].reduce((all, i) => {
    const image = all[i] = new Image();
    image.onload = () => { drawn = null; wake(); };
    image.src = `/static/scene/${name}-${String(i).padStart(2, "0")}.webp`;
    return all;
  }, []);
}
const ready = image => image.complete && image.naturalWidth;

function draw(p) {
  const all = frames(tall ? "tall" : "wide"), want = Math.round(p * (FRAMES - 1));
  let i = want;
  for (let gap = 0; gap < FRAMES && !(all[i] && ready(all[i])); gap++) i = all[want - gap] && ready(all[want - gap]) ? want - gap : want + gap;
  if (!all[i] || !ready(all[i]) || drawn === i) return;
  drawn = i;
  const image = all[i], w = pot.width, h = pot.height, scale = Math.max(w / image.naturalWidth, h / image.naturalHeight);
  const width = image.naturalWidth * scale, height = image.naturalHeight * scale;
  ink.clearRect(0, 0, w, h);
  ink.drawImage(image, (w - width) * (tall ? .5 : .66), (h - height) * (tall ? .68 : .5), width, height);
}

// Where the open pot is on this screen, so that the ingredients land inside it.
function measure() {
  const w = scene.clientWidth, h = scene.clientHeight, sharp = Math.min(devicePixelRatio, 2);
  tall = w < h;
  pot.width = w * sharp; pot.height = h * sharp; drawn = null;
  const [fw, fh] = tall ? [810, 1440] : [1600, 900], scale = Math.max(w / fw, h / fh);
  const x = (w - fw * scale) * (tall ? .5 : .66) + fw * scale * (tall ? .5 : .674);
  const y = (h - fh * scale) * (tall ? .68 : .5) + fh * scale * (tall ? .68 : .5);
  for (const [name, value] of Object.entries({x, y, r: fh * scale * (tall ? .19 : .35)})) scene.style.setProperty("--" + name, value + "px");
  wake();
}

function follow() {
  let target = Math.min(1, Math.max(0, -stage.getBoundingClientRect().top / (stage.offsetHeight - scene.offsetHeight) / .92));
  if (calm.matches) target = target < .5 ? 0 : 1;
  shown = shown < 0 || calm.matches || Math.abs(target - shown) < .001 ? target : shown + (target - shown) * .16;
  document.documentElement.style.setProperty("--p", shown.toFixed(4));
  draw(shown);
  const open = shown > OPEN;
  $("intro").inert = shown > .15; $("method").inert = $("broth").inert = !open;
  running = shown !== target;
  if (running) requestAnimationFrame(follow);
}
function wake() { if (!running) { running = true; requestAnimationFrame(follow); } }

addEventListener("scroll", wake, {passive: true});
new ResizeObserver(measure).observe(scene);

// ---- recommended dishes ----
async function suggest() {
  const {meal, pantry, today} = await api("home");
  $("mine").hidden = !pantry.length;
  $("mine").querySelector("ul").replaceChildren(...pantry.map(dishCard));
  $("today").hidden = !today.length;
  $("today").querySelector("h2").textContent = `Good for ${meal} today`;
  $("today").querySelector("ul").replaceChildren(...today.map(dishCard));
}
afterChange = suggest;
attempt(suggest);
