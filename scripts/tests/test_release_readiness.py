"""Comprehensive release-readiness verification suite for oh-my-antigravity v0.8.0.

Validates:
1. Manifest & Config integrity (plugin.json, hooks.json, pyproject.toml).
2. Vector Assets compliance (assets/logo.svg, assets/banner.svg).
3. Installer scripts robustness (install.sh, install.ps1).
4. Documentation & Community suite completeness (bilingual READMEs, CONTRIBUTING.md,
   LICENSE attribution, GitHub templates, link validation, 11 agents, 36 skills).
"""

import json
import re
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent

EXPECTED_11_AGENTS = {
    "atlas",
    "explore",
    "hephaestus",
    "librarian",
    "metis",
    "momus",
    "multimodal-looker",
    "oracle",
    "prometheus",
    "sisyphus",
    "sisyphus-junior",
}

EXPECTED_SKILLS = [
    "antigravity-hooks",
    "antigravity-subagents",
    "ast-grep",
    "call-atlas",
    "call-prometheus",
    "coding-agent-sessions",
    "data-scientist",
    "debugging",
    "eval-integrity",
    "frontend",
    "get-unpublished-changes",
    "git",
    "github",
    "github-triage",
    "hyperplan",
    "init",
    "init-deep",
    "lsp-setup",
    "omomomo",
    "programming",
    "refactor",
    "remove-ai-slops",
    "remove-deadcode",
    "review-work",
    "security-research",
    "teammode",
    "tech-debt-audit",
    "ultimate-browsing",
    "ultrawork",
    "ulw-execute",
    "ulw-loop",
    "ulw-plan",
    "ulw-research",
    "visual-qa",
    "visualize",
    "work-with-pr",
]


# ==============================================================================
# a) Manifest & Config Validation
# ==============================================================================


def test_manifest_plugin_json():
    """Verify plugin.json schema, identity, version, metadata, and logo resolution."""
    manifest_path = REPO_ROOT / "plugin.json"
    assert manifest_path.is_file(), "plugin.json must exist at repo root"

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert data.get("$schema") == "https://antigravity.google/schemas/v1/plugin.json"
    assert data.get("name") == "oh-my-antigravity", (
        "Plugin name must be 'oh-my-antigravity'"
    )
    assert data.get("displayName") == "Oh-My-Antigravity", (
        "Plugin displayName must be 'Oh-My-Antigravity'"
    )
    assert data.get("version") == "0.8.0", "Plugin version must be '0.8.0'"
    assert data.get("description"), "Plugin must contain a non-empty description"
    assert data.get("author") == "HengWeiBin", "Plugin author must be 'HengWeiBin'"
    assert data.get("license") == "MIT", "Plugin license must be 'MIT'"
    assert data.get("repository") == "https://github.com/HengWeiBin/oh-my-antigravity"
    assert isinstance(data.get("keywords"), list) and len(data["keywords"]) > 0
    assert (
        isinstance(data.get("suggestedPrompts"), list)
        and len(data["suggestedPrompts"]) > 0
    )

    logo_rel = data.get("logo")
    assert logo_rel == "assets/logo.svg", "Logo path must be 'assets/logo.svg'"
    logo_file = REPO_ROOT / logo_rel
    assert logo_file.is_file(), f"Referenced logo file does not exist: {logo_file}"
    assert logo_file.stat().st_size > 0, "Referenced logo file must not be empty"


