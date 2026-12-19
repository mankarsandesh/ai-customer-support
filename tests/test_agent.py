"""Run the real agents against scripted models: tools, validator and schemas."""

import json

import pytest
from pydantic_ai import ModelRetry
from pydantic_ai.messages import ModelResponse, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from app.ai import agent as agent_mod
from app.ai.agent import check_reply
from app.ai.knowledge import FileKnowledgeBase
from app.ai.schemas import AgentReply, Classification

GOOD = {
    "action": "reply",
    "reply": "Hi Sam, the Tide 11'2\" suits you. Warm regards, the Harbor & Pine team",
    "reasoning": "sizing",
    "enough_information": True,
    "promises_an_action": False,
}


def scripted(final: dict):
    """Model that calls list_sections, get_section, then returns `final`."""
    seen: list[str] = []

    def fn(messages, info: AgentInfo) -> ModelResponse:
        step = len([m for m in messages if m.kind == "request"])
        out_tool = info.output_tools[0].name
        if step == 1:
            return ModelResponse(parts=[ToolCallPart("list_sections", {})])
        if step == 2:
            return ModelResponse(parts=[ToolCallPart("get_section", {"section": "nope"})])
        if step == 3:
            seen.append(str(messages[-1].parts[0].content))
            return ModelResponse(
                parts=[ToolCallPart("get_section", {"section": "paddle-boards"})]
            )
        seen.append(str(messages[-1].parts[0].content))
        return ModelResponse(parts=[ToolCallPart(out_tool, json.dumps(final))])

    return FunctionModel(fn), seen


def test_agent_reads_kb_and_recovers_from_unknown_section():
    model, seen = scripted(GOOD)
    c = Classification(section="paddle-boards", language="en", needs_human=False,
                       reason="r", acknowledgement="ack")
    with agent_mod.get_agent().override(model=model):
        out = agent_mod.draft("Which board for 95 kg?", c, FileKnowledgeBase())
    assert out.action == "reply"
    assert "Unknown section" in seen[0]
    assert "Valve check for slow leaks" in seen[1]


def test_check_reply_rejects_ai_mentions_and_empty_replies():
    with pytest.raises(ModelRetry):
        check_reply(AgentReply(**{**GOOD, "reply": "As an AI I think..."}))
    with pytest.raises(ModelRetry):
        check_reply(AgentReply(**{**GOOD, "reply": "Per our knowledge base..."}))
    with pytest.raises(ModelRetry):
        check_reply(AgentReply(**{**GOOD, "reply": "  "}))
    assert check_reply(AgentReply(**{**GOOD, "reply": "", "action": "escalate"}))
    assert check_reply(AgentReply(**GOOD))


def test_file_knowledge_base():
    kb = FileKnowledgeBase()
    assert kb.list_sections() == [
        "brand-and-tone", "escalation-rules", "paddle-boards",
        "returns-and-warranty", "shelving", "shipping",
    ]
    titles = [t for t, _ in kb.get_section("shelving")]
    assert titles == ["Models", "Panels", "Hardware kits", "Assembly tips"]
    assert kb.get_section("../etc/passwd") == []
