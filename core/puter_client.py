"""Puter AI integration layer with dynamic model discovery, KV storage, retry, and TTL cache.

Puter exposes:
- OpenAI-compatible chat endpoint at /puterai/openai/v1/chat/completions
- Model catalog at /puterai/chat/models/details
- KV storage is JS-library-only, so we use local file-based fallback
"""

from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import requests

from utils.retry import retry_with_backoff

logger = logging.getLogger(__name__)

PUTER_BASE_URL = "https://api.puter.com"
PUTER_CHAT_URL = f"{PUTER_BASE_URL}/puterai/openai/v1/chat/completions"
PUTER_MODELS_URL = f"{PUTER_BASE_URL}/puterai/chat/models/details"
MODEL_CACHE_TTL = 300


@dataclass
class ModelInfo:
    """Information about an available AI model."""

    id: str
    name: str
    provider: str = ""
    capabilities: list[str] = field(default_factory=list)
    max_tokens: int | None = None
    is_vision: bool = False
    context_window: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __repr__(self) -> str:
        return f"ModelInfo(id={self.id!r}, name={self.name!r})"


@dataclass
class ChatResponse:
    """Response from a chat completion request."""

    content: str
    model: str
    usage: dict[str, int] = field(default_factory=dict)
    raw_response: dict[str, Any] = field(default_factory=dict)


