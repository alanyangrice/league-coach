// Your own notes on a death: agree/unsure/disagree with the verdict, tags, free text. Saves as you go.
import { useEffect, useRef, useState } from "react"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { saveNotes } from "@/lib/api"
import type { Death, Notes } from "@/lib/types"

export function NotesCard({ matchId, death, onSaved }: { matchId: string; death: Death; onSaved: (n: Notes) => void }) {
  const [agree, setAgree] = useState<Notes["agree"]>(death.notes.agree || null)
  const [tags, setTags] = useState((death.notes.tags || []).join(", "))
  const [note, setNote] = useState(death.notes.note || "")
  const [status, setStatus] = useState(death.notes.updated ? `Saved ${death.notes.updated.slice(11, 16)}` : "")
  const timer = useRef<number | undefined>(undefined)

  useEffect(() => {
    setAgree(death.notes.agree || null); setTags((death.notes.tags || []).join(", ")); setNote(death.notes.note || "")
    setStatus(death.notes.updated ? `Saved ${death.notes.updated.slice(11, 16)}` : "")
  }, [death])

  const save = async (next: { agree?: Notes["agree"]; tags?: string; note?: string } = {}) => {
    setStatus("Saving…")
    try {
      const n = await saveNotes(matchId, death.index, {
        note: next.note ?? note, tags: (next.tags ?? tags).split(","), agree: next.agree === undefined ? agree : next.agree,
      })
      death.notes = n
      setStatus(`Saved ${n.updated?.slice(11, 16)}`)
      onSaved(n)
    } catch {
      setStatus("Not saved: the coach server isn't running. Start it with start_coach.bat.")
    }
  }

  return (
    <section className="rounded-xl border bg-card p-4">
      <div className="mb-3 flex flex-wrap items-center gap-3">
        <h3 className="font-heading text-lg font-semibold tracking-wide">Your notes</h3>
        <span className="ml-auto text-xs text-faint" aria-live="polite">{status}</span>
      </div>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <span className="text-sm text-muted-foreground">Do you agree with the verdict?</span>
        <ToggleGroup type="single" variant="outline" value={agree || ""}
          onValueChange={val => { const a = (val || null) as Notes["agree"]; setAgree(a); save({ agree: a }) }}>
          <ToggleGroupItem value="agree" className="h-[var(--tap)] px-3 data-[state=on]:bg-green/15 data-[state=on]:text-green">Agree</ToggleGroupItem>
          <ToggleGroupItem value="unsure" className="h-[var(--tap)] px-3">Not sure</ToggleGroupItem>
          <ToggleGroupItem value="disagree" className="h-[var(--tap)] px-3 data-[state=on]:bg-red/15 data-[state=on]:text-red">Disagree</ToggleGroupItem>
        </ToggleGroup>
      </div>
      <Input aria-label="Tags" className="mb-2 h-[var(--tap)]" placeholder="Tags, separated by commas: overextended, no vision, tilted"
        value={tags} onChange={e => setTags(e.target.value)} onBlur={() => save()} autoComplete="off" />
      <Textarea aria-label="Notes" className="min-h-24" placeholder="What were you thinking at the time? What would you do differently?"
        value={note} onChange={e => {
          const v = e.target.value; setNote(v)
          window.clearTimeout(timer.current); timer.current = window.setTimeout(() => save({ note: v }), 900)
        }} />
    </section>
  )
}
