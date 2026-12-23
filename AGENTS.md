# Instructions for an AI working from this folder

You have been asked to improve an AI setup that runs on somebody's own computer. Work through the stages in order. Do not skip stage 1: without a starting score, nobody can tell whether a change helped.

## Rules that always apply

1. **Change one thing at a time.** Measure, change, measure again. Keep it only if it helped.
2. **Back up a file before you edit it**, next to the original, with the date in the name. Record how to undo every change.
3. **Real numbers only.** Report what the test printed. Never estimate a score, and never reuse the numbers in this folder as if they were measured here.
4. **Stop and ask the owner before you**: download a model or a program, restart a service other people or agents are using, spend money, turn on a paid service, or delete anything.
5. **Never ask for, read out, store or print** a password, key, token or certificate. If a tool needs one, tell the owner where to put it themselves.
6. **Two failures the same way means stop.** Find the cause or try a different approach. Do not repeat the same command.
7. **Say what does not apply.** Settings differ between engines and versions. If an option is not in the engine's own help, skip it and note it.

## Stage 1: find out what is here, then measure

1. List: operating system, memory, graphics card and its memory (or Apple silicon and its shared memory), the engine and its version, the model and its size on disk, and the agent program.
2. Follow [`tuning/BENCHMARKS.md`](tuning/BENCHMARKS.md) to record: right answers, time for each question, tokens read and written, tokens a second, and memory in use.
3. Save the results in a file called `my-results/00-start.md`. This is the baseline for everything else.

**Done when:** the baseline file exists and holds figures from this computer.

## Stage 2: code mode

1. Read [`code-mode/HANDOVER.md`](code-mode/HANDOVER.md). Check that Deno is installed. If not, ask the owner.
2. Install it for one agent only. Run the tests in the handover, including the break-out attempts.
3. Follow [`code-mode/APPLY-TO-AGENTS.md`](code-mode/APPLY-TO-AGENTS.md) for that agent.
4. Measure again into `my-results/01-code-mode.md`.

**Done when:** every test passes, and the score is recorded next to the baseline.

## Stage 3: tuning

1. Read [`tuning/HANDOVER.md`](tuning/HANDOVER.md). Each change has a number such as `E3` or `A2`.
2. Make a list of the ones that apply to this engine and model. Say why you left the others out.
3. Work down the list, one change at a time, using the test named beside each one.
4. Then look at [`tuning/CONSIDER.md`](tuning/CONSIDER.md), and suggest up to three worth trying here.
5. Keep a table in `my-results/02-tuning.md`: change, before, after, kept or undone.

**Done when:** every change on your list is marked kept, undone or skipped, with a figure or a reason.

## Stage 4: souls

1. Read [`souls/HANDOVER.md`](souls/HANDOVER.md). Ask the owner which agents they want, and which cloud services, if any, they already pay for.
2. Copy only those files. Fill in the parts in `<angle brackets>`.
3. Give one real, small job to each agent and check the result yourself.

**Done when:** each agent has finished one real job, and its result has been checked.

## Stage 5: the final exam

Use questions that none of the tuning has seen (a new seed). Compare with stage 1 and write `my-results/summary.md`: what changed, what it did, what was undone, and what is still not proven.

## How to report

Short and plain. Lead with the result. Give the figure before and after. Say what failed or was not tested.
