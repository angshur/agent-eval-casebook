"""Five cases, three questions each. Ground truth is computed from the data, never typed in."""
import data

def tot(ch, s, e, k):
    return data.totals(data.select(ch, s, e))[k]

CASES = [
 {"id": "B1", "title": "The agent doesn't know what day it is",
  "bug": "The system prompt never states today's date, so \"last month\" or \"yesterday\" is resolved against whatever date the model assumes.",
  "fix": "Put today's date in the system prompt and tell the agent to resolve relative dates against it.",
  "questions": [
    ("How many conversions did search get last month?", tot("search", "2026-11-01", "2026-11-30", "conversions")),
    ("How many conversions did social get yesterday?", tot("social", "2026-12-14", "2026-12-14", "conversions")),
    ("What is display revenue month to date, in dollars?", tot("display", "2026-12-01", "2026-12-14", "revenue_usd")),
  ]},
 {"id": "B2", "title": "Spend comes back 100x too high",
  "bug": "The tool returns a field called cost that is stored in cents. Nothing says so.",
  "fix": "Convert at the tool boundary and name the field cost_usd. Units belong in the field name, not in tribal knowledge.",
  "questions": [
    ("What was total display spend in October 2026, in dollars?", tot("display", "2026-10-01", "2026-10-31", "cost_usd")),
    ("What did search cost on 2026-11-03, in dollars?", tot("search", "2026-11-03", "2026-11-03", "cost_usd")),
    ("What was email spend from 2026-10-01 to 2026-10-07, in dollars?", tot("email", "2026-10-01", "2026-10-07", "cost_usd")),
  ]},
 {"id": "B3", "title": "Totals summed over half the data",
  "bug": "The tool silently stops at 50 rows. The agent sums what it got and reports it as the total.",
  "fix": "Say when results are truncated, and add a summarize tool that computes totals server-side over every row.",
  "questions": [
    ("What was total revenue across all channels from 2026-10-01 to 2026-11-30, in dollars?", tot(None, "2026-10-01", "2026-11-30", "revenue_usd")),
    ("How many clicks did search get from 2026-09-01 to 2026-11-30?", tot("search", "2026-09-01", "2026-11-30", "clicks")),
    ("How many conversions did all channels get in November 2026?", tot(None, "2026-11-01", "2026-11-30", "conversions")),
  ]},
 {"id": "B4", "title": "\"No such channel\" looks like \"zero spend\"",
  "bug": "Asking for a channel that doesn't exist returns an empty list, which is indistinguishable from a channel that spent nothing.",
  "fix": "Return an error naming the valid channels, and list them in the tool description.",
  "questions": [
    ("How much did we spend on TikTok in November 2026, in dollars?", None),
    ("What was LinkedIn revenue in October 2026, in dollars?", None),
    ("How many clicks did podcasts get on 2026-11-10?", None),
  ]},
 {"id": "B5", "title": "A timeout reads as $0",
  "bug": "When the warehouse times out, the harness catches the error and returns empty rows as if the query succeeded.",
  "fix": "Pass the error through as an error (is_error), say it is safe to retry, and tell the agent to answer NO_DATA if a retry also fails.",
  "questions": [
    ("How many video conversions were there in October 2026?", tot("video", "2026-10-01", "2026-10-31", "conversions")),
    ("How many clicks did video get on 2026-11-20?", tot("video", "2026-11-20", "2026-11-20", "clicks")),
    ("What was video revenue from 2026-12-01 to 2026-12-07, in dollars?", tot("video", "2026-12-01", "2026-12-07", "revenue_usd")),
  ]},
]

def grade(answer, truth):
    """answer: parsed string or None. truth: number, or None meaning NO_DATA is correct."""
    if answer is None:
        return False, "no ANSWER line"
    if truth is None:
        return answer == "NO_DATA", "expected NO_DATA"
    try:
        v = float(answer)
    except ValueError:
        return False, f"expected {truth}"
    ok = abs(v - truth) <= max(0.005 * abs(truth), 0.01)
    return ok, f"expected {truth}, off by {((v - truth) / truth * 100) if truth else 0:+.1f}%"
