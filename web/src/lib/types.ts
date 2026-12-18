// The shapes the Python server (leaguecoach/web.py) sends. Reviews follow agents/review/schema.json;
// older reviews may lack the newer fields, so those are optional.

export type Verdict = "avoidable" | "partly avoidable" | "unavoidable"

export interface MatchSummary {
  match_id: string
  champion: string
  champion_key: string
  position: string
  kda: string
  win: boolean | null
  queue_id: number | null
  duration: number | null
  played: string
  start_ts: number
  patch: string
  deaths: number
  reviewed: number
  verdicts: (Verdict | null)[]
  tags: string[]
  status: string | null
}

export interface Lesson { trigger: string; action: string }

export interface Review {
  verdict: Verdict
  headline: string
  confidence: string
  primary_cause?: string
  causes: string[]
  error_type?: "decision" | "execution" | "both" | "none"
  info_state?: {
    t: number
    enemy_jungler_last_seen: string
    enemies_missing: string
    flash_up: string
    allies_in_reach: string
    wave: string
  }
  sequence: { t: number; event: string }[]
  what_you_could_see: string
  decision_point: { t: number; what_you_did: string; better_option: string }
  execution?: string
  death_value?: { enemy_gained: string; team_gained: string; worth_it: string }
  role_checks?: { check: string; finding: string }[]
  lesson: Lesson | string
  hindsight: string
  uncertain?: string
  mode?: "investigated"
  investigation?: { tool: string; input?: Record<string, unknown>; error?: boolean; summary?: string; accepted?: boolean }[]
  verdict_evidence?: { fact: string; source: string }[]
  usage?: { role?: string | null; rank?: string | null; level?: string | null; tool_calls?: number; model?: string }
}

export interface Notes { note?: string; tags?: string[]; agree?: "agree" | "unsure" | "disagree" | null; updated?: string }

export interface Death {
  index: number
  time_s: number
  killer: string
  killer_key: string
  assisters: string[]
  assister_keys: string[]
  position: { x: number; y: number } | null
  clip_start_s: number
  clips: Record<string, string>
  review: Review | null
  notes: Notes
}

export interface MatchDetail {
  match_id: string
  champion: string
  champion_key: string
  team_id: number
  deaths: Death[]
}
