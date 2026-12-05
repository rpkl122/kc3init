---
name: story-room
description: Pitch original In This Town rules, endings and production prompts for the saved cast. Use for brainstorming, alternate endings or selecting a story before a Blender episode.
---

Read the brief, assets/registry.json and existing episodes/*/episode.json. Read third_party/lasenu/references/story.md and directing.md for shot and payoff principles. Treat published examples as references. Invent the characters' decisions and dialogue for this episode.

Give 8 cards by default. Honor an explicit count of 5–10. With a topic, vary rules. With a supplied rule, repeat its wording exactly on every card and vary the causal mechanism or choice that produces the ending. With a script, preserve the specified beats. For endings only, keep the opening and clue fixed. If a requested count is outside the range, explain the range.

For each card give a stable ID, rule, opening image, personal stake, planted clue, lead's choice, exact payoff, last spoken line, last frame, cast IDs and a ready-to-use script prompt incorporating that card's clue, choice and final image. Vary emotional outcomes and mise-en-scène. Reject any ending that requires a fact first introduced in the reveal. Compare against the archive for reused combinations. Rank cards by legibility on a phone, earned payoff, emotional specificity and novelty. Explain the top two. Flag custom sets, props and actions with a short production note.

When asked for ideas only, return the pitch sheet and stop. When asked to save, use episodes/<episode>/pitches.json with {version,brief,cards,ranking,selected}, preserving IDs across revisions. With an existing selected ID, look up that card verbatim. For production, save the selected script prompt and a directing prompt in the episode folder. The directing prompt calls out framing, action, shot purpose, word cue, incoming/outgoing state, named cast assets, screen direction and last frame. When running unattended, select the top-ranked card and record why.
