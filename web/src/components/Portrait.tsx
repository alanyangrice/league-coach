import { useState } from "react"
import { cn } from "@/lib/utils"
import { portraitUrl } from "@/lib/format"

// Champion portrait from Riot's Data Dragon CDN; shows the initial when the image can't load.
export function Portrait({ champKey, patch, label = champKey, size = "md", enemy, className }: {
  champKey: string; patch?: string; label?: string; size?: "sm" | "md" | "lg"; enemy?: boolean; className?: string
}) {
  const [failed, setFailed] = useState(false)
  const px = { sm: "size-[26px] text-[11px]", md: "size-10 text-base", lg: "size-14 text-xl @max-[600px]/main:size-11" }[size]
  return (
    <span title={label}
      className={cn("relative grid flex-none place-items-center overflow-hidden rounded-full bg-surface-3 font-bold text-muted-foreground",
        "ring-1 ring-input", size === "lg" && "ring-2 ring-gold", enemy && "ring-red", px, className)}>
      {(label || "?")[0]}
      {!failed && (
        <img src={portraitUrl(champKey, patch)} alt="" loading="lazy" onError={() => setFailed(true)}
          className="absolute inset-0 size-full scale-[1.12] object-cover" />
      )}
    </span>
  )
}
