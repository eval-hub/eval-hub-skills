"""Structural checks that every skill is registered where the docs say it is.

`dev-skills/` skills ship as their own marketplace plugins, so a new skill has to
be registered in the marketplace and listed in both skill indexes. These checks
keep a half-registered skill from landing.
"""

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MARKETPLACE = ROOT / ".claude-plugin" / "marketplace.json"
DEV_SKILLS_DIR = ROOT / "dev-skills"
DEV_SKILLS_README = DEV_SKILLS_DIR / "README.md"
README = ROOT / "README.md"
CHANGELOG = ROOT / "CHANGELOG.md"

FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
NAME_FIELD = re.compile(r"^name:\s*(\S+)\s*$", re.MULTILINE)
VERSION = re.compile(r"^\d+\.\d+\.\d+$")


def plugins():
    """Return the marketplace plugin entries in file order."""
    return json.loads(MARKETPLACE.read_text(encoding="utf-8"))["plugins"]


def dev_skills():
    """Return every directory in dev-skills/ that contains a SKILL.md."""
    return sorted(path for path in DEV_SKILLS_DIR.iterdir() if (path / "SKILL.md").is_file())


def front_matter(skill_md):
    """Return the YAML front matter block of a SKILL.md."""
    match = FRONT_MATTER.match(skill_md.read_text(encoding="utf-8"))
    assert match is not None, f"{skill_md} has no YAML front matter"
    return match.group(1)


@pytest.mark.parametrize("skill_dir", dev_skills(), ids=lambda path: path.name)
def test_dev_skill_is_published_as_its_own_plugin(skill_dir):
    entries = [plugin for plugin in plugins() if plugin["name"] == skill_dir.name]
    assert entries, f"{skill_dir.name} is missing from .claude-plugin/marketplace.json"
    assert entries[0]["skills"] == [f"./dev-skills/{skill_dir.name}"]
    assert VERSION.match(entries[0]["version"]), entries[0]["version"]


@pytest.mark.parametrize("skill_dir", dev_skills(), ids=lambda path: path.name)
def test_dev_skill_is_listed_in_both_indexes(skill_dir):
    reference = f"`{skill_dir.name}`"
    assert reference in DEV_SKILLS_README.read_text(encoding="utf-8"), (
        f"{skill_dir.name} is missing from the dev-skills/README.md skills table"
    )
    assert reference in README.read_text(encoding="utf-8"), (
        f"{skill_dir.name} is missing from the README.md development skills table"
    )


@pytest.mark.parametrize("skill_dir", dev_skills(), ids=lambda path: path.name)
def test_dev_skill_is_in_the_changelog(skill_dir):
    changelog = CHANGELOG.read_text(encoding="utf-8")
    assert (
        f"dev-skills/{skill_dir.name}" in changelog or f"{skill_dir.name}@evalhub" in changelog
    ), f"{skill_dir.name} has no CHANGELOG.md entry"


@pytest.mark.parametrize("skill_dir", dev_skills(), ids=lambda path: path.name)
def test_dev_skill_front_matter_matches_directory(skill_dir):
    block = front_matter(skill_dir / "SKILL.md")
    match = NAME_FIELD.search(block)
    assert match is not None, f"{skill_dir}/SKILL.md has no name field"
    assert match.group(1) == skill_dir.name
    assert "description:" in block, f"{skill_dir}/SKILL.md has no description"
    assert "user-invocable: true" in block, f"{skill_dir}/SKILL.md is not user-invocable"


@pytest.mark.parametrize("plugin", plugins(), ids=lambda plugin: plugin["name"])
def test_marketplace_skill_paths_exist(plugin):
    for relative in plugin["skills"]:
        assert (ROOT / relative / "SKILL.md").is_file(), (
            f"marketplace entry {plugin['name']} points at a missing {relative}"
        )


def test_marketplace_plugin_names_are_unique():
    names = [plugin["name"] for plugin in plugins()]
    assert len(names) == len(set(names))


def test_dev_skill_plugins_are_alphabetical_after_the_default_plugin():
    # The default `evalhub` plugin leads the list; dev skills follow in alphabetical order.
    names = [plugin["name"] for plugin in plugins()][1:]
    assert names == sorted(names), names
