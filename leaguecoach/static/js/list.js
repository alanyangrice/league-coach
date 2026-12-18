// The game list in the sidebar.
import { $, esc, mmss, vclass, portrait, QUEUES, ROLES } from "./util.js";

export function renderList(el, matches, { verdict, tag, currentId }, onOpen) {
  const shown = matches.filter(m =>
    (!verdict || (verdict === "unreviewed" ? m.reviewed < m.deaths : m.verdicts.includes(verdict))) &&
    (!tag || m.tags.includes(tag)));
  $("#listCount").textContent = `${shown.length} game${shown.length === 1 ? "" : "s"}`;
  el.innerHTML = shown.map(m => `
    <button class="m-item" data-id="${esc(m.match_id)}" aria-current="${m.match_id === currentId}">
      ${portrait(m.champion_key, m.patch, { label: m.champion })}
      <span style="min-width:0">
        <span class="row1"><span class="name">${esc(m.champion)}</span>
          <span class="small ${m.win ? "win" : "loss"}">${m.win ? "Win" : "Loss"}</span></span>
        <span class="meta" style="display:block">${esc(m.kda)} · ${esc(ROLES[m.position] || m.position || "")} · ${esc(QUEUES[m.queue_id] || "Custom")}</span>
        <span class="meta" style="display:block">${esc(m.played)} · ${mmss(m.duration)}</span>
        <span class="dots">${m.verdicts.map(v => `<span class="dot ${vclass(v)}" title="${esc(v || "not reviewed")}"></span>`).join("")
          || `<span class="meta">no deaths</span>`}</span>
      </span>
    </button>`).join("") || `<div class="list-empty">No games match these filters.</div>`;
  for (const b of el.querySelectorAll(".m-item")) b.onclick = () => onOpen(b.dataset.id);
}
