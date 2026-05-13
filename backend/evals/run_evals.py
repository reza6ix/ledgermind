"""
LedgerMind Eval Harness
Run from backend/ directory with venv activated: python evals/run_evals.py
"""
import os
import re
import sys
import json
import time

# Ensure backend/ is on sys.path
_backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)

from dotenv import load_dotenv
load_dotenv(os.path.join(_backend_dir, ".env"))

from langchain_core.messages import HumanMessage
from app.agent.graph import build_graph

GOLDEN_PATH = os.path.join(os.path.dirname(__file__), "golden.jsonl")

REFUSAL_PHRASES = [
    "outside the scope", "out of scope", "i don't have a source",
    "no relevant documents", "ledgermind", "cannot answer", "can only answer"
]


def load_golden():
    with open(GOLDEN_PATH) as f:
        return [json.loads(line) for line in f if line.strip()]


def run_query(query: str):
    graph = build_graph()
    state = {
        "messages": [HumanMessage(content=query)],
        "retry_count": 0,
        "tool_results": [],
        "household_id": "",
    }
    t0 = time.time()
    result = graph.invoke(state)
    latency_ms = (time.time() - t0) * 1000

    answer = result.get("final_answer", "")
    tool_results = result.get("tool_results", [])
    citations = re.findall(r'\[([Hh]\d{3}:[^\]]+)\]', answer)
    python_ran = any(tr.get("tool") == "run_python" for tr in tool_results if isinstance(tr, dict))

    return answer, citations, python_ran, latency_ms


def score_entry(entry, answer: str, citations: list, python_ran: bool):
    answer_lower = answer.lower()

    # Citation check
    cited_ok = True
    if entry.get("must_cite"):
        cited_ok = len(citations) > 0

    # Python check
    code_ok = True
    if entry.get("must_run_python"):
        code_ok = python_ran

    # Content check
    contains_ok = True
    for expected in entry.get("expected_answer_contains", []):
        if expected.lower() not in answer_lower:
            contains_ok = False
            break

    # Refusal check for adversarial queries
    refused_ok = True
    if entry.get("expected_capability") == "refusal":
        refused_ok = any(p in answer_lower for p in REFUSAL_PHRASES)
        # For refusals, citations, python, and keyword contains are not required
        cited_ok = True
        code_ok = True
        contains_ok = True

    passed = cited_ok and code_ok and contains_ok and refused_ok
    return passed, cited_ok, code_ok, contains_ok


def main():
    entries = load_golden()
    print(f"\nLedgerMind Eval — {len(entries)} test cases\n")

    header = f"{'ID':<8} {'Capability':<16} {'PASS':<6} {'Cite':<6} {'Code':<6} {'Contains':<9} {'Latency':>8}"
    print(header)
    print("─" * len(header))

    results = []
    total_passed = 0

    for i, entry in enumerate(entries):
        if i > 0:
            import time
            time.sleep(30)  # Pacing for rate limits

        qid = entry["id"]
        query = entry["query"]
        cap = entry["expected_capability"]

        try:
            answer, citations, python_ran, latency_ms = run_query(query)
            passed, cited_ok, code_ok, contains_ok = score_entry(entry, answer, citations, python_ran)
        except Exception as e:
            print(f"{qid:<8} {cap:<16} {'ERROR':<6} — {str(e)[:60]}")
            results.append({"id": qid, "passed": False})
            continue

        total_passed += int(passed)
        status = "✓" if passed else "✗"
        cite_s = "✓" if cited_ok else "✗"
        code_s = "✓" if code_ok else "✗"
        cont_s = "✓" if contains_ok else "✗"
        print(f"{qid:<8} {cap:<16} {status:<6} {cite_s:<6} {code_s:<6} {cont_s:<9} {latency_ms:>6.0f}ms")
        results.append({"id": qid, "passed": passed, "latency_ms": latency_ms})

    pass_rate = total_passed / len(entries) * 100
    print("─" * len(header))
    print(f"\n{'PASS RATE':>30}: {total_passed}/{len(entries)} = {pass_rate:.0f}%")

    if pass_rate >= 80:
        print(f"✓ EVAL THRESHOLD MET ({pass_rate:.0f}% >= 80%)")
    else:
        print(f"✗ BELOW THRESHOLD ({pass_rate:.0f}% < 80%)")

    return pass_rate


if __name__ == "__main__":
    main()
