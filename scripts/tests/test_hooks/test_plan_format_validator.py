import os
import sys
import tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))
from hooks.models import HookContext, LifecycleEvent
from hooks.plan_format_validator import PlanFormatValidatorHook, check_plan_format


def test_non_plan_file():
    tool_input = {
        "TargetFile": "C:\\Users\\K20879\\.gemini\\config\\plugins\\oh-my-antigravity\\some_file.md",
        "CodeContent": "## TL;DR\n\n## Todos\n- [ ] Task\n\n## Dependency Matrix\n",
    }
    assert check_plan_format("write_to_file", tool_input, None) is None


def test_non_md_file():
    tool_input = {
        "TargetFile": "/path/to/.omo/plans/some_file.json",
        "CodeContent": "{}",
    }
    assert check_plan_format("write_to_file", tool_input, None) is None


def test_valid_plan():
    tool_input = {
        "TargetFile": "/path/to/.omo/plans/plan.md",
        "CodeContent": "## TL;DR\nsummary\n## Todos\n- [ ] Task\n## Dependency Matrix\nnone",
    }
    assert check_plan_format("write_to_file", tool_input, None) is None


def test_valid_plan_with_in_progress_checkbox():
    tool_input = {
        "Path": "/path/to/.omo/plans/plan.md",
        "Content": "## TL;DR\nsummary\n## Todos\n- [~] In-progress Task\n## Dependency Matrix\nnone",
    }
    assert check_plan_format("write_file", tool_input, None) is None


def test_skip_review_files():
    for review_path in [
        "/path/to/.omo/plans/reviews/critique.md",
        "/path/to/.omo/plans/architecture-review.md",
        "/path/to/.omo/plans/model.review.md",
    ]:
        tool_input = {
            "Path": review_path,
            "Content": "# Review Notes\nSome critiques here without required headings.",
        }
        assert check_plan_format("write_file", tool_input, None) is None


def test_missing_tldr():
    tool_input = {
        "TargetFile": "/path/to/.omo/plans/plan.md",
        "CodeContent": "## Todos\n- [ ] Task\n## Dependency Matrix\n",
    }
    res = check_plan_format("write_to_file", tool_input, None)
    assert res is not None
    assert "## TL;DR" in res


def test_missing_todos():
    tool_input = {
        "TargetFile": "/path/to/.omo/plans/plan.md",
        "CodeContent": "## TL;DR\nsummary\n## Dependency Matrix\n",
    }
    res = check_plan_format("write_to_file", tool_input, None)
    assert res is not None
    assert "## Todos" in res


def test_missing_checkboxes():
    tool_input = {
        "TargetFile": "/path/to/.omo/plans/plan.md",
        "CodeContent": "## TL;DR\nsummary\n## Todos\nTask 1\n## Dependency Matrix\n",
    }
    res = check_plan_format("write_to_file", tool_input, None)
    assert res is not None
    assert "Checkboxes" in res


def test_missing_multiple():
    tool_input = {
        "TargetFile": "/path/to/.omo/plans/plan.md",
        "CodeContent": "just some text",
    }
    res = check_plan_format("write_to_file", tool_input, None)
    assert res is not None
    assert "## TL;DR" in res
    assert "## Todos" in res
    assert "## Dependency Matrix" in res


def test_replace_file_content_valid():
    import shutil

    temp_dir = tempfile.mkdtemp()
    plans_dir = os.path.join(temp_dir, ".omo", "plans")
    os.makedirs(plans_dir)
    test_file = os.path.join(plans_dir, "test_plan.md")

    try:
        with open(test_file, "w", encoding="utf-8") as f:
            f.write(
                "## TL;DR\nsummary\n## Todos\n- [ ] Task\n## Dependency Matrix\nnone"
            )

        tool_input = {"TargetFile": test_file}

        assert check_plan_format("replace_file_content", tool_input, None) is None

    finally:
        shutil.rmtree(temp_dir)


def test_edit_file_valid():
    import shutil

    temp_dir = tempfile.mkdtemp()
    plans_dir = os.path.join(temp_dir, ".omo", "plans")
    os.makedirs(plans_dir)
    test_file = os.path.join(plans_dir, "test_plan.md")

    try:
        with open(test_file, "w", encoding="utf-8") as f:
            f.write(
                "## TL;DR\nsummary\n## Todos\n* [x] Task\n## Dependency Matrix\nnone"
            )

        tool_input = {
            "Path": test_file,
            "Target": "none",
            "Replacement": "done",
        }

        assert check_plan_format("edit_file", tool_input, None) is None

    finally:
        shutil.rmtree(temp_dir)


def test_relative_plan_path_with_cwd_mismatch(tmp_path, monkeypatch):
    ws_dir = tmp_path / "workspace"
    other_dir = tmp_path / "plugin_root"
    other_dir.mkdir()
    plans_dir = ws_dir / ".omo" / "plans"
    plans_dir.mkdir(parents=True)
    plan_file = plans_dir / "plan.md"

    monkeypatch.chdir(other_dir)

    # Valid plan via relative Path with edit_file and replace_file_content
    plan_file.write_text(
        "## TL;DR\nsummary\n## Todos\n- [ ] Task\n## Dependency Matrix\nnone",
        encoding="utf-8",
    )
    assert (
        check_plan_format(
            "edit_file", {"Path": ".omo/plans/plan.md"}, None, cwd=str(ws_dir)
        )
        is None
    )
    assert (
        check_plan_format(
            "replace_file_content",
            {"Path": ".omo/plans/plan.md"},
            None,
            cwd=str(ws_dir),
        )
        is None
    )

    hook = PlanFormatValidatorHook()
    ctx_valid = HookContext(
        lifecycle=LifecycleEvent.POST_TOOL_USE,
        conversation_id="conv-plan-valid",
        cwd=str(ws_dir),
        tool_name="edit_file",
        tool_input={"Path": ".omo/plans/plan.md"},
    )
    assert hook.execute(ctx_valid).additional_context is None

    # Invalid plan via relative Path with edit_file and replace_file_content
    plan_file.write_text("## TL;DR\nsummary only\n", encoding="utf-8")
    res_edit = check_plan_format(
        "edit_file", {"Path": ".omo/plans/plan.md"}, None, cwd=str(ws_dir)
    )
    assert res_edit is not None
    assert "## Todos" in res_edit
    assert "## Dependency Matrix" in res_edit

    res_replace = check_plan_format(
        "replace_file_content", {"Path": ".omo/plans/plan.md"}, None, cwd=str(ws_dir)
    )
    assert res_replace is not None
    assert "## Todos" in res_replace

    ctx_invalid = HookContext(
        lifecycle=LifecycleEvent.POST_TOOL_USE,
        conversation_id="conv-plan-invalid",
        cwd=str(ws_dir),
        tool_name="replace_file_content",
        tool_input={"Path": ".omo/plans/plan.md"},
    )
    res_hook = hook.execute(ctx_invalid)
    assert res_hook.additional_context is not None
    assert "## Todos" in res_hook.additional_context
