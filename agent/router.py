from typing import List
from memory import ShortTermMemory, LongTermMemory, EpisodicMemory, SemanticMemory


# Từ khoá để phân loại intent của query
_PROFILE_KEYWORDS = ["tên", "tuổi", "dị ứng", "thích", "không thích", "sở thích", "nghề", "name", "prefer", "allergy"]
_EPISODIC_KEYWORDS = ["lần trước", "hôm qua", "đã làm", "kết quả", "bài học", "kinh nghiệm", "last time", "before", "lesson"]
_SEMANTIC_KEYWORDS = ["là gì", "định nghĩa", "giải thích", "how", "what is", "explain", "cách", "tại sao", "why"]


class MemoryRouter:
    """
    Nhận query text → quyết định retrieve từ memory backend nào.
    Trả về dict chứa kết quả từ các backends liên quan.
    """

    def __init__(
        self,
        short_term: ShortTermMemory,
        long_term: LongTermMemory,
        episodic: EpisodicMemory,
        semantic: SemanticMemory,
    ):
        self.short_term = short_term
        self.long_term = long_term
        self.episodic = episodic
        self.semantic = semantic

    def route(self, query: str) -> dict:
        """
        Phân tích query và gom memory từ các backends phù hợp.
        Luôn lấy short-term. Các loại khác tuỳ theo keyword match.
        """
        q = query.lower()

        result = {
            "messages": self.short_term.get_history(),
            "user_profile": {},
            "episodes": [],
            "semantic_hits": [],
        }

        # Long-term: nếu query liên quan profile
        if any(kw in q for kw in _PROFILE_KEYWORDS) or self._is_profile_intent(q):
            result["user_profile"] = self.long_term.get_all()

        # Episodic: nếu query hỏi về kinh nghiệm trước đây
        if any(kw in q for kw in _EPISODIC_KEYWORDS):
            result["episodes"] = self.episodic.search(query, top_k=3)

        # Semantic: nếu query hỏi kiến thức / factual
        if any(kw in q for kw in _SEMANTIC_KEYWORDS):
            result["semantic_hits"] = self.semantic.search(query, top_k=3)

        return result

    def _is_profile_intent(self, q: str) -> bool:
        """Fallback: luôn load profile nếu short-term còn ít (<3 messages)."""
        return len(self.short_term) < 3
