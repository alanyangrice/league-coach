// The coach's review of one death, laid out like a coach's notes: the verdict, your rule for
// next game (the one loud element), the decision, what happened, and the rest folded away.
import { useRef, type ReactNode } from "react"
import { Play } from "lucide-react"
import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"
import { ERROR_TYPE, mmss, ROLE_NAME, signed, verdictStyle, WORTH } from "@/lib/format"
import type { Death, MatchDetail } from "@/lib/types"
import { DeathMap } from "./DeathMap"
import { Portrait } from "./Portrait"
import { VerdictPill } from "./VerdictPill"

const TOOL: Record<string, string> = {
  get_frames: "Looked at frames", timeline: "Read the timeline", player_state: "Checked a player",
  list_views: "Listed the views", request_pov: "Asked for another player's view", past_deaths: "Looked at past deaths",
}
const VIEW: Record<string, string> = { me_team: "your screen", me_nofog: "no-fog view" }
const CROP: Record<string, string> = { full: "full screen", minimap: "minimap", hud: "champion panel", sides: "scoreboard" }
const SOURCE: Record<string, string> = {
  my_team_view: "your screen", my_minimap: "your minimap", my_panel: "your champion panel", scoreboard: "scoreboard",
  visible_event: "kill feed or announcement", no_fog: "no-fog view", enemy_view: "enemy's view", ally_view: "ally's view", hidden_data: "match data",
}
function describe(x: { tool: string; input?: Record<string, unknown>; summary?: string }) {
  const a = (x.input || {}) as Record<string, number & string>
  if (x.tool === "get_frames") return `${VIEW[a.view] || `${a.view}'s view`}, ${CROP[a.crop] || a.crop}, ${signed(a.from_s)} to ${signed(a.to_s)}`
  if (x.tool === "timeline") return `${signed(a.from_s)} to ${signed(a.to_s)}`
  if (x.tool === "player_state") return `${a.champion} at ${signed(a.at_s)}`
  if (x.tool === "request_pov") return `${a.champion}: ${a.reason}`
  if (x.tool === "past_deaths") return a.cause
  return x.summary || ""
}

function Section({ title, aside, children, className }: { title: string; aside?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={cn("break-inside-avoid border-t pt-4", className)}>
      <div className="mb-2 flex items-baseline gap-3">
        <h3 className="font-heading text-lg font-semibold tracking-wide">{title}</h3>
        {aside && <div className="ml-auto text-sm text-muted-foreground">{aside}</div>}
      </div>
      {children}
    </section>
  )
}

function Fold({ title, children, open }: { title: string; children: ReactNode; open?: boolean }) {
  return (
    <details open={open} className="group break-inside-avoid border-t pt-4">
      <summary className="flex cursor-pointer list-none items-center gap-2 font-heading text-lg font-semibold tracking-wide [&::-webkit-details-marker]:hidden">
        {title}
        <span className="ml-auto text-xl text-faint group-open:rotate-45 transition-transform">+</span>
      </summary>
      <div className="mt-2">{children}</div>
    </details>
  )
}

function Facts({ rows }: { rows: [string, string | undefined][] }) {
  return (
    <dl className="grid grid-cols-[minmax(96px,auto)_1fr] gap-x-4 gap-y-1.5">
      {rows.filter(([, v]) => v).map(([k, v]) => (
        <div key={k} className="contents"><dt className="text-sm text-muted-foreground">{k}</dt><dd className="m-0">{v}</dd></div>
      ))}
    </dl>
  )
}

