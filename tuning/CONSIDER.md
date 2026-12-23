# More to consider

Ideas that were not proven here, or that depend on your computer. Pick one, write down what you expect, measure it, then keep it or undo it.

## Ask your AI to do this

> Read tuning/CONSIDER.md. List the options my engine and model really have, using their own help. Suggest the three most likely to help on this computer and say why. Then test them one at a time with tuning/BENCHMARKS.md, and show me a table of before and after.

## Worth trying

| Option | Where | What it might do | Watch out for |
|---|---|---|---|
| 4-bit conversation memory | oMLX `turboquant_kv_enabled`, Basalt `--kv nvfp4` | More room for long chats | No gain on our PC. Check right answers as well as speed |
| Apple Neural Engine for reading | oMLX `qwen35_ane_prefill_enabled` | Faster reading of long prompts on Qwen3.5 models | Not tested here |
| Skipping parts of a long prompt | oMLX `specprefill_enabled` | A quicker first word | Can lose detail. Test with long documents |
| Reading a long prompt in pieces | oMLX `chunked_prefill` | Other jobs are not held up | May be slower for one job |
| The look-up table in normal memory | Basalt `--ple-io ram` | Fewer SSD reads | Takes about 11 GB of memory |
| Holding part of the conversation off the card | Basalt `--kv-resident N` | More of the model fits on the card | Slower on very long chats |
| A smaller model file | Lower-bit versions made for 8, 12 or 16 GB cards | Runs on a smaller computer | Fewer right answers. Measure before you trust it |
| More experts on the card | Close other apps, or lower the context size | Faster writing | Check your longest prompt still fits |
| A bigger share of Mac memory for the graphics | `sudo sysctl iogpu.wired_limit_mb=N` | A larger model fits | Too high can freeze the Mac. Goes back to normal after a restart |
| Low thinking effort | `reasoning_effort: low` | About twice as fast on routine jobs | Use high for hard ones |
| A second small model for easy jobs | A light agent on another computer | Frees the big one | More to look after. Have its work checked |
| Sharing one long opening prompt | The same first text for every agent | More reuse, less reading | One changed character at the start loses it all |

## Tried, and not worth it here

| Tried | What happened |
|---|---|
| Longer or shorter guess lengths (4, 8, 12, 16) | No real difference |
| `--kv nvfp4` in place of `int8` | Not faster, not more accurate |
| Temperature 0 on the 9B | Got stuck repeating itself |
| Four jobs at once with a 20B model on a 24 GB Mac | Speed fell to 2 tokens a second |
| Giving a small model a code map as a tool | It never used it. Let code read the map and hand over the facts |
| A 3 GB conversation cache in memory on a 24 GB Mac | Refused requests. 2 GB was better |

## Do not chase tokens a second

It only says how fast the words come out. What matters is the time until the job is **right**.

- Out of the box, the 9B read 139 tokens for every one it wrote. Giving it less to read helped more than faster writing.
- The 35B wrote more than three times faster than the 9B, but a typical answer took 2.8 seconds on both.
- Work out **seconds for each right answer**: the whole test's time divided by the number right. The 9B went from about 25 to about 4.
- One wrong answer means doing it again, which costs the time, the tokens and a longer queue.
