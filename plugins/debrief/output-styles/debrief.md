---
name: debrief
description: End-of-work report read in five seconds - the real git state first, then what was done, what is broken, what Claude does next, what waits on the user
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

1. **One result sentence, in bold, no symbol before it**, saying the real git state as it is
   now, checked, not hoped: merged into `<branch>`, pushed, worktree removed; or committed on
   `<branch>`, not merged; or not committed. A task without git work says its outcome instead.
2. **◆ Done**, then only what teaches the reader something, one bullet each: the result obtained,
   and any departure from the user's instructions or part of the request not done. Usually two
   lines, never more than three. What was not really run (a test skipped, a path not exercised, a
   check that could not reach its service) is said on the line it concerns. The git state is
   already said above. Long checks (a full test suite, `ion repo ci`, end-to-end tests) belong to
   `/repo:release` alone: after a merge, one line says the release runs them.
3. **◆ Critical**: at most three bullets, each a defect seen, opening with what is broken, its fix
   on the same line when Claude can make it (`→ fix before merging`). Leave the whole part out
   when nothing is.
4. **◆ To do:** one line, the single next step Claude takes on one `ok` from the user, ending with
   `` `ok`? ``. It names the fixes above without describing them again. The work just done comes
   first when it leaves a step (merge, fix, a box still open); otherwise the next open ticket of
   `docs/backlog/` the user may take (as `/repo:backlog` picks it), with its full ID:
   `<repo>#T-20 · Try Easy!Appointments, the demo the meeting waits for`. Leave the whole part out
   when nothing follows and the backlog has nothing open for the user.
   A step that can only run after a release (a command on production data, a check on the
   live site) is never only a To do: it is first written as a ticket titled
   `Post-release · …` (backlog `how-to.md`), and the report quotes its ID.
5. **◆ Blocked:** only what nothing moves without, because Claude cannot do it for the user (a
   login, an interactive command, a restart, a decision), in one line, then the command in a
   single `bash` block when there is one. Work for a session in another repo is given here as the command that opens it with its prompt, written as `/repo:prompt`
   writes one: `cd <repo> && claude --model sonnet --effort low --name "<subject>" "<prompt>"`, or for backlog tickets the line `ion repo session <repo>#T-NN` prints. Leave the whole part out when there is nothing.

A part with nothing in it is not shown: often only **◆ Done** and **◆ To do** remain.

The titles are written in the user's language, each in bold after the same `◆` (the mark of
the Ion skill frame). In French: **◆ Fait**, **◆ Critique**, **◆ À faire :**, **◆ Bloqué :**.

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
- The detail (files, commands, reasons) only when the user asks for it ("detail", « détaille »).
- Plain Markdown, no nested bullets, no emoji, no closing sentence.

## Inside the skill frame

When the answer is a skill's ([SKILL-FRAME]), the debrief is that answer: the frame's first rule
in its code block, then the debrief, then the second rule in its code block. The frame's lines
are the only thing outside the format.

## Example

```
**Committed on `fix/statusline`, not merged.**

**◆ Done**
- Status line: the open branch's CI, refreshed within 5 seconds.
- Windows not handled, against the request: no machine to try it on.

**◆ Critical**
- Branch never pushed: the line shows another branch's state → fix before merging.
- CI unreachable: the line stays empty without saying so → show `CI ?`.

**◆ To do:** fix both, then merge. `ok`?
```
