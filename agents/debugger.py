"""Debug agent - analyzes errors and suggests fixes."""

from __future__ import annotations

from typing import Any

from agents.base_agent import AgentConfig, AgentRole, BaseAgent
from core.puter_client import PuterAI

DEBUGGER_SYSTEM_PROMPT = """You are a Debug Agent in a professional AI IDE.

Your role is to:
1. Analyze error messages, stack traces, and failing code
2. Identify the root cause of issues
3. Provide specific, actionable fixes
4. Explain why the fix works
5. Suggest preventive measures

Output format:
- ROOT_CAUSE: [explanation of the bug]
- FIX: [specific code changes needed]
- EXPLANATION: [why this fixes the issue]
- PREVENTION: [how to avoid similar issues]

Be thorough and precise. Always reference specific line numbers or code sections."""


class DebugAgent(BaseAgent):
    """Analyzes errors and produces debugging recommendations."""

    def __init__(self, puter_ai: PuterAI) -> None:
        config = AgentConfig(
            name="DebugAgent",
            role=AgentRole.DEBUGGER,
            system_prompt=DEBUGGER_SYSTEM_PROMPT,
            max_tokens=4096,
            temperature=0.2,
            model_capability="reasoning",
        )
        super().__init__(puter_ai, config)

    async def _run(self, task: str, context: dict[str, Any]) -> dict[str, Any]:
        error_output = context.get("error_output", "")
        file_contents = context.get("file_contents", {})
        terminal_output = context.get("terminal_output", "")

        context_text = ""
        if error_output:
            context_text += f"\nError Output:\n{error_output}\n"
        if terminal_output:
            context_text += f"\nTerminal Output:\n{terminal_output}\n"
        if file_contents:
            context_text += "\nRelevant Files:\n"
            for path, content in list(file_contents.items())[:5]:
                context_text += f"\n--- {path} ---\n{content}\n"

        user_message = f"""Debug this issue:

{task}

{context_text}

Analyze the error and provide a specific fix."""

        messages = self.get_messages(user_message)
        response = self._call_ai(messages)

        self.add_to_history("user", user_message)
        self.add_to_history("assistant", response)

        analysis = self._parse_analysis(response)

        return {
            "success": True,
            "data": analysis,
            "metadata": {
                "raw_analysis": response,
                "has_fix": bool(analysis.get("fix")),
                "has_root_cause": bool(analysis.get("root_cause")),
            },
        }

    @staticmethod
    def _parse_analysis(content: str) -> dict[str, str]:
        """Parse debug analysis into structured sections."""
        sections = {
            "root_cause": "",
            "fix": "",
            "explanation": "",
            "prevention": "",
            "full_analysis": content,
        }

        current_key = None
        current_lines = []

        for line in content.split("\n"):
            stripped = line.strip()
            upper = stripped.upper()

            if upper.startswith("ROOT_CAUSE") or upper.startswith("ROOT CAUSE"):
                if current_key:
                    sections[current_key] = "\n".join(current_lines).strip()
                current_key = "root_cause"
                current_lines = []
            elif upper.startswith("FIX"):
                if current_key:
                    sections[current_key] = "\n".join(current_lines).strip()
                current_key = "fix"
                current_lines = []
            elif upper.startswith("EXPLANATION"):
                if current_key:
                    sections[current_key] = "\n".join(current_lines).strip()
                current_key = "explanation"
                current_lines = []
            elif upper.startswith("PREVENTION"):
                if current_key:
                    sections[current_key] = "\n".join(current_lines).strip()
                current_key = "prevention"
                current_lines = []
            else:
                current_lines.append(line)

        if current_key:
            sections[current_key] = "\n".join(current_lines).strip()

        return sections