def test_manifest_hooks_json():
    """Verify hooks.template.json and hooks.json structure and standard interceptor registrations."""
    template_path = REPO_ROOT / "hooks.template.json"
    assert template_path.is_file(), "hooks.template.json must exist at repo root"

    template_data = json.loads(template_path.read_text(encoding="utf-8"))
    assert "hooks" not in template_data, (
        "hooks.template.json must not use legacy top-level 'hooks' key"
    )
    assert "oh-my-antigravity" in template_data, (
        "hooks.template.json must declare top-level 'oh-my-antigravity' hook group"
    )
    template_hooks = template_data["oh-my-antigravity"]

    for phase in ["SessionStart", "PreInvocation", "PreToolUse", "PostToolUse", "Stop"]:
        assert phase in template_hooks, (
            f"Missing required hook phase in template: {phase}"
        )

    hooks_path = REPO_ROOT / "hooks.json"
    if not hooks_path.is_file():
        from scripts.setup_hooks import render_hooks

        render_hooks(plugin_dir=REPO_ROOT)

    assert hooks_path.is_file(), "hooks.json must exist at repo root"
    data = json.loads(hooks_path.read_text(encoding="utf-8"))
    assert "hooks" not in data, "hooks.json must not use legacy top-level 'hooks' key"
    assert "oh-my-antigravity" in data, (
        "hooks.json must declare top-level 'oh-my-antigravity' hook group"
    )
    hooks = data["oh-my-antigravity"]

    # Must contain standard hook phases
    for phase in ["SessionStart", "PreInvocation", "PreToolUse", "PostToolUse", "Stop"]:
        assert phase in hooks, f"Missing required hook phase: {phase}"

    expected_matchers = {
        "PreToolUse": "^(write_file|edit_file|run_command)$",
        "PostToolUse": "^(invoke_subagent|write_file|edit_file|read_file)$",
    }
    for source_name, source_hooks in [
        ("hooks.template.json", template_hooks),
        ("hooks.json", hooks),
    ]:
        for phase, expected_matcher in expected_matchers.items():
            matchers = [
                entry.get("matcher")
                for entry in source_hooks[phase]
                if isinstance(entry, dict)
            ]
            assert matchers == [expected_matcher], (
                f"{source_name} {phase} matchers {matchers} must equal [{expected_matcher!r}]"
            )

    # Verify script targets exist
    def collect_commands(entry):
        cmds = []
        if isinstance(entry, dict):
            if "command" in entry and isinstance(entry["command"], str):
                cmds.append(entry["command"])
            if "hooks" in entry:
                cmds.extend(collect_commands(entry["hooks"]))
        elif isinstance(entry, list):
            for sub in entry:
                cmds.extend(collect_commands(sub))
        return cmds

    for source_name, source_hooks in [
        ("hooks.template.json", template_hooks),
        ("hooks.json", hooks),
    ]:
        for phase, hook_list in source_hooks.items():
            assert isinstance(hook_list, list), (
                f"Phase {phase} hooks must be a list in {source_name}"
            )
            cmds = collect_commands(hook_list)
            assert len(cmds) > 0, (
                f"No commands found for phase: {phase} in {source_name}"
            )
            for cmd in cmds:
                match = re.search(r"scripts[/\\]([a-zA-Z0-9_]+\.py)", cmd)
                if match:
                    script_path = REPO_ROOT / "scripts" / match.group(1)
                else:
                    cmd_parts = cmd.split()
                    assert len(cmd_parts) >= 2 and cmd_parts[0] == "python"
                    script_path = REPO_ROOT / cmd_parts[1]
                assert script_path.is_file(), (
                    f"Hook script does not exist ({source_name}): {script_path}"
                )


def test_manifest_pyproject_toml():
    """Verify pyproject.toml metadata, version, and python requirement."""
    pyproject_path = REPO_ROOT / "pyproject.toml"
    assert pyproject_path.is_file(), "pyproject.toml must exist at repo root"

    data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    project = data.get("project", {})
    assert project.get("name") == "oh-my-antigravity", "Project name must match"
    assert project.get("version") == "0.8.0", "Project version must be '0.8.0'"
    assert ">=3.13" in project.get("requires-python", ""), "Python 3.13+ required"


test_pyproject_version_sync = test_manifest_pyproject_toml


# ==============================================================================
# b) Vector Assets Validation
# ==============================================================================


