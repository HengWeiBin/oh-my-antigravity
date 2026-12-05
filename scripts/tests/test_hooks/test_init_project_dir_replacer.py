from unittest.mock import mock_open, patch

from hooks.init_project_dir_replacer import (
    get_project_dir,
    run_init_project_dir_replacer,
)


def test_get_project_dir_workspace_paths():
    payload = {"workspacePaths": ["C:/workspace/my-repo"], "cwd": "C:/workspace/other"}
    project_dir = get_project_dir(payload)
    assert "my-repo" in project_dir.replace("\\", "/")


def test_init_skill_replacer_replaces_project_dir():
    payload = {
        "prompt": "Please /init for this repo",
        "workspacePaths": ["C:/workspace/my-repo"],
    }
    mock_skill_content = "Create AGENTS.md at {project_dir}/AGENTS.md"

    with (
        patch("os.path.isfile", return_value=True),
        patch("builtins.open", mock_open(read_data=mock_skill_content)),
    ):
        msgs = run_init_project_dir_replacer(payload)
        assert len(msgs) == 1
        assert "my-repo" in msgs[0]["systemMessage"]["systemMessage"]
        assert "{project_dir}" not in msgs[0]["systemMessage"]["systemMessage"]
        assert "<skill-instruction>" in msgs[0]["systemMessage"]["systemMessage"]


def test_init_skill_replacer_ignored_when_no_init():
    payload = {
        "prompt": "Just normal work here",
        "workspacePaths": ["C:/workspace/my-repo"],
    }
    msgs = run_init_project_dir_replacer(payload)
    assert len(msgs) == 0


def test_init_skill_replacer_ignores_init_deep():
    for prompt in [
        "Please run /init-deep for this repo",
        "Please run $init-deep for this repo",
        "Check docs/foo/init and https://example.com/init",
    ]:
        payload = {
            "prompt": prompt,
            "workspacePaths": ["C:/workspace/my-repo"],
        }
        with (
            patch("os.path.isfile", return_value=True),
            patch(
                "builtins.open",
                mock_open(read_data="Create AGENTS.md at {project_dir}/AGENTS.md"),
            ),
        ):
            msgs = run_init_project_dir_replacer(payload)
            assert len(msgs) == 0


def test_init_skill_replacer_triggers_on_dollar_init():
    payload = {
        "prompt": "Please $init this project",
        "workspacePaths": ["C:/workspace/my-repo"],
    }
    mock_skill_content = "Create AGENTS.md at {project_dir}/AGENTS.md"
    with (
        patch("os.path.isfile", return_value=True),
        patch("builtins.open", mock_open(read_data=mock_skill_content)),
    ):
        msgs = run_init_project_dir_replacer(payload)
        assert len(msgs) == 1
        assert "my-repo" in msgs[0]["systemMessage"]["systemMessage"]
        assert "{project_dir}" not in msgs[0]["systemMessage"]["systemMessage"]
