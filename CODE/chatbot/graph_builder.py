from .graph_nodes import router_node, prepare_question_node, process_answer_node, build_risk_assessment_prompt
from .graph_state import *
from langgraph.graph import StateGraph, END
from .chat_session import ChatSession

def print_graph_mermaid(graph, save_to_file=False, filename="graph_mermaid.md"):
    mermaid = graph.to_mermaid()
    print("\n--- Mermaid Diagram ---\n")
    print(mermaid)
    if save_to_file:
        with open(filename, "w") as f:
            f.write("```mermaid\n")
            f.write(mermaid)
            f.write("\n```")
        print(f"Mermaid diagram saved to {filename}")



def get_graph() -> StateGraph[DiabetesChatbotState]:
    builder = StateGraph(DiabetesChatbotState)
    session = ChatSession()

    # --- Add nodes ---
    builder.add_node("router", router_node)
    builder.add_node("prepare_question", lambda state: prepare_question_node(state, session))
    builder.add_node("process_answer", lambda state: process_answer_node(state, session))
    builder.add_node("build_risk_assessment_prompt", lambda state: build_risk_assessment_prompt(state, session))

    # --- Conditional branching from router ---
    def branch_from_router(state):
        route = state.get("route")
        if route == "ask":
            return "prepare_question"
        if route == "answer":
            return "process_answer"
        if route == "complete":
            return "build_risk_assessment_prompt"
        return END

    builder.add_conditional_edges("router", branch_from_router)

    # --- Linear edges ---
    builder.add_edge("process_answer", "router")
    builder.add_edge("prepare_question", END)
    builder.add_edge("build_risk_assessment_prompt", END)

    # --- Entry point ---
    builder.set_entry_point("router")

    graph = builder.compile()
    return graph, session


