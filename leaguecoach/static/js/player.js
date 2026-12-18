// The clip player: team-vision / no-fog switch that keeps your place, a scrub bar with the
// review's moments marked on it, and buttons sized for touch.
import { $, esc, mmss, signed } from "./util.js";
import { clipUrl } from "./api.js";

export function mountPlayer(el, { matchId, death, view, onView }) {
  const r = death.review;
  const deathAt = death.time_s - death.clip_start_s;   // seconds into the clip
  el.innerHTML = `
    <div class="video-wrap">
      <video id="vid" preload="auto" playsinline></video>
      <div class="vbadge" id="vbadge"></div>
    </div>
    <div class="player-ui">
      <div class="scrub" id="scrub" role="slider" tabindex="0" aria-label="Clip position" aria-valuemin="0">
        <div class="rail"></div><div class="fill" id="fill"></div><div id="marks"></div><div class="head" id="head"></div>
      </div>
      <div class="ptime"><span id="tNow">0:00</span><span id="tRel"></span><span id="tEnd">0:00</span></div>
      <div class="controls">
        <button id="play" aria-label="Play">▶</button>
        <button id="back" aria-label="Back 2 seconds">−2s</button>
        <button id="fwd" aria-label="Forward 2 seconds">+2s</button>
        <div class="seg" role="group" aria-label="Vision">
          <button id="vTeam" aria-pressed="false">Your vision</button>
          <button id="vAll" aria-pressed="false">No fog</button>
        </div>
        <button id="jump">5 s before death</button>
        <button id="slow" aria-pressed="false">0.5×</button>
        <span class="spacer"></span>
        <button class="ghost" id="fs" aria-label="Full screen">⛶</button>
      </div>
      <div class="legend">
        <span><i style="background:var(--blue)"></i>review moment</span>
        <span><i style="background:var(--gold)"></i>key decision</span>
        <span><i style="background:var(--red)"></i>death</span>
        <span class="spacer"></span>
        <span class="keys">Space play · ← → 2 s · V switch vision · F full screen</span>
      </div>
    </div>`;

  const vid = $("#vid", el), scrub = $("#scrub", el);
  const len = () => vid.duration || deathAt + 2;
  let current = view;

  const setView = (v, keepTime = true) => {
    const file = death.clips[v];
    if (!file) return;
    const t = keepTime ? vid.currentTime : Math.max(0, deathAt - 12);
    const playing = !vid.paused && keepTime, rate = vid.playbackRate;
    current = v;
    vid.src = clipUrl(matchId, file);
    vid.addEventListener("loadedmetadata", () => { vid.currentTime = t; vid.playbackRate = rate; if (playing) vid.play(); draw(); }, { once: true });
    $("#vTeam", el).setAttribute("aria-pressed", v === "team");
    $("#vAll", el).setAttribute("aria-pressed", v === "all");
    $("#vAll", el).disabled = !death.clips.all;
    const b = $("#vbadge", el);
    b.textContent = v === "team" ? "YOUR TEAM'S VISION" : "NO FOG · HINDSIGHT";
    b.className = "vbadge " + v;
    onView?.(v);
  };

  const draw = () => {
    const marks = $("#marks", el), L = len();
    const mk = (t, cls, title) => `<span class="mk ${cls}" style="left:${100 * (deathAt + t) / L}%" title="${esc(title)}"></span>`;
    marks.innerHTML = (r?.sequence || []).map(s => mk(s.t, "", `${signed(s.t)} ${s.event}`)).join("") +
      (r?.decision_point ? mk(r.decision_point.t, "decision", "key decision") : "") + mk(0, "death", "death");
    $("#tEnd", el).textContent = mmss(L);
    scrub.setAttribute("aria-valuemax", Math.round(L));
  };

  const tick = () => {
    const p = 100 * vid.currentTime / len();
    $("#fill", el).style.width = p + "%";
    $("#head", el).style.left = p + "%";
    $("#tNow", el).textContent = mmss(vid.currentTime);
    const rel = vid.currentTime - deathAt;
    $("#tRel", el).textContent = rel < 0 ? `${signed(rel)} to death` : rel < 0.5 ? "death" : "";
    scrub.setAttribute("aria-valuenow", Math.round(vid.currentTime));
    $("#play", el).textContent = vid.paused ? "▶" : "❚❚";
    el.dispatchEvent(new CustomEvent("cliptime", { detail: rel }));
  };
  vid.addEventListener("timeupdate", tick);
  vid.addEventListener("play", tick); vid.addEventListener("pause", tick);

  // Drag to scrub (mouse, pen and touch).
  const seekTo = x => { const b = scrub.getBoundingClientRect(); vid.currentTime = len() * Math.min(1, Math.max(0, (x - b.left) / b.width)); };
  scrub.addEventListener("pointerdown", e => { scrub.setPointerCapture(e.pointerId); seekTo(e.clientX); });
  scrub.addEventListener("pointermove", e => { if (scrub.hasPointerCapture(e.pointerId)) seekTo(e.clientX); });
  scrub.addEventListener("keydown", e => {
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.stopPropagation(); e.preventDefault(); vid.currentTime += e.key === "ArrowLeft" ? -1 : 1; }
  });

  const api = {
    video: vid,
    get view() { return current; },
    toggle: () => (vid.paused ? vid.play() : vid.pause()),
    nudge: s => { vid.currentTime = Math.max(0, Math.min(len(), vid.currentTime + s)); },
    seekRel: (t, lead = 2) => { vid.currentTime = Math.max(0, deathAt + t - lead); vid.play(); },
    switchView: () => setView(current === "team" ? "all" : "team"),
    fullscreen: () => { const w = $(".video-wrap", el); document.fullscreenElement ? document.exitFullscreen() : w.requestFullscreen?.(); },
  };
  $("#play", el).onclick = api.toggle;
  $("#back", el).onclick = () => api.nudge(-2);
  $("#fwd", el).onclick = () => api.nudge(2);
  vid.onclick = api.toggle;
  $("#vTeam", el).onclick = () => setView("team");
  $("#vAll", el).onclick = () => setView("all");
  $("#jump", el).onclick = () => api.seekRel(0, 5);
  $("#slow", el).onclick = e => { vid.playbackRate = vid.playbackRate === 1 ? 0.5 : 1; e.currentTarget.setAttribute("aria-pressed", vid.playbackRate !== 1); };
  $("#fs", el).onclick = api.fullscreen;

  setView(death.clips[view] ? view : "team", false);
  draw();
  return api;
}
