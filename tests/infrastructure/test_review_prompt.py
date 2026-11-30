"""The review prompt is the one tuned for cloud models in prompt-tuning issue #39 (v25b).

Its results hold for this exact text only, so a test pins it by the hash the benchmark records.
"""

import hashlib
import json
from unittest.mock import MagicMock, patch

from pr_inspector.domain.entities import FileDiff
from pr_inspector.infrastructure.llm import openai_client
from pr_inspector.infrastructure.llm.openai_client import (
    REVIEW_SYSTEM_PROMPT,
    OpenAICompatibleLLMReviewer,
)

REVIEW = {"summary": "Clean.", "risk_level": "LOW", "issues": []}


def fingerprint(text: str) -> str:
    """The first 10 hex characters of the SHA-256, as benchmark run files store a prompt."""
    return hashlib.sha256(text.encode()).hexdigest()[:10]


def system_prompt_sent() -> str:
    choice = MagicMock()
    choice.finish_reason = "stop"
    choice.message.content = json.dumps(REVIEW)
    completion = MagicMock()
    completion.choices = [choice]
    completion.usage.prompt_tokens = 10
    completion.usage.completion_tokens = 5

    reviewer = OpenAICompatibleLLMReviewer(api_key="k", model="m")
    with patch.object(
        reviewer.client.chat.completions, "create", return_value=completion
    ) as create:
        reviewer.review([FileDiff(file_path="a.py")])
    return create.call_args.kwargs["messages"][0]["content"]


def test_the_prompt_is_the_tuned_cloud_text():
    assert fingerprint(REVIEW_SYSTEM_PROMPT) == "aedbfcc351"


def test_the_review_sends_the_prompt():
    assert system_prompt_sent() == REVIEW_SYSTEM_PROMPT


def test_a_replaced_prompt_reaches_the_request():
    # The benchmark swaps the prompt this way to run a candidate, so it must be read per review.
    with patch.object(openai_client, "REVIEW_SYSTEM_PROMPT", "Candidate prompt."):
        assert system_prompt_sent() == "Candidate prompt."
