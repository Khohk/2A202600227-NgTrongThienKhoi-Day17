import os
from typing import TypedDict, List
from langgraph.graph import StateGraph, END
from langchain.schema import BaseMessage

from memory import ShortTermMemory, LongTermMemory, EpisodicMemory, SemanticMemory
from .router import MemoryRouter
from .context_manager import ContextManager
from .nodes import make_nodes


class MemoryState(TypedDict):
    """State dict truyền qua các node trong graph."""
    messages: List[BaseMessage]
    user_profile: dict
    episodes: list
    semantic_hits: List[str]
    memory_budget: int
    last_response: str


def build_graph(user_id: str = "default") -> tuple:
    """
    Khởi tạo toàn bộ memory stack và build LangGraph.
    Trả về (compiled_graph, short_term) để caller có thể thêm message.
    """
    short_term = ShortTermMemory(max_messages=20)
    long_term = LongTermMemory(user_id=user_id)
    episodic = EpisodicMemory(log_path=os.getenv("EPISODIC_LOG_PATH", "./data/episodic_log.json"))
    semantic = SemanticMemory()

    router = MemoryRouter(short_term, long_term, episodic, semantic)
    ctx_manager = ContextManager(max_tokens=3000)

    retrieve_memory, generate_response, save_memory = make_nodes(
        short_term, long_term, episodic, semantic, router, ctx_manager
    )

    graph = StateGraph(MemoryState)

    graph.add_node("retrieve_memory", retrieve_memory)
    graph.add_node("generate_response", generate_response)
    graph.add_node("save_memory", save_memory)

    # Flow: retrieve → generate → save → END
    graph.set_entry_point("retrieve_memory")
    graph.add_edge("retrieve_memory", "generate_response")
    graph.add_edge("generate_response", "save_memory")
    graph.add_edge("save_memory", END)

    return graph.compile(), short_term, long_term, episodic, semantic
