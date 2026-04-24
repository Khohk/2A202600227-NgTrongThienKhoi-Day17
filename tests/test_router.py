import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from memory.short_term import ShortTermMemory
from memory.long_term import LongTermMemory
from memory.episodic import EpisodicMemory
from memory.semantic import SemanticMemory
from agent.router import MemoryRouter


def _make_router(tmp_path=None, user_id="test_router"):
    short = ShortTermMemory()
    long = LongTermMemory(user_id=user_id)
    ep = EpisodicMemory(log_path=str(tmp_path / "ep.json") if tmp_path else "./data/episodic_log_test.json")
    sem = SemanticMemory(collection_name=f"router_test_{user_id}")
    return MemoryRouter(short, long, ep, sem), short, long, ep, sem


def test_router_profile_keyword_triggers_long_term(tmp_path):
    """Query chứa 'tên' phải kéo long-term profile."""
    router, _, long, *_ = _make_router(tmp_path, "rt1")
    long.set("name", "Linh")

    result = router.route("Bạn có nhớ tên tôi không?")
    assert result["user_profile"].get("name") == "Linh"
    long.clear()


def test_router_episodic_keyword_triggers_episodic(tmp_path):
    """Query chứa 'lần trước' phải kéo episodic memory."""
    router, _, _, ep, _ = _make_router(tmp_path, "rt2")
    ep.add("debug lỗi", ["check log"], "success", "dùng docker service name")

    result = router.route("Lần trước tôi fix lỗi thế nào?")
    assert len(result["episodes"]) > 0


def test_router_semantic_keyword_triggers_semantic(tmp_path):
    """Query chứa 'là gì' phải kéo semantic memory."""
    router, _, _, _, sem = _make_router(tmp_path, "rt3")
    sem.add("Redis là in-memory database.", doc_id="redis_def")

    result = router.route("Redis là gì?")
    assert len(result["semantic_hits"]) > 0
    sem.clear()


def test_router_empty_query_does_not_crash(tmp_path):
    """Query rỗng không được raise exception."""
    router, *_ = _make_router(tmp_path, "rt4")
    result = router.route("")
    assert "messages" in result


def test_router_all_caps_query_still_matches(tmp_path):
    """Query VIẾT HOA vẫn match được keyword."""
    router, _, long, *_ = _make_router(tmp_path, "rt5")
    long.set("name", "Khôi")

    result = router.route("BẠN NHỚ TÊN TÔI KHÔNG?")
    assert result["user_profile"].get("name") == "Khôi"
    long.clear()


def test_router_multi_intent_query_hits_multiple_backends(tmp_path):
    """Query vừa hỏi tên vừa hỏi kinh nghiệm → cả profile lẫn episodic được kéo."""
    router, _, long, ep, _ = _make_router(tmp_path, "rt6")
    long.set("name", "An")
    ep.add("viết unit test", [], "success", "dùng pytest fixture")

    result = router.route("Bạn nhớ tên tôi và lần trước tôi làm gì không?")
    assert result["user_profile"].get("name") == "An"
    assert len(result["episodes"]) > 0
    long.clear()


def test_router_always_returns_short_term(tmp_path):
    """Short-term luôn được trả về dù query không match keyword nào."""
    router, short, *_ = _make_router(tmp_path, "rt7")
    short.add("human", "tin nhắn ngẫu nhiên")

    result = router.route("thời tiết hôm nay thế nào")
    assert len(result["messages"]) == 1


def test_router_fresh_session_loads_profile_anyway(tmp_path):
    """Khi short-term < 3 messages, profile tự động được load dù không có keyword."""
    router, _, long, *_ = _make_router(tmp_path, "rt8")
    long.set("language", "Vietnamese")

    # Chỉ có 1 message → _is_profile_intent trả True
    result = router.route("Hôm nay trời đẹp quá")
    assert result["user_profile"].get("language") == "Vietnamese"
    long.clear()
