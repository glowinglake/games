# Lessons

## 2026-11-17: parallel agents with disjoint file ownership (Antigravity session)

- **Update:** the user explicitly asked to use multiple agents in parallel to speed up execution.
- **Rule:** split work across parallel subagents with **strictly disjoint file ownership** (so no two agents ever edit the same file), and check `/tmp/` dev clones before starting so prior work is never redone.

## 2026-11-17: one step at a time (earlier Claude Code session)

- **Correction:** the user asked to run steps one at a time, after several agents ran in parallel (M3 server and client tracks plus M4 research).
- **Rule:** start one agent (implementer, reviewer or researcher), wait for its result, then start the next. Do this even when a plan says tasks can run in parallel.
- **Why it matters:** parallel agents make the work hard to follow, and a usage limit stops all of them at once.
- **Scope:** "stop M4 once its research is done" meant no further M4 work in parallel with M3. After M3, the milestones continue in order (M4, M5, M6), one step at a time.
- **Lesson:** when a short instruction conflicts with a standing goal, prefer the reading that fits both, and say which reading you use.

## 2026-11-27: a whole-file `git add` committed another agent's hunk

- **Mistake:** `git add packages/server/src/bots/botManager.ts` in Task 7 of the 20k plan also committed another agent's
  uncommitted `shutdown()` transaction hunk (commit `144e556`). It needed their uncommitted `database.ts` change, so the
  commit did not typecheck on its own. Fixed forward in `d2f9a88` (index-only undo; their working tree kept).
- **Rule:** before `git add <file>`, run `git diff <file>` when `git status` showed that file modified before my work
  began. If it holds a hunk that is not mine, stage only my hunks (`git add -p`, or `git hash-object` +
  `git update-index --cacheinfo` with a copy that leaves their hunk out). Check with `git diff --cached` before the commit.
