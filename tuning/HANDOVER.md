# Tuning: handover

Every change that was made, what it did, and how to undo it. Each has a number so an AI can work through them one at a time.

**Before you start:** record a baseline with [`BENCHMARKS.md`](BENCHMARKS.md). **After each change:** run the test beside it. Keep it only if it helped.

**Where the figures come from:**

- **Mac:** Apple silicon, 24 GB shared memory, oMLX. Runs Qwen3.5-9B (4-bit, about 6 GB). Some tests used a different model, which is noted.
- **PC:** 16 GB NVIDIA RTX 50 card, 64 GB of memory, Basalt. Runs Qwen4-35B-A3B in NVFP4 (32 GB file).
- "Not measured" means we made the change for a good reason but have no clean before-and-after figure.

## First, know which kind of computer you have

| | Desktop PC with a graphics card | Mac with Apple silicon |
|---|---|---|
| Where the model sits | The graphics card's own memory first, normal memory for what does not fit | One pool of memory, shared by the chip, the graphics and every app |
| What the SSD does | On Basalt, holds a large look-up table that is read as it writes | On oMLX, keeps conversations it has already read |
| What limits you | Memory on the graphics card | Total memory, and anything else you have open |
| Engine used here | Basalt (RTX 50 cards only) | oMLX |

On our PC, the 32 GB model used about 15 GB on the card and 17 GB of normal memory for the model, with 11 GB read from the SSD as needed.

## Work through these in order

The order is by how much each one helped, biggest first.

| Order | Do this | Section |
|---|---|---|
| 1 | Install code mode | [`../code-mode`](../code-mode/HANDOVER.md) |
| 2 | Turn on guessing ahead (speculative decoding) | E1 |
| 3 | Make sure conversations are kept, not read again | E2 |
| 4 | Turn thinking off for a small model on simple jobs | M1 |
| 5 | Give a small model short recipes in place of long rules | A1 |
| 6 | Keep tool output short | A2 |
| 7 | Set how many jobs run at once by measuring | E4 |
| 8 | The rest | below |

## E: the engine

### E1. Guess ahead (speculative decoding, MTP, drafting)

The engine guesses the next few words and checks them together, so it writes faster with the same answers.

- **PC, Basalt:** on by default. Turning it off dropped one job from about 450 to about 183 tokens a second. **Leave it on.** Guess lengths of 4, 8, 12 and 16 made no real difference, so the default of 8 stays.
- **Mac, oMLX:** `"mtp_enabled": true` for a model that has an `mtp` version. On Qwen4-35B at 3-bit, moving from a basic MLX server to oMLX with this took writing from about 28 to 38-42 tokens a second.
- **Test:** `speed.py`. **Undo:** turn the option off.

### E2. Keep conversations, do not read them again

Agents send nearly the same long text on every step. Reading it again is where most of the time goes.

- **PC, Basalt:** `--conversation-cache-mib 6144` parks conversations in normal memory. Speed as agents see it went from 187 to 232 tokens a second, and 92% of the text was reused. Leave this out if you have only 32 GB of memory, or make it smaller.
- **Mac, oMLX:** cache on, saving to the SSD, with a small part kept in memory (`hot_cache_max_size`). With a 20B model, a 42,000-token prompt took 28 seconds the first time and 1.6 seconds after that. Ollama read the same prompt again each time, taking over 60 seconds.
- **Mac, size:** 3 GB in memory was too much on a 24 GB Mac and caused refused requests. 2 GB was better. With the 9B sharing the laptop with a person, 512 MB in memory and 5 GB on the SSD.
- **Test:** send the same long prompt twice and time the first word. **Undo:** set the cache to 0.

### E3. Squeeze the conversation memory (KV cache)

- **PC, Basalt:** `--kv int8` halves the memory a conversation takes, with no loss we could measure. `--kv nvfp4` was no faster and no more accurate, so int8 stayed.
- **Test:** `throughput.py` for speed and right answers together. **Undo:** `--kv fp16`.

### E4. How many jobs at once

Each job gets slower, but more gets done in total, up to a point.

| PC, 48 coding jobs | Jobs a minute | Tokens a second, each | All together | Right |
|---|---|---|---|---|
| 1 at once | 64 | 407 | 380 | 48 |
| 2 at once | 72 | 289 | 513 | 48 |
| 4 at once | 97 | 165 | 577 | 48 |

- **PC:** `--max-running 4` for short jobs. We gave long agent jobs 2, because each one needs room for its conversation.
- **Mac:** short reading jobs doubled at 2 at once (57 to 117 a minute). Coding jobs gained nothing. With a 20B model, four at once overloaded a 24 GB Mac and speed fell to 2 tokens a second.
- **Also check the queue in front of the engine.** Our PC was only given one card at a time while it had room for two. Fixing the queue helped more than any engine setting that day.
- **Test:** `throughput.py` with levels 1, 2, 3, 4. **Undo:** put the number back.

### E5. How much it can hold (context size)

