import json
import os
from typing import Any, Dict, Optional

import redis


class LongTermMemory:
    """
    Lưu user preferences vào Redis dưới dạng hash.
    Nếu Redis không chạy, tự động fallback sang in-memory dict
    để benchmark và chat vẫn hoạt động bình thường.
    Bonus điểm nếu Redis thật chạy được.
    """

    def __init__(self, user_id: str = "default"):
        self.user_id = user_id
        self._key = f"user:{user_id}:preferences"
        self._fallback: Dict[str, Any] = {}

        self._redis = redis.Redis(
            host=os.getenv("REDIS_HOST", "localhost"),
            port=int(os.getenv("REDIS_PORT", 6379)),
            db=int(os.getenv("REDIS_DB", 0)),
            decode_responses=True,
        )
        self._use_redis = self.is_available()
        if not self._use_redis:
            print("[LongTermMemory] Redis unavailable — using in-memory fallback.")

    def set(self, key: str, value: Any) -> None:
        if self._use_redis:
            try:
                self._redis.hset(self._key, key, json.dumps(value))
                return
            except redis.RedisError:
                self._use_redis = False
        self._fallback[key] = value

    def get(self, key: str) -> Optional[Any]:
        if self._use_redis:
            try:
                raw = self._redis.hget(self._key, key)
                return json.loads(raw) if raw is not None else None
            except redis.RedisError:
                self._use_redis = False
        return self._fallback.get(key)

    def get_all(self) -> Dict[str, Any]:
        if self._use_redis:
            try:
                raw = self._redis.hgetall(self._key)
                return {k: json.loads(v) for k, v in raw.items()}
            except redis.RedisError:
                self._use_redis = False
        return dict(self._fallback)

    def delete(self, key: str) -> None:
        if self._use_redis:
            try:
                self._redis.hdel(self._key, key)
                return
            except redis.RedisError:
                self._use_redis = False
        self._fallback.pop(key, None)

    def clear(self) -> None:
        if self._use_redis:
            try:
                self._redis.delete(self._key)
            except redis.RedisError:
                self._use_redis = False
        self._fallback.clear()

    def is_available(self) -> bool:
        try:
            self._redis.ping()
            return True
        except (redis.ConnectionError, redis.TimeoutError):
            return False

    @property
    def backend(self) -> str:
        return "redis" if self._use_redis else "in-memory"
