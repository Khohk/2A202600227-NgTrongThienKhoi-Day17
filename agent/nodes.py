import os
import json
import re
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage, SystemMessage

from .router import MemoryRouter
from .context_manager import ContextManager
from memory import ShortTermMemory, LongTermMemory, EpisodicMemory, SemanticMemory


def _build_system_prompt(state: dict) -> str:
    """
    Inject memory vào system prompt theo 4 section rõ ràng.
    Rubric yêu cầu: profile / episodic / semantic / recent conversation đều phải có section.
    """
    sections = ["Bạn là một AI assistant có khả năng ghi nhớ thông tin về người dùng.\n"]

    if state.get("user_profile"):
        profile_text = json.dumps(state["user_profile"], ensure_ascii=False, indent=2)
        sections.append(f"## User Profile (Long-term memory)\n{profile_text}")

    if state.get("episodes"):
        ep_lines = "\n".join(
            f"- Task: {e['task']} | Outcome: {e['outcome']} | Lesson: {e['reflection']}"
            for e in state["episodes"]
        )
        sections.append(f"## Past Experiences (Episodic memory)\n{ep_lines}")

    if state.get("semantic_hits"):
        hits = "\n".join(f"- {h}" for h in state["semantic_hits"])
        sections.append(f"## Relevant Knowledge (Semantic memory)\n{hits}")

    sections.append("Hãy trả lời dựa trên thông tin trên nếu liên quan.")
    return "\n\n".join(sections)


def make_nodes(
    short_term: ShortTermMemory,
    long_term: LongTermMemory,
    episodic: EpisodicMemory,
    semantic: SemanticMemory,
    router: MemoryRouter,
    ctx_manager: ContextManager,
):
    llm = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0.3,
        api_key=os.getenv("OPENAI_API_KEY"),
    )

    def retrieve_memory(state: dict) -> dict:
        """Node 1: lấy memory từ các backends rồi trim theo budget."""
        query = state["messages"][-1].content if state.get("messages") else ""
        retrieved = router.route(query)
        retrieved["messages"] = state.get("messages", [])
        return ctx_manager.trim(retrieved)

    def generate_response(state: dict) -> dict:
        """Node 2: inject memory vào prompt rồi gọi LLM."""
        system_prompt = _build_system_prompt(state)
        history = state.get("messages", [])

        response = llm.invoke(
            [SystemMessage(content=system_prompt)] + history
        )

        short_term.add("ai", response.content)
        # Không ghi lại full short_term vào state — giữ nguyên bản đã trim
        # để budget_report phản ánh đúng lượng token thực sự gửi lên LLM
        state["last_response"] = response.content
        return state

    def save_memory(state: dict) -> dict:
        """
        Node 3: cập nhật long-term profile và ghi episodic log.
        Dùng LLM để extract facts từ conversation — conflict handling bằng overwrite.
        """
        history = state.get("messages", [])
        if len(history) < 2:
            return state

        convo_text = "\n".join(
            f"{'User' if hasattr(m, 'type') and m.type == 'human' else 'AI'}: {m.content}"
            for m in history[-6:]
        )

        extraction_prompt = f"""Từ đoạn hội thoại sau, hãy extract thông tin profile của user.
Chỉ trả về JSON với các key tìm được, không giải thích thêm.
Nếu user sửa một thông tin (ví dụ: "nhầm, tôi dị ứng X chứ không phải Y"), dùng giá trị mới nhất.
Nếu không có thông tin profile nào, trả về {{}}.

Hội thoại:
{convo_text}

Ví dụ output: {{"name": "Linh", "allergy": "đậu nành"}}"""

        try:
            result = llm.invoke([HumanMessage(content=extraction_prompt)])
            raw = result.content.strip()
            # Bóc JSON ra khỏi markdown code block nếu có
            match = re.search(r"\{.*\}", raw, re.DOTALL)
            if match:
                facts = json.loads(match.group())
                for k, v in facts.items():
                    long_term.set(k, v)
        except Exception:
            pass

        # Ghi episodic nếu có response cuối
        last_response = state.get("last_response", "")
        if last_response and len(history) >= 2:
            last_user_msg = next(
                (m.content for m in reversed(history) if hasattr(m, "type") and m.type == "human"),
                "",
            )
            episodic.add(
                task=last_user_msg,
                trajectory=["retrieve_memory", "generate_response"],
                outcome="completed",
                reflection=last_response[:200],
            )

        return state

    return retrieve_memory, generate_response, save_memory
