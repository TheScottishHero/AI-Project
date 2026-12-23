# Souls: handover

A soul is one page that tells an agent who it is, what it does, what it never does, and what to do when it is stuck. Without one, an AI tries to be everything, and guesses.

## The team

| File | Job | Model |
|---|---|---|
| [`manager.md`](manager.md) | Takes the request, hands out jobs, reports the outcome | Strong |
| [`planner.md`](planner.md) | Cuts big jobs into small ones | Strong |
| [`researcher.md`](researcher.md) | Finds facts and proves them | Any, with code mode |
| [`designer.md`](designer.md) | Decides how it looks, reads and works | One that sees pictures |
| [`coder.md`](coder.md) | Makes one change and proves it | Your strongest local one |
| [`builder.md`](builder.md) | Builds it and runs every test | Strong, low effort |
| [`reviewer.md`](reviewer.md) | Checks the work, and sends mistakes back | Strong, and not the maker |
| [`vision-checker.md`](vision-checker.md) | Compares the real screen with the picture | One that sees pictures |
| [`light-worker.md`](light-worker.md) | Short, clear jobs | Small |

Start with four: manager, researcher, coder and reviewer. Add the others when you feel the gap.

## Who to call when the team is stuck

Free first, then cheap, then best. Go up one step only after **two different tries** have failed.

| Step | File | Call it for |
|---|---|---|
| 0 | the local team | Everything, first |
| 1 | [`escalation-antigravity.md`](escalation-antigravity.md) | A fix or a second opinion at low cost |
| 2 | [`escalation-codex.md`](escalation-codex.md) | Hard code, failed builds, preparing work for the local coders |
| 3 | [`escalation-claude.md`](escalation-claude.md) | Causes nobody can find, big trade-offs, plans that keep failing |
| 4 | a person | Money, permissions, taste, and anything that cannot be undone |

Use the ones you already pay for, and skip the rest. Pick the smallest model at low effort on each step.

## Set one up

1. Make a profile for the agent: `hermes profile create NAME`. Check your version's own help if that differs.
2. Copy the file in as that profile's `SOUL.md`, and fill in the parts in `<angle brackets>`.
3. Set the model, tools and turns named in the comment at the top. [`../tuning/settings`](../tuning/settings) has ready-made ones.
4. Give it code mode: [`../code-mode/APPLY-TO-AGENTS.md`](../code-mode/APPLY-TO-AGENTS.md).
5. Give it one real, small job, and check the result yourself.

Not using Hermes? A soul is plain text. Use it as the system prompt, or as the `AGENTS.md` or `CLAUDE.md` file of that tool.

## Why separate agents

Every AI can hold only so much at once. Think of it as a glass. Put research, design, code, testing and planning into one, and each gets a fifth of it. Five agents have five glasses, so each job gets a full one.

That is five times the room, not five times the speed. The agents still share one computer. Measure how many can work at once with `../tuning/benchmarks/boardtest.py`.

## Writing your own

Copy the closest file and keep the same five headings. What we learned:

- **One job each.** If you need "and" to describe it, make two agents.
- **Say what it must never do.** That stops more trouble than a list of what it should do.
- **Say what to do when stuck.** Without it, an agent repeats the same failure until it runs out of turns.
- **Say how it finishes.** Ours used to stop with a friendly message and leave the job open.
- **Shorter works better, above all for a small model.** One page. Put examples in place of rules.
- **Add a rule only after something went wrong,** and remove it when it no longer earns its place. Our own files had grown to several times this size.
- **The maker never marks their own work.**
