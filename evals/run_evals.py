import os
import json
import time
from ledgermind.backend.app.agent.graph import build_graph
from ledgermind.backend.app.agent.tools import list_clients
from ledgermind.backend.app.agent.citations import verify_citations
from langchain_core.messages import HumanMessage, SystemMessage

def run_evals():
    graph = build_graph()
    client_context = list_clients()
    
    with open("evals/golden.jsonl", "r") as f:
        queries = [json.loads(line) for line in f]
        
    results = []
    print(f"{'Query':<60} | {'Cit':<3} | {'Acc':<3} | {'Status'}")
    print("-" * 80)
    
    for q in queries:
        query_text = q["query"]
        state = {
            "messages": [
                SystemMessage(content=f"Available clients:\n{client_context}"),
                HumanMessage(content=query_text)
            ],
            "retry_count": 0,
            "tool_results": []
        }
        
        try:
            start_time = time.time()
            res = graph.invoke(state)
            end_time = time.time()
            
            answer = res["final_answer"]
            cit_ok = res.get("citations_verified", False)
            
            # Simple accuracy check
            acc_ok = True
            if "expected_names" in q:
                for name in q["expected_names"]:
                    if name.lower() not in answer.lower():
                        acc_ok = False
            if "expected_keywords" in q:
                for kw in q["expected_keywords"]:
                    if kw.lower() not in answer.lower():
                        acc_ok = False
            
            status = "PASS" if acc_ok and cit_ok else "FAIL"
            print(f"{query_text[:60]:<60} | {cit_ok} | {acc_ok} | {status}")
            
            results.append({
                "query": query_text,
                "citation_ok": cit_ok,
                "accuracy_ok": acc_ok,
                "latency_ms": (end_time - start_time) * 1000
            })
        except Exception as e:
            print(f"{query_text[:60]:<60} | ERROR: {str(e)}")
            
    # Print summary
    total = len(results)
    cit_score = sum(1 for r in results if r["citation_ok"]) / total
    acc_score = sum(1 for r in results if r["accuracy_ok"]) / total
    print("\nSummary:")
    print(f"Citation Correctness: {cit_score:.2%}")
    print(f"Numerical Accuracy: {acc_score:.2%}")

if __name__ == "__main__":
    run_evals()
