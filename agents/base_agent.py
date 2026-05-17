"""Base agent class for the multi-agent system."""

from __future__ import annotations

import logging
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from core.puter_client import PuterAI
from utils.state_manager import AgentResult, app_state

logger = logging.getLogger(__name__)


class AgentRole(Enum):
    """Agent role types."""

    PLANNER = "planner"
    DEVELOPER = "developer"
    DEBUGGER = "debugger"
    REVIEWER = "reviewer"
    ORCHESTRATOR = "orchestrator"


@dataclass
class AgentConfig:
    """Configuration for an agent."""

    name: str
    role: AgentRole
    system_prompt: str
    max_tokens: int = 4096
    temperature: float = 0.7
    model_capability: str = "general"


class BaseAgent(ABC):
    """Abstract base class for all AI agents."""

    def __init__(self, puter_ai: PuterAI, config: AgentConfig) -> None:
        self._puter_ai = puter_ai
        self._config = config
        self._agent_id = str(uuid.uuid4())[:8]
        self._is_cancelled = False
        self._conversation_history: list[dict[str, str]] = []

    @property
    def agent_id(self) -> str:
        return self._agent_id

    @property
    def name(self) -> str:
        return self._config.name

    @property
    def role(self) -> AgentRole:
        return self._config.role

    def cancel(self) -> None:
        """Cancel the current agent execution."""
        self._is_cancelled = True

    def reset(self) -> None:
        """Reset agent state."""
        self._is_cancelled = False
        self._conversation_history = []

    def add_to_history(self, role: str, content: str) -> None:
        """Add a message to the agent's conversation history."""
        self._conversation_history.append({"role": role, "content": content})

    def get_messages(self, user_content: str) -> list[dict[str, str]]:
        """Build the full message list including system prompt and history."""
        messages = [{"role": "system", "content": self._config.system_prompt}]
        messages.extend(self._conversation_history)
        messages.append({"role": "user", "content": user_content})
        return messages

    async def execute(self, task: str, context: dict[str, Any] | None = None) -> AgentResult:
        """Execute the agent's task.

        Args:
            task: Task description.
            context: Additional context data.

        Returns:
            AgentResult with execution outcome.
        """
        self._is_cancelled = False
        context = context or {}
        start_time = time.time()

        try:
            app_state.add_audit_entry(
                "agent_start",
                f"Agent {self.name} starting task: {task[:100]}",
                self.name,
            )

            result = await self._run(task, context)

            elapsed = time.time() - start_time
            app_state.add_audit_entry(
                "agent_complete",
                f"Agent {self.name} completed in {elapsed:.1f}s",
                self.name,
            )

            return AgentResult(
                agent_name=self.name,
                success=result.get("success", True),
                data=result.get("data"),
                error=result.get("error"),
                metadata={
                    "agent_id": self._agent_id,
                    "elapsed": elapsed,
                    **result.get("metadata", {}),
                },
            )

        except Exception as exc:
            elapsed = time.time() - start_time
            logger.error("Agent %s failed: %s", self.name, exc)
            app_state.add_audit_entry(
                "agent_error",
                f"Agent {self.name} failed: {exc}",
                self.name,
            )
            return AgentResult(
                agent_name=self.name,
                success=False,
                error=str(exc),
                metadata={"agent_id": self._agent_id, "elapsed": elapsed},
            )

    @abstractmethod
    async def _run(self, task: str, context: dict[str, Any]) -> dict[str, Any]:
        """Execute the agent's core logic. Override in subclasses."""
        ...

    def _call_ai(
        self,
        messages: list[dict[str, str]],
        model: str | None = None,
    ) -> str:
        """Make a synchronous AI call."""
        if self._is_cancelled:
            raise InterruptedError(f"Agent {self.name} was cancelled")

        response = self._puter_ai.chat(
            messages=messages,
            model=model,
            temperature=self._config.temperature,
            max_tokens=self._config.max_tokens,
        )
        return response.content
