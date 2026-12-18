// Everything the page asks the local server for. The server is leaguecoach/web.py.
import type { MatchDetail, MatchSummary, Notes } from "./types"

async function json<T>(r: Response): Promise<T> {
  if (!r.ok) throw new Error(`${r.status} ${r.url}`)
  return r.json() as Promise<T>
}

export const getMatches = () => fetch("/api/matches").then(r => json<MatchSummary[]>(r))
export const getMatch = (id: string) => fetch(`/api/match/${encodeURIComponent(id)}`).then(r => json<MatchDetail>(r))
export const clipUrl = (matchId: string, file: string) =>
  `/clips/${encodeURIComponent(matchId)}/${encodeURIComponent(file)}`
export const saveNotes = (matchId: string, index: number, body: { note: string; tags: string[]; agree: Notes["agree"] }) =>
  fetch(`/api/notes/${encodeURIComponent(matchId)}/${index}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }).then(r => json<Notes>(r))
