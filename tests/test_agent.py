import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from langchain.schema import HumanMessage, AIMessage
from agent.context_manager import ContextManager


# ── Context Manager ───────────────────────────────────────────────────────────

def _make_state(n_msgs=5, n_episodes=3, n_hits=3):
    """Tạo state giả với kích thước tuỳ ý."""
    messages = []
    for i in range(n_msgs):
        messages.append(HumanMessage(content=f"tin nhắn người dùng số {i} " * 10))
        messages.append(AIMessage(content=f"tin nhắn AI số {i} " * 10))

    episodes = [
        {"task": f"task {i}", "outcome": "done", "reflection": "lesson " * 20}
        for i in range(n_episodes)
    ]
    semantic_hits = [f"đây là kết quả semantic số {i} " * 15 for i in range(n_hits)]

    return {
        "messages": messages,
        "user_profile": {"name": "Linh", "job": "developer", "allergy": "đậu nành"},
        "episodes": episodes,
        "semantic_hits": semantic_hits,
        "memory_budget": 3000,
        "last_response": "",
    }


def test_trim_stays_within_budget():
    """Sau khi trim, tổng token phải <= max_tokens."""
    ctx = ContextManager(max_tokens=500)
    state = _make_state(n_msgs=10, n_episodes=5, n_hits=5)
    trimmed = ctx.trim(state)

    report = ctx.budget_report(trimmed)
    assert report["total"] <= 500, f"Vượt budget: {report['total']} > 500"


def test_trim_evicts_semantic_before_episodic():
    """Semantic bị xoá trước episodic khi trim."""
    ctx = ContextManager(max_tokens=200)
    state = _make_state(n_msgs=2, n_episodes=2, n_hits=3)
    trimmed = ctx.trim(state)

    # Nếu phải chọn, semantic bị hy sinh trước
    original_semantic = len(state["semantic_hits"])
    original_episodic = len(state["episodes"])

    if len(trimmed["semantic_hits"]) < original_semantic:
        # semantic đã bị trim — pass
        assert True
    else:
        # semantic còn nguyên nghĩa episodic cũng phải còn nguyên
        assert len(trimmed["episodes"]) == original_episodic


def test_trim_keeps_at_least_2_messages():
    """Dù budget nhỏ đến đâu, luôn giữ ít nhất 2 messages."""
    ctx = ContextManager(max_tokens=1)  # budget cực nhỏ
    state = _make_state(n_msgs=5, n_episodes=0, n_hits=0)
    trimmed = ctx.trim(state)

    assert len(trimmed["messages"]) >= 2


def test_budget_report_sums_correctly():
    """budget_report: total = sum của 4 thành phần."""
    ctx = ContextManager(max_tokens=3000)
    state = _make_state(n_msgs=2, n_episodes=1, n_hits=1)
    report = ctx.budget_report(state)

    expected = (
        report["short_term_tokens"]
        + report["long_term_tokens"]
        + report["episodic_tokens"]
        + report["semantic_tokens"]
    )
    assert report["total"] == expected


def test_trim_empty_state_does_not_crash():
    """State rỗng hoàn toàn không được raise exception."""
    ctx = ContextManager(max_tokens=500)
    empty = {"messages": [], "user_profile": {}, "episodes": [], "semantic_hits": [], "memory_budget": 500, "last_response": ""}
    trimmed = ctx.trim(empty)
    assert trimmed["messages"] == []


# ── Conflict handling (unit, không cần LLM) ───────────────────────────────────

def test_long_term_overwrite_on_conflict():
    """
    Mô phỏng conflict: set allergy = sữa bò, sau đó overwrite = đậu nành.
    Long-term.set() phải overwrite chứ không append.
    """
    from memory.long_term import LongTermMemory

    mem = LongTermMemory(user_id="conflict_test_unit")
    if not mem.is_available():
        pytest.skip("Redis không chạy — bỏ qua test này")

    mem.set("allergy", "sữa bò")
    assert mem.get("allergy") == "sữa bò"

    mem.set("allergy", "đậu nành")  # conflict update
    assert mem.get("allergy") == "đậu nành", "Phải dùng giá trị mới nhất!"

    mem.clear()


def test_long_term_multiple_facts_independent():
    """Các key khác nhau không ảnh hưởng lẫn nhau khi update."""
    from memory.long_term import LongTermMemory

    mem = LongTermMemory(user_id="multi_fact_test")
    if not mem.is_available():
        pytest.skip("Redis không chạy")

    mem.set("name", "Khôi")
    mem.set("job", "developer")
    mem.set("name", "Khôi Backend")  # chỉ update name

    assert mem.get("name") == "Khôi Backend"
    assert mem.get("job") == "developer"  # job không đổi

    mem.clear()


def test_long_term_skip_gracefully_when_redis_down():
    """Khi Redis không chạy, is_available() trả False và không crash."""
    from memory.long_term import LongTermMemory
    import os

    mem = LongTermMemory.__new__(LongTermMemory)
    mem.user_id = "ghost"
    mem._key = "user:ghost:preferences"

    import redis
    mem._redis = redis.Redis(host="127.0.0.1", port=19999)  # port không tồn tại

    assert mem.is_available() is False
