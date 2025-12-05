from chat_session import ChatSession
from langchain_core.messages import HumanMessage
from qdrant import *
from graph_state import DiabetesChatbotState
from graph_builder import get_graph

## IMPORTS AND SETUP
if __name__ == "__main__":
    client = get_qdrant_client()
    check_if_collection_exist(client, "diabetes-interventions")
    state: DiabetesChatbotState = {
        "responses": {},
        "history": [],
        "qdrant_client": client
    }
    user_message = HumanMessage(content="")
    graph,session = get_graph()
    result_state = graph.invoke(state, {"recursion_limit": 100})
    print("Session: ",session.get_messages())
    print("Final State: ", result_state)