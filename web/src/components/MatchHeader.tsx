// Match header: champion, result, stats, the whole game as a strip with each death on it, and the death tabs.
import { useEffect, useRef } from "react"
import { cn } from "@/lib/utils"
import { mmss, QUEUES, ROLES, verdictStyle } from "@/lib/format"
import type { MatchDetail, MatchSummary } from "@/lib/types"
import { Portrait } from "./Portrait"
import { VerdictPill } from "./VerdictPill"

function Stat({ value, label, className }: { value: string | number; label: string; className?: string }) {
  return (
    <div className="min-w-0 border-l pl-3 first:border-l-0 first:pl-0">
      <b className={cn("block font-heading text-2xl font-semibold leading-tight tabular-nums @max-[600px]/main:text-xl", className)}>{value}</b>
      <span className="text-xs text-muted-foreground">{label}</span>
    </div>
  )
}

export function MatchHeader({ match, summary, current, onPick }: {
  match: MatchDetail; summary?: MatchSummary; current: number; onPick: (i: number) => void
}) {
  const s = summary
  const dur = s?.duration || Math.max(60, ...match.deaths.map(d => d.time_s + 60))
  const count = (v: string) => match.deaths.filter(d => d.review?.verdict === v).length
  const ticks: number[] = []
  for (let m = 5; m * 60 < dur; m += 5) ticks.push(m)
  const tabs = useRef<HTMLDivElement>(null)
  // Keep the selected tab in view sideways only (scrollIntoView would also scroll the page).
  useEffect(() => {
    const box = tabs.current, tab = box?.querySelector<HTMLElement>("[aria-selected=true]")
    if (!box || !tab) return
    if (tab.offsetLeft < box.scrollLeft) box.scrollLeft = tab.offsetLeft - 8
    else if (tab.offsetLeft + tab.offsetWidth > box.scrollLeft + box.clientWidth) box.scrollLeft = tab.offsetLeft + tab.offsetWidth - box.clientWidth + 8
  }, [current])

  return (
    <>
      <section className="flex flex-wrap items-center gap-4">
        <Portrait champKey={match.champion_key} patch={s?.patch} label={match.champion} size="lg" />
        <div className="min-w-0 flex-[1_1_260px]">
          <h2 className="flex flex-wrap items-baseline gap-2 font-heading text-[clamp(1.4rem,1.15rem+0.8vw,2rem)] font-bold tracking-wide">
            {match.champion} <span className={s?.win ? "text-green" : "text-red"}>{s?.win ? "Victory" : "Defeat"}</span>
          </h2>
          <div className="flex flex-wrap gap-x-3 text-sm text-muted-foreground">
            <span>{ROLES[s?.position || ""] || ""}</span><span>{QUEUES[s?.queue_id ?? -1] || "Custom"}</span>
            <span>{s?.played}</span><span>Patch {s?.patch}</span>
          </div>
        </div>
        <div className="flex flex-wrap gap-x-5 gap-y-2 @max-[600px]/main:grid @max-[600px]/main:w-full @max-[600px]/main:grid-cols-4 @max-[600px]/main:gap-x-3">
          <Stat value={s?.kda || ""} label="KDA" />
          <Stat value={mmss(dur)} label="length" />
          <Stat value={count("avoidable")} label="avoidable" className="text-red" />
          <Stat value={count("partly avoidable")} label="partly" className="text-amber" />
        </div>
      </section>

      {match.deaths.length > 0 && (
        <>
          <div className="mt-4 pb-[18px]" aria-label="Deaths across the game">
            <div className="relative h-[34px] rounded-md border bg-card">
              {ticks.map(m => (
                <span key={m} className="absolute inset-y-0 w-px bg-border" style={{ left: `${(100 * m * 60) / dur}%` }}>
                  <span className="absolute -bottom-[18px] -translate-x-1/2 text-[11px] text-faint">{m}m</span>
                </span>
              ))}
              {match.deaths.map(d => {
                const v = verdictStyle(d.review?.verdict)
                return (
                  <button key={d.index} onClick={() => onPick(d.index)} aria-current={d.index === current}
                    title={`Death ${d.index} at ${mmss(d.time_s)}${d.review ? ": " + d.review.verdict : ""}`}
                    style={{ left: `${Math.min(98.5, Math.max(1.5, (100 * d.time_s) / dur))}%` }}
                    className={cn("absolute top-1/2 grid size-[22px] -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full border-2 text-[11px] font-bold",
                      v.border, v.bg, "hover:text-black aria-[current=true]:text-black aria-[current=true]:ring-2 aria-[current=true]:ring-offset-2 aria-[current=true]:ring-offset-background",
                      d.review?.verdict === "avoidable" ? "hover:bg-red aria-[current=true]:bg-red aria-[current=true]:ring-red"
                        : d.review?.verdict === "partly avoidable" ? "hover:bg-amber aria-[current=true]:bg-amber aria-[current=true]:ring-amber"
                        : d.review?.verdict === "unavoidable" ? "hover:bg-green aria-[current=true]:bg-green aria-[current=true]:ring-green"
                        : "hover:bg-faint aria-[current=true]:bg-faint aria-[current=true]:ring-faint")}>
                    {d.index}
                  </button>
                )
              })}
            </div>
          </div>
          <div ref={tabs} role="tablist" aria-label="Deaths"
            className="mt-6 flex snap-x gap-2 overflow-x-auto pb-2 pt-1 [scrollbar-width:thin] @max-[600px]/main:mt-4">
            {match.deaths.map(d => (
              <button key={d.index} role="tab" aria-selected={d.index === current} onClick={() => onPick(d.index)}
                className="flex flex-none snap-start flex-col items-start gap-0.5 rounded-lg border bg-card px-3 py-2 hover:bg-surface-2 aria-selected:border-gold aria-selected:bg-gold/15">
                <span className="font-heading font-semibold">Death {d.index} <span className="font-medium text-muted-foreground">at {mmss(d.time_s)}</span></span>
                <VerdictPill verdict={d.review?.verdict} />
              </button>
            ))}
          </div>
        </>
      )}
    </>
  )
}
