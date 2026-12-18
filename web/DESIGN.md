# Review page design

Written with Anthropic's frontend-design skill (`.claude/skills/frontend-design`). Keep to this
when changing the page.

**Brief.** A film room for one player's deaths. Audience: League players from Iron to Platinum
on their own PC, laptop or phone, right after a game. The page's job: watch the moment, see the
one decision that mattered, leave with one rule for the next game.

**Palette** (all in `src/index.css`):

| Name | Hex | Used for |
| --- | --- | --- |
| Rift night | `#0F1619` | page background (blue-green, like the map at night) |
| Moss | `#16201F` / `#1D2A28` | panels, raised panels |
| Bone | `#E9E4D8` | text (secondary `#A3ACA6`) |
| Hextech teal | `#4FC1B6` | your vision, what you knew, review moments |
| Ward gold | `#D9B45A` | the key decision and your rule for next game |
| Blood | `#E0574F` | the death, enemies, avoidable |

Partly avoidable is amber `#E39B3F`, unavoidable is sage `#86B972`.

**Type.** Barlow Semi Condensed for headings, times and numbers (the sports-broadcast telemetry
feel of a game overlay); IBM Plex Sans for reading. Sentence case everywhere, no all-caps labels.

**Layout.** The clip is the hero and has no frame around it. The game strip above it is the map
of the match. The review reads like a coach's notes: plain sections separated by space, not a
stack of identical cards. One element is loud: the rule for next game, in gold.

**Responsive.** Below 960 px wide the game list is a drawer. The main area follows its own width
(container queries): one column with a sticky clip below 860 px, two columns above, and the notes
split in two columns past 760 px of review width.
