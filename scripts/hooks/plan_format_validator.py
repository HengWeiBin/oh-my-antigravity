from __future__ import annotations

import re

from scripts.hooks.engine import BaseHook
from scripts.hooks.models import HookContext, HookResult
from scripts.hooks.utils import resolve_path

# Required sections for a valid plan
REQUIRED_SECTIONS = [
    "## TL;DR",
    "## Todos",
    "## Dependency Matrix",
]

CHECKBOX_RE = re.compile(r"^\s*[-*]\s+\[([ xX~])\]\s+", re.MULTILINE)


def check_plan_format(
    tool_name: str, tool_input: dict, tool_response: dict | None, cwd: str = ""
) -> str | None:
    """
    After writing to .omo/plans/, validates plan format.
    Returns feedback string if plan is malformed.
    Returns None if valid or not a plan file.
    """
    if tool_name not in [
        "write_to_file",
        "replace_file_content",
        "multi_replace_file_content",
        "write_file",
        "edit_file",
    ]:
        return None

    target_file = (
        tool_input.get("TargetFile")
        or tool_input.get("Path")
        or tool_input.get("file_path")
        or tool_input.get("path")
        or ""
    )
    if not target_file:
        return None

    # Normalize path to use forward slashes for easier checking
    normalized_path = target_file.replace("\\", "/")
    if ".omo/plans/" not in normalized_path or not normalized_path.endswith(".md"):
        return None

    # Skip review files under .omo/plans/reviews/ or ending with -review.md / .review.md
    if ".omo/plans/reviews/" in normalized_path or normalized_path.endswith(
        ("-review.md", ".review.md")
    ):
        return None

    content = ""
    if tool_name in ("write_to_file", "write_file") and not tool_input.get("Append"):
        content = (
            tool_input.get("CodeContent")
            or tool_input.get("Content")
            or tool_input.get("content")
            or ""
        )
    else:
        resolved_target = resolve_path(target_file, cwd or None)
        try:
            with open(resolved_target, "r", encoding="utf-8") as f:
                content = f.read()
        except Exception:  # noqa: BLE001
            return None

    missing_sections = []
    content_lower = content.lower()

    for section in REQUIRED_SECTIONS:
        if section.lower() not in content_lower:
            missing_sections.append(section)

    if "## Todos" not in missing_sections:
        # Extract Todos section to check for checkboxes
        todos_match = re.search(
            r"## todos\s*(.*?)(?=\n## |\Z)", content, re.IGNORECASE | re.DOTALL
        )
        if todos_match:
            todos_content = todos_match.group(1)
            if not CHECKBOX_RE.search(todos_content):
                missing_sections.append("Checkboxes (at least one `- [ ]`) in Todos")
        else:
            if not CHECKBOX_RE.search(content):
                missing_sections.append("Checkboxes (at least one `- [ ]`) in Todos")

    if missing_sections:
        missing_str = ", ".join(missing_sections)
        return (
            f"📋 PLAN FORMAT VALIDATOR: The plan file is missing required sections.\n\n"
            f"Missing: {missing_str}\n\n"
            f"Required format:\n"
            f"## TL;DR\n"
            f"(Brief summary)\n\n"
            f"## Todos\n"
            f"- [ ] Task 1\n\n"
            f"## Dependency Matrix\n"
            f"(Dependencies between tasks)"
        )

    return None


run_plan_format_validator = check_plan_format


class PlanFormatValidatorHook(BaseHook):
    @property
    def name(self) -> str:
        return "plan_format_validator"

    def execute(self, context: HookContext) -> HookResult:
        if context.tool_name not in [
            "write_to_file",
            "replace_file_content",
            "multi_replace_file_content",
            "write_file",
            "edit_file",
        ]:
            return HookResult()
        warning = check_plan_format(
            context.tool_name, context.tool_input, None, cwd=context.cwd
        )
        if warning:
            return HookResult(additional_context=warning)
        return HookResult()
