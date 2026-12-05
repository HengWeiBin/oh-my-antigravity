import io
import json
import os
import re
import sys
import tempfile


def setup_utf8_streams() -> None:
    """Ensure standard IO streams (stdin, stdout, stderr) use UTF-8 encoding across all platforms."""
    for stream_name in ("stdin", "stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream is not None:
            if hasattr(stream, "reconfigure"):
                try:
                    stream.reconfigure(encoding="utf-8")
                except Exception:  # noqa: BLE001, S110
                    pass
            elif hasattr(stream, "buffer"):
                try:
                    setattr(
                        sys,
                        stream_name,
                        io.TextIOWrapper(stream.buffer, encoding="utf-8"),
                    )
                except Exception:  # noqa: BLE001, S110
                    pass


def get_home_dir() -> str:
    return os.path.expanduser("~")


def resolve_path(path: str, cwd: str | None = None) -> str:
    if not path:
        return ""
    if os.path.isabs(path):
        return path
    if cwd:
        return os.path.normpath(os.path.join(cwd, path))
    return os.path.normpath(os.path.abspath(path))


def is_subagent_session(payload: dict) -> bool:
    if payload.get("isSubagent") is True:
        return True
    if str(payload.get("is_subagent", "")).lower() == "true":
        return True
    if "parentConversationId" in payload:
        return True
    if payload.get("role") in ("subagent", "worker"):
        return True
    if "typename" in payload:
        return True

    cid = payload.get("conversationId")
    artifact_dir = payload.get("artifactDirectoryPath")
    if cid and artifact_dir:
        brain_dir = os.path.dirname(artifact_dir)
        return check_subagent_in_brain_dir(brain_dir, cid)

    return False


def extract_user_prompt(payload: dict) -> str:
    last_user_input = payload.get("lastUserInput")
    if last_user_input:
        return str(last_user_input)
    if "prompt" in payload:
        return payload["prompt"]
    if "userPrompt" in payload:
        return payload["userPrompt"]
    if "messages" in payload and isinstance(payload["messages"], list):
        for msg in reversed(payload["messages"]):
            if isinstance(msg, dict) and msg.get("role") == "user":
                return msg.get("content", "")

    # Fallback to transcript
    transcript_path = payload.get("transcriptPath")
    if not transcript_path:
        artifact_dir = payload.get("artifactDirectoryPath", "")
        if artifact_dir:
            transcript_path = os.path.join(
                artifact_dir, ".system_generated", "logs", "transcript.jsonl"
            )
            if not os.path.isfile(transcript_path):
                transcript_path = os.path.join(
                    artifact_dir, ".system_generated", "logs", "transcript_full.jsonl"
                )

    if transcript_path and os.path.isfile(transcript_path):
        try:
            with open(transcript_path, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
                for line in reversed(lines):
                    if not line.strip():
                        continue
                    try:
                        step = json.loads(line)
                        step_type = step.get("type", "")
                        if (
                            step_type in ("USER_INPUT", "USER_EXPLICIT")
                            and "content" in step
                        ):
                            return step["content"]
                    except json.JSONDecodeError:
                        pass
        except OSError:
            pass

    return ""


def parse_skill_commands(prompt: str) -> list[str]:
    skills = []
    # match /skill-name but not http://
    matches = re.findall(
        r"(?<!http:)(?<!https:)(?:^|[^\w\-\/])/([a-zA-Z0-9_\-]+)", prompt
    )
    for match in matches:
        if match not in skills:
            skills.append(match)
    return skills


def is_mcp_configured_in_file(path: str, server_name: str) -> bool:
    return False


def _has_codegraph_in_config(mcp_cfg: str) -> bool:
    if not os.path.isfile(mcp_cfg):
        return False
    try:
        with open(mcp_cfg, "r", encoding="utf-8") as f:
            return "codegraph" in f.read()
    except Exception:  # noqa: BLE001
        return False


def check_mcp_active(workspaces: list[str], home_dir: str | None = None) -> bool:
    for wp in workspaces:
        if os.path.isdir(os.path.join(wp, ".gemini/antigravity/mcp/codegraph")):
            return True
        for p in [
            ".agents/mcp_config.json",
            ".gemini/antigravity/mcp_config.json",
            ".gemini/config/mcp_config.json",
        ]:
            if _has_codegraph_in_config(os.path.join(wp, p)):
                return True

    base_home = home_dir if home_dir is not None else get_home_dir()
    if base_home:
        if os.path.isdir(os.path.join(base_home, ".gemini/antigravity/mcp/codegraph")):
            return True
        for p in [
            ".gemini/antigravity/mcp_config.json",
            ".gemini/config/mcp_config.json",
        ]:
            if _has_codegraph_in_config(os.path.join(base_home, p)):
                return True

    return False


def check_codegraph_dir_exists(workspaces: list[str], cwd: str) -> bool:
    for wp in workspaces:
        if os.path.isdir(os.path.join(wp, ".codegraph")):
            return True
    return bool(cwd and os.path.isdir(os.path.join(cwd, ".codegraph")))


_FORWARDED_START_RE = re.compile(
    r"^\s*(?:\[REPORT\]|\[[\w\-\s]+->[\w\-\s]+\])",
    re.IGNORECASE,
)
_FORWARDED_MARKER_RE = re.compile(
    r"\[REPORT\]|\[[\w\-\s]+->[\w\-\s]+\]",
    re.IGNORECASE,
)
_ENGLISH_NEGATION = r"\b(?:no|not|without|skip|(?:don['’]?t|do\s+not)\s+(?:use|run))\s+(?:the\s+|a\s+|any\s+)?"
_CHINESE_NEGATION = r"(?:不要使用|不使用|不要|別用|别用|別使用|别使用|不觸發|不触发|不用|忽略)\s*(?:這個|这个|此)?"
_NEGATION_PATTERN = re.compile(
    rf"(?:{_ENGLISH_NEGATION}|{_CHINESE_NEGATION})\s*$",
    re.IGNORECASE,
)
_SLASH_COMMAND_RE = re.compile(r"(?<![a-zA-Z0-9_\-\/:])/([a-zA-Z0-9_\-]+)(?=$|[^\w\-])")


def sanitize_state_key(value: str) -> str:
    """Sanitize a conversation ID or key for safe use as a state filename."""
    return re.sub(r"[^a-zA-Z0-9_.-]", "_", value)


def _extract_active_slash_commands(prompt: str) -> set[str]:
    """Return lowercase slash-command names in prompt excluding quotes, reports, and negated mentions."""
    if not prompt or _FORWARDED_START_RE.match(prompt):
        return set()

    commands: set[str] = set()
    in_forwarded_block = False

    for line in prompt.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(">"):
            continue

        if _FORWARDED_MARKER_RE.search(stripped):
            in_forwarded_block = True
            continue

        if in_forwarded_block:
            if stripped.startswith(("---", "===", "***")):
                in_forwarded_block = False
            continue

        for match in _SLASH_COMMAND_RE.finditer(line):
            preceding = line[: match.start()]
            window = preceding[max(0, len(preceding) - 30) :]
            if _NEGATION_PATTERN.search(window):
                continue
            commands.add(match.group(1).lower())

    return commands


def has_stop_continuation_command(prompt: str | None) -> bool:
    """Return True if prompt invokes /stop-continuation without negation."""
    if not prompt:
        return False
    return "stop-continuation" in _extract_active_slash_commands(prompt)


def has_resume_continuation_command(prompt: str | None) -> bool:
    """Return True if prompt invokes /ulw-execute or /ulw-loop without negation."""
    if not prompt:
        return False
    return bool(_extract_active_slash_commands(prompt) & {"ulw-execute", "ulw-loop"})


class StopContinuationState:
    """Manages per-conversation pause marker for automatic continuation hooks."""

    FILENAME = "stop_continuation.flag"
    TEMP_SUBDIR = "oma-stop-continuation"

    @classmethod
    def get_marker_path(
        cls,
        conversation_id: str = "",
        artifact_directory_path: str | None = None,
    ) -> str | None:
        if artifact_directory_path:
            return os.path.join(artifact_directory_path, cls.FILENAME)
        if conversation_id:
            safe_cid = sanitize_state_key(conversation_id)
            return os.path.join(
                tempfile.gettempdir(), cls.TEMP_SUBDIR, f"{safe_cid}.flag"
            )
        return None

    @classmethod
    def is_paused(
        cls,
        conversation_id: str = "",
        artifact_directory_path: str | None = None,
    ) -> bool:
        marker = cls.get_marker_path(conversation_id, artifact_directory_path)
        return bool(marker and os.path.isfile(marker))

    @classmethod
    def pause(
        cls,
        conversation_id: str = "",
        artifact_directory_path: str | None = None,
    ) -> str | None:
        marker = cls.get_marker_path(conversation_id, artifact_directory_path)
        if not marker:
            return None
        try:
            os.makedirs(os.path.dirname(marker), exist_ok=True)
            with open(marker, "w", encoding="utf-8") as f:
                f.write("paused\n")
            return marker
        except OSError:
            return None

    @classmethod
    def clear(
        cls,
        conversation_id: str = "",
        artifact_directory_path: str | None = None,
    ) -> bool:
        marker = cls.get_marker_path(conversation_id, artifact_directory_path)
        if not marker or not os.path.isfile(marker):
            return False
        try:
            os.remove(marker)
            return True
        except OSError:
            return False


def check_subagent_in_brain_dir(brain_dir: str, cid: str) -> bool:
    if not brain_dir or not os.path.isdir(brain_dir):
        return False
    try:
        entries = sorted(
            os.listdir(brain_dir),
            key=lambda x: (
                os.path.getmtime(os.path.join(brain_dir, x))
                if os.path.exists(os.path.join(brain_dir, x))
                else 0
            ),
            reverse=True,
        )
        # Fast path 1: check subagent metadata
        for entry in entries:
            if entry == cid:
                continue
            subagent_file = os.path.join(
                brain_dir, entry, ".system_generated", "subagents", f"{cid}.json"
            )
            if os.path.exists(subagent_file):
                return True
    except OSError:
        pass
    return False
