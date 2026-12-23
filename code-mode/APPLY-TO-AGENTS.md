# Giving code mode to your agents

What each agent needs, what to write in its soul, and how to check it is really using it.

## What every agent needs

| Need | How | Check |
|---|---|---|
| The plugin | `python3 install.py --profile NAME` | `hermes -p NAME plugins list` shows `codemode` as on |
| The tool switched on | `codemode` in that profile's `platform_toolsets` list | Ask *Is Windows 10 still supported?* and look for a `codemode` call in the log |
| A line in its soul | One of the blocks below | It uses the tool without being told to |
| Small models only: visible tools | Add `--small-model` when installing | `tools.tool_search.enabled` is `"off"` in `config.yaml` |

## The settings

Add to the profile's `config.yaml`. Keep whatever is already in the list.

```yaml
platform_toolsets:
  cli: [terminal, file, web, skills, todo, codemode]
```

For a small model, leave `code_execution` out if your setup refuses it on cards. Ours wasted steps on a tool that always said no.

## What to write in the soul

### For any agent

```
Facts come from the codemode tool, never from memory.
For anything with a date, a count, a version, a price or a score: call codemode first, then answer from what it returns.
Use a saved script when one fits. Otherwise use action "search" to find the calls, then write one script that does the whole job.
Do the filtering, sorting and counting inside the script. Return only what is needed.
If it finds nothing, say so. Do not fill the gap with a guess.
```

### For a small model (about 14B or less)

Small models follow examples better than rules, so name the exact calls:

```
Match the job to a recipe and run it:
- Vulnerabilities added lately:  codemode {"action":"run","name":"exploited-recent","input":{"days":30}}
- Total for one company:         codemode {"action":"run","name":"kev-count","input":{"vendor":"Cisco"}}
- Newest version of a package:   codemode {"action":"run","name":"latest-version","input":{"names":["react"],"source":"npm"}}
- Is it still supported:         codemode {"action":"run","name":"support-check","input":{"product":"windows","version":"10"}}
Never work out a number, order or count in your head.
Never run the same command twice without changing something.
When you have the answer, stop calling tools and reply.
```

The full rule sheet we used is [`../tuning/rules/small-model-rules.md`](../tuning/rules/small-model-rules.md).

## Which agent gets what

| Agent | Code mode | Why |
|---|---|---|
| Manager, planner | Yes | Checks the board and facts without reading long pages |
| Researcher | Yes, its main tool | Looks up many sources in one script |
| Designer | Optional | Mostly works from pictures and notes |
| Coder, builder | Yes, with the code map | Finds the right file without reading them all |
| Reviewer | Yes | Checks claims against the source, not the coder's word |
| Light worker (small model) | Yes, with `--small-model` | Biggest gain of all |
| Escalation agents | Optional | Cloud models look things up well, but it saves tokens you pay for |

## Work done on cards

If a manager hands out jobs on a board, the worker sees **only the text of the card**. So the card has to say which script to use. `board/make_cards.py` adds that by itself:

1. Copy `board/make_cards.example.json` to `~/.hermes/make_cards.json`, and put your own profile names in it.
2. Add `board/manager-instructions.md` to the manager's soul.
3. The manager writes a plan, runs `make_cards.py --check < plan.json`, then creates the cards.

It refuses vague plans, names the scripts that fit each job, and has a stronger model redo every small-model card.

## Prove that it is being used

1. Ask five questions with answers you can check, such as the newest version of a package.
2. Look in the agent's log for a `codemode` call on each one.
3. If there is none, check in this order: plugin on, tool in the list, small-model option, soul text.
4. Run `tuning/benchmarks/compare.py` for the profile with code mode and the one without.

## Mistakes we made, so you do not have to

- **Giving a small model a tool and expecting it to use it.** It did not, even once. Let code fetch the answer and hand it over.
- **Testing "without code mode" while the command was still on the machine.** The model found it. Take it off the path for a fair test.
- **Long outputs.** A script that returns everything is no better than ten tool calls. Return the answer and the few rows that prove it.
