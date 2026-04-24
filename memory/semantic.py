import os
from typing import List, Optional

import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction


class SemanticMemory:
    """
    Lưu knowledge dưới dạng vector embeddings trong Chroma.
    Dùng sentence-transformers để embed text, không cần OpenAI API.
    Tìm kiếm bằng cosine similarity — phù hợp với factual recall.
    """

    def __init__(self, collection_name: str = "agent_knowledge"):
        persist_dir = os.getenv("CHROMA_PERSIST_DIR", "./data/chroma_db")
        self._client = chromadb.PersistentClient(path=persist_dir)
        self._embed_fn = SentenceTransformerEmbeddingFunction(
            model_name="all-MiniLM-L6-v2"
        )
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            embedding_function=self._embed_fn,
        )

    def add(self, text: str, doc_id: Optional[str] = None, metadata: Optional[dict] = None) -> None:
        """Lưu một đoạn text vào vector store."""
        count = self._collection.count()
        _id = doc_id or f"doc_{count + 1}"
        # Chroma không chấp nhận metadata rỗng — chỉ truyền khi có giá trị
        add_kwargs = {"documents": [text], "ids": [_id]}
        if metadata:
            add_kwargs["metadatas"] = [metadata]
        self._collection.add(**add_kwargs)

    def search(self, query: str, top_k: int = 3) -> List[str]:
        """Tìm top_k đoạn text tương tự nhất với query."""
        if self._collection.count() == 0:
            return []
        results = self._collection.query(
            query_texts=[query],
            n_results=min(top_k, self._collection.count()),
        )
        return results["documents"][0] if results["documents"] else []

    def count(self) -> int:
        return self._collection.count()

    def clear(self) -> None:
        self._client.delete_collection(self._collection.name)
        self._collection = self._client.get_or_create_collection(
            name=self._collection.name,
            embedding_function=self._embed_fn,
        )
