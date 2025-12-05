from typing import TypedDict, Any, List, Dict

class DiabetesChatbotState(TypedDict):
    responses: Dict[str, Any]             # All responses keyed by question ID
    history: List[Any]                    # Conversation history (messages)
    qdrant_client: Any                    # Vector DB client instance
    risk: str                             # Calculated risk category
    score: int                            # Numerical risk score
    interventions: str                    # Suggested interventions
    current_id: int                       # Current question number (0–18)
    next_step: str                        # 'ask_next' | 'complete'

