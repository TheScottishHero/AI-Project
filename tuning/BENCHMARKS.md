# Benchmarks: measure before and after

A change is only an improvement if a test says so. These are the tests we used. Run them from the `tuning/benchmarks` folder with `python3` (Windows: `py -3`).

## The short version, for an AI

1. Run A, B and C below. Save the output to `my-results/00-start.md`.
2. Make **one** change.
3. Run the test named beside that change. For anything that touches the model or the agent, run B again as well.
4. Write one line: change, before, after, kept or undone.
5. At the end, run B with a **new seed** that no tuning has seen. That is the real score.

## A. How fast is the engine?

```
python3 speed.py http://127.0.0.1:8080/v1 MODEL-NAME
```

Prints tokens a second for chat and for code, and how long a 35,000-token prompt takes before the first word. If your server wants a key, put it in an environment variable called `MODEL_KEY` first.

**Good to know:** the first run after a restart is slow. Run it twice and keep the second.

## B. How often is it right, and how long does it take?

```
OUT=start.jsonl python3 compare.py 101,102,103,104 PROFILE
python3 report.py start.jsonl
```

Asks a Hermes profile 128 live questions. The right answers are worked out from the original sources at that moment, and code mode is never used to mark its own work. `report.py` shows right answers, time, tokens and power.

- Name two profiles to compare them side by side.
- The numbers are seeds. The same seeds give the same questions. **Tune on some, then examine on others.**
- For a fair "without code mode" test, take the `codemode` command off the machine's path as well. A clever model finds it.

## C. How much gets done side by side?

```
python3 throughput.py http://127.0.0.1:8080/v1 MODEL-NAME 1,2,3,4
```

Runs coding jobs and reading jobs 1, 2, 3 and 4 at a time, and marks them. Look for the level where the total stops rising or answers start going wrong.

## The others

| Test | What it answers |
|---|---|
| `route_test.py SEEDS` | Does code mode recognise questions correctly, with no model involved? Includes trick questions |
| `codebench.py SEED FOLDER=PROFILE` | What is a code map worth on your own project? Built for Swift projects |
| `ladder.py SEED FOLDER STEP=PROFILE ...` | One exam for each step of a setup, to see which step helped |
| `boardtest.py ASSIGNEE LIMIT ...` | How many cards should a team run at once? Puts your setting back afterwards |
| `live_exam.py ROUNDS PROFILE` | A quick check with live questions |
| `agentbench.py LABEL SEEDS` | Small file and maths jobs for one local model. Mac only |
| `proof.py OUT.html FINAL.jsonl ...` | A page showing every question, the right answer and what was said |

## What to write down

| | Before | After |
|---|---|---|
| Right answers | | |
| Middle time for a question | | |
| Whole test | | |
| **Seconds for each right answer** | | |
| Tokens read for each question | | |
| Memory in use | | |

Use the **middle** time as well as the average. One stuck question can drag an average a long way.

## Being fair to yourself

- Test a clean setup. Notes, memory or commands left over from the last version spoil a "before" score.
- Do not watch videos or build things on the same computer during a timed test.
- A few questions either way is noise. We repeated anything that looked surprising.
- Watch for hidden help. In our tuned runs, a bigger model on another computer could shorten long pages for the small one. We found that by reading the logs.
- Report the score from questions the tuning has never seen.
