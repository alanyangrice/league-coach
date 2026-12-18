import { cn } from "@/lib/utils"
import { verdictStyle } from "@/lib/format"
import type { Verdict } from "@/lib/types"

export function VerdictPill({ verdict, className }: { verdict: Verdict | null | undefined; className?: string }) {
  const v = verdictStyle(verdict)
  return (
    <span className={cn("inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-semibold", v.bg, v.text, className)}>
      <span className={cn("size-[7px] rounded-full", v.solid)} />
      {verdict || "not reviewed"}
    </span>
  )
}

export function Dot({ verdict }: { verdict: Verdict | null }) {
  return <span title={verdict || "not reviewed"} className={cn("size-2 rounded-full", verdictStyle(verdict).solid)} />
}
