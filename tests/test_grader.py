"""
tests/test_grader.py
--------------------
Unit tests for grader.py — mocks Ollama so no real LLM needed.
Run with: pytest tests/
"""

import json
import sys
import os
import pytest
from unittest.mock import patch, MagicMock

# Make sure the parent package is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import grader


# ── Fixtures ───────────────────────────────────────────────────────────────────

GOOD_RESPONSE = {
    "score": 9,
    "grade": "A",
    "criteria": {
        "clarity":      9,
        "specificity":  9,
        "conventional": 10,
        "scope":        9,
        "length":       8,
    },
    "issues": [],
    "suggestion": "feat(auth): add JWT refresh token rotation",
    "explanation": "Clear, specific, and follows conventional commits perfectly.",
}

BAD_RESPONSE = {
    "score": 3,
    "grade": "D",
    "criteria": {
        "clarity":      3,
        "specificity":  2,
        "conventional": 3,
        "scope":        2,
        "length":       5,
    },
    "issues": ["Too vague", "No scope", "Doesn't follow conventional commits"],
    "suggestion": "fix(auth): resolve null pointer on missing JWT token",
    "explanation": "The original gives no context about what was fixed or where.",
}

SAMPLE_DIFF = """
diff --git a/src/auth.py b/src/auth.py
index abc1234..def5678 100644
--- a/src/auth.py
+++ b/src/auth.py
@@ -10,6 +10,10 @@ def verify_token(token):
     if token is None:
-        return False
+        raise ValueError("Token cannot be None")
+    if not token.strip():
+        raise ValueError("Token cannot be empty")
     return jwt.decode(token, SECRET_KEY)
"""


def _mock_ollama(response_dict: dict):
    """Returns a mock requests.post that returns the given dict as Ollama response."""
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {"response": json.dumps(response_dict)}
    return mock_resp


# ── Tests ──────────────────────────────────────────────────────────────────────

class TestGrade:

    def test_good_commit_returns_high_score(self):
        with patch("grader.requests.post", return_value=_mock_ollama(GOOD_RESPONSE)):
            result = grader.grade(SAMPLE_DIFF, "feat(auth): add JWT refresh token rotation")

        assert result["score"] == 9
        assert result["grade"] == "A"
        assert result["issues"] == []

    def test_bad_commit_returns_low_score(self):
        with patch("grader.requests.post", return_value=_mock_ollama(BAD_RESPONSE)):
            result = grader.grade(SAMPLE_DIFF, "fix bug")

        assert result["score"] == 3
        assert result["grade"] == "D"
        assert len(result["issues"]) > 0

    def test_result_contains_required_fields(self):
        with patch("grader.requests.post", return_value=_mock_ollama(GOOD_RESPONSE)):
            result = grader.grade(SAMPLE_DIFF, "feat(auth): add JWT refresh")

        for field in ["score", "grade", "criteria", "issues", "suggestion", "explanation"]:
            assert field in result, f"Missing field: {field}"

    def test_criteria_breakdown_present(self):
        with patch("grader.requests.post", return_value=_mock_ollama(GOOD_RESPONSE)):
            result = grader.grade(SAMPLE_DIFF, "feat(auth): add JWT refresh")

        criteria = result["criteria"]
        for key in ["clarity", "specificity", "conventional", "scope", "length"]:
            assert key in criteria

    def test_connection_error_raises_runtime_error(self):
        import requests as req
        with patch("grader.requests.post", side_effect=req.exceptions.ConnectionError):
            with pytest.raises(RuntimeError, match="Cannot connect to Ollama"):
                grader.grade(SAMPLE_DIFF, "fix bug")

    def test_timeout_raises_runtime_error(self):
        import requests as req
        with patch("grader.requests.post", side_effect=req.exceptions.Timeout):
            with pytest.raises(RuntimeError, match="timed out"):
                grader.grade(SAMPLE_DIFF, "fix bug")

    def test_non_json_response_raises_runtime_error(self):
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {"response": "This is not JSON at all."}

        with patch("grader.requests.post", return_value=mock_resp):
            with pytest.raises(RuntimeError, match="non-JSON"):
                grader.grade(SAMPLE_DIFF, "fix bug")

    def test_markdown_fences_stripped(self):
        """Model sometimes wraps JSON in ```json ... ``` — should still parse."""
        fenced = "```json\n" + json.dumps(GOOD_RESPONSE) + "\n```"
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {"response": fenced}

        with patch("grader.requests.post", return_value=mock_resp):
            result = grader.grade(SAMPLE_DIFF, "feat(auth): add JWT refresh")

        assert result["score"] == 9

    def test_large_diff_is_truncated(self):
        """Diffs over 4000 chars should be truncated before sending."""
        big_diff = "+" + "a" * 5000

        captured = {}
        def capture_call(url, json=None, timeout=None):
            captured["prompt"] = json.get("prompt", "")
            return _mock_ollama(GOOD_RESPONSE)

        with patch("grader.requests.post", side_effect=capture_call):
            grader.grade(big_diff, "feat: something")

        assert "truncated" in captured["prompt"]
        assert len(captured["prompt"]) < 6000

    def test_invalid_score_raises_runtime_error(self):
        bad = {**GOOD_RESPONSE, "score": 99}
        with patch("grader.requests.post", return_value=_mock_ollama(bad)):
            with pytest.raises(RuntimeError, match="Invalid score"):
                grader.grade(SAMPLE_DIFF, "fix bug")


class TestPromptBuilding:

    def test_prompt_contains_diff_and_message(self):
        prompt = grader._build_prompt("my diff", "my message")
        assert "my diff" in prompt
        assert "my message" in prompt

    def test_long_diff_truncated_in_prompt(self):
        long_diff = "x" * 5000
        prompt = grader._build_prompt(long_diff, "fix")
        assert "truncated" in prompt
        assert len(prompt) < 6000
