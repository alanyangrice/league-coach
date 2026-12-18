// Claude's review of one death, as cards: verdict, the decision that mattered, what happened,
// where on the map, and the hindsight/uncertain notes folded away.
import { esc, signed, vclass, portrait, mmss } from "./util.js";
import { renderMap } from "./map.js";

const ERROR = { decision: "the plan", execution: "the mechanics", both: "plan and mechanics", none: "no mistake" };
const TOOL = { get_frames: "Looked at frames", timeline: "Read the timeline", player_state: "Checked a player",
  list_views: "Listed views", request_pov: "Asked for another view", past_deaths: "Looked at past deaths" };
const describe = x => {
  const a = x.input || {};
  if (x.tool === "get_frames") return `${a.view} ${a.crop}, ${signed(a.from_s)} to ${signed(a.to_s)} every ${a.every_s}s`;
  if (x.tool === "timeline") return `${signed(a.from_s)} to ${signed(a.to_s)}`;
  if (x.tool === "player_state") return `${a.champion} at ${signed(a.at_s)}`;
  if (x.tool === "request_pov") return `${a.champion}: ${a.reason}`;
  if (x.tool === "past_deaths") return a.cause;
  return x.summary || "";
};
const ROLE_NAME = { top: "Top lane", jungle: "Jungle", mid: "Mid lane", bot: "Bot lane", support: "Support" };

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
        <span class="small faint">${esc(r.confidence)} confidence</span>
        ${r.mode === "investigated" ? `<span class="chip kind" title="Re-reviewed by the investigator agent with tools">investigated · ${r.usage?.tool_calls ?? 0} checks</span>` : ""}</div>
      <p class="headline">${esc(r.headline)}</p>
      <div class="chips">
        ${r.primary_cause ? `<span class="chip main">${esc(r.primary_cause)}</span>` : ""}
        ${r.causes.filter(c => c !== r.primary_cause).map(c => `<span class="chip">${esc(c)}</span>`).join("")}
        ${r.error_type ? `<span class="chip kind">${esc(ERROR[r.error_type] || r.error_type)}</span>` : ""}
        ${r.death_value ? `<span class="chip worth-${esc(r.death_value.worth_it.replace(/ /g, "-"))}">${esc(r.death_value.worth_it)}</span>` : ""}
      </div>
      ${killers}
    </div>

    <div class="card">
      <h3>The decision that mattered <span class="right"><button class="ghost small" id="toDecision">▶ Watch at ${signed(dp.t)}</button></span></h3>
      <div class="compare">
        <div class="side"><div class="label">What you did</div>${esc(dp.what_you_did)}</div>
        <div class="side better"><div class="label">Better</div>${esc(dp.better_option)}</div>
      </div>
    </div>

    <div class="card lesson-card">
      <h3>Your rule for next game</h3>
      ${typeof r.lesson === "object" ? `
        <div class="rule"><span class="label">When</span><span>${esc(r.lesson.trigger)}</span></div>
        <div class="rule"><span class="label">Do</span><span>${esc(r.lesson.action)}</span></div>` : `<p>${esc(r.lesson)}</p>`}
    </div>

    ${r.info_state ? `
    <div class="card">
      <h3>What you knew <span class="right faint small">at ${signed(r.info_state.t)}, your team's vision</span></h3>
      <dl class="facts">
        <dt>Enemy jungler</dt><dd>${esc(r.info_state.enemy_jungler_last_seen)}</dd>
        <dt>Missing</dt><dd>${esc(r.info_state.enemies_missing)}</dd>
        <dt>Flash</dt><dd>${esc(r.info_state.flash_up)}</dd>
        <dt>Allies near</dt><dd>${esc(r.info_state.allies_in_reach)}</dd>
        <dt>Wave</dt><dd>${esc(r.info_state.wave)}</dd>
      </dl>
    </div>` : ""}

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

    ${r.execution ? `<div class="card"><h3>In the fight</h3><p>${esc(r.execution)}</p></div>` : ""}

    ${r.death_value ? `
    <div class="card">
      <h3>Was the death worth it? <span class="right"><span class="chip worth-${esc(r.death_value.worth_it.replace(/ /g, "-"))}">${esc(r.death_value.worth_it)}</span></span></h3>
      <dl class="facts">
        <dt>Enemy got</dt><dd>${esc(r.death_value.enemy_gained)}</dd>
        <dt>Your team got</dt><dd>${esc(r.death_value.team_gained)}</dd>
      </dl>
    </div>` : ""}

    ${r.role_checks?.length ? `
    <details class="card" open>
      <summary>${esc(ROLE_NAME[r.usage?.role] || "Role")} checklist</summary>
      <ol class="checks">${r.role_checks.map(c => `<li><b>${esc(c.check)}</b><span>${esc(c.finding)}</span></li>`).join("")}</ol>
    </details>` : ""}

    ${map}

    ${r.investigation?.length ? `
    <details class="card">
      <summary>How the coach checked (${r.investigation.filter(x => x.tool !== "submit_review").length} looks)</summary>
      <ol class="checks">${r.investigation.filter(x => x.tool !== "submit_review").map(x => `<li><b>${esc(TOOL[x.tool] || x.tool)}${x.error ? " (failed)" : ""}</b><span>${esc(describe(x))}</span></li>`).join("")}</ol>
      ${r.verdict_evidence?.length ? `<h3 style="margin-top:12px">The verdict rests on</h3>
      <ul class="checks">${r.verdict_evidence.map(e => `<li><b>${esc(e.source.replace(/_/g, " "))}</b><span>${esc(e.fact)}</span></li>`).join("")}</ul>` : ""}
    </details>` : ""}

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
