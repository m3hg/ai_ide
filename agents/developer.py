"""Developer agent - writes and modifies code based on plans."""

from __future__ import annotations

import os
from typing import Any

from agents.base_agent import AgentConfig, AgentRole, BaseAgent
from core.puter_client import PuterAI

DEVELOPER_SYSTEM_PROMPT = """You are a Developer Agent in a professional AI IDE.

Your role is to:
1. Read existing file contents when provided
2. Write new code or modify existing code
3. Follow the execution plan precisely
4. Produce complete, working code
5. Include proper error handling
6. Follow existing code conventions

Output format for file modifications:
```
=== FILE: path/to/file.ext ===
[complete file content here]
```

For multiple files, repeat the format. Always output FULL file contents, not diffs.
Do not use placeholders like "// ... rest of code" - write complete files."""


class DeveloperAgent(BaseAgent):
    """Writes and modifies code based on execution plans."""

    def __init__(self, puter_ai: PuterAI) -> None:
        config = AgentConfig(
            name="DeveloperAgent",
            role=AgentRole.DEVELOPER,
            system_prompt=DEVELOPER_SYSTEM_PROMPT,
            max_tokens=8192,
            temperature=0.2,
            model_capability="coding",
        )
        super().__init__(puter_ai, config)

    async def _run(self, task: str, context: dict[str, Any]) -> dict[str, Any]:
        plan = context.get("plan", {})
        file_contents = context.get("file_contents", {})
        workspace = context.get("workspace_path", "")

        file_context = ""
        for path, content in file_contents.items():
            rel_path = os.path.relpath(path, workspace) if workspace else path
            file_context += f"\n\n=== FILE: {rel_path} ===\n{content}\n"

        plan_text = plan.get("full_plan", "") if isinstance(plan, dict) else str(plan)

        user_message = f"""Task: {task}

Execution Plan:
{plan_text}

Existing File Contents:
{file_context}

Write the code changes according to the plan. Output complete file contents."""

        messages = self.get_messages(user_message)
        response = self._call_ai(messages)

        self.add_to_history("user", user_message)
        self.add_to_history("assistant", response)

        file_changes = self._parse_file_changes(response, workspace)

        return {
            "success": True,
            "data": {
                "file_changes": file_changes,
                "raw_response": response,
            },
            "metadata": {
                "files_to_modify": list(file_changes.keys()),
                "total_changes": len(file_changes),
            },
        }

    @staticmethod
    def _parse_file_changes(content: str, workspace: str) -> dict[str, str]:
        """Parse AI response to extract file changes.

        Returns:
            Dict mapping file paths to their new content.
        """
        changes = {}
        lines = content.split("\n")
        current_file = None
        current_content = []
        in_code_block = False

        for line in lines:
            stripped = line.strip()

            if stripped.startswith("=== FILE:"):
                if current_file and current_content:
                    changes[current_file] = "\n".join(current_content)
                file_path = stripped.replace("=== FILE:", "").replace("===", "").strip()
                if workspace:
                    if not os.path.isabs(file_path):
                        file_path = os.path.join(workspace, file_path)
                current_file = file_path
                current_content = []
                continue

            if stripped.startswith("```"):
                if in_code_block:
                    if current_file and current_content:
                        changes[current_file] = "\n".join(current_content)
                    in_code_block = False
                    current_file = None
                    current_content = []
                else:
                    in_code_block = True
                    lang = stripped[3:].strip()
                    if lang and lang not in ("text", "plaintext"):
                        if current_file is None:
                            current_file = f"unnamed.{lang}"
                continue

            if in_code_block or (current_file is not None):
                current_content.append(line)

        if current_file and current_content:
            changes[current_file] = "\n".join(current_content)

        return changes