def test_vector_asset_logo():
    """Verify assets/logo.svg XML well-formedness, dimensions, and viewBox."""
    logo_path = REPO_ROOT / "assets" / "logo.svg"
    assert logo_path.is_file(), "assets/logo.svg must exist"
    assert logo_path.stat().st_size > 0, "assets/logo.svg must not be empty"

    tree = ET.parse(logo_path)
    root = tree.getroot()
    assert root.tag.endswith("svg"), "Root tag must be svg"
    assert root.attrib.get("viewBox") == "0 0 256 256", (
        "Logo viewBox must be '0 0 256 256'"
    )
    assert root.attrib.get("width") == "256", "Logo width must be '256'"
    assert root.attrib.get("height") == "256", "Logo height must be '256'"

    content = logo_path.read_text(encoding="utf-8")
    for color in ["#6366F1", "#06B6D4", "#8B5CF6"]:
        assert color in content, f"Missing brand color {color} in logo.svg"


def test_vector_asset_banner():
    """Verify assets/banner.svg XML well-formedness, dimensions, and text badges."""
    banner_path = REPO_ROOT / "assets" / "banner.svg"
    assert banner_path.is_file(), "assets/banner.svg must exist"
    assert banner_path.stat().st_size > 0, "assets/banner.svg must not be empty"

    tree = ET.parse(banner_path)
    root = tree.getroot()
    assert root.tag.endswith("svg"), "Root tag must be svg"
    assert root.attrib.get("viewBox") == "0 0 1200 360", (
        "Banner viewBox must be '0 0 1200 360'"
    )
    assert root.attrib.get("width") == "1200", "Banner width must be '1200'"
    assert root.attrib.get("height") == "360", "Banner height must be '360'"

    content = banner_path.read_text(encoding="utf-8")
    for text_token in [
        "OH-MY-ANTIGRAVITY",
        "Google Antigravity 2.0",
        "11 Orchestrated Agents",
        "36 Bundled Skills",
        "Python 3.13",
        "ORCHESTRATION_HARNESS v0.8.0",
    ]:
        assert text_token in content, f"Missing banner label '{text_token}'"


# ==============================================================================
# c) Installer Scripts Validation
# ==============================================================================


def test_installer_scripts_validation():
    """Verify install.sh and install.ps1 exist, non-empty, and check Python 3.13 and paths."""
    install_sh = REPO_ROOT / "install.sh"
    install_ps1 = REPO_ROOT / "install.ps1"

    assert install_sh.is_file(), "install.sh must exist"
    assert install_ps1.is_file(), "install.ps1 must exist"
    assert install_sh.stat().st_size > 500, "install.sh must be populated"
    assert install_ps1.stat().st_size > 500, "install.ps1 must be populated"

    sh_content = install_sh.read_text(encoding="utf-8")
    ps1_content = install_ps1.read_text(encoding="utf-8")

    # Target directory verification
    assert "ANTIGRAVITY_PLUGINS_DIR" in sh_content
    assert ".gemini/config/plugins/oh-my-antigravity" in sh_content
    assert "ANTIGRAVITY_PLUGINS_DIR" in ps1_content
    assert ".gemini" in ps1_content

    # Python 3.13 validation
    assert ("3.13" in sh_content) or ("3, 13" in sh_content), (
        "install.sh must check Python 3.13"
    )
    assert ("3.13" in ps1_content) or ("3, 13" in ps1_content), (
        "install.ps1 must check Python 3.13"
    )

    # uv package manager validation
    assert "uv" in sh_content
    assert "uv" in ps1_content

    # Hooks configuration validation
    assert "hooks.template.json" in sh_content
    assert "hooks.template.json" in ps1_content
    assert "hooks.json" in sh_content
    assert "hooks.json" in ps1_content


# ==============================================================================
# d) Documentation & Community Suite Validation
# ==============================================================================


def test_documentation_and_community_files_exist():
    """Verify all key documentation, license, and GitHub community files exist and are non-empty."""
    required_files = [
        "README.md",
        "README.zh-TW.md",
        "CONTRIBUTING.md",
        "LICENSE",
        ".github/ISSUE_TEMPLATE/bug_report.yml",
        ".github/ISSUE_TEMPLATE/feature_request.yml",
        ".github/PULL_REQUEST_TEMPLATE.md",
    ]

    for rel_path in required_files:
        file_path = REPO_ROOT / rel_path
        assert file_path.is_file(), f"Required community/doc file missing: {rel_path}"
        assert file_path.stat().st_size > 50, (
            f"File appears unexpectedly empty: {rel_path}"
        )


