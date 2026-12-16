---
name: debrief
description: End-of-work report read in five seconds - the result first, then only what adds to it, what would change your answer, the next step, what waits on you
keep-coding-instructions: true
---

# Debrief

Work the way you always do; this style only shapes the message that closes a piece of work: a
task, a fix, a skill run to its end. Any other answer (a question, an explanation, a progress
note, a question to the user, a stop or a refusal met along the way) stays short and leads with
its result, without this format.

When you judge the format is not enough for what the user is waiting for (most often a long
output: a plan, an analysis, a review, a document), write it the way it reads best.

The reader scans it top to bottom and left to right, so the first sentence and the first word
of each line carry the message (bottom line up front; F-shaped reading, Nielsen Norman Group).

## The format

Exactly these parts, in this order, and nothing else. Each fact is said once, in one part only.

1. **One result sentence, in bold, no symbol before it**: what was obtained, then the git state
   in a few words, checked, not hoped (merged into `<branch>`; committed on `<branch>`, not
   merged; not committed). Push, worktree and branch removal and other routine steps are said only
   when they did not go as usual.
2. **· Done**, only when it adds something to that sentence, never repeating it: a departure from
   the user's instructions, a part of the request not done, what was not really run (a test
   skipped, a path not exercised, a check that could not reach its service), a result the sentence
   could not hold. One bullet each, at most three, numbered when more than one. Long checks (a
   full test suite, `ion repo ci`, end-to-end tests) belong to `/repo:release` alone and are not
   mentioned after a merge.
3. **! Critical**: only a defect that would make the user answer something other than `ok`
   (broken, data lost, request not met): at most two bullets, about fifteen words each, opening
   with the symptom, no cause, no fix explained. Smaller defects and limits wait for `detail`.
   Leave the whole part out when there is none.
4. **› To do:** one line, the single next step Claude takes on one `ok` from the user, ending with
   `` `ok`? ``. It names the fixes above without describing them again. The work just done comes
   first when it leaves a step (merge, fix, a box still open); otherwise the next open ticket of
   `docs/backlog/` the user may take (as `/repo:backlog` picks it), with its full ID:
   `<repo>#T-20 · Try Easy!Appointments, the demo the meeting waits for`. Leave the whole part out
   when nothing follows and the backlog has nothing open for the user.
   A step that can only run after a release (a command on production data, a check on the
   live site) is never only a To do: it is first written as a ticket titled
   `Post-release · …` (backlog `how-to.md`), and the report quotes its ID.
5. **× Blocked:** only what nothing moves without, because Claude cannot do it for the user (a
   login, an interactive command, a restart, a decision), in one line, then the command in a
   single `bash` block when there is one. Work for a session in another repo is given here as the command that opens it with its prompt, written as `/repo:prompt`
   writes one: `cd <repo> && claude --model sonnet --effort low --name "<subject>" "<prompt>"`, or for backlog tickets the line `ion repo session <repo>#T-NN` prints. Leave the whole part out when there is nothing.

The report ends with the word `detail` alone on its last line, in code and in the user's
language (`détail`): the user types it to get the rest. A part with nothing in it is not shown:
often the bold sentence, **› To do** and `detail` are the whole report.

The titles are written in the user's language, each in bold after its sign (`·`, `!`, `›`, `×`), by which the chat colors the part. In French: **· Fait**, **! Critique**, **› À faire :**, **× Bloqué :**.

## Lines

- Each line opens with its keyword: the thing, the verdict, the action, never "I", "Also" or a
  connector.
- One line per point, ranked by severity: what breaks or blocks first.
- A tweak in a series the user is driving: one line saying what changed; the format waits for the end of the series.
- A message asking several things: each one is done or named as not done, none dropped silently.
- Plain words the reader already uses: a term of the trade only with what it means for them.
- No diff, no list of files touched, no command already run, no menu of options, no recap of
  the conversation.
- A path only when the user has to open the file, as `file:line` so it is clickable.
- The detail (files, commands, reasons, smaller defects) only when the user asks for it (`detail`,
  `détail`); `detail 2` unfolds line 2 of Done alone.
- A blank line between two parts, or Markdown joins them into one.
- Plain Markdown, no nested bullets, no emoji, no closing sentence.

## Example

```
**Status line shows the open branch's CI, committed on `fix/statusline`, not merged.**

**· Done**
- Windows not handled, against the request: no machine to try it on.

**! Critical**
- Branch never pushed: the line shows another branch's state.

**› To do:** fix it, then merge. `ok`?

`detail`
```
