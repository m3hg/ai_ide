"""Orchestrator agent - coordinates all other agents in the task pipeline."""

from __future__ import annotations

import logging
import time
from typing import Any

from agents.base_agent import AgentConfig, AgentRole, BaseAgent
from agents.debugger import DebugAgent
from agents.planner import PlannerAgent
from agents.reviewer import ReviewerAgent
from core.puter_client import PuterAI
from utils.state_manager import AgentResult, TaskStatus, app_state

logger = logging.getLogger(__name__)

ORCHESTRATOR_SYSTEM_PROMPT = """You are the Orchestrator Agent in a professional AI IDE.

Your role is to:
1. Coordinate the task execution pipeline
2. Delegate to specialized agents (Planner, Developer, Debugger, Reviewer)
3. Monitor progress and handle errors
4. Make decisions about task continuation or failure
5. Provide status updates

You do NOT write code directly. You manage the workflow."""


class OrchestratorAgent(BaseAgent):
    """Coordinates multi-agent task execution pipeline."""

    def __init__(self, puter_ai: PuterAI) -> None:
        config = AgentConfig(
            name="OrchestratorAgent",
            role=AgentRole.ORCHESTRATOR,
            system_prompt=ORCHESTRATOR_SYSTEM_PROMPT,
            max_tokens=2048,
            temperature=0.3,
            model_capability="general",
        )
        super().__init__(puter_ai, config)

        self._planner = PlannerAgent(puter_ai)
        self._reviewer = ReviewerAgent(puter_ai)
        self._debugger = DebugAgent(puter_ai)

    async def _run(self, task: str, context: dict[str, Any]) -> dict[str, Any]:
        """Execute the full task pipeline.

        Pipeline:
        1. Plan the task
        2. Execute development
        3. Review changes
        4. Debug if needed
        5. Return results
        """
        task_id = context.get("task_id", "unknown")
        results: list[AgentResult] = []

        app_state.update_task_status(task_id, TaskStatus.PLANNING)

        plan_result = await self._planner.execute(task, context)
        results.append(plan_result)

        if not plan_result.success:
            app_state.update_task_status(task_id, TaskStatus.FAILED)
            return {
                "success": False,
                "error": f"Planning failed: {plan_result.error}",
                "data": {"results": results},
            }

        app_state.update_task_status(task_id, TaskStatus.EXECUTING)

        dev_context = {
            **context,
            "plan": plan_result.data,
        }

        from agents.developer import DeveloperAgent
        developer = DeveloperAgent(self._puter_ai)
        dev_result = await developer.execute(task, dev_context)
        results.append(dev_result)

        if not dev_result.success:
            app_state.update_task_status(task_id, TaskStatus.FAILED)
            return {
                "success": False,
                "error": f"Development failed: {dev_result.error}",
                "data": {"results": results},
            }

        app_state.update_task_status(task_id, TaskStatus.REVIEWING)

        file_changes = dev_result.data.get("file_changes", {}) if dev_result.data else {}
        review_context_data = {
            **context,
            "plan": plan_result.data.get("full_plan", "") if plan_result.data else "",
            "proposed_files": file_changes,
        }

        review_result = await self._reviewer.execute(task, review_context_data)
        results.append(review_result)

        approved = False
        if review_result.data:
            approved = review_result.data.get("approved", False)

        if not approved:
            app_state.add_audit_entry(
                "review_rejected",
                f"Changes rejected for task: {task[:100]}",
                self.name,
            )
            app_state.update_task_status(task_id, TaskStatus.FAILED)
            return {
                "success": False,
                "error": "Review rejected",
                "data": {
                    "results": results,
                    "review": review_result.data,
                },
            }

        app_state.update_task_status(task_id, TaskStatus.COMPLETED)

        return {
            "success": True,
            "data": {
                "results": results,
                "file_changes": file_changes,
                "plan": plan_result.data,
                "review": review_result.data,
            },
            "metadata": {
                "total_agents": len(results),
                "all_succeeded": all(r.success for r in results),
            },
        }

    def get_agent_status(self) -> dict[str, str]:
        """Get status of all managed agents."""
        return {
            "planner": "ready",
            "reviewer": "ready",
            "debugger": "ready",
            "orchestrator": "ready",
        }

    def cancel_all(self) -> None:
        """Cancel all managed agents."""
        self._planner.cancel()
        self._reviewer.cancel()
        self._debugger.cancel()
        self.cancel()
