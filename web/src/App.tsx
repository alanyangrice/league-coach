// Page wiring: data, routing (#match/death in the address bar), the drawer on small windows,
// keyboard shortcuts, and the layout that follows the main area's own width.
import { useCallback, useEffect, useRef, useState } from "react"
import { Menu } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet"
import { Skeleton } from "@/components/ui/skeleton"
import { getMatch, getMatches } from "@/lib/api"
import { mmss } from "@/lib/format"
import type { MatchDetail, MatchSummary } from "@/lib/types"
import { GameList, type Filters } from "@/components/GameList"
import { MatchHeader } from "@/components/MatchHeader"
import { NotesCard } from "@/components/NotesCard"
import { Player, type PlayerHandle, type View } from "@/components/Player"
import { Review } from "@/components/Review"

function Brand() {
  return (
    <div className="flex items-center gap-2.5 px-4 pb-3 pt-4">
      <img src="/favicon.svg" alt="" className="size-7" />
      <h1 className="font-heading text-xl font-bold tracking-wide">League Coach</h1>
    </div>
  )
}

function Empty({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="grid min-h-[50vh] place-items-center p-8 text-center">
      <div className="max-w-md space-y-2">
        <h2 className="font-heading text-2xl font-semibold">{title}</h2>
        <p className="text-muted-foreground">{children}</p>
      </div>
    </div>
  )
}

