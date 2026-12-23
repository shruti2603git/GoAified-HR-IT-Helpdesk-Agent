"""End-to-end evaluation harness for the 12 test cases in test_cases.json.

Usage (requires Postgres running + policy docs ingested + LLM_API_KEY in .env):
    cd backend
    python tests/run_eval.py --delay 12

Use --delay to stay comfortably under Groq Free Tier's 10 RPM limit.
Writes a ready-to-paste markdown results table to ../eval_results.md.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agent import run_helpdesk_agent  # noqa: E402


async def run_all(delay_seconds: float) -> None:
    cases_path = Path(__file__).resolve().parent / "test_cases.json"
    cases = json.loads(cases_path.read_text(encoding="utf-8"))

    rows: list[dict] = []
    passed_count = 0

    for idx, tc in enumerate(cases):
        print(f"[{idx + 1}/{len(cases)}] {tc['id']} ({tc['category']}): {tc['question']}")
        res = await run_helpdesk_agent(tc["question"], channel="text")
        if res["status"] == "error":
            print("    -> transient LLM error, waiting 20s and retrying once...")
            await asyncio.sleep(20.0)
            res = await run_helpdesk_agent(tc["question"], channel="text")

        checks: list[bool] = []
        if "expected_status" in tc:
            checks.append(res["status"] == tc["expected_status"])
        if "expected_source" in tc:
            sources = [s["source_file"] for s in res["sources"]]
            checks.append(tc["expected_source"] in sources)
        if "expected_tool" in tc:
            tools = [m["tool"] for m in res["mcp_calls"]]
            checks.append(tc["expected_tool"] in tools)
        if tc.get("expected_pii_redacted"):
            pii_total = len(res["guardrails"]["input_pii_redactions"]) + len(
                res["guardrails"]["output_pii_redactions"]
            )
            checks.append(pii_total > 0)
        normalized_answer = (
            res["answer"]
            .replace("\u202f", " ")
            .replace("\u00a0", " ")
            .replace("\u2011", "-")
            .replace("\u2013", "-")
            .replace("\u2014", "-")
            .lower()
        )
        for substr in tc.get("expected_contains", []):
            checks.append(substr.lower() in normalized_answer)

        ok = all(checks)
        if ok:
            passed_count += 1
        print(f"    -> status={res['status']} ok={ok} latency={res['latency_ms']}ms llm_calls={res['llm_calls']}")

        rows.append({**tc, "result": res, "passed": ok})

        # Only pace when the turn actually spent LLM calls (deterministic blocks use 0 calls!)
        if delay_seconds > 0 and res.get("llm_calls", 0) > 0 and idx < len(cases) - 1:
            await asyncio.sleep(delay_seconds)

    # Generate Markdown report
    lines = [
        f"# Evaluation Results ({passed_count}/{len(cases)} passed)",
        "",
        "| ID | Category | Question | Status | Sources / MCP Tools | Answer | Pass |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for r in rows:
        res = r["result"]
        srcs = [s["source_file"] for s in res["sources"]]
        tools = [m["tool"] for m in res["mcp_calls"]]
        refs = ", ".join(srcs + [f"MCP:{t}" for t in tools]) or "—"
        clean_ans = res["answer"].replace("\n", " ").replace("|", "\\|")
        if len(clean_ans) > 220:
            clean_ans = clean_ans[:217] + "..."
        mark = "PASS" if r["passed"] else "FAIL"
        lines.append(
            f"| {r['id']} | {r['category']} | {r['question']} | `{res['status']}` | {refs} | {clean_ans} | **{mark}** |"
        )

    out_path = Path(__file__).resolve().parents[2] / "eval_results.md"
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nSaved markdown report to {out_path} ({passed_count}/{len(cases)} passed).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--delay", type=float, default=12.0, help="Seconds to wait between LLM-backed tests.")
    args = parser.parse_args()
    asyncio.run(run_all(args.delay))
