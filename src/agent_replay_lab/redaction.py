"""Configurable recursive redaction for recorded event payloads."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from agent_replay_lab.events import Event


DEFAULT_SENSITIVE_FIELDS = frozenset({
    "access_token",
    "api_key",
    "apikey",
    "authorization",
    "client_secret",
    "credential",
    "credentials",
    "password",
    "refresh_token",
    "secret",
    "token",
})


class Redactor:
    """Replace configured secret values and sensitive fields before persistence."""

    def __init__(
        self,
        *,
        secrets: Iterable[str] = (),
        fields: Iterable[str] = DEFAULT_SENSITIVE_FIELDS,
        replacement: str = "[REDACTED]",
    ) -> None:
        if not isinstance(replacement, str) or not replacement:
            raise ValueError("replacement must be a non-empty string")
        secret_values = tuple(secrets)
        if any(not isinstance(secret, str) or not secret for secret in secret_values):
            raise ValueError("secrets must contain non-empty strings")
        field_names = tuple(fields)
        if any(not isinstance(field, str) or not field.strip() for field in field_names):
            raise ValueError("fields must contain non-empty strings")
        self._secrets = tuple(sorted(set(secret_values), key=len, reverse=True))
        self._fields = frozenset(
            self._normalize_key(field) for field in DEFAULT_SENSITIVE_FIELDS | set(field_names)
        )
        self.replacement = replacement

    @staticmethod
    def _normalize_key(key: str) -> str:
        return key.casefold().replace("-", "_").replace(" ", "_")

    def redact_value(self, value: Any) -> Any:
        """Return a JSON-compatible value with configured sensitive data replaced."""
        if isinstance(value, Mapping):
            cleaned: dict[str, Any] = {}
            for key, item in value.items():
                if isinstance(key, str) and self._normalize_key(key) in self._fields:
                    cleaned[key] = self.replacement
                else:
                    cleaned[key] = self.redact_value(item)
            return cleaned
        if isinstance(value, list):
            return [self.redact_value(item) for item in value]
        if isinstance(value, tuple):
            return [self.redact_value(item) for item in value]
        if isinstance(value, str):
            for secret in self._secrets:
                value = value.replace(secret, self.replacement)
            return value
        return value

    def redact_event(self, event: Event) -> Event:
        """Create a new event with a redacted payload and the same event identity."""
        value = event.to_dict()
        value["payload"] = self.redact_value(value["payload"])
        return Event.from_dict(value)
