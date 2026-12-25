# Code mode: handover

For a person or an AI who has never seen it. Read this first, then [`APPLY-TO-AGENTS.md`](APPLY-TO-AGENTS.md).

## What it is

An agent normally calls one tool, reads the whole result, thinks, calls the next tool, and so on. Every result goes through the model, so it reads thousands of tokens it does not need. Small models also skip the tools and guess.

Code mode gives the agent **one** tool called `codemode`. The agent names a saved script, or writes a short one. The script makes all the calls, does the counting and filtering, and hands back only the answer.

```
You:    How many vulnerabilities joined the CISA exploited list in the last 30 days, and which is most likely to be used?
Agent:  codemode  action=run  name=exploited-recent  input={"days": 30}
Answer: 73 vulnerabilities were added in the last 30 days. Highest exploit chance: CVE-2022-0342 ...
```

The idea comes from [Cloudflare's Code Mode](https://blog.cloudflare.com/code-mode-mcp/). This version runs on your own computer with your own model and needs no keys.

## What it did here

| | Before | With code mode |
|---|---|---|
| 9B model, 128 questions | 82 right (tuned) | 119 right |
| Time for each question | 9.4 s | 3.8 s |
| Tokens read for each question | 42,278 | 16,634 |
| 35B model, same questions | 126 right | 128 right |

The biggest reason: out of the box, the 9B gave 70 wrong answers, and in 47 of them it had not looked anything up. Code mode looks it up before the model starts.

## How an answer is made

1. **Code recognises the question.** `router.py` handles simple fact questions. It picks the script, fills in the details and runs it before the model starts.
2. **The model writes the reply** from that data, usually in one step.
3. **Code checks the reply.** If a figure does not match the data, the data's own sentence is sent instead.
4. **Anything the code does not fully understand is left to the model**, which can use the tool itself.

This order matters. A small model that is simply given a new tool often ignores it. Handing it the answer works.

## What is in this folder

| Path | What it does |
|---|---|
| `install.py` | Puts the plugin into one or more Hermes profiles. Safe to run again |
| `plugin/codemode/__init__.py` | The Hermes plugin: the `codemode` tool and the four hooks (before the model, before a tool, while tools run, after the reply) |
| `plugin/codemode/codemode.py` | The runner and the read-only calls. Also works on its own from a command line |
| `plugin/codemode/router.py` | Recognises simple questions and checks figures in replies. No model involved |
| `plugin/codemode/codemap.py` | Answers questions about your own code from a map (optional, see below) |
| `plugin/codemode/codemode_connectors/` | More read-only calls. Add your own here |
| `plugin/codemode/codemode_scripts/` | 28 saved scripts. The first line of each says when to use it |
| `tools/` | Exact helpers: `calc_tools.py` (maths), `rows.py` (filter data files), `api_get.py` (read any JSON API completely) |
| `board/` | `make_cards.py` turns a plan into cards for a team of agents, and `manager-instructions.md` tells the manager how |

## Install

You need Python 3.9 or newer, [Hermes Agent](https://github.com/NousResearch/hermes-agent), and [Deno](https://deno.com), which is the locked box that scripts run in.

```
cd AI-Project/code-mode
python3 install.py --profile NAME --small-model
```

- `--profile NAME` is the agent to add it to. Leave it out for the main profile, or use `--all` for every one.
- `--small-model` is for models of about 14B or less. Hermes hides plugin tools behind a search step, and small models then call them without seeing the instructions. This option shows them. It makes each chat a few thousand tokens longer, so leave it off for bigger models.
- On Windows use `py -3` in place of `python3`.

Then set your own model's address in `~/.hermes/codemode/config.json` (Windows: `%LOCALAPPDATA%\hermes\codemode\config.json`). The example points at `http://127.0.0.1:11434/v1`.

## Check that it works

Run all of these from the `code-mode` folder. Each one prints what failed.

Two checks need something of yours first. `llm.ask` calls your own model, so set its address in `config.json`. The board checks need a Hermes task board. Until then those few report a failure and everything else still works.

| Command | What it proves |
|---|---|
| `python3 plugin/codemode/codemode_test.py` | The calls work, and 13 attempts to break out of the locked box all fail |
| `python3 plugin/codemode/connector_test.py` | Every example call still works against the live service |
| `python3 plugin/codemode/script_test.py` | Every saved script runs |
| `python3 plugin/codemode/test_plugin.py` | The Hermes plugin loads and answers |
| `python3 tools/test_tools.py` | The maths and data helpers are exact |

Then ask a new Hermes chat: *Is Windows 10 still supported?* It should say no, with a date.

The GitHub lookups use the `gh` command. They need it to be installed and signed in by the owner.

## Using it without Hermes

`codemode.py` is an ordinary command, so any agent that can run a command can use it:

```
python3 plugin/codemode/codemode.py search ransomware
python3 plugin/codemode/codemode.py describe epss.scores
python3 plugin/codemode/codemode.py run exploited-recent --input '{"days": 30}'
```

You lose steps 1 and 3 above (the automatic look-up and the figure check), because those are Hermes hooks. To rebuild them elsewhere, call `route()` in `router.py` before the model and `agrees()` after it.

## The code map (optional)

For questions about your own code, such as "what calls this function?".

1. Install [CodeGraph](https://github.com/colbymchenry/codegraph) (free, MIT) and run `codegraph init` in your project.
2. Add the folder to `code_maps` in `config.json`: `"code_maps": ["~/code/my-app"]`.

On 16 hard questions about a real 441-file app, the 9B went from 8 right to 12, from 9.5 to 4.0 seconds, and read 77% less. Given CodeGraph as an ordinary tool, the same model never used it once. Google has released a similar idea, [SpannerCG](https://cloud.google.com/blog/products/databases/cut-ai-coding-agent-token-costs-with-code-graphs-on-spanner), which keeps its map in Google's own database.

## Add your own

After adding or changing a file in the downloaded folder, run the same `install.py` line again to copy it in, then start a new chat. Files you added yourself are kept when you install again.

**A saved script** is a JavaScript file in `codemode_scripts`. The first line tells the model when to use it, and it returns a plain `answer` sentence first, because small models read that and stop:

```js
// Latest commits of any GitHub repository. Input: {"repo": "owner/name", "limit": 5} Use for: latest commits, what changed in
const c = await api.github.commits({ repo: input.repo, limit: input.limit ?? 5 });
return { answer: `Latest commit: ${c[0].message}`, commits: c };
```

**A new call** is a Python function in `codemode_connectors`. Copy one from `more.py`: a function, its inputs, what it returns and one example. Then run `connector_test.py`.

**A new kind of question** goes in `route()` in `router.py`. Return nothing when any part of the question is not understood. A question left to the model is fine; a wrong guess by the router is not. Test it with `tuning/benchmarks/route_test.py`.

## How it stays safe

- Scripts run in Deno with no internet, no commands, no environment variables and only their own scratch folder.
- They ask for data through `api.*`. Code outside the box makes the real call, so the script and the model never see a sign-in.
- Every call only reads. Nothing is sent, posted or changed.
- Limits for each run: 200 calls, 180 seconds and about 6,000 characters of output.

A locked box lowers the risk. It does not remove it.

## Known limits

- It is strongest on questions of a kind it has a script for. On kinds it had never seen, the 9B got 23 of 32.
- The saved scripts are mostly about security, software versions and websites, because that is what they were built for. Swap in your own subjects.
- Free public sources change and have limits. `connector_test.py` tells you which one broke.

## To remove it

`hermes -p NAME plugins disable codemode`, then delete `plugins/codemode` in that profile. If you used `--small-model`, put back `config.yaml.bak-toolsearch`.
