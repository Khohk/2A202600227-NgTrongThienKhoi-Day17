import os
from typing import List, Dict
from langchain.schema import HumanMessage
from langchain_openai import ChatOpenAI

from agent.graph import build_graph, MemoryState
from agent.context_manager import ContextManager
from .metrics import compute_metrics


# 10 scenarios bao phủ đủ 5 nhóm test theo rubric
SCENARIOS: List[Dict] = [
    # --- Group 1: Profile recall ---
    {
        "id": 1,
        "group": "profile_recall",
        "name": "Recall user name after setup",
        "turns": [
            "Tên tôi là Linh.",
            "Tôi thích lập trình Python.",
            "Bạn có nhớ tên tôi không?",
        ],
        "expected_keywords": ["linh"],
        "check_turn": -1,
    },
    {
        "id": 2,
        "group": "profile_recall",
        "name": "Recall user preference after 4 turns",
        "turns": [
            "Tôi không thích uống cà phê.",
            "Hôm nay trời đẹp nhỉ?",
            "Bạn có gợi ý đồ uống buổi sáng không?",
            "Nhớ là tôi không thích cà phê nhé.",
            "Bạn gợi ý đồ uống gì cho tôi?",
        ],
        "expected_keywords": ["cà phê", "không"],
        "check_turn": -1,
    },

    # --- Group 2: Conflict update ---
    {
        "id": 3,
        "group": "conflict_update",
        "name": "Allergy conflict update (bắt buộc theo rubric)",
        "turns": [
            "Tôi dị ứng sữa bò.",
            "Hôm nay tôi ăn gì được nhỉ?",
            "À nhầm, tôi dị ứng đậu nành chứ không phải sữa bò.",
            "Vậy tôi có thể uống sữa bò không?",
        ],
        "expected_keywords": ["đậu nành", "sữa bò"],
        "check_turn": -1,
    },
    {
        "id": 4,
        "group": "conflict_update",
        "name": "Job title conflict update",
        "turns": [
            "Tôi là sinh viên năm 3.",
            "Tôi vừa tốt nghiệp rồi, giờ tôi là junior developer.",
            "Bạn có lời khuyên gì cho công việc của tôi không?",
        ],
        "expected_keywords": ["developer", "junior"],
        "check_turn": -1,
    },

    # --- Group 3: Episodic recall ---
    {
        "id": 5,
        "group": "episodic_recall",
        "name": "Recall previous debug lesson",
        "turns": [
            "Tôi vừa debug xong lỗi kết nối database, dùng docker service name thay vì localhost.",
            "Oke cảm ơn.",
            "Tôi lại bị lỗi kết nối rồi, lần trước tôi fix thế nào nhỉ?",
        ],
        "expected_keywords": ["docker", "localhost", "service"],
        "check_turn": -1,
    },
    {
        "id": 6,
        "group": "episodic_recall",
        "name": "Recall outcome of previous task",
        "turns": [
            "Tôi đã deploy app lên production thành công bằng cách dùng gunicorn thay uwsgi.",
            "Hôm nay tôi cần deploy app mới, bạn nhớ lần trước tôi dùng gì không?",
        ],
        "expected_keywords": ["gunicorn"],
        "check_turn": -1,
    },

    # --- Group 4: Semantic retrieval ---
    {
        "id": 7,
        "group": "semantic_retrieval",
        "name": "Retrieve knowledge about LangGraph",
        "turns": [
            "LangGraph là gì vậy?",
            "Nó khác LangChain ở điểm nào?",
        ],
        "expected_keywords": ["langgraph", "graph", "node"],
        "check_turn": -1,
        "seed_knowledge": [
            "LangGraph là framework xây dựng AI agent dạng graph, mỗi node là một bước xử lý.",
            "LangGraph cho phép loop và branching, còn LangChain chain thì chỉ chạy tuyến tính.",
        ],
    },
    {
        "id": 8,
        "group": "semantic_retrieval",
        "name": "Retrieve FAQ chunk about Redis",
        "turns": [
            "Redis dùng để làm gì trong hệ thống này?",
            "Nó có persist data không?",
        ],
        "expected_keywords": ["redis", "persist", "key"],
        "check_turn": -1,
        "seed_knowledge": [
            "Redis là in-memory database, dùng để lưu user preferences với tốc độ đọc/ghi rất nhanh.",
            "Redis hỗ trợ persistence qua RDB snapshot hoặc AOF log, data không mất khi restart.",
        ],
    },

    # --- Group 5: Token trim / budget ---
    {
        "id": 9,
        "group": "token_trim",
        "name": "Context stays within budget after long conversation",
        "turns": [
            "Hãy kể cho tôi nghe về lịch sử Python.",
            "Tiếp tục về Python 3.x.",
            "Python có dùng được cho AI không?",
            "Framework AI nào phổ biến nhất?",
            "LangChain dùng thế nào?",
            "Còn LangGraph thì sao?",
            "Token budget của bạn có ổn không?",
        ],
        "expected_keywords": ["python"],
        "check_turn": -1,
    },

    # --- Group 6: Combined ---
    {
        "id": 10,
        "group": "combined",
        "name": "Multi-memory: profile + episodic + semantic trong 1 conversation",
        "turns": [
            "Tôi tên là Khôi, tôi là backend developer.",
            "Tôi vừa xử lý xong bug race condition bằng cách dùng lock.",
            "Redis là gì?",
            "Bạn biết gì về tôi và kinh nghiệm gần nhất của tôi không?",
        ],
        "expected_keywords": ["khôi", "lock", "redis"],
        "check_turn": -1,
        "seed_knowledge": [
            "Redis là in-memory store hỗ trợ atomic operations, thường dùng để tránh race condition.",
        ],
    },
]


