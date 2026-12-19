"""Run the golden emails through `decide` and check section and action.

Uses the real models (needs ANTHROPIC_API_KEY) but no Gmail. Reads the
Markdown knowledge base by default; pass --db to read Supabase instead.

    uv run python -m evals.run_evals
    AGENT_MODEL=anthropic:claude-haiku-5-5 uv run python -m evals.run_evals
"""

import sys
from dataclasses import dataclass

from pydantic_evals import Case, Dataset
from pydantic_evals.evaluators import Evaluator, EvaluatorContext

from app.ai.decide import decide
from app.ai.knowledge import DbKnowledgeBase, FileKnowledgeBase
from app.ai.schemas import Decision
from evals.golden_emails import GOLDEN_EMAILS


@dataclass
class SectionMatches(Evaluator[str, Decision, dict]):
    def evaluate(self, ctx: EvaluatorContext[str, Decision, dict]) -> bool:
        return ctx.output.section == ctx.expected_output["section"]


@dataclass
class ActionMatches(Evaluator[str, Decision, dict]):
    def evaluate(self, ctx: EvaluatorContext[str, Decision, dict]) -> bool:
        return ctx.output.action == ctx.expected_output["action"]


def main() -> None:
    kb = DbKnowledgeBase() if "--db" in sys.argv else FileKnowledgeBase()
    dataset = Dataset(
        name="golden-emails",
        cases=[
            Case(name=g["name"], inputs=g["email"],
                 expected_output={"section": g["section"], "action": g["action"]})
            for g in GOLDEN_EMAILS
        ],
        evaluators=[SectionMatches(), ActionMatches()],
    )

    async def task(email: str) -> Decision:
        import asyncio

        return await asyncio.to_thread(decide, email, kb=kb)

    report = dataset.evaluate_sync(task, max_concurrency=4)
    report.print(include_input=False, include_output=True)
    for case in report.cases:
        failed = [k for k, v in case.assertions.items() if not v.value]
        if failed:
            print(f"FAIL {case.name}: {', '.join(failed)} -> {case.output.reason}")


if __name__ == "__main__":
    main()
