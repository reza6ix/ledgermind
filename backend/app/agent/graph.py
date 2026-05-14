import os
import json
import re
from typing import TypedDict, List, Dict, Any, Union
from langgraph.graph import StateGraph, END
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage, ToolMessage
from langchain_groq import ChatGroq
from app.agent.prompts import SYSTEM_PROMPT
from app.agent.tools import TOOLS, get_tool_schemas
from app.agent.citations import verify_citations


class AgentState(TypedDict):
    messages: List[BaseMessage]
    next_node: str
    query: str
    category: str
    tool_results: List[Dict]
    final_answer: str
    citations_verified: bool
    retry_count: int
    household_id: str


def _make_llm():
    # Primary: moonshotai/kimi-k2-instruct (not available in this account)
    # Using llama-4-scout: reliable tool-calling with OpenAI-format schemas, high rate limits
    model = os.getenv("GROQ_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct")
    return ChatGroq(
        model=model,
        groq_api_key=os.getenv("GROQ_API_KEY"),
        temperature=0,
        max_tokens=2048,
    ).bind_tools(get_tool_schemas())


def parse_manual_tool_call(text: str) -> List[Dict]:
    """Parse tool calls from various malformed formats the model might emit."""
    text = text.strip()
    tool_calls = []

    # Format 1: JSON array [{"name": "...", "parameters": {...}}]
    if text.startswith("["):
        try:
            arr = json.loads(text)
            if isinstance(arr, list):
                for item in arr:
                    if isinstance(item, dict) and "name" in item:
                        name = item["name"]
                        args = item.get("parameters", item.get("args", item.get("input", {})))
                        if isinstance(args, dict):
                            tool_calls.append({
                                "name": name, "args": args,
                                "id": f"manual_{name}_{len(tool_calls)}", "type": "tool_call"
                            })
                if tool_calls:
                    return tool_calls
        except Exception:
            pass

    # Format 2: JSON object {"name": "...", "parameters": {...}}
    if text.startswith("{"):
        try:
            obj = json.loads(text)
            if isinstance(obj, dict) and "name" in obj:
                name = obj["name"]
                args = obj.get("parameters", obj.get("args", obj.get("input", {})))
                if isinstance(args, dict):
                    return [{"name": name, "args": args, "id": f"manual_{name}_0", "type": "tool_call"}]
        except Exception:
            pass

    # Format 3: XML-like variants
    # Covers: <function=name {json}> | <function=name {json} </function> | <function=name>json</function>
    for pattern in [
        r"<function=(\w+)\s+({.*?})\s*(?:</function>|>)",  # <function=name {json}> or <function=name {json} </function>
        r"<function/(\w+)>(.*?)(?:</function>|$)",
        r"<function=(\w+)>(.*?)(?:</function>|$)",
    ]:
        for name, args_str in re.findall(pattern, text, re.DOTALL):
            try:
                args = json.loads(args_str.strip())
                tool_calls.append({
                    "name": name, "args": args,
                    "id": f"manual_{name}_{len(tool_calls)}", "type": "tool_call"
                })
            except Exception:
                continue
        if tool_calls:
            return tool_calls

    return tool_calls


def _extract_failed_generation(e: Exception) -> str:
    """Extract failed_generation text from a Groq API exception."""
    # Try .body attribute (Groq SDK)
    body = getattr(e, "body", None)
    if isinstance(body, dict):
        fg = body.get("error", {}).get("failed_generation", "")
        if fg:
            return fg
    # Fallback: parse string repr
    import ast
    err_str = str(e)
    try:
        m = re.search(r"\{.*\}", err_str, re.DOTALL)
        if m:
            d = ast.literal_eval(m.group(0))
            return d.get("error", {}).get("failed_generation", "")
    except Exception:
        pass
    return ""