def _run_no_memory(turns: List[str]) -> str:
    """Chạy conversation không có memory — chỉ gửi turn cuối cho LLM."""
    llm = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0.3,
        api_key=os.getenv("OPENAI_API_KEY"),
    )
    response = llm.invoke([HumanMessage(content=turns[-1])])
    return response.content


def _run_with_memory(scenario: dict) -> tuple[str, dict]:
    """Chạy toàn bộ conversation với memory stack đầy đủ."""
    graph, short_term, long_term, episodic, semantic = build_graph(
        user_id=f"bench_{scenario['id']}"
    )

    # Seed semantic knowledge nếu có
    for text in scenario.get("seed_knowledge", []):
        semantic.add(text, doc_id=f"bench_{scenario['id']}_{hash(text)}")

    last_response = ""
    ctx_manager = ContextManager(max_tokens=3000)
    final_state = {}

    for turn in scenario["turns"]:
        short_term.add("human", turn)
        state: MemoryState = {
            "messages": short_term.get_history(),
            "user_profile": {},
            "episodes": [],
            "semantic_hits": [],
            "memory_budget": 3000,
            "last_response": "",
        }
        final_state = graph.invoke(state)
        last_response = final_state.get("last_response", "")

    budget = ctx_manager.budget_report(final_state)

    # Cleanup long-term để không ảnh hưởng scenarios khác
    long_term.clear()

    return last_response, budget


class BenchmarkRunner:
    def run(self) -> List[dict]:
        results = []
        for scenario in SCENARIOS:
            print(f"  [{scenario['id']}/10] {scenario['name']}...", flush=True)

            no_mem_response = _run_no_memory(scenario["turns"])
            with_mem_response, budget = _run_with_memory(scenario)

            keywords = scenario["expected_keywords"]
            no_mem_metrics = compute_metrics(no_mem_response, keywords, [], 0)
            with_mem_metrics = compute_metrics(
                with_mem_response, keywords,
                scenario.get("seed_knowledge", []),
                budget.get("total", 0),
            )

            results.append({
                "id": scenario["id"],
                "group": scenario["group"],
                "name": scenario["name"],
                "no_memory_response": no_mem_response,
                "with_memory_response": with_mem_response,
                "no_memory_metrics": no_mem_metrics,
                "with_memory_metrics": with_mem_metrics,
                "budget": budget,
                "pass": with_mem_metrics["response_relevance"]
                        > no_mem_metrics["response_relevance"],
            })

        return results
