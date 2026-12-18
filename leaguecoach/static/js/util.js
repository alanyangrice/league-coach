// Small helpers shared by every component.
export const $ = (sel, el = document) => el.querySelector(sel);
export const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];

export const esc = s => String(s ?? "").replace(/[&<>"']/g,
  c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

export const mmss = t => {
  t = Math.max(0, Math.round(t || 0));
  return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`;
};
export const signed = t => `${t > 0 ? "+" : t < 0 ? "−" : ""}${Math.abs(Math.round(t))}s`;

export const vclass = v => ({ "avoidable": "v-avoidable", "partly avoidable": "v-partly", "unavoidable": "v-unavoidable" }[v] || "v-none");

export const QUEUES = { 420: "Ranked Solo", 440: "Ranked Flex", 400: "Normal Draft", 430: "Normal Blind", 490: "Quickplay", 450: "ARAM" };
export const ROLES = { top: "Top", jungle: "Jungle", middle: "Mid", bottom: "Bot", utility: "Support" };

// Champion portrait from Riot's Data Dragon CDN; shows the initial when offline.
export function portrait(key, patch, { size = "", label = key, cls = "" } = {}) {
  const ver = patch ? `${patch}.1` : "16.24.1";
  const src = `https://ddragon.leagueoflegends.com/cdn/${ver}/img/champion/${encodeURIComponent(key)}.png`;
  return `<span class="portrait ${size} ${cls}" title="${esc(label)}">${esc((label || "?")[0])}` +
    `<img src="${src}" alt="" loading="lazy" onerror="this.remove()"></span>`;
}

// Debounce: wait until calls stop for `ms` before running.
export const debounce = (fn, ms) => { let id; return (...a) => { clearTimeout(id); id = setTimeout(() => fn(...a), ms); }; };
