// Match header: champion, result, stats, and the whole game as a strip with each death on it.
import { esc, mmss, vclass, portrait, QUEUES, ROLES } from "./util.js";

export function renderHeader(match, summary, currentIndex) {
  const s = summary || {};
  const dur = s.duration || Math.max(60, ...match.deaths.map(d => d.time_s + 60));
  const counts = { avoidable: 0, "partly avoidable": 0, unavoidable: 0 };
  match.deaths.forEach(d => { if (d.review) counts[d.review.verdict] = (counts[d.review.verdict] || 0) + 1; });
  const ticks = [];
  for (let m = 5; m * 60 < dur; m += 5) ticks.push(m);
  return `
    <section class="match-head">
      ${portrait(match.champion_key, s.patch, { size: "lg", label: match.champion })}
      <div class="who">
        <h2>${esc(match.champion)} <span class="${s.win ? "win" : "loss"}">${s.win ? "Victory" : "Defeat"}</span></h2>
        <div class="meta">${esc(ROLES[s.position] || "")} · ${esc(QUEUES[s.queue_id] || "Custom")} · ${esc(s.played || "")} · patch ${esc(s.patch || "")}</div>
      </div>
      <div class="stats">
        <div class="stat"><b>${esc(s.kda || "")}</b><span>K / D / A</span></div>
        <div class="stat"><b>${mmss(dur)}</b><span>game length</span></div>
        <div class="stat"><b class="loss">${counts.avoidable}</b><span>avoidable</span></div>
        <div class="stat"><b style="color:var(--amber)">${counts["partly avoidable"]}</b><span>partly</span></div>
      </div>
    </section>
    ${match.deaths.length ? `
    <div class="strip" aria-label="Deaths across the game">
      <div class="strip-track">
        ${ticks.map(m => `<span class="tick" style="left:${100 * m * 60 / dur}%"><span>${m}m</span></span>`).join("")}
        ${match.deaths.map(d => `<button class="strip-death ${vclass(d.review?.verdict)}" data-i="${d.index}"
            style="left:${Math.min(98.5, Math.max(1.5, 100 * d.time_s / dur))}%" aria-current="${d.index === currentIndex}"
            title="Death ${d.index} at ${mmss(d.time_s)}${d.review ? ": " + esc(d.review.verdict) : ""}">${d.index}</button>`).join("")}
      </div>
      <div class="strip-legend"></div>
    </div>
    <div class="death-tabs" role="tablist" aria-label="Deaths">
      ${match.deaths.map(d => `
        <button class="death-tab" role="tab" data-i="${d.index}" aria-selected="${d.index === currentIndex}">
          <span class="t">Death ${d.index} · ${mmss(d.time_s)}</span>
          ${d.review ? `<span class="pill ${vclass(d.review.verdict)}">${esc(d.review.verdict)}</span>` : `<span class="pill v-none">not reviewed</span>`}
        </button>`).join("")}
    </div>` : ""}`;
}