- **PC:** went from 8,192 to 65,536 to 131,072, because agent prompts reached 102,000 tokens. Hermes needs at least 64,000.
- Bigger takes memory away from the model. Set it a little above your longest real prompt, not to the maximum.
- **Test:** look for refused or cut-off requests in the log.

### E6. Keep it loaded

- **PC:** loading takes about 40 seconds. Unloading after 5 minutes of quiet became 15 minutes, then 24 hours while agents are working.
- **Mac used by a person:** unload after 15 minutes, so the memory comes back.
- **Settings:** Basalt `--idle-unload SECONDS`. oMLX `idle_timeout_seconds` and `ttl_seconds`.

### E7. One model at a time on a small computer

- **Mac, oMLX:** `"single_model_mode": true`. Two loaded models pushed the laptop into using the SSD as memory, and everything slowed down.

### E8. A guard against running out of memory

- **Mac, oMLX:** `"memory_guard_tier": "aggressive"` with a ceiling of 15.5 GB on a 24 GB Mac. It refuses a request in place of slowing the whole computer. "Balanced" let more through but needed watching.
- **PC:** close other programs that use the graphics card. One job fell from about 460 to about 200 tokens a second while browsers, chat apps and overlays were open. We think that was the cause, but did not prove it.

### E9. Pictures only when needed

- **PC, Basalt:** `--vision dynamic` borrows graphics memory for pictures and gives it back.

### E10. Pick the engine for the computer

- **Apple silicon:** oMLX wrote at 45-49 tokens a second against about 32 for Ollama on the same 20B model, and it keeps what it has read.
- **RTX 50 card:** Basalt, for its 4-bit format and for splitting a big model between the card and normal memory.
- **Anything else:** start with Ollama or llama.cpp.

## M: the model

### M1. Thinking off for a small model on simple jobs

- `"enable_thinking": false`, forced, so agents cannot turn it on by accident. For the 9B on short, clear jobs. Not measured on its own.
- Leave it on, or on low, for planning and hard problems. On the PC, low effort finished batches about twice as fast with a similar pass rate.

### M2. Sampling

- 9B: temperature 0.7, top_p 0.8, top_k 20, **forced on the server**, so every agent gets the same.
- **Do not use temperature 0 with a small model.** It got stuck repeating itself.

### M3. Room for a full answer

- Set the output limit to 16,384 for coding. A limit of 8,192 cut answers short and looked like wrong answers in our tests.

## A: the agent

### A1. Short recipes, not long rules

A small model follows "for this job, run this command" far better than a page of advice. The sheet we use is [`rules/small-model-rules.md`](rules/small-model-rules.md). `rules/apply_rules.py` adds it to every profile that uses the small model and takes it out of any that does not.

### A2. Keep tool output short

```yaml
tool_output: {max_bytes: 12000, max_lines: 250, max_line_length: 600}
```

### A3. Stop loops early

```yaml
tool_loop_guardrails:
  hard_stop_enabled: true
  hard_stop_after: {exact_failure: 3, same_tool_failure: 4, idempotent_no_progress: 4}
```

### A4. Enough turns to finish

40 turns for the small model. It ran out at 25. 120 for coding on the big one, which ran out at 60.

### A5. Tidy long chats sooner, on a fast model

- Small model: tidy up at 16,000 tokens.
- Send the tidying to your fastest model if you have more than one computer. **On the Mac alone, this was very slow.** If you have only one small model, raise the limit or turn this off, and test it.

### A6. Show a small model its tools

`tools.tool_search.enabled: "off"`. Hidden tools were called without their instructions.

### A7. Take away tools that always fail

If a tool is blocked for an agent, remove it from the list. Ours kept trying one that always refused.

### A8. One job at a time for a small model

`kanban.max_in_progress: 1` for the profile on the laptop.

## Is tuning worth it?

It depends on the job, so measure your own.

| Test | Out of the box | Tuned |
|---|---|---|
| 9B, 128 fact questions | 58 | 82 |
| 9B, 83 questions, more than half about code | 55 | 54 |
| 35B, the same 83 | 80 | 83 |

In the 9B's tuned runs, long pages could be summarised by the bigger model on the PC (A5), so a single computer may see less.

## Ready-made settings

| File | For |
|---|---|
| [`settings/omlx-server.json`](settings/omlx-server.json) | The oMLX options we changed, to merge into `~/.omlx/settings.json` |
| [`settings/omlx-model-9b.json`](settings/omlx-model-9b.json) | The 9B's own options, to merge into `~/.omlx/model_settings.json` |
| [`settings/basalt-start.cmd`](settings/basalt-start.cmd) | Starting Basalt on Windows with the options above |
| [`settings/hermes-small-model.yaml`](settings/hermes-small-model.yaml) | Agent settings for a model of about 14B or less |
| [`settings/hermes-large-model.yaml`](settings/hermes-large-model.yaml) | Agent settings for a bigger model |

These are parts to merge, not whole files to copy over yours. Names of options change between versions, so check each one against your engine's own help.
