import sqlite3

import pytest

from agent_replay_lab.events import EventType
from agent_replay_lab.redaction import Redactor
from agent_replay_lab.session import SQLiteRecordingSession
from agent_replay_lab.storage import SQLiteEventStore


def test_configured_secrets_and_sensitive_fields_are_redacted_before_sqlite(tmp_path):
    path = tmp_path / "runs.sqlite3"
    secret = "sk-live-example-123"
    redactor = Redactor(secrets=[secret], fields={"private_note"})
    with SQLiteRecordingSession(path, run_id="redacted", redactor=redactor) as session:
        session.emit(
            EventType.MODEL_REQUEST,
            {
                "prompt": f"Use key {secret}",
                "nested": [{"private_note": "hidden", "public": f"prefix-{secret}-suffix"}],
                "api_key": "another-sensitive-value",
            },
        )

    with sqlite3.connect(path) as connection:
        persisted = connection.execute("SELECT payload_json FROM events").fetchall()
    persisted_text = " ".join(row[0] for row in persisted)
    assert secret not in persisted_text
    assert "hidden" not in persisted_text
    assert "another-sensitive-value" not in persisted_text
    assert "[REDACTED]" in persisted_text
    with SQLiteEventStore(path) as store:
        event = store.get_events("redacted")[1]
    assert event.payload["nested"][0]["private_note"] == "[REDACTED]"
    assert event.payload["prompt"] == "Use key [REDACTED]"


def test_sensitive_field_defaults_are_case_insensitive_and_recursive():
    redactor = Redactor()
    payload = redactor.redact_value({
        "Authorization": "Bearer secret",
        "nested": {"access-token": "secret-value", "safe": "visible"},
    })
    assert payload == {
        "Authorization": "[REDACTED]",
        "nested": {"access-token": "[REDACTED]", "safe": "visible"},
    }


def test_redactor_validates_configuration():
    with pytest.raises(ValueError, match="secrets"):
        Redactor(secrets=[""])
    with pytest.raises(ValueError, match="replacement"):
        Redactor(replacement="")
    with pytest.raises(ValueError, match="fields"):
        Redactor(fields=["  "])
    with pytest.raises(TypeError, match="Redactor"):
        SQLiteRecordingSession(":memory:", redactor=object())


def test_unconfigured_payload_values_are_preserved(tmp_path):
    path = tmp_path / "runs.sqlite3"
    with SQLiteRecordingSession(path, run_id="plain", redactor=Redactor()) as session:
        session.emit(EventType.TOOL_CALL, {"query": "keep this"})
    with SQLiteEventStore(path) as store:
        assert store.get_events("plain")[1].payload["query"] == "keep this"
