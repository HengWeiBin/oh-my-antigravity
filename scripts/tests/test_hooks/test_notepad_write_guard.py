import os
import sys

# Ensure the module can be found
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from hooks.models import HookContext, LifecycleEvent
from hooks.notepad_write_guard import NotepadWriteGuardHook, check_notepad_write_guard


def test_non_notepad_file():
    tool_input = {
        "TargetFile": "/path/to/normal/file.txt",
        "CodeContent": "short"
    }
    assert check_notepad_write_guard("write_to_file", tool_input) is None

def test_notepad_file_targeted_edit():
    tool_input = {
        "TargetFile": "/path/.omo/notepads/notes.md",
        "TargetContent": "old",
        "ReplacementContent": "new"
    }
    assert check_notepad_write_guard("replace_file_content", tool_input) is None

def test_notepad_file_does_not_exist(tmp_path):
    target = tmp_path / ".omo" / "notepads" / "notes.md"
    tool_input = {
        "TargetFile": str(target),
        "CodeContent": "new content"
    }
    assert check_notepad_write_guard("write_to_file", tool_input) is None

def test_notepad_file_empty_existing(tmp_path):
    target = tmp_path / ".omo" / "notepads" / "notes.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("", encoding="utf-8")
    
    tool_input = {
        "TargetFile": str(target),
        "CodeContent": "new content"
    }
    assert check_notepad_write_guard("write_to_file", tool_input) is None

def test_notepad_write_allow(tmp_path):
    target = tmp_path / ".omo" / "notepads" / "notes.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("a" * 100, encoding="utf-8")
    
    # 50 chars is >= 50%
    tool_input = {
        "TargetFile": str(target),
        "CodeContent": "b" * 50
    }
    assert check_notepad_write_guard("write_to_file", tool_input) is None

def test_notepad_write_deny(tmp_path):
    target = tmp_path / ".omo" / "notepads" / "notes.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("a" * 100, encoding="utf-8")
    
    # 49 chars is < 50%
    tool_input = {
        "TargetFile": str(target),
        "CodeContent": "b" * 49
    }
    
    result = check_notepad_write_guard("write_to_file", tool_input)
    assert result is not None
    assert result.get("decision") == "deny"
    assert "reduce the notepad content by >50%" in result.get("reason", "")
    assert "permissionDecision" not in result


def test_notepad_write_file_path_and_content_deny(tmp_path):
    target = tmp_path / ".omo" / "notepads" / "notes.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("a" * 100, encoding="utf-8")

    tool_input = {
        "Path": str(target),
        "Content": "b" * 10,
    }
    result = check_notepad_write_guard("write_file", tool_input)
    assert result is not None
    assert result.get("decision") == "deny"
    assert "reduce the notepad content by >50%" in result.get("reason", "")


def test_notepad_write_file_append_allowed(tmp_path):
    target = tmp_path / ".omo" / "notepads" / "notes.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("a" * 100, encoding="utf-8")

    tool_input = {
        "Path": str(target),
        "Append": True,
        "Content": "short note",
    }
    result = check_notepad_write_guard("write_file", tool_input)
    assert result is None


def test_notepad_write_guard_hook_execute(tmp_path):
    target = tmp_path / ".omo" / "notepads" / "notes.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("a" * 100, encoding="utf-8")

    hook = NotepadWriteGuardHook()
    ctx_deny = HookContext(
        lifecycle=LifecycleEvent.PRE_TOOL_USE,
        conversation_id="conv-np",
        cwd=str(tmp_path),
        tool_name="write_file",
        tool_input={"Path": str(target), "Content": "x"},
    )
    res = hook.execute(ctx_deny)
    assert res.decision == "deny"
    assert "reduce the notepad content by >50%" in (res.reason or "")


def test_notepad_write_guard_relative_path_with_cwd_mismatch(tmp_path, monkeypatch):
    ws_dir = tmp_path / "workspace"
    other_dir = tmp_path / "plugin_root"
    other_dir.mkdir()
    target = ws_dir / ".omo" / "notepads" / "notes.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("a" * 100, encoding="utf-8")

    monkeypatch.chdir(other_dir)

    res_fn = check_notepad_write_guard(
        "write_file",
        {"Path": ".omo/notepads/notes.md", "Content": "b" * 10},
        cwd=str(ws_dir),
    )
    assert res_fn is not None
    assert res_fn.get("decision") == "deny"
    assert "reduce the notepad content by >50%" in res_fn.get("reason", "")

    hook = NotepadWriteGuardHook()
    ctx = HookContext(
        lifecycle=LifecycleEvent.PRE_TOOL_USE,
        conversation_id="conv-rel-np",
        cwd=str(ws_dir),
        tool_name="write_file",
        tool_input={"Path": ".omo/notepads/notes.md", "Content": "b" * 10},
    )
    res_hook = hook.execute(ctx)
    assert res_hook.decision == "deny"
    assert "reduce the notepad content by >50%" in (res_hook.reason or "")
