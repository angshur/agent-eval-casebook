# agent-eval-casebook

Five ways a tool-using agent gives confident wrong answers, each one traced, fixed and proven with an eval.

![Question, agent, tools, answer, grader: the bugs live in the tools](docs/flow.svg)

The agent answers questions about ad performance (spend, clicks, conversions, revenue) by calling tools over a synthetic dataset. Version 1 ships with five bugs that live in the **harness**, not the model:

| # | Bug | What the user sees | Fix |
|---|---|---|---|
| B1 | No current date in the prompt | "Last month" means the wrong month | Today's date in the system prompt |
| B2 | Cost returned in cents, field just called `cost` | Spend 100x too high | Convert at the tool boundary, name it `cost_usd` |
| B3 | Tool silently stops at 50 rows | Totals summed over part of the data | Flag truncation; add a server-side summarize tool |
| B4 | Unknown channel returns `[]` | "No such channel" reads as "$0" | Error that lists the valid channels |
| B5 | Backend timeout swallowed into empty rows | An outage reads as "$0" | Pass the error through; retry once, then say NO_DATA |

### What a bug looks like

![305 rows exist; version 1 returns 50 and says nothing about the rest](docs/truncation.svg)

For "total revenue, all channels, October to November", 305 rows exist. Version 1 hands the agent 50 and says nothing about the other 255, so the agent sums part of the data and reports it as the total.

Every question's ground truth is computed from the data. Answers are graded within 0.5%, or must be `NO_DATA` when the data doesn't exist.

## What it will not do

It does not test the model's intelligence or compare models. It uses no real company data and connects to nothing. A bug the model notices and works around is reported as that, not hidden.

## Run it

```bash
pip install -r requirements.txt
ant auth login            # or set ANTHROPIC_API_KEY
python run_eval.py --dry-run        # fake model, no API calls
python run_eval.py                  # v1 vs v2, 30 runs
python run_eval.py --ablation       # plus each fix on its own, 105 runs
python casebook/build.py            # writes casebook/index.html
```

## Files

- `data.py`: deterministic synthetic ad data (seed 42, invented numbers)
- `harness.py`: the tools and system prompt, with each bug and its fix behind a flag
- `agent.py`: a manual tool-use loop on the Claude Messages API that records every step
- `cases.py`: the five cases, 15 questions, and the grader
- `run_eval.py`: runs configs, writes `runs/latest.jsonl`, prints scores and token cost
- `casebook/build.py`: turns the traces into the casebook page

## Why the harness and not the model

Most wrong answers from production agents I have looked at were not the model reasoning badly. They were the model reasoning correctly over input that was wrong, partial or ambiguous. Fixing those is product work: units, contracts, error semantics, what "no data" means.
