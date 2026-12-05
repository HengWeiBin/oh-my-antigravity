from __future__ import annotations

import os
import sys

current_dir = os.path.dirname(os.path.abspath(__file__))
scripts_dir = os.path.abspath(os.path.join(current_dir, ".."))
if scripts_dir not in sys.path:
    sys.path.insert(0, scripts_dir)

from scripts.hooks.engine import BaseHook
from scripts.hooks.models import HookContext, HookResult
from scripts.hooks.utils import (
    check_codegraph_dir_exists,
    is_subagent_session,
    resolve_path,
)

REMINDER_INTERVAL = 10  # Fire every N invocations
REMINDER_START = 5  # First fire at invocation N


def get_agent_usage_reminder_messages(payload: dict) -> list[dict]:
    """
    Periodically reminds the agent of important tool usage patterns.
    Only fires for non-subagent sessions at configured intervals.
    Returns list of {'systemMessage': {'systemMessage': str}} dicts.
    """
    if is_subagent_session(payload):
        return []

    invocation_num = payload.get("invocationNum", 0)

    if not isinstance(invocation_num, int):
        try:
            invocation_num = int(invocation_num)
        except (ValueError, TypeError):
            invocation_num = 0

    if (
        invocation_num >= REMINDER_START
        and (invocation_num - REMINDER_START) % REMINDER_INTERVAL == 0
    ):
        workspace_paths_raw = payload.get("workspacePaths") or []
        workspace_paths = (
            [wp for wp in workspace_paths_raw if isinstance(wp, str) and wp]
            if isinstance(workspace_paths_raw, list)
            else []
        )
        cwd_raw = payload.get("cwd") or ""
        cwd = cwd_raw if isinstance(cwd_raw, str) else ""
        resolved_cwd = resolve_path(cwd) if cwd else ""
        resolved_workspaces = [
            resolve_path(wp, resolved_cwd if resolved_cwd else None)
            for wp in workspace_paths
        ]
        codegraph_exists = check_codegraph_dir_exists(resolved_workspaces, resolved_cwd)

        lines = [
            f"💡 AGENT USAGE REMINDER (Invocation #{invocation_num})",
            "",
        ]
        if codegraph_exists:
            lines.append(
                "🔍 Codebase exploration: Use `codegraph_explore` for symbol lookups and architecture exploration"
            )
        lines.extend(
            [
                "📤 Delegation: Use `invoke_subagent` to delegate implementation tasks to specialized workers",
                "🎯 4-Phase Protocol after delegation: READ → RUN → QA → GATE (verify all subagent work)",
                "🛠️ Skills: Activate skills with `/skill-name` (e.g. /programming, /frontend, /debugging)",
                "📝 Notepads: Track state in `.omo/notepads/` files for cross-invocation memory",
                "🚫 Never implement yourself: You are an orchestrator — delegate everything",
            ]
        )
        reminder_content = "\n".join(lines)
        return [{"systemMessage": {"systemMessage": reminder_content}}]

    return []


run_agent_usage_reminder = get_agent_usage_reminder_messages


class AgentUsageReminderHook(BaseHook):
    @property
    def name(self) -> str:
        return "agent_usage_reminder"

    def execute(self, context: HookContext) -> HookResult:
        messages = get_agent_usage_reminder_messages(context.raw_payload)
        return HookResult(injected_steps=messages)
