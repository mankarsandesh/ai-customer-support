"""Try `decide` on one email without Gmail or sending anything.

    uv run python -m playground.try_pipeline "Which board for 95 kg?"
"""

import sys

from app.ai.decide import decide
from app.ai.knowledge import FileKnowledgeBase
from evals.golden_emails import email

text = " ".join(sys.argv[1:]) or "Hi, which paddle board should I buy if I weigh 95 kg?"
print(decide(email("Question", text), kb=FileKnowledgeBase()).model_dump_json(indent=2))
