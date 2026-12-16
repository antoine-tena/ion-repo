---
name: detail
description: Unfold the detail of the last debrief report - files, commands, reasons, smaller defects - or of one line of its Done (`/repo:detail 2`). Use when the user types /detail or asks for the detail of the report just given.
argument-hint: "[line number of Done]"
---

Talk to the user in their language; the last debrief report of the session is what they mean.

1. Nothing new is done or run: the detail is what was already found while working. With a number
   in `$ARGUMENTS`, only that line of **Done** (`output-styles/debrief.md`: `detail 2`).
2. Say, in this order: files and commands that mattered, the reason of each choice, what was not
   run or not checked, the smaller defects and limits left out of the report, what was left
   untouched on purpose.
3. No diff, no recap of the conversation, no new work started: an action found on the way is a
   line the user answers `ok` to.
