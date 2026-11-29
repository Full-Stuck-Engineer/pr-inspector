"""The review prompt is chosen by the PR_INSPECTOR_PROMPT setting (issue #56).

The default is the current prompt, so an unset setting changes nothing. ``local`` and ``cloud``
send the two tuned prompts from #39, and each text is pinned by its hash.
"""

import hashlib
import json
from unittest.mock import MagicMock, patch

import pytest

from pr_inspector.cli import create_review_use_case
from pr_inspector.domain.entities import FileDiff
from pr_inspector.domain.exceptions import ConfigurationError
from pr_inspector.infrastructure.llm import openai_client
from pr_inspector.infrastructure.llm.openai_client import OpenAICompatibleLLMReviewer
from pr_inspector.infrastructure.llm.review_prompts import CLOUD_REVIEW_PROMPT, LOCAL_REVIEW_PROMPT

REVIEW = {"summary": "Clean.", "risk_level": "LOW", "issues": []}


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:10]


def completion_with(content: str) -> MagicMock:
    choice = MagicMock()
    choice.finish_reason = "stop"
    choice.message.content = content
    result = MagicMock()
    result.choices = [choice]
    result.usage.prompt_tokens = 10
    result.usage.completion_tokens = 5
    return result


def system_prompt_sent(profile: str | None) -> str:
    reviewer = OpenAICompatibleLLMReviewer(api_key="k", model="m", prompt_profile=profile)
    with patch.object(
        reviewer.client.chat.completions,
        "create",
        return_value=completion_with(json.dumps(REVIEW)),
    ) as create:
        reviewer.review([FileDiff(file_path="a.py")])
    return create.call_args.kwargs["messages"][0]["content"]


def test_the_tuned_prompts_are_the_tested_texts():
    assert fingerprint(LOCAL_REVIEW_PROMPT) == "48b7e6ff88"
    assert fingerprint(CLOUD_REVIEW_PROMPT) == "aedbfcc351"


def test_unset_sends_the_current_default_prompt():
    assert fingerprint(system_prompt_sent(None)) == "20b9e0946b"


def test_default_sends_the_current_default_prompt():
    assert fingerprint(system_prompt_sent("default")) == "20b9e0946b"


def test_local_sends_the_local_prompt():
    assert system_prompt_sent("local") == LOCAL_REVIEW_PROMPT


def test_cloud_sends_the_cloud_prompt():
    assert system_prompt_sent("cloud") == CLOUD_REVIEW_PROMPT


def test_the_value_is_case_and_space_insensitive():
    assert OpenAICompatibleLLMReviewer(prompt_profile=" LOCAL ").prompt_profile == "local"


def test_default_follows_a_replaced_default_prompt():
    # The benchmark swaps REVIEW_SYSTEM_PROMPT to test a candidate. The default profile must
    # still send it, so the replacement reaches the request.
    with patch.object(openai_client, "REVIEW_SYSTEM_PROMPT", "CANDIDATE"):
        assert system_prompt_sent(None) == "CANDIDATE"


@pytest.mark.parametrize("value", ["lcoal", "remote", "local,cloud"])
def test_an_unknown_value_is_refused_at_startup(value):
    with pytest.raises(ConfigurationError) as caught:
        OpenAICompatibleLLMReviewer(prompt_profile=value)

    assert "Use one of: default, local, cloud." in str(caught.value)


def test_the_cli_reads_the_setting_from_the_environment(monkeypatch):
    monkeypatch.setenv("PR_INSPECTOR_PROMPT", "cloud")
    with patch("pr_inspector.cli.OpenAICompatibleLLMReviewer") as reviewer_class:
        create_review_use_case()

    assert reviewer_class.call_args.kwargs["prompt_profile"] == "cloud"


def test_the_cli_passes_nothing_when_the_setting_is_unset(monkeypatch):
    monkeypatch.delenv("PR_INSPECTOR_PROMPT", raising=False)
    with patch("pr_inspector.cli.OpenAICompatibleLLMReviewer") as reviewer_class:
        create_review_use_case()

    assert reviewer_class.call_args.kwargs["prompt_profile"] is None
