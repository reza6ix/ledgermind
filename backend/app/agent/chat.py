import os
import time
from ledgermind.backend.app.agent.graph import build_graph
from langchain_core.messages import HumanMessage

def chat():
    graph = build_graph()
    
    print("LedgerMind Agent Terminal Chat")
    print("Type 'exit' to quit.")
    
    while True:
        user_input = input("\nYou: ")
        if user_input.lower() in ["exit", "quit"]:
            break
            
        start_time = time.time()
        
        state = {
            "messages": [HumanMessage(content=user_input)],
            "retry_count": 0,
            "tool_results": []
        }
        
        result = graph.invoke(state)
        
        end_time = time.time()
        latency = (end_time - start_time) * 1000
        
        print(f"\nLedgerMind: {result['final_answer']}")
        print(f"\n[Latency: {latency:.2f}ms, Citations Verified: {result.get('citations_verified', False)}]")

if __name__ == "__main__":
    chat()
