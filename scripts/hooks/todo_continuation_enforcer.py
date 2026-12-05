from __future__ import annotations

import json
import os
import re

from scripts.hooks.boulder import get_bound_active_plans
from scripts.hooks.engine import BaseHook
from scripts.hooks.models import HookContext, HookResult
from scripts.hooks.utils import (
    StopContinuationState,
    extract_user_prompt,
    has_stop_continuation_command,
)

TODO_UNCHECKED_RE = re.compile(r"^\s*[-*]\s*\[[\s~]\]")


def get_todo_continuation_messages(
    payload: dict, conversation_id: str = ""
) -> list[dict]:
    """
    Detects stalled/abandoned work by checking active plans bound via .omo/boulder.json for incomplete TODOs.
    On detection (invocationNum >= 3 and unchecked items exist), injects a continuation prompt.
    Returns list of {'systemMessage': {'systemMessage': str}} dicts.
    """
    cid = (
        conversation_id
        or payload.get("conversationId")
        or payload.get("conversation_id")
        or ""
    )
    if not isinstance(cid, str):
        cid = ""
    artifact_dir = (
        payload.get("artifactDirectoryPath")
        or payload.get("artifact_directory_path")
        or ""
    )
    if not isinstance(artifact_dir, str):
        artifact_dir = ""

    prompt = extract_user_prompt(payload)
    if has_stop_continuation_command(prompt) or StopContinuationState.is_paused(
        conversation_id=cid,
        artifact_directory_path=artifact_dir or None,
    ):
        return []

    invocation_num = payload.get("invocationNum", 0)
    if not isinstance(invocation_num, int) or invocation_num < 3:
        return []

    if not artifact_dir:
        return []

    plan_files = get_bound_active_plans(payload, conversation_id=cid)

    unchecked_by_file = {}
    total_unchecked = 0

    for plan_file in plan_files:
        try:
            with open(plan_file, "r", encoding="utf-8") as f:
                content = f.read()

            unchecked = []
            for line in content.splitlines():
                if TODO_UNCHECKED_RE.search(line):
                    unchecked.append(line.strip())

            if unchecked:
                unchecked_by_file[os.path.basename(plan_file)] = unchecked
                total_unchecked += len(unchecked)
        except OSError:
            pass

    if total_unchecked == 0:
        return []

    # Read state
    state_file = os.path.join(artifact_dir, "todo_continuation_state.json")
    last_injection_invocation = -1

    try:
        if os.path.isfile(state_file):
            with open(state_file, "r", encoding="utf-8") as f:
                state = json.load(f)
                last_injection_invocation = state.get("last_injection_invocation", -1)
    except Exception:  # noqa: BLE001
        last_injection_invocation = -1

    # Check throttling
    if (
        last_injection_invocation != -1
        and (invocation_num - last_injection_invocation) < 5
    ):
        return []

    # Inject message
    msg_lines = [
        "🎯 TODO CONTINUATION ENFORCER: You have unchecked tasks in your active plans!",
        "",
    ]

    for filename, tasks in unchecked_by_file.items():
        msg_lines.append(f"[{filename}]")
        msg_lines.extend(tasks)
        msg_lines.append("")

    msg_lines.append(
        "Please continue working on these tasks without asking for permission to proceed."
    )
    msg_lines.append("AUTO-CONTINUE: Do not ask the user 'should I continue?'")
    msg_lines.append(
        "Note: If the user explicitly refused, canceled, or denied an operation or permission, treat that refusal as final and do not retry the refused action."
    )

    message = "\n".join(msg_lines).strip()

    # Update state
    try:
        os.makedirs(artifact_dir, exist_ok=True)
        with open(state_file, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "last_injection_invocation": invocation_num,
                    "last_unchecked_count": total_unchecked,
                },
                f,
            )
    except OSError:
        pass

    return [{"systemMessage": {"systemMessage": message}}]


run_todo_continuation_enforcer = get_todo_continuation_messages


class TodoContinuationEnforcerHook(BaseHook):
    @property
    def name(self) -> str:
        return "todo_continuation_enforcer"

    def execute(self, context: HookContext) -> HookResult:
        messages = get_todo_continuation_messages(
            context.raw_payload, conversation_id=context.conversation_id
        )
        return HookResult(injected_steps=messages)
