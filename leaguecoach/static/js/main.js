// Page wiring: state, routing (#match/death in the address bar), drawer, keyboard shortcuts.
import { $, esc, mmss } from "./util.js";
import { getMatches, getMatch } from "./api.js";
import { renderList } from "./list.js";
import { renderHeader } from "./header.js";
import { mountPlayer } from "./player.js";
import { renderReview, followTime } from "./review.js";
import { mountNotes } from "./notes.js";

const state = { matches: [], match: null, death: null, view: "team", player: null };
const app = $("#app"), inner = $("#mainInner");

// ---------- Drawer (small windows) ----------
const drawer = open => { app.classList.toggle("drawer-open", open); $("#openDrawer").setAttribute("aria-expanded", open); };
$("#openDrawer").onclick = () => drawer(true);
$("#closeDrawer").onclick = () => drawer(false);
$("#scrim").onclick = () => drawer(false);

// ---------- List ----------
const filters = () => ({ verdict: $("#fVerdict").value, tag: $("#fTag").value, currentId: state.match?.match_id });
const drawList = () => renderList($("#list"), state.matches, filters(), id => { drawer(false); openMatch(id, 1); });
$("#fVerdict").onchange = drawList;
$("#fTag").onchange = drawList;

async function loadMatches() {
  state.matches = await getMatches();
  const tags = [...new Set(state.matches.flatMap(m => m.tags))].sort();
  const sel = $("#fTag"), keep = sel.value;
  sel.innerHTML = `<option value="">All tags</option>` + tags.map(t => `<option>${esc(t)}</option>`).join("");
  sel.value = keep;
  drawList();
}

// ---------- Match and death ----------
async function openMatch(id, index) {
  state.match = await getMatch(id);
  state.match.summary = state.matches.find(m => m.match_id === id);
  drawList();
  if (!state.match.deaths.length) {
    inner.innerHTML = renderHeader(state.match, state.match.summary, 0) +
      `<div class="empty"><h2>No deaths this game</h2><p>Nothing to review. Nice.</p></div>`;
    history.replaceState(null, "", `#${id}`);
    return;
  }
  openDeath(state.match.deaths.some(d => d.index === index) ? index : 1);
}

function openDeath(index) {
  const m = state.match, s = m.summary || {};
  state.death = m.deaths.find(d => d.index === index);
  history.replaceState(null, "", `#${m.match_id}/${index}`);
  $("#topTitle").textContent = `${m.champion} · death ${index} at ${mmss(state.death.time_s)}`;
  inner.innerHTML = renderHeader(m, s, index) + `
    <div class="workspace">
      <div class="col-play">
        <div class="card player-card" id="player"></div>
        <div class="card notes-card" id="notes"></div>
      </div>
      <div class="col-review" id="review"></div>
    </div>`;
  for (const b of inner.querySelectorAll(".death-tab, .strip-death")) b.onclick = () => openDeath(+b.dataset.i);
  inner.querySelector(".death-tab[aria-selected='true']")?.scrollIntoView({ block: "nearest", inline: "nearest" });

  state.player = mountPlayer($("#player"), { matchId: m.match_id, death: state.death, view: state.view, onView: v => (state.view = v) });
  renderReview($("#review"), { match: m, death: state.death, patch: s.patch, player: state.player, onPickDeath: openDeath });
  $("#player").addEventListener("cliptime", e => followTime($("#review"), e.detail));
  mountNotes($("#notes"), { matchId: m.match_id, death: state.death, onSaved: loadMatches });
}

// ---------- Keyboard ----------
document.addEventListener("keydown", e => {
  if (e.key === "Escape") return drawer(false);
  if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName) || e.ctrlKey || e.metaKey || e.altKey) return;
  const p = state.player; if (!p) return;
  const k = e.key.toLowerCase();
  if (k === " " || k === "k") { e.preventDefault(); p.toggle(); }
  else if (k === "arrowleft" || k === "j") p.nudge(-2);
  else if (k === "arrowright" || k === "l") p.nudge(2);
  else if (k === "v") p.switchView();
  else if (k === "f") p.fullscreen();
  else if (k === "[" || k === "]") {
    const ds = state.match.deaths, i = ds.findIndex(d => d === state.death) + (k === "]" ? 1 : -1);
    if (ds[i]) openDeath(ds[i].index);
  }
});

// ---------- Start ----------
(async () => {
  try { await loadMatches(); }
  catch { inner.innerHTML = `<div class="empty"><h2>Can't reach the coach server</h2><p>Start it with <code>start_coach.bat</code>.</p></div>`; return; }
  if (!state.matches.length) {
    inner.innerHTML = `<div class="empty"><h2>No games captured yet</h2>
      <p>Leave <code>start_coach.bat</code> running with the League client open. New games show up here by themselves.</p></div>`;
    return;
  }
  const [id, i] = location.hash.slice(1).split("/");
  openMatch(state.matches.some(m => m.match_id === id) ? id : state.matches[0].match_id, +i || 1);
})();

// New reviews appear without a reload.
setInterval(async () => {
  if (document.hidden) return;
  const fresh = await getMatches().catch(() => null);
  if (!fresh) return;
  const sig = ms => JSON.stringify(ms.map(x => [x.match_id, x.reviewed]));
  if (sig(fresh) !== sig(state.matches)) { await loadMatches(); }
}, 30000);
