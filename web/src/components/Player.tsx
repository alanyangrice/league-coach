// The clip player: team-vision / no-fog switch that keeps your place, a scrub bar with the
// review's moments marked on it, and controls sized for touch.
import { forwardRef, useCallback, useEffect, useImperativeHandle, useRef, useState } from "react"
import { Maximize } from "lucide-react"
import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"
import { clipUrl } from "@/lib/api"
import { mmss, signed } from "@/lib/format"
import type { Death } from "@/lib/types"

export type View = "team" | "all"
export interface PlayerHandle {
  toggle(): void
  nudge(s: number): void
  seekRel(t: number, lead?: number): void
  switchView(): void
  fullscreen(): void
}

const ctl = "h-[var(--tap)] px-3"

export const Player = forwardRef<PlayerHandle, {
  matchId: string; death: Death; view: View; onView: (v: View) => void; onTime: (rel: number) => void
  onAspect?: (a: number) => void
}>(function Player({ matchId, death, view, onView, onTime, onAspect }, ref) {
  const vid = useRef<HTMLVideoElement>(null)
  const wrap = useRef<HTMLDivElement>(null)
  const scrub = useRef<HTMLDivElement>(null)
  const r = death.review
  const deathAt = death.time_s - death.clip_start_s          // seconds into the clip
  const [cur, setCur] = useState<View>(death.clips[view] ? view : "team")
  const [now, setNow] = useState(0)
  const [len, setLen] = useState(deathAt + 2)
  const [paused, setPaused] = useState(true)
  const [slow, setSlow] = useState(false)
  const [aspect, setAspect] = useState(16 / 9)
  const pending = useRef<{ t: number; play: boolean } | null>(null)

  // Load a view. The first load starts 12 s before the death; switching keeps your place.
  const load = useCallback((v: View, keep: boolean) => {
    const el = vid.current, file = death.clips[v]
    if (!el || !file) return
    pending.current = { t: keep ? el.currentTime : Math.max(0, deathAt - 12), play: keep && !el.paused }
    el.src = clipUrl(matchId, file)
    setCur(v)
    onView(v)
  }, [death, deathAt, matchId, onView])

  useEffect(() => { load(death.clips[view] ? view : "team", false) }, [death]) // eslint-disable-line react-hooks/exhaustive-deps

  const onMeta = () => {
    const el = vid.current!
    setLen(el.duration || deathAt + 2)
    if (el.videoWidth) { setAspect(el.videoWidth / el.videoHeight); onAspect?.(el.videoWidth / el.videoHeight) }
    if (pending.current) {
      el.currentTime = pending.current.t
      el.playbackRate = slow ? 0.5 : 1
      if (pending.current.play) el.play()
      pending.current = null
    }
  }
  const onTimeUpdate = () => {
    const t = vid.current!.currentTime
    setNow(t)
    onTime(t - deathAt)
  }

  const api: PlayerHandle = {
    toggle: () => { const el = vid.current!; if (el.paused) el.play(); else el.pause() },
    nudge: s => { const el = vid.current!; el.currentTime = Math.max(0, Math.min(len, el.currentTime + s)) },
    seekRel: (t, lead = 2) => { const el = vid.current!; el.currentTime = Math.max(0, deathAt + t - lead); el.play() },
    switchView: () => load(cur === "team" ? "all" : "team", true),
    fullscreen: () => { if (document.fullscreenElement) document.exitFullscreen(); else wrap.current?.requestFullscreen?.() },
  }
  useImperativeHandle(ref, () => api)

  // Drag to scrub (mouse, pen and touch).
  const seekTo = (x: number) => {
    const b = scrub.current!.getBoundingClientRect()
    vid.current!.currentTime = len * Math.min(1, Math.max(0, (x - b.left) / b.width))
  }
  const pct = (t: number) => `${(100 * t) / len}%`
  const rel = now - deathAt

  return (
    <div className="@container/player overflow-hidden rounded-xl border bg-black @max-[859px]/main:rounded-none @max-[859px]/main:border-x-0" style={{ ["--aspect" as string]: aspect }}>
      <div ref={wrap} className="relative bg-black">
        <video ref={vid} preload="auto" playsInline onClick={api.toggle} onLoadedMetadata={onMeta}
          onTimeUpdate={onTimeUpdate} onPlay={() => setPaused(false)} onPause={() => setPaused(true)}
          className="block w-full bg-black" style={{ aspectRatio: aspect }} />
        <div className={cn("pointer-events-none absolute left-2.5 top-2.5 rounded-md bg-black/65 px-2 py-0.5 text-xs font-semibold backdrop-blur",
          cur === "team" ? "text-teal" : "text-amber")}>
          {cur === "team" ? "Your team's vision" : "No fog, hindsight only"}
        </div>
      </div>
      <div className="border-t bg-card px-4 py-3 @max-[859px]/main:px-3 @max-[859px]/main:py-2">
        <div ref={scrub} role="slider" tabIndex={0} aria-label="Clip position" aria-valuemin={0}
          aria-valuemax={Math.round(len)} aria-valuenow={Math.round(now)}
          className="relative h-7 cursor-pointer touch-none"
          onPointerDown={e => { scrub.current!.setPointerCapture(e.pointerId); seekTo(e.clientX) }}
          onPointerMove={e => { if (scrub.current!.hasPointerCapture(e.pointerId)) seekTo(e.clientX) }}
          onKeyDown={e => {
            if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
              e.stopPropagation(); e.preventDefault(); vid.current!.currentTime += e.key === "ArrowLeft" ? -1 : 1
            }
          }}>
          <div className="absolute inset-x-0 top-[11px] h-1.5 rounded-full bg-surface-3" />
          <div className="absolute left-0 top-[11px] h-1.5 rounded-full bg-muted-foreground" style={{ width: pct(now) }} />
          {r?.sequence.map((s, i) => (
            <span key={i} title={`${signed(s.t)} ${s.event}`} style={{ left: pct(deathAt + s.t) }}
              className="absolute top-1 h-5 w-1 -translate-x-1/2 rounded-sm bg-teal opacity-85" />
          ))}
          {r?.decision_point && <span title="key decision" style={{ left: pct(deathAt + r.decision_point.t) }}
            className="absolute top-1 h-5 w-[5px] -translate-x-1/2 rounded-sm bg-gold" />}
          <span title="death" style={{ left: pct(deathAt) }} className="absolute top-1 h-5 w-[5px] -translate-x-1/2 rounded-sm bg-red" />
          <div className="absolute top-1.5 size-4 -translate-x-1/2 rounded-full bg-foreground shadow" style={{ left: pct(now) }} />
        </div>
        <div className="mt-0.5 flex justify-between text-xs tabular-nums text-faint">
          <span>{mmss(now)}</span><span>{rel < 0 ? `${signed(rel)} to death` : rel < 0.5 ? "death" : ""}</span><span>{mmss(len)}</span>
        </div>
        <div className="mt-2 flex flex-wrap items-center gap-2 @max-[620px]/player:gap-1.5 @max-[620px]/player:[&_button]:px-2.5">
          <Button variant="secondary" className={ctl} onClick={api.toggle} aria-label={paused ? "Play" : "Pause"}>{paused ? "▶" : "❚❚"}</Button>
          {/* On phones the scrub bar does this job, so the controls fit on one line under a sticky clip. */}
          <Button variant="secondary" className={cn(ctl, "@max-[460px]/player:hidden")} onClick={() => api.nudge(-2)} aria-label="Back 2 seconds">−2s</Button>
          <Button variant="secondary" className={cn(ctl, "@max-[460px]/player:hidden")} onClick={() => api.nudge(2)} aria-label="Forward 2 seconds">+2s</Button>
          <div className="inline-flex overflow-hidden rounded-md border" role="group" aria-label="Vision">
            <Button variant="ghost" aria-pressed={cur === "team"} onClick={() => load("team", true)}
              className={cn(ctl, "rounded-none aria-pressed:bg-teal/15 aria-pressed:text-teal")}>Your vision</Button>
            <Button variant="ghost" aria-pressed={cur === "all"} disabled={!death.clips.all} onClick={() => load("all", true)}
              className={cn(ctl, "rounded-none border-l aria-pressed:bg-amber/15 aria-pressed:text-amber")}>No fog</Button>
          </div>
          <Button variant="secondary" className={ctl} onClick={() => api.seekRel(0, 5)}><span className="@max-[620px]/player:hidden">5 s before death</span><span className="hidden @max-[620px]/player:inline">−5s</span></Button>
          <Button variant="secondary" aria-pressed={slow} className={cn(ctl, "aria-pressed:text-gold")}
            onClick={() => { const s = !slow; setSlow(s); vid.current!.playbackRate = s ? 0.5 : 1 }}>0.5×</Button>
          <span className="flex-1 @max-[620px]/player:hidden" />
          <Button variant="ghost" className={ctl} onClick={api.fullscreen} aria-label="Full screen"><Maximize /></Button>
        </div>
        <div className="mt-2 flex flex-wrap gap-3 text-xs text-faint @max-[859px]/main:hidden">
          <span><i className="mr-1.5 inline-block size-2 rounded-sm bg-teal" />review moment</span>
          <span><i className="mr-1.5 inline-block size-2 rounded-sm bg-gold" />key decision</span>
          <span><i className="mr-1.5 inline-block size-2 rounded-sm bg-red" />death</span>
          <span className="flex-1" />
          <span className="[@media(pointer:coarse)]:hidden">Space to play, arrow keys to skip 2 s, V to switch vision, F for full screen</span>
        </div>
      </div>
    </div>
  )
})
