import json
import os
from datetime import datetime
from typing import Any, Dict, List, Optional


class EpisodicMemory:
    """
    Lưu episodic memory dưới dạng list of tuples vào file JSON.
    Mỗi episode gồm: task, trajectory, outcome, reflection, timestamp.
    Dùng để agent "nhớ lại" cách xử lý các tình huống tương tự trước đây.
    """

    def __init__(self, log_path: Optional[str] = None):
        self._path = log_path or os.getenv(
            "EPISODIC_LOG_PATH", "./data/episodic_log.json"
        )
        self._episodes: List[Dict[str, Any]] = self._load()

    def _load(self) -> List[Dict[str, Any]]:
        if os.path.exists(self._path):
            with open(self._path, "r", encoding="utf-8") as f:
                return json.load(f)
        return []

    def _save(self) -> None:
        os.makedirs(os.path.dirname(self._path), exist_ok=True)
        with open(self._path, "w", encoding="utf-8") as f:
            json.dump(self._episodes, f, ensure_ascii=False, indent=2)

    def add(
        self,
        task: str,
        trajectory: List[str],
        outcome: str,
        reflection: str,
    ) -> None:
        """
        Ghi một episode mới.
        - task: mô tả nhiệm vụ ban đầu
        - trajectory: danh sách các bước đã thực hiện
        - outcome: kết quả cuối (success / failure / partial)
        - reflection: bài học rút ra
        """
        episode = {
            "id": len(self._episodes) + 1,
            "timestamp": datetime.utcnow().isoformat(),
            "task": task,
            "trajectory": trajectory,
            "outcome": outcome,
            "reflection": reflection,
        }
        self._episodes.append(episode)
        self._save()

    def search(self, keyword: str, top_k: int = 3) -> List[Dict[str, Any]]:
        """Tìm episode liên quan bằng keyword match đơn giản trên task + reflection."""
        keyword_lower = keyword.lower()
        matches = [
            ep
            for ep in self._episodes
            if keyword_lower in ep["task"].lower()
            or keyword_lower in ep["reflection"].lower()
        ]
        # Trả về top_k episode gần nhất (cuối list = mới nhất)
        return matches[-top_k:]

    def get_all(self) -> List[Dict[str, Any]]:
        return list(self._episodes)

    def clear(self) -> None:
        self._episodes = []
        self._save()
