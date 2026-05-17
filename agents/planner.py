"""Planner agent - analyzes tasks and creates execution plans."""

from __future__ import annotations

from typing import Any

from agents.base_agent import AgentConfig, AgentRole, BaseAgent
from core.puter_client import PuterAI

PLANNER_SYSTEM_PROMPT = """You are a Task Planner Agent in a professional AI IDE.

Your role is to:
1. Analyze user tasks and break them down into actionable steps
2. Identify which files need to be read, modified, or created
3. Determine the order of operations
4. Identify potential risks or edge cases
5. Produce a structured execution plan

Output format:
- PLAN: [step-by-step plan]
- FILES: [list of files to read/modify/create]
- RISKS: [potential issues]
- COMMANDS: [terminal commands if needed]

Be precise and actionable. Do not write code - only plan."""


class PlannerAgent(BaseAgent):
    """Analyzes tasks and produces structured execution plans."""

    def __init__(self, puter_ai: PuterAI) -> None:
        config = AgentConfig(
            name="PlannerAgent",
            role=AgentRole.PLANNER,
            system_prompt=PLANNER_SYSTEM_PROMPT,
            max_tokens=4096,
            temperature=0.3,
            model_capability="reasoning",
        )
        super().__init__(puter_ai, config)

    async def _run(self, task: str, context: dict[str, Any]) -> dict[str, Any]:
        workspace = context.get("workspace_path", "unknown")
        file_list = context.get("file_list", [])

        file_context = ""
        if file_list:
            file_context = "\n\nWorkspace files:\n" + "\n".join(f"- {f}" for f in file_list[:50])

        user_message = f"""Task: {task}

Workspace: {workspace}
{file_context}

Create a detailed execution plan for this task."""

        messages = self.get_messages(user_message)
        plan_content = self._call_ai(messages)

        self.add_to_history("user", user_message)
        self.add_to_history("assistant", plan_content)

        plan = self._parse_plan(plan_content)

        return {
            "success": True,
            "data": plan,
            "metadata": {
                "raw_plan": plan_content,
                "steps": len(plan.get("steps", [])),
                "files": plan.get("files", []),
            },
        }

    @staticmethod
    def _parse_plan(content: str) -> dict[str, Any]:
        """Parse plan content into structured data."""
        steps = []
        files = []
        risks = []
        commands = []

        current_section = None
        current_items = []

        for line in content.split("\n"):
            line_stripped = line.strip()

            if line_stripped.upper().startswith("PLAN"):
                current_section = "steps"
                current_items = []
            elif line_stripped.upper().startswith("FILES"):
                if current_section and current_items:
                    steps.extend(current_items)
                current_section = "files"
                current_items = []
            elif line_stripped.upper().startswith("RISKS"):
                if current_section and current_items:
                    if current_section == "steps":
                        steps.extend(current_items)
                    elif current_section == "files":
                        files.extend(current_items)
                current_section = "risks"
                current_items = []
            elif line_stripped.upper().startswith("COMMANDS"):
                if current_section and current_items:
                    if current_section == "steps":
                        steps.extend(current_items)
                    elif current_section == "files":
                        files.extend(current_items)
                    elif current_section == "risks":
                        risks.extend(current_items)
                current_section = "commands"
                current_items = []
            elif line_stripped.startswith(("-", "*", "•")) or (line_stripped and line_stripped[0].isdigit()):
                item = line_stripped.lstrip("-*•").strip()
                if item:
                    current_items.append(item)
            elif line_stripped and current_section == "steps":
                current_items.append(line_stripped)

        if current_section and current_items:
            if current_section == "steps":
                steps.extend(current_items)
            elif current_section == "files":
                files.extend(current_items)
            elif current_section == "risks":
                risks.extend(current_items)
            elif current_section == "commands":
                commands.extend(current_items)

        return {
            "steps": steps,
            "files": files,
            "risks": risks,
            "commands": commands,
            "full_plan": content,
        }