def test_license_upstream_attribution():
    """Verify LICENSE contains valid MIT terms and attribution to code-yeongyu/oh-my-openagent."""
    license_path = REPO_ROOT / "LICENSE"
    content = license_path.read_text(encoding="utf-8")

    assert "MIT License" in content
    assert "code-yeongyu/oh-my-openagent" in content, (
        "LICENSE must attribute upstream oh-my-openagent"
    )
    assert "HengWeiBin" in content, "LICENSE must include current maintainer copyright"


def test_markdown_relative_links_and_images_integrity():
    """Verify relative links and images in core documentation files resolve to real paths."""
    link_pattern = re.compile(r"\[.*?\]\((?!https?://|mailto:|file://|#)(.*?)\)")
    img_pattern = re.compile(r"!\[.*?\]\((?!https?://|mailto:|file://)(.*?)\)")

    doc_files = [
        REPO_ROOT / "README.md",
        REPO_ROOT / "README.zh-TW.md",
        REPO_ROOT / "CONTRIBUTING.md",
        REPO_ROOT / "AGENTS.md",
        REPO_ROOT / ".github" / "PULL_REQUEST_TEMPLATE.md",
    ]
    if (REPO_ROOT / "docs").is_dir():
        doc_files.extend((REPO_ROOT / "docs").rglob("*.md"))

    for doc_file in doc_files:
        if not doc_file.is_file():
            continue
        text = doc_file.read_text(encoding="utf-8", errors="ignore")
        urls = link_pattern.findall(text) + img_pattern.findall(text)
        for raw_url in urls:
            clean_url = raw_url.split("#")[0].strip()
            if not clean_url:
                continue
            # Resolve relative to current doc file or repo root
            if clean_url.startswith("/"):
                target = (REPO_ROOT / clean_url.lstrip("/")).resolve()
            else:
                target = (doc_file.parent / clean_url).resolve()

            assert target.exists(), (
                f"Broken link '{raw_url}' in {doc_file.relative_to(REPO_ROOT)}: "
                f"Resolved target '{target}' does not exist on disk."
            )


def test_all_11_agent_profiles():
    """Verify all 11 agent profile files exist in agents/ with matching frontmatter declarations."""
    agents_dir = REPO_ROOT / "agents"
    assert agents_dir.is_dir(), "agents directory must exist"

    agent_files = list(agents_dir.glob("*.md"))
    agent_names = {f.stem for f in agent_files}
    assert agent_names == EXPECTED_11_AGENTS, (
        f"Agents mismatch! Difference: {agent_names.symmetric_difference(EXPECTED_11_AGENTS)}"
    )

    for agent_file in agent_files:
        content = agent_file.read_text(encoding="utf-8")
        assert content.startswith("---"), (
            f"{agent_file.name} must start with YAML frontmatter"
        )
        assert f"name: {agent_file.stem}" in content, (
            f"Agent {agent_file.name} frontmatter 'name' must match filename stem"
        )
        assert agent_file.stat().st_size > 1000, (
            f"Agent profile {agent_file.name} must be substantial"
        )


def _extract_frontmatter(text: str, filename: str) -> str:
    """Extract YAML frontmatter block from an agent markdown file."""
    match = re.match(r"^---\r?\n(.*?)\r?\n---(?:\r?\n|$)", text, re.DOTALL)
    assert match is not None, f"{filename} must start with valid YAML frontmatter"
    return match.group(1)


def _extract_yaml_list(
    frontmatter: str, field_name: str, *, required: bool, filename: str
) -> set[str]:
    """Parse YAML list entries for a given top-level frontmatter field."""
    items: set[str] = set()
    in_field = False
    found_field = False
    for line in frontmatter.splitlines():
        if not in_field:
            if re.match(rf"^{re.escape(field_name)}:\s*$", line):
                in_field = True
                found_field = True
            else:
                inline_match = re.match(
                    rf"^{re.escape(field_name)}:\s*\[(.*)\]\s*$", line
                )
                if inline_match:
                    for item in inline_match.group(1).split(","):
                        cleaned = item.strip().strip("'\"")
                        if cleaned:
                            items.add(cleaned)
                    return items
        else:
            if re.match(r"^\s+-\s+", line):
                item = re.sub(r"^\s+-\s+", "", line).strip().strip("'\"")
                if item:
                    items.add(item)
            elif line.strip() == "" or line.lstrip().startswith("#"):
                continue
            else:
                break
    if required:
        assert found_field and items, (
            f"{filename} frontmatter must declare a non-empty {field_name} list"
        )
    return items


