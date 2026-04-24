from collections import deque
from typing import List
from langchain.schema import BaseMessage, HumanMessage, AIMessage


class ShortTermMemory:
    """
    Lưu lịch sử hội thoại gần nhất trong RAM (deque).
    Tương đương ConversationBufferMemory nhưng tự quản lý giới hạn.
    Mỗi session mới thì reset, không persist sang session khác.
    """

    def __init__(self, max_messages: int = 20):
        # deque tự động bỏ tin nhắn cũ khi vượt max_messages
        self._buffer: deque = deque(maxlen=max_messages)

    def add(self, role: str, content: str) -> None:
        """Thêm một tin nhắn vào buffer. role = 'human' hoặc 'ai'."""
        if role == "human":
            self._buffer.append(HumanMessage(content=content))
        else:
            self._buffer.append(AIMessage(content=content))

    def get_history(self) -> List[BaseMessage]:
        """Trả về toàn bộ lịch sử hội thoại hiện tại."""
        return list(self._buffer)

    def clear(self) -> None:
        self._buffer.clear()

    def __len__(self) -> int:
        return len(self._buffer)
