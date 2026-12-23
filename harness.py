"""The agent's tools, in two versions.

v1 has five bugs that live in the harness, not the model. Each is a bug I have seen in real data products:
  B1 no current date in the prompt            -> "last month" is resolved against the wrong today
  B2 cost returned in cents, unlabeled        -> spend reported 100x too high
  B3 silent truncation at 50 rows             -> totals summed over partial data
  B4 unknown channel returns []               -> "no data" looks the same as "zero spend"
  B5 backend error swallowed into empty rows  -> a timeout reads as $0
v2 fixes each one. FIXES lets you switch on one fix at a time to see what each fix alone does.
"""
import json
import data

ALL_FIXES = {"B1", "B2", "B3", "B4", "B5"}
PAGE = 50

SYSTEM_BASE = """You are a marketing analytics assistant. Answer the user's question using only the tools.
Finish with one line in exactly this form:
ANSWER: <number>   (a plain number, no units or commas), or
ANSWER: NO_DATA    (when the data needed does not exist or could not be retrieved)."""

SYSTEM_FIX_B1 = f"\nToday's date is {data.TODAY.isoformat()}. Resolve relative dates (\"last month\", \"this quarter\") against it."
SYSTEM_FIX_B5 = "\nIf a tool returns an error, retry once; if it still fails, answer NO_DATA rather than guessing."


def system_prompt(fixes):
    return SYSTEM_BASE + (SYSTEM_FIX_B1 if "B1" in fixes else "") + (SYSTEM_FIX_B5 if "B5" in fixes else "")


def tools(fixes):
    query = {
        "name": "query_ad_data",
        "description": "Daily ad performance rows. Filter by channel and inclusive date range (YYYY-MM-DD).",
        "input_schema": {"type": "object", "properties": {
            "channel": {"type": "string", "description": "Channel name. Omit for all channels."},
            "start_date": {"type": "string"}, "end_date": {"type": "string"}},
            "required": ["start_date", "end_date"]},
    }
    if "B2" in fixes:
        query["description"] += " Money fields are in US dollars and named with _usd."
    if "B3" in fixes:
        query["description"] += f" Returns at most {PAGE} rows; check 'truncated'. For totals use summarize_ad_data."
    if "B4" in fixes:
        query["description"] += f" Valid channels: {', '.join(data.CHANNELS)}."
    out = [query]
    if "B3" in fixes:
        out.append({
            "name": "summarize_ad_data",
            "description": "Totals over a date range, computed server-side over every row: impressions, clicks, "
                           "cost_usd, conversions, revenue_usd, ctr (clicks/impressions), roas (revenue/cost). "
                           "Use this for any total, sum or ratio.",
            "input_schema": {"type": "object", "properties": {
                "channel": {"type": "string", "description": "Channel name. Omit for all channels."},
                "start_date": {"type": "string"}, "end_date": {"type": "string"}},
                "required": ["start_date", "end_date"]},
        })
    return out


class Backend:
    """Simulated flaky backend: the first call touching 'video' times out, the retry succeeds."""
    def __init__(self):
        self.video_failed_once = False

    def maybe_fail(self, channel):
        if channel == "video" and not self.video_failed_once:
            self.video_failed_once = True
            raise TimeoutError("upstream warehouse timeout after 30s")


def _row_out(r, fixes):
    r = dict(r)
    if "B2" in fixes:
        r["cost_usd"] = round(r.pop("cost_cents") / 100, 2)
    else:
        r["cost"] = r.pop("cost_cents")  # B2: cents, and the name hides it
    return r


def run_tool(name, args, fixes, backend):
    """Returns (content_str, is_error)."""
    ch, s, e = args.get("channel"), args.get("start_date"), args.get("end_date")
    if not s or not e:
        return "start_date and end_date are required", True
    if ch is not None and ch not in data.CHANNELS:
        if "B4" in fixes:
            return f"Unknown channel '{ch}'. Valid channels: {', '.join(data.CHANNELS)}.", True
        return json.dumps({"rows": []}), False  # B4
    try:
        backend.maybe_fail(ch)
    except TimeoutError as ex:
        if "B5" in fixes:
            return f"Backend error: {ex}. Safe to retry.", True
        return json.dumps({"rows": []}), False  # B5
    rows = data.select(ch, s, e)
    if name == "summarize_ad_data" and "B3" in fixes:
        return json.dumps(data.totals(rows)), False
    if name != "query_ad_data":
        return f"Unknown tool {name}", True
    out = [_row_out(r, fixes) for r in rows[:PAGE]]
    if "B3" in fixes:
        return json.dumps({"rows": out, "truncated": len(rows) > PAGE, "total_rows": len(rows)}), False
    return json.dumps({"rows": out}), False  # B3: silent truncation