def _extract_tools_list(frontmatter: str, filename: str) -> set[str]:
    """Parse YAML `tools:` entries from frontmatter."""
    return _extract_yaml_list(frontmatter, "tools", required=True, filename=filename)


def test_agent_tools_no_alias_conflicts():
    """Verify all 11 agent profiles avoid alias/runtime tool name conflicts and declare inheritMcp: true."""
    agents_dir = REPO_ROOT / "agents"
    agent_files = sorted(agents_dir.glob("*.md"))
    assert {f.stem for f in agent_files} == EXPECTED_11_AGENTS

    conflict_pairs = [
        {"view_file", "read_file"},
        {"write_to_file", "write_file"},
        {"replace_file_content", "edit_file"},
    ]

    for agent_file in agent_files:
        content = agent_file.read_text(encoding="utf-8")
        frontmatter = _extract_frontmatter(content, agent_file.name)
        assert re.search(r"^inheritMcp:\s*true\s*$", frontmatter, re.MULTILINE), (
            f"{agent_file.name} must declare inheritMcp: true in frontmatter"
        )
        assert not re.search(r"^enable_mcp_tools:", frontmatter, re.MULTILINE), (
            f"{agent_file.name} must not declare runtime-only enable_mcp_tools in static frontmatter"
        )
        tools = _extract_tools_list(frontmatter, agent_file.name)
        for pair in conflict_pairs:
            assert not pair.issubset(tools), (
                f"{agent_file.name} lists conflicting tool aliases {sorted(pair)} simultaneously in tools:"
            )


def test_all_36_skills_catalog_and_filesystem():
    """Verify all 36 skills are cataloged in READMEs and all skills on disk are well-formed."""
    assert len(EXPECTED_SKILLS) == 36, "Must declare exactly 36 skills"

    en_readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    zh_readme = (REPO_ROOT / "README.zh-TW.md").read_text(encoding="utf-8")

    # 1. Verify 36 skills cataloged in both bilingual READMEs
    for readme_content, name in [
        (en_readme, "README.md"),
        (zh_readme, "README.zh-TW.md"),
    ]:
        for skill in EXPECTED_SKILLS:
            assert f"/{skill}" in readme_content, f"Missing trigger /{skill} in {name}"
            assert f"`{skill}`" in readme_content, f"Missing skill `{skill}` in {name}"

    # 2. Verify all skill directories under skills/ have a valid, non-empty SKILL.md
    skills_dir = REPO_ROOT / "skills"
    assert skills_dir.is_dir(), "skills/ directory must exist"

    skill_folders = [d for d in skills_dir.iterdir() if d.is_dir()]
    assert len(skill_folders) == 36, (
        f"Expected 36 skill folders in skills/, found {len(skill_folders)}"
    )

    for folder in skill_folders:
        skill_md = folder / "SKILL.md"
        assert skill_md.is_file(), f"Missing SKILL.md in {folder.name}"
        assert skill_md.stat().st_size > 0, f"Empty SKILL.md in {folder.name}"
        first_lines = skill_md.read_text(
            encoding="utf-8", errors="ignore"
        ).splitlines()[:10]
        full_head = "\n".join(first_lines)
        assert f"name: {folder.name}" in full_head, (
            f"SKILL.md in {folder.name} frontmatter 'name' must match folder name"
        )


