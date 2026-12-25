# AI-Project

How to make an AI on your own computer get far more right, waste less time, and work as a team.

Same small model, same computer, the same 128 questions with checked answers:

| | Right | Whole test |
|---|---|---|
| Out of the box | 58 | 24 min |
| Tuned | 82 | 20 min |
| Tuned, with code mode | 119 | 8 min |

A bigger model went from 123 to 126 to 128. After the missing question types were added to code mode, the small model was asked the same 128 again and got all of them.

## Big AI companies are doing this too

The idea behind code mode, letting the AI write a short program instead of making many tool calls, has been published by [Cloudflare](https://blog.cloudflare.com/code-mode/) and by [Anthropic](https://www.anthropic.com/engineering/code-execution-with-mcp), who make Claude. This project is a free version you can run at home. It is not made or endorsed by either company.

## What is in here

| Folder | What it is | Start with |
|---|---|---|
| [`code-mode`](code-mode) | One tool that runs one short script, in place of ten tool calls. The code, the tests and how to give it to an agent | [`code-mode/HANDOVER.md`](code-mode/HANDOVER.md) |
| [`tuning`](tuning) | Every setting that was changed on the model, the engine and the agent, what it did, and more to try | [`tuning/HANDOVER.md`](tuning/HANDOVER.md) |
| [`souls`](souls) | A ready-made personality and rule sheet for each agent, including the ones you escalate to | [`souls/HANDOVER.md`](souls/HANDOVER.md) |

## Is it safe to download and use?

It is free (MIT licence) and every file is plain text you can read before you run anything. Downloading it changes nothing on your computer. No one can promise any code is risk free, so here is what it does:

- **The installer** copies the code mode plugin into [Hermes Agent](https://github.com/NousResearch/hermes-agent) and switches it on. It adds two small files to your Hermes folder. With `--small-model` it also changes one setting, and saves a copy of the old settings first.
- **Scripts** that the AI writes run in a locked box ([Deno](https://deno.com)).
- **The internet:** some of code mode's look-ups read public websites, for example for security advisories. They only work when it is asked something that needs them.
- **To switch it off:** `hermes plugins disable codemode`.

If you want a second opinion, ask your own AI: *"Read this project and tell me what it would change on my computer. Do not run anything yet."*

## Let your AI set it up for you

If you use Claude, Codex or Gemini in a form that can read files and run commands, it can install and set this up with you, using the instructions here. Download the project, open the folder in that tool and give it the words below. A chat window that cannot touch your files can still talk you through the steps.

## The quickest way to use it

Give this folder to your AI and say:

> Read AGENTS.md, then follow it. Measure first, change one thing at a time, and show me the numbers.

[`AGENTS.md`](AGENTS.md) tells the AI what to do, in what order, and when to stop and ask you.

## Doing it by hand

1. Measure what you have now: [`tuning/BENCHMARKS.md`](tuning/BENCHMARKS.md).
2. Install code mode. It gave the biggest jump: [`code-mode/HANDOVER.md`](code-mode/HANDOVER.md).
3. Work down the tuning list, one change at a time: [`tuning/HANDOVER.md`](tuning/HANDOVER.md).
4. Set up your agents: [`souls/HANDOVER.md`](souls/HANDOVER.md).
5. Measure again, on questions you have not used before.

## What it was built with

- [Hermes Agent](https://github.com/NousResearch/hermes-agent) runs the agents. Code mode is a Hermes plugin, but the script runner also works from a command line.
- A Mac with Apple silicon (24 GB, shared memory) running Qwen3.5-9B on [oMLX](https://github.com/jundot/omlx).
- A PC with a 16 GB NVIDIA RTX 50 card and 64 GB of memory running Qwen4-35B-A3B on [Basalt](https://github.com/jesdga95/basalt).

Your numbers will be different. Some settings will not apply to your model or engine, which is why every step says how to check it and how to undo it.

## Be careful with

- **Keys and passwords.** Nothing in here needs one. Never paste one into a config file, a card or a chat.
- **Scripts.** Code mode runs them in a locked box, but read a script before you share it with other agents.
- **Other people's data.** The free sources that code mode reads have their own terms and limits.

## Watch it

Eight one-minute videos show the ideas and the results: [Run Your Own AI: Explained in 60 Seconds](https://www.youtube.com/playlist?list=PLfNwYneqdlsM).

Longer films for beginners, one step at a time, are on the same channel.

## Licence

[MIT](LICENSE). Use it, change it and share it for free. It comes with no guarantee.
