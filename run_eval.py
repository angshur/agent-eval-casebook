"""Run every question under one or more harness configs and score it.

  python run_eval.py                    # v1 (all bugs) and v2 (all fixes)
  python run_eval.py --ablation         # also v1 plus one fix at a time
  python run_eval.py --repeats 3        # each question 3 times (models are not deterministic)
  python run_eval.py --dry-run          # fake model, no API calls, tests the plumbing
"""
import argparse, json, os, sys
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace as NS
import agent, cases, harness

CONFIGS = {"v1": set(), "v2": set(harness.ALL_FIXES)}


class FakeClient:
    """Calls one tool, then answers 0. Enough to exercise the loop, the trace and the grader."""
    def __init__(self):
        self.beta = NS(messages=NS(create=self.create))

    def create(self, messages, **kw):
        u = NS(input_tokens=10, output_tokens=5)
        if len(messages) == 1:
            call = NS(type="tool_use", id="t1", name="query_ad_data",
                      input={"channel": "video", "start_date": "2026-10-01", "end_date": "2026-10-03"})
            return NS(content=[call], stop_reason="tool_use", usage=u)
        return NS(content=[NS(type="text", text="ANSWER: 0")], stop_reason="end_turn", usage=u)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ablation", action="store_true")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", help="comma list of case ids, e.g. B1,B3")
    a = ap.parse_args()
    if a.dry_run:
        client = FakeClient()
    else:
        import anthropic
        client = anthropic.Anthropic()
    configs = dict(CONFIGS)
    if a.ablation:
        configs.update({f"v1+{b}": {b} for b in sorted(harness.ALL_FIXES)})
    only = set(a.only.split(",")) if a.only else None
    jobs = [(cfg, c, q, truth, r) for cfg in configs for c in cases.CASES if not only or c["id"] in only
            for q, truth in c["questions"] for r in range(a.repeats)]

    def work(j):
        cfg, c, q, truth, r = j
        t = agent.run(client, q, configs[cfg])
        ok, why = cases.grade(t["answer"], truth)
        t.update(config=cfg, case=c["id"], repeat=r, truth=truth, correct=ok, grade_note=why)
        print(f"{cfg:7} {c['id']} {'PASS' if ok else 'FAIL'}  {q[:60]}  -> {t['answer']}", flush=True)
        return t

    with ThreadPoolExecutor(max_workers=6) as ex:
        traces = list(ex.map(work, jobs))
    out = "runs/dry-run.jsonl" if a.dry_run else "runs/latest.jsonl"
    os.makedirs("runs", exist_ok=True)
    with open(out, "w") as f:
        for t in traces:
            f.write(json.dumps(t) + "\n")
    print("\nscore by config:")
    for cfg in configs:
        ts = [t for t in traces if t["config"] == cfg]
        tok_in = sum(t["usage"]["input"] for t in ts); tok_out = sum(t["usage"]["output"] for t in ts)
        print(f"  {cfg:7} {sum(t['correct'] for t in ts)}/{len(ts)}   tokens in {tok_in:,} out {tok_out:,}"
              f"   est ${tok_in/1e6*4 + tok_out/1e6*20:.2f}")
    print(f"wrote {out}")


if __name__ == "__main__":
    sys.exit(main())