class LocalKV:
    """Local file-based key-value store as fallback for Puter KV (which is JS-library-only).

    Stores data in a JSON file under the user's app data directory.
    """

    def __init__(self, storage_dir: str | None = None) -> None:
        if storage_dir:
            self._storage_dir = storage_dir
        else:
            self._storage_dir = str(Path.home() / ".ai_ide" / "kv")
        os.makedirs(self._storage_dir, exist_ok=True)
        self._db_path = os.path.join(self._storage_dir, "kv_store.json")
        self._lock = __import__("threading").RLock()
        self._cache: dict[str, Any] = {}
        self._expiry: dict[str, float] = {}
        self._load()

    def _load(self) -> None:
        if os.path.exists(self._db_path):
            try:
                with open(self._db_path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                self._cache = data.get("values", {})
                self._expiry = data.get("expiry", {})
            except (json.JSONDecodeError, OSError):
                self._cache = {}
                self._expiry = {}

    def _save(self) -> None:
        try:
            with open(self._db_path, "w", encoding="utf-8") as fh:
                json.dump({"values": self._cache, "expiry": self._expiry}, fh)
        except OSError as exc:
            logger.error("Failed to save KV store: %s", exc)

    def _is_expired(self, key: str) -> bool:
        if key in self._expiry:
            if time.time() > self._expiry[key]:
                del self._expiry[key]
                self._cache.pop(key, None)
                return True
        return False

    def get(self, key: str) -> Any | None:
        with self._lock:
            if key not in self._cache:
                return None
            if self._is_expired(key):
                return None
            return self._cache[key]

    def set(self, key: str, value: Any, expire_at: float | None = None) -> bool:
        with self._lock:
            self._cache[key] = value
            if expire_at:
                self._expiry[key] = expire_at
            elif key in self._expiry:
                del self._expiry[key]
            self._save()
            return True

    def delete(self, key: str) -> bool:
        with self._lock:
            self._cache.pop(key, None)
            self._expiry.pop(key, None)
            self._save()
            return True

    def list_keys(self, pattern: str = "*") -> list[str]:
        with self._lock:
            if pattern == "*":
                return list(self._cache.keys())
            prefix = pattern.replace("*", "")
            return [k for k in self._cache if k.startswith(prefix)]


class PuterAI:
    """Puter AI inference layer with dynamic model discovery and caching.

    Uses Puter's OpenAI-compatible REST endpoint for chat completions
    and the public model catalog for dynamic model discovery.
    """

    def __init__(
        self,
        base_url: str = PUTER_BASE_URL,
        api_key: str | None = None,
        default_timeout: int = 60,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._default_timeout = default_timeout
        self._session = requests.Session()
        self._session.headers.update({
            "Content-Type": "application/json",
        })
        if api_key:
            self._session.headers["Authorization"] = f"Bearer {api_key}"

        self._model_cache: list[ModelInfo] = []
        self._model_cache_time: float = 0
        self._model_cache_ttl = MODEL_CACHE_TTL

        self.kv = LocalKV()

    def _clear_model_cache(self) -> None:
        self._model_cache = []
        self._model_cache_time = 0

    def _is_model_cache_valid(self) -> bool:
        return (
            len(self._model_cache) > 0
            and (time.time() - self._model_cache_time) < self._model_cache_ttl
        )

    @retry_with_backoff(max_retries=3, base_delay=1.0, max_delay=20.0)
    def discover_models(self) -> list[ModelInfo]:
        """Dynamically fetch available models from Puter's model catalog.

        Uses the public /puterai/chat/models/details endpoint.

        Returns:
            List of ModelInfo objects for all available models.
        """
        if self._is_model_cache_valid():
            return list(self._model_cache)

        try:
            resp = self._session.get(PUTER_MODELS_URL, timeout=15)
            resp.raise_for_status()
            data = resp.json()

            models = []
            raw_models = data if isinstance(data, list) else data.get("models", [])
            for m in raw_models:
                model_id = m.get("id", "")
                if not model_id:
                    continue

                caps = []
                cost = m.get("cost", {})
                if cost.get("input") is not None:
                    if cost["input"] == 0 and cost.get("output", 0) == 0:
                        caps.append("cheap")
                    else:
                        caps.append("premium")

                ctx = m.get("context")
                max_tok = m.get("max_tokens")

                if ctx and ctx > 100000:
                    caps.append("reasoning")

                model_name = m.get("name", model_id)
                provider = m.get("provider", "")

                models.append(ModelInfo(
                    id=model_id,
                    name=model_name,
                    provider=provider,
                    capabilities=caps,
                    max_tokens=max_tok,
                    context_window=ctx,
                    metadata=m,
                ))

            self._model_cache = models
            self._model_cache_time = time.time()
            logger.info("Discovered %d models from Puter", len(models))
            return models

        except requests.exceptions.RequestException as exc:
            logger.error("Failed to discover models: %s", exc)
            if self._model_cache:
                logger.warning("Returning stale model cache (%d models)", len(self._model_cache))
                return list(self._model_cache)
            raise

    def get_models(self, capability_filter: str | None = None) -> list[ModelInfo]:
        """Get available models, optionally filtered by capability.

        Args:
            capability_filter: Filter models by capability (e.g., 'coding', 'reasoning').

        Returns:
            Filtered list of ModelInfo objects.
        """
        all_models = self.discover_models()
        if not capability_filter:
            return all_models

        filtered = []
        for model in all_models:
            caps = [c.lower() for c in model.capabilities]
            model_id_lower = model.id.lower()
            model_name_lower = model.name.lower()
            if (
                capability_filter.lower() in caps
                or capability_filter.lower() in model_id_lower
                or capability_filter.lower() in model_name_lower
            ):
                filtered.append(model)
        return filtered if filtered else all_models

    @retry_with_backoff(max_retries=3, base_delay=2.0, max_delay=30.0)
    def chat(
        self,
        messages: list[dict[str, str]],
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
        timeout: int | None = None,
        stream: bool = False,
    ) -> ChatResponse:
        """Send a chat completion request to Puter's OpenAI-compatible endpoint.

        Args:
            messages: List of message dicts with 'role' and 'content'.
            model: Model ID to use (None for default).
            temperature: Sampling temperature.
            max_tokens: Maximum tokens in response.
            timeout: Request timeout in seconds.
            stream: Whether to stream the response.

        Returns:
            ChatResponse with generated content.
        """
        if not messages:
            raise ValueError("Messages list cannot be empty")

        payload: dict[str, Any] = {
            "messages": messages,
            "temperature": temperature,
            "stream": stream,
        }
        if model:
            payload["model"] = model
        if max_tokens:
            payload["max_tokens"] = max_tokens

        request_timeout = timeout or self._default_timeout

        try:
            resp = self._session.post(
                PUTER_CHAT_URL,
                json=payload,
                timeout=request_timeout,
            )
            resp.raise_for_status()
            data = resp.json()

            content = ""
            choices = data.get("choices", [])
            if choices:
                message_obj = choices[0].get("message", {})
                content = message_obj.get("content", "")

            usage = data.get("usage", {})
            used_model = data.get("model", model or "unknown")

            return ChatResponse(
                content=content,
                model=used_model,
                usage=usage,
                raw_response=data,
            )

        except requests.exceptions.Timeout as exc:
            logger.error("Chat request timed out after %ds", request_timeout)
            raise
        except requests.exceptions.RequestException as exc:
            logger.error("Chat request failed: %s", exc)
            raise

    def chat_sync(
        self,
        messages: list[dict[str, str]],
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
        timeout: int | None = None,
    ) -> str:
        """Simplified synchronous chat that returns just the content string.

        Args:
            messages: List of message dicts.
            model: Model ID.
            temperature: Sampling temperature.
            max_tokens: Maximum tokens.
            timeout: Request timeout.

        Returns:
            Response content string.
        """
        response = self.chat(
            messages=messages,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
        )
        return response.content

    def store_session(self, session_id: str, data: dict[str, Any]) -> bool:
        """Store session data in KV storage."""
        return self.kv.set(f"session:{session_id}", data)

    def load_session(self, session_id: str) -> dict[str, Any] | None:
        """Load session data from KV storage."""
        result = self.kv.get(f"session:{session_id}")
        if isinstance(result, dict):
            return result
        if isinstance(result, str):
            try:
                return json.loads(result)
            except json.JSONDecodeError:
                return None
        return None

    def store_project_state(self, workspace_path: str, state: dict[str, Any]) -> bool:
        """Store project state in KV storage."""
        safe_key = workspace_path.replace("\\", "/").replace("/", "_")
        return self.kv.set(f"project:{safe_key}", state)

    def load_project_state(self, workspace_path: str) -> dict[str, Any] | None:
        """Load project state from KV storage."""
        safe_key = workspace_path.replace("\\", "/").replace("/", "_")
        result = self.kv.get(f"project:{safe_key}")
        if isinstance(result, dict):
            return result
        if isinstance(result, str):
            try:
                return json.loads(result)
            except json.JSONDecodeError:
                return None
        return None
