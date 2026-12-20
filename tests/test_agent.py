"""Run the real agents against scripted models: instructions, tools, validators and schemas."""

import json

import pytest
from pydantic_ai import ModelRetry
from pydantic_ai.messages import ModelResponse, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from app.ai import agent as agent_mod
from app.ai import classifier as classifier_mod
from app.ai.agent import check_reply
from app.ai.context import CompanyContext
from app.ai.knowledge import FileKnowledgeBase, file_company
from app.ai.schemas import AgentReply, Classification
from app.domain import Company

GOOD = {
    "action": "reply",
    "reply": "Hi Sam, the Tide 11'2\" suits you. Warm regards, the Harbor & Pine team",
    "reasoning": "sizing",
    "enough_information": True,
    "promises_an_action": False,
}

HARBOR = CompanyContext(file_company(), FileKnowledgeBase())
KITES = CompanyContext(
    Company(id=2, slug="acme", name="Acme Kites", business="a kite shop",
            tone="Cheerful, sign off as Team Acme", escalation_rules="Always escalate custom orders",
            sections={"kites": "kite sizes and care"}),
    FileKnowledgeBase(),
)


def scripted(final: dict):
    """Model that calls list_sections, get_section, then returns `final`."""
    seen: list[str] = []

    def fn(messages, info: AgentInfo) -> ModelResponse:
        step = len([m for m in messages if m.kind == "request"])
        out_tool = info.output_tools[0].name
        if step == 1:
            seen.append(info.instructions or "")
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


def cls(section="paddle-boards"):
    return Classification(section=section, language="en", needs_human=False, reason="r",
                          acknowledgement="ack")


def test_agent_reads_kb_and_recovers_from_unknown_section():
    model, seen = scripted(GOOD)
    with agent_mod.get_agent().override(model=model):
        out = agent_mod.draft("Which board for 95 kg?", cls(), HARBOR)
    assert out.action == "reply"
    assert "Harbor & Pine" in seen[0] and "Warm regards, the Harbor & Pine team" in seen[0]
    assert "Unknown section" in seen[1]
    assert "Valve check for slow leaks" in seen[2]


def test_agent_instructions_come_from_the_company():
    model, seen = scripted(GOOD)
    with agent_mod.get_agent().override(model=model):
        agent_mod.draft("Which kite?", cls("kites"), KITES)
    assert "Acme Kites, a kite shop" in seen[0]
    assert "Team Acme" in seen[0] and "custom orders" in seen[0]
    assert "paddle" not in seen[0].lower()


def scripted_classifier(sections: list[str]):
    """Classifier model answering with each section in turn (retries move to the next)."""
    seen: list[str] = []

    def fn(messages, info: AgentInfo) -> ModelResponse:
        seen.append(info.instructions or "")
        section = sections[min(len(seen), len(sections)) - 1]
        out = {"section": section, "language": "en", "needs_human": False, "reason": "r",
               "acknowledgement": "ack"}
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, json.dumps(out))])

    return FunctionModel(fn), seen


def test_classifier_lists_the_company_topics():
    model, seen = scripted_classifier(["kites"])
    with classifier_mod.get_classifier().override(model=model):
        out = classifier_mod.classify("Which kite?", KITES)
    assert out.section == "kites"
    assert "Acme Kites" in seen[0] and "- kites: kite sizes and care" in seen[0]
    assert "- other:" in seen[0] and "custom orders" in seen[0]
    assert "shelving" not in seen[0]


def test_classifier_retries_a_topic_the_company_does_not_have():
    model, seen = scripted_classifier(["shelving", "kites"])
    with classifier_mod.get_classifier().override(model=model):
        assert classifier_mod.classify("Which kite?", KITES).section == "kites"
    assert len(seen) == 2


def test_check_reply_rejects_ai_mentions_and_empty_replies():
    with pytest.raises(ModelRetry):
        check_reply(AgentReply(**{**GOOD, "reply": "As an AI I think..."}))
    with pytest.raises(ModelRetry):
        check_reply(AgentReply(**{**GOOD, "reply": "Per our knowledge base..."}))
    with pytest.raises(ModelRetry):
        check_reply(AgentReply(**{**GOOD, "reply": "  "}))
    assert check_reply(AgentReply(**{**GOOD, "reply": "", "action": "escalate"}))
    assert check_reply(AgentReply(**GOOD))


def test_file_knowledge_base_and_profile():
    kb = FileKnowledgeBase()
    assert kb.list_sections() == ["paddle-boards", "returns-and-warranty", "shelving", "shipping"]
    assert sorted(file_company().sections) == kb.list_sections()  # every topic has a file
    titles = [t for t, _ in kb.get_section("shelving")]
    assert titles == ["Models", "Panels", "Hardware kits", "Assembly tips", "Problems and what happens next"]
    assert kb.get_section("../etc/passwd") == []