export default function App() {
  const [matches, setMatches] = useState<MatchSummary[] | null>(null)
  const [offline, setOffline] = useState(false)
  const [match, setMatch] = useState<MatchDetail | null>(null)
  const [index, setIndex] = useState(1)
  const [view, setView] = useState<View>("team")
  const [filters, setFilters] = useState<Filters>({ verdict: "", tag: "" })
  const [drawer, setDrawer] = useState(false)
  const [now, setNow] = useState(-99)
  const [aspect, setAspect] = useState(16 / 9)   // the recording's shape: 21:9 ultrawide, 16:9 laptop...
  const player = useRef<PlayerHandle>(null)

  const loadMatches = useCallback(async () => {
    try { const ms = await getMatches(); setMatches(ms); setOffline(false); return ms }
    catch { setOffline(true); return null }
  }, [])

  const openMatch = useCallback(async (id: string, i = 1) => {
    const m = await getMatch(id)
    setMatch(m)
    setIndex(m.deaths.some(d => d.index === i) ? i : m.deaths[0]?.index ?? 0)
    setNow(-99)
  }, [])

  // Start: load the list, then the game and death in the address bar (or the newest game).
  useEffect(() => {
    loadMatches().then(ms => {
      if (!ms?.length) return
      const [id, i] = location.hash.slice(1).split("/")
      openMatch(ms.some(m => m.match_id === id) ? id : ms[0].match_id, Number(i) || 1)
    })
  }, [loadMatches, openMatch])

  useEffect(() => {
    if (match) history.replaceState(null, "", `#${match.match_id}${match.deaths.length ? `/${index}` : ""}`)
  }, [match, index])

  // New reviews appear without a reload.
  useEffect(() => {
    const id = window.setInterval(async () => {
      if (document.hidden || !matches) return
      const fresh = await getMatches().catch(() => null)
      const sig = (ms: MatchSummary[]) => JSON.stringify(ms.map(x => [x.match_id, x.reviewed]))
      if (fresh && sig(fresh) !== sig(matches)) {
        setMatches(fresh)
        if (match) setMatch(await getMatch(match.match_id))
      }
    }, 30000)
    return () => window.clearInterval(id)
  }, [matches, match])

  const death = match?.deaths.find(d => d.index === index)
  const pick = (i: number) => { setIndex(i); setNow(-99) }

  // Keyboard: Space/K play, ←/→ or J/L 2 s, V vision, F full screen, [ ] previous/next death.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (document.activeElement as HTMLElement | null)?.tagName
      if (["INPUT", "TEXTAREA", "SELECT"].includes(tag || "") || e.ctrlKey || e.metaKey || e.altKey) return
      const p = player.current
      if (!p || !match) return
      const k = e.key.toLowerCase()
      if (k === " " || k === "k") { e.preventDefault(); p.toggle() }
      else if (k === "arrowleft" || k === "j") p.nudge(-2)
      else if (k === "arrowright" || k === "l") p.nudge(2)
      else if (k === "v") p.switchView()
      else if (k === "f") p.fullscreen()
      else if (k === "[" || k === "]") {
        const ds = match.deaths, at = ds.findIndex(d => d.index === index) + (k === "]" ? 1 : -1)
        if (ds[at]) pick(ds[at].index)
      }
    }
    document.addEventListener("keydown", onKey)
    return () => document.removeEventListener("keydown", onKey)
  }, [match, index])

  const summary = matches?.find(m => m.match_id === match?.match_id)
  const list = matches && (
    <GameList matches={matches} filters={filters} onFilters={setFilters} currentId={match?.match_id}
      onOpen={id => { setDrawer(false); openMatch(id, 1) }} />
  )

  let body: React.ReactNode
  if (offline) body = <Empty title="The coach server isn't running">Start it with <code>start_coach.bat</code>, then reload this page.</Empty>
  else if (matches && !matches.length) body = <Empty title="No games yet">Leave <code>start_coach.bat</code> running with the League client open. Your games appear here on their own after they end.</Empty>
  else if (!match) body = <div className="space-y-6"><Skeleton className="h-14 w-80" /><Skeleton className="h-80 w-full" /></div>
  else body = (
    <>
      <MatchHeader match={match} summary={summary} current={index} onPick={pick} />
      {!death ? <Empty title="No deaths this game">Nothing to review here.</Empty> : (
        <div className="mt-5 grid grid-cols-1 gap-6 @min-[860px]/main:grid-cols-[minmax(0,1.3fr)_minmax(360px,1fr)] @min-[860px]/main:items-start
          @min-[1500px]/main:grid-cols-[minmax(0,min(calc((100dvh-300px)*var(--clip-aspect)),60cqi))_minmax(480px,1fr)]"
          style={{ ["--clip-aspect" as string]: aspect }}>
          <div className="contents @min-[860px]/main:sticky @min-[860px]/main:top-4 @min-[860px]/main:flex @min-[860px]/main:flex-col @min-[860px]/main:gap-4">
            <div className="sticky top-0 z-10 -mx-[var(--gutter)] @min-[860px]/main:static @min-[860px]/main:mx-0 [@media(max-height:520px)_and_(orientation:landscape)]:static [@media(max-height:520px)_and_(orientation:landscape)]:mx-0">
              <Player ref={player} key={`${match.match_id}/${death.index}`} matchId={match.match_id} death={death}
                view={view} onView={setView} onTime={setNow} onAspect={setAspect} />
            </div>
            <div className="order-3 @min-[860px]/main:order-none">
              <NotesCard matchId={match.match_id} death={death} onSaved={() => loadMatches()} />
            </div>
          </div>
          <div className="order-2 min-w-0 @container/review @min-[860px]/main:order-none">
            <Review match={match} death={death} patch={summary?.patch} now={now}
              onSeek={(t, lead) => player.current?.seekRel(t, lead)} onPick={pick} />
          </div>
        </div>
      )}
    </>
  )

  return (
    <div className="grid h-dvh grid-cols-1 grid-rows-[auto_minmax(0,1fr)] min-[960px]:grid-cols-[clamp(260px,22vw,340px)_minmax(0,1fr)] min-[960px]:grid-rows-1"
      style={{ ["--gutter" as string]: "clamp(12px, 2.2vw, 32px)" }}>
      <header className="flex min-w-0 items-center gap-2 border-b bg-sidebar px-3 py-2 pt-[max(8px,env(safe-area-inset-top))] min-[960px]:hidden">
        <Button variant="ghost" size="icon" className="size-[var(--tap)]" aria-label="Show games" onClick={() => setDrawer(true)}><Menu /></Button>
        <span className="truncate font-heading text-lg font-semibold">
          {match && death ? `${match.champion}, death ${death.index} at ${mmss(death.time_s)}` : "League Coach"}
        </span>
      </header>

      <aside className="hidden min-h-0 flex-col border-r bg-sidebar min-[960px]:flex" aria-label="Games">
        <Brand />{list}
      </aside>
      <Sheet open={drawer} onOpenChange={setDrawer}>
        <SheetContent side="left" className="flex w-[min(88vw,360px)] flex-col gap-0 bg-sidebar p-0 pb-[env(safe-area-inset-bottom)]">
          <SheetTitle className="sr-only">Games</SheetTitle>
          <SheetDescription className="sr-only">Your captured games, newest first</SheetDescription>
          <Brand />{list}
        </SheetContent>
      </Sheet>

      <main className="@container/main min-w-0 overflow-y-auto">
        <div className="mx-auto max-w-[3400px] px-[var(--gutter)] pb-12 pt-6 max-[959px]:pt-4">{body}</div>
      </main>
    </div>
  )
}
