import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from memory.short_term import ShortTermMemory
from memory.episodic import EpisodicMemory
from memory.semantic import SemanticMemory


# ── Short-term ────────────────────────────────────────────────────────────────

def test_short_term_auto_evicts_oldest():
    """Khi vượt max_messages, tin nhắn cũ nhất bị bỏ tự động."""
    mem = ShortTermMemory(max_messages=3)
    mem.add("human", "tin 1")
    mem.add("human", "tin 2")
    mem.add("human", "tin 3")
    mem.add("human", "tin 4")  # tin 1 bị đẩy ra

    history = mem.get_history()
    assert len(history) == 3
    assert history[0].content == "tin 2"


def test_short_term_alternating_roles():
    """Lịch sử phải giữ đúng thứ tự human → ai → human."""
    mem = ShortTermMemory()
    mem.add("human", "xin chào")
    mem.add("ai", "chào bạn")
    mem.add("human", "bạn khoẻ không")

    history = mem.get_history()
    assert history[0].type == "human"
    assert history[1].type == "ai"
    assert history[2].type == "human"


def test_short_term_clear_then_reuse():
    """Sau khi clear, buffer phải hoạt động bình thường như mới."""
    mem = ShortTermMemory()
    mem.add("human", "trước khi clear")
    mem.clear()
    assert len(mem) == 0
    mem.add("human", "sau khi clear")
    assert len(mem) == 1


# ── Episodic ──────────────────────────────────────────────────────────────────

def test_episodic_triple_conflict_search(tmp_path):
    """Search trả về episode MỚI NHẤT khi có nhiều episode cùng keyword."""
    log = str(tmp_path / "ep.json")
    mem = EpisodicMemory(log_path=log)

    mem.add("debug redis", ["step1"], "failed", "connection refused")
    mem.add("debug redis", ["step2"], "failed", "wrong port")
    mem.add("debug redis", ["step3"], "success", "dùng service name thay localhost")

    results = mem.search("redis", top_k=1)
    assert results[0]["outcome"] == "success"
    assert "service name" in results[0]["reflection"]


def test_episodic_emoji_in_task(tmp_path):
    """Task chứa emoji không được làm crash JSON serialization."""
    log = str(tmp_path / "ep.json")
    mem = EpisodicMemory(log_path=log)
    mem.add("fix bug 🐛", ["check logs 📋"], "success ✅", "đọc log kỹ hơn 🔍")

    results = mem.search("bug", top_k=1)
    assert len(results) == 1
    assert "🐛" in results[0]["task"]


def test_episodic_persist_across_instances(tmp_path):
    """Episode ghi bởi instance A phải đọc được bởi instance B."""
    log = str(tmp_path / "shared.json")
    writer = EpisodicMemory(log_path=log)
    writer.add("deploy app", ["push to prod"], "success", "dùng gunicorn")

    reader = EpisodicMemory(log_path=log)
    assert len(reader.get_all()) == 1
    assert reader.get_all()[0]["task"] == "deploy app"


def test_episodic_search_returns_empty_on_no_match(tmp_path):
    """Search keyword không tồn tại phải trả về list rỗng, không exception."""
    log = str(tmp_path / "ep.json")
    mem = EpisodicMemory(log_path=log)
    mem.add("fix python bug", [], "done", "use breakpoint()")

    results = mem.search("kubernetes microservice terraform", top_k=3)
    assert results == []


# ── Semantic ──────────────────────────────────────────────────────────────────

def test_semantic_search_empty_collection():
    """Search trên collection rỗng không được raise exception."""
    mem = SemanticMemory(collection_name="test_empty_col")
    mem.clear()
    results = mem.search("bất kỳ câu hỏi nào")
    assert results == []


def test_semantic_search_returns_most_relevant():
    """Câu hỏi về Redis phải trả về chunk Redis, không phải chunk Python."""
    mem = SemanticMemory(collection_name="test_relevance")
    mem.clear()
    mem.add("Python là ngôn ngữ lập trình đa năng.", doc_id="py")
    mem.add("Redis là in-memory database dùng cho caching.", doc_id="redis")
    mem.add("Docker giúp đóng gói ứng dụng vào container.", doc_id="docker")

    results = mem.search("database cache lưu trữ tạm thời", top_k=1)
    assert len(results) == 1
    assert "redis" in results[0].lower() or "cache" in results[0].lower()


def test_semantic_dedup_same_id():
    """Add cùng doc_id hai lần không được tạo duplicate."""
    mem = SemanticMemory(collection_name="test_dedup")
    mem.clear()
    mem.add("nội dung gốc", doc_id="same_id")

    try:
        mem.add("nội dung mới", doc_id="same_id")
    except Exception:
        pass  # Chroma raise lỗi nếu trùng ID — đây là behaviour đúng

    assert mem.count() == 1
