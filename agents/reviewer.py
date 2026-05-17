"""Reviewer agent - reviews code changes for quality and safety."""

from __future__ import annotations

from typing import Any

from agents.base_agent import AgentConfig, AgentRole, BaseAgent
from core.puter_client import PuterAI

REVIEWER_SYSTEM_PROMPT = """You are a Reviewer Agent in a professional AI IDE.

Your role is to:
1. Review proposed code changes for correctness
2. Check for security vulnerabilities
3. Verify code quality and style consistency
4. Identify potential bugs or edge cases
5. Approve or reject changes with justification

Output format:
- VERDICT: APPROVE or REJECT
- ISSUES: [list of issues found, if any]
- SUGGESTIONS: [improvement suggestions]
- SECURITY: [security assessment]
- QUALITY: [code quality assessment]

Be thorough but fair. Reject only for critical issues."""


class ReviewerAgent(BaseAgent):
    """Reviews code changes for quality, security, and correctness."""

    def __init__(self, puter_ai: PuterAI) -> None:
        config = AgentConfig(
            name="ReviewerAgent",
            role=AgentRole.REVIEWER,
            system_prompt=REVIEWER_SYSTEM_PROMPT,
            max_tokens=4096,
            temperature=0.1,
            model_capability="reasoning",
        )
        super().__init__(puter_ai, config)

    async def _run(self, task: str, context: dict[str, Any]) -> dict[str, Any]:
        original_files = context.get("original_files", {})
        proposed_files = context.get("proposed_files", {})
        plan = context.get("plan", "")

        diff_context = ""
        all_files = set(list(original_files.keys()) + list(proposed_files.keys()))
        for path in all_files:
            original = original_files.get(path, "<new file>")
            proposed = proposed_files.get(path, "<deleted>")
            diff_context += f"\n\n=== {path} ===\nORIGINAL:\n{original}\n\nPROPOSED:\n{proposed}\n"

        user_message = f"""Task: {task}

Plan: {plan}

Code Changes:
{diff_context}

Review these changes and provide a verdict."""

        messages = self.get_messages(user_message)
        response = self._call_ai(messages)

        self.add_to_history("user", user_message)
        self.add_to_history("assistant", response)

        review = self._parse_review(response)

        return {
            "success": True,
            "data": review,
            "metadata": {
                "raw_review": response,
                "approved": review.get("verdict", "").upper() == "APPROVE",
                "issue_count": len(review.get("issues", [])),
            },
        }

    @staticmethod
    def _parse_review(content: str) -> dict[str, Any]:
        """Parse review into structured sections."""
        result = {
            "verdict": "APPROVE",
            "issues": [],
            "suggestions": [],
            "security": "",
            "quality": "",
            "full_review": content,
        }

        current_key = None
        current_lines = []

        for line in content.split("\n"):
            stripped = line.strip()
            upper = stripped.upper()

            if upper.startswith("VERDICT"):
                if current_key and current_lines:
                    result[current_key] = "\n".join(current_lines).strip()
                current_key = "verdict"
                current_lines = []
                val = stripped.split(":", 1)[-1].strip() if ":" in stripped else ""
                if val:
                    current_lines.append(val)
            elif upper.startswith("ISSUES"):
                if current_key and current_lines:
                    if current_key == "verdict":
                        result["verdict"] = " ".join(current_lines).strip()
                    else:
                        result[current_key] = "\n".join(current_lines).strip()
                current_key = "issues"
                current_lines = []
            elif upper.startswith("SUGGESTIONS"):
                if current_key and current_lines:
                    if current_key == "issues":
                        result["issues"] = [l.strip("-* ") for l in current_lines if l.strip("-* ")]
                    else:
                        result[current_key] = "\n".join(current_lines).strip()
                current_key = "suggestions"
                current_lines = []
            elif upper.startswith("SECURITY"):
                if current_key and current_lines:
                    if current_key == "suggestions":
                        result["suggestions"] = [l.strip("-* ") for l in current_lines if l.strip("-* ")]
                    else:
                        result[current_key] = "\n".join(current_lines).strip()
                current_key = "security"
                current_lines = []
            elif upper.startswith("QUALITY"):
                if current_key and current_lines:
                    if current_key == "security":
                        result["security"] = "\n".join(current_lines).strip()
                    else:
                        result[current_key] = "\n".join(current_lines).strip()
                current_key = "quality"
                current_lines = []
            else:
                current_lines.append(line)

        if current_key and current_lines:
            if current_key == "verdict":
                result["verdict"] = " ".join(current_lines).strip()
            elif current_key in ("issues", "suggestions"):
                result[current_key] = [l.strip("-* ") for l in current_lines if l.strip("-* ")]
            else:
                result[current_key] = "\n".join(current_lines).strip()

        return result
