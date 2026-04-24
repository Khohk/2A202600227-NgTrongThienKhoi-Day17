import json
from typing import Any

import tiktoken

# cl100k_base là encoding của gpt-4o / gpt-4o-mini
_ENCODER = tiktoken.get_encoding("cl100k_base")


def _count_tokens(text: str) -> int:
    """Đếm token chính xác bằng tiktoken thay vì ước lượng len//4."""
    return len(_ENCODER.encode(text))


def _serialize(obj: Any) -> str:
    if isinstance(obj, str):
        return obj
    return json.dumps(obj, ensure_ascii=False)


class ContextManager:
    """
    Quản lý token budget cho prompt.
    Priority eviction theo 4 cấp (cao → thấp):
      1. short-term messages  (giữ lại cuối cùng)
      2. long-term profile
      3. episodic episodes
      4. semantic hits        (bỏ đầu tiên nếu vượt budget)
    """

    def __init__(self, max_tokens: int = 3000):
        self.max_tokens = max_tokens

    def trim(self, state: dict) -> dict:
        """
        Nhận state dict, trả về bản đã trim sao cho tổng token <= max_tokens.
        Xoá theo thứ tự: semantic → episodic → profile → cắt bớt messages.
        """
        trimmed = {
            "messages": list(state.get("messages", [])),
            "user_profile": dict(state.get("user_profile", {})),
            "episodes": list(state.get("episodes", [])),
            "semantic_hits": list(state.get("semantic_hits", [])),
            "memory_budget": self.max_tokens,
        }

        while self._total_tokens(trimmed) > self.max_tokens:
            if trimmed["semantic_hits"]:
                trimmed["semantic_hits"].pop(0)
            elif trimmed["episodes"]:
                trimmed["episodes"].pop(0)
            elif trimmed["user_profile"]:
                # Xoá key đầu tiên trong profile
                first_key = next(iter(trimmed["user_profile"]))
                del trimmed["user_profile"][first_key]
            elif len(trimmed["messages"]) > 2:
                # Giữ lại ít nhất 2 messages gần nhất
                trimmed["messages"].pop(0)
            else:
                break

        return trimmed

    def _total_tokens(self, state: dict) -> int:
        total = 0
        for msg in state.get("messages", []):
            content = msg.content if hasattr(msg, "content") else _serialize(msg)
            total += _count_tokens(content)
        total += _count_tokens(_serialize(state.get("user_profile", {})))
        for ep in state.get("episodes", []):
            total += _count_tokens(_serialize(ep))
        for hit in state.get("semantic_hits", []):
            total += _count_tokens(hit)
        return total

    def budget_report(self, state: dict) -> dict:
        """Trả về breakdown token theo từng loại memory — dùng cho benchmark."""
        msgs_tokens = sum(
            _count_tokens(m.content if hasattr(m, "content") else _serialize(m))
            for m in state.get("messages", [])
        )
        return {
            "short_term_tokens": msgs_tokens,
            "long_term_tokens": _count_tokens(_serialize(state.get("user_profile", {}))),
            "episodic_tokens": sum(_count_tokens(_serialize(e)) for e in state.get("episodes", [])),
            "semantic_tokens": sum(_count_tokens(h) for h in state.get("semantic_hits", [])),
            "total": self._total_tokens(state),
            "budget": self.max_tokens,
        }
