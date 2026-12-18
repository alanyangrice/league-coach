// The game list: filters, then one row per captured game, newest first.
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { cn } from "@/lib/utils"
import { mmss, QUEUES, ROLES } from "@/lib/format"
import type { MatchSummary } from "@/lib/types"
import { Portrait } from "./Portrait"
import { Dot } from "./VerdictPill"

export interface Filters { verdict: string; tag: string }
const ALL = "all"

export function filterMatches(ms: MatchSummary[], f: Filters) {
  return ms.filter(m =>
    (!f.verdict || (f.verdict === "unreviewed" ? m.reviewed < m.deaths : m.verdicts.includes(f.verdict as never))) &&
    (!f.tag || m.tags.includes(f.tag)))
}

export function GameList({ matches, filters, onFilters, currentId, onOpen }: {
  matches: MatchSummary[]; filters: Filters; onFilters: (f: Filters) => void; currentId?: string; onOpen: (id: string) => void
}) {
  const tags = [...new Set(matches.flatMap(m => m.tags))].sort()
  const shown = filterMatches(matches, filters)
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="grid grid-cols-2 gap-2 px-4 pb-3">
        <Select value={filters.verdict || ALL} onValueChange={v => onFilters({ ...filters, verdict: v === ALL ? "" : v })}>
          <SelectTrigger className="w-full min-w-0" aria-label="Verdict"><SelectValue /></SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL}>All verdicts</SelectItem>
            <SelectItem value="avoidable">Has avoidable</SelectItem>
            <SelectItem value="partly avoidable">Has partly avoidable</SelectItem>
            <SelectItem value="unavoidable">Has unavoidable</SelectItem>
            <SelectItem value="unreviewed">Not reviewed yet</SelectItem>
          </SelectContent>
        </Select>
        <Select value={filters.tag || ALL} onValueChange={v => onFilters({ ...filters, tag: v === ALL ? "" : v })}>
          <SelectTrigger className="w-full min-w-0" aria-label="Tag"><SelectValue /></SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL}>All tags</SelectItem>
            {tags.map(t => <SelectItem key={t} value={t}>{t}</SelectItem>)}
          </SelectContent>
        </Select>
      </div>
      <div className="flex justify-between border-t px-4 py-2 text-xs text-faint">
        <span>{shown.length} game{shown.length === 1 ? "" : "s"}</span><span>newest first</span>
      </div>
      <nav className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-2 pb-4" aria-label="Games">
        {shown.map(m => (
          <button key={m.match_id} onClick={() => onOpen(m.match_id)} aria-current={m.match_id === currentId}
            className={cn("grid w-full grid-cols-[auto_minmax(0,1fr)] items-center gap-3 rounded-lg border border-transparent p-3 text-left",
              "hover:bg-surface-2 aria-[current=true]:border-input aria-[current=true]:bg-surface-2 aria-[current=true]:shadow-[inset_3px_0_0_var(--color-gold)]")}>
            <Portrait champKey={m.champion_key} patch={m.patch} label={m.champion} />
            <span className="min-w-0">
              <span className="flex items-baseline justify-between gap-2">
                <span className="truncate font-heading text-base font-semibold tracking-wide">{m.champion}</span>
                <span className={cn("text-xs", m.win ? "text-green" : "text-red")}>{m.win ? "Win" : "Loss"}</span>
              </span>
              <span className="flex gap-2 truncate text-xs text-muted-foreground">
                <span className="font-heading text-sm font-semibold text-foreground tabular-nums">{m.kda}</span>
                <span className="truncate">{ROLES[m.position] || m.position}, {QUEUES[m.queue_id ?? -1] || "Custom"}</span>
              </span>
              <span className="block truncate text-xs text-faint">{m.played}, {mmss(m.duration)} long</span>
              <span className="mt-1.5 flex flex-wrap gap-1">
                {m.verdicts.length ? m.verdicts.map((v, i) => <Dot key={i} verdict={v} />)
                  : <span className="text-xs text-muted-foreground">no deaths</span>}
              </span>
            </span>
          </button>
        ))}
        {!shown.length && <div className="px-3 py-6 text-muted-foreground">No games match these filters.</div>}
      </nav>
    </div>
  )
}
