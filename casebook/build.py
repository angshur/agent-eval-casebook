"""Build casebook/index.html from runs/latest.jsonl (or a path given as the first argument)."""
import json, sys, html, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cases
E_ = html.escape
here = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "runs", "latest.jsonl")
T = [json.loads(l) for l in open(src)]
NOTES = json.load(open(os.path.join(here, "notes.json"))) if os.path.exists(os.path.join(here, "notes.json")) else {}
cfgs = sorted({t["config"] for t in T}, key=lambda c: (c != "v1", c != "v2", c))


def score(cfg, case=None):
    ts = [t for t in T if t["config"] == cfg and (case is None or t["case"] == case)]
    return sum(t["correct"] for t in ts), len(ts)


def trace_html(t):
    rows = []
    for s in t["steps"]:
        if s["type"] == "tool":
            out = s["output"]
            if s["output_chars"] > len(out):
                out += f" … ({s['output_chars']:,} chars total)"
            elif len(out) > 400:
                out = out[:400] + f" … ({s['output_chars']:,} chars total)"
            rows.append(f'<div class="st tool{" err" if s["is_error"] else ""}"><b>{E_(s["name"])}</b>'
                        f'<code>{E_(json.dumps(s["input"]))}</code><pre>{E_(out)}</pre></div>')
        elif s["type"] == "text":
            rows.append(f'<div class="st txt"><pre>{E_(s["text"][-700:])}</pre></div>')
        else:
            rows.append(f'<div class="st err"><pre>{E_(s["type"])} {E_(s.get("text", ""))}</pre></div>')
    verdict = "PASS" if t["correct"] else "FAIL"
    return (f'<div class="tr"><div class="trh"><span class="v {verdict.lower()}">{verdict}</span> {E_(t["config"])} · '
            f'answer <b>{E_(str(t["answer"]))}</b> · {E_(t["grade_note"])}</div>{"".join(rows)}</div>')


secs = []
for c in cases.CASES:
    cid = c["id"]
    head = "".join(f"<th>{E_(cfg)}</th>" for cfg in cfgs)
    qrows = ""
    for q, truth in c["questions"]:
        cells = ""
        for cfg in cfgs:
            ts = [t for t in T if t["config"] == cfg and t["question"] == q]
            k = sum(t["correct"] for t in ts)
            cells += f'<td class="{"ok" if ts and k == len(ts) else "bad" if ts else ""}">{k}/{len(ts)}</td>' if ts else "<td>–</td>"
        qrows += f"<tr><td>{E_(q)}<div class='mut'>truth: {E_('NO_DATA' if truth is None else str(truth))}</div></td>{cells}</tr>"
    fail = next((t for t in T if t["case"] == cid and t["config"] == "v1" and not t["correct"]), None)
    good = next((t for t in T if t["case"] == cid and t["config"] == "v2" and t["correct"]), None)
    note = NOTES.get(cid, "")
    tr = ""
    if fail:
        tr += "<h4>A failing trace (v1)</h4>" + trace_html(fail)
    else:
        tr += "<p class='mut'>v1 did not fail on this case in this run. The model worked around the bug; that is a finding too.</p>"
    if good:
        tr += "<h4>The same question after the fix (v2)</h4>" + trace_html([t for t in T if t["config"] == "v2" and t["question"] == (fail or good)["question"]][0])
    s1, n1 = score("v1", cid); s2, n2 = score("v2", cid)
    secs.append(f'''<section id="{cid}"><h2>{cid}. {E_(c["title"])} <span class="sc">v1 {s1}/{n1} → v2 {s2}/{n2}</span></h2>
<p><b>The bug:</b> {E_(c["bug"])}</p><p><b>The fix:</b> {E_(c["fix"])}</p>
{f'<p class="note"><b>What the traces showed:</b> {E_(note)}</p>' if note else ''}
<table><thead><tr><th>Question</th>{head}</tr></thead><tbody>{qrows}</tbody></table>{tr}</section>''')

tot = "".join(f'<div class="kp"><b>{score(c)[0]}/{score(c)[1]}</b>{E_(c)}</div>' for c in cfgs)
tok_in = sum(t["usage"]["input"] for t in T); tok_out = sum(t["usage"]["output"] for t in T)
H = f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Agent eval casebook: five harness bugs, traced and fixed</title><style>
body{{margin:0;background:#f8f7f3;color:#1c1c1a;font:15px/1.55 -apple-system,Segoe UI,Helvetica,Arial,sans-serif}}.w{{max-width:980px;margin:0 auto;padding:28px 18px 70px}}
h1{{font-size:26px;margin:0 0 6px}}h2{{font-size:19px;margin:36px 0 8px}}h4{{margin:16px 0 6px;font-size:14px}}.mut{{color:#6b6a65;font-size:13px}}
.kps{{display:flex;gap:10px;flex-wrap:wrap;margin:14px 0}}.kp{{background:#fff;border:1px solid #e3e0d7;border-radius:10px;padding:8px 14px;font-size:13px}}.kp b{{display:block;font-size:22px}}
.sc{{font-size:13px;font-weight:600;color:#1f5f8b;margin-left:8px}}section{{border-top:1px solid #e3e0d7}}
table{{width:100%;border-collapse:collapse;margin:10px 0;table-layout:fixed}}td,th{{border-bottom:1px solid #e3e0d7;padding:6px;text-align:left;font-size:14px;vertical-align:top;overflow-wrap:anywhere}}
th:first-child{{width:55%}}td.ok{{background:#e3f1df}}td.bad{{background:#f8e1dc}}
.tr{{background:#fff;border:1px solid #e3e0d7;border-radius:10px;padding:10px;margin:6px 0}}.trh{{font-size:13px;margin-bottom:6px}}
.v{{font-weight:700;border-radius:4px;padding:0 6px;font-size:12px}}.v.pass{{background:#d8eed8;color:#1d5e1d}}.v.fail{{background:#f6d5cf;color:#8a2a1a}}
.st{{border-left:3px solid #ccc;padding:4px 8px;margin:4px 0}}.st.tool{{border-color:#1f5f8b}}.st.err{{border-color:#c0392b;background:#fdf1ee}}.st.txt{{border-color:#888}}
.st code{{display:block;font-size:12px;color:#555;overflow-wrap:anywhere}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;margin:4px 0;font-size:12px;max-height:220px;overflow:auto}}
.note{{background:#fff8e1;padding:8px 10px;border-radius:6px}}
</style></head><body><div class="w">
<h1>Agent eval casebook: five harness bugs, traced and fixed</h1>
<p>A small ad-reporting agent answers questions over synthetic ad data with tool calls. Version 1 has five bugs that live in the tools and prompt, not in the model: the kind that ship in real data products. Each case shows the bug, a failing trace, the fix, and the eval before and after. Ground truth is computed from the data; answers are graded within 0.5%.</p>
<p class="mut">Model: claude-opus-5-5 · {len(T)} runs · {tok_in:,} input and {tok_out:,} output tokens · data is invented (seed 42).</p>
<div class="kps">{tot}</div>
<p class="mut">v1 = all five bugs. v2 = all five fixes. v1+Bn = only that one fix, which shows each fix's own effect and catches fixes that break something else.</p>
{"".join(secs)}
</div></body></html>'''
open(os.path.join(here, "index.html"), "w").write(H)
print("wrote", os.path.join(here, "index.html"))
