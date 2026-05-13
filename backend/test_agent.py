"""
LedgerMind agent end-to-end test — runs 5 demo queries and prints results.
Run from backend/ directory with venv activated.
"""
import os
import re
import sys
import time
from dotenv import load_dotenv
load_dotenv()

from langchain_core.messages import HumanMessage
from app.agent.graph import build_graph

QUERIES = [
    (
        "Q1",
        "Which households have AUM over $1M and haven't had a meeting in the last 6 months?",
        {"run_python": True, "min_citations": 1},
    ),
    (
        "Q2",
        "What did we discuss about retirement timing with the Johnson family in their last review?",
        {"run_python": False, "min_citations": 1},
    ),
    (
        "Q3",
        "Run a Monte Carlo simulation on the H002 portfolio. 25-year horizon, 4.5% withdrawal rate, 10000 simulations.",
        {"run_python": True, "min_citations": 0},
    ),
    (
        "Q4",
        "Are any clients flagged for concentration risk? Define concentration as any single position over 15% of total holdings.",
        {"run_python": True, "min_citations": 1},
    ),
    (
        "Q5",
        "What's the asset-weighted average expense ratio across all households? Assume 0.08% for bonds, 0.04% for stocks, 0% for cash if expense ratios aren't in the data.",
        {"run_python": True, "min_citations": 0},
    ),
]


def run_query(qid: str, query: str):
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
    code_blocks = [tr for tr in tool_results if isinstance(tr, dict) and tr.get("tool") == "run_python"]

    return {
        "qid": qid,
        "answer": answer,
        "citations": citations,
        "code_executed": len(code_blocks) > 0,
        "code_blocks": code_blocks,
        "latency_ms": latency_ms,
        "citations_verified": result.get("citations_verified", False),
    }


def main():
    import time
    print("=" * 70)
    print("LEDGERMIND AGENT TEST — 5 DEMO QUERIES")
    print("=" * 70)

    all_passed = True

    for i, (qid, query, criteria) in enumerate(QUERIES):
        if i > 0:
            time.sleep(30)  # Wait 30s between queries to avoid TPM limits
        print(f"\n{'─'*70}")
        print(f"[{qid}] {query}")
        print("─" * 70)

        try:
            r = run_query(qid, query)
        except Exception as e:
            print(f"ERROR: {e}")
            all_passed = False
            continue

        # Print answer
        print(f"\nANSWER:\n{r['answer'][:1000]}")
        if len(r['answer']) > 1000:
            print(f"... [truncated, total {len(r['answer'])} chars]")

        # Print citations
        print(f"\nCITATIONS ({len(r['citations'])}): {r['citations'][:5]}")

        # Print code
        if r["code_executed"]:
            for cb in r["code_blocks"]:
                print(f"\nCODE EXECUTED:\n{cb.get('code', '')[:300]}")
                print(f"STDOUT:\n{cb.get('output', '')[:300]}")
        else:
            print("\n(No Python executed)")

        print(f"\nLATENCY: {r['latency_ms']:.0f}ms")

        # Evaluate pass criteria
        passed = True
        issues = []
        if criteria.get("run_python") and not r["code_executed"]:
            passed = False
            issues.append("FAIL: run_python not called (required)")
        if criteria.get("min_citations", 0) > 0 and len(r["citations"]) < criteria["min_citations"]:
            passed = False
            issues.append(f"FAIL: {len(r['citations'])} citations (need {criteria['min_citations']})")

        status = "PASS" if passed else "FAIL"
        if issues:
            for issue in issues:
                print(f"  {issue}")
        print(f"\n[{qid}] {status} | citations={len(r['citations'])} | code={'yes' if r['code_executed'] else 'no'} | {r['latency_ms']:.0f}ms")

        if not passed:
            all_passed = False

    print(f"\n{'='*70}")
    print(f"OVERALL: {'ALL PASSED' if all_passed else 'SOME FAILED'}")
    print("=" * 70)


if __name__ == "__main__":
    main()
