import os
import time
import json
from ledgermind.backend.app.agent.graph import build_graph
from langchain_core.messages import HumanMessage, SystemMessage
from ledgermind.backend.app.storage.audit_log import log_run

from ledgermind.backend.app.agent.tools import list_clients

def test_queries():
    graph = build_graph()
    client_context = list_clients()
    
    queries = [
        "Which households have AUM over $1M and haven't had a meeting in the last 6 months?",
        "What did we discuss about retirement timing with the Johnson family in their last review?",
        "Run a Monte Carlo on the Johnson household portfolio. 25-year horizon, 4.5% withdrawal. Use aum as initial balance, 7% return, 15% vol."
    ]
    
    for q in queries:
        print(f"\nQUERY: {q}")
        start_time = time.time()
        
        state = {
            "messages": [
                SystemMessage(content=f"Available clients:\n{client_context}"),
                HumanMessage(content=q)
            ],
            "retry_count": 0,
            "tool_results": []
        }
        
        try:
            result = graph.invoke(state)
            end_time = time.time()
            latency = (end_time - start_time) * 1000
            
            print(f"ANSWER: {result['final_answer']}")
            print(f"LATENCY: {latency:.2f}ms")
            print(f"CITATIONS: {result.get('citations_verified', False)}")
            
            # Log to audit
            log_run(q, "test", [], result['final_answer'], latency, 0)
        except Exception as e:
            print(f"ERROR: {str(e)}")

if __name__ == "__main__":
    test_queries()
