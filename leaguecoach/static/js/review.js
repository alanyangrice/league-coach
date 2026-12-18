// Claude's review of one death, as cards: verdict, the decision that mattered, what happened,
// where on the map, and the hindsight/uncertain notes folded away.
import { esc, signed, vclass, portrait, mmss } from "./util.js";
import { renderMap } from "./map.js";

export function renderReview(el, { match, death, patch, player, onPickDeath }) {
  const r = death.review;
  const killers = `
    <div class="killers">
      <span class="stack">${portrait(death.killer_key || death.killer, patch, { size: "sm", label: death.killer, cls: "enemy" })}
        ${(death.assister_keys || []).map((k, i) => portrait(k, patch, { size: "sm", label: death.assisters[i], cls: "enemy" })).join("")}</span>
      <span>Killed by <b>${esc(death.killer)}</b>${death.assisters.length ? ` with ${esc(death.assisters.join(", "))}` : ""} at ${mmss(death.time_s)}</span>
    </div>`;
  const map = `<div class="card"><h3>Where you died <span class="right faint small">all deaths this game</span></h3>${renderMap(match.deaths, death.index)}</div>`;

  if (!r) {
    el.innerHTML = `<div class="review-cards">
      <div class="card"><h3>Review</h3><p class="muted">Not reviewed yet. It runs automatically, or run
      <code>python -m leaguecoach.review --match ${esc(match.match_id)}</code>.</p>${killers}</div>${map}</div>`;
    wire(); return;
  }
  const dp = r.decision_point;
  el.innerHTML = `<div class="review-cards">
    <div class="card verdict-card ${vclass(r.verdict)}">
      <div class="top"><span class="pill ${vclass(r.verdict)}">${esc(r.verdict)}</span>
        <span class="small faint">${esc(r.confidence)} confidence</span></div>
      <p class="headline">${esc(r.headline)}</p>
      <div class="chips">${r.causes.map(c => `<span class="chip">${esc(c)}</span>`).join("")}</div>
      ${killers}
    </div>

    <div class="card">
      <h3>The decision that mattered <span class="right"><button class="ghost small" id="toDecision">▶ Watch at ${signed(dp.t)}</button></span></h3>
      <div class="compare">
        <div class="side"><div class="label">What you did</div>${esc(dp.what_you_did)}</div>
        <div class="side better"><div class="label">Better</div>${esc(dp.better_option)}</div>
      </div>
    </div>

    <div class="card">
      <h3>Take into your next game</h3>
      <p>${esc(r.lesson)}</p>
    </div>

    <div class="card">
      <h3>What happened <span class="right faint small">tap a line to watch it</span></h3>
      <ol class="timeline" id="timeline">${r.sequence.map((s, k) => `
        <li data-t="${s.t}" data-k="${k}" class="${Math.abs(s.t - dp.t) < 0.6 ? "decision" : ""}">
          <span class="t">${signed(s.t)}</span><span class="node"></span><span>${esc(s.event)}</span></li>`).join("")}
      </ol>
    </div>

    <div class="card">
      <h3>What you could see</h3>
      <p>${esc(r.what_you_could_see)}</p>
    </div>

    ${map}

    <details class="card">
      <summary>Hindsight · no-fog view, not part of the verdict</summary>
      <p class="muted">${esc(r.hindsight)}</p>
    </details>
    ${r.uncertain ? `<details class="card"><summary>What the coach wasn't sure about</summary><p class="muted">${esc(r.uncertain)}</p></details>` : ""}
  </div>`;
  wire();

  function wire() {
    el.querySelector("#toDecision")?.addEventListener("click", () => player.seekRel(dp.t, 3));
    for (const li of el.querySelectorAll("#timeline li")) li.onclick = () => player.seekRel(+li.dataset.t, 2);
    for (const pin of el.querySelectorAll(".map .pin")) pin.onclick = () => onPickDeath(+pin.dataset.i);
  }
}

// Highlight the timeline line for the moment the video is at.
export function followTime(el, rel) {
  const items = [...el.querySelectorAll("#timeline li")];
  let best = -1;
  items.forEach((li, k) => { if (+li.dataset.t <= rel + 0.3) best = k; });
  items.forEach((li, k) => li.classList.toggle("now", k === best));
}
