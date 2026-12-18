// Summoner's Rift with a pin for each death. Riot map coordinates run 0..~14900 on both axes,
// with y pointing up, so y is flipped for the screen.
import { cn } from "@/lib/utils"
import { mmss, verdictStyle } from "@/lib/format"
import type { Death } from "@/lib/types"

const MAX = 14900
const MAP = "https://ddragon.leagueoflegends.com/cdn/6.8.1/img/map/map11.png"

export function DeathMap({ deaths, current, onPick }: { deaths: Death[]; current: number; onPick: (i: number) => void }) {
  return (
    <div role="img" aria-label="Map of where each death happened"
      className="relative mx-auto aspect-square w-full max-w-[340px] overflow-hidden rounded-lg bg-[#0d1a14] bg-cover bg-center"
      style={{ backgroundImage: `url(${MAP})` }}>
      <div className="pointer-events-none absolute inset-0 bg-black/30" />
      {deaths.filter(d => d.position).map(d => (
        <button key={d.index} onClick={() => onPick(d.index)} aria-current={d.index === current}
          title={`Death ${d.index} at ${mmss(d.time_s)}`}
          style={{ left: `${(100 * d.position!.x) / MAX}%`, top: `${100 - (100 * d.position!.y) / MAX}%` }}
          className={cn("absolute z-[1] grid size-[18px] -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full border-2 border-background font-heading text-[11px] font-bold text-black",
            verdictStyle(d.review?.verdict).solid, "aria-[current=true]:z-[2] aria-[current=true]:size-6 aria-[current=true]:ring-2 aria-[current=true]:ring-foreground")}>
          {d.index}
        </button>
      ))}
    </div>
  )
}
