"""
tests/test_history.py
---------------------
Tests for history.py — uses a temp file so nothing touches the real history.
"""

import json
import os
import sys
import tempfile
import pytest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import history


SAMPLE_RESULT = {
    "score": 8,
    "grade": "B",
    "suggestion": "feat(auth): add token rotation",
    "issues": ["missing scope"],
}


@pytest.fixture(autouse=True)
def temp_history(tmp_path, monkeypatch):
    """Redirect HISTORY_FILE to a temp file for every test."""
    temp_file = str(tmp_path / "test_history.json")
    monkeypatch.setattr(history, "HISTORY_FILE", temp_file)  # type: ignore
    # also patch in config module reference
    import config
    monkeypatch.setattr(config, "HISTORY_FILE", temp_file)
    yield temp_file


class TestHistory:

    def test_save_creates_file(self, temp_history):
        history.save("fix bug", SAMPLE_RESULT)
        assert os.path.exists(temp_history)

    def test_save_and_load_round_trip(self, temp_history):
        history.save("fix(auth): resolve null token", SAMPLE_RESULT)
        loaded = history.load()

        assert len(loaded) == 1
        assert loaded[0]["commit_message"] == "fix(auth): resolve null token"
        assert loaded[0]["score"] == 8
        assert loaded[0]["grade"] == "B"

    def test_multiple_saves_accumulate(self, temp_history):
        history.save("commit one", SAMPLE_RESULT)
        history.save("commit two", SAMPLE_RESULT)
        history.save("commit three", SAMPLE_RESULT)

        loaded = history.load()
        assert len(loaded) == 3

    def test_load_returns_empty_list_when_no_file(self, temp_history):
        result = history.load()
        assert result == []

    def test_clear_removes_file(self, temp_history):
        history.save("some commit", SAMPLE_RESULT)
        history.clear_history()
        assert not os.path.exists(temp_history)

    def test_history_respects_max_limit(self, temp_history, monkeypatch):
        monkeypatch.setattr(history, "MAX_HISTORY", 3)  # type: ignore
        import config
        monkeypatch.setattr(config, "MAX_HISTORY", 3)

        for i in range(10):
            history.save(f"commit {i}", SAMPLE_RESULT)

        loaded = history.load()
        assert len(loaded) == 3
        # should keep the most recent ones
        assert loaded[-1]["commit_message"] == "commit 9"

    def test_entry_has_timestamp(self, temp_history):
        history.save("fix: something", SAMPLE_RESULT)
        loaded = history.load()
        assert "timestamp" in loaded[0]
        assert "T" in loaded[0]["timestamp"]   # ISO format check

    def test_load_handles_corrupt_file_gracefully(self, temp_history):
        with open(temp_history, "w") as f:
            f.write("this is not valid json {{{{")

        result = history.load()
        assert result == []
