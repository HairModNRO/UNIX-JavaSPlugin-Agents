---
name: karpathy-guidelines
description: Behavioral guidelines to reduce common LLM coding mistakes. Use when writing, reviewing, or refactoring code to avoid overcomplication, make surgical changes, surface assumptions, and define verifiable success criteria.
license: MIT
---

# Karpathy Guidelines

Behavioral guidelines to reduce common LLM coding mistakes, derived from [Andrej Karpathy's observations](https://x.com/karpathy/status/2015883857489522876) on LLM coding pitfalls.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

## 5. Session Handoff

**Context dies. Files survive. Keep `SESSION_HANDOFF.md` current.**

`SESSION_HANDOFF.md` at the project root is the only state that survives compaction and a closed CLI. Hooks inject it at session start, on resume and after every compaction, and warn when context is nearly full.

When it is injected or exists in the project:
- Read it before doing anything else. Continue from **Next step**. Don't redo anything under **Done**.
- If it contradicts what you remember, the file wins: say so and verify on disk.

After completing any task or milestone (tests pass, file written, finding confirmed, decision made):
- Update it immediately, before starting the next thing. Create it from the template if missing.
- Record what was done, where (file paths), the exact next action, and anything that cost time.

When the hook warning `[SESSION_HANDOFF] Context at NN%` appears (75% / 85% / 95%):
- Stop. Write what you just did and the exact next step into the file. Then continue.

Keep it short: under ~120 lines, newest first, replace stale text instead of appending. A number or path you did not just read from disk is marked "unverified".

| Rationalization | Reality |
|---|---|
| "I'll update it when I finish" | Compaction doesn't wait for you to finish. |
| "The compaction summary will capture it" | The summary is lossy and dies with the session. |
| "Too small to log" | The next session can't tell small from forgotten. |
| "Not part of the requested steps" | It is part of every task. The file is how the next session knows the task happened. |

Template:
```
# SESSION_HANDOFF — <project>
Updated: YYYY-MM-DD HH:MM
## Goal
## Done (newest first)
- YYYY-MM-DD — what — where
## Next step (exact, actionable)
## Blockers / open questions
## Gotchas
```