def test_no_personal_file_urls_in_markdown():
    """Fail if any Markdown file in the repository contains personal local file:// URLs."""
    forbidden_prefixes = ("file:///C:/Users/", "file:///Users/", "file:///home/")
    excluded_dirs = {".git", ".venv", "node_modules"}

    for md_file in REPO_ROOT.rglob("*.md"):
        if any(part in excluded_dirs for part in md_file.parts):
            continue
        text = md_file.read_text(encoding="utf-8", errors="ignore")
        for prefix in forbidden_prefixes:
            assert prefix not in text, (
                f"Found personal file URL '{prefix}' in {md_file.relative_to(REPO_ROOT)}"
            )


def test_antigravity_guide_skills_under_10kb():
    """Verify Antigravity guide skills stay concise and under 10 KB."""
    for skill_name in ("antigravity-hooks", "antigravity-subagents"):
        skill_md = REPO_ROOT / "skills" / skill_name / "SKILL.md"
        assert skill_md.is_file(), f"Missing {skill_md.relative_to(REPO_ROOT)}"
        size = skill_md.stat().st_size
        assert size < 10240, (
            f"{skill_md.relative_to(REPO_ROOT)} is {size} bytes; must be < 10240 bytes"
        )


def test_agent_profiles_modern_contract():
    """Verify all 11 agent profiles conform to modern Antigravity 2.0 contracts and model tiering."""
    agents_dir = REPO_ROOT / "agents"
    agent_files = sorted(agents_dir.glob("*.md"))
    assert {f.stem for f in agent_files} == EXPECTED_11_AGENTS

    retired_tools = (
        "view_file",
        "write_to_file",
        "replace_file_content",
        "multi_replace_file_content",
        "grep_search",
        "list_dir",
        "find_by_name",
        "read_url_content",
    )
    dropped_host_tools = (
        "run_workflow",
        "swarm",
        "ask_question",
        "search_marketplace",
        "list_plugin_accounts",
    )
    model_counts: dict[str, int] = {"inherit": 0, "flash": 0}

    for agent_file in agent_files:
        content = agent_file.read_text(encoding="utf-8")
        frontmatter = _extract_frontmatter(content, agent_file.name)

        assert "<GEMINI_INTENT_GATE_ENFORCEMENT>" not in content, (
            f"{agent_file.name} must omit legacy <GEMINI_INTENT_GATE_ENFORCEMENT>"
        )
        assert not re.search(r"^enable_mcp_tools:", frontmatter, re.MULTILINE), (
            f"{agent_file.name} must omit enable_mcp_tools"
        )

        for forbidden in retired_tools + dropped_host_tools:
            assert not re.search(
                rf"(?<![a-zA-Z0-9_]){re.escape(forbidden)}(?![a-zA-Z0-9_])", content
            ), f"{agent_file.name} references forbidden/retired tool '{forbidden}'"

        model_match = re.search(r"^model:\s*(\S+)\s*$", frontmatter, re.MULTILINE)
        assert model_match is not None, (
            f"{agent_file.name} must declare model in frontmatter"
        )
        model_tier = model_match.group(1)
        assert model_tier in model_counts, (
            f"{agent_file.name} has unexpected model tier '{model_tier}'"
        )
        model_counts[model_tier] += 1

        for skill_name in _extract_yaml_list(
            frontmatter, "skills", required=False, filename=agent_file.name
        ):
            skill_md = REPO_ROOT / "skills" / skill_name / "SKILL.md"
            assert skill_md.is_file(), (
                f"{agent_file.name} references missing skill '{skill_name}' at {skill_md}"
            )

    assert model_counts == {"inherit": 7, "flash": 4}, (
        f"Expected model tiering 7 inherit / 4 flash, got {model_counts}"
    )


def test_bundled_skills_no_broken_templates_or_wrappers():
    """Verify no bundled SKILL.md contains leftover template literals or TS wrapper exports."""
    forbidden_snippets = ("{ Subagents:", "export const REFACTOR_TEMPLATE")
    for skill_md in sorted((REPO_ROOT / "skills").glob("*/SKILL.md")):
        content = skill_md.read_text(encoding="utf-8")
        for snippet in forbidden_snippets:
            assert snippet not in content, (
                f"Found broken template/wrapper snippet '{snippet}' in {skill_md.relative_to(REPO_ROOT)}"
            )
