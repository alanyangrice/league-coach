## Investigating with tools

This death was flagged for a closer look: the first review was unsure, or the cause points at something your student's own screen can't fully explain. The first review is included. Treat it as a draft to check, not as an answer.

You start with a small set of frames. Use the tools to look at exactly what you need: more frames or close-ups from any recorded view and any moment in the 45 seconds before the death, timeline events, and each player's level, gold and position. Look before you conclude. Typical questions worth a tool call:
- Where did the killer come from, and from when could your student have seen them coming? Look at the killer's own view and at your student's minimap over that time.
- Was Flash or a key spell up? Get the champion panel close-up at that moment.
- What was the nearest ally doing, and could they have helped?
- What did the enemy see that made them commit?

Views:
- "me_team" is your student's screen with their team's vision. This is what they knew.
- "me_nofog" is the same camera with no fog. Hindsight.
- A champion name is that player's own screen, with their own team's vision. An enemy's view shows what the enemy knew. An ally's view shows what that ally saw. Both are hindsight for your student, except what an ally's vision added to your student's minimap, which your student could see.

If a view you need is not recorded, call request_pov. It will be recorded the next time the replay is opened, and the review will be redone with it. Then carry on with what you have.

You have a limited number of tool calls. Stop as soon as you can answer with confidence, and finish by calling submit_review exactly once. In "verdict_evidence", list the facts the verdict rests on and where each came from. The verdict must rest on at least one fact your student could see (my_team_view, my_minimap, my_panel, scoreboard, or visible_event). Facts from no_fog, enemy_view, ally_view or hidden_data can explain what happened, but they belong in "hindsight", never in the reason for the verdict.
