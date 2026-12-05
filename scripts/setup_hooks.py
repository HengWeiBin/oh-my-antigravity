#!/usr/bin/env python3
"""Cross-platform hooks configuration generator for oh-my-antigravity.

Renders hooks.json from hooks.template.json by substituting {{PYTHON}} and {{PLUGIN_DIR}}.
Supports automated detection of Python 3.13+ runtime and normalization of paths across
Windows, Linux, and macOS.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


def quote_python_cmd(python_cmd: str) -> str:
    """Quote python_cmd only when it represents a single filesystem path containing spaces.

    Multi-token commands such as ``uv run python`` or ``py -3.13`` are returned unquoted.
    """
    cmd = python_cmd.strip().replace("\\", "/")
    if not cmd or " " not in cmd:
        return cmd

    if (cmd.startswith('"') and cmd.endswith('"')) or (
        cmd.startswith("'") and cmd.endswith("'")
    ):
        return cmd

    if Path(cmd).exists():
        return f'"{cmd}"'

    tokens = cmd.split()
    if "/" in cmd and not any(tok.startswith("-") for tok in tokens[1:]):
        first_token = tokens[0]
        if not (Path(first_token).is_file() or shutil.which(first_token)):
            return f'"{cmd}"'

    return cmd


def detect_python() -> str:
    """Detect an appropriate Python binary for running hooks.

    Prefers sys.executable if Python >= 3.13, otherwise searches PATH for python3 or python.
    """
    if sys.version_info >= (3, 13) and sys.executable:
        return quote_python_cmd(sys.executable)

    # Check python3 and python in PATH
    for candidate in ["python3", "python"]:
        p = shutil.which(candidate)
        if p:
            try:
                res = subprocess.run(
                    [
                        p,
                        "-c",
                        "import sys; sys.exit(0 if sys.version_info >= (3, 13) else 1)",
                    ],
                    capture_output=True,
                    check=False,
                )
                if res.returncode == 0:
                    return candidate
            except (subprocess.SubprocessError, OSError):
                pass

    return "python3" if sys.platform != "win32" else "python"


def normalize_dir_path(path: str | Path) -> str:
    """Normalize directory path with forward slashes and no trailing slash."""
    norm = str(Path(path).resolve()).replace("\\", "/")
    return norm.rstrip("/")


def _validate_hooks_structure(parsed: Any) -> None:
    """Validate that hooks config uses named hook group(s) with phase lists, not a legacy 'hooks' wrapper."""
    if not isinstance(parsed, dict) or not parsed:
        raise ValueError("Hooks configuration must be a non-empty JSON object")

    if "hooks" in parsed:
        raise ValueError(
            "Hooks configuration uses legacy top-level 'hooks' wrapper; expected named hook group(s)"
        )

    group_count = 0
    for group_name, phases in parsed.items():
        if not isinstance(phases, dict) or not phases:
            raise ValueError(
                f"Named hook group '{group_name}' must be a non-empty object mapping phases to lists"
            )
        for phase_name, entries in phases.items():
            if not isinstance(entries, list):
                raise TypeError(
                    f"Lifecycle phase '{group_name}.{phase_name}' must be a list"
                )
        group_count += 1

    if group_count == 0:
        raise ValueError(
            "Hooks configuration must contain at least one named hook group"
        )


def _substitute_commands(node: Any, python_cmd: str, plugin_dir: str) -> Any:
    """Recursively substitute {{PYTHON}} and {{PLUGIN_DIR}} inside 'command' string values."""
    if isinstance(node, dict):
        result: dict[str, Any] = {}
        for key, value in node.items():
            if key == "command" and isinstance(value, str):
                result[key] = value.replace("{{PYTHON}}", python_cmd).replace(
                    "{{PLUGIN_DIR}}", plugin_dir
                )
            else:
                result[key] = _substitute_commands(value, python_cmd, plugin_dir)
        return result
    if isinstance(node, list):
        return [_substitute_commands(item, python_cmd, plugin_dir) for item in node]
    return node


def render_hooks(
    plugin_dir: str | Path | None = None,
    python_cmd: str | None = None,
    template_name: str = "hooks.template.json",
    output_name: str = "hooks.json",
    portable: bool = False,
) -> Path:
    """Render hooks.json from template file.

    Args:
        plugin_dir: Root directory of the plugin. Defaults to parent of scripts/.
        python_cmd: Python executable or command string. Defaults to detected Python.
        template_name: Template filename (default hooks.template.json).
        output_name: Output filename (default hooks.json).
        portable: Whether to generate portable config with relative paths and uv run python.

    Returns:
        Path to the generated hooks.json file.
    """
    if plugin_dir is None:
        # Default: os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        plugin_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    plugin_dir_path = Path(plugin_dir).resolve()
    norm_plugin_dir = normalize_dir_path(plugin_dir_path)

    if portable:
        python_cmd = quote_python_cmd(python_cmd) if python_cmd else "uv run python"
        target_plugin_dir = "."
    else:
        python_cmd = quote_python_cmd(python_cmd) if python_cmd else detect_python()
        target_plugin_dir = norm_plugin_dir

    template_path = plugin_dir_path / template_name
    if not template_path.is_file():
        raise FileNotFoundError(f"Hooks template not found: {template_path}")

    with open(template_path, "r", encoding="utf-8") as f:
        try:
            parsed = json.load(f)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Hooks template is invalid JSON: {exc}") from exc

    _validate_hooks_structure(parsed)
    rendered_obj = _substitute_commands(parsed, python_cmd, target_plugin_dir)
    rendered_json = json.dumps(rendered_obj, indent=2) + "\n"

    output_path = plugin_dir_path / output_name
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(rendered_json)

    return output_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render hooks.json from hooks.template.json for cross-platform execution."
    )
    parser.add_argument(
        "--python",
        dest="python_cmd",
        default=None,
        help="Path or command for Python binary (default: auto-detected >= 3.13)",
    )
    parser.add_argument(
        "--plugin-dir",
        dest="plugin_dir",
        default=None,
        help="Path to oh-my-antigravity plugin root directory (default: auto-resolved)",
    )
    parser.add_argument(
        "--portable",
        dest="portable",
        action="store_true",
        default=False,
        help="Generate portable hooks configuration using uv run python and relative paths.",
    )

    args = parser.parse_args()

    try:
        out_file = render_hooks(
            plugin_dir=args.plugin_dir,
            python_cmd=args.python_cmd,
            portable=args.portable,
        )
        print(f"[setup_hooks] Successfully generated hooks config: {out_file}")
        return 0
    except Exception as err:  # noqa: BLE001
        sys.stderr.write(f"[setup_hooks] Error rendering hooks: {err}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
