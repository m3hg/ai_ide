"""Dynamic model router with capability filtering, swarm mode, and ranking."""

from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable

from core.puter_client import ModelInfo, PuterAI

logger = logging.getLogger(__name__)


class ModelCapability(Enum):
    """Model capability categories."""

    CODING = "coding"
    REASONING = "reasoning"
    SPEED = "speed"
    CHEAP = "cheap"
    GENERAL = "general"


@dataclass
class ModelScore:
    """Score assigned to a model for a specific task."""

    model: ModelInfo
    score: float
    reason: str = ""


@dataclass
class SwarmResult:
    """Result from a swarm execution."""

    model_id: str
    content: str
    score: float = 0.0
    execution_time: float = 0.0
    error: str | None = None


class ModelRouter:
    """Routes AI requests to appropriate models based on capability and performance."""

    def __init__(self, puter_ai: PuterAI) -> None:
        self._puter_ai = puter_ai
        self._model_scores: dict[str, dict[str, float]] = {}
        self._manual_override: str | None = None
        self._lock = threading.RLock()
        self._capability_keywords: dict[ModelCapability, list[str]] = {
            ModelCapability.CODING: ["code", "coder", "programming", "dev", "instruct"],
            ModelCapability.REASONING: ["reason", "think", "logic", "analysis", "o1", "o3"],
            ModelCapability.SPEED: ["fast", "turbo", "mini", "small", "nano", "flash"],
            ModelCapability.CHEAP: ["cheap", "economy", "mini", "small", "nano"],
            ModelCapability.GENERAL: [],
        }

    def set_manual_override(self, model_id: str | None) -> None:
        """Set or clear manual model override.

        Args:
            model_id: Model ID to force, or None to clear override.
        """
        with self._lock:
            self._manual_override = model_id

    @property
    def has_manual_override(self) -> bool:
        return self._manual_override is not None

    def get_available_models(self, capability: ModelCapability | None = None) -> list[ModelInfo]:
        """Get available models from Puter, optionally filtered.

        Args:
            capability: Filter by capability type.

        Returns:
            List of available ModelInfo objects.
        """
        if capability:
            cap_str = capability.value
            return self._puter_ai.get_models(capability_filter=cap_str)
        return self._puter_ai.discover_models()

    def select_model(
        self,
        capability: ModelCapability = ModelCapability.GENERAL,
        prefer_fast: bool = False,
    ) -> ModelInfo | None:
        """Select the best model for a given capability.

        Args:
            capability: Required model capability.
            prefer_fast: Prefer speed-optimized models.

        Returns:
            Best ModelInfo or None if no models available.
        """
        if self._manual_override:
            models = self._puter_ai.discover_models()
            for m in models:
                if m.id == self._manual_override:
                    return m
            logger.warning("Manual override model %s not found, falling back", self._manual_override)

        models = self.get_available_models(capability)
        if not models:
            return None

        scored = self._score_models(models, capability)
        scored.sort(key=lambda s: s.score, reverse=True)

        if prefer_fast:
            fast_scored = self._score_models(models, ModelCapability.SPEED)
            fast_scored.sort(key=lambda s: s.score, reverse=True)
            if fast_scored and fast_scored[0].score > 0:
                return fast_scored[0].model

        return scored[0].model if scored else None

    def _score_models(self, models: list[ModelInfo], capability: ModelCapability) -> list[ModelScore]:
        """Score models based on capability match and historical performance."""
        scored = []
        keywords = self._capability_keywords.get(capability, [])

        for model in models:
            score = 0.0
            reasons = []

            model_text = f"{model.id} {model.name} {' '.join(model.capabilities)}".lower()

            for kw in keywords:
                if kw in model_text:
                    score += 2.0
                    reasons.append(f"keyword match: {kw}")

            historical = self._model_scores.get(model.id, {})
            hist_score = historical.get(capability.value, 0.5)
            score += hist_score
            reasons.append(f"historical: {hist_score}")

            if model.max_tokens and model.max_tokens > 8000:
                score += 0.5
                reasons.append("high token limit")

            scored.append(ModelScore(model=model, score=score, reason="; ".join(reasons)))

        return scored

    def record_model_performance(self, model_id: str, capability: str, success: bool, latency: float) -> None:
        """Record model performance for future routing decisions.

        Args:
            model_id: Model identifier.
            capability: Capability category used.
            success: Whether the request succeeded.
            latency: Request latency in seconds.
        """
        with self._lock:
            if model_id not in self._model_scores:
                self._model_scores[model_id] = {}

            cap_scores = self._model_scores[model_id]
            current = cap_scores.get(capability, 0.5)

            if success:
                adjustment = 0.1
                if latency < 5:
                    adjustment += 0.1
            else:
                adjustment = -0.2

            cap_scores[capability] = max(0.0, min(1.0, current + adjustment))

    def execute_swarm(
        self,
        messages: list[dict[str, str]],
        capability: ModelCapability = ModelCapability.GENERAL,
        num_models: int = 3,
        timeout: int = 60,
    ) -> list[SwarmResult]:
        """Execute the same prompt across multiple models in parallel.

        Args:
            messages: Chat messages to send.
            capability: Capability filter for model selection.
            num_models: Number of models to use.
            timeout: Per-model timeout in seconds.

        Returns:
            List of SwarmResult objects from each model.
        """
        models = self.get_available_models(capability)
        if not models:
            return []

        selected = models[:min(num_models, len(models))]
        results: list[SwarmResult] = []

        def run_model(model: ModelInfo) -> SwarmResult:
            start = time.time()
            try:
                response = self._puter_ai.chat(
                    messages=messages,
                    model=model.id,
                    timeout=timeout,
                )
                elapsed = time.time() - start
                self.record_model_performance(model.id, capability.value, True, elapsed)
                return SwarmResult(
                    model_id=model.id,
                    content=response.content,
                    execution_time=elapsed,
                )
            except Exception as exc:
                elapsed = time.time() - start
                self.record_model_performance(model.id, capability.value, False, elapsed)
                return SwarmResult(
                    model_id=model.id,
                    content="",
                    execution_time=elapsed,
                    error=str(exc),
                )

        with ThreadPoolExecutor(max_workers=num_models) as executor:
            futures = {executor.submit(run_model, m): m for m in selected}
            for future in as_completed(futures):
                try:
                    result = future.result(timeout=timeout + 10)
                    results.append(result)
                except Exception as exc:
                    model = futures[future]
                    results.append(SwarmResult(
                        model_id=model.id,
                        content="",
                        error=str(exc),
                    ))

        return results

    def aggregate_swarm_results(self, results: list[SwarmResult]) -> str:
        """Aggregate swarm results by selecting the best response.

        Args:
            results: List of SwarmResult from swarm execution.

        Returns:
            Best response content.
        """
        successful = [r for r in results if not r.error and r.content]
        if not successful:
            return ""

        successful.sort(key=lambda r: len(r.content), reverse=True)
        best = successful[0]

        for result in successful[1:]:
            self.record_model_performance(
                result.model_id,
                "swarm",
                True,
                result.execution_time,
            )

        return best.content

    def refresh_models(self) -> list[ModelInfo]:
        """Force refresh model list from Puter."""
        self._puter_ai._clear_model_cache()
        return self._puter_ai.discover_models()
