"""Manual tool-use loop on the Claude Messages API. Every step is recorded to a trace."""
import json, re, time
import harness

MODEL = "claude-opus-5-5"
MAX_TURNS = 8


def _dump(block):
    return block.model_dump() if hasattr(block, "model_dump") else dict(block)


def run(client, question, fixes):
    fixes = set(fixes)
    backend = harness.Backend()
    messages = [{"role": "user", "content": question}]
    trace = {"question": question, "fixes": sorted(fixes), "steps": [], "usage": {"input": 0, "output": 0}}
    t0 = time.time()
    final_text, stop = "", None
    for turn in range(MAX_TURNS):
        resp = client.beta.messages.create(
            model=MODEL, max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            output_config={"effort": "medium"},
            system=harness.system_prompt(fixes), tools=harness.tools(fixes), messages=messages,
        )
        trace["usage"]["input"] += resp.usage.input_tokens
        trace["usage"]["output"] += resp.usage.output_tokens
        stop = resp.stop_reason
        if stop == "refusal":
            trace["steps"].append({"type": "refusal"})
            break
        text = "".join(b.text for b in resp.content if b.type == "text")
        if text:
            trace["steps"].append({"type": "text", "text": text})
        if stop == "max_tokens":
            trace["steps"].append({"type": "error", "text": "hit max_tokens"})
            break
        messages.append({"role": "assistant", "content": resp.content})
        calls = [b for b in resp.content if b.type == "tool_use"]
        if stop != "tool_use" or not calls:
            final_text = text
            break
        results = []
        for c in calls:
            args = c.input if isinstance(c.input, dict) else {}
            out, is_err = harness.run_tool(c.name, args, fixes, backend)
            trace["steps"].append({"type": "tool", "name": c.name, "input": args, "output": out[:1500],
                                   "output_chars": len(out), "is_error": is_err})
            results.append({"type": "tool_result", "tool_use_id": c.id, "content": out, "is_error": is_err})
        messages.append({"role": "user", "content": results})
    trace["seconds"] = round(time.time() - t0, 1)
    trace["stop_reason"] = stop
    m = re.findall(r"ANSWER:\s*([A-Z_]+|-?[\d,]*\.?\d+)", final_text)
    trace["answer"] = m[-1].replace(",", "") if m else None
    trace["final_text"] = final_text
    return trace
