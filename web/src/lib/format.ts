import type { Lesson, Verdict } from "./types"

export const mmss = (t: number | null | undefined) => {
  const s = Math.max(0, Math.round(t || 0))
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`
}
export const signed = (t: number) => `${t > 0 ? "+" : t < 0 ? "−" : ""}${Math.abs(Math.round(t))}s`

export const QUEUES: Record<number, string> = {
  420: "Ranked Solo", 440: "Ranked Flex", 400: "Normal Draft", 430: "Normal Blind", 490: "Quickplay", 450: "ARAM",
}
export const ROLES: Record<string, string> = { top: "Top", jungle: "Jungle", middle: "Mid", bottom: "Bot", utility: "Support" }
export const ROLE_NAME: Record<string, string> = { top: "Top lane", jungle: "Jungle", mid: "Mid lane", bot: "Bot lane", support: "Support" }
export const ERROR_TYPE: Record<string, string> = { decision: "the plan", execution: "the mechanics", both: "plan and mechanics", none: "no mistake" }

// One colour per verdict, used for pills, dots, pins and the verdict card.
export const VERDICT: Record<Verdict | "none", { text: string; bg: string; border: string; solid: string }> = {
  avoidable: { text: "text-red", bg: "bg-red/15", border: "border-red", solid: "bg-red" },
  "partly avoidable": { text: "text-amber", bg: "bg-amber/15", border: "border-amber", solid: "bg-amber" },
  unavoidable: { text: "text-green", bg: "bg-green/15", border: "border-green", solid: "bg-green" },
  none: { text: "text-faint", bg: "bg-surface-3", border: "border-faint", solid: "bg-faint" },
}
export const verdictStyle = (v: Verdict | null | undefined) => VERDICT[v || "none"]

export const WORTH: Record<string, string> = {
  "worth it": "text-green border-green/40", even: "text-amber border-amber/40", "not worth it": "text-red border-red/40",
}

export const lessonParts = (l: Lesson | string) => (typeof l === "string" ? null : l)

export const portraitUrl = (key: string, patch?: string) =>
  `https://ddragon.leagueoflegends.com/cdn/${patch ? `${patch}.1` : "16.24.1"}/img/champion/${encodeURIComponent(key)}.png`
