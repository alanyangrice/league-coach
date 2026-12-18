// Summoner's Rift with a pin for each death. Riot map coordinates run 0..~14900 on both axes,
// with y pointing up, so y is flipped for the screen.
import { esc, mmss, vclass } from "./util.js";

const MAX = 14900;

export function renderMap(deaths, currentIndex) {
  const pins = deaths.filter(d => d.position).map(d => `
    <button class="pin ${vclass(d.review?.verdict)}" data-i="${d.index}" aria-current="${d.index === currentIndex}"
      style="left:${100 * d.position.x / MAX}%;top:${100 - 100 * d.position.y / MAX}%"
      title="Death ${d.index} at ${mmss(d.time_s)}">${d.index}</button>`).join("");
  return `<div class="map" role="img" aria-label="Map of where each death happened">${pins}</div>`;
}
