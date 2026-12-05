import os
import sys

# Add scripts directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")))

from scripts.hooks.agent_usage_reminder import get_agent_usage_reminder_messages


def test_subagent_session():
    # If is_subagent is true, should return []
    payload = {"isSubagent": True, "invocationNum": 10}
    result = get_agent_usage_reminder_messages(payload)
    assert result == []


def test_main_session_before_start():
    # invocationNum = 0, should return []
    payload = {"invocationNum": 0}
    result = get_agent_usage_reminder_messages(payload)
    assert result == []


def test_main_session_first_reminder():
    # invocationNum = 5, should return reminder
    payload = {"invocationNum": 5}
    result = get_agent_usage_reminder_messages(payload)
    assert len(result) == 1
    assert "AGENT USAGE REMINDER" in result[0]["systemMessage"]["systemMessage"]


def test_main_session_second_reminder():
    # invocationNum = 15, should return reminder
    payload = {"invocationNum": 15}
    result = get_agent_usage_reminder_messages(payload)
    assert len(result) == 1
    assert "AGENT USAGE REMINDER" in result[0]["systemMessage"]["systemMessage"]


def test_main_session_no_reminder_interval():
    # invocationNum = 12, should return []
    payload = {"invocationNum": 12}
    result = get_agent_usage_reminder_messages(payload)
    assert result == []


def test_codegraph_line_omitted_without_codegraph_dir(tmp_path):
    ws = tmp_path / "no_cg"
    ws.mkdir()
    payload = {"invocationNum": 5, "workspacePaths": [str(ws)], "cwd": str(ws)}
    result = get_agent_usage_reminder_messages(payload)
    assert len(result) == 1
    msg = result[0]["systemMessage"]["systemMessage"]
    assert "codegraph_explore" not in msg
    assert "invoke_subagent" in msg
    assert "4-Phase Protocol" in msg
    assert "/skill-name" in msg
    assert ".omo/notepads/" in msg
    assert "Never implement yourself" in msg


def test_codegraph_line_included_with_workspace_codegraph_dir(tmp_path):
    ws = tmp_path / "with_cg"
    (ws / ".codegraph").mkdir(parents=True)
    payload = {"invocationNum": 5, "workspacePaths": [str(ws)]}
    result = get_agent_usage_reminder_messages(payload)
    assert len(result) == 1
    msg = result[0]["systemMessage"]["systemMessage"]
    assert "codegraph_explore" in msg
    assert "invoke_subagent" in msg


def test_codegraph_line_included_with_cwd_codegraph_dir(tmp_path):
    cwd_dir = tmp_path / "cwd_cg"
    (cwd_dir / ".codegraph").mkdir(parents=True)
    payload = {"invocationNum": 5, "cwd": str(cwd_dir)}
    result = get_agent_usage_reminder_messages(payload)
    assert len(result) == 1
    assert "codegraph_explore" in result[0]["systemMessage"]["systemMessage"]
