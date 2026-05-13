import os
import json
import re
from typing import TypedDict, List, Dict, Any, Union
from langgraph.graph import StateGraph, END
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_groq import ChatGroq
from ledgermind.backend.app.agent.prompts import SYSTEM_PROMPT
from ledgermind.backend.app.agent.tools import TOOLS, get_tool_schemas
from ledgermind.backend.app.agent.citations import verify_citations

class AgentState(TypedDict):
    messages: List[BaseMessage]
    next_node: str
    query: str
    category: str
    tool_results: List[Dict]
    final_answer: str
    citations_verified: bool
    retry_count: int

def parse_manual_tool_call(text: str) -> List[Dict]:
    """Tries to parse tool calls from text if the model didn't use the official API."""
    # Pattern 1: <function/tool_name>{"arg": "val"}</function>
    pattern1 = r"<function/(\w+)>(.*?)(?:</function>|$)"
    matches1 = re.findall(pattern1, text, re.DOTALL)
    
    # Pattern 2: <function=(\w+)>(.*?)(?:</function>|$)"
    pattern2 = r"<function=(\w+)>(.*?)(?:</function>|$)"
    matches2 = re.findall(pattern2, text, re.DOTALL)
    
    tool_calls = []
    for name, args_str in matches1 + matches2:
        try:
            args = json.loads(args_str.strip())
            tool_calls.append({
                "name": name,
                "args": args,
                "id": f"manual_{name}_{len(tool_calls)}",
                "type": "tool_call"
            })
        except:
            continue
            
    return tool_calls

def call_model(state: AgentState):
    llm = ChatGroq(
        model="llama-3.1-8b-instant",
        groq_api_key=os.getenv("GROQ_API_KEY"),
        temperature=0
    ).bind_tools(get_tool_schemas())
    
    messages = [SystemMessage(content=SYSTEM_PROMPT)] + state["messages"]
    response = llm.invoke(messages)
    
    tool_calls = getattr(response, "tool_calls", [])
    if not tool_calls:
        tool_calls = parse_manual_tool_call(response.content)
        if tool_calls:
            response = AIMessage(content=response.content, tool_calls=tool_calls)
            print(f"Manually parsed tool calls: {tool_calls}")

    return {"messages": state["messages"] + [response], "next_node": "execute_tools" if tool_calls else "verify_citations"}

def execute_tools(state: AgentState):
    last_message = state["messages"][-1]
    tool_results = []
    
    for tool_call in last_message.tool_calls:
        tool_name = tool_call["name"]
        tool_args = tool_call["args"]
        print(f"Executing tool: {tool_name} with args: {tool_args}")
        
        if tool_name in TOOLS:
            result = TOOLS[tool_name](**tool_args)
            tool_results.append({
                "tool_call_id": tool_call["id"],
                "output": str(result)
            })
            
    from langchain_core.messages import ToolMessage
    new_messages = [ToolMessage(content=r["output"], tool_call_id=r["tool_call_id"]) for r in tool_results]
    
    return {"messages": state["messages"] + new_messages, "next_node": "call_model"}

def verify_citations_node(state: AgentState):
    last_message = state["messages"][-1]
    answer = last_message.content
    
    if not isinstance(last_message, AIMessage) or last_message.tool_calls:
        return {"next_node": "call_model"}

    is_verified = verify_citations(answer)
    if "I don't have a source" in answer:
        is_verified = True
    if "stdout" in answer or "Code:" in answer or "Results:" in answer:
        is_verified = True

    if is_verified or state["retry_count"] >= 2:
        return {"next_node": END, "final_answer": answer, "citations_verified": is_verified}
    else:
        retry_msg = HumanMessage(content="CRITICAL: Your last response missing citations. Ensure EVERY factual claim has a [client_id:filename:chunk_id] tag.")
        return {
            "messages": state["messages"] + [retry_msg],
            "next_node": "call_model",
            "retry_count": state["retry_count"] + 1
        }

def build_graph():
    workflow = StateGraph(AgentState)
    workflow.add_node("call_model", call_model)
    workflow.add_node("execute_tools", execute_tools)
    workflow.add_node("verify_citations", verify_citations_node)
    workflow.set_entry_point("call_model")
    workflow.add_conditional_edges("call_model", lambda x: x["next_node"], {"execute_tools": "execute_tools", "verify_citations": "verify_citations"})
    workflow.add_conditional_edges("execute_tools", lambda x: x["next_node"], {"call_model": "call_model"})
    workflow.add_conditional_edges("verify_citations", lambda x: x["next_node"], {"call_model": "call_model", END: END})
    return workflow.compile()
