from typing import List


def _count_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def response_relevance(response: str, expected_keywords: List[str]) -> float:
    """
    Đo mức độ liên quan: tỉ lệ expected_keywords xuất hiện trong response.
    Trả về 0.0 - 1.0.
    """
    if not expected_keywords:
        return 1.0
    r = response.lower()
    hits = sum(1 for kw in expected_keywords if kw.lower() in r)
    return round(hits / len(expected_keywords), 2)


def context_utilization(response: str, context_snippets: List[str]) -> float:
    """
    Đo tỉ lệ context (memory) thực sự được dùng trong response.
    """
    if not context_snippets:
        return 0.0
    r = response.lower()
    used = sum(
        1 for snippet in context_snippets
        if any(word in r for word in snippet.lower().split() if len(word) > 3)
    )
    return round(used / len(context_snippets), 2)


def token_efficiency(response: str, context_tokens: int) -> float:
    """
    Đo hiệu quả token: response tokens / context tokens.
    Tỉ lệ cao hơn = dùng ít context mà vẫn trả lời tốt.
    """
    response_tokens = _count_tokens(response)
    if context_tokens == 0:
        return 1.0
    return round(response_tokens / context_tokens, 2)


def compute_metrics(
    response: str,
    expected_keywords: List[str],
    context_snippets: List[str],
    context_tokens: int,
) -> dict:
    return {
        "response_relevance": response_relevance(response, expected_keywords),
        "context_utilization": context_utilization(response, context_snippets),
        "token_efficiency": token_efficiency(response, context_tokens),
    }