def call_model(state: AgentState):
    import time as _time
    llm = _make_llm()
    messages = [SystemMessage(content=SYSTEM_PROMPT)] + state["messages"]

    # Retry loop for rate limits
    response = None
    last_error = None
    for attempt in range(3):
        try:
            response = llm.invoke(messages)
            last_error = None
            break
        except Exception as e:
            last_error = e
            err_str = str(e)
            if "429" in err_str or "rate_limit" in err_str.lower() or "413" in err_str:
                wait = (attempt + 1) * 25
                print(f"[RATE LIMIT] Waiting {wait}s (attempt {attempt+1}/3)")
                _time.sleep(wait)
                continue
            # Not a rate limit — handle below
            break

    # Handle non-retryable errors (400 tool_use_failed, etc.)
    if last_error is not None and response is None:
        err_str = str(last_error)
        if "tool_use_failed" in err_str or "failed_generation" in err_str or "400" in err_str:
            print(f"[WARN] Tool call error: {err_str[:200]}")
            failed_gen = _extract_failed_generation(last_error)
            if failed_gen:
                stripped = failed_gen.strip()
                # Plain text → final answer
                if not (stripped.startswith('[') or stripped.startswith('{') or stripped.startswith('<function')):
                    print("[INFO] Using failed_generation as final answer")
                    resp = AIMessage(content=stripped)
                    return {"messages": state["messages"] + [resp], "next_node": "verify_citations"}
                # JSON/XML → try to parse as tool call
                tcs = parse_manual_tool_call(stripped)
                if tcs:
                    print(f"[INFO] Recovered {len(tcs)} tool call(s)")
                    resp = AIMessage(content="", tool_calls=tcs)
                    return {"messages": state["messages"] + [resp], "next_node": "execute_tools"}

            # Last resort: direct answer without tools
            print("[WARN] Falling back to direct answer")
            llm_direct = ChatGroq(
                model=os.getenv("GROQ_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct"),
                groq_api_key=os.getenv("GROQ_API_KEY"),
                temperature=0,
                max_tokens=1024,
            )
            try:
                resp = llm_direct.invoke(messages + [HumanMessage(
                    content="Answer directly in plain text with [H000:filename] citations. No function calls."
                )])
                return {"messages": state["messages"] + [resp], "next_node": "verify_citations"}
            except Exception:
                pass

        resp = AIMessage(content="I encountered a technical error. Please try again.")
        return {"messages": state["messages"] + [resp], "next_node": "verify_citations"}

    if last_error is not None:
        # Rate limit exhausted
        resp = AIMessage(content="Rate limit reached. Please wait a moment and try again.")
        return {"messages": state["messages"] + [resp], "next_node": "verify_citations"}

    tool_calls = getattr(response, "tool_calls", [])
    if not tool_calls and response.content:
        tool_calls = parse_manual_tool_call(response.content)
        if tool_calls:
            response = AIMessage(content=response.content, tool_calls=tool_calls)

    next_node = "execute_tools" if tool_calls else "verify_citations"
    return {"messages": state["messages"] + [response], "next_node": next_node}


def execute_tools(state: AgentState):
    last_message = state["messages"][-1]
    existing_results = state.get("tool_results", [])
    new_tool_results = []
    new_messages = []

    for tool_call in last_message.tool_calls:
        tool_name = tool_call["name"]
        tool_args = tool_call["args"]
        print(f"[TOOL] {tool_name}({list(tool_args.keys())})")

        raw_output = TOOLS[tool_name](**tool_args) if tool_name in TOOLS else f"Tool '{tool_name}' not found."

        # run_python returns structured JSON with stdout + charts
        charts = []
        display_output = str(raw_output)
        if tool_name == "run_python":
            try:
                parsed = json.loads(raw_output)
                if isinstance(parsed, dict):
                    display_output = parsed.get("stdout", "(no output)")
                    charts = parsed.get("charts", [])
            except Exception:
                display_output = str(raw_output)

        new_tool_results.append({
            "tool": tool_name,
            "args": tool_args,
            "output": display_output,
            "code": tool_args.get("code", "") if tool_name == "run_python" else "",
            "charts": charts,
        })
        # Feed only stdout to the agent — don't bloat context with base64 chart data
        truncated = display_output[:3000] + "...[truncated]" if len(display_output) > 3000 else display_output
        new_messages.append(ToolMessage(content=truncated, tool_call_id=tool_call["id"]))

    return {
        "messages": state["messages"] + new_messages,
        "tool_results": existing_results + new_tool_results,
        "next_node": "call_model",
    }


def verify_citations_node(state: AgentState):
    last_message = state["messages"][-1]

    if not isinstance(last_message, AIMessage) or getattr(last_message, "tool_calls", []):
        return {"next_node": "call_model"}

    answer = last_message.content

    refusal_phrases = ["i don't have a source", "out of scope", "i cannot answer", "no relevant documents"]
    if any(p in answer.lower() for p in refusal_phrases):
        return {"next_node": END, "final_answer": answer, "citations_verified": True}

    tool_results = state.get("tool_results", [])
    is_verified, error_msg = verify_citations(answer, tool_results)

    if is_verified or state["retry_count"] >= 2:
        return {"next_node": END, "final_answer": answer, "citations_verified": is_verified}

    retry_msg = HumanMessage(
        content=f"CITATION ERROR: {error_msg}\n\nRevise your response. Every factual claim needs [HouseID:filename]. Every number needs either a citation or run_python."
    )
    return {
        "messages": state["messages"] + [retry_msg],
        "next_node": "call_model",
        "retry_count": state["retry_count"] + 1,
    }


def build_graph():
    workflow = StateGraph(AgentState)
    workflow.add_node("call_model", call_model)
    workflow.add_node("execute_tools", execute_tools)
    workflow.add_node("verify_citations", verify_citations_node)
    workflow.set_entry_point("call_model")
    workflow.add_conditional_edges(
        "call_model", lambda x: x["next_node"],
        {"execute_tools": "execute_tools", "verify_citations": "verify_citations"}
    )
    workflow.add_conditional_edges(
        "execute_tools", lambda x: x["next_node"], {"call_model": "call_model"}
    )
    workflow.add_conditional_edges(
        "verify_citations", lambda x: x["next_node"], {"call_model": "call_model", END: END}
    )
    return workflow.compile()
