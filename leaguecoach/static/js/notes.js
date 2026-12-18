// Your own notes on a death: agree/unsure/disagree with the verdict, tags, free text. Saves as you go.
import { $, $$, debounce } from "./util.js";
import { saveNotes } from "./api.js";

export function mountNotes(el, { matchId, death, onSaved }) {
  const n = death.notes || {};
  let agree = n.agree || null;
  el.innerHTML = `
    <h3>Your notes</h3>
    <div class="row">
      <span class="small muted">The verdict:</span>
      <div class="seg" role="group" aria-label="Do you agree with the verdict?">
        <button data-v="agree">Agree</button><button data-v="unsure">Unsure</button><button data-v="disagree">Disagree</button>
      </div>
      <span class="saved" id="saved" aria-live="polite"></span>
    </div>
    <label class="sr-only" for="tags">Tags</label>
    <input id="tags" placeholder="Tags, comma separated: overextended, no vision, tilt" autocomplete="off">
    <label class="sr-only" for="note">Notes</label>
    <textarea id="note" placeholder="What were you thinking? What would you do differently?"></textarea>`;
  $("#tags", el).value = (n.tags || []).join(", ");
  $("#note", el).value = n.note || "";
  const stamp = u => { $("#saved", el).textContent = u ? "Saved " + u.slice(11, 16) : ""; };
  stamp(n.updated);
  const paint = () => $$(".seg button", el).forEach(b => b.setAttribute("aria-pressed", b.dataset.v === agree));
  paint();

  const save = async () => {
    $("#saved", el).textContent = "Saving…";
    try {
      death.notes = await saveNotes(matchId, death.index,
        { note: $("#note", el).value, tags: $("#tags", el).value.split(","), agree });
      stamp(death.notes.updated);
      onSaved?.();
    } catch { $("#saved", el).textContent = "Couldn't save. Is the server running?"; }
  };
  const later = debounce(save, 900);
  $$(".seg button", el).forEach(b => b.onclick = () => { agree = agree === b.dataset.v ? null : b.dataset.v; paint(); save(); });
  $("#note", el).addEventListener("input", later);
  $("#tags", el).addEventListener("change", save);
}
