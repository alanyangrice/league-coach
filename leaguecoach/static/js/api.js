// Everything the page asks the local server for. The server is leaguecoach/web.py.
const json = async r => { if (!r.ok) throw new Error(`${r.status} ${r.url}`); return r.json(); };

export const getMatches = () => fetch("/api/matches").then(json);
export const getMatch = id => fetch(`/api/match/${encodeURIComponent(id)}`).then(json);
export const clipUrl = (matchId, file) => `/clips/${encodeURIComponent(matchId)}/${encodeURIComponent(file)}`;
export const saveNotes = (matchId, index, body) =>
  fetch(`/api/notes/${encodeURIComponent(matchId)}/${index}`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  }).then(json);