export function Review({ match, death, patch, now, onSeek, onPick }: {
  match: MatchDetail; death: Death; patch?: string; now: number
  onSeek: (t: number, lead?: number) => void; onPick: (i: number) => void
}) {
  const r = death.review
  const v = verdictStyle(r?.verdict)
  const list = useRef<HTMLOListElement>(null)
  const nowIndex = r ? r.sequence.reduce((best, s, k) => (s.t <= now + 0.3 ? k : best), -1) : -1

  const killers = (
    <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
      <span className="flex">
        {[death.killer_key, ...death.assister_keys].map((k, i) => (
          <Portrait key={k + i} champKey={k} patch={patch} size="sm" enemy label={i ? death.assisters[i - 1] : death.killer}
            className={i ? "-ml-1.5" : ""} />
        ))}
      </span>
      <span>Killed by <b className="text-foreground">{death.killer}</b>
        {death.assisters.length > 0 && <> with {death.assisters.join(", ")}</>} at {mmss(death.time_s)}</span>
    </div>
  )
  const map = (
    <Section title="Where you died" aside="all deaths this game">
      <DeathMap deaths={match.deaths} current={death.index} onPick={onPick} />
    </Section>
  )

  if (!r) {
    return (
      <div className="flex flex-col gap-5">
        <div className="space-y-3">
          <VerdictPill verdict={null} />
          <p className="text-muted-foreground">This death hasn't been reviewed yet. The coach reviews new games on its own, or run{" "}
            <code className="rounded bg-muted px-1">python -m leaguecoach.review --match {match.match_id}</code>.</p>
          {killers}
        </div>
        {map}
      </div>
    )
  }
  const dp = r.decision_point
  const lesson = typeof r.lesson === "string" ? null : r.lesson
  const looks = (r.investigation || []).filter(x => x.tool !== "submit_review")

  return (
    <article className="flex flex-col gap-5">
      {/* Verdict */}
      <header className={cn("border-l-4 pl-4", v.border)}>
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <VerdictPill verdict={r.verdict} />
          <span className="text-sm text-faint">{r.confidence} confidence</span>
          {r.mode === "investigated" && (
            <span className="rounded-full border border-teal/40 px-2.5 py-0.5 text-xs text-teal"
              title="Looked at again by the investigator, with more frames and other players' views">
              checked {r.usage?.tool_calls ?? looks.length} more times
            </span>
          )}
        </div>
        <p className="text-[clamp(1.02rem,0.95rem+0.3vw,1.2rem)] font-medium leading-relaxed">{r.headline}</p>
        <div className="mt-3 flex flex-wrap gap-1.5 text-xs">
          {r.primary_cause && <span className={cn("rounded-full border px-2.5 py-0.5 font-semibold text-foreground", v.border)}>{r.primary_cause}</span>}
          {r.causes.filter(c => c !== r.primary_cause).map(c => (
            <span key={c} className="rounded-full border px-2.5 py-0.5 text-muted-foreground">{c}</span>))}
          {r.error_type && <span className="rounded-full border border-teal/40 px-2.5 py-0.5 text-teal">mistake in {ERROR_TYPE[r.error_type] || r.error_type}</span>}
        </div>
        <div className="mt-3">{killers}</div>
      </header>

      {/* The one loud element: the rule to take into the next game */}
      <section className="rounded-xl bg-gold px-5 py-4 text-[#1a1406]" aria-label="Your rule for next game">
        <h3 className="font-heading text-sm font-bold tracking-wide opacity-75">Your rule for next game</h3>
        {lesson ? (
          <div className="mt-1.5 space-y-1.5 text-[1.05rem] leading-snug">
            <p><span className="font-heading font-bold">When</span> {lesson.trigger.replace(/^when\s+/i, "")}</p>
            <p><span className="font-heading font-bold">Do this:</span> {lesson.action}</p>
          </div>
        ) : <p className="mt-1.5 text-[1.05rem] leading-snug">{r.lesson as string}</p>}
      </section>

      <div className="flex flex-col gap-5 @min-[760px]/review:block @min-[760px]/review:columns-2 @min-[760px]/review:gap-8 @min-[760px]/review:[&>*]:mb-5">
        <Section title="The decision that mattered"
          aside={<Button variant="ghost" size="sm" className="h-8 text-gold" onClick={() => onSeek(dp.t, 3)}><Play />Watch at {signed(dp.t)}</Button>}>
          <div className="grid gap-2">
            <div className="rounded-lg bg-surface-2 p-3">
              <div className="mb-0.5 text-sm text-muted-foreground">What you did</div>{dp.what_you_did}</div>
            <div className="rounded-lg border-l-4 border-gold bg-gold/10 p-3">
              <div className="mb-0.5 text-sm text-gold">Better</div>{dp.better_option}</div>
          </div>
        </Section>

        <Section title="What happened" aside="tap a line to watch it">
          <ol ref={list} className="relative m-0 list-none p-0 before:absolute before:bottom-2 before:left-[51px] before:top-2 before:w-0.5 before:bg-border">
            {r.sequence.map((s, k) => {
              const key = Math.abs(s.t - dp.t) < 0.6
              return (
                <li key={k} data-now={k === nowIndex} onClick={() => onSeek(s.t, 2)}
                  className={cn("grid cursor-pointer grid-cols-[44px_16px_1fr] items-start gap-2 rounded-md px-1 py-1.5 hover:bg-surface-2",
                    k === nowIndex && "bg-teal/10")}>
                  <span className={cn("pt-px text-right font-heading font-semibold tabular-nums", key ? "text-gold" : "text-teal")}>{signed(s.t)}</span>
                  <span className={cn("relative z-[1] mx-auto mt-1.5 size-2.5 rounded-full border-2",
                    key ? "border-gold bg-gold" : k === nowIndex ? "border-teal bg-teal" : "border-teal bg-card")} />
                  <span>{s.event}</span>
                </li>
              )
            })}
          </ol>
        </Section>

        {r.info_state && (
          <Section title="What you knew" aside={`at ${signed(r.info_state.t)}, your team's vision`}>
            <Facts rows={[["Enemy jungler", r.info_state.enemy_jungler_last_seen], ["Missing", r.info_state.enemies_missing],
              ["Flash", r.info_state.flash_up], ["Allies near", r.info_state.allies_in_reach], ["Wave", r.info_state.wave]]} />
          </Section>
        )}

        <Section title="What you could see"><p className="leading-relaxed">{r.what_you_could_see}</p></Section>

        {r.execution && <Section title="In the fight"><p className="leading-relaxed">{r.execution}</p></Section>}

        {r.death_value && (
          <Section title="Was the death worth it?"
            aside={<span className={cn("rounded-full border px-2.5 py-0.5 text-xs", WORTH[r.death_value.worth_it])}>{r.death_value.worth_it}</span>}>
            <Facts rows={[["Enemy got", r.death_value.enemy_gained], ["Your team got", r.death_value.team_gained]]} />
          </Section>
        )}

        {r.role_checks?.length ? (
          <Fold title={`${ROLE_NAME[r.usage?.role || ""] || "Role"} checklist`} open>
            <ul className="m-0 grid list-none gap-2.5 p-0">
              {r.role_checks.map(c => (
                <li key={c.check}><div className="text-sm font-semibold text-muted-foreground">{c.check}</div>{c.finding}</li>))}
            </ul>
          </Fold>
        ) : null}

        {map}

        {looks.length > 0 && (
          <Fold title={`How the coach checked (${looks.length})`}>
            <ul className="m-0 grid list-none gap-2 p-0">
              {looks.map((x, i) => (
                <li key={i}><div className="text-sm font-semibold text-muted-foreground">{TOOL[x.tool] || x.tool}{x.error ? " (failed)" : ""}</div>{describe(x)}</li>))}
            </ul>
            {r.verdict_evidence?.length ? (
              <>
                <h4 className="mb-2 mt-4 font-heading font-semibold">The verdict rests on</h4>
                <ul className="m-0 grid list-none gap-2 p-0">
                  {r.verdict_evidence.map((e, i) => (
                    <li key={i}><div className="text-sm font-semibold text-muted-foreground">From {SOURCE[e.source] || e.source}</div>{e.fact}</li>))}
                </ul>
              </>
            ) : null}
          </Fold>
        )}

        <Fold title="Hindsight from the no-fog view"><p className="leading-relaxed text-muted-foreground">
          Not part of the verdict. {r.hindsight}</p></Fold>
        {r.uncertain && <Fold title="What the coach wasn't sure about"><p className="leading-relaxed text-muted-foreground">{r.uncertain}</p></Fold>}
      </div>
    </article>
  )
}
